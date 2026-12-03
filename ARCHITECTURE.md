# Architecture

## Now

Two trees:

| Tree | Role |
|---|---|
| `ignition-datacenter-automation` | PowerShell that checks a site manifest and can write JVM settings, a HiveMQ review file, hashed RBAC, and firewall rules. It does not build UDTs. |
| `UDT` | Studio code. Imports Ignition tag JSON, keeps unknown properties, and matches UDT definitions to an equipment contract. |

Ignition tag JSON is parsed into a tree (`name`, `tagType`, remaining properties, children). Export rebuilds that tree. Equality is structural, including properties this code does not interpret.

A UDT type id is the folder path under `_types_` plus the type name. That matches ids already stored on `typeId`, such as `UPS/Base/UPS_Base`.

The equipment contract in `library/equipment` is separate. Matching never treats the UDT name as proof. Classifications:

1. `exact_match`
2. `compatible_through_parameterization`
3. `compatible_through_manufacturer_mapping`
4. `compatible_through_approved_extension`
5. `requires_new_inherited_definition`
6. `requires_new_equipment_definition`
7. `insufficient_information`

`requires_new_equipment_definition` is reserved for a later rule that has a positive reason to open a new family. This slice uses `insufficient_information` when the required points are absent, because absence is not enough information to design a new standard.

Production export is a flag on the match result. It is true only for an exact match to an approved definition. Nothing in this slice applies that export to a gateway.

## Next, when the tests above stay green

A visual editor that reads the same model the CLI uses. Then faceplate bindings to the contract. Then a sandbox gateway check. Central and Edge come after a document has survived that sandbox.

## Not decided here

Central's API, Edge edition limits, manufacturer register maps, and which Perspective views are approved. See the open list in the datacenter README and in [UDT.md](UDT.md).
