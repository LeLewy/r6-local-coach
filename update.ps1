param(
    [string]$RepoRoot = $PSScriptRoot,
    [string]$InstallRoot = (Join-Path $env:LOCALAPPDATA "Programs\R6-Local-Coach"),
    [string]$AppDataRoot = (Join-Path $env:LOCALAPPDATA "R6-Local-Coach")
)

$ErrorActionPreference = "Stop"

if (Test-Path (Join-Path $RepoRoot ".git")) {
    Push-Location $RepoRoot
    try {
        git pull --ff-only
    } finally {
        Pop-Location
    }
}

& (Join-Path $RepoRoot "install.ps1") -SourceRoot $RepoRoot -InstallRoot $InstallRoot -AppDataRoot $AppDataRoot
