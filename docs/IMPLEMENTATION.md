# Implementation checklist

Status on 11 December 2026, after the rename to Forge, the hand-off pack and the daily status. This is not a claim that the whole platform directive is finished.

## Working in this application

- UDT editing, import, export, inheritance, addresses, MIB import, bulk instances, alarms and history, faceplates, Modbus, BACnet and OPC UA simulation with Modbus fault checks, semantic diff, and sandbox verification. These were already in Forge.
- Versioned UDT snapshots and evidence packages from Verify & build, including a failed build. Evidence stays on this PC.
- Local graph authoring at `/graph.html`: create, edit, delete, undo, redo, move, import, export, CSV tables, a synthetic template, and clone.
- Generic graph schema `generic.local/1`. It is labeled generic. It is not a customer schema and not a Meta schema. Cycles are allowed unless the schema prohibits that relationship type.
- A baseline graph cannot be edited. Cloning it does not change the original.
- An equipment node generates a candidate UDT instance only when `udtType` is set explicitly. The node name is not treated as a type.
- Graph validation findings, and a validation run recorded next to the other evidence.
- **From PDF (OCR)** on the Graph page reads a one-line or riser drawing on this PC and proposes nodes and links. Nodes come from equipment tags on the page, such as `UPS-1A`. Links come only from wording such as `feeds`, `fed from`, or `->`. Suggested UDT types and assumed site links stay unticked. Nothing is created until a person picks the rows. Each node keeps the page and line it came from.
- **Try the demo** runs a synthetic one-line through the same review screen. It is labeled synthetic and is not a real site.
- **Auto layout** arranges a graph in tiers by what feeds what. It is one undo step.
- **From an export** on the Graph page reads a CSV, Excel, or JSON equipment list, for example from Central, with columns the person picks. See `docs/CENTRAL.md`.
- A live pull from Central is not built. What it needs is listed in `docs/CENTRAL.md`.
- Search and impact for UDTs already open in Forge.
- **Test bench** at `/test.html`: every UDT against every sandbox check, run in the background, each result and its history kept in `work/testbench/`.
- **Learn** at `/learn.html`: 19 lessons in 5 modules, quizzes, a glossary, and guided tours of Forge and Test bench.
- **Release checks** at `/release.html` and `cli.py release`: clean release, points list, compare, alarms and parent types on an export or a gateway backup; six release issue codes in the Issues tab.
- **udt-review** (`cli.py review`, `.github/workflows/udt-review.yml`): the tag exports a pull request changed, validated, release-checked and compared with the base branch; a pull request template asks for the evidence.
- **Forge**: the product name everywhere a user sees it; `FORGE_*` settings with `DCSTUDIO_*` still read ([MIGRATION.md](MIGRATION.md)).
- **Daily status** (`cli.py status`): commits, Test bench results, latest evidence and each gateway that is set up, read only and summaries only, in `work/status/latest.md`; Claude Code starts there (`.claude/skills/forge-status`).
- **Sandbox tools**: `sandbox/Grant-SandboxApiKey.ps1` gives a new sandbox key its permissions; `tools/sandbox_proof.py` runs every Test bench check on the library.
- **Hand-off**: [HANDOFF.md](HANDOFF.md), [SECURITY.md](SECURITY.md), [KNOWN_LIMITATIONS.md](KNOWN_LIMITATIONS.md), the changelog and decision records 0002 to 0007.
- **Dev and QA gateways**: named in `.env`, used only with a private IP address and their own API key. Providers, drift and pull work against them once ready. `GET /api/v1/gateways` shows their state without contacting them.

## Not finished

- Tag Studio, Protocol Studio, Simulation Studio, Site Studio, and Faceplate Studio are not separate workspaces. The existing buttons still do those jobs: device list, MIB and addresses, Prove addresses, and Perspective faceplates.
- Graph layout is a simple movable canvas. It is not an electrical one-line tool.
- Customer graph schemas, Central, production deploy, and SNMP simulation are not implemented.
- The evidence zip is not pushed to GitHub.
- Dev and QA have no API key yet, so nothing has read from them. Verify & build, Prove addresses and the Test bench cannot target them yet.
- udt-review has not run on GitHub or GitHub Enterprise yet, and the hand-off format for QA through Central is not defined.
- The Learn page and the release checks were not rerun on the sandbox after they were added.
- ClickUp is a design only ([CLICKUP.md](CLICKUP.md)). A Teams bot is not built; the assistant is Claude Code in the repository.
- The 40-step live workflow in the platform directive was not run against the sandbox. Graph behavior is covered by `tests/test_graph.py`. UDT evidence is covered by `tests/test_evidence.py`.
- The 17-step vertical slice (directive section 32) was checked on 2026-12-07: steps 1 to 12 by the offline tests, and the sandbox steps live. The live steps were the import and round trip of all 74 UDTs with 0 differences, 296 of 296 Modbus points Good, 19 of 19 faceplate views read back unchanged, and communication loss with the simulator stopped (no point read Good). A Perspective page was not opened in a browser during that run. A device that is reachable but stops answering was not tested; stopping the simulator removes its host name, which Ignition reports as `Error_Configuration`.
