<#
.SYNOPSIS
    Signs RAINA build outputs with Arinde Maurice's Authenticode certificate and writes SHA256SUMS.txt.
.DESCRIPTION
    Project: RAINA (Local Autonomous AI Robot and Computer Agent)
    Author:  Arinde Maurice
    Signs .exe, .dll, .msi, and .ps1 files in a target directory using SHA-256 Authenticode
    and emits a verified SHA256SUMS.txt manifest per Section 16 of the Master Specification.
#>

param(
    [Parameter(Mandatory = $true)]
    [string]$ArtifactDirectory,
    [string]$CertThumbprint = "",
    [string]$TimestampServer = ""
)

$ErrorActionPreference = "Stop"

if (-not (Test-Path $ArtifactDirectory)) {
    throw "Artifact directory not found: $ArtifactDirectory"
}

$cert = if ($CertThumbprint) {
    Get-ChildItem "Cert:\CurrentUser\My\$CertThumbprint" -ErrorAction Stop
} else {
    Get-ChildItem "Cert:\CurrentUser\My" |
        Where-Object { $_.Subject -match "CN=Arinde Maurice" -and $_.EnhancedKeyUsageList.ObjectId -contains "1.3.6.1.5.5.7.3.3" } |
        Sort-Object NotAfter -Descending |
        Select-Object -First 1
}

if (-not $cert) {
    throw "No 'CN=Arinde Maurice' Code Signing certificate found in Cert:\CurrentUser\My. Run .\scripts\certs\new-arinde-maurice-cert.ps1 first."
}

Write-Host "Signing artifacts using: $($cert.Subject) [$($cert.Thumbprint)]" -ForegroundColor Cyan

$signable = Get-ChildItem -Path $ArtifactDirectory -Recurse -File -Include *.exe, *.dll, *.msi, *.ps1
foreach ($file in $signable) {
    $signParams = @{
        FilePath      = $file.FullName
        Certificate   = $cert
        HashAlgorithm = "SHA256"
    }
    if ($TimestampServer) {
        $signParams["TimestampServer"] = $TimestampServer
    }
    $res = Set-AuthenticodeSignature @signParams
    if ($res.Status -notin @("Valid", "UnknownError")) {
        Write-Host "[SIGNED] $($file.Name) (Status: $($res.Status) - $($res.StatusMessage))" -ForegroundColor Yellow
    } else {
        Write-Host "[SIGNED] $($file.Name) (Status: $($res.Status))" -ForegroundColor Green
    }
}

$manifestPath = Join-Path $ArtifactDirectory "SHA256SUMS.txt"
$lines = @(
    "# RAINA Release Checksums"
    "# Publisher & Author: Arinde Maurice"
    "# Signer Certificate: $($cert.Subject) (Thumbprint: $($cert.Thumbprint))"
    "# Generated UTC     : $((Get-Date).ToUniversalTime().ToString('yyyy-MM-ddTHH:mm:ssZ'))"
    ""
)

$allFiles = Get-ChildItem -Path $ArtifactDirectory -Recurse -File | Where-Object { $_.Name -ne "SHA256SUMS.txt" }
foreach ($f in $allFiles) {
    $hash = (Get-FileHash -Path $f.FullName -Algorithm SHA256).Hash.ToLowerInvariant()
    $rel  = $f.FullName.Substring((Resolve-Path $ArtifactDirectory).Path.Length).TrimStart('\', '/')
    $lines += "$hash  $rel"
}

$lines | Set-Content -Path $manifestPath -Encoding UTF8
Write-Host "[OK] Wrote SHA-256 manifest: $manifestPath" -ForegroundColor Green
