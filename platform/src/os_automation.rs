//! Stage 6 OS Software, Services & Browser Automation (`platform/os_automation`).
//! Author: Arinde Maurice

use std::process::Command;

#[derive(Debug, Clone)]
pub struct OsServiceRecord {
    pub name: String,
    pub state: String,
}

/// Discovers installed Windows applications from the Uninstall Registry hives.
#[cfg(target_os = "windows")]
pub fn discover_installed_applications(max_items: usize) -> Vec<String> {
    type Hkey = *mut core::ffi::c_void;
    const HKEY_LOCAL_MACHINE: Hkey = 0x8000_0002usize as Hkey;
    const HKEY_CURRENT_USER: Hkey = 0x8000_0001usize as Hkey;
    const KEY_READ: u32 = 0x20019;
    const REG_SZ: u32 = 1;

    #[link(name = "advapi32")]
    extern "system" {
        fn RegOpenKeyExW(h_key: Hkey, lp_sub_key: *const u16, ul_options: u32, sam_desired: u32, phk_result: *mut Hkey) -> i32;
        fn RegEnumKeyExW(
            h_key: Hkey,
            dw_index: u32,
            lp_name: *mut u16,
            lpcch_name: *mut u32,
            lp_reserved: *const u32,
            lp_class: *mut u16,
            lpcch_class: *mut u32,
            lpft_last_write_time: *mut u64,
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

    fn wide(s: &str) -> Vec<u16> {
        let mut v: Vec<u16> = s.encode_utf16().collect();
        v.push(0);
        v
    }

    let mut apps = Vec::new();
    let paths = [
        (HKEY_LOCAL_MACHINE, "SOFTWARE\\Microsoft\\Windows\\CurrentVersion\\Uninstall"),
        (HKEY_CURRENT_USER, "SOFTWARE\\Microsoft\\Windows\\CurrentVersion\\Uninstall"),
    ];
    let display_w = wide("DisplayName");

    for (hive, base) in paths {
        let base_w = wide(base);
        unsafe {
            let mut h_base: Hkey = std::ptr::null_mut();
            if RegOpenKeyExW(hive, base_w.as_ptr(), 0, KEY_READ, &mut h_base) != 0 {
                continue;
            }
            let mut idx = 0u32;
            while apps.len() < max_items {
                let mut sub_buf = [0u16; 260];
                let mut sub_len = sub_buf.len() as u32;
                if RegEnumKeyExW(
                    h_base,
                    idx,
                    sub_buf.as_mut_ptr(),
                    &mut sub_len,
                    std::ptr::null(),
                    std::ptr::null_mut(),
                    std::ptr::null_mut(),
                    std::ptr::null_mut(),
                ) != 0
                {
                    break;
                }
                idx += 1;
                let sub_name = String::from_utf16_lossy(&sub_buf[..sub_len as usize]);
                let full_sub = wide(&format!("{}\\{}", base, sub_name));
                let mut h_item: Hkey = std::ptr::null_mut();
                if RegOpenKeyExW(hive, full_sub.as_ptr(), 0, KEY_READ, &mut h_item) == 0 {
                    let mut rtype = 0u32;
                    let mut dsize = 0u32;
                    if RegQueryValueExW(h_item, display_w.as_ptr(), std::ptr::null(), &mut rtype, std::ptr::null_mut(), &mut dsize) == 0
                        && rtype == REG_SZ
                        && dsize > 2
                    {
                        let mut dbuf = vec![0u8; dsize as usize];
                        if RegQueryValueExW(h_item, display_w.as_ptr(), std::ptr::null(), &mut rtype, dbuf.as_mut_ptr(), &mut dsize) == 0 {
                            let u16s = std::slice::from_raw_parts(dbuf.as_ptr() as *const u16, (dsize as usize) / 2);
                            let title = String::from_utf16_lossy(u16s).trim_matches(char::from(0)).trim().to_string();
                            if !title.is_empty() && !apps.contains(&title) {
                                apps.push(title);
                            }
                        }
                    }
                    let _ = RegCloseKey(h_item);
                }
            }
            let _ = RegCloseKey(h_base);
        }
    }
    apps.sort();
    apps
}

#[cfg(not(target_os = "windows"))]
pub fn discover_installed_applications(_max_items: usize) -> Vec<String> {
    Vec::new()
}

/// Inspects Windows system services via `sc query state= all` (read-only).
pub fn inspect_os_services(limit: usize) -> Vec<OsServiceRecord> {
    let mut out = Vec::new();
    #[cfg(target_os = "windows")]
    {
        if let Ok(res) = Command::new("sc").args(["query", "type=", "service"]).output() {
            let txt = String::from_utf8_lossy(&res.stdout);
            let mut cur_name = String::new();
            for ln in txt.lines() {
                let t = ln.trim();
                if let Some(rest) = t.strip_prefix("SERVICE_NAME:") {
                    cur_name = rest.trim().to_string();
                } else if let Some(rest) = t.strip_prefix("STATE") {
                    if !cur_name.is_empty() {
                        let st = rest.split_whitespace().last().unwrap_or("UNKNOWN").to_string();
                        out.push(OsServiceRecord {
                            name: cur_name.clone(),
                            state: st,
                        });
                        cur_name.clear();
                        if out.len() >= limit {
                            break;
                        }
                    }
                }
            }
        }
    }
    #[cfg(not(target_os = "windows"))]
    let _ = limit;
    out
}
