"""What changed between two UDT documents, per type, parameter, and member.

Reads like a reviewer would say it: "UPS_Modbus: LoadPercent dataType Float4 ->
Float8", not a JSON line diff. Only what is set on each type is compared, so an
inherited value shows up once, on the type that changed it.
"""

from __future__ import annotations

from typing import Any

from dcstudio.ignition import IgnitionNode, index_types, members_of, parameter_keys

SKIP_PROPS = {"tags", "name", "tagType"}


def diff_documents(before: IgnitionNode, after: IgnitionNode) -> list[dict[str, Any]]:
    old, new = index_types(before), index_types(after)
    changes: list[dict[str, Any]] = []

    def add(type_id: str, kind: str, what: str = "", before_value: Any = None, after_value: Any = None) -> None:
        changes.append({"type": type_id, "kind": kind, "what": what, "before": before_value, "after": after_value})

    for type_id in sorted(set(old) | set(new)):
        if type_id not in new:
            add(type_id, "type-removed")
            continue
        if type_id not in old:
            add(type_id, "type-added", "inherits " + (new[type_id].type_id or "nothing"))
            continue
        a, b = old[type_id], new[type_id]
        if (a.type_id or "") != (b.type_id or ""):
            add(type_id, "parent", "Parent Data Type", a.type_id or None, b.type_id or None)
        for key in sorted(set(a.props) | set(b.props)):
            if key in SKIP_PROPS or key in {"parameters", "typeId"}:
                continue
            if a.props.get(key) != b.props.get(key):
                add(type_id, "type-property", key, a.props.get(key), b.props.get(key))
        pa, pb = parameter_keys(a), parameter_keys(b)
        for key in sorted(set(pa) | set(pb)):
            if key not in pb:
                add(type_id, "parameter-removed", key, _value(pa[key]))
            elif key not in pa:
                add(type_id, "parameter-added", key, None, _value(pb[key]))
            elif pa[key] != pb[key]:
                add(type_id, "parameter-changed", key, _value(pa[key]), _value(pb[key]))
        ma = {m.path: m for m in members_of(a)}
        mb = {m.path: m for m in members_of(b)}
        for path in sorted(set(ma) | set(mb)):
            if path not in mb:
                add(type_id, "member-removed", path)
            elif path not in ma:
                add(type_id, "member-added", path, None, _summary(mb[path].props))
            else:
                for key in sorted(set(ma[path].props) | set(mb[path].props)):
                    if key in SKIP_PROPS:
                        continue
                    if ma[path].props.get(key) != mb[path].props.get(key):
                        add(type_id, "member-changed", f"{path} {key}", ma[path].props.get(key), mb[path].props.get(key))
    return changes


def summarize(changes: list[dict[str, Any]]) -> dict[str, int]:
    out: dict[str, int] = {}
    for change in changes:
        out[change["kind"]] = out.get(change["kind"], 0) + 1
    return out


def _value(spec: Any) -> Any:
    return spec.get("value") if isinstance(spec, dict) else spec


def _summary(props: dict[str, Any]) -> str:
    parts = [str(props.get(key)) for key in ("dataType", "valueSource") if props.get(key)]
    return " ".join(parts) or "inherits its settings"
