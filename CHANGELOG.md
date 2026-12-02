# Changelog — RAINA (Author: Arinde Maurice)

## 1.0.0 — Multi-User Profiles, Hands-Free "Hello RAINA" Wake Word, Low-Latency Audio & All-OS Suite
- **Multiple Users & Strictly Isolated Profiles:** Added `user_profiles` + `user_id` isolation across `memories`, `messages`, and `notes` on Desktop and Android (`Guest` default—never assumes everyone is Maurice; voice/UI profile switching & live corrections).
- **Adaptive Communication Learning & Spontaneous Personality:** Per-user learning of humour appetite, casual vs professional formality, concise vs detailed verbosity, interests, and expressions (`learn_communication_habits`).
- **Always-On Local `"Hello RAINA"` Wake Word:** 100% offline background wake-word detector (`start_wake_word_monitor` + `match_wake_phrase`) working hands-free even when unfocused, supporting standalone `"Hello RAINA"` and inline `"Hello RAINA, <instruction>"` + continuous follow-up turns.
- **Ultra-Low Latency Audio & `<2ms` Barge-In Interruption:** Persistent `16 kHz` `PersistentAudioCaptureHub` (`30ms` frames + `2.25s` pre-roll), `85 Hz` high-pass filter + adaptive noise/echo suppression, `beam_size=1` `int8` decode, and instant `<2ms` barge-in stop latency.
- **All-Platform Native Installers & Auto Legacy `RYNA` Cleanup:** Shipped standalone Windows (`RAINA-Setup-1.0.0.exe`, permanent Tcl/Tk 8.6.15 fix), macOS (`RAINA-1.0.0-macOS.dmg`), Linux (`RAINA_1.0.0_amd64.deb`, `.AppImage`, `.run`), Android (`RAINA-Mobile-1.0.0.apk` Phone Management System + `54dp` floating mini-icon), and iOS (`RAINA-iOS-1.0.0-Unsigned.ipa`), with automatic legacy `RYNA` removal.

## 0.5.0
- Stages 6–8: network/peripheral probes, `raina-platform` (capability matrix, BM25 RAG, duplicate & large-file scan, app/service discovery, learning cache); 9 new agent tools.
- Desktop UI: effort slider, PC benchmark, doc RAG, smart file find, screen OCR, confirm-before-risky lock, LAN phone companion.
- Stage 9: acceptance suite incl. cloud-API source audit.
- Stage 10: native installer, portable zip, Authenticode signing, SHA256SUMS; docs and GitHub wiki.

## 0.4.0 — Voice & barge-in (Stage 5)
## 0.3.0 — Robot interface, formats, custom colors, profiles (Stage 4)
## 0.2.0 — Agent engine (Stage 3)
## 0.1.0 — Hardware & local AI (Stage 2)
