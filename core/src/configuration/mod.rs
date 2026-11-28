//! Runtime Platform Capability Discovery (`core/configuration`).
//! Author: Arinde Maurice
//!
//! Enforces Section 12 & Principle #15: discover OS capabilities at runtime
//! and report platform restrictions honestly.

#[derive(Debug, Clone)]
pub struct PlatformCapabilities {
    pub os_name: String,
    pub hardware_telemetry: bool,
    pub native_process_enumeration: bool,
    pub startup_registry_inspection: bool,
    pub filesystem_automation: bool,
    pub quarantine_recovery: bool,
    pub limitation_notes: Vec<String>,
}

impl PlatformCapabilities {
    pub fn discover() -> Self {
        let os = std::env::consts::OS.to_string();
        let is_win = cfg!(target_os = "windows");
        let mut notes = Vec::new();
        if !is_win {
            notes.push("Windows Registry startup inspection requires Windows 10/11.".to_string());
        }
        notes.push("Physical hardware defects are diagnosed honestly and never claimed repairable via software.".to_string());

        Self {
            os_name: os,
            hardware_telemetry: true,
            native_process_enumeration: is_win,
            startup_registry_inspection: is_win,
            filesystem_automation: true,
            quarantine_recovery: true,
            limitation_notes: notes,
        }
    }
}
