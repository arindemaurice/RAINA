# Platform Compatibility & Installers — RAINA (Author: Arinde Maurice)

`raina-platform::RuntimePlatformDescriptor` and `apps/desktop_companion/` run natively across all five target operating systems with **100% offline AI (`llama.cpp` GGUF)** and **shared-Wi-Fi-only mobile sync**.

| Platform | Application / Installer Files | Capabilities & Notes |
|---|---|---|
| **Windows 10 / 11** | `dist/windows/RAINA-Setup-1.0.0.exe` · `dist/RAINA/RAINA.exe` | Full transparent walking desktop robot, Win32 hardware telemetry, SAPI/Piper TTS, faster-whisper STT, warm `llama-server.exe` |
| **macOS 13+** (Apple Silicon & Intel) | `dist/macos/RAINA-1.0.0-macOS.dmg` · `dist/macos/RAINA.app` · `dist/macos/RAINA-1.0.0-macOS-Universal.zip` | Native Cocoa transparent desktop robot, macOS `say` / Piper offline TTS, `SFSpeech`/Whisper STT, `LaunchAgents` autostart, `osascript` & `pmset` telemetry |
| **Linux (x86_64)** (Ubuntu, Debian, Fedora, Arch) | `dist/linux/RAINA_1.0.0_amd64.deb` · `dist/linux/RAINA-1.0.0-Linux-x86_64.run` · `dist/linux/RAINA-1.0.0-Linux-x86_64.AppImage` (CI Release) · `dist/linux/RAINA-1.0.0-Linux-Portable.tar.gz` | X11/Wayland desktop robot, `piper` / `spd-say` / `espeak-ng` offline TTS, `/proc` + `/sys` hardware telemetry, `pactl` audio, XDG `.desktop` launcher & autostart |
| **Android 8.0+** | `dist/android/RAINA-Mobile-1.0.0.apk` | 100% standalone offline Android app (local SQLite memory, 8 styles, voice, timers, app launcher) + automatic UDP `8767` shared-Wi-Fi PC sync |
| **iOS 16+** | `apps/ios_companion/` (`.ipa` via GitHub Actions) · `dist/ios/RAINA-iOS-Standalone.html` | 100% standalone offline iPhone/iPad app (`SFSpeechRecognizer` + `AVSpeechSynthesizer` + local memories) + automatic shared-Wi-Fi PC sync |

## Automated Native Binary Releases (GitHub Actions)
- **macOS & Linux Native Desktop Compilations:** `.github/workflows/build-desktop-macos-linux.yml` compiles standalone Mach-O (`RAINA-1.0.0-macOS.dmg`) and ELF64 (`RAINA-1.0.0-Linux-x86_64.AppImage`, `RAINA_1.0.0_amd64.deb`) binaries on `macos-latest` and `ubuntu-latest` and publishes them to **GitHub Releases (`v1.0.0`)**.
- **iOS Native `.ipa` Compilation:** `.github/workflows/build-ios.yml` compiles `RAINA-iOS-1.0.0-Unsigned.ipa` on `macos-latest`.
