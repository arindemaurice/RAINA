# RAINA — Complete Downloads & Installation Guide (`v1.1.0`)

*Author: **Arinde Maurice** · Pure Standalone Suite · Zero Cloud AI APIs (Desktop)*

> **Pure Standalone Strategy:** Right now **Windows, macOS, Linux, Android, and iOS** operate as **100% independent standalones**. Joining/intersecting devices together is planned for a future release.

For the full multi-distribution reference (including `.rpm`, Arch `.pkg.tar.zst`/`PKGBUILD`, SHA-256 checksums, and troubleshooting), see **[docs/DOWNLOAD_AND_INSTALL.md](docs/DOWNLOAD_AND_INSTALL.md)**.

[![Windows One-EXE](https://img.shields.io/badge/Windows_10%2F11-RAINA--1.1.0--One--EXE-0078D6?style=for-the-badge&logo=windows&logoColor=white)](https://github.com/arindemaurice/RAINA/releases/download/v1.1.0/RAINA-1.1.0-win-x64.exe)
[![Windows Setup](https://img.shields.io/badge/Windows-RAINA--Setup--1.1.0.exe-005A9E?style=for-the-badge&logo=windows&logoColor=white)](https://github.com/arindemaurice/RAINA/releases/download/v1.1.0/RAINA-Setup-1.1.0.exe)
[![macOS](https://img.shields.io/badge/macOS_13%2B-RAINA--1.1.0--macOS.dmg-111111?style=for-the-badge&logo=apple&logoColor=white)](https://github.com/arindemaurice/RAINA/releases/download/v1.1.0/RAINA-1.1.0-macOS.dmg)
[![Ubuntu/Debian](https://img.shields.io/badge/Debian%2FUbuntu-RAINA_1.1.0_amd64.deb-E95420?style=for-the-badge&logo=ubuntu&logoColor=white)](https://github.com/arindemaurice/RAINA/releases/download/v1.1.0/RAINA_1.1.0_amd64.deb)
[![Fedora/RHEL](https://img.shields.io/badge/Fedora%2FRHEL-RAINA--1.1.0.rpm-294172?style=for-the-badge&logo=fedora&logoColor=white)](https://github.com/arindemaurice/RAINA/releases/download/v1.1.0/RAINA-1.1.0-1.x86_64.rpm)
[![Arch Linux](https://img.shields.io/badge/Arch%2FManjaro-pkg.tar.zst-1793D1?style=for-the-badge&logo=archlinux&logoColor=white)](https://github.com/arindemaurice/RAINA/releases/download/v1.1.0/RAINA-1.1.0-1-x86_64.pkg.tar.zst)
[![Linux AppImage](https://img.shields.io/badge/Linux_Universal-AppImage-FCC624?style=for-the-badge&logo=linux&logoColor=black)](https://github.com/arindemaurice/RAINA/releases/download/v1.1.0/RAINA-1.1.0-Linux-x86_64.AppImage)
[![Android](https://img.shields.io/badge/Android_8.0%2B-RAINA--Mobile--1.1.0.apk-3DDC84?style=for-the-badge&logo=android&logoColor=black)](https://github.com/arindemaurice/RAINA/releases/download/v1.1.0/RAINA-Mobile-1.1.0.apk)
[![iOS](https://img.shields.io/badge/iOS_16%2B-RAINA--iOS--1.1.0.ipa-5856D6?style=for-the-badge&logo=apple&logoColor=white)](https://github.com/arindemaurice/RAINA/releases/download/v1.1.0/RAINA-iOS-1.1.0-Unsigned.ipa)

---

## Upgrading from Out-of-Production `RYNA`

If a tester or user previously installed **RYNA**:
- **Windows (Double-Click `.bat`):** [`dist/windows/Deactivate-And-Delete-RYNA.bat`](dist/windows/Deactivate-And-Delete-RYNA.bat) (stops `RYNA.exe`, removes Startup launcher, shortcuts, Registry keys, and legacy storage while keeping RAINA intact).
- **Windows (PowerShell):** `powershell -NoProfile -ExecutionPolicy Bypass -File scripts\migration\Deactivate-And-Delete-RYNA.ps1`
- **macOS / Linux:** `bash scripts/migration/deactivate-and-delete-ryna.sh` (`.deb`, `.rpm`, and Arch packages also auto-replace `ryna`).
- **Android:** Uninstall old `RYNA` from Settings → Apps; existing `RAINA` installs update in place.

---

## 1. `[Windows 10 / 11]` — Single-File One-EXE, Setup Installer & Portable Zip

- **Single-File One-EXE (Recommended):** [RAINA-1.1.0-win-x64.exe](https://github.com/arindemaurice/RAINA/releases/download/v1.1.0/RAINA-1.1.0-win-x64.exe) · [RAINA-1.1.0-win-x64-OneFile.zip](https://github.com/arindemaurice/RAINA/releases/download/v1.1.0/RAINA-1.1.0-win-x64-OneFile.zip)
- **Setup Installer:** [RAINA-Setup-1.1.0.exe](https://github.com/arindemaurice/RAINA/releases/download/v1.1.0/RAINA-Setup-1.1.0.exe) (silent flag: `/VERYSILENT`)
- **Portable Folder Archive:** [RAINA-Portable-1.1.0-win-x64.zip](https://github.com/arindemaurice/RAINA/releases/download/v1.1.0/RAINA-Portable-1.1.0-win-x64.zip)
- **In-Repo QuickLaunch Zip:** [`dist/windows/RAINA-1.1.0-Windows-QuickLaunch.zip`](dist/windows/RAINA-1.1.0-Windows-QuickLaunch.zip) (~3 MB launcher + One-EXE downloader)

### Installation Steps
1. For zero setup, double-click **`RAINA-1.1.0-win-x64.exe`** directly — no admin rights, Python, or Tcl/Tk required. Runtime logs and user data go cleanly to `%LOCALAPPDATA%\RAINA\`.
2. For full shortcuts & optional startup launch, run **`RAINA-Setup-1.1.0.exe`**.
3. **Optional Certificate Trust:** Double-click `dist/windows/ArindeMaurice-CodeSign.cer` → *Install Certificate* → *Current User* → *Trusted Publishers*.
4. **Usage:** **Left-click** RAINA to talk immediately; **Right-click** RAINA for Settings, Local Models (`.gguf`), Permissions, and Diagnostics.

---

## 2. `[macOS 13+]` — Apple Silicon & Intel

- **Disk Image:** [RAINA-1.1.0-macOS.dmg](https://github.com/arindemaurice/RAINA/releases/download/v1.1.0/RAINA-1.1.0-macOS.dmg)
- **Native Desktop App Zip:** [RAINA-1.1.0-macOS-App.zip](https://github.com/arindemaurice/RAINA/releases/download/v1.1.0/RAINA-1.1.0-macOS-App.zip)
- **Native SwiftUI App Zip:** [RAINA-macOS-SwiftUI-1.1.0.zip](https://github.com/arindemaurice/RAINA/releases/download/v1.1.0/RAINA-macOS-SwiftUI-1.1.0.zip)
- **Universal Script Zip:** [`dist/macos/RAINA-1.1.0-macOS-Universal.zip`](dist/macos/RAINA-1.1.0-macOS-Universal.zip)

1. Mount `RAINA-1.1.0-macOS.dmg` and drag **`RAINA.app`** to **`/Applications`**.
2. Clear quarantine once if prompted:
   ```bash
   xattr -cr /Applications/RAINA.app && open /Applications/RAINA.app
   ```
3. Grant **Microphone** access when asked. Click to talk; Two-finger click (`Ctrl+Click`) for Settings.

---

## 3. `[Linux x86_64]` — All Major Distributions

- **Debian / Ubuntu / Mint / Pop!_OS / Kali (`.deb`):** `sudo apt install ./RAINA_1.1.0_amd64.deb && raina` — [Download](https://github.com/arindemaurice/RAINA/releases/download/v1.1.0/RAINA_1.1.0_amd64.deb)
- **Fedora / RHEL / CentOS / Rocky / AlmaLinux / openSUSE (`.rpm`):** `sudo dnf install ./RAINA-1.1.0-1.x86_64.rpm && raina` — [Download](https://github.com/arindemaurice/RAINA/releases/download/v1.1.0/RAINA-1.1.0-1.x86_64.rpm)
- **Arch Linux / Manjaro / EndeavourOS / SteamOS (`.pkg.tar.zst`):** `sudo pacman -U ./RAINA-1.1.0-1-x86_64.pkg.tar.zst && raina` — [Download](https://github.com/arindemaurice/RAINA/releases/download/v1.1.0/RAINA-1.1.0-1-x86_64.pkg.tar.zst) · [`dist/linux/arch/PKGBUILD`](dist/linux/arch/PKGBUILD)
- **Universal AppImage:** `chmod +x RAINA-1.1.0-Linux-x86_64.AppImage && ./RAINA-1.1.0-Linux-x86_64.AppImage` — [Download](https://github.com/arindemaurice/RAINA/releases/download/v1.1.0/RAINA-1.1.0-Linux-x86_64.AppImage)
- **Offline `.run` Installer:** [`dist/linux/RAINA-1.1.0-Linux-x86_64.run`](dist/linux/RAINA-1.1.0-Linux-x86_64.run)
- **Portable Tarball:** [RAINA-1.1.0-Linux-x86_64.tar.gz](https://github.com/arindemaurice/RAINA/releases/download/v1.1.0/RAINA-1.1.0-Linux-x86_64.tar.gz)

---

## 4. `[Android 8.0+]` & `[iOS / iPadOS 16+]`

- **Android APK (direct in-place upgrade, `versionCode 8`):** [RAINA-Mobile-1.1.0.apk](https://github.com/arindemaurice/RAINA/releases/download/v1.1.0/RAINA-Mobile-1.1.0.apk)
- **iOS Native IPA:** [RAINA-iOS-1.1.0-Unsigned.ipa](https://github.com/arindemaurice/RAINA/releases/download/v1.1.0/RAINA-iOS-1.1.0-Unsigned.ipa)
- **iOS / macOS Instant Standalone HTML:** [RAINA-iOS-Standalone.html](https://github.com/arindemaurice/RAINA/releases/download/v1.1.0/RAINA-iOS-Standalone.html)
