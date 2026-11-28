# Architecture and Local AI

![Architecture](images/raina_architecture_visual.jpg)

Pipeline: Mic → VAD/wake word → Whisper STT → **agent (Rust)** ↔ **llama.cpp GGUF** → verified tools → Piper TTS → robot.

- The LLM never executes system operations itself; the Rust agent does, behind permissions and verification.
- Model manager inspects RAM/CPU/GPU/disk and selects the strongest model that fits; it never falls back to cloud.
- **Reasoning Effort** slider: Faster (90 tokens) · Balanced (180) · Deep Genius (340).
- **Offline RAG**: index a folder and ask about it (BM25).
- Crates: `hardware`, `ai`, `core`, `voice`, `robot`, `platform`.
