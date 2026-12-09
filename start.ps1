<#
.SYNOPSIS
Start UDT Studio, the sandbox Ignition gateway, and the Modbus, BACnet and OPC UA simulators in Docker.

.EXAMPLE
.\start.ps1            # start everything and open the studio
.\start.ps1 -NoSim     # skip the simulators
.\start.ps1 -Stop      # stop everything (your data is kept)
#>
param([switch]$NoSim, [switch]$Stop)
$ErrorActionPreference = 'Stop'
Set-Location $PSScriptRoot

function Say($text, $color = 'Gray') { Write-Host $text -ForegroundColor $color }

docker info *> $null
if ($LASTEXITCODE -ne 0) {
    Say 'Docker is not running. Start Docker Desktop, wait until it says "Engine running", then run this again.' Red
    exit 1
}

if ($Stop) {
    docker compose --profile sim stop
    Say 'Stopped. Your work, the sandbox, and its settings are kept. Run .\start.ps1 to start again.' Green
    exit 0
}

if (-not (Test-Path .env)) {
    Copy-Item .env.example .env
    Say 'Made .env from .env.example. Open it later to put your name on commits.' Yellow
}

$secrets = Join-Path $PSScriptRoot 'sandbox\secrets'
New-Item -ItemType Directory -Force $secrets | Out-Null
$password = Join-Path $secrets 'gateway-admin-password'
if (-not (Test-Path $password)) {
    $bytes = New-Object byte[] 24
    [Security.Cryptography.RandomNumberGenerator]::Create().GetBytes($bytes)
    [IO.File]::WriteAllText($password, ([Convert]::ToBase64String($bytes) -replace '[+/=]', 'x'))
    Say "Made a random sandbox admin password in $password (git ignores this folder)." Yellow
}

New-Item -ItemType Directory -Force (Join-Path $PSScriptRoot 'work\sim') | Out-Null
$profileArgs = if ($NoSim) { @() } else { @('--profile', 'sim') }
Say 'Starting... the first run downloads Ignition and builds the studio, which takes a few minutes.' Cyan
docker compose @profileArgs up -d --build
if ($LASTEXITCODE -ne 0) { Say 'docker compose failed. See the messages above, and the Troubleshooting table in README.md.' Red; exit 1 }

$port = (Get-Content .env | Where-Object { $_ -match '^STUDIO_PORT=(\d+)' } | ForEach-Object { $Matches[1] }) | Select-Object -First 1
if (-not $port) { $port = 8420 }

Say 'Waiting for the sandbox gateway (up to 3 minutes)...'
$deadline = (Get-Date).AddMinutes(3)
$state = ''
while ((Get-Date) -lt $deadline) {
    try { $state = (Invoke-RestMethod http://127.0.0.1:18088/StatusPing -TimeoutSec 3).state } catch { $state = '' }
    if ($state -eq 'RUNNING') { break }
    Start-Sleep 3
}
if ($state -eq 'RUNNING') { Say 'Sandbox gateway: running at http://127.0.0.1:18088' Green }
else { Say 'Sandbox gateway is still starting. The studio works without it; check again in a minute.' Yellow }

$studio = "http://127.0.0.1:$port/"
for ($i = 0; $i -lt 30; $i++) {
    try { Invoke-WebRequest $studio -UseBasicParsing -TimeoutSec 3 | Out-Null; break } catch { Start-Sleep 2 }
}
Say "UDT Studio: $studio" Green

if (-not (Test-Path (Join-Path $secrets 'gateway-api-token'))) {
    Say ''
    Say 'One-time step left: the sandbox API key.' Yellow
    Say 'Without it the studio works, but cannot check UDTs in the sandbox.'
    Say 'Follow "Get the sandbox API key" in README.md (about 5 minutes).'
}

Start-Process $studio
