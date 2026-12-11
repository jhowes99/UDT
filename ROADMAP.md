# Build order

Each step is done only when its check is true. A screen that does not change the model does not count.

1. **Baseline.** Done. Repository instructions, the equipment schema, and tests. Check: `python -m unittest discover -s tests` passes (303 tests, also on Linux in CI).
2. **Import UDTs engineers already have.** Done. Tag exports, gateway backups (`.gwbk`), gateway pull from the sandbox, Sparkplug B birth messages, register maps by OCR, and SNMP MIB files.
3. **Visual UDT editor.** Done. Members, parameters, inheritance, child UDTs, Ctrl+K, undo/redo, autosave, plain-English validation, alarm and history standards, bulk instances from a device list, semantic diff, commit, and drift against the sandbox.
4. **Equipment matching.** Done for the library. Exact, mapping, extension, inherited, and insufficient, with reasons; a name-only similarity cannot match. Approval of definitions by a named person.
5. **Faceplates.** Done for the sandbox. One read-only Perspective view per class, generated from the UDT, imported into the 8.3.6 sandbox, read back unchanged, and rendered live against the Modbus simulator. Production use is a person's decision.
6. **Native export checked in a sandbox.** Done for the library. UDTs import and read back without differences; every `_Modbus` UDT's addresses read Good from the simulator (296 of 296 points); all 74 UDTs import and read back with 0 differences; standards' alarms survive import. On 2026-12-09 every `_BACnet` UDT read Good from a BACnet/IP simulator (138 of 138 points), all 28 Modbus and BACnet UDTs read Good through an OPC UA simulator (434 of 434), and Modbus fault checks (exception, no answer, slow answers, dropped connection, each followed by recovery) passed on all 18 Modbus UDTs. The Test bench page runs all of these checks for any UDT, shows the latest result of each, and keeps the history. Still to do: an SNMP simulator (the sandbox has no SNMP driver), history against a database, and a real site package. Package install steps stay `blocked`, because they describe a production install.
7. **Central and Edge.** Only after step 6, and only against an approved API contract. Ready ahead of that: the read-only adapter interface with a labeled mock, the versioned cache, and read-only deployment plans with drift checks.

**Packaging.** Done. One Docker environment (`compose.yaml`, `start.ps1`), loopback-only, with CI on GitHub Actions. The remote is `https://github.com/jhowes99/UDT.git`.

**Dev and QA gateways.** Settings done, off until each has its own API key. Next: a first read from Dev, then a target picker so Verify & build, Prove addresses and the Test bench can use Dev or QA.

**Pull requests.** `udt-review` and a pull request template are on `main`. Next: a first run on GitHub, then on GitHub Enterprise, and the hand-off format for QA through Central once that intake is described.

**Forge.** Renamed from UDT Studio (Phase 0 of [docs/PRODUCT_VISION.md](docs/PRODUCT_VISION.md)); the next phases and their status are in [docs/IMPLEMENTATION_TRACKER.md](docs/IMPLEMENTATION_TRACKER.md). ClickUp is a proposal ([docs/CLICKUP.md](docs/CLICKUP.md)).

**Daily status.** Done: `cli.py status` writes a read-only, summaries-only status of the repository, Test bench and each gateway to `work/status/latest.md`, for people and Claude Code. Next: Dev and QA in it once their keys exist.

**Hand-off.** Done: [docs/HANDOFF.md](docs/HANDOFF.md), security boundaries, known limitations, the changelog, decision records, the sandbox API key tool and the sandbox proof tool. Next: named maintainers, then browser tests.

**Next candidates.** SNMP simulator for MIB-derived UDTs; OEM children for more vendors as their maps are signed off.
