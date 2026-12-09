"""Static checks of the studio's web pages. No browser needed.

The page is plain HTML plus plain scripts, so a script that looks up an
element the page no longer has fails only when someone clicks it. These
tests read the files and catch that, and a few other ways the page can
break quietly when markup moves.
"""

import re
import unittest
from pathlib import Path

STATIC = Path(__file__).resolve().parents[1] / "dcstudio" / "static"
PAGES = ("index.html", "graph.html", "test.html")

# Literal lookups: $("id"), getElementById("id"), querySelector("#id ...").
LOOKUP = re.compile(r"""(?:\$|getElementById)\(\s*["']([^"']+)["']\s*\)""")
SELECTOR = re.compile(r"""querySelector(?:All)?\(\s*["'][^"']*?#([A-Za-z][\w-]*)""")
ELEMENT_ID = re.compile(r"""\bid="([^"]+)\"""")
SCRIPT = re.compile(r"""<script src="/js/([\w-]+\.js)"></script>""")
STYLESHEET = re.compile(r"""<link rel="stylesheet" href="/css/([\w-]+\.css)">""")

# Elements a shared script uses only when the page has them.
OPTIONAL = {"common.js": {"lastLog"}}


def read(*parts: str) -> str:
    return STATIC.joinpath(*parts).read_text(encoding="utf-8")


class PageTest(unittest.TestCase):
    def test_every_script_and_style_sheet_exists(self):
        for page in PAGES:
            html = read(page)
            scripts = SCRIPT.findall(html)
            self.assertTrue(scripts, page)
            self.assertEqual(len(scripts), len(set(scripts)), f"{page} loads a script twice")
            for name in scripts:
                self.assertTrue((STATIC / "js" / name).is_file(), f"{page} loads js/{name}, which does not exist")
            for name in STYLESHEET.findall(html):
                self.assertTrue((STATIC / "css" / name).is_file(), f"{page} loads css/{name}, which does not exist")
            self.assertNotRegex(html, r"<script>|<style>", f"{page} has inline script or style again")

    def test_every_script_file_is_loaded_by_a_page(self):
        loaded = {name for page in PAGES for name in SCRIPT.findall(read(page))}
        on_disk = {path.name for path in (STATIC / "js").glob("*.js")}
        self.assertEqual(on_disk - loaded, set(), "script files no page loads")

    def test_element_ids_are_unique(self):
        for page in PAGES:
            ids = ELEMENT_ID.findall(read(page))
            duplicates = sorted({name for name in ids if ids.count(name) > 1})
            self.assertEqual(duplicates, [], f"{page} repeats these ids")

    def test_scripts_only_look_up_elements_the_page_has(self):
        for page in PAGES:
            html = read(page)
            ids = set(ELEMENT_ID.findall(html))
            for name in SCRIPT.findall(html):
                text = read("js", name)
                used = set(LOOKUP.findall(text)) | set(SELECTOR.findall(text))
                missing = sorted(used - ids - OPTIONAL.get(name, set()))
                self.assertEqual(missing, [], f"js/{name} looks up ids that {page} does not have")

    def test_tabs_have_their_panes(self):
        html = read("index.html")
        ids = set(ELEMENT_ID.findall(html))
        for tab_class, prefix in (("ptab", "pane-"), ("ftab", ""), ("tab", "tab-")):
            panes = re.findall(rf'class="{tab_class}[^"]*" data-(?:pane|tab)="([\w-]+)"', html)
            self.assertTrue(panes, tab_class)
            for pane in panes:
                self.assertIn(prefix + pane, ids, f".{tab_class} {pane} has no #{prefix}{pane}")

    def test_every_issue_has_help(self):
        help_text = read("js", "help-text.js")
        entries = dict(re.findall(r'\n  "([\w-]+)": \{\n((?:    .*\n)+?)  \},', help_text))
        for code, body in entries.items():
            for key in ("title", "short", "why", "fix"):
                self.assertIn(f"    {key}: ", body, f"ISSUE_HELP {code} has no {key}")
        # Every issue the studio's checks can raise is shown in the Issues tab, so each needs help text.
        raised = set()
        for module in ("validation.py", "standards.py"):
            source = (STATIC.parent / module).read_text(encoding="utf-8")
            raised |= set(re.findall(r'Issue\(\s*[A-Z_]+,\s*"([\w-]+)"', source))
        self.assertGreater(len(raised), 10)
        self.assertEqual(sorted(raised - set(entries)), [], "issue codes with no ISSUE_HELP entry in js/help-text.js")


if __name__ == "__main__":
    unittest.main()
