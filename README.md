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

## Quick Start (Windows)
1. **Installer:** Run `dist/windows/RAINA-Setup-1.0.0.exe` (installs standalone `RAINA.exe` + local Llama runtime to `%LOCALAPPDATA%\Programs\RAINA` with Desktop & Start Menu shortcuts).
2. **Standalone Binary:** Launch `dist/RAINA/RAINA.exe` directly.
3. **From Source:** Run `setup.bat` → `cargo build --release` → `RAINA.bat`.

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
cargo test --workspace
python -m unittest discover -s tests -v
powershell -File scripts\build-raina-standalone.ps1
powershell -File scripts\build-apk.ps1
```

## Credits
Author: **Arinde Maurice**. Powered locally by `llama.cpp`, `faster-whisper`, Windows SAPI / Piper TTS, and Rust.
