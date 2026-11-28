//! Real CPU identification, core topology, ISA capability flags, and live usage sampling.
//! Author: Arinde Maurice

use crate::escape_json;

#[derive(Debug, Clone)]
pub struct CpuIsaFeatures {
    pub sse4_2: bool,
    pub avx: bool,
    pub avx2: bool,
    pub fma: bool,
    pub f16c: bool,
    pub avx512f: bool,
    pub neon: bool,
}

#[derive(Debug, Clone)]
pub struct CpuInfo {
    pub vendor: String,
    pub brand: String,
    pub logical_cores: usize,
    pub physical_cores: usize,
    pub usage_percent: Option<f32>,
    pub isa: CpuIsaFeatures,
}

impl CpuInfo {
    /// Recommended thread count for CPU inference (leaves 1-2 threads responsive for voice & OS).
    pub fn recommended_inference_threads(&self) -> usize {
        let base = if self.physical_cores >= 2 {
            self.physical_cores
        } else {
            (self.logical_cores / 2).max(1)
        };
        if self.logical_cores > 4 {
            base.min(self.logical_cores.saturating_sub(1)).max(1)
        } else {
            base.max(1)
        }
    }

    pub fn to_json(&self) -> String {
        let usage = match self.usage_percent {
            Some(u) => format!("{:.2}", u),
            None => "null".to_string(),
        };
        format!(
            concat!(
                "{{\"vendor\":\"{}\",\"brand\":\"{}\",\"logical_cores\":{},\"physical_cores\":{},",
                "\"recommended_threads\":{},\"usage_percent\":{},",
                "\"isa\":{{\"sse4_2\":{},\"avx\":{},\"avx2\":{},\"fma\":{},\"f16c\":{},\"avx512f\":{},\"neon\":{}}}}}"
            ),
            escape_json(&self.vendor),
            escape_json(&self.brand),
            self.logical_cores,
            self.physical_cores,
            self.recommended_inference_threads(),
            usage,
            self.isa.sse4_2,
            self.isa.avx,
            self.isa.avx2,
            self.isa.fma,
            self.isa.f16c,
            self.isa.avx512f,
            self.isa.neon
        )
    }
}

pub fn probe_cpu() -> Result<CpuInfo, String> {
    let logical_cores = std::thread::available_parallelism()
        .map(|n| n.get())
        .unwrap_or(1);

    let (vendor, brand, isa) = detect_arch_details();
    let physical_cores = detect_physical_cores(logical_cores);
    let usage_percent = sample_cpu_usage_short();

    Ok(CpuInfo {
        vendor,
        brand,
        logical_cores,
        physical_cores,
        usage_percent,
        isa,
    })
}

#[cfg(any(target_arch = "x86", target_arch = "x86_64"))]
fn detect_arch_details() -> (String, String, CpuIsaFeatures) {
    #[cfg(target_arch = "x86")]
    use std::arch::x86::__cpuid;
    #[cfg(target_arch = "x86_64")]
    use std::arch::x86_64::__cpuid;

    let vendor = {
        let leaf0 = __cpuid(0);
        let mut bytes = Vec::with_capacity(12);
        bytes.extend_from_slice(&leaf0.ebx.to_le_bytes());
        bytes.extend_from_slice(&leaf0.edx.to_le_bytes());
        bytes.extend_from_slice(&leaf0.ecx.to_le_bytes());
        String::from_utf8_lossy(&bytes).trim().to_string()
    };

    let brand = {
        let ext0 = __cpuid(0x8000_0000);
        if ext0.eax >= 0x8000_0004 {
            let mut bytes = Vec::with_capacity(48);
            for leaf_id in 0x8000_0002..=0x8000_0004 {
                let r = __cpuid(leaf_id);
                bytes.extend_from_slice(&r.eax.to_le_bytes());
                bytes.extend_from_slice(&r.ebx.to_le_bytes());
                bytes.extend_from_slice(&r.ecx.to_le_bytes());
                bytes.extend_from_slice(&r.edx.to_le_bytes());
            }
            let s = String::from_utf8_lossy(&bytes)
                .trim_matches(char::from(0))
                .trim()
                .to_string();
            if s.is_empty() {
                vendor.clone()
            } else {
                s
            }
        } else {
            vendor.clone()
        }
    };

    let isa = CpuIsaFeatures {
        sse4_2: std::arch::is_x86_feature_detected!("sse4.2"),
        avx: std::arch::is_x86_feature_detected!("avx"),
        avx2: std::arch::is_x86_feature_detected!("avx2"),
        fma: std::arch::is_x86_feature_detected!("fma"),
        f16c: std::arch::is_x86_feature_detected!("f16c"),
        avx512f: std::arch::is_x86_feature_detected!("avx512f"),
        neon: false,
    };

    (vendor, brand, isa)
}

#[cfg(target_arch = "aarch64")]
fn detect_arch_details() -> (String, String, CpuIsaFeatures) {
    (
        "ARM64".to_string(),
        "AArch64 Processor".to_string(),
        CpuIsaFeatures {
            sse4_2: false,
            avx: false,
            avx2: false,
            fma: true,
            f16c: true,
            avx512f: false,
            neon: true,
        },
    )
}

#[cfg(not(any(target_arch = "x86", target_arch = "x86_64", target_arch = "aarch64")))]
fn detect_arch_details() -> (String, String, CpuIsaFeatures) {
    (
        std::env::consts::ARCH.to_string(),
        std::env::consts::ARCH.to_string(),
        CpuIsaFeatures {
            sse4_2: false,
            avx: false,
            avx2: false,
            fma: false,
            f16c: false,
            avx512f: false,
            neon: false,
        },
    )
}

#[cfg(target_os = "windows")]
fn detect_physical_cores(fallback_logical: usize) -> usize {
    #[repr(C)]
    struct SystemLogicalProcessorInformation {
        processor_mask: usize,
        relationship: u32,
        reserved: [u64; 2],
    }

    #[link(name = "kernel32")]
    extern "system" {
        fn GetLogicalProcessorInformation(
            buffer: *mut SystemLogicalProcessorInformation,
            returned_length: *mut u32,
        ) -> i32;
    }

    unsafe {
        let mut len: u32 = 0;
        let _ = GetLogicalProcessorInformation(std::ptr::null_mut(), &mut len);
        if len == 0 {
            return (fallback_logical / 2).max(1);
        }
        let elem_size = std::mem::size_of::<SystemLogicalProcessorInformation>() as u32;
        let count = (len / elem_size) as usize;
        let mut buf: Vec<SystemLogicalProcessorInformation> = Vec::with_capacity(count);
        if GetLogicalProcessorInformation(buf.as_mut_ptr(), &mut len) != 0 {
            let actual = (len / elem_size) as usize;
            buf.set_len(actual);
            // RelationProcessorCore == 0
            let cores = buf.iter().filter(|i| i.relationship == 0).count();
            if cores > 0 {
                return cores;
            }
        }
    }
    (fallback_logical / 2).max(1)
}

#[cfg(not(target_os = "windows"))]
fn detect_physical_cores(fallback_logical: usize) -> usize {
    (fallback_logical / 2).max(1)
}

#[cfg(target_os = "windows")]
fn sample_cpu_usage_short() -> Option<f32> {
    #[repr(C)]
    #[derive(Copy, Clone, Default)]
    struct FileTime {
        low: u32,
        high: u32,
    }
    impl FileTime {
        fn to_u64(self) -> u64 {
            ((self.high as u64) << 32) | (self.low as u64)
        }
    }

    #[link(name = "kernel32")]
    extern "system" {
        fn GetSystemTimes(
            idle: *mut FileTime,
            kernel: *mut FileTime,
            user: *mut FileTime,
        ) -> i32;
    }

    unsafe {
        let (mut i1, mut k1, mut u1) = (FileTime::default(), FileTime::default(), FileTime::default());
        if GetSystemTimes(&mut i1, &mut k1, &mut u1) == 0 {
            return None;
        }
        std::thread::sleep(std::time::Duration::from_millis(60));
        let (mut i2, mut k2, mut u2) = (FileTime::default(), FileTime::default(), FileTime::default());
        if GetSystemTimes(&mut i2, &mut k2, &mut u2) == 0 {
            return None;
        }

        let idle_delta = i2.to_u64().saturating_sub(i1.to_u64());
        let kernel_delta = k2.to_u64().saturating_sub(k1.to_u64());
        let user_delta = u2.to_u64().saturating_sub(u1.to_u64());
        let total = kernel_delta.saturating_add(user_delta);
        if total == 0 {
            return None;
        }
        let busy = total.saturating_sub(idle_delta);
        Some(((busy as f64 / total as f64) * 100.0) as f32)
    }
}

#[cfg(not(target_os = "windows"))]
fn sample_cpu_usage_short() -> Option<f32> {
    None
}
