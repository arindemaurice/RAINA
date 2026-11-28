# Installation — RAINA (Author: Arinde Maurice)

## Windows installer
1. Run `RAINA-Setup-0.5.0-win-x64.exe` (silent: `/S`, custom folder: `/DIR=D:\RAINA`, no auto-launch: `/NOLAUNCH`).
2. Installs to `%LOCALAPPDATA%\Programs\RAINA`, creates Desktop and Start Menu shortcuts and `Uninstall-RAINA.bat`.
3. First launch: left-click the robot → Settings.

## Portable
Unzip `RAINA-Portable-0.5.0-win-x64.zip` anywhere → `setup.bat` → `RAINA.bat`.

## Prerequisites
- Windows 10 1803+/11 (built-in `tar.exe`)
- Python 3.10+ with Pillow (`setup.bat` installs Pillow)
- Optional voice: `pip install sounddevice faster-whisper`
- A `.gguf` model in `models/installed/`

## Trusting the signature
The certificate is self-signed. To trust it: double-click `ArindeMaurice-CodeSign.cer` → Install → Current User → *Trusted Publishers* **and** *Trusted Root* (only if you trust the author). Verify checksums against `SHA256SUMS.txt`.

## Models
Any GGUF supported by llama.cpp works. Larger models = higher reasoning quality; RAINA's model manager picks a profile that fits RAM/VRAM and never silently falls back to cloud.

## Android phone app (Mobile Companion)
`dist/android/RAINA-Mobile-0.5.0.apk` (build it with `scripts\build-apk.ps1`). Copy it to a phone, allow "install unknown apps", install.
It is a **companion**: it shows the animated RAINA, lets you customise colors/voice, and sends commands to RAINA running on a PC on the same Wi-Fi. On the PC: left-click RAINA → Settings → *📱 Toggle LAN Mobile* (shows IP, port, 6-digit PIN; allow Python through the Windows firewall prompt). Enter these in the phone app (tap the robot → Settings → Connection). The AI itself runs on the PC, not on the phone.

## Uninstall
Run `Uninstall-RAINA.bat` in the install folder.
