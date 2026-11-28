"""Frozen-aware runtime paths & Win32 Single-Instance Guard for RAINA (`apps/desktop_companion/runtime_paths.py`).

Author: Arinde Maurice
Supports both source runs (`pythonw.exe`) and standalone PyInstaller `RAINA.exe` builds.
"""

from __future__ import annotations

import ctypes
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

IS_FROZEN = bool(getattr(sys, "frozen", False))
BUNDLE_ROOT = Path(getattr(sys, "_MEIPASS", Path(sys.executable).resolve().parent)) if IS_FROZEN else Path(__file__).resolve().parents[2]
RUNTIME_ROOT = Path(sys.executable).resolve().parent if IS_FROZEN else Path(__file__).resolve().parents[2]

ERROR_ALREADY_EXISTS = 183


def resolve_asset_dir() -> Path:
    for base in (RUNTIME_ROOT, BUNDLE_ROOT):
        cand = base / "robot" / "appearance" / "assets"
        if cand.is_dir():
            return cand
        ryna_cand = base / "app" / "desktop" / "assets"
        if ryna_cand.is_dir():
            return ryna_cand
    return RUNTIME_ROOT / "robot" / "appearance" / "assets"


class SingleInstanceGuard:
    """Win32 named Mutex single-instance guard so RAINA never spawns duplicate robots."""

    def __init__(self, name: str = "RAINA_SINGLE_INSTANCE_V2") -> None:
        self.name = name
        self._handle: int | None = None
        self._lock_path = Path(tempfile.gettempdir()) / f"{name}.lock"

    def acquire(self) -> bool:
        if sys.platform == "win32":
            k32 = ctypes.windll.kernel32
            handle = k32.CreateMutexW(None, False, f"Local\\{self.name}")
            if not handle:
                return False
            if k32.GetLastError() == ERROR_ALREADY_EXISTS:
                k32.CloseHandle(handle)
                return False
            self._handle = int(handle)
            return True
        try:
            fd = os.open(str(self._lock_path), os.O_CREAT | os.O_EXCL | os.O_WRONLY)
            os.write(fd, str(os.getpid()).encode("ascii"))
            os.close(fd)
            self._handle = 1
            return True
        except FileExistsError:
            return False

    def release(self) -> None:
        if sys.platform == "win32" and self._handle:
            ctypes.windll.kernel32.CloseHandle(self._handle)
            self._handle = None
        elif self._handle:
            self._lock_path.unlink(missing_ok=True)
            self._handle = None


def find_pythonw() -> str:
    exe = Path(sys.executable)
    if exe.name.lower() == "pythonw.exe":
        return str(exe)
    sibling = exe.with_name("pythonw.exe")
    if sibling.is_file():
        return str(sibling)
    return shutil.which("pythonw") or str(exe)


def startup_vbs_path() -> Path:
    appdata = os.environ.get("APPDATA") or str(Path.home() / "AppData" / "Roaming")
    return Path(appdata) / "Microsoft" / "Windows" / "Start Menu" / "Programs" / "Startup" / "RAINA.vbs"


def is_autostart_enabled() -> bool:
    return startup_vbs_path().is_file()


def set_autostart(project_root: Path, enabled: bool) -> None:
    dest = startup_vbs_path()
    if not enabled:
        dest.unlink(missing_ok=True)
        return
    dest.parent.mkdir(parents=True, exist_ok=True)
    raina_exe = project_root / "RAINA.exe"
    if IS_FROZEN or raina_exe.is_file():
        exe = str((Path(sys.executable) if IS_FROZEN else raina_exe).resolve()).replace('"', '""')
        cwd = str((Path(sys.executable).parent if IS_FROZEN else project_root).resolve()).replace('"', '""')
        vbs = (
            "' RAINA Always-On Launcher (Copyright (c) 2026 Arinde Maurice)\r\n"
            'Set sh = CreateObject("WScript.Shell")\r\n'
            f'sh.CurrentDirectory = "{cwd}"\r\n'
            f'sh.Run """{exe}""", 1, False\r\n'
        )
    else:
        pyw = find_pythonw().replace('"', '""')
        cwd = str(project_root.resolve()).replace('"', '""')
        entry = str((project_root / "apps" / "desktop_companion" / "main.py").resolve()).replace('"', '""')
        # Flag 1 (SW_SHOWNORMAL) ensures pythonw.exe shows RAINA visibly on desktop with zero console!
        vbs = (
            "' RAINA Always-On Windowless Launcher (Copyright (c) 2026 Arinde Maurice)\r\n"
            'Set sh = CreateObject("WScript.Shell")\r\n'
            f'sh.CurrentDirectory = "{cwd}"\r\n'
            f'sh.Run """{pyw}"" ""{entry}""", 1, False\r\n'
        )
    dest.write_text(vbs, encoding="utf-8")


def create_desktop_shortcut(project_root: Path) -> Path:
    home = Path.home()
    desktop = (home / "OneDrive" / "Desktop") if (home / "OneDrive" / "Desktop").is_dir() else (home / "Desktop")
    desktop.mkdir(parents=True, exist_ok=True)
    lnk = desktop / "RAINA.lnk"
    raina_exe = project_root / "RAINA.exe"
    if IS_FROZEN or raina_exe.is_file():
        target = str((Path(sys.executable) if IS_FROZEN else raina_exe).resolve())
        args = ""
        wd = str((Path(sys.executable).parent if IS_FROZEN else project_root).resolve())
    else:
        target = find_pythonw()
        args = f'"{(project_root / "apps" / "desktop_companion" / "main.py").resolve()}"'
        wd = str(project_root.resolve())
    icon = resolve_asset_dir() / "ryna_icon.ico"

    def esc(s: str) -> str:
        return s.replace("'", "''")

    ps = (
        "$ws = New-Object -ComObject WScript.Shell; "
        f"$s = $ws.CreateShortcut('{esc(str(lnk))}'); "
        f"$s.TargetPath = '{esc(target)}'; "
        + (f"$s.Arguments = '{esc(args)}'; " if args else "")
        + f"$s.WorkingDirectory = '{esc(wd)}'; "
        "$s.Description = 'RAINA - Local Autonomous AI Robot by Arinde Maurice'; "
        + (f"$s.IconLocation = '{esc(str(icon))}'; " if icon.is_file() else "")
        + "$s.Save()"
    )
    subprocess.run(
        ["powershell", "-NoLogo", "-NoProfile", "-Command", ps],
        capture_output=True, text=True, timeout=10.0,
        creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
    )
    return lnk
