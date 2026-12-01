param(
    [Parameter(Mandatory = $true)][string]$InstallDir,
    [switch]$TrustCert,
    [switch]$EnableAutostart
)

$ErrorActionPreference = "SilentlyContinue"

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
