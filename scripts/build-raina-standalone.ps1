<#
.SYNOPSIS  Compiles standalone RAINA.exe (onedir) AND single-file RAINA-1.1.0-win-x64.exe (+ OneFile .zip) via PyInstaller.
.NOTES     Author: Arinde Maurice
           Zero hardcoded user paths: dynamically resolves a verified Python 3.x + Tcl/Tk 8.6 interpreter.
           Use -OneFileOnly to build only the single-file EXE & zip.
#>
param(
    [switch]$OneFileOnly
)

$ErrorActionPreference = "Stop"
$root = Split-Path -Parent $PSScriptRoot
Set-Location $root

function Resolve-VerifiedTclTkPython {
    $candidates = @()
    if ($env:LOCALAPPDATA) {
        $candidates += Join-Path $env:LOCALAPPDATA "Programs\Python\Python313\python.exe"
        $candidates += Join-Path $env:LOCALAPPDATA "Programs\Python\Python312\python.exe"
    }
    $cmdPy = Get-Command python -ErrorAction SilentlyContinue
    if ($cmdPy) { $candidates += $cmdPy.Source }
    if ($env:ProgramFiles) {
        $candidates += Join-Path $env:ProgramFiles "Python313\python.exe"
        $candidates += Join-Path $env:ProgramFiles "Python312\python.exe"
    }

    foreach ($py in ($candidates | Select-Object -Unique)) {
        if (-not $py -or -not (Test-Path $py)) { continue }
        $probe = & $py -c "import sys, pathlib, _tkinter, PyInstaller; bp=pathlib.Path(sys.base_prefix); ok=(bp/'tcl'/'tcl8.6'/'init.tcl').is_file() and (bp/'tcl'/'tk8.6'/'tk.tcl').is_file(); print('OK|' + str(bp) if ok else 'NO')" 2>$null
        if ($LASTEXITCODE -eq 0 -and $probe -like "OK|*") {
            return @{
                PythonExe  = $py
                BasePrefix = ($probe -split "\|", 2)[1].Trim()
            }
        }
    }
    throw "Could not find a Python 3.x interpreter with complete Tcl/Tk 8.6 (init.tcl + tk.tcl) and PyInstaller installed."
}

$pyInfo = Resolve-VerifiedTclTkPython
$pyExe  = $pyInfo.PythonExe
$pyBase = $pyInfo.BasePrefix
Write-Host "==> Using verified Python + Tcl/Tk build environment: $pyExe (base=$pyBase)" -ForegroundColor Cyan

# Ensure raina_icon.ico exists in robot\appearance\assets
$icoPath = Join-Path $root "robot\appearance\assets\raina_icon.ico"
if (-not (Test-Path $icoPath)) {
    & $pyExe -c "from PIL import Image; im=Image.open(r'robot\appearance\assets\raina_head.png').convert('RGBA'); im.save(r'robot\appearance\assets\raina_icon.ico', sizes=[(256,256),(128,128),(64,64),(32,32),(16,16)])"
}

$winOutDir = Join-Path $root "dist\windows"
New-Item -ItemType Directory -Force $winOutDir | Out-Null

if (-not $OneFileOnly) {
    Write-Host "==> Building standalone RAINA.exe (onedir) via PyInstaller..." -ForegroundColor Cyan
    $workDir = Join-Path $env:TEMP "raina_pyi_work"
    Remove-Item (Join-Path $root "dist\RAINA") -Recurse -Force -ErrorAction SilentlyContinue
    & $pyExe -m PyInstaller --noconfirm --clean --workpath $workDir RAINA.spec
    if ($LASTEXITCODE -ne 0) { throw "PyInstaller onedir build failed with exit code $LASTEXITCODE" }

    $distDir = Join-Path $root "dist\RAINA"

    # Mirror canonical lib\tcl8.6 and lib\tk8.6 beside RAINA.exe so even C-level Tcl fallback always resolves init.tcl
    New-Item -ItemType Directory -Force "$distDir\lib\tcl8.6", "$distDir\lib\tk8.6" | Out-Null
    Copy-Item "$pyBase\tcl\tcl8.6\*" "$distDir\lib\tcl8.6\" -Recurse -Force
    Copy-Item "$pyBase\tcl\tk8.6\*"  "$distDir\lib\tk8.6\"  -Recurse -Force
    if (Test-Path "$pyBase\tcl\tcl8") {
        New-Item -ItemType Directory -Force "$distDir\lib\tcl8" | Out-Null
        Copy-Item "$pyBase\tcl\tcl8\*" "$distDir\lib\tcl8\" -Recurse -Force
    }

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

    # Post-build verification of Tcl/Tk runtime completeness
    $requiredTclFiles = @(
        "$distDir\_internal\_tcl_data\init.tcl",
        "$distDir\_internal\_tk_data\tk.tcl",
        "$distDir\lib\tcl8.6\init.tcl",
        "$distDir\lib\tk8.6\tk.tcl",
        "$distDir\_internal\tcl86t.dll",
        "$distDir\_internal\tk86t.dll",
        "$distDir\_internal\_tkinter.pyd"
    )
    foreach ($req in $requiredTclFiles) {
        if (-not (Test-Path $req)) {
            throw "Post-build Tcl/Tk verification failed: missing $req"
        }
    }
    Write-Host "[OK] Verified Tcl/Tk 8.6 onedir bundle and RAINA.exe at: $distDir\RAINA.exe" -ForegroundColor Green
}

Write-Host "==> Building single-file Windows EXE (RAINA-1.1.0-win-x64.exe) via PyInstaller..." -ForegroundColor Cyan
$onefileWork = Join-Path $env:TEMP "raina_pyi_onefile"
& $pyExe -m PyInstaller --noconfirm --clean --workpath $onefileWork --distpath $winOutDir RAINA-onefile.spec
if ($LASTEXITCODE -ne 0) { throw "PyInstaller onefile build failed with exit code $LASTEXITCODE" }

$onefileExe = Join-Path $winOutDir "RAINA-1.1.0-win-x64.exe"
if (-not (Test-Path $onefileExe)) { throw "Missing single-file EXE at $onefileExe" }

$onefileZip = Join-Path $winOutDir "RAINA-1.1.0-win-x64-OneFile.zip"
Compress-Archive -Path $onefileExe -DestinationPath $onefileZip -Force
Write-Host "[OK] Built single-file EXE: $onefileExe and ZIP: $onefileZip" -ForegroundColor Green

# Update dist\windows\SHA256SUMS.txt
$hashLines = @()
foreach ($item in (Get-ChildItem $winOutDir -File | Where-Object { $_.Name -ne "SHA256SUMS.txt" } | Sort-Object Name)) {
    $h = (Get-FileHash -Algorithm SHA256 -Path $item.FullName).Hash.ToLowerInvariant()
    $hashLines += "$h  $($item.Name)"
}
$hashLines | Set-Content -Path (Join-Path $winOutDir "SHA256SUMS.txt") -Encoding ascii
Write-Host "[OK] Updated dist\windows\SHA256SUMS.txt" -ForegroundColor Green
