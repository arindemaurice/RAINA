# -*- mode: python ; coding: utf-8 -*-
import os
from PyInstaller.utils.hooks import collect_all

root = os.path.abspath('.')

datas = [
    (os.path.join(root, 'robot', 'appearance', 'assets'), 'robot/appearance/assets'),
    (os.path.join(root, 'robot', 'appearance', 'photo'), 'robot/appearance/photo'),
]
binaries = []
hiddenimports = [
    'PIL._tkinter_finder',
    'tkinter',
    'tkinter.ttk',
    'tkinter.colorchooser',
    'tkinter.filedialog',
    'tkinter.messagebox',
    'tkinter.simpledialog',
    'apps.desktop_companion.robot_window',
    'apps.desktop_companion.settings_panel',
    'apps.desktop_companion.mobile_bridge',
    'apps.desktop_companion.system_bridge',
    'apps.desktop_companion.computer_control',
    'apps.desktop_companion.voice_engine',
    'apps.desktop_companion.chassis_renderer',
    'apps.desktop_companion.database_store',
    'apps.desktop_companion.runtime_paths',
]

for pkg in ('faster_whisper', 'ctranslate2', 'tokenizers', 'sounddevice', 'pystray', 'mss'):
    try:
        ret = collect_all(pkg)
        datas += ret[0]
        binaries += ret[1]
        hiddenimports += ret[2]
    except Exception:
        pass

icon_path = os.path.join(root, 'robot', 'appearance', 'assets', 'raina_icon.ico')
icon_arg = [icon_path] if os.path.isfile(icon_path) else None

a = Analysis(
    [os.path.join(root, 'apps', 'desktop_companion', 'main.py')],
    pathex=[root],
    binaries=binaries,
    datas=datas,
    hiddenimports=hiddenimports,
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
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
    name='RAINA',
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=True,
    console=False,
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
    version=os.path.join(root, 'packaging', 'raina_version_info.txt'),
    icon=icon_arg,
)
coll = COLLECT(
    exe,
    a.binaries,
    a.datas,
    strip=False,
    upx=True,
    upx_exclude=[],
    name='RAINA',
)
