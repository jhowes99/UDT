# DATA CENTER ENGINEERING STUDIO
## Master Architecture, Development and Implementation Directive

> **History.** This was the first directive, for UDT Studio. The product is now Forge, and the current plan is [PRODUCT_VISION.md](PRODUCT_VISION.md) with its [tracker](IMPLEMENTATION_TRACKER.md). This file is kept as written; its status section is not updated any more.

Saved as the working copy for the Data Center Engineering Studio. The existing deployment scripts remain in `ignition-datacenter-automation`. This file is the original directive for the studio. Sections 1 to 35 below are unchanged. What has actually been built against it is recorded in section 0.

---

# 0. Status, December 2026

The studio exists and runs. It is a local web editor for Ignition 8.3.6 UDTs, proven against a real Ignition gateway in Docker. Start it with `.\start.ps1` and open http://127.0.0.1:8420. How to use it is in [README.md](../README.md). How the code works is in [docs/DEVELOPER.md](DEVELOPER.md). The build order and what remains is in [ROADMAP.md](../ROADMAP.md).

## Built and proven

| Directive area | What exists | Proof |
|---|---|---|
| UDT engine (section 9) | Import of tag exports and `.gwbk` backups, editing, inheritance, parameters, child UDTs, native JSON export. Unknown properties are kept. | 289 automated tests. The current 74-UDT library, with member tooltips, imported into Ignition 8.3.6 and read back with 0 differences (2026-12-07). |
| Visual UDT Studio (section 11) | Three-panel editor: UDT tree, member grid, parameters, validation, equipment match, native JSON, log. Undo, redo, autosave, Ctrl+K. | Running at http://127.0.0.1:8420. |
| Equipment matching (section 10) | Seven classifications with reasons. A matching name is never evidence. | Tests. Production-ready requires an exact match to an approved definition. |
| Manufacturer mapping (section 10) | Addresses come from the manufacturer's document: OCR of a register map, or a MIB file for SNMP. Each records its source and needs a named sign-off. Official links for 11 UPS vendors. | Tests, including a parser check against the public RFC 1628 MIB. |
| Validation (section 26) | Structure, Ignition 8.3 rules, addresses, equipment match, sandbox. Severities info, warning, error, blocking. | Verify & build, run on the whole library. |
| Faceplates (section 12) | One read-only Perspective view per equipment class, generated from the UDT, with one `tagPath` parameter. | Imported into the sandbox, read back unchanged, and rendered live against the simulator. |
| Simulation (section 15) | Read-only Modbus TCP, BACnet/IP and OPC UA simulators with labeled DEMONSTRATION values, Modbus fault checks, and deterministic scenario files. | All 18 Modbus UDTs: 296 of 296 addresses read Good. All 10 BACnet UDTs: 138 of 138. All 28 through OPC UA: 434 of 434. Modbus faults are noticed and recover. |
| Bulk instances (section 9) | A device spreadsheet becomes Ignition tag instances, checked in the sandbox. | Tests and a sandbox run. |
| Standards | Alarm and history standards per equipment class, applied in one click. | Imported into the sandbox; the alarms survive. |
| Approvals | A named person approves or revokes an equipment definition, with a reason. The software never approves. | Tests. |
| Diff, drift, version control | Per-member comparison, drift against the sandbox (read only), and local git commits. Never pushes. | Tests. |
| Sandbox (sections 25, 32) | A private Ignition 8.3.6 gateway. The studio talks to it, and to the team's Dev and QA gateways only once each has an address in `.env` and its own API key. | `sandbox/` and the root `compose.yaml`; `dcstudio/gateways.py`. Dev and QA have no key yet. |
| Testing and learning (section 26) | A Test bench page that runs every check for every UDT and keeps the history; a Learn page with 19 lessons and guided tours. | Tests; a Test bench sample run on 2026-12-09. |
| Release checks (section 26) | Clean release, points list, compare, alarms and parent types on an export or a gateway backup, before Copia. | Tests, and the library has none of the six release issue codes. Not yet tried on a real release file. |
| Packaging and sharing | One Docker command starts everything, loopback only. Tests run on GitHub on every push; `udt-review` checks the tag exports a pull request changed. | `start.ps1`, `.github/workflows/tests.yml`, `.github/workflows/udt-review.yml`. udt-review has not run on GitHub yet. |

## Proven in the sandbox, not assumed

- A `{parameter}` in `opcItemPath`, `sourceTagPath` or `opcServer` must be a parameter binding. Plain text stays literal and reads Bad quality.
- An alarm setpoint from a parameter must be an expression binding.
- An expired Ignition trial stops device reads and scripts. The studio restarts it. Restarting the container does not.
- There is no tag-read API, so the simulator proof reads values back through a memory tag written by a tag event script.

## Still open

These parts of the directive are not built. Nothing pretends they are.

- Symbol library and the topology editor (sections 13, 14).
- An SNMP simulator. The sandbox has no SNMP driver, so SNMP UDTs cannot be read live here.
- A live Central adapter and Edge deployment (sections 16, 17). The read-only interface, a labeled mock, the cache and read-only deployment plans exist.
- Applying or rolling back a deployment to a real gateway (section 24). Planning exists; apply does not.
- The PowerShell hardening in section 19. Those scripts live in `ignition-datacenter-automation` and were left as they are.
- The React, FastAPI and database stack in section 5. The studio is one Python program using the standard library, which met the need without them.
- No equipment definition is approved yet, and no manufacturer address is signed off yet, so nothing is called production-ready. Both require a person.

## The rule that still governs

A feature is done when it works against a real Ignition gateway and a person can use it, not when a screen exists. Sections 1 to 35 below remain the directive for everything still open.

### 1. Mission and objective

Act as the principal software architect, senior Ignition developer, industrial automation engineer, frontend engineer, integration specialist and quality assurance lead for this repository.

Transform the existing `ignition-datacenter-automation` repository into a comprehensive Data Center Engineering Studio.

The application must significantly reduce repetitive engineering across data center deployments through equipment standardization, UDT reuse, automated configuration, reusable visualization, electrical topology modeling, Central integration, Edge synchronization and automated validation.

The application must be simple enough for a controls engineer with minimal software development experience to use independently.

The fundamental engineering philosophy is:

**Build once. Configure per site. Deploy repeatedly. Maintain centrally.**

Do not build another generic SCADA application. Build an engineering platform that produces native, maintainable Ignition resources.

---

# 2. Existing repository baseline

Preserve and improve the following existing resources:

- README.md
- site.example.json
- rbac.example.csv
- scripts/Test-SiteManifest.ps1
- scripts/Set-IgnitionJvm.ps1
- scripts/New-HiveMqClusterConfig.ps1
- scripts/New-HiveMqRbac.ps1
- scripts/Set-ScadaFirewallRules.ps1
- scripts/Test-GatewayReachability.ps1

Before making changes:

1. Inspect every existing file.
2. Document the current architecture.
3. Identify working functionality.
4. Identify incomplete functionality.
5. Identify security concerns.
6. Identify configuration drift risks.
7. Identify dependencies.
8. Identify undocumented assumptions.
9. Establish regression tests.
10. Preserve existing command-line compatibility where practical.
11. Create a Git checkpoint.
12. Produce an implementation plan.

Do not delete existing working functionality to simplify development.

The repository currently targets Ignition 8.3.6. Treat this as the initial compatibility baseline, subject to confirmation against the actual deployment environment.

Existing documented modules include:

- Perspective
- WebDev
- Historian
- Enterprise Administration Module
- MQTT Engine 5.0.x
- MQTT Transmission 5.0.x
- MSSQL JDBC driver

Validate every integration against the installed version and licensed capabilities.

---

# 3. Permanent development instructions

Create and maintain the following repository-level files:

- AGENTS.md
- ARCHITECTURE.md
- ROADMAP.md
- DEVELOPMENT.md
- CONTRIBUTING.md
- SECURITY.md
- TESTING.md
- CHANGELOG.md
- KNOWN_LIMITATIONS.md
- ENGINEERING_STANDARDS.md
- IGNITION_COMPATIBILITY.md
- CENTRAL_INTEGRATION.md
- DEPLOYMENT.md
- ACCEPTANCE_CRITERIA.md

Create architecture decision records under `docs/adr/`.

Every major architecture decision must document:

- Problem
- Alternatives
- Selected approach
- Reasoning
- Consequences
- Dependencies
- Security implications
- Migration requirements
- Rollback approach

Maintain these files as the application evolves.

Future AI coding agents must be able to understand the project without requiring the original conversation history.

---

# 4. Agent organization

Where supported, use specialized subagents.

## Lead architect

Responsible for:

- Overall architecture
- Shared engineering models
- Dependency management
- Interface contracts
- Technical decisions
- Integration consistency
- Code review

## Ignition specialist

Responsible for:

- UDT definitions
- UDT instances
- Nested UDTs
- Tag configuration
- Parameters
- Inheritance
- Perspective resources
- Gateway integration
- Jython compatibility
- Native import and export

## Equipment engineering specialist

Responsible for:

- Equipment contracts
- Equipment classification
- Manufacturer mappings
- Electrical relationships
- Mechanical relationships
- Data normalization
- Equipment compatibility
- Reuse recommendations

## Frontend specialist

Responsible for:

- Visual Studio
- Equipment browser
- UDT editor
- Faceplate designer
- Topology editor
- Simulation controls
- User experience
- Accessibility

## Integration specialist

Responsible for:

- Central APIs
- Graph model integration
- Edge synchronization
- Local caching
- EAM integration
- MQTT integration
- Deployment packaging

## Quality assurance specialist

Responsible for:

- Unit tests
- Integration tests
- Regression tests
- Golden-file comparisons
- Native Ignition validation
- Performance testing
- End-to-end testing

## Security specialist

Responsible for:

- Secrets management
- Authorization
- Audit logging
- Dependency security
- Deployment safety
- Configuration isolation
- Production access restrictions

Use separate branches or worktrees for independent changes where supported.

Do not allow multiple agents to independently redefine shared data contracts.

---

# 5. Recommended technology baseline

Use a modular monolith initially.

Do not introduce microservices unless an actual scaling or deployment requirement justifies them.

## Frontend

- React
- TypeScript
- Vite
- React Flow for topology editing
- TanStack Query for server state
- TanStack Table for equipment and tag tables
- Monaco Editor for advanced code and JSON editing
- Accessible component library
- SVG-based industrial visualization
- Playwright for browser testing

## Backend

- Python 3.12 or another approved supported version
- FastAPI
- Pydantic v2
- SQLAlchemy
- Alembic
- SQLite for local engineering workspaces
- Pytest
- Ruff
- Static type checking

## Infrastructure

- Existing PowerShell automation
- Pester
- Git
- Approved CI/CD tooling
- Docker Compose for local development where appropriate

## Integration

- Version-specific Ignition adapters
- Approved Central API adapters
- Approved authentication mechanisms
- Existing enterprise secrets management
- JSON Schema
- OpenAPI
- Versioned deployment packages

Modern Python code runs outside Ignition.

Ignition Gateway scripts must use syntax and libraries compatible with the actual Ignition scripting runtime.

Do not assume modern CPython packages can execute inside Jython.

---

# 6. Target repository structure

Establish the following logical structure. Adjust only where justified by existing implementation constraints.

```
ignition-datacenter-automation/
├── AGENTS.md
├── README.md
├── ARCHITECTURE.md
├── ROADMAP.md
├── SECURITY.md
├── pyproject.toml
├── apps/
│   ├── studio/
│   │   ├── src/
│   │   │   ├── components/
│   │   │   ├── features/
│   │   │   ├── pages/
│   │   │   ├── hooks/
│   │   │   ├── api/
│   │   │   ├── state/
│   │   │   └── types/
│   │   └── tests/
│   └── api/
│       ├── main.py
│       ├── routes/
│       └── dependencies/
├── packages/
│   ├── engineering_core/
│   ├── equipment_model/
│   ├── udt_engine/
│   ├── faceplate_engine/
│   ├── mapping_engine/
│   ├── topology_engine/
│   ├── simulation_engine/
│   ├── validation_engine/
│   ├── deployment_engine/
│   └── reporting_engine/
├── integrations/
│   ├── ignition/
│   │   ├── adapters/
│   │   ├── gateway_scripts/
│   │   ├── resource_formats/
│   │   └── compatibility/
│   ├── central/
│   ├── edge/
│   ├── eam/
│   ├── mqtt/
│   └── graph/
├── library/
│   ├── equipment/
│   ├── udts/
│   ├── faceplates/
│   ├── symbols/
│   ├── mappings/
│   ├── alarms/
│   ├── simulations/
│   └── templates/
├── schemas/
│   ├── site/
│   ├── equipment/
│   ├── udt/
│   ├── mapping/
│   ├── topology/
│   └── deployment/
├── sites/
│   └── example/
├── scripts/
│   └── existing PowerShell scripts
├── tests/
│   ├── unit/
│   ├── integration/
│   ├── regression/
│   ├── fixtures/
│   ├── golden/
│   └── powershell/
├── docs/
│   ├── adr/
│   ├── ignition/
│   ├── engineering/
│   └── user-guides/
└── examples/
```

Do not create empty packages and represent them as completed functionality.

---

# 7. Canonical engineering data model

Create an internal engineering model that is independent of Ignition's native resource format.

Ignition is an output and integration target, not the sole representation of engineering information.

Create models for:

- Site
- Building
- Area
- Room
- Equipment family
- Equipment definition
- Equipment instance
- Equipment parameter
- Equipment point
- Manufacturer mapping
- Communication profile
- Alarm definition
- Faceplate definition
- Symbol definition
- Equipment state
- Topology node
- Topology connection
- Graph relationship
- Site override
- Library version
- Deployment target
- Deployment package
- Validation result
- Commissioning evidence

Every engineering object must have a stable identifier.

Names and display paths must not be used as the only permanent identifier.

Support schema versioning and migrations.

Use explicit data types, engineering units, value ranges, quality states and provenance.

## Proposed equipment contract

Use the following as an illustrative internal model, not native Ignition JSON:

```json
{
  "schemaVersion": "1.0",
  "id": "electrical.ups.base",
  "version": "1.0.0",
  "name": "UPS Base",
  "family": "electrical",
  "equipmentType": "ups",
  "parentId": "equipment.base",
  "capabilities": [
    "monitoring",
    "alarm_reporting",
    "power_measurement"
  ],
  "parameters": {
    "assetId": {
      "type": "string",
      "required": true
    },
    "opcServer": {
      "type": "string",
      "required": true
    },
    "devicePath": {
      "type": "string",
      "required": true
    }
  },
  "points": [
    {
      "id": "input_voltage",
      "name": "InputVoltage",
      "dataType": "float",
      "unit": "V",
      "access": "read",
      "required": true,
      "mappingRequired": true
    },
    {
      "id": "load_percent",
      "name": "LoadPercent",
      "dataType": "float",
      "unit": "%",
      "access": "read",
      "required": true,
      "mappingRequired": true
    }
  ],
  "faceplateRef": "faceplate.ups.standard",
  "approvalStatus": "draft"
}
```

Implement validation for all references and prevent circular inheritance.

Unknown mappings must remain unresolved rather than being invented.

---

# 8. Equipment library

Establish an extensible equipment classification system.

## Electrical equipment

- Utility source
- Generator
- Transformer
- Switchgear
- Switchboard
- Circuit breaker
- Disconnect switch
- Automatic transfer switch
- Static transfer switch
- UPS
- Battery system
- Battery monitoring system
- Power distribution unit
- Remote power panel
- Busway
- Tap-off box
- Power meter
- Protective relay
- Electrical lineup
- Power skid
- Reserve skid
- Optical skid
- Load bank

## Mechanical equipment

- Chiller
- Cooling tower
- Pump
- Variable frequency drive
- CRAH
- CRAC
- Air handling unit
- Fan
- Motor
- Valve
- Damper
- Heat exchanger
- Coolant distribution unit
- Expansion tank
- Filtration system
- Leak detection system

## Instrumentation

- Temperature sensor
- Humidity sensor
- Pressure sensor
- Differential pressure sensor
- Flow meter
- Level sensor
- Current sensor
- Voltage sensor
- Energy meter
- Communication health monitor

## Infrastructure

- PLC
- Remote I/O
- Gateway
- Network switch
- Communication device
- Building
- Room
- Equipment group
- Electrical area
- Mechanical area

Equipment definitions must support inheritance and composition.

Do not force all equipment into one massive parent UDT.

Use small, reusable capability contracts where appropriate.

Example capabilities:

- Power measurement
- Alarm reporting
- Communication monitoring
- Position feedback
- Runtime tracking
- Energy monitoring
- Maintenance tracking
- Temperature monitoring
- Pressure monitoring
- Flow monitoring
- Redundancy monitoring

Validate compatibility when composing these capabilities into native Ignition UDT structures.

---

# 9. UDT engineering engine

This is a primary product capability.

Implement:

- Native Ignition UDT JSON import
- UDT definition browsing
- UDT instance browsing
- UDT creation
- UDT cloning
- UDT inheritance
- Nested UDT support
- Parameter definitions
- Parameter substitution
- Parameter validation
- Tag member creation
- Tag folder creation
- Atomic tag configuration
- Memory tags
- OPC tags
- Expression tags
- Reference tags
- Derived tags where supported
- Dataset and document types where supported
- Alarm configuration
- History configuration
- Tag groups
- Engineering units
- Scaling configuration
- Security configuration
- Instance overrides
- Bulk instance creation
- Bulk parameter updates
- Bulk tag modifications
- Version comparison
- Dependency analysis
- Reference analysis
- Native Ignition export

Use verified Ignition documentation and known-good exports to establish the native resource format.

Investigate and validate appropriate native APIs, including:

- system.tag.configure
- system.tag.getConfiguration
- system.tag.browse
- system.tag.exportTags
- system.tag.importTags
- system.tag.readBlocking
- system.tag.writeBlocking

Do not assume all APIs are appropriate for every scope or Gateway role.

Production tag writes must not be enabled by default.

## Round-trip requirement

Import a known-good Ignition UDT, normalize it into the internal engineering model, export it, and verify that the exported result preserves its engineering behavior.

Preserve unknown native properties rather than silently dropping them.

Distinguish explicitly configured properties from inherited properties and default values.

Preserve instance overrides.

Support semantic comparison rather than relying exclusively on textual JSON comparison.

---

# 10. Equipment assimilation and equivalency engine

Before creating a new UDT, search the approved equipment library.

Compare incoming equipment against:

- Equipment family
- Equipment type
- Required points
- Optional points
- Data types
- Engineering units
- Scaling
- Communication protocol
- Alarm behavior
- State behavior
- Existing parameters
- Existing inheritance
- Faceplate compatibility
- Read/write capabilities
- Manufacturer mapping
- Graph model requirements

Return one of the following classifications:

1. Exact match
2. Compatible through parameterization
3. Compatible through manufacturer mapping
4. Compatible through an approved extension
5. Requires a new inherited definition
6. Requires a new equipment definition
7. Insufficient information

Display the reasons for the classification.

Do not use tag-name similarity alone as proof of equipment equivalency.

An AI similarity score is a recommendation, not engineering approval.

## Manufacturer mapping

Separate the canonical equipment contract from manufacturer-specific point mappings.

Support:

- OPC item paths
- Modbus register mappings
- Data types
- Byte order
- Word order
- Scaling
- Enumerations
- Boolean inversion
- Bit extraction
- Engineering units
- Read/write permissions
- Firmware compatibility
- Mapping provenance

Never invent manufacturer register addresses.

Unverified mappings must block production-ready export.

---

# 11. Visual UDT Studio

Build a complete graphical engineering environment.

The user should not need to edit JSON manually for normal operations.

Provide:

- Equipment library browser
- Search
- Filters
- Favorites
- Recently used equipment
- Drag-and-drop organization
- Hierarchical UDT tree
- Tag property editor
- Parameter editor
- Inheritance viewer
- Alarm editor
- History configuration editor
- Communication mapping editor
- Instance override editor
- Validation panel
- Code preview
- Native JSON preview
- Version comparison
- Undo and redo
- Autosave
- Import wizard
- Export wizard
- Bulk editing

Use a three-panel engineering workspace:

Left panel:

- Equipment library
- UDT hierarchy
- Project navigation

Center panel:

- Visual editing
- Equipment configuration
- Faceplate preview
- Topology canvas
- Simulation

Right panel:

- Selected object properties
- Parameters
- Bindings
- Validation
- Dependencies

Bottom panel:

- Errors
- Warnings
- Logs
- Generated code
- Test results

Every visual edit must update the actual engineering model.

Every generated output must be derived from the same model.

Do not maintain disconnected UI-only state that disagrees with the exported resource.

---

# 12. Perspective faceplate engine

Build a reusable faceplate system.

Faceplates should consume standardized equipment contracts rather than manufacturer-specific register names.

Support:

- Equipment overview
- Current operating state
- Communication health
- Data quality
- Measurements
- Alarm indicators
- Alarm details
- Historical trends
- Equipment metadata
- Maintenance information
- Design values
- Setpoint display
- Navigation
- Equipment relationships

Implement:

- Faceplate import
- Faceplate library
- Faceplate cloning
- Visual faceplate editor
- Component property editor
- Binding editor
- View parameter editor
- Equipment compatibility validation
- Live design preview using simulated data
- Native Perspective resource export
- Version comparison

Use existing approved Perspective resources wherever possible.

Preserve project dependencies, styles, scripts, resources and metadata required by the actual Ignition version.

A browser preview is not proof that a Perspective view will render identically inside Ignition.

Validate generated views in a real sandbox Gateway.

Monitoring-only faceplates are the default.

Command-capable faceplates require explicit authorization, approved interlocks and separate validation.

---

# 13. Industrial symbol library

Create reusable SVG-based industrial symbols.

Include:

- Breaker
- Transformer
- Generator
- UPS
- Battery
- Busbar
- Switchgear
- Transfer switch
- PDU
- Pump
- Valve
- Fan
- Motor
- Chiller
- Heat exchanger
- Sensor
- Communication device

Each symbol should support:

- Stable identifier
- Connection ports
- Orientation
- Rotation
- Label placement
- Equipment binding
- State-dependent styling
- Data quality indicators
- Alarm indicators
- Communication failure indicators
- Selection state

Support approved engineering color standards.

Do not assume green always means energized or red always means de-energized.

Color conventions must be configurable and validated against the customer's approved standards.

Provide non-color indicators for important states.

---

# 14. Electrical and mechanical topology

Implement a visual topology editor.

Support:

- Single-line diagrams
- Equipment connections
- Power sources
- Electrical distribution
- Bus sections
- Breakers
- Transfer switches
- Redundant power paths
- A-side and B-side equipment
- Mechanical flow paths
- Equipment groups
- Parent-child relationships
- Cross-area relationships
- Site hierarchy

Use a graph model with explicit nodes, ports and edges.

Separate visual layout from engineering connectivity.

Moving an equipment symbol on the canvas must not change its engineering connections.

Support:

- Drag and drop
- Snap to grid
- Orthogonal connections
- Automatic layout
- Zoom
- Pan
- Multi-selection
- Grouping
- Alignment
- Copy and paste
- Connection validation
- Dependency tracing
- Upstream equipment discovery
- Downstream equipment discovery
- Graph import
- Graph export

Prevent invalid connections using configurable engineering rules.

Do not automatically infer electrical connectivity solely from graphical proximity.

---

# 15. Equipment simulation engine

Create a completely isolated engineering simulation environment.

The simulation must not write to real equipment or production tags.

Support:

- Normal operating conditions
- Communication failure
- Bad data quality
- Stale data
- Equipment unavailable
- Equipment running
- Equipment stopped
- Alarm active
- Alarm cleared
- Breaker open
- Breaker closed
- Utility unavailable
- Generator available
- UPS battery operation
- UPS bypass
- Redundancy loss
- Simulated sensor changes

Use deterministic state machines.

Allow engineers to:

- Change simulated input values
- Trigger predefined scenarios
- Step through transitions
- Pause simulation
- Reset simulation
- Record test results
- Compare expected and actual behavior
- Preview faceplate changes
- Preview alarm behavior
- Inspect downstream dependencies

Simulation scenarios must have:

- Initial state
- Input events
- Expected transitions
- Expected outputs
- Validation assertions
- Test evidence

Do not represent simplified simulation as an approved electrical protection study, load-flow analysis or operational control system.

Actual transfer logic, energization behavior and interlocks must be provided and approved by qualified engineering personnel.

---

# 16. Central integration

Central must remain authoritative for the engineering data it owns.

Do not create a competing production source of truth.

Distinguish the enterprise Central equipment and graph services from the frontend Gateway role described in the existing deployment README.

Implement a Central adapter with explicit capabilities for:

- Authentication
- Equipment lookup
- Equipment definitions
- Equipment metadata
- Graph relationships
- Design values
- Approved setpoints
- Library versions
- Faceplate references
- Site configuration
- Change detection
- Synchronization status

Actual API endpoints, authentication mechanisms and payload formats must come from approved documentation.

Until those contracts are available:

- Implement an interface.
- Implement a clearly identified mock adapter.
- Create synthetic test fixtures.
- Document missing dependencies.
- Do not claim live integration is complete.

Support:

- Pagination
- Retry policies
- Request timeouts
- Rate limiting
- Schema validation
- Authentication expiration
- Error reporting
- Audit logging
- Read-only operation

Central write-back must remain disabled until explicitly approved.

---

# 17. Local cache and Edge synchronization

Implement a versioned local engineering cache.

Cache records should contain:

- Stable resource ID
- Resource type
- Source system
- Source version
- Schema version
- Content checksum
- Last successful synchronization
- Expiration policy
- Approval status
- Dependency references

Support:

- Initial synchronization
- Incremental synchronization
- Full refresh
- Offline operation
- Cache inspection
- Stale-data indicators
- Conflict detection
- Version comparison
- Integrity validation
- Recovery from interrupted synchronization
- Last-known-good snapshots

Do not silently overwrite local approved changes.

Use explicit conflict-resolution policies.

Support versioned Edge deployment packages containing only resources supported by the target Gateway.

Validate:

- Ignition version
- Edge edition
- Licensed modules
- Target capabilities
- Tag provider availability
- Required dependencies
- Package integrity

Do not assume every standard Gateway resource can be deployed to every Edge edition.

---

# 18. Site configuration and overrides

Expand the existing site manifest without breaking existing consumers.

Retain existing fields:

- building
- roles
- gateways
- database
- ports

Add versioned engineering configuration through linked manifests.

Support:

- Site metadata
- Building metadata
- Equipment inventory
- Gateway assignments
- Equipment parameters
- Manufacturer mappings
- Site-specific exceptions
- Graph relationships
- Library version assignments
- Deployment targets

Use a clear configuration precedence model:

1. Approved equipment defaults
2. Approved equipment variant
3. Approved manufacturer mapping
4. Approved site configuration
5. Approved instance overrides

Explicitly document how conflicts are resolved.

Every override must identify:

- Original value
- Override value
- Reason
- Scope
- Approval status
- Approver reference
- Effective version

Do not duplicate entire UDT definitions for minor site-specific differences.

Support comparing two buildings and generating a report of:

- Shared equipment
- Different equipment
- Different mappings
- Different parameters
- Different topology
- Different versions
- Approved exceptions
- Unresolved differences

---

# 19. Existing PowerShell improvements

## Test-SiteManifest.ps1

Implement:

- JSON Schema validation
- Explicit schema versions
- Valid port ranges
- Required role validation
- Role cardinality validation
- Duplicate host detection
- Duplicate Gateway name detection
- Hostname and IP validation
- Gateway-to-role cross-checks
- Strict production mode
- Configurable development mode
- Structured JSON output
- Consistent exit codes

Correct the broker validation so three array entries containing blank or duplicate values cannot pass as three valid broker hosts.

Preserve the existing naming conventions unless approved requirements change them.

## Set-IgnitionJvm.ps1

Implement:

- Atomic file replacement
- Versioned backups
- File encoding preservation
- Line ending preservation
- Duplicate JVM property detection
- Duplicate index detection
- Input validation
- Memory configuration validation
- Structured change reports
- Rollback
- Idempotency tests

Preserve the existing approved JVM flag and memory behavior unless the target standard changes.

Do not automatically restart production Gateways.

## Set-ScadaFirewallRules.ps1

Replace display-name-only existence checks with managed configuration reconciliation.

Compare:

- Direction
- Action
- Protocol
- Local port
- Remote addresses
- Enabled state
- Firewall profile
- Rule ownership

Support:

- Create
- Update
- No change
- Drift detected
- Conflict detected
- Approved rollback

Never delete or overwrite unrelated firewall rules.

Use stable managed rule identifiers.

Correct the hardcoded SQL port in the display name.

Preserve optional backend-to-database and broker-cluster behavior until infrastructure owners approve the final requirements.

## New-HiveMqClusterConfig.ps1

Implement:

- XML schema validation
- Port validation
- Unique cluster node validation
- Explicit node identity
- Deterministic XML output
- Configuration comparison
- Approved TLS configuration support
- Structured reporting
- Atomic file generation

Preserve localhost-only control-center binding unless explicitly approved otherwise.

Do not invent certificate paths or TLS policies.

The existing README identifies CMI as the owner of production MQTT configuration rollout.

This generator should remain a review and comparison tool unless ownership changes.

## New-HiveMqRbac.ps1

Implement:

- Secret reference support
- Integration with approved secret providers
- Least-privilege permission validation
- Topic filter validation
- Role conflict detection
- Secure output handling
- Restricted file permissions
- Redacted logging
- Version compatibility checks

Review the existing SHA-256 hashing format against the actual installed HiveMQ File RBAC extension.

Do not independently change the required password hashing format without confirming extension compatibility.

Avoid persistent plaintext password CSVs.

Do not duplicate Chef's existing password rotation responsibilities.

## Test-GatewayReachability.ps1

Implement:

- Structured health results
- Configurable HTTP and HTTPS checks
- TLS certificate validation
- Configurable timeouts
- Required and optional checks
- Application-level health checks where authorized
- Gateway role awareness
- MQTT health validation where authorized
- Database connectivity validation where authorized
- EAM connectivity validation where authorized
- Clear failure classifications

Distinguish:

- DNS failure
- TCP failure
- TLS failure
- Authentication failure
- Application failure
- Unavailable dependency
- Unverified capability

Do not treat an open TCP port as proof of operational readiness.

---

# 20. Unified CLI

Create a unified command-line interface.

Proposed commands:

```
dcstudio init
dcstudio validate
dcstudio inspect
dcstudio library list
dcstudio library import
dcstudio library compare
dcstudio equipment match
dcstudio equipment generate
dcstudio udt import
dcstudio udt export
dcstudio udt validate
dcstudio faceplate validate
dcstudio topology validate
dcstudio simulate
dcstudio central sync
dcstudio cache inspect
dcstudio site compare
dcstudio plan
dcstudio package
dcstudio verify
dcstudio report
```

Production apply and rollback commands must remain unavailable or explicitly gated until their implementation and authorization are validated.

All CLI commands must use the same backend engineering logic as the graphical interface.

Support:

- Human-readable output
- JSON output
- Consistent exit codes
- Structured logging
- Noninteractive operation
- Explicit environment selection
- Dry-run behavior
- CI/CD integration

---

# 21. API baseline

Implement versioned application APIs.

These are internal Studio API proposals, not existing Central or Ignition endpoints.

```
GET    /api/v1/health
GET    /api/v1/sites
GET    /api/v1/equipment
POST   /api/v1/equipment/import
POST   /api/v1/equipment/match
GET    /api/v1/udts
POST   /api/v1/udts/import
POST   /api/v1/udts/validate
POST   /api/v1/udts/generate
POST   /api/v1/udts/export
GET    /api/v1/faceplates
POST   /api/v1/faceplates/validate
POST   /api/v1/faceplates/export
GET    /api/v1/topologies
POST   /api/v1/topologies/validate
POST   /api/v1/simulations
GET    /api/v1/cache/status
POST   /api/v1/central/sync
POST   /api/v1/deployments/plan
POST   /api/v1/deployments/package
POST   /api/v1/deployments/verify
GET    /api/v1/reports
```

Implement:

- OpenAPI documentation
- Request validation
- Response validation
- Authentication where required
- Authorization
- Consistent error responses
- Correlation identifiers
- Audit logging
- Pagination
- Background job tracking for long-running operations

Never return success for an unimplemented operation.

---

# 22. User interface requirements

Build a professional industrial engineering application.

Primary navigation:

1. Dashboard
2. Projects
3. Sites
4. Equipment Library
5. UDT Studio
6. Tag Mapping
7. Faceplate Studio
8. Symbol Library
9. Topology
10. Simulation
11. Central Integration
12. Edge Packages
13. Validation
14. Deployment
15. Reports
16. Settings

Provide a global project and site selector.

Provide a clear environment indicator:

- Local
- Sandbox
- Development
- Staging
- Production

Production must be visually distinct and protected.

Every primary action must provide:

- Clear purpose
- Validation
- Progress
- Success or failure feedback
- Actionable error messages
- Relevant logs
- Recovery options

Support a guided beginner mode and an advanced engineering mode.

Beginner mode should provide sensible approved defaults.

Advanced mode should expose full supported configuration.

Do not hide critical engineering settings from validation.

Avoid excessive menus, unnecessary modal dialogs and complicated navigation.

---

# 23. Engineering wizard

Implement a guided workflow for creating or assimilating equipment.

Step 1: Select site and area.

Step 2: Import or select equipment.

Step 3: Search approved library.

Step 4: Review matching equipment definitions.

Step 5: Select manufacturer mapping.

Step 6: Configure required parameters.

Step 7: Resolve missing points.

Step 8: Assign graph relationships.

Step 9: Preview faceplate.

Step 10: Run simulation scenarios.

Step 11: Validate all resources.

Step 12: Review generated changes.

Step 13: Export native Ignition artifacts.

Step 14: Produce engineering evidence.

The user should be able to complete this workflow without writing code.

---

# 24. Deployment planning engine

Implement a read-only deployment planning engine before implementing production deployment.

Support:

- Current-state inspection
- Desired-state calculation
- Semantic configuration comparison
- Dependency resolution
- Change classification
- Risk classification
- Approval requirements
- Deployment order
- Verification requirements
- Rollback prerequisites

Classify changes as:

- Create
- Update
- Preserve
- Remove proposed
- Conflict
- Blocked
- Unverified

Never automatically remove existing resources.

Generate a plan containing:

- Plan ID
- Site
- Target
- Current version
- Desired version
- Proposed changes
- Required approvals
- Warnings
- Blocking errors
- Expected verification
- Rollback requirements
- Content checksum

Bind any future apply operation to the exact approved plan.

Recheck current state before applying to detect drift.

---

# 25. Native export and deployment packages

Support generating:

- UDT definitions
- UDT instances
- Tag configuration
- Perspective resources
- Equipment mappings
- Alarm configuration
- Graph relationships
- Site manifests
- Approved Gateway configuration overlays
- Deployment manifests
- Validation reports
- Commissioning reports

Each package must contain:

- Package ID
- Version
- Target compatibility
- Resource inventory
- Dependency inventory
- Checksums
- Creation timestamp
- Source revision
- Approval status
- Validation results
- Known limitations
- Installation instructions
- Rollback instructions

Export packages must not contain plaintext secrets.

Do not generate fake `.gwbk` files or proprietary resource formats without verified specifications and supported generation mechanisms.

Use supported native Ignition import and export workflows.

---

# 26. Validation engine

Implement multiple validation layers.

## Structural validation

- JSON Schema
- Required fields
- Data types
- Valid identifiers
- Supported schema versions

## Referential validation

- Existing parent definitions
- Existing equipment references
- Existing faceplate references
- Existing graph references
- Valid tag references

## Semantic validation

- Engineering units
- Data types
- Parameter compatibility
- Inheritance compatibility
- Alarm configuration
- Mapping compatibility
- Read/write permissions

## Platform validation

- Ignition version
- Module availability
- Gateway capabilities
- Edge compatibility
- Native resource format

## Deployment validation

- Target availability
- Package integrity
- Approved version
- Required dependencies
- Required approvals
- Rollback prerequisites

Use consistent severity levels:

- Information
- Warning
- Error
- Blocking error

A blocking error must prevent production-ready export.

Warnings must not be silently ignored.

---

# 27. Automated testing

Every implemented feature must include tests.

Implement:

- Unit tests
- Integration tests
- Regression tests
- Contract tests
- Schema tests
- Golden-file tests
- Property-based tests where appropriate
- API tests
- Browser tests
- PowerShell tests
- Native Ignition sandbox tests

Minimum engineering scenarios:

1. Import a known-good UDT.
2. Export it without losing required configuration.
3. Preserve inherited properties.
4. Preserve instance overrides.
5. Reject circular inheritance.
6. Reject invalid parameter types.
7. Detect missing mappings.
8. Detect incompatible equipment.
9. Reuse an existing equipment definition.
10. Generate multiple equipment instances.
11. Validate faceplate references.
12. Detect invalid topology connections.
13. Simulate communication failure.
14. Simulate stale data.
15. Recover from interrupted cache synchronization.
16. Detect conflicting site overrides.
17. Reject unsupported Edge resources.
18. Generate a deterministic deployment package.
19. Detect package modification.
20. Detect configuration drift.
21. Verify PowerShell idempotency.
22. Prevent unauthorized production operations.
23. Confirm secrets do not appear in logs.
24. Confirm failed validation blocks release.
25. Confirm a complete workflow from equipment import to native export.

Measure test coverage, but prioritize meaningful engineering behavior over artificial coverage targets.

Do not weaken tests simply to make the build pass.

---

# 28. Performance and scalability

Design for large data center engineering projects.

Initial proposed synthetic benchmark targets:

- 10,000 equipment instances
- 1,000 reusable equipment definitions
- 100,000 tag members
- Hundreds of reusable faceplates
- Multiple site configurations
- Large topology graphs

These are test targets, not guaranteed production capacities.

Implement:

- Paginated equipment tables
- Virtualized lists
- Indexed searches
- Incremental validation
- Dependency caching
- Background processing
- Efficient serialization
- Batch imports
- Batch exports
- Progress reporting
- Cancellation
- Memory profiling

Avoid loading the entire enterprise equipment library into the browser at once.

Benchmark actual performance and report results.

---

# 29. Security and enterprise ownership

Respect existing infrastructure ownership.

The existing README identifies:

- CMI ownership of SQL installation and MQTT package configuration.
- Chef ownership of TLS, service accounts, secrets and password rotation.
- Site integrator ownership of device connections, UDTs, tag paths and site-specific transmitter configuration.
- EAM and Gateway certificate approval as explicit trust decisions.

Do not duplicate these responsibilities without approval.

Implement:

- Least privilege
- Role-based authorization
- Read-only defaults
- Secrets references
- Audit logging
- Environment isolation
- Secure configuration storage
- Dependency scanning
- Input validation
- Output sanitization
- Protected deployment operations

Prevent:

- Accidental production writes
- Plaintext secret exposure
- Unauthorized configuration changes
- Arbitrary command execution through user inputs
- Unsafe file extraction
- Path traversal
- Unrestricted Gateway requests
- Silent permission escalation

Do not send proprietary customer data to external AI services without authorization.

The completed application must not require an external AI service for deterministic generation, validation or export.

---

# 30. Open engineering decisions

Preserve the unresolved decisions identified in the current README.

Do not silently resolve:

- Database authentication method
- SQL permissions
- Sparkplug B topic filters
- History property filtering
- Backend transmitter scope
- MQTT TLS requirements
- Gateway web port changes
- HiveMQ control-center exposure
- API key ownership
- Active Directory role mapping
- Golden Gateway backup ownership
- Redundancy firewall requirements
- Comtrade collection workflow
- Central API contracts
- Edge deployment capabilities

Create a decision register.

Each unresolved decision must identify:

- Owner
- Required information
- Affected functionality
- Current safe behavior
- Blocking status

Do not implement guessed production behavior.

---

# 31. Implementation sequence

## Phase 0: Repository baseline

- Inspect repository.
- Create Git checkpoint.
- Establish permanent instructions.
- Document existing behavior.
- Create regression fixtures.
- Establish automated testing.
- Produce dependency map.

## Phase 1: Infrastructure hardening

- Improve manifest validation.
- Correct firewall drift handling.
- Improve JVM configuration safety.
- Improve HiveMQ generation validation.
- Improve RBAC secret handling.
- Improve health checks.
- Implement unified CLI.

## Phase 2: Engineering core

- Create canonical models.
- Create equipment contracts.
- Create equipment library.
- Implement UDT import.
- Implement UDT export.
- Implement inheritance validation.
- Implement parameter resolution.
- Implement equipment matching.

## Phase 3: Functional Studio MVP

- Build project workspace.
- Build equipment browser.
- Build UDT tree.
- Build property editor.
- Build parameter editor.
- Build mapping editor.
- Build validation panel.
- Build native export workflow.

## Phase 4: Visualization

- Build symbol library.
- Build faceplate import.
- Build faceplate editor.
- Build faceplate preview.
- Build topology editor.
- Validate native Perspective exports.

## Phase 5: Simulation

- Implement deterministic state machines.
- Implement synthetic tag values.
- Implement equipment scenarios.
- Implement faceplate behavior testing.
- Implement topology behavior testing.
- Generate simulation evidence.

## Phase 6: Central and Edge

- Implement approved Central adapter.
- Implement graph model integration.
- Implement local cache.
- Implement synchronization.
- Implement conflict handling.
- Implement Edge compatibility validation.
- Implement versioned packaging.

## Phase 7: Enterprise deployment

- Implement read-only deployment planning.
- Implement approval workflows.
- Implement controlled deployment adapters.
- Implement verification.
- Implement rollback.
- Implement audit reports.

## Phase 8: Engineering pilot

- Select an approved equipment family.
- Select a sandbox Gateway.
- Import real approved equipment resources.
- Complete end-to-end validation.
- Measure engineering time.
- Document limitations.
- Resolve pilot defects.

Do not begin broad enterprise rollout until the pilot demonstrates successful native Ignition compatibility.

---

# 32. First vertical-slice acceptance test

Prioritize a complete working vertical slice over dozens of partially implemented features.

Use a synthetic UPS equipment family initially unless an approved real equipment fixture is available.

Demonstrate:

1. Import an existing UDT definition.
2. Inspect its inheritance and parameters.
3. Convert it into the internal equipment model.
4. Find compatible existing equipment.
5. Configure a manufacturer mapping.
6. Generate a new equipment instance.
7. Assign it to a site.
8. Preview a compatible faceplate.
9. Simulate operating measurements.
10. Simulate communication failure.
11. Validate all resources.
12. Export native Ignition artifacts.
13. Import into an authorized Ignition 8.3.6 sandbox.
14. Verify tag behavior.
15. Verify Perspective behavior.
16. Reimport and compare the generated resources.
17. Produce a validation report.

If no sandbox Gateway is available, mark steps requiring it as blocked rather than passed.

This workflow is the first meaningful product milestone.

---

# 33. Definition of done

A feature is not complete because a button, menu, screen or API route exists.

A feature is complete only when:

- The underlying functionality works.
- The graphical interface is connected to real functionality.
- Input validation works.
- Error handling works.
- Automated tests pass.
- Existing functionality remains intact.
- Documentation is updated.
- Security requirements are satisfied.
- Native compatibility is verified where applicable.
- Known limitations are documented.
- The workflow is independently reproducible.

No fake data outside explicitly labeled demonstration environments.

No placeholder buttons presented as functional.

No simulated integration presented as live integration.

No fabricated APIs.

No fabricated test results.

No unverified equipment behavior presented as approved engineering.

---

# 34. Product success metrics

Implement measurement for:

- Equipment reuse rate
- UDT reuse rate
- Faceplate reuse rate
- Engineering time per equipment instance
- Engineering time per site
- Manual configuration steps
- Validation failure rate
- Mapping completeness
- Configuration drift
- Deployment success
- Defect escape rate
- Commissioning readiness

Establish actual baselines before claiming savings.

Proposed long-term objectives:

- Significantly reduce repeated UDT engineering.
- Significantly reduce faceplate recreation.
- Reduce manual configuration.
- Increase cross-site consistency.
- Increase automated validation.
- Improve traceability.
- Reduce commissioning defects.

Do not fabricate business results.

---

# 35. Immediate execution directive

Begin implementation now.

First:

1. Audit the existing repository.
2. Create permanent AGENTS.md instructions.
3. Establish the architecture.
4. Create a prioritized implementation backlog.
5. Establish the test framework.
6. Preserve and harden existing PowerShell functionality.
7. Create the canonical equipment data model.
8. Implement the first functional UDT import/export workflow.
9. Build a simple but fully functional visual equipment editor.
10. Demonstrate the first complete vertical slice.

Use parallel agents where safe.

Work in small, independently testable increments.

Maintain a working application throughout development.

At the end of each implementation increment, report:

- Files changed
- Functionality implemented
- Tests executed
- Test results
- Remaining defects
- Blocking dependencies
- Security concerns
- Next implementation priority

Do not spend the entire development session producing plans.

After the initial architecture and safety baseline are established, implement working code.

The objective is a maintainable, production-capable Data Center Engineering Studio that makes engineering significantly easier for controls engineers while preserving the integrity of native Ignition deployments.
