# Implementation checklist

Status after the graph workspace was added. This is not a claim that the whole platform directive is finished.

## Working in this application

- UDT editing, import, export, inheritance, addresses, MIB import, bulk instances, alarms and history, faceplates, Modbus simulation, semantic diff, and sandbox verification. These were already in the studio.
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
- Search and impact for UDTs already open in the studio.

## Not finished

- Tag Studio, Protocol Studio, Simulation Studio, Site Studio, and Faceplate Studio are not separate workspaces. The existing buttons still do those jobs: device list, MIB and addresses, Prove addresses, and Perspective faceplates.
- Graph layout is a simple movable canvas. It is not an electrical one-line tool.
- Customer graph schemas, Central, production deploy, and SNMP or BACnet simulation are not implemented.
- The evidence zip is not pushed to GitHub.
- The library with member tooltips has not been imported back into the sandbox since that change.
- The 40-step live workflow in the platform directive was not run against the sandbox in this session. Graph behavior is covered by `tests/test_graph.py`. UDT evidence is covered by `tests/test_evidence.py`.
