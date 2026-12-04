<#
.SYNOPSIS
  Empty the sandbox gateway's [default] tag provider and restart the sandbox.

.DESCRIPTION
  Sandbox only. Refuses any container other than the one in
  sandbox/docker-compose.yml. Run before `dcstudio sandbox verify`.
#>
param(
    [string] $Container = 'dcstudio-sandbox-gateway-1',
    [string] $StatusUrl = 'http://127.0.0.1:18088/StatusPing',
    [int] $TimeoutSeconds = 180
)
$ErrorActionPreference = 'Stop'

if ($Container -ne 'dcstudio-sandbox-gateway-1') {
    throw "Refusing to touch '$Container'. This script is for the studio sandbox only."
}

# The gateway saves one resource folder per tag folder, so clear the subfolders too.
$base = '/usr/local/bin/ignition/data/config/resources/core/ignition'
foreach ($folder in "$base/tag-type-definition/default", "$base/tag-definition/default") {
    docker exec $Container sh -c "find '$folder' -mindepth 1 -maxdepth 1 -type d -exec rm -rf {} + && echo '[]' > '$folder/tags.json' && echo '[]' > '$folder/udts.json'"
    if ($LASTEXITCODE) { throw "Could not reset $folder" }
}

docker restart $Container | Out-Null
$start = Get-Date
do {
    Start-Sleep 5
    try { $state = (Invoke-RestMethod $StatusUrl -TimeoutSec 5).state } catch { $state = '' }
} until ($state -eq 'RUNNING' -or ((Get-Date) - $start).TotalSeconds -gt $TimeoutSeconds)
if ($state -ne 'RUNNING') { throw "Sandbox did not reach RUNNING within $TimeoutSeconds s" }
Write-Host 'Sandbox [default] provider is empty and the gateway is RUNNING.'
