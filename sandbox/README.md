# Ignition sandbox

A throwaway Ignition 8.3.6 Standard gateway in Docker for studio tests. It runs in trial mode, which lasts 2 hours and can be reset from the gateway web page. It is not for production data.

- Gateway web page: http://127.0.0.1:18088 (this machine only)
- User: `admin`. The password is in `secrets/gateway-admin-password`, which git ignores.
- Data lives in the `dcstudio-sandbox_gw-data` volume.

## First run

**Normally you do not need this section.** `.\start.ps1` in the repository root makes the password file and starts the sandbox, the studio, and the simulator together (see the root `compose.yaml`, which includes this file and keeps the project name `dcstudio-sandbox`, so the same container and volume are used either way).

To run only the sandbox, create the password file, then start the gateway:

```powershell
cd sandbox
New-Item -ItemType Directory secrets -Force | Out-Null
$b = New-Object byte[] 24; [Security.Cryptography.RandomNumberGenerator]::Create().GetBytes($b)
[IO.File]::WriteAllText("$PWD\secrets\gateway-admin-password", ([Convert]::ToBase64String($b) -replace '[+/=]', 'x'))
docker compose up -d
Invoke-RestMethod http://127.0.0.1:18088/StatusPing   # state: RUNNING
```

## API key

`dcstudio sandbox verify` reads the key from `secrets/gateway-api-token`. 8.3 creates keys only in the web page, and a new key gets HTTP 403 until the gateway allows it:

1. Platform > Security > API Keys > Create API Key, Basic Token. Untick "Require secure connections", because the sandbox is HTTP on loopback. Save the key it shows once to `secrets/gateway-api-token`.
2. A key cannot hold `Authenticated/Roles/Administrator`, which is what the gateway's read and write permissions ask for. On this sandbox the fix was made in the config files under `data/config/resources/core/ignition/`, then a restart: add `StudioApi` under `Authenticated` in `security-levels/config.json`, give the key `Authenticated/StudioApi` in `api-token/<key>/config.json`, and add `Authenticated/StudioApi` to `readPermissions` and `writePermissions` in `security-properties/config.json`. The same settings should exist in the web page, but that route was not tried.

These steps are for the sandbox only. They are not a production setting.

## Verify a package

```powershell
python -m dcstudio.cli package build examples\ups-synthetic\site.json --udts examples\ups-synthetic\udts.json --out work\pkg
.\sandbox\Reset-SandboxTags.ps1
python -m dcstudio.cli sandbox verify work\pkg --out work\sandbox-report.json
```

`Reset-SandboxTags.ps1` empties the sandbox `[default]` provider and restarts the sandbox container. `sandbox verify` imports through the Gateway API and compares the export with the package.

`Install-PackageFiles.ps1 -PackageDir work\pkg` is the other route: it writes the files straight into the provider folders and restarts. It gives the same export. Both scripts refuse any container other than the sandbox's.

## Simulator

`docker compose -f sandbox\docker-compose.yml --profile sim up -d` adds `sim-modbus`, a read-only Modbus TCP device that serves DEMONSTRATION values from `work\sim\modbus-registers.json`. It has no host port; only the gateway reaches it, as `sim-modbus:502`. The studio's **Prove addresses (simulator)** writes that file and creates the gateway device `StudioVerifySim`.

## Wipe

```powershell
docker compose -f sandbox\docker-compose.yml --profile sim down -v
```

This deletes the gateway volume, including the API key. You will need to create a new key afterwards.
