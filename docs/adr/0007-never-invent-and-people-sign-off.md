# ADR 0007: Unknown stays unknown, and only people approve

Status: Accepted, 3 December 2026.

## Problem

A register address, OID or OPC path that looks plausible but is wrong reads wrong values from real equipment. A tool that fills gaps, or approves its own output, makes that likely.

## Alternatives

- Fill gaps from typical values or similar equipment.
- Keep every unknown visible, record the source of every value, and let only a named person approve a definition or sign off an address.

## Selected approach

Addresses carry their source document; an unknown value stays empty and is flagged. `match.py` never treats a name as evidence. Approvals and sign-offs need a person's name, through the UI. Simulators serve DEMONSTRATION values only.

## Reasoning

It is what lets a QA engineer trust what Forge says, and it keeps Forge from implying a readiness nobody has confirmed.

## Consequences

The library has unknowns, and nothing is production-ready until people do the sign-offs. Agents and scripts are told the same in CLAUDE.md and AGENTS.md.

## Dependencies

None.

## Security implications

No code path approves or signs off.

## Migration

None.

## Rollback

None.
