# RAINA: Master Architecture Specification

**Author:** Arinde Maurice  
**Lineage:** Successor to [RYNA](https://github.com/arindemaurice/Ryna)  
**Core Runtime:** Rust Core + `llama.cpp` Local AI + Voice DSP Pipeline + Flutter Multi-Format Custom-Color Robot UI + SQLite Local Memory

---

## 1. Color-Coded System Architecture Diagram

```mermaid
flowchart TD
    classDef ui fill:#112240,stroke:#4DF7FF,stroke-width:2px,color:#F6F9FF
    classDef voice fill:#0F2E2E,stroke:#00F59B,stroke-width:2px,color:#ECFEF6
    classDef ai fill:#2B194D,stroke:#B54CFF,stroke-width:2px,color:#F8F0FF
    classDef core fill:#3A230A,stroke:#FFB703,stroke-width:2px,color:#FFF8E7
    classDef sys fill:#1F2937,stroke:#60A5FA,stroke-width:2px,color:#F3F4F6
    classDef sec fill:#3B121E,stroke:#FF4D6D,stroke-width:2px,color:#FFE5EC
    classDef db fill:#14281D,stroke:#34D399,stroke-width:2px,color:#ECFDF5

    UI["FLUTTER ROBOT & CUSTOM COLOR UI\n3 Formats (Hover-Pod · Bipedal · Cyber-Analyst)\n7-Zone Custom Color & Shader Engine · Floating / Docked"]:::ui
    IPC["Typed FFI & Authenticated Local IPC\nflutter_rust_bridge · 60fps State & Viseme Sync"]:::sec

    UI <--> IPC

    subgraph RUST_CORE ["RUST CORE & AUTONOMOUS ENGINE (Signed: Arinde Maurice)"]
        direction TB
        BargeIn["Interrupt & Turn Coordinator\n<50ms Speech Barge-In · Safe Checkpoint Suspend"]:::voice
        Agent["Autonomous Agent State Machine\n13 Persistent States · Crash-Safe Idempotency"]:::core
        Perm["Security & Permission Broker\nGreen / Amber / Red Gates · Ed25519 Manifest Verify"]:::sec
        
        Voice["VOICE DSP PIPELINE (C++ / Rust)\nopenWakeWord · Silero VAD · whisper.cpp · Piper TTS"]:::voice
        AI["LOCAL REASONING ENGINE (llama.cpp)\nHardware-Aware GGUF · CPU / Vulkan / CUDA / Metal\nGBNF Constrained Tool-Call JSON"]:::ai
        Exec["PLATFORM EXECUTORS & STATE VERIFIER\nHardware Telemetry · Apps · Files · Dev · Browser"]:::sys
        DB[("LOCAL SQLITE + OS KEYRING\nProfiles · Custom Color Palettes · Task Ledger · Audits")]:::db

        Voice --> BargeIn
        BargeIn --> Agent
        Agent <--> AI
        Agent --> Perm
        Perm --> Exec
        Exec --> DB
        Agent <--> DB
    end

    IPC <--> Agent
    Voice <--> UI
```

---

## 2. Core Architectural Contracts

### 2.1 Intelligence-First Hardware Adaptation (`ai/model_manager`)
Before loading any model, the Rust Hardware Profiler inspects real OS telemetry:
- Total & currently available physical RAM (`sysinfo` / Win32 `GlobalMemoryStatusEx`).
- CPU ISA extensions (`AVX2`, `AVX-512`, `FMA`, Apple Silicon `NEON`/`AMX`).
- Discrete/Integrated GPU & dedicated VRAM (DXGI / NVML / Vulkan physical device properties / Metal).
- Disk free space and sequential read speed.

Using this telemetry, RAINA selects the highest-reasoning local GGUF profile that leaves safe headroom for the host OS (default reserve: min `3.5 GB` or `20%` system RAM free):
- **Tier A — High-Capability Reasoning** (e.g., 14B–32B Q4_K_M / Q5_K_M with GPU offload when VRAM/RAM ≥ 16–32 GB).
- **Tier B — Balanced Reasoning** (e.g., 7B–8B Q4_K_M / Q5_K_M when RAM = 8–16 GB).
- **Tier C — Resource-Constrained / Mobile** (e.g., 3B–4B Q4_K_M when RAM ≤ 8 GB).

### 2.2 Constrained Tool-Calling Boundary (`ai/tool_selection` → `core/agent`)
- `llama.cpp` uses **GBNF grammars / JSON-schema constrained sampling** so the model emits strictly typed tool intents, never raw shell strings executed blindly.
- The LLM **proposes** plans and tool invocations; the **Rust Agent Engine** validates permissions, executes deterministic platform adapters, inspects post-execution OS state, and decides whether a step truly succeeded.

### 2.3 Asynchronous Barge-In & Immediate Interruption (`voice/interruption`)
Five concurrent async Tokio tasks run with lock-free ring buffers and a shared `CancellationToken` hierarchy:
1. **Audio Capture + VAD + Wake-Word Loop** (always real-time priority when enabled).
2. **TTS Playback Sink** (holds an atomic drop/flush handle; muted in `< 50 ms` on speech-start detection).
3. **Streaming `whisper.cpp` Transcriber**.
4. **`llama.cpp` Inference Worker** (checks abort callback on every generated token batch).
5. **Task Executor** (supports safe cooperative checkpoints, suspension, and non-destructive rollback).

### 2.4 Canonical Robot Formats & Multi-Zone Custom Color Pipeline (`robot/` & `customisation/`)
Detailed in [CUSTOMISATION.md](CUSTOMISATION.md) and [default_palettes.json](customisation/themes/default_palettes.json):
- **3 Canonical Chassis Formats:**
  1. `astra_hover_pod` — Floating anti-gravity pod with cosmic lower hull & crescent LED visor ([reference](robot/appearance/references/chassis_01_hover_pod.jpg)).
  2. `aero_bipedal_chibi` — Articulated standing/walking mecha-chibi with ring-LED eyes & chest arc reactor ([reference](robot/appearance/references/chassis_02_bipedal_companion.jpg)).
  3. `obsidian_cyber_analyst` — Seated/standing expressive thinker with 3D eyelids, chest orb, and holographic HUD glyphs ([reference](robot/appearance/references/chassis_03_stealth_analyst.jpg)).
- **7-Zone Real-Time Custom Colorizer:** Independent HEX/RGB/HSL + material shader uniforms (`primary_shell`, `secondary_trim`, `visor_glass`, `eye_glow`, `core_aura`, `holo_hud`, `emotive_accent`) decoupled cleanly from the Rust intelligence engine and persisted per user profile in SQLite.

### 2.5 Author Provenance & Offline Verification
All official binaries, customisation bundles (`.rainapkg`), and GGUF model manifests carry **Arinde Maurice** metadata and cryptographic verification (detailed in [SECURITY.md](SECURITY.md)).
