# RAINA — Engineering Problems Resolved & Active Action Plan

**Author:** Arinde Maurice  
**Repository:** [https://github.com/arindemaurice/RAINA](https://github.com/arindemaurice/RAINA)

---

## 1. Documented Problems & Verified Permanent Engineering Fixes

| # | Problem Reported | Root Cause | Permanent Fix Implemented | Status |
|---|---|---|---|---|
| **P1** | **Single-User Assumption (`Maurice`) & Shared Memory Leakage** | `messages`, `memories`, and `notes` tables lacked a `user_id` column, so every speaker shared one history and memory pool. | Added `user_profiles` table + `user_id` foreign-key isolation across `memories`, `messages`, and `notes` in `database_store.py` & Android `RainaStandaloneBrain.java`. Default active profile is neutral `Guest`—RAINA never assumes the user is Maurice, switches/creates profiles automatically by voice (*"Hi, I'm Sarah"*, *"Switch user to Maurice"*), and supports live corrections (*"Correction: …"*, *"Forget that I …"*). | **Resolved & Tested (`test_12`)** |
| **P2** | **Robotic / Repetitive Tone & Lack of Adaptive Personal Style** | Prompt instructions were static across users and did not track individual humour, formality, or verbosity habits. | Added `learn_communication_habits()` + `describe_user_persona_prompt()` tracking per-user `humour_score`, `formality_score`, `verbosity_score`, `interests`, and `expressions`, plus spontaneous non-repetitive wit and jokes when fitting. | **Resolved & Tested (`test_13`)** |
| **P3** | **Wake Word (`"Hello RAINA"`) Required Clicking First** | `settings_panel.py` stored `voice.wake_word`, but no background acoustic wake-word listener was running when RAINA was idle or unfocused. | Implemented `start_wake_word_monitor()` + `match_wake_phrase()` + `PersistentAudioCaptureHub` in `voice_engine.py`, started automatically on launch in `robot_window.py`. Saying **"Hello RAINA"** hands-free (even while using other apps) wakes RAINA, lights her `Listening` sonar rings, acknowledges naturally, captures multi-turn conversation, and returns to standby when finished. | **Resolved & Tested (`test_14`)** |
| **P4** | **Audio Activation Lag & `554ms` Speech Interruption Delay** | Opening a new `sd.InputStream` on every turn cost `400–800ms`, `silence_seconds=1.20` waited too long after speech ended, and `stop_speech()` unconditionally called `sd.stop()` which re-enumerated PortAudio devices (`554ms`). | Shared warm `16 kHz` `PersistentAudioCaptureHub` (`30ms` frames + `2.25s` pre-roll buffer), `85 Hz` high-pass rumble filter + adaptive noise gate, `silence_seconds=0.60`, `beam_size=1` `int8` decode, post-TTS `350ms` echo shield, and conditional `sd.stop()` cutting barge-in stop latency from **`554ms` to `<2ms`** while preserving interrupting words via pre-roll! | **Resolved & Tested (`test_14`)** |
| **P5** | **Windows Standalone `Can't find a usable init.tcl` Crash** | PyInstaller 6 relocated Tcl/Tk into `_internal/_tcl_data` and stale user `TCL_LIBRARY` env vars overrode runtime discovery. | Added pre-import `packaging/pyi_rth_tcltk.py` + `ensure_tcltk_runtime()` in `runtime_paths.py` + dual bundling (`_tcl_data` and `lib/tcl8.6`) in `RAINA.spec`. | **Resolved & Tested (`test_10`)** |
| **P6** | **Legacy `RYNA` Co-Installation Conflict on Desktop & Mobile** | Old `RYNA` processes, Startup entries, shortcuts, and app IDs conflicted with `RAINA`. | Added standalone `Deactivate-And-Delete-RYNA.bat/.ps1/.sh` and embedded automatic legacy `RYNA` removal into Windows `RAINA-Setup-1.0.0.exe`, macOS `.dmg` installer, Linux `.deb`/`.run`, and Android `RAINA-Mobile-1.0.0.apk`. Marked `arindemaurice/Ryna` as Out of Production. | **Resolved & Verified** |
| **P7** | **GitHub Wiki Broken Images & Missing Red Sub-Pages** | `RAINA.wiki.git` referenced `images/...` without bundling `images/` inside the wiki repository and only had `Home.md`. | Populated `images/` inside `RAINA.wiki.git` and authored all linked Wiki pages + `_Sidebar.md` + `_Footer.md`. | **Resolved** |

---

## 2. GitHub Actions & Engineering Pipeline Checklist (What Runs Automatically)

1. **`ci-verification-and-security.yml` — Continuous Verification, Multi-User, Wake-Word & Offline Security Suite:**
   - Runs Rust workspace compilation & Stage 9 Zero-Cloud Static Security Audit (`cargo test --workspace`).
   - Runs all 14 Python functional tests (`test_01` through `test_14`), verifying multi-user zero-leakage isolation, adaptive style learning, real acoustic `"Hello RAINA"` WAV wake-word recognition, `<50ms` barge-in interruption, and Tcl/Tk runtime resolution.
2. **`build-desktop-macos-linux.yml` — All-Platform Build & Release Pipeline:**
   - **Job 1 (`build-windows`):** Compiles Rust binaries + PyInstaller `RAINA.exe` + Inno Setup `RAINA-Setup-1.0.0.exe` + `RAINA-Portable-1.0.0-win-x64.zip`.
   - **Job 2 (`build-macos`):** Compiles Rust binaries + macOS Cocoa `RAINA.app` + `RAINA-1.0.0-macOS.dmg` + `RAINA-iOS-1.0.0-Unsigned.ipa`.
   - **Job 3 (`build-linux`):** Compiles Rust binaries + `RAINA_1.0.0_amd64.deb` + `RAINA-1.0.0-Linux-x86_64.AppImage` + `.tar.gz`.
   - **Job 4 (`build-android`):** Compiles standalone `RAINA-Mobile-1.0.0.apk` via Android SDK & `apksigner` (v1+v2+v3).
   - **Job 5 (`publish-github-release`):** Publishes all verified platform installers + `Deactivate-And-Delete-RYNA.bat` to GitHub Releases.
3. **`build-ios.yml` — Dedicated Xcode iOS `.ipa` Verification Workflow.**

---

## 3. Next Engineering Milestones (Tracked in GitHub Issues)

- [ ] **Optional Local GPU Offload Profiles (Vulkan / CUDA / Metal):** One-click auto-detection of discrete GPUs to set `ai.gpu_layers` automatically while keeping CPU `int8` fallback on ultra-light laptops.
- [ ] **Multilingual Local Wake-Word & Whisper Pack Selector:** Optional offline language packs alongside English `tiny.en`.
- [ ] **Custom Neural Piper `.onnx` Voice Pack Importer in Settings:** One-click local `.onnx` + `.onnx.json` voice preview and installation.
