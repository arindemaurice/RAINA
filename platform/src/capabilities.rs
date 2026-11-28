//! Runtime Cross-Platform Capability Matrix for Windows, macOS, Linux, Android & iOS (Stages 6–8).
//! Author: Arinde Maurice
//!
//! Enforces Section 12: discover platform capabilities & sandbox restrictions honestly at runtime.

#[derive(Debug, Clone)]
pub struct RuntimePlatformDescriptor {
    pub os: &'static str,
    pub arch: &'static str,
    pub display_protocol: String,
    pub supports_desktop_floating_robot: bool,
    pub supports_unrestricted_process_control: bool,
    pub supports_native_privilege_elevation: bool,
    pub supports_background_daemon: bool,
    pub sandbox_constraints: Vec<String>,
}

impl RuntimePlatformDescriptor {
    pub fn detect() -> Self {
        let os = std::env::consts::OS;
        let arch = std::env::consts::ARCH;

        match os {
            "windows" => Self {
                os,
                arch,
                display_protocol: "Win32_DWM".into(),
                supports_desktop_floating_robot: true,
                supports_unrestricted_process_control: true,
                supports_native_privilege_elevation: true, // UAC ShellExecuteW("runas")
                supports_background_daemon: true,
                sandbox_constraints: vec![
                    "Administrator operations prompt Windows UAC legitimately.".into(),
                ],
            },
            "macos" => Self {
                os,
                arch,
                display_protocol: "Quartz_AppKit".into(),
                supports_desktop_floating_robot: true,
                supports_unrestricted_process_control: true,
                supports_native_privilege_elevation: true,
                supports_background_daemon: true,
                sandbox_constraints: vec![
                    "Requires macOS TCC Accessibility, Microphone, and Screen Recording user grants.".into(),
                ],
            },
            "linux" => {
                let session = std::env::var("XDG_SESSION_TYPE").unwrap_or_else(|_| "x11".into());
                let is_wayland = session.eq_ignore_ascii_case("wayland");
                let mut constraints = vec!["Privileged actions use Polkit / sudo.".into()];
                if is_wayland {
                    constraints.push(
                        "Wayland compositor restricts global window positioning and synthetic input injection.".into(),
                    );
                }
                Self {
                    os,
                    arch,
                    display_protocol: session,
                    supports_desktop_floating_robot: true,
                    supports_unrestricted_process_control: true,
                    supports_native_privilege_elevation: true,
                    supports_background_daemon: true,
                    sandbox_constraints: constraints,
                }
            }
            "android" => Self {
                os,
                arch,
                display_protocol: "Android_SurfaceFlinger".into(),
                supports_desktop_floating_robot: false,
                supports_unrestricted_process_control: false,
                supports_native_privilege_elevation: false,
                supports_background_daemon: true, // ForegroundService with microphone type
                sandbox_constraints: vec![
                    "Android app sandbox isolates other apps' private storage and processes.".into(),
                    "Background voice requires Android ForegroundService notification.".into(),
                ],
            },
            "ios" => Self {
                os,
                arch,
                display_protocol: "iOS_Metal_UIKit".into(),
                supports_desktop_floating_robot: false,
                supports_unrestricted_process_control: false,
                supports_native_privilege_elevation: false,
                supports_background_daemon: false,
                sandbox_constraints: vec![
                    "iOS strict app sandbox prohibits cross-app process management and arbitrary filesystem access.".into(),
                    "Background execution is limited by iOS audio/task lifecycle rules.".into(),
                ],
            },
            _ => Self {
                os,
                arch,
                display_protocol: "unknown".into(),
                supports_desktop_floating_robot: false,
                supports_unrestricted_process_control: false,
                supports_native_privilege_elevation: false,
                supports_background_daemon: false,
                sandbox_constraints: vec!["Unrecognised target platform.".into()],
            },
        }
    }
}
