# ADR 0004: The shared Dev and QA gateways are off until a person sets them up

Status: Accepted, 10 December 2026.

## Problem

Dev and QA hold the most up-to-date UDTs from all of the team's projects. The team wants to pull from them read only and compare with them, but they are shared gateways with other people's work on them, and their addresses must not be published.

## Alternatives

- Treat Dev and QA like the sandbox.
- Leave them out entirely.
- Name them, keep them off until a person gives each an address and its own key, and limit what Forge may do there.

## Selected approach

Named gateways in `gateways.py`. The address comes from `.env` (`DEV_GATEWAY_URL`, `QA_GATEWAY_URL`), must be a private IPv4 address, not a host name, not port 9088; the key is that gateway's own, in `sandbox/secrets/`. Without both, Forge refuses them.

## Reasoning

It gives the team the comparison it asked for without letting a typo, DNS or a copied key point Forge at the wrong gateway. Keeping addresses in `.env` keeps them out of git.

## Consequences

Forge only reads from Dev and QA; it never imports, writes or deletes there. Verify & build, simulator proofs and the Test bench still run only on the sandbox. Forge never restarts, resets the trial on, changes security on, or empties a provider on Dev or QA.

## Dependencies

A key from each gateway's owner, at the security level the owner chooses.

## Security implications

A host name is refused so company DNS cannot redirect Forge. Each gateway's key is separate.

## Migration

None: an old `.env` without the addresses leaves them off.

## Rollback

Remove the addresses from `.env`.
