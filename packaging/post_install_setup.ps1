param(
    [Parameter(Mandatory = $true)][string]$InstallDir,
    [switch]$TrustCert,
    [switch]$EnableAutostart
)

$ErrorActionPreference = "SilentlyContinue"

# Automatically deactivate and clean up any legacy out-of-production RYNA installation on upgrade
Get-Process -Name "RYNA" -ErrorAction SilentlyContinue | Stop-Process -Force -ErrorAction SilentlyContinue
foreach ($legacyItem in @(
    (Join-Path $env:APPDATA "Microsoft\Windows\Start Menu\Programs\Startup\RYNA.vbs"),
    (Join-Path $env:USERPROFILE "Desktop\RYNA.lnk"),
    (Join-Path $env:USERPROFILE "OneDrive\Desktop\RYNA.lnk"),
    (Join-Path $env:APPDATA "Microsoft\Windows\Start Menu\Programs\RYNA"),
    (Join-Path $env:LOCALAPPDATA "RYNA"),
    (Join-Path $env:APPDATA "RYNA")
)) {
    if (Test-Path -LiteralPath $legacyItem) {
        Remove-Item -LiteralPath $legacyItem -Recurse -Force -ErrorAction SilentlyContinue
    }
}

if ($TrustCert) {
    $cer = Join-Path $InstallDir "certs\ArindeMaurice-CodeSign.cer"
    if (Test-Path $cer) {
        Import-Certificate -FilePath $cer -CertStoreLocation "Cert:\CurrentUser\Root" | Out-Null
        Import-Certificate -FilePath $cer -CertStoreLocation "Cert:\CurrentUser\TrustedPublisher" | Out-Null
    }
}

if ($EnableAutostart) {
    $startupDir = Join-Path $env:APPDATA "Microsoft\Windows\Start Menu\Programs\Startup"
    New-Item -ItemType Directory -Force $startupDir | Out-Null
    $vbsPath = Join-Path $startupDir "RAINA.vbs"
    $exePath = (Join-Path $InstallDir "RAINA.exe").Replace('"', '""')
    $dirEsc  = $InstallDir.Replace('"', '""')
    $vbs = @(
        "' RAINA Always-On Startup Launcher (Copyright (c) 2026 Arinde Maurice)",
        'Set sh = CreateObject("WScript.Shell")',
        "sh.CurrentDirectory = ""$dirEsc""",
        "sh.Run """"""$exePath"""""", 1, False"
    ) -join "`r`n"
    $vbs | Set-Content -Path $vbsPath -Encoding UTF8
}
