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

## Sites, instances, simulation, faceplates, packages

A worked example lives in `examples/ups-synthetic`. Everything in it is marked synthetic.

```text
python -m dcstudio.cli validate examples\ups-synthetic\udts.json [--target edge]
python -m dcstudio.cli site check examples\ups-synthetic\site.json --udts examples\ups-synthetic\udts.json
python -m dcstudio.cli site compare a.json b.json --udts examples\ups-synthetic\udts.json
python -m dcstudio.cli instances examples\ups-synthetic\site.json --udts examples\ups-synthetic\udts.json --out tags.json
python -m dcstudio.cli simulate examples\ups-synthetic\scenario-comm-loss.json --faceplate
python -m dcstudio.cli faceplate faceplate.ups.standard --udts examples\ups-synthetic\udts.json --type UPS/UPS_Standard
python -m dcstudio.cli package build examples\ups-synthetic\site.json --udts examples\ups-synthetic\udts.json --out work\pkg
python -m dcstudio.cli package verify work\pkg
```

**Validation** reports `info`, `warning`, `error`, or `blocking`. An error or a blocking issue stops production-ready export. Checks include inheritance loops, missing types, unknown data types and value sources, parameter references the type chain does not declare (built-in parameters such as `{InstanceName}` are allowed), history or alarms on types that do not support them, query tags on an Edge target, and members anyone can write to. Ignition allows writes from `Public` by default, so a writable member must be `readOnly` or name a security level in `writePermissions`.

**Site files** pin library versions and list equipment. Parameter values come from four layers, lowest first: the UDT default, the equipment definition default, the site default, and the instance value. Each resolved value records which layer set it. An instance cannot add a parameter the UDT does not declare. Member changes are overrides. An override applies only if it is approved, names its reason, approver, scope, and effective version, and its `original` still equals the UDT's current value. Two overrides on the same member property are a conflict, and neither applies. Each piece of equipment is matched against its definition. Anything short of an exact match to an approved definition is an error.

**Instances** become `UdtInstance` nodes in their folders. Parameters are written only when a layer above the UDT set them, and overrides carry only the changed property.

**Simulation** runs a scenario file step by step: `set`, `comm_loss`, `restore`, `stale`, `unavailable`, `available`, `hold`. Point quality uses Ignition's names (`Good`, `Bad_NotConnected`, `Bad_Stale`). The equipment state is `unavailable`, `communication_failure`, `stale`, or `normal`, in that priority. Each expectation in the file is checked and reported. The same file always gives the same trace. It is not an electrical study.

**Faceplate contracts** in `library/faceplates` list the contract point ids a view reads. A faceplate that writes is refused. Each point must exist on the definition and the UDT. The preview is data, not a Perspective render. Perspective export stays blocked.

**Packages** hold `udts.json`, `tags.json`, `site.json`, `validation.json`, and `manifest.json`. The package id is a SHA-256 over the resource hashes, so the same input gives the same id. `verify` reports modified, missing, and unlisted files. A blocking issue or a secret-looking value refuses the build, and the message names the key and line, never the value. A synthetic site is never production ready. Install steps import definitions before instances with collision policy `Abort`. Every gateway step is marked `blocked`.

## What this slice does not do

No gateway import has been run. A document round-trip is not Ignition behavior. No Perspective view is generated. There is no Central client, cache, or topology editor yet.

The example block `07-MES-04-01` is a generator cache with a UPS, a battery cabinet, and a string, and no points. The test reads it when the file is on disk. It is not a production UDT.
