# Roadmap & Action Plan — RAINA (Author: Arinde Maurice)

> **Current Strategy (v1.1.0): Pure Standalone First.** Right now Windows, macOS, Linux, Android, and iOS all run as **independent standalone applications**. Joining/intersecting devices together is intentionally planned for a future release after every standalone platform is rock-solid.

## Completed & Shipped in v1.1.0 (Pure Standalone Suite)
- [x] **Android Standalone APK (`RAINA-Mobile-1.1.0.apk`, `versionCode 8`)**: Seamless in-place update over previous installs, zero repeating wording (#36), automatic Online Open-Source Llama & high-accuracy voice pipe when online, expanded offline brain & notes/unit-converter when offline, one-tap GitHub in-app updater.
- [x] **iOS & macOS Standalone Multiplatform**: Shared SwiftUI app compiling cleanly on both iOS 16+ and macOS 13+ (`RAINA` + `RAINA_macOS`) plus repaired `RAINA-iOS-Standalone.html` with online/offline adaptive Llama + Voice switching.
- [x] **PC Voice Accuracy, Noisy Room Focus & False-Wake Fixes (#35, #33, #32)**: Genuine 80 Hz HPF + smooth frame-level soft-knee noise reduction, speech-band ratio filtering, uncapped adaptive noise floor, strict start-of-utterance wake matching, neutral wake prompt, confidence gating, targeted phonetic normalization, and STT model selector (`auto`/`base.en`/`tiny.en`/`small.en`).
- [x] **CI/CD Reliability (#31, #30)**: Upgraded all GitHub Actions off deprecated Node.js 20 and split macOS/iOS CI jobs with explicit timeouts & concurrency rules.

## Completed & Shipped in v1.0.0
- [x] Standalone Windows 10/11, macOS 13+ (`.dmg`), Linux (`.deb` / `.AppImage` / `.run`), Android 8.0+ (`.apk`), and iOS 16+ (`.ipa` + offline WebApp) installers.
- [x] Permanent Windows Tcl/Tk 8.6.15 standalone PyInstaller runtime path resolver (`packaging/pyi_rth_tcltk.py`).
- [x] Automatic legacy `RYNA` deactivation and clean migration across all installers.
- [x] Independent Multi-User Profiles with zero cross-user memory/history leakage and live user corrections.
- [x] Per-user adaptive communication-style learning (humour, formality, verbosity, interests) + expressive spontaneity.
- [x] Always-on 100% offline `"Hello RAINA"` local wake-word engine + persistent `16 kHz` low-latency audio hub + `<2ms` barge-in.

## Future Planned Milestones (Tracked in GitHub Issues)
- [ ] **Future Cross-Device Intersection (Joining Devices Together):** Opt-in encrypted sync between standalone Android, iOS, macOS, Windows, and Linux instances (Issue #22 & new standalone strategy issue).
- [ ] **Android On-Device Quantized GGUF NDK Runtime:** Optional fully offline local GGUF engine bundled/downloadable directly inside Android alongside the online Open-Source Llama pipe.
- [ ] **Apple Silicon CoreML / MLX Standalone Engine:** Unified TestFlight iOS + signed/notarized macOS SwiftUI DMG with optional on-device Llama acceleration.
- [ ] **Auto Hardware GPU Offload (`Vulkan` / `CUDA` / `Metal`):** Automatic VRAM probe to tune `ai.gpu_layers` out of the box on discrete GPUs.
- [ ] **Multilingual Offline Whisper & Wake Packs:** Optional local language models alongside English `tiny.en` / `base.en`.
- [ ] **One-Click Neural Piper `.onnx` Voice Importer:** Install and preview custom offline neural `.onnx` voice packs directly in Right-Click Settings.
