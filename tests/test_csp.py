"""The page's Content Security Policy (web/index.html): GitHub Pages sends no headers, so it is a <meta> tag."""

import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
INDEX = ROOT / "web" / "index.html"


class ContentSecurityPolicyTest(unittest.TestCase):
    def setUp(self):
        self.html = INDEX.read_text(encoding="utf-8")
        m = re.search(r'<meta http-equiv="Content-Security-Policy" content="([^"]+)">', self.html)
        self.assertIsNotNone(m, "web/index.html has no CSP <meta>")
        self.policy = {d.split()[0]: d.split()[1:] for d in m.group(1).split(";") if d.strip()}
        self.meta_at = m.start()

    def test_policy(self):
        p = self.policy
        self.assertEqual(p["default-src"], ["'self'"])
        self.assertEqual(p["script-src"], ["'self'"])
        self.assertEqual(p["style-src-elem"], ["'self'"])
        self.assertEqual(p["connect-src"], ["'self'"])
        self.assertEqual(p["frame-src"], ["'none'"])
        self.assertEqual(p["object-src"], ["'none'"])
        self.assertEqual(p["base-uri"], ["'self'"])
        self.assertEqual(p["form-action"], ["'self'"])
        self.assertEqual(sorted(p["img-src"]), sorted(["'self'", "data:"]))
        for sources in p.values():
            self.assertNotIn("'unsafe-eval'", sources)

    def test_csp_comes_before_anything_it_governs(self):
        first = min(self.html.find(tag) for tag in ("<link", "<script", "<style") if tag in self.html)
        self.assertLess(self.meta_at, first)

    def test_no_inline_script_or_handler(self):
        # script-src 'self' blocks both: every script is a file, every handler is added from one.
        for tag in re.findall(r"<script\b[^>]*>", self.html):
            self.assertRegex(tag, r'\ssrc="', f"inline script: {tag}")
        self.assertIsNone(re.search(r"\son[a-z]+\s*=", self.html), "inline event handler in web/index.html")
        self.assertNotIn("javascript:", self.html)

    def test_the_world_map_stays_out(self):
        # frame-src 'none' and img-src without avatars.githubusercontent.com hold only while ext/ports is not loaded.
        self.assertIn('data-world="off"', self.html)


if __name__ == "__main__":
    unittest.main()
