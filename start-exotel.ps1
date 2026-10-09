$ErrorActionPreference = 'Stop'
Set-Location -LiteralPath $PSScriptRoot
$phonePython = Join-Path $PSScriptRoot '.venv\Scripts\python.exe'
if (-not (Test-Path -LiteralPath $phonePython)) { throw 'Run start.ps1 once to create the Python environment.' }
& $phonePython scripts/exotel_setup.py
if ($LASTEXITCODE -ne 0) { throw 'Phone configuration failed.' }
Write-Host 'Phone adapter only: 127.0.0.1:8001. Tunnel this port, not 8000. Ctrl+C stops it.'
& $phonePython -m uvicorn app.exotel:app --host 127.0.0.1 --port 8001 --workers 1 --ws-max-size 262144 --ws-max-queue 8 --no-access-log --log-level warning
