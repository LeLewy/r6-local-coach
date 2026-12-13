param(
    [string]$SourceRoot = (Split-Path -Parent $MyInvocation.MyCommand.Path),
    [string]$InstallRoot = (Join-Path $env:LOCALAPPDATA "Programs\R6-Local-Coach"),
    [string]$AppDataRoot = (Join-Path $env:LOCALAPPDATA "R6-Local-Coach")
)

$ErrorActionPreference = "Stop"

$DataRoot = Join-Path $AppDataRoot "data"
$ScriptsDir = Join-Path $InstallRoot "scripts"
$UiDir = Join-Path $InstallRoot "ui"

New-Item -ItemType Directory -Path $ScriptsDir -Force | Out-Null
New-Item -ItemType Directory -Path $UiDir -Force | Out-Null
New-Item -ItemType Directory -Path $DataRoot -Force | Out-Null

Get-NetTCPConnection -LocalPort 8765 -State Listen -ErrorAction SilentlyContinue | ForEach-Object {
    Stop-Process -Id $_.OwningProcess -Force -ErrorAction SilentlyContinue
}
Get-CimInstance Win32_Process -ErrorAction SilentlyContinue | Where-Object {
    $_.CommandLine -match "r6_watcher\.ps1|r6_sync\.ps1|r6_ui_server\.py"
} | ForEach-Object {
    Stop-Process -Id $_.ProcessId -Force -ErrorAction SilentlyContinue
}

if (Test-Path (Join-Path $SourceRoot "scripts\*")) {
    Copy-Item -Path (Join-Path $SourceRoot "scripts\*") -Destination $ScriptsDir -Recurse -Force
}
if (Test-Path (Join-Path $SourceRoot "ui\*")) {
    Copy-Item -Path (Join-Path $SourceRoot "ui\*") -Destination $UiDir -Recurse -Force
}
foreach ($f in @("README.md", "requirements.txt", "config.example.json", "update.ps1", "start_coach.vbs")) {
    $srcFile = Join-Path $SourceRoot $f
    if (Test-Path $srcFile) {
        Copy-Item -Path $srcFile -Destination (Join-Path $InstallRoot $f) -Force
    }
}

$targetCfg = Join-Path $AppDataRoot "config.json"
if (-not (Test-Path $targetCfg)) {
    $exampleCfg = Join-Path $SourceRoot "config.example.json"
    if (Test-Path $exampleCfg) {
        Copy-Item -Path $exampleCfg -Destination $targetCfg -Force
    }
}

$pywCmd = Get-Command pythonw.exe -ErrorAction SilentlyContinue | Select-Object -ExpandProperty Source -First 1
if (-not $pywCmd) {
    $pywCmd = Join-Path $env:LOCALAPPDATA "Microsoft\WindowsApps\pythonw.exe"
}

$vbsPath = Join-Path $InstallRoot "start_coach.vbs"
$wsh = New-Object -ComObject WScript.Shell
$wscriptExe = Join-Path $env:SystemRoot "System32\wscript.exe"

$desktopLnk = Join-Path ([Environment]::GetFolderPath("Desktop")) "R6 Siege Coach.lnk"
$startMenuDir = Join-Path ([Environment]::GetFolderPath("StartMenu")) "Programs\R6 Local Coach"
New-Item -ItemType Directory -Path $startMenuDir -Force | Out-Null
$startMenuLnk = Join-Path $startMenuDir "R6 Siege Coach.lnk"

foreach ($lnkPath in @($desktopLnk, $startMenuLnk)) {
    $shortcut = $wsh.CreateShortcut($lnkPath)
    $shortcut.TargetPath = $wscriptExe
    $shortcut.Arguments = "`"$vbsPath`""
    $shortcut.WorkingDirectory = $InstallRoot
    $shortcut.IconLocation = "$pywCmd,0"
    $shortcut.Description = "R6 Siege Coach starten und Dashboard oeffnen"
    $shortcut.Save()
}

Write-Host "OK: install.ps1 synchronisiert mit start_coach.vbs und beiden Verknuepfungen."
