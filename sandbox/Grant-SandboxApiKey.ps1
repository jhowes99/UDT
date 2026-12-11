<#
.SYNOPSIS
  Give the sandbox gateway's API key permission to read and write tags.

.DESCRIPTION
  Sandbox only. This is step 2 of "API key" in sandbox/README.md, done for you.
  First create the key in the sandbox web page and save it to
  sandbox/secrets/gateway-api-token (README, section 3).

  The changes are made by tools/sandbox_api_key.py, which runs in the Forge
  image with no network, on the sandbox's own data volume. It only adds the
  StudioApi level and grants; it never removes anything, and it never prints
  the key. Without -Apply it only reports what it would change. With -Apply it
  writes the changes and restarts the sandbox gateway.

  Refuses any volume or container other than the sandbox's. Never use it on the
  Dev or QA gateways: their owner decides their keys' levels.

.EXAMPLE
  .\sandbox\Grant-SandboxApiKey.ps1            # report only
  .\sandbox\Grant-SandboxApiKey.ps1 -Apply     # write, then restart the sandbox
#>
param(
    [string] $Key = '',
    [switch] $Apply,
    [string] $Container = 'dcstudio-sandbox-gateway-1',
    [string] $Volume = 'dcstudio-sandbox_gw-data',
    [string] $Image = 'dcstudio-studio',
    [string] $StatusUrl = 'http://127.0.0.1:18088/StatusPing',
    [int] $TimeoutSeconds = 180
)
$ErrorActionPreference = 'Stop'

if ($Container -ne 'dcstudio-sandbox-gateway-1' -or $Volume -ne 'dcstudio-sandbox_gw-data') {
    throw "Refusing to touch '$Container' / '$Volume'. This script is for the Forge sandbox only."
}

$repo = Split-Path -Parent $PSScriptRoot
$toolArgs = @('/data/config/resources/core/ignition')
if ($Key) { $toolArgs += @('--key', $Key) }
if ($Apply) { $toolArgs += '--apply' }

# The gateway's files belong to its ignition user (uid 2003), so the tool runs as that user.
$out = docker run --rm --network none --user 2003:2003 `
    -v "${Volume}:/data" -v "${repo}:/app:ro" $Image `
    python /app/tools/sandbox_api_key.py @toolArgs
$code = $LASTEXITCODE
$out | ForEach-Object { Write-Host $_ }
if ($code) { throw 'The sandbox API key was not changed.' }

if ($Apply -and ($out -match '^Written:')) {
    docker restart $Container | Out-Null
    $start = Get-Date
    do {
        Start-Sleep 5
        try { $state = (Invoke-RestMethod $StatusUrl -TimeoutSec 5).state } catch { $state = '' }
    } until ($state -eq 'RUNNING' -or ((Get-Date) - $start).TotalSeconds -gt $TimeoutSeconds)
    if ($state -ne 'RUNNING') { throw "Sandbox did not reach RUNNING within $TimeoutSeconds s" }
    Write-Host 'Sandbox gateway restarted and RUNNING. In Forge, Import > Pull UDTs > Find providers should now list default.'
}
