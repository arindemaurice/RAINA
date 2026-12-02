# Roadmap & Action Plan — RAINA (Author: Arinde Maurice)

## Completed & Shipped in v1.0.0
- [x] Standalone Windows 10/11, macOS 13+ (`.dmg`), Linux (`.deb` / `.AppImage` / `.run`), Android 8.0+ (`.apk` Phone Manager + `54dp` floating icon), and iOS 16+ (`.ipa` + offline WebApp) installers.
- [x] Permanent Windows Tcl/Tk 8.6.15 standalone PyInstaller runtime path resolver (`packaging/pyi_rth_tcltk.py`).
- [x] Automatic legacy `RYNA` deactivation and clean migration across all installers.
- [x] Independent Multi-User Profiles with zero cross-user memory/history leakage and live user corrections.
- [x] Per-user adaptive communication-style learning (humour, formality, verbosity, interests) + expressive spontaneity.
- [x] Always-on 100% offline `"Hello RAINA"` local wake-word engine + persistent `16 kHz` low-latency audio hub + `<2ms` barge-in.
- [x] Full GitHub CI/CD Actions verification matrix, Issue templates, Security Dependabot config, and Multi-Page GitHub Wiki.

## Next Planned Enhancements (Tracked in GitHub Issues)
- [ ] **Auto Hardware GPU Offload (`Vulkan` / `CUDA` / `Metal`):** Automatic VRAM probe to tune `ai.gpu_layers` out of the box on discrete GPUs while keeping `int8` CPU default on ultrabooks.
- [ ] **Multilingual Offline Whisper & Wake Packs:** Optional local language models alongside English `tiny.en`.
- [ ] **One-Click Neural Piper `.onnx` Voice Importer:** Install and preview custom offline neural `.onnx` voice packs directly in Right-Click Settings.
- [ ] **Optional Local Multimodal Vision GGUF (`LLaVA` / `Qwen-VL`):** Deep visual UI understanding alongside existing offline Windows Screen OCR.
