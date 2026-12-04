# Ignition sandbox

A throwaway Ignition 8.3.6 Standard gateway in Docker for studio tests. It runs in trial mode, which lasts 2 hours and can be reset from the gateway web page. It is not for production data.

- Gateway web page: http://127.0.0.1:18088 (this machine only)
- User: `admin`. The password is in `secrets/gateway-admin-password`, which git ignores.
- Data lives in the `dcstudio-sandbox_gw-data` volume.

## First run

Create the password file, then start the gateway:

```powershell
cd sandbox
New-Item -ItemType Directory secrets -Force | Out-Null
$b = New-Object byte[] 24; [Security.Cryptography.RandomNumberGenerator]::Create().GetBytes($b)
[IO.File]::WriteAllText("$PWD\secrets\gateway-admin-password", ([Convert]::ToBase64String($b) -replace '[+/=]', 'x'))
docker compose up -d
Invoke-RestMethod http://127.0.0.1:18088/StatusPing   # state: RUNNING
```

## Load a package

```powershell
python -m dcstudio.cli package build examples\ups-synthetic\site.json --udts examples\ups-synthetic\udts.json --out work\pkg
.\sandbox\Install-PackageFiles.ps1 -PackageDir work\pkg
```

This replaces the sandbox `[default]` provider and restarts the sandbox container. It refuses any other container.

## Wipe

```powershell
docker compose -f sandbox\docker-compose.yml down -v
```
