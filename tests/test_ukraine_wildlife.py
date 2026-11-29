"""Wildlife in the Ukraine edition (docs/UKRAINE.md, "Wildlife"): Ramsar wetlands as wonders and one signature animal
per region (animals.json), built by pipeline/ukraine_wildlife.py.

The pipeline module is read with ast, never imported: the deploy runs this suite without the build group.
"""

import ast
import json
import math
import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "web" / "data" / "ua"
SRC = (ROOT / "pipeline" / "ukraine_wildlife.py").read_text(encoding="utf-8")
JARGON = r"\.(py|json|js|csv)\b|pipeline/|GADM|facet|taxonKey"


def load(name):
    return json.loads((DATA / f"{name}.json").read_text(encoding="utf-8"))


def constant(name):
    node = next(n for n in ast.parse(SRC).body if isinstance(n, ast.Assign)
                and any(getattr(t, "id", None) == name for t in n.targets))
    return ast.literal_eval(node.value)


def centre(grid, cell):
    col, row = cell % grid["cols"], cell // grid["cols"]
    r = grid["radius"]
    return math.sqrt(3) * r * (col + 0.5 * (row & 1)), 1.5 * r * row


def kit_animals():
    js = (ROOT / "web" / "js" / "render" / "art" / "kit-icons.js").read_text(encoding="utf-8")
    block = js[js.index("  animal: {"):js.index("  person: {")]
    return set(re.findall(r"^    (\w+): \{ label", block, re.M))


class AnimalsTest(unittest.TestCase):
    """One signature animal per region: counts only, CC0/CC BY records only, shown for the region, never at a site."""

    FIELDS = {"species", "name", "icon", "gbif_key", "records", "share", "specialisation", "text", "red_data_book", "sensitive",
              "sensitive_why", "cell", "x", "y", "credit"}

    @classmethod
    def setUpClass(cls):
        cls.doc = load("animals")
        cls.world = load("world")
        cls.abbrs = [s["abbr"] for s in cls.world["states"]]

    def test_manifest_lists_the_file(self):
        self.assertIn("animals", load("edition")["files"])

    def test_one_animal_per_region_with_records(self):
        # every region has a species with enough records, Kyiv and Sevastopol among them (GBIF has them as regions)
        self.assertEqual(set(self.doc["regions"]), set(self.abbrs))
        self.assertEqual(self.doc["regions"]["IVF"]["name"], "Brown bear")
        self.assertEqual(self.doc["regions"]["KHA"]["name"], "Steppe marmot")
        self.assertEqual(self.doc["regions"]["KYO"]["name"], "Przewalski's horse")
        self.assertIn(self.doc["regions"]["CRI"]["icon"], ("dolphin",), "Crimea's records are counted as Ukraine's")

    def test_the_animal_most_typical_of_each_region_with_variety(self):
        from collections import Counter

        per = Counter(a["name"] for a in self.doc["regions"].values())
        self.assertLessEqual(max(per.values()), 6, per)
        self.assertGreaterEqual(len(per), 12, per)
        self.assertNotIn("White stork", per, "the village stork is left out of the shortlist")
        for a in self.doc["regions"].values():
            self.assertGreaterEqual(a["records"], 10)
            self.assertGreater(a["specialisation"], 1, "more typical of the region than of the country")

    def test_every_entry_is_complete_and_plain(self):
        icons = kit_animals()
        for abbr, a in self.doc["regions"].items():
            with self.subTest(region=abbr):
                self.assertEqual(set(a), self.FIELDS)
                self.assertIn(a["icon"], icons, "an art-kit animal icon")
                self.assertGreaterEqual(a["records"], self.doc["min_records"])
                self.assertTrue(0 < a["share"] <= 1)
                self.assertTrue(30 <= len(a["text"]) <= 160, a["text"])
                self.assertNotRegex(a["text"], JARGON)
                self.assertIsInstance(a["red_data_book"], bool)
                if a["red_data_book"]:
                    self.assertTrue(a["sensitive"])
                self.assertEqual(a["sensitive"], bool(a["sensitive_why"]))
                self.assertEqual(a["credit"], "GBIF.org occurrence data, CC0/CC BY datasets")
        self.assertEqual(self.doc["credit"], "GBIF.org occurrence data, CC0/CC BY datasets")
        self.assertEqual(self.doc["years"], [1990, 2021])

    def test_red_data_book_and_sensitive_species(self):
        regions = self.doc["regions"]
        self.assertTrue(regions["IVF"]["red_data_book"], "the brown bear is on the Red Data Book")
        self.assertFalse(regions["KYO"]["red_data_book"], "Przewalski's horse is not")
        self.assertTrue(regions["ODE"]["sensitive"], "pelicans nest in colonies")

    def test_no_occurrence_coordinates_are_shipped(self):
        grid = self.world["grid"]
        city = {c for p in load("cities") for c in p.get("footprint") or [p["cell"]]}
        for abbr, a in self.doc["regions"].items():
            with self.subTest(region=abbr):
                x, y = centre(grid, a["cell"])
                self.assertEqual((a["x"], a["y"]), (round(x, 1), round(y, 1)), "the icon stands at a hex centre")
                self.assertEqual(self.world["owner"][a["cell"]], self.abbrs.index(abbr), "on its own region's land")
                self.assertEqual(self.world["water"][a["cell"]], 0)
                free = [c for c, o in enumerate(self.world["owner"]) if o == self.abbrs.index(abbr)
                        and self.world["water"][c] == 0 and c not in city]
                if free:  # a city region whose land is all city (Kyiv, Sevastopol) shares the city's hex
                    self.assertNotIn(a["cell"], city)
        self.assertEqual(len({a["cell"] for a in self.doc["regions"].values()}), len(self.doc["regions"]))
        for path in DATA.glob("*.json"):
            text = path.read_text(encoding="utf-8")
            with self.subTest(file=path.name):
                self.assertNotRegex(text, r"decimalLatitude|decimalLongitude|occurrenceID|gbifID")

    def test_only_counts_of_cc0_and_cc_by_records_are_fetched(self):
        params = constant("COUNT_PARAMS")
        self.assertEqual(params["license"], ["CC0_1_0", "CC_BY_4_0"])
        self.assertEqual(params["limit"], 0, "counts only, never an occurrence")
        self.assertEqual(params["gadmLevel0Gid"], "UKR", "by GBIF's map of Ukraine, which keeps Crimea")
        self.assertNotIn("country", params)
        sources = {s["id"]: s for s in load("sources")}
        gbif = sources["gbif_occurrences"]
        self.assertEqual(len(gbif["files"]), len(constant("SPECIES")))
        for f in gbif["files"]:
            url = f["url"]
            self.assertTrue(url.startswith("https://api.gbif.org/v1/occurrence/search?"), url)
            self.assertEqual(re.findall(r"license=([A-Z0-9_]+)", url), ["CC0_1_0", "CC_BY_4_0"])
            self.assertIn("&limit=0", url)
            self.assertNotIn("country=", url)
            self.assertIn("year=1990%2C2021", url)
        self.assertTrue(gbif["datasets"], "the datasets behind the counts are credited")
        for d in gbif["datasets"]:
            # counted by each record's own licence: a dataset under a stricter licence adds only its open records
            self.assertTrue(d["license"] in ("CC0 1.0", "CC BY 4.0")
                            or d["license"].startswith("CC0 1.0 or CC BY 4.0 records only"), d["license"])
            self.assertTrue(d["title"] and d["publisher"] and d["records"] > 0)
            self.assertRegex(d["key"], r"^[0-9a-f-]{36}$")
        self.assertEqual(sources["gbif_redbook"]["license"], "CC0 1.0")
        self.assertIn("bca0cf23-b459-4164-a552-9b90825ee255", sources["gbif_redbook"]["files"][0]["url"])

    def test_the_rule_and_placement_are_plain(self):
        self.assertNotRegex(self.doc["rule"], JARGON)
        self.assertLessEqual(len(re.findall(r"[.!?](\s|$)", self.doc["rule"])), 2)
        self.assertIn("shown for the oblast, not at a site", self.doc["placement"].casefold())
        self.assertTrue(self.doc["rule"].startswith("The animal most typical of the oblast, by open records 1990-2021"))
        self.assertEqual(constant("MIN_RECORDS"), 10)
        self.assertEqual(self.doc["min_records"], 10)

    def test_the_engine_shows_it_only_where_shipped(self):
        layers = (ROOT / "web" / "js" / "ext" / "layers" / "index.js").read_text(encoding="utf-8")
        self.assertRegex(layers, r'id: "wildlife", file: "animals", label: "Wildlife"')
        panel = (ROOT / "web" / "js" / "ui" / "wildlife.js").read_text(encoding="utf-8")
        self.assertIn('"wildlife.signature": "Signature animal"', panel)
        land = (ROOT / "web" / "js" / "ext" / "advisors" / "views" / "land.js").read_text(encoding="utf-8")
        self.assertIn('if (declares("animals"))', land)
        main = (ROOT / "web" / "js" / "main.js").read_text(encoding="utf-8")
        self.assertRegex(main, r'const EAGER_DATA = \[[^\]]*"animals"')


class RamsarTest(unittest.TestCase):
    """The largest Ramsar wetlands as habitat wonders: points and facts only, inside Ukraine, each described."""

    @classmethod
    def setUpClass(cls):
        cls.doc = load("wonders")
        cls.rows = [w for w in cls.doc["wonders"] if w["rule"] == "ramsar"]
        cls.world = load("world")

    def test_rule_follows_the_national_parks(self):
        ids = [r["id"] for r in self.doc["rules"]]
        self.assertEqual(ids[ids.index("national_park") + 1], "ramsar")
        rule = self.doc["rules"][ids.index("ramsar")]
        self.assertEqual(rule["kinds"], ["habitat"])
        self.assertIn("Ramsar", rule["kind_name"])
        merged = [r for w in self.doc["wonders"] for r in w["metrics"].get("ramsar", [])]
        self.assertEqual(len(self.rows) + len(merged), constant("RAMSAR_TOP"), "every one of the largest is shown")
        self.assertEqual(len({r["id"] for r in merged} | {w["metrics"]["ramsar_id"] for w in self.rows}),
                         constant("RAMSAR_TOP"))
        self.assertIn(f"so {len(self.rows)} appear", rule["text"])

    def test_every_wetland_is_inside_ukraine_with_a_description_and_motif(self):
        abbrs = [s["abbr"] for s in self.world["states"]]
        motifs = set(json.loads((ROOT / "web" / "data" / "motifs.json").read_text(encoding="utf-8"))["motifs"])
        sites = (ROOT / "web" / "js" / "render" / "art" / "sites.js").read_text(encoding="utf-8")
        labels = re.search(r"export const MOTIF_LABELS = \{(.*?)\};", sites, re.S).group(1)
        self.assertGreaterEqual(len(self.rows), 5)
        for w in self.rows:
            with self.subTest(wonder=w["id"]):
                self.assertEqual(w["kind"], "habitat")
                self.assertIn(w["state"], abbrs)
                self.assertGreaterEqual(self.world["owner"][w["cell"]], 0)
                self.assertTrue(60 <= len(w["description"]) <= 260, w["description"])
                self.assertTrue(w["motif"] in motifs or re.search(rf"\b{w['motif']}:", labels), w["motif"])
                self.assertGreater(w["metrics"]["area_ha"], 0)
        syvash = next(w for w in self.rows if w["metrics"]["ramsar_id"] == 769)
        self.assertIn(syvash["state"], ("CRI", "KHE"), "Eastern Syvash is Ukraine's")

    def test_every_description_cites_its_source(self):
        for rid in constant("RAMSAR"):
            self.assertRegex(SRC, rf"# https://rsis\.ramsar\.org/ris/{rid}\n\s+{rid}: \(", rid)

    def test_no_ramsar_boundary_is_shipped(self):
        for w in self.rows:
            self.assertIsNone(w["cells"])
        src = {s["id"]: s for s in load("sources")}["ramsar_rsis"]
        for f in src["files"]:
            self.assertIn("typeNames=ramsar_sdi:features_centroid_published", f["url"])
        self.assertNotIn("features_published&", SRC)
        for path in DATA.glob("*.json"):
            self.assertNotIn("MultiPolygon", path.read_text(encoding="utf-8"), path.name)
        docs = (ROOT / "docs" / "UKRAINE.md").read_text(encoding="utf-8")
        self.assertIn("no Ramsar boundary is shipped", docs)

    def test_a_wetland_already_shown_is_named_on_its_wonder(self):
        same = constant("SAME_SITE")
        by_id = {w["id"]: w for w in self.doc["wonders"]}
        for rid, (wid, osm) in same.items():
            self.assertIn(rid, [r["id"] for r in by_id[wid]["metrics"]["ramsar"]], wid)
            self.assertRegex(osm, r"^[rw]\d+$", "matched by the reserve's OpenStreetMap boundary")
        tips = (ROOT / "web" / "js" / "ext" / "layers" / "tips.js").read_text(encoding="utf-8")
        self.assertIn("const k = rule?.kind_name || WONDER_KINDS[x.kind]?.name", tips)
        self.assertIn("mt.ramsar", tips)


if __name__ == "__main__":
    unittest.main()
