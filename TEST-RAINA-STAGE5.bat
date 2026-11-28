@echo off
title RAINA Stage 5 Voice & Immediate Barge-In Bench - Author: Arinde Maurice
cd /d "%~dp0"
if not exist "target\release\raina-voice.exe" (
    echo Compiling RAINA Stage 5 Voice Engine...
    cargo build --release
)
"target\release\raina-voice.exe" interactive
pause
