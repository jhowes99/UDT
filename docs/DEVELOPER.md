# UDT Studio: developer guide

This document is in layers. Read down until you know enough.

| Layer | Answers | Read it when |
|---|---|---|
| [0. One paragraph](#layer-0-one-paragraph) | What is this? | Always |
| [1. The system](#layer-1-the-system) | What runs where, and how the parts talk | Before touching anything |
| [2. Workflows](#layer-2-workflows) | What happens when a user clicks each button: files, routes, guardrails | Changing a feature |
| [3. Code map](#layer-3-code-map) | Which module owns what | Finding code |
| [4. Reference](#layer-4-reference) | HTTP API, file formats, Ignition facts, tests, how to extend | Building something new |

Using the app (not changing it) is in the [README](../README.md).

---

## Layer 0: one paragraph

UDT Studio is a local web editor for Ignition 8.3 tag JSON. A Python standard-library HTTP server (`dcstudio/server.py`) holds one **workspace**: an in-memory tree of the UDT document. A single-page UI (`dcstudio/static/index.html`, with its style sheets in `static/css/` and scripts in `static/js/`) sends edit operations. Every operation changes the same tree that is exported, so what you see is what Ignition gets. Around that core sit checkers (validation, standards, equipment matching, address provenance) and provers that use a **sandbox** Ignition gateway in Docker: import, read back, compare. Nothing contacts a gateway that is not on the same machine, nothing is approved by software, and nothing is pushed.

---

## Layer 1: the system

### Runtime picture

```mermaid
flowchart TB
    subgraph browser [Browser on the PC]
        ui["index.html<br/>single page, no framework"]
    end
    subgraph studio [studio container, or python on the PC]
        server["server.py<br/>ThreadingHTTPServer, one lock"]
        ws["workspace.py<br/>IgnitionNode tree + undo/redo"]
        checks["validation.py · standards.py<br/>match.py · addresses.py"]
        provers["build.py · sim.py · perspective.py<br/>bulk.py · drift.py"]
        readers["extract.py (OCR) · mib.py<br/>backup.py · sparkplug.py"]
        repo["repo.py (git, never push)"]
        gw["gateway.py SandboxGateway<br/>loopback / compose name only"]
    end
    subgraph sandbox [Docker project dcstudio-sandbox]
        ign[("Ignition 8.3.6<br/>gateway:8088 → 127.0.0.1:18088")]
        sim["sim-modbus:502<br/>read-only, DEMONSTRATION"]
    end
    files[("repository folder<br/>library/ · work/ · sandbox/secrets/")]

    ui -- "JSON over HTTP<br/>127.0.0.1:8420" --> server
    server --> ws
    server --> checks
    server --> provers
    server --> readers
    server --> repo
    provers --> gw
    server -- "pull, drift, providers" --> gw
    gw -- "Gateway REST API<br/>X-Ignition-API-Token" --> ign
    ign -- "Modbus TCP" --> sim
    ws <--> files
    repo <--> files
    provers -- "work/sim/modbus-registers.json" --> files
    sim -. reads .-> files
```

### The model

```mermaid
classDiagram
    class IgnitionNode {
        name: str
        tag_type: str
        props: dict, every other key kept verbatim
        children: list~IgnitionNode~
        type_id: str, from props.typeId
    }
    class Workspace {
        root: IgnitionNode
        history: snapshots, max 100
        redo_stack: snapshots
        addresses: AddressBook
        definitions: equipment contracts
        standards: dict
        apply(edit)
        import_document(doc, mode)
        save()
        export()
    }
    class AddressBook {
        records: per UDT and address key
        record(type, key, value, source)
        verify(type, keys, by, note)
    }
    Workspace --> IgnitionNode : root
    Workspace --> AddressBook
```

- **Unknown properties are kept.** `IgnitionNode.props` holds everything the code does not interpret, so a round trip does not lose data. Equality is structural.
- **A type id** is the folder path under `_types_` plus the name, for example `DataCenter/Electrical/UPS/UPS_Modbus`. That is what `typeId` on a child or instance holds.
- **Effective node** (`ignition.effective_node`) merges a UDT with its parent chain. Most checks run on the effective node; edits run on the real one.
- **The class hierarchy** in the library:

```mermaid
flowchart TB
    device["DataCenter/Common/Device<br/>DeviceName, Site, Building, Room, AssetTag<br/>CommOK, AlarmSummary, Info/*"]
    device --> ups["UPS<br/>class: members, no addresses"]
    ups --> modbus["UPS_Modbus<br/>Addr_* parameters"]
    ups --> snmp["UPS_SNMP<br/>Oid_* parameters"]
    ups --> mqtt["UPS_MQTT<br/>Sparkplug paths"]
    ups --> rfc["UPS_SNMP_RFC1628<br/>public standard OIDs"]
    modbus --> oem["UPS_Modbus_OEMModel<br/>signed-off addresses, made by users"]
    device --> more["PDU, RPP, PowerMeter, Breaker, ATS, STS,<br/>Generator, BatteryMonitor, CRAH, CRAC, Chiller,<br/>Pump, CoolingTower, CDU, TempHumidity,<br/>LeakDetection, FirePanel"]
```

### Concurrency and state

- One `threading.Lock` guards the workspace. Every edit route runs inside it.
- Long gateway work (simulator proof, faceplates, MIB parsing) deep-copies the tree under the lock and runs **outside** it, so the UI stays responsive.
- Autosave runs on a daemon thread every `--autosave` seconds while the workspace is dirty.
- State on disk: the working copy (`--save`, default `work/<source>.edited.json`), the address sidecar next to it, imports in `work/imports/`, builds in `work/builds/<stamp>-<label>/`, faceplates in `work/faceplates/<stamp>/`, simulator registers in `work/sim/`.

### Trust boundaries

| Boundary | Rule | Where it is enforced |
|---|---|---|
| Browser to studio | Bound to 127.0.0.1. Another address only inside a container, which Docker publishes on 127.0.0.1. | `server.build_server`, `compose.yaml` ports |
| Browser Host header | Every request must name `127.0.0.1`, `localhost` or `[::1]` (any port); anything else gets 403. This stops a web page that rebinds its own domain to 127.0.0.1 from calling the API. | `server.loopback_host_header`, `Handler.parse_request` |
| Studio to gateway | `127.0.0.1`, `localhost`, `::1`; or the compose name `gateway`, only inside a container | `gateway.allowed_host` |
| Studio to anything else | No other network calls. OCR runs with `--network none` (or inside the studio container) | `extract.read_document` |
| Studio to git | Commits only files under `library/`. Never pushes. | `repo.library_target`, `repo.commit` |
| People | Approvals and address sign-offs need a name; the code never approves | `approvals.decide`, `addresses.AddressBook.verify` |

---

## Layer 2: workflows

Each workflow lists the UI entry, the HTTP route, the modules, what it writes, and the guardrail.

### Edit a UDT

```mermaid
sequenceDiagram
    participant UI as index.html
    participant S as server.py
    participant W as workspace.py
    UI->>S: POST /api/v1/udts/edit {op, typeId, ...}
    S->>W: apply(edit) under lock
    W->>W: push undo snapshot, change tree, mark dirty
    S-->>UI: summary (types, issues)
    UI->>S: GET /api/v1/udts/detail?id=...
    S->>W: type_detail: members, params, issues, match, addresses, native JSON
    S-->>UI: detail
```

Operations: `setParameter`, `removeParameter`, `addMember`, `setMember`, `renameMember`, `removeMember`, `setParent`, `addType`, `overrideMember`, `applyStandard`, `bindParameters`. A parent change that would create a loop is refused. `setMember`/`addMember` wrap any `opcItemPath`, `sourceTagPath`, or `opcServer` containing `{Param}` in a parameter binding (see [Ignition facts](#ignition-facts-proven-in-the-sandbox)).

### Import

| Source | Route | Module | Notes |
|---|---|---|---|
| UDT export `.json` | `POST /api/v1/import` | `workspace.import_document` | `merge` adds new types and skips existing ids; `replace` swaps the tree. One undo step. Unbound parameter paths are bound on the way in. |
| Gateway backup `.gwbk` | `POST /api/v1/import-backup` | `backup.read_backup_types` | Reads tag definitions only; the backup is not stored. |
| Library file | `POST /api/v1/library/load` | `server.udt_files` | Library, examples, and `work/imports`. |
| Gateway on this PC | `POST /api/v1/gateway/pull` | `gateway.export_tags` | Only `_types_` is taken; a copy is kept in `work/imports/gateway-<provider>.udts.json`. |
| Sparkplug birth | `POST /api/v1/sparkplug` | `sparkplug` | Preview first, then creates an `_MQTT` UDT. |

### Device addresses

```mermaid
flowchart LR
    A[PDF / scan / screenshot] -->|POST /api/v1/extract| X[extract.py<br/>Tesseract + pdftotext]
    M[MIB files] -->|POST /api/v1/mib| P[mib.py parse + suggest]
    X --> UI[pick list per row]
    P --> UI
    UI -->|POST /api/v1/addresses/record| AB[AddressBook.record<br/>value + document, sha256, page, line, kind]
    AB -->|POST /api/v1/addresses/verify<br/>by, note| V[verified at this value]
    V -->|value edited later| C[status: changed]
```

- `extract.py` only reports what is on the page. Raw register numbers (`40001`) are never turned into Ignition addresses automatically, because offset rules differ by vendor.
- `mib.py` resolves OIDs from the MIB text itself (`IMPORTS` stripped, standard roots like `enterprises` built in). Scalars get `.0`; table columns get a row index, phase L1/L2/L3 suggests 1/2/3, anything else suggests 1 and says so. A parent defined in another MIB is reported in `unresolved`, never guessed.
- `addresses.py` stores records in a sidecar next to the working copy. A record whose value no longer equals the parameter is `changed`.
- `GET /api/v1/oem/sources` serves `library/oem/ups.sources.json` (links only).

### Standards

`library/standards/*.standards.json` (format `dcstudio-standards/1`) lists per class which members carry which alarms and which keep history. `standards.check` adds `alarm-standard-missing`, `history-standard-missing`, `history-provider-missing`, `history-provider-unset`, `alarm-limit-starting-value`. `applyStandard` writes them (status alarms static; analog limits as String parameters with starting values; history bound to a `HistoryProvider` parameter).

### Verify & build

`POST /api/v1/build` → `build.verify_and_build`. Checks in order: structure, Ignition rules, device addresses, equipment match, sandbox. The sandbox check imports into `[default]_StudioVerify` and compares the export. Writes `work/builds/<stamp>-<label>/verification.json` (format `dcstudio-udt-build/1`) and the UDT file if studio checks pass. `productionReady` requires every check, signed addresses, and an exact match to an approved definition.

### Prove addresses with the simulator

```mermaid
sequenceDiagram
    participant S as server.py
    participant Sim as sim.py
    participant G as Sandbox gateway
    participant M as sim-modbus
    S->>Sim: prove(root copy, typeId)
    Sim->>Sim: plan(): one DEMONSTRATION register per Addr_ point
    Sim->>Sim: write work/sim/modbus-registers.json
    M->>M: reloads registers (mtime)
    Sim->>G: renew_trial() if expired
    Sim->>G: ensure device StudioVerifySim (ModbusTcp → sim-modbus:502)
    Sim->>G: import prefixed UDTs + instance + Report memory tag + Clock expression tag
    G->>M: Modbus reads
    G->>G: Clock valueChanged script writes {path: [quality, value]} into Report
    loop until all points or timeout
        Sim->>G: export tags, read Report value
    end
    Sim-->>S: per point: address, expected, quality, value, ok
```

Why the Report tag: the Gateway API has no tag-read endpoint, but a tag export includes memory tags' values. A gateway tag event script (which runs with no project) gathers qualities and values into one memory tag the studio can read.

### Faceplates

`POST /api/v1/faceplates` → `perspective.build`. For every class (`perspective.classes`: not a protocol variant, has atomic members) it makes a view with one `tagPath` input parameter. Each member is read with an indirect tag binding `{path}/<member>` where `path` references `{view.params.tagPath}`. Booleans become indicators, numbers get a format transform and the member's `engUnit`, strings go in Info. `perspective.writes` refuses any non-label component, event, or bidirectional binding.

The downloadable zip is an inheritable project. In the sandbox the studio creates or updates project `StudioFaceplates`, keeps the project's non-Perspective files, adds a preview page (`/` → `StudioPreview/Page`, embedding the class view on `[default]_StudioVerify/Sim/Device`), imports with `overwrite`, exports, and compares every view.

### Make tags from a device list

`GET /api/v1/instances/template?id=` gives a CSV template; `POST /api/v1/instances` → `bulk.read_table`, `bulk.plan_instances`, optionally `bulk.sandbox_check`. One row is one device; unknown columns and missing required parameters are errors per row.

### Changes, commit, drift

- `GET /api/v1/diff?against=source|saved|repo` → `diff.diff_documents`: per type, parameter, and member changes in reviewer language.
- `GET /api/v1/drift?url=&provider=` → `drift.drift`: same diff against a gateway export. Inherited placeholders and `_StudioVerify` are dropped. Read only.
- `POST /api/v1/git/commit` → `repo.commit`: writes the export and the address sidecar under `library/`, commits exactly those paths. Never pushes.

### Approvals

`GET /api/v1/equipment`, `POST /api/v1/equipment/decide` → `approvals.decide`. Approve or revoke one equipment definition with a name, reason, and explicit confirmation; history is appended to the repo.

---

## Layer 3: code map

| Module | Owns |
|---|---|
| `ignition.py` | Tag JSON ⇄ `IgnitionNode`; `index_types`, `members_of`, `parameter_keys`, `ancestors`, `effective_node`, `needed_types`; `bind_parameters` / `binding_text` |
| `workspace.py` | The editable model: edit ops, undo/redo, import, save, detail and summary views, auto-binding on load and import |
| `server.py` | HTTP routes, the lock, autosave, sandbox client factory, bind address rule |
| `static/index.html` | The studio page: layout and the markup of every dialog. No script or style inside. |
| `static/css/` | `theme.css` (colours shared by both pages), `studio.css`, `graph.css` |
| `static/js/common.js` | Helpers both pages use: `$`, `el`, `log`, `call` |
| `static/js/studio.js` | Editor core: shared state, `load`, `render`, the tree, members, parameters, validation and equipment match panels |
| `static/js/help-text.js` | Plain-English issue help (`ISSUE_HELP`), Ignition doc links, resources |
| `static/js/<feature>.js` | One file per feature: `import`, `build`, `addresses` (with the simulator proof), `changes`, `sparkplug`, `approvals`, `bulk`, `new-child`, `palette` (with keyboard shortcuts), `evidence`, `menu` |
| `static/graph.html`, `static/js/graph.js` | The Graph page |
| `validation.py` | Issues and severities (`info`, `warning`, `error`, `blocking`); Ignition 8.3 rule checks including `parameter-not-bound` |
| `standards.py` | Alarm and history standards: load, check, apply |
| `equipment.py` | Equipment contracts (the studio's model, `schemas/equipment-1.0.json`) |
| `match.py` | UDT ⇄ equipment classification; names are never evidence |
| `approvals.py` | Human approval of equipment definitions |
| `addresses.py` | Address provenance and sign-off |
| `extract.py` | OCR runner and point finder (Modbus designators, registers, BACnet objects, OIDs) |
| `mib.py` | MIB parser and OID suggestions |
| `backup.py` | Read UDTs out of a `.gwbk` |
| `sparkplug.py` | `_MQTT` UDT from a Sparkplug B birth |
| `bulk.py` | Instances from CSV/Excel, sandbox check |
| `build.py` | Verify & build |
| `gateway.py` | `SandboxGateway` (tags, providers, trial, projects); package verification and export comparison |
| `sim.py` | Simulator plan and proof |
| `perspective.py` | Faceplate views, project archives, sandbox proof |
| `diff.py`, `drift.py`, `repo.py` | Semantic diff, gateway drift, git commit |
| `faceplate.py` | Faceplate contracts and data previews (CLI) |
| `sites.py`, `instances.py`, `simulate.py`, `package.py`, `plan.py`, `central.py`, `cache.py` | The CLI slice: site files and precedence, instance JSON, deterministic scenarios, checksum packages, read-only deployment plans, Central mock and cache |
| `cli.py` | `python -m dcstudio.cli`: `types`, `match`, `export`, `validate`, `site`, `instances`, `simulate`, `faceplate`, `package`, `central`, `cache`, `plan`, `sandbox verify`, `extract` |
| `tools/build_udt_library.py` | Generates `library/udts/*.json` (74 UDTs). CI checks the output is unchanged. |
| `sim/modbus/server.py` | asyncio Modbus TCP server, FC 1-4 only, exception 01 for writes, refuses a register file without `demonstration: true` |
| `ocr/extract.py` | stdin document → JSON pages (pdftotext, else Tesseract) |

---

## Layer 4: reference

### HTTP API

All routes are under `http://127.0.0.1:8420`. POST bodies are `application/json`. Errors are `{"error": "..."}` with 4xx/5xx.

| Method | Route | Purpose |
|---|---|---|
| GET | `/api/v1/workspace` | Summary: types, issues, save state, `sandboxUrl` |
| GET | `/api/v1/udts/detail?id=` | Everything the middle and right panels show |
| GET | `/api/v1/udts/export[?id=]` | Ignition JSON for one UDT (with what it needs) or everything |
| POST | `/api/v1/udts/edit` | One edit operation |
| POST | `/api/v1/undo`, `/api/v1/redo`, `/api/v1/save` | History and save |
| GET | `/api/v1/library` | Loadable files |
| POST | `/api/v1/library/load`, `/api/v1/import`, `/api/v1/import-backup` | Load or import |
| GET | `/api/v1/gateway/providers?url=` | Tag providers on a gateway on this PC |
| POST | `/api/v1/gateway/pull` | Pull `_types_` from a provider |
| GET | `/api/v1/drift?url=&provider=` | Read-only drift |
| GET | `/api/v1/diff?against=` | Semantic diff |
| POST | `/api/v1/git/commit` | Commit under `library/` |
| POST | `/api/v1/extract` | OCR a document |
| POST | `/api/v1/mib` | Parse MIB files and suggest OIDs for `typeId` |
| GET | `/api/v1/oem/sources` | UPS source catalog |
| POST | `/api/v1/addresses/record`, `/api/v1/addresses/verify` | Address provenance and sign-off |
| POST | `/api/v1/build` | Verify & build |
| GET | `/api/v1/build/file?build=&name=` | A file from a build folder |
| POST | `/api/v1/sim/prove` | Simulator proof for `typeId` |
| POST | `/api/v1/faceplates` | Faceplate zip (base64 in `data`) and sandbox proof |
| GET | `/api/v1/instances/template?id=` | CSV template |
| POST | `/api/v1/instances` | Instances from a device list |
| POST | `/api/v1/sparkplug` | `_MQTT` UDT from a birth message |
| GET | `/api/v1/equipment` | Equipment definitions and history |
| POST | `/api/v1/equipment/decide` | Approve or revoke |

### File formats

| Format id | File | Written by |
|---|---|---|
| Ignition tag JSON | `library/udts/*.json`, working copy, exports | `ignition.export_node` |
| `dcstudio-addresses/1` | Address sidecar | `addresses.py` |
| `dcstudio-approvals/1` | Approval history | `approvals.py` |
| `dcstudio-standards/1` | `library/standards/*.standards.json` | people |
| `dcstudio-oem-sources/1` | `library/oem/ups.sources.json` | people (links only) |
| `dcstudio-udt-build/1` | `work/builds/*/verification.json` | `build.py` |
| `dcstudio-extraction/1` | OCR result | `extract.py` |
| `dcstudio-sim-modbus/1` | `work/sim/modbus-registers.json` | `sim.py` |
| `dcstudio-perspective/1` | Stamp in each generated view's `custom.dcstudio` | `perspective.py` |
| `dcstudio-package/1`, `dcstudio-cache/1`, `dcstudio-sandbox-verification/1` | CLI packages, cache, package verification | CLI modules |

### Ignition facts proven in the sandbox

Each of these was found by importing into Ignition 8.3.6 and reading back; the code depends on them.

| Fact | Consequence in code |
|---|---|
| A UDT member's `opcItemPath`, `sourceTagPath`, or `opcServer` containing `{Param}` must be `{"bindType": "parameter", "binding": "..."}`. Plain text stays literal and reads `Bad_NodeIdUnknown`. | `bind_parameters` everywhere; `parameter-not-bound` error; auto-fix on load and import |
| An alarm setpoint from a parameter must be `{"bindType": "Expression", "value": "{Param}"}`; `bindType: "parameter"` drops the alarm. | `standards.alarm_json` |
| A Float4 UDT parameter comes back as Integer. | Limits are String parameters |
| An expired trial stops scripts and device reads; `POST /data/api/v1/trial` restarts it; a container restart does not. | `SandboxGateway.renew_trial` before proofs |
| Tag `valueChanged` scripts run with no project; a tag export includes memory tags' values; there is no tag-read endpoint. | The simulator's Report tag |
| Creating a Modbus device needs every settings section from the schema defaults, or it fails with HTTP 500. | `sim._defaults` |
| Modbus `HRF<n>` is a Float4 over 2 registers, high word first, 1-based. | `sim.plan` |
| Project import: `POST /data/api/v1/projects/import/{name}?overwrite=true` with a zip; views at `com.inductiveautomation.perspective/views/<path>/view.json` + `resource.json`. | `perspective.project_archive` |

### Tests

`python -m unittest discover -s tests` runs 218 tests with no gateway and no Docker (gateways are faked). CI runs them on Linux, checks `tools/build_udt_library.py` reproduces `library/udts`, builds the image, and validates the compose file. `dcstudio/evidence.py` writes the snapshot and the evidence package for a build.

| File | Covers |
|---|---|
| `test_udt.py`, `test_editor.py`, `test_library_import.py` | Model, edits, import, OCR parsing, server routes |
| `test_pages.py` | The web pages without a browser: every element id a script looks up exists, every script and style sheet is loaded, ids are unique, tabs have panes, and every issue code has help |
| `test_addresses.py`, `test_approvals.py`, `test_standards.py` | Provenance, approvals, standards |
| `test_bulk.py`, `test_sparkplug.py`, `test_diff_repo.py` | Device lists, MQTT, diff, drift, commit |
| `test_gateway_build.py`, `test_sandbox.py` | Verify & build, sandbox client and comparison (recorded fixture) |
| `test_sim.py`, `test_mib.py`, `test_perspective.py`, `test_docker.py` | Simulator plan and bindings, MIB reader and catalog, faceplates, Docker guardrails |
| `test_slice.py`, `test_central_cache_plan.py` | CLI slice |

Live checks against the sandbox are scripts in `work/` (not committed), for example a full simulator proof of all 18 `_Modbus` UDTs (296 of 296 points Good). The last full live run was on 2026-12-07 against the current library: sandbox round trip of all 74 UDTs with 0 differences, 296 of 296 Modbus points Good, 19 of 19 faceplate views read back unchanged, and a communication-loss check (simulator stopped: 0 of 33 UPS points Good, reported as `Error_Configuration` because the simulator's host name disappears with the container; restarted: 33 of 33 Good).

### Extending

| To add | Do this |
|---|---|
| An equipment class | Add it in `tools/build_udt_library.py`, run it, commit `library/udts`. Add a standard in `library/standards` and an equipment definition in `library/equipment`. Faceplates pick it up automatically. |
| An OEM model | In the studio: select the protocol UDT, **+ New child UDT**, **Tools > Device addresses**, read the vendor's map, save with source, sign off. Commit. |
| A UPS vendor source | Add an entry to `library/oem/ups.sources.json` (official links only; `test_mib.CatalogTests` checks the shape). |
| A validation rule | Add it in `validation.py` with a code; add plain-English help under `ISSUE_HELP` in `static/js/help-text.js` (title, short, why, fix; `test_pages.py` fails without it); add a test. |
| An edit operation | Add a handler in `Workspace.apply`; snapshot for undo happens in `apply`. |
| A sandbox call | Add a method on `SandboxGateway`; find the route in the gateway's `/openapi.json`; prove it on the sandbox before relying on it. |
| A protocol simulator | Follow `sim/modbus`: a profile-gated service with no host port, demonstration-only data, and a `prove` that reads back through the gateway. |

### Running the code without Docker

```powershell
python -m dcstudio.server                       # studio on 127.0.0.1:8420
docker compose -f sandbox/docker-compose.yml --profile sim up -d
docker build -t dcstudio-ocr ocr                 # OCR for reading documents
python -m unittest discover -s tests
```

With Docker the code is mounted into the container, so edit files on the PC and run `docker compose restart studio`.
