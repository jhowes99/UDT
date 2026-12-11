# Forge: maintainer handoff

For a developer taking over Forge or adding to it. Read this, then [DEVELOPER.md](DEVELOPER.md) for how the code works. Each task below says where to start and how to know it worked. Where another page already explains a step, this page links to it rather than repeating it.

## Owners

| Role | Name | Since |
|---|---|---|
| Primary maintainer | *to be named* | |
| Backup maintainer | *to be named* | |
| Equipment definition approvers | *named people, recorded in Forge's approvals* | |

Names come from the organization's ownership process (directive, section 49). Once there are names, add them here and in `.github/CODEOWNERS`. No one should be the only person who can run, fix or release Forge (principle 9).

## First day

1. Install Docker Desktop and Git. Python 3.12 is needed only to run the tests or tools on the PC itself.
2. `git clone` the repository, then `.\start.ps1` in it ([README, section 2](../README.md#2-start-it-in-5-minutes)).
3. Create the sandbox API key in the gateway web page, then run `.\sandbox\Grant-SandboxApiKey.ps1 -Apply` ([README, section 3](../README.md#3-one-time-step-the-sandbox-api-key)).
4. `python -m unittest discover -s tests`: every test passes, with no gateway.
5. `python tools/sandbox_proof.py --checks build,faceplates`: the library imports into the sandbox with 0 differences.
6. Take the guided tours on the Learn page (`/learn.html`).
7. Open Claude Code in this folder. It reads `CLAUDE.md` and has the `forge-status` skill, so it knows the rules, the code and, from `work/status/latest.md`, the day-to-day state. See "The AI assistant" below.

## The AI assistant

Forge's AI assistant is Claude Code, opened in this folder. There is no separate bot service. What it knows comes from files in the repository plus one local file:

| It knows | From |
|---|---|
| The rules, the code, the plan | `CLAUDE.md`, `AGENTS.md`, `docs/` |
| Today's state: commits, Test bench results, latest evidence, what is on the sandbox, Dev and QA | `work/status/latest.md`, written by `dcstudio.cli status` (`dcstudio/daily.py`); one file per day beside it |

The status is **summaries only** (decided 11 December 2026): counts and UDT type ids, never tag, instance, device, connection or project names, addresses or values, because what Claude reads goes to Anthropic's model. Raw gateway exports are read in memory and never written. Dev and QA appear once each has its address in `.env` and its own key; until then they show "not set up". `.claude/settings.json` stops Claude Code from reading `.env` and `sandbox/secrets/` with its file tools.

To refresh it every morning, each developer can register a Windows scheduled task once (Forge does not do this for you):

```powershell
schtasks /Create /SC DAILY /ST 07:00 /TN "Forge daily status" /TR "docker exec dcstudio-sandbox-studio-1 python -m dcstudio.cli status"
```

Remove it with `schtasks /Delete /TN "Forge daily status"`. A Teams bot for the whole team is not built; it could read the same status files later, and would need its own approval.

Read the hard rules in [CLAUDE.md](../CLAUDE.md) and [AGENTS.md](../AGENTS.md) before your first change. They apply to people as much as to AI agents: only gateways on this PC (plus Dev and QA once set up), never invent addresses, never approve or sign off for someone, no secrets in git.

## Making a change

Forge was built by one person committing to `main`. With more than one developer, work goes through pull requests:

1. `git switch main; git pull`, then `git switch -c <short-name>`. With ClickUp, use `cu-<task id>-<short-name>` ([CLICKUP.md](CLICKUP.md), section 4).
2. Make the change and its test in the same commit. Keep commits small and the message plain: what changed and why, as in `git log`.
3. `python -m unittest discover -s tests` passes. If you changed anything that talks to Ignition, run the matching sandbox check and say in the PR what you ran. A unit test is not a gateway test.
4. If a document describes what you changed, update it in the same PR: README for users, DEVELOPER.md for code, CLAUDE.md "Current state" for proven facts, the [tracker](IMPLEMENTATION_TRACKER.md) for directive items, [CHANGELOG.md](../CHANGELOG.md) for anything a user notices.
5. Push the branch and open a PR. The template asks what you verified. GitHub runs the `tests` and `udt-review` workflows; both must pass.
6. A second person reviews. Nobody merges their own PR once there are two maintainers.

The studio's own **Changes > Commit** writes to the branch that is checked out. Switch to your branch first.

## How to

| Task | Start here | Done when |
|---|---|---|
| Install Forge | README, sections 2 and 3 | Forge opens at http://127.0.0.1:8420 and Find providers lists `default` |
| Add an equipment class or OEM model | DEVELOPER.md, "Extending"; `tools/build_udt_library.py` (edit the generator, never `library/udts`) | CI's "Library builds the same as committed" passes; Verify & build passes for the new UDTs |
| Add a validation rule | DEVELOPER.md, "Extending": code in `validation.py`, help in `static/js/help-text.js`, a test | `test_pages.py` passes (it fails if the rule has no help) |
| Add a protocol simulator | DEVELOPER.md, "Extending" and "Prove addresses with the simulator"; copy `sim/bacnet` | The new check passes on the Test bench for every UDT of that protocol |
| Add an automated test | `tests/`, one file per module, `unittest` only; fake the gateway (see `test_gateway_build.py`) | It runs with no gateway, no Docker and no network |
| Extend an import format | `ignition.py` (tag JSON), `backup.py` (`.gwbk`), `bulk.py` (device lists), `sparkplug.py`, `graph_table.py` (graph exports); routes in `server.py` | Unknown properties survive a round trip (`test_udt.py` pattern); a sample file is under `examples/` or a test fixture |
| Extend a graph schema | `dcstudio/graph.py` (`TEMPLATES`, `validate`); the equipment contract schema is `schemas/equipment-1.0.json` | `test_graph.py` covers the new node or edge; Validate on the Graph page reports it |
| Change the UI | `static/*.html` for markup, `static/css/` for style, `static/js/` one script per feature; no build step. Colors and naming: [BRAND_GUIDELINES.md](BRAND_GUIDELINES.md) | `test_pages.py` passes; check the page in a browser (no browser tests exist yet) |
| Add an API route | `GET_ROUTES` / `POST_ROUTES` in `server.py`, handler on the handler class, `Route(..., errors=...)` | A route test in the matching test file; the route is listed in DEVELOPER.md, "HTTP API" |
| Troubleshoot gateway connectivity | README, section 10; `GET /api/v1/gateways` (each gateway's state); `GET /api/v1/testbench/status` (sandbox, trial, simulators) | The Test bench header shows the sandbox and simulators as healthy |
| Set up the Dev and QA gateways | README, "The Dev and QA gateways (being set up)": address in `.env`, the gateway owner's key in `sandbox/secrets/` | `GET /api/v1/gateways` shows the gateway as `ready`. Only the gateway's owner sets its key's level |
| Configure GitHub | README, section 8; the login needs the `workflow` permission | `git push` works and both workflows run |
| Configure ClickUp, custom fields, artifact destinations, failed deliveries | Not built. Design in [CLICKUP.md](CLICKUP.md) | |
| Release a version | "Releasing" below | |
| Restore a broken installation | "Backup and restore" below | |
| Migrate a workspace | [MIGRATION.md](MIGRATION.md). Saved files carry a format id (`dcstudio-*/1`); a reader that changes a format must still read the old one, with a test | Old files under `work/` still open |
| Check evidence has not changed | Each build folder in `work/builds/<id>/` has `checksums.sha256`. In PowerShell: `Get-Content checksums.sha256 \| % { $h,$n = $_ -split '  '; if ((Get-FileHash $n).Hash -ne $h.ToUpper()) { "CHANGED: $n" } }` in that folder; on Linux `sha256sum -c checksums.sha256` | No file listed as changed |
| Recover delivery state | Not built (directive, sections 37 and 38) | |

## Releasing

There is no release pipeline yet. Until there is:

1. On `main`, with every test and both workflows green, run `python tools/sandbox_proof.py` and note the totals.
2. Move the **Unreleased** items in [CHANGELOG.md](../CHANGELOG.md) under a new version and date, with the sandbox totals. Set the same version in `pyproject.toml` and `dcstudio/__init__.py`.
3. Commit "Release <version>", then `git tag v<version>` and `git push origin main --tags`.
4. Teammates `git pull` and run `.\start.ps1` (it rebuilds the image when the code changes).

Versions: `0.x` while nothing is approved or production-ready. Raise the second number for new features, the third for fixes.

## Upgrading Ignition or a simulator

- Ignition: change the image tag in `sandbox/docker-compose.yml`, run `.\start.ps1`, then `python tools/sandbox_proof.py`. Every fact in CLAUDE.md, "Ignition behaviors already proven", must be proved again on the new version, and `work/openapi-<version>.json` taken from the new gateway's `/openapi.json`. Do not claim a behavior on a version that has not been checked.
- A simulator: change its `Dockerfile` (the pinned package version) under `sim/<protocol>/`, `docker compose --profile sim build`, then the Test bench for that protocol.

## Backup and restore

| What | Where | Backup | Restore |
|---|---|---|---|
| Code, library, docs | git | `git push` | `git clone` |
| Your saves, evidence, sign-offs, approvals, test bench results | `work/` (git ignores it) | Copy the folder | Copy it back |
| Sandbox gateway and its API key | Docker volume `dcstudio-sandbox_gw-data` | Not needed: the sandbox is rebuilt from git | `.\start.ps1 -Stop`, `docker volume rm dcstudio-sandbox_gw-data`, `.\start.ps1`, then the API key step again |
| Secrets | `sandbox/secrets/`, `.env` | Keep them in your password manager, never in git | Copy them back |

Removing the volume deletes the sandbox gateway. Do it only on purpose, never on a gateway other than this PC's sandbox, and never take or keep a `.gwbk` of a real gateway in the repository.

## Where the rest lives

| Subject | Page |
|---|---|
| Using Forge | [README.md](../README.md) |
| How the code works, every route and file format | [DEVELOPER.md](DEVELOPER.md), [ARCHITECTURE.md](../ARCHITECTURE.md) |
| Security boundaries | [SECURITY.md](SECURITY.md) |
| What does not work yet | [KNOWN_LIMITATIONS.md](KNOWN_LIMITATIONS.md) |
| Why things are the way they are | [docs/adr/](adr/) |
| Where the product is going | [PRODUCT_VISION.md](PRODUCT_VISION.md), [FORGE_ASSESSMENT.md](FORGE_ASSESSMENT.md), [IMPLEMENTATION_TRACKER.md](IMPLEMENTATION_TRACKER.md) |
| ClickUp | [CLICKUP.md](CLICKUP.md) |
| Names and the rename | [MIGRATION.md](MIGRATION.md), [BRAND_GUIDELINES.md](BRAND_GUIDELINES.md) |
