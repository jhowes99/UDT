# Forge: developer guide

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

Forge is a local web editor for Ignition 8.3 tag JSON. A Python standard-library HTTP server (`dcstudio/server.py`) holds one **workspace**: an in-memory tree of the UDT document. A single-page UI (`dcstudio/static/index.html`, with its style sheets in `static/css/` and scripts in `static/js/`) sends edit operations. Every operation changes the same tree that is exported, so what you see is what Ignition gets. Around that core sit checkers (validation, standards, equipment matching, address provenance) and provers that use a **sandbox** Ignition gateway in Docker: import, read back, compare. Nothing contacts a gateway that is not on the same machine, nothing is approved by software, and nothing is pushed.

**What the layout saves you when you change the code.** No build step: a page change needs only a browser reload. The 303 unit tests fake the gateway, so they run in under 20 seconds with no Docker. `tests/test_pages.py` catches a script that looks up an element id the page does not have, without opening a browser. The 74 library UDTs come from one generator, so a fix to a class is one edit, not 74. `cli.py release` exits 1 when there is something to review, so a pipeline can run it. What Forge saves the people who use it is in the [README](../README.md#what-it-saves-you).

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
        gw["gateway.py SandboxGateway<br/>loopback / compose name,<br/>or Dev / QA via gateways.py"]
        rel["release.py · review.py · testbench.py"]
    end
    subgraph sandbox [Docker project dcstudio-sandbox]
        ign[("Ignition 8.3.6<br/>gateway:8088 → 127.0.0.1:18088")]
        sim["sim-modbus:502 · sim-bacnet:47808/udp<br/>sim-opcua:4840<br/>read-only, DEMONSTRATION"]
    end
    devqa[("Dev and QA gateways<br/>company network, off until keyed")]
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
    gw -. "pull, drift, providers<br/>own token each" .-> devqa
    server --> rel
    ign -- "Modbus TCP · BACnet/IP · OPC UA" --> sim
    ws <--> files
    repo <--> files
    provers -- "work/sim/*.json" --> files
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
| Browser to Forge | Bound to 127.0.0.1. Another address only inside a container, which Docker publishes on 127.0.0.1. | `server.build_server`, `compose.yaml` ports |
| Browser Host header | Every request must name `127.0.0.1`, `localhost` or `[::1]` (any port); anything else gets 403. This stops a web page that rebinds its own domain to 127.0.0.1 from calling the API. | `server.loopback_host_header`, `Handler.parse_request` |
| Forge to gateway | `127.0.0.1`, `localhost`, `::1`; or the compose name `gateway`, only inside a container; or the Dev or QA gateway when `FORGE_DEV_URL` / `FORGE_QA_URL` (or the older `DCSTUDIO_` names) is a private IPv4 address (no host names, not port 9088) and its token file `sandbox/secrets/<name>-gateway-api-token` exists. Each gateway gets its own token. | `gateway.allowed_host`, `gateways.lookup`, `server.sandbox_gateway` |
| Forge to anything else | No other network calls. OCR runs with `--network none` (or inside the Forge container) | `extract.read_document` |
| Forge to git | Commits only files under `library/`. Never pushes. | `repo.library_target`, `repo.commit` |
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

`POST /api/v1/build` → `build.verify_and_build`. Checks in order: structure, Ignition rules, device addresses, equipment match, sandbox. The sandbox check imports into `[default]_StudioVerify` and compares the export. Writes `work/builds/<stamp>-<label>/verification.json` (format `dcstudio-udt-build/1`) and the UDT file if Forge checks pass. `productionReady` requires every check, signed addresses, and an exact match to an approved definition.

### Prove addresses with the simulator

```mermaid
sequenceDiagram
    participant S as server.py
    participant Sim as sim.py
    participant G as Sandbox gateway
    participant M as sim-modbus, sim-bacnet or sim-opcua
    S->>Sim: prove(root copy, typeId, via)
    Sim->>Sim: protocol(): Addr_ is Modbus, Obj_ is BACnet; via="opcua" picks OPC UA
    Sim->>Sim: plan(), plan_bacnet() or plan_opcua(): one DEMONSTRATION point per address parameter
    Sim->>Sim: write_sim_file(): work/sim/<simulator>.json
    M->>M: rereads the file when it changes
    Sim->>G: renew_trial() if expired
    Sim->>G: ensure Forge's own device or connection (created once)
    Note over Sim,G: BACnet only: restart StudioVerifyBacnet so the driver rereads the object list
    Sim->>G: import prefixed UDTs + instance + Report memory tag + Clock expression tag
    G->>M: Modbus TCP, BACnet/IP or OPC UA reads
    G->>G: Clock valueChanged script writes {path: [quality, value]} into Report
    loop until all points or timeout
        Sim->>G: export tags, read Report value
    end
    Sim-->>S: per point: address, expected, quality, value, ok
```

Why the Report tag: the Gateway API has no tag-read endpoint, but a tag export includes memory tags' values. A gateway tag event script (which runs with no project) gathers qualities and values into one memory tag Forge can read.

The same flow serves three simulators. `sim.protocol()` picks one from the UDT's address parameters: `Addr_` is Modbus, `Obj_` is BACnet.

| Simulator | Plan | File it serves from | Gateway resources Forge creates | Notes |
|---|---|---|---|---|
| `sim-modbus` | `plan()`: one register per `Addr_` point (`HRF`, `HRD`, `HRI`, `HR`, `HRS`, `C`) | `work/sim/modbus-registers.json` | Device `StudioVerifySim` (ModbusTcp) | A `units` entry gives one unit id its own tables. `plan(unit=2, variant=1)` makes `2.`-prefixed addresses with other values. |
| `sim-bacnet` | `plan_bacnet()`: an analog-value object per number, a binary-value object per boolean, item paths `AnalogValue<n>.Present_Value` | `work/sim/bacnet-objects.json` | Local device `StudioVerifyLocal`, device `StudioVerifyBacnet` (BACnet/IP, device 4194, COV off) | `Info/*` text members read the device object's `Vendor_Name`, `Model_Name`, `Firmware_Revision`, `Serial_Number`. Forge restarts its own device before each proof, and the simulator changes `Database_Revision` whenever its objects change, so the driver rereads the object list. |
| `sim-opcua` | `plan_opcua()`: the Modbus or BACnet plan, with each item path served as a node `ns=1;s=[OpcUaDevice]<address>` | `work/sim/opcua-nodes.json` | OPC connection `StudioVerifyOpcUa` (no security, anonymous) | The test instance sets `OPCServer` to that connection, so the proof covers the `{OPCServer}` binding as well. The connection copies the security section of the gateway's own loopback connection unopened (its keystore password is a sealed secret). |

`POST /api/v1/sim/prove` takes `{"typeId": ..., "via": "opcua"}` for the OPC UA run.

### The Learn page and guided tours

`static/learn.html` and `static/js/learn.js` show one lesson at a time. The content is data in `static/js/lessons.js`: `MODULES`, `LESSONS`, `GLOSSARY` and `TOURS`, each strict JSON so `tests/test_pages.py` can load it.

- A lesson has `body`, `learn`, `watch`, `try` and `quiz`. In text, `` `code` `` and `**bold**` are the only markup.
- Its `live` names a panel in `LIVE` in `learn.js`, which reads the real library through the existing routes (`/api/v1/udts/detail`, `/api/v1/workspace`). `bench:<check>` shows the newest test bench result for UPS_Modbus instead, with a button that queues that check.
- `GET /api/v1/learn/standard?id=` → `learn.standard_preview` applies the standard to a copy of the workspace and returns the alarms, history and parameters it would add. The workspace is not changed.
- A tour is `{id, title, page, steps}`. Each step outlines the element whose id is `target`, after running `do`: `select:<type id>`, `pane:<name>`, `foot:<name>`, `open:<id>`, `close:<id>`, or `cell:<type id>|<check>`, separated by `;`. `js/tour.js` is loaded on the editor, the test bench and the Learn page. `?tour=<id>&step=<step id>` starts a tour, from another page too.
- The tests check that every lesson is complete, every quiz answer exists, every `live` panel exists, every lesson's tour and step exist, and every tour step's target is an element on its page.

A lesson may call a fact proven only if it is in CLAUDE.md's list of behaviours proven in the sandbox.

### The test bench

`static/test.html` and `static/js/testbench.js` show every UDT against every check. `testbench.py` does the work:

- `applicable(types, target)` says which checks apply: `build` always; `sim` and `opcua` when `sim.protocol` is Modbus or BACnet; `faults` for Modbus. The whole library (target `""`) has `build` and `faceplates`.
- `Runner` holds a queue and one worker thread, so only one check uses the sandbox and the simulators' files at a time. Each check is a function of the target. In `server.make_handler` these functions are `build`, `prove`, `faults` and `faceplates`, the same ones Forge's own buttons use, each working on a copy of the workspace. `stop()` empties the queue and lets the running check finish. A check that raises is stored as `error` and the queue goes on.
- `outcome(check, result)` turns each check's own result into `pass`, `fail`, `skipped` or `error`, a summary, and the detail to keep.
- `ResultStore` appends one line per result to `work/testbench/results.jsonl` and writes the detail to `work/testbench/runs/<id>.json`. `latest()` adds `previous` (the status before), which the page uses to mark a check that got worse.
- `services(...)` reads the sandbox's state, its trial, and the health the sandbox reports for `StudioVerifySim`, `StudioVerifyBacnet` and `StudioVerifyOpcUa` (`SandboxGateway.resources`). Forge never connects to a simulator itself.

While the runner is busy, `/api/v1/sim/prove`, `/api/v1/sim/faults`, `/api/v1/sim/faults/check`, and `/api/v1/build` and `/api/v1/faceplates` with the sandbox, answer 400 and say to wait or press Stop.

### Modbus fault checks

`POST /api/v1/sim/faults/check` → `sim.prove_faults`. It imports two instances of a `_Modbus` UDT, `Device` on the default unit and `Device2` on unit 2, then writes `work/sim/modbus-faults.json` (format `dcstudio-sim-modbus-faults/1`) for each scenario in `sim.SCENARIOS`:

| Scenario | Unit 0 must | Unit 2 must |
|---|---|---|
| Normal | read Good | read Good |
| Unit 2 answers with exception 04 | stay Good | go Bad, `CommOK` false |
| Unit 2 stops answering | not judged | go Bad, `CommOK` false |
| Every answer is 5 s late (the driver waits 2 s) | go Bad, `CommOK` false | go Bad, `CommOK` false |
| Connection dropped | go Bad, `CommOK` false | go Bad, `CommOK` false |

After each fault the simulator goes back to normal and every member must read Good again before the next one starts, so each fault is judged from a clean start. The file is always set back to normal at the end, pass or fail. `POST /api/v1/sim/faults` with `{"mode": ..., "units": {"2": ...}}` leaves a fault on for a person to look at; `GET /api/v1/sim/faults` shows the current one. The simulator re-reads the file on change and keeps the previous state if the file is bad.

### Faceplates

`POST /api/v1/faceplates` → `perspective.build`. For every class (`perspective.classes`: not a protocol variant, has atomic members) it makes a view with one `tagPath` input parameter. Each member is read with an indirect tag binding `{path}/<member>` where `path` references `{view.params.tagPath}`. Booleans become indicators, numbers get a format transform and the member's `engUnit`, strings go in Info. `perspective.writes` refuses any non-label component, event, or bidirectional binding.

The downloadable zip is an inheritable project. In the sandbox Forge creates or updates project `StudioFaceplates`, keeps the project's non-Perspective files, adds a preview page (`/` → `StudioPreview/Page`, embedding the class view on `[default]_StudioVerify/Sim/Device`), imports with `overwrite`, exports, and compares every view.

### Make tags from a device list

`GET /api/v1/instances/template?id=` gives a CSV template; `POST /api/v1/instances` → `bulk.read_table`, `bulk.plan_instances`, optionally `bulk.sandbox_check`. One row is one device; unknown columns and missing required parameters are errors per row.

### Changes, commit, drift

- `GET /api/v1/diff?against=source|saved|repo` → `diff.diff_documents`: per type, parameter, and member changes in reviewer language.
- `GET /api/v1/drift?url=&provider=` → `drift.drift`: same diff against a gateway export. Inherited placeholders and `_StudioVerify` are dropped. Read only.
- `POST /api/v1/git/commit` → `repo.commit`: writes the export and the address sidecar under `library/`, commits exactly those paths. Never pushes.

### Approvals

`GET /api/v1/equipment`, `POST /api/v1/equipment/decide` → `approvals.decide`. Approve or revoke one equipment definition with a name, reason, and explicit confirmation; history is appended to the repo.

---

### Release checks

`static/release.html` and `static/js/release.js` look at an export or a gateway backup before it goes to Copia. `release.py` does the work. Nothing contacts a gateway.

- `load_export(data, name, provider)` reads a Designer tag export (`.json`) or an 8.3 backup (`.gwbk`). From a backup it opens only `ignition/tag-type-definition/<provider>` (UDTs), `ignition/tag-definition/<provider>/**/tags.json` and `udts.json` (tags and instances), `com.inductiveautomation.opcua/device/<name>/config.json` and `resource.json` (name, driver `profile.type`, enabled), and `ignition/user-source/<source>/users.json`, from which only `username` and role names are kept. These paths were read from the sandbox gateway's own `data/config/resources/core`. Password fields, the internal database and certificates are never read, and the backup is not kept.
- The page loads a file into slot A or B: `POST /api/v1/release/load` keeps the parsed `Export` in the server's memory (never on disk) until it is cleared or Forge restarts. `POST /api/v1/release/workspace` puts a copy of the working copy in a slot.
- `clean_check(export)`: UDTs no instance uses (directly, as a parent or nested; only when the file has tags), device connections no tag names or whose name or driver says sim, every user for review, `package.find_secrets` on the UDT and tag files, and the release issue codes from `validate_types`.
- `points_check(export, type_id, list, ...)`: a vendor points list (CSV, or an `.xlsx` sheet by name) against one UDT. The header row is the first row naming a register, address, point or key column; the columns are guessed and can be picked. Points match members by name (case and punctuation ignored). The register is compared with the first number of the member's address after a unit id (`HR19000` → 19000), plus an optional offset; data types by family (`FLOAT` → Float4 or Float8). A point marked `E`, `N/A` or not available is reported `not available`, or `mapped but not available` when the UDT reads an address anyway. OPC members the list does not name are `only in UDT`.
- `compare(a, b, renames)`: per UDT (paired by id, then by unique name) every parameter value and every member's source, data type and address with parameters filled in; per instance every parameter. `renames` (`B name=A name`) is applied to B's names first. Only differences are returned.
- `alarm_report(a, b=None)`: every alarm on a UDT member (where it is defined) and on an instance override; with `b`, what was added, removed and changed, setting by setting.
- `parent_check(export, table)`: each UDT's Parent Data Type against a table with a UDT and a parent column. A parent written as `Base > Profile > Device` is compared with the end of the UDT's family chain.
- Every result has `counts`, `rows` (or `findings`) and `csv`. `python -m dcstudio.cli release check|compare|alarms|points|parents` runs the same functions, prints the counts and rows, and exits 1 when there is something for a person to look at, so a pipeline can call it.

The same checks feed the Issues tab, because the release issue codes live in `validation.py`:

| Code | Severity | Raised when |
|---|---|---|
| `nested-self` | blocking | A UDT contains an instance of itself: directly, through other UDTs, or through a parent that holds its own child (`validation.nesting_cycles`) |
| `memory-device-point` | warning | A UDT that reads its device over OPC (or an instance override) has a memory member named like a device point: Position, Present, Closed, Tripped, Withdrawn |
| `summary-alert-constant` | warning | `Summary_Alert` (or `SummaryAlert1` and so on) is a memory tag or an expression that is just `true`, `false`, `1` or `0` |
| `command-saved-on` | warning | A `CMD_` member, instance override or tag is saved with a value of 1 or true |
| `name-whitespace` | error | A member, folder, parameter or instance override name starts or ends with a space |
| `reference-missing` | warning | A `{[.]Path}` reference in an expression, binding or alarm setting names no member of the UDT, following the path into nested UDTs; paths that leave the UDT are not judged |

These came from defects found in released artifacts in November and December 2026 (a UPS UDT nested in itself, memory breaker positions, constant Summary_Alert values, a command saved as 1, `"ERMS_Active "`, alarms bound to a missing `Setpoint_Alt`). The names are hints, so most are warnings. None fires on the 74 library UDTs.

### Pull-request review

`.github/workflows/udt-review.yml` runs on every pull request that changes a `.json` file. It calls `python -m dcstudio.cli review --base origin/<base branch>`, which runs `review.py`:

- `changes_from_git(repo, base)` finds the `.json` files added, changed, renamed or deleted between the merge base of `base` and `HEAD` (`git diff --name-status -M`), with both versions read through `git show`. `tests/fixtures/*` is left out (`--exclude` adds patterns).
- `looks_like_tag_export` keeps only Ignition tag exports: a list of tags, or an object with `tags` or `tagType`. Equipment definitions, faceplates and other JSON are listed as not checked.
- `review_change` runs the full `validate_types` (an error or blocking issue fails), `release.clean_check` (findings to look at; a secret fails), and `release.compare` against the base version. `--strict` also fails on findings to look at.
- `write` puts `summary.md`, `results.json` and one CSV per check in `--out`, and appends the summary to `$GITHUB_STEP_SUMMARY`. The workflow uploads the folder as the `udt-review` artifact.

It reads git and files only, never a gateway, and approves nothing. To block merges on it, make `udt-review` a required check in the branch protection rule. On GitHub Enterprise Server: set the `UDT_RUNNER` variable to the runner label and use `actions/upload-artifact@v3` (the workflow's comments say so). `.github/pull_request_template.md` asks for the Verify & build result, the evidence package, which sandbox checks ran, and the release checks.

## Layer 3: code map

| Module | Owns |
|---|---|
| `ignition.py` | Tag JSON ⇄ `IgnitionNode`; `index_types`, `members_of`, `parameter_keys`, `ancestors`, `effective_node`, `needed_types`; `bind_parameters` / `binding_text` |
| `workspace.py` | The editable model: edit ops, undo/redo, import, save, detail and summary views, auto-binding on load and import |
| `server.py` | HTTP routes, the lock, autosave, sandbox client factory, bind address rule |
| `static/index.html` | Forge page: layout and the markup of every dialog. No script or style inside. |
| `static/css/` | `theme.css` (colours shared by both pages), `studio.css`, `graph.css` |
| `static/js/common.js` | Helpers both pages use: `$`, `el`, `log`, `call` |
| `static/js/studio.js` | Editor core: shared state, `load`, `render`, the tree, members, parameters, validation and equipment match panels |
| `static/js/help-text.js` | Plain-English issue help (`ISSUE_HELP`), Ignition doc links, resources |
| `static/js/<feature>.js` | One file per feature: `import`, `build`, `addresses` (with the simulator proof, the OPC UA run and the Modbus fault checks), `changes`, `sparkplug`, `approvals`, `bulk`, `new-child`, `palette` (with keyboard shortcuts), `evidence`, `menu` |
| `static/graph.html`, `static/js/graph.js` | The Graph page |
| `static/test.html`, `static/js/testbench.js`, `static/css/testbench.css` | The Test bench page |
| `static/learn.html`, `static/js/learn.js`, `static/css/learn.css` | The Learn page |
| `static/js/lessons.js` | Lessons, glossary and guided tours, as strict JSON |
| `static/js/tour.js`, `static/css/tour.css` | Guided tours on Forge and test bench pages |
| `static/release.html`, `static/js/release.js`, `static/css/release.css` | The Release checks page |
| `validation.py` | Issues and severities (`info`, `warning`, `error`, `blocking`); Ignition 8.3 rule checks including `parameter-not-bound` |
| `standards.py` | Alarm and history standards: load, check, apply |
| `equipment.py` | Equipment contracts (Forge's model, `schemas/equipment-1.0.json`) |
| `match.py` | UDT ⇄ equipment classification; names are never evidence |
| `approvals.py` | Human approval of equipment definitions |
| `addresses.py` | Address provenance and sign-off |
| `extract.py` | OCR runner and point finder (Modbus designators, registers, BACnet objects, OIDs) |
| `mib.py` | MIB parser and OID suggestions |
| `backup.py` | Read UDTs out of a `.gwbk` |
| `sparkplug.py` | `_MQTT` UDT from a Sparkplug B birth |
| `bulk.py` | Instances from CSV/Excel, sandbox check |
| `build.py` | Verify & build |
| `gateway.py` | `SandboxGateway` (tags, providers, trial, projects, resource health); package verification and export comparison |
| `gateways.py` | The Dev and QA gateways: read from the environment, private IPv4 only, ready only with their own token; contacts nothing |
| `daily.py` | The daily status (`cli.py status`): repository, Test bench, evidence, and each gateway that is set up, read only and summaries only, written to `work/status/` for people and Claude Code |
| `settings.py` | One setting from the environment: `FORGE_<NAME>`, else the older `DCSTUDIO_<NAME>`, else the default |
| `sim.py` | Simulator plans (`plan`, `plan_bacnet`, `plan_opcua`), the proof (`prove`), the Modbus fault checks (`prove_faults`, `write_faults`), and creating Forge's own gateway devices and connection |
| `perspective.py` | Faceplate views, project archives, sandbox proof |
| `learn.py` | Live examples for the Learn page: what a standard would add to a UDT, worked out on a copy |
| `release.py` | Release checks on an export or backup: points list, compare, alarms, parent types, clean release |
| `review.py` | Pull-request review: the tag exports a branch changed, validated, release-checked and compared with the base branch (`cli.py review`) |
| `testbench.py` | The Test bench: which checks apply to a UDT, the background runner, the result store, and the status of the sandbox and simulators |
| `diff.py`, `drift.py`, `repo.py` | Semantic diff, gateway drift, git commit |
| `faceplate.py` | Faceplate contracts and data previews (CLI) |
| `sites.py`, `instances.py`, `simulate.py`, `package.py`, `plan.py`, `central.py`, `cache.py` | The CLI slice: site files and precedence, instance JSON, deterministic scenarios, checksum packages, read-only deployment plans, Central mock and cache |
| `cli.py` | `python -m dcstudio.cli`: `types`, `match`, `export`, `validate`, `site`, `instances`, `simulate`, `faceplate`, `package`, `central`, `cache`, `plan`, `sandbox verify`, `extract`, `release`, `review`, `status` |
| `tools/build_udt_library.py` | Generates `library/udts/*.json` (74 UDTs). CI checks the output is unchanged. |
| `sim/modbus/server.py` | asyncio Modbus TCP server, standard library only. FC 1-4 only, exception 01 for writes, tables per unit id, faults from `modbus-faults.json`. Ignores a file without `demonstration: true` and keeps serving the previous one. |
| `sim/bacnet/server.py` | BACnet/IP device 4194 on `bacpypes3` (pinned): analog-value and binary-value objects plus device properties, writes refused, `Database_Revision` changes on every reload |
| `sim/opcua/server.py` | OPC UA server on `asyncua` (pinned): read-only variables with string node ids in namespace 1, no security, anonymous |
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
| GET | `/api/v1/gateways` | The sandbox and the Dev and QA gateways, each `ready`, `no token` or `refused`. Contacts none |
| GET | `/api/v1/gateway/providers?url=` | Tag providers on the sandbox, or on Dev or QA when ready |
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
| POST | `/api/v1/sim/prove` | Simulator proof for `typeId`; `via: "opcua"` serves it from the OPC UA simulator |
| POST | `/api/v1/sim/faults/check` | Modbus fault checks for `typeId` |
| GET, POST | `/api/v1/sim/faults` | Read, or set, the Modbus simulator's faults |
| GET | `/api/v1/learn/standard?id=` | What the standard would add to one UDT, worked out on a copy |
| GET | `/api/v1/testbench` | Every UDT row, the checks, the newest result of each, and the runner |
| GET | `/api/v1/testbench/status` | The sandbox, its trial, and each simulator's health and served file. Not under the workspace lock. |
| GET | `/api/v1/testbench/history?target=&check=` | Results of one check on one UDT, newest first |
| GET | `/api/v1/testbench/run?id=` | One result with its detail |
| POST | `/api/v1/testbench/run` | Queue `{"jobs": [{"target", "check"}]}`; checks that do not apply are left out |
| POST | `/api/v1/testbench/stop` | Empty the queue |
| GET | `/api/v1/release/slots` | What slots A and B hold, with their UDT ids |
| POST | `/api/v1/release/load` | `{"slot", "name", "data", "provider"}`: read an export or backup into a slot (memory only) |
| POST | `/api/v1/release/workspace`, `/api/v1/release/clear` | Put a copy of the working copy in a slot, or empty it |
| POST | `/api/v1/release/check` | Clean release check of `{"slot"}` |
| POST | `/api/v1/release/points` | `{"slot", "typeId", "name", "data", "sheet", "columns", "offset"}`: points list against one UDT |
| POST | `/api/v1/release/compare` | A against B, with `{"renames"}` |
| POST | `/api/v1/release/alarms` | Alarms in A, or with `{"compare": true}` what changed from A to B |
| POST | `/api/v1/release/parents` | `{"slot", "name", "data", "sheet", "columns"}`: parent types against a table |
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
| `dcstudio-sim-modbus-faults/1` | `work/sim/modbus-faults.json` | `sim.py`, or a person through Forge |
| `dcstudio-sim-bacnet/1` | `work/sim/bacnet-objects.json` | `sim.py` |
| `dcstudio-sim-opcua/1` | `work/sim/opcua-nodes.json` | `sim.py` |
| `dcstudio-testbench/1` | `work/testbench/results.jsonl` (one line per result) and `work/testbench/runs/<id>.json` (with its detail) | `testbench.py` |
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
| The BACnet/IP driver browses a device as `[Device]AnalogValue1.Present_Value`, `[Device]BinaryValue1.Present_Value` and `[Device]Device4194.Model_Name`. It does not show characterstring-value objects (`Bad_NodeIdUnknown`). A binary value reads as a number, 0 or 1. | `sim.plan_bacnet`, `sim.DEVICE_TEXT` |
| The BACnet driver needs a local device first, and that needs a broadcast address. It caches a device's object list until `Database_Revision` changes. With COV on, objects that were replaced read Good with no value. | `sim.ensure_bacnet_device` (COV off), the simulator's `Database_Revision` |
| An OPC UA connection made through the API needs the `security` section even with security None, and the endpoint URL must match what the server advertises exactly (a trailing slash counts). | `sim.ensure_opcua_connection` |
| With Modbus TCP and one concurrent request, a unit that never answers does not turn another unit on the same connection Bad. | The fault checks record it; they do not depend on it |
| Project import: `POST /data/api/v1/projects/import/{name}?overwrite=true` with a zip; views at `com.inductiveautomation.perspective/views/<path>/view.json` + `resource.json`. | `perspective.project_archive` |

### Tests

`python -m unittest discover -s tests` runs 303 tests with no gateway and no Docker (gateways are faked). CI runs them on Linux, checks `tools/build_udt_library.py` reproduces `library/udts`, builds the image, and validates the compose file. On a pull request that changes a `.json` file, `udt-review` also checks the changed tag exports (see Pull-request review). `dcstudio/evidence.py` writes the snapshot and the evidence package for a build.

| File | Covers |
|---|---|
| `test_udt.py`, `test_editor.py`, `test_library_import.py` | Model, edits, import, OCR parsing, server routes |
| `test_pages.py` | The web pages without a browser: every element id a script looks up exists, every script and style sheet is loaded, ids are unique, tabs have panes, every issue code has help, and every lesson and tour step is complete and points at something that exists |
| `test_addresses.py`, `test_approvals.py`, `test_standards.py` | Provenance, approvals, standards |
| `test_bulk.py`, `test_sparkplug.py`, `test_diff_repo.py` | Device lists, MQTT, diff, drift, commit |
| `test_gateway_build.py`, `test_sandbox.py` | Verify & build, sandbox client and comparison (recorded fixture) |
| `test_sim.py`, `test_simulators.py`, `test_mib.py`, `test_perspective.py`, `test_docker.py` | Simulator plans and bindings (Modbus, units, BACnet, OPC UA, faults, gateway setup with a fake gateway, the Modbus simulator itself), MIB reader and catalog, faceplates, Docker guardrails |
| `test_learn.py` | The standard preview and its route |
| `test_gateways.py` | Dev and QA: off by default, private IPv4 only, no token means refused, each gateway its own token |
| `test_settings.py` | `FORGE_` names win, `DCSTUDIO_` names still work, a blank value counts as not set |
| `test_daily.py` | The daily status: counts and differences, no names, addresses or values in the output, only read-only gateway calls, a failed part does not stop the rest, Dev and QA addresses from `.env` |
| `test_sandbox_api_key.py` | The sandbox API key tool: a dry run writes nothing, apply only adds and keeps everything else, the key is never printed, other folders and unclear keys are refused |
| `test_release.py` | The release issue codes (and that the library has none), reading a backup (user names only), the points list, compare, alarms, parent types, the clean check and the CLI |
| `test_review.py` | Which JSON counts as a tag export, pass, fail on an error or a secret, a changed address, deletes, `--strict`, and the git and CLI path on a throwaway repository |
| `test_testbench.py` | Which checks apply, the result store, the runner (with fake checks), the simulators' status (with a fake gateway), and the routes |
| `test_slice.py`, `test_central_cache_plan.py` | CLI slice |

Live checks against the sandbox: `python tools/sandbox_proof.py` queues every Test bench check for every UDT through Forge's own API, waits, and prints the totals (`--checks build,sim` for some, `--list` to see the plan). The results are ordinary Test bench results in `work/testbench/`. Earlier runs used one-off scripts in `work/` that call `sim.prove` or `sim.prove_faults`; `tools/sandbox_proof.py` replaces them. The last full live run was on 2026-12-07 against the current library: sandbox round trip of all 74 UDTs with 0 differences, 296 of 296 Modbus points Good, 19 of 19 faceplate views read back unchanged, and a communication-loss check (simulator stopped: 0 of 33 UPS points Good, reported as `Error_Configuration` because the simulator's host name disappears with the container; restarted: 33 of 33 Good). On 2026-12-09: all 10 `_BACnet` UDTs read 138 of 138 points Good from `sim-bacnet`, all 28 Modbus and BACnet UDTs read 434 of 434 through `sim-opcua`, the 18 `_Modbus` UDTs still read 296 of 296, and the Modbus fault checks passed on all 18 Modbus UDTs (90 of 90 scenarios, each followed by recovery). With unit 2 silent, unit 0 on the same connection stayed Good in every run.

### Extending

| To add | Do this |
|---|---|
| An equipment class | Add it in `tools/build_udt_library.py`, run it, commit `library/udts`. Add a standard in `library/standards` and an equipment definition in `library/equipment`. Faceplates pick it up automatically. |
| An OEM model | In Forge: select the protocol UDT, **+ New child UDT**, **Tools > Device addresses**, read the vendor's map, save with source, sign off. Commit. |
| A UPS vendor source | Add an entry to `library/oem/ups.sources.json` (official links only; `test_mib.CatalogTests` checks the shape). |
| A validation rule | Add it in `validation.py` with a code; add plain-English help under `ISSUE_HELP` in `static/js/help-text.js` (title, short, why, fix; `test_pages.py` fails without it); add a test. |
| An edit operation | Add a handler in `Workspace.apply`; snapshot for undo happens in `apply`. |
| A sandbox call | Add a method on `SandboxGateway`; find the route in the gateway's `/openapi.json`; prove it on the sandbox before relying on it. |
| A protocol simulator | Follow `sim/bacnet`: a profile-gated service with no host port, demonstration-only data from a `work/sim/*.json` file it re-reads, a plan in `sim.py` whose item paths come from browsing the driver in the sandbox (never from memory), and setup that creates only Forge's own gateway resources. |

### Running the code without Docker

```powershell
python -m dcstudio.server                       # studio on 127.0.0.1:8420
docker compose -f sandbox/docker-compose.yml --profile sim up -d
docker build -t dcstudio-ocr ocr                 # OCR for reading documents
python -m unittest discover -s tests
```

With Docker the code is mounted into the container, so edit files on the PC and run `docker compose restart studio`.
