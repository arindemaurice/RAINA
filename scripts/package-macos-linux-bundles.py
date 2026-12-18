"""Packages installable macOS (`.dmg`, `.app`, `.zip`) and Linux (`.deb`, `.run`, `.tar.gz`) applications (`scripts/package-macos-linux-bundles.py`).

Author: Arinde Maurice
Produces:
- dist/macos/RAINA.app
- dist/macos/RAINA-1.1.0-macOS.dmg           (ISO-9660 disk image mountable natively by macOS DiskImageMounter)
- dist/macos/RAINA-1.1.0-macOS-Universal.zip (POSIX-mode-preserving macOS app zip)
- dist/macos/Install-RAINA-macOS.command
- dist/macos/SHA256SUMS.txt
- dist/linux/RAINA_1.1.0_amd64.deb           (Standard Debian/Ubuntu .deb package: ar + control.tar.gz + data.tar.gz)
- dist/linux/RAINA-1.1.0-Linux-x86_64.run    (Self-extracting offline Linux installer)
- dist/linux/RAINA-1.1.0-Linux-Portable.tar.gz
- dist/linux/arch/PKGBUILD                   (Arch Linux / Manjaro / EndeavourOS recipe)
- dist/linux/SHA256SUMS.txt
- dist/windows/RAINA-1.1.0-Windows-QuickLaunch.zip (Lightweight Windows quick-launch + One-EXE downloader zip)
"""

from __future__ import annotations

import hashlib
import io
import os
from pathlib import Path
import shutil
import struct
import tarfile
import tempfile
import time
import zipfile

from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
MACOS_DIST = ROOT / "dist" / "macos"
LINUX_DIST = ROOT / "dist" / "linux"
WINDOWS_DIST = ROOT / "dist" / "windows"
VERSION = "1.1.0"


def build_icns(src_png: Path, out_icns: Path) -> None:
    """Build a genuine Apple .icns icon containing PNG-encoded ic07 (128), ic08 (256), and ic09 (512) chunks."""
    base = Image.open(src_png).convert("RGBA")
    chunks: list[bytes] = []
    for ostype, px in ((b"ic07", 128), (b"ic08", 256), (b"ic09", 512)):
        im = base.resize((px, px), Image.Resampling.LANCZOS)
        buf = io.BytesIO()
        im.save(buf, format="PNG", optimize=True)
        png_bytes = buf.getvalue()
        chunks.append(ostype + struct.pack(">I", 8 + len(png_bytes)) + png_bytes)
    body = b"".join(chunks)
    out_icns.parent.mkdir(parents=True, exist_ok=True)
    out_icns.write_bytes(b"icns" + struct.pack(">I", 8 + len(body)) + body)


def copy_app_payload(dest_app_root: Path) -> None:
    """Copy clean cross-platform Python & appearance assets (LF line endings for scripts)."""
    dest_app_root.mkdir(parents=True, exist_ok=True)
    (dest_app_root / "apps").mkdir(parents=True, exist_ok=True)
    (dest_app_root / "apps" / "__init__.py").write_text("", encoding="utf-8", newline="\n")

    dc_dest = dest_app_root / "apps" / "desktop_companion"
    dc_dest.mkdir(parents=True, exist_ok=True)
    for py in sorted((ROOT / "apps" / "desktop_companion").glob("*.py")):
        txt = py.read_text(encoding="utf-8")
        (dc_dest / py.name).write_text(txt, encoding="utf-8", newline="\n")

    pkg_dest = dest_app_root / "packaging"
    pkg_dest.mkdir(parents=True, exist_ok=True)
    for fn in ("pyi_rth_tcltk.py",):
        src = ROOT / "packaging" / fn
        if src.is_file():
            (pkg_dest / fn).write_text(src.read_text(encoding="utf-8"), encoding="utf-8", newline="\n")

    for rel_dir in ("robot/appearance/assets", "robot/appearance/photo"):
        d_out = dest_app_root / rel_dir
        d_out.mkdir(parents=True, exist_ok=True)
        for f in (ROOT / rel_dir).iterdir():
            if f.is_file():
                shutil.copy2(f, d_out / f.name)

    for doc in ("LICENSE", "README.md"):
        if (ROOT / doc).is_file():
            shutil.copy2(ROOT / doc, dest_app_root / doc)


# --- Minimal Pure-Python ISO-9660 Disk Image Writer for macOS .dmg ---
def build_iso9660_dmg(stage_dir: Path, out_dmg: Path, vol_id: str = "RAINA_1_0_0") -> None:
    """Builds a standard ECMA-119 ISO-9660 Level-2 image (.dmg) mountable natively by macOS DiskImageMounter."""
    SECTOR = 2048

    class Node:
        def __init__(self, name: str, is_dir: bool, src: Path | None = None) -> None:
            self.name = name
            self.is_dir = is_dir
            self.src = src
            self.children: list[Node] = []
            self.parent: Node | None = None
            self.lba = 0
            self.size = 0
            self.path_idx = 1

    def scan(p: Path, name: str) -> Node:
        n = Node(name, p.is_dir(), None if p.is_dir() else p)
        if p.is_dir():
            for child in sorted(p.iterdir(), key=lambda x: x.name.upper()):
                cn = scan(child, child.name)
                cn.parent = n
                n.children.append(cn)
        else:
            n.size = p.stat().st_size
        return n

    root_node = scan(stage_dir, "")
    root_node.parent = root_node

    # Breadth-first directory list for Path Table
    dirs: list[Node] = [root_node]
    queue = [root_node]
    while queue:
        cur = queue.pop(0)
        for ch in cur.children:
            if ch.is_dir:
                ch.path_idx = len(dirs) + 1
                dirs.append(ch)
                queue.append(ch)

    def iso_id(name: str, is_dir: bool) -> bytes:
        clean = "".join(c if (c.isalnum() or c in "._-") else "_" for c in name)
        if not clean:
            clean = "FILE"
        if not is_dir:
            clean = clean[:28] + ";1"
        else:
            clean = clean[:30]
        return clean.encode("ascii")

    def dir_record(lba: int, size: int, is_dir: bool, ident: bytes) -> bytes:
        flags = 0x02 if is_dir else 0x00
        t = time.gmtime()
        dt = bytes([t.tm_year - 1900, t.tm_mon, t.tm_mday, t.tm_hour, t.tm_min, t.tm_sec, 0])
        rec_len = 33 + len(ident) + (1 if len(ident) % 2 == 0 else 0)
        buf = bytearray(rec_len)
        buf[0] = rec_len
        buf[2:6] = struct.pack("<I", lba)
        buf[6:10] = struct.pack(">I", lba)
        buf[10:14] = struct.pack("<I", size)
        buf[14:18] = struct.pack(">I", size)
        buf[18:25] = dt
        buf[25] = flags
        buf[28:30] = struct.pack("<H", 1)
        buf[30:32] = struct.pack(">H", 1)
        buf[32] = len(ident)
        buf[33 : 33 + len(ident)] = ident
        return bytes(buf)

    # First pass: compute directory sizes & LBA layout
    # Sectors 0..15: System Area, 16: PVD, 17: VDST, 18: PathTable-L, 19: PathTable-M, 20+: Dirs, then Files
    next_lba = 20

    def calc_dir_sectors(d: Node) -> int:
        pos = 68  # '.' and '..' records (34 bytes each)
        sectors = 1
        for ch in d.children:
            ident = iso_id(ch.name, ch.is_dir)
            rlen = 33 + len(ident) + (1 if len(ident) % 2 == 0 else 0)
            if pos + rlen > SECTOR:
                sectors += 1
                pos = 0
            pos += rlen
        return sectors

    for d in dirs:
        d.lba = next_lba
        secs = calc_dir_sectors(d)
        d.size = secs * SECTOR
        next_lba += secs

    files: list[Node] = []

    def collect_files(d: Node) -> None:
        for ch in d.children:
            if ch.is_dir:
                collect_files(ch)
            else:
                ch.lba = next_lba_ref[0]
                secs = (ch.size + SECTOR - 1) // SECTOR if ch.size > 0 else 0
                next_lba_ref[0] += max(1, secs) if ch.size > 0 else 0
                files.append(ch)

    next_lba_ref = [next_lba]
    collect_files(root_node)
    total_sectors = next_lba_ref[0]

    # Build Path Tables (L and M)
    pt_l = bytearray()
    pt_m = bytearray()
    for d in dirs:
        ident = b"\x00" if d is root_node else iso_id(d.name, True)
        ln = len(ident)
        parent_idx = d.parent.path_idx if d.parent else 1
        pt_l += bytes([ln, 0]) + struct.pack("<I", d.lba) + struct.pack("<H", parent_idx) + ident + (b"\x00" if ln % 2 else b"")
        pt_m += bytes([ln, 0]) + struct.pack(">I", d.lba) + struct.pack(">H", parent_idx) + ident + (b"\x00" if ln % 2 else b"")

    pt_size = len(pt_l)

    # Build Primary Volume Descriptor (Sector 16)
    pvd = bytearray(SECTOR)
    pvd[0] = 1
    pvd[1:6] = b"CD001"
    pvd[6] = 1
    pvd[8:40] = b"APPLE MACOS                     "
    vid = vol_id[:32].ljust(32).encode("ascii")
    pvd[40:72] = vid
    pvd[80:84] = struct.pack("<I", total_sectors)
    pvd[84:88] = struct.pack(">I", total_sectors)
    pvd[120:122] = struct.pack("<H", 1)
    pvd[122:124] = struct.pack(">H", 1)
    pvd[124:126] = struct.pack("<H", 1)
    pvd[126:128] = struct.pack(">H", 1)
    pvd[128:130] = struct.pack("<H", SECTOR)
    pvd[130:132] = struct.pack(">H", SECTOR)
    pvd[132:136] = struct.pack("<I", pt_size)
    pvd[136:140] = struct.pack(">I", pt_size)
    pvd[140:144] = struct.pack("<I", 18)
    pvd[148:152] = struct.pack(">I", 19)
    root_rec = dir_record(root_node.lba, root_node.size, True, b"\x00")
    pvd[156 : 156 + len(root_rec)] = root_rec
    pvd[318:446] = b"ARINDE MAURICE".ljust(128, b" ")
    now_str = time.strftime("%Y%m%d%H%M%S00", time.gmtime()).encode("ascii") + b"\x00"
    pvd[813:830] = now_str
    pvd[830:847] = now_str
    pvd[881] = 1

    vdst = bytearray(SECTOR)
    vdst[0] = 255
    vdst[1:6] = b"CD001"
    vdst[6] = 1

    out_dmg.parent.mkdir(parents=True, exist_ok=True)
    with out_dmg.open("wb") as fp:
        fp.write(b"\x00" * (16 * SECTOR))
        fp.write(pvd)
        fp.write(vdst)
        fp.write(bytes(pt_l).ljust(SECTOR, b"\x00")[:SECTOR])
        fp.write(bytes(pt_m).ljust(SECTOR, b"\x00")[:SECTOR])

        for d in dirs:
            sec_buf = bytearray()
            cur_sec = bytearray()
            cur_sec += dir_record(d.lba, d.size, True, b"\x00")
            p_node = d.parent or d
            cur_sec += dir_record(p_node.lba, p_node.size, True, b"\x01")
            for ch in d.children:
                rec = dir_record(ch.lba, ch.size, ch.is_dir, iso_id(ch.name, ch.is_dir))
                if len(cur_sec) + len(rec) > SECTOR:
                    sec_buf += cur_sec.ljust(SECTOR, b"\x00")
                    cur_sec = bytearray()
                cur_sec += rec
            sec_buf += cur_sec.ljust(SECTOR, b"\x00")
            fp.write(sec_buf.ljust(d.size, b"\x00"))

        for fn in files:
            if fn.size > 0 and fn.src is not None:
                data = fn.src.read_bytes()
                pad = ((len(data) + SECTOR - 1) // SECTOR) * SECTOR - len(data)
                fp.write(data)
                if pad:
                    fp.write(b"\x00" * pad)


def build_macos_packages() -> None:
    MACOS_DIST.mkdir(parents=True, exist_ok=True)
    icns_asset = ROOT / "robot" / "appearance" / "assets" / "raina.icns"
    build_icns(ROOT / "robot" / "appearance" / "assets" / "raina_head.png", icns_asset)

    # Update RAINA.app in-place (avoids OneDrive folder-deletion locks)
    app_dir = MACOS_DIST / "RAINA.app"
    contents = app_dir / "Contents"
    macos_bin = contents / "MacOS"
    resources = contents / "Resources"
    macos_bin.mkdir(parents=True, exist_ok=True)
    resources.mkdir(parents=True, exist_ok=True)

    shutil.copy2(icns_asset, resources / "raina.icns")
    (contents / "PkgInfo").write_bytes(b"APPL????")

    info_plist = """<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0">
<dict>
    <key>CFBundleName</key><string>RAINA</string>
    <key>CFBundleDisplayName</key><string>RAINA</string>
    <key>CFBundleIdentifier</key><string>com.arindemaurice.raina</string>
    <key>CFBundleVersion</key><string>1.1.0</string>
    <key>CFBundleShortVersionString</key><string>1.1.0</string>
    <key>CFBundlePackageType</key><string>APPL</string>
    <key>CFBundleExecutable</key><string>RAINA</string>
    <key>CFBundleIconFile</key><string>raina.icns</string>
    <key>NSHighResolutionCapable</key><true/>
    <key>NSMicrophoneUsageDescription</key><string>RAINA uses the microphone locally for offline voice conversation and barge-in.</string>
    <key>NSLocalNetworkUsageDescription</key><string>RAINA currently operates in pure standalone mode (optional future local sync).</string>
</dict>
</plist>
"""
    (contents / "Info.plist").write_text(info_plist, encoding="utf-8", newline="\n")

    launcher_sh = """#!/usr/bin/env bash
set -e
CONTENTS_DIR="$(cd "$(dirname "$0")/.." && pwd)"
APP_ROOT="$CONTENTS_DIR/Resources/app"
export RAINA_HOME="${HOME}/Library/Application Support/RAINA"
mkdir -p "$RAINA_HOME/database" "$RAINA_HOME/models/installed"

if [ -x "$CONTENTS_DIR/MacOS/RAINA-bin" ]; then
    exec "$CONTENTS_DIR/MacOS/RAINA-bin" "$@"
fi

for PY in /opt/homebrew/bin/python3 /usr/local/bin/python3 /Library/Frameworks/Python.framework/Versions/Current/bin/python3 "$(command -v python3 || true)"; do
    if [ -n "$PY" ] && [ -x "$PY" ]; then
        if "$PY" -c "import tkinter" >/dev/null 2>&1; then
            VENV_DIR="$RAINA_HOME/.venv"
            if ! "$PY" -c "import PIL" >/dev/null 2>&1; then
                if [ ! -x "$VENV_DIR/bin/python3" ]; then
                    "$PY" -m venv --system-site-packages "$VENV_DIR"
                    "$VENV_DIR/bin/pip" install --quiet Pillow sounddevice numpy mss pystray faster-whisper || "$VENV_DIR/bin/pip" install --quiet Pillow
                fi
                PY="$VENV_DIR/bin/python3"
            fi
            cd "$APP_ROOT"
            export PYTHONPATH="$APP_ROOT"
            exec "$PY" -m apps.desktop_companion.main "$@"
        fi
    fi
done

osascript -e 'display alert "RAINA — Python 3 + Tkinter Needed" message "Install Python 3 from python.org or run: brew install python-tk@3.12, or download the pre-compiled native RAINA-1.1.0-macOS.dmg from GitHub Releases v1.1.0." as informational'
exit 1
"""
    (macos_bin / "RAINA").write_text(launcher_sh, encoding="utf-8", newline="\n")
    copy_app_payload(resources / "app")

    install_cmd = """#!/usr/bin/env bash
set -e
SRC_DIR="$(cd "$(dirname "$0")" && pwd)"
echo "==> Deactivating & removing any legacy out-of-production RYNA installation..."
pkill -f "RYNA" 2>/dev/null || true
rm -rf "/Applications/RYNA.app" "$HOME/Applications/RYNA.app" "$HOME/Library/Application Support/RYNA" "$HOME/Library/LaunchAgents/com.arindemaurice.ryna.plist" 2>/dev/null || true

if [ ! -d "$SRC_DIR/RAINA.app" ] && [ -f "$SRC_DIR/RAINA-1.1.0-macOS-Universal.zip" ]; then
    unzip -q -o "$SRC_DIR/RAINA-1.1.0-macOS-Universal.zip" -d "$SRC_DIR"
fi
echo "==> Installing RAINA.app to /Applications/RAINA.app ..."
DEST="/Applications/RAINA.app"
if [ ! -w "/Applications" ]; then
    DEST="$HOME/Applications/RAINA.app"
    mkdir -p "$HOME/Applications"
fi
rm -rf "$DEST"
cp -R "$SRC_DIR/RAINA.app" "$DEST"
chmod +x "$DEST/Contents/MacOS/RAINA"
xattr -cr "$DEST" 2>/dev/null || true
echo "[OK] Installed RAINA to $DEST — launching now!"
open "$DEST"
"""
    (MACOS_DIST / "Install-RAINA-macOS.command").write_text(install_cmd, encoding="utf-8", newline="\n")

    # Build POSIX-permission-preserving RAINA-1.1.0-macOS-Universal.zip
    zip_out = MACOS_DIST / "RAINA-1.1.0-macOS-Universal.zip"
    with zipfile.ZipFile(zip_out, "w", zipfile.ZIP_DEFLATED) as zf:
        for f in sorted(app_dir.rglob("*")):
            rel = "RAINA.app/" + f.relative_to(app_dir).as_posix()
            if f.is_dir():
                zi = zipfile.ZipInfo(rel + "/")
                zi.create_system = 3
                zi.external_attr = (0o40755 << 16) | 0x10
                zf.writestr(zi, b"")
            else:
                zi = zipfile.ZipInfo(rel)
                zi.create_system = 3
                zi.compress_type = zipfile.ZIP_DEFLATED
                mode = 0o100755 if f.name == "RAINA" else 0o100644
                zi.external_attr = mode << 16
                zf.writestr(zi, f.read_bytes())

    # Build mountable RAINA-1.1.0-macOS.dmg disk image using system temp staging
    with tempfile.TemporaryDirectory() as tmp_d:
        dmg_stage = Path(tmp_d) / "dmg_stage"
        dmg_stage.mkdir(parents=True, exist_ok=True)
        shutil.copytree(app_dir, dmg_stage / "RAINA.app")
        shutil.copy2(MACOS_DIST / "Install-RAINA-macOS.command", dmg_stage / "Install-RAINA-macOS.command")
        dmg_out = MACOS_DIST / "RAINA-1.1.0-macOS.dmg"
        build_iso9660_dmg(dmg_stage, dmg_out, vol_id="RAINA_1_1_0")

    sums = []
    for target in (dmg_out, zip_out, MACOS_DIST / "Install-RAINA-macOS.command"):
        h = hashlib.sha256(target.read_bytes()).hexdigest()
        sums.append(f"{h}  {target.name}")
    (MACOS_DIST / "SHA256SUMS.txt").write_text("\n".join(sums) + "\n", encoding="utf-8", newline="\n")


def _tar_add_bytes(tf: tarfile.TarFile, arcname: str, data: bytes, mode: int = 0o644) -> None:
    ti = tarfile.TarInfo(name=arcname)
    ti.size = len(data)
    ti.mode = mode
    ti.uid = 0
    ti.gid = 0
    ti.uname = "root"
    ti.gname = "root"
    ti.mtime = int(time.time())
    tf.addfile(ti, io.BytesIO(data))


def _tar_add_dir(tf: tarfile.TarFile, arcname: str, mode: int = 0o755) -> None:
    ti = tarfile.TarInfo(name=arcname.rstrip("/") + "/")
    ti.type = tarfile.DIRTYPE
    ti.mode = mode
    ti.uid = 0
    ti.gid = 0
    ti.uname = "root"
    ti.gname = "root"
    ti.mtime = int(time.time())
    tf.addfile(ti)


def _ar_member(name: str, data: bytes) -> bytes:
    hdr = (
        f"{name:<16}"
        f"{int(time.time()):<12}"
        f"{'0':<6}"
        f"{'0':<6}"
        f"{'100644':<8}"
        f"{len(data):<10}"
        "`\n"
    ).encode("ascii")
    pad = b"\n" if (len(data) % 2 == 1) else b""
    return hdr + data + pad


def build_linux_packages() -> None:
    LINUX_DIST.mkdir(parents=True, exist_ok=True)
    tmp_ctx = tempfile.TemporaryDirectory()
    stage = Path(tmp_ctx.name) / "RAINA"
    stage.mkdir(parents=True, exist_ok=True)
    copy_app_payload(stage)

    raina_launcher = """#!/usr/bin/env bash
set -e
APP_DIR="$(cd "$(dirname "$(readlink -f "$0")")" && pwd)"
export RAINA_HOME="${XDG_DATA_HOME:-$HOME/.local/share}/RAINA"
mkdir -p "$RAINA_HOME/database" "$RAINA_HOME/models/installed"

if [ -x "$APP_DIR/RAINA-bin" ]; then
    exec "$APP_DIR/RAINA-bin" "$@"
fi

PY="$(command -v python3 || true)"
if [ -z "$PY" ]; then
    echo "Error: python3 is required (sudo apt install python3 python3-tk python3-venv)" >&2
    exit 1
fi

VENV_DIR="$RAINA_HOME/.venv"
if ! "$PY" -c "import PIL" >/dev/null 2>&1; then
    if [ ! -x "$VENV_DIR/bin/python3" ]; then
        "$PY" -m venv --system-site-packages "$VENV_DIR"
        "$VENV_DIR/bin/pip" install --quiet Pillow sounddevice numpy mss pystray faster-whisper || "$VENV_DIR/bin/pip" install --quiet Pillow
    fi
    PY="$VENV_DIR/bin/python3"
fi

cd "$APP_DIR"
export PYTHONPATH="$APP_DIR"
exec "$PY" -m apps.desktop_companion.main "$@"
"""
    (stage / "raina").write_text(raina_launcher, encoding="utf-8", newline="\n")

    install_desktop_sh = """#!/usr/bin/env bash
set -e
INSTALL_DIR="$(cd "$(dirname "$0")" && pwd)"
mkdir -p "$HOME/.local/share/applications" "$HOME/.local/bin"
ln -sf "$INSTALL_DIR/raina" "$HOME/.local/bin/raina"
cat > "$HOME/.local/share/applications/raina.desktop" <<EOF
[Desktop Entry]
Type=Application
Name=RAINA
Comment=RAINA — Offline Desktop AI Robot Companion
Exec=$INSTALL_DIR/raina
Icon=$INSTALL_DIR/robot/appearance/assets/raina_head.png
Terminal=false
Categories=Utility;Accessibility;
StartupWMClass=RAINA
EOF
chmod +x "$HOME/.local/share/applications/raina.desktop"
"""
    (stage / "install-desktop-entry.sh").write_text(install_desktop_sh, encoding="utf-8", newline="\n")

    # 1. Portable tar.gz (preserving POSIX 0755 permissions)
    tar_out = LINUX_DIST / "RAINA-1.1.0-Linux-Portable.tar.gz"
    with tarfile.open(tar_out, "w:gz") as tf:
        for item in sorted(stage.rglob("*")):
            arc = "RAINA/" + item.relative_to(stage).as_posix()
            if item.is_dir():
                _tar_add_dir(tf, arc, 0o755)
            else:
                mode = 0o755 if item.name in ("raina", "install-desktop-entry.sh") else 0o644
                _tar_add_bytes(tf, arc, item.read_bytes(), mode)

    # 2. Self-extracting RAINA-1.1.0-Linux-x86_64.run installer
    run_hdr = """#!/usr/bin/env bash
# RAINA Self-Extracting Offline Linux Installer (Author: Arinde Maurice)
set -e
INSTALL_DIR="${RAINA_INSTALL_DIR:-$HOME/.local/share/RAINA-App}"
echo "========================================================"
echo "  RAINA 1.1.0 — Standalone Linux Desktop Installer"
echo "  Author: Arinde Maurice (Auto-Replaces Legacy RYNA)"
echo "========================================================"
pkill -f "RYNA" 2>/dev/null || true
rm -rf "$HOME/.local/share/RYNA" "$HOME/.local/share/RYNA-App" "$HOME/.config/autostart/ryna.desktop" "$HOME/.local/share/applications/ryna.desktop" "$HOME/.local/bin/ryna" 2>/dev/null || true
mkdir -p "$INSTALL_DIR"
ARCHIVE_LINE="$(awk '/^__RAINA_ARCHIVE_BELOW__/ {print NR + 1; exit 0; }' "$0")"
tail -n +"$ARCHIVE_LINE" "$0" | tar -xzf - --strip-components=1 -C "$INSTALL_DIR"
chmod +x "$INSTALL_DIR/raina" "$INSTALL_DIR/install-desktop-entry.sh"
"$INSTALL_DIR/install-desktop-entry.sh"
echo "[OK] RAINA installed to: $INSTALL_DIR"
if [ "${1:-}" != "--no-launch" ] && { [ -n "${DISPLAY:-}" ] || [ -n "${WAYLAND_DISPLAY:-}" ]; }; then
    nohup "$INSTALL_DIR/raina" >/dev/null 2>&1 &
    echo "[LIVE] Launched RAINA onto your desktop!"
fi
exit 0
__RAINA_ARCHIVE_BELOW__
""".encode("utf-8")
    run_out = LINUX_DIST / "RAINA-1.1.0-Linux-x86_64.run"
    run_out.write_bytes(run_hdr + tar_out.read_bytes())

    # 3. Standard Debian/Ubuntu Package: RAINA_1.1.0_amd64.deb (ar archive: debian-binary + control.tar.gz + data.tar.gz)
    data_buf = io.BytesIO()
    installed_bytes = 0
    with tarfile.open(fileobj=data_buf, mode="w:gz") as dtf:
        for d in (
            "./opt", "./opt/RAINA", "./usr", "./usr/bin",
            "./usr/share", "./usr/share/applications",
            "./usr/share/icons", "./usr/share/icons/hicolor",
            "./usr/share/icons/hicolor/256x256", "./usr/share/icons/hicolor/256x256/apps",
        ):
            _tar_add_dir(dtf, d, 0o755)

        for item in sorted(stage.rglob("*")):
            arc = "./opt/RAINA/" + item.relative_to(stage).as_posix()
            if item.is_dir():
                _tar_add_dir(dtf, arc, 0o755)
            else:
                raw = item.read_bytes()
                installed_bytes += len(raw)
                mode = 0o755 if item.name in ("raina", "install-desktop-entry.sh") else 0o644
                _tar_add_bytes(dtf, arc, raw, mode)

        usr_bin = b"#!/usr/bin/env bash\nexec /opt/RAINA/raina \"$@\"\n"
        _tar_add_bytes(dtf, "./usr/bin/raina", usr_bin, 0o755)

        desktop_file = (
            "[Desktop Entry]\n"
            "Type=Application\n"
            "Name=RAINA\n"
            "Comment=RAINA — Offline Desktop AI Robot Companion\n"
            "Exec=/usr/bin/raina\n"
            "Icon=raina\n"
            "Terminal=false\n"
            "Categories=Utility;Accessibility;\n"
            "StartupWMClass=RAINA\n"
        ).encode("utf-8")
        _tar_add_bytes(dtf, "./usr/share/applications/raina.desktop", desktop_file, 0o644)

        icon_im = Image.open(ROOT / "robot" / "appearance" / "assets" / "raina_head.png").convert("RGBA").resize((256, 256), Image.Resampling.LANCZOS)
        ibuf = io.BytesIO()
        icon_im.save(ibuf, format="PNG", optimize=True)
        _tar_add_bytes(dtf, "./usr/share/icons/hicolor/256x256/apps/raina.png", ibuf.getvalue(), 0o644)

    ctrl_buf = io.BytesIO()
    ctrl_txt = (
        "Package: raina\n"
        "Version: 1.1.0\n"
        "Section: utils\n"
        "Priority: optional\n"
        "Architecture: amd64\n"
        "Replaces: ryna\n"
        "Conflicts: ryna\n"
        f"Installed-Size: {max(64, installed_bytes // 1024)}\n"
        "Recommends: python3, python3-tk, python3-pil, python3-pil.imagetk, python3-venv, espeak-ng\n"
        "Maintainer: Arinde Maurice <arindemaurice@users.noreply.github.com>\n"
        "Description: RAINA — Offline Desktop AI Robot Companion & Computer Agent\n"
        " Voice-interactive local desktop AI robot with 8 response styles, offline\n"
        " memory, system diagnostics, and automatic legacy RYNA replacement.\n"
    ).encode("utf-8")
    preinst = b"#!/bin/sh\nset -e\npkill -f RYNA 2>/dev/null || true\nrm -rf /opt/RYNA /usr/bin/ryna /usr/share/applications/ryna.desktop 2>/dev/null || true\nexit 0\n"
    postinst = b"#!/bin/sh\nset -e\nchmod +x /opt/RAINA/raina /usr/bin/raina || true\nexit 0\n"
    with tarfile.open(fileobj=ctrl_buf, mode="w:gz") as ctf:
        _tar_add_dir(ctf, ".", 0o755)
        _tar_add_bytes(ctf, "./control", ctrl_txt, 0o644)
        _tar_add_bytes(ctf, "./preinst", preinst, 0o755)
        _tar_add_bytes(ctf, "./postinst", postinst, 0o755)

    deb_out = LINUX_DIST / "RAINA_1.1.0_amd64.deb"
    deb_bytes = (
        b"!<arch>\n"
        + _ar_member("debian-binary", b"2.0\n")
        + _ar_member("control.tar.gz", ctrl_buf.getvalue())
        + _ar_member("data.tar.gz", data_buf.getvalue())
    )
    deb_out.write_bytes(deb_bytes)

    sums = []
    for target in (deb_out, run_out, tar_out):
        h = hashlib.sha256(target.read_bytes()).hexdigest()
        sums.append(f"{h}  {target.name}")
    (LINUX_DIST / "SHA256SUMS.txt").write_text("\n".join(sums) + "\n", encoding="utf-8", newline="\n")

    # 4. Arch Linux / Manjaro / EndeavourOS PKGBUILD recipe
    arch_dir = LINUX_DIST / "arch"
    arch_dir.mkdir(parents=True, exist_ok=True)
    pkgbuild = (
        "# Maintainer: Arinde Maurice <arindemaurice@users.noreply.github.com>\n"
        "pkgname=raina-bin\n"
        f"pkgver={VERSION}\n"
        "pkgrel=1\n"
        "pkgdesc='RAINA — Pure Standalone Offline Desktop AI Robot Companion & Local Computer Agent'\n"
        "arch=('x86_64')\n"
        "url='https://github.com/arindemaurice/RAINA'\n"
        "license=('custom:Proprietary')\n"
        "conflicts=('ryna' 'raina')\n"
        "replaces=('ryna')\n"
        "provides=('raina')\n"
        "optdepends=('espeak-ng: offline speech synthesis' 'portaudio: live microphone audio')\n"
        "options=('!strip')\n"
        f"source=(\"https://github.com/arindemaurice/RAINA/releases/download/v{VERSION}/RAINA-{VERSION}-Linux-x86_64.tar.gz\")\n"
        "sha256sums=('SKIP')\n\n"
        "package() {\n"
        "  install -dm755 \"$pkgdir/opt/RAINA\" \"$pkgdir/usr/bin\" \"$pkgdir/usr/share/applications\" \"$pkgdir/usr/share/icons/hicolor/256x256/apps\"\n"
        "  cp -a \"$srcdir/RAINA/.\" \"$pkgdir/opt/RAINA/\"\n"
        "  ln -sf /opt/RAINA/RAINA \"$pkgdir/usr/bin/raina\"\n"
        "  install -Dm644 \"$srcdir/RAINA/robot/appearance/assets/raina_head.png\" \"$pkgdir/usr/share/icons/hicolor/256x256/apps/raina.png\"\n"
        "  cat > \"$pkgdir/usr/share/applications/raina.desktop\" <<'EOF'\n"
        "[Desktop Entry]\n"
        "Type=Application\n"
        "Name=RAINA\n"
        "Comment=RAINA Local Autonomous AI Robot Companion\n"
        "Exec=/usr/bin/raina\n"
        "Icon=raina\n"
        "Terminal=false\n"
        "Categories=Utility;Accessibility;\n"
        "StartupWMClass=RAINA\n"
        "EOF\n"
        "}\n"
    )
    (arch_dir / "PKGBUILD").write_text(pkgbuild, encoding="utf-8", newline="\n")


def build_windows_quicklaunch_zip() -> None:
    """Create a compact (~3 MB) in-repo Windows zip with launcher + one-EXE downloader."""
    WINDOWS_DIST.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory() as tmp_d:
        stage = Path(tmp_d) / "RAINA-Windows-QuickLaunch"
        stage.mkdir(parents=True, exist_ok=True)
        copy_app_payload(stage)

        launch_bat = (
            "@echo off\r\n"
            "setlocal\r\n"
            "cd /d \"%~dp0\"\r\n"
            "if exist \"RAINA-1.1.0-win-x64.exe\" (\r\n"
            "  start \"\" \"RAINA-1.1.0-win-x64.exe\"\r\n"
            "  exit /b 0\r\n"
            ")\r\n"
            "where pythonw >nul 2>nul && (start \"\" pythonw -m apps.desktop_companion.main & exit /b 0)\r\n"
            "where python >nul 2>nul && (python -m apps.desktop_companion.main & exit /b %ERRORLEVEL%)\r\n"
            "echo Python was not found. Running Download-RAINA-OneFile-EXE.bat to fetch the standalone Windows EXE...\r\n"
            "call \"%~dp0Download-RAINA-OneFile-EXE.bat\"\r\n"
        )
        dl_bat = (
            "@echo off\r\n"
            "setlocal\r\n"
            "cd /d \"%~dp0\"\r\n"
            "echo ============================================================\r\n"
            "echo   Downloading RAINA v1.1.0 Single-File Windows EXE\r\n"
            "echo   Pure Standalone (Zero Python / Tcl Installation Required)\r\n"
            "echo ============================================================\r\n"
            "set \"URL=https://github.com/arindemaurice/RAINA/releases/download/v1.1.0/RAINA-1.1.0-win-x64.exe\"\r\n"
            "set \"OUT=%~dp0RAINA-1.1.0-win-x64.exe\"\r\n"
            "powershell -NoProfile -ExecutionPolicy Bypass -Command \"[Net.ServicePointManager]::SecurityProtocol = [Net.SecurityProtocolType]::Tls12; Invoke-WebRequest -Uri '%URL%' -OutFile '%OUT%'\"\r\n"
            "if errorlevel 1 (\r\n"
            "  echo [ERROR] Download failed. Please download directly from:\r\n"
            "  echo %URL%\r\n"
            "  pause\r\n"
            "  exit /b 1\r\n"
            ")\r\n"
            "echo [OK] Saved %OUT%\r\n"
            "start \"\" \"%OUT%\"\r\n"
        )
        readme_txt = (
            "RAINA v1.1.0 — Windows QuickLaunch Bundle (Author: Arinde Maurice)\r\n"
            "=================================================================\r\n"
            "Pure Standalone Mode: Windows, macOS, Linux, Android, and iOS run independently.\r\n\r\n"
            "Option A (No Python Needed — Recommended Single-File EXE):\r\n"
            "  Double-click Download-RAINA-OneFile-EXE.bat to download and run\r\n"
            "  RAINA-1.1.0-win-x64.exe directly from GitHub Releases v1.1.0.\r\n\r\n"
            "Option B (Direct Release Download):\r\n"
            "  One-File EXE:  https://github.com/arindemaurice/RAINA/releases/download/v1.1.0/RAINA-1.1.0-win-x64.exe\r\n"
            "  One-File ZIP:  https://github.com/arindemaurice/RAINA/releases/download/v1.1.0/RAINA-1.1.0-win-x64-OneFile.zip\r\n"
            "  Setup EXE:     https://github.com/arindemaurice/RAINA/releases/download/v1.1.0/RAINA-Setup-1.1.0.exe\r\n"
            "  Portable ZIP:  https://github.com/arindemaurice/RAINA/releases/download/v1.1.0/RAINA-Portable-1.1.0-win-x64.zip\r\n\r\n"
            "Option C (Run From Included Python App):\r\n"
            "  Double-click Launch-RAINA.bat (uses local Python if installed).\r\n"
        )
        (stage / "Launch-RAINA.bat").write_text(launch_bat, encoding="utf-8", newline="")
        (stage / "Download-RAINA-OneFile-EXE.bat").write_text(dl_bat, encoding="utf-8", newline="")
        (stage / "README-WINDOWS.txt").write_text(readme_txt, encoding="utf-8", newline="")
        deact = WINDOWS_DIST / "Deactivate-And-Delete-RYNA.bat"
        if deact.is_file():
            shutil.copy2(deact, stage / "Deactivate-And-Delete-RYNA.bat")

        zip_out = WINDOWS_DIST / f"RAINA-{VERSION}-Windows-QuickLaunch.zip"
        with zipfile.ZipFile(zip_out, "w", zipfile.ZIP_DEFLATED, compresslevel=9) as zf:
            for item in sorted(stage.rglob("*")):
                if item.is_file():
                    arc = "RAINA-Windows-QuickLaunch/" + item.relative_to(stage).as_posix()
                    zf.write(item, arc)


if __name__ == "__main__":
    build_macos_packages()
    build_linux_packages()
    build_windows_quicklaunch_zip()
    print("[OK] Built macOS (.dmg, .app, .zip), Linux (.deb, .run, .tar.gz, PKGBUILD), and Windows QuickLaunch zip!")
