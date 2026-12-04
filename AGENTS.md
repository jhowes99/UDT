# Agent instructions

Start with [CLAUDE.md](CLAUDE.md): a one-page briefing on what this is, how the code fits, and what is already proven. The rules below still apply.

This folder is the Data Center Engineering Studio. `ignition-datacenter-automation` is the deployment-script baseline. Do not change those scripts from this folder unless the task says to.

## Ground rules

- Ignition 8.3.6 and Jython 2.7 are the gateway baseline. Python in this folder runs outside the gateway.
- The equipment contract is the model. Ignition tag JSON is an input and an output.
- Do not invent `system.*` functions, register addresses, OPC paths, certificate paths, or Central API fields.
- An unresolved mapping stays unresolved.
- Tag-name or display-name similarity is not equipment equivalency.
- Production tag writes, firewall changes, gateway restarts, and Central write-back stay off.
- A passing unit test is not a gateway test. Say so when a gateway was not used.
- Do not add empty packages and describe them as finished.
- The library definition `electrical.ups.base` is `draft`. Do not mark it approved.
- Open decisions in the datacenter README stay open. Do not guess database login, topic filters, MQTT TLS, or Central contracts.

## Check

```text
python -m unittest discover -s tests
```

## Order of work

Follow [ROADMAP.md](ROADMAP.md). Finish the current step's tests before starting the next step.
