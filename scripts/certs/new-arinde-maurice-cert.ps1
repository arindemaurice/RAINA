<#
.SYNOPSIS
    Generates an X.509 Authenticode Code-Signing Certificate for Arinde Maurice.
.DESCRIPTION
    Project: RAINA (Local Autonomous AI Robot and Computer Agent)
    Author:  Arinde Maurice
    Creates a 4096-bit RSA SHA-256 Code-Signing certificate in CurrentUser\My,
    exports the public verification certificate (.cer) to security/certs/public/,
    and optionally exports a password-protected .pfx to security/certs/private/ (git-ignored).
#>

param(
    [string]$Subject = "CN=Arinde Maurice, O=Arinde Maurice, OU=RAINA Autonomous Systems",
    [string]$FriendlyName = "Arinde Maurice - RAINA Code Signing",
    [int]$ValidYears = 5,
    [SecureString]$PfxPassword
)

$ErrorActionPreference = "Stop"

$repoRoot = Resolve-Path (Join-Path $PSScriptRoot "..\..")
$pubDir   = Join-Path $repoRoot "security\certs\public"
$privDir  = Join-Path $repoRoot "security\certs\private"

New-Item -ItemType Directory -Force -Path $pubDir | Out-Null
New-Item -ItemType Directory -Force -Path $privDir | Out-Null

Write-Host "Generating X.509 Code Signing Certificate for: $Subject" -ForegroundColor Cyan

$cert = New-SelfSignedCertificate `
    -Type CodeSigningCert `
    -Subject $Subject `
    -FriendlyName $FriendlyName `
    -KeyAlgorithm RSA `
    -KeyLength 4096 `
    -HashAlgorithm SHA256 `
    -KeyExportPolicy Exportable `
    -CertStoreLocation "Cert:\CurrentUser\My" `
    -NotAfter (Get-Date).AddYears($ValidYears)

$cerPath = Join-Path $pubDir "ArindeMaurice-RAINA-CodeSigning.cer"
Export-Certificate -Cert $cert -FilePath $cerPath -Force | Out-Null

Write-Host "[OK] Created Certificate Thumbprint : $($cert.Thumbprint)" -ForegroundColor Green
Write-Host "[OK] Exported Public Certificate    : $cerPath" -ForegroundColor Green

if ($PfxPassword) {
    $pfxPath = Join-Path $privDir "ArindeMaurice-RAINA-CodeSigning.pfx"
    Export-PfxCertificate -Cert $cert -FilePath $pfxPath -Password $PfxPassword -Force | Out-Null
    Write-Host "[OK] Exported Private PFX (git-ignored): $pfxPath" -ForegroundColor Green
}

Write-Host "`nNOTE: To trust local developer builds on this PC without SmartScreen/Unknown Publisher warnings," -ForegroundColor Yellow
Write-Host "      import '$cerPath' into Cert:\CurrentUser\Root when prompted by Windows." -ForegroundColor Yellow
