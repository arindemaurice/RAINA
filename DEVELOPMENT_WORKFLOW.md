# RAINA: Master End-to-End Development Workflow

**Author & Lead Engineer:** Arinde Maurice  
**Predecessor Reference:** [RYNA (`https://github.com/arindemaurice/Ryna`)](https://github.com/arindemaurice/Ryna)  
**Primary First Target:** Windows 10/11 Desktop (Cross-Platform Core from Day 1)

---

## 1. Engineering Operating Rules

1. **Preserve RYNA Unchanged:** `https://github.com/arindemaurice/Ryna` is cloned only into a separate sibling reference folder (`..\ryna-reference`) in read-only mode to audit reusable concepts, assets, or logic. Zero commits or mutations are made to RYNA; RAINA lives in its own clean Git repository.
2. **Brain & Hands Before Cosmetics:** A working local `llama.cpp` + Rust task executor + voice interruption loop must pass real offline verification tests before building elaborate visual polish.
3. **No Simulated Work:** Every capability added to RAINA must call real OS APIs, verify real post-execution system state, and pass offline integration tests before its status in `README.md` moves from `Planned` → `Implemented` → `Tested`.
4. **Signed Provenance Throughout:** Every binary, installer, and release checksum manifest carries **Arinde Maurice** attribution and cryptographic signatures.

---

## 2. Repository & Branching Workflow

- **Repository Layout:** Monorepo matching Section 13 (`apps/`, `core/`, `ai/`, `voice/`, `robot/`, `platform/`, `automation/`, `hardware/`, `software/`, `database/`, `security/`, `customisation/`, `models/`, `tests/`, `scripts/`, `docs/`, `dist/`).
- **Cargo Workspace:** Root `Cargo.toml` uniting focused Rust crates (`raina-core`, `raina-ai`, `raina-voice`, `raina-hardware`, `raina-software`, `raina-automation`, `raina-db`, `raina-security`, `raina-platform`, `raina-ffi`).
- **Branch Strategy:**
  - `main` — Tagged, tested, cryptographically signed milestone builds only.
  - `develop` — Integration branch gated by offline unit + integration tests.
  - `stage/<N>-<topic>` — Stage-scoped feature branches (e.g., `stage/1-foundation`, `stage/2-llama-cpp`).
- **Commit Signing:** Git configured with `user.name = "Arinde Maurice"` and SSH/GPG commit signing (`commit.gpgsign = true`).

---

## 3. Stage-by-Stage Execution Pipeline (Stages 1–10)

### Stage 0: Workstation Readiness & Signing Bootstrap *(Now)*
- **Actions:**
  1. Run `scripts/setup/check-toolchains.ps1` to verify installed compilers.
  2. Install missing MSVC C++ Build Tools, CMake, Ninja, LLVM (`libclang`), Vulkan SDK, and Flutter (`scripts/setup/install-windows-toolchains.ps1`).
  3. Switch Rust default toolchain to `stable-x86_64-pc-windows-msvc`.
  4. Generate local **Arinde Maurice** development X.509 code-signing certificate (`scripts/certs/new-arinde-maurice-cert.ps1`).
- **Exit Gate:** `rustc`, `cargo`, `cl.exe`, `cmake`, `ninja`, `clang`, `flutter doctor`, and `signtool` all pass version checks.

---

### Stage 1: RYNA Inspection & RAINA Foundation
- **Actions:**
  1. Clone `https://github.com/arindemaurice/Ryna` into `..\ryna-reference` (read-only) and produce `docs/RYNA_REUSE_AUDIT.md` listing reusable schemas, UI assets, prompts, or patterns vs. deprecated cloud/API code to discard.
  2. Initialize RAINA Git repository, `.gitignore` (excluding private keys `.pfx`/`.jks`, `target/`, `.gguf` weights), and Cargo workspace directory skeleton.
  3. Implement `database/` SQLite layer (`rusqlite` with bundled SQLCipher, versioned SQL migrations for profiles, task ledger, permissions, audit log, and model registry).
  4. Embed Windows PE VersionInfo (`Author: Arinde Maurice`) via Rust `winresource` in `build.rs`.
- **Exit Gate:** `cargo test --workspace` creates, migrates, encrypts, backs up, and restores a local SQLite database completely offline.

---

### Stage 2: Local AI Engine (`llama.cpp` + Intelligence-First Profiler)
- **Actions:**
  1. Vendor/bind `llama.cpp` via CMake + Rust bindings (`ai/llama_cpp`) with CPU (`AVX2`) and GPU (`Vulkan` / `CUDA`) backends enabled.
  2. Implement `hardware/` profiler (`CPU`, `RAM`, `GPU/VRAM`, `Storage`) reading real OS metrics.
  3. Implement `ai/model_manager`: GGUF header parser, RAM/VRAM fit calculator, profile selector (High-Capability / Balanced / Constrained), and Ed25519 manifest checksum verifier.
  4. Implement streaming token generation, cancellation callback (`CancellationToken`), and GBNF grammar-constrained JSON tool calls.
- **Exit Gate (Milestone 0.5):** Network adapter disabled → CLI harness detects real PC hardware, loads a local `.gguf` model, streams reasoning tokens, emits valid structured tool JSON, and aborts cleanly mid-stream in `< 50 ms`.

---

### Stage 3: Rust Autonomous Agent Engine
- **Actions:**
  1. Implement the 13-state persistent task state machine (`CREATED` → `UNDERSTANDING` → `PLANNING` → `WAITING_FOR_PERMISSION` → `READY` → `RUNNING` → `OBSERVING` → `RECOVERING` → `PAUSED` → `INTERRUPTED` → `COMPLETED` / `FAILED` / `CANCELLED`).
  2. Build typed tool contracts (`ToolSpec`, `Precondition`, `Execute`, `VerifyState`, `Rollback`).
  3. Implement `core/permissions` & `security/audit` (Green / Amber / Red tiers + crash-safe idempotency ledger so non-idempotent steps never blindly re-run after restart).
  4. Wire `Understand → Reason → Plan → Execute → Observe → Verify → Learn` loop.
- **Exit Gate:** Multi-step local filesystem/diagnostic task executes, verifies actual post-execution disk/process state, survives forced process kill, and recovers safely without duplicating non-idempotent actions.

---

### Stage 4: Voice & Immediate Interruption Engine *(Prioritised Alongside Core for Milestone 1)*
*(Note: Voice core can be integrated immediately before or alongside Flutter UI so the first end-to-end spoken task milestone works early.)*
- **Actions:**
  1. Integrate native low-latency audio capture & playback (`cpal` / WASAPI loopback-aware with echo suppression hooks).
  2. Integrate `openWakeWord` ("Hey RAINA" / custom wake phrase) + `Silero VAD`.
  3. Integrate `whisper.cpp` streaming local STT and `Piper` local neural TTS.
  4. Implement **Immediate Barge-In Coordinator**: VAD speech-onset immediately flushes TTS output buffer (`< 50 ms`), pauses/suspends active agent step at safe checkpoint, transcribes new user command, and routes to Stop / Modify / Redirect planner.
- **Exit Gate (First Major Milestone):** Offline spoken command → `whisper.cpp` → `llama.cpp` plan → Rust safe local execution → real OS state verification → Piper spoken report, **plus** verified live voice interruption mid-sentence and mid-task.

---

### Stage 5: Animated Flutter Robot Interface & Personalisation
- **Actions:**
  1. Bootstrap `apps/flutter_app` bridged to Rust via `flutter_rust_bridge` (zero-copy event streams for audio amplitude, visemes/mouth sync, eye tracking, and task states).
  2. Build modular animated Robot Renderer (`robot/`): body chassis, materials, eye expressions, idle/listening/thinking/executing/alert animations, floating frameless transparent desktop mode + docked dashboard mode.
  3. Build Profile & Customisation Studio (`customisation/`): independent appearance, voice pitch/speed/model, personality system prompt modifiers, and behaviour toggles, saved to SQLite and exportable as signed `.rainapkg` bundles.
- **Exit Gate:** Customisations persist across restarts, profiles remain strictly isolated, and floating/background mode transitions cleanly without dropping active tasks.

---

### Stage 6: Windows 10/11 Deep System Integration
- **Actions:**
  1. Complete real hardware diagnostics (`CPU`, `RAM`, `GPU`, `SMART/Storage`, `Network adapters/DNS/gateway`, `Peripherals`) via Win32 / DXGI / SetupAPI / IP Helper APIs.
  2. Implement software & OS management: installed app discovery, `winget`/verified installer automation (with Authenticode + SHA-256 check), process/service/startup inspection, duplicate/large file organiser with undo journal, Git/dev workspace setup, and local browser automation.
  3. Implement legitimate Windows UAC elevation broker for Red-tier administrative tasks and Windows system-tray background lifecycle.
- **Exit Gate:** All 17 specification acceptance tests pass on Windows 10/11 with network disconnected for offline suites.

---

### Stage 7: macOS & Linux Native Integrations
- **Actions:**
  1. Implement `platform/macos` (Swift + `AppKit` + `AXUIElement` + Keychain + Metal `llama.cpp` backend) and `platform/linux` (`D-Bus`, `sysfs`/`procfs`, X11/Wayland runtime capability detection, Secret Service).
  2. Enforce honest runtime capability reporting (e.g., reporting Wayland window-control limits accurately).
- **Exit Gate:** Platform capability matrix verified on real macOS and Linux environments.

---

### Stage 8: Android & iOS Mobile Agents
- **Actions:**
  1. Implement `platform/android` (Kotlin foreground service, JNI Rust core with `cargo-ndk`, Tier-C quantised GGUF + NNAPI/Vulkan, permitted Android intents/settings).
  2. Implement `platform/ios` (Swift + Metal `llama.cpp` + iOS Keychain + sandbox-compliant voice/memory/robot assistant, honestly reporting iOS sandbox boundaries).
- **Exit Gate:** Mobile offline voice, local GGUF reasoning, memory persistence, and battery/thermal budget tests pass.

---

### Stage 9: Reliability, Offline Isolation & Security Hardening
- **Actions:**
  1. Network-egress firewall audit proving zero packets leave RAINA during core AI/voice/task operations.
  2. Fuzz testing of tool-call JSON parser, SQLite migration rollback testing, crash-recovery chaos testing, and permission boundary penetration tests.
  3. Verify all internal Ed25519 manifest checks and local IPC ACLs.

---

### Stage 10: Cryptographically Signed Packaging & Release
- **Actions:**
  1. Build real platform packages (`dist/windows/` `.exe` + portable `.zip`; `dist/macos/` `.app` + `.dmg`; `dist/linux/` `.AppImage` + `.deb` + `.rpm`; `dist/android/` `.apk` + `.aab`; `dist/ios/` Xcode archive / `.ipa`).
  2. Sign all binaries with **Arinde Maurice** platform certificates (`scripts/certs/sign-artifacts.ps1` on Windows, `codesign` on Apple, `apksigner` on Android, `gpg` on Linux).
  3. Generate `SHA256SUMS.txt` and detached cryptographic signature, verify clean-machine offline installation, and update `README.md` + `CHANGELOG.md`.
