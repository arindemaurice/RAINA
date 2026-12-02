#!/usr/bin/env bash
# RAINA Linux Standalone Desktop Application Builder (`scripts/build-linux.sh`)
# Author: Arinde Maurice
# Compiles native Rust binaries + standalone Linux `.AppImage`, `.deb`, `.run`, and `.tar.gz`.
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_ROOT="$(cd "${SCRIPT_DIR}/.." && pwd)"
cd "${PROJECT_ROOT}"

echo "============================================================"
echo " RAINA v1.0.0 — Linux Standalone Desktop Build (.deb / .AppImage)"
echo " Author: Arinde Maurice · 100% Local AI (Zero Cloud APIs)"
echo "============================================================"

cargo build --workspace --release

PY_BIN="${PYTHON_BIN:-python3}"
"${PY_BIN}" -m pip install --upgrade pip pyinstaller Pillow sounddevice numpy mss pystray faster-whisper
"${PY_BIN}" -m PyInstaller --noconfirm --clean RAINA.spec

mkdir -p dist/RAINA/bin dist/linux
for rbin in raina-agent raina-ai raina-hardware; do
    if [ -f "target/release/${rbin}" ]; then
        cp "target/release/${rbin}" "dist/RAINA/bin/"
        chmod +x "dist/RAINA/bin/${rbin}"
    fi
done

# 1. Portable tar.gz
tar -czf dist/linux/RAINA-1.0.0-Linux-x86_64.tar.gz -C dist RAINA

# 2. Native Debian/Ubuntu .deb package (RAINA_1.0.0_amd64.deb)
DEB_ROOT="$(mktemp -d)/raina_1.0.0_amd64"
mkdir -p "${DEB_ROOT}/DEBIAN" "${DEB_ROOT}/opt/RAINA" "${DEB_ROOT}/usr/bin" \
         "${DEB_ROOT}/usr/share/applications" "${DEB_ROOT}/usr/share/icons/hicolor/256x256/apps"
cp -a dist/RAINA/* "${DEB_ROOT}/opt/RAINA/"
cp "robot/appearance/assets/raina_head.png" "${DEB_ROOT}/usr/share/icons/hicolor/256x256/apps/raina.png"

cat > "${DEB_ROOT}/usr/bin/raina" <<'EOF'
#!/usr/bin/env bash
exec /opt/RAINA/RAINA "$@"
EOF
chmod 0755 "${DEB_ROOT}/usr/bin/raina"

cat > "${DEB_ROOT}/usr/share/applications/raina.desktop" <<'EOF'
[Desktop Entry]
Type=Application
Name=RAINA
Comment=RAINA Local Autonomous AI Robot Companion
Exec=/usr/bin/raina
Icon=raina
Terminal=false
Categories=Utility;ArtificialIntelligence;Accessibility;
StartupWMClass=RAINA
EOF

cat > "${DEB_ROOT}/DEBIAN/control" <<'EOF'
Package: raina
Version: 1.0.0
Section: utils
Priority: optional
Architecture: amd64
Replaces: ryna
Conflicts: ryna
Maintainer: Arinde Maurice <arindemaurice@users.noreply.github.com>
Description: RAINA — Offline Desktop AI Robot Companion & Local Computer Agent
 Intelligent offline voice-interactive desktop robot powered locally by llama.cpp and Rust.
EOF

cat > "${DEB_ROOT}/DEBIAN/preinst" <<'EOF'
#!/bin/sh
set -e
pkill -f RYNA 2>/dev/null || true
rm -rf /opt/RYNA /usr/bin/ryna /usr/share/applications/ryna.desktop 2>/dev/null || true
exit 0
EOF
chmod 0755 "${DEB_ROOT}/DEBIAN/preinst"

dpkg-deb --build --root-owner-group "${DEB_ROOT}" dist/linux/RAINA_1.0.0_amd64.deb

# 3. Native Linux .AppImage (RAINA-1.0.0-Linux-x86_64.AppImage)
APPDIR="$(mktemp -d)/RAINA.AppDir"
mkdir -p "${APPDIR}/usr/bin"
cp -a dist/RAINA/* "${APPDIR}/usr/bin/"
cp "robot/appearance/assets/raina_head.png" "${APPDIR}/raina.png"
cat > "${APPDIR}/AppRun" <<'EOF'
#!/usr/bin/env bash
HERE="$(dirname "$(readlink -f "${0}")")"
exec "${HERE}/usr/bin/RAINA" "$@"
EOF
chmod +x "${APPDIR}/AppRun"
cat > "${APPDIR}/raina.desktop" <<'EOF'
[Desktop Entry]
Type=Application
Name=RAINA
Exec=RAINA
Icon=raina
Categories=Utility;
Terminal=false
EOF

if ! command -v appimagetool >/dev/null 2>&1; then
    curl -fsSL https://github.com/AppImage/appimagetool/releases/download/continuous/appimagetool-x86_64.AppImage -o /tmp/appimagetool
    chmod +x /tmp/appimagetool
    ARCH=x86_64 /tmp/appimagetool --appimage-extract-and-run "${APPDIR}" dist/linux/RAINA-1.0.0-Linux-x86_64.AppImage || true
else
    ARCH=x86_64 appimagetool "${APPDIR}" dist/linux/RAINA-1.0.0-Linux-x86_64.AppImage || true
fi

(cd dist/linux && sha256sum RAINA* > SHA256SUMS.txt)
echo "[OK] Built Linux packages in dist/linux/"
