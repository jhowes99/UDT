# Getting Central data into the studio

## Today: an export file

The Graph page's **From an export** button reads a CSV, Excel (.xlsx), or JSON export of equipment. You pick which column is the tag, the name, the equipment type, electrical or cooling, the "fed from" equipment, the site, and the UDT. The studio guesses from the header names to pre-fill those choices, and you confirm them.

- Links come only from the "fed from" or "feeds" column you pick. Two rows are never linked because their names look alike.
- A row that points at a tag with no row of its own is listed as unresolved. That tag is not created.
- A UDT named in the export is ticked only if that UDT is open in the studio. Otherwise the review screen says the UDT is not open.
- Nothing is created until you review it. The new graph is a candidate. It records the file name and its SHA-256.

A synthetic sample is in `examples/central-export-sample/`. It is not a Central export, and its column names are not Central's.

Once the team's Dev gateway has its API key (README, "The Dev and QA gateways"), the studio can also pull UDTs straight from it, the way it pulls from the sandbox.

UDT definitions from Central come in the same way as any other UDTs: export them from Ignition (tag export JSON or a gateway backup) and import them in the UDT editor.

## Later: a live, read-only pull

There is no live connection to Central. `dcstudio/central.py` has a read-only connector shape and a mock. The live connector is marked blocked because none of the following has been provided:

1. **The API documentation.** Base URL, the endpoints for equipment, electrical connections, and cooling connections, and how results are paged.
2. **How to sign in.** For example a service account, a token, or SSO, and how a token is renewed. The credential stays out of git, like the sandbox token.
3. **A sample response** for each endpoint, with sensitive values removed.
4. **Approval** from the owners of Central and from security, for a read-only account used from engineers' PCs.
5. **Read-only scope.** Writing back to Central stays off. That would need a separate, explicit approval.

With those, the live pull would feed the same review screen as the export file, so nothing changes for the person using it.
