// Tests for parseSafeUrl (web/js/app/escape.js): the check every address from data passes before it becomes a link
// or a frame's address (the world map's catalog, the Almanac's source homepages).
//
// tests/test_safe_urls.py runs this file as part of the usual test command. To run it alone:
//   node --test tests/js/urls.test.mjs
import test from "node:test";
import assert from "node:assert/strict";

import { parseSafeUrl } from "../../web/js/app/escape.js";

test("http(s) addresses pass, normalised", () => {
  assert.equal(parseSafeUrl("https://example.org/map")?.href, "https://example.org/map");
  assert.equal(parseSafeUrl("  http://example.org  ")?.href, "http://example.org/");
  assert.equal(parseSafeUrl("HTTPS://Example.ORG/a b")?.href, "https://example.org/a%20b");
});

test("script, data and other schemes never pass", () => {
  for (const raw of [
    "javascript:alert(1)", "JavaScript:alert(1)", " javascript:alert(1)", "java\tscript:alert(1)", "\u0001javascript:alert(1)",
    "data:text/html,<script>alert(1)</script>", "data:image/svg+xml;base64,PHN2Zz4=", "vbscript:msgbox(1)",
    "file:///etc/passwd", "blob:https://example.org/x", "ftp://example.org/", "mailto:a@example.org",
  ]) assert.equal(parseSafeUrl(raw), null, raw);
});

test("relative, empty and malformed values never pass", () => {
  for (const raw of ["", "   ", null, undefined, 42, {}, "/uaciv/", "example.org", "//example.org/x", "https://", "http://[::1"]) {
    assert.equal(parseSafeUrl(raw), null, String(raw));
  }
});
