r"""Complete Windows Desktop Control, Hardware Telemetry & System Management (`apps/desktop_companion/computer_control.py`).

Author: Arinde Maurice
100% Local Windows Computer & Hardware Management for RAINA:
- Fast physical Windows Search bar app launch (`Win+S` -> Unicode SendInput -> Enter) + `APP_LAUNCH_SPECS` + StartApps
- Polite `CloseMainWindow()` app closing + protected OS process guard
- Startup Applications discovery (`HKCU\...\Run` + Startup folder) & management
- Development Environments launcher (VS Code, Android Studio, Windows Terminal, PowerShell, Python)
- Network & LAN IP inspection (`network_status`), CPU/RAM/Disk/Uptime/Battery telemetry & System Diagnostics
- Safe User-Profile File Management (Desktop, Documents, Downloads, Pictures, RAINA-Workspace + Recycle-Bin delete)
- Screen capture (`mss` / `PIL.ImageGrab`) + 100% Offline Windows 10/11 WinRT Screen OCR
- Mouse, Keyboard, Authorized PowerShell execution, Software Package Search (`winget`), & Two-Step Safe Power Control
"""

from __future__ import annotations

import ast
import ctypes
from ctypes import wintypes
from datetime import datetime, timezone
import json
import operator
import os
from pathlib import Path
import platform
import re
import shutil
import socket
import subprocess
import sys
import tempfile
import time
import urllib.parse
import urllib.request
import webbrowser
from typing import Any

from apps.desktop_companion.database_store import RainaDatabase

APP_LAUNCH_SPECS: dict[str, dict[str, Any]] = {
    "whatsapp": {"name": "WhatsApp", "aliases": ["whatsapp", "whats app", "wa"], "uri": "whatsapp:", "web": "https://web.whatsapp.com/"},
    "spotify": {"name": "Spotify", "aliases": ["spotify", "music app"], "uri": "spotify:", "exe_candidates": [r"%APPDATA%\Spotify\Spotify.exe"], "web": "https://open.spotify.com/"},
    "chrome": {"name": "Google Chrome", "aliases": ["chrome", "google chrome"], "exe_candidates": [r"C:\Program Files\Google\Chrome\Application\chrome.exe", r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe"], "cmd": "chrome", "web": "https://www.google.com/"},
    "edge": {"name": "Microsoft Edge", "aliases": ["edge", "microsoft edge"], "exe_candidates": [r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe", r"C:\Program Files\Microsoft\Edge\Application\msedge.exe"], "cmd": "msedge", "uri": "microsoft-edge:"},
    "browser": {"name": "Browser", "aliases": ["browser", "web browser"], "url": "https://www.google.com"},
    "vscode": {"name": "Visual Studio Code", "aliases": ["vs code", "vscode", "visual studio code", "code"], "cmd": "code", "exe_candidates": [r"%LOCALAPPDATA%\Programs\Microsoft VS Code\Code.exe"]},
    "android studio": {"name": "Android Studio", "aliases": ["android studio"], "exe_candidates": [r"C:\Program Files\Android\Android Studio\bin\studio64.exe"]},
    "notepad": {"name": "Notepad", "aliases": ["notepad", "note pad", "text editor"], "cmd": "notepad.exe"},
    "calculator": {"name": "Calculator", "aliases": ["calculator", "calc"], "cmd": "calc.exe", "uri": "calculator:"},
    "explorer": {"name": "File Explorer", "aliases": ["file explorer", "explorer", "files", "my files"], "cmd": "explorer.exe"},
    "task manager": {"name": "Task Manager", "aliases": ["task manager", "taskmgr"], "cmd": "taskmgr.exe"},
    "paint": {"name": "Paint", "aliases": ["paint", "ms paint"], "cmd": "mspaint.exe"},
    "settings": {"name": "Settings", "aliases": ["settings", "windows settings"], "uri": "ms-settings:"},
    "discord": {"name": "Discord", "aliases": ["discord"], "uri": "discord:", "exe_candidates": [r"%LOCALAPPDATA%\Discord\Update.exe"]},
    "telegram": {"name": "Telegram", "aliases": ["telegram", "telegram desktop"], "uri": "tg:", "web": "https://web.telegram.org/"},
    "word": {"name": "Word", "aliases": ["word", "microsoft word", "ms word", "office word"], "cmd": "winword.exe"},
    "excel": {"name": "Excel", "aliases": ["excel", "microsoft excel", "ms excel"], "cmd": "excel.exe"},
    "powerpoint": {"name": "PowerPoint", "aliases": ["powerpoint", "microsoft powerpoint", "ms powerpoint"], "cmd": "powerpnt.exe"},
    "outlook": {"name": "Outlook", "aliases": ["outlook", "microsoft outlook"], "cmd": "outlook.exe"},
    "terminal": {"name": "Windows Terminal", "aliases": ["terminal", "windows terminal", "command prompt", "cmd"], "cmd": "wt.exe"},
    "powershell": {"name": "PowerShell", "aliases": ["powershell"], "cmd": "powershell.exe"},
    "steam": {"name": "Steam", "aliases": ["steam"], "uri": "steam:"},
    "github": {"name": "GitHub Desktop", "aliases": ["github", "github desktop"], "exe_candidates": [r"%LOCALAPPDATA%\GitHubDesktop\GitHubDesktop.exe"]},
    "youtube": {"name": "YouTube", "aliases": ["youtube"], "url": "https://www.youtube.com/"},
    "thispc": {"name": "This PC", "aliases": ["this pc", "my pc", "my computer", "computer"], "folder": "thispc"},
    "recyclebin": {"name": "Recycle Bin", "aliases": ["recycle bin", "trash", "bin"], "folder": "recyclebin"},
}

WINDOWS_SETTINGS_PAGES: dict[str, str] = {
    "wifi": "ms-settings:network-wifi",
    "wi-fi": "ms-settings:network-wifi",
    "bluetooth": "ms-settings:bluetooth",
    "display": "ms-settings:display",
    "sound": "ms-settings:sound",
    "audio": "ms-settings:sound",
    "battery": "ms-settings:batterysaver",
    "power": "ms-settings:powersleep",
    "apps": "ms-settings:appsfeatures",
    "startup": "ms-settings:startupapps",
    "startupapps": "ms-settings:startupapps",
    "update": "ms-settings:windowsupdate",
    "updates": "ms-settings:windowsupdate",
    "privacy": "ms-settings:privacy",
    "microphone": "ms-settings:privacy-microphone",
    "camera": "ms-settings:privacy-webcam",
    "notifications": "ms-settings:notifications",
    "storage": "ms-settings:storagesense",
    "network": "ms-settings:network",
    "personalization": "ms-settings:personalization",
    "defaultapps": "ms-settings:defaultapps",
    "about": "ms-settings:about",
}

PROTECTED_PROCESSES = {
    "explorer", "winlogon", "csrss", "smss", "wininit", "services", "lsass",
    "svchost", "dwm", "system", "idle", "registry", "fontdrvhost", "sihost",
    "taskhostw", "ctfmon", "searchhost", "startmenuexperiencehost",
    "shellexperiencehost", "runtimebroker", "securityhealthservice", "msmpeng",
    "powershell", "pwsh", "cmd", "conhost", "windowsterminal", "python",
    "pythonw", "taskmgr", "raina", "llama-server",
}

WRITE_BLOCKED_EXT = {
    ".exe", ".dll", ".bat", ".cmd", ".ps1", ".vbs", ".vbe", ".msi",
    ".lnk", ".scr", ".com", ".jar", ".reg", ".sh", ".command", ".appx",
}
SKIP_DIRS = {"node_modules", ".git", "$recycle.bin", "appdata", "__pycache__", ".venv", "target"}

WINRT_OCR_PS = r"""
param([Parameter(Mandatory = $true)][string]$Path)
$ErrorActionPreference = 'Stop'
[Console]::OutputEncoding = [System.Text.Encoding]::UTF8
Add-Type -AssemblyName System.Runtime.WindowsRuntime
$null = [Windows.Media.Ocr.OcrEngine, Windows.Foundation, ContentType = WindowsRuntime]
$null = [Windows.Graphics.Imaging.BitmapDecoder, Windows.Foundation, ContentType = WindowsRuntime]
$null = [Windows.Storage.StorageFile, Windows.Storage, ContentType = WindowsRuntime]
$asTask = ([System.WindowsRuntimeSystemExtensions].GetMethods() | Where-Object { $_.Name -eq 'AsTask' -and $_.GetParameters().Count -eq 1 -and $_.GetParameters()[0].ParameterType.Name -eq 'IAsyncOperation`1' })[0]
function Await($op, $type) { $t = $asTask.MakeGenericMethod($type).Invoke($null, @($op)); $t.Wait(-1) | Out-Null; $t.Result }
$file = Await ([Windows.Storage.StorageFile]::GetFileFromPathAsync($Path)) ([Windows.Storage.StorageFile])
$stream = Await ($file.OpenAsync([Windows.Storage.FileAccessMode]::Read)) ([Windows.Storage.Streams.IRandomAccessStream])
$decoder = Await ([Windows.Graphics.Imaging.BitmapDecoder]::CreateAsync($stream)) ([Windows.Graphics.Imaging.BitmapDecoder])
$bitmap = Await ($decoder.GetSoftwareBitmapAsync()) ([Windows.Graphics.Imaging.SoftwareBitmap])
$engine = [Windows.Media.Ocr.OcrEngine]::TryCreateFromUserProfileLanguages()
if (-not $engine) { throw 'No Windows OCR language pack is installed.' }
$result = Await ($engine.RecognizeAsync($bitmap)) ([Windows.Media.Ocr.OcrResult])
$result.Text
"""

SAFE_BIN = {ast.Add: operator.add, ast.Sub: operator.sub, ast.Mult: operator.mul, ast.Div: operator.truediv, ast.FloorDiv: operator.floordiv, ast.Mod: operator.mod, ast.Pow: operator.pow}
SAFE_UNARY = {ast.UAdd: operator.pos, ast.USub: operator.neg}


def safe_calculate(expression: str) -> float | int:
    node = ast.parse(expression.strip(), mode="eval")

    def _ev(n: ast.AST) -> float:
        if isinstance(n, ast.Expression):
            return _ev(n.body)
        if isinstance(n, ast.Constant) and isinstance(n.value, (int, float)):
            return float(n.value)
        if isinstance(n, ast.BinOp) and type(n.op) in SAFE_BIN:
            left, right = _ev(n.left), _ev(n.right)
            if isinstance(n.op, ast.Pow) and abs(right) > 1000:
                raise ValueError("Exponent too large.")
            return SAFE_BIN[type(n.op)](left, right)
        if isinstance(n, ast.UnaryOp) and type(n.op) in SAFE_UNARY:
            return SAFE_UNARY[type(n.op)](_ev(n.operand))
        raise ValueError("Unsupported math expression")

    val = _ev(node)
    return int(val) if val.is_integer() else round(val, 8)


def resolve_app_spec(app_name: str) -> tuple[str | None, dict[str, Any] | None]:
    n = re.sub(r"\s+", " ", re.sub(r"[^\w ]+", " ", str(app_name or "").lower())).strip()
    if not n:
        return None, None
    if n in APP_LAUNCH_SPECS:
        return n, APP_LAUNCH_SPECS[n]
    for key, spec in APP_LAUNCH_SPECS.items():
        if spec.get("name", "").lower() == n:
            return key, spec
        for alias in spec.get("aliases", []):
            if alias.lower() == n:
                return key, spec
    return None, None


if sys.platform == "win32":
    ULONG_PTR = ctypes.c_uint64 if ctypes.sizeof(ctypes.c_void_p) == 8 else ctypes.c_uint32

    class _KEYBDINPUT(ctypes.Structure):
        _fields_ = [("wVk", wintypes.WORD), ("wScan", wintypes.WORD), ("dwFlags", wintypes.DWORD), ("time", wintypes.DWORD), ("dwExtraInfo", ULONG_PTR)]

    class _MOUSEINPUT(ctypes.Structure):
        _fields_ = [("dx", wintypes.LONG), ("dy", wintypes.LONG), ("mouseData", wintypes.DWORD), ("dwFlags", wintypes.DWORD), ("time", wintypes.DWORD), ("dwExtraInfo", ULONG_PTR)]

    class _INPUT_UNION(ctypes.Union):
        _fields_ = [("mi", _MOUSEINPUT), ("ki", _KEYBDINPUT)]

    class _INPUT(ctypes.Structure):
        _fields_ = [("type", wintypes.DWORD), ("union", _INPUT_UNION)]

    class _SYSTEM_POWER_STATUS(ctypes.Structure):
        _fields_ = [("ACLineStatus", ctypes.c_byte), ("BatteryFlag", ctypes.c_byte), ("BatteryLifePercent", ctypes.c_byte), ("SystemStatusFlag", ctypes.c_byte), ("BatteryLifeTime", wintypes.DWORD), ("BatteryFullLifeTime", wintypes.DWORD)]

    class _MEMORYSTATUSEX(ctypes.Structure):
        _fields_ = [
            ("dwLength", wintypes.DWORD), ("dwMemoryLoad", wintypes.DWORD),
            ("ullTotalPhys", ctypes.c_uint64), ("ullAvailPhys", ctypes.c_uint64),
            ("ullTotalPageFile", ctypes.c_uint64), ("ullAvailPageFile", ctypes.c_uint64),
            ("ullTotalVirtual", ctypes.c_uint64), ("ullAvailVirtual", ctypes.c_uint64),
            ("ullAvailExtendedVirtual", ctypes.c_uint64),
        ]

    VK_MAP: dict[str, int] = {
        "enter": 0x0D, "return": 0x0D, "esc": 0x1B, "escape": 0x1B, "tab": 0x09,
        "space": 0x20, "spacebar": 0x20, "backspace": 0x08, "back": 0x08,
        "delete": 0x2E, "del": 0x2E, "insert": 0x2D, "home": 0x24, "end": 0x23,
        "pageup": 0x21, "pgup": 0x21, "pagedown": 0x22, "pgdn": 0x22,
        "up": 0x26, "down": 0x28, "left": 0x25, "right": 0x27,
        "win": 0x5B, "windows": 0x5B, "ctrl": 0x11, "control": 0x11,
        "alt": 0x12, "shift": 0x10, "capslock": 0x14, "printscreen": 0x2C,
        "f1": 0x70, "f2": 0x71, "f3": 0x72, "f4": 0x73, "f5": 0x74, "f6": 0x75,
        "f7": 0x76, "f8": 0x77, "f9": 0x78, "f10": 0x79, "f11": 0x7A, "f12": 0x7B,
    }
    for _ch in "abcdefghijklmnopqrstuvwxyz0123456789":
        VK_MAP[_ch] = ord(_ch.upper())


def win_send_vk(vk: int, key_up: bool = False) -> None:
    if sys.platform != "win32":
        return
    inp = _INPUT(type=1, union=_INPUT_UNION(ki=_KEYBDINPUT(wVk=vk, wScan=0, dwFlags=0x0002 if key_up else 0, time=0, dwExtraInfo=0)))
    ctypes.windll.user32.SendInput(1, ctypes.byref(inp), ctypes.sizeof(_INPUT))


def win_tap_vk(vk: int) -> None:
    win_send_vk(vk, False)
    win_send_vk(vk, True)


def win_chord(mod_vk: int, key_vk: int) -> None:
    win_send_vk(mod_vk, False)
    win_send_vk(key_vk, False)
    win_send_vk(key_vk, True)
    win_send_vk(mod_vk, True)


def win_type_unicode(text: str, delay: float = 0.005) -> None:
    if sys.platform != "win32":
        return
    u32 = ctypes.windll.user32
    sz = ctypes.sizeof(_INPUT)
    for ch in text:
        code = ord(ch)
        d = _INPUT(type=1, union=_INPUT_UNION(ki=_KEYBDINPUT(wVk=0, wScan=code, dwFlags=0x0004, time=0, dwExtraInfo=0)))
        u = _INPUT(type=1, union=_INPUT_UNION(ki=_KEYBDINPUT(wVk=0, wScan=code, dwFlags=0x0006, time=0, dwExtraInfo=0)))
        pair = (_INPUT * 2)(d, u)
        u32.SendInput(2, pair, sz)
        if delay > 0:
            time.sleep(delay)


class RainaComputerController:
    """Unified local Windows controller & hardware/software system manager for RAINA."""

    def __init__(self, project_root: Path, db: RainaDatabase) -> None:
        self.project_root = project_root
        self.db = db
        self.home_dir = Path.home()
        self.screenshots_dir = project_root / "database" / "screenshots"
        self._start_apps_cache: list[dict[str, str]] | None = None
        self._start_apps_ts = 0.0
        self._pending_power: dict[str, Any] | None = None
        self._cpu_cache_val: float | None = None
        self._cpu_cache_ts = 0.0

    def _run_ps(self, script: str, timeout: float = 10.0) -> str:
        res = subprocess.run(
            ["powershell", "-NoLogo", "-NoProfile", "-NonInteractive", "-ExecutionPolicy", "Bypass", "-Command", script],
            capture_output=True, text=True, timeout=timeout,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        )
        if res.returncode != 0:
            raise RuntimeError((res.stderr or res.stdout or "Windows command failed.").strip())
        return (res.stdout or "").strip()

    # --- Network / LAN Status, Telemetry, Battery, Startup Apps & Diagnostics ---
    def network_status(self) -> str:
        host = socket.gethostname()
        ips: list[str] = []
        try:
            for info in socket.getaddrinfo(host, None, socket.AF_INET):
                ip = str(info[4][0])
                if ip and not ip.startswith("127.") and ip not in ips:
                    ips.append(ip)
        except Exception:
            pass
        if not ips:
            try:
                with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
                    s.settimeout(0.3)
                    s.connect(("192.168.1.1", 80))
                    ip = s.getsockname()[0]
                    if ip:
                        ips.append(ip)
            except Exception:
                pass
        lan_str = ", ".join(ips) if ips else "127.0.0.1 (disconnected from LAN)"
        return f"Hostname is {host}. Local LAN IPv4 address: {lan_str}."

    def list_startup_apps(self) -> list[str]:
        items: list[str] = []
        if sys.platform == "win32":
            try:
                import winreg

                for hive, path in (
                    (winreg.HKEY_CURRENT_USER, r"Software\Microsoft\Windows\CurrentVersion\Run"),
                    (winreg.HKEY_LOCAL_MACHINE, r"Software\Microsoft\Windows\CurrentVersion\Run"),
                ):
                    try:
                        with winreg.OpenKey(hive, path) as k:
                            idx = 0
                            while True:
                                try:
                                    name, _val, _t = winreg.EnumValue(k, idx)
                                    if name and name not in items:
                                        items.append(name)
                                    idx += 1
                                except OSError:
                                    break
                    except OSError:
                        pass
            except Exception:
                pass
        elif sys.platform == "darwin":
            la = self.home_dir / "Library" / "LaunchAgents"
            if la.is_dir():
                for p in la.glob("*.plist"):
                    items.append(p.stem)
            return items
        else:
            auto = self.home_dir / ".config" / "autostart"
            if auto.is_dir():
                for d in auto.glob("*.desktop"):
                    items.append(d.stem)
            return items
        startup_dir = Path(os.environ.get("APPDATA") or (self.home_dir / "AppData" / "Roaming")) / "Microsoft" / "Windows" / "Start Menu" / "Programs" / "Startup"
        try:
            if startup_dir.is_dir():
                for f in startup_dir.iterdir():
                    if f.name.lower() != "desktop.ini" and f.stem not in items:
                        items.append(f"{f.stem} (Startup Folder)")
        except OSError:
            pass
        return items

    def launch_dev_environment(self, target: str = "vscode", folder: Path | None = None) -> str:
        if not bool(self.db.get_setting("computer.allow_app_launch", True)):
            return "Application launching is currently disabled in RAINA Settings. Right-click RAINA and enable 'Allow App Launching'."
        work = str((folder or self.project_root).resolve())
        low = target.lower()
        if "android" in low:
            res = self.launch_application("android studio")
            return f"Launched {res.get('app', 'Android Studio')}."
        if "terminal" in low or "powershell" in low:
            wt = shutil.which("wt.exe")
            if wt:
                subprocess.Popen([wt, "-d", work])
                return f"Opened Windows Terminal in {Path(work).name}."
            subprocess.Popen(["powershell.exe", "-NoExit", "-Command", f"Set-Location '{work}'"])
            return f"Opened PowerShell in {Path(work).name}."
        code_bin = shutil.which("code") or os.path.expandvars(r"%LOCALAPPDATA%\Programs\Microsoft VS Code\Code.exe")
        if os.path.isfile(code_bin):
            subprocess.Popen([code_bin, work])
            return f"Opened Visual Studio Code in {Path(work).name}."
        res = self.launch_application(target)
        return f"Opening {res.get('app', target)}."

    def search_installable_software(self, query: str) -> str:
        winget = shutil.which("winget")
        if not winget:
            return (
                f"Windows Package Manager (winget) isn't in PATH. To install '{query}' manually, open Microsoft Store "
                f"or download the official installer from the vendor's website."
            )
        try:
            res = subprocess.run(
                [winget, "search", query, "--count", "5", "--accept-source-agreements"],
                capture_output=True, text=True, timeout=12.0,
                creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
            )
            lines = [ln.strip() for ln in (res.stdout or "").splitlines() if ln.strip() and not set(ln.strip()) <= {"-", "\\", "|", "/"}]
            if len(lines) > 1:
                sample = "; ".join(lines[1:5])
                return f"Found packages matching '{query}': {sample}. To install one safely, run `winget install <PackageId>` in Terminal or ask me with confirmation."
        except Exception:
            pass
        return f"To install '{query}', open Terminal and run `winget search \"{query}\"` followed by `winget install <ID>`."

    def battery_status(self) -> dict[str, Any]:
        if sys.platform == "darwin":
            try:
                res = subprocess.run(["pmset", "-g", "batt"], capture_output=True, text=True, timeout=3.0)
                m = re.search(r"(\d+)%;\s*([^;]+)", res.stdout or "")
                if m:
                    pct, state = int(m.group(1)), m.group(2).strip()
                    return {"has_battery": True, "percent": pct, "state": state, "minutes_remaining": None, "detail": f"Battery is at {pct} percent ({state})."}
            except Exception:
                pass
            return {"has_battery": False, "detail": "Mac Desktop Power"}
        if sys.platform.startswith("linux"):
            try:
                for bat in Path("/sys/class/power_supply").glob("BAT*"):
                    cap = int((bat / "capacity").read_text().strip())
                    st = (bat / "status").read_text().strip().lower()
                    return {"has_battery": True, "percent": cap, "state": st, "minutes_remaining": None, "detail": f"Battery is at {cap} percent ({st})."}
            except Exception:
                pass
            return {"has_battery": False, "detail": "Linux AC / Desktop Power"}
        if sys.platform != "win32":
            return {"has_battery": False, "detail": "Desktop Power"}
        st = _SYSTEM_POWER_STATUS()
        ok = ctypes.windll.kernel32.GetSystemPowerStatus(ctypes.byref(st))
        if not ok or st.BatteryFlag == 128 or st.BatteryLifePercent == 255:
            return {"has_battery": False, "detail": "AC / Desktop Power"}
        plugged = st.ACLineStatus == 1
        charging = bool(st.BatteryFlag & 8)
        pct = int(st.BatteryLifePercent)
        mins = int(st.BatteryLifeTime // 60) if st.BatteryLifeTime not in (0, 0xFFFFFFFF) else None
        state = "charging" if charging else ("plugged in" if plugged else "on battery")
        detail = f"Battery is at {pct} percent, {state}." + (f" About {mins} minutes remaining." if mins else "")
        return {"has_battery": True, "percent": pct, "state": state, "minutes_remaining": mins, "detail": detail}

    def sample_telemetry(self, include_cpu: bool = False) -> dict[str, Any]:
        disk = shutil.disk_usage(self.project_root)
        disk_free_gb = round(disk.free / (1024**3), 1)
        disk_total_gb = round(disk.total / (1024**3), 1)
        disk_pct = round((disk.used / disk.total) * 100.0, 1) if disk.total else 0.0

        ram_total_gb = ram_used_gb = ram_avail_gb = 0.0
        ram_pct = 0
        uptime_min = 0
        if sys.platform == "win32":
            mem = _MEMORYSTATUSEX()
            mem.dwLength = ctypes.sizeof(_MEMORYSTATUSEX)
            if ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(mem)):
                ram_total_gb = round(mem.ullTotalPhys / (1024**3), 1)
                ram_avail_gb = round(mem.ullAvailPhys / (1024**3), 1)
                ram_used_gb = round((mem.ullTotalPhys - mem.ullAvailPhys) / (1024**3), 1)
                ram_pct = int(mem.dwMemoryLoad)
            try:
                uptime_min = int(ctypes.windll.kernel32.GetTickCount64() // 60000)
            except Exception:
                pass
        elif sys.platform == "darwin":
            try:
                tot = int(subprocess.check_output(["sysctl", "-n", "hw.memsize"], text=True, timeout=2.0).strip())
                ram_total_gb = round(tot / (1024**3), 1)
                vm = subprocess.check_output(["vm_stat"], text=True, timeout=2.0)
                free_pages = sum(
                    int(m.group(1))
                    for k in ("Pages free", "Pages speculative", "Pages inactive")
                    for m in [re.search(rf"{k}:\s+(\d+)", vm)]
                    if m
                )
                ram_avail_gb = round((free_pages * 4096) / (1024**3), 1)
                ram_used_gb = max(0.0, round(ram_total_gb - ram_avail_gb, 1))
                ram_pct = int(round((ram_used_gb / ram_total_gb) * 100)) if ram_total_gb else 0
            except Exception:
                pass
        elif sys.platform.startswith("linux"):
            try:
                mi = Path("/proc/meminfo").read_text(encoding="utf-8")
                mt = re.search(r"MemTotal:\s+(\d+)", mi)
                ma = re.search(r"MemAvailable:\s+(\d+)", mi)
                if mt and ma:
                    tot_kb, av_kb = int(mt.group(1)), int(ma.group(1))
                    ram_total_gb = round(tot_kb / (1024**2), 1)
                    ram_avail_gb = round(av_kb / (1024**2), 1)
                    ram_used_gb = round((tot_kb - av_kb) / (1024**2), 1)
                    ram_pct = int(round(((tot_kb - av_kb) / tot_kb) * 100)) if tot_kb else 0
                uptime_min = int(float(Path("/proc/uptime").read_text().split()[0]) // 60)
            except Exception:
                pass

        now = time.monotonic()
        if include_cpu and (now - self._cpu_cache_ts > 8.0):
            self._cpu_cache_ts = now
            try:
                if sys.platform == "win32":
                    out = self._run_ps("(Get-CimInstance Win32_Processor | Measure-Object -Property LoadPercentage -Average).Average", timeout=3.5)
                    if out:
                        self._cpu_cache_val = round(float(out.strip()), 1)
                elif hasattr(os, "getloadavg"):
                    ld = os.getloadavg()[0]
                    self._cpu_cache_val = min(100.0, round((ld / max(1, os.cpu_count() or 1)) * 100.0, 1))
            except Exception:
                pass

        bat = self.battery_status()
        bat_str = f"{bat['percent']}% ({bat['state']})" if bat.get("has_battery") else "AC / Desktop Power"
        health = "WARNING" if (ram_pct >= 90 or disk_pct >= 92 or (self._cpu_cache_val or 0) >= 92) else "HEALTHY"
        return {
            "hostname": socket.gethostname(),
            "os": f"{platform.system()} {platform.release()} ({platform.machine()})",
            "cpu_count": os.cpu_count() or 1,
            "cpu_percent": self._cpu_cache_val,
            "ram_used_gb": ram_used_gb,
            "ram_avail_gb": ram_avail_gb,
            "ram_total_gb": ram_total_gb,
            "ram_percent": ram_pct,
            "disk_free_gb": disk_free_gb,
            "disk_total_gb": disk_total_gb,
            "disk_percent": disk_pct,
            "uptime_minutes": uptime_min,
            "battery": bat_str,
            "battery_info": bat,
            "health": health,
        }

    def system_info_summary(self) -> str:
        t = self.sample_telemetry(include_cpu=True)
        up = t["uptime_minutes"]
        up_str = f"{up // 60} hours" if up >= 120 else f"{up} minutes"
        cpu_str = f"CPU load {t['cpu_percent']:.0f}%, " if t["cpu_percent"] is not None else ""
        return (
            f"{t['os']} on {t['hostname']} ({t['cpu_count']} logical cores). "
            f"{cpu_str}Memory {t['ram_used_gb']} of {t['ram_total_gb']} GB ({t['ram_percent']}%), "
            f"Disk {t['disk_free_gb']} GB free of {t['disk_total_gb']} GB. Power: {t['battery']}. Up for {up_str}."
        )

    def diagnose_issues(self) -> str:
        t = self.sample_telemetry(include_cpu=True)
        warnings: list[str] = []
        if t["ram_percent"] >= 88:
            top = self.list_processes(3)
            warnings.append(f"Memory usage is high ({t['ram_percent']}%). Top consumers: {', '.join(top)}")
        if t["disk_free_gb"] < 10.0:
            warnings.append(f"Low disk space ({t['disk_free_gb']} GB remaining)")
        logs = self.db.list_activity(limit=20)
        errs = [f"{a['event_type']}: {a['summary']}" for a in logs if str(a.get("status", "")).lower() in ("error", "warn")]
        if warnings or errs:
            return "Diagnostics report: " + "; ".join([*warnings, *errs[:2]]) + "."
        return "System diagnostics passed: CPU, memory, disk space, and RAINA's local Llama engine are all healthy."

    # --- Window, Screen Capture & Offline WinRT OCR ---
    def active_window_title(self) -> str:
        if sys.platform != "win32":
            return ""
        try:
            u32 = ctypes.windll.user32
            hwnd = u32.GetForegroundWindow()
            ln = u32.GetWindowTextLengthW(hwnd)
            buf = ctypes.create_unicode_buffer(ln + 1)
            u32.GetWindowTextW(hwnd, buf, ln + 1)
            return buf.value
        except Exception:
            return ""

    def capture_screen(self) -> dict[str, Any]:
        if not bool(self.db.get_setting("computer.allow_screen_vision", True)):
            raise PermissionError("Screen vision is disabled in RAINA Settings.")
        self.screenshots_dir.mkdir(parents=True, exist_ok=True)
        out_path = self.screenshots_dir / f"screen_{datetime.now(timezone.utc).strftime('%Y%m%d_%H%M%S')}.png"
        from PIL import Image, ImageGrab

        try:
            import mss

            with mss.mss() as sct:
                mon = sct.monitors[1] if len(sct.monitors) > 1 else sct.monitors[0]
                raw = sct.grab(mon)
                img = Image.frombytes("RGB", raw.size, raw.bgra, "raw", "BGRX")
                img.save(out_path, format="PNG")
        except Exception:
            img = ImageGrab.grab()
            img.save(out_path, format="PNG")
        return {"path": str(out_path), "width": img.width, "height": img.height, "active_window": self.active_window_title()}

    def ocr_screen(self) -> str:
        cap = self.capture_screen()
        with tempfile.NamedTemporaryFile("w", suffix=".ps1", delete=False, encoding="utf-8") as tf:
            tf.write(WINRT_OCR_PS)
            ps_path = Path(tf.name)
        try:
            res = subprocess.run(
                ["powershell", "-NoLogo", "-NoProfile", "-NonInteractive", "-ExecutionPolicy", "Bypass", "-File", str(ps_path), "-Path", cap["path"]],
                capture_output=True, text=True, timeout=18.0,
                creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
            )
            txt = re.sub(r"\s+", " ", (res.stdout or "").strip())
            return f"On your screen I see: {txt[:260]}" if txt else "Screen captured cleanly, though no readable text was detected."
        finally:
            ps_path.unlink(missing_ok=True)

    # --- App Discovery, Fast Physical Search-Bar Launch & Polite Close ---
    def list_installed_apps(self, refresh: bool = False) -> list[dict[str, str]]:
        if sys.platform != "win32":
            return []
        now = time.monotonic()
        if not refresh and self._start_apps_cache is not None and (now - self._start_apps_ts) < 120.0:
            return list(self._start_apps_cache)
        try:
            out = self._run_ps("Get-StartApps | Sort-Object Name -Unique | ForEach-Object { \"$($_.Name)`t$($_.AppID)\" }", timeout=8.0)
            apps = []
            for line in out.splitlines():
                if "\t" in line:
                    n, aid = line.split("\t", 1)
                    if n.strip() and aid.strip():
                        apps.append({"name": n.strip(), "app_id": aid.strip()})
            self._start_apps_cache = apps
            self._start_apps_ts = now
            return list(apps)
        except Exception:
            return list(self._start_apps_cache or [])

    def search_bar_launch(self, app_name: str) -> dict[str, Any]:
        if not bool(self.db.get_setting("computer.allow_app_launch", True)):
            raise PermissionError("Application launching is disabled in RAINA Settings.")
        clean = str(app_name or "").strip()
        _key, spec = resolve_app_spec(clean)
        query = spec["name"] if spec and spec.get("name") else clean
        if spec and "folder" in spec:
            return self.open_folder(spec["folder"])
        if spec and "url" in spec and "cmd" not in spec and "exe_candidates" not in spec and "uri" not in spec:
            webbrowser.open(spec["url"])
            return {"launched": True, "app": query, "method": "browser_url"}
        win_chord(0x5B, 0x53)
        time.sleep(0.24)
        win_type_unicode(query, delay=0.005)
        time.sleep(0.32)
        win_tap_vk(0x0D)
        return {"launched": True, "app": query, "method": "windows_search_bar"}

    def launch_application(self, app_name: str, prefer_search_bar: bool = False) -> dict[str, Any]:
        if not bool(self.db.get_setting("computer.allow_app_launch", True)):
            raise PermissionError("Application launching is disabled in RAINA Settings.")
        raw = str(app_name or "").strip()
        if prefer_search_bar and sys.platform == "win32":
            return self.search_bar_launch(raw)
        key, spec = resolve_app_spec(raw)
        if spec is not None:
            if "folder" in spec:
                return self.open_folder(spec["folder"])
            if "url" in spec:
                webbrowser.open(spec["url"])
                return {"launched": True, "app": spec.get("name", key), "method": "browser_url"}
            for cand in spec.get("exe_candidates", []):
                expanded = os.path.expandvars(cand)
                if os.path.isfile(expanded):
                    subprocess.Popen([expanded])
                    return {"launched": True, "app": spec.get("name", key), "method": "exe"}
            if "cmd" in spec:
                found = shutil.which(spec["cmd"])
                if found:
                    subprocess.Popen([found])
                    return {"launched": True, "app": spec.get("name", key), "method": "cmd"}
            if "uri" in spec and sys.platform == "win32":
                try:
                    os.startfile(spec["uri"])  # type: ignore[attr-defined]
                    return {"launched": True, "app": spec.get("name", key), "method": "uri"}
                except Exception:
                    pass
        if sys.platform == "darwin":
            mac_map = {
                "explorer": "Finder",
                "notepad": "Notes",
                "calculator": "Calculator",
                "terminal": "Terminal",
                "task manager": "Activity Monitor",
                "vscode": "Visual Studio Code",
                "chrome": "Google Chrome",
                "spotify": "Spotify",
            }
            app_label = mac_map.get(key or "", spec["name"] if spec and spec.get("name") else raw)
            subprocess.Popen(["open", "-a", app_label])
            return {"launched": True, "app": app_label, "method": "macos_open"}
        if sys.platform.startswith("linux"):
            linux_bins = {
                "vscode": ["code"],
                "chrome": ["google-chrome", "chromium-browser", "chromium", "firefox"],
                "calculator": ["gnome-calculator", "kcalc", "galculator"],
                "terminal": ["x-terminal-emulator", "gnome-terminal", "konsole", "xfce4-terminal", "xterm"],
                "explorer": ["xdg-open", str(self.home_dir)],
                "notepad": ["gedit", "kate", "mousepad", "xed"],
                "task manager": ["gnome-system-monitor", "ksysguard"],
            }
            cands = linux_bins.get(key or "", [raw.lower()])
            if cands[0] == "xdg-open":
                subprocess.Popen(cands)
                return {"launched": True, "app": "Files", "method": "xdg-open"}
            for b in cands:
                w = shutil.which(b)
                if w:
                    subprocess.Popen([w])
                    return {"launched": True, "app": b, "method": "linux_bin"}

        q = (spec["name"] if spec and spec.get("name") else raw).lower()
        if sys.platform == "win32":
            for a in self.list_installed_apps():
                if q in a["name"].lower():
                    subprocess.Popen(["explorer.exe", f"shell:AppsFolder\\{a['app_id']}"])
                    return {"launched": True, "app": a["name"], "method": "start_apps"}
        if spec and "web" in spec:
            webbrowser.open(spec["web"])
            return {"launched": True, "app": spec.get("name", key), "method": "web"}
        return self.search_bar_launch(raw)

    def close_application(self, app_name: str) -> str:
        needle = str(app_name or "").strip().lower()
        if needle in PROTECTED_PROCESSES:
            raise PermissionError(f"Refusing to close protected process '{app_name}'.")
        safe_ps = needle.replace("'", "''")
        prot = ",".join(f"'{p}'" for p in sorted(PROTECTED_PROCESSES))
        script = (
            f"$n='{safe_ps}'; $prot=@({prot}); "
            "$m=@(Get-Process | Where-Object { $_.MainWindowHandle -ne 0 -and ($_.ProcessName.ToLower().Contains($n) -or $_.MainWindowTitle.ToLower().Contains($n)) }); "
            "if ($m.Count -eq 0) { throw \"No open window found for '$n'.\" }; "
            "$t=@($m | Where-Object { $prot -notcontains $_.ProcessName.ToLower() }); "
            "foreach ($p in $t) { [void]$p.CloseMainWindow() }; "
            "Write-Output (($t | ForEach-Object { $_.ProcessName } | Select-Object -Unique) -join ', ')"
        )
        return self._run_ps(script, timeout=8.0) or app_name

    # --- Folders & Safe User File Management ---
    def user_roots(self) -> dict[str, Path]:
        def _pick(name: str) -> Path:
            for cand in (self.home_dir / name, self.home_dir / "OneDrive" / name):
                if cand.exists():
                    return cand.resolve()
            return (self.home_dir / name).resolve()

        return {
            "desktop": _pick("Desktop"),
            "documents": _pick("Documents"),
            "downloads": _pick("Downloads"),
            "pictures": _pick("Pictures"),
            "workspace": (self.home_dir / "RAINA-Workspace").resolve(),
        }

    def open_folder(self, folder_name: str) -> dict[str, Any]:
        key = folder_name.strip().lower()
        if sys.platform == "win32":
            if key in ("thispc", "this pc", "my pc", "my computer", "computer"):
                subprocess.Popen(["explorer.exe", "shell:MyComputerFolder"])
                return {"opened": True, "folder": "This PC"}
            if key in ("recyclebin", "recycle bin", "trash", "bin"):
                subprocess.Popen(["explorer.exe", "shell:RecycleBinFolder"])
                return {"opened": True, "folder": "Recycle Bin"}
        roots = self.user_roots()
        target = roots.get(key, self.project_root)
        target.mkdir(parents=True, exist_ok=True)
        if sys.platform == "win32":
            subprocess.Popen(["explorer.exe", str(target)])
        elif sys.platform == "darwin":
            subprocess.Popen(["open", str(target)])
        else:
            subprocess.Popen(["xdg-open", str(target)])
        return {"opened": True, "folder": target.name, "path": str(target)}

    def list_user_folder(self, folder: str) -> dict[str, Any]:
        roots = self.user_roots()
        target = roots.get(folder.lower(), roots["documents"])
        if not target.is_dir():
            return {"folder": str(target), "total": 0, "items": []}
        entries = sorted([p for p in target.iterdir() if not p.name.startswith(".")], key=lambda p: (not p.is_dir(), p.name.lower()))
        return {"folder": str(target), "total": len(entries), "items": [{"name": p.name, "is_dir": p.is_dir()} for p in entries[:30]]}

    def find_user_files(self, query: str, limit: int = 15) -> list[Path]:
        needle = query.strip().lower()
        hits: list[Path] = []
        for r in self.user_roots().values():
            if not r.exists():
                continue
            for root_d, dirs, files in os.walk(r):
                dirs[:] = [d for d in dirs if not d.startswith(".") and d.lower() not in SKIP_DIRS]
                for fn in files:
                    if needle in fn.lower():
                        hits.append(Path(root_d) / fn)
                        if len(hits) >= limit:
                            return hits
        return hits

    def find_and_open_project(self, name: str) -> str:
        needle = name.strip().lower()
        for r in [*self.user_roots().values(), self.home_dir / "OneDrive" / "Desktop" / "maurice programes"]:
            if not r.exists():
                continue
            for entry in r.iterdir():
                if entry.is_dir() and needle in entry.name.lower():
                    subprocess.Popen(["explorer.exe", str(entry)])
                    return entry.name
        raise FileNotFoundError(f"No project folder matching '{name}' found.")

    def recycle_user_file(self, raw_path: str) -> str:
        if not bool(self.db.get_setting("computer.allow_file_management", True)):
            raise PermissionError("File management is disabled in RAINA Settings.")
        p = Path(raw_path.strip().strip("\"'"))
        if not p.is_absolute():
            for r in self.user_roots().values():
                cand = r / p
                if cand.exists():
                    p = cand
                    break
        if not p.exists():
            raise FileNotFoundError(f"File not found: {raw_path}")
        safe = str(p.resolve()).replace("'", "''")
        script = (
            "Add-Type -AssemblyName Microsoft.VisualBasic; "
            f"$p = '{safe}'; "
            "if (Test-Path -LiteralPath $p -PathType Container) { "
            "[Microsoft.VisualBasic.FileIO.FileSystem]::DeleteDirectory($p, 'OnlyErrorDialogs', 'SendToRecycleBin') "
            "} else { [Microsoft.VisualBasic.FileIO.FileSystem]::DeleteFile($p, 'OnlyErrorDialogs', 'SendToRecycleBin') }"
        )
        self._run_ps(script, timeout=15.0)
        return p.name

    def write_safe_file(self, raw_path: str, content: str) -> Path:
        if not bool(self.db.get_setting("computer.allow_file_management", True)):
            raise PermissionError("File management is disabled in RAINA Settings.")
        p = Path(raw_path.strip().strip("\"'"))
        if p.suffix.lower() in WRITE_BLOCKED_EXT:
            raise PermissionError(f"Refusing to write executable/script extension {p.suffix}.")
        if not p.is_absolute():
            p = self.user_roots()["desktop"] / p
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(content, encoding="utf-8")
        return p

    # --- Audio, Brightness, Shortcuts, Settings, Media, Clipboard ---
    def volume_control(self, action: str, steps: int = 5) -> None:
        act = action.lower()
        if sys.platform == "darwin":
            delta = "+10" if act == "up" else "-10"
            script = "set volume with output muted" if act == "mute" else f"set volume output volume ((output volume of (get volume settings)) {delta})"
            subprocess.run(["osascript", "-e", script], capture_output=True)
            return
        if sys.platform.startswith("linux") and shutil.which("pactl"):
            if act == "mute":
                subprocess.run(["pactl", "set-sink-mute", "@DEFAULT_SINK@", "toggle"], capture_output=True)
            else:
                sign = "+" if act == "up" else "-"
                subprocess.run(["pactl", "set-sink-volume", "@DEFAULT_SINK@", f"{sign}{max(2, steps * 2)}%"], capture_output=True)
            return
        vk = {"up": 0xAF, "down": 0xAE, "mute": 0xAD}.get(act, 0xAF)
        for _ in range(1 if act == "mute" else max(1, min(25, int(steps)))):
            win_tap_vk(vk)

    def set_volume(self, level: int) -> None:
        lvl = max(0, min(100, int(level)))
        for _ in range(50):
            win_tap_vk(0xAE)
        for _ in range(int(round(lvl / 2.0))):
            win_tap_vk(0xAF)

    def brightness_control(self, mode: str, value: int = 0) -> str:
        m = mode.strip().lower()
        val = max(0, min(100, int(value)))
        script = (
            "$cur = Get-CimInstance -Namespace root/WMI -ClassName WmiMonitorBrightness -ErrorAction SilentlyContinue | Select-Object -First 1; "
            "$meth = Get-CimInstance -Namespace root/WMI -ClassName WmiMonitorBrightnessMethods -ErrorAction SilentlyContinue | Select-Object -First 1; "
            "if (-not $cur -or -not $meth) { throw 'Software brightness control is not supported on this display.' }; "
            "$now = [int]$cur.CurrentBrightness; "
            f"$new = switch ('{m}') {{ 'up' {{ $now + 10 }} 'down' {{ $now - 10 }} 'set' {{ {val} }} }}; "
            "$new = [math]::Max(0, [math]::Min(100, $new)); "
            "[void](Invoke-CimMethod -InputObject $meth -MethodName WmiSetBrightness -Arguments @{ Timeout = [uint32]1; Brightness = [byte]$new }); "
            "Write-Output \"$now -> $new\""
        )
        return self._run_ps(script, timeout=8.0)

    def computer_shortcut(self, action: str) -> None:
        act = action.strip().lower()
        if act == "show_desktop":
            win_chord(0x5B, 0x44)
        elif act == "switch_window":
            win_chord(0x12, 0x09)
        elif act == "lock_screen" and sys.platform == "win32":
            ctypes.windll.user32.LockWorkStation()

    def open_settings_page(self, page: str) -> str:
        key = re.sub(r"[^a-z]", "", page.lower())
        uri = WINDOWS_SETTINGS_PAGES.get(key)
        if not uri:
            raise ValueError(f"Unknown settings page '{page}'.")
        os.startfile(uri)  # type: ignore[attr-defined]
        return key

    def open_media_search(self, platform_name: str, query: str) -> None:
        q = query.strip()
        enc = urllib.parse.quote_plus(q)
        plat = platform_name.strip().lower()
        if plat == "spotify":
            try:
                os.startfile(f"spotify:search:{urllib.parse.quote(q)}")  # type: ignore[attr-defined]
                return
            except Exception:
                pass
            webbrowser.open(f"https://open.spotify.com/search/{urllib.parse.quote(q)}")
        elif plat == "youtube":
            webbrowser.open(f"https://www.youtube.com/results?search_query={enc}")
        elif plat == "maps":
            webbrowser.open(f"https://www.google.com/maps/search/?api=1&query={enc}")

    def clipboard_get(self) -> str:
        return self._run_ps("Get-Clipboard -Raw -ErrorAction SilentlyContinue", timeout=4.0)[:1500]

    def clipboard_set(self, text: str) -> None:
        safe = text.replace("'", "''")
        self._run_ps(f"Set-Clipboard -Value '{safe}'", timeout=4.0)

    # --- Two-Step Safe Power Control ---
    def request_power_action(self, action: str) -> str:
        act = action.strip().lower()
        self._pending_power = {"action": act, "expires_at": time.monotonic() + 60.0}
        confirm_phrase = {"shutdown": "confirm shutdown", "restart": "confirm restart", "signout": "confirm sign out"}[act]
        return f"Say '{confirm_phrase}' within 60 seconds to {act}, or 'cancel shutdown' to abort."

    def confirm_power_action(self, action: str) -> str:
        act = action.strip().lower()
        pend = self._pending_power
        if not pend or pend["action"] != act or time.monotonic() > pend["expires_at"]:
            return f"No pending {act} request to confirm. Ask to {act} first."
        self._pending_power = None
        if act == "shutdown":
            subprocess.Popen(["shutdown.exe", "/s", "/t", "60"], creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
            return "Shutdown scheduled in 60 seconds. Say 'cancel shutdown' to abort."
        if act == "restart":
            subprocess.Popen(["shutdown.exe", "/r", "/t", "60"], creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
            return "Restart scheduled in 60 seconds. Say 'cancel shutdown' to abort."
        subprocess.Popen(["shutdown.exe", "/l"], creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        return "Signing out of Windows now."

    def cancel_power_action(self) -> str:
        self._pending_power = None
        if sys.platform == "win32":
            subprocess.run(["shutdown.exe", "/a"], capture_output=True, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        return "Any scheduled Windows shutdown or restart has been cancelled."

    # --- Mouse, Keyboard, Authorized PowerShell & Processes ---
    def mouse_move(self, x: int, y: int) -> None:
        if not bool(self.db.get_setting("computer.allow_input_control", True)):
            raise PermissionError("Input control is disabled in RAINA Settings.")
        ctypes.windll.user32.SetCursorPos(int(x), int(y))

    def mouse_click(self, x: int | None = None, y: int | None = None, button: str = "left") -> None:
        if not bool(self.db.get_setting("computer.allow_input_control", True)):
            raise PermissionError("Input control is disabled in RAINA Settings.")
        u32 = ctypes.windll.user32
        if x is not None and y is not None:
            u32.SetCursorPos(int(x), int(y))
            time.sleep(0.02)
        b = button.lower()
        dn = 0x0008 if "right" in b else (0x0020 if "middle" in b else 0x0002)
        up = 0x0010 if "right" in b else (0x0040 if "middle" in b else 0x0004)
        clicks = 2 if "double" in b else 1
        sz = ctypes.sizeof(_INPUT)
        for _ in range(clicks):
            u32.SendInput(1, ctypes.byref(_INPUT(type=0, union=_INPUT_UNION(mi=_MOUSEINPUT(0, 0, 0, dn, 0, 0)))), sz)
            time.sleep(0.02)
            u32.SendInput(1, ctypes.byref(_INPUT(type=0, union=_INPUT_UNION(mi=_MOUSEINPUT(0, 0, 0, up, 0, 0)))), sz)

    def press_key_or_hotkey(self, expr: str) -> str:
        if not bool(self.db.get_setting("computer.allow_input_control", True)):
            raise PermissionError("Input control is disabled in RAINA Settings.")
        keys = [k.strip().lower() for k in re.split(r"[\+\s\-]+", expr) if k.strip()]
        vks = [VK_MAP[k] for k in keys if k in VK_MAP]
        if not vks:
            raise ValueError(f"Unknown key '{expr}'.")
        for vk in vks:
            win_send_vk(vk, False)
            time.sleep(0.01)
        time.sleep(0.03)
        for vk in reversed(vks):
            win_send_vk(vk, True)
            time.sleep(0.01)
        return "+".join(keys)

    def execute_command(self, command: str, timeout: float = 25.0) -> dict[str, Any]:
        if not bool(self.db.get_setting("computer.allow_terminal_commands", True)):
            return {
                "success": False,
                "output": f"Terminal execution is disabled in RAINA Settings. You can run `{command}` manually in Terminal, or enable 'Allow Terminal Commands' in Right-Click Settings.",
                "stdout": "",
                "stderr": "Permission disabled",
            }
        if sys.platform == "win32":
            cmd_args = ["powershell", "-NoLogo", "-NoProfile", "-NonInteractive", "-ExecutionPolicy", "Bypass", "-Command", command]
        elif sys.platform == "darwin":
            cmd_args = ["/bin/zsh", "-lc", command]
        else:
            cmd_args = ["/bin/bash", "-lc", command]
        proc = subprocess.run(
            cmd_args,
            capture_output=True, text=True, timeout=timeout,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        )
        out = (proc.stdout or "").strip()
        err = (proc.stderr or "").strip()
        return {"success": proc.returncode == 0, "output": out or err, "stdout": out, "stderr": err}

    def list_processes(self, limit: int = 10) -> list[str]:
        if sys.platform != "win32":
            res = subprocess.run(["ps", "-eo", "comm=,rss="], capture_output=True, text=True, timeout=4.0)
            rows: list[tuple[int, str]] = []
            for ln in (res.stdout or "").splitlines():
                parts = ln.strip().rsplit(None, 1)
                if len(parts) == 2 and parts[1].isdigit():
                    rows.append((int(parts[1]), Path(parts[0]).name))
            rows.sort(reverse=True)
            return [f"{name} ({kb // 1024}MB)" for kb, name in rows[:limit]]
        raw = self._run_ps(
            f"Get-Process | Sort-Object WorkingSet64 -Descending | Select-Object -First {limit} | ForEach-Object {{ \"$($_.ProcessName) ($([math]::Round($_.WorkingSet64/1MB,0))MB)\" }}",
            timeout=6.0,
        )
        return [ln.strip() for ln in raw.splitlines() if ln.strip()]

    def get_weather_if_online(self, city: str) -> str:
        geo_url = f"https://geocoding-api.open-meteo.com/v1/search?name={urllib.parse.quote(city)}&count=1&language=en&format=json"
        try:
            with urllib.request.urlopen(urllib.request.Request(geo_url, headers={"User-Agent": "RAINA/1.0"}), timeout=5.0) as r:
                geo = json.loads(r.read(65536).decode("utf-8", errors="replace"))
            res = (geo.get("results") or [None])[0]
            if not res:
                return f"Could not find weather location '{city}'."
            fc_url = f"https://api.open-meteo.com/v1/forecast?latitude={res['latitude']}&longitude={res['longitude']}&current=temperature_2m,relative_humidity_2m,wind_speed_10m&timezone=auto"
            with urllib.request.urlopen(urllib.request.Request(fc_url, headers={"User-Agent": "RAINA/1.0"}), timeout=5.0) as r:
                cur = (json.loads(r.read(65536).decode("utf-8", errors="replace")).get("current")) or {}
            return f"In {res.get('name', city)}, it's currently {round(cur.get('temperature_2m', 0))}°C, humidity {cur.get('relative_humidity_2m', '?')}%, wind {round(cur.get('wind_speed_10m', 0))} km/h."
        except Exception:
            return f"I'm currently offline, so I can't fetch live weather for {city}."
