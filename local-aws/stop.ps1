# Stop the moto emulator started by start.ps1. All emulated resources are in memory and are lost.
$pidFile = Join-Path $PSScriptRoot ".moto.pid"
if (-not (Test-Path $pidFile)) { Write-Host "moto is not running (no pid file)"; exit 0 }
$id = Get-Content $pidFile
try { Stop-Process -Id $id -ErrorAction Stop; Write-Host "stopped moto (pid $id)" }
catch { Write-Host "moto (pid $id) was not running" }
Remove-Item $pidFile
