<#
.SYNOPSIS
  Copy a studio package's udts.json and tags.json into the sandbox gateway's
  [default] provider and restart the sandbox container.

.DESCRIPTION
  Sandbox only. Refuses any container other than the one in
  sandbox/docker-compose.yml. Replaces everything in the sandbox [default]
  provider. Does not prove the gateway built the tags; read them back
  through the gateway for that.
#>
param(
    [Parameter(Mandatory)] [string] $PackageDir,
    [string] $Container = 'dcstudio-sandbox-gateway-1',
    [string] $StatusUrl = 'http://127.0.0.1:18088/StatusPing',
    [int] $TimeoutSeconds = 180
)
$ErrorActionPreference = 'Stop'

if ($Container -ne 'dcstudio-sandbox-gateway-1') {
    throw "Refusing to touch '$Container'. This script is for the studio sandbox only."
}
foreach ($f in 'udts.json', 'tags.json') {
    if (-not (Test-Path (Join-Path $PackageDir $f))) { throw "Missing $f in $PackageDir" }
}

$stage = Join-Path ([IO.Path]::GetTempPath()) "dcstudio-sandbox-$PID"
New-Item -ItemType Directory "$stage\types", "$stage\tags" -Force | Out-Null
try {
    # 8.3 stores a JSON array of tags on disk, not the export's {"tags": [...]} wrapper.
    $unwrap = "import json,sys; json.dump(json.load(open(sys.argv[1], encoding='utf-8'))['tags'], open(sys.argv[2], 'w', encoding='utf-8'), indent=2)"
    python -c $unwrap (Join-Path $PackageDir 'udts.json') "$stage\types\udts.json"
    if ($LASTEXITCODE) { throw 'Could not unwrap udts.json' }
    python -c $unwrap (Join-Path $PackageDir 'tags.json') "$stage\tags\tags.json"
    if ($LASTEXITCODE) { throw 'Could not unwrap tags.json' }

    $resource = '{"scope":"G","version":1,"restricted":false,"overridable":true,"files":["FILE"],"attributes":{"config":{}}}'
    [IO.File]::WriteAllText("$stage\types\unary-resource.json", $resource.Replace('FILE', 'udts.json'))
    [IO.File]::WriteAllText("$stage\tags\unary-resource.json", $resource.Replace('FILE', 'tags.json'))

    $base = '/usr/local/bin/ignition/data/config/resources/core/ignition'
    docker cp "$stage\types\." "${Container}:$base/tag-type-definition/default/"
    docker cp "$stage\tags\." "${Container}:$base/tag-definition/default/"
    docker exec -u 0 $Container chown -R ignition:ignition "$base/tag-type-definition/default" "$base/tag-definition/default"
    if ($LASTEXITCODE) { throw 'Copy into the sandbox failed' }
}
finally {
    Remove-Item $stage -Recurse -Force -ErrorAction SilentlyContinue
}

$since = (Get-Date).ToUniversalTime().ToString('yyyy-MM-ddTHH:mm:ssZ')
docker restart $Container | Out-Null
$start = Get-Date
do {
    Start-Sleep 5
    try { $state = (Invoke-RestMethod $StatusUrl -TimeoutSec 5).state } catch { $state = '' }
} until ($state -eq 'RUNNING' -or ((Get-Date) - $start).TotalSeconds -gt $TimeoutSeconds)
if ($state -ne 'RUNNING') { throw "Sandbox did not reach RUNNING within $TimeoutSeconds s" }

$parseErrors = docker logs --since $since $Container 2>&1 | Select-String 'JsonSyntaxException|Expected BEGIN_'
if ($parseErrors) {
    $parseErrors | ForEach-Object { Write-Host $_ }
    throw 'The gateway rejected the tag files.'
}
Write-Host 'Gateway RUNNING and parsed the files. Tags not yet read back through the gateway.'
