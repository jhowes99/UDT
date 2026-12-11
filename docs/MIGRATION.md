# Migrating from UDT Studio to Forge

UDT Studio is now **Forge — Engineering Workbench**. This is Phase 0 of [PRODUCT_VISION.md](PRODUCT_VISION.md): the product name, look and documents changed. What Forge does did not change. It is also the rebranding report that section 2 of the vision asks for.

**What you need to do: nothing.** Pull, then run `.\start.ps1` as before (or `docker compose up -d --build studio` to rebuild only Forge). Your `.env`, `work\` folder, sandbox gateway, its API key, evidence, snapshots, sign-offs and approvals all carry over, because none of their names or formats changed.

## What changed

| Area | Before | Now |
|---|---|---|
| Product name in every page, title and message | UDT Studio, "the studio" | Forge. The UDT page at `/` is "the editor". |
| Page header | Round icon and "UDT Studio" | The same round icon and a FORGE / ENGINEERING WORKBENCH wordmark |
| Icon and favicon | `logo.png` | Unchanged: still `logo.png` |
| Header colors | Navy header, amber accent | Graphite `#25282C` header, Forge orange `#E68A3A` accent and focus ring |
| Brand rules | none | [BRAND_GUIDELINES.md](BRAND_GUIDELINES.md) |
| Settings | `DCSTUDIO_<NAME>` | `FORGE_<NAME>`, read by `dcstudio/settings.py`. The old name still works. |
| `compose.yaml` and `Dockerfile` | set `DCSTUDIO_*` | set `FORGE_*` |
| Default commit author | `UDT Studio <studio@localhost>` | `Forge <forge@localhost>`. Your own `GIT_NAME` and `GIT_EMAIL` in `.env` still win. |
| JUnit file in the evidence package | suite `udt-studio` | suite `forge` (new builds only) |
| Faceplate project title in the sandbox | "UDT Studio faceplates" | "Forge faceplates". The project id is unchanged. |
| Docs | | README, CLAUDE.md, AGENTS.md, ARCHITECTURE.md, DEVELOPER.md, PILOT.md, IMPLEMENTATION.md, CENTRAL.md, REFERENCES.md, sandbox and library READMEs, PR template, `.env.example`, `start.ps1` messages. CLAUDE.md now holds the 16 Forge principles (vision, section 58). |

## Settings

| Setting | New name | Old name, still read | Set by |
|---|---|---|---|
| Sandbox URL Forge uses | `FORGE_SANDBOX_URL` | `DCSTUDIO_SANDBOX_URL` | compose |
| Sandbox URL shown to you | `FORGE_SANDBOX_PUBLIC_URL` | `DCSTUDIO_SANDBOX_PUBLIC_URL` | compose |
| Dev and QA gateway URLs | `FORGE_DEV_URL`, `FORGE_QA_URL` | `DCSTUDIO_DEV_URL`, `DCSTUDIO_QA_URL` | compose, from `DEV_GATEWAY_URL` and `QA_GATEWAY_URL` in `.env` |
| Address Forge listens on | `FORGE_HOST` | `DCSTUDIO_HOST` | Dockerfile |
| OCR command | `FORGE_OCR_COMMAND` | `DCSTUDIO_OCR_COMMAND` | Dockerfile |

When both names are set, the `FORGE_` one wins. A blank value counts as not set. `tests/test_settings.py` checks all three rules.

## Names kept on purpose

These still say `dcstudio` or `Studio`. Each one would cost a migration, break something you already have, or is not seen by users. They are not product names; do not write them in user-facing text.

| Kept | Where | Why |
|---|---|---|
| Folder `C:\Work\UDT` and GitHub repository `jhowes99/UDT` | | The vision forbids renaming them without explicit authorization and a migration plan. |
| Python package `dcstudio` (`python -m dcstudio.server`, `dcstudio.cli`) | All code, tests, workflows, `start.ps1` | Renaming touches every import, the CI workflows and every developer's commands for no user benefit. Possible later, with a `forge` alias package first. |
| Compose project `dcstudio-sandbox`, service `studio`, container `dcstudio-sandbox-studio-1`, images `dcstudio-studio`, `dcstudio-sandbox-sim-*` | `compose.yaml`, `sandbox/docker-compose.yml` | The project name owns the volume `dcstudio-sandbox_gw-data`, which holds the sandbox gateway and its API key. A new project name would start an empty gateway and lose the key. Never delete that volume. |
| `.env` names `STUDIO_PORT`, `STUDIO_SOURCE`, `STUDIO_SAVE`, `GIT_NAME`, `GIT_EMAIL` | `.env`, `compose.yaml`, `start.ps1` | Everyone's `.env` already uses them. |
| Old `DCSTUDIO_*` settings | `dcstudio/settings.py` | Read as a fallback so an old shell, script or compose file still works. |
| Ignition names `_types_/_StudioVerify`, `[default]_StudioVerify`, devices and connections `StudioVerifyLocal`, `StudioVerifySim`, `StudioVerifyBacnet`, `StudioVerifyOpcUa`, `StudioPreview` | Sandbox gateway | Already in the sandbox. A rename would leave the old ones behind as clutter, and drift checks ignore `_StudioVerify` by name. |
| Perspective project id `StudioFaceplates` | `perspective.py` | The existing sandbox project would be orphaned. Only its title changed. |
| File format ids `dcstudio-*/1` (for example `dcstudio-udt-build/1`, `dcstudio-addresses/1`, `dcstudio-testbench/1`) | Every file under `work\`, evidence packages, simulator files | Changing them would make every saved file and old evidence package unreadable. |
| Browser storage keys `dcstudio.*` (signer name, open panes, tours done) | `static/js/*.js` | Keeps each person's saved signer name and layout. |
| Stylesheet `css/studio.css` and script `js/studio.js` | `static/` | Internal file names; the editor page uses them. |
| "UDT Studio" in [UDT Studio.md](UDT%20Studio.md), [REQUIREMENTS.md](REQUIREMENTS.md), [adr/0001-studio-folder.md](adr/0001-studio-folder.md), [PRODUCT_VISION.md](PRODUCT_VISION.md), [FORGE_ASSESSMENT.md](FORGE_ASSESSMENT.md) | `docs/` | History: the original directive, requirements and decisions, quoted as written. |
| "formerly UDT Studio" | README, CLAUDE.md, `start.ps1`, `compose.yaml`, `Dockerfile`, `.env.example`, this page, BRAND_GUIDELINES.md | So someone who knows the old name finds the new one. |
| Screenshots in `docs/images/` | README | Taken before the rename, so they show the old header. Retake them when convenient; the README says so. |
| Word developer overview editions (outside the repository) | Your Downloads folder | Earlier editions stay as they were. A new edition can use the Forge name. |

How the remaining legacy references were found: `git grep -i "udt studio"` and `git grep -i -w "the studio"` across the repository. After this change both find only the rows above. "UDT" as the Ignition term was left alone everywhere.

## Checks

- Unit tests: `python -m unittest discover -s tests` (see the tracker for the count and date of the last run).
- In the browser pane: every page shows the icon and the Forge wordmark, the tab titles end in "Forge", and the editor's menu dialog shows the wordmark.
- Not done in Phase 0: a sandbox run (Verify & build, simulator proofs, faceplates). The Python changes are names, messages and settings lookup, and the unit tests cover them, but a sandbox run is the proof. The next full sandbox run should confirm the JUnit suite name `forge` and the faceplate project title.

## Blockers and open items

- **Icon.** Kept as it was, by decision on 11 December 2026: no new logo, mark or favicon. The vision's list of brand assets (section 3) is not built for that reason.
- **Renaming the package, compose project or repository.** Needs explicit authorization and a plan for the gateway volume; not planned.
