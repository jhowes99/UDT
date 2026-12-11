# Reference: leadership materials

Kept as written, for reference. These were made for leadership, outside the repository. They are not the record of what Forge does: for that, see [CLAUDE.md](../../CLAUDE.md) ("Current state"), [KNOWN_LIMITATIONS.md](../KNOWN_LIMITATIONS.md) and the [tracker](../IMPLEMENTATION_TRACKER.md).

| File | What it is |
|---|---|
| [Forge_Engineering_Workbench.docx](Forge_Engineering_Workbench.docx) | "One and Done. Clean In. Clean Out.": the Project Blueprint lessons learned, how Forge addresses each, the operating model, local results to date, and the proposed ownership and next steps. Added 11 December 2026. |
| [operating-model.webp](operating-model.webp) | The operating model diagram: Clean In, Build and validate (local development, approved guardrails, read-only feeds from Dev/QA Central), Clean Out, with QA and Copia alignment and recurring findings turned into approved preventative checks. |

![The operating model](operating-model.webp)

## Where these differ from the repository's record (11 December 2026)

- **ClickUp integration** is a proposal ([CLICKUP.md](../CLICKUP.md), ADR 0006). Nothing is built yet, and it is on hold: no API key or integration work until the go-ahead.
- **Read-only Central Dev/QA comparison** has settings and code, but no API key exists yet, so Forge has never read from Dev or QA.
- **The repository** is described as private. On 11 December 2026 `jhowes99/UDT` was public on GitHub.
- **Clean In** names Jon and Austin in the diagram, and Jon, Drew and Austin in the Word file.
