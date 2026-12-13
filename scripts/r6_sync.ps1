param(
    [switch]$Force,
    [switch]$WaitForGameExit
)

$ErrorActionPreference = "Stop"

if ($WaitForGameExit) {
    $gameProcs = @("RainbowSix", "RainbowSix_BE")
    while ($true) {
        $running = Get-Process -Name $gameProcs -ErrorAction SilentlyContinue
        if (-not $running) { break }
        Start-Sleep -Seconds 5
    }
}

$ScriptDir = Split-Path -Parent $MyInvocation.MyCommand.Path
$env:PYTHONPATH = $ScriptDir
$py = (Get-Command pythonw.exe -ErrorAction SilentlyContinue).Source
if (-not $py) { $py = (Get-Command python.exe -ErrorAction SilentlyContinue).Source }
if (-not $py) { $py = "pythonw.exe" }

function Invoke-QuietPy([string[]]$PyArgs) {
    $psi = New-Object System.Diagnostics.ProcessStartInfo
    $psi.FileName = $py
    $psi.Arguments = ($PyArgs -join " ")
    $psi.WorkingDirectory = $ScriptDir
    $psi.CreateNoWindow = $true
    $psi.UseShellExecute = $false
    $proc = [System.Diagnostics.Process]::Start($psi)
    $proc.WaitForExit()
    if ($proc.ExitCode -ne 0) {
        throw "Python fehlgeschlagen ($($PyArgs -join ' ')) mit ExitCode $($proc.ExitCode)"
    }
}

if ($Force) {
    Invoke-QuietPy @((Join-Path $ScriptDir "r6_batch.py"))
} else {
    Invoke-QuietPy @((Join-Path $ScriptDir "r6_batch.py"))
}

Invoke-QuietPy @((Join-Path $ScriptDir "r6_export_ranked.py"))
Invoke-QuietPy @((Join-Path $ScriptDir "r6_health_check.py"))
Invoke-QuietPy @((Join-Path $ScriptDir "r6_local_coach.py"))
