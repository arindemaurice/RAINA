<#
.SYNOPSIS  Compiles standalone RAINA.exe (PyInstaller) and bundles local llama.cpp, Rust binaries, avatars, and offline STT.
.NOTES     Author: Arinde Maurice
#>
$ErrorActionPreference = "Stop"
$root = Split-Path -Parent $PSScriptRoot
Set-Location $root

# Ensure raina_icon.ico exists in robot\appearance\assets
$icoPath = Join-Path $root "robot\appearance\assets\raina_icon.ico"
if (-not (Test-Path $icoPath)) {
    python -c "from PIL import Image; im=Image.open(r'robot\appearance\assets\raina_head.png').convert('RGBA'); im.save(r'robot\appearance\assets\raina_icon.ico', sizes=[(256,256),(128,128),(64,64),(32,32),(16,16)])"
}

Write-Host "==> Building standalone RAINA.exe via PyInstaller..." -ForegroundColor Cyan
$workDir = Join-Path $env:TEMP "raina_pyi_work"
Remove-Item (Join-Path $root "dist\RAINA") -Recurse -Force -ErrorAction SilentlyContinue
python -m PyInstaller --noconfirm --workpath $workDir RAINA.spec
if ($LASTEXITCODE -ne 0) { throw "PyInstaller failed with exit code $LASTEXITCODE" }

$distDir = Join-Path $root "dist\RAINA"

# Copy editable avatar folders directly alongside RAINA.exe so 'Open Avatar Folder' works cleanly
New-Item -ItemType Directory -Force "$distDir\robot\appearance\assets", "$distDir\robot\appearance\photo", "$distDir\database" | Out-Null
Copy-Item "robot\appearance\assets\*" "$distDir\robot\appearance\assets\" -Force
Copy-Item "robot\appearance\photo\*"  "$distDir\robot\appearance\photo\"  -Force

# Bundle local llama.cpp runtime
if (Test-Path "ai\llama_cpp\bin") {
    New-Item -ItemType Directory -Force "$distDir\ai\llama_cpp\bin" | Out-Null
    Copy-Item "ai\llama_cpp\bin\*" "$distDir\ai\llama_cpp\bin\" -Force
}

# Bundle compiled Rust Stage 3 binaries
New-Item -ItemType Directory -Force "$distDir\bin" | Out-Null
foreach ($rbin in @("raina-agent.exe", "raina-ai.exe", "raina-hardware.exe")) {
    $src = Join-Path $root "target\release\$rbin"
    if (Test-Path $src) { Copy-Item $src "$distDir\bin\$rbin" -Force }
}

# Bundle local GGUF model
if (Test-Path "models\installed") {
    New-Item -ItemType Directory -Force "$distDir\models\installed" | Out-Null
    Copy-Item "models\installed\*.gguf" "$distDir\models\installed\" -Force -ErrorAction SilentlyContinue
}

# Bundle cached faster-whisper tiny.en offline STT model if present on host
$hfCache = Join-Path $env:USERPROFILE ".cache\huggingface\hub\models--Systran--faster-whisper-tiny.en\snapshots"
if (Test-Path $hfCache) {
    $snap = Get-ChildItem $hfCache -Directory | Select-Object -First 1
    if ($snap) {
        $sttOut = Join-Path $distDir "models\faster-whisper-tiny.en"
        New-Item -ItemType Directory -Force $sttOut | Out-Null
        Copy-Item "$($snap.FullName)\*" $sttOut -Recurse -Force
        Write-Host "Bundled offline faster-whisper-tiny.en model into dist\RAINA\models" -ForegroundColor Green
    }
}

Copy-Item "Start-RAINA.vbs" "$distDir\Start-RAINA.vbs" -Force
Write-Host "[OK] Standalone RAINA build ready at: $distDir\RAINA.exe" -ForegroundColor Green
