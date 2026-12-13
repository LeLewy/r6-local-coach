$gameProcs = @("RainbowSix", "RainbowSix_BE")
$syncScript = Join-Path (Split-Path -Parent $MyInvocation.MyCommand.Path) "r6_sync.ps1"
$wasRunning = $false

while ($true) {
    $running = @(Get-Process -Name $gameProcs -ErrorAction SilentlyContinue).Count -gt 0
    if ($running) {
        $wasRunning = $true
    } elseif ($wasRunning) {
        $wasRunning = $false
        Start-Sleep -Seconds 5
        try {
            $psi = New-Object System.Diagnostics.ProcessStartInfo
            $psi.FileName = "powershell.exe"
            $psi.Arguments = "-NoProfile -ExecutionPolicy Bypass -WindowStyle Hidden -File `"$syncScript`""
            $psi.WorkingDirectory = (Split-Path -Parent $MyInvocation.MyCommand.Path)
            $psi.CreateNoWindow = $true
            $psi.UseShellExecute = $false
            $proc = [System.Diagnostics.Process]::Start($psi)
            $proc.WaitForExit()
        } catch {
        }
    }
    Start-Sleep -Seconds 10
}
