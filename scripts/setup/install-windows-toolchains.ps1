<#
.SYNOPSIS
    Installs missing Windows development toolchains required to build RAINA.
.DESCRIPTION
    Project: RAINA (Local Autonomous AI Robot and Computer Agent)
    Author:  Arinde Maurice
    Installs MSVC C++ Build Tools, CMake, Ninja, LLVM/Clang, Vulkan SDK, and Flutter via WinGet,
    then switches Rust to the x86_64-pc-windows-msvc ABI.
#>

param(
    [switch]$IncludeVulkan = $true,
    [switch]$IncludeInnoSetup = $true
)

$ErrorActionPreference = "Stop"

Write-Host "Installing RAINA Windows development toolchains (Author: Arinde Maurice)..." -ForegroundColor Cyan

$packages = @(
    @{ Id = "Microsoft.VisualStudio.2022.BuildTools"; Extra = '--override "--wait --passive --add Microsoft.VisualStudio.Workload.VCTools --includeRecommended"' },
    @{ Id = "Kitware.CMake";                          Extra = "" },
    @{ Id = "Ninja-build.Ninja";                      Extra = "" },
    @{ Id = "LLVM.LLVM";                              Extra = "" },
    @{ Id = "Google.Flutter";                         Extra = "" }
)

if ($IncludeVulkan) {
    $packages += @{ Id = "KhronosGroup.VulkanSDK"; Extra = "" }
}
if ($IncludeInnoSetup) {
    $packages += @{ Id = "JRSoftware.InnoSetup"; Extra = "" }
}

foreach ($pkg in $packages) {
    Write-Host "`n>>> Installing $($pkg.Id)..." -ForegroundColor Cyan
    $cmd = "winget install --id $($pkg.Id) --exact --accept-source-agreements --accept-package-agreements $($pkg.Extra)"
    Invoke-Expression $cmd
}

if (Test-Path "C:\Program Files\LLVM\bin") {
    [Environment]::SetEnvironmentVariable("LIBCLANG_PATH", "C:\Program Files\LLVM\bin", "User")
    Write-Host "[OK] Set LIBCLANG_PATH=C:\Program Files\LLVM\bin" -ForegroundColor Green
}

Write-Host "`n>>> Switching Rust default toolchain to stable-x86_64-pc-windows-msvc..." -ForegroundColor Cyan
rustup toolchain install stable-x86_64-pc-windows-msvc
rustup default stable-x86_64-pc-windows-msvc
rustup component add clippy rustfmt

Write-Host "`n>>> Toolchain installation complete. Restart your terminal and run .\scripts\setup\check-toolchains.ps1" -ForegroundColor Green
