// Tests for the empty-slot rules (web/js/app/slots.js): a slot without a value is left out, a rank counts only the rows
// that have the value, and a row's own year is named where it differs.
//
// tests/test_slots.py runs this file as part of the usual test command. To run it alone:
//   node --test tests/js/slots.test.mjs
import test from "node:test";
import assert from "node:assert/strict";

import { countValued, enoughToRank, hasValue, ownYear, plural, withNote } from "../../web/js/app/slots.js";

test("null and NaN are not values; zero is", () => {
  assert.equal(hasValue(0), true);
  assert.equal(hasValue(0.25), true);
  assert.equal(hasValue(null), false);
  assert.equal(hasValue(undefined), false);
  assert.equal(hasValue(NaN), false);
  assert.equal(hasValue("12"), false);
});

test("a label drops its brackets when the note is empty", () => {
  assert.equal(withNote("Unemployment", 2021), "Unemployment (2021)");
  assert.equal(withNote("Unemployment", ""), "Unemployment");
  assert.equal(withNote("Unemployment", null), "Unemployment");
  assert.equal(withNote("Unemployment", undefined), "Unemployment");
});

test("a rank counts only the rows with a value", () => {
  // 27 regions, two of them (Crimea, Sevastopol) without figures: "#24 of 25", not "of 27".
  const rows = Array.from({ length: 27 }, (_, i) => ({ gdp: i < 25 ? 100 - i : null }));
  assert.equal(countValued(rows, (r) => r.gdp), 25);
  assert.equal(countValued([{ v: 0 }, { v: NaN }, {}], (r) => r.v), 1);
  assert.equal(countValued(null, (r) => r), 0);
});

test("one row with a value is not a ranking", () => {
  assert.equal(enoughToRank(0), false);
  assert.equal(enoughToRank(1), false);
  assert.equal(enoughToRank(2), true);
});

test("a row's year is named only where it differs from the figures around it", () => {
  assert.equal(ownYear(2014, 2022), 2014);
  assert.equal(ownYear(2022, 2022), null);
  assert.equal(ownYear("2022", 2022), null);
  assert.equal(ownYear(null, 2022), null);
  assert.equal(ownYear(2014, null), 2014);
});

test("counts agree with their noun", () => {
  assert.equal(plural(1, "point"), "1 point");
  assert.equal(plural(0, "point"), "0 points");
  assert.equal(plural(1234, "point"), "1,234 points");
  assert.equal(plural(2, "city", "cities"), "2 cities");
});
