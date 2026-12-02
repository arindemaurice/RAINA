#!/usr/bin/env bash
# RYNA Deactivation & Complete Removal Script for macOS & Linux (Upgrade to RAINA)
# Author: Arinde Maurice
set -euo pipefail

echo "======================================================================"
echo "  RYNA Deactivation & Complete Removal Tool (macOS / Linux)"
echo "======================================================================"

pkill -f "RYNA" 2>/dev/null || true
pkill -f "ai.orchestration.main" 2>/dev/null || true

rm -rf "/Applications/RYNA.app" \
       "$HOME/Applications/RYNA.app" \
       "$HOME/Library/Application Support/RYNA" \
       "$HOME/Library/LaunchAgents/com.arindemaurice.ryna.plist" \
       "$HOME/.local/share/RYNA" \
       "$HOME/.local/share/applications/ryna.desktop" \
       "$HOME/.config/autostart/ryna.desktop" \
       "$HOME/.local/bin/ryna"

echo "[OK] RYNA has been completely deactivated and deleted! Ready for RAINA v1.0.0:"
echo "     https://github.com/arindemaurice/RAINA/releases/tag/v1.0.0"
