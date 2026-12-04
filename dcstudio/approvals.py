"""People approve equipment definitions. This file records who, when, and why.

An approval changes one definition file from draft to approved and adds an
entry to library/approvals/equipment-approvals.json with the person's name,
the time, the reason, and a SHA-256 of the contract that was approved. A
revoke puts it back to draft the same way. Nothing in the studio approves on
its own. If the generator later changes a contract, the approval is voided.
"""

from __future__ import annotations

import hashlib
import json
from datetime import datetime
from pathlib import Path
from typing import Any

from dcstudio.equipment import definition_from_dict

FORMAT = "dcstudio-approvals/1"


class ApprovalError(ValueError):
    pass


def log_path(equipment_dir: Path) -> Path:
    return equipment_dir.parent / "approvals" / "equipment-approvals.json"


def _files(equipment_dir: Path) -> list[Path]:
    return sorted(equipment_dir.rglob("*.json"))


def contract_hash(value: dict[str, Any]) -> str:
    contract = {key: item for key, item in value.items() if key != "approvalStatus"}
    return hashlib.sha256(json.dumps(contract, sort_keys=True, ensure_ascii=False).encode("utf-8")).hexdigest()


def history(equipment_dir: Path) -> list[dict[str, Any]]:
    path = log_path(equipment_dir)
    if not path.exists():
        return []
    data = json.loads(path.read_text(encoding="utf-8"))
    if data.get("format") != FORMAT:
        raise ApprovalError(f"{path} is not an approvals log.")
    return list(data.get("entries", []))


def _find(equipment_dir: Path, definition_id: str) -> tuple[Path, dict[str, Any]]:
    for path in _files(equipment_dir):
        value = json.loads(path.read_text(encoding="utf-8"))
        if value.get("id") == definition_id:
            return path, value
    raise ApprovalError(f"No equipment definition {definition_id!r}.")


def decide(equipment_dir: Path, definition_id: str, action: str, by: str, reason: str, confirmed: bool) -> dict[str, Any]:
    if action not in {"approve", "revoke"}:
        raise ApprovalError("Action must be approve or revoke.")
    name = str(by or "").strip()
    why = str(reason or "").strip()
    if len(name) < 2:
        raise ApprovalError("An approval needs the full name of the person making it.")
    if len(why) < 10:
        raise ApprovalError("Say why in a sentence, for example which review or standard it was checked against.")
    if not confirmed:
        raise ApprovalError("Tick the box that confirms you reviewed the point list.")
    path, value = _find(equipment_dir, definition_id)
    definition_from_dict(value, source=str(path))
    current = value.get("approvalStatus")
    target = "approved" if action == "approve" else "draft"
    if action == "approve" and current != "draft":
        raise ApprovalError(f"{definition_id} is {current}. Only a draft can be approved.")
    if action == "revoke" and current != "approved":
        raise ApprovalError(f"{definition_id} is {current}, not approved.")
    entry = {
        "definition": definition_id,
        "version": value.get("version"),
        "action": action,
        "from": current,
        "to": target,
        "by": name[:120],
        "reason": why[:500],
        "at": datetime.now().astimezone().isoformat(timespec="seconds"),
        "contractSha256": contract_hash(value),
    }
    value["approvalStatus"] = target
    temp = path.with_suffix(".tmp")
    temp.write_text(json.dumps(value, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    temp.replace(path)
    log = log_path(equipment_dir)
    log.parent.mkdir(parents=True, exist_ok=True)
    entries = history(equipment_dir) + [entry]
    log.write_text(json.dumps({"format": FORMAT, "entries": entries}, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return entry
