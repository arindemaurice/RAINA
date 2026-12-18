# Changelog — RAINA (Author: Arinde Maurice)

## 1.1.0 — Pure Standalone Suite, Mobile Online Open-Source Llama + Voice Pipe, In-Place APK Update & PC Voice Fixes
> **Pure Standalone Strategy:** Right now **Windows, macOS, Linux, Android, and iOS** all operate as **100% independent standalones**. Joining/intersecting devices together is intentionally deferred to a future release.

- **Android Standalone APK (`RAINA-Mobile-1.1.0.apk`, `versionCode 8`) — Seamless In-Place Upgrade:**
  - Keeps identical package ID (`com.arindemaurice.raina`) and Arinde Maurice signing key so phones with previous versions update directly without losing SQLite memories, profiles, or settings (non-destructive DB v2 → v3 migration adding `notes` table).
  - **Dual Adaptive Pipeline (Mobile Exception):** When **online** (Wi-Fi or mobile data), automatically switches voice input to the high-accuracy online audio pipe (`SpeechRecognizer`, `EXTRA_PREFER_OFFLINE=false`) and routes reasoning through `OnlineLlamaClient` (`127.0.0.1:8080` local Llama → optional custom OpenAI-compatible Llama endpoint → zero-config open-source relay `gpt-oss-20b` / `openai-fast` with `llm7.io` backup → live Wikipedia / DuckDuckGo synthesis). When **offline**, switches seamlessly to on-device voice & the massively expanded offline standalone brain.
  - **Fixed Repeating Wording Bug (Issue #36):** Removed the repeating canned capability-list fallback, added a 6-turn anti-repetition ring buffer, added OEM `SpeechRecognizer` duplicate-callback deduplication (1.6s window), and enabled multi-turn topic expansion (*"tell me more"*, *"give an example"*).
  - **In-App One-Tap GitHub Updater:** Pure-SDK `RainaApkFileProvider` + `AppUpdateChecker` checks GitHub Releases and installs updates directly in place.
- **iOS & macOS Standalone Multiplatform Support (`apps/ios_companion/` + `dist/ios/RAINA-iOS-Standalone.html`):**
  - Updated SwiftUI codebase (`RainaStandaloneBrain.swift`, `RobotStageView.swift`, `ContentView.swift`, `project.yml`) with `#if canImport(UIKit)` / `#elseif canImport(AppKit)` guards and dedicated `RAINA_macOS` target so it compiles and runs cleanly on **both iOS 16+ and macOS 13+** as a pure standalone app with online/offline adaptive Llama + Voice switching.
  - Fixed the JavaScript quote-escaping syntax bug in `MOBILE_STANDALONE_HTML`, removed active PC polling, and upgraded `dist/ios/RAINA-iOS-Standalone.html` with `navigator.onLine` online Llama + expanded offline brain (verified with `node --check`).
- **Desktop / PC Bug Fixes & CI Reliability (Issues #35, #33, #32, #31, #30):**
  - **Issue #35 (STT Accuracy):** Replaced destructive pre-emphasis filter with a genuine 80 Hz high-pass filter + smooth 15ms frame-level soft-knee noise attenuator that preserves quiet consonants, added `resolve_stt_model_size()` (`auto`/`base.en`/`tiny.en`/`small.en`), targeted phonetic normalization (no longer mangles *"weather in Reno"*, *"personal trainer"*, *"right now"*), and privacy-safe local diagnostics (`transcribe_pcm_detailed`).
  - **Issue #33 (Noisy Room Focus):** Uncapped adaptive noise-floor tracking (`0.12`), added `compute_speech_band_ratio()` (120–3800 Hz human voice energy filter), and peak-relative end-of-utterance detection.
  - **Issue #32 (False Wake Triggers):** Added strict start-of-utterance wake matching (`strict_start=True`), neutral wake prompt (`"RAINA assistant."`), Whisper confidence gating (`no_speech_prob` / `avg_logprob` / `compression_ratio`), and configurable wake sensitivity (`strict`/`balanced`/`sensitive`).
  - **Issues #31 & #30 (CI Workflows):** Upgraded all GitHub Actions off deprecated Node.js 20 (`checkout@v7`, `setup-python@v7`, `setup-java@v6`, `upload-artifact@v7`, `download-artifact@v8`), added `concurrency: cancel-in-progress: false`, split macOS desktop and iOS/macOS SwiftUI jobs with explicit timeouts.
  - **Pure Standalone Desktop:** Set `mobile.bridge_enabled: False` by default in `database_store.py`.
  - **Rust Stage 9 Fresh Clone Fix:** `stage9_acceptance_suite.rs` now handles fresh clones without gitignored `.gguf` weights cleanly while still verifying `ModelManager` discovery.

## 1.0.0 — Multi-User Profiles, Hands-Free "Hello RAINA" Wake Word, Low-Latency Audio & All-OS Suite
- **Multiple Users & Strictly Isolated Profiles:** Added `user_profiles` + `user_id` isolation across `memories`, `messages`, and `notes` on Desktop and Android (`Guest` default—never assumes everyone is Maurice; voice/UI profile switching & live corrections).
- **Adaptive Communication Learning & Spontaneous Personality:** Per-user learning of humour appetite, casual vs professional formality, concise vs detailed verbosity, interests, and expressions (`learn_communication_habits`).
- **Always-On Local `"Hello RAINA"` Wake Word:** 100% offline background wake-word detector (`start_wake_word_monitor` + `match_wake_phrase`) working hands-free even when unfocused, supporting standalone `"Hello RAINA"` and inline `"Hello RAINA, <instruction>"` + continuous follow-up turns.
- **Ultra-Low Latency Audio & `<2ms` Barge-In Interruption:** Persistent `16 kHz` `PersistentAudioCaptureHub` (`30ms` frames + `2.25s` pre-roll), high-pass filter + adaptive noise/echo suppression, `int8` decode, and instant `<2ms` barge-in stop latency.
- **All-Platform Native Installers & Auto Legacy `RYNA` Cleanup:** Shipped standalone Windows (`RAINA-Setup-1.0.0.exe`, permanent Tcl/Tk 8.6.15 fix), macOS (`RAINA-1.0.0-macOS.dmg`), Linux (`RAINA_1.0.0_amd64.deb`, `.AppImage`, `.run`), Android (`RAINA-Mobile-1.0.0.apk`), and iOS (`RAINA-iOS-1.0.0-Unsigned.ipa`), with automatic legacy `RYNA` removal.

## 0.5.0
- Stages 6–8: network/peripheral probes, `raina-platform` (capability matrix, BM25 RAG, duplicate & large-file scan, app/service discovery, learning cache); 9 new agent tools.
- Desktop UI: effort slider, PC benchmark, doc RAG, smart file find, screen OCR, confirm-before-risky lock.
- Stage 9: acceptance suite incl. cloud-API source audit.
- Stage 10: native installer, portable zip, Authenticode signing, SHA256SUMS; docs and GitHub wiki.

## 0.4.0 — Voice & barge-in (Stage 5)
## 0.3.0 — Robot interface, formats, custom colors, profiles (Stage 4)
## 0.2.0 — Agent engine (Stage 3)
## 0.1.0 — Hardware & local AI (Stage 2)
