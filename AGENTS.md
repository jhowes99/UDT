# Agent instructions

Start with [CLAUDE.md](CLAUDE.md). It is the briefing, and its **Hard rules** and **Check your work** apply to every agent. The rules below add to them.

This folder is Forge. `ignition-datacenter-automation` is the deployment-script baseline. Do not change those scripts from this folder unless the task says to.

## More rules

- Ignition 8.3.6 and Jython 2.7 are the gateway baseline. Python in this folder runs outside the gateway.
- The equipment contract is the model. Ignition tag JSON is an input and an output.
- Besides addresses and API fields, do not invent `system.*` functions or certificate paths.
- An unresolved mapping stays unresolved. Tag-name or display-name similarity is not equipment equivalency.
- Production tag writes, firewall changes, gateway restarts, and Central write-back stay off.
- The Dev and QA gateways are shared with other people. Never restart them, reset their trial, change their security settings, or empty a provider there, and never use them for something the sandbox can test. The sandbox's API-key workaround (`sandbox/README.md`) is for the sandbox only.
- Tests never contact a gateway. Dev and QA addresses stay in `.env`, never in git.
- Do not add empty packages and describe them as finished.
- Open decisions in the datacenter README stay open. Do not guess database login, topic filters, MQTT TLS, or Central contracts.

## Day to day

For anything about the current state (what changed, test results, what Dev or QA has), read `work/status/latest.md` first; the `forge-status` skill says how to refresh it. It is summaries only. Do not read `.env` or `sandbox/secrets/`, and do not call Dev or QA directly to get more. A developer taking over starts with [docs/HANDOFF.md](docs/HANDOFF.md).

## Order of work

Follow [ROADMAP.md](ROADMAP.md). Finish the current step's tests before starting the next step.
