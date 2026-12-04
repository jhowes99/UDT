"""Where each device address came from, and who checked it.

An address parameter (Addr_, Obj_, Oid_) holds a value taken from a
manufacturer's register map, MIB, or BACnet points list. For each UDT and
parameter this file keeps the document the value came from (name, SHA-256,
page, line) and the person who compared it against that document.

A record is always checked against the parameter's current value. If the value
changes after sign-off, the address is unverified again. Nothing here decides
an address is right. A person does, by name.
"""

from __future__ import annotations

import json
from datetime import datetime
from pathlib import Path
from typing import Any

FORMAT = "dcstudio-addresses/1"
ADDRESS_PREFIXES = ("Addr_", "Obj_", "Oid_")
VERIFIED = "verified"
UNVERIFIED = "unverified"
CHANGED = "changed"
NO_SOURCE = "no-source"
MAX_LINE = 300


class AddressError(ValueError):
    pass


def is_address(key: str) -> bool:
    return key.startswith(ADDRESS_PREFIXES)


def sidecar(path: Path) -> Path:
    return path.with_name(path.stem + ".addresses.json")


def point_name(key: str) -> str:
    """Addr_Input_VoltageL1 -> Input_VoltageL1, the member path with / as _."""

    for prefix in ADDRESS_PREFIXES:
        if key.startswith(prefix):
            return key[len(prefix):]
    return key


class AddressBook:
    def __init__(self, path: Path, fallback: Path | None = None):
        self.path = path
        start = path if path.exists() else fallback
        self.records: dict[str, dict[str, dict[str, Any]]] = {}
        if start and start.exists():
            data = json.loads(start.read_text(encoding="utf-8"))
            if data.get("format") != FORMAT:
                raise AddressError(f"{start} is not an address record file.")
            self.records = {str(t): {str(k): dict(v) for k, v in keys.items()} for t, keys in data.get("records", {}).items()}

    def get(self, type_id: str, key: str) -> dict[str, Any] | None:
        return self.records.get(type_id, {}).get(key)

    def status(self, type_id: str, key: str, value: Any) -> str:
        record = self.get(type_id, key)
        if not record:
            return NO_SOURCE
        if str(record.get("value")) != str(value):
            return CHANGED
        return VERIFIED if record.get("status") == VERIFIED else UNVERIFIED

    def record(self, type_id: str, key: str, value: Any, source: dict[str, Any]) -> dict[str, Any]:
        if not is_address(key):
            raise AddressError(f"{key} is not an address parameter. Address parameters start with Addr_, Obj_, or Oid_.")
        document = str(source.get("document") or "").strip()
        if not document:
            raise AddressError("Name the document the address came from, for example the register map file.")
        if str(value).strip() == "":
            raise AddressError("An empty value has no source to record.")
        page = source.get("page")
        entry = {
            "value": str(value),
            "status": UNVERIFIED,
            "source": {
                "document": document[:200],
                "sha256": str(source.get("sha256") or "")[:64],
                "page": int(page) if isinstance(page, (int, float)) or str(page or "").isdigit() else None,
                "line": str(source.get("line") or "")[:MAX_LINE],
                "kind": str(source.get("kind") or "")[:40],
            },
            "recordedAt": _now(),
        }
        self.records.setdefault(type_id, {})[key] = entry
        self.save()
        return entry

    def verify(self, type_id: str, keys: list[str], by: str, current: dict[str, Any], note: str = "") -> list[str]:
        """Sign off addresses a person compared against their source documents."""

        name = str(by or "").strip()
        if len(name) < 2:
            raise AddressError("Sign-off needs the name of the person who checked the addresses.")
        problems = []
        for key in keys:
            record = self.get(type_id, key)
            if not record:
                problems.append(f"{key} has no source document recorded.")
            elif str(record.get("value")) != str(current.get(key)):
                problems.append(f"{key} changed after its source was recorded. Record the source again.")
        if problems:
            raise AddressError(" ".join(problems))
        at = _now()
        for key in keys:
            record = self.records[type_id][key]
            record.update(status=VERIFIED, verifiedBy=name[:120], verifiedAt=at, note=str(note or "")[:300])
        self.save()
        return keys

    def forget(self, type_id: str, key: str) -> None:
        if self.records.get(type_id, {}).pop(key, None) is not None:
            self.save()

    def as_dict(self) -> dict[str, Any]:
        return {"format": FORMAT, "records": self.records}

    def save(self) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        temp = self.path.with_suffix(".tmp")
        temp.write_text(json.dumps(self.as_dict(), indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        temp.replace(self.path)


def unverified_addresses(types: dict, book: AddressBook | None) -> list[dict[str, Any]]:
    """Every filled address parameter that no one has signed off at its current value."""

    from dcstudio.ignition import parameter_keys

    found = []
    for type_id, node in types.items():
        for key, spec in parameter_keys(node).items():
            value = spec.get("value") if isinstance(spec, dict) else None
            if not is_address(key) or value in (None, ""):
                continue
            state = book.status(type_id, key, value) if book else NO_SOURCE
            if state != VERIFIED:
                found.append({"where": type_id, "parameter": key, "value": str(value), "status": state})
    return found


def _now() -> str:
    return datetime.now().astimezone().isoformat(timespec="seconds")
