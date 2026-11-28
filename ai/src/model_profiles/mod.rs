//! Intelligence-First Hardware Strategy & Compatibility Profiler (Section 3.2).
//! Author: Arinde Maurice
//!
//! Selects the highest-reasoning compatible local GGUF model without starving the host OS.
//! Never silently falls back to cloud inference; explains hardware limits honestly.

use raina_hardware::SystemHardwareSnapshot;

use crate::model_manager::LocalModelRecord;

#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub enum ReasoningProfile {
    /// Maximum reasoning depth (14B–32B+ Q4_K_M / Q5_K_M, deep context, GPU offload where available).
    HighCapability,
    /// Strong everyday reasoning + responsive multitasking (7B–9B Q4_K_M / Q5_K_M).
    Balanced,
    /// Compact footprint for tight RAM / mobile / heavy background workloads (1.5B–4B Q4_K_M).
    ResourceConstrained,
    /// User-pinned model (still validated against real hardware safety boundaries).
    UserSelected,
}

impl ReasoningProfile {
    pub fn as_str(&self) -> &'static str {
        match self {
            ReasoningProfile::HighCapability => "high_capability",
            ReasoningProfile::Balanced => "balanced",
            ReasoningProfile::ResourceConstrained => "resource_constrained",
            ReasoningProfile::UserSelected => "user_selected",
        }
    }
}

#[derive(Debug, Clone)]
pub struct HardwareExecutionPlan {
    pub profile: ReasoningProfile,
    pub recommended_n_ctx: u32,
    pub recommended_gpu_layers: u32,
    pub recommended_threads: usize,
    pub estimated_ram_bytes: u64,
    pub estimated_vram_bytes: u64,
    pub acceleration_backend: String,
}

#[derive(Debug, Clone)]
pub enum CompatibilityVerdict {
    Compatible(HardwareExecutionPlan),
    Incompatible {
        reason: String,
        required_bytes: u64,
        available_budget_bytes: u64,
        recommended_action: String,
    },
}

/// Inspects live host hardware and determines the highest sustainable reasoning tier.
pub fn recommend_host_profile(hw: &SystemHardwareSnapshot) -> ReasoningProfile {
    let safe_ram_gib = hw.memory.safe_ai_ram_budget_bytes() as f64 / (1024.0 * 1024.0 * 1024.0);
    let best_vram_gib = hw.best_gpu_vram_bytes() as f64 / (1024.0 * 1024.0 * 1024.0);
    let combined_pool_gib = safe_ram_gib.max(best_vram_gib);

    if combined_pool_gib >= 11.5 {
        ReasoningProfile::HighCapability
    } else if combined_pool_gib >= 4.8 {
        ReasoningProfile::Balanced
    } else {
        ReasoningProfile::ResourceConstrained
    }
}

/// Evaluates whether a specific local `.gguf` model can run safely on the current hardware.
pub fn check_model_compatibility(
    model: &LocalModelRecord,
    hw: &SystemHardwareSnapshot,
    requested_ctx: Option<u32>,
    profile_override: Option<ReasoningProfile>,
) -> CompatibilityVerdict {
    let profile = profile_override.unwrap_or_else(|| recommend_host_profile(hw));
    let safe_ram = hw.memory.safe_ai_ram_budget_bytes();
    let best_vram = if hw.has_gpu_acceleration() {
        // Reserve 512 MiB VRAM for desktop compositor / Flutter UI shaders
        hw.best_gpu_vram_bytes().saturating_sub(512 * 1024 * 1024)
    } else {
        0
    };

    // Candidate context windows from highest useful down to 2048
    let max_model_ctx = model.metadata.context_length.max(2048);
    let candidate_ctxs: Vec<u32> = if let Some(req) = requested_ctx {
        vec![req.min(max_model_ctx)]
    } else {
        let preferred = match profile {
            ReasoningProfile::HighCapability => 16384,
            ReasoningProfile::Balanced => 8192,
            ReasoningProfile::ResourceConstrained => 4096,
            ReasoningProfile::UserSelected => 8192,
        };
        vec![preferred.min(max_model_ctx), 8192.min(max_model_ctx), 4096.min(max_model_ctx), 2048]
    };

    let total_usable_pool = safe_ram.saturating_add(best_vram);

    for &n_ctx in &candidate_ctxs {
        let total_needed = model.metadata.estimate_total_memory_bytes(n_ctx);
        if total_needed <= total_usable_pool {
            // Calculate how many transformer blocks can offload cleanly to GPU VRAM
            let total_layers = model.metadata.block_count.max(1);
            let (gpu_layers, est_vram, backend) = if best_vram > 256 * 1024 * 1024 {
                let bytes_per_layer = (total_needed / (total_layers as u64)).max(1);
                let fit_layers = (best_vram / bytes_per_layer).min(total_layers as u64) as u32;
                let used_vram = (fit_layers as u64).saturating_mul(bytes_per_layer);
                let accel = if hw.gpus.iter().any(|g| g.cuda_available) {
                    "CUDA"
                } else if hw.gpus.iter().any(|g| g.vulkan_available) {
                    "Vulkan"
                } else if hw.gpus.iter().any(|g| g.metal_available) {
                    "Metal"
                } else {
                    "CPU"
                };
                (fit_layers, used_vram, accel.to_string())
            } else {
                let cpu_accel = if hw.cpu.isa.avx512f {
                    "CPU (AVX-512)"
                } else if hw.cpu.isa.avx2 {
                    "CPU (AVX2 + FMA)"
                } else if hw.cpu.isa.neon {
                    "CPU (ARM NEON)"
                } else {
                    "CPU (Scalar/SSE)"
                };
                (0, 0, cpu_accel.to_string())
            };

            let est_ram = total_needed.saturating_sub(est_vram);
            if est_ram <= safe_ram {
                return CompatibilityVerdict::Compatible(HardwareExecutionPlan {
                    profile,
                    recommended_n_ctx: n_ctx,
                    recommended_gpu_layers: gpu_layers,
                    recommended_threads: hw.cpu.recommended_inference_threads(),
                    estimated_ram_bytes: est_ram,
                    estimated_vram_bytes: est_vram,
                    acceleration_backend: backend,
                });
            }
        }
    }

    let min_needed = model.metadata.estimate_total_memory_bytes(2048);
    CompatibilityVerdict::Incompatible {
        reason: format!(
            "Model '{}' ({}) requires {:.2} GiB at 2048 context, exceeding safe local memory budget of {:.2} GiB (OS headroom preserved).",
            model.metadata.model_name,
            model.metadata.quantisation_label,
            min_needed as f64 / 1_073_741_824.0,
            total_usable_pool as f64 / 1_073_741_824.0,
        ),
        required_bytes: min_needed,
        available_budget_bytes: total_usable_pool,
        recommended_action:
            "Select a smaller parameter count or stronger quantisation (e.g. Q4_K_M / IQ4_XS) installed locally."
                .to_string(),
    }
}

/// Intelligence-first automatic selector: chooses the strongest compatible GGUF model from local candidates.
pub fn select_strongest_compatible_model<'a>(
    candidates: &'a [LocalModelRecord],
    hw: &SystemHardwareSnapshot,
) -> Option<(&'a LocalModelRecord, HardwareExecutionPlan)> {
    // Candidates are sorted largest-first; pick the strongest that fits cleanly
    let mut compatible: Vec<(&'a LocalModelRecord, HardwareExecutionPlan)> = candidates
        .iter()
        .filter_map(|m| match check_model_compatibility(m, hw, None, None) {
            CompatibilityVerdict::Compatible(plan) => Some((m, plan)),
            CompatibilityVerdict::Incompatible { .. } => None,
        })
        .collect();

    // Rank by model weight size + context window to maximise reasoning capability
    compatible.sort_by(|(ma, pa), (mb, pb)| {
        let score_a = ma.metadata.file_size_bytes + (pa.recommended_n_ctx as u64 * 65536);
        let score_b = mb.metadata.file_size_bytes + (pb.recommended_n_ctx as u64 * 65536);
        score_b.cmp(&score_a)
    });

    compatible.into_iter().next()
}

#[cfg(test)]
mod tests {
    use super::*;
    use crate::model_manager::gguf::GgufMetadata;
    use raina_hardware::{
        cpu::{CpuInfo, CpuIsaFeatures},
        memory::MemoryInfo,
        storage::StorageInfo,
    };
    use std::path::PathBuf;

    fn mock_hw_snapshot_for_unit_test(total_ram_gib: u64, avail_ram_gib: u64) -> SystemHardwareSnapshot {
        let gib = 1024 * 1024 * 1024;
        SystemHardwareSnapshot {
            os_name: "windows".into(),
            os_arch: "x86_64".into(),
            cpu: CpuInfo {
                vendor: "GenuineIntel".into(),
                brand: "Unit Test CPU".into(),
                logical_cores: 8,
                physical_cores: 4,
                usage_percent: Some(12.0),
                isa: CpuIsaFeatures {
                    sse4_2: true,
                    avx: true,
                    avx2: true,
                    fma: true,
                    f16c: true,
                    avx512f: false,
                    neon: false,
                },
            },
            memory: MemoryInfo {
                total_ram_bytes: total_ram_gib * gib,
                available_ram_bytes: avail_ram_gib * gib,
                used_ram_bytes: (total_ram_gib - avail_ram_gib) * gib,
                memory_load_percent: 30,
            },
            gpus: vec![],
            storage: StorageInfo {
                target_path: "C:\\".into(),
                total_bytes: 500 * gib,
                available_bytes: 200 * gib,
                used_bytes: 300 * gib,
            },
        }
    }

    fn make_record(name: &str, size_gib_f: f64, layers: u32) -> LocalModelRecord {
        LocalModelRecord {
            id: name.to_lowercase(),
            path: PathBuf::from(format!("{}.gguf", name)),
            sha256: None,
            verified_publisher: "Arinde Maurice".into(),
            metadata: GgufMetadata {
                gguf_version: 3,
                tensor_count: 200,
                metadata_kv_count: 10,
                file_size_bytes: (size_gib_f * 1_073_741_824.0) as u64,
                architecture: "llama".into(),
                model_name: name.into(),
                quantisation_label: "Q4_K_M".into(),
                file_type_code: Some(15),
                context_length: 8192,
                block_count: layers,
                embedding_length: 4096,
                head_count: 32,
                head_count_kv: 8,
            },
        }
    }

    #[test]
    fn test_selects_strongest_compatible_and_rejects_oversized() {
        let hw = mock_hw_snapshot_for_unit_test(16, 12); // ~11 GiB safe budget
        let huge_70b = make_record("Llama-70B-Q4_K_M", 40.0, 80);
        let strong_8b = make_record("Qwen-8B-Q4_K_M", 4.9, 32);
        let tiny_1b = make_record("Tiny-1.5B-Q4_K_M", 1.1, 24);

        assert!(matches!(
            check_model_compatibility(&huge_70b, &hw, None, None),
            CompatibilityVerdict::Incompatible { .. }
        ));

        let candidates = vec![huge_70b, strong_8b, tiny_1b];
        let (chosen, plan) = select_strongest_compatible_model(&candidates, &hw)
            .expect("should pick strongest fitting model");
        assert_eq!(chosen.metadata.model_name, "Qwen-8B-Q4_K_M");
        assert_eq!(plan.acceleration_backend, "CPU (AVX2 + FMA)");
    }
}
