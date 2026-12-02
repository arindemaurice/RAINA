"""Entrypoint for RAINA Desktop Robot Companion (`apps/desktop_companion/main.py`).

Author: Arinde Maurice
Supports both standalone `RAINA.exe` (`sys.frozen` / `console=False`) and `pythonw.exe` source runs:
- Redirects `None` stdio safely under windowless `RAINA.exe` / `pythonw.exe`
- Enforces single-instance Win32 Mutex (`SingleInstanceGuard`)
- Logs any unexpected startup diagnostic to `database/last_launch.log`
"""

from __future__ import annotations

from datetime import datetime
import io
import os
from pathlib import Path
import sys
import traceback

if getattr(sys, "stdout", None) is None:
    sys.stdout = io.StringIO()
if getattr(sys, "stderr", None) is None:
    sys.stderr = io.StringIO()

if not getattr(sys, "frozen", False):
    _ROOT = Path(__file__).resolve().parents[2]
    if str(_ROOT) not in sys.path:
        sys.path.insert(0, str(_ROOT))

from apps.desktop_companion.runtime_paths import RUNTIME_ROOT, SingleInstanceGuard, ensure_tcltk_runtime

# Configure and verify TCL_LIBRARY / TK_LIBRARY BEFORE any module imports tkinter
_TCLTK_ENV = ensure_tcltk_runtime()


def _purge_legacy_ryna() -> None:
    """Automatically deactivates and removes any out-of-production RYNA installation on Windows, macOS, or Linux."""
    import shutil
    import subprocess

    home = Path.home()
    try:
        if sys.platform == "win32":
            local_ad = Path(os.environ.get("LOCALAPPDATA") or (home / "AppData" / "Local"))
            roam_ad = Path(os.environ.get("APPDATA") or (home / "AppData" / "Roaming"))
            startup_vbs = roam_ad / "Microsoft" / "Windows" / "Start Menu" / "Programs" / "Startup" / "RYNA.vbs"
            ryna_dir = local_ad / "RYNA"
            if startup_vbs.exists() or ryna_dir.exists():
                subprocess.run(
                    ["taskkill", "/F", "/IM", "RYNA.exe", "/T"],
                    capture_output=True,
                    creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
                )
                for f in (
                    startup_vbs,
                    roam_ad / "Microsoft" / "Windows" / "Start Menu" / "Programs" / "Startup" / "Start-RYNA.vbs",
                    home / "Desktop" / "RYNA.lnk",
                    home / "OneDrive" / "Desktop" / "RYNA.lnk",
                ):
                    f.unlink(missing_ok=True)
                for d in (
                    ryna_dir,
                    local_ad / "Programs" / "RYNA",
                    roam_ad / "RYNA",
                    roam_ad / "Microsoft" / "Windows" / "Start Menu" / "Programs" / "RYNA",
                ):
                    if d.exists():
                        shutil.rmtree(d, ignore_errors=True)
        elif sys.platform == "darwin":
            for d in (
                Path("/Applications/RYNA.app"),
                home / "Applications" / "RYNA.app",
                home / "Library" / "Application Support" / "RYNA",
            ):
                if d.exists():
                    subprocess.run(["pkill", "-f", "RYNA"], capture_output=True)
                    shutil.rmtree(d, ignore_errors=True)
            (home / "Library" / "LaunchAgents" / "com.arindemaurice.ryna.plist").unlink(missing_ok=True)
        else:
            for d in (Path("/opt/RYNA"), home / ".local" / "share" / "RYNA"):
                if d.exists():
                    subprocess.run(["pkill", "-f", "RYNA"], capture_output=True)
                    shutil.rmtree(d, ignore_errors=True)
            for f in (
                home / ".config" / "autostart" / "ryna.desktop",
                home / ".local" / "share" / "applications" / "ryna.desktop",
                home / ".local" / "bin" / "ryna",
            ):
                f.unlink(missing_ok=True)
    except Exception:
        pass


def main() -> None:
    _purge_legacy_ryna()
    guard = SingleInstanceGuard("RAINA_SINGLE_INSTANCE_V2")
    if not guard.acquire():
        return

    log_dir = RUNTIME_ROOT / "database"
    try:
        log_dir.mkdir(parents=True, exist_ok=True)
    except Exception:
        log_dir = Path(os.environ.get("LOCALAPPDATA") or Path.home()) / "RAINA" / "database"
        log_dir.mkdir(parents=True, exist_ok=True)
    log_file = log_dir / "last_launch.log"

    try:
        ensure_tcltk_runtime()
        from apps.desktop_companion.robot_window import RainaDesktopRobot

        log_file.write_text(
            f"[{datetime.now().isoformat()}] Starting RAINA Desktop Robot "
            f"(root={RUNTIME_ROOT}, TCL_LIBRARY={os.environ.get('TCL_LIBRARY', '')}, "
            f"TK_LIBRARY={os.environ.get('TK_LIBRARY', '')})...\n",
            encoding="utf-8",
        )
        RainaDesktopRobot(RUNTIME_ROOT).run()
    except Exception:
        tb = traceback.format_exc()
        try:
            log_file.write_text(f"[{datetime.now().isoformat()}] STARTUP ERROR:\n{tb}\n", encoding="utf-8")
        except Exception:
            pass
        try:
            if sys.platform == "win32":
                import ctypes

                ctypes.windll.user32.MessageBoxW(
                    0,
                    f"RAINA encountered a startup issue:\n\n{tb[-600:]}",
                    "RAINA Desktop Robot — Startup Diagnostic",
                    0x10,
                )
            elif sys.platform == "darwin":
                import subprocess

                msg = tb[-400:].replace('"', "'")
                subprocess.run(["osascript", "-e", f'display alert "RAINA Startup Diagnostic" message "{msg}"'], check=False)
        except Exception:
            pass
        raise
    finally:
        guard.release()


if __name__ == "__main__":
    main()
