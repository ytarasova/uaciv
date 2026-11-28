"""Resources for the Ukraine edition: resources.json and the `energy` and `land` fields of states.json. Called from
pipeline/ukraine.py (`register_inputs` once, `resources_doc` and `state_fields` from build()).

The map shows Ukraine as it stood in 2021, from public international datasets (docs/UKRAINE.md, "Resources"):

* power plants: Global Energy Monitor's Integrated Power Tracker, units at their 2021 status summed per plant;
* steel works (2021 crude steel) and gas fields (2019 output): GEM's steel and gas trackers;
* mineral sites: OpenStreetMap's mines and quarries of 1 January 2022, sized by Derzhgeonadra's reserves where a
  deposit matches by name ("derived": reserves, not output);
* farm resources: each oblast's leading crops and livestock in 2021 (SSSU), on its cropland hexes.

Every site is kept by its position inside Ukraine's OCHA borders, never by a country field (rule 1). The power
mirror's own `iso3_frame`, `iso3_frame_rule` and `control_iso3` columns (which file Crimean units under Russia) are
dropped as the file is read. Substations, lines, depots, pipelines, military land, elevators and bridges are left out
(martial-law guidance; docs/UKRAINE.md, "Left out").
"""

from __future__ import annotations

import csv
import io
import json
import math
import re
from collections import Counter, defaultdict

import numpy as np

from .malaysia_resources import Land, summarize

GEM = "Global Energy Monitor"
GEM_LICENCE = "CC BY 4.0"
DATA_GOV = "https://data.gov.ua/dataset"
SSSU = "State Statistics Service of Ukraine (SSSU), via data.gov.ua"
GEONADRA = "State Service of Geology and Subsoil of Ukraine (Derzhgeonadra), via data.gov.ua"
OPEN_UA = "Creative Commons Attribution (data.gov.ua)"
POWER_FILE, STEEL_FILE, GAS_FILE = "gem_power_units.csv", "gem_steel_2024-04.xlsx", "gem_europe_gas_2024-05.xlsx"
CROPS_FILE, CROPS_SDMX_FILE = "sssu_crops_2021.json", "sssu_crops_sdmx.json"
LIVESTOCK_FILE, RESERVES_FILE = "sssu_livestock_2021.json", "geonadra_solids.csv"
YEAR = 2021
MIRROR_COLUMNS = ("iso3_frame", "iso3_frame_rule", "control_iso3")  # the mirror's, not GEM's: never read

# --------------------------------------------------------------------------------------------------- types
# id -> (name, category, emoji, icon, colour, unit, source, visitor line). An `icon` is an icons.js id (r-…) or an
# art-kit resource icon (kit-icons.js); the engine draws whichever exists.
POWER = "Global Energy Monitor, 2021 status"
TYPES = {
    "nuclear": ("Nuclear power plant", "energy", "☢️", "r-nuclear", "#e8d44d", "MW", "gem_power",
                f"Nuclear power plants in 2021, sized by installed capacity ({POWER})."),
    "coal_plant": ("Coal power plant", "energy", "🏭", "r-coal_plant", "#92999d", "MW", "gem_power",
                   f"Coal-fired units of power plants in 2021, sized by installed capacity ({POWER})."),
    "gas_plant": ("Gas power plant", "energy", "⚡", "r-gas_plant", "#e29e57", "MW", "gem_power",
                  f"Gas-fired units of power and heat plants in 2021, sized by installed capacity ({POWER})."),
    "oil_plant": ("Oil power plant", "energy", "🛢️", "r-gas_plant", "#b58467", "MW", "gem_power",
                  f"Oil-fired units of power plants in 2021, sized by installed capacity ({POWER})."),
    "hydro": ("Hydro power plant", "energy", "💧", "r-hydro", "#3fa7d6", "MW", "gem_power",
              f"Hydro power plants in 2021, sized by installed capacity ({POWER})."),
    "pumped_storage": ("Pumped-storage plant", "energy", "🔋", "r-pumped_storage", "#5b8fd1", "MW", "gem_power",
                       f"Pumped-storage hydro plants in 2021, sized by installed capacity ({POWER})."),
    "wind": ("Wind farm", "energy", "🌬️", "r-wind", "#72c5b2", "MW", "gem_power",
             f"Wind farms in 2021, sized by installed capacity ({POWER})."),
    "solar": ("Solar park", "energy", "☀️", "r-solar", "#e1a64f", "MW", "gem_power",
              f"Solar parks in 2021, sized by installed capacity ({POWER})."),
    "gas": ("Gas field", "energy", "🔥", "gas", "#5d8fc9", "million m³ a year", "gem_gas",
            "Large gas fields, sized by output in 2019, the latest year given (Global Energy Monitor, 2024)."),
    "steel": ("Steel works", "mineral", "🏗️", "steel", "#7d8694", "kt crude steel", "gem_steel",
              "Steel works, sized by crude steel output in 2021 (Global Energy Monitor, 2024). No figure where GEM "
              "has none for 2021."),
}
# Mineral sites: OSM resource tag -> type. Sizes are reserves, derived; the line says so, and that no output exists.
MINERAL_NOTE = ("Mines from OpenStreetMap (2022), sized by explored reserves (Derzhgeonadra, 2021) where one balance "
                "entry has the mine's name: derived. No open dataset gives each mine's output.")
MINERALS = {
    "coal": ("Coal mine", "⛏️", "#9a9284", "Вугілля", ("coal",)),
    "iron_ore": ("Iron ore mine", "⛏️", "#9a4a2c", "Руди заліза", ("iron_ore", "iron")),
    "manganese": ("Manganese mine", "⛏️", "#6e5a7e", "Руди марганцю", ("manganese",)),
    "titanium": ("Titanium mine", "⛏️", "#8a94a6", None, ("titanium", "ilmenite", "rutile")),
    "uranium": ("Uranium mine", "⛏️", "#7fa83a", None, ("uranium",)),
    "salt": ("Salt mine", "⛏️", "#c9c2b4", "Сіль кухонна", ("salt",)),
    "amber": ("Amber", "⛏️", "#e08a1e", "Бурштин", ("amber",)),
}
for key, (name, emoji, colour, _, _) in MINERALS.items():
    TYPES[key] = (name, "mineral", emoji, key, colour, "kt reserves", "osm_minerals",
                  MINERAL_NOTE.replace("Mines", f"{name}s" if key != "amber" else "Amber workings"))
# Farm resources: SSSU 2021 output by oblast. id -> (name, emoji, colour, unit, source, file key)
FARM = {
    "wheat": ("Wheat", "🌾", "#d9b54a", "kt", "sssu_crops"),
    "maize": ("Maize", "🌽", "#e3b23c", "kt", "sssu_crops"),
    "sunflower": ("Sunflower", "🌻", "#f0c419", "kt", "sssu_crops"),
    "sugar_beet": ("Sugar beet", "🥬", "#b5687e", "kt", "sssu_crops"),
    "cattle": ("Cattle", "🐄", "#a0744a", "thousand head", "sssu_livestock"),
    "pigs": ("Pigs", "🐖", "#e8a39a", "thousand head", "sssu_livestock"),
    "poultry": ("Poultry", "🐓", "#d8c08a", "thousand head", "sssu_livestock"),
}
for key, (name, emoji, colour, unit, src) in FARM.items():
    what = "harvest" if unit == "kt" else "herd at the end of the year" if key != "poultry" else "flock at the end of the year"
    TYPES[key] = (name, "agri", emoji, key, colour, unit, src,
                  f"{name}: the oblasts where it leads, with the oblast's 2021 {what} and its share of Ukraine's "
                  "(SSSU).")

# ------------------------------------------------------------------------------------------------- sources
def register_inputs(source):
    from .ukraine_layers import OSM_CREDIT, OSM_FILE, OSM_URL

    source("gem_power", "Global Integrated Power Tracker (units)", GEM,
           "https://globalenergymonitor.org/projects/global-integrated-power-tracker/", GEM_LICENCE,
           "September 2026 release, read at 2021 status", ["Power plants"],
           "Every power unit GEM tracks in Ukraine (coal, oil and gas, nuclear, hydro, solar, wind), with its capacity, "
           "status and start year. From a Zenodo mirror that keeps GEM's own fields.", {
               POWER_FILE: "https://zenodo.org/api/records/23943099/files/energy_plants_gem_units.csv/content"})
    source("gem_steel", "Global Steel Plant Tracker", GEM, "https://globalenergymonitor.org/projects/global-steel-plant-tracker/",
           GEM_LICENCE, "April 2024 release (V1), crude steel output of 2021", ["Steel works"],
           "Ukraine's steel works with their position, owner and yearly crude steel output. From GEM's Zenodo "
           "mirror.", {
               STEEL_FILE: "https://zenodo.org/api/records/16893375/files/"
                           "Global-Steel-Plant-Tracker-April-2024-Standard-Copy-V1.xlsx/content"})
    source("gem_gas", "Europe Gas Tracker", GEM, "https://globalenergymonitor.org/projects/europe-gas-tracker/",
           GEM_LICENCE, "May 2024 release, gas output of 2019", ["Gas fields"],
           "Ukraine's large gas fields with their position and yearly output. From GEM's Zenodo mirror.", {
               GAS_FILE: "https://zenodo.org/api/records/16893480/files/Europe-Gas-Tracker-2024-05.xlsx/content"})
    source("sssu_crops", "Area, harvest and yield of agricultural crops by region", SSSU,
           f"{DATA_GOV}/e1b16ae7-9ab0-45e8-99c4-4cce58f0e60c", OPEN_UA, str(YEAR), ["Farm resources (crops)"],
           "The 2021 harvest of wheat, maize, sunflower and sugar beet by oblast, with SSSU's summary table of crop "
           "production as a check. Crimea and Sevastopol have no figures since 2014.", {
               CROPS_SDMX_FILE: f"{DATA_GOV}/e1b16ae7-9ab0-45e8-99c4-4cce58f0e60c/resource/"
                                "20364020-0e15-493c-aecc-8002a45c440b/download/"
                                "dataset_default_integration_sssu_df_area_harvests_crop_yield_a_latest.json",
               CROPS_FILE: f"{DATA_GOV}/aa008d78-a343-4822-b665-643770f8928c/resource/"
                           "a83f7896-a61f-4da8-807d-f8c73dcc0d49/download/"
                           "168-virobnitstvo-kultur-silskogospodarskikh-za-regionami.json"})
    source("sssu_livestock", "Livestock by region at the end of the year, thousand head", SSSU,
           f"{DATA_GOV}/da1b072b-4013-46da-ab14-498855949c7f", OPEN_UA, f"End of {YEAR}", ["Farm resources (livestock)"],
           "Cattle, pigs, sheep and goats and poultry by oblast. Crimea and Sevastopol have no figures since 2014.", {
               LIVESTOCK_FILE: f"{DATA_GOV}/da1b072b-4013-46da-ab14-498855949c7f/resource/"
                               "79b0b673-fc8e-40d3-89b2-c843325c4dd5/download/51.json"})
    source("geonadra_reserves", "State balance of mineral reserves: solid minerals", GEONADRA,
           f"{DATA_GOV}/b196ead2-873f-4afe-a665-248ff098d82e", OPEN_UA, "Reserves on 1 January 2021",
           ["Size of mineral sites"],
           "Explored reserves of each coal, ore and salt deposit or mine field. It gives no position and no output.", {
               RESERVES_FILE: f"{DATA_GOV}/b196ead2-873f-4afe-a665-248ff098d82e/resource/"
                              "2688a312-33be-4a72-9208-d77ded637b9a/download/_20_ne-metal_balances.csv"})
    source("osm_minerals", "OpenStreetMap: Ukraine on 1 January 2022 (mines)", "OpenStreetMap contributors, via Geofabrik",
           "https://www.openstreetmap.org/copyright", "ODbL", "1 January 2022", ["Mineral sites"],
           f"Mines, mine shafts and quarries with their mineral: {OSM_CREDIT}.", {OSM_FILE: OSM_URL})


# ------------------------------------------------------------------------------------------------- power
# GEM's plant names -> the national transliteration (Cabinet of Ministers resolution No. 55 of 27 January 2010), as
# the operators name them in English, with the town's current name (Sievierodonetsk is Siverskodonetsk in COD-AB v05).
PLANT_NAMES = {
    "Balaklava power station": "Balaklava TPP", "Bilotserkivska CHP power station": "Bila Tserkva CHP",
    "Burshtyn power station": "Burshtynska TPP", "Cherkasy power station": "Cherkasy CHP",
    "Chernihiv power station": "Chernihiv CHP", "Darnytska power station": "Darnytsia CHP",
    "Dnipro-1 hydroelectric plant": "Dnipro HPP-1", "Dnipro-2 hydroelectric plant": "Dnipro HPP-2",
    "Dnister Pumped Storage hydroelectric plant": "Dnister PSPP", "Dnister hydroelectric plant": "Dnister HPP",
    "Dobrotvir power station": "Dobrotvirska TPP", "Kakhovka-1 hydroelectric plant": "Kakhovka HPP",
    "Kalush power station": "Kalush CHP", "Kaniv hydroelectric plant": "Kaniv HPP",
    "Kharkiv CHP-5 power station": "Kharkiv CHP-5", "Khmelnitski nuclear power plant": "Khmelnytskyi NPP",
    "Kiyvska hydroelectric plant": "Kyiv HPP", "Kyivska hydroelectric plant": "Kyiv PSPP",
    "Kramatorskaya power station": "Kramatorska TPP", "Kremenchuk CHP power station": "Kremenchuk CHP",
    "Kremenchuk hydroelectric plant": "Kremenchuk HPP", "Kryvorizka power station": "Kryvorizka TPP",
    "Kurakhov power station": "Kurakhivska TPP", "Kyiv CHP-5 power station": "Kyiv CHP-5",
    "Kyiv CHP-6 power station": "Kyiv CHP-6", "Ladyzhyn power station": "Ladyzhynska TPP",
    "Luganskaya power station": "Luhanska TPP", "Myronivskyi power station": "Myronivska TPP",
    "Prydniprovska power station": "Prydniprovska TPP", "Rivne nuclear power plant": "Rivne NPP",
    "Saki power station": "Saky CHP", "Serednodniprovska hydroelectric plant": "Middle Dnipro HPP (Kamianske)",
    "Severodonetsk CHP power station": "Siverskodonetsk CHP", "Shostkinska power station": "Shostka CHP",
    "Simferopol CHP power station": "Simferopol CHP", "Slavyansk power station": "Slovianska TPP",
    "South Ukraine nuclear power plant": "South Ukraine NPP", "Starobesheve power station": "Starobeshivska TPP",
    "Tashlytsky hydroelectric plant": "Tashlyk PSPP", "Trypilska power station": "Trypilska TPP",
    "Vuglegirska power station": "Vuhlehirska TPP", "Zaporizhia power station": "Zaporizka TPP",
    "Zaporizhzhia nuclear power plant": "Zaporizhzhia NPP", "Zasyadko mines power station": "Zasiadko Mine power plant",
    "Zmiivska power station": "Zmiivska TPP", "Zuevskaya power station": "Zuivska TPP",
}
# Russian forms and spellings in GEM's solar and wind names -> the national transliteration of the village.
PLACE_WORDS = {
    "Afanasiyivka": "Afanasiivka", "Beregovaya": "Berehova", "Blagodatniy": "Blahodatne", "Boguslav": "Bohuslav",
    "Bolgrad": "Bolhrad", "Botievo": "Botiieve", "Chigirin": "Chyhyryn", "Dmitrievskaya": "Dmytrivka",
    "Dodron": "Dobron", "Dunayskaya": "Dunaiska", "Ganska": "Hanska", "Gnatkiv": "Hnatkiv", "Kerchensky": "Kerch",
    "Krasnodonskiy": "Sorokyne", "Yuzhne": "Pivdenne", "Limanskaya": "Lymanska", "Lutuginskiy": "Lutuhyne", "Mityaevo": "Mytiaieve",
    "Nikolayevka": "Mykolaivka", "Novotroitsk": "Novotroitske", "Ohotnikovo": "Okhotnykove", "Orlovka": "Orlivka",
    "Overyanovska": "Overianivka", "Panovtsy": "Panivtsi", "Perovo": "Perove", "Pokrovs'Ka": "Pokrovska",
    "Primorskaya": "Prymorska", "Priozernaya": "Pryozerna", "Progressovka": "Prohresivka",
    "Prychornomorskiy": "Prychornomorska", "Rodnikovoye": "Rodnykove", "Sivashskaya": "Syvash",
    "Tryfanovka": "Tryfonivka", "Tuzlovskaya": "Tuzla", "Voshod": "Voskhod", "Zaychevskoe": "Zaichivske",
}
# Owner names: towns in the national transliteration. Private persons and occupation bodies are never named.
OWNER_WORDS = {"Zaporizhia": "Zaporizka", "Severodonetsk": "Siverskodonetsk", "Kurahivska": "Kurakhivska",
               "Donbass": "Donbas", "Ochakovskiy": "Ochakivskyi", "Orlovskaya": "Orlivska",
               "Vozrozhdeniye": "Vidrodzhennia"}
BUILT_UNDER_OCCUPATION = 2014  # Crimea and Sevastopol: units started from this year have no Ukrainian source


def plant_name(name):
    if name in PLANT_NAMES:
        return PLANT_NAMES[name]
    name = re.sub(r"\s*\(Ukraine\)$", "", name)
    return " ".join(PLACE_WORDS.get(w, w) for w in name.split(" "))


def owner_text(owners):
    """Up to two companies of GEM's owner list, without shares; private persons, 'unknown' and bodies of the
    occupation administrations left out."""
    names = [o.strip() for o in re.sub(r"\s*\[[^]]*\]", "", owners).split(";")]
    names = [o for o in names if o and o not in ("unknown", "other") and not o.startswith("Private Owner")
             and "People's Republic" not in o]
    return ", ".join(" ".join(OWNER_WORDS.get(w, w) for w in o.split()) for o in names[:2])


def power_type(r):
    t = r["type"]
    if t == "oil/gas":
        return "gas_plant" if r["fuel"].startswith("fossil gas") else "oil_plant"
    if t == "hydropower":
        return "pumped_storage" if r["technology"] == "pumped storage" else "hydro"
    return {"coal": "coal_plant", "nuclear": "nuclear", "wind": "wind", "utility-scale solar": "solar"}.get(t)


def year_of(v):
    try:
        return int(float(v))
    except (TypeError, ValueError):
        return 0


def in_service(r, year=YEAR):
    """A unit that ran in `year`: started by then, and operating, mothballed since, or retired later."""
    start, retired = year_of(r["start_year"]), year_of(r["retired_year"])
    return 0 < start <= year and (r["status"] in ("operating", "mothballed") or (r["status"] == "retired" and retired > year))


def power_units(source_dir, inside):
    """GEM units in service in 2021 whose point `inside` places in a Ukrainian region, mirror columns dropped:
    [(row, region)]."""
    rows = []
    with (source_dir / POWER_FILE).open(encoding="utf-8") as f:
        for r in csv.DictReader(f):
            for k in MIRROR_COLUMNS:
                r.pop(k, None)
            if r["lon"] and r["lat"] and 21 < float(r["lon"]) < 41 and 44 < float(r["lat"]) < 53 and in_service(r):
                rows.append(r)
    regions = inside([float(r["lon"]) for r in rows], [float(r["lat"]) for r in rows])
    return [(r, int(g)) for r, g in zip(rows, regions) if g >= 0]


def power_sites(source_dir, inside, no_figures):
    """One site per plant and type: [(type, name, lon, lat, MW, detail, region)]. Crimean and Sevastopol units built
    since 2014 are left out; there the detail names no owner."""
    plants = defaultdict(list)
    skipped = Counter()
    for r, region in power_units(source_dir, inside):
        key = power_type(r)
        if key is None:
            skipped[r["type"]] += float(r["capacity_mw"])
            continue
        if region in no_figures and year_of(r["start_year"]) >= BUILT_UNDER_OCCUPATION:
            skipped["Crimea since 2014"] += float(r["capacity_mw"])
            continue
        plants[(key, r["plant_name"])].append((r, region))
    out = []
    for (key, name), units in sorted(plants.items()):
        mw = sum(float(r["capacity_mw"]) for r, _ in units)
        lon = sum(float(r["lon"]) * float(r["capacity_mw"]) for r, _ in units) / mw
        lat = sum(float(r["lat"]) * float(r["capacity_mw"]) for r, _ in units) / mw
        region = Counter(g for _, g in units).most_common(1)[0][0]
        first = min(year_of(r["start_year"]) for r, _ in units)
        owners = "" if region in no_figures else owner_text(units[0][0]["owners"])
        n = len(units)
        detail = " · ".join(filter(None, [f"{n} unit{'s' if n > 1 else ''}", owners, f"since {first}"]))
        out.append((key, plant_name(name), round(lon, 5), round(lat, 5), round(mw, 1), detail, region))
    print(f"    power: {len(out)} plants; left out (MW): {dict((k, round(v)) for k, v in skipped.items())}")
    return out


# ------------------------------------------------------------------------------------------- steel and gas
def sheet(workbook, name, header_row=0):
    rows = workbook[name]
    head = rows[header_row]
    return [{head[k]: v for k, v in r.items() if k in head} for r in rows[header_row + 1:]]


# The Donetsk works filed a second time under an occupation body's name, at the same point: shown once.
STEEL_SKIP = {"P100000120908"}
STEEL_NAMES = {"Metinvest Zaporizhstal steel plant": "Zaporizhstal", "Metinvest Ilyich Iron & Steel Works": "Illich Iron and Steel Works",
               "Metallurgical Plant Kametstal": "Kametstal", "Azovstal Iron & Steel Works": "Azovstal Iron and Steel Works"}


def steel_sites(source_dir, inside):
    from .malaysia_layers import read_xlsx

    wb = read_xlsx(source_dir / STEEL_FILE)
    output = {r["Plant ID"]: r.get(f"Crude steel production {YEAR} (ttpa)") for r in sheet(wb, "Yearly Production", 1)}
    plants, start = {}, defaultdict(list)
    for r in sheet(wb, "Steel Plants"):
        if r.get("Plant ID") in output and r["Plant ID"] not in STEEL_SKIP:
            plants.setdefault(r["Plant ID"], r)
            if (r.get("Start date") or "").isdigit() and r.get("Capacity operating status") != "cancelled":
                start[r["Plant ID"]].append(int(r["Start date"]))
    rows = list(plants.values())
    pts = [tuple(float(v) for v in r["Coordinates"].split(",")) for r in rows]
    regions = inside([p[1] for p in pts], [p[0] for p in pts])
    out = []
    for r, (lat, lon), region in zip(rows, pts, regions):
        if region < 0:
            continue
        value = output[r["Plant ID"]]
        value = float(value) if re.fullmatch(r"\d+(\.\d+)?", value or "") else None
        owners = [o for o in re.sub(r"\s*\[[^]]*\]", "", r.get("Parent") or "").split(";")]
        owner = ", ".join(o.strip() for o in owners if o.strip() not in ("other", "unknown", "N/A", ""))
        first = min(start[r["Plant ID"]], default=None)
        detail = " · ".join(filter(None, [owner, f"since {first}" if first else "",
                                          "" if value is not None else f"no {YEAR} figure"]))
        name = STEEL_NAMES.get(r["Plant name (English)"], r["Plant name (English)"])
        out.append(("steel", name, lon, lat, value, detail, int(region)))
    return out


# GEM's field names -> the national transliteration (Кегичівське, Опішнянське, Тимофіївське, Комишнянське).
GAS_NAMES = {"Kegychivske": "Kehychivske", "Opishnyanske": "Opishnianske", "Tymofiyivske": "Tymofiivske",
             "Komyshnyanske": "Komyshnianske"}


def gas_sites(source_dir, inside):
    from .malaysia_layers import read_xlsx

    wb = read_xlsx(source_dir / GAS_FILE)
    fields = [r for r in sheet(wb, "Gas extraction - main") if r.get("Latitude") and r.get("Longitude")]
    regions = inside([float(r["Longitude"]) for r in fields], [float(r["Latitude"]) for r in fields])
    output = {}
    for r in sheet(wb, "Gas extraction - production"):
        if r.get("Production/reserves") == "production" and r.get("Units (converted)") == "million m³/y":
            output[r["GEM Unit ID"]] = (float(r["Quantity (converted)"]), r.get("Data year"))
    out = []
    for r, region in zip(fields, regions):
        if region < 0 or r["GEM Unit ID"] not in output:
            continue
        value, year = output[r["GEM Unit ID"]]
        detail = " · ".join(filter(None, [r.get("Operator") or "", f"output of {year}",
                                          f"since {r['Production start year']}" if r.get("Production start year") else ""]))
        out.append(("gas", f"{GAS_NAMES.get(r['Unit name'], r['Unit name'])} gas field", float(r["Longitude"]), float(r["Latitude"]), value, detail,
                    int(region)))
    return out


# ------------------------------------------------------------------------------------------- mineral sites
# Where a named mine or quarry without a `resource` tag stands decides its mineral: the basins, as lon/lat boxes
# (west, south, east, north), each with the words a working of that mineral is named by. The Donbas and Lviv-Volyn
# coal basins and the Dnipro lignite basin (Oleksandriia) are mined underground or in open pits (розріз), so a coal
# basin's quarries (кар'єр: clay, sand, limestone) are not coal; the Kryvbas and Kremenchuk iron-ore basins; the
# Nikopol manganese basin; the salt mines of Soledar.
COAL_WORDS = r"шахт|розріз|вугіл|збагачув|ЦОФ"
BASINS = [
    ("coal", (35.8, 47.4, 40.3, 49.3), COAL_WORDS), ("coal", (23.7, 50.15, 24.7, 50.95), COAL_WORDS),
    ("coal", (32.8, 48.5, 33.25, 48.85), COAL_WORDS),
    ("iron_ore", (33.1, 47.55, 33.65, 48.45), r"ГЗК|ГОК|кар.?[єеэ]р|шахт|рудник|гірничо"),
    ("iron_ore", (33.4, 48.95, 33.8, 49.2), r"ГЗК|ГОК|кар.?[єеэ]р|гірничо"),
    ("manganese", (34.0, 47.55, 34.9, 47.75), r"ГЗК|кар.?[єеэ]р|шахт"),
    ("salt", (37.95, 48.62, 38.15, 48.75), r"солян|соляной"),
]
MINE_WORDS = re.compile(r"шахт|рудник|розріз|ГЗК|ГОК|кар.?[єеэ]р|гірничо|копальн|солян|соляной|ЦОФ", re.I)
# Not a metal, coal or salt working, or not a working: building stone, sand, clay, ochre and the like; small illegal
# pits (копанки); old or unfinished workings; service yards; Zhovti Vody's uranium combine (SkhidGZK), whose works
# stand inside the Kryvbas box.
NOT_A_MINE = re.compile(r"гран|пісок|піск|піщ|песч|глин|вапня|известн|щеб|каолін|каолин|базальт|гіпс|гипс|крейд|мерг|"
                        r"кварц|камен|каменол|катакомб|торф|охров|вохр|доломіт|флюс|огнеуп|вогнетрив|копанк|покинут|"
                        r"заброш|недобуд|відвал|отвал|нелегал|контур|сервіс|сервис|СхідГЗК|ВостГОК|цех|завод|заправк|"
                        r"ДФ-|ствол|стовбур|шурф|вентиляц|закрит|закрыт", re.I)
# Zhovti Vody, inside the Kryvbas box: its mines are SkhidGZK's uranium workings, not iron ore.
NOT_IN_BASIN = [(33.44, 48.32, 33.58, 48.40)]
LATIN_LOOKALIKES = str.maketrans("iIaAeEoOcCpPxXyKkHMT", "іІаАеЕоОсСрРхХуКкНМТ")


def osm_mines(path):
    """[(type, name, lon, lat, area km²)] of OSM mine features: a `resource` tag that maps to a mineral type, or a
    named mine or quarry in a basin. Unnamed features count only as mine shafts with a resource tag; a feature
    whose `resource` is another mineral (mercury, sand) is not one of these."""
    import osmium

    resource = {tag: key for key, v in MINERALS.items() for tag in v[4]}
    nodes = osmium.index.create_map("flex_mem")
    out = []
    for o in osmium.FileProcessor(str(path)).with_locations(nodes).with_filter(
            osmium.filter.KeyFilter("resource", "man_made", "landuse", "industrial")):
        if not (o.is_node() or o.is_way()):
            continue
        t = {tag.k: tag.v for tag in o.tags}
        raw = t.get("name:uk") or t.get("name") or ""
        name = raw.translate(LATIN_LOOKALIKES) if re.search("[а-яіїє]", raw, re.I) else raw  # mixed-script names
        kind = t.get("man_made") in ("mineshaft", "adit") or t.get("landuse") == "quarry" or t.get("industrial") == "mine"
        if not (kind or (t.get("landuse") == "industrial" and MINE_WORDS.search(name))):
            continue
        if NOT_A_MINE.search(name) or t.get("disused") or t.get("abandoned"):
            continue
        if o.is_node():
            pts = [(o.location.lon, o.location.lat)]
        else:
            pts = [(n.lon, n.lat) for n in o.nodes if n.location.valid()]
        if not pts:
            continue
        lon, lat = sum(p[0] for p in pts) / len(pts), sum(p[1] for p in pts) / len(pts)
        tags = [v for v in re.split(r"[;,]\s*", t.get("resource", "")) if v]
        tagged = [resource[v] for v in tags if v in resource]
        if tagged:
            key = tagged[0]
            if not name and t.get("man_made") != "mineshaft":
                continue
        elif tags or not name:
            continue
        else:
            key = next((k for k, (w, s, e, n), words in BASINS if w <= lon <= e and s <= lat <= n
                        and re.search(words, name, re.I)), None)
            if key is None or any(w <= lon <= e and s <= lat <= n for w, s, e, n in NOT_IN_BASIN):
                continue
        out.append((key, name, round(lon, 5), round(lat, 5), shoelace_km2(pts)))
    return out


def shoelace_km2(pts):
    if len(pts) < 3:
        return 0.0
    k = math.cos(math.radians(pts[0][1])) * 111.32
    a = sum(x1 * y2 - x2 * y1 for (x1, y1), (x2, y2) in zip(pts, pts[1:] + pts[:1]))
    return abs(a) / 2 * k * 110.57


def reserves(path):
    """{(balance, normalised entry name): {deposit number: A+B+C1 reserves in kt}} of Derzhgeonadra's solid-minerals
    balance, and each key's entry name as written. An entry is a deposit, or a mine field or block of one ("Ділянка
    X <DEPOSIT>"), whose rows (one per quality) are summed. The file's quoting is broken (names hold unescaped quotes
    and commas), so each line is split on commas and read from both ends: five codes, the name, then the unit and
    nine numbers."""
    table, written = defaultdict(lambda: defaultdict(float)), {}
    for line in path.read_bytes().decode("cp1251").splitlines()[1:]:
        f = line.rstrip(";").split(",")
        if len(f) < 15:
            continue
        try:
            total = float(f[-5])
        except ValueError:
            continue
        key = (f[0].strip(), normal_name(f[5]))
        if key[1]:
            table[key][f[1]] += total
            written.setdefault(key, re.sub(r"\s+", " ", f[5]).strip())
    return table, written


# Words that name a kind of working, a company form, a block or an honorific: never part of a mine's own name.
GENERIC = {"шахта", "шахти", "шахты", "шахт", "рудник", "рудники", "кар'єр", "карьер", "кар'ер", "гзк", "гок", "поле",
           "поля", "ділянка", "бдок", "ім", "им", "імені", "имени", "вп", "дп", "оп", "пат", "прат", "тов", "тдв",
           "дтек", "дтэк", "дват", "ват", "пао", "колишня", "кол"}
FOLD = str.maketrans({"ы": "и", "э": "е", "ё": "е", "ъ": "", "’": "'", "`": "'", "ʼ": "'"})


def normal_name(name):
    """A mine's or balance entry's own name, compared exactly: lower case, Russian letters folded, the deposit in
    <angle brackets> and any (bracketed note) dropped, kinds of working, company forms and honorifics dropped.
    'ВП Шахта "Межирічанська"' and 'Межирічанська' both give 'межирічанська'."""
    s = re.sub(r"<[^>]*>|\([^)]*\)", " ", (name or "").lower().translate(FOLD))
    words = [w.strip("'-.") for w in re.findall(r"[а-яіїєґ0-9'.-]+", s)]
    return " ".join(w for w in words if w and w not in GENERIC and not re.fullmatch(r"[а-яіїєґ]\.?", w))


def match_entry(key, names, table):
    """The one balance entry of this mineral whose name equals a site feature's, exactly once in the balance:
    (balance, name) or None."""
    balance = MINERALS[key][3]
    hits = {(balance, normal_name(n)) for n in names
            if n and len(re.sub(r"[^а-яіїєґ]", "", normal_name(n))) >= 4 and (balance, normal_name(n)) in table}
    if len(hits) != 1:
        return None
    hit = hits.pop()
    return hit if len(table[hit]) == 1 else None  # the same name under two deposits: ambiguous


# OpenStreetMap names in Russian, or honouring a Soviet figure or date (names the 2015 decommunisation laws removed),
# -> the mine's name in the national transliteration. None: no current official name found, so the site is named by
# its mineral and nearest city.
MINE_NAMES = {
    'Гидрошахта "Пионер"': "Pioner hydraulic mine", "Шахта БЕЛОРЕЧЕНСКАЯ": "Bilorichenska mine",
    'ДТЭК Шахта "Новодонецкая"': "Novodonetska mine", 'ЦОФ "Дуванская"': "Duvanska coal preparation plant",
    'Шахта "Самарская"': "Samarska mine", 'Шахта «Бутовская»': "Butivska mine",
    "Шахта Ясиновская-Глубокая": "Yasynivska-Hlyboka mine",
    "Свято-Андреевская и Ждановская шахти": "Sviato-Andriivska and Zhdanivska mines",
    'Шахта "Холодная Балка-3"': "Kholodna Balka mine", "Шахта Моспинская": "Mospynska mine",
    'Шахта "Южно-Донбасская № 1"': "Pivdennodonbaska No. 1 mine", 'Шахта "Россия"': "Rosiia mine",
    'шахта "Металлист"': "Metalist mine",
    "Шахта им. Н.И.Сташкова": "Stashkova mine", 'ВПС 2 ПАО Шахтоуправление "Покровское"': "Pokrovske mine, shaft 2",
    'ОП "Шахта"імені Ф.Е. ТорецЬкого" ДП "ТорецЬквугілля"': "Toretska mine",
    'ПАО "АрслорМиттал Кривой Рог", ГОК': "ArcelorMittal Kryvyi Rih mining and processing plant",
    "Грушевський кар'єр": "Hrushivskyi quarry",
    "Мокрокалигірське родовище бурового вугілля": "Mokrokalyhirske lignite deposit",
    'Шахта "Краснолучская"': None, "Шахта Октябрьская": None, "шахта Октябрьская": None, "Октябрьский": None,
    "ДВАТ «Шахта імені Артема»": None, "Шахта імені Артема": None, "шахта им. Я.м. Свердлова": None,
    "Шахта имени Карла Маркса": None, "Шахта юг": None, "шахта \"Известий'": None,
    'Центральна збагачувальна фабрика "Шахтарська"': "Shakhtarska central coal preparation plant", 'шахта ім. А.Г. Стаханова + ЦОФ "Комсомольська"': None,
    "ДТЭК Шахта «Комсомолец Донбасса»": None, 'Шахта "Комсомолець"': None,
}
# A Russian form or a renamed place left in a name or detail (tests/test_ukraine_edition.py uses the same pattern).
RUSSIAN_FORM = re.compile(r"(?i)(sk(aya|oye|aia|oe|ii)\b|\w(aya|aia)\b|\w(skiy|sky)\b|krasno|dzerzh|artyom|"
                          r"\bkirov(?!ohrad oblast)|\Bye|(?<![rR])\Byo|ye\b|kryvoi|krivoy|\brog\b|ilyich|zaporozh|"
                          r"donbass|yuzhn|severo|imeni|\bimeny\b|\by?m\.|shakhty\b)")


# Ukrainian and Russian letters -> the national transliteration (resolution No. 55): word-initial forms first.
TRANSLIT = {"а": "a", "б": "b", "в": "v", "г": "h", "ґ": "g", "д": "d", "е": "e", "є": "ie", "ж": "zh", "з": "z",
            "и": "y", "і": "i", "ї": "i", "й": "i", "к": "k", "л": "l", "м": "m", "н": "n", "о": "o", "п": "p",
            "р": "r", "с": "s", "т": "t", "у": "u", "ф": "f", "х": "kh", "ц": "ts", "ч": "ch", "ш": "sh", "щ": "shch",
            "ь": "", "ю": "iu", "я": "ia", "ы": "y", "э": "e", "ё": "e", "ъ": "", "'": "", "’": "", "ʼ": ""}
INITIAL = {"є": "ye", "ї": "yi", "й": "y", "ю": "yu", "я": "ya"}
KINDS = [(r"^(ВП|ДП|ОП|ПАТ|ПрАТ|ТОВ|ТДВ|ДТЕК|ДТЭК|ДВАТ|ВАТ|ПАО)\s+", ""), (r"^(шахта|шахты|шахти)\s+", "mine:"),
         (r"^(соляной|соляна|соляний)\s+(рудник|шахта)\s+", "salt mine:"), (r"^(рудник|рудники)\s+", "mine:"),
         (r"^кар.?[єеэ]р\s+", "quarry:"), (r"^(імені|имени|им\.|ім\.)\s*", "")]
ENDS = [(r"\s+кар.?[єеэ]р$", "quarry"), (r"\s+(рудник|шахта)$", "mine"), (r"\s+розріз$", "open-pit mine")]


def latin(text):
    def word(w):
        out = []
        for i, ch in enumerate(w.replace("зг", "zgh").replace("Зг", "Zgh")):
            low = ch.lower()
            t = INITIAL[low] if i == 0 and low in INITIAL else TRANSLIT.get(low, ch)
            out.append(t.capitalize() if ch != low and t else t)
        return "".join(out)
    return re.sub(r"[^\W\d_]+['’ʼ]?[^\W\d_]*", lambda m: word(m.group()), text)


def site_name(key, name, near):
    """A visitor's name for a mine: its OSM name in Latin letters without company forms and quotes, "Shakhta X" as
    "X mine"; else the type and the nearest city."""
    if name in MINE_NAMES:
        return MINE_NAMES[name] or f"{MINERALS[key][0]} near {near}"
    name = re.sub(r"[«»\"“”]", "", name or "").strip()
    suffix = ""
    for pattern, repl in KINDS:
        m = re.match(pattern, name, re.I)
        if m:
            name = name[m.end():].strip()
            suffix = repl.rstrip(":") or suffix
    for pattern, repl in ENDS:
        m = re.search(pattern, name, re.I)
        if m:
            name, suffix = name[:m.start()].strip(), repl
    if not normal_name(name) and not re.search(r"\d", name):
        return f"{MINERALS[key][0]} near {near}"
    text = latin(re.sub(r"(?i)кар.?[єеэ]р", "quarry", name)).replace("№ ", "No. ").replace("№", "No. ")
    if text.startswith("No."):  # a number, not a name
        return f"{(suffix or MINERALS[key][0]).capitalize()} {text} near {near}"
    bare = not re.search(r"(?i)комбінат|ГЗК|ГОК|quarry|фабрик|ЦОФ|родовищ|шахт|рудник|розріз", name)
    text = f"{text[:1].upper()}{text[1:]} {suffix or ('mine' if bare else '')}".strip()
    return f"{MINERALS[key][0]} near {near}" if RUSSIAN_FORM.search(text) else text


def mineral_sites(source_dir, inside, places, xy):
    from .ukraine_layers import OSM_FILE

    found = osm_mines(source_dir / OSM_FILE)
    regions = inside([f[2] for f in found], [f[3] for f in found])
    cities = [(c["name"], c["x"], c["y"]) for c in places]
    out = []
    for (key, name, lon, lat, area), region in zip(found, regions):
        if region < 0:
            continue
        x, y = xy(lon, lat)
        near = min(cities, key=lambda c: math.dist((c[1], c[2]), (x, y)))[0]
        out.append((key, name, lon, lat, area, int(region), near))
    return out


# --------------------------------------------------------------------------------------------- farm items
CROP_CODES = {"wheat": "C_0040", "maize": "C_0110", "sunflower": "C_0520", "sugar_beet": "C_0750"}
# Checks of the SDMX file's unlabelled codes against SSSU's crop table 168 (thousand tonnes): grain, sunflower and
# sugar beet must agree nationally (the SDMX file counts thousand centners, 1 kt = 10 of them).
CROP_CHECKS = {"C_0030": "data1", "C_0520": "data2", "C_0750": "data5"}
LIVESTOCK_COLUMNS = {"cattle": "data1", "pigs": "data3", "poultry": "data5"}
MAX_PER_OBLAST, MIN_PER_OBLAST = 3, 2


def old_table(path):
    """{(region code 'UA05', period): row} of an SSSU table in data.gov.ua's old JSON layout ('UA00' is Ukraine)."""
    from .ukraine_economy import number, region_of

    rows = json.loads(path.read_text(encoding="utf-8"))[1][1:]
    return {("UA00" if r["code"] == "0000000000" else region_of(r["code"]), int(r["period"])):
            {k: number(v) for k, v in r.items() if k.startswith("data")} for r in rows}


def farm_output(source_dir):
    """{product: {region: 2021 output}} and {product: Ukraine's}. A region SSSU publishes no figure for is absent."""
    from .ukraine_economy import region_of, sdmx

    obs = sdmx(source_dir / CROPS_SDMX_FILE, {"INDICATOR": "VOL_AGRICULTURAL_CROP", "FARM_TYPE": "ALL_AGRICULTURAL_HOLDINGS",
                                              "LAND_TYPE": "LAND_ALL", "SIZE_AREA": "_T"})
    crops = defaultdict(dict)
    for dims, period, value in obs:
        if str(period) == str(YEAR) and value is not None:
            crops[dims["BREAKDOWN"]][region_of(dims["REGION"])] = value / 10  # thousand centners -> kt
    table = old_table(source_dir / CROPS_FILE)
    for code, column in CROP_CHECKS.items():
        published = table[("UA00", YEAR)][column]
        if abs(crops[code]["UA00"] - published) > 0.5:
            raise ValueError(f"SDMX {code} {crops[code]['UA00']} kt != table 168 {published} kt")
    out = {k: crops[c] for k, c in CROP_CODES.items()}
    stock = old_table(source_dir / LIVESTOCK_FILE)
    for key, column in LIVESTOCK_COLUMNS.items():
        out[key] = {r: row[column] for (r, p), row in stock.items() if p == YEAR and row[column] is not None}
    nation = {k: v.pop("UA00") for k, v in out.items()}
    return out, nation


def leading_products(output, nation, region):
    """The region's products by share of Ukraine's output, most first: those above an even split over the 24
    oblasts, at least MIN_PER_OBLAST and at most MAX_PER_OBLAST. [(product, value, share)]."""
    shares = sorted(((k, v[region], v[region] / nation[k]) for k, v in output.items() if v.get(region)),
                    key=lambda t: (-t[2], t[0]))
    keep = [s for s in shares if s[2] >= 1 / 24][:MAX_PER_OBLAST]
    return keep if len(keep) >= MIN_PER_OBLAST else shares[:MIN_PER_OBLAST]


def farm_items(source_dir, grid, owners, states, pct, taken, no_figures):
    """One item per oblast and leading product, each on its own cropland hex of the oblast, spread apart: the hex
    with most cropland among those farthest from the oblast's other farm items. City hexes and hexes holding another
    resource are skipped."""
    output, nation = farm_output(source_dir)
    cells = defaultdict(list)
    for c, o in enumerate(owners):
        if o >= 0 and c not in taken:
            cells[o].append(c)
    items = []
    for i, s in enumerate(states):
        if s["pcode"] in no_figures:
            continue
        chosen = []
        for key, value, share in leading_products(output, nation, s["pcode"]):
            crop = pct["crop"] if FARM[key][3] == "kt" else [a + b for a, b in zip(pct["crop"], pct["grass"])]
            pool = [c for c in cells[i] if c not in chosen] or cells[i]
            best = max(crop[c] for c in pool)
            good = [c for c in pool if crop[c] >= 0.6 * best] or pool
            centre = lambda c: grid.center(*grid.col_row(c))
            cell = max(good, key=lambda c: (min((math.dist(centre(c), centre(d)) for d in chosen), default=0), crop[c], -c))
            chosen.append(cell)
            x, y = centre(cell)
            unit = FARM[key][3]
            items.append({"type": key, "name": f"{FARM[key][0]}, {s['name']}", "x": round(x, 1), "y": round(y, 1),
                          "cell": cell, "value": round(value, 1),
                          "detail": f"{round(value):,} {unit} in {YEAR} · {share:.1%} of Ukraine's".replace(",", " "),
                          "share": round(share, 4), "state": s["abbr"], "cbsa": None})
    return items


# ------------------------------------------------------------------------------------------------ the file
def resources_doc(source_dir, grid, xy, owners, states, inside, places, pct, no_figures):
    land = Land(grid, owners, states)
    no_figure_regions = {i for i, s in enumerate(states) if s["pcode"] in no_figures}
    rows = (power_sites(source_dir, inside, no_figure_regions) + steel_sites(source_dir, inside)
            + gas_sites(source_dir, inside))
    items = []
    for key, name, lon, lat, value, detail, region in rows:
        cell, x, y, _ = land.place(*xy(lon, lat), name)
        items.append({"type": key, "name": name, "x": x, "y": y, "cell": cell, "value": value, "detail": detail,
                      "state": states[region]["abbr"], "cbsa": None})
    # Mineral sites: one per mineral and hex, named after its largest named feature. A site is sized by the balance
    # entry its features name exactly, only when no other site names the same entry; a shared entry's total is
    # stated once, on the first of its sites, and sizes none of them.
    table, written = reserves(source_dir / RESERVES_FILE)
    by_hex = defaultdict(list)
    for key, name, lon, lat, area, region, near in mineral_sites(source_dir, inside, places, xy):
        cell, x, y, _ = land.place(*xy(lon, lat), name or key)
        by_hex[(key, cell)].append((area, bool(name), name, x, y, region, near))
    mines = []
    for (key, cell), group in sorted(by_hex.items()):
        group.sort(key=lambda g: (-g[1], -g[0], g[2]))
        _, _, name, x, y, region, near = group[0]
        named = sorted({g[2] for g in group if g[2]})
        mines.append((key, cell, name, x, y, region, near, named, match_entry(key, [name], table)))
    claims = Counter(m[8] for m in mines if m[8])
    stated = set()
    for key, cell, name, x, y, region, near, named, entry in mines:
        value, note = None, "no balance entry of the same name"
        if entry and claims[entry] == 1:
            (value,) = table[entry].values()
            value = round(value, 1)
            whole = not re.match(r"(?i)\s*(ділянка|бдок|поле|поля)", written[entry]) and "<" not in written[entry]
            note = f"{'deposit' if whole else 'mine field'} reserves (derived)"
        elif entry:
            (total,) = table[entry].values()
            note = (f"shares one balance entry with {claims[entry] - 1} other site{'s' if claims[entry] > 2 else ''}: "
                    f"{round(total):,} kt reserves in all (derived)".replace(",", " ")) if entry not in stated else \
                "shares a balance entry with another site: no size of its own"
            stated.add(entry)
        detail = " · ".join(filter(None, [f"{len(named)} named workings" if len(named) > 1 else "", note]))
        items.append({"type": key, "name": site_name(key, name, near), "x": x, "y": y, "cell": cell, "value": value,
                      "detail": detail, "state": states[region]["abbr"], "cbsa": None})
    city_cells = {cell for c in places for cell in c.get("footprint") or []}
    items += farm_items(source_dir, grid, owners, states, pct, city_cells | {it["cell"] for it in items}, no_figures)
    owner_of = {}
    for c in places:  # biggest first
        for cell in c.get("footprint") or []:
            owner_of.setdefault(cell, c["id"])
    for it in items:
        it["cbsa"] = owner_of.get(it["cell"])
    present = {it["type"] for it in items}
    types = [{"id": k, "name": n, "category": cat, "emoji": e, "icon": ic, "color": col, "unit": u, "description": d,
              "source": src} for k, (n, cat, e, ic, col, u, src, d) in TYPES.items() if k in present]
    print(f"    resources: {len(items)} items {dict(sorted(Counter(i['type'] for i in items).items()))}")
    return {"types": types, "items": items, "summary": summarize(
        items, {t["id"]: t for t in types},
        "Pre-war (2021) data from public international datasets: power plants, steel works and gas fields (Global "
        "Energy Monitor), mines (OpenStreetMap, sized by reserves) and each oblast's leading farm products (SSSU).")}


LAND_SHARES = ("forest", "crop", "pasture", "grass", "shrub", "wetland", "developed")


def state_fields(state_data, owners, pct, cover, resources, no_figures=()):
    """`energy` and `land` of each region row (states.json), as pipeline/malaysia_resources.py. Regions in
    `no_figures` (Crimea and Sevastopol, rule 3) keep their plants and terrain on the map, but their rows carry no
    `energy` or `land` figure."""
    capacity, sites = defaultdict(Counter), defaultdict(Counter)
    mw_types = [t["id"] for t in resources["types"] if t["unit"] == "MW"]
    for it in resources["items"]:
        if it["type"] in mw_types:
            capacity[it["state"]][it["type"]] += it["value"]
            sites[it["state"]][it["type"]] += 1
    cells = defaultdict(list)
    for cell, o in enumerate(owners):
        if o >= 0:
            cells[o].append(cell)
    for i, row in enumerate(state_data):
        row["energy"] = row["land"] = None
        if row["pcode"] in no_figures:
            continue
        by_type = {t: round(capacity[row["abbr"]][t], 1) for t in mw_types}
        row["energy"] = {"unit": "MW", "total": round(sum(by_type.values()), 1), "by_type": by_type,
                         "sites": {t: sites[row["abbr"]][t] for t in mw_types},
                         "note": "Installed capacity in 2021 of the plants Global Energy Monitor tracks (its sites of "
                                 "about 1 MW and more), not every generator in the region."}
        sampled = [c for c in cells[i] if cover[c]]
        if sampled:
            row["land"] = {k: None if k == "pasture" else round(sum(pct[k][c] for c in sampled) / len(sampled) / 100, 3)
                           for k in LAND_SHARES}
