$port = 8765
$url = "http://127.0.0.1:$port/dashboard.html"
$serverScript = "C:\Scripts\r6_ui_server.py"

$listening = Get-NetTCPConnection -LocalPort $port -State Listen -ErrorAction SilentlyContinue
if (-not $listening) {
    $pyw = (Get-Command pythonw.exe -ErrorAction SilentlyContinue).Source
    if (-not $pyw) { $pyw = "pythonw.exe" }

    $psi = New-Object System.Diagnostics.ProcessStartInfo
    $psi.FileName = $pyw
    $psi.Arguments = "`"$serverScript`""
    $psi.WorkingDirectory = "C:\Scripts"
    $psi.CreateNoWindow = $true
    $psi.UseShellExecute = $false
    [System.Diagnostics.Process]::Start($psi) | Out-Null

    for ($i = 0; $i -lt 20; $i++) {
        Start-Sleep -Milliseconds 150
        if (Get-NetTCPConnection -LocalPort $port -State Listen -ErrorAction SilentlyContinue) { break }
    }
}

Start-Process $url
