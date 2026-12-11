# Forge: initial assessment

The answer to section 57 of [PRODUCT_VISION.md](PRODUCT_VISION.md), written on 11 December 2026 against commit `a4040c9`, before any Forge implementation. Status per requirement is kept in [IMPLEMENTATION_TRACKER.md](IMPLEMENTATION_TRACKER.md); this page explains the reasoning behind it.

**Regression baseline:** `python -m unittest discover -s tests` passes 289 tests in about 19 seconds, with no gateway and no Docker. The last live sandbox results are the ones recorded in CLAUDE.md (7 and 9 December 2026). Nothing in this assessment was rerun against the sandbox.

Effort is given as S (a day or less of focused work), M (a few days), L (a week or more). These are rough relative sizes, not measured estimates.

---

## 1. Current capability assessment

The application is one Python standard-library server (`dcstudio/server.py`, 74 HTTP routes) with five plain HTML pages, about 10,500 lines of Python in 38 modules, and 289 unit tests. It runs locally in Docker beside a private Ignition 8.3.6 sandbox and three read-only simulators.

| Area | What exists | Where |
|---|---|---|
| UDT engineering | Import (tag export, `.gwbk`, sandbox pull, Sparkplug B birth, OCR register map, SNMP MIB), editor with inheritance, nested UDTs, parameters, child UDTs, undo/redo, autosave, Ctrl+K, native JSON export keeping unknown fields | `ignition.py`, `workspace.py`, `static/index.html`, `js/studio.js` |
| Validation | Ignition 8.3 rules and six release rules, four severities, plain-English help per code | `validation.py`, `js/help-text.js` |
| Discovery and reuse | Equipment matching with seven classifications and reasons (a name is never evidence); reuse suggestions; impact of a UDT change | `match.py`, `evidence.reuse_suggestions`, `evidence.impact` |
| Source provenance | Every address records its source document and a named sign-off | `addresses.py`, `js/addresses.js` |
| Standards and instances | Alarm and history standards per class; instances from a spreadsheet, checked in the sandbox | `standards.py`, `bulk.py` |
| Graph | Graph page: authoring, CSV/JSON/Excel import, OCR of one-line drawings, compare, candidate instances from explicit `udtType` | `graph.py`, `graph_ocr.py`, `graph_table.py`, `static/graph.html` |
| Simulation and test | Modbus, BACnet and OPC UA simulators; address proof; Modbus fault checks; Test bench runs every check per UDT with history | `sim.py`, `testbench.py`, `static/test.html` |
| Verify & build and evidence | Five local states (Not verified, Validation failed, Review required, Locally verified, Ready for QA); evidence package with checksums, JUnit XML, summary, regression against the previous build; baseline snapshots | `build.py`, `evidence.py` |
| Release and review | Clean release, points list, compare, alarms, parent types on an export or backup; `udt-review` pull-request check; pull request template | `release.py`, `review.py`, `.github/` |
| Faceplates | One read-only Perspective view per class, sandbox proof | `perspective.py`, `faceplate.py` |
| Diff, drift, git | Semantic diff, drift against a gateway, local commit (never pushes) | `diff.py`, `drift.py`, `repo.py` |
| Approvals | A named person approves or revokes an equipment definition | `approvals.py` |
| Central and deployment | Read-only adapter shape and labeled mock, versioned cache, read-only deployment plans, package build and verify | `central.py`, `cache.py`, `plan.py`, `package.py` |
| Gateways | Sandbox; Dev and QA as named gateways, off until each has its own key | `gateway.py`, `gateways.py` |
| Learning | Learn page: 19 lessons, quizzes, glossary, guided tours | `static/learn.html`, `js/lessons.js`, `js/tour.js` |

Not exercised independently: the Learn page and release checks were not rerun on the sandbox; `udt-review` has not run on GitHub; Dev and QA have no key; no real customer release file has been through the release checks.

## 2. Rebranding inventory

Found with `git grep -i -E "udt[ _-]?studio"` (product name) and `git grep -w -i studio` (the word on its own).

**The product name "UDT Studio": 43 occurrences in 19 files.**

| Kind | Files |
|---|---|
| Page titles and headers | `static/index.html` (3), `graph.html`, `learn.html`, `release.html`, `test.html` (2 each) |
| Generated output | `perspective.py` (faceplate note, Perspective project title), `evidence.py` (JUnit `testsuite name="udt-studio"`) |
| Docker and scripts | `compose.yaml` (header, default git author name), `Dockerfile`, `start.ps1` (help text, startup message) |
| GitHub | `.github/pull_request_template.md` (2) |
| Docs | `README.md` (10), `docs/UDT Studio.md` (3, the historical directive), `docs/DEVELOPER.md`, `ARCHITECTURE.md` (2 each), `CLAUDE.md`, `AGENTS.md`, `docs/PILOT.md` |
| Tests | `tests/test_editor.py` asserts the page contains `UDT Studio` |

**The word "studio" on its own: about 400 occurrences**, mostly prose ("the studio checks..."): `README.md` 82, `js/lessons.js` 51, `docs/DEVELOPER.md` 30, `docs/UDT Studio.md` 16, `docs/REQUIREMENTS.md` 14, `start.ps1` 9, `js/learn.js` 9, `index.html` 9, `docs/adr/0001-studio-folder.md` 8, `compose.yaml` 8, and smaller counts elsewhere. Each needs reading: "the studio" becomes "Forge", but "Studio faceplates" in a sandbox project name, ADR history and quoted UI labels need case-by-case decisions.

**Technical identifiers, not product text:**

| Identifier | Count | Used by |
|---|---|---|
| Python package `dcstudio` | 402 in 94 files | every import, `python -m dcstudio.cli`, `python -m dcstudio.server`, CI, docs |
| Environment `DCSTUDIO_*` | 19 in 9 files | compose, server, gateways |
| Compose project `dcstudio-sandbox` | 16 in 8 files | container names, the network `dcstudio-sandbox_default`, **the volume `dcstudio-sandbox_gw-data`** |
| Images | `dcstudio-studio`, `dcstudio-ocr`, `dcstudio-sandbox-sim-*` | compose, docs |
| Sandbox Perspective project | `StudioFaceplates` | faceplates already imported in the sandbox |
| Default commit identity | `UDT Studio <studio@localhost>` | compose |

Terms that stay: UDT, UDT Editor, UDT Library, UDT validation, UDT JSON, Ignition UDT definitions, the `udt-review` check (it reviews UDTs, not the product), `library/udts/`.

## 3. Proposed Forge branding

- **Logo.** Decided on 11 December 2026: keep the existing round icon (`static/logo.png`). No new logo, mark or favicon; only the name, wordmark and colors change.
- **Tokens.** Add the directive's colors to `static/css/theme.css` as `--forge-*` variables. Check contrast: orange `#E68A3A` on white is about 2.6:1, below the 4.5:1 needed for text, so use it for fills, borders and focus rings and a darker orange (about `#A85A1E`) for orange text on light backgrounds. Status colors stay separate from orange.
- **Header.** `FORGE` with `ENGINEERING WORKBENCH` under it on every page, from one shared header script instead of five copies of the markup.
- **Reports.** Evidence `summary.md`, the review summary and the faceplate note say "Generated by Forge — Engineering Workbench".

## 4. Technical identifier migration assessment

| Identifier | Rename now? | Why |
|---|---|---|
| Docker volume `dcstudio-sandbox_gw-data` | **No** | It holds the sandbox gateway, its API key and imported projects. A new compose project name would start an empty volume and look like data loss. |
| Compose project, container, network names | No (Phase 0) | Tied to the volume name and to `Reset-SandboxTags.ps1` and `Install-PackageFiles.ps1`, which refuse any container but the sandbox's. |
| Python package `dcstudio` | No (Phase 0) | 402 references, every command line in docs and CI. Rename later with a `forge` package and a `dcstudio` shim if the repository is renamed. |
| `DCSTUDIO_*` variables | Add `FORGE_*` names, keep `DCSTUDIO_*` as fallback | Cheap, and existing `.env` files keep working. |
| Image names | Rename in Phase 0 is safe | Images are rebuilt; old images can be removed by a person. |
| Perspective project `StudioFaceplates` | No | Renaming creates a second project in the sandbox. The title changes; the id stays. |
| JUnit suite `udt-studio` | Change to `forge` for new builds | Old evidence keeps its name; nothing parses it. |
| API routes `/api/v1/...` | No change needed | They carry no product name. |
| Work folders `work/` | No change | Existing saves, builds, test bench results and imports stay where they are. |

## 5. Backward compatibility strategy

1. Keep every path under `work/` and every persisted format; add a format version to anything new (work packages, handoff manifest, delivery receipts).
2. Read new `FORGE_*` variables first and fall back to `DCSTUDIO_*`, with a log line saying which was used.
3. Keep the compose project name, so containers, network and volume stay the same; `docs/MIGRATION.md` records this and the later steps for a repository rename.
4. Keep `python -m dcstudio.cli` working forever, even after a package rename.
5. A migration test checks that a workspace, an evidence folder and a test bench store written by the current code still load.

## 6. Existing capabilities that satisfy the directive

Native round-trip of unknown Ignition fields (§20); equipment matching that never uses names as evidence (§15); address provenance and named sign-off (§18, §43); four-level severities and plain-English validation (§8, §44); semantic diff and drift (§19, partial); Modbus/BACnet/OPC UA simulation with fault checks (§23); explicit test states where skipped is never passed (§23); evidence package with checksums, JUnit and regression (§25, §29, partial); release checks and `udt-review` (§23, §39); loopback-only exposure, Host-header guard, gateway destination validation, no secrets in git (§43); local-only operation (§12, §44 Principle 15); learning resources (§7).

## 7. Partially satisfied

| Directive | What exists | What is missing |
|---|---|---|
| §19 Reconcile | Two-way compare (release, diff, drift), points list against a UDT | Three-way view (approved source, proposed, actual target), configured source precedence, byte/word order and scaling checks |
| §21 Impact | `evidence.impact` (parents, children, nesting within the open document) | Instances, faceplates, graph nodes, evidence, other work packages; verified vs potential vs unknown coverage |
| §23 Test runner | Test bench (per UDT, per check, history) and Verify & build | Change-aware selection, one runner across UDT, release and graph checks, cancel, rerun failed |
| §24 Verification levels | L1 (validation), L2 (simulator), L3 (points list, release compare), L4 (sandbox read-back) all exist | Levels recorded per artifact or point; L5 blocked on Dev/QA keys; L6 is outside Forge |
| §25 Regression and stale evidence | `regress()` against the previous build; snapshots with checksums | Evidence marked stale when its inputs change |
| §28 Readiness | Five local states from Verify & build | Work-package readiness built from requirements, tests, approvals and exceptions; separate delivery state |
| §29/30 Handoff | Evidence zip: summary, JUnit, checks, checksums | Requirements, traceability matrix, PR description, QA checklist, rollback notes, manifest schema |
| §39 GitHub | Branch and commit in evidence, commit from Changes, `udt-review`, PR template | PR description from a work package, dirty-tree check before delivery |
| §41 Search | Ctrl+K over UDTs and members; Evidence search | Work packages, documents, graph nodes, test results, receipts |
| §42 System health | Test bench shows sandbox, trial and simulators; `/api/v1/gateways` | One page, Docker and storage checks, a redacted diagnostics zip |
| §40 Central/Dev/QA | Read-only Central mock and cache; Dev/QA named gateways, off | Live Central (no contract); Dev/QA keys |

## 8. Missing

Forge Work Packages (§10); requirement completeness assessment (§16); acceptance criteria and traceability (§17); Exception Center (§27); Complete & Deliver and the handoff structure (§31, §32); delivery receipts and retry (§37, §38); ClickUp anything (§13, §14, §34, §35); artifact hosting (§36); engineering templates (§46); the workstation shell: left navigation, context panel, status bar, environment selector (§7); Command Center home (§9); document revision impact (§18); local workflow metrics (§51); browser-level end-to-end tests (§49).

## 9. Proposed changes to existing modules

- `evidence.py`: grow `write_evidence` and `export_zip` into the handoff package (§30) instead of a second packager; add a manifest schema version and an input-checksum record for stale detection.
- `build.py` / `evidence.local_state`: keep the five states; work-package readiness builds on them rather than replacing them.
- `testbench.py`: becomes the one test runner; add change-aware selection and "rerun failed".
- `release.py`, `review.py`: produce findings in the shared exception shape.
- `server.py`: split routes for new features into small modules it imports, so it does not grow past 1,200 lines.
- `static/js/common.js`: the shared shell (header, navigation, status bar, environment badge) used by every page.
- `gateways.py`: becomes the gateway half of Forge Connect.

## 10. Proposed new modules, and why

| Module | Why it cannot live in an existing one |
|---|---|
| `workpackage.py` | The shared context (§10) is new state with its own versioned file format, revisions and migrations |
| `exceptions.py` | Collects findings from validation, tests, release checks, addresses and evidence into one list; owns human-approved exception records |
| `deliver.py` | Readiness check, handoff generation, local export, receipts, retry and duplicate prevention (§31–§38) |
| `connect.py` | One status model (configured, reachable, authenticated, authorized, read-only, write-enabled, unavailable, unsupported, mock) over gateways, git, GitHub and ClickUp |
| `clickup.py` (Phase 2) | ClickUp API client, isolated so it can be off, mocked or read-only |
| `static/home.html`, `js/shell.js`, `js/workpackage.js`, `js/deliver.js` | Command Center, shell, work package panel, Complete & Deliver dialog |

No new framework, database or service: work packages are JSON files under `work/packages/`, like the other stores.

## 11. Proposed UI and navigation

Keep the five pages, wrap them in one shell instead of rewriting into a single-page app:

- **Header:** FORGE mark, global search (Ctrl+K, extended), active work package selector, environment badge (Sandbox / Dev / QA, always visible, colored and labeled), health dot, menu.
- **Left navigation:** Home, My Work; Discover (Equipment, UDT Library, Documents); Engineer (UDT Editor, Instances, Graph Models, Faceplates); Verify (Reconcile, Test bench, Impact, Release checks); Deliver (Review, Evidence, GitHub, ClickUp, QA Handoff). Each entry opens an existing page or tab; entries with nothing behind them are not shown.
- **Right context panel:** the active work package's readiness, blockers and next action, collapsible.
- **Status bar:** environment, gateway state, git branch and dirty state, ClickUp state (shown as "not configured" until it is), jobs, version. A system never checked shows "not checked", never green.
- **Home:** the Command Center (§9) with real data only: my work packages, exceptions, recent builds and deliveries.

## 12. Shared engineering context architecture

One active work package id, held by the server (like the workspace) and shown in the header. Every tool that produces a result (Verify & build, Test bench, release checks, review, graph validation, address sign-off) records it against the active package, by reference to the existing stores (`work/builds/`, `work/testbench/`, evidence folders). The package does not copy the UDTs; it records the source file, its checksum and the baseline snapshot id. Readiness and the exception list are computed from those records each time, so they cannot drift from the facts.

## 13. Persistent work package data model

`work/packages/<id>/package.json`, format `forge-work-package/1`, one file per revision in `revisions/` so revisions can be compared:

```json
{
  "format": "forge-work-package/1",
  "id": "FWP-20261211-001",
  "title": "", "requirement": "",
  "clickup": {"taskId": null, "url": null, "importedAt": null, "importedRevision": null},
  "context": {"project": null, "site": null, "equipmentClass": null, "manufacturer": null, "model": null, "revision": null},
  "developer": null,
  "sources": [{"name": "", "sha256": "", "kind": "register-map", "revision": null, "verified": false}],
  "acceptanceCriteria": [],
  "udts": {"baselineSnapshot": null, "types": []},
  "results": [{"kind": "build|testbench|release|review|graph", "ref": "", "at": "", "inputs": {"sha256": ""}}],
  "exceptions": [], "approvals": [], "questions": [],
  "git": {"branch": null, "commits": [], "pullRequest": null},
  "delivery": {"state": "not packaged", "receipts": []},
  "history": []
}
```

Unknown values stay `null`. Import, export, clone, archive and transfer are file operations on this folder.

## 14. Acceptance criteria traceability model

Each criterion: `id`, `text` (verbatim), `source` (ClickUp task and revision, or a document reference), `artifacts` (UDT ids, members, graph nodes), `verification` (a list of result refs and the check id that covers it), `manual` (true when a person must verify), `status` (not started, covered, verified, failed, blocked, manual pending), `exceptions`. A criterion is never marked verified because a UDT exists or a generic test passed: a person links it to the checks that cover it, and the status follows those checks' results. The matrix is generated as CSV and Markdown into the handoff.

## 15. Integration architecture (Forge Connect)

`connect.py` exposes one status record per integration with the states from §12 of the directive, and a capability list (read, write, mock). Today: sandbox (ready), Dev and QA (no token), git (local, never pushes), GitHub (none: the studio does not call the GitHub API), Central (mock), ClickUp (none). Every integration is off until configured, and the core works without any of them.

## 16. ClickUp integration assessment

The detailed proposal, from the PO's and the customer's side, is [CLICKUP.md](CLICKUP.md) (11 December 2026). It adds a first path that needs no new network access from Forge: Forge writes the delivery, and a person or the ClickUp connector posts it after a preview.

- **Technically:** ClickUp's public REST API (v2) covers task read, comments, attachments, custom fields and status, with a personal token or OAuth. Exact endpoints, limits and field shapes will be read from ClickUp's own documentation when it is built, not from memory.
- **Boundary change:** today the studio makes no network call except to gateways. A ClickUp client calls `api.clickup.com` over the internet. That needs your explicit approval and, for writes, your organization's: comments and status changes are visible to everyone on the task, possibly including customer guests (§43).
- **Credentials:** a token in `sandbox/secrets/` (or a new `secrets/`), never in git, evidence or diagnostics.
- **Order:** read-only import first (task URL → work package), behind a mock for tests; writes (comment, attachment, field, status) only after the preview and receipt machinery exists and is tested.
- **Blocked on:** approval to call ClickUp from this PC; a token; which list, statuses and custom fields the team uses (discovered through the API, never hard-coded).

## 17. GitHub integration assessment

- Exists: local branch and commit in evidence, commit from Changes, `udt-review` and the PR template, CI.
- Next without new access: PR description generated from a work package (Markdown to copy), dirty-tree and revision checks before delivery.
- Creating a draft PR from Forge needs the GitHub API and a token with repository write scope: a boundary change like ClickUp, and a GHE-specific base URL later.
- Still to do: a first real `udt-review` run with a valid and an invalid test PR, and its `paths` filter checked against required-check settings (§39 warns about checks that stay pending; a required check that never runs on a non-JSON PR will block merges, so the filter must go or the check must not be required).

## 18. Complete & Deliver design

One dialog, one server call per step, each step's result recorded:

1. **Check:** compute readiness from the work package (requirements, criteria, last results and their input checksums, exceptions, approvals, git state). Show pass, fail or blocked per line, from real results only.
2. **Package:** build the handoff folder (§30 structure, only applicable parts) from existing evidence, write `manifest.json` with every file's SHA-256 and the package schema version, zip it, verify the zip against the manifest.
3. **Preview:** show the zip contents, the PR description, the QA checklist and, when ClickUp is configured, the exact comment, field changes and status change.
4. **Deliver:** one confirmation for the selected actions. Local export always works. External actions run in a fixed order (attach, comment, fields, status last) and each records its result before the next starts.
5. **Receipt:** written beside the zip, never inside it, so the zip's checksum stays fixed.

A blocked package can be exported locally, labeled DRAFT or BLOCKED in its name, manifest and summary, and cannot be published as QA-ready.

## 19. Delivery state and receipt model

`work/packages/<id>/deliveries/<delivery-id>.json`, format `forge-delivery-receipt/1`: delivery id, package revision, zip name, size and SHA-256, and one entry per operation: `{"op": "clickup.attach", "key": "<task>|<revision>|<sha256>|attach", "state": "pending|succeeded|failed|uncertain", "remoteId": null, "at": "", "error": null, "attempts": []}`. The key is the duplicate guard: an operation that succeeded is never repeated; an uncertain one is reconciled (look for the attachment or comment on the task) before any retry. Delivery state of the package is derived from its receipts: not packaged, package generated, delivery pending, in progress, partially delivered, delivered, failed, superseded (a newer revision exists).

## 20. Security considerations

- New outbound destinations (ClickUp, GitHub API, artifact stores) each need explicit approval and their own allow-listed host, like `gateway.allowed_host` and `gateways.py`.
- Tokens only in ignored secret files; redaction tests for the diagnostics zip, the handoff zip and receipts.
- Imported documents and ClickUp text are data, never instructions (relevant if AI assistance is added).
- Nothing approves itself: approvals stay named-person actions; a local name is attribution, not authentication (§43).
- Shared gateways: no restarts, trial resets, security changes or provider wipes (already in AGENTS.md).
- Customer visibility: a ClickUp comment or field may be visible to guests; the preview says so.

## 21. External dependencies

ClickUp API access and token; GitHub (and later GHE) API token for PR creation; Dev and QA API keys; a Central API contract; an approved artifact store; the original Forge logo; a browser-automation tool for end-to-end tests (none in the standard library).

## 22. Known blockers

| Blocker | Blocks | Who |
|---|---|---|
| Approval for Forge to call ClickUp, and a token | Phase 2 entirely | You, then your organization's policy |
| GitHub API token and approval to create PRs | Draft PR creation (generated PR text does not need it) | You |
| Dev and QA API keys | L5 verification, Dev/QA reconcile | Gateway owners |
| Central API contract | Live Central (§40) | Central owners |
| Browser test tool choice | Automated end-to-end tests | You (it adds a dependency outside the standard library) |
| Repository home (GHE, name `forge`) | Repository rename | You and the organization |

## 23. Implementation sequence

1. **Phase 0:** brand assets and shell header; user-facing rename; `FORGE_*` variables with fallback; `docs/MIGRATION.md`, `BRAND_GUIDELINES.md`; tests updated; documentation corrected.
2. **Phase 1a:** work package model, store and API; header selector; results recorded against the active package.
3. **Phase 1b:** exceptions and readiness computed from it; context panel; Command Center.
4. **Phase 1c:** acceptance criteria and traceability; requirement completeness checklist; clarification request text.
5. **Phase 1d:** handoff package, Complete & Deliver (local), receipts.
6. **Phase 2:** ClickUp read (import), then writes with preview, receipts and retry, after approval.
7. **Phases 3–5:** as in the directive, ordered by what the pilot shows is most used.

## 24. Acceptance criteria per phase

| Phase | Done when |
|---|---|
| 0 | No user-facing "UDT Studio" left except documented history; the five pages show the Forge header; all tests pass; `.\start.ps1` starts and stops the same containers and volume; an existing `.env` with only `DCSTUDIO_*` still works; `docs/MIGRATION.md` lists every kept legacy identifier |
| 1 | A work package can be created, saved, reopened, cloned, exported and imported; Verify & build and the Test bench record results against it; readiness and exceptions come only from recorded results; a local handoff zip passes its own manifest check; a blocked package exports only as BLOCKED; a receipt is written; Scenarios G, H and L pass as tests |
| 2 | Scenarios B, I, J, K and M pass against a mocked ClickUp, and once against a real test task with your approval; no duplicate attachment or comment in the retry tests |

## 25. Regression testing strategy

Keep every test green after every increment (289 at the assessment, 303 on 11 December 2026); add tests in the same file pattern for each new module; a migration test that loads today's workspace, evidence and test bench store; mocked ClickUp and GitHub clients with failure injection (invalid token, 403, 429, timeout after the server accepted the write); sandbox runs only when a change touches gateway code, and recorded as such.

## 26. Opportunities to simplify

- Five pages repeat the same header markup: one shell script.
- Three readiness notions (Verify & build state, Test bench cell, release finding): one exception shape and one readiness function.
- `docs/IMPLEMENTATION.md` and the new tracker overlap: fold `IMPLEMENTATION.md` into the tracker once the tracker is complete.
- `docs/UDT Studio.md` section 0 and `PRODUCT_VISION.md`: keep the old directive as history only.
- `server.py` is 1,171 lines: new features go into their own route modules.

## 27. Defer

AI assistance (§47); artifact repositories and SharePoint (§36) beyond ClickUp attachments; engineering templates (§46) until two or three work packages exist to learn from; local metrics (§51) until the pilot; dark theme; resizable panels and full-screen modes beyond what the pages already have; SNMP simulator.

## 28. Risks

- **Scope:** the directive is large; the risk is many half-built features. Each phase ends usable.
- **False readiness:** any green state not backed by a recorded result. Mitigation: readiness computed, never stored.
- **External writes:** a wrong ClickUp status or a duplicate comment is visible to the whole team or a customer. Mitigation: preview, one confirmation, receipts, reconcile before retry.
- **Shared gateways:** Verify & build against Dev imports into a gateway others use. Mitigation: Dev/QA stay read-only until a target picker with an explicit confirmation exists.
- **Rename churn:** renaming the package or compose project now would cost a lot and risk the sandbox volume, for no user benefit.
- **Server growth:** one 1,200-line file becomes hard to hand over.

## 29. Documentation updates

New: `docs/PRODUCT_VISION.md` (done), `docs/FORGE_ASSESSMENT.md` (this page), `docs/IMPLEMENTATION_TRACKER.md` (done), then `docs/MIGRATION.md`, `docs/BRAND_GUIDELINES.md` (Phase 0), `docs/DELIVERY_WORKFLOW.md`, `docs/EVIDENCE_FORMAT.md` (Phase 1), `docs/CLICKUP_INTEGRATION.md` (Phase 2), `docs/HANDOFF.md` (Phase 5). Existing docs keep their roles: README (use), DEVELOPER.md (code), ARCHITECTURE.md (short picture), CLAUDE.md (briefing, plus the Forge principles of §58), AGENTS.md (extra rules). No duplicate `ARCHITECTURE.md` under `docs/`.

## 30. Estimated complexity

| Item | Size |
|---|---|
| Phase 0 rebrand, shell header, assets, migration doc | M |
| Work package model, store, API, selector | M |
| Exceptions and readiness | M |
| Acceptance criteria, traceability, completeness checklist | M |
| Handoff package and local Complete & Deliver with receipts | L |
| Command Center, context panel, status bar | M |
| ClickUp read import | M |
| ClickUp writes with preview, receipts, retry, reconcile | L |
| Three-way reconcile, impact across instances and graph, stale evidence | L |
| System health and diagnostics zip | S–M |
| Browser end-to-end tests | M, plus the tool decision |
