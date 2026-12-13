param([switch]$Force)

$ErrorActionPreference = "Stop"
$py = (Get-Command python.exe -ErrorAction SilentlyContinue).Source
if (-not $py) { $py = "python.exe" }

function Invoke-QuietPython([string[]]$ScriptArgs) {
    $psi = New-Object System.Diagnostics.ProcessStartInfo
    $psi.FileName = $py
    $psi.Arguments = ($ScriptArgs -join " ")
    $psi.WorkingDirectory = "C:\Scripts"
    $psi.CreateNoWindow = $true
    $psi.UseShellExecute = $false
    $proc = [System.Diagnostics.Process]::Start($psi)
    $proc.WaitForExit()
    if ($proc.ExitCode -ne 0) {
        throw "Python-Skript fehlgeschlagen ($($ScriptArgs -join ' ')) mit ExitCode $($proc.ExitCode)"
    }
}

$batchArgs = @("`"C:\Scripts\r6_batch.py`"")
if ($Force) { $batchArgs += "--force" }

Invoke-QuietPython $batchArgs
Invoke-QuietPython @("`"C:\Scripts\r6_export_ranked.py`"")
Invoke-QuietPython @("`"C:\Scripts\r6_local_coach.py`"")
