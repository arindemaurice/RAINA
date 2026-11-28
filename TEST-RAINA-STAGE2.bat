@echo off
title RAINA Stage 2 Interactive Test Suite - Author: Arinde Maurice
cd /d "%~dp0"
if not exist "target\release\raina-ai.exe" (
    echo Compiling RAINA Stage 2 Release Binary...
    cargo build --release
)
"target\release\raina-ai.exe" interactive
pause
