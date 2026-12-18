# RAINA — Engineering Problems Resolved & Active Action Plan

**Author:** Arinde Maurice  
**Repository:** [https://github.com/arindemaurice/RAINA](https://github.com/arindemaurice/RAINA)

---

## 1. Documented Problems & Verified Permanent Engineering Fixes

| # | Problem Reported | Root Cause | Permanent Fix Implemented | Status |
|---|---|---|---|---|
| **P1** | **Single-User Assumption (`Maurice`) & Shared Memory Leakage** | `messages`, `memories`, and `notes` tables lacked a `user_id` column, so every speaker shared one history and memory pool. | Added `user_profiles` table + `user_id` foreign-key isolation across `memories`, `messages`, and `notes` in `database_store.py` & Android `RainaStandaloneBrain.java`. Default active profile is neutral `Guest`—RAINA never assumes the user is Maurice, switches/creates profiles automatically by voice (*"Hi, I'm Sarah"*, *"Switch user to Maurice"*), and supports live corrections (*"Correction: …"*, *"Forget that I …"*). | **Resolved & Tested (`test_12`)** |
| **P2** | **Robotic / Repetitive Tone & Lack of Adaptive Personal Style** | Prompt instructions were static across users and did not track individual humour, formality, or verbosity habits. | Added `learn_communication_habits()` + `describe_user_persona_prompt()` tracking per-user `humour_score`, `formality_score`, `verbosity_score`, `interests`, and `expressions`, plus spontaneous non-repetitive wit and jokes when fitting. | **Resolved & Tested (`test_13`)** |
| **P3** | **Wake Word (`"Hello RAINA"`) Required Clicking First** | `settings_panel.py` stored `voice.wake_word`, but no background acoustic wake-word listener was running when RAINA was idle or unfocused. | Implemented `start_wake_word_monitor()` + `match_wake_phrase()` + `PersistentAudioCaptureHub` in `voice_engine.py`, started automatically on launch in `robot_window.py`. Saying **"Hello RAINA"** hands-free wakes RAINA, lights her `Listening` sonar rings, acknowledges naturally, captures multi-turn conversation, and returns to standby when finished. | **Resolved & Tested (`test_14`)** |
| **P4** | **Audio Activation Lag & `554ms` Speech Interruption Delay** | Opening a new `sd.InputStream` on every turn cost `400–800ms`, `silence_seconds=1.20` waited too long after speech ended, and `stop_speech()` unconditionally called `sd.stop()` which re-enumerated PortAudio devices (`554ms`). | Shared warm `16 kHz` `PersistentAudioCaptureHub` (`30ms` frames + `2.25s` pre-roll buffer), `80 Hz` high-pass rumble filter + smooth frame-level noise gate, `beam_size=1` `int8` wake decode, post-TTS `350ms` echo shield, and conditional `sd.stop()` cutting barge-in stop latency from **`554ms` to `<2ms`** while preserving interrupting words via pre-roll. | **Resolved & Tested (`test_14`)** |
| **P5** | **Windows Standalone `Can't find a usable init.tcl` Crash** | PyInstaller 6 relocated Tcl/Tk into `_internal/_tcl_data` and stale user `TCL_LIBRARY` env vars overrode runtime discovery. | Added pre-import `packaging/pyi_rth_tcltk.py` + `ensure_tcltk_runtime()` in `runtime_paths.py` + dual bundling (`_tcl_data` and `lib/tcl8.6`) in `RAINA.spec`. | **Resolved & Tested (`test_10`)** |
| **P6** | **Legacy `RYNA` Co-Installation Conflict on Desktop & Mobile** | Old `RYNA` processes, Startup entries, shortcuts, and app IDs conflicted with `RAINA`. | Added standalone `Deactivate-And-Delete-RYNA.bat/.ps1/.sh` and embedded automatic legacy `RYNA` removal into Windows `RAINA-Setup-1.0.0.exe`, macOS `.dmg` installer, Linux `.deb`/`.run`, and Android `RAINA-Mobile-1.1.0.apk`. Marked `arindemaurice/Ryna` as Out of Production. | **Resolved & Verified** |
| **P7** | **GitHub Wiki Broken Images & Missing Red Sub-Pages** | `RAINA.wiki.git` referenced `images/...` without bundling `images/` inside the wiki repository and only had `Home.md`. | Populated `images/` inside `RAINA.wiki.git` and authored all linked Wiki pages + `_Sidebar.md` + `_Footer.md`. | **Resolved** |
| **P8** | **Android Repeating Wording & Limited Offline Fallback (`#36`)** | `RainaStandaloneBrain.java` ended with a static capability-list string, OEM `SpeechRecognizer` could emit duplicate callbacks, and mobile had no online open-source Llama pipe. | Removed canned capability-list fallback, added 6-turn anti-repetition ring buffer, OEM duplicate-transcript suppression (1.6s), massively expanded offline brain + multi-turn expansion, and added `OnlineLlamaClient` (auto online Open-Source Llama + online audio pipe) + `AppUpdateChecker` in-place updater (`versionCode 8`, same signing key). | **Resolved & Verified** |
| **P9** | **PC Offline STT Mishearings, Noisy Room Focus & False Wakes (`#35`, `#33`, `#32`)** | Pre-emphasis filter distorted formants, per-sample gate clipped consonants, ambient floor capped at `0.025`, broad phonetic regex corrupted normal words (`Reno`/`trainer`/`right now`), and wake prompt biased `tiny.en` to hallucinate wakes. | Genuine 80 Hz HPF + smooth 15ms frame-level soft-knee attenuator, `compute_speech_band_ratio()` (120–3800 Hz), uncapped adaptive floor (`0.12`), peak-relative EOU, strict start-of-utterance wake match + confidence gating + neutral prompt, targeted normalization, `resolve_stt_model_size()` (`auto`/`base.en`/`tiny.en`/`small.en`), and privacy-safe local diagnostics. | **Resolved & Tested (`test_15`)** |
| **P10** | **iOS/macOS Multiplatform & CI Reliability (`#30`, `#31`)** | SwiftUI referenced `UIKit`/`UIImage` unguarded, HTML had broken `"" + t + ""` JS quotes, CI used deprecated Node.js 20 actions, and macOS/iOS jobs were coupled and cancelled. | Added `#if canImport(UIKit)`/`AppKit` + `RAINA_macOS` target, fixed HTML JS + online/offline Llama pipe, defaulted all platforms to pure standalone (future intersection), upgraded Actions off Node.js 20 (`checkout@v7`, `setup-python@v7`, `setup-java@v6`, `upload-artifact@v7`, `download-artifact@v8`), and split macOS/iOS CI jobs with timeouts & `concurrency`. | **Resolved & Verified** |

---

## 2. GitHub Actions & Engineering Pipeline Checklist (What Runs Automatically)

1. **`ci-verification-and-security.yml` — Continuous Verification, Multi-User, Wake-Word, STT & Offline Security Suite:**
   - Runs Rust workspace compilation & Stage 9 Zero-Cloud Static Security Audit (`cargo test --workspace`).
   - Runs all 15 Python functional tests (`test_01` through `test_15`), verifying multi-user zero-leakage isolation, adaptive style learning, real acoustic `"Hello RAINA"` WAV wake-word recognition, targeted normalization without corrupting legitimate words, speech-band noise focus, `<50ms` barge-in interruption, and Tcl/Tk runtime resolution.
2. **`build-desktop-macos-linux.yml` — All-Platform Build & Release Pipeline (`concurrency: cancel-in-progress: false`):**
   - **Job 1 (`build-windows`):** Compiles Rust binaries + PyInstaller `RAINA.exe` + Inno Setup `RAINA-Setup-1.1.0.exe` + `RAINA-Portable-1.1.0-win-x64.zip` (`timeout-minutes: 35`).
   - **Job 2 (`build-macos`):** Compiles native macOS Cocoa `RAINA.app` + `RAINA-1.0.0-macOS.dmg` (`timeout-minutes: 45`).
   - **Job 3 (`build-ios`):** Compiles standalone `RAINA-iOS-1.1.0-Unsigned.ipa` + `RAINA-macOS-SwiftUI-1.1.0.zip` (`timeout-minutes: 30`).
   - **Job 4 (`build-linux`):** Compiles `RAINA_1.0.0_amd64.deb` + `RAINA-1.0.0-Linux-x86_64.AppImage` + `.tar.gz` (`timeout-minutes: 30`).
   - **Job 5 (`verify-android-apk`):** Verifies signed standalone `RAINA-Mobile-1.1.0.apk` (`v2+v3`, `timeout-minutes: 15`).
   - **Job 6 (`publish-github-release`):** Publishes all verified standalone platform installers + `Deactivate-And-Delete-RYNA.bat` to GitHub Releases.
3. **`build-ios.yml` — Dedicated Xcode iOS `.ipa` & macOS SwiftUI Verification Workflow.**

---

## 3. Next Engineering Milestones (Tracked in GitHub Issues)

- [ ] **Future Cross-Device Intersection:** Opt-in encrypted joining/syncing between standalone Windows, macOS, Linux, Android, and iOS instances (deferred while v1.1.0 focuses on pure standalones).
- [ ] **Android On-Device Quantized GGUF NDK Runtime:** Optional fully offline local GGUF engine bundled/downloadable directly inside Android alongside the online Open-Source Llama pipe.
- [ ] **Unified Apple Standalone (TestFlight / Notarized DMG / MLX):** Signed & notarized macOS SwiftUI DMG and optional Apple Silicon on-device CoreML/MLX Llama acceleration.
- [ ] **Optional Local GPU Offload Profiles (Vulkan / CUDA / Metal):** One-click auto-detection of discrete GPUs to set `ai.gpu_layers` automatically while preserving CPU `int8` fallback.
- [ ] **Multilingual Local Wake-Word & Whisper Pack Selector:** Optional offline language packs alongside English `tiny.en` / `base.en`.
- [ ] **Custom Neural Piper `.onnx` Voice Pack Importer in Settings:** One-click local `.onnx` + `.onnx.json` voice preview and installation.
