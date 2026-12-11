"""Pull-request review of changed tag exports (dcstudio.review and `cli.py review`). Uses a throwaway git repository; no gateway."""

from __future__ import annotations

import io
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from dcstudio import cli, review  # noqa: E402

HAS_GIT = shutil.which("git") is not None


def udts(address: str = "HR100", parent: str | None = None, extra: dict | None = None) -> bytes:
    meter = {"name": "Meter", "tagType": "UdtType",
             "parameters": {"DeviceName": {"dataType": "String", "value": "Dev1"}},
             "tags": [{"name": "Voltage", "tagType": "AtomicTag", "valueSource": "opc", "dataType": "Float4", "readOnly": True,
                       "opcServer": "Ignition OPC UA Server",
                       "opcItemPath": {"bindType": "parameter", "binding": "ns=1;s=[{DeviceName}]" + address}}]}
    if parent:
        meter["typeId"] = parent
    meter.update(extra or {})
    return json.dumps({"name": "_types_", "tagType": "Folder", "tags": [meter]}, indent=2).encode()


def change(head: bytes | None, base: bytes | None = None, status: str = "changed") -> review.Change:
    return review.Change(path="site/udts.json", status=status, head=head, base=base)


class ReviewTest(unittest.TestCase):
    def test_only_tag_exports_are_checked(self) -> None:
        self.assertTrue(review.looks_like_tag_export(udts()))
        self.assertTrue(review.looks_like_tag_export(b'[{"name": "A", "tagType": "AtomicTag"}]'))
        self.assertFalse(review.looks_like_tag_export(b'{"name": "package", "version": "1"}'))
        self.assertFalse(review.looks_like_tag_export(b"not json"))
        self.assertIsNone(review.review_change(change(b'{"equipment": "UPS"}')))

    def test_a_clean_file_passes(self) -> None:
        item = review.review_change(change(udts(), status="added"))
        self.assertEqual(item["result"], "pass")
        self.assertNotIn("compare", item)

    def test_an_error_fails(self) -> None:
        item = review.review_change(change(udts(parent="Missing/Parent")))
        self.assertEqual(item["result"], "fail")
        self.assertIn("missing-type", {issue["code"] for issue in item["validation"]["issues"]})

    def test_a_secret_fails_without_repeating_it(self) -> None:
        item = review.review_change(change(udts(extra={"apiToken": "abc123secretvalue"})))
        self.assertEqual(item["result"], "fail")
        self.assertNotIn("abc123secretvalue", json.dumps(item["clean"]["findings"]))

    def test_a_changed_address_is_one_row(self) -> None:
        item = review.review_change(change(udts("HR200"), udts("HR100")))
        rows = item["compare"]["rows"]
        self.assertEqual([(row["what"], row["status"]) for row in rows], [("Voltage address", "different")])

    def test_a_deleted_export_is_for_a_person(self) -> None:
        item = review.review_change(change(None, udts(), status="deleted"))
        self.assertEqual(item["result"], "review")

    def test_strict_fails_on_something_to_look_at(self) -> None:
        looked_at = [change(None, udts(), status="deleted")]
        self.assertFalse(review.review(looked_at)["failed"])
        self.assertTrue(review.review(looked_at, strict=True)["failed"])

    def test_markdown_escapes_cells_and_says_what_it_did_not_do(self) -> None:
        report = review.review([change(udts("HR|9"), udts("HR100"))])
        text = review.markdown(report, "abc")
        self.assertIn("HR\\|9", text)
        self.assertIn("nothing here ran against a gateway", text)
        self.assertIn("approves nothing", text)


@unittest.skipUnless(HAS_GIT, "git is not installed")
class GitReviewTest(unittest.TestCase):
    def setUp(self) -> None:
        self.repo = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.repo, ignore_errors=True)
        self.git("init", "-q", "-b", "main")
        self.git("config", "user.email", "test@example.invalid")
        self.git("config", "user.name", "Test")
        self.write("site/udts.json", udts("HR100"))
        self.write("site/moved.json", udts("HR300"))
        self.write("tests/fixtures/broken.json", udts())
        self.write("package.json", b'{"name": "x"}')
        self.git("add", ".")
        self.git("commit", "-q", "-m", "base")
        self.git("checkout", "-q", "-b", "feature")

    def git(self, *args: str) -> None:
        subprocess.run(["git", *args], cwd=self.repo, check=True, capture_output=True)

    def write(self, path: str, data: bytes) -> None:
        target = self.repo / path
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(data)

    def commit(self) -> None:
        self.git("add", "-A")
        self.git("commit", "-q", "-m", "change")

    def test_changes_against_the_merge_base(self) -> None:
        self.write("site/udts.json", udts("HR200"))
        self.write("tests/fixtures/broken.json", udts(parent="Missing"))
        self.write("package.json", b'{"name": "y"}')
        self.git("mv", "site/moved.json", "site/renamed.json")
        self.commit()
        _, changes = review.changes_from_git(self.repo, "main")
        by_path = {c.path: c for c in changes}
        self.assertEqual(set(by_path), {"site/udts.json", "site/renamed.json", "package.json"})
        self.assertEqual(by_path["site/renamed.json"].status, "renamed")
        self.assertEqual(by_path["site/renamed.json"].base, udts("HR300"))
        report = review.review(changes)
        self.assertEqual(report["skipped"], ["package.json"])
        self.assertFalse(report["failed"])

    def test_cli_exits_1_on_an_error_and_writes_the_summary(self) -> None:
        self.write("site/udts.json", udts(parent="Missing/Parent"))
        self.commit()
        out = self.repo / "out"
        cwd = os.getcwd()
        os.chdir(self.repo)
        try:
            with redirect_stdout(io.StringIO()):
                code = cli.main(["review", "--base", "main", "--out", str(out)])
        finally:
            os.chdir(cwd)
        self.assertEqual(code, 1)
        self.assertIn("**Fail**", (out / "summary.md").read_text(encoding="utf-8"))
        self.assertTrue((out / "site_udts.json.compare.csv").exists())
        results = json.loads((out / "results.json").read_text(encoding="utf-8"))
        self.assertTrue(results["failed"])
        self.assertNotIn("csv", results["files"][0]["compare"])


if __name__ == "__main__":
    unittest.main()
