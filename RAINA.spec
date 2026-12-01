# -*- mode: python ; coding: utf-8 -*-
"""Cross-Platform Standalone PyInstaller Specification for RAINA (`RAINA.spec`).

Author: Arinde Maurice
Supports:
- Windows (`win32`) : Standalone `RAINA.exe` + dual-bundled Tcl/Tk 8.6.15 (`_tcl_data` + `lib/tcl8.6`)
- macOS (`darwin`)  : Native `RAINA.app` Cocoa application bundle (`.icns` + `Info.plist` microphone permission)
- Linux (`linux`)   : Standalone ELF64 `RAINA` desktop bundle (for `.AppImage`, `.deb`, and `.tar.gz`)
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
        raise SystemExit(f"FATAL: Missing Tcl 8.6 init.tcl at {tcl86_dir / 'init.tcl'}. Build with a complete Python 3.13 installation.")
    if not (tk86_dir / "tk.tcl").is_file():
        raise SystemExit(f"FATAL: Missing Tk 8.6 tk.tcl at {tk86_dir / 'tk.tcl'}. Build with a complete Python 3.13 installation.")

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

icns_path = os.path.join(root, "robot", "appearance", "assets", "raina.icns")
ico_path = os.path.join(root, "robot", "appearance", "assets", "raina_icon.ico")
if sys.platform == "darwin" and os.path.isfile(icns_path):
    icon_arg = [icns_path]
elif os.path.isfile(ico_path):
    icon_arg = [ico_path]
else:
    icon_arg = None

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
    [],
    exclude_binaries=True,
    name="RAINA",
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=(sys.platform == "win32"),
    console=False,
    disable_windowed_traceback=False,
    argv_emulation=(sys.platform == "darwin"),
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
    version=ver_file,
    icon=icon_arg,
)
coll = COLLECT(
    exe,
    a.binaries,
    a.datas,
    strip=False,
    upx=(sys.platform == "win32"),
    upx_exclude=["tcl86t.dll", "tk86t.dll", "_tkinter.pyd", "python313.dll", "python3.dll"],
    name="RAINA",
)

if sys.platform == "darwin":
    app = BUNDLE(
        coll,
        name="RAINA.app",
        icon=icns_path if os.path.isfile(icns_path) else None,
        bundle_identifier="com.arindemaurice.raina",
        info_plist={
            "CFBundleName": "RAINA",
            "CFBundleDisplayName": "RAINA",
            "CFBundleShortVersionString": "1.0.0",
            "CFBundleVersion": "1.0.0",
            "NSHighResolutionCapable": True,
            "NSMicrophoneUsageDescription": "RAINA uses the microphone locally for offline voice conversation and barge-in.",
            "NSLocalNetworkUsageDescription": "RAINA uses local Wi-Fi only to sync with your phone when sharing the same Wi-Fi.",
        },
    )
