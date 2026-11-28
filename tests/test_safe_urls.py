"""Addresses from data become links only through parseSafeUrl (web/js/app/escape.js): its rules are tested in
tests/js/urls.test.mjs, run through Node; the wiring and the shipped data are checked here."""

import json
import re
import subprocess
import unittest
from pathlib import Path
from urllib.parse import urlparse

from test_makers import NODE_NEEDED, find_node

ROOT = Path(__file__).resolve().parents[1]
JS_TESTS = ROOT / "tests" / "js" / "urls.test.mjs"


def read(*parts):
    return ROOT.joinpath(*parts).read_text(encoding="utf-8")


class SafeUrlWiringTest(unittest.TestCase):
    def test_the_catalog_passes_every_address_through_the_check(self):
        # syncWithEditions() copies every catalog entry: its url is checked there, for every link, window.open() and
        # frame that uses it.
        ports = read("web", "js", "ext", "ports", "index.js")
        self.assertIn('import { esc, parseSafeUrl } from "../../app/escape.js";', ports)
        self.assertIn("url: parseSafeUrl(p.url)?.href ?? null", ports)
        self.assertNotIn("function parseSafeUrl", ports)

    def test_the_almanac_links_a_homepage_only_through_the_check(self):
        pedia = read("web", "js", "ui", "pedia.js")
        self.assertIn("parseSafeUrl(raw)", pedia)
        self.assertNotIn("esc(s.homepage)", pedia)

    def test_every_source_homepage_is_https(self):
        for path in sorted((ROOT / "web" / "data").glob("*/sources.json")):
            doc = json.loads(path.read_text(encoding="utf-8"))
            for s in doc.get("sources", doc) if isinstance(doc, dict) else doc:
                if s.get("homepage") is not None:
                    self.assertEqual(urlparse(s["homepage"]).scheme, "https", f"{path.parent.name}: {s.get('title')}")


class SafeUrlJavaScriptTest(unittest.TestCase):
    def test_only_http_addresses_become_links(self):
        node = find_node()
        if node is None:
            self.skipTest("needs Node.js %d or newer" % NODE_NEEDED)
        run = subprocess.run([str(node), "--test", str(JS_TESTS.relative_to(ROOT))], cwd=ROOT,
                             capture_output=True, text=True, timeout=120)
        self.assertEqual(run.returncode, 0, run.stdout + run.stderr)


if __name__ == "__main__":
    unittest.main()
