<#
.SYNOPSIS
    Audits required programming languages, compilers, and signing tools for RAINA.
.DESCRIPTION
    Project: RAINA (Local Autonomous AI Robot and Computer Agent)
    Author:  Arinde Maurice
    Checks host readiness without faking or simulating tool availability.
#>

$ErrorActionPreference = "Continue"

Write-Host "============================================================" -ForegroundColor Cyan
Write-Host " RAINA Development Toolchain Audit | Author: Arinde Maurice" -ForegroundColor Cyan
Write-Host "============================================================" -ForegroundColor Cyan

$checks = @(
    @{ Name = "Git";                    Cmd = "git";      Required = "Stage 1 (Core)";      AltPath = "C:\Program Files\Git\cmd\git.exe" },
    @{ Name = "Rust Compiler (rustc)";  Cmd = "rustc";    Required = "Stage 1 (Core)";      AltPath = "$env:USERPROFILE\.cargo\bin\rustc.exe" },
    @{ Name = "Cargo Package Manager";  Cmd = "cargo";    Required = "Stage 1 (Core)";      AltPath = "$env:USERPROFILE\.cargo\bin\cargo.exe" },
    @{ Name = "MSVC C++ (cl.exe)";      Cmd = "cl";       Required = "Stage 2 (llama.cpp)"; AltPath = "C:\Program Files (x86)\Microsoft Visual Studio\Installer\vswhere.exe" },
    @{ Name = "CMake";                  Cmd = "cmake";    Required = "Stage 2 (llama.cpp)"; AltPath = "C:\Program Files\CMake\bin\cmake.exe" },
    @{ Name = "Ninja Build";            Cmd = "ninja";    Required = "Stage 2 (llama.cpp)"; AltPath = "" },
    @{ Name = "LLVM / Clang (bindgen)"; Cmd = "clang";    Required = "Stage 2 (FFI)";       AltPath = "C:\Program Files\LLVM\bin\clang.exe" },
    @{ Name = "Flutter SDK";            Cmd = "flutter";  Required = "Stage 4 (Robot UI)";  AltPath = "C:\src\flutter\bin\flutter.bat" },
    @{ Name = "Dart SDK";               Cmd = "dart";     Required = "Stage 4 (Robot UI)";  AltPath = "C:\src\flutter\bin\dart.bat" },
    @{ Name = "Python 3 (Dev Utils)";   Cmd = "python";   Required = "Optional (Tooling)";  AltPath = "" },
    @{ Name = "Windows SignTool";       Cmd = "signtool"; Required = "Stage 10 (Signing)";  AltPath = "" },
    @{ Name = "SQLite3 CLI";            Cmd = "sqlite3";  Required = "Optional (DB Debug)"; AltPath = "" }
)

$missingMandatory = 0

foreach ($item in $checks) {
    $found = Get-Command $item.Cmd -ErrorAction SilentlyContinue
    if ($found) {
        Write-Host ("[OK]      {0,-25} -> {1}" -f $item.Name, $found.Source) -ForegroundColor Green
    } elseif ($item.AltPath -and (Test-Path $item.AltPath)) {
        Write-Host ("[PATH]    {0,-25} -> Installed at {1} (add to PATH / Dev Prompt)" -f $item.Name, $item.AltPath) -ForegroundColor Yellow
    } else {
        $color = if ($item.Required -like "Optional*") { "DarkYellow" } else { "Red" }
        if ($item.Required -notlike "Optional*") { $missingMandatory++ }
        Write-Host ("[MISSING] {0,-25} -> Needed for {1}" -f $item.Name, $item.Required) -ForegroundColor $color
    }
}

Write-Host "`n--- Rust Toolchain ABI Check ---" -ForegroundColor Cyan
$rustup = Get-Command rustup -ErrorAction SilentlyContinue
if ($rustup) {
    $active = & rustup show active-toolchain 2>$null
    Write-Host "Active Rust Toolchain: $active"
    if ($active -notmatch "msvc") {
        Write-Host "[ACTION NEEDED] Active Rust toolchain is GNU. Switch to MSVC after installing Visual Studio C++ Build Tools:" -ForegroundColor Yellow
        Write-Host "                rustup default stable-x86_64-pc-windows-msvc" -ForegroundColor Yellow
    } else {
        Write-Host "[OK] Rust MSVC ABI is active." -ForegroundColor Green
    }
}

Write-Host "`n--- Windows Code Signing Cmdlets (Arinde Maurice Provenance) ---" -ForegroundColor Cyan
$pki = Get-Command New-SelfSignedCertificate -ErrorAction SilentlyContinue
$auth = Get-Command Set-AuthenticodeSignature -ErrorAction SilentlyContinue
if ($pki -and $auth) {
    Write-Host "[OK] Windows PKI & Authenticode signing cmdlets are available." -ForegroundColor Green
} else {
    Write-Host "[MISSING] Windows PKI cmdlets unavailable." -ForegroundColor Red
}

Write-Host "============================================================" -ForegroundColor Cyan
if ($missingMandatory -eq 0) {
    Write-Host " RESULT: Host has all core toolchains installed." -ForegroundColor Green
} else {
    Write-Host " RESULT: $missingMandatory required toolchain component(s) still need installation." -ForegroundColor Yellow
    Write-Host " Run .\scripts\setup\install-windows-toolchains.ps1 to install them." -ForegroundColor Yellow
}
exit 0
