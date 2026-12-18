<div align="center">

![RAINA hero](docs/images/raina_hero_banner.jpg)

# RAINA — Offline Desktop & Mobile AI Companion + System Agent

**Understand → Reason → Plan → Execute → Observe → Verify → Learn**

![Rust](https://img.shields.io/badge/core-Rust-orange) ![llama.cpp](https://img.shields.io/badge/AI-llama.cpp%20GGUF-blue) ![Release](https://img.shields.io/badge/release-v1.1.0-22d3ee) ![Mode](https://img.shields.io/badge/architecture-Pure%20Standalone-brightgreen) ![Author](https://img.shields.io/badge/author-Arinde%20Maurice-purple)

### Direct Platform Downloads (`v1.1.0` — Pure Standalone Suite)

> **Pure Standalone Strategy:** Right now **Windows, macOS, Linux, Android, and iOS** all operate as **100% independent standalones**. Joining/intersecting devices together is planned for a future release.

[![Windows One-EXE](https://img.shields.io/badge/Windows_10%2F11-One--EXE_(1.1.0)-0078D6?style=for-the-badge&logo=windows&logoColor=white)](https://github.com/arindemaurice/RAINA/releases/download/v1.1.0/RAINA-1.1.0-win-x64.exe)
[![Android](https://img.shields.io/badge/Android_8.0%2B-RAINA--Mobile--1.1.0.apk-3DDC84?style=for-the-badge&logo=android&logoColor=black)](https://github.com/arindemaurice/RAINA/releases/download/v1.1.0/RAINA-Mobile-1.1.0.apk)
[![iOS](https://img.shields.io/badge/iOS_16%2B-RAINA--iOS--1.1.0.ipa-5856D6?style=for-the-badge&logo=apple&logoColor=white)](https://github.com/arindemaurice/RAINA/releases/download/v1.1.0/RAINA-iOS-1.1.0-Unsigned.ipa)
[![macOS](https://img.shields.io/badge/macOS_13%2B-RAINA--1.1.0--macOS.dmg-111111?style=for-the-badge&logo=apple&logoColor=white)](https://github.com/arindemaurice/RAINA/releases/download/v1.1.0/RAINA-1.1.0-macOS.dmg)
[![Linux .deb](https://img.shields.io/badge/Ubuntu%2FDebian-.deb-E95420?style=for-the-badge&logo=ubuntu&logoColor=white)](https://github.com/arindemaurice/RAINA/releases/download/v1.1.0/RAINA_1.1.0_amd64.deb)
[![Linux .rpm](https://img.shields.io/badge/Fedora%2FRHEL-.rpm-294172?style=for-the-badge&logo=fedora&logoColor=white)](https://github.com/arindemaurice/RAINA/releases/download/v1.1.0/RAINA-1.1.0-1.x86_64.rpm)
[![Arch Linux](https://img.shields.io/badge/Arch%2FManjaro-.pkg.tar.zst-1793D1?style=for-the-badge&logo=archlinux&logoColor=white)](https://github.com/arindemaurice/RAINA/releases/download/v1.1.0/RAINA-1.1.0-1-x86_64.pkg.tar.zst)
[![Linux AppImage](https://img.shields.io/badge/Linux_(Universal)-AppImage-FCC624?style=for-the-badge&logo=linux&logoColor=black)](https://github.com/arindemaurice/RAINA/releases/download/v1.1.0/RAINA-1.1.0-Linux-x86_64.AppImage)

*Created and signed by **Arinde Maurice** · [View v1.1.0 Release Assets](https://github.com/arindemaurice/RAINA/releases/tag/v1.1.0) · [All-Distributions Install Guide](docs/DOWNLOAD_AND_INSTALL.md)*

</div>

---

**RAINA** is an intelligent, locally operated AI robot companion and system manager for **Windows 10/11, macOS, Linux, Android, and iOS**. Simply say **"Hello RAINA"** hands-free (even while other apps are in focus)—she wakes automatically with `<2ms` barge-in interruption, maintains **independent isolated profiles and memories for multiple users** (never assuming everyone is Maurice!), learns each person's communication habits and humour style, reasons offline through a warm **local GGUF Llama engine (`llama.cpp`)**, and manages your computer or phone hardware—with **zero cloud AI APIs** and **zero telemetry**.

![Live Poses and States](docs/images/raina_live_poses_and_states.png)

<div align="center">
  <img src="docs/images/raina_desktop_sitting_live.png" alt="RAINA Sitting Calmly on Windows 11 Desktop" width="66%" />
  <img src="docs/images/raina_walking_action_closeup.png" alt="RAINA Walking Autonomously Across Screen with Motion Trails" width="31%" />
</div>

![Formats](docs/images/raina_all_formats_showcase.png)

---

## Applications & Step-by-Step Installation Guide (All Platforms)

| Platform Tag | Application Package(s) | Primary Capabilities |
|---|---|---|
| `Windows 10/11` | [**RAINA-1.1.0-win-x64.exe (One-EXE)**](https://github.com/arindemaurice/RAINA/releases/download/v1.1.0/RAINA-1.1.0-win-x64.exe) · [**OneFile .zip**](https://github.com/arindemaurice/RAINA/releases/download/v1.1.0/RAINA-1.1.0-win-x64-OneFile.zip) · [**Setup.exe**](https://github.com/arindemaurice/RAINA/releases/download/v1.1.0/RAINA-Setup-1.1.0.exe) · [**Portable .zip**](https://github.com/arindemaurice/RAINA/releases/download/v1.1.0/RAINA-Portable-1.1.0-win-x64.zip) | Transparent walking desktop robot, Left-Click=Talk, Right-Click=Settings, Win32 hardware/app/startup manager, warm `llama-server.exe` |
| `macOS 13+` | [**RAINA-1.1.0-macOS.dmg**](https://github.com/arindemaurice/RAINA/releases/download/v1.1.0/RAINA-1.1.0-macOS.dmg) · [**SwiftUI .zip**](https://github.com/arindemaurice/RAINA/releases/download/v1.1.0/RAINA-macOS-SwiftUI-1.1.0.zip) · [Repo `dist/macos/`](dist/macos) | Native Cocoa & SwiftUI standalone robot, Mac trackpad secondary-click Settings, offline `say`/Piper TTS, `LaunchAgents` autostart, `osascript` & `pmset` telemetry |
| `Linux (All Distros)` | [**Ubuntu/Debian `.deb`**](https://github.com/arindemaurice/RAINA/releases/download/v1.1.0/RAINA_1.1.0_amd64.deb) · [**Fedora/RHEL `.rpm`**](https://github.com/arindemaurice/RAINA/releases/download/v1.1.0/RAINA-1.1.0-1.x86_64.rpm) · [**Arch `.pkg.tar.zst`**](https://github.com/arindemaurice/RAINA/releases/download/v1.1.0/RAINA-1.1.0-1-x86_64.pkg.tar.zst) · [**`.AppImage`**](https://github.com/arindemaurice/RAINA/releases/download/v1.1.0/RAINA-1.1.0-Linux-x86_64.AppImage) · [**.run Installer**](dist/linux/RAINA-1.1.0-Linux-x86_64.run) | X11/Wayland desktop robot, `piper`/`spd-say`/`espeak-ng` offline TTS, `/proc` + `/sys` telemetry, `pactl` audio, XDG app launcher |
| `Android 8.0+` | [**RAINA-Mobile-1.1.0.apk**](https://github.com/arindemaurice/RAINA/releases/download/v1.1.0/RAINA-Mobile-1.1.0.apk) · [Repo `dist/android/`](dist/android/RAINA-Mobile-1.1.0.apk) | **Pure Standalone Android AI & Phone Manager**, automatic **Online Open-Source Llama + Voice Pipe** & offline fallback, direct in-place upgrade (`versionCode 8`), **54dp Floating Mini-Icon (`◉ Mini`)** |
| `iOS / iPadOS 16+` | [**RAINA-iOS-1.1.0-Unsigned.ipa**](https://github.com/arindemaurice/RAINA/releases/download/v1.1.0/RAINA-iOS-1.1.0-Unsigned.ipa) · [**RAINA-iOS-Standalone.html**](dist/ios/RAINA-iOS-Standalone.html) | Pure standalone SwiftUI iPhone/iPad & macOS assistant (`SFSpeechRecognizer` + `AVSpeechSynthesizer` + local memories + timers) |

---

### 1. `Windows 10 / 11` — Single-File One-EXE, Setup Installer & Portable Zip
> **Previously installed legacy `RYNA`?** Download and double-click [**Deactivate-And-Delete-RYNA.bat**](https://github.com/arindemaurice/RAINA/raw/main/dist/windows/Deactivate-And-Delete-RYNA.bat) (or run `powershell -ExecutionPolicy Bypass -File scripts\migration\Deactivate-And-Delete-RYNA.ps1`) to stop RYNA, remove its Startup launcher, shortcuts, and registry entries, and wipe all legacy RYNA storage before testing RAINA! *(Note: `RAINA-Setup-1.1.0.exe` also cleans up legacy RYNA automatically during installation.)*

1. **Zero-Install Single-File One-EXE (Recommended):** Download [**RAINA-1.1.0-win-x64.exe**](https://github.com/arindemaurice/RAINA/releases/download/v1.1.0/RAINA-1.1.0-win-x64.exe) (or extract [**RAINA-1.1.0-win-x64-OneFile.zip**](https://github.com/arindemaurice/RAINA/releases/download/v1.1.0/RAINA-1.1.0-win-x64-OneFile.zip)) and double-click to launch immediately.
2. **Full Setup Installer / Portable Zip:** Run [**RAINA-Setup-1.1.0.exe**](https://github.com/arindemaurice/RAINA/releases/download/v1.1.0/RAINA-Setup-1.1.0.exe) (or extract [**RAINA-Portable-1.1.0-win-x64.zip**](https://github.com/arindemaurice/RAINA/releases/download/v1.1.0/RAINA-Portable-1.1.0-win-x64.zip)). No admin rights or external Python/Tcl installation needed.
3. **In-Repo QuickLaunch Zip:** [`dist/windows/RAINA-1.1.0-Windows-QuickLaunch.zip`](dist/windows/RAINA-1.1.0-Windows-QuickLaunch.zip) (~3 MB) includes `Download-RAINA-OneFile-EXE.bat` to pull the standalone One-EXE directly.
4. **Controls:** **Left-click RAINA** to start speaking immediately (supports continuous follow-up & instant barge-in); **Right-click RAINA** to open Settings & System Control.

### 2. `macOS 13+ (Apple Silicon & Intel)` — Cocoa & SwiftUI Desktop Robot
1. Download [**RAINA-1.1.0-macOS.dmg**](https://github.com/arindemaurice/RAINA/releases/download/v1.1.0/RAINA-1.1.0-macOS.dmg) (or [**RAINA-macOS-SwiftUI-1.1.0.zip**](https://github.com/arindemaurice/RAINA/releases/download/v1.1.0/RAINA-macOS-SwiftUI-1.1.0.zip), or clone `dist/macos/` and double-click `Install-RAINA-macOS.command`).
2. Double-click the `.dmg` to mount it, then drag **`RAINA.app`** into **`/Applications`**.
3. If macOS Gatekeeper prompts on first launch, run once in Terminal:
   ```bash
   xattr -cr /Applications/RAINA.app && open /Applications/RAINA.app
   ```
4. Grant **Microphone** permission when prompted. Click RAINA to talk; Two-finger click / `Ctrl+Click` RAINA for Settings.

### 3. `Linux (Ubuntu, Debian, Mint, Fedora, RHEL, Arch, Manjaro, SteamOS)` — Desktop Robot
- **Option A — Debian / Ubuntu / Mint / Pop!_OS (`.deb`):**
  ```bash
  sudo apt install ./RAINA_1.1.0_amd64.deb && raina
  ```
- **Option B — Fedora / RHEL / Rocky / AlmaLinux / openSUSE (`.rpm`):**
  ```bash
  sudo dnf install ./RAINA-1.1.0-1.x86_64.rpm && raina
  ```
- **Option C — Arch Linux / Manjaro / EndeavourOS / SteamOS (`.pkg.tar.zst` / `PKGBUILD`):**
  ```bash
  sudo pacman -U ./RAINA-1.1.0-1-x86_64.pkg.tar.zst && raina
  ```
- **Option D — Universal Portable `.AppImage` (Any Linux Distro):**
  ```bash
  chmod +x RAINA-1.1.0-Linux-x86_64.AppImage && ./RAINA-1.1.0-Linux-x86_64.AppImage
  ```
- **Option E — Offline Self-Extracting `.run` Installer:**
  ```bash
  chmod +x dist/linux/RAINA-1.1.0-Linux-x86_64.run && ./dist/linux/RAINA-1.1.0-Linux-x86_64.run
  ```

### 4. `Android 8.0+` — Pure Standalone Mobile AI & Phone Management System (`v1.1.0`)
1. Download [**RAINA-Mobile-1.1.0.apk**](https://github.com/arindemaurice/RAINA/releases/download/v1.1.0/RAINA-Mobile-1.1.0.apk) (or [`dist/android/RAINA-Mobile-1.1.0.apk`](dist/android/RAINA-Mobile-1.1.0.apk)) and tap to install.
   - **Direct In-Place Update:** Phones that already installed an earlier version (`v1.0.0` / `v0.5.0`) update directly over the existing app (`com.arindemaurice.raina`, `versionCode 8`, identical Arinde Maurice signing key)—all memories, profiles, and settings are preserved!
2. **Automatic Online/Offline Dual Pipeline (Mobile Exception):**
   - **When Online (Wi-Fi or Mobile Data):** Automatically switches voice recognition to the high-accuracy **online audio pipe** and routes reasoning through the multi-tier **Open-Source Llama client** (`127.0.0.1` local Llama → optional custom endpoint → zero-config open-source relay → live open knowledge synthesis).
   - **When Offline:** Seamlessly switches back to on-device voice and the expanded standalone brain (coding, science, unit converter, notes, memories, timers, apps, anti-repetition ring buffer—never loops or repeats canned intros!).
3. **In-App Updates (`⬇`) & Floating Mini-Icon (`◉ Mini`):**
   - Tap **`⬇`** anytime to check GitHub Releases and install updates in place.
   - Tap **`◉ Mini`** to shrink RAINA into a small `54dp` draggable floating icon over any phone app.

### 5. `iOS 16+ & macOS 13+` — Pure Standalone Multiplatform SwiftUI & Web App
- **Option A — Native SwiftUI (`.ipa` for iPhone/iPad & `RAINA_macOS` for Mac):** Works cleanly on **both iOS and macOS** as pure standalones (`apps/ios_companion/project.yml`) with online/offline adaptive Open-Source Llama + Voice Pipe switching.
- **Option B — Instant No-Install Standalone File:** Open [`dist/ios/RAINA-iOS-Standalone.html`](dist/ios/RAINA-iOS-Standalone.html) in Safari or Chrome on iOS or macOS (tap **Share → Add to Home Screen** on iPhone).

---

## Core Highlights
- **Hands-Free Always-On Local `"Hello RAINA"` Wake Word:** Lightweight offline acoustic wake-word monitor stays ready in the background even when other windows have focus—just say **"Hello RAINA"** (or *"Hello RAINA, what time is it?"*) with zero clicks or shortcuts required!
- **Independent Multi-User Profiles & Zero Memory Leakage:** RAINA never assumes everyone using her is Maurice. Say *"Hi, I'm Sarah"* or *"Switch user to Maurice"* (or use Right-Click Settings) to create/switch strictly isolated per-user memories, conversation histories, and reminders, and say *"Correction: …"* anytime to update what she learned.
- **Adaptive Communication Learning & Spontaneous Personality:** Gradually adapts to each person's humour appetite, casual vs professional tone, concise vs detailed preference, interests, and expressions—reacting naturally and dropping an occasional witty remark or joke when fitting without overdoing it.
- **Ultra-Low Latency Audio & `<2ms` Instant Barge-In:** Shared `16 kHz` persistent audio ring buffer (`30ms` frames + `2.25s` pre-roll), `85 Hz` high-pass rumble filter, adaptive noise/echo suppression, and instant speech interruption that captures your interrupting words seamlessly.
- **8 Conversational Response Styles (Auto-Selected by Objective or Manually Chosen):**
  1. **Natural Conversation** · 2. **Teaching Mode** · 3. **Technical Mode** · 4. **Professional Mode** · 5. **Task Execution Mode** · 6. **Learning Mode** · 7. **Creative Mode** · 8. **Brief Mode**
- **7 Expressive Visual Robot States & Autonomous Desktop Behaviours:** Smooth 30 FPS sitting, autonomous desktop walking with cyan motion trails, app-launch dashing, night sleep, and `Idle`, `Listening`, `Thinking`, `Speaking`, `Executing`, `Interrupted`, and `Error` states across **all 7 RAINA 3D & Vector robot avatars**.
- **Documented Engineering Repairs & CI Action Plan:** Full root-cause log and automated GitHub Actions verification matrix in [docs/KNOWN_PROBLEMS_AND_ACTION_ITEMS.md](docs/KNOWN_PROBLEMS_AND_ACTION_ITEMS.md).

## Architecture
![Architecture](docs/images/raina_architecture_visual.jpg)

| Crate / Folder | Role |
|---|---|
| `hardware/` | Real OS CPU/RAM/GPU/disk/network/peripheral probes |
| `ai/` | GGUF parser, model manager, hardware-aware profiles, `llama.cpp` streaming |
| `core/` | Autonomous agent engine, planner, permissions, post-step verification, recovery |
| `voice/` | Audio capture, VAD, wake word, offline STT, TTS, `<15ms` barge-in |
| `robot/` | 7 RAINA chassis formats, 7-zone custom colors, `.rainapkg` profiles |
| `platform/` | Capability matrix, offline BM25 RAG, file intelligence, OS discovery, learning cache |
| `apps/desktop_companion/` | Cross-platform desktop robot (Windows, macOS, Linux), warm `llama-server` bridge, UDP `8767` Wi-Fi beacon |
| `apps/android_companion/` | Standalone Android Phone Management System + `54dp` Floating Mini-Icon + On-Demand PC Link (`RAINA-Mobile-1.0.0.apk`) |
| `apps/ios_companion/` | Standalone offline SwiftUI iOS app (`RAINA-iOS-1.0.0-Unsigned.ipa` + `RAINA-iOS-Standalone.html`) |

See [INSTALLATION.md](INSTALLATION.md), [PLATFORM_COMPATIBILITY.md](PLATFORM_COMPATIBILITY.md), [ARCHITECTURE.md](ARCHITECTURE.md), [SECURITY.md](SECURITY.md), [OFFLINE_MODE.md](OFFLINE_MODE.md), [CUSTOMISATION.md](CUSTOMISATION.md), [VOICE_SYSTEM.md](VOICE_SYSTEM.md), [AUTOMATION.md](AUTOMATION.md), [BUILD_GUIDE.md](BUILD_GUIDE.md), [DEVELOPMENT_WORKFLOW.md](DEVELOPMENT_WORKFLOW.md), [CHANGELOG.md](CHANGELOG.md), and [ROADMAP.md](ROADMAP.md).

## Build & Acceptance Verification
```powershell
cargo test --workspace
python -m unittest discover -s tests -v
powershell -NoProfile -ExecutionPolicy Bypass -File scripts\build-raina-standalone.ps1
powershell -NoProfile -ExecutionPolicy Bypass -File scripts\build-apk.ps1
python scripts\package-macos-linux-bundles.py
```

## Standalone Tcl/Tk 8.6.15 Runtime Packaging Notes (Windows)
- `packaging/pyi_rth_tcltk.py` and `ensure_tcltk_runtime()` in `apps/desktop_companion/runtime_paths.py` validate physical `init.tcl` and `tk.tcl` paths across `sys._MEIPASS`, `<exe_dir>/_internal`, and `<exe_dir>/lib/tcl8.6` prior to importing `tkinter`, overriding broken external `TCL_LIBRARY`/`TK_LIBRARY` variables automatically.
- Startup diagnostics are logged to `%LOCALAPPDATA%\Programs\RAINA\database\last_launch.log`.

## Credits
Author: **Arinde Maurice**. Powered locally by `llama.cpp`, `faster-whisper`, native OS / Piper TTS, and Rust.
