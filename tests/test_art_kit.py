"""Tests for the art kit: every wonder motif an edition names has art, and the kit's own rules, which are tested in
tests/js/kit.test.mjs (parts, palette, box, budget, icons, skylines from OSM tags), run through Node."""

import json
import re
import subprocess
import unittest
from pathlib import Path

from test_map_menu import find_node, NODE_NEEDED  # the shared Node.js finder

ROOT = Path(__file__).resolve().parents[1]
WEB = ROOT / "web"
JS_TESTS = ROOT / "tests" / "js" / "kit.test.mjs"


def painted_motifs():
    """Motifs with a hand-written painter: the keys of MOTIF_PAINT in render/art/sites.js."""
    src = (WEB / "js" / "render" / "art" / "sites.js").read_text(encoding="utf-8")
    block = re.search(r"const MOTIF_PAINT = \{(.*?)\n\};", src, re.S).group(1)
    return set(re.findall(r"(\w+):", block))


def library():
    return json.loads((WEB / "data" / "motifs.json").read_text(encoding="utf-8"))["motifs"]


class MotifCoverageTest(unittest.TestCase):
    def test_every_motif_an_edition_names_has_a_painter_or_a_spec(self):
        known = painted_motifs() | set(library())
        named = {}
        for path in sorted(WEB.glob("data/*/wonders.json")):
            for w in json.loads(path.read_text(encoding="utf-8")).get("wonders", []):
                if w.get("motif"):
                    named.setdefault(w["motif"], []).append(f"{path.parent.name}/{w['id']}")
        model = (WEB / "js" / "ext" / "layers" / "model.js").read_text(encoding="utf-8")
        table = re.search(r"WONDER_MOTIF_BY_ID = \{(.*?)\n\};", model, re.S).group(1)
        for motif in re.findall(r':\s*"(\w+)"', table):
            named.setdefault(motif, []).append("model.js WONDER_MOTIF_BY_ID")
        missing = {m: where for m, where in named.items() if m not in known}
        self.assertEqual(missing, {}, "motifs with no painter in sites.js and no spec in data/motifs.json")
        self.assertIn("domes", named, "the Ukraine edition names its motifs")

    def test_the_ukrainian_motifs_are_kit_specs_and_the_others_keep_their_painters(self):
        painted = painted_motifs()
        for motif in ("domes", "tserkva", "ruins"):
            self.assertNotIn(motif, painted, f"{motif} is a kit spec now")
            self.assertIn(motif, library())
        for motif in ("peak", "canyon", "statue", "quarter", "brickhall", "obelisk", "hall", "spike"):
            self.assertIn(motif, painted)
        self.assertFalse(set(library()) & painted, "a motif is either painted or a spec, never both")

    def test_the_library_is_listed_for_artists(self):
        lib = library()
        refs = [m for m in lib.values() if m.get("ref")]
        self.assertGreaterEqual(len(refs), 12)
        for m in refs:
            self.assertRegex(m["ref"]["file"], r"^File:")
            self.assertIn(m["ref"]["license"], ("CC0", "Public domain"))
        kit_page = (WEB / "dev" / "kit.html").read_text(encoding="utf-8")
        self.assertIn('src="kit.js"', kit_page)


class ArtKitJavaScriptTest(unittest.TestCase):
    def test_kit_rules(self):
        node = find_node()
        if node is None:
            self.skipTest("needs Node.js %d or newer" % NODE_NEEDED)
        command = [str(node), "--test", str(JS_TESTS.relative_to(ROOT))]
        run = subprocess.run(command, cwd=ROOT, capture_output=True, text=True, timeout=300)
        self.assertEqual(run.returncode, 0, run.stdout + run.stderr)


if __name__ == "__main__":
    unittest.main()
