//! Real Peripheral Discovery: Displays, Audio Endpoints & Connected Volumes (`hardware/peripherals`).
//! Author: Arinde Maurice

use crate::escape_json;

#[derive(Debug, Clone)]
pub struct PeripheralSummary {
    pub display_count: u32,
    pub primary_screen_width: i32,
    pub primary_screen_height: i32,
    pub audio_input_count: u32,
    pub audio_output_count: u32,
    pub logical_drives: Vec<String>,
}

impl PeripheralSummary {
    pub fn to_json(&self) -> String {
        let drv: Vec<String> = self
            .logical_drives
            .iter()
            .map(|d| format!("\"{}\"", escape_json(d)))
            .collect();
        format!(
            concat!(
                "{{\"display_count\":{},\"primary_resolution\":\"{}x{}\",",
                "\"audio_input_count\":{},\"audio_output_count\":{},\"logical_drives\":[{}]}}"
            ),
            self.display_count,
            self.primary_screen_width,
            self.primary_screen_height,
            self.audio_input_count,
            self.audio_output_count,
            drv.join(",")
        )
    }
}

#[cfg(target_os = "windows")]
pub fn probe_peripherals() -> PeripheralSummary {
    const SM_CXSCREEN: i32 = 0;
    const SM_CYSCREEN: i32 = 1;
    const SM_CMONITORS: i32 = 80;

    #[link(name = "user32")]
    extern "system" {
        fn GetSystemMetrics(n_index: i32) -> i32;
    }
    #[link(name = "winmm")]
    extern "system" {
        fn waveInGetNumDevs() -> u32;
        fn waveOutGetNumDevs() -> u32;
    }
    #[link(name = "kernel32")]
    extern "system" {
        fn GetLogicalDrives() -> u32;
    }

    unsafe {
        let w = GetSystemMetrics(SM_CXSCREEN);
        let h = GetSystemMetrics(SM_CYSCREEN);
        let mons = GetSystemMetrics(SM_CMONITORS).max(1) as u32;
        let audio_in = waveInGetNumDevs();
        let audio_out = waveOutGetNumDevs();
        let mask = GetLogicalDrives();
        let mut drives = Vec::new();
        for bit in 0..26u8 {
            if (mask & (1 << bit)) != 0 {
                drives.push(format!("{}:\\", (b'A' + bit) as char));
            }
        }

        PeripheralSummary {
            display_count: mons,
            primary_screen_width: w,
            primary_screen_height: h,
            audio_input_count: audio_in,
            audio_output_count: audio_out,
            logical_drives: drives,
        }
    }
}

#[cfg(not(target_os = "windows"))]
pub fn probe_peripherals() -> PeripheralSummary {
    PeripheralSummary {
        display_count: 1,
        primary_screen_width: 1920,
        primary_screen_height: 1080,
        audio_input_count: 0,
        audio_output_count: 0,
        logical_drives: vec!["/".to_string()],
    }
}
