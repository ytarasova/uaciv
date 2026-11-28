"""The Ukraine edition's data (web/data/ua/), built by pipeline/ukraine.py.

The owner's rules (docs/UKRAINE.md, "Rules"), one test class each:

1. Internationally recognised borders: OCHA's 27 regions, neighbours from Natural Earth's Ukraine point-of-view file,
   point layers kept by position.
2. Pre-war baseline: population on 1 January 2022, the economy in 2021, every figure labelled with its year.
3. Crimea and Sevastopol: SSSU's 1 January 2014 population, marked 2014; every other figure null.
4. Donetsk and Luhansk: whole-oblast population, government-controlled-area economy, and the text says so.
5. City economy is an estimate by population share, and every place that shows it says so.
6. A figure not published is null, never zero.
7. Licences: every source cited with its licence; never WDPA.

pipeline/ukraine_economy.py is standard library only, so its rules are tested here without the build group.
"""

import json
import re
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "web" / "data" / "ua"
CRIMEA, SEVASTOPOL, DONETSK, LUHANSK, KYIV = "CRI", "SEV", "DON", "LUH", "KYV"
YIELDS = ("food", "production", "gold", "science", "culture")


def load(name):
    return json.loads((DATA / f"{name}.json").read_text(encoding="utf-8"))


def by_abbr():
    return {s["abbr"]: s for s in load("states")}


class BordersTest(unittest.TestCase):
    """Rule 1."""

    @classmethod
    def setUpClass(cls):
        cls.world = load("world")
        cls.abbr = [s["abbr"] for s in cls.world["states"]]

    def test_the_27_ocha_regions_all_have_land(self):
        self.assertEqual(len(self.abbr), 27)
        self.assertEqual(len(load("states")), 27)
        owned = {o for o in self.world["owner"] if o >= 0}
        self.assertEqual(owned, set(range(27)), "a region has no hex")
        self.assertEqual(len(self.world["counties"]), 139, "136 raions, Kyiv and Sevastopol")

    def test_crimea_is_drawn_as_ukraine(self):
        crimea = self.abbr.index(CRIMEA)
        hexes = sum(1 for o in self.world["owner"] if o == crimea)
        self.assertGreater(hexes, 120, "Crimea's ~25,600 km² must be Ukrainian hexes, not foreign land")

    def test_neighbours_come_from_the_ukraine_point_of_view_file(self):
        sources = {s["id"]: s for s in load("sources")}
        urls = [f["url"] for f in sources["natural_earth"]["files"]]
        self.assertTrue(any(u.endswith("ne_10m_admin_0_countries_ukr.geojson") for u in urls), urls)
        self.assertFalse(any(u.endswith("ne_10m_admin_0_countries.geojson") for u in urls), urls)
        for name in ("ukraine.py", "ukraine_layers.py", "ukraine_resources.py"):
            text = (ROOT / "pipeline" / name).read_text(encoding="utf-8")
            self.assertNotIn("admin_0_countries.geojson", text, f"{name} names Natural Earth's default view")

    def test_the_world_map_draws_crimea_in_ukraine(self):
        from pipeline import build_world_outlines as wo

        outlines = json.loads((ROOT / "web" / "data" / "world-outlines.json").read_text(encoding="utf-8"))
        countries = {c["id"]: c for c in outlines["countries"]}
        simferopol = (34.1, 44.95)
        self.assertTrue(any(wo._in_ring(*simferopol, ring) for ring in countries["UA"]["rings"]))
        self.assertFalse(any(wo._in_ring(*simferopol, ring) for ring in countries["RU"]["rings"]))
        self.assertIn("Ukraine point of view", outlines["source"])

    def test_point_layers_are_kept_by_position_not_country_code(self):
        airports = {a["id"]: a for a in load("infrastructure")["airports"]}
        self.assertEqual(airports["SIP"]["state"], CRIMEA, "Simferopol airport is in Crimea, Ukraine")
        wonders = {w["metrics"]["unesco_id"]: w for w in load("wonders")["wonders"]}
        self.assertIn(wonders["1411"]["state"], (CRIMEA, SEVASTOPOL), "Tauric Chersonese")
        plants = [i for i in load("resources")["items"] if i["state"] == CRIMEA]
        self.assertTrue(plants, "WRI's Crimean solar parks are Ukrainian sites")
        for name in ("ukraine_layers.py", "ukraine_resources.py"):
            text = (ROOT / "pipeline" / name).read_text(encoding="utf-8")
            self.assertNotRegex(text, r'iso_country"\]\s*==|\["country"\]\s*==', f"{name} filters by a country code")


class BaselineTest(unittest.TestCase):
    """Rule 2."""

    def test_population_is_1_january_2022_and_the_economy_2021(self):
        nation = load("nation")
        n = nation["nation"]
        self.assertEqual(nation["year"], 2022)
        self.assertEqual(n["population"], 41_167_335, "SSSU present population, 1 January 2022")
        self.assertEqual(n["gdp_year"], 2021)
        self.assertEqual(n["unemployment_year"], 2021)
        self.assertEqual(nation["employed_year"], 2021)
        self.assertEqual(n["growth_years"], [2011, 2022])
        self.assertTrue(load("edition")["label_years"])

    def test_every_published_region_is_of_the_baseline_years(self):
        for s in load("states"):
            if s["abbr"] in (CRIMEA, SEVASTOPOL):
                continue
            with self.subTest(region=s["abbr"]):
                self.assertEqual(s["growth_years"], [2011, 2022])
                self.assertEqual(s["gdp_year"], 2021)
                self.assertEqual(s["unemployment_year"], 2021)
                self.assertNotIn("population_year", s, "only an older count names its own year")

    def test_the_nation_is_the_sum_of_the_25_published_regions(self):
        states = load("states")
        published = [s for s in states if s["abbr"] not in (CRIMEA, SEVASTOPOL)]
        n = load("nation")["nation"]
        self.assertEqual(sum(s["population"] for s in published), n["population"])
        self.assertEqual(sum(s["gdp"] for s in published), n["gdp"])
        self.assertEqual(n["gdp"], 5_450_849_000_000, "SSSU's 2021 GDP")


class CrimeaAndSevastopolTest(unittest.TestCase):
    """Rule 3."""

    KEEP = {"abbr", "name", "code", "pcode", "population", "population_year", "ranks"}

    def assert_all_null(self, row, what):
        for key, value in row.items():
            if key in self.KEEP:
                continue
            with self.subTest(what=what, key=key):
                if isinstance(value, dict):
                    self.assertTrue(all(v is None for v in value.values()), f"{key}: {value}")
                else:
                    self.assertIsNone(value)

    def test_regions_show_their_2014_population_and_nothing_else(self):
        states = by_abbr()
        self.assertEqual(states[CRIMEA]["population"], 1_967_259)
        self.assertEqual(states[SEVASTOPOL]["population"], 385_870)
        for abbr in (CRIMEA, SEVASTOPOL):
            self.assertEqual(states[abbr]["population_year"], 2014)
            self.assertEqual(states[abbr]["ranks"], {}, "no rank from figures they do not have")
            self.assert_all_null(states[abbr], abbr)

    def test_sevastopol_city_has_no_figure_but_its_2014_population(self):
        city = next(c for c in load("cities") if c["id"] == "ua-sevastopol")
        self.assertEqual(city["population"], 385_870)
        self.assertEqual(city["population_year"], 2014)
        self.assertTrue(all(v is None for v in city["yields"].values()))
        for key in ("gdp", "jobs", "employed", "unemployment", "avg_wage", "growth"):
            self.assertIsNone(city[key], key)
        self.assertFalse([c for c in load("cities") if c["states"] == [CRIMEA]],
                         "no Crimean city: SSSU publishes no settlement figures there since 2014")

    def test_lenses_and_raions_are_empty_there(self):
        world, lenses = load("world"), load("lenses")["lenses"]
        regions = {world["states"].index(s) for s in world["states"] if s["abbr"] in (CRIMEA, SEVASTOPOL)}
        cells = [i for i, o in enumerate(world["owner"]) if o in regions]
        for lens in lenses:
            if lens["group"] == "land":
                continue  # land cover is terrain, drawn on every hex
            with self.subTest(lens=lens["id"]):
                self.assertTrue(all(lens["values"][i] is None for i in cells))
        table = load("counties")
        cols = table["columns"]
        for row in table["rows"]:
            r = dict(zip(cols, row))
            if r["state"] in (CRIMEA, SEVASTOPOL):
                for key in ("population", "density", "urban", "wage"):
                    self.assertIsNone(r[key], (r["geoid"], key))

    def test_figures_never_read_the_economy_for_them(self):
        from pipeline.ukraine_economy import figures

        class Exploding:
            def region(self, *_):
                raise AssertionError("Crimea's row must not read any 2021 figure")

        row = figures("UA01", {2011: 1_965_000, 2014: 1_967_259, 2022: 1_900_000}, Exploding())
        self.assertEqual((row["population"], row["population_year"]), (1_967_259, 2014))
        self.assertIsNone(row["growth"])
        self.assertTrue(all(v is None for v in row["yields"].values()))


class DonbasTest(unittest.TestCase):
    """Rule 4."""

    def test_the_text_pack_and_almanac_say_what_is_combined(self):
        pack = load("text")
        for key in ("almanac.about", "almanac.regions", "almanac.amenities", "fields.gdp_pc", "panel.region_foot"):
            with self.subTest(key=key):
                self.assertIn("Donetsk and Luhansk", pack[key])
                self.assertRegex(pack[key], "government-controlled")

    def test_donbas_cities_carry_the_caveat(self):
        cities = [c for c in load("cities") if c["states"][0] in (DONETSK, LUHANSK)]
        self.assertTrue(cities)
        for c in cities:
            self.assertIn("government-controlled part", c["full"], c["name"])

    def test_estimate_note_names_the_mixed_bases(self):
        from pipeline.ukraine_economy import estimate_note

        self.assertIn("government-controlled", estimate_note("Donetsk Oblast", "UA14"))
        self.assertNotIn("government-controlled", estimate_note("Lviv Oblast", "UA46"))


class CityEstimateTest(unittest.TestCase):
    """Rule 5."""

    @classmethod
    def setUpClass(cls):
        cls.cities, cls.states = load("cities"), by_abbr()

    def test_every_city_but_kyiv_and_sevastopol_is_labelled_an_estimate(self):
        for c in self.cities:
            if c["id"] in ("ua-kyiv", "ua-sevastopol"):
                continue
            region = self.states[c["states"][0]]
            with self.subTest(city=c["name"]):
                self.assertTrue(c["estimated"])
                self.assertIn(f"estimated from {region['name']} figures by population share", c["full"])

    def test_estimates_are_the_oblast_times_the_population_share(self):
        for c in self.cities:
            if not c.get("estimated"):
                continue
            region = self.states[c["states"][0]]
            share = c["population"] / region["population"]
            with self.subTest(city=c["name"]):
                self.assertAlmostEqual(c["estimate_share"], share, places=5)
                for k in YIELDS:
                    self.assertLessEqual(abs(c["yields"][k] - region["yields"][k] * share), 1)
                self.assertIsNone(c["unemployment"], "a rate is not apportioned")

    def test_kyiv_is_its_own_published_figures(self):
        kyiv = next(c for c in self.cities if c["id"] == "ua-kyiv")
        region = self.states[KYIV]
        self.assertFalse(kyiv["estimated"])
        self.assertTrue(kyiv["capital"])
        self.assertEqual(kyiv["yields"], region["yields"])
        self.assertEqual(kyiv["gdp"], 1_276_376_000_000)
        self.assertEqual(kyiv["unemployment"], region["unemployment"])

    def test_tooltip_city_view_and_almanac_say_so(self):
        pack = load("text")
        for key in ("almanac.about", "almanac.amenities", "cv.economy_note", "cv.workforce_note", "panel.city_foot.gdp"):
            with self.subTest(key=key):
                self.assertRegex(pack[key], r"estimated from (its|their) oblast's figures by population share")

    def test_city_fields_apportion_counts_but_not_rates(self):
        from pipeline.ukraine_economy import city_fields

        oblast = {"population": 1000, "jobs": {"agriculture": 100, "arts": 10}, "gdp": 5_000_000,
                  "yields": {"food": 100, "production": None, "gold": 5_000_000, "science": 40, "culture": 10}}
        got = city_fields("UA46", oblast, 250)
        self.assertEqual(got["jobs"], {"agriculture": 25, "arts": 2})
        self.assertEqual(got["gdp"], 1_250_000)
        self.assertEqual(got["yields"], {"food": 25, "production": None, "gold": 1_250_000, "science": 10, "culture": 2})
        self.assertIsNone(got["unemployment"])
        self.assertTrue(got["estimated"])


class NoZeroForUnpublishedTest(unittest.TestCase):
    """Rule 6."""

    def test_no_economic_figure_is_zero(self):
        rows = list(load("states")) + list(load("cities")) + [load("nation")["nation"]]
        for r in rows:
            for k in YIELDS:
                self.assertNotEqual(r["yields"][k], 0, (r.get("abbr") or r.get("id"), k))
            for k in ("gdp", "unemployment", "avg_wage", "population"):
                self.assertNotEqual(r.get(k), 0, (r.get("abbr") or r.get("id"), k))

    def test_unpublished_values_read_as_null(self):
        from pipeline.ukraine_economy import number, read_grp

        for v in ("NA", "", None, "…", "nan"):
            self.assertIsNone(number(v), v)
        with tempfile.TemporaryDirectory() as d:
            path = Path(d) / "grp.json"
            path.write_text(json.dumps([[], [{"code": "коди"},
                                              {"code": "0000000000", "period": 2021, "data": 10},
                                              {"code": "0100000000", "period": 2021, "data": "NA"},
                                              {"code": "0500000000", "period": 2021, "data": 10}]]))
            regions, nation = read_grp(path)
        self.assertIsNone(regions["UA01"])
        self.assertEqual(regions["UA05"], 10e6)
        self.assertEqual(nation, 10e6)

    def test_suppressed_raion_wages_are_null_not_zero(self):
        wage = next(lens for lens in load("lenses")["lenses"] if lens["id"] == "wage")
        values = [v for v in wage["values"] if v is not None]
        self.assertTrue(values and min(values) > 0)


class SourcesTest(unittest.TestCase):
    """Rule 7."""

    def test_every_source_has_a_licence_and_no_wdpa(self):
        doc = (ROOT / "docs" / "UKRAINE.md").read_text(encoding="utf-8")
        for s in load("sources"):
            with self.subTest(source=s["id"]):
                self.assertTrue(s["license"].strip())
                self.assertIn(s["license"], doc, "docs/UKRAINE.md cites the licence as the publisher states it")
                self.assertNotRegex(json.dumps(s).lower(), "wdpa|protectedplanet")
                for f in s["files"]:
                    self.assertRegex(f["sha256"], r"^[0-9a-f]{64}$")


class EditionTest(unittest.TestCase):
    def test_manifest_and_index(self):
        index = json.loads((ROOT / "web" / "data" / "editions.json").read_text(encoding="utf-8"))
        self.assertEqual(index["default"], "ua")
        self.assertIn({"id": "ua", "name": "Ukraine", "emblem": "🌻"}, index["editions"])
        self.assertEqual({"us", "ca", "my"} - {e["id"] for e in index["editions"]}, set(), "the other editions stay")
        m = load("edition")
        self.assertEqual(m["currency"], {"code": "UAH", "symbol": "₴", "words": "hryvnias"})
        for left_out in ("districts", "citizens", "trade", "military", "disasters"):
            self.assertNotIn(left_out, m["files"])

    def test_cities_are_settlements_of_20000_or_more(self):
        cities = load("cities")
        self.assertEqual(len({c["id"] for c in cities}), len(cities))
        self.assertEqual(len({c["cell"] for c in cities}), len(cities), "one banner per hex")
        for c in cities:
            self.assertGreaterEqual(c["population"], 20_000, c["name"])
            self.assertEqual(c["metro"], c["population"] >= 50_000, c["name"])
        self.assertEqual(cities[0]["id"], "ua-kyiv")

    def test_the_usd_rate_is_the_nbu_2021_mean(self):
        rate = load("nation")["usd_rate"]
        self.assertEqual(rate["uah_per_usd"], 27.2835)
        self.assertRegex(load("text")["almanac.about"], re.escape("27.2835"))


if __name__ == "__main__":
    unittest.main()
