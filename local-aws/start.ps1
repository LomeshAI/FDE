# Start the moto AWS emulator on http://localhost:4566 (no Docker needed), then seed it.
# Usage:  .\local-aws\start.ps1
$ErrorActionPreference = "Stop"
$here = $PSScriptRoot
$py = Join-Path $here ".venv\Scripts\python.exe"
$pidFile = Join-Path $here ".moto.pid"
$port = 4566

if (-not (Test-Path $py)) {
    Write-Host "Creating venv and installing requirements..."
    python -m venv (Join-Path $here ".venv")
    & $py -m pip install -q -r (Join-Path $here "requirements.txt")
}

if (Test-Path $pidFile) {
    $old = Get-Content $pidFile
    if (Get-Process -Id $old -ErrorAction SilentlyContinue) {
        Write-Host "moto already running (pid $old) on port $port"
        & $py (Join-Path $here "seed.py")
        exit 0
    }
    Remove-Item $pidFile
}

$log = Join-Path $here "moto.log"
$proc = Start-Process -FilePath $py -ArgumentList "-m", "moto.server", "-H", "127.0.0.1", "-p", "$port" `
    -RedirectStandardOutput $log -RedirectStandardError "$log.err" -WindowStyle Hidden -PassThru
$proc.Id | Set-Content $pidFile

$ready = $false
for ($i = 0; $i -lt 30; $i++) {
    try { Invoke-WebRequest "http://127.0.0.1:$port/moto-api/" -UseBasicParsing -TimeoutSec 1 | Out-Null; $ready = $true; break }
    catch { Start-Sleep -Milliseconds 500 }
}
if (-not $ready) { Write-Error "moto did not start; see $log.err" }

Write-Host "moto running (pid $($proc.Id)) at http://localhost:$port  -  dashboard: http://localhost:$port/moto-api/"
& $py (Join-Path $here "seed.py")
