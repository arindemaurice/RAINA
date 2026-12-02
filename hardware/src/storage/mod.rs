//! Real storage capacity and free-space inspection for RAINA model & database directories.
//! Author: Arinde Maurice

use std::path::Path;
use crate::escape_json;

#[derive(Debug, Clone)]
pub struct StorageInfo {
    pub target_path: String,
    pub total_bytes: u64,
    pub available_bytes: u64,
    pub used_bytes: u64,
}

impl StorageInfo {
    pub fn to_json(&self) -> String {
        format!(
            "{{\"target_path\":\"{}\",\"total_bytes\":{},\"available_bytes\":{},\"used_bytes\":{}}}",
            escape_json(&self.target_path),
            self.total_bytes,
            self.available_bytes,
            self.used_bytes
        )
    }
}

#[cfg(target_os = "windows")]
pub fn probe_storage(path: &Path) -> Result<StorageInfo, String> {
    #[link(name = "kernel32")]
    extern "system" {
        fn GetDiskFreeSpaceExW(
            lp_directory_name: *const u16,
            lp_free_bytes_available_to_caller: *mut u64,
            lp_total_number_of_bytes: *mut u64,
            lp_total_number_of_free_bytes: *mut u64,
        ) -> i32;
    }

    // Walk up until an existing parent directory is found
    let mut check_path = path.to_path_buf();
    while !check_path.exists() {
        if let Some(parent) = check_path.parent() {
            check_path = parent.to_path_buf();
        } else {
            break;
        }
    }

    let display = check_path.display().to_string();
    let mut wide: Vec<u16> = display.encode_utf16().collect();
    wide.push(0);

    unsafe {
        let mut avail_caller: u64 = 0;
        let mut total: u64 = 0;
        let mut total_free: u64 = 0;

        if GetDiskFreeSpaceExW(
            wide.as_ptr(),
            &mut avail_caller,
            &mut total,
            &mut total_free,
        ) == 0
        {
            return Err(format!("GetDiskFreeSpaceExW failed for '{}'", display));
        }

        let used = total.saturating_sub(total_free);
        Ok(StorageInfo {
            target_path: display,
            total_bytes: total,
            available_bytes: avail_caller,
            used_bytes: used,
        })
    }
}

#[cfg(not(target_os = "windows"))]
pub fn probe_storage(path: &Path) -> Result<StorageInfo, String> {
    let mut check_path = path.to_path_buf();
    while !check_path.exists() {
        if let Some(parent) = check_path.parent() {
            check_path = parent.to_path_buf();
        } else {
            break;
        }
    }
    let display = check_path.display().to_string();
    let out = std::process::Command::new("df")
        .arg("-k")
        .arg("-P")
        .arg(&check_path)
        .output()
        .map_err(|e| format!("df failed: {}", e))?;
    let stdout = String::from_utf8_lossy(&out.stdout);
    let mut total_bytes: u64 = 0;
    let mut used_bytes: u64 = 0;
    let mut available_bytes: u64 = 0;
    if let Some(data_line) = stdout.lines().nth(1) {
        let cols: Vec<&str> = data_line.split_whitespace().collect();
        if cols.len() >= 4 {
            total_bytes = cols[1].parse::<u64>().unwrap_or(0) * 1024;
            used_bytes = cols[2].parse::<u64>().unwrap_or(0) * 1024;
            available_bytes = cols[3].parse::<u64>().unwrap_or(0) * 1024;
        }
    }
    Ok(StorageInfo {
        target_path: display,
        total_bytes,
        available_bytes,
        used_bytes,
    })
}
