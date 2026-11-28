//! Real GPU discovery, VRAM inspection, driver metadata, and runtime Vulkan/CUDA acceleration checks.
//! Author: Arinde Maurice

use crate::escape_json;

#[derive(Debug, Clone)]
pub struct GpuInfo {
    pub name: String,
    pub vendor: String,
    pub driver_version: String,
    pub dedicated_vram_bytes: u64,
    pub is_integrated: bool,
    pub vulkan_available: bool,
    pub cuda_available: bool,
    pub metal_available: bool,
}

impl GpuInfo {
    pub fn to_json(&self) -> String {
        format!(
            concat!(
                "{{\"name\":\"{}\",\"vendor\":\"{}\",\"driver_version\":\"{}\",",
                "\"dedicated_vram_bytes\":{},\"is_integrated\":{},\"vulkan_available\":{},\"cuda_available\":{},\"metal_available\":{}}}"
            ),
            escape_json(&self.name),
            escape_json(&self.vendor),
            escape_json(&self.driver_version),
            self.dedicated_vram_bytes,
            self.is_integrated,
            self.vulkan_available,
            self.cuda_available,
            self.metal_available
        )
    }
}

#[cfg(target_os = "windows")]
pub fn probe_gpus() -> Vec<GpuInfo> {
    let vulkan_ok = check_dll_loadable("vulkan-1.dll");
    let cuda_ok = check_dll_loadable("nvcuda.dll");
    let mut gpus = enumerate_windows_display_adapters(vulkan_ok, cuda_ok);

    // Sort highest VRAM first so discrete GPUs precede integrated adapters
    gpus.sort_by(|a, b| b.dedicated_vram_bytes.cmp(&a.dedicated_vram_bytes));
    gpus
}

#[cfg(target_os = "windows")]
fn check_dll_loadable(dll_name: &str) -> bool {
    #[link(name = "kernel32")]
    extern "system" {
        fn LoadLibraryW(lp_lib_file_name: *const u16) -> *mut core::ffi::c_void;
        fn FreeLibrary(h_lib_module: *mut core::ffi::c_void) -> i32;
    }

    let mut wide: Vec<u16> = dll_name.encode_utf16().collect();
    wide.push(0);
    unsafe {
        let handle = LoadLibraryW(wide.as_ptr());
        if handle.is_null() {
            false
        } else {
            let _ = FreeLibrary(handle);
            true
        }
    }
}

#[cfg(target_os = "windows")]
fn enumerate_windows_display_adapters(vulkan_ok: bool, cuda_ok: bool) -> Vec<GpuInfo> {
    type Hkey = *mut core::ffi::c_void;
    const HKEY_LOCAL_MACHINE: Hkey = 0x8000_0002usize as Hkey;
    const KEY_READ: u32 = 0x20019;
    const REG_SZ: u32 = 1;
    const REG_EXPAND_SZ: u32 = 2;
    const REG_BINARY: u32 = 3;
    const REG_DWORD: u32 = 4;
    const REG_QWORD: u32 = 11;

    #[link(name = "advapi32")]
    extern "system" {
        fn RegOpenKeyExW(
            h_key: Hkey,
            lp_sub_key: *const u16,
            ul_options: u32,
            sam_desired: u32,
            phk_result: *mut Hkey,
        ) -> i32;
        fn RegQueryValueExW(
            h_key: Hkey,
            lp_value_name: *const u16,
            lp_reserved: *const u32,
            lp_type: *mut u32,
            lp_data: *mut u8,
            lpcb_data: *mut u32,
        ) -> i32;
        fn RegCloseKey(h_key: Hkey) -> i32;
    }

    fn to_wide(s: &str) -> Vec<u16> {
        let mut v: Vec<u16> = s.encode_utf16().collect();
        v.push(0);
        v
    }

    unsafe fn read_reg_string(hkey: Hkey, value_name: &str) -> Option<String> {
        let name_w = to_wide(value_name);
        let mut reg_type: u32 = 0;
        let mut size: u32 = 0;
        if RegQueryValueExW(
            hkey,
            name_w.as_ptr(),
            std::ptr::null(),
            &mut reg_type,
            std::ptr::null_mut(),
            &mut size,
        ) != 0
            || size == 0
            || (reg_type != REG_SZ && reg_type != REG_EXPAND_SZ)
        {
            return None;
        }
        let mut buf = vec![0u8; size as usize];
        if RegQueryValueExW(
            hkey,
            name_w.as_ptr(),
            std::ptr::null(),
            &mut reg_type,
            buf.as_mut_ptr(),
            &mut size,
        ) != 0
        {
            return None;
        }
        let u16_slice = std::slice::from_raw_parts(buf.as_ptr() as *const u16, (size as usize) / 2);
        let s = String::from_utf16_lossy(u16_slice)
            .trim_matches(char::from(0))
            .trim()
            .to_string();
        if s.is_empty() { None } else { Some(s) }
    }

    unsafe fn read_reg_u64(hkey: Hkey, value_name: &str) -> Option<u64> {
        let name_w = to_wide(value_name);
        let mut reg_type: u32 = 0;
        let mut size: u32 = 0;
        if RegQueryValueExW(
            hkey,
            name_w.as_ptr(),
            std::ptr::null(),
            &mut reg_type,
            std::ptr::null_mut(),
            &mut size,
        ) != 0
            || size == 0
        {
            return None;
        }
        let mut buf = vec![0u8; size as usize];
        if RegQueryValueExW(
            hkey,
            name_w.as_ptr(),
            std::ptr::null(),
            &mut reg_type,
            buf.as_mut_ptr(),
            &mut size,
        ) != 0
        {
            return None;
        }
        match (reg_type, buf.len()) {
            (REG_QWORD, n) if n >= 8 => {
                let mut arr = [0u8; 8];
                arr.copy_from_slice(&buf[..8]);
                Some(u64::from_le_bytes(arr))
            }
            (REG_BINARY, n) if n >= 8 => {
                let mut arr = [0u8; 8];
                arr.copy_from_slice(&buf[..8]);
                Some(u64::from_le_bytes(arr))
            }
            (REG_DWORD, n) if n >= 4 => {
                let mut arr = [0u8; 4];
                arr.copy_from_slice(&buf[..4]);
                Some(u32::from_le_bytes(arr) as u64)
            }
            (REG_BINARY, n) if n >= 4 => {
                let mut arr = [0u8; 4];
                arr.copy_from_slice(&buf[..4]);
                Some(u32::from_le_bytes(arr) as u64)
            }
            _ => None,
        }
    }

    let mut results = Vec::new();
    let class_base = "SYSTEM\\CurrentControlSet\\Control\\Class\\{4d36e968-e325-11ce-bfc1-08002be10318}";

    for idx in 0..16 {
        let subkey = format!("{}\\{:04}", class_base, idx);
        let subkey_w = to_wide(&subkey);
        let mut hkey: Hkey = std::ptr::null_mut();
        unsafe {
            if RegOpenKeyExW(HKEY_LOCAL_MACHINE, subkey_w.as_ptr(), 0, KEY_READ, &mut hkey) != 0 {
                continue;
            }
            let desc = read_reg_string(hkey, "DriverDesc")
                .or_else(|| read_reg_string(hkey, "HardwareInformation.AdapterString"));
            let vendor = read_reg_string(hkey, "ProviderName").unwrap_or_else(|| "Unknown".to_string());
            let driver_ver = read_reg_string(hkey, "DriverVersion").unwrap_or_else(|| "Unknown".to_string());
            let vram = read_reg_u64(hkey, "HardwareInformation.qwMemorySize")
                .or_else(|| read_reg_u64(hkey, "HardwareInformation.MemorySize"))
                .unwrap_or(0);
            let _ = RegCloseKey(hkey);

            if let Some(name) = desc {
                // Skip virtual Microsoft Basic Render / Remote adapters
                let lower = name.to_lowercase();
                if lower.contains("microsoft basic") || lower.contains("remote desktop") {
                    continue;
                }
                let is_nvidia = lower.contains("nvidia") || vendor.to_lowercase().contains("nvidia");
                let is_integrated = lower.contains("intel(r) uhd")
                    || lower.contains("intel(r) hd")
                    || lower.contains("intel(r) iris")
                    || (lower.contains("radeon(tm) graphics") && vram <= 2 * 1024 * 1024 * 1024);
                results.push(GpuInfo {
                    name,
                    vendor,
                    driver_version: driver_ver,
                    dedicated_vram_bytes: vram,
                    is_integrated,
                    vulkan_available: vulkan_ok,
                    cuda_available: cuda_ok && is_nvidia,
                    metal_available: false,
                });
            }
        }
    }

    results
}

#[cfg(target_os = "macos")]
pub fn probe_gpus() -> Vec<GpuInfo> {
    vec![GpuInfo {
        name: "Apple Metal GPU".to_string(),
        vendor: "Apple".to_string(),
        driver_version: "System".to_string(),
        dedicated_vram_bytes: 0,
        is_integrated: true,
        vulkan_available: false,
        cuda_available: false,
        metal_available: true,
    }]
}

#[cfg(not(any(target_os = "windows", target_os = "macos")))]
pub fn probe_gpus() -> Vec<GpuInfo> {
    Vec::new()
}
