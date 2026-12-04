# Build order

Each step is done only when its check is true. A screen that does not change the model does not count.

1. **Baseline.** Done. Repository instructions, the equipment schema, and tests for import, inheritance, and matching. Check: `python -m unittest discover -s tests` passes.
2. **Import UDTs engineers already have.** Done for the example block. Read a real tag export, list type ids and parents, and refuse to call a structural UDT a measurement match.
3. **Visual UDT editor.** First version done. Tags, parameters, and inheritance edit the same tree `export` writes. Still to do: alarm and history editors, bulk edit, instance overrides, a version compare view.
4. **Equipment matching on a real inventory.** Report exact, mapping, extension, inherited, and insufficient, with reasons. Check: a name-only similarity cannot score as a match.
5. **Faceplates bound to the contract.** First version done: contracts read contract point ids, writes are refused, and the preview is data from the simulator. Still to do: a browser preview, and Perspective view generation once a sandbox can check it. Check: a preview is still labeled as not a gateway render.
   - Done alongside: validation severities, site files with parameter precedence and approved overrides, site compare, instance generation, deterministic simulation, and checksum packages with `verify`.
6. **Native export checked in a sandbox.** Import the export into Ignition 8.3.6 and compare behavior. Check: steps that did not run on a gateway stay marked blocked. First version done: a Docker 8.3.6 Standard sandbox, and `sandbox verify`, which imports a package with `Abort` and compares the gateway's export. The synthetic UPS package passes. Still to do: tag values and quality against a simulated OPC device, alarms, history, and a real site package. Package install steps stay `blocked`, because they describe a production install.
7. **Central and Edge.** Only after step 6, and only against an approved API contract. Ready ahead of that: the read-only adapter interface with a labeled mock, the versioned cache with recovery and conflict handling, and read-only deployment plans with drift checks. A live adapter waits for the API contract. Apply waits for step 6.

The counts in a sample "1,248 assets, 93% reuse" story are an illustration. This repository has not measured them.
