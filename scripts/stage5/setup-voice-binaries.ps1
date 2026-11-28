<#
.SYNOPSIS
    Downloads official standalone whisper.cpp, Piper neural TTS, and Silero VAD ONNX models for RAINA Stage 5.
.DESCRIPTION
    Project: RAINA Stage 5 (Voice & Conversation Engine)
    Author:  Arinde Maurice
    Places:
      - whisper-cli.exe + DLLs -> voice/recognition/bin/
      - ggml-tiny.en.bin       -> models/voices/
      - piper.exe + espeak-ng  -> voice/synthesis/bin/
      - en_US-amy-medium.onnx  -> models/voices/
      - silero_vad.onnx        -> models/voices/
#>

$ErrorActionPreference = "Stop"

$repoRoot  = (Resolve-Path (Join-Path $PSScriptRoot "..\..")).Path
$sttBinDir = Join-Path $repoRoot "voice\recognition\bin"
$ttsBinDir = Join-Path $repoRoot "voice\synthesis\bin"
$voicesDir = Join-Path $repoRoot "models\voices"

New-Item -ItemType Directory -Force -Path $sttBinDir, $ttsBinDir, $voicesDir | Out-Null

Write-Host "==================================================================" -ForegroundColor Cyan
Write-Host " RAINA Stage 5 Native Voice Binaries Provisioner | Arinde Maurice" -ForegroundColor Cyan
Write-Host "==================================================================" -ForegroundColor Cyan

# 1. whisper.cpp Windows x64 binary + ggml-tiny.en.bin
Write-Host "`n[1/4] Fetching official ggml-org/whisper.cpp Windows x64 binary..." -ForegroundColor Cyan
$wRel = Invoke-RestMethod -Uri "https://api.github.com/repos/ggml-org/whisper.cpp/releases?per_page=8" -Headers @{ "User-Agent" = "RAINA-Setup" }
$wAsset = $null
foreach ($r in $wRel) {
    $m = $r.assets | Where-Object { $_.name -match "whisper-bin-x64\.zip$" -or $_.name -match "win-x64\.zip$" } | Select-Object -First 1
    if ($m) { $wAsset = $m; break }
}
if ($wAsset) {
    $wZip = Join-Path $env:TEMP $wAsset.name
    curl.exe -L --fail -o $wZip $wAsset.browser_download_url
    $wTmp = Join-Path $env:TEMP "raina_whisper_extract"
    if (Test-Path $wTmp) { Remove-Item $wTmp -Recurse -Force }
    Expand-Archive -Path $wZip -DestinationPath $wTmp -Force
    Get-ChildItem $wTmp -Recurse -File | Copy-Item -Destination $sttBinDir -Force
    Remove-Item $wZip, $wTmp -Recurse -Force -ErrorAction SilentlyContinue
}

$ggmlModel = Join-Path $voicesDir "ggml-tiny.en.bin"
if (-not (Test-Path $ggmlModel)) {
    Write-Host "`n[2/4] Downloading ggml-tiny.en.bin (~75 MB)..." -ForegroundColor Yellow
    curl.exe -L --fail -o $ggmlModel "https://huggingface.co/ggerganov/whisper.cpp/resolve/main/ggml-tiny.en.bin"
}

# 2. Piper Neural TTS Windows amd64 + Amy Neural Voice (.onnx + .onnx.json)
Write-Host "`n[3/4] Downloading Piper Neural TTS Windows x64 + en_US-amy-medium voice..." -ForegroundColor Cyan
$piperZip = Join-Path $env:TEMP "piper_windows_amd64.zip"
curl.exe -L --fail -o $piperZip "https://github.com/rhasspy/piper/releases/latest/download/piper_windows_amd64.zip"
$pTmp = Join-Path $env:TEMP "raina_piper_extract"
if (Test-Path $pTmp) { Remove-Item $pTmp -Recurse -Force }
Expand-Archive -Path $piperZip -DestinationPath $pTmp -Force
Copy-Item -Path (Join-Path $pTmp "piper\*") -Destination $ttsBinDir -Recurse -Force
Remove-Item $piperZip, $pTmp -Recurse -Force -ErrorAction SilentlyContinue

$amyOnnx = Join-Path $voicesDir "en_US-amy-medium.onnx"
$amyJson = Join-Path $voicesDir "en_US-amy-medium.onnx.json"
if (-not (Test-Path $amyOnnx)) {
    curl.exe -L --fail -o $amyOnnx "https://huggingface.co/rhasspy/piper-voices/resolve/main/en/en_US/amy/medium/en_US-amy-medium.onnx"
    curl.exe -L --fail -o $amyJson "https://huggingface.co/rhasspy/piper-voices/resolve/main/en/en_US/amy/medium/en_US-amy-medium.onnx.json"
}

# 3. Silero VAD ONNX (~2 MB)
$sileroOnnx = Join-Path $voicesDir "silero_vad.onnx"
if (-not (Test-Path $sileroOnnx)) {
    Write-Host "`n[4/4] Downloading Silero VAD ONNX model..." -ForegroundColor Cyan
    curl.exe -L --fail -o $sileroOnnx "https://github.com/snakers4/silero-vad/raw/master/src/silero_vad/data/silero_vad.onnx"
}

Write-Host "`n[COMPLETE] Stage 5 native voice binaries & neural voices installed in voice/ and models/voices/!" -ForegroundColor Green
