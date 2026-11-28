@echo off
REM ============================================================
REM  RAINA one-click idempotent setup  -  Author: Arinde Maurice
REM  Safe to re-run: completed steps are detected and skipped.
REM  Internet is used ONLY (and only once) to fetch optional
REM  Python packages / llama.cpp / the GGUF model if missing.
REM ============================================================
setlocal EnableDelayedExpansion
cd /d "%~dp0"
title RAINA Setup - Arinde Maurice
echo.
echo  === RAINA v0.5.0 Setup (Local Autonomous AI Robot) ===
echo.

echo [1/6] Checking Python 3.10+ ...
where python >nul 2>nul
if errorlevel 1 (
  echo   Python not found. Install Python 3.10+ from https://www.python.org/downloads/ ^(tick "Add to PATH"^), then re-run setup.bat
  pause & exit /b 1
)
for /f "tokens=2" %%v in ('python --version 2^>^&1') do echo   Found Python %%v

echo [2/6] Checking Python packages (Pillow) ...
python -c "import PIL" >nul 2>nul
if errorlevel 1 (
  echo   Installing Pillow ...
  python -m pip install --quiet pillow
) else ( echo   OK - already installed )
python -c "import sounddevice, faster_whisper" >nul 2>nul
if errorlevel 1 (
  echo   Optional voice extras missing ^(sounddevice, faster-whisper^). Install with:
  echo     python -m pip install sounddevice faster-whisper
) else ( echo   OK - voice extras installed )

echo [3/6] Preparing local folders ...
for %%d in (database models\installed customisation\robot_profiles) do if not exist "%%d" mkdir "%%d"

echo [4/6] Checking llama.cpp engine ...
if exist "ai\llama_cpp\bin\llama-completion.exe" (
  echo   OK - llama.cpp present
) else (
  if exist "scripts\stage2\setup-llama-cpp-and-model.ps1" (
    echo   Fetching official llama.cpp + starter GGUF model ^(one-time download^) ...
    powershell -NoProfile -ExecutionPolicy Bypass -File "scripts\stage2\setup-llama-cpp-and-model.ps1"
  ) else ( echo   Missing llama.cpp and setup script. )
)

echo [5/6] Checking local GGUF model ...
dir /b "models\installed\*.gguf" >nul 2>nul
if errorlevel 1 ( echo   No GGUF model yet - put any .gguf file in models\installed\ ) else ( echo   OK - model present )

echo [6/6] Creating Desktop shortcut ...
powershell -NoProfile -ExecutionPolicy Bypass -Command "$w=New-Object -ComObject WScript.Shell; $p=Join-Path ([Environment]::GetFolderPath('Desktop')) 'RAINA.lnk'; $s=$w.CreateShortcut($p); $s.TargetPath='wscript.exe'; $s.Arguments='\"%~dp0Start-RAINA.vbs\"'; $s.WorkingDirectory='%~dp0'; $ic='%~dp0robot\appearance\assets\raina_icon.ico'; if(Test-Path $ic){$s.IconLocation=$ic}; $s.Save()"

echo.
echo  Setup complete. Launch with RAINA.bat  (Left-click = Talk, Right-click = Settings).
choice /m "Launch RAINA now"
if not errorlevel 2 call RAINA.bat
endlocal
