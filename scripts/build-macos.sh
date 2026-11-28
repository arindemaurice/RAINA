#!/usr/bin/env bash
# RAINA macOS Native Build Script (Stage 7 Cross-Platform Build)
# Author: Arinde Maurice
# Builds all Rust local-first workspace crates + optional Flutter macOS Cocoa UI + codesign.
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_ROOT="$(cd "${SCRIPT_DIR}/.." && pwd)"
cd "${PROJECT_ROOT}"

echo "============================================================"
echo " RAINA v0.5.0 — macOS Release Build (Author: Arinde Maurice)"
echo " Policy: 100% Local AI (llama.cpp) · Zero External Cloud APIs"
echo "============================================================"

cargo test --workspace
cargo build --workspace --release

mkdir -p dist/macos
cp target/release/raina-ai dist/macos/
cp target/release/raina-agent dist/macos/
cp target/release/raina-voice dist/macos/

if command -v flutter >/dev/null 2>&1; then
    echo "[Flutter] Building macOS AppKit desktop bundle..."
    (cd apps/flutter_app && flutter build macos --release)
else
    echo "[Notice] Flutter SDK not detected on PATH; built native Rust engines in dist/macos/."
fi

if command -v codesign >/dev/null 2>&1; then
    for bin in dist/macos/raina-*; do
        codesign --force --sign "${RAINA_CODESIGN_IDENTITY:--}" "$bin" || true
    done
fi

(cd dist/macos && shasum -a 256 * > SHA256SUMS.txt)
echo "[OK] macOS artifacts & SHA256SUMS.txt written to dist/macos/"
