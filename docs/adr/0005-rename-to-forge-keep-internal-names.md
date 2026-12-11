# ADR 0005: Rename the product to Forge, keep internal names

Status: Accepted, 11 December 2026.

## Problem

The directive renames UDT Studio to Forge — Engineering Workbench. A full rename would touch the package, Docker project, volumes, gateway folders and saved-file formats.

## Alternatives

- Rename everything, including `dcstudio`, the compose project and the formats.
- Rename what users see, and keep internal names with a fallback for settings.

## Selected approach

Users see Forge everywhere. The package `dcstudio`, the compose project and volume, `_StudioVerify`, `StudioFaceplates`, the `dcstudio-*/1` formats and browser storage keys stay. Settings are `FORGE_*` with `DCSTUDIO_*` still read. The original round icon stays.

## Reasoning

Renaming the compose project would start an empty sandbox and lose its API key; renaming formats would make saved work unreadable. Users never see these names.

## Consequences

Two names exist in the code. [MIGRATION.md](../MIGRATION.md) lists every kept name and why; new code uses Forge in text and keeps the existing identifiers.

## Dependencies

None.

## Security implications

None: no secret or boundary changed.

## Migration

None needed by users; see MIGRATION.md.

## Rollback

Revert the rename commit; settings fall back either way.
