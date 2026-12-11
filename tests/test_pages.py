"""Static checks of Forge's web pages. No browser needed.

The page is plain HTML plus plain scripts, so a script that looks up an
element the page no longer has fails only when someone clicks it. These
tests read the files and catch that, and a few other ways the page can
break quietly when markup moves.
"""

import json
import re
import unittest
from pathlib import Path

STATIC = Path(__file__).resolve().parents[1] / "dcstudio" / "static"
PAGES = ("index.html", "graph.html", "test.html", "learn.html", "release.html")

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

    def test_every_page_carries_the_forge_name_and_the_same_icon(self):
        for page in PAGES:
            html = read(page)
            self.assertIn('<link rel="icon" type="image/png" href="/logo.png">', html, page)
            self.assertIn("<b>FORGE</b><small>ENGINEERING WORKBENCH</small>", html, page)
            self.assertNotIn("UDT Studio", html, page)
            self.assertRegex(html, r"<title>[^<]*Forge</title>", page)
        self.assertTrue((STATIC / "logo.png").is_file())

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
        # Every issue Forge's checks can raise is shown in the Issues tab, so each needs help text.
        raised = set()
        for module in ("validation.py", "standards.py"):
            source = (STATIC.parent / module).read_text(encoding="utf-8")
            raised |= set(re.findall(r'Issue\(\s*[A-Z_]+,\s*"([\w-]+)"', source))
        self.assertGreater(len(raised), 10)
        self.assertEqual(sorted(raised - set(entries)), [], "issue codes with no ISSUE_HELP entry in js/help-text.js")


def lesson_data(name: str):
    """One of the strict-JSON constants in js/lessons.js, for example LESSONS."""
    text = read("js", "lessons.js")
    found = re.search(rf"const {name} = (.*?);\n(?:\n|//|const )", text + "\n\n", re.S)
    assert found, name
    return json.loads(found.group(1))


class LearnTest(unittest.TestCase):
    """The Learn page's lessons and the guided tours, read from js/lessons.js."""

    @classmethod
    def setUpClass(cls):
        cls.modules = lesson_data("MODULES")
        cls.lessons = lesson_data("LESSONS")
        cls.tours = lesson_data("TOURS")
        cls.glossary = lesson_data("GLOSSARY")

    def test_every_lesson_is_complete(self):
        modules = {m["id"] for m in self.modules}
        ids = [lesson["id"] for lesson in self.lessons]
        self.assertEqual(len(ids), len(set(ids)), "lesson ids repeat")
        live = set(re.findall(r'^  (?:async )?"?([\w-]+)"?\(\)', read("js", "learn.js"), re.M))
        for lesson in self.lessons:
            with self.subTest(lesson=lesson["id"]):
                self.assertIn(lesson["module"], modules)
                for key in ("title", "learn", "body", "try", "watch", "quiz"):
                    self.assertTrue(lesson[key], key)
                self.assertTrue(lesson["live"].startswith("bench:") or lesson["live"] in live, f"js/learn.js has no LIVE panel {lesson['live']}")
                for item in lesson["quiz"]:
                    self.assertLess(item["answer"], len(item["options"]))
                    self.assertTrue(item["why"])
        self.assertTrue(all(any(lesson["module"] == m for lesson in self.lessons) for m in modules), "a module has no lessons")

    def test_lessons_point_at_tours_and_steps_that_exist(self):
        steps = {t["id"]: {s["id"] for s in t["steps"]} for t in self.tours}
        for lesson in self.lessons:
            for item in lesson["try"]:
                if "tour" in item:
                    self.assertIn(item["tour"], steps, lesson["id"])
                    if "step" in item:
                        self.assertIn(item["step"], steps[item["tour"]], lesson["id"])
                else:
                    self.assertTrue(item["href"].startswith("/"), lesson["id"])

    def test_every_tour_step_points_at_an_element_on_its_page(self):
        pages = {"/": "index.html", "/test.html": "test.html"}
        for tour in self.tours:
            ids = set(ELEMENT_ID.findall(read(pages[tour["page"]])))
            self.assertIn("tour.js", SCRIPT.findall(read(pages[tour["page"]])), f"{pages[tour['page']]} does not load js/tour.js")
            for step in tour["steps"]:
                self.assertIn(step["target"], ids, f"tour {tour['id']} step {step['id']}")
                for action in filter(None, step.get("do", "").split(";")):
                    verb, _, arg = action.partition(":")
                    self.assertIn(verb, {"select", "pane", "foot", "open", "close", "cell"}, action)
                    if verb in ("open", "close", "foot"):
                        self.assertIn(arg, ids, action)

    def test_glossary_terms_are_unique(self):
        terms = [term for term, _ in self.glossary]
        self.assertEqual(len(terms), len(set(terms)))


if __name__ == "__main__":
    unittest.main()
