# RAINA — Complete Downloads & Installation Guide (`v1.0.0`)

*Author: **Arinde Maurice** · 100% Offline-First AI · Zero External Cloud APIs*

[![Windows 10/11](https://img.shields.io/badge/Windows_10%2F11-RAINA--Setup--1.0.0.exe-0078D6?style=for-the-badge&logo=windows&logoColor=white)](https://github.com/arindemaurice/RAINA/releases/download/v1.0.0/RAINA-Setup-1.0.0.exe)
[![macOS](https://img.shields.io/badge/macOS_13%2B-RAINA--1.0.0--macOS.dmg-111111?style=for-the-badge&logo=apple&logoColor=white)](https://github.com/arindemaurice/RAINA/releases/download/v1.0.0/RAINA-1.0.0-macOS.dmg)
[![Linux .deb](https://img.shields.io/badge/Linux_(Ubuntu%2FDebian)-RAINA_1.0.0_amd64.deb-E95420?style=for-the-badge&logo=ubuntu&logoColor=white)](https://github.com/arindemaurice/RAINA/releases/download/v1.0.0/RAINA_1.0.0_amd64.deb)
[![Linux AppImage](https://img.shields.io/badge/Linux_(Universal)-RAINA--x86__64.AppImage-FCC624?style=for-the-badge&logo=linux&logoColor=black)](https://github.com/arindemaurice/RAINA/releases/download/v1.0.0/RAINA-1.0.0-Linux-x86_64.AppImage)
[![Android](https://img.shields.io/badge/Android_8.0%2B-RAINA--Mobile--1.0.0.apk-3DDC84?style=for-the-badge&logo=android&logoColor=black)](https://github.com/arindemaurice/RAINA/releases/download/v1.0.0/RAINA-Mobile-1.0.0.apk)
[![iOS](https://img.shields.io/badge/iOS_16%2B-RAINA--iOS--1.0.0.ipa-5856D6?style=for-the-badge&logo=apple&logoColor=white)](https://github.com/arindemaurice/RAINA/releases/download/v1.0.0/RAINA-iOS-1.0.0-Unsigned.ipa)

---

## Upgrading from Out-of-Production `RYNA` (One-Click Deactivation & Total Deletion)

If a tester or user previously installed **RYNA**, send them [**Deactivate-And-Delete-RYNA.bat**](https://github.com/arindemaurice/RAINA/raw/main/dist/windows/Deactivate-And-Delete-RYNA.bat) alongside **RAINA**:
- **Windows (Double-Click `.bat`):** Download & double-click [`dist/windows/Deactivate-And-Delete-RYNA.bat`](dist/windows/Deactivate-And-Delete-RYNA.bat) (stops `RYNA.exe`, removes `Startup\RYNA.vbs`, Desktop/Start Menu shortcuts, Registry keys, and deletes `%LOCALAPPDATA%\RYNA` storage while leaving RAINA 100% intact).
- **Windows (PowerShell):** `powershell -NoProfile -ExecutionPolicy Bypass -File scripts\migration\Deactivate-And-Delete-RYNA.ps1`
- **macOS / Linux:** `bash scripts/migration/deactivate-and-delete-ryna.sh`
- **Android:** Uninstall the old `RYNA` app from Android Settings → Apps, then install `RAINA-Mobile-1.0.0.apk`.

---

## 1. `[Windows 10 / 11]` — Standalone Installer & Portable Zip

- **Installer:** [RAINA-Setup-1.0.0.exe](https://github.com/arindemaurice/RAINA/releases/download/v1.0.0/RAINA-Setup-1.0.0.exe)
- **Portable Archive:** [RAINA-Portable-1.0.0-win-x64.zip](https://github.com/arindemaurice/RAINA/releases/download/v1.0.0/RAINA-Portable-1.0.0-win-x64.zip)

### Installation Steps
1. Run `RAINA-Setup-1.0.0.exe` (silent install flag: `/VERYSILENT`). No administrator privileges or separate Python/Tcl installation are required.
2. RAINA installs to `%LOCALAPPDATA%\Programs\RAINA`, creates Desktop and Start Menu shortcuts, and launches onto your desktop.
3. **Optional Certificate Trust:** Double-click `dist/windows/ArindeMaurice-CodeSign.cer` → *Install Certificate* → *Current User* → *Trusted Publishers*.
4. **Usage:** **Left-click** RAINA to talk immediately; **Right-click** RAINA for Settings, Local Models (`.gguf` in `models/installed/`), Permissions, and Diagnostics.

---

## 2. `[macOS 13+]` — Apple Silicon & Intel (`.dmg` / `.app`)

- **Disk Image:** [RAINA-1.0.0-macOS.dmg](https://github.com/arindemaurice/RAINA/releases/download/v1.0.0/RAINA-1.0.0-macOS.dmg)
- **App Bundle Zip:** [RAINA-1.0.0-macOS-App.zip](https://github.com/arindemaurice/RAINA/releases/download/v1.0.0/RAINA-1.0.0-macOS-App.zip)
- **Repo One-Click Script:** [`dist/macos/Install-RAINA-macOS.command`](dist/macos/Install-RAINA-macOS.command)

### Installation Steps
1. Open `RAINA-1.0.0-macOS.dmg` and drag **`RAINA.app`** to **`/Applications`**.
2. Clear the unsigned quarantine flag on first open if prompted by macOS:
   ```bash
   xattr -cr /Applications/RAINA.app
   open /Applications/RAINA.app
   ```
3. Grant **Microphone** access when macOS asks. Click RAINA to speak; Two-finger click (or `Ctrl+Click`) to open Settings.

---

## 3. `[Linux x86_64]` — Ubuntu, Debian, Mint, Fedora & Arch

- **Debian / Ubuntu Package (`.deb`):** [RAINA_1.0.0_amd64.deb](https://github.com/arindemaurice/RAINA/releases/download/v1.0.0/RAINA_1.0.0_amd64.deb)
- **Universal AppImage:** [RAINA-1.0.0-Linux-x86_64.AppImage](https://github.com/arindemaurice/RAINA/releases/download/v1.0.0/RAINA-1.0.0-Linux-x86_64.AppImage)
- **Offline `.run` Installer:** [`dist/linux/RAINA-1.0.0-Linux-x86_64.run`](dist/linux/RAINA-1.0.0-Linux-x86_64.run)
- **Portable Tarball:** [RAINA-1.0.0-Linux-x86_64.tar.gz](https://github.com/arindemaurice/RAINA/releases/download/v1.0.0/RAINA-1.0.0-Linux-x86_64.tar.gz)

### Installation Steps
- **Ubuntu / Debian / Linux Mint:**
  ```bash
  sudo apt install ./RAINA_1.0.0_amd64.deb
  raina
  ```
- **AppImage (Fedora / Arch / openSUSE / Ubuntu):**
  ```bash
  chmod +x RAINA-1.0.0-Linux-x86_64.AppImage
  ./RAINA-1.0.0-Linux-x86_64.AppImage
  ```
- **Offline `.run` Script:**
  ```bash
  chmod +x dist/linux/RAINA-1.0.0-Linux-x86_64.run
  ./dist/linux/RAINA-1.0.0-Linux-x86_64.run
  ```

---

## 4. `[Android 8.0+]` — Standalone Phone Management System + Mini Floating Icon

- **Signed Release APK:** [RAINA-Mobile-1.0.0.apk](https://github.com/arindemaurice/RAINA/releases/download/v1.0.0/RAINA-Mobile-1.0.0.apk) (also in [`dist/android/RAINA-Mobile-1.0.0.apk`](dist/android/RAINA-Mobile-1.0.0.apk))

### Installation & Usage Steps
1. Download `RAINA-Mobile-1.0.0.apk` on your Android phone and open it.
2. Enable **"Allow from this source"** (Install unknown apps) if Android prompts, then tap **Install** → **Open**.
3. Grant **Microphone** permission when tapping RAINA's icon to talk.
4. **Using Android Phone Management:**
   - **Apps Manager (`📱 Apps Manager`):** Search, launch, or open system App Info / Uninstall for any installed app.
   - **RAM & Cache Cleaner (`🧹 Clean RAM/Cache`):** Free temporary cache and monitor live RAM & Battery temperature.
   - **Storage, Audio & Quick Panels:** Inspect Downloads/Documents/Pictures, adjust Media/Ring/Alarm volume, or jump to Wi-Fi, Bluetooth, Display, Battery Saver, and Alarms.
5. **Floating Small Mini-Icon (`◉ Mini`):** Tap `◉ Mini` in the top bar and grant **"Display over other apps"** once—RAINA shrinks into a draggable `54dp` mini-icon over all other apps.
6. **On-Demand PC Connection (`🖥`):** Whenever your phone and PC share Wi-Fi and you choose to link them, tap the small **`🖥`** icon in the top-right header to connect (or disconnect back to Phone-Only mode anytime).

---

## 5. `[iOS / iPadOS 16+]` — Standalone iPhone & iPad App

- **Native Unsigned `.ipa`:** [RAINA-iOS-1.0.0-Unsigned.ipa](https://github.com/arindemaurice/RAINA/releases/download/v1.0.0/RAINA-iOS-1.0.0-Unsigned.ipa)
- **Instant Offline Single-File WebApp:** [`dist/ios/RAINA-iOS-Standalone.html`](dist/ios/RAINA-iOS-Standalone.html)

### Installation Steps
- **Native `.ipa` (AltStore / SideStore / Sideloadly):** Install AltStore or Sideloadly, select `RAINA-iOS-1.0.0-Unsigned.ipa`, sign with your free Apple ID, and trust your profile under **Settings → General → VPN & Device Management**.
- **Instant Home-Screen App (No Mac Needed):** Open `RAINA-iOS-Standalone.html` (or visit `http://<PC-WIFI-IP>:8765` once on shared Wi-Fi) in Safari → tap **Share** → **Add to Home Screen**. RAINA's offline Service Worker caches 100% of RAINA onto your iPhone for offline standalone use anywhere.
