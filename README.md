# UDT

Working files for the Data Center Engineering Studio. The deployment scripts in `ignition-datacenter-automation` stay as they are. This folder is where UDT import, equipment matching, and later the studio are built.

The full directive is in [UDT.md](UDT.md). Build order is in [ROADMAP.md](ROADMAP.md).

## What works in this slice

From this folder:

```text
python -m dcstudio.cli types path\to\udts.json
python -m dcstudio.cli match path\to\udts.json
python -m dcstudio.cli export path\to\udts.json --out out.json
python -m unittest discover -s tests
```

`types` lists each UDT, its parent `typeId`, and how many members it has. An inheritance cycle is a failure.

`match` compares each UDT with `library/equipment`. The display name is not evidence. A UDT that only shares the word "UPS" with the library is `insufficient_information`. An `opcItemPath` with no verified mapping stays unresolved. Production export is allowed only for an exact match against a definition whose `approvalStatus` is `approved`. The shipped UPS contract is `draft`, so production export stays blocked.

`export` writes the tag document back out. It does not call a gateway.

## Editor

```text
python -m dcstudio.server path\to\udts.json
```

Open http://127.0.0.1:8420/. The server listens on this machine only.

Left: UDT types grouped by folder. Center: members of the selected type, with data type, source, OPC item path, expression or value, and unit. The parent can be changed there. Right: parameters, the equipment match for the current state of the type, and validation. Bottom: the native JSON for the type, and a log.

Every edit changes the same tag tree the CLI exports. The match and the JSON preview are recalculated after each edit. A parent change that would create an inheritance loop is refused and logged. Undo and redo cover the last 100 edits.

**Save working copy** writes `work\<source name>.edited.json`. The source export is never overwritten. The next start loads the working copy if it exists. Use `--save` for another path.

## What this slice does not do

No gateway import has been run. A document round-trip is not Ignition behavior. There is no faceplate, no Central client, and no topology editor yet.

The example block `07-MES-04-01` is a generator cache with a UPS, a battery cabinet, and a string, and no points. The test reads it when the file is on disk. It is not a production UDT.
