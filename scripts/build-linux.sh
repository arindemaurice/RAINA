#!/usr/bin/env bash
# RAINA Linux Native Build Script (Stage 7 Cross-Platform Build)
# Author: Arinde Maurice
# Builds all Rust local-first workspace crates + optional Flutter Linux desktop UI.
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_ROOT="$(cd "${SCRIPT_DIR}/.." && pwd)"
cd "${PROJECT_ROOT}"

echo "============================================================"
echo " RAINA v0.5.0 — Linux Release Build (Author: Arinde Maurice)"
echo " Policy: 100% Local AI (llama.cpp) · Zero External Cloud APIs"
echo "============================================================"

cargo test --workspace
cargo build --workspace --release

mkdir -p dist/linux
cp target/release/raina-ai dist/linux/
cp target/release/raina-agent dist/linux/
cp target/release/raina-voice dist/linux/

if command -v flutter >/dev/null 2>&1; then
    echo "[Flutter] Building Linux GTK desktop shell..."
    (cd apps/flutter_app && flutter build linux --release)
else
    echo "[Notice] Flutter SDK not detected on PATH; built native Rust engines in dist/linux/."
fi

(cd dist/linux && sha256sum * > SHA256SUMS.txt)
echo "[OK] Linux artifacts & SHA256SUMS.txt written to dist/linux/"
