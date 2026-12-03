"""Command line for the first engineering slice.

    python -m dcstudio.cli types path\\to\\udts.json
    python -m dcstudio.cli match path\\to\\udts.json
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from dcstudio.equipment import load_library
from dcstudio.ignition import effective_node, export_node, index_types, inheritance_cycles, load_document, members_of, missing_type_refs
from dcstudio.match import match_type


LIBRARY = Path(__file__).resolve().parents[1] / "library" / "equipment"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="dcstudio", description="Inspect Ignition UDT JSON and match it to the equipment library.")
    sub = parser.add_subparsers(dest="command", required=True)

    types_cmd = sub.add_parser("types", help="List UDT type ids, parents, and member counts.")
    types_cmd.add_argument("path", type=Path)

    match_cmd = sub.add_parser("match", help="Classify each UDT against the approved library.")
    match_cmd.add_argument("path", type=Path)
    match_cmd.add_argument("--library", type=Path, default=LIBRARY)

    export_cmd = sub.add_parser("export", help="Write the document back out. This does not contact a gateway.")
    export_cmd.add_argument("path", type=Path)
    export_cmd.add_argument("--out", type=Path, required=True)

    args = parser.parse_args(argv)
    try:
        document = load_document(args.path)
        types = index_types(document)
    except (OSError, ValueError, json.JSONDecodeError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2

    cycles = inheritance_cycles(types)
    missing = missing_type_refs(document, types)
    if args.command == "types":
        for type_id, node in types.items():
            parent = node.type_id or "(root)"
            print(f"{type_id}\tparent={parent}\tmembers={len(members_of(node))}")
        for cycle in cycles:
            print(f"blocking: inheritance cycle {cycle}", file=sys.stderr)
        for ref in missing:
            print(f"warning: missing type reference {ref}", file=sys.stderr)
        return 1 if cycles else 0

    if args.command == "export":
        if cycles:
            print("error: inheritance cycle blocks export: " + "; ".join(cycles), file=sys.stderr)
            return 1
        args.out.write_text(json.dumps(export_node(document), indent=2) + "\n", encoding="utf-8")
        print(f"Wrote {args.out}. Gateway import has not been run.")
        return 0

    definitions = load_library(args.library)
    report = []
    blocked = False
    for type_id, node in types.items():
        result = match_type(type_id, effective_node(types, type_id), definitions)
        report.append(result.as_dict())
        if not result.production_export_allowed:
            blocked = True
    payload = {
        "source": str(args.path),
        "inheritanceCycles": cycles,
        "missingTypeReferences": missing,
        "results": report,
        "productionExportAllowed": not blocked and not cycles,
        "gatewayVerified": False,
    }
    print(json.dumps(payload, indent=2))
    return 1 if cycles or blocked else 0


if __name__ == "__main__":
    raise SystemExit(main())
