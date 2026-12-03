"""Site equipment, parameter precedence, approved overrides, and site compare.

Parameter precedence, lowest to highest. A later layer replaces an earlier one
and the winning layer is recorded as the value's source:

1. `udt`: the default on the Ignition UDT definition chain.
2. `definition`: the approved equipment definition's default.
3. `site`: the site-wide default in the site file.
4. `instance`: the value on one piece of equipment.

A member property change is an override, not a parameter. An override applies
only when it is approved, names the value it replaces, and that value is still
the current one. Two overrides on the same member property conflict, and
neither applies.
"""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from dcstudio.equipment import EquipmentDefinition
from dcstudio.ignition import IgnitionNode, effective_node, parameter_keys
from dcstudio.match import match_against
from dcstudio.validation import BLOCKING, ERROR, INFO, WARNING, Issue, validate_types

OVERRIDE_FIELDS = ("member", "property", "original", "value", "reason", "scope", "approvalStatus", "approvedBy", "effectiveVersion")
PROTECTED_PROPERTIES = frozenset({"name", "tagType", "typeId", "tags"})
TARGETS = frozenset({"standard", "edge"})


@dataclass
class ResolvedParameter:
    value: Any
    source: str
    data_type: str | None


@dataclass
class ResolvedEquipment:
    id: str
    definition_id: str
    type_id: str
    folder: str
    parameters: dict[str, ResolvedParameter]
    overrides: list[dict[str, Any]]
    classification: str | None = None

    def as_dict(self) -> dict[str, Any]:
        return {
            "id": self.id,
            "definitionId": self.definition_id,
            "udtType": self.type_id,
            "folder": self.folder,
            "classification": self.classification,
            "parameters": {
                name: {"value": item.value, "source": item.source, "dataType": item.data_type}
                for name, item in self.parameters.items()
            },
            "overrides": self.overrides,
        }


@dataclass
class SitePlan:
    site_id: str
    target: str
    tag_provider: str
    synthetic: bool
    library_versions: dict[str, str]
    equipment: list[ResolvedEquipment] = field(default_factory=list)
    issues: list[Issue] = field(default_factory=list)


def load_site(path: Path) -> dict[str, Any]:
    data = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(data, dict):
        raise ValueError(f"{path} must hold a JSON object.")
    return data


def resolve_site(
    site: dict[str, Any],
    document: IgnitionNode,
    types: dict[str, IgnitionNode],
    definitions: list[EquipmentDefinition],
) -> SitePlan:
    issues: list[Issue] = []
    for key in ("schemaVersion", "siteId", "equipment"):
        if key not in site:
            issues.append(Issue(BLOCKING, "site-field", f"Site file is missing {key}.", "site"))
    if any(issue.severity == BLOCKING for issue in issues):
        return SitePlan(str(site.get("siteId", "")), "standard", "default", bool(site.get("synthetic")), {}, [], issues)

    target = str(site.get("target", "standard"))
    if target not in TARGETS:
        issues.append(Issue(BLOCKING, "site-target", f"Target {target!r} is not one of {sorted(TARGETS)}.", "site"))
        target = "standard"
    plan = SitePlan(
        site_id=str(site["siteId"]),
        target=target,
        tag_provider=str(site.get("tagProvider", "default")),
        synthetic=bool(site.get("synthetic", False)),
        library_versions={str(k): str(v) for k, v in (site.get("libraryVersions") or {}).items()},
        issues=issues,
    )
    if plan.synthetic:
        issues.append(Issue(INFO, "synthetic", "Site is marked synthetic. It is demonstration data, not a real building.", "site"))

    used_types = sorted({str(item.get("udtType", "")) for item in site["equipment"] if item.get("udtType") in types})
    type_issues = validate_types(document, {key: types[key] for key in used_types}, target)
    issues.extend(type_issues)

    by_id = {item.id: item for item in definitions}
    site_defaults = site.get("defaults") or {}
    seen: set[str] = set()
    for raw in site["equipment"]:
        equipment_id = str(raw.get("id", "")).strip()
        where = f"equipment/{equipment_id or '?'}"
        if not equipment_id:
            issues.append(Issue(ERROR, "equipment-id", "Equipment entry has no id.", where))
            continue
        if equipment_id in seen:
            issues.append(Issue(ERROR, "equipment-duplicate", f"Equipment id {equipment_id} appears more than once.", where))
            continue
        seen.add(equipment_id)
        resolved = _resolve_equipment(raw, equipment_id, where, plan, types, by_id, site_defaults, issues)
        if resolved is not None:
            plan.equipment.append(resolved)
    return plan


def _resolve_equipment(
    raw: dict[str, Any],
    equipment_id: str,
    where: str,
    plan: SitePlan,
    types: dict[str, IgnitionNode],
    by_id: dict[str, EquipmentDefinition],
    site_defaults: dict[str, Any],
    issues: list[Issue],
) -> ResolvedEquipment | None:
    definition_id = str(raw.get("definitionId", ""))
    type_id = str(raw.get("udtType", ""))
    definition = by_id.get(definition_id)
    if definition is None:
        issues.append(Issue(ERROR, "definition-missing", f"Equipment definition {definition_id!r} is not in the library.", where))
        return None
    if type_id not in types:
        issues.append(Issue(ERROR, "udt-missing", f"UDT type {type_id!r} is not in the type document.", where))
        return None

    pinned = plan.library_versions.get(definition_id)
    if pinned is None:
        issues.append(Issue(ERROR, "version-unpinned", f"libraryVersions does not pin {definition_id}.", where))
    elif pinned != definition.version:
        issues.append(
            Issue(ERROR, "version-mismatch", f"Site pins {definition_id} {pinned}. The library has {definition.version}.", where)
        )

    node = effective_node(types, type_id)
    match = match_against(type_id, node, definition)
    if not match.production_export_allowed:
        issues.append(
            Issue(
                ERROR,
                "not-production-match",
                f"{type_id} against {definition_id} is {match.classification}. Production export needs an exact match to an approved definition.",
                where,
            )
        )

    parameters = _resolve_parameters(raw, node, definition, site_defaults, where, issues)
    overrides = _check_overrides(raw.get("overrides") or [], node, where, issues)
    folder = str(raw.get("folder", "")).strip("/")
    if any(not part.strip() for part in folder.split("/")) and folder:
        issues.append(Issue(ERROR, "folder", f"Folder {folder!r} has an empty segment.", where))
    return ResolvedEquipment(
        id=equipment_id,
        definition_id=definition_id,
        type_id=type_id,
        folder=folder,
        parameters=parameters,
        overrides=overrides,
        classification=match.classification,
    )


def _resolve_parameters(
    raw: dict[str, Any],
    node: IgnitionNode,
    definition: EquipmentDefinition,
    site_defaults: dict[str, Any],
    where: str,
    issues: list[Issue],
) -> dict[str, ResolvedParameter]:
    declared = parameter_keys(node)
    resolved: dict[str, ResolvedParameter] = {}
    for name, spec in declared.items():
        data_type = spec.get("dataType") if isinstance(spec, dict) else None
        if isinstance(spec, dict) and "value" in spec:
            resolved[name] = ResolvedParameter(spec["value"], "udt", data_type)
        elif not isinstance(spec, dict):
            resolved[name] = ResolvedParameter(spec, "udt", None)
    layers = [
        ("definition", {k: v["value"] for k, v in definition.parameters.items() if isinstance(v, dict) and "value" in v}),
        ("site", site_defaults),
        ("instance", raw.get("parameters") or {}),
    ]
    for source, values in layers:
        for name, value in values.items():
            if name not in declared:
                if source == "instance":
                    issues.append(
                        Issue(ERROR, "parameter-undeclared", f"Parameter {name} is not declared on the UDT. Instances cannot add parameters.", where)
                    )
                continue
            data_type = declared[name].get("dataType") if isinstance(declared[name], dict) else None
            resolved[name] = ResolvedParameter(value, source, data_type)
    for name in definition.required_parameters():
        item = resolved.get(name)
        if item is None or item.value in (None, ""):
            issues.append(Issue(ERROR, "parameter-required", f"Required parameter {name} has no value.", where))
    return resolved


def find_member(node: IgnitionNode, path: str) -> IgnitionNode | None:
    current = node
    for part in path.split("/"):
        current = next((child for child in current.children if child.name == part), None)
        if current is None:
            return None
    return current if current.tag_type == "AtomicTag" else None


def _check_overrides(raw: list[Any], node: IgnitionNode, where: str, issues: list[Issue]) -> list[dict[str, Any]]:
    applied: list[dict[str, Any]] = []
    candidates: list[dict[str, Any]] = []
    seen: dict[tuple[str, str], int] = {}
    for index, item in enumerate(raw):
        here = f"{where}/overrides[{index}]"
        if not isinstance(item, dict):
            issues.append(Issue(ERROR, "override-shape", "Override must be an object.", here))
            continue
        missing = [key for key in OVERRIDE_FIELDS if key not in item]
        if missing:
            issues.append(Issue(ERROR, "override-fields", "Override is missing " + ", ".join(missing) + ".", here))
            continue
        key = (str(item["member"]), str(item["property"]))
        seen[key] = seen.get(key, 0) + 1
        candidates.append(item)
    conflicts = {key for key, count in seen.items() if count > 1}
    for key in sorted(conflicts):
        issues.append(
            Issue(ERROR, "override-conflict", f"More than one override sets {key[1]} on {key[0]}. None of them is applied.", where)
        )
    for item in candidates:
        key = (str(item["member"]), str(item["property"]))
        here = f"{where}/{key[0]}.{key[1]}"
        if key in conflicts:
            continue
        if key[1] in PROTECTED_PROPERTIES:
            issues.append(Issue(ERROR, "override-protected", f"{key[1]} cannot be overridden on an instance.", here))
            continue
        if item["approvalStatus"] != "approved":
            issues.append(Issue(ERROR, "override-unapproved", f"Override is {item['approvalStatus']}. It is not applied.", here))
            continue
        if not str(item["reason"]).strip() or not str(item["approvedBy"]).strip():
            issues.append(Issue(ERROR, "override-fields", "Override needs a reason and an approver reference.", here))
            continue
        member = find_member(node, key[0])
        if member is None:
            issues.append(Issue(ERROR, "override-member", f"Member {key[0]} is not on the UDT.", here))
            continue
        current = member.props.get(key[1])
        if current != item["original"]:
            issues.append(
                Issue(
                    ERROR,
                    "override-stale",
                    f"Override expects original {item['original']!r}. The UDT now has {current!r}. Review it again.",
                    here,
                )
            )
            continue
        if item["value"] == current:
            issues.append(Issue(WARNING, "override-noop", "Override value equals the current value.", here))
        applied.append(dict(item))
    return applied


def compare_sites(left: SitePlan, right: SitePlan) -> dict[str, Any]:
    a = {item.id: item for item in left.equipment}
    b = {item.id: item for item in right.equipment}
    shared = sorted(set(a) & set(b))
    report: dict[str, Any] = {
        "left": left.site_id,
        "right": right.site_id,
        "onlyLeft": sorted(set(a) - set(b)),
        "onlyRight": sorted(set(b) - set(a)),
        "shared": [],
        "differentDefinitions": [],
        "differentParameters": [],
        "differentOverrides": [],
        "differentVersions": [],
    }
    for equipment_id in shared:
        x, y = a[equipment_id], b[equipment_id]
        if (x.definition_id, x.type_id) != (y.definition_id, y.type_id):
            report["differentDefinitions"].append(
                {"id": equipment_id, "left": [x.definition_id, x.type_id], "right": [y.definition_id, y.type_id]}
            )
            continue
        report["shared"].append(equipment_id)
        for name in sorted(set(x.parameters) | set(y.parameters)):
            left_value = x.parameters.get(name)
            right_value = y.parameters.get(name)
            lv = left_value.value if left_value else None
            rv = right_value.value if right_value else None
            if lv != rv:
                report["differentParameters"].append({"id": equipment_id, "parameter": name, "left": lv, "right": rv})
        left_overrides = {(o["member"], o["property"]): o["value"] for o in x.overrides}
        right_overrides = {(o["member"], o["property"]): o["value"] for o in y.overrides}
        if left_overrides != right_overrides:
            report["differentOverrides"].append(
                {
                    "id": equipment_id,
                    "left": [f"{m}.{p}={v!r}" for (m, p), v in sorted(left_overrides.items())],
                    "right": [f"{m}.{p}={v!r}" for (m, p), v in sorted(right_overrides.items())],
                }
            )
    for definition_id in sorted(set(left.library_versions) | set(right.library_versions)):
        lv = left.library_versions.get(definition_id)
        rv = right.library_versions.get(definition_id)
        if lv != rv:
            report["differentVersions"].append({"definitionId": definition_id, "left": lv, "right": rv})
    return report
