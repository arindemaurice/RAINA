//! RAINA Native Windows Installer - Author: Arinde Maurice
//! Self-contained: embeds the RAINA payload archive, extracts it with the built-in Windows `tar.exe`,
//! creates Desktop + Start Menu shortcuts and an uninstaller. Zero network access.
//!
//! Usage: RAINA-Setup.exe [/S] [/DIR=<path>] [/NOLAUNCH]

use std::fs;
use std::path::PathBuf;
use std::process::Command;

static PAYLOAD: &[u8] = include_bytes!("../payload/RAINA-payload.zip");

#[link(name = "user32")]
extern "system" {
    fn MessageBoxW(hwnd: *mut core::ffi::c_void, text: *const u16, caption: *const u16, flags: u32) -> i32;
}

fn wide(s: &str) -> Vec<u16> {
    s.encode_utf16().chain(std::iter::once(0)).collect()
}

fn msg(text: &str, flags: u32) -> i32 {
    unsafe { MessageBoxW(std::ptr::null_mut(), wide(text).as_ptr(), wide("RAINA Setup - Arinde Maurice").as_ptr(), flags) }
}

fn run_ps(script: &str) -> bool {
    Command::new("powershell")
        .args(["-NoProfile", "-ExecutionPolicy", "Bypass", "-Command", script])
        .status()
        .map(|s| s.success())
        .unwrap_or(false)
}

fn main() {
    let args: Vec<String> = std::env::args().skip(1).collect();
    let silent = args.iter().any(|a| a.eq_ignore_ascii_case("/S"));
    let no_launch = args.iter().any(|a| a.eq_ignore_ascii_case("/NOLAUNCH"));
    let target: PathBuf = args
        .iter()
        .find_map(|a| a.strip_prefix("/DIR=").map(PathBuf::from))
        .unwrap_or_else(|| {
            PathBuf::from(std::env::var("LOCALAPPDATA").unwrap_or_else(|_| "C:\\RAINA".into()))
                .join("Programs")
                .join("RAINA")
        });

    if !silent {
        let ok = msg(
            &format!(
                "Install RAINA v0.5.0 (Local Autonomous AI Robot)\nAuthor: Arinde Maurice\n\nLocation:\n{}\n\n100% local - no cloud AI, no network access.",
                target.display()
            ),
            0x41, // OK/Cancel + info
        );
        if ok != 1 {
            return;
        }
    }

    if let Err(e) = fs::create_dir_all(&target) {
        msg(&format!("Cannot create install folder: {}", e), 0x10);
        std::process::exit(2);
    }

    let tmp_zip = std::env::temp_dir().join(format!("raina_payload_{}.zip", std::process::id()));
    if fs::write(&tmp_zip, PAYLOAD).is_err() {
        msg("Failed to stage payload archive.", 0x10);
        std::process::exit(3);
    }
    let ok = Command::new("tar.exe")
        .arg("-xf")
        .arg(&tmp_zip)
        .arg("-C")
        .arg(&target)
        .status()
        .map(|s| s.success())
        .unwrap_or(false);
    let _ = fs::remove_file(&tmp_zip);
    if !ok {
        msg("Extraction failed (Windows tar.exe required, Windows 10 1803+).", 0x10);
        std::process::exit(4);
    }

    let launcher = target.join("Start-RAINA.vbs");
    let icon = target.join("robot").join("appearance").join("assets").join("raina_icon.ico");
    let uninstall = target.join("Uninstall-RAINA.bat");
    let _ = fs::write(
        &uninstall,
        format!(
            "@echo off\r\nREM RAINA uninstaller - Author: Arinde Maurice\r\ndel \"%USERPROFILE%\\Desktop\\RAINA.lnk\" 2>nul\r\nrmdir /s /q \"%APPDATA%\\Microsoft\\Windows\\Start Menu\\Programs\\RAINA\" 2>nul\r\ndel \"%APPDATA%\\Microsoft\\Windows\\Start Menu\\Programs\\Startup\\RAINA.vbs\" 2>nul\r\nstart \"\" cmd /c \"timeout /t 2 >nul & rmdir /s /q \"{}\"\"\r\n",
            target.display()
        ),
    );

    let ps = format!(
        "$w=New-Object -ComObject WScript.Shell; \
         $sm=Join-Path $env:APPDATA 'Microsoft\\Windows\\Start Menu\\Programs\\RAINA'; New-Item -ItemType Directory -Force $sm | Out-Null; \
         foreach($p in @((Join-Path ([Environment]::GetFolderPath('Desktop')) 'RAINA.lnk'),(Join-Path $sm 'RAINA.lnk'))){{ \
           $s=$w.CreateShortcut($p); $s.TargetPath='wscript.exe'; $s.Arguments='\"{l}\"'; $s.WorkingDirectory='{t}'; \
           if(Test-Path '{i}'){{$s.IconLocation='{i}'}}; $s.Description='RAINA - Local Autonomous AI Robot (Arinde Maurice)'; $s.Save() }}; \
         $u=$w.CreateShortcut((Join-Path $sm 'Uninstall RAINA.lnk')); $u.TargetPath='{u}'; $u.Save()",
        l = launcher.display(),
        t = target.display(),
        i = icon.display(),
        u = uninstall.display()
    );
    let shortcuts = run_ps(&ps);

    if !silent {
        msg(
            &format!(
                "RAINA installed successfully!\n\n{}\nShortcuts created: {}\n\nLeft-click the robot to open Settings.",
                target.display(),
                if shortcuts { "Desktop + Start Menu" } else { "failed (launch Start-RAINA.vbs manually)" }
            ),
            0x40,
        );
    }
    if !no_launch && launcher.is_file() {
        let _ = Command::new("wscript.exe").arg(&launcher).current_dir(&target).spawn();
    }
}
