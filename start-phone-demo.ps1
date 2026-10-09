param([switch]$Stop, [switch]$Status)

$ErrorActionPreference = 'Stop'
Set-Location -LiteralPath $PSScriptRoot
$phonePython = Join-Path $PSScriptRoot '.venv\Scripts\python.exe'
$phoneTunnel = Join-Path $PSScriptRoot 'tmp\cloudflared.exe'
$runtimeFolder = Join-Path $PSScriptRoot 'tmp'
$runtimeFile = Join-Path $runtimeFolder 'exotel-runtime.json'
New-Item -ItemType Directory -Path $runtimeFolder -Force | Out-Null
$runtime = @{}
if (Test-Path -LiteralPath $runtimeFile) {
    $saved = Get-Content -LiteralPath $runtimeFile -Raw | ConvertFrom-Json
    foreach ($property in $saved.PSObject.Properties) { $runtime[$property.Name] = $property.Value }
}

function Save-Runtime {
    $runtime | ConvertTo-Json | Set-Content -LiteralPath $runtimeFile -Encoding UTF8
}

function Get-OwnedProcess($number, $started, $kind) {
    if (-not $number -or -not $started) { return $null }
    $process = Get-Process -Id ([int]$number) -ErrorAction SilentlyContinue
    if (-not $process -or $process.StartTime.ToUniversalTime().Ticks -ne [long]$started) { return $null }
    if ($kind -eq 'tunnel') {
        if ($process.Path -ne $phoneTunnel) { return $null }
    } else {
        $details = Get-CimInstance Win32_Process -Filter "ProcessId = $number"
        if ($details.Name -ne 'python.exe' -or $details.CommandLine -notmatch '\bapp\.exotel:app\b') { return $null }
    }
    return $process
}

function Test-PhoneReadiness([switch]$Local) {
    $checkArguments = @('scripts/exotel_check.py')
    if ($Local) { $checkArguments += '--local' }
    $result = & $phonePython @checkArguments
    if (-not $result) { throw 'Phone readiness checker returned no result.' }
    return ($result | ConvertFrom-Json)
}

if ($Stop -and $Status) { throw 'Choose either -Stop or -Status.' }
if ($Status) {
    $localCheck = Test-PhoneReadiness -Local
    Write-Host "Local phone ready: $($localCheck.ready) ($($localCheck.reason))"
    $publicCheck = Test-PhoneReadiness
    Write-Host "Public phone ready: $($publicCheck.ready) ($($publicCheck.reason))"
    if (-not $localCheck.ready -or -not $publicCheck.ready) { exit 1 }
    Write-Host 'READY: authenticated adapter and tunnel respond. Gemini is checked when a call starts.'
    exit 0
}

if ($Stop) {
    foreach ($kind in @('tunnel', 'server')) {
        $process = Get-OwnedProcess $runtime["${kind}_id"] $runtime["${kind}_started"] $kind
        if ($process) { Stop-Process -Id $process.Id; Write-Host "Stopped managed phone $kind." }
    }
    if (Test-Path -LiteralPath $runtimeFile) { Remove-Item -LiteralPath $runtimeFile }
    Write-Host 'Phone demo stopped. Browser app and credentials were preserved.'
    exit 0
}

if (-not (Test-Path -LiteralPath $phonePython)) { throw 'Create the project Python environment first with start.ps1.' }
if (-not (Test-Path -LiteralPath $phoneTunnel)) { throw 'cloudflared.exe is missing from tmp. See EXOTEL.md for the official download.' }
& $phonePython scripts/exotel_setup.py
if ($LASTEXITCODE -ne 0) { throw 'Phone credential/setup validation failed.' }

$stamp = Get-Date -Format 'yyyyMMdd-HHmmssfff'
$listener = Get-NetTCPConnection -LocalPort 8001 -State Listen -ErrorAction SilentlyContinue | Select-Object -First 1
if ($listener) {
    $details = Get-CimInstance Win32_Process -Filter "ProcessId = $($listener.OwningProcess)"
    if ($listener.LocalAddress -ne '127.0.0.1' -or $details.Name -ne 'python.exe' -or $details.CommandLine -notmatch '\bapp\.exotel:app\b') {
        throw 'Port 8001 belongs to another process or a non-local listener. It was not changed.'
    }
    Write-Host 'Reusing phone adapter on 127.0.0.1:8001.'
} else {
    $arguments = '-m uvicorn app.exotel:app --host 127.0.0.1 --port 8001 --workers 1 --ws-max-size 262144 --ws-max-queue 8 --no-access-log --log-level warning'
    $launched = Start-Process -FilePath $phonePython -ArgumentList $arguments -WorkingDirectory $PSScriptRoot -WindowStyle Hidden -PassThru `
        -RedirectStandardOutput (Join-Path $runtimeFolder "phone-server-$stamp.out.log") `
        -RedirectStandardError (Join-Path $runtimeFolder "phone-server-$stamp.err.log")
    $deadline = (Get-Date).AddSeconds(12)
    do {
        Start-Sleep -Milliseconds 250
        $listener = Get-NetTCPConnection -LocalPort 8001 -State Listen -ErrorAction SilentlyContinue | Select-Object -First 1
    } until ($listener -or $launched.HasExited -or (Get-Date) -ge $deadline)
    if (-not $listener) { throw 'Phone server did not start. Inspect the newest tmp/phone-server-*.err.log.' }
    Write-Host 'Started phone adapter on 127.0.0.1:8001.'
}
$server = Get-Process -Id $listener.OwningProcess
$runtime['server_id'] = $server.Id
$runtime['server_started'] = $server.StartTime.ToUniversalTime().Ticks.ToString()
Save-Runtime
$localCheck = Test-PhoneReadiness -Local
if (-not $localCheck.ready) {
    throw "Phone adapter is not ready ($($localCheck.reason)). Check the server logs; after updating adapter code, restart only the phone server and preserve the tunnel."
}

$previousPublicUrl = $runtime['public_url']
$tunnel = Get-OwnedProcess $runtime['tunnel_id'] $runtime['tunnel_started'] 'tunnel'
if (-not $tunnel) {
    $tunnelLog = Join-Path $runtimeFolder "phone-tunnel-$stamp.log"
    # Info level cannot print request Authorization headers; avoid debug logging.
    # IPv4 avoids unreachable IPv6 routes seen in the previous tunnel logs.
    $arguments = 'tunnel --url http://127.0.0.1:8001 --protocol http2 --edge-ip-version 4 --no-autoupdate --loglevel info --logfile "' + $tunnelLog + '"'
    $tunnel = Start-Process -FilePath $phoneTunnel -ArgumentList $arguments -WorkingDirectory $PSScriptRoot -WindowStyle Hidden -PassThru `
        -RedirectStandardOutput (Join-Path $runtimeFolder "phone-tunnel-$stamp.out.log") `
        -RedirectStandardError (Join-Path $runtimeFolder "phone-tunnel-$stamp.err.log")
    $runtime['tunnel_id'] = $tunnel.Id
    $runtime['tunnel_started'] = $tunnel.StartTime.ToUniversalTime().Ticks.ToString()
    $runtime['tunnel_log'] = $tunnelLog
    $runtime.Remove('public_url')
    Save-Runtime
    Write-Host 'Started phone tunnel; waiting for its public address.'
} else {
    Write-Host 'Reusing the managed phone tunnel.'
}

$tunnelLog = [System.IO.Path]::GetFullPath($runtime['tunnel_log'])
if (-not $tunnelLog.StartsWith($runtimeFolder + [System.IO.Path]::DirectorySeparatorChar, [System.StringComparison]::OrdinalIgnoreCase)) {
    throw 'Managed tunnel log must be inside the project tmp folder.'
}
$publicUrl = $runtime['public_url']
$deadline = (Get-Date).AddSeconds(40)
while (-not $publicUrl -and -not $tunnel.HasExited -and (Get-Date) -lt $deadline) {
    if (Test-Path -LiteralPath $tunnelLog) {
        $content = Get-Content -LiteralPath $tunnelLog -Raw
        if ($content -match 'https://[a-z0-9-]+\.trycloudflare\.com') { $publicUrl = $Matches[0] }
    }
    if (-not $publicUrl) { Start-Sleep -Milliseconds 500 }
}
if (-not $publicUrl) { throw 'No public tunnel address yet. Check internet access and the newest tmp/phone-tunnel-*.log, then rerun this launcher.' }
$runtime['public_url'] = $publicUrl
Save-Runtime
& $phonePython scripts/exotel_setup.py --public-url $publicUrl
if ($LASTEXITCODE -ne 0) { throw 'Could not save the authenticated connection URL.' }
Write-Host "Public phone host: $publicUrl"
if ($publicUrl -ne $previousPublicUrl) {
    Write-Host 'NEW TUNNEL ADDRESS: Exotel must be updated before testing a call.'
} else {
    Write-Host 'Tunnel address unchanged. No Exotel URL change is needed if this address is already saved there.'
}
Write-Host 'Copy the entire line from tmp/exotel-connection.txt into Exotel Voicebot and SAVE the flow.'
Write-Host 'Checking authenticated public WebSocket readiness...'
$deadline = (Get-Date).AddSeconds(40)
do {
    $publicCheck = Test-PhoneReadiness
    if ($publicCheck.ready) { break }
    if ($publicCheck.reason -in @('authentication_rejected', 'wrong_route', 'invalid_connection_file', 'connection_file_credentials_mismatch')) { break }
    if ((Get-Date) -lt $deadline) { Start-Sleep -Milliseconds 1000 }
} while ((Get-Date) -lt $deadline)
if (-not $publicCheck.ready) {
    throw "NOT READY ($($publicCheck.reason)). Do not test a call yet. Check internet/tunnel logs and rerun this launcher; the existing tunnel was preserved so its address can reconnect."
}
Write-Host 'READY: authenticated adapter and tunnel respond. Gemini is checked when a call starts.'
Write-Host 'Both processes run independently of this terminal/chat. Keep this PC awake and online.'
Write-Host 'Closing the lid can put this PC to sleep. Keep it open for the demo, or set plugged-in lid action to Do nothing.'
Write-Host 'Check readiness later with: powershell -ExecutionPolicy Bypass -File .\start-phone-demo.ps1 -Status'
Write-Host 'Stop them with: powershell -ExecutionPolicy Bypass -File .\start-phone-demo.ps1 -Stop'
