# RAINA: Security, Permissions, and Arinde Maurice Certificate Architecture

**Author & Certificate Publisher:** Arinde Maurice

---

## 1. Security & Permission Principles

1. **Zero Cloud Telemetry / Zero External AI APIs:** Network egress is blocked by policy in the AI, voice, and memory crates. Network access is permitted solely inside explicit user-authorised automation tools (e.g., downloading Visual Studio Code from an official HTTPS source and verifying its SHA-256 / Authenticode signature before execution).
2. **Tiered Permission Broker (`core/permissions`):**
   - **Green (Read-Only / Diagnostic):** CPU, RAM, GPU, disk, network diagnostics, listing apps/processes — executes immediately without nagging.
   - **Amber (Reversible User-Space):** Organising user folders with undo journal, launching/closing user apps, creating dev virtualenvs — executes within granted profile permissions and logs rollback metadata.
   - **Red (Destructive / Privileged / Security-Sensitive):** Deleting non-recoverable files, killing system services, modifying startup registry/daemons, installing system software, UAC/polkit/sudo elevation — requires explicit user confirmation and audit logging.
3. **Encrypted Sensitive Storage:** SQLite (`SQLCipher` or encrypted blobs) + native OS Credential Vault (`Windows Data Protection API / Credential Manager`, `macOS/iOS Keychain`, `Linux Secret Service`, `Android Keystore`). Passwords and secrets are never written into plain LLM conversation memory.

---

## 2. Certificate & Cryptographic Signing Architecture ("Arinde Maurice")

Certificates and cryptographic signatures are integrated at **six distinct layers** wherever technically supported:

### Layer 1: Windows Authenticode Code Signing (`.exe`, `.dll`, `.msi`)
- **Publisher Identity:** `CN=Arinde Maurice, O=Arinde Maurice, C=...` (X.509 Code Signing EKU `1.3.6.1.5.5.7.3.3`).
- **Embedded PE Version Resource (`build.rs` / `Runner.rc`):**
  - `CompanyName`: `Arinde Maurice`
  - `Author`: `Arinde Maurice`
  - `ProductName`: `RAINA Autonomous AI Agent`
  - `LegalCopyright`: `Copyright (c) 2026 Arinde Maurice. All rights reserved.`
- **Signing Tooling:**
  - *Development & Local Testing:* Self-signed X.509 Code Signing certificate generated via `scripts/certs/new-arinde-maurice-cert.ps1` and applied via `Set-AuthenticodeSignature` / `signtool.exe` (`SHA256` file digest).
  - *Public Production Release:* Commercial OV/EV Code Signing Certificate or Azure Trusted Signing issued to **Arinde Maurice**, RFC-3161 timestamped so signatures remain valid after certificate expiry.

### Layer 2: macOS & iOS Code Signing (`.app`, `.dmg`, `.ipa`)
- Signed with **Apple Developer ID Application: Arinde Maurice** & **Apple Developer ID Installer: Arinde Maurice** via `codesign --options runtime --timestamp`, plus Apple Notarization (`notarytool`) for Gatekeeper trust, and Provisioning Profiles for iOS.

### Layer 3: Android Application Signing (`.apk`, `.aab`)
- Signed with an **Arinde Maurice** PKCS#12 upload/release keystore (`CN=Arinde Maurice, OU=RAINA, O=Arinde Maurice`) using APK Signature Scheme v2, v3, and v4 (`keytool` + `apksigner`).

### Layer 4: Linux Package & AppImage Signing (`.AppImage`, `.deb`, `.rpm`)
- Signed with an **Arinde Maurice** OpenPGP (`Ed25519`) release key: embedded AppImage signature + detached `.asc` signatures + signed `.deb`/`rpm` package headers (`dpkg-sig` / `rpmsign`).

### Layer 5: Internal RAINA Offline Manifest & Package Signing (Ed25519)
Even inside RAINA's own runtime, RAINA uses an offline **Arinde Maurice Ed25519 Public Key** compiled into the Rust binary (`security/authentication`) to verify:
- **Local GGUF Model Manifests (`models/manifests/*.json.sig`):** Guarantees expected SHA-256 hash, tokenizer safety, and quantisation metadata before `llama.cpp` loads a model.
- **Customisation & Robot Packs (`.rainapkg`):** Verifies authored robot themes/voices before import.
- **Downloaded Third-Party Installers:** Before Stage 6/8 software management runs any downloaded installer, RAINA checks the vendor's Authenticode/GPG signature and SHA-256 hash.

### Layer 6: Local Daemon ↔ UI Mutual Authentication (Secure Local IPC)
When RAINA's background Rust service runs separately from the Flutter desktop UI:
- Windows Named Pipes (`\\.\pipe\raina-agent-<sid>`) with strict ACLs locked to the current Windows user SID + ephemeral session token / local mTLS certificate (`CN=RAINA Local IPC - Arinde Maurice`), preventing unprivileged local processes or browser scripts from issuing commands to RAINA.

---

## 3. Certificate Key Hygiene Rules

- **NEVER commit `.pfx`, `.p12`, `.jks`, or private `.key` files to Git.** `.gitignore` blocks all private key extensions.
- Store private signing keys offline on hardware tokens (YubiKey / SmartCard) or encrypted OS keystores, exporting only public `.cer` / `.pub` / `.asc` verification certificates into `security/certs/public/`.
