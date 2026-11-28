# Installation and Setup

1. **Installer:** run `RAINA-Setup-0.5.0-win-x64.exe` (`/S` silent, `/DIR=` custom folder).
2. **Portable:** unzip, run `setup.bat`, then `RAINA.bat`.
3. Needs Windows 10/11, Python 3.10+ and Pillow; optional `sounddevice` + `faster-whisper` for voice.
4. Put a `.gguf` model in `models/installed/` (setup fetches a small starter once).
5. **Left-click the robot** to open Settings.

`setup.bat` is idempotent: it skips steps already done. Uninstall with `Uninstall-RAINA.bat`.
