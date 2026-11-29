// Tests for the art kit (web/js/render/art/kit.js), its icons (kit-icons.js), the city-skyline converter (skyline.js)
// and the shared motif library (web/data/motifs.json).
//
// tests/test_art_kit.py runs this file as part of the usual test command. To run it alone:
//   node --test tests/js/kit.test.mjs
import test from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";

import { PALETTE, PARTS, TIERS, PART_BUDGET, BOX, INK, SHADOW, LIGHT, color, lintMotif, paintParts, partShapes, motifFromParts, registerMotifs, motifSpec, motifIds, bounds, parsePath, toSvgPath, tierForUpx } from "../../web/js/render/art/kit.js";
import { ICON_KINDS, iconFor, kitIconSVG } from "../../web/js/render/art/kit-icons.js";
import { buildingClass, skylineFromBuildings } from "../../web/js/render/art/skyline.js";

const ROOT = new URL("../../", import.meta.url);
const LIB = JSON.parse(readFileSync(new URL("web/data/motifs.json", ROOT), "utf8"));
const CITIES = JSON.parse(readFileSync(new URL("tests/fixtures/osm_buildings.json", ROOT), "utf8")).cities;
registerMotifs(LIB);

/** A 2D context that only records the colours it is given, so a test sees every colour a painter uses. */
function recorder() {
  const used = new Set();
  const ctx = new Proxy({}, {
    get: (o, k) => (k in o ? o[k] : () => {}),
    set: (o, k, v) => { if (k === "fillStyle" || k === "strokeStyle") used.add(v); o[k] = v; return true; },
  });
  return { ctx, used };
}
const ALLOWED = new Set([INK, SHADOW, LIGHT, ...Object.keys(PALETTE).flatMap((r) => ["", "-light", "-dim", "-dark", "-deep"].map((v) => color(r + v)))]);

test("the palette has the roles the parts are written against", () => {
  for (const role of ["stone", "wall", "roof", "gold", "copper", "brick", "wood", "slate", "foliage", "water"]) assert.ok(color(role), role);
  assert.equal(color("gold-dark") !== color("gold"), true);
  assert.equal(color("#ffffff"), null); // a colour is not a role
  assert.equal(color("gold-shiny"), null);
  assert.equal(color("nope"), null);
});

test("the library re-expresses domes, tserkva and ruins and adds at least 12 Ukrainian motifs, each with its reference", () => {
  for (const id of ["domes", "tserkva", "ruins"]) assert.ok(motifSpec(id), id);
  const drawn = Object.entries(LIB.motifs).filter(([, s]) => s.ref);
  assert.ok(drawn.length >= 12, `${drawn.length} motifs with a reference`);
  for (const [id, s] of drawn) {
    assert.match(s.ref.file, /^File:.+\.(jpe?g|png|tiff?)$/i, id);
    assert.ok(["CC0", "Public domain"].includes(s.ref.license), `${id}: ${s.ref.license}`);
    assert.ok(s.label && s.kind, id);
  }
});

test("every motif in the library lints clean: known parts, palette roles, inside the box, within the budget per zoom", () => {
  for (const id of motifIds()) assert.deepEqual(lintMotif(motifSpec(id)), [], id);
});

test("lint catches unknown parts, colours that are not roles, shapes outside the box and too many parts", () => {
  assert.match(lintMotif({ parts: [{ part: "spaceship" }] })[0], /unknown part/);
  assert.ok(lintMotif({ parts: [{ part: "onion", role: "#ff0000" }] }).some((p) => /not a palette role/.test(p)));
  assert.ok(lintMotif({ parts: [{ part: "obelisk", h: 3 }] }).some((p) => /leaves the box/.test(p)));
  const crowd = Array.from({ length: PART_BUDGET[0] + 1 }, () => ({ part: "tree" }));
  assert.ok(lintMotif({ parts: crowd }).some((p) => /over the budget/.test(p)));
  // parts marked for nearer zooms do not count at far zoom
  assert.deepEqual(lintMotif({ parts: crowd.map((p, i) => (i ? { ...p, min: "mid" } : p)) }).filter((p) => /far/.test(p)), []);
  assert.deepEqual(lintMotif({ parts: [] }), ["no parts"]);
});

test("painting any motif or part at any zoom uses only palette colours and the kit's own ink, shadow and light", () => {
  for (const upx of [6, 14, 26, 60]) {
    for (const id of motifIds()) {
      const { ctx, used } = recorder();
      motifFromParts(motifSpec(id))(ctx, upx);
      for (const c of used) assert.ok(ALLOWED.has(c), `${id} at ${upx}: ${c}`);
    }
    const { ctx, used } = recorder();
    paintParts(ctx, upx, Object.keys(PARTS).map((part) => ({ part })));
    for (const c of used) assert.ok(ALLOWED.has(c), `parts at ${upx}: ${c}`);
  }
});

test("small sprites drop fine detail and parts marked for nearer zooms", () => {
  assert.deepEqual(TIERS.map((_, k) => k), [0, 1, 2, 3]);
  assert.equal(tierForUpx(8), 0);
  assert.equal(tierForUpx(60), 3);
  const wall = { part: "wall", windows: 4 };
  assert.ok(partShapes(wall, 3).length > partShapes(wall, 0).length);
  const { ctx } = recorder();
  let n = 0;
  const counting = new Proxy(ctx, { get: (o, k) => (k === "fill" ? () => n++ : o[k]) });
  paintParts(counting, 8, [{ part: "tree" }, { part: "tree", min: "near" }]);
  const far = n;
  n = 0;
  paintParts(counting, 40, [{ part: "tree" }, { part: "tree", min: "near" }]);
  assert.ok(n > far);
});

test("paths: the SVG subset parses, bounds cover the points, and arcs become SVG arcs", () => {
  assert.deepEqual(parsePath("M1 2l3 4H10v-2Z"), [["M", 1, 2], ["L", 4, 6], ["L", 10, 6], ["L", 10, 4], ["Z"]]);
  assert.deepEqual(bounds([["M", 0, 0], ["L", 2, -3], ["A", 5, 5, 1, 0, Math.PI * 2]]), [0, -3, 6, 6]);
  const svg = toSvgPath([["M", 13, 12], ["A", 12, 12, 1, 0, Math.PI * 2], ["Z"]]);
  assert.match(svg, /^M13 12/);
  assert.equal((svg.match(/A/g) || []).length, 2);
});

test("every icon kind listed for the next data files has art, inside its box, in palette colours", () => {
  const want = {
    resource: ["wheat", "sunflower", "maize", "sugar_beet", "cattle", "pigs", "poultry", "iron_ore", "manganese", "coal", "gas", "oil", "salt", "titanium", "uranium", "amber", "steel"],
    animal: ["brown_bear", "lynx", "wolf", "bison", "przewalski_horse", "pelican", "steppe_marmot", "stork", "black_stork", "moose", "bustard", "crane", "dolphin", "sturgeon"],
    person: ["writer", "artist", "musician", "scientist", "engineer", "general", "statesman", "merchant", "prophet", "athlete"],
    culture: ["dish", "craft", "music", "rite", "festival"],
  };
  for (const [kind, ids] of Object.entries(want)) {
    for (const id of ids) {
      assert.ok(ICON_KINDS[kind].includes(id), `${kind}/${id} listed`);
      const icon = iconFor(kind, id);
      assert.ok(icon && icon.label && icon.shapes.length, `${kind}/${id}`);
      for (const sh of icon.shapes) {
        for (const r of [sh.fill, sh.stroke]) if (r) assert.ok(color(r), `${kind}/${id}: ${r}`);
        const [x0, y0, x1, y1] = bounds(sh.d);
        assert.ok(x0 >= -0.6 && y0 >= -0.6 && x1 <= 24.6 && y1 <= 24.6, `${kind}/${id} leaves its box: ${[x0, y0, x1, y1]}`);
      }
      const svg = kitIconSVG(kind, id, { size: 16, title: icon.label });
      assert.match(svg, /^<svg [^>]*role="img"/);
      assert.ok(!/undefined|NaN|null/.test(svg), `${kind}/${id} svg`);
    }
  }
  assert.equal(iconFor("resource", "unobtainium"), null);
  assert.equal(kitIconSVG("animal", "dragon"), "");
});

test("skylines from OSM tags: onion roofs give domes in their roof colour", () => {
  const parts = skylineFromBuildings(CITIES.onion_centre);
  const onion = parts.find((p) => p.part === "onion");
  assert.ok(onion, "an onion dome");
  assert.equal(onion.role, "gold");
  assert.equal(skylineFromBuildings(CITIES.green_onion).find((p) => p.part === "onion").role, "copper");
  // an Orthodox church with no roof shape tagged still gets onion domes
  assert.ok(skylineFromBuildings(CITIES.orthodox_untagged_roof).some((p) => p.part === "onion"));
  // a flat-roofed block of flats has no pitched roof; the gabled house has one
  assert.equal(buildingClass({ building: "apartments", "building:levels": "5", "roof:shape": "flat" }).type, "midrise");
  assert.equal(parts.filter((p) => p.part === "roof").length, 1);
});

test("skylines: a Catholic church gets a spire, tall buildings get blocks, and walls take their tagged colour", () => {
  const town = skylineFromBuildings(CITIES.catholic_old_town);
  assert.ok(town.some((p) => p.part === "spire") && !town.some((p) => p.part === "onion"));
  assert.ok(town.some((p) => p.part === "wall" && p.role === "plaster"));
  const towers = skylineFromBuildings(CITIES.towers);
  assert.ok(towers.filter((p) => p.part === "block").length >= 3);
  assert.equal(buildingClass({ building: "industrial" }).type, "industrial");
});

test("skylines stay inside the tile and the part budget, and are the same every time", () => {
  for (const [name, b] of Object.entries(CITIES)) {
    const parts = skylineFromBuildings(b);
    assert.deepEqual(lintMotif({ parts }), [], name);
    assert.deepEqual(skylineFromBuildings(b), parts, `${name} deterministic`);
  }
  const many = skylineFromBuildings(CITIES.many);
  assert.ok(many.some((p) => p.part === "onion"), "the church is picked before the houses");
  assert.ok(many.length <= 12);
  assert.deepEqual(skylineFromBuildings([]), []);
  assert.deepEqual(skylineFromBuildings(null), []);
  assert.ok(skylineFromBuildings(CITIES.junk).length > 0, "bad tags fall back to a house");
});

test("the library is plain JSON data a pipeline can write: no functions, parts are objects with a known part name", () => {
  for (const [id, s] of Object.entries(LIB.motifs)) {
    for (const p of s.parts) {
      assert.equal(typeof p, "object", id);
      assert.ok(PARTS[p.part], `${id}: ${p.part}`);
      for (const v of Object.values(p)) assert.ok(["string", "number", "boolean"].includes(typeof v) || v === null, `${id}: ${JSON.stringify(p)}`);
    }
  }
  assert.ok(BOX.y0 === -1.45 && BOX.x1 === 1.2);
});
