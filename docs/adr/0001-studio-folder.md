# ADR 0001: Studio work lives in UDT

## Problem

The deployment scripts and the future studio have different risks. A UDT experiment must not change firewall, JVM, or RBAC behavior.

## Alternatives

- Build the studio inside `ignition-datacenter-automation`.
- Build the studio in a new `UDT` folder and leave the scripts untouched.

## Selected approach

`UDT` holds the studio. The PowerShell repo stays the deployment baseline.

## Reasoning

The script repo is already a reviewed operational tool. The studio does not yet have a gateway proof. Mixing them would make a studio change look like a deployment change.

## Consequences

Agents must not "clean up" the PowerShell from this folder. Shared ideas, such as the site manifest, get an explicit task before either side changes.

## Dependencies

None yet. A later package step may read a site manifest. It must not require this folder to run the scripts.

## Security implications

Studio exports stay local. They do not gain the firewall script's admin path by living beside it.

## Migration

Move a studio feature into the deployment repo only when a deployment task needs it.

## Rollback

Delete or ignore `UDT`. The scripts do not import it.
