<#
.SYNOPSIS  Builds RAINA Windows release: portable zip + native installer, signs, checksums.
.NOTES     Author: Arinde Maurice
#>
$ErrorActionPreference = "Stop"
$root = Split-Path -Parent $PSScriptRoot
Set-Location $root
$ver = "0.5.0"
$stage = Join-Path $root "dist\_stage\RAINA"
$dist = Join-Path $root "dist\windows"
Remove-Item (Join-Path $root "dist\_stage"), $dist -Recurse -Force -ErrorAction SilentlyContinue
New-Item -ItemType Directory -Force $stage, $dist | Out-Null

cargo build --release
if ($LASTEXITCODE -ne 0) { throw "cargo build failed" }

# Payload (models are NOT bundled - local GGUF files are user-supplied / fetched by setup.bat)
$items = "apps","robot","customisation","security","scripts","ai\llama_cpp","docs","wiki"
foreach ($i in $items) {
  if (Test-Path $i) {
    $dest = Join-Path $stage $i; New-Item -ItemType Directory -Force (Split-Path $dest) | Out-Null
    Copy-Item $i $dest -Recurse -Force
  }
}
New-Item -ItemType Directory -Force "$stage\target\release","$stage\models\installed","$stage\database" | Out-Null
foreach ($b in "raina-ai","raina-agent","raina-voice") { Copy-Item "target\release\$b.exe" "$stage\target\release\" }
foreach ($f in "Start-RAINA.vbs","RAINA.bat","LAUNCH-RAINA-ROBOT.bat","setup.bat","README.md","LICENSE","CHANGELOG.md","ARCHITECTURE.md") { if (Test-Path $f) { Copy-Item $f $stage } }
Get-ChildItem $stage -Recurse -Directory -Filter "__pycache__" | Remove-Item -Recurse -Force
Set-Content "$stage\models\installed\PUT_GGUF_MODELS_HERE.txt" "Place .gguf models here (or run setup.bat). RAINA - Arinde Maurice"

$payload = Join-Path $root "installer\payload\RAINA-payload.zip"
New-Item -ItemType Directory -Force (Split-Path $payload) | Out-Null
Remove-Item $payload -ErrorAction SilentlyContinue
tar.exe -a -c -f $payload -C (Split-Path $stage) RAINA
# installer extracts INTO target dir, so zip contents must be rooted at RAINA contents:
Remove-Item $payload -Force
tar.exe -a -c -f $payload -C $stage .

Push-Location installer
cargo build --release
if ($LASTEXITCODE -ne 0) { Pop-Location; throw "installer build failed" }
Pop-Location
Copy-Item "installer\target\release\RAINA-Setup.exe" "$dist\RAINA-Setup-$ver-win-x64.exe"
tar.exe -a -c -f "$dist\RAINA-Portable-$ver-win-x64.zip" -C (Split-Path $stage) RAINA
Copy-Item "security\certs\public\ArindeMaurice-CodeSign.cer" $dist -ErrorAction SilentlyContinue
Remove-Item (Join-Path $root "dist\_stage") -Recurse -Force

# Sign & checksum (only when cert store is accessible; can also run sign-artifacts.ps1 directly)
$existingCert = Get-ChildItem Cert:\CurrentUser\My -ErrorAction SilentlyContinue | Where-Object { $_.Subject -match "CN=Arinde Maurice" } | Select-Object -First 1
if ($existingCert) {
  & "$PSScriptRoot\certs\sign-artifacts.ps1" -ArtifactDirectory $dist
} else {
  Write-Host "[Notice] Run .\scripts\certs\sign-artifacts.ps1 -ArtifactDirectory dist\windows outside sandbox to Authenticode-sign." -ForegroundColor Yellow
}
Get-ChildItem $dist | Select-Object Name, @{n="MB";e={[math]::Round($_.Length/1MB,1)}}
