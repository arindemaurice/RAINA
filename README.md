<div align="center">

![RAINA hero](docs/images/raina_hero_banner.jpg)

# RAINA — Local Autonomous AI Robot & Computer Agent

**Understand → Reason → Plan → Execute → Observe → Verify → Learn**

![Rust](https://img.shields.io/badge/core-Rust-orange) ![llama.cpp](https://img.shields.io/badge/AI-llama.cpp%20GGUF-blue) ![Offline](https://img.shields.io/badge/mode-100%25%20offline-brightgreen) ![No Cloud](https://img.shields.io/badge/cloud%20AI%20APIs-none-red) ![Platform](https://img.shields.io/badge/built%20on-Windows-0078D6) ![Author](https://img.shields.io/badge/author-Arinde%20Maurice-purple)

*Created and signed by **Arinde Maurice***

</div>

RAINA is an animated desktop robot that listens, reasons with a **local GGUF model through llama.cpp**, and actually performs authorised tasks on your computer — then **verifies the real system state** before claiming success. No cloud AI, no API keys, no telemetry.

## Highlights
- **Left-click the robot → Settings panel** (monitor, voice studio, colors, models, effort slider).
- **7 robot formats**: the original RYNA, the 3 vector robots, and **your 3 original RAINA images as real animated photo-robots** (Photo Hover-Pod / Bipedal / Analyst) with **16.7M-color multi-zone custom colors**, materials, accessories, floating/docked modes, `.rainapkg` profile export/import (SHA-256 tamper check).
- **Offline voice**: Whisper STT, Piper/Windows TTS, VAD, wake word, pitch/speed/volume/personality, live preview, **instant barge-in** (`waveOutReset` <2 ms).
- **Autonomous agent** (Rust): 13 persistent task states, Green/Amber/Red permissions, post-execution verification, rollback, crash-safe recovery, live task redirection.
- **Reference-inspired extras**: Effort slider *Faster/Balanced/Deep Genius* and *Scan PC & Benchmark* (Oddvark), offline BM25 document RAG and smart file search (DARIA, VCM_AI), learned-shortcut cache (GriffinX), sentence-streaming voice (Local-AI-Companion, MelnikAIte), LAN phone companion and screen OCR (RYNA).

![Formats](docs/images/raina_all_formats_showcase.png)

## Quick start (Windows)
**Option A – Installer:** run `dist/windows/RAINA-Setup-0.5.0-win-x64.exe` (installs to `%LOCALAPPDATA%\Programs\RAINA`, Desktop + Start Menu shortcuts).
**Option B – Portable:** unzip `RAINA-Portable-0.5.0-win-x64.zip`, run `setup.bat`, then `RAINA.bat`.
**Option C – From source:** `setup.bat` → `cargo build --release` → `RAINA.bat`.

Requirements: Windows 10/11, Python 3.10+ (UI), Pillow. Optional: `sounddevice`, `faster-whisper` for voice. A GGUF model in `models/installed/` (setup fetches a small starter model once).

Try saying/typing: *"Diagnose my computer"*, *"Check network"*, *"Find duplicates in C:\Users\me\Downloads"*, *"Organise folder …"*, *"Create project demo"*, *"Stop"*.

## Architecture
![Architecture](docs/images/raina_architecture_visual.jpg)

| Crate / folder | Role |
|---|---|
| `hardware/` | Real CPU/RAM/GPU/disk/network/peripheral probes (Win32) |
| `ai/` | GGUF parser, model manager, hardware-aware profiles, llama.cpp streaming, GBNF tool calls |
| `core/` | Autonomous agent engine, planner, permissions, verification, recovery |
| `voice/` | Capture, VAD, wake word, STT, TTS, barge-in |
| `robot/` | Appearance model, profiles `.rainapkg` |
| `platform/` | Capability matrix, offline RAG, duplicate/large-file intelligence, OS discovery, learning cache |
| `apps/desktop_companion/` | Live Windows robot + settings panel (Python/Tk) |
| `apps/flutter_app/` | Flutter cross-platform UI source |
| `installer/` | Native Rust Windows installer |

See [ARCHITECTURE.md](ARCHITECTURE.md), [SECURITY.md](SECURITY.md), [INSTALLATION.md](INSTALLATION.md), [OFFLINE_MODE.md](OFFLINE_MODE.md), [PLATFORM_COMPATIBILITY.md](PLATFORM_COMPATIBILITY.md), [CUSTOMISATION.md](CUSTOMISATION.md), [VOICE_SYSTEM.md](VOICE_SYSTEM.md), [AUTOMATION.md](AUTOMATION.md), [BUILD_GUIDE.md](BUILD_GUIDE.md), [DEVELOPMENT_WORKFLOW.md](DEVELOPMENT_WORKFLOW.md), [CHANGELOG.md](CHANGELOG.md), [ROADMAP.md](ROADMAP.md). GitHub wiki pages are in [`wiki/`](wiki/).

## Honest status
| Area | Status |
|---|---|
| Windows (Rust engines, desktop robot, installer, portable zip) | **Built & tested on Windows** |
| Rust tests | 17-point acceptance suite + unit/integration tests pass (`cargo test --workspace`) |
| Python UI/voice tests | 5/5 pass |
| Windows service listing | Needs a token with Service Control Manager access; returns an honest empty list otherwise |
| Flutter UI | Source provided; **not compiled here** (no Flutter SDK on build machine) |
| Linux / macOS | Source + `scripts/build-linux.sh`, `build-macos.sh`; **not built or run here** |
| Android / iOS | Kotlin/Swift bridge stubs only; **not built** |
| Code signing | Self-signed `CN=Arinde Maurice` — Windows will show "unknown publisher" until you trust the `.cer` or use a CA certificate |

## Verify downloads
`dist/windows/SHA256SUMS.txt` lists SHA-256 of every artifact:
`Get-FileHash .\RAINA-Setup-0.5.0-win-x64.exe -Algorithm SHA256` and
`Get-AuthenticodeSignature .\RAINA-Setup-0.5.0-win-x64.exe`.

## Build & test
```powershell
cargo test --workspace
python -m unittest discover -s tests
powershell -File scripts\package-windows.ps1   # installer + portable + signing + checksums
```

## Credits
Author: **Arinde Maurice**. Inspired by RYNA, DARIA, Local-AI-Companion, GriffinX, VCM_AI, Oddvark and MelnikAIte (ideas only; no code copied). Uses llama.cpp, whisper.cpp, Piper, Silero VAD, openWakeWord (their own licences apply).
