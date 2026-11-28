<#
.SYNOPSIS
    Clones arindemaurice/Ryna into a separate read-only sibling folder and generates a Stage 1 reuse inventory.
.DESCRIPTION
    Project: RAINA (Local Autonomous AI Robot and Computer Agent)
    Author:  Arinde Maurice
    Strictly enforces Stage 1 rule: "Inspect the existing RYNA project for reusable components. Preserve RYNA unchanged."
#>

param(
    [string]$RynaRepoUrl = "https://github.com/arindemaurice/Ryna.git",
    [string]$ReferenceDir = ""
)

$ErrorActionPreference = "Stop"

$rainaRoot = (Resolve-Path (Join-Path $PSScriptRoot "..\..")).Path
if (-not $ReferenceDir) {
    $ReferenceDir = Join-Path (Split-Path $rainaRoot -Parent) "ryna-reference-readonly"
}

if (-not (Test-Path $ReferenceDir)) {
    Write-Host "Cloning $RynaRepoUrl into $ReferenceDir (preserving RYNA unchanged)..." -ForegroundColor Cyan
    git clone --depth 1 $RynaRepoUrl $ReferenceDir
} else {
    Write-Host "Using existing RYNA reference directory: $ReferenceDir" -ForegroundColor Cyan
}

$reportPath = Join-Path $rainaRoot "docs\RYNA_REUSE_AUDIT.md"
New-Item -ItemType Directory -Force -Path (Split-Path $reportPath -Parent) | Out-Null

$files = Get-ChildItem -Path $ReferenceDir -Recurse -File | Where-Object { $_.FullName -notmatch "\\\.git\\" }
$extSummary = $files | Group-Object Extension | Sort-Object Count -Descending | ForEach-Object {
    "| `$($_.Name)` | $($_.Count) |"
}

$report = @(
    "# RYNA Read-Only Inspection Inventory (Stage 1)"
    ""
    "- **Author:** Arinde Maurice"
    "- **Source Repository:** $RynaRepoUrl"
    "- **Local Read-Only Path:** ``$ReferenceDir``"
    "- **Inspected UTC:** $((Get-Date).ToUniversalTime().ToString('yyyy-MM-ddTHH:mm:ssZ'))"
    "- **Total Files Discovered:** $($files.Count)"
    ""
    "## File Breakdown by Extension"
    "| Extension | File Count |"
    "| :--- | ---: |"
) + $extSummary + @(
    ""
    "## Migration Screening Rules for RAINA"
    "- **Reusable:** Pure offline UI assets, robot animations, local data schemas, OS utility helpers."
    "- **Prohibited (Must Not Copy):** Any external AI API clients, cloud SDKs, hardcoded API keys, or simulated task stubs."
)

$report | Set-Content -Path $reportPath -Encoding UTF8
Write-Host "[OK] Generated Stage 1 RYNA audit inventory at: $reportPath" -ForegroundColor Green
