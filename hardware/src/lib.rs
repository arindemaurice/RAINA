//! RAINA Hardware Inspection & Acceleration Discovery Crate
//! Author: Arinde Maurice
//!
//! Queries real operating-system APIs and CPU hardware registers.
//! Strictly adheres to RAINA Principle #12: zero fake or hardcoded system statistics.

pub mod cpu;
pub mod gpu;
pub mod memory;
pub mod network;
pub mod peripherals;
pub mod storage;

use std::path::Path;

use cpu::CpuInfo;
use gpu::GpuInfo;
use memory::MemoryInfo;
use storage::StorageInfo;

/// Complete snapshot of real host hardware relevant to local AI reasoning & system diagnostics.
#[derive(Debug, Clone)]
pub struct SystemHardwareSnapshot {
    pub os_name: String,
    pub os_arch: String,
    pub cpu: CpuInfo,
    pub memory: MemoryInfo,
    pub gpus: Vec<GpuInfo>,
    pub storage: StorageInfo,
}

impl SystemHardwareSnapshot {
    /// Probes live hardware telemetry from the host operating system.
    pub fn probe(models_dir: &Path) -> Result<Self, String> {
        let cpu = cpu::probe_cpu()?;
        let memory = memory::probe_memory()?;
        let gpus = gpu::probe_gpus();
        let storage = storage::probe_storage(models_dir)?;

        Ok(Self {
            os_name: std::env::consts::OS.to_string(),
            os_arch: std::env::consts::ARCH.to_string(),
            cpu,
            memory,
            gpus,
            storage,
        })
    }

    /// Total dedicated discrete GPU VRAM across non-integrated accelerators.
    pub fn best_gpu_vram_bytes(&self) -> u64 {
        self.gpus
            .iter()
            .filter(|g| !g.is_integrated)
            .map(|g| g.dedicated_vram_bytes)
            .max()
            .unwrap_or(0)
    }

    /// Returns true if any GPU acceleration backend (CUDA, Vulkan, or Metal) is available at runtime.
    pub fn has_gpu_acceleration(&self) -> bool {
        self.gpus
            .iter()
            .any(|g| g.cuda_available || g.vulkan_available || g.metal_available)
    }

    /// Renders a clean JSON representation of the live hardware snapshot.
    pub fn to_json(&self) -> String {
        let gpu_items: Vec<String> = self.gpus.iter().map(|g| g.to_json()).collect();
        format!(
            concat!(
                "{{\n",
                "  \"author\": \"Arinde Maurice\",\n",
                "  \"os_name\": \"{}\",\n",
                "  \"os_arch\": \"{}\",\n",
                "  \"cpu\": {},\n",
                "  \"memory\": {},\n",
                "  \"gpus\": [{}],\n",
                "  \"storage\": {}\n",
                "}}"
            ),
            escape_json(&self.os_name),
            escape_json(&self.os_arch),
            self.cpu.to_json(),
            self.memory.to_json(),
            gpu_items.join(", "),
            self.storage.to_json()
        )
    }
}

pub(crate) fn escape_json(s: &str) -> String {
    let mut out = String::with_capacity(s.len());
    for c in s.chars() {
        match c {
            '"' => out.push_str("\\\""),
            '\\' => out.push_str("\\\\"),
            '\n' => out.push_str("\\n"),
            '\r' => out.push_str("\\r"),
            '\t' => out.push_str("\\t"),
            c if c.is_control() => out.push_str(&format!("\\u{:04x}", c as u32)),
            c => out.push(c),
        }
    }
    out
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn test_real_hardware_probe_returns_genuine_metrics() {
        let cwd = std::env::current_dir().expect("cwd");
        let snap = SystemHardwareSnapshot::probe(&cwd).expect("hardware probe should succeed");
        assert!(snap.cpu.logical_cores >= 1, "must detect at least 1 logical CPU");
        assert!(snap.memory.total_ram_bytes > 64 * 1024 * 1024, "total RAM must be realistic");
        assert!(snap.memory.available_ram_bytes <= snap.memory.total_ram_bytes);
        assert!(snap.storage.total_bytes > 0, "storage total bytes must be > 0");
    }
}
