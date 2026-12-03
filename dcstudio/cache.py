"""Versioned local engineering cache.

The cache is one file, `cache.json`, in a folder. A sync writes the new state
to `cache.json.tmp` and swaps it in with an atomic replace, so a sync that is
interrupted leaves the previous file whole. Before each swap the previous file
is copied to `snapshots/` as last-known-good. The newest few are kept.

Conflict policy: a record holding an approved local change is never
overwritten by a sync. If the upstream version moved since the local change
was based on it, the record is reported as a conflict and both versions are
kept. `take-remote` replaces local changes only when the caller asks for it.
"""

from __future__ import annotations

import json
import os
import shutil
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Callable

from dcstudio.central import checksum

FORMAT = "dcstudio-cache/1"
KEEP_SNAPSHOTS = 3
POLICIES = frozenset({"keep-local", "take-remote"})


def _now() -> datetime:
    return datetime.now(timezone.utc)


def _stamp(moment: datetime) -> str:
    return moment.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _parse(stamp: str) -> datetime:
    return datetime.strptime(stamp, "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=timezone.utc)


class Cache:
    def __init__(self, folder: Path, clock: Callable[[], datetime] = _now, ttl: timedelta = timedelta(days=7)):
        self.folder = folder
        self.clock = clock
        self.ttl = ttl
        self.path = folder / "cache.json"
        self.tmp = folder / "cache.json.tmp"
        self.snapshots = folder / "snapshots"
        self.recovered = False
        folder.mkdir(parents=True, exist_ok=True)
        if self.tmp.exists():
            self.tmp.unlink()
            self.recovered = True

    def load(self) -> dict[str, Any]:
        if not self.path.exists():
            return {"format": FORMAT, "lastSync": None, "records": {}}
        data = json.loads(self.path.read_text(encoding="utf-8"))
        if data.get("format") != FORMAT:
            raise ValueError(f"{self.path} is not a {FORMAT} file.")
        return data

    def _write(self, data: dict[str, Any], before_replace: Callable[[], None] | None = None) -> None:
        self.tmp.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        if before_replace is not None:
            before_replace()
        if self.path.exists():
            self.snapshots.mkdir(exist_ok=True)
            existing = sorted(self.snapshots.glob("cache-*.json"))
            number = int(existing[-1].stem.split("-")[1]) + 1 if existing else 1
            shutil.copyfile(self.path, self.snapshots / f"cache-{number:06d}.json")
            for old in sorted(self.snapshots.glob("cache-*.json"))[:-KEEP_SNAPSHOTS]:
                old.unlink()
        os.replace(self.tmp, self.path)

    def sync(
        self,
        records: list[dict[str, Any]],
        source_system: str,
        full: bool = False,
        policy: str = "keep-local",
        before_replace: Callable[[], None] | None = None,
    ) -> dict[str, Any]:
        if policy not in POLICIES:
            raise ValueError(f"Conflict policy must be one of {sorted(POLICIES)}.")
        data = self.load()
        now = _stamp(self.clock())
        expires = _stamp(self.clock() + self.ttl)
        stored = data["records"]
        report: dict[str, list[str]] = {"added": [], "updated": [], "unchanged": [], "conflicts": [], "keptLocal": [], "removedUpstream": []}
        seen: set[str] = set()
        for record in records:
            key = f"{record['resourceType']}/{record['id']}"
            seen.add(key)
            incoming = {
                "id": record["id"],
                "resourceType": record["resourceType"],
                "sourceSystem": source_system,
                "sourceVersion": str(record["version"]),
                "schemaVersion": str(record["schemaVersion"]),
                "approvalStatus": record["approvalStatus"],
                "dependencies": list(record.get("dependencies", [])),
                "checksum": checksum(record["payload"]),
                "payload": record["payload"],
                "syncedAt": now,
                "expiresAt": expires,
                "mock": bool(record.get("mock", False)),
            }
            current = stored.get(key)
            if current is None:
                stored[key] = incoming
                report["added"].append(key)
                continue
            local = current.get("localChange")
            if local and policy == "keep-local":
                if incoming["sourceVersion"] != local["baseVersion"]:
                    current["upstream"] = incoming
                    report["conflicts"].append(key)
                else:
                    current["syncedAt"] = now
                    current["expiresAt"] = expires
                    report["keptLocal"].append(key)
                continue
            if current["checksum"] == incoming["checksum"] and current["sourceVersion"] == incoming["sourceVersion"]:
                current["syncedAt"] = now
                current["expiresAt"] = expires
                current.pop("removedUpstream", None)
                report["unchanged"].append(key)
            else:
                stored[key] = incoming
                report["updated"].append(key)
        if full:
            for key, current in stored.items():
                if key not in seen and current.get("sourceSystem") == source_system:
                    current["removedUpstream"] = True
                    report["removedUpstream"].append(key)
        data["lastSync"] = {"at": now, "sourceSystem": source_system, "full": full, "policy": policy}
        self._write(data, before_replace)
        return {key: sorted(value) for key, value in report.items()}

    def set_local(self, key: str, payload: Any, approved_by: str, reason: str) -> None:
        if not approved_by.strip() or not reason.strip():
            raise ValueError("A local change needs an approver reference and a reason.")
        data = self.load()
        current = data["records"].get(key)
        if current is None:
            raise KeyError(f"{key} is not in the cache.")
        current["localChange"] = {"baseVersion": current["sourceVersion"], "approvedBy": approved_by, "reason": reason}
        current["payload"] = payload
        current["checksum"] = checksum(payload)
        self._write(data)

    def status(self) -> dict[str, Any]:
        data = self.load()
        now = self.clock()
        rows = []
        for key, record in sorted(data["records"].items()):
            flags = []
            if _parse(record["expiresAt"]) <= now:
                flags.append("stale")
            if checksum(record["payload"]) != record["checksum"]:
                flags.append("checksum-mismatch")
            if record.get("localChange"):
                flags.append("local-change")
            if record.get("upstream"):
                flags.append("conflict")
            if record.get("removedUpstream"):
                flags.append("removed-upstream")
            if record.get("mock"):
                flags.append("mock")
            rows.append({"key": key, "sourceVersion": record["sourceVersion"], "approvalStatus": record["approvalStatus"], "flags": flags})
        return {
            "lastSync": data["lastSync"],
            "recoveredInterruptedSync": self.recovered,
            "snapshots": sorted(path.name for path in self.snapshots.glob("cache-*.json")) if self.snapshots.exists() else [],
            "records": rows,
            "integrityOk": not any("checksum-mismatch" in row["flags"] for row in rows),
        }

    def restore_last_good(self) -> str:
        snapshots = sorted(self.snapshots.glob("cache-*.json")) if self.snapshots.exists() else []
        if not snapshots:
            raise FileNotFoundError("There is no last-known-good snapshot.")
        shutil.copyfile(snapshots[-1], self.tmp)
        os.replace(self.tmp, self.path)
        return snapshots[-1].name
