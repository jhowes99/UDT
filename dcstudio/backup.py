"""Read UDT definitions out of an Ignition 8.3 gateway backup (.gwbk).

A backup also holds the gateway's internal database, certificates, and
credentials. Only the tag-type-definition resources are opened here, and the
backup itself is never written anywhere.
"""

from __future__ import annotations

import io
import json
import zipfile
from typing import Any

TYPES_PREFIX = "config/resources/core/ignition/tag-type-definition/"
MAX_ENTRY = 50_000_000
MAX_TOTAL = 200_000_000


class BackupError(ValueError):
    pass


def read_backup_types(data: bytes) -> dict[str, dict[str, Any]]:
    """UDT documents by tag provider, each shaped like a Designer export of _types_."""

    try:
        archive = zipfile.ZipFile(io.BytesIO(data))
    except zipfile.BadZipFile as exc:
        raise BackupError("This is not a gateway backup. A .gwbk file is a zip archive.") from exc
    providers: dict[str, dict[str, Any]] = {}
    total = 0
    with archive:
        entries = [info for info in archive.infolist() if info.filename.startswith(TYPES_PREFIX) and info.filename.endswith("/udts.json")]
        if not entries:
            raise BackupError("The backup has no UDT definitions. Is it from an Ignition 8.3 gateway?")
        for info in sorted(entries, key=lambda item: item.filename):
            if info.file_size > MAX_ENTRY:
                raise BackupError(f"{info.filename} is larger than {MAX_ENTRY // 1_000_000} MB.")
            total += info.file_size
            if total > MAX_TOTAL:
                raise BackupError("The UDT definitions in this backup are too large to read.")
            parts = info.filename[len(TYPES_PREFIX):].split("/")
            provider, folders = parts[0], parts[1:-1]
            try:
                nodes = json.loads(archive.read(info))
            except json.JSONDecodeError as exc:
                raise BackupError(f"{info.filename} is not valid JSON: {exc}") from exc
            if not isinstance(nodes, list) or not nodes:
                continue
            document = providers.setdefault(provider, {"name": "_types_", "tagType": "Folder", "tags": []})
            siblings = document["tags"]
            for name in folders:
                folder = next((item for item in siblings if item.get("name") == name and item.get("tagType") == "Folder"), None)
                if folder is None:
                    folder = {"name": name, "tagType": "Folder", "tags": []}
                    siblings.append(folder)
                siblings = folder["tags"]
            for node in nodes:
                if isinstance(node, dict):
                    siblings.append({"tagType": "UdtType", **node} if "tagType" not in node else node)
    return providers
