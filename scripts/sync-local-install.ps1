<#
.SYNOPSIS  Updates the local installed RAINA at %LOCALAPPDATA%\Programs\RAINA, copies the local GGUF model, and launches RAINA.
.NOTES     Author: Arinde Maurice
#>
$ErrorActionPreference = "Stop"
$root = Split-Path -Parent $PSScriptRoot
$inst = Join-Path $env:LOCALAPPDATA "Programs\RAINA"

# Stop any older running pythonw instance of RAINA (without touching RYNA!)
Get-CimInstance Win32_Process -Filter "Name = 'pythonw.exe' OR Name = 'python.exe'" -ErrorAction SilentlyContinue |
    Where-Object { $_.CommandLine -match "desktop_companion" } |
    ForEach-Object { Stop-Process -Id $_.ProcessId -Force -ErrorAction SilentlyContinue }

# Run the freshly signed native RAINA installer silently (/NOLAUNCH first so we copy the GGUF model before launching)
Start-Process -FilePath (Join-Path $root "dist\windows\RAINA-Setup-0.5.0-win-x64.exe") -ArgumentList "/S","/NOLAUNCH" -Wait

# Copy local GGUF model into installed models/installed/ if present in workspace
$ggufSrc = Join-Path $root "models\installed\qwen2.5-0.5b-instruct-q4_k_m.gguf"
$ggufDstDir = Join-Path $inst "models\installed"
New-Item -ItemType Directory -Force $ggufDstDir | Out-Null
if ((Test-Path $ggufSrc) -and -not (Test-Path (Join-Path $ggufDstDir "qwen2.5-0.5b-instruct-q4_k_m.gguf"))) {
    Copy-Item $ggufSrc $ggufDstDir -Force
}

# Clear any stale off-screen coordinates in installed SQLite DB
$dbPath = Join-Path $inst "database\raina.db"
if (Test-Path $dbPath) {
    $env:RAINA_INST_DB = $dbPath
    python -c "import os, sqlite3; c=sqlite3.connect(os.environ['RAINA_INST_DB']); c.execute('DELETE FROM settings WHERE key IN (\"robot.x\",\"robot.y\")'); c.commit(); c.close()"
}

# Launch updated RAINA visibly on desktop!
Start-Process -FilePath "wscript.exe" -ArgumentList "`"$(Join-Path $inst 'Start-RAINA.vbs')`"" -WorkingDirectory $inst
Write-Host "[OK] Updated and launched local RAINA at: $inst" -ForegroundColor Green
