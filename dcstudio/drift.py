"""Drift: how the UDTs on a gateway differ from the working copy. Read only.

The gateway's export lists inherited members as bare placeholders (name and
tagType only). Those are not differences and are dropped before comparing.
The studio's own sandbox folder, _StudioVerify, is ignored. A UDT that exists
only on the gateway is reported, never removed.
"""

from __future__ import annotations

import copy
from typing import Any

from dcstudio.diff import diff_documents, summarize
from dcstudio.gateway import _is_stub
from dcstudio.ignition import IgnitionNode, parse_document

VERIFY_FOLDER = "_StudioVerify"


def gateway_types(export: dict[str, Any]) -> IgnitionNode:
    types = next((node for node in export.get("tags", []) if node.get("name") == "_types_"), None)
    tags = copy.deepcopy(types.get("tags", []) if types else [])
    tags = [node for node in tags if node.get("name") != VERIFY_FOLDER]
    for node in tags:
        _strip(node, False)
    return parse_document({"name": "_types_", "tagType": "Folder", "tags": tags})


def _strip(node: dict[str, Any], inside_type: bool) -> None:
    inside = inside_type or node.get("tagType") == "UdtType"
    children = node.get("tags")
    if not children:
        return
    if inside:
        children = [child for child in children if not _is_stub(child)]
    for child in children:
        _strip(child, inside)
    node["tags"] = children


def drift(export: dict[str, Any], working: IgnitionNode) -> dict[str, Any]:
    changes = diff_documents(gateway_types(export), working)
    only_gateway = [c["type"] for c in changes if c["kind"] == "type-removed"]
    not_on_gateway = [c["type"] for c in changes if c["kind"] == "type-added"]
    changed = [c for c in changes if c["kind"] not in {"type-removed", "type-added"}]
    return {
        "changes": changed,
        "summary": summarize(changed),
        "onlyOnGateway": only_gateway,
        "notOnGateway": not_on_gateway,
        "changedTypes": sorted({c["type"] for c in changed}),
    }
