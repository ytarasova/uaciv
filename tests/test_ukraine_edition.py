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

import csv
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
        wonders = {w["metrics"]["unesco_id"]: w for w in load("wonders")["wonders"] if w["rule"] == "world_heritage"}
        self.assertIn(wonders["1411"]["state"], (CRIMEA, SEVASTOPOL), "Tauric Chersonese")
        plants = [i for i in load("resources")["items"] if i["state"] == CRIMEA]
        self.assertTrue(plants, "Crimea's pre-2014 plants are Ukrainian sites")
        for name in ("ukraine_layers.py", "ukraine_resources.py", "ukraine_wonders.py"):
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
            caveat = "occupied since 2014: no economic figures" if c.get("occupied_since") else "government-controlled part"
            self.assertIn(caveat, c["full"], c["name"])

    def test_estimate_note_names_the_mixed_bases(self):
        from pipeline.ukraine_economy import estimate_note

        self.assertIn("government-controlled", estimate_note("Donetsk Oblast", "UA14"))
        self.assertNotIn("government-controlled", estimate_note("Lviv Oblast", "UA46"))

    def test_cities_occupied_since_2014_have_no_economy(self):
        cities = load("cities")
        donetsk = next(c for c in cities if c["name"] == "Donetsk" and c["states"] == [DONETSK])
        self.assertEqual(donetsk["population"], 901_645, "SSSU's estimate stays")
        self.assertTrue(all(v is None for v in donetsk["yields"].values()), donetsk["yields"])
        for key in ("jobs", "employed", "gdp", "unemployment", "avg_wage"):
            self.assertIsNone(donetsk[key], key)
        self.assertFalse(donetsk["estimated"])
        self.assertEqual(donetsk["occupied_since"], 2014)
        self.assertEqual(donetsk["full"], "Donetsk, Donetsk Oblast · occupied since 2014: no economic figures")
        for name in ("Luhansk", "Makiivka", "Horlivka", "Alchevsk", "Debaltseve"):
            city = next(c for c in cities if c["name"] == name)
            self.assertTrue(all(v is None for v in city["yields"].values()), name)

    def test_same_name_cities_are_told_apart_by_code_not_name(self):
        # Luhansk Oblast's Pervomaisk is Sokolohirsk in COD-AB v05; Mykolaiv Oblast's keeps the name.
        pervomaisk = {c["states"][0]: c for c in load("cities") if re.match(r"(Pervomaisk|\w+ \(formerly Pervomaisk\)),",
                                                                               c["full"])}
        self.assertIn(LUHANSK, pervomaisk)
        self.assertTrue(all(v is None for v in pervomaisk[LUHANSK]["yields"].values()))
        others = [c for abbr, c in pervomaisk.items() if abbr != LUHANSK]
        self.assertTrue(others, "the Pervomaisk outside Luhansk Oblast")
        for c in others:
            self.assertTrue(c["estimated"])
            self.assertTrue(all(v is not None for v in c["yields"].values()), c["full"])

    def test_controlled_cities_are_apportioned_on_the_controlled_population(self):
        states, cities = by_abbr(), load("cities")
        for abbr in (DONETSK, LUHANSK):
            base = states[abbr]["gdp_population"]
            self.assertLess(base, states[abbr]["population"], "the government-controlled part, not the oblast")
            self.assertEqual(states[abbr]["controlled_population"], base)
        kramatorsk = next(c for c in cities if c["name"] == "Kramatorsk")
        self.assertTrue(kramatorsk["estimated"])
        self.assertAlmostEqual(kramatorsk["estimate_share"], kramatorsk["population"] / states[DONETSK]["gdp_population"],
                               places=5)
        self.assertEqual(kramatorsk["full"], "Kramatorsk, Donetsk Oblast · estimated from Donetsk Oblast figures by "
                                             "population share (government-controlled part only)")

    def test_the_occupied_list_is_a_cited_official_source(self):
        source = next(s for s in load("sources") if s["id"] == "mintot_occupied")
        self.assertIn("Ministry", source["publisher"])
        self.assertRegex(source["files"][0]["url"], r"^https://zakon\.rada\.gov\.ua/laws/show/z1668-22/ed\d{8}/print$")

    def test_occupied_list_is_read_by_code_and_date(self):
        from pipeline.ukraine_economy import is_occupied, occupied_prefixes

        page = ("<p>I. Території бойових дій</p><table><tr><td>UA14160050000099999</td><td>x</td><td>07.04.2014</td>"
                "<td></td></tr></table><p>II. Тимчасово окуповані Російською Федерацією території України</p><table>"
                "<tr><td>UA14080000000098686</td><td>Вся територія Донецького району</td><td>07.04.2014</td><td></td></tr>"
                "<tr><td>UA14140090060031382</td><td>с. Заїченко</td><td>07.04.2014</td><td> </td></tr>"
                "<tr><td>UA44120010000044132</td><td>Гірська громада</td><td>23.06.2022</td><td></td></tr>"
                "<tr><td>UA14120190010047280</td><td>м. Святогірськ</td><td>12.04.2014</td><td>05.07.2014</td></tr>"
                "</table>")
        prefixes = occupied_prefixes(page)
        self.assertEqual(prefixes, {"UA1408": 2014, "UA1414009006": 2014})
        self.assertTrue(is_occupied("UA14080030010048113", prefixes), "Donetsk city, in Donetskyi raion")
        self.assertFalse(is_occupied("UA14140090010012345", prefixes), "another village of the same hromada")
        self.assertFalse(is_occupied("UA44120010010012345", prefixes), "occupied in 2022: not before the baseline")
        self.assertFalse(is_occupied("UA14160050010012345", prefixes), "section I lists combat areas, not occupation")

    def test_city_fields_of_an_occupied_city_are_null(self):
        from pipeline.ukraine_economy import city_fields

        oblast = {"population": 1000, "controlled_population": 500, "jobs": {"agriculture": 100}, "gdp": 5_000_000,
                  "yields": {"food": 100, "production": 10, "gold": 5_000_000, "science": 40, "culture": 10}}
        got = city_fields("UA14", oblast, 250, occupied=True)
        self.assertTrue(all(v is None for v in got["yields"].values()))
        self.assertIsNone(got["jobs"])
        self.assertIsNone(got["gdp"])
        self.assertFalse(got["estimated"])
        controlled = city_fields("UA14", oblast, 250)
        self.assertEqual(controlled["estimate_share"], 0.5, "share of the government-controlled population")
        self.assertEqual(controlled["yields"]["food"], 50)


class CityEstimateTest(unittest.TestCase):
    """Rule 5."""

    @classmethod
    def setUpClass(cls):
        cls.cities, cls.states = load("cities"), by_abbr()

    def test_every_city_but_kyiv_and_sevastopol_is_labelled_an_estimate(self):
        for c in self.cities:
            if c["id"] in ("ua-kyiv", "ua-sevastopol") or c.get("occupied_since"):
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
            share = c["population"] / region["gdp_population"]  # Donetsk and Luhansk: the controlled population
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


class WonderMotifTest(unittest.TestCase):
    """Each wonder names the drawing that says what it is (wonders.json `motif`), one the map can draw."""

    def test_every_wonder_names_a_motif_the_map_draws(self):
        sites = (ROOT / "web" / "js" / "render" / "art" / "sites.js").read_text(encoding="utf-8")
        labels = re.search(r"export const MOTIF_LABELS = \{(.*?)\};", sites, re.S).group(1)
        painted = re.search(r"const MOTIF_PAINT = \{(.*?)\n\};", sites, re.S).group(1)
        # a motif is a painter in sites.js or a kit spec in the shared library (render/art/kit.js)
        specs = json.loads((ROOT / "web" / "data" / "motifs.json").read_text(encoding="utf-8"))["motifs"]
        for w in json.loads((DATA / "wonders.json").read_text(encoding="utf-8"))["wonders"]:
            with self.subTest(wonder=w["short"]):
                if w["motif"] in specs:
                    self.assertTrue(specs[w["motif"]]["parts"], "a spec with no parts")
                    continue
                self.assertRegex(labels, rf"\b{w['motif']}:", "no label for the motif")
                self.assertRegex(painted, rf"\b{w['motif']}:", "no painter for the motif")
        model = (ROOT / "web" / "js" / "ext" / "layers" / "model.js").read_text(encoding="utf-8")
        self.assertIn("if (x?.motif && (MOTIF_LABELS[x.motif] || motifSpec(x.motif))) return x.motif;", model)


class NationalGrowthTest(unittest.TestCase):
    """Ukraine's population change compares the same regions both years: the 25 with 2022 figures (rule 3)."""

    def test_growth_is_over_the_regions_with_both_years(self):
        from pipeline.ukraine_economy import national_growth

        series = {"UA00": {2011: 1000, 2022: 800}, "UA01": {2011: 200, 2014: 210},
                  "UA05": {2011: 500, 2022: 450}, "UA46": {2011: 300, 2022: 300}, "UA85": {2011: 50, 2014: 51}}
        self.assertEqual(national_growth(series), round(750 / 800 - 1, 4), "Crimea and Sevastopol left out")

    def test_the_nation_matches_its_regions(self):
        published = [s for s in load("states") if s["abbr"] not in (CRIMEA, SEVASTOPOL)]
        start = sum(s["population"] / (1 + s["growth"]) for s in published)
        growth = load("nation")["nation"]["growth"]
        self.assertAlmostEqual(growth, sum(s["population"] for s in published) / start - 1, places=3)
        self.assertAlmostEqual(growth, -0.052, places=3)
        self.assertIn("Crimea and Sevastopol", load("text")["advisor.people.growth_note"])


class NamesTest(unittest.TestCase):
    """Every name in the Ukrainian national transliteration (Cabinet of Ministers resolution No. 55 of 2010)."""

    RUSSIAN_FORMS = ("Kiev", "Zaporozhye", "Zaporizhia", "Kirovograd", "Kremenchug", "Karkov", "Dneipro", "Vinnitsa",
                     "Gavyryshivka", "Igor Sikorsky", "Berdyansk", "Suprunovka", "Kakhnovka", "Kam'yanets",
                     "Slavyansk", "Mironovskaya", "Kurakhov", "Vuglegirska", "Zuevskaya", "Nikolayevka", "Ohotnikovo",
                     "Mityaevo", "Perovo", "Dunayskaya", "Limanskaya", "Priozernaya", "Voznesenk", "Bolgrad",
                     "Severodonetsk", "Donbascenergo", "Dniprodzerzhynsk", "Rouno")

    def test_no_russian_or_misspelt_form_anywhere(self):
        for path in sorted(DATA.glob("*.json")):
            text = path.read_text(encoding="utf-8")
            for form in self.RUSSIAN_FORMS:
                with self.subTest(file=path.name, form=form):
                    self.assertNotRegex(text, rf"\b{re.escape(form)}\b")

    def test_airports_are_open_and_in_their_own_city(self):
        airports = {a["id"]: a for a in load("infrastructure")["airports"]}
        for a in airports.values():
            self.assertNotRegex(a["name"], r"(?i)closed", a["id"])
        self.assertNotIn("NLV", airports, "OurAirports marks Mykolaiv closed")
        self.assertEqual(airports["KCP"]["city"], "Kamianets-Podilskyi")
        self.assertEqual(airports["KGO"]["name"], "Kropyvnytskyi Airport")

    def test_cities_take_the_current_official_names(self):
        cities = {c["name"]: c for c in load("cities")}
        self.assertNotIn("Chervonohrad", cities)
        self.assertIn("(formerly Chervonohrad)", cities["Sheptytskyi"]["full"])
        self.assertIn("Samar", cities)
        raions = {c["name"] for c in load("world")["counties"]}
        self.assertIn("Sheptytskyi Raion", raions, "cities and raions share COD-AB v05's naming date")
        self.assertIn("Kyiv", raions, "a city region is its own raion, named as the city")


class VisitorTextTest(unittest.TestCase):
    """Rule and source texts are for a visitor: short, no file names, no build jargon; method notes are in
    docs/UKRAINE.md."""

    JARGON = r"\.(py|json|js|csv)\b|pipeline/|build time|As retrieved|as retrieved|scale rank|U\.S\. edition|renderer|hex-centre"

    def assert_plain(self, text, what, sentences=2):
        self.assertNotRegex(text, self.JARGON, what)
        self.assertLessEqual(len(re.findall(r"[.!?](\s|$)", text)), sentences, what)

    def test_every_wonder_rule_has_a_short_label_and_plain_text(self):
        for rule in load("wonders")["rules"]:
            with self.subTest(rule=rule["id"]):
                self.assertTrue(0 < len(rule["label"]) <= 60, rule["label"])
                self.assert_plain(rule["text"], rule["id"])

    def test_infrastructure_rules_and_vintages_are_plain(self):
        infra = load("infrastructure")
        for key, text in infra["rules"].items():
            with self.subTest(rule=key):
                self.assert_plain(text, key)
        for key, text in infra["vintage"].items():
            self.assertNotRegex(text, self.JARGON, key)

    def test_sources_are_plain_and_dated(self):
        for s in load("sources"):
            with self.subTest(source=s["id"]):
                self.assertNotRegex(s["description"], self.JARGON)
                self.assertNotRegex(s["vintage"], self.JARGON)
        self.assertNotRegex(json.dumps(load("wonders")["vintage"]), self.JARGON)

    def test_listed_wonders_are_in_alphabetical_order_of_their_short_names(self):
        wonders = load("wonders")["wonders"]
        for rule in ("world_heritage", "tentative", "landmark"):
            listed = [w for w in wonders if w["rule"] == rule]
            shorts = [w["short"] for w in listed]
            self.assertEqual(shorts, sorted(shorts, key=str.casefold), rule)
            self.assertEqual([w["rank"] for w in listed], list(range(1, len(listed) + 1)), rule)
        names = {w["metrics"]["unesco_id"]: w["name"] for w in wonders if w["rule"] == "world_heritage"}
        self.assertEqual(names["1703"], "The Historic Centre of Odesa")
        for w in wonders:
            self.assertNotIn("whc.unesco.org", w["metrics"].get("component", ""), "the citation is in the pipeline")

    def test_yield_and_plant_notes_are_not_repeated(self):
        descriptions = [y["description"] for y in load("nation")["yields"]] + [
            t["description"] for t in load("resources")["types"]]
        for d in descriptions:
            self.assertLessEqual(len(d), 200, d)
        self.assertNotRegex(load("nation")["unemployment_vintage"], r"\(.*\(", "no brackets inside brackets")


class WonderTooltipTest(unittest.TestCase):
    """A wonder's tooltip says what the site is (its own description), not what the list is or how the map drew it."""

    def test_tooltip_describes_the_wonder(self):
        tips = (ROOT / "web" / "js" / "ext" / "layers" / "tips.js").read_text(encoding="utf-8")
        self.assertIn("if (x.description) lines.push(esc(x.description));", tips)
        self.assertIn("if (mt.component) lines.push(small(`Shown at ${esc(mt.component)}`));", tips)
        # The kind and list line sits small under the name, so the description leads.
        self.assertIn("lines.push(small(`${esc(k)} · ${esc(rule.listed)}${yr}`));", tips)
        self.assertIn(".tooltip .small { font-size: 10.5px; }", (ROOT / "web" / "css" / "style.css").read_text(encoding="utf-8"))
        layers = (ROOT / "web" / "js" / "ext" / "layers" / "layers.js").read_text(encoding="utf-8")
        for phrase in ("Drawn on the next hex", "stay visible", "true location"):
            self.assertNotIn(phrase, layers)
        for rule in json.loads((DATA / "wonders.json").read_text(encoding="utf-8"))["rules"]:
            with self.subTest(rule=rule["id"]):
                self.assertTrue(rule.get("label"), "a wonder rule needs a short label")
                self.assertNotIn("order", rule["label"], "the label is about one wonder, not the list")
        # A rule whose measure only chose its sites shows no rank and no count of pages about the site.
        self.assertIn("if (rule?.ranked === false) {", tips)
        rules = {r["id"]: r for r in json.loads((DATA / "wonders.json").read_text(encoding="utf-8"))["rules"]}
        for rid in ("strict_reserve", "national_park", "ramsar", "monument", "university", "landmark"):
            self.assertIs(rules[rid]["ranked"], False, rid)
        self.assertEqual(rules["national_park"]["measure_unit"], "ha")
        self.assertNotIn("measure_unit", rules["monument"], "page counts are not a fact about the site")

    def test_a_citizen_row_no_area_has_is_not_shown(self):
        js = (ROOT / "web" / "js" / "ext" / "cityView" / "citizens.js").read_text(encoding="utf-8")
        self.assertIn('if (!nat[rd.id]) return "";', js)

    def test_every_wonder_has_a_description_of_its_own(self):
        wonders = json.loads((DATA / "wonders.json").read_text(encoding="utf-8"))["wonders"]
        texts = [w.get("description", "") for w in wonders]
        self.assertEqual(len(set(texts)), len(wonders), "each wonder describes itself")
        for w, t in zip(wonders, texts):
            with self.subTest(wonder=w["short"]):
                self.assertTrue(170 <= len(t) <= 420, t)  # two or three sentences of what the site is
                self.assertNotRegex(t, r"(?i)sitelink|wikipedia|this project|iconic|stunning", "no popularity talk or filler")
                self.assertNotRegex(t, r"(?i)wikidata|unesco id|pipeline|hex", "a description is about the site")

class WonderRulesTest(unittest.TestCase):
    """The eight wonder rules (docs/UKRAINE.md, "Wonders"): counts, one site per wonder, the owner's review."""

    COUNTS = {"world_heritage": 8, "tentative": 16, "strict_reserve": 23, "national_park": 20, "university": 30}
    KAMIANETS_CASTLE = "Q2375603"

    @classmethod
    def setUpClass(cls):
        cls.doc = load("wonders")
        cls.wonders = cls.doc["wonders"]

    def by_rule(self, rule):
        return [w for w in self.wonders if w["rule"] == rule]

    def test_counts_per_rule(self):
        self.assertEqual([r["id"] for r in self.doc["rules"]], ["world_heritage", "tentative", "strict_reserve",
                                                               "national_park", "ramsar", "monument", "university",
                                                               "landmark"])
        for rule, n in self.COUNTS.items():
            self.assertEqual(len(self.by_rule(rule)), n, rule)
        tentative = [i for w in self.by_rule("tentative") for i in w["metrics"].get("unesco_ids", [w["metrics"]["unesco_id"]])]
        self.assertEqual(len(set(tentative)), 17, "all 17 Tentative List entries, Sudak standing for two")
        self.assertEqual(sum(w["kind"] == "habitat" for w in self.by_rule("strict_reserve")), 4,
                         "the biosphere reserves but Askania-Nova, which the Tentative List shows")
        self.assertLessEqual(len(self.by_rule("landmark")), 12)
        self.assertTrue(all(w["curated"] for w in self.by_rule("landmark")))
        self.assertFalse(any(w["curated"] for w in self.wonders if w["rule"] != "landmark"))
        self.assertTrue(150 <= len(self.wonders) <= 185, len(self.wonders))

    def test_two_monuments_per_region(self):
        from collections import Counter

        per = Counter(w["state"] for w in self.by_rule("monument"))
        self.assertEqual(set(per.values()), {2}, "two in each region")
        self.assertEqual(len(self.by_rule("monument")), 2 * 27)
        ranks = Counter(w["metrics"]["region_rank"] for w in self.by_rule("monument"))
        self.assertEqual(ranks, {1: 27, 2: 27})
        links = [w["metrics"]["sitelinks"] for w in self.by_rule("monument")]
        self.assertEqual(links, sorted(links, reverse=True))

    def test_ranked_rules_are_ranked_by_their_measure(self):
        for rule in self.doc["rules"]:
            if "measure" not in rule:
                continue
            values = [w["metrics"][rule["measure"]] for w in self.by_rule(rule["id"])]
            self.assertEqual(values, sorted(values, reverse=True), rule["id"])
            self.assertEqual([w["rank"] for w in self.by_rule(rule["id"])], list(range(1, len(values) + 1)))
        self.assertEqual(self.by_rule("university")[0]["name"], "Taras Shevchenko National University of Kyiv")
        self.assertEqual(self.by_rule("national_park")[0]["short"], "Podilski Tovtry")

    def test_every_wonder_has_a_description_a_motif_and_a_labelled_rule(self):
        rules = {r["id"]: r for r in self.doc["rules"]}
        for w in self.wonders:
            with self.subTest(wonder=w["id"]):
                self.assertTrue(w["description"] and w["motif"])
                self.assertTrue(rules[w["rule"]]["label"])
                self.assertIn(w["kind"], rules[w["rule"]]["kinds"])
        self.assertEqual(rules["landmark"]["label"], "A famous place")
        for r in rules.values():
            self.assertNotIn("this project", r["label"] + r["text"], "the method is said plainly")

    def test_no_soviet_or_russian_imperial_monument(self):
        # Read the review table from the source: the pipeline module needs the build group (numpy), which the deploy's
        # test step does not install.
        import ast
        src = (ROOT / "pipeline" / "ukraine_wonders.py").read_text(encoding="utf-8")
        node = next(n for n in ast.parse(src).body if isinstance(n, ast.Assign)
                    and any(getattr(t, "id", None) == "EXCLUDED" for t in n.targets))
        EXCLUDED = ast.literal_eval(node.value)

        shown = {w["metrics"].get("qid") for w in self.wonders}
        for q in ("Q902605", "Q972731", "Q12100452", "Q4411424", *EXCLUDED):
            self.assertNotIn(q, shown)

    def test_kamianets_podilskyi_castle_is_a_wonder(self):
        castle = [w for w in self.wonders if w["metrics"].get("qid") == self.KAMIANETS_CASTLE]
        self.assertEqual(len(castle), 1)
        self.assertEqual(castle[0]["state"], "KHM")

    def test_one_wonder_per_site(self):
        qids = [w["metrics"]["qid"] for w in self.wonders if "qid" in w["metrics"]]
        self.assertEqual(len(qids), len(set(qids)), "no site under two rules")
        points = [(w["x"], w["y"]) for w in self.wonders]
        self.assertEqual(len(points), len(set(points)))
        self.assertEqual(len({w["id"] for w in self.wonders}), len(self.wonders))

    def test_every_wonder_stands_on_a_ukrainian_land_hex(self):
        world = load("world")
        abbrs = [s["abbr"] for s in world["states"]]
        for w in self.wonders:
            with self.subTest(wonder=w["id"]):
                self.assertGreaterEqual(world["owner"][w["cell"]], 0, "a land hex of Ukraine")
                self.assertIn(w["state"], abbrs, "its region is the OCHA region its point falls in")
        crimea = [w for w in self.wonders if w["state"] in (CRIMEA, SEVASTOPOL)]
        self.assertGreaterEqual(len(crimea), 15, "Crimea and Sevastopol are Ukraine's")

    def test_the_engine_takes_the_habitat_kind_generically(self):
        sites = (ROOT / "web" / "js" / "render" / "art" / "sites.js").read_text(encoding="utf-8")
        self.assertRegex(sites, r"habitat: \{ name: ")
        for path in (ROOT / "web" / "js").rglob("*.js"):
            self.assertNotRegex(path.read_text(encoding="utf-8"), r"edition(Id)?\s*===?\s*[\"']ua", path.name)


class NetworkTest(unittest.TestCase):
    """Roads, rail and metro (infrastructure.json, OpenStreetMap on 1 January 2022 with Natural Earth in the margin):
    no line leads nowhere, the network holds together, the Kerch bridge is never drawn."""

    # Roads are one network. Rail is two: the mainland's and Crimea's, whose branch lines across the Chonhar and
    # Perekop isthmuses do not join up in OSM on 1 January 2022 (no Ukrainian train has run there since 2014). Pieces
    # that never touch Ukraine are dropped by the pipeline.
    MAX_COMPONENTS = {"roads": 1, "rail": 2}
    METRO_CITIES = {"ua-kyiv": "subway", "ua-631202700100": "subway", "ua-120200100100": "subway",
                    "ua-120601700100": "light_rail"}  # Kyiv, Kharkiv, Dnipro; the Kryvyi Rih metro-tram

    @classmethod
    def setUpClass(cls):
        from pipeline.core.hexgrid import HexGrid

        cls.infra, cls.world, cls.cities = load("infrastructure"), load("world"), load("cities")
        g = cls.world["grid"]
        cls.grid = HexGrid(g["radius"], g["cols"], g["rows"])
        cls.owner, cls.water = cls.world["owner"], cls.world["water"]

    def graph(self, layer):
        adj = {}
        for a, b, *_ in self.infra[layer]:
            adj.setdefault(a, set()).add(b)
            adj.setdefault(b, set()).add(a)
        return adj

    def test_every_dead_end_is_at_a_city_the_frame_or_the_coast(self):
        grid = self.grid
        city = {c for x in self.cities for c in x["footprint"]}
        for layer in ("roads", "rail"):
            bad = []
            for cell, nb in self.graph(layer).items():
                if len(nb) != 1 or cell in city:
                    continue
                col, row = grid.col_row(cell)
                if col in (0, grid.cols - 1) or row in (0, grid.rows - 1):
                    continue
                if any(self.water[n] in (1, 2) for n in grid.neighbours(cell)):  # sea beside it (OCEAN, COAST)
                    continue
                bad.append(cell)
            with self.subTest(layer=layer):
                self.assertEqual(bad, [], f"{len(bad)} {layer} dead ends lead nowhere")

    def test_roads_and_rail_hold_together(self):
        for layer, most in self.MAX_COMPONENTS.items():
            adj, seen, parts = self.graph(layer), set(), 0
            for start in adj:
                if start in seen:
                    continue
                parts += 1
                stack = [start]
                seen.add(start)
                while stack:
                    for v in adj[stack.pop()] - seen:
                        seen.add(v)
                        stack.append(v)
            with self.subTest(layer=layer):
                self.assertLessEqual(parts, most)

    def test_every_link_joins_neighbours_inside_the_world(self):
        n = self.grid.size
        for layer in ("roads", "rail"):
            pairs = [tuple(link[:2]) for link in self.infra[layer]]
            self.assertEqual(len(pairs), len(set(pairs)), layer)
            for a, b in pairs:
                self.assertTrue(0 <= a < b < n, (layer, a, b))
                self.assertIn(b, self.grid.neighbours(a), (layer, a, b))

    def test_the_kerch_bridge_is_never_drawn(self):
        """No road or rail link touches Russian land on the Taman peninsula: the foreign land within 4 hexes of Crimea,
        across the Kerch Strait (Crimea has no other foreign land near it)."""
        from pipeline.build.infrastructure import hex_distance

        crimea = {i for i, s in enumerate(self.world["states"]) if s["abbr"] in (CRIMEA, SEVASTOPOL)}
        ours = [c for c, o in enumerate(self.owner) if o in crimea]
        taman = {c for c, o in enumerate(self.owner) if o == -2 and any(hex_distance(self.grid, c, k) <= 4 for k in ours)}
        self.assertGreater(len(taman), 5, "the Taman peninsula is on the map")
        for layer in ("roads", "rail"):
            touching = [link for link in self.infra[layer] if link[0] in taman or link[1] in taman]
            self.assertEqual(touching, [], layer)

    def test_metro_lines_only_in_cities_that_have_one(self):
        systems = {m["city"]: m for m in self.infra["metro"]}
        self.assertEqual({c: m["kind"] for c, m in systems.items()}, self.METRO_CITIES)
        where = {c["id"]: (c["x"], c["y"]) for c in self.cities}
        for cid, m in systems.items():
            with self.subTest(city=cid):
                self.assertTrue(m["lines"])
                for line in m["lines"]:
                    self.assertRegex(line["colour"], r"^#[0-9a-f]{6}$")
                    self.assertGreaterEqual(len(line["stations"]), 4)
                    pts = [p for path in line["paths"] for p in zip(path[::2], path[1::2])] + list(
                        zip(line["stations"][::2], line["stations"][1::2]))
                    far = max(((x - where[cid][0]) ** 2 + (y - where[cid][1]) ** 2) ** 0.5 for x, y in pts)
                    self.assertLess(far, 30, f"{line['ref']} runs {far:.0f} km from the city")
        self.assertEqual({c: systems[c]["passengers"] for c in systems},
                         {"ua-kyiv": 319_000_000, "ua-631202700100": 159_000_000, "ua-120200100100": 5_000_000,
                          "ua-120601700100": None})
        self.assertEqual(len(systems["ua-kyiv"]["lines"]), 3)
        self.assertEqual(len(systems["ua-631202700100"]["lines"]), 3)

    def test_airports_carry_2021_passengers_and_crimea_none(self):
        airports = {a["id"]: a for a in self.infra["airports"]}
        self.assertEqual(airports["KBP"]["passengers"], 9_433_000)
        self.assertEqual(airports["KBP"]["year"], 2021)
        self.assertEqual(sum(1 for a in airports.values() if a["passengers"]), 11)
        for a in airports.values():
            if a["state"] in (CRIMEA, SEVASTOPOL):
                self.assertIsNone(a["passengers"], a["id"])
                self.assertIsNone(a["enplanements"], a["id"])

    def test_ports_carry_2021_cargo_and_crimea_none(self):
        ports = {p["name"]: p for p in self.infra["ports"]}
        self.assertEqual(ports["Pivdennyi"]["tons"], 53_470_000)
        self.assertEqual(ports["Pivdennyi"]["rank"], 1)
        self.assertEqual(sum(1 for p in ports.values() if p["tons"]), 9)
        for p in ports.values():
            if p["state"] in (CRIMEA, SEVASTOPOL):
                self.assertIsNone(p["tons"], p["name"])

    def test_openstreetmap_is_credited(self):
        sources = {s["id"]: s for s in load("sources")}
        self.assertEqual(sources["osm_transport"]["license"], "ODbL")
        self.assertIn("osm_transport", self.infra["sources"])
        credit = "© OpenStreetMap contributors, ODbL (openstreetmap.org/copyright)"
        self.assertIn(credit, sources["osm_transport"]["description"])
        self.assertIn(credit, load("text")["almanac.about"])


class CityExtentTest(unittest.TestCase):
    """Cities as large as their buildings: each footprint is the city's hex plus touching land hexes of Ukraine."""

    @classmethod
    def setUpClass(cls):
        from pipeline.core.hexgrid import HexGrid

        cls.world, cls.cities = load("world"), load("cities")
        cls.grid = HexGrid(**cls.world["grid"])

    def test_footprints_are_contiguous_land_inside_ukraine(self):
        owner, water = self.world["owner"], self.world["water"]
        for c in self.cities:
            fp = c["footprint"]
            with self.subTest(city=c["name"]):
                self.assertEqual(fp, sorted(set(fp)))
                self.assertIn(c["cell"], fp)
                self.assertTrue(all(owner[k] >= 0 and water[k] == 0 for k in fp), "Ukraine's land only")
                seen, todo = {c["cell"]}, [c["cell"]]
                while todo:
                    for n in self.grid.neighbours(todo.pop()):
                        if n in fp and n not in seen:
                            seen.add(n)
                            todo.append(n)
                self.assertEqual(seen, set(fp), "one piece")

    def test_no_hex_in_two_footprints_and_no_city_in_another(self):
        seen = {}
        banners = {c["cell"]: c["name"] for c in self.cities}
        for c in self.cities:
            for k in c["footprint"]:
                self.assertNotIn(k, seen, f"{c['name']} and {seen.get(k)}")
                seen[k] = c["name"]
                self.assertEqual(banners.get(k, c["name"]), c["name"], "another city's own hex")

    def test_big_cities_span_several_hexes_and_towns_one(self):
        size = {c["name"]: len(c["footprint"]) for c in self.cities}
        for name in ("Kyiv", "Kharkiv", "Odesa", "Dnipro"):
            self.assertTrue(5 <= size[name] <= 12, f"{name}: {size[name]}")
        for c in self.cities:
            if c["population"] < 150_000:
                self.assertEqual(len(c["footprint"]), 1, c["name"])

    def test_growth_follows_density_largest_city_first(self):
        from pipeline.core.hexgrid import HexGrid
        from pipeline.ukraine_cityview import grow_footprints

        grid = HexGrid(8, 5, 1)  # five hexes in a row
        owners = [0, 0, 0, 0, -1]
        share = [0.3, 0.1, 0.1, 0.5, 0.9]  # the last is water
        places = [{"cell": 0, "population": 450_000, "footprint": [0]},
                  {"cell": 2, "population": 30_000, "footprint": [2]}]
        grow_footprints(places, grid, owners, share)
        self.assertEqual(places[0]["footprint"], [0, 1], "never another city's own hex, never water")
        self.assertEqual(places[1]["footprint"], [2], "a town of 30,000 stays one hex")


class CityViewTest(unittest.TestCase):
    """districts.json (OpenStreetMap land use, the oblast's job estimate) and citizens.json, as the Malaysian
    edition's City View tests, with the owner's rules for Crimea, Sevastopol and the cities occupied since 2014."""

    @classmethod
    def setUpClass(cls):
        cls.cities = load("cities")
        cls.by_id = {c["id"]: c for c in cls.cities}
        cls.districts, cls.citizens = load("districts"), load("citizens")

    def no_figures(self, c):
        return c["id"] == "ua-sevastopol" or c.get("occupied_since")

    def test_manifest_lists_both_files(self):
        edition = load("edition")
        self.assertLessEqual({"districts", "citizens"}, set(edition["files"]))
        sources = {s["id"]: s for s in load("sources")}
        self.assertIn(edition["sources"]["roles"]["citizens"], sources)
        for doc in (self.districts, self.citizens):
            self.assertLessEqual(set(doc["sources"]), set(sources))
        for key in ("overture_buildings", "osm_landuse"):
            self.assertIn("ODbL", sources[key]["license"])
        self.assertIn("CC BY", sources["unfpa_population"]["license"])

    def test_every_city_has_a_key_in_both_files(self):
        self.assertEqual(set(self.districts["cities"]), set(self.by_id))
        self.assertEqual(set(self.citizens["cities"]), set(self.by_id))

    def test_districts_use_engine_ids_and_never_military(self):
        from pipeline.build.districts import BY_ID

        catalog = {d["id"] for d in self.districts["catalog"]}
        self.assertTrue(catalog <= set(BY_ID))
        self.assertNotIn("encampment", catalog)
        self.assertFalse(self.districts["rule"]["military_encampments"])
        for row in self.districts["cities"].values():
            for d in (row or {}).get("districts", []):
                self.assertIn(d["id"], catalog)

    def test_districts_stand_on_their_footprint_and_follow_the_rule(self):
        rule = self.districts["rule"]
        self.assertEqual(rule["positions"], "real")
        n = 0
        for cid, row in self.districts["cities"].items():
            if row is None:
                continue
            c = self.by_id[cid]
            self.assertEqual(row["emp"], c["employed"], cid)
            self.assertLessEqual(len(row["districts"]), rule["max_per_city"], cid)
            areas = [d["area_km2"] for d in row["districts"]]
            self.assertEqual(areas, sorted(areas, reverse=True), "largest first")
            for d in row["districts"]:
                n += 1
                self.assertIn(d["cell"], c["footprint"], cid)
                self.assertGreaterEqual(d["area_km2"], rule["min_area_km2"], cid)
                self.assertIsNone(d["lq"])
            if row["badge"]:
                self.assertIn(row["badge"]["district"], {d["id"] for d in row["districts"]}, cid)
        self.assertGreater(n, 100)
        kinds = {d["id"] for d in self.districts["cities"]["ua-kyiv"]["districts"]}
        self.assertIn("industrial_zone", kinds)
        odesa = next(c for c in self.cities if c["name"] == "Odesa")
        self.assertIn("harbor", {d["id"] for d in self.districts["cities"][odesa["id"]]["districts"]})

    def test_one_district_per_hex_while_free_hexes_remain(self):
        sites = {it["cell"] for it in load("resources")["items"]}
        for cid, row in self.districts["cities"].items():
            if not row:
                continue
            c = self.by_id[cid]
            with self.subTest(city=c["name"]):
                tiles = [d["cell"] for d in row["districts"] if d["cell"] != c["cell"]]
                self.assertEqual(len(tiles), len(set(tiles)), "two districts on one hex")
                self.assertFalse(set(tiles) & sites, "a district on a resource site")
                free = set(c["footprint"]) - {c["cell"]} - sites - set(tiles)
                if any(d["cell"] == c["cell"] for d in row["districts"]):
                    self.assertEqual(free, set(), "in the city's own hex while a footprint hex is free")
                for d in row["districts"]:
                    self.assertIn(d["land_cell"], c["footprint"])
                    if d["id"] == "aerodrome" and d["land_cell"] != c["cell"] and d["land_cell"] not in sites:
                        self.assertEqual(d["cell"], d["land_cell"], "an airport stays where it is")
        kyiv = self.districts["cities"]["ua-kyiv"]["districts"]
        self.assertEqual(len({d["cell"] for d in kyiv}), len(kyiv), "Kyiv's districts each have a hex")

    def test_placement_takes_the_land_hex_else_the_nearest_free_one(self):
        from pipeline.core.hexgrid import HexGrid
        from pipeline.ukraine_cityview import place_districts

        grid = HexGrid(8, 6, 1)  # six hexes in a row; the city is hex 2
        city = {"cell": 2, "footprint": [0, 1, 2, 3, 4]}
        found = [{"id": "industrial_zone", "land_cell": 2}, {"id": "campus", "land_cell": 2},
                 {"id": "aerodrome", "land_cell": 4}, {"id": "commercial_hub", "land_cell": 4}]
        place_districts(found, city, grid, blocked={3})
        cells = {d["id"]: d["cell"] for d in found}
        self.assertEqual(cells["aerodrome"], 4, "first, on its own land")
        self.assertEqual(cells["industrial_zone"], 1, "the city's hex is the banner's: the nearest free one")
        self.assertEqual(cells["campus"], 0)
        self.assertEqual(cells["commercial_hub"], 2, "no free hex left: the city's own row")

    def test_district_jobs_are_the_city_estimate(self):
        industries = {d["id"]: d["naics"] for d in self.districts["catalog"]}
        for cid, row in self.districts["cities"].items():
            for d in (row or {}).get("districts", []):
                jobs = self.by_id[cid]["jobs"]
                want = sum(jobs[k] for k in industries[d["id"]]) if industries[d["id"]] else None
                self.assertEqual(d["emp"], want, (cid, d["id"]))
        text = self.districts["rule"]["text"]
        self.assertIn("OpenStreetMap", text)
        self.assertIn("1 January 2022", text)
        self.assertRegex(text, "oblast")

    def test_citizens_shares_add_up_or_are_null(self):
        for cid, row in self.citizens["cities"].items():
            for key in ("age", "education", "workforce", "commute", "nativity"):
                part = (row or {}).get(key)
                if part is None:
                    continue
                with self.subTest(city=cid, row=key):
                    self.assertAlmostEqual(sum(part["shares"].values()), 1, delta=0.006)
                    self.assertEqual(sum(part["figures"].values()), self.citizens["figures"][key])
                    self.assertTrue(part["note"])
            if row:
                self.assertNotIn("commute", row, "not published")
                self.assertNotIn("nativity", row, "not published")

    def test_ages_are_the_citys_own_where_published_else_the_oblasts(self):
        rows = self.citizens["cities"]
        named = {c["name"]: rows[c["id"]] for c in self.cities if rows[c["id"]]}
        for name in ("Kyiv", "Kharkiv", "Odesa", "Lviv", "Kryvyi Rih"):
            self.assertEqual(named[name]["age"]["basis"], "city", name)
        own = sum(1 for r in rows.values() if r and r["age"]["basis"] == "city")
        self.assertEqual(own, 31, "UNFPA's 30 cities and Kyiv")
        by_oblast = {}
        for c in self.cities:
            r = rows[c["id"]]
            if r:
                by_oblast.setdefault(c["states"][0], []).append(r)
                if r["age"]["basis"] == "oblast":
                    self.assertEqual(r["specialists"], [], "an oblast mix is no city's trait")
                for s in r["specialists"]:
                    self.assertEqual(s["row"], "age")
        lviv = by_oblast["LVI"]
        self.assertEqual(len({json.dumps(r["education"]["shares"]) for r in lviv}), 1, "an oblast mix")
        self.assertEqual(len({json.dumps(r["workforce"]["shares"]) for r in rows.values() if r}), 1, "national")

    def test_crimea_sevastopol_and_occupied_cities_have_no_rows(self):
        for c in self.cities:
            if self.no_figures(c):
                self.assertIsNone(self.districts["cities"][c["id"]], c["name"])
                self.assertIsNone(self.citizens["cities"][c["id"]], c["name"])
            else:
                self.assertIsNotNone(self.citizens["cities"][c["id"]], c["name"])
        self.assertNotIn("UA01", json.dumps(self.citizens), "UNFPA's Crimea projection is never read")

    def test_land_classes(self):
        from pipeline.ukraine_cityview import land_class

        self.assertEqual(land_class({"landuse": "industrial", "industrial": "port"}), "harbor")
        self.assertEqual(land_class({"landuse": "retail"}), "commercial_hub")
        self.assertIsNone(land_class({"aeroway": "aerodrome", "military": "airfield", "icao": "UKKV"}))
        self.assertIsNone(land_class({"aeroway": "aerodrome"}), "an airstrip with no airport code")
        self.assertEqual(land_class({"aeroway": "aerodrome", "iata": "IEV"}), "aerodrome")
        self.assertIsNone(land_class({"landuse": "military"}))
        self.assertIsNone(land_class({"landuse": "residential"}))

    def test_rule_texts_are_plain(self):
        plain = VisitorTextTest()
        plain.assert_plain(self.districts["rule"]["text"], "districts")
        plain.assert_plain(self.citizens["rule"]["text"], "citizens")
        for row in self.citizens["cities"].values():
            for part in (row or {}).values():
                if isinstance(part, dict):
                    self.assertNotRegex(part["note"], VisitorTextTest.JARGON)



class DataLicenceTest(unittest.TestCase):
    """OpenStreetMap-derived databases are published under the ODbL, as its share-alike term asks, beside the data."""

    def test_odbl_notice_names_every_derived_file(self):
        notice = (DATA / "DATA-LICENSE.md").read_text(encoding="utf-8")
        self.assertIn("Open Database License (ODbL) 1.0", notice)
        for name in ("infrastructure.json", "districts.json", "cities.json", "resources.json"):
            self.assertIn(name, notice)
        self.assertIn("DATA-LICENSE.md", (ROOT / "README.md").read_text(encoding="utf-8"))


class CultureTest(unittest.TestCase):
    """Regional culture (culture.json): official lists first (the Ministry of Culture's National List of Intangible
    Cultural Heritage, UNESCO's lists), then picks selected by this project only where a region has fewer than two."""

    KINDS = {"dish", "craft", "music", "rite", "festival"}
    STATUSES = {"unesco", "national_list", "selected"}
    NATIONAL = {"022": "borscht", "046": "pysanka", "066": "holubtsi", "085": "Generous Evening", "105": "Christmas"}
    CRIMEAN_TATAR = ("009", "049", "091", "092")  # ornek, chiberek and yantyk, coffee, Agyr ava

    @classmethod
    def setUpClass(cls):
        cls.doc = load("culture")
        cls.regions = cls.doc["regions"]
        cls.all = [e for entries in cls.regions.values() for e in entries] + cls.doc["national"]

    def official(self, entries):
        return [e for e in entries if e["status"] != "selected"]

    def test_manifest_lists_the_file(self):
        self.assertIn("culture", load("edition")["files"])

    def test_every_region_has_at_least_two_entries(self):
        self.assertEqual(set(self.regions), {s["abbr"] for s in load("states")})
        for abbr, entries in self.regions.items():
            with self.subTest(region=abbr):
                self.assertGreaterEqual(len(entries), 2)
                self.assertEqual(len({e["id"] for e in entries}), len(entries))

    def test_every_entry_has_kind_text_status_and_ref(self):
        for e in self.all:
            with self.subTest(entry=e["id"]):
                self.assertIn(e["kind"], self.KINDS)
                self.assertIn(e["status"], self.STATUSES)
                self.assertTrue(e["name"].strip())
                self.assertTrue(0 < len(e["text"]) <= 200, e["text"])
                self.assertNotRegex(e["text"], "[А-Яа-яІіЇїЄєҐґ]", "the line is in English, in this project's words")
                self.assertNotEqual(e["text"].casefold(), e["ref"]["title"].casefold())
                self.assertRegex(e["ref"]["url"], r"^https://")
                self.assertTrue(e["ref"]["title"].strip())
                if e["status"] == "selected":
                    self.assertNotIn("list_no", e["ref"])
                else:
                    self.assertRegex(e["ref"]["list_no"], r"^\d{3}$")
                if e["status"] == "unesco":
                    self.assertRegex(e["ref"]["url"], r"^https://ich\.unesco\.org/en/")
                if e["status"] == "national_list":
                    self.assertRegex(e["ref"]["url"], r"^https://mincult\.gov\.ua/")
        texts = [e["text"] for e in {e["id"]: e for e in self.all}.values()]
        self.assertEqual(len(set(texts)), len(texts), "every entry has its own line")

    def test_one_entry_per_list_element_with_the_same_words_everywhere(self):
        seen = {}
        for e in self.all:
            if e["status"] != "selected":
                self.assertEqual(seen.setdefault(e["ref"]["list_no"], e), e)
        self.assertEqual(len(seen), 129, "every element of the National List is shown")

    def test_unesco_has_its_seven_elements(self):
        unesco = {e["ref"]["list_no"] for e in self.all if e["status"] == "unesco"}
        self.assertEqual(unesco, {"001", "004", "005", "009", "022", "046", "053"})

    def test_selected_only_where_a_region_has_fewer_than_two_official(self):
        thin = {a for a, entries in self.regions.items() if len(self.official(entries)) < 2}
        self.assertEqual(thin, {"KHE", "SEV", "KHM", "KIR"})
        for abbr, entries in self.regions.items():
            picks = [e for e in entries if e["status"] == "selected"]
            with self.subTest(region=abbr):
                if abbr in thin:
                    self.assertTrue(2 <= len(picks) <= 3, picks)
                else:
                    self.assertEqual(picks, [])
        self.assertEqual([e for e in self.doc["national"] if e["status"] == "selected"], [])

    def test_official_entries_come_first(self):
        for abbr, entries in self.regions.items():
            statuses = [e["status"] == "selected" for e in entries]
            self.assertEqual(statuses, sorted(statuses), abbr)

    def test_national_elements_are_shown_once_not_per_region(self):
        national = {e["ref"]["list_no"]: e for e in self.doc["national"]}
        for no, word in self.NATIONAL.items():
            self.assertIn(word.casefold(), national[no]["name"].casefold())
        regional = {e["ref"].get("list_no") for entries in self.regions.values() for e in entries}
        self.assertFalse(regional & set(national), "a national element is repeated as if regional")

    def test_crimean_tatar_heritage_is_under_crimea(self):
        for no in self.CRIMEAN_TATAR:
            homes = [a for a, entries in self.regions.items() if any(e["ref"].get("list_no") == no for e in entries)]
            self.assertEqual(homes, [CRIMEA], no)

    def test_rule_is_plain_and_sources_cited(self):
        VisitorTextTest().assert_plain(self.doc["rule"], "culture rule")
        self.assertEqual(self.doc["version"], 1)
        self.assertNotRegex(self.doc["vintage"], VisitorTextTest.JARGON)
        self.assertLessEqual(len(self.doc["rule"]), 300)
        sources = {s["id"]: s for s in load("sources")}
        self.assertEqual(sources["mcip_ich_list"]["license"], "CC BY 4.0")
        self.assertEqual(sources["unesco_ich"]["license"], "CC BY-SA 4.0")
        self.assertTrue(sources["mcip_ich_list"]["files"] and sources["unesco_ich"]["files"], "fetched and logged")
        self.assertIn("culture_picks", sources)


class GreatPeopleTest(unittest.TestCase):
    """Great People (people.json): deceased people born on Ukrainian land, of any era, ranked by Wikipedia editions;
    five per region, three per city; the Soviet nomenklatura, Russian proxies and violent criminals left out by rule;
    contested national figures kept with a note; portraits only under free licences, kept with the site."""

    CLASSES = {"writer", "artist", "musician", "scientist", "engineer", "general", "statesman", "merchant", "prophet",
               "athlete"}
    # The owner's named exclusions: Trotsky, Voroshilov, Shcherbytsky, Sudoplatov, Kaganovich, Brezhnev, Timoshenko,
    # Zakharchenko, Chikatilo. All but Kaganovich rank high enough to be on a list, so the record names them.
    EXCLUDED = {"Q33391", "Q186185", "Q523723", "Q462207", "Q215705", "Q765165", "Q191702", "Q17488307", "Q44496"}
    RECORDED = EXCLUDED - {"Q215705"}
    # The owner's review: CPSU Central Committee members stay out (Kravchuk, Bazhan, Malinovsky, Yeryomenko,
    # Moskalenko, Gorshkov); struck: Voskoboinik, Zvierev (Nazi collaboration), Zhuravko, Meshkov (sided with Russia).
    REVIEW_OUT = {"Q189732", "Q1345193", "Q204338", "Q48084", "Q48053", "Q370815",
                  "Q2856627", "Q4189557", "Q12104870", "Q4292478"}
    # The owner's review: "remove all the red army stuff" (Pavlichenko, Kozhedub, Matrosov, Koshevoi, Pechersky,
    # Khaldei, Gelfand, Oleg Koshevoy, Kazakevich).
    RED_ARMY = {"Q145065", "Q319470", "Q468094", "Q48037", "Q153322", "Q361163", "Q463412", "Q2623768", "Q2914832"}
    CONSTRUCTED = ("eo", "io", "ia", "ie", "vo", "nov", "lfn", "jbo")
    # The owner's named contested figures: Bandera, Petliura, Makhno, Khmelnytsky.
    CONTESTED = {"Q157280", "Q212676", "Q47900", "Q203808"}
    FREE = r"^(Public domain|PD\b|PD-|CC0|CC BY(-SA)? \d|CC BY(-SA)?$|CC-BY|Attribution|Copyrighted free use|FAL|GFDL|No restrictions)"

    @classmethod
    def setUpClass(cls):
        cls.doc = load("people")
        cls.people = cls.doc["people"]
        cls.listed = {q for qs in [*cls.doc["regions"].values(), *cls.doc["cities"].values()] for q in qs}
        cls.excluded_doc = (ROOT / "docs" / "UKRAINE_PEOPLE_EXCLUDED.md").read_text(encoding="utf-8")

    def test_manifest_lists_the_file(self):
        self.assertIn("people", load("edition")["files"])

    def test_five_per_region_and_up_to_three_per_city(self):
        self.assertEqual(set(self.doc["regions"]), {s["abbr"] for s in load("states")})
        for abbr, qs in self.doc["regions"].items():
            self.assertEqual(len(qs), 5, abbr)
        city_ids = {c["id"] for c in load("cities")}
        self.assertLessEqual(set(self.doc["cities"]), city_ids)
        for cid, qs in self.doc["cities"].items():
            self.assertTrue(1 <= len(qs) <= 3, cid)
        for cid in ("ua-kyiv", "ua-sevastopol"):
            self.assertEqual(len(self.doc["cities"][cid]), 3, cid)
        self.assertEqual(set(self.people), self.listed, "every record is on a list, every listed person has a record")
        for qs in [*self.doc["regions"].values(), *self.doc["cities"].values()]:
            self.assertEqual(len(set(qs)), len(qs))
            ranks = [self.people[q]["sitelinks"] for q in qs]
            self.assertEqual(ranks, sorted(ranks, reverse=True), "ranked by Wikipedia editions")

    def test_born_inside_ukraine_in_the_region_of_their_list(self):
        cities = {c["id"]: c for c in load("cities")}
        for abbr, qs in self.doc["regions"].items():
            for q in qs:
                self.assertEqual(self.people[q]["region"], abbr, q)
        for cid, qs in self.doc["cities"].items():
            for q in qs:
                self.assertIn(self.people[q]["region"], cities[cid]["states"], (cid, q))
        for q, p in self.people.items():
            self.assertTrue(p["birthplace"], q)

    def test_no_excluded_person_appears(self):
        listed_excluded = set(re.findall(r"wikidata\.org/wiki/(Q\d+)\) \|", self.excluded_doc.split("## ")[0]))
        self.assertLessEqual(self.RECORDED, listed_excluded, "the owner's named exclusions are recorded with a reason")
        self.assertFalse((listed_excluded | self.EXCLUDED | self.REVIEW_OUT | self.RED_ARMY) & self.listed)
        self.assertLessEqual(self.RED_ARMY, listed_excluded, "each Red Army exclusion has a reason")
        for q in self.listed:
            self.assertNotRegex(self.people[q]["text"], r"Red Army|Hero of the Soviet Union|Soviet (Army|Air Force)",
                                self.people[q]["name"])
        self.assertLessEqual(self.REVIEW_OUT, listed_excluded, "each of the owner's review exclusions has a reason")
        self.assertIn("members of the CPSU Central Committee", self.doc["rule"])
        self.assertIn("members of the CPSU Central Committee", self.excluded_doc)
        self.assertEqual(self.doc["excluded"], len(listed_excluded))

    def test_nobody_is_alive(self):
        for q, p in self.people.items():
            with self.subTest(person=q):
                self.assertIn("died", p)
                self.assertNotRegex(p["years"], r"–$")
                if p["died"] is not None:
                    self.assertLessEqual(p["died"], 2026)
                    if p["born"] is not None:
                        self.assertLess(p["born"], p["died"])

    def test_every_person_has_a_class_and_a_line_of_their_own(self):
        texts = []
        for q, p in self.people.items():
            with self.subTest(person=q):
                self.assertRegex(q, r"^Q\d+$")
                self.assertEqual(p["qid"], q)
                self.assertTrue(p["name"].strip())
                self.assertIn(p["class"], self.CLASSES)
                self.assertTrue(0 < len(p["text"]) <= 160, p["text"])
                self.assertNotRegex(p["text"], "[А-Яа-яІіЇїЄєҐґ]", "the line is in English")
                self.assertIsInstance(p["sitelinks"], int)
                texts.append(p["text"])
                for w in p.get("works", []):
                    self.assertTrue(w["name"].strip())
                    self.assertIn(w["kind"], {"work", "invention"})
                self.assertLessEqual(len(p.get("works", [])), 2)
        self.assertEqual(len(set(texts)), len(texts), "every person has their own line")

    def test_the_owners_review_is_applied(self):
        """ukraine_people_review.tsv: out stays out, featured people are listed, Glushko (an engineer) is back, and a
        featured person never takes a scientist's place."""
        path = ROOT / "pipeline" / "ukraine_people_review.tsv"
        with path.open(encoding="utf-8", newline="") as f:
            review = {r["qid"]: r for r in csv.DictReader((l for l in f if not l.startswith("#")), delimiter="\t")}
        for q, r in review.items():
            if r["decision"] == "out":
                self.assertNotIn(q, self.listed, r["name"])
        featured = {q for q, r in review.items() if r["decision"] == "feature"}
        self.assertGreaterEqual(len(featured & self.listed), 90)
        self.assertIn("Q342397", self.listed, "Glushko: scientists and engineers are never out")
        self.assertIn("Q170842", self.listed, "Korolev, a scientist, keeps his place")
        self.assertEqual(self.people["Q2267057"]["years"], "c. 1009–1074", "the review's years for Theodosius")

    def test_contested_figures_are_kept_with_a_note(self):
        self.assertLessEqual(self.CONTESTED, self.listed)
        for q, p in self.people.items():
            if "note" in p:
                self.assertTrue(20 < len(p["note"]) <= 200, p["note"])
                self.assertRegex(p["note"], r"disputed|contested", q)
        for q in self.CONTESTED:
            self.assertIn("note", self.people[q], q)

    def test_pictures_are_free_and_kept_with_the_site(self):
        pictures = [(q, p["portrait"]) for q, p in self.people.items() if "portrait" in p]
        pictures += [(w["qid"], w["image"]) for p in self.people.values() for w in p.get("works", []) if "image" in w]
        self.assertGreater(len(pictures), 100)
        files, total = set(), 0
        for q, pic in pictures:
            with self.subTest(picture=q):
                self.assertRegex(pic["licence"], self.FREE)
                self.assertRegex(pic["file"], r"^people/Q\d+\.jpg$")
                self.assertRegex(pic["url"], r"^https://commons\.wikimedia\.org/wiki/File:")
                if re.match(r"CC BY|CC-BY", pic["licence"]):
                    self.assertTrue(pic.get("author"), "a CC BY picture names its author")
                path = DATA / pic["file"]
                self.assertTrue(path.exists(), pic["file"])
                self.assertLess(path.stat().st_size, 40_000)
                total += path.stat().st_size
                files.add(path.name)
        for w in (w for p in self.people.values() for w in p.get("works", []) if "image" in w):
            self.assertRegex(w["image"]["licence"], r"^(Public domain|PD|CC0)", "a painting's picture is public domain")
        self.assertLess(total, 6_000_000)
        self.assertEqual({f.name for f in (DATA / "people").glob("*")}, files, "no stray files")
        self.assertNotRegex(json.dumps(self.doc), r"upload\.wikimedia\.org", "no picture is hot-linked")

    def test_rule_is_plain_and_sources_cited(self):
        VisitorTextTest().assert_plain(self.doc["rule"], "people rule")
        self.assertEqual(self.doc["version"], 1)
        sources = {s["id"]: s for s in load("sources")}
        self.assertEqual(sources["wikidata_people"]["license"], "CC0 1.0")
        self.assertTrue(sources["wikidata_people"]["files"] and sources["commons_people"]["files"], "fetched and logged")
        for f in sources["wikidata_people"]["files"]:
            self.assertRegex(f["url"], r"^https://query\.wikidata\.org/")
            if f["file"].startswith("people/born_"):  # the rank counts Wikipedias in natural languages only
                for code in self.CONSTRUCTED:
                    self.assertIn(f"{code}.wikipedia.org", f["url"], code)


class EditionTest(unittest.TestCase):
    def test_manifest_and_index(self):
        index = json.loads((ROOT / "web" / "data" / "editions.json").read_text(encoding="utf-8"))
        self.assertEqual(index["default"], "ua")
        self.assertIn({"id": "ua", "name": "Ukraine", "emblem": "🌻"}, index["editions"])
        self.assertEqual([e["id"] for e in index["editions"]], ["ua"], "UACiv offers Ukraine only")
        self.assertEqual(set(index["unlisted"]), {"us", "ca", "my"}, "the other editions stay in the repository, not shipped")

    def test_ukraine_only_has_no_switcher_and_no_world_view(self):
        html = (ROOT / "web" / "index.html").read_text(encoding="utf-8")
        self.assertIn('data-world="off"', html)
        ext = (ROOT / "web" / "js" / "ext" / "index.js").read_text(encoding="utf-8")
        self.assertIn('WORLD_OFF && m === "./ports/index.js"', ext)
        main = (ROOT / "web" / "js" / "main.js").read_text(encoding="utf-8")
        self.assertIn("picker.disabled = EDITIONS.length < 2;", main)
        m = load("edition")
        self.assertEqual(m["currency"], {"code": "UAH", "symbol": "₴", "words": "hryvnias"})
        self.assertEqual(m["title"], "UACiv — Ukraine")
        self.assertIn("UACiv", m["description"])
        self.assertNotIn("EarthCiv", m["title"] + m["description"])
        for left_out in ("trade", "military", "disasters"):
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


class ResourcesTest(unittest.TestCase):
    """resources.json: Ukraine in 2021 from public international datasets (docs/UKRAINE.md, "Resources")."""

    # GEM Global Integrated Power Tracker (September 2026 release), units in service in 2021 (started by 2021;
    # operating, mothballed since, or retired after 2021) with country_area Ukraine, MW by the map's type. Gas: GEM's
    # 9,777 MW of oil and gas units less the 1,500 MW of Crimean and Sevastopol units started since 2014; wind:
    # 1,477.2 MW less 246 MW of the same. Hydro and pumped storage add up to GEM's 6,582 MW of hydropower.
    GEM_2021_MW = {"coal_plant": 21477.0, "gas_plant": 8277.0, "nuclear": 13835.0, "hydro": 4597.0,
                   "pumped_storage": 1985.0, "solar": 2898.8, "wind": 1231.2}
    EXCLUDED = r"(?i)substation|transmission|power line|depot|pipeline|military|elevator|silo|bridge"

    @classmethod
    def setUpClass(cls):
        cls.res = load("resources")
        cls.world = load("world")
        cls.types = {t["id"]: t for t in cls.res["types"]}
        cls.abbr = [s["abbr"] for s in cls.world["states"]]

    def test_no_crimean_item_is_attributed_to_russia(self):
        text = json.dumps(self.res, ensure_ascii=False)
        self.assertNotRegex(text, r"\bRussia|\bRUS\b|Russian Federation|iso3_frame|control_iso3")
        crimea = [i for i in self.res["items"] if i["state"] in (CRIMEA, SEVASTOPOL)]
        self.assertTrue(crimea, "Crimea's pre-2014 plants are Ukrainian sites")
        for it in crimea:
            self.assertIn(self.abbr[self.world["owner"][it["cell"]]], (CRIMEA, SEVASTOPOL), it["name"])
        code = (ROOT / "pipeline" / "ukraine_resources.py").read_text(encoding="utf-8")
        self.assertRegex(code, r'MIRROR_COLUMNS = \("iso3_frame", "iso3_frame_rule", "control_iso3"\)')
        self.assertIn("r.pop(k, None)", code, "the mirror's Russia-frame columns are dropped as the file is read")

    def test_every_item_is_inside_ukraine_on_a_land_hex(self):
        for it in self.res["items"]:
            with self.subTest(item=it["name"]):
                cell = it["cell"]
                self.assertGreaterEqual(self.world["owner"][cell], 0)
                self.assertEqual(self.world["water"][cell], 0)
                self.assertIn(it["state"], self.abbr)

    def test_no_excluded_class(self):
        for t in self.res["types"]:
            self.assertNotRegex(f"{t['id']} {t['name']}", self.EXCLUDED)
        for it in self.res["items"]:
            self.assertNotRegex(f"{it['name']} {it['detail']}", self.EXCLUDED, it["name"])

    def test_farm_items_only_in_oblasts_with_sssu_figures(self):
        farm = [i for i in self.res["items"] if self.types[i["type"]]["category"] == "agri"]
        self.assertGreater(len(farm), 40)
        per = {}
        for it in farm:
            self.assertNotIn(it["state"], (CRIMEA, SEVASTOPOL), it["name"])
            self.assertGreater(it["value"], 0)
            self.assertTrue(0 < it["share"] < 1)
            per.setdefault(it["state"], []).append(it)
        cities = {c for city in load("cities") for c in city.get("footprint") or []}
        for state, items in per.items():
            self.assertTrue(2 <= len(items) <= 3, state)
            self.assertEqual(len({i["cell"] for i in items}), len(items), f"{state}: one hex each")
            self.assertFalse({i["cell"] for i in items} & cities, f"{state}: a farm marker on a city hex")

    def test_every_type_has_an_icon_and_a_plain_line(self):
        kit = (ROOT / "web" / "js" / "render" / "art" / "kit-icons.js").read_text(encoding="utf-8")
        block = kit[kit.index("  resource: {"):kit.index("  animal: {")]
        kit_ids = set(re.findall(r"^    (\w+): \{ label", block, re.M))
        icons = (ROOT / "web" / "js" / "icons.js").read_text(encoding="utf-8")
        for t in self.res["types"]:
            with self.subTest(type=t["id"]):
                self.assertTrue(t["icon"] in kit_ids or re.search(rf"^\s*'{re.escape(t['icon'])}':", icons, re.M),
                                t["icon"])
                self.assertLessEqual(len(t["description"]), 200)
                self.assertRegex(t["description"], r"20\d\d", "each line names its year")

    def test_power_totals_match_gem_at_2021(self):
        national = self.res["summary"]["national"]
        for key, mw in self.GEM_2021_MW.items():
            with self.subTest(type=key):
                self.assertAlmostEqual(national[key]["value"], mw, delta=0.5)
        raw = ROOT / "data" / "raw" / "ukraine" / "gem_power_units.csv"
        if not raw.exists():
            return
        import csv
        sums = {}
        for r in csv.DictReader(raw.open(encoding="utf-8")):
            if r["country_area"] != "Ukraine":
                continue
            start = int(float(r["start_year"] or 0))
            retired = int(float(r["retired_year"] or 0))
            if 0 < start <= 2021 and (r["status"] in ("operating", "mothballed") or (r["status"] == "retired" and retired > 2021)):
                sums[r["type"]] = sums.get(r["type"], 0) + float(r["capacity_mw"])
        self.assertAlmostEqual(sums["coal"], 21477.0, delta=0.5)
        self.assertAlmostEqual(sums["oil/gas"], 9777.2, delta=0.5)
        self.assertAlmostEqual(sums["hydropower"], self.GEM_2021_MW["hydro"] + self.GEM_2021_MW["pumped_storage"], delta=0.5)
        self.assertAlmostEqual(sums["utility-scale solar"], 2898.8, delta=0.5)
        self.assertAlmostEqual(sums["wind"], 1477.2, delta=0.5)

    # Ceilings for one site's reserves (A+B+C1, kt), from Derzhgeonadra's balance of 1 January 2021: the largest coal
    # mine field (Dobropilska Kapitalna, 898,780 kt; a 3.6 Gt prospecting area is not a mine), the largest iron-ore
    # deposit (Huliaipilske, 1,522,939 kt) and the largest manganese entry (Velyko-Tokmatske, central and southern
    # parts, 576,682 kt). A site above them would be a sum of several deposits.
    CEILING_KT = {"coal": 900_000, "iron_ore": 1_530_000, "manganese": 580_000, "salt": 3_500_000}
    # Russian forms, Soviet place names and Russian spellings (ye/yo inside a word, -skaya, -skoye, -aya…); "Kirovohrad
    # Oblast" is the oblast's official name. Same pattern as pipeline/ukraine_resources.py RUSSIAN_FORM.
    RUSSIAN_FORM = re.compile(r"(?i)(sk(aya|oye|aia|oe|ii)\b|\w(aya|aia)\b|\w(skiy|sky)\b|krasno|dzerzh|artyom|"
                              r"\bkirov(?!ohrad oblast)|\Bye|(?<![rR])\Byo|ye\b|kryvoi|krivoy|\brog\b|ilyich|zaporozh|"
                              r"donbass|yuzhn|severo|imeni|\bimeny\b|\by?m\.|shakhty\b)")

    def test_mineral_sizes_are_marked_derived(self):
        for it in self.res["items"]:
            if self.types[it["type"]]["category"] == "mineral" and it["type"] != "steel":
                with self.subTest(item=it["name"]):
                    if it["value"] is not None:
                        self.assertRegex(it["detail"], r"(deposit|mine field) reserves \(derived\)")
                    else:
                        self.assertRegex(it["detail"], r"no balance entry|shares")
        for key in ("coal", "iron_ore", "manganese"):
            self.assertIn("No open dataset gives each mine's output", self.types[key]["description"])

    def test_no_site_carries_a_whole_deposit_or_a_shared_figure(self):
        sized = [it for it in self.res["items"] if it["type"] in self.CEILING_KT and it["value"] is not None]
        self.assertGreater(len(sized), 5)
        for it in sized:
            self.assertLessEqual(it["value"], self.CEILING_KT[it["type"]], it["name"])
        values = [it["value"] for it in sized]
        self.assertEqual(len(values), len(set(values)), "one reserve figure on two sites")

    def test_names_are_in_the_national_transliteration(self):
        for it in self.res["items"]:
            for field in ("name", "detail"):
                with self.subTest(item=it["name"], field=field):
                    self.assertNotRegex(it[field] or "", self.RUSSIAN_FORM)
        code = (ROOT / "pipeline" / "ukraine_resources.py").read_text(encoding="utf-8")
        self.assertIn(self.RUSSIAN_FORM.pattern, code.replace('"\n                          r"', ""))

    def test_the_app_says_the_data_are_pre_war(self):
        text = load("text")
        self.assertIn("Pre-war (2021) data from public international datasets", " ".join(text["advisor.energy.caveats"]))
        self.assertIn("Pre-war (2021) data from public international datasets", text["almanac.resources_intro"])
