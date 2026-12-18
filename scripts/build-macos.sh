#!/usr/bin/env bash
# RAINA macOS Standalone Desktop Application & .dmg Builder (`scripts/build-macos.sh`)
# Author: Arinde Maurice
# Compiles native Rust binaries + standalone macOS `RAINA.app` + `RAINA-1.1.0-macOS.dmg` (100% offline AI).
set -euo pipefail

VERSION="1.1.0"
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_ROOT="$(cd "${SCRIPT_DIR}/.." && pwd)"
cd "${PROJECT_ROOT}"

echo "============================================================"
echo " RAINA v${VERSION} — macOS Standalone App & DMG Build"
echo " Author: Arinde Maurice · Pure Standalone · Zero Cloud APIs"
echo "============================================================"

cargo build --workspace --release

# Generate macOS .icns from raina_head.png if not already present
if [ ! -f "robot/appearance/assets/raina.icns" ] && command -v sips >/dev/null 2>&1 && command -v iconutil >/dev/null 2>&1; then
    ICONSET_DIR="$(mktemp -d)/raina.iconset"
    mkdir -p "${ICONSET_DIR}"
    SRC_PNG="robot/appearance/assets/raina_head.png"
    for SZ in 16 32 128 256 512; do
        sips -z "${SZ}" "${SZ}" "${SRC_PNG}" --out "${ICONSET_DIR}/icon_${SZ}x${SZ}.png" >/dev/null || true
        SZ2=$((SZ * 2))
        sips -z "${SZ2}" "${SZ2}" "${SRC_PNG}" --out "${ICONSET_DIR}/icon_${SZ}x${SZ}@2x.png" >/dev/null || true
    done
    iconutil -c icns "${ICONSET_DIR}" -o "robot/appearance/assets/raina.icns" || true
fi

PY_SYS="${PYTHON_BIN:-python3}"
VENV_DIR="$(mktemp -d)/venv"
"${PY_SYS}" -m venv --system-site-packages "${VENV_DIR}"
PY_BIN="${VENV_DIR}/bin/python"
"${PY_BIN}" -m pip install --upgrade pip pyinstaller Pillow sounddevice numpy mss pystray faster-whisper
"${PY_BIN}" -m PyInstaller --noconfirm --clean RAINA.spec

mkdir -p dist/macos
rm -rf dist/macos/RAINA.app
cp -R dist/RAINA.app dist/macos/RAINA.app

# Bundle compiled Rust Stage 3 engines inside RAINA.app/Contents/MacOS/bin
mkdir -p dist/macos/RAINA.app/Contents/MacOS/bin
for rbin in raina-agent raina-ai raina-hardware; do
    if [ -f "target/release/${rbin}" ]; then
        cp "target/release/${rbin}" "dist/macos/RAINA.app/Contents/MacOS/bin/"
        chmod +x "dist/macos/RAINA.app/Contents/MacOS/bin/${rbin}"
    fi
done

if command -v codesign >/dev/null 2>&1; then
    codesign --force --deep --sign "${RAINA_CODESIGN_IDENTITY:--}" dist/macos/RAINA.app || true
fi

# Package native Apple .dmg installer (drag RAINA.app -> Applications)
DMG_STAGE="$(mktemp -d)"
cp -R dist/macos/RAINA.app "${DMG_STAGE}/RAINA.app"
ln -s /Applications "${DMG_STAGE}/Applications"
rm -f "dist/macos/RAINA-${VERSION}-macOS.dmg"
hdiutil create -volname "RAINA ${VERSION}" -srcfolder "${DMG_STAGE}" -ov -format UDZO "dist/macos/RAINA-${VERSION}-macOS.dmg"

# Also create macOS zip archive preserving Mach-O permissions & symlinks
(cd dist/macos && ditto -c -k --sequesterRsrc --keepParent RAINA.app "RAINA-${VERSION}-macOS-App.zip")
(cd dist/macos && shasum -a 256 "RAINA-${VERSION}-macOS.dmg" "RAINA-${VERSION}-macOS-App.zip" > SHA256SUMS.txt)
echo "[OK] Built native macOS RAINA.app & dist/macos/RAINA-${VERSION}-macOS.dmg"
