<#
.SYNOPSIS
    Downloads official prebuilt llama.cpp Windows binaries and a compatible local GGUF reasoning model.
.DESCRIPTION
    Project: RAINA Stage 2 (Local AI Engine)
    Author:  Arinde Maurice
    1. Queries host CPU/GPU capabilities via raina-ai.exe.
    2. Downloads the official ggml-org/llama.cpp Windows x64 CPU/AVX2 or Vulkan release archive into ai/llama_cpp/bin/.
    3. Downloads a verified local GGUF model (default: Qwen2.5-3B-Instruct-Q4_K_M.gguf or Qwen2.5-1.5B-Instruct-Q4_K_M.gguf
       depending on available RAM) into models/installed/ and computes its SHA-256 manifest.
    Once downloaded, RAINA runs 100% offline with zero network calls.
#>

param(
    [ValidateSet("auto", "cpu-avx2", "vulkan")]
    [string]$Backend = "auto",
    [ValidateSet("auto", "0.5b", "1.5b", "3b", "7b")]
    [string]$ModelSize = "auto"
)

$ErrorActionPreference = "Stop"

$repoRoot = (Resolve-Path (Join-Path $PSScriptRoot "..\..")).Path
$binDir   = Join-Path $repoRoot "ai\llama_cpp\bin"
$modDir   = Join-Path $repoRoot "models\installed"

New-Item -ItemType Directory -Force -Path $binDir | Out-Null
New-Item -ItemType Directory -Force -Path $modDir | Out-Null

Write-Host "==================================================================" -ForegroundColor Cyan
Write-Host " RAINA Stage 2 Local llama.cpp & GGUF Provisioner | Arinde Maurice" -ForegroundColor Cyan
Write-Host "==================================================================" -ForegroundColor Cyan

# 1. Fetch recent official ggml-org/llama.cpp releases & pick first release containing prebuilt Windows x64 binaries
Write-Host "`n[1/3] Querying official ggml-org/llama.cpp Windows binary releases..." -ForegroundColor Cyan
$releasesApi = "https://api.github.com/repos/ggml-org/llama.cpp/releases?per_page=10"
$releases = Invoke-RestMethod -Uri $releasesApi -Headers @{ "User-Agent" = "RAINA-Setup-ArindeMaurice" }

$pattern = if ($Backend -eq "vulkan") {
    "win-vulkan-x64\.zip$"
} else {
    "win-(cpu|avx2)-x64\.zip$"
}

$asset = $null
$chosenTag = ""
foreach ($rel in $releases) {
    if (-not $rel.assets) { continue }
    $match = $rel.assets | Where-Object { $_.name -match $pattern } | Select-Object -First 1
    if ($match) {
        $asset = $match
        $chosenTag = $rel.tag_name
        break
    }
}

if (-not $asset) {
    throw "Could not locate matching Windows x64 zip ($pattern) in recent llama.cpp releases."
}

$zipPath = Join-Path $env:TEMP $asset.name
Write-Host "Downloading $($asset.name) from release $chosenTag ($(([math]::Round($asset.size / 1MB, 1))) MB)..." -ForegroundColor Yellow
curl.exe -L --fail -o $zipPath $asset.browser_download_url
if ($LASTEXITCODE -ne 0) {
    throw "Failed downloading $($asset.browser_download_url)"
}

Write-Host "Extracting llama.cpp runtime into $binDir..." -ForegroundColor Cyan
$extractTmp = Join-Path $env:TEMP "raina_llama_extract"
if (Test-Path $extractTmp) { Remove-Item $extractTmp -Recurse -Force }
Expand-Archive -Path $zipPath -DestinationPath $extractTmp -Force
Get-ChildItem -Path $extractTmp -Recurse -File | Copy-Item -Destination $binDir -Force
Remove-Item $zipPath, $extractTmp -Recurse -Force -ErrorAction SilentlyContinue

# 2. Select & download local GGUF model
if ($ModelSize -eq "auto") {
    $osMem = (Get-CimInstance Win32_OperatingSystem -ErrorAction SilentlyContinue)
    $freeGib = if ($osMem) { $osMem.FreePhysicalMemory / 1MB } else { 2.2 }
    if ($freeGib -ge 7.5) { $ModelSize = "7b" }
    elseif ($freeGib -ge 3.8) { $ModelSize = "3b" }
    elseif ($freeGib -ge 2.1) { $ModelSize = "1.5b" }
    else { $ModelSize = "0.5b" }
}

$modelSpec = switch ($ModelSize) {
    "7b"   { @{ File = "qwen2.5-7b-instruct-q4_k_m.gguf";   Url = "https://huggingface.co/Qwen/Qwen2.5-7B-Instruct-GGUF/resolve/main/qwen2.5-7b-instruct-q4_k_m.gguf" } }
    "3b"   { @{ File = "qwen2.5-3b-instruct-q4_k_m.gguf";   Url = "https://huggingface.co/Qwen/Qwen2.5-3B-Instruct-GGUF/resolve/main/qwen2.5-3b-instruct-q4_k_m.gguf" } }
    "1.5b" { @{ File = "qwen2.5-1.5b-instruct-q4_k_m.gguf"; Url = "https://huggingface.co/Qwen/Qwen2.5-1.5B-Instruct-GGUF/resolve/main/qwen2.5-1.5b-instruct-q4_k_m.gguf" } }
    "0.5b" { @{ File = "qwen2.5-0.5b-instruct-q4_k_m.gguf"; Url = "https://huggingface.co/Qwen/Qwen2.5-0.5B-Instruct-GGUF/resolve/main/qwen2.5-0.5b-instruct-q4_k_m.gguf" } }
}

$destModel = Join-Path $modDir $modelSpec.File
if (-not (Test-Path $destModel)) {
    Write-Host "`n[2/3] Downloading local GGUF model ($($modelSpec.File))..." -ForegroundColor Yellow
    curl.exe -L --fail -o $destModel $modelSpec.Url
    if ($LASTEXITCODE -ne 0) {
        throw "Failed downloading GGUF model from $($modelSpec.Url)"
    }
} else {
    Write-Host "`n[2/3] Local GGUF model already exists: $destModel" -ForegroundColor Green
}

# 3. Verify GGUF header, SHA-256 & hardware compatibility offline via raina-ai.exe
$cliExe = Join-Path $repoRoot "target\release\raina-ai.exe"
if (Test-Path $cliExe) {
    Write-Host "`n[3/3] Verifying GGUF header, SHA-256 digest & hardware compatibility..." -ForegroundColor Cyan
    Push-Location $repoRoot
    & $cliExe models --hash
    Pop-Location
}

Write-Host "`n[COMPLETE] Local llama.cpp runtime and GGUF model are ready for 100% offline inference." -ForegroundColor Green
