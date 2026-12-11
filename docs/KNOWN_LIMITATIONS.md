# Known limitations

What Forge does not do yet, or does only partly, as of 11 December 2026. Before you rely on something, check it here. When a limitation goes away, delete its line in the same pull request that removes it. What the directive still asks for, item by item, is in [IMPLEMENTATION_TRACKER.md](IMPLEMENTATION_TRACKER.md); the reasoning is in [FORGE_ASSESSMENT.md](FORGE_ASSESSMENT.md), sections 7, 8 and 22.

## Nothing is production-ready

No equipment definition is approved and no address is signed off. Every address in the library comes from a vendor document or is unknown, and every sandbox proof uses DEMONSTRATION values from simulators, not field devices. "Ready for test" and "Locally verified" mean the sandbox on one PC accepted the UDTs. They do not mean QA or production.

## Proof

- **The sandbox is one gateway, in trial mode.** Its trial stops device reads and scripts after 2 hours; Forge restarts it before a check. Behaviors are proven on Ignition 8.3.6 only (CLAUDE.md lists them).
- **No SNMP proof.** The sandbox has no SNMP driver, so SNMP UDTs are checked for structure only.
- **No tag-read API.** Simulator proofs read values back through a memory tag that a tag event script writes. It works, but it is indirect.
- **No browser tests.** `test_pages.py` checks the pages' markup and scripts without a browser. Clicking through a workflow is checked by hand.
- **Not every check runs on every change.** The Test bench runs what you ask; it does not pick the checks a change affects.

## Gateways and data

- **Dev and QA:** configured but off. No API key exists, so Forge has never read from them.
- **Central:** a read-only mock adapter and an export import only. There is no live Central API contract.
- **No deploy or rollback** to any real gateway. Forge imports only into the sandbox.
- **Backups:** read for UDTs, tags, device connections and user names. Password fields are never read. Backups are held in memory and not kept.

## Product (from the Forge directive)

- **Not built:**
  - Work packages, requirement completeness, acceptance-criteria traceability, the Exception Center.
  - Complete & Deliver, delivery receipts and retry.
  - ClickUp (design only, on hold until approved: [CLICKUP.md](CLICKUP.md)), GitHub PR creation.
  - The symbol library and topology editor.
  - Metrics.
- **Partly built:**
  - Reconcile (two-way, not three-way).
  - Impact (within the open document only).
  - Readiness (five local states).
  - The evidence package (no requirements, QA checklist or rollback notes).
  - System health (spread across the Test bench and `/api/v1/gateways`).
- **One-page navigation:** each page has its own header. There is no shared shell, status bar or environment badge yet.

## AI assistant

- Claude Code in the repository only. A Teams bot for the whole team is not built.
- The daily status is summaries only, so the assistant cannot answer questions about specific instances, devices or sites on Dev or QA. That is on purpose until IT approves more.
- The status refreshes only when someone runs it or registers the scheduled task.

## Names and look

- **Internal names:** the package, Docker names, `_StudioVerify` folders and file formats still say `dcstudio` or `Studio`, on purpose ([MIGRATION.md](MIGRATION.md)).
- **Screenshots:** those in `docs/images/` and the Word developer overview predate the rename.
- **No dark theme.**

## Team

- **Owners:** primary and backup maintainers are not named yet ([HANDOFF.md](HANDOFF.md#owners)).
- **Repository home:** the repository is under a personal GitHub account. A move to an organization or GitHub Enterprise has not been decided.
