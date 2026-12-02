#!/usr/bin/env bash
set -e
SRC_DIR="$(cd "$(dirname "$0")" && pwd)"
echo "==> Deactivating & removing any legacy out-of-production RYNA installation..."
pkill -f "RYNA" 2>/dev/null || true
rm -rf "/Applications/RYNA.app" "$HOME/Applications/RYNA.app" "$HOME/Library/Application Support/RYNA" "$HOME/Library/LaunchAgents/com.arindemaurice.ryna.plist" 2>/dev/null || true

if [ ! -d "$SRC_DIR/RAINA.app" ] && [ -f "$SRC_DIR/RAINA-1.0.0-macOS-Universal.zip" ]; then
    unzip -q -o "$SRC_DIR/RAINA-1.0.0-macOS-Universal.zip" -d "$SRC_DIR"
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
