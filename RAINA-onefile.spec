# -*- mode: python ; coding: utf-8 -*-
"""Single-File Standalone Windows PyInstaller Specification for RAINA (`RAINA-onefile.spec`).

Author: Arinde Maurice
Produces ONE self-contained Windows executable: `RAINA-1.1.0-win-x64.exe`
- Bundles Tcl/Tk 8.6 (`_tcl_data`, `_tk_data`, `lib/tcl8.6`, `lib/tk8.6`, `tcl8`, `dde1.4`, `reg1.3`)
- Bundles `tcl86t.dll`, `tk86t.dll`, `_tkinter.pyd`, `zlib1.dll`, `libffi-8.dll`
- Bundles all robot avatars (`robot/appearance/assets` and `robot/appearance/photo`)
- Bundles compiled Rust Stage 3 binaries (`raina-agent.exe`, `raina-ai.exe`, `raina-hardware.exe`) if present
- Bundles `faster_whisper`, `ctranslate2`, `tokenizers`, `sounddevice`, `pystray`, `mss`
- Uses `upx=False` to minimize Windows Defender false positives and preserve DLL integrity.
"""

import os
from pathlib import Path
import sys
from PyInstaller.utils.hooks import collect_all

root = os.path.abspath(SPECPATH)
base_prefix = Path(getattr(sys, "base_prefix", sys.prefix)).resolve()

datas = [
    (os.path.join(root, "robot", "appearance", "assets"), "robot/appearance/assets"),
    (os.path.join(root, "robot", "appearance", "photo"), "robot/appearance/photo"),
]
binaries = []

if sys.platform == "win32":
    tcl_root = base_prefix / "tcl"
    dlls_root = base_prefix / "DLLs"
    tcl86_dir = tcl_root / "tcl8.6"
    tk86_dir = tcl_root / "tk8.6"
    if not (tcl86_dir / "init.tcl").is_file():
        raise SystemExit(
            f"FATAL: Missing Tcl 8.6 init.tcl at {tcl86_dir / 'init.tcl'}. "
            "Build with a complete Python 3.x + Tcl/Tk installation."
        )
    if not (tk86_dir / "tk.tcl").is_file():
        raise SystemExit(
            f"FATAL: Missing Tk 8.6 tk.tcl at {tk86_dir / 'tk.tcl'}. "
            "Build with a complete Python 3.x + Tcl/Tk installation."
        )

    datas += [
        (str(tcl86_dir), "_tcl_data"),
        (str(tk86_dir), "_tk_data"),
        (str(tcl86_dir), "lib/tcl8.6"),
        (str(tk86_dir), "lib/tk8.6"),
    ]
    for extra_tcl_sub in ("tcl8", "dde1.4", "reg1.3"):
        sub_path = tcl_root / extra_tcl_sub
        if sub_path.is_dir():
            datas.append((str(sub_path), extra_tcl_sub))
            datas.append((str(sub_path), f"lib/{extra_tcl_sub}"))

    for dll_name in ("tcl86t.dll", "tk86t.dll", "_tkinter.pyd", "zlib1.dll", "libffi-8.dll"):
        dll_path = dlls_root / dll_name
        if dll_path.is_file():
            binaries.append((str(dll_path), "."))

    # Bundle compiled Rust Stage 3 engines directly inside the single-file EXE under bin/
    for rbin in ("raina-agent.exe", "raina-ai.exe", "raina-hardware.exe"):
        rpath = Path(root) / "target" / "release" / rbin
        if rpath.is_file():
            binaries.append((str(rpath), "bin"))

hiddenimports = [
    "_tkinter",
    "PIL._tkinter_finder",
    "tkinter",
    "tkinter.ttk",
    "tkinter.colorchooser",
    "tkinter.filedialog",
    "tkinter.messagebox",
    "tkinter.simpledialog",
    "apps.desktop_companion.robot_window",
    "apps.desktop_companion.settings_panel",
    "apps.desktop_companion.mobile_bridge",
    "apps.desktop_companion.system_bridge",
    "apps.desktop_companion.computer_control",
    "apps.desktop_companion.voice_engine",
    "apps.desktop_companion.chassis_renderer",
    "apps.desktop_companion.database_store",
    "apps.desktop_companion.runtime_paths",
]

for pkg in ("faster_whisper", "ctranslate2", "tokenizers", "sounddevice", "pystray", "mss"):
    try:
        ret = collect_all(pkg)
        datas += ret[0]
        binaries += ret[1]
        hiddenimports += ret[2]
    except Exception:
        pass

ico_path = os.path.join(root, "robot", "appearance", "assets", "raina_icon.ico")
icon_arg = [ico_path] if os.path.isfile(ico_path) else None
rthook_tcltk = os.path.join(root, "packaging", "pyi_rth_tcltk.py")
ver_file = os.path.join(root, "packaging", "raina_version_info.txt") if sys.platform == "win32" else None

a = Analysis(
    [os.path.join(root, "apps", "desktop_companion", "main.py")],
    pathex=[root],
    binaries=binaries,
    datas=datas,
    hiddenimports=hiddenimports,
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[rthook_tcltk],
    excludes=[],
    noarchive=False,
    optimize=0,
)
pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    a.binaries,
    a.datas,
    [],
    name="RAINA-1.1.0-win-x64",
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=False,
    upx_exclude=[],
    runtime_tmpdir=None,
    console=False,
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
    version=ver_file,
    icon=icon_arg,
)
