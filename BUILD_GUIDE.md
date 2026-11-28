# RAINA: Required Languages, Compilers, and Build Guide

**Author:** Arinde Maurice  
**Target Priority:** Windows 10/11 Desktop first, architected cross-platform for macOS, Linux, Android, and iOS.

---

## 1. Required Programming Languages & Exact Roles

Every language in RAINA exists for a strict technical boundary. No extraneous languages are permitted.

| Tier | Language | Required Version | Exact Responsibilities in RAINA |
| :--- | :--- | :--- | :--- |
| **Core Primary** | **Rust** | `1.85+` (2024 edition ready; `1.100.0` detected on host) | Autonomous agent engine, 13-state task state machine, scheduler, cancellation/interruption coordinator, permission broker, OS hardware/software management, audio pipeline orchestration, SQLite repository layer, FFI bridge (`flutter_rust_bridge`), Ed25519 manifest verification. |
| **UI Primary** | **Dart (Flutter)** | Flutter `3.27+` / Dart `3.6+` | Cross-platform desktop & mobile application, real-time animated robot renderer (Rive / custom shaders / canvas), floating desktop companion window, voice HUD, profile & customisation editors. |
| **Native AI & DSP** | **C / C++ (C17 / C++17)** | MSVC v143+ (Windows), Clang 16+ (macOS/iOS/Android NDK), GCC 12+ (Linux) | Compiling and binding `llama.cpp` (GGUF inference + CPU/Vulkan/CUDA/Metal acceleration), `whisper.cpp` (streaming STT), Piper / ONNX Runtime C++ (`espeak-ng` + VITS TTS, Silero VAD, `openWakeWord`), and low-latency native audio/OS shims. |
| **Database** | **SQL (SQLite 3 + SQLCipher)** | SQLite `3.45+` | Versioned local migrations, task state persistence, conversation history, user/robot/voice profiles, permission grants, local audit logs, encrypted sensitive settings. |
| **Platform Native (Windows)** | **C# / PowerShell** *(Optional / Targeted)* | `.NET 8/9 SDK` (optional), Windows PowerShell `5.1` / `7+` | PowerShell for build/signing scripts and specific authorised Windows administration cmdlets; C# only where managed WinRT/UIAutomation/WMI interop isn't cleaner directly through the Rust `windows` crate. |
| **Platform Native (Android)** | **Kotlin** | Kotlin `2.0+` (JDK 17/21) | Android foreground service lifecycle, microphone/accessibility/device permissions, boot receiver, JNI bridge glue. |
| **Platform Native (Apple)** | **Swift** | Swift `5.10+` / `6.0+` (Xcode 16+) | macOS `AppKit`, Accessibility (`AXUIElement`), floating NSPanel desktop overlay, Keychain integration, iOS background audio & sandboxed intents. |
| **Tooling & Dev** | **Python** *(Optional / Dev-only)* | Python `3.11+` (`3.13.17` detected on host) | Model quantisation/inspection scripts, voice dataset testing, offline test harnesses. **Never required at runtime on end-user mobile or desktop builds.** |

---

## 2. Host Machine Audit (Current Windows Development PC)

Audited on the current Windows workspace before Stage 1 code generation:

| Tool / SDK | Detected Status | Action Required |
| :--- | :--- | :--- |
| **Git** | **Installed** (`2.56.0.windows.4`) | Ready — configure GPG/SSH commit signing for `Arinde Maurice`. |
| **Rust (`rustc` / `cargo`)** | **Installed** (`1.100.0`) | **Switch active toolchain** from `stable-x86_64-pc-windows-gnu` to `stable-x86_64-pc-windows-msvc` (`rustup default stable-x86_64-pc-windows-msvc`) once MSVC Build Tools are installed. |
| **Python** | **Installed** (`3.13.17`) | Ready for build/model utility scripts. |
| **WinGet** | **Installed** | Ready for automated SDK installation. |
| **Windows PKI / Authenticode** | **Installed** (`PKI`, `Set-AuthenticodeSignature`) | Ready for generating & applying `Arinde Maurice` X.509 certificates. |
| **Visual Studio C++ Build Tools (`cl.exe`, Win11 SDK, `signtool.exe`)** | **Missing** | **Mandatory** for `llama.cpp`, `whisper.cpp`, Rust `msvc` linking, Flutter Windows runner, and `signtool.exe`. |
| **CMake & Ninja** | **Missing** | **Mandatory** for building `llama.cpp` and `whisper.cpp` native libraries. |
| **LLVM / Clang (`libclang`)** | **Missing** | **Mandatory** for Rust `bindgen` (`llama-cpp-sys`, `whisper-rs`, ONNX bindings). |
| **Flutter & Dart SDK** | **Missing** | **Mandatory** for Stage 4 Robot UI (`flutter config --enable-windows-desktop`). |
| **Vulkan SDK** *(or CUDA Toolkit)* | **Missing** | **Recommended** for GPU-accelerated `llama.cpp` and `whisper.cpp` inference across NVIDIA/AMD/Intel GPUs. |
| **.NET SDK** | **Missing** (host stub only) | Optional — install `.NET 8 SDK` only if building optional C# Windows helpers. |
| **Inno Setup (`iscc`) / WiX** | **Missing** | Needed in Stage 10 to package signed Windows `.exe` installers. |

---

## 3. Step-by-Step Windows Toolchain Setup

Run the automated installer script (`scripts/setup/install-windows-toolchains.ps1`) or execute manually in an elevated PowerShell terminal:

```powershell
# 1. C/C++ Compiler + Windows 11 SDK + signtool.exe
winget install Microsoft.VisualStudio.2022.BuildTools --override "--wait --passive --add Microsoft.VisualStudio.Workload.VCTools --includeRecommended"

# 2. CMake, Ninja, and LLVM (provides libclang.dll for Rust bindgen)
winget install Kitware.CMake Ninja-build.Ninja LLVM.LLVM

# 3. Vulkan SDK for vendor-neutral GPU acceleration in llama.cpp
winget install KhronosGroup.VulkanSDK

# 4. Flutter & Dart SDK (or install via official zip to C:\src\flutter)
winget install Google.Flutter

# 5. Switch Rust to MSVC ABI so Rust, C++ (llama.cpp), and Flutter link cleanly
rustup default stable-x86_64-pc-windows-msvc
rustup component add clippy rustfmt

# 6. Install Rust codegen & database tooling
cargo install flutter_rust_bridge_codegen sqlx-cli cargo-audit

# 7. Enable Flutter Windows Desktop
flutter config --enable-windows-desktop
flutter doctor -v
```

Set `LIBCLANG_PATH` in your user environment variables so Rust `bindgen` always finds Clang:
```powershell
[Environment]::SetEnvironmentVariable("LIBCLANG_PATH", "C:\Program Files\LLVM\bin", "User")
```

---

## 4. Cross-Platform Host Requirements (Stages 7–8)

Because RAINA never fakes unavailable builds (Section 16):

- **Windows 10/11 Builds (`.exe` installer + portable `.zip`):** Built natively on Windows 10/11 (`x86_64-pc-windows-msvc` / `aarch64-pc-windows-msvc`).
- **Android Builds (`.apk`, `.aab`):** Can be built right on this Windows PC by installing **Android Studio + Android SDK + NDK r27+** and Rust targets (`aarch64-linux-android`, `x86_64-linux-android`) with `cargo-ndk`.
- **Linux Builds (`.AppImage`, `.deb`, `.rpm`):** Must be built and tested on a real Linux host/VM or CI runner (`Ubuntu 22.04+`, `gcc`, `clang`, `pkg-config`, `libgtk-3-dev`, `libasound2-dev`, `libdbus-1-dev`, `libayatana-appindicator3-dev`).
- **macOS (`.app`, `.dmg`) & iOS (`.ipa`):** Require a macOS host with **Xcode 16+**, CocoaPods/SwiftPM, Metal SDK, and Apple Developer signing certificates under **Arinde Maurice**.

---

## 5. Build Outputs & Verification Artifacts

Every release build in `dist/` must produce:
1. Platform binary package (signed with **Arinde Maurice** platform certificate).
2. Embedded Publisher Metadata (`Author: Arinde Maurice`, semantic version, Git commit hash).
3. `SHA256SUMS.txt` containing SHA-256 digests of every artifact.
4. `SHA256SUMS.txt.sig` cryptographic signature verifying package integrity offline.
