---
name: forge-status
description: What is going on in Forge today, and what is on the sandbox, Dev and QA gateways. Use when asked about the day-to-day state, recent changes, test results, or what Dev or QA has (UDTs, instances, devices, projects), before reading code or calling anything.
---

# Forge daily status

1. Read `work/status/latest.md`. It says when it was built. Older than a day, or the question is about something newer: refresh it first (step 2).
2. Refresh, read only:
   - In the Docker setup (sees Dev and QA when they are set up): `docker exec dcstudio-sandbox-studio-1 python -m dcstudio.cli status`
   - On the PC: `python -m dcstudio.cli status` (add `--no-gateways` for the repository and test results only)
3. Answer from the status. For history, the daily files are `work/status/<YYYY-MM-DD>.md` and `.json`; compare two days for "what changed".

Rules:

- **Summaries only.** The status holds counts and UDT type ids, never tag, instance, device, connection or project names, addresses or values. Do not go around it: do not call a Dev or QA gateway's API yourself, do not read `.env` or `sandbox/secrets/`, and do not ask the user to paste raw exports from Dev or QA.
- **Read only.** Never import, restart, reset the trial on, or change anything on Dev or QA. The sandbox may be used for checks as CLAUDE.md says.
- A difference between a gateway and the library is something for a person to look at, not an error to fix on the gateway. Say which UDTs and which properties differ, and suggest pulling or comparing in Forge (Changes > compare with a gateway).
- "Not set up" for Dev or QA means no address in `.env` or no API key from the gateway's owner. That is expected until a person sets it up (README, "The Dev and QA gateways").
- Nothing in the status approves anything or makes anything production-ready.
