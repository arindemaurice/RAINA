@echo off
title RAINA Stage 3 Autonomous Agent Bench - Author: Arinde Maurice
cd /d "%~dp0"
if not exist "target\release\raina-agent.exe" (
    echo Compiling RAINA Stage 3 Autonomous Agent...
    cargo build --release
)
"target\release\raina-agent.exe" interactive
pause
