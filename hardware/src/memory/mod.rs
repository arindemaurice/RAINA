//! Real physical & available RAM telemetry via native OS system calls.
//! Author: Arinde Maurice

#[derive(Debug, Clone)]
pub struct MemoryInfo {
    pub total_ram_bytes: u64,
    pub available_ram_bytes: u64,
    pub used_ram_bytes: u64,
    pub memory_load_percent: u32,
}

impl MemoryInfo {
    /// Calculates the maximum RAM budget RAINA may allocate to a local GGUF model
    /// while preserving responsive OS headroom (reserves max(2.2 GiB, 18% of total RAM)).
    pub fn safe_ai_ram_budget_bytes(&self) -> u64 {
        let min_os_reserve: u64 = 2_362_232_012; // ~2.2 GiB
        let proportional_reserve = (self.total_ram_bytes as f64 * 0.18) as u64;
        let reserve = min_os_reserve.max(proportional_reserve);

        let max_by_total = self.total_ram_bytes.saturating_sub(reserve);
        // Leave 512 MiB of immediate free physical pages; on >=8 GiB hosts allow at least 768 MiB
        // because Windows Standby List reclaims cached pages on demand without swap thrash.
        let free_after_floor = self.available_ram_bytes.saturating_sub(536_870_912);
        let standby_floor = if self.total_ram_bytes >= 8 * 1_073_741_824 {
            805_306_368 // 768 MiB minimum budget for ultra-compact Q4 models on 8GB+ PCs
        } else {
            268_435_456
        };
        max_by_total.min(free_after_floor.max(standby_floor))
    }

    pub fn to_json(&self) -> String {
        format!(
            concat!(
                "{{\"total_ram_bytes\":{},\"available_ram_bytes\":{},\"used_ram_bytes\":{},",
                "\"memory_load_percent\":{},\"safe_ai_ram_budget_bytes\":{}}}"
            ),
            self.total_ram_bytes,
            self.available_ram_bytes,
            self.used_ram_bytes,
            self.memory_load_percent,
            self.safe_ai_ram_budget_bytes()
        )
    }
}

#[cfg(target_os = "windows")]
pub fn probe_memory() -> Result<MemoryInfo, String> {
    #[repr(C)]
    struct MemoryStatusEx {
        dw_length: u32,
        dw_memory_load: u32,
        ull_total_phys: u64,
        ull_avail_phys: u64,
        ull_total_page_file: u64,
        ull_avail_page_file: u64,
        ull_total_virtual: u64,
        ull_avail_virtual: u64,
        ull_avail_extended_virtual: u64,
    }

    #[link(name = "kernel32")]
    extern "system" {
        fn GlobalMemoryStatusEx(lp_buffer: *mut MemoryStatusEx) -> i32;
    }

    unsafe {
        let mut status = MemoryStatusEx {
            dw_length: std::mem::size_of::<MemoryStatusEx>() as u32,
            dw_memory_load: 0,
            ull_total_phys: 0,
            ull_avail_phys: 0,
            ull_total_page_file: 0,
            ull_avail_page_file: 0,
            ull_total_virtual: 0,
            ull_avail_virtual: 0,
            ull_avail_extended_virtual: 0,
        };

        if GlobalMemoryStatusEx(&mut status) == 0 {
            return Err("Win32 GlobalMemoryStatusEx failed".to_string());
        }

        let used = status.ull_total_phys.saturating_sub(status.ull_avail_phys);
        Ok(MemoryInfo {
            total_ram_bytes: status.ull_total_phys,
            available_ram_bytes: status.ull_avail_phys,
            used_ram_bytes: used,
            memory_load_percent: status.dw_memory_load,
        })
    }
}

#[cfg(target_os = "linux")]
pub fn probe_memory() -> Result<MemoryInfo, String> {
    let text = std::fs::read_to_string("/proc/meminfo")
        .map_err(|e| format!("Failed reading /proc/meminfo: {}", e))?;
    let mut total_kb = 0u64;
    let mut avail_kb = 0u64;
    for line in text.lines() {
        if let Some(rest) = line.strip_prefix("MemTotal:") {
            total_kb = rest.split_whitespace().next().and_then(|v| v.parse().ok()).unwrap_or(0);
        } else if let Some(rest) = line.strip_prefix("MemAvailable:") {
            avail_kb = rest.split_whitespace().next().and_then(|v| v.parse().ok()).unwrap_or(0);
        }
    }
    if total_kb == 0 {
        return Err("Could not parse MemTotal from /proc/meminfo".to_string());
    }
    let total = total_kb * 1024;
    let avail = avail_kb * 1024;
    let used = total.saturating_sub(avail);
    let load = ((used as f64 / total as f64) * 100.0) as u32;
    Ok(MemoryInfo {
        total_ram_bytes: total,
        available_ram_bytes: avail,
        used_ram_bytes: used,
        memory_load_percent: load,
    })
}

#[cfg(not(any(target_os = "windows", target_os = "linux")))]
pub fn probe_memory() -> Result<MemoryInfo, String> {
    Err(format!("Native memory telemetry not yet wired on OS '{}'", std::env::consts::OS))
}
