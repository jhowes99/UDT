# Agent instructions

Start with [CLAUDE.md](CLAUDE.md). It is the briefing, and its **Hard rules** and **Check your work** apply to every agent. The rules below add to them.

This folder is UDT Studio. `ignition-datacenter-automation` is the deployment-script baseline. Do not change those scripts from this folder unless the task says to.

## More rules

- Ignition 8.3.6 and Jython 2.7 are the gateway baseline. Python in this folder runs outside the gateway.
- The equipment contract is the model. Ignition tag JSON is an input and an output.
- Besides addresses and API fields, do not invent `system.*` functions or certificate paths.
- An unresolved mapping stays unresolved. Tag-name or display-name similarity is not equipment equivalency.
- Production tag writes, firewall changes, gateway restarts, and Central write-back stay off.
- Do not add empty packages and describe them as finished.
- Open decisions in the datacenter README stay open. Do not guess database login, topic filters, MQTT TLS, or Central contracts.

## Order of work

Follow [ROADMAP.md](ROADMAP.md). Finish the current step's tests before starting the next step.
