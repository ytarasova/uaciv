"""Empty slots and what an edition does not ship (web/js/app/slots.js and its callers).

* A slot whose value is null is left out: never "null", "NaN" or "()". A rank counts only the rows with the value,
  and a ranking of fewer than two rows is not shown. tests/js/slots.test.mjs tests the rules themselves, through Node.
* What an edition's manifest does not declare (edition.json `files`) is not offered: no advisor, switch, tab or
  section for it, and no data file name is ever shown to a visitor.
* Sentences that differ between editions are text keys with neutral defaults, not hard-coded.
"""

import json
import os
import re
import shutil
import subprocess
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
JS = ROOT / "web" / "js"
DATA = ROOT / "web" / "data"
JS_TESTS = ROOT / "tests" / "js" / "slots.test.mjs"
NODE_NEEDED = 20


def find_node():
    """A Node.js new enough for the JavaScript tests: `node` on PATH, else the newest one nvm installed."""
    candidates = [Path(p) for p in [shutil.which("node")] if p]
    nvm = Path(os.environ.get("NVM_DIR") or Path.home() / ".nvm") / "versions" / "node"
    if nvm.is_dir():
        numbered = lambda p: [int(n) for n in re.findall(r"\d+", p.parts[-3])]
        candidates += sorted(nvm.glob("v*/bin/node"), key=numbered, reverse=True)
    for node in candidates:
        try:
            out = subprocess.run([str(node), "--version"], capture_output=True, text=True, timeout=20).stdout
        except (OSError, subprocess.SubprocessError):
            continue
        m = re.match(r"v(\d+)\.", out.strip())
        if m and int(m.group(1)) >= NODE_NEEDED:
            return node
    return None


def src(*parts):
    return JS.joinpath(*parts).read_text(encoding="utf-8")


def defaults_of(text):
    keys = set()
    for block in re.findall(r"\bdefaults\(\{(.*?)\}\);", text, re.S):
        keys |= set(re.findall(r'"([\w.]+)"\s*:', block))
    return keys


class SlotRulesJavaScriptTest(unittest.TestCase):
    def test_the_rules(self):
        node = find_node()
        if node is None:
            self.skipTest("needs Node.js %d or newer" % NODE_NEEDED)
        run = subprocess.run([str(node), "--test", str(JS_TESTS.relative_to(ROOT))], cwd=ROOT,
                             capture_output=True, text=True, timeout=300)
        self.assertEqual(run.returncode, 0, run.stdout + run.stderr)


class RanksTest(unittest.TestCase):
    def test_region_ranks_count_only_regions_with_the_value(self):
        # "#24 of 25" where two of 27 regions have no figures, and the same count in the panel's foot.
        state = src("ui", "statePanel.js")
        self.assertIn("countValued(", state)
        self.assertNotRegex(state, r"const count = ctx\.states\?\.length")
        self.assertIn("rankOf", src("ui", "infoPanel.js"))

    def test_some_edition_has_regions_without_figures(self):
        # The case the rule is for exists in the data: a region with a population but no ranks (Ukraine's Crimea).
        found = []
        for folder in sorted(DATA.glob("*/edition.json")):
            path = folder.parent / "states.json"
            if path.exists():
                rows = json.loads(path.read_text(encoding="utf-8"))
                found += [r["name"] for r in rows if not r.get("ranks") and r.get("population")]
        self.assertTrue(found)

    def test_city_view_hides_a_ranking_of_one(self):
        screen = src("ext", "cityView", "screen.js")
        self.assertIn("enoughToRank(", screen)
        # Estimated rows carry their region's per-person figure: no per-person rank for them.
        self.assertIn("estimated", screen)

    def test_scatter_needs_two_points(self):
        scatter = src("ext", "advisors", "core", "scatter.js")
        self.assertIn("enoughToRank(", scatter)
        self.assertIn('plural(valid.length, "point")', scatter)


class EmptySlotsTest(unittest.TestCase):
    def test_tiles_without_a_value_are_left_out(self):
        view = src("ext", "advisors", "core", "view.js")
        self.assertRegex(view, r"items\.filter\(\(t\) => t && t\.value != null\)")

    def test_no_empty_brackets_around_a_missing_year(self):
        for path in ("ext/cityView/screen.js",):
            text = src(*path.split("/"))
            self.assertNotIn('` (${c.unemployment_year ?? ""})`', text, path)
            self.assertIn("withNote(", text, path)


class UndeclaredFilesTest(unittest.TestCase):
    def test_nothing_tells_a_visitor_a_file_name(self):
        shown = []
        for path in sorted(JS.rglob("*.js")):
            for m in re.finditer(r"\b\w+\.json (?:is|are) (?:not built|missing)|\(\w+\.json is missing\)|has no \w+\.json", path.read_text(encoding="utf-8")):
                shown.append(f"{path.relative_to(ROOT).as_posix()}: {m.group(0)}")
        self.assertEqual(shown, [])

    def test_features_follow_the_manifest(self):
        self.assertIn("declares(", src("ext", "advisors", "index.js"))
        self.assertIn("declares(", src("ext", "layers", "index.js"))
        self.assertIn('declares("disasters")', src("ext", "advisors", "views", "culture.js"))
        screen = src("ext", "cityView", "screen.js")
        self.assertIn('declares("districts")', screen)
        self.assertIn('declares("citizens")', screen)
        self.assertIn('declares("districts")', src("ext", "cityView", "index.js"))


class TextKeysTest(unittest.TestCase):
    def test_almanac_and_help_sentences_are_text_keys(self):
        pedia = src("ui", "pedia.js")
        self.assertNotIn("count <i>residents</i> employed", pedia)
        self.assertNotIn("This copy extends it", pedia)
        self.assertLessEqual({"almanac.yields_intro", "almanac.figures_heading", "credits"}, defaults_of(pedia))
        helpjs = src("app", "help.js")
        self.assertNotIn("this copy adds", helpjs)
        self.assertIn('rich("credits"', helpjs)

    def test_worker_wording_is_one_term(self):
        terms = src("app", "text.js")
        self.assertIn("workers:", terms)
        for path in ("ui/yieldReport.js", "ext/cityView/screen.js", "ext/advisors/core/data.js", "ext/advisors/views/economy.js"):
            text = src(*path.split("/"))
            self.assertNotIn("Employed residents, where they live", text, path)
            self.assertIn("TERMS.workers", text, path)

    def test_a_text_pack_can_name_workers_and_regional_output(self):
        terms = src("app", "text.js")
        self.assertIn('TEXT["terms.workers"]', terms)
        self.assertIn('TEXT["terms.gdp"]', terms)

    def test_economy_headings_use_the_area_term(self):
        economy = src("ext", "advisors", "views", "economy.js")
        self.assertNotIn('"Metro economies on the map"', economy)
        self.assertNotIn('"Leading metros"', economy)

    def test_lower_48_is_not_hard_coded(self):
        self.assertNotIn("Lower-48", src("ext", "advisors", "views", "people.js"))

    def test_rule_label_is_documented(self):
        contracts = (ROOT / "docs" / "DATA_CONTRACTS.md").read_text(encoding="utf-8")
        self.assertRegex(contracts, r"`label`")
        self.assertIn("rule.label", src("ext", "layers", "tips.js"))
        # The label speaks about one wonder (its tooltip); the Culture list keeps the rule's text, about the whole list.
        self.assertIn("esc(rule.text)", src("ext", "advisors", "views", "culture.js"))


if __name__ == "__main__":
    unittest.main()
