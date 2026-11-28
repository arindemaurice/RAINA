# Offline Mode — RAINA (Author: Arinde Maurice)

RAINA's core works with the network disabled: llama.cpp inference, speech, agent, file/OS tools, RAG, profiles and history all run locally, stored in `database/` (SQLite) and `models/`.

**Never contacts:** cloud LLMs, API-key services, remote memory, telemetry.
**Network use is limited to** one-time setup downloads you trigger (`setup.bat`: llama.cpp release, starter model, Pillow) and tasks you explicitly request (e.g. opening a website).
The LAN phone companion is optional, off by default, and only serves your local network.

Enforcement: `core/tests/stage9_acceptance_suite.rs` statically audits all `.rs/.py/.dart` sources for known cloud-AI hostnames and fails the build if any appear.
