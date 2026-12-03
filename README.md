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

## What this slice does not do

No gateway import has been run. A document round-trip is not Ignition behavior. There is no faceplate, no Central client, and no visual editor yet. Those wait until import and matching stay green.

The example block `07-MES-04-01` is a generator cache with a UPS, a battery cabinet, and a string, and no points. The test reads it when the file is on disk. It is not a production UDT.
