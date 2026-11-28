<#
.SYNOPSIS  Signs dist\RAINA\RAINA.exe, silently installs RAINA-Setup-1.0.0.exe to %LOCALAPPDATA%\Programs\RAINA, updates Desktop shortcut, and launches RAINA visibly.
.NOTES     Author: Arinde Maurice
#>
$ErrorActionPreference = "Stop"
$root = Split-Path -Parent $PSScriptRoot
Set-Location $root

# 1. Sign standalone RAINA.exe with Arinde Maurice Authenticode cert
$cert = Get-ChildItem "Cert:\CurrentUser\My" |
    Where-Object { $_.Subject -match "CN=Arinde Maurice" -and $_.EnhancedKeyUsageList.ObjectId -contains "1.3.6.1.5.5.7.3.3" } |
    Sort-Object NotAfter -Descending |
    Select-Object -First 1
if ($cert -and (Test-Path "dist\RAINA\RAINA.exe")) {
    Set-AuthenticodeSignature -FilePath "dist\RAINA\RAINA.exe" -Certificate $cert -HashAlgorithm SHA256 | Out-Null
    Write-Host "[SIGNED] dist\RAINA\RAINA.exe" -ForegroundColor Green
}

# 2. Gracefully stop any running RAINA instance & its local llama-server child process
Get-Process -Name "RAINA", "llama-server" -ErrorAction SilentlyContinue | Stop-Process -Force -ErrorAction SilentlyContinue
Get-CimInstance Win32_Process -Filter "Name='pythonw.exe' OR Name='python.exe'" -ErrorAction SilentlyContinue |
    Where-Object { $_.CommandLine -match "raina" -and $_.CommandLine -match "desktop_companion" } |
    ForEach-Object { Stop-Process -Id $_.ProcessId -Force -ErrorAction SilentlyContinue }
Start-Sleep -Milliseconds 700

# 3. Run signed Inno Setup installer silently to update %LOCALAPPDATA%\Programs\RAINA + Desktop RAINA.lnk
$setupExe = Join-Path $root "dist\windows\RAINA-Setup-1.0.0.exe"
$proc = Start-Process -FilePath $setupExe -ArgumentList '/VERYSILENT','/SUPPRESSMSGBOXES','/NORESTART','/TASKS="desktopicon"' -Wait -PassThru
Write-Host "[INSTALLED] RAINA-Setup-1.0.0.exe exit code: $($proc.ExitCode)" -ForegroundColor Cyan

# 4. Launch installed standalone RAINA.exe visibly onto the user's desktop
$installedExe = Join-Path $env:LOCALAPPDATA "Programs\RAINA\RAINA.exe"
if (Test-Path $installedExe) {
    Start-Process -FilePath $installedExe -WorkingDirectory (Split-Path $installedExe) -WindowStyle Normal
    Start-Sleep -Seconds 3
    $live = Get-Process -Name "RAINA" -ErrorAction SilentlyContinue
    Write-Host "[LIVE] Running RAINA process count: $(@($live).Count) from $installedExe" -ForegroundColor Green
} else {
    throw "Expected installed RAINA.exe at $installedExe"
}
