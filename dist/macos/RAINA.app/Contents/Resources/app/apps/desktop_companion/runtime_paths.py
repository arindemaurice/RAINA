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


def _resolve_runtime_root() -> Path:
    env_home = os.environ.get("RAINA_HOME", "").strip()
    if env_home:
        p = Path(env_home).expanduser().resolve()
        p.mkdir(parents=True, exist_ok=True)
        return p
    if not IS_FROZEN:
        return Path(__file__).resolve().parents[2]
    exe_dir = Path(sys.executable).resolve().parent
    if sys.platform == "darwin":
        mac_dir = Path.home() / "Library" / "Application Support" / "RAINA"
        mac_dir.mkdir(parents=True, exist_ok=True)
        return mac_dir
    if sys.platform.startswith("linux"):
        if os.environ.get("APPIMAGE") or not os.access(exe_dir, os.W_OK):
            xdg = Path(os.environ.get("XDG_DATA_HOME") or (Path.home() / ".local" / "share")) / "RAINA"
            xdg.mkdir(parents=True, exist_ok=True)
            return xdg
    if sys.platform == "win32":
        meipass = getattr(sys, "_MEIPASS", None)
        is_onefile = False
        if meipass:
            try:
                is_onefile = (Path(meipass).resolve() != exe_dir) and not (exe_dir / "_internal").is_dir()
            except OSError:
                is_onefile = not (exe_dir / "_internal").is_dir()
        if (is_onefile and not (exe_dir / "database").is_dir()) or not os.access(exe_dir, os.W_OK):
            local_app = Path(os.environ.get("LOCALAPPDATA") or (Path.home() / "AppData" / "Local")) / "RAINA"
            local_app.mkdir(parents=True, exist_ok=True)
            return local_app
    return exe_dir


RUNTIME_ROOT = _resolve_runtime_root()

ERROR_ALREADY_EXISTS = 183
_DLL_DIR_HANDLES: list[object] = []


def ensure_tcltk_runtime() -> dict[str, str]:
    """Resolve and validate TCL_LIBRARY and TK_LIBRARY before any Tkinter import.

    Works identically across:
    - PyInstaller `onedir` (`sys._MEIPASS` / `_internal` + `<exe_dir>/lib/tcl8.6`)
    - PyInstaller `onefile` (`sys._MEIPASS` temp extraction folder)
    - Arbitrary working directories (Desktop shortcut, Start Menu, Startup `.vbs`, PowerShell, Explorer)
    - Source execution (`python` / `pythonw` on Windows 10 & Windows 11)
    Never relies on hardcoded usernames or pre-configured user environment variables.
    """

    def _valid(dir_path: str | None, marker: str) -> bool:
        if not dir_path:
            return False
        try:
            return (Path(dir_path) / marker).is_file()
        except OSError:
            return False

    roots: list[Path] = []
    if IS_FROZEN:
        meipass = getattr(sys, "_MEIPASS", None)
        if meipass:
            roots.append(Path(meipass))
        exe_dir = Path(sys.executable).resolve().parent
        for cand_root in (exe_dir, exe_dir / "_internal"):
            if cand_root not in roots:
                roots.append(cand_root)
    else:
        for prefix in (getattr(sys, "base_prefix", ""), getattr(sys, "prefix", "")):
            if prefix:
                p = Path(prefix)
                if p not in roots:
                    roots.append(p)

    if sys.platform == "win32":
        for root in roots:
            for dll_dir in (root, root / "DLLs", root / "bin"):
                try:
                    if (dll_dir / "tcl86t.dll").is_file() or (dll_dir / "_tkinter.pyd").is_file():
                        if hasattr(os, "add_dll_directory"):
                            _DLL_DIR_HANDLES.append(os.add_dll_directory(str(dll_dir)))
                        cur_path = os.environ.get("PATH", "")
                        dll_str = str(dll_dir)
                        if dll_str.lower() not in cur_path.lower():
                            os.environ["PATH"] = dll_str + os.pathsep + cur_path
                except OSError:
                    pass

    tcl_subdirs = ("_tcl_data", os.path.join("lib", "tcl8.6"), os.path.join("tcl", "tcl8.6"), "tcl8.6")
    tk_subdirs = ("_tk_data", os.path.join("lib", "tk8.6"), os.path.join("tcl", "tk8.6"), "tk8.6")

    # In frozen builds, always prefer bundled Tcl/Tk over any stale system TCL_LIBRARY/TK_LIBRARY
    if IS_FROZEN or not _valid(os.environ.get("TCL_LIBRARY"), "init.tcl"):
        for root in roots:
            hit = next((root / sub for sub in tcl_subdirs if _valid(str(root / sub), "init.tcl")), None)
            if hit is not None:
                os.environ["TCL_LIBRARY"] = str(hit)
                break

    if IS_FROZEN or not _valid(os.environ.get("TK_LIBRARY"), "tk.tcl"):
        for root in roots:
            hit = next((root / sub for sub in tk_subdirs if _valid(str(root / sub), "tk.tcl")), None)
            if hit is not None:
                os.environ["TK_LIBRARY"] = str(hit)
                break

    for root in roots:
        for mod_sub in ("tcl8", os.path.join("lib", "tcl8"), os.path.join("tcl", "tcl8")):
            mod_dir = root / mod_sub
            try:
                if mod_dir.is_dir():
                    os.environ["TCLLIBPATH"] = str(mod_dir).replace("\\", "/")
                    break
            except OSError:
                pass
        else:
            continue
        break

    return {
        "TCL_LIBRARY": os.environ.get("TCL_LIBRARY", ""),
        "TK_LIBRARY": os.environ.get("TK_LIBRARY", ""),
        "TCLLIBPATH": os.environ.get("TCLLIBPATH", ""),
    }


def resolve_asset_dir() -> Path:
    exe_dir = Path(sys.executable).resolve().parent
    for base in (RUNTIME_ROOT, BUNDLE_ROOT, exe_dir, exe_dir.parent / "Resources", exe_dir.parent / "Resources" / "app"):
        cand = base / "robot" / "appearance" / "assets"
        if cand.is_dir():
            return cand
    return BUNDLE_ROOT / "robot" / "appearance" / "assets"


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
    if sys.platform == "darwin":
        return Path.home() / "Library" / "LaunchAgents" / "com.arindemaurice.raina.plist"
    if sys.platform.startswith("linux"):
        return Path.home() / ".config" / "autostart" / "raina.desktop"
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
    if sys.platform == "darwin":
        target = os.environ.get("APPIMAGE") or (str(Path(sys.executable).resolve()) if IS_FROZEN else str((project_root / "apps" / "desktop_companion" / "main.py").resolve()))
        prog_args = f"<string>{target}</string>" if IS_FROZEN else f"<string>{sys.executable}</string><string>{target}</string>"
        plist = (
            '<?xml version="1.0" encoding="UTF-8"?>\n'
            '<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">\n'
            '<plist version="1.0"><dict>\n'
            '  <key>Label</key><string>com.arindemaurice.raina</string>\n'
            f'  <key>ProgramArguments</key><array>{prog_args}</array>\n'
            '  <key>RunAtLoad</key><true/>\n'
            '</dict></plist>\n'
        )
        dest.write_text(plist, encoding="utf-8")
        return
    if sys.platform.startswith("linux"):
        exec_cmd = os.environ.get("APPIMAGE") or (str(Path(sys.executable).resolve()) if IS_FROZEN else f'"{sys.executable}" "{(project_root / "apps" / "desktop_companion" / "main.py").resolve()}"')
        desktop_entry = (
            "[Desktop Entry]\nType=Application\nName=RAINA\n"
            "Comment=RAINA Local Autonomous AI Robot\n"
            f"Exec={exec_cmd}\nTerminal=false\nX-GNOME-Autostart-enabled=true\n"
        )
        dest.write_text(desktop_entry, encoding="utf-8")
        return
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
    icon = resolve_asset_dir() / "raina_icon.ico"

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
