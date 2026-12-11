"""Give the sandbox's API key permission to read and write tags. Sandbox only.

Ignition 8.3.6 creates API keys only in the gateway web page, and a new key gets HTTP 403 for tag
reads and writes: the gateway's read and write permissions ask for Authenticated/Roles/Administrator,
which a key cannot hold. On the sandbox this was fixed by hand in three config files (see
sandbox/README.md, "API key"). This tool makes the same three changes:

1. security-levels: add the level Authenticated/StudioApi.
2. security-properties: let Authenticated/StudioApi read and write (next to Administrator).
3. api-token/<key>: give the key Authenticated/StudioApi.

It only adds; it never removes a level or a permission. Without --apply it only reports. It never
prints the key's token or hash. Run it through sandbox/Grant-SandboxApiKey.ps1, which mounts the
sandbox's own data volume and restarts the sandbox afterwards. Never use it on the Dev or QA
gateways: their owner decides their keys' levels.

    python tools/sandbox_api_key.py <ignition config dir> [--key NAME] [--apply]
"""

from __future__ import annotations

import argparse
import copy
import json
import sys
from pathlib import Path
from typing import Any

LEVEL = "StudioApi"
DESCRIPTION = "Sandbox only. Studio API key access."
GRANT = {"name": "Authenticated", "children": [{"name": LEVEL, "children": []}]}
MARKER = ("config", "resources", "core", "ignition")


def _find(nodes: list[dict[str, Any]], name: str) -> dict[str, Any] | None:
    return next((node for node in nodes if node.get("name") == name), None)


def _grants_level(levels: list[dict[str, Any]]) -> bool:
    """True when some Authenticated entry has the child StudioApi."""
    return any(entry.get("name") == "Authenticated" and _find(entry.get("children", []), LEVEL) for entry in levels)


def add_level(levels: dict[str, Any]) -> tuple[dict[str, Any], bool]:
    """security-levels/config.json: Authenticated gets a child StudioApi."""
    levels = copy.deepcopy(levels)
    authenticated = _find(levels.get("securityLevels", []), "Authenticated")
    if authenticated is None:
        raise ValueError("security-levels has no Authenticated level. Is this an Ignition 8.3 gateway?")
    children = authenticated.setdefault("children", [])
    if _find(children, LEVEL):
        return levels, False
    children.append({"name": LEVEL, "description": DESCRIPTION, "children": []})
    return levels, True


def grant_permissions(properties: dict[str, Any]) -> tuple[dict[str, Any], list[str]]:
    """security-properties/config.json: read and write permissions also accept Authenticated/StudioApi."""
    properties = copy.deepcopy(properties)
    changed = []
    for name in ("readPermissions", "writePermissions"):
        permission = properties.get(name)
        if not isinstance(permission, dict):
            raise ValueError(f"security-properties has no {name}.")
        levels = permission.setdefault("securityLevels", [])
        if not _grants_level(levels):
            levels.append(copy.deepcopy(GRANT))
            changed.append(name)
    return properties, changed


def grant_key(key: dict[str, Any]) -> tuple[dict[str, Any], bool]:
    """api-token/<key>/config.json: the key holds Authenticated/StudioApi."""
    key = copy.deepcopy(key)
    profile = key.get("profile")
    if not isinstance(profile, dict):
        raise ValueError("The key's config has no profile.")
    levels = profile.setdefault("securityLevels", [])
    if _grants_level(levels):
        return key, False
    authenticated = _find(levels, "Authenticated")
    if authenticated is None:
        levels.append({"name": "Authenticated", "description": "Represents a user who has been authenticated by the system.", "children": []})
        authenticated = levels[-1]
    authenticated.setdefault("children", []).append({"name": LEVEL, "description": DESCRIPTION, "children": []})
    return key, True


def pick_key(folder: Path, wanted: str | None) -> str:
    names = sorted(entry.name for entry in folder.iterdir() if (entry / "config.json").is_file()) if folder.is_dir() else []
    if wanted:
        if wanted not in names:
            raise ValueError(f"No API key named {wanted!r}. Keys: {', '.join(names) or 'none'}.")
        return wanted
    if len(names) == 1:
        return names[0]
    if not names:
        raise ValueError("The sandbox has no API key yet. Create one in the gateway web page first (README, section 3).")
    raise ValueError(f"The sandbox has {len(names)} API keys. Name one with --key: {', '.join(names)}.")


def run(root: Path, key_name: str | None, apply: bool) -> list[str]:
    if tuple(root.parts[-4:]) != MARKER:
        raise ValueError(f"{root} is not an Ignition config folder (.../config/resources/core/ignition).")
    name = pick_key(root / "api-token", key_name)
    files = {
        "levels": root / "security-levels" / "config.json",
        "properties": root / "security-properties" / "config.json",
        "key": root / "api-token" / name / "config.json",
    }
    data = {part: json.loads(path.read_text(encoding="utf-8")) for part, path in files.items()}
    levels, level_added = add_level(data["levels"])
    properties, granted = grant_permissions(data["properties"])
    key, key_granted = grant_key(data["key"])

    report = [f"API key: {name}"]
    report.append(("Add" if level_added else "Already there:") + f" level Authenticated/{LEVEL}")
    for permission in ("readPermissions", "writePermissions"):
        report.append(("Grant" if permission in granted else "Already granted:") + f" {permission} to Authenticated/{LEVEL}")
    report.append(("Give" if key_granted else "Already has:") + f" the key Authenticated/{LEVEL}")
    if data["key"]["profile"].get("secureChannelRequired"):
        report.append("Note: the key requires a secure connection. The sandbox is plain HTTP, so make the key again with 'Require secure connections' unticked.")

    changes = {"levels": (levels, level_added), "properties": (properties, bool(granted)), "key": (key, key_granted)}
    pending = [part for part, (_, changed) in changes.items() if changed]
    if not pending:
        report.append("Nothing to change.")
    elif not apply:
        report.append("Dry run: nothing written. Run again with -Apply (or --apply) to write these changes.")
    else:
        for part in pending:
            files[part].write_text(json.dumps(changes[part][0], indent=2) + "\n", encoding="utf-8")
        report.append(f"Written: {', '.join(str(files[part].relative_to(root)) for part in pending)}. Restart the sandbox gateway.")
    return report


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("root", type=Path, help="The gateway's data/config/resources/core/ignition folder")
    parser.add_argument("--key", help="The API key's name, when the sandbox has more than one")
    parser.add_argument("--apply", action="store_true", help="Write the changes (default: report only)")
    args = parser.parse_args(argv)
    try:
        lines = run(args.root, args.key, args.apply)
    except (ValueError, OSError, json.JSONDecodeError) as exc:
        print(f"Stopped: {exc}", file=sys.stderr)
        return 1
    print("\n".join(lines))
    return 0


if __name__ == "__main__":
    sys.exit(main())
