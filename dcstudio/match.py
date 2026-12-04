"""Decide whether an imported Ignition UDT can reuse an approved definition.

The UDT display name is never evidence of equivalency. Comparison uses the
point contract, data types, parameters, and approved mappings.
"""

from __future__ import annotations

from dataclasses import dataclass, field

from dcstudio.equipment import EquipmentDefinition
from dcstudio.ignition import IgnitionNode, Member, members_of, parameter_keys


EXACT = "exact_match"
PARAMETERIZATION = "compatible_through_parameterization"
MAPPING = "compatible_through_manufacturer_mapping"
EXTENSION = "compatible_through_approved_extension"
INHERITED = "requires_new_inherited_definition"
NEW_DEFINITION = "requires_new_equipment_definition"
INSUFFICIENT = "insufficient_information"

_RANK = {
    EXACT: 0,
    PARAMETERIZATION: 1,
    MAPPING: 2,
    EXTENSION: 3,
    INHERITED: 4,
    NEW_DEFINITION: 5,
    INSUFFICIENT: 6,
}


@dataclass
class MatchResult:
    type_id: str
    definition_id: str | None
    classification: str
    reasons: list[str] = field(default_factory=list)
    production_export_allowed: bool = False

    def as_dict(self) -> dict[str, object]:
        return {
            "typeId": self.type_id,
            "definitionId": self.definition_id,
            "classification": self.classification,
            "reasons": list(self.reasons),
            "productionExportAllowed": self.production_export_allowed,
        }


def match_type(type_id: str, node: IgnitionNode, definitions: list[EquipmentDefinition]) -> MatchResult:
    if node.tag_type != "UdtType":
        raise ValueError(f"{type_id} is not a UdtType.")
    if not definitions:
        return MatchResult(
            type_id=type_id,
            definition_id=None,
            classification=INSUFFICIENT,
            reasons=["No approved equipment definitions are loaded."],
        )
    results = [match_against(type_id, node, definition) for definition in definitions]
    return min(results, key=lambda item: _RANK[item.classification])


def match_against(type_id: str, node: IgnitionNode, definition: EquipmentDefinition) -> MatchResult:
    members = members_of(node)
    atomic = [member for member in members if member.tag_type == "AtomicTag"]
    reasons: list[str] = []
    if not atomic and not parameter_keys(node):
        return _result(
            type_id,
            definition,
            INSUFFICIENT,
            ["The UDT has no atomic members and no parameters, so equivalency cannot be judged."],
        )

    required = [point for point in definition.points if point.required]
    if not required:
        return _result(
            type_id,
            definition,
            INSUFFICIENT,
            [f"{definition.id} has no required points, so a match would be a name comparison. That is not accepted."],
        )

    found, missing, type_errors = _align_points(atomic, required)
    if missing and not found:
        reasons.append(
            f"Display name {node.name!r} was not used as evidence. None of the required points on {definition.id} are present: {', '.join(point.name for point in missing)}."
        )
        return _result(type_id, definition, INSUFFICIENT, reasons)
    if missing or type_errors:
        reasons.extend(type_errors)
        if missing:
            reasons.append("Missing required points: " + ", ".join(point.name for point in missing) + ".")
        reasons.append("A partial point contract is not equipment equivalency.")
        return _result(type_id, definition, INSUFFICIENT, reasons)

    extras = _extra_members(atomic, definition)
    parameter_difference = _parameter_difference(node, definition)
    mapping_reasons, mapping_unverified = _mapping_status(found, definition)

    if extras:
        approved, unexpected = _split_extensions(extras, definition)
        if unexpected:
            names = ", ".join(member.path for member in unexpected)
            reasons.append(f"Extra members are not on an approved extension: {names}.")
            reasons.append("Create a new inherited definition. Do not silently merge these members into the approved contract.")
            return _result(type_id, definition, INHERITED, reasons)
        reasons.append("Extra members are on the approved extension list: " + ", ".join(member.path for member in approved) + ".")
        reasons.extend(mapping_reasons)
        classification = EXTENSION
    elif parameter_difference:
        reasons.extend(parameter_difference)
        reasons.extend(mapping_reasons)
        classification = PARAMETERIZATION
    elif mapping_unverified:
        reasons.extend(mapping_reasons)
        classification = MAPPING
    else:
        reasons.append(f"Required points, data types, and parameters match {definition.id}.")
        if mapping_reasons:
            reasons.extend(mapping_reasons)
        classification = EXACT

    return _result(type_id, definition, classification, reasons)


def _result(type_id: str, definition: EquipmentDefinition, classification: str, reasons: list[str]) -> MatchResult:
    allowed = classification == EXACT and definition.approval_status == "approved"
    if classification == EXACT and definition.approval_status != "approved":
        reasons = [*reasons, f"{definition.id} is {definition.approval_status}. Production export stays blocked until the definition is approved."]
    if classification != EXACT:
        reasons = [*reasons, "Production export stays blocked for this classification."]
    return MatchResult(
        type_id=type_id,
        definition_id=definition.id,
        classification=classification,
        reasons=reasons,
        production_export_allowed=allowed,
    )


def _align_points(
    members: list[Member], definition_points: list
) -> tuple[list[tuple[Member, object]], list[object], list[str]]:
    found: list[tuple[Member, object]] = []
    missing: list[object] = []
    errors: list[str] = []
    for point in definition_points:
        matches = [member for member in members if member.path == point.name or member.path.split("/")[-1] == point.name]
        if not matches:
            missing.append(point)
            continue
        if len(matches) > 1:
            errors.append(f"Point {point.name} matches more than one member. The path is ambiguous.")
            continue
        member = matches[0]
        if member.data_type != point.data_type:
            errors.append(
                f"Point {point.name} data type is {member.data_type or 'missing'}; {point.id} requires {point.data_type}."
            )
            continue
        found.append((member, point))
    return found, missing, errors


def _extra_members(members: list[Member], definition: EquipmentDefinition) -> list[Member]:
    names = {point.name for point in definition.points}
    return [member for member in members if member.path not in names and member.path.split("/")[-1] not in names]


def _split_extensions(extras: list[Member], definition: EquipmentDefinition) -> tuple[list[Member], list[Member]]:
    allowed = set(definition.approved_extension_names)
    approved = [member for member in extras if member.path.split("/")[-1] in allowed]
    unexpected = [member for member in extras if member.path.split("/")[-1] not in allowed]
    return approved, unexpected


PROTOCOL_PARAMETERS = {"OPCServer", "MqttProvider", "SpGroup", "SpEdgeNode", "SpDevice"}


def _is_protocol_parameter(key: str) -> bool:
    """How a UDT connects (driver, addresses, Sparkplug ids) is not part of what the equipment is."""

    return key in PROTOCOL_PARAMETERS or key.startswith(("Addr_", "Obj_", "Oid_"))


def _parameter_difference(node: IgnitionNode, definition: EquipmentDefinition) -> list[str]:
    incoming = parameter_keys(node)
    expected = definition.parameters
    reasons: list[str] = []
    missing = [key for key in expected if key not in incoming]
    extra = [key for key in incoming if key not in expected and not _is_protocol_parameter(key)]
    if missing:
        reasons.append("Missing parameters: " + ", ".join(missing) + ".")
    if extra:
        reasons.append("Unexpected parameters: " + ", ".join(extra) + ".")
    for key, spec in expected.items():
        if key not in incoming or not isinstance(spec, dict):
            continue
        default = spec.get("value")
        incoming_value = incoming[key].get("value") if isinstance(incoming[key], dict) else None
        if "value" in spec and incoming_value != default:
            reasons.append(f"Parameter {key} value differs from the approved default.")
    return reasons


def _mapping_status(found: list[tuple[Member, object]], definition: EquipmentDefinition) -> tuple[list[str], bool]:
    reasons: list[str] = []
    unverified = False
    for member, point in found:
        if not point.mapping_required:
            continue
        if not member.opc_item_path:
            unverified = True
            reasons.append(f"Point {point.name} requires a manufacturer mapping and has no opcItemPath. The path was not invented.")
            continue
        mapping = definition.mapping_for(point.id, member.opc_item_path)
        if mapping is None or not mapping.verified:
            unverified = True
            reasons.append(
                f"Point {point.name} opcItemPath {member.opc_item_path!r} has no verified manufacturer mapping. It stays unresolved."
            )
        else:
            reasons.append(f"Point {point.name} uses verified mapping {member.opc_item_path!r}.")
    return reasons, unverified
