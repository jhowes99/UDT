# Architecture

The full, layered description with diagrams is in [docs/DEVELOPER.md](docs/DEVELOPER.md). This page is the short version.

## Two trees

| Tree | Role |
|---|---|
| `ignition-datacenter-automation` | PowerShell that checks a site manifest and can write JVM settings, a HiveMQ review file, hashed RBAC, and firewall rules. It does not build UDTs. |
| `UDT` (this repository) | Forge: imports, edits, checks, proves, and shares Ignition UDTs for data center equipment. |

## Shape

```mermaid
flowchart LR
    ui[index.html] -->|JSON over HTTP, 127.0.0.1| server[server.py]
    server --> ws[workspace.py<br/>one tag tree]
    server --> checks[validation · standards · match · addresses]
    server --> provers[build · sim · perspective · bulk · drift]
    server --> rel[release · review · testbench]
    provers --> gw[gateway.py<br/>sandbox, and Dev or QA once set up]
    gw --> sandbox[(Ignition 8.3.6 sandbox)]
    gw -.->|providers, drift, pull<br/>only with their own key| devqa[(Dev and QA gateways)]
    sandbox --> sim[sim-modbus · sim-bacnet · sim-opcua]
    server --> repo[repo.py<br/>commit, never push]
```

- Ignition tag JSON is parsed into a tree (`name`, `tagType`, remaining properties, children). Export rebuilds that tree. Unknown properties are kept; equality is structural.
- A UDT type id is the folder path under `_types_` plus the type name, which is what `typeId` stores.
- The equipment contract in `library/equipment` is separate from Ignition JSON. Matching never treats the UDT name as proof. Classifications: `exact_match`, `compatible_through_parameterization`, `compatible_through_manufacturer_mapping`, `compatible_through_approved_extension`, `requires_new_inherited_definition`, `requires_new_equipment_definition`, `insufficient_information`.
- Production-ready is a flag earned by passing every check, with signed-off addresses and an exact match to an approved definition. Nothing applies an export to a production gateway.
- `gateways.py` lists the shared Dev and QA gateways from `.env`. Each is used only with a private IP address and its own API key; until then nothing contacts it. Verify & build and the simulator proofs use the sandbox.
- `release.py` checks an export or backup before it goes to Copia; `review.py` runs those checks on the tag exports a pull request changed (the `udt-review` workflow). Both read files only.
- `daily.py` (`cli.py status`) writes the daily status to `work/status/`: the repository, the Test bench, the evidence, and each gateway that is set up, read only and summaries only. Claude Code reads it.
- The sandbox proves what Ignition accepts: UDTs (import and read back), addresses (live reads from a simulator), and faceplates (project import, read back, live render).

## Not decided here

Central's API, Edge edition limits, and which Perspective views are approved for production. See [docs/UDT Studio.md](docs/UDT%20Studio.md) and [ROADMAP.md](ROADMAP.md).
