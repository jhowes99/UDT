# Build order

Each step is done only when its check is true. A screen that does not change the model does not count.

1. **Baseline.** Done. Repository instructions, the equipment schema, and tests for import, inheritance, and matching. Check: `python -m unittest discover -s tests` passes.
2. **Import UDTs engineers already have.** Done for the example block. Read a real tag export, list type ids and parents, and refuse to call a structural UDT a measurement match.
3. **Visual UDT editor.** First version done. Tags, parameters, and inheritance edit the same tree `export` writes. Still to do: alarm and history editors, bulk edit, instance overrides, a version compare view.
4. **Equipment matching on a real inventory.** Report exact, mapping, extension, inherited, and insufficient, with reasons. Check: a name-only similarity cannot score as a match.
5. **Faceplates bound to the contract.** Preview uses contract point ids, not register names. Check: a browser preview is still labeled as not a gateway render.
6. **Native export checked in a sandbox.** Import the export into Ignition 8.3.6 and compare behavior. Check: steps that did not run on a gateway stay marked blocked.
7. **Central and Edge.** Only after step 6, and only against an approved API contract.

The counts in a sample "1,248 assets, 93% reuse" story are an illustration. This repository has not measured them.
