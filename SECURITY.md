# Security Policy

## Offline-First Privacy & Security Architecture
**RAINA** is built as a 100% offline-first desktop and mobile assistant:
- **Zero Cloud AI APIs:** Verified statically on every commit by `core/tests/stage9_acceptance_suite.rs`.
- **Loopback-Only Local Inference:** `llama-server` binds strictly to `127.0.0.1`.
- **Secret Redaction:** `RainaDatabase.add_memory()` refuses to store passwords, API keys, tokens (`sk-`, `ghp_`, `AIza`, `AKIA`), or private keys.
- **Per-User Data Isolation:** Separate `user_profiles` with strict `user_id` scoping across `memories`, `messages`, and `notes`.
- **Code Signing:** Windows installers are signed with `CN=Arinde Maurice` and Android APKs with APK Signature Schemes v2 & v3.

## Reporting a Vulnerability
If you discover a security issue, local privilege escalation vector, or privacy leak, please open a GitHub Security Advisory or file an issue at [https://github.com/arindemaurice/RAINA/issues](https://github.com/arindemaurice/RAINA/issues).
