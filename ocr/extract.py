"""Read a PDF or image from stdin and print its text as JSON, page by page.

Runs inside the dcstudio-ocr image. PDF pages with a text layer are read with
pdftotext. Pages without one are rendered and read with Tesseract. Images go
straight to Tesseract.

    docker run --rm -i --network none dcstudio-ocr < file.pdf
"""

from __future__ import annotations

import json
import subprocess
import sys
import tempfile
from pathlib import Path

MIN_TEXT_CHARS = 40
DPI = "300"


def run(*args: str) -> str:
    return subprocess.run(args, check=True, capture_output=True).stdout.decode("utf-8", "replace")


def ocr(image: Path) -> str:
    return run("tesseract", str(image), "stdout", "--psm", "6")


def pdf_pages(path: Path, work: Path) -> list[dict]:
    info = run("pdfinfo", str(path))
    count = next(int(line.split(":")[1]) for line in info.splitlines() if line.startswith("Pages:"))
    pages = []
    for number in range(1, count + 1):
        text = run("pdftotext", "-layout", "-f", str(number), "-l", str(number), str(path), "-")
        method = "text-layer"
        if len(text.strip()) < MIN_TEXT_CHARS:
            prefix = work / f"page{number}"
            run("pdftoppm", "-r", DPI, "-f", str(number), "-l", str(number), "-png", "-singlefile", str(path), str(prefix))
            text = ocr(prefix.with_suffix(".png"))
            method = "ocr"
        pages.append({"page": number, "method": method, "text": text})
    return pages


def main() -> int:
    data = sys.stdin.buffer.read()
    if not data:
        print(json.dumps({"error": "No input on stdin."}))
        return 2
    with tempfile.TemporaryDirectory() as temp:
        work = Path(temp)
        if data[:5] == b"%PDF-":
            source = work / "input.pdf"
            source.write_bytes(data)
            result = {"kind": "pdf", "pages": pdf_pages(source, work)}
        else:
            source = work / "input.img"
            source.write_bytes(data)
            result = {"kind": "image", "pages": [{"page": 1, "method": "ocr", "text": ocr(source)}]}
    result["tesseract"] = run("tesseract", "--version").splitlines()[0]
    print(json.dumps(result))
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except subprocess.CalledProcessError as exc:
        print(json.dumps({"error": exc.stderr.decode("utf-8", "replace").strip() or str(exc)}))
        raise SystemExit(1)
