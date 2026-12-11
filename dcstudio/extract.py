"""Pull candidate points out of manuals, register maps, scans, and screenshots.

Text comes from the dcstudio-ocr Docker image (see ocr/README.md), run with no
network, so documents never leave this machine. In the Docker setup Forge
image has the same OCR script built in, named by FORGE_OCR_COMMAND (or DCSTUDIO_OCR_COMMAND). The parser only reports what
is written on the page. It does not convert register numbers or fill in
addresses, and every point it returns is unverified until an engineer checks
it against the manufacturer's map.
"""

from __future__ import annotations

import hashlib
import json
import os
import re
import shlex
import subprocess
from pathlib import Path
from typing import Any, Callable

from dcstudio.settings import setting

IMAGE = "dcstudio-ocr"
FORMAT = "dcstudio-extraction/1"
MAX_DOCUMENT = 25_000_000
TIMEOUT = 300
NOTE = (
    "Unverified. Each point is text found on the page. Check it against the manufacturer's "
    "register map before it is used, and keep production exports blocked until it is."
)

# Ignition Modbus designators and the data type they read as, from the Ignition
# 8.3 Modbus addressing page.
MODBUS_DESIGNATORS = {
    "C": "Boolean",
    "DI": "Boolean",
    "IR": "Int2",
    "IRUS": "Int4",
    "IRI": "Int4",
    "IRUI": "Int8",
    "IRF": "Float4",
    "IRD": "Float8",
    "IRI_64": "Int8",
    "IRUI_64": "Int8",
    "HR": "Int2",
    "HRUS": "Int4",
    "HRI": "Int4",
    "HRUI": "Int8",
    "HRF": "Float4",
    "HRD": "Float8",
    "HRS": "String",
    "HRI_64": "Int8",
    "HRUI_64": "Int8",
    "HRBCD": "Int2",
    "HRBCD_32": "Int4",
}
VENDOR_TYPES = {
    "BOOL": "Boolean",
    "BIT": "Boolean",
    "INT16": "Int2",
    "SINT16": "Int2",
    "UINT16": "Int4",
    "WORD": "Int4",
    "INT32": "Int4",
    "SINT32": "Int4",
    "UINT32": "Int8",
    "DWORD": "Int8",
    "INT64": "Int8",
    "UINT64": "Int8",
    "FLOAT": "Float4",
    "FLOAT32": "Float4",
    "REAL": "Float4",
    "FLOAT64": "Float8",
    "DOUBLE": "Float8",
    "STRING": "String",
    "ASCII": "String",
    "CHAR": "String",
}
UNITS = ["kVA", "kVAR", "kWh", "kW", "VAC", "VDC", "Vac", "Vdc", "mA", "Hz", "°C", "°F", "degC", "degF", "%", "V", "A", "W", "s", "min"]

_designators = "|".join(sorted(MODBUS_DESIGNATORS, key=len, reverse=True))
IGNITION_PATH = re.compile(
    r"(?P<path>(?:\[(?P<device>[^\]\s]+)\])?(?:(?P<unit>\d{1,3})\.)?"
    r"(?P<designator>" + _designators + r")"
    r"(?P<register>\d{1,6}|\{[^}]+\})(?::(?P<length>\d{1,4}))?)(?![A-Za-z0-9_.:])"
)
MODBUS_REGISTER = re.compile(r"(?<![\w.])(?P<register>[34]\d{4}|[34]\d{5})(?![\w.])")
BACNET_OBJECT = re.compile(
    r"\b(?P<object>analog[- ]?(?:input|output|value)|binary[- ]?(?:input|output|value)|multi[- ]?state[- ]?(?:input|output|value)"
    r"|AI|AO|AV|BI|BO|BV|MSI|MSO|MSV)[\s:_-]?(?P<instance>\d{1,7})\b",
    re.IGNORECASE,
)
SNMP_OID = re.compile(r"(?<![\d.])(?P<oid>\.?1\.3\.6\.1(?:\.\d+){2,})(?![\d.])")
VENDOR_TYPE = re.compile(r"\b(" + "|".join(sorted(VENDOR_TYPES, key=len, reverse=True)) + r")\b", re.IGNORECASE)
UNIT = re.compile(r"(?<![A-Za-z])(" + "|".join(re.escape(unit) for unit in UNITS) + r")(?![A-Za-z])")
NAME_TRIM = re.compile(r"^[\s\-\u2022*•·.:|0-9]+|[\s\-:|,(]+$")


class ExtractError(RuntimeError):
    pass


Runner = Callable[..., subprocess.CompletedProcess]


def read_document(data: bytes, image: str = IMAGE, runner: Runner = subprocess.run) -> dict[str, Any]:
    """Text of a PDF or image, page by page, from the OCR container."""

    if not data:
        raise ExtractError("The document is empty.")
    if len(data) > MAX_DOCUMENT:
        raise ExtractError(f"The document is larger than {MAX_DOCUMENT // 1_000_000} MB.")
    local = setting("OCR_COMMAND").strip()
    command = shlex.split(local) if local else ["docker", "run", "--rm", "-i", "--network", "none", "--memory", "1g", image]
    try:
        done = runner(command, input=data, capture_output=True, timeout=TIMEOUT)
    except FileNotFoundError as exc:
        raise ExtractError("Docker is not installed or not on PATH.") from exc
    except subprocess.TimeoutExpired as exc:
        raise ExtractError(f"Reading the document took longer than {TIMEOUT} seconds.") from exc
    stdout = done.stdout.decode("utf-8", "replace").strip()
    stderr = done.stderr.decode("utf-8", "replace").strip()
    if "Unable to find image" in stderr or "pull access denied" in stderr:
        raise ExtractError(f"The {image} image is not built. Run: docker build -t {image} ocr")
    try:
        result = json.loads(stdout.splitlines()[-1]) if stdout else {}
    except json.JSONDecodeError as exc:
        raise ExtractError(f"The OCR container returned something other than JSON: {stdout[:200]}") from exc
    if done.returncode != 0 or "error" in result:
        raise ExtractError(result.get("error") or stderr or f"The OCR container exited with {done.returncode}.")
    return result


def find_points(pages: list[dict[str, Any]]) -> list[dict[str, Any]]:
    points: list[dict[str, Any]] = []
    seen: set[tuple[str, str]] = set()
    for page in pages:
        for line in str(page.get("text", "")).splitlines():
            text = line.strip()
            if not text:
                continue
            for point in _line_points(text):
                key = (point["kind"], point["address"])
                if key in seen:
                    continue
                seen.add(key)
                point.update(page=page.get("page"), method=page.get("method"), line=text, verified=False)
                points.append(point)
    return points


def extract(data: bytes, name: str, image: str = IMAGE, runner: Runner = subprocess.run) -> dict[str, Any]:
    document = read_document(data, image, runner)
    pages = document.get("pages", [])
    return {
        "format": FORMAT,
        "source": Path(name).name,
        "sha256": hashlib.sha256(data).hexdigest(),
        "kind": document.get("kind"),
        "engine": document.get("tesseract"),
        "pages": pages,
        "points": find_points(pages),
        "verified": False,
        "note": NOTE,
    }


def _line_points(text: str) -> list[dict[str, Any]]:
    found: list[dict[str, Any]] = []
    taken: list[tuple[int, int]] = []
    vendor = VENDOR_TYPE.search(text)
    vendor_type = VENDOR_TYPES[vendor.group(1).upper()] if vendor else None
    unit = UNIT.search(text)

    for match in IGNITION_PATH.finditer(text):
        designator = match.group("designator")
        if match.group("length") and designator != "HRS":
            continue
        if designator == "C" and not match.group("device") and not match.group("unit"):
            continue
        taken.append(match.span())
        found.append(
            {
                "kind": "ignition-modbus",
                "address": match.group("path"),
                "opcItemPath": match.group("path"),
                "designator": designator,
                "register": match.group("register"),
                "stringLength": int(match.group("length")) if match.group("length") else None,
                "dataType": MODBUS_DESIGNATORS[designator],
                "dataTypeFrom": "designator",
                "template": "{" in match.group("path"),
                "name": _name(text, match.start()),
                "unit": unit.group(1) if unit else None,
            }
        )
    for match in SNMP_OID.finditer(text):
        taken.append(match.span())
        found.append(
            {
                "kind": "snmp-oid",
                "address": match.group("oid").lstrip("."),
                "opcItemPath": None,
                "dataType": vendor_type,
                "dataTypeFrom": "line" if vendor_type else None,
                "name": _name(text, match.start()),
                "unit": unit.group(1) if unit else None,
            }
        )
    for match in BACNET_OBJECT.finditer(text):
        if _overlaps(match.span(), taken):
            continue
        taken.append(match.span())
        found.append(
            {
                "kind": "bacnet-object",
                "address": f"{match.group('object')} {match.group('instance')}",
                "opcItemPath": None,
                "dataType": vendor_type,
                "dataTypeFrom": "line" if vendor_type else None,
                "name": _name(text, match.start()),
                "unit": unit.group(1) if unit else None,
            }
        )
    for match in MODBUS_REGISTER.finditer(text):
        if _overlaps(match.span(), taken):
            continue
        found.append(
            {
                "kind": "modbus-register",
                "address": match.group("register"),
                "opcItemPath": None,
                "dataType": vendor_type,
                "dataTypeFrom": "line" if vendor_type else None,
                "name": _name(text, match.start()),
                "unit": unit.group(1) if unit else None,
                "addressNote": "Register number as printed. Check the map's numbering (one-based or zero-based) before writing an Ignition path.",
            }
        )
    return found


def _overlaps(span: tuple[int, int], taken: list[tuple[int, int]]) -> bool:
    return any(span[0] < end and start < span[1] for start, end in taken)


def _name(text: str, position: int) -> str | None:
    before = NAME_TRIM.sub("", text[:position]).strip()
    before = re.split(r"\s{2,}", before)[0] if before else before
    return before[:80] or None
