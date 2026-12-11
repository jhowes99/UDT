# ADR 0003: Prove in a private sandbox, and talk only to this PC

Status: Accepted, 3 December 2026; Host header guard added 7 December 2026.

## Problem

A UDT can look right and still be changed or rejected by Ignition. Proving it on a shared or production gateway risks other people's work and real equipment.

## Alternatives

- Check UDTs on the team's gateways.
- Check them only with static rules.
- Run a private Ignition 8.3.6 gateway in Docker (the sandbox), and let Forge talk only to it.

## Selected approach

A sandbox per PC, in trial mode, at 127.0.0.1:18088. Forge listens on 127.0.0.1 only and refuses a request whose Host header is not this PC.

## Reasoning

Only Ignition can say what Ignition keeps. A sandbox gives that answer with no risk to anyone, and can be wiped. Static rules catch what Ignition accepts but people get wrong; both run.

## Consequences

Every proof in CLAUDE.md is a sandbox proof. The trial stops device reads after 2 hours, so Forge restarts it. The sandbox's API key setup needs config edits (`sandbox/Grant-SandboxApiKey.ps1`).

## Dependencies

Docker Desktop; the `inductiveautomation/ignition:8.3.6` image.

## Security implications

`gateway.allowed_host` and `server.py` enforce the boundary; the Host check stops DNS rebinding. The `p6-*` containers on port 9088 are never touched.

## Migration

None.

## Rollback

Delete the sandbox volume and start again.
