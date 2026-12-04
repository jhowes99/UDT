# Build order

Each step is done only when its check is true. A screen that does not change the model does not count.

1. **Baseline.** Done. Repository instructions, the equipment schema, and tests. Check: `python -m unittest discover -s tests` passes (176 tests, also on Linux in CI).
2. **Import UDTs engineers already have.** Done. Tag exports, gateway backups (`.gwbk`), gateway pull from the sandbox, Sparkplug B birth messages, register maps by OCR, and SNMP MIB files.
3. **Visual UDT editor.** Done. Members, parameters, inheritance, child UDTs, Ctrl+K, undo/redo, autosave, plain-English validation, alarm and history standards, bulk instances from a device list, semantic diff, commit, and drift against the sandbox.
4. **Equipment matching.** Done for the library. Exact, mapping, extension, inherited, and insufficient, with reasons; a name-only similarity cannot match. Approval of definitions by a named person.
5. **Faceplates.** Done for the sandbox. One read-only Perspective view per class, generated from the UDT, imported into the 8.3.6 sandbox, read back unchanged, and rendered live against the Modbus simulator. Production use is a person's decision.
6. **Native export checked in a sandbox.** Done for the library. UDTs import and read back without differences; every `_Modbus` UDT's addresses read Good from the simulator (296 of 296 points); all 74 UDTs import and read back with 0 differences; standards' alarms survive import. Still to do: SNMP and BACnet simulators, history against a database, and a real site package. Package install steps stay `blocked`, because they describe a production install.
7. **Central and Edge.** Only after step 6, and only against an approved API contract. Ready ahead of that: the read-only adapter interface with a labeled mock, the versioned cache, and read-only deployment plans with drift checks.

**Packaging.** Done. One Docker environment (`compose.yaml`, `start.ps1`), loopback-only, with CI on GitHub Actions. Not yet pushed to a remote; that waits for the owner.

**Next candidates.** A scheduled, read-only daily drift report against the sandbox; SNMP simulator for MIB-derived UDTs; OEM children for more vendors as their maps are signed off.
