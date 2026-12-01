<div align="center">

![RAINA hero](docs/images/raina_hero_banner.jpg)

# RAINA — Offline Desktop AI Companion & Computer Agent

**Understand → Reason → Plan → Execute → Observe → Verify → Learn**

![Rust](https://img.shields.io/badge/core-Rust-orange) ![llama.cpp](https://img.shields.io/badge/AI-llama.cpp%20GGUF-blue) ![Offline](https://img.shields.io/badge/mode-100%25%20offline-brightgreen) ![No Cloud](https://img.shields.io/badge/cloud%20AI%20APIs-none-red) ![Platform](https://img.shields.io/badge/built%20on-Windows-0078D6) ![Author](https://img.shields.io/badge/author-Arinde%20Maurice-purple)

*Created and signed by **Arinde Maurice***

</div>

**RAINA** is an intelligent, locally operated desktop AI robot companion that converses naturally by voice, reasons offline through a warm **local GGUF Llama engine (`llama.cpp`)**, teaches concepts step by step, assists with programming and troubleshooting, remembers user context locally, and manages your Windows computer. No cloud AI APIs, no external keys, and zero telemetry.

## Highlights
- **Left-Click Robot → Speak / Talk Immediately:** Activates RAINA's microphone right away, supports continuous multi-turn voice conversation without repeated clicking, and allows instant **barge-in interruption** and topic redirection while speaking.
- **Right-Click Robot → Settings & System Control Panel:** Opens full configuration for Voice, Speed/Pitch, **8 Response Styles**, Microphone & Speaker selection, Wake Word, AI Engine & Local GGUF Models, Local Memory Management, Desktop Permissions, Startup, Hardware Monitoring, Appearance, and System Diagnostics (without activating the microphone).
- **8 Conversational Response Styles (Auto-Selected by Objective or Manually Chosen):**
  1. **Natural Conversation** · 2. **Teaching Mode** · 3. **Technical Mode** · 4. **Professional Mode** · 5. **Task Execution Mode** · 6. **Learning Mode** · 7. **Creative Mode** · 8. **Brief Mode**
- **7 Expressive Visual Robot States:** Smoothly animated `Idle`, `Listening` (sonar rings + live mic meter), `Thinking`, `Speaking`, `Executing` (rotating task-execution arcs), `Interrupted`, and `Error` states across **all 7 RAINA 3D & Vector robot avatars** (`raina_classic`, `astra_hover_pod`, `aero_bipedal`, `cyber_analyst`, and 3 custom-color Vector Skins).
- **Desktop & Hardware Management:** App launching/closing, local file management & search, CPU/RAM/disk/power/LAN monitoring, running processes, startup app inspection, dev-environment launching, authorized terminal commands, offline WinRT screen OCR, and two-step safe power control.

![Formats](docs/images/raina_all_formats_showcase.png)

## Quick Start (Windows, macOS, Linux, Android & iOS)
- **Windows 10 / 11:** Run `dist/windows/RAINA-Setup-1.0.0.exe` (or portable `dist/RAINA/RAINA.exe`).
- **macOS (Apple Silicon & Intel):** Open `dist/macos/RAINA-1.0.0-macOS.dmg` (or `dist/macos/RAINA-1.0.0-macOS-Universal.zip` / `dist/macos/RAINA.app`), drag `RAINA.app` to `/Applications`, or double-click `Install-RAINA-macOS.command`. Native Mach-O `.dmg` builds are also published automatically on **GitHub Releases (`v1.0.0`)**.
- **Linux (Ubuntu / Debian / Fedora / Arch):**
  - **Debian / Ubuntu (`.deb`):** `sudo apt install ./dist/linux/RAINA_1.0.0_amd64.deb`
  - **Self-Extracting Installer (`.run`):** `chmod +x dist/linux/RAINA-1.0.0-Linux-x86_64.run && ./dist/linux/RAINA-1.0.0-Linux-x86_64.run`
  - **Portable AppImage / Tarball:** `RAINA-1.0.0-Linux-x86_64.AppImage` (published on GitHub Releases) or `dist/linux/RAINA-1.0.0-Linux-Portable.tar.gz`.
- **Android (Standalone + Shared-Wi-Fi Sync):** Install `dist/android/RAINA-Mobile-1.0.0.apk`.
- **iOS (Standalone + Shared-Wi-Fi Sync):** Install `RAINA-iOS-1.0.0-Unsigned.ipa` from GitHub Actions (`apps/ios_companion/`) or open `dist/ios/RAINA-iOS-Standalone.html` in Safari → **Add to Home Screen**.

## Architecture
![Architecture](docs/images/raina_architecture_visual.jpg)

| Crate / Folder | Role |
|---|---|
| `hardware/` | Real Win32 CPU/RAM/GPU/disk/network/peripheral probes |
| `ai/` | GGUF parser, model manager, hardware-aware profiles, `llama.cpp` streaming |
| `core/` | Autonomous agent engine, planner, permissions, post-step verification, recovery |
| `voice/` | Audio capture, VAD, wake word, offline STT, TTS, `<15ms` barge-in |
| `robot/` | 7 RAINA chassis formats, 7-zone custom colors, `.rainapkg` profiles |
| `platform/` | Capability matrix, offline BM25 RAG, file intelligence, OS discovery, learning cache |
| `apps/desktop_companion/` | Interactive Windows desktop robot, warm `llama-server` bridge, UDP `8767` Wi-Fi beacon, 8 styles & Settings |
| `apps/android_companion/` | Standalone offline Android app + automatic shared-Wi-Fi sync (`dist/android/RAINA-Mobile-1.0.0.apk`) |
| `apps/ios_companion/` | Standalone offline SwiftUI iOS app (`.ipa` via GitHub Actions + instant offline `dist/ios/RAINA-iOS-Standalone.html`) |

See [ARCHITECTURE.md](ARCHITECTURE.md), [SECURITY.md](SECURITY.md), [INSTALLATION.md](INSTALLATION.md), [OFFLINE_MODE.md](OFFLINE_MODE.md), [PLATFORM_COMPATIBILITY.md](PLATFORM_COMPATIBILITY.md), [CUSTOMISATION.md](CUSTOMISATION.md), [VOICE_SYSTEM.md](VOICE_SYSTEM.md), [AUTOMATION.md](AUTOMATION.md), [BUILD_GUIDE.md](BUILD_GUIDE.md), [DEVELOPMENT_WORKFLOW.md](DEVELOPMENT_WORKFLOW.md), [CHANGELOG.md](CHANGELOG.md), and [ROADMAP.md](ROADMAP.md).

## Build & Acceptance Verification
```powershell
# 1. Run full Rust + Python acceptance & Tcl/Tk runtime resolver tests
cargo test --workspace
python -m unittest discover -s tests -v

# 2. Build standalone Windows application (bundles Python 3.13 + Tcl/Tk 8.6.15 + llama.cpp + STT)
powershell -NoProfile -ExecutionPolicy Bypass -File scripts\build-raina-standalone.ps1

# 3. Compile Inno Setup Windows installer & sign release artifacts
& "$env:LOCALAPPDATA\Programs\Inno Setup 6\ISCC.exe" packaging\raina_installer.iss
powershell -NoProfile -ExecutionPolicy Bypass -File scripts\certs\sign-artifacts.ps1 -ArtifactDirectory dist\windows

# 4. Build standalone Android APK
powershell -NoProfile -ExecutionPolicy Bypass -File scripts\build-apk.ps1
```

## Windows Installation Instructions
1. **Recommended Installer (`RAINA-Setup-1.0.0.exe` / `RYNA-Setup-1.0.0.exe`):**
   - Run `dist\windows\RAINA-Setup-1.0.0.exe` (no administrator privileges or separate Python/Tcl installation required).
   - Installs self-contained binaries, Tcl/Tk 8.6.15 libraries, avatars, and local AI runtimes into `%LOCALAPPDATA%\Programs\RAINA` (or `%LOCALAPPDATA%\RYNA` for legacy RYNA installs) while preserving existing SQLite databases (`database\raina.db` / `data\ryna.db`) and user memories.
2. **Portable Standalone Folder:**
   - Launch `dist\RAINA\RAINA.exe` directly from File Explorer, a Desktop/Start Menu shortcut, or PowerShell from any working directory.

## Standalone Tcl/Tk 8.6.15 Runtime Packaging & Startup Repair
### Confirmed Root Cause of `Can't find a usable init.tcl`
- In legacy `%LOCALAPPDATA%\RYNA` builds (launched at boot by `Startup\RYNA.vbs`), `_internal\` contained `tcl86t.dll`, `tk86t.dll`, and `_tkinter.pyd` without `_tcl_data\init.tcl` or `lib\tcl8.6\init.tcl` (and `build_installer.ps1` regenerated `.spec` via CLI flags without a custom Tcl/Tk runtime hook or Python 3.13 Tcl verification).
- When `TCL_LIBRARY` was unset or unverified, `tcl86t.dll` fell back to its compiled-in C relative paths (`<app_dir>/lib/tcl8.6`, `<parent>/lib/tcl8.6`, `<parent>/tcl8.6.15/library`) and aborted before Tkinter could initialize the desktop robot window.

### Permanent Packaging & Runtime Changes
- **Files Modified / Added:**
  - `packaging/pyi_rth_tcltk.py` — Early PyInstaller bootloader runtime hook that locates and verifies physical `init.tcl` and `tk.tcl` files across `sys._MEIPASS`, `<exe_dir>/_internal`, and `<exe_dir>/lib/tcl8.6`, overrides stale/broken `TCL_LIBRARY`/`TK_LIBRARY` environment variables, sets `TCLLIBPATH`, and registers bundled DLL directories via `os.add_dll_directory`.
  - `apps/desktop_companion/runtime_paths.py` & `apps/desktop_companion/main.py` (and `app/desktop/tcltk_runtime.py` & `ai/orchestration/main.py` in RYNA) — Pre-Tkinter `ensure_tcltk_runtime()` resolver executed before any `tkinter` or `PIL.ImageTk` import, independent of current working directory or system Python.
  - `RAINA.spec` & `scripts/build-raina-standalone.ps1` (and `RYNA.spec` & `scripts/build_installer.ps1`) — Eliminated hardcoded user paths (`SPECPATH` + `sys.base_prefix`), enforced build-time verification of `init.tcl`/`tk.tcl`, excluded `tcl86t.dll`/`tk86t.dll`/`_tkinter.pyd` from UPX, and bundled Tcl/Tk 8.6.15 into **both** `_internal/_tcl_data` + `_tk_data` and canonical `lib/tcl8.6` + `lib/tk8.6`.

### Troubleshooting
- **Startup Logs:** Check `%LOCALAPPDATA%\Programs\RAINA\database\last_launch.log` (or `%LOCALAPPDATA%\RYNA\logs\ryna.log`), which records the resolved `root`, `TCL_LIBRARY`, and `TK_LIBRARY` on every launch.
- **Stale System `TCL_LIBRARY` / `TK_LIBRARY` Variables:** No manual environment variable cleanup is needed—the packaged runtime automatically ignores broken external `TCL_LIBRARY`/`TK_LIBRARY` values and binds to its verified bundled Tcl/Tk 8.6.15 scripts.
- **Re-verifying Bundled Tcl/Tk Assets:** Confirm `_internal\_tcl_data\init.tcl`, `_internal\_tk_data\tk.tcl`, `lib\tcl8.6\init.tcl`, and `lib\tk8.6\tk.tcl` exist beside the executable; re-run `scripts\build-raina-standalone.ps1` if an antivirus or manual cleanup ever removes files from `_internal`.

## Credits
Author: **Arinde Maurice**. Powered locally by `llama.cpp`, `faster-whisper`, Windows SAPI / Piper TTS, and Rust.
