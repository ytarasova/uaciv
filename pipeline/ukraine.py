"""Build the Ukraine edition (web/data/ua/) from public data.

The hex world (oblasts, raions, relief, water, land cover, rivers), the population of Ukraine, its regions and cities,
and the people lenses. The economy, resources and map layers come from ukraine_economy.py, ukraine_resources.py and
ukraine_layers.py; docs/UKRAINE.md gives every source and rule. The owner's rules, in short:

* Borders are Ukraine's internationally recognised ones: the 27 regions of OCHA COD-AB and their raions. Neighbouring
  land is Natural Earth's Ukraine point-of-view file, never the default one (which draws Crimea in Russia). Point
  layers are kept by position inside the OCHA borders, never by a country code.
* Pre-war baseline: population on 1 January 2022, the economy in 2021.
* Crimea and Sevastopol: SSSU's last population, 1 January 2014, marked with that year; every other figure is null.
* A figure that is not published is null ("no data"), never zero.

    uv run --group build python -m pipeline.ukraine [--radius KM] [--force]
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import io
import json
import math
import statistics
import zipfile
from collections import Counter, defaultdict
from datetime import UTC, datetime

import numpy as np
import shapely
from PIL import Image
from pyproj import Transformer
from shapely.geometry import shape

from . import build_world_outlines
from . import ukraine_economy as economy
from . import ukraine_cityview, ukraine_culture, ukraine_layers, ukraine_people, ukraine_resources, ukraine_wildlife, ukraine_wonders
from .build.lenses import percentile_domain
from .build.world import (
    COAST,
    COAST_DEPTH_M,
    COVER,
    HILLS,
    LAKE,
    LAND,
    MOUNTAINS,
    OCEAN,
    RELIEF_TABLE,
    WATER_TABLE,
    classify_relief,
    clip_polyline,
    is_valley_floor,
)
from .core.fetch import download, manifest_path, read_manifest
from .core.hexgrid import HexGrid
from .core.paths import RAW, WEB
from .core.store import atomic_write_text
from .ukraine_economy import NO_DATA_SINCE_2014, POP_YEAR, REGIONS, figures, read_population_2022, read_population_series

SOURCE_ID = "ukraine"
SOURCE_DIR = RAW / SOURCE_ID
OUT = WEB / "data" / "ua"
RADIUS = 8  # km; Ukraine is ~7.5% of the lower 48's area (docs/UKRAINE.md, "Map")
MARGIN = 150  # km of sea or neighbouring land around the outermost region
BBOX = (18.8, 43.2, 42.7, 53.8)  # lon/lat window holding the whole hex grid, margin included
PROJ = "+proj=laea +lat_0=48.5 +lon_0=31.2 +datum=WGS84 +units=m"
EARTH = "https://raw.githubusercontent.com/nvkelso/natural-earth-vector/v5.1.2/geojson"
# Natural Earth's Ukraine point-of-view countries: Crimea is Ukraine's (rule 1); never the default countries file.
NE_COUNTRIES = f"{EARTH}/ne_10m_admin_0_countries_ukr.geojson"
NEIGHBOURS = ("POL", "SVK", "HUN", "ROU", "MDA", "BLR", "RUS")
SSSU = "State Statistics Service of Ukraine (SSSU), via data.gov.ua"
DATA_GOV = "https://data.gov.ua/dataset"
HDX = "https://data.humdata.org/dataset"
INPUTS = {}


def source(key, title, publisher, homepage, license, vintage, used_for, description, files, **extra):
    INPUTS[key] = ({"id": key, "title": title, "publisher": publisher, "homepage": homepage, "license": license,
                    "description": description, "used_for": used_for, "vintage": vintage, **extra}, files)


source("ocha_boundaries", "Ukraine: Subnational Administrative Boundaries (COD-AB)",
       "OCHA, from the State Scientific Production Enterprise Kartographia", "https://data.humdata.org/dataset/cod-ab-ukr",
       "CC BY-IGO", "v05, valid from 1 September 2025 (the 2020 raion reform)",
       ["Oblast and raion of every hex", "Ukraine's borders", "Current names of cities and raions"],
       "The 27 first-level regions within Ukraine's internationally recognised borders (24 oblasts, the Autonomous "
       "Republic of Crimea, Kyiv and Sevastopol) and their raions, with KATOTTG-based codes.", {
           "ukr_admin_boundaries.geojson.zip":
               f"{HDX}/d23f529f-31e4-4021-a65b-13987e5cfb42/resource/681beb86-391b-4a08-8140-ca52e80fcdce/download/"
               "ukr_admin_boundaries.geojson.zip"})
source("sssu_population_2022", "Present population by region, raion and territorial hromada, 1 January 2022", SSSU,
       f"{DATA_GOV}/cae08549-20f4-403d-9ce0-dd306ed9095c", "Creative Commons Attribution (data.gov.ua)",
       "1 January 2022 (estimate)", ["Population of Ukraine, its regions, raions and cities", "Urban share"],
       "SSSU's estimate of the present (наявне) population on 1 January 2022 for every oblast, raion, hromada and "
       "settlement, split into urban and rural. It has no rows for Crimea and Sevastopol. Donetsk and Luhansk are "
       "whole-oblast estimates from administrative registers.", {
           "population_2022.xlsx":
               f"{DATA_GOV}/cae08549-20f4-403d-9ce0-dd306ed9095c/resource/866abfd1-a09a-45b9-b98f-a64dec94bce6/download/"
               "225-chiselnist-naiavnogo-naselennia-za-otsinkoiu-po-regionakh-raionakh-teritorialnikh-gromadakh.xlsx"})
source("sssu_population_series", "Population size and structure, 1989-2022", SSSU,
       f"{DATA_GOV}/7b2cffb7-28f9-488b-85c6-fe364a42adde", "Creative Commons Attribution (data.gov.ua)", "1989-2022",
       ["Population change 2011-2022", "Children and older people", "Crimea and Sevastopol on 1 January 2014",
        "Ages of Kyiv and of the oblasts (City View)"],
       "Present population on 1 January of each year and the permanent population by age, by region (SDMX). Crimea "
       "and Sevastopol end on 1 January 2014.", {
           "population_structure.json":
               f"{DATA_GOV}/7b2cffb7-28f9-488b-85c6-fe364a42adde/resource/580e6a08-69ec-43e1-8bea-f48c4a13f1f5/download/"
               "dataset_default_integration_sssu_df_population_structure_latest.json"})
source("ocha_gazetteer", "Ukraine: settlements gazetteer (COD-GZ), admin level 4",
       "OCHA, from the State Scientific Production Enterprise Kartographia", "https://data.humdata.org/dataset/cod-gz-ukr",
       "CC BY-IGO", "5 March 2024", ["City positions", "Former names of renamed towns"],
       "Every settlement with its KATOTTG code (the code SSSU's population table uses), English name and a "
       "representative point. Towns renamed since take their current name from the boundaries (COD-AB).", {
           "gazetteer_adm4.csv":
               f"{HDX}/6b26f5e3-7884-4d7d-96e6-d724c4384e3d/resource/79e7dfa3-351e-4da0-b54e-1661a75dc441/download/"
               "ukr_admgz_adm4_20240305.csv"})
source("etopo", "ETOPO1 Global Relief Model", "NOAA National Centers for Environmental Information (via ERDDAP)",
       "https://www.ncei.noaa.gov/products/etopo-global-relief-model", "Public domain", "ETOPO1, 1 arc-minute",
       ["Elevation, relief and water depth"], "Elevations and depths from ETOPO1 at every arc-minute.", {
           "relief.csv": "https://upwell.pfeg.noaa.gov/erddap/griddap/etopo180.csv?altitude"
                         f"%5B({BBOX[1]}):1:({BBOX[3]})%5D%5B({BBOX[0]}):1:({BBOX[2]})%5D"})
source("esri_cover", "Sentinel-2 10m Land Use/Land Cover", "Impact Observatory, Microsoft and Esri",
       "https://livingatlas.arcgis.com/landcover/", "CC BY 4.0", "Latest annual map, retrieved {retrieved}",
       ["Terrain colours and symbols", "Forest, cropland and built-up shares"],
       "The annual 10 m land-cover map, exported as one ~500 m image and grouped into the map's terrain types.", {
           "landcover.png": "https://ic.imagery1.arcgis.com/arcgis/rest/services/Sentinel2_10m_LandCover/ImageServer/"
                            f"exportImage?bbox={','.join(map(str, BBOX))}&bboxSR=4326&imageSR=4326&size=4000,1774"
                            "&format=png&f=image"})
source("natural_earth", "Natural Earth v5.1.2 (Ukraine point of view)", "Natural Earth", "https://www.naturalearthdata.com/",
       "Public domain", "v5.1.2", ["Neighbouring land, lakes and rivers"],
       "Neighbouring countries from the Ukraine point-of-view countries file (which draws Crimea in Ukraine), lakes and "
       "rivers.", {
           "admin_0_countries_ukr.json": NE_COUNTRIES,
           **{f"{layer}.json": f"{EARTH}/ne_10m_{layer}.geojson" for layer in ("lakes", "rivers_lake_centerlines")}})


economy.register_sources(source)
ukraine_resources.register_inputs(source)
ukraine_layers.register_inputs(source)
ukraine_wonders.register_inputs(source)
ukraine_cityview.register_sources(source)
ukraine_culture.register_inputs(source)
ukraine_wildlife.register_inputs(source)
ukraine_people.register_inputs(source)

TO_MAP = Transformer.from_crs(4326, PROJ, always_xy=True)
FROM_MAP = Transformer.from_crs(PROJ, 4326, always_xy=True)
# Esri land-cover colours (from the service's legend) -> world.json cover ids. 12 marks water, 0 no data.
PALETTE = {
    (26, 91, 171): 12, (53, 130, 33): 2, (135, 209, 158): 8, (255, 219, 92): 7, (237, 2, 42): 9,
    (237, 233, 228): 10, (242, 250, 255): 11, (239, 207, 168): 5,
}
METRO_MIN, CITY_MIN = 50_000, 20_000  # a settlement of 20,000+ is a city; of 50,000+ a metro (terms.area)


class MapProjection:
    """lon/lat -> map km (origin top-left, y down), as the other editions."""

    def __init__(self, west, north):
        self.west, self.north = west, north

    def __call__(self, lon, lat):
        x, y = TO_MAP.transform(lon, lat)
        return (np.asarray(x) - self.west) / 1000, (self.north - np.asarray(y)) / 1000

    def unshift(self, x, y):
        return self.west + np.asarray(x) * 1000, self.north - np.asarray(y) * 1000


def project(geometry):
    return shapely.transform(geometry, lambda c: np.column_stack(TO_MAP.transform(c[:, 0], c[:, 1])))


def classify_points(geometries, xs, ys):
    result = np.full(len(xs), -1)
    point, geom = shapely.STRtree(geometries).query(shapely.points(xs, ys), predicate="intersects")
    result[point[::-1]] = geom[::-1]
    return result


def plurality(values):
    return Counter(values).most_common(1)[0][0]


def features(name):
    return json.loads((SOURCE_DIR / f"{name}.json").read_text(encoding="utf8"))["features"]


def ocha(level):
    """OCHA COD-AB features of admin level 1 or 2, read from the cached zip."""
    with zipfile.ZipFile(SOURCE_DIR / "ukr_admin_boundaries.geojson.zip") as z:
        return json.loads(z.read(f"ukr_admin{level}.geojson"))["features"]


def sample_cover(lon, lat):
    with Image.open(SOURCE_DIR / "landcover.png") as image:
        pixels = np.asarray(image.convert("RGB"))
    encoded = np.zeros(pixels.shape[:2], dtype=np.int8)
    for rgb, cover in PALETTE.items():
        encoded[(pixels == rgb).all(axis=2)] = cover
    west, south, east, north = BBOX
    cols = np.floor((lon - west) * encoded.shape[1] / (east - west)).astype(int)
    rows = np.floor((north - lat) * encoded.shape[0] / (north - south)).astype(int)
    valid = (cols >= 0) & (cols < encoded.shape[1]) & (rows >= 0) & (rows < encoded.shape[0])
    samples = np.zeros(len(lon), dtype=np.int8)
    samples[valid] = encoded[rows[valid], cols[valid]]
    return samples


def sample_elevation(grid, xy):
    rows = np.loadtxt(SOURCE_DIR / "relief.csv", delimiter=",", skiprows=2)
    xs, ys = xy(rows[:, 1], rows[:, 0])
    samples = defaultdict(list)
    for x, y, alt in zip(xs, ys, rows[:, 2]):
        cell = grid.cell_at(x, y)
        if cell >= 0 and math.isfinite(alt):
            samples[cell].append(int(alt))
    return samples


def hex_world(radius, region_shapes, raion_shapes, raion_region):
    """Sample seven points per hex: owner (region), county (raion), relief, water and land cover. A region with no
    hex of its own (Sevastopol's OCHA polygon is small for 8 km hexes) takes the hex at its representative point."""
    west, south, east, north = np.asarray(shapely.total_bounds(region_shapes)) / 1000
    xy = MapProjection((west - MARGIN) * 1000, (north + MARGIN) * 1000)
    width, height = east - west + 2 * MARGIN, north - south + 2 * MARGIN
    grid = HexGrid.covering(width, height, radius)
    cx, cy = np.asarray([grid.center(*grid.col_row(i)) for i in range(grid.size)]).T
    bearings = np.radians(np.arange(6) * 60 - 30)
    dx = np.r_[0, np.cos(bearings) * radius * 0.6]
    dy = np.r_[0, np.sin(bearings) * radius * 0.6]
    xs, ys = xy.unshift((cx[:, None] + dx).ravel(), (cy[:, None] + dy).ravel())
    lon, lat = FROM_MAP.transform(xs, ys)
    print(f"Sampling {grid.size} hexes at {radius} km…", flush=True)
    sampled_regions = classify_points(region_shapes, xs, ys)
    sampled_raions = classify_points(raion_shapes, xs, ys)
    neighbours = [project(shape(f["geometry"])) for f in features("admin_0_countries_ukr")
                  if f["properties"]["ADM0_A3"] in NEIGHBOURS]
    window = shapely.box(*BBOX)
    lakes = [project(shape(f["geometry"])) for f in features("lakes") if shape(f["geometry"]).intersects(window)]
    foreign = classify_points(neighbours, xs, ys) >= 0
    lake = classify_points(lakes, xs, ys) >= 0 if lakes else np.zeros(len(xs), bool)
    cover_samples = sample_cover(np.asarray(lon), np.asarray(lat))
    kinds = np.where(sampled_regions >= 0, sampled_regions, np.where(foreign, -2, -1))
    kinds[lake | ((cover_samples == 12) & (sampled_regions >= 0))] = -3
    elevation = sample_elevation(grid, xy)
    owners, county = [], []
    for i, points in enumerate(kinds.reshape(-1, 7)):
        land = sum(1 for k in points if k >= 0 or k == -2)
        owner = plurality([k for k in points if k >= 0 or k == -2]) if land >= 4 or points[0] >= 0 else -1
        owners.append(int(owner))
        dd = sampled_raions[i * 7:i * 7 + 7]
        valid = [int(j) for j in dd if j >= 0 and owner >= 0 and raion_region[j] == owner]
        county.append(plurality(valid) if valid else -1)
    for k, s in enumerate(region_shapes):
        if k not in owners:
            p = s.representative_point()
            cell = grid.cell_at(*(float(v) for v in xy(*FROM_MAP.transform(p.x, p.y))))
            owners[cell] = k
            county[cell] = next(j for j, r in enumerate(raion_region) if r == k and raion_shapes[j].covers(p))
            kinds[cell * 7:cell * 7 + 7] = k
            print(f"    region {k} had no hex: given hex {cell} at its representative point")
    metrics = defaultdict(list)
    pct = {k: [] for k in ("forest", "crop", "pasture", "grass", "shrub", "wetland", "developed")}
    for i, points in enumerate(kinds.reshape(-1, 7)):
        votes, owner, samples = Counter(points.tolist()), owners[i], elevation[i]
        if owner != -1:
            values = [v for v in samples if v >= -100]
            height_m = statistics.mean(values) if values else 0
            relief = classify_relief(max(height_m, 0), statistics.pstdev(values) if values else 0)
            if relief in (HILLS, MOUNTAINS) and is_valley_floor(values):
                relief -= 1
            metrics["elev"].append(round(height_m))
            metrics["elev_max"].append(max(0, max(values, default=0)))
            metrics["relief"].append(relief)
            metrics["water"].append(LAND)
        else:
            mean = statistics.mean(samples) if samples else None
            lakeish = votes[-3] > 0 and ((mean is not None and mean > 0) or votes[-3] > votes[-1]
                                         or (votes[-3] == votes[-1] and points[0] == -3))
            below = [v for v in samples if v < 0]
            metrics["elev"].append(-4000 if mean is None else round(statistics.mean(below)) if below and not lakeish
                                   else min(round(mean), 0))
            metrics["elev_max"].append(0)
            metrics["relief"].append(0)
            metrics["water"].append(LAKE if lakeish else OCEAN)
        sampled = cover_samples[i * 7:i * 7 + 7]
        cover = [int(v) for v in sampled if 0 < v < 12] if owner >= 0 else []
        group = Counter(cover)
        metrics["cover"].append(plurality(cover) if cover else 0)
        for key, amount in zip(pct, [group[2], group[7], 0, group[5], group[4], group[8], group[9]]):
            pct[key].append(round(100 * amount / len(cover)) if cover else 0)
    water = metrics["water"]
    for i in range(grid.size):
        if water[i] == OCEAN:
            near_land = any(water[j] == LAND for j in grid.neighbours(i))
            water[i] = COAST if near_land or metrics["elev"][i] > COAST_DEPTH_M else OCEAN
    rivers = []
    for f in features("rivers_lake_centerlines"):
        geom = f["geometry"]
        parts = [geom["coordinates"]] if geom["type"] == "LineString" else geom["coordinates"]
        for line in parts:
            if not any(BBOX[0] <= x <= BBOX[2] and BBOX[1] <= y <= BBOX[3] for x, y, *_ in line):
                continue
            px, py = xy(*zip(*(p[:2] for p in line)))
            for piece in clip_polyline(list(zip(px.tolist(), py.tolist())), width, height):
                rivers.append({"name": f["properties"].get("name"), "rank": f["properties"]["scalerank"],
                               "pts": [round(v, 1) for point in piece for v in point]})
    return grid, xy, width, height, owners, county, metrics, pct, rivers


def gazetteer():
    """{KATOTTG code: (English name, former name or None, lon, lat)}. The point is OCHA's gazetteer's (5 March 2024);
    the name is COD-AB v05's (valid from 1 September 2025), the naming date of the raions, so the towns the Verkhovna
    Rada renamed in 2024-2025 (Chervonohrad, now Sheptytskyi, in Sheptytskyi raion) take their current names. The
    gazetteer's name, where it differs, is the former one."""
    with zipfile.ZipFile(SOURCE_DIR / "ukr_admin_boundaries.geojson.zip") as z:
        current = {f["properties"]["adm4_pcode"]: f["properties"]["adm4_name"]
                   for f in json.loads(z.read("ukr_admin4.geojson"))["features"]}
    out = {}
    with (SOURCE_DIR / "gazetteer_adm4.csv").open(encoding="utf-8-sig", newline="") as f:
        for r in csv.DictReader(f):
            if r["Minrehion"]:
                name = current.get(r["ADM4_PCODE"]) or r["ADM4_EN"]
                out[r["Minrehion"]] = (name, None if name == r["ADM4_EN"] else r["ADM4_EN"], float(r["ADM4_RP_LON"]),
                                       float(r["ADM4_RP_LAT"]))
    return out


def capitals():
    """{region pcode: (lon, lat)} of the national and regional capitals (OCHA's capitals layer)."""
    with zipfile.ZipFile(SOURCE_DIR / "ukr_admin_boundaries.geojson.zip") as z:
        rows = json.loads(z.read("ukr_admincapitals.geojson"))["features"]
    return {f["properties"]["adm1_pcode"]: tuple(f["geometry"]["coordinates"][:2]) for f in rows
            if f["properties"]["adm_p_lvl"] in (0, 1)}


def city_sites(settlements, regions, state_rows, grid, xy, owners, occupied):
    """Cities: Kyiv and Sevastopol (regions that are cities, so their figures are the region's), then every settlement
    of CITY_MIN+ residents on 1 January 2022 (SSSU), placed at its gazetteer point. Each takes the hex at its point if
    that hex is its region's and free, else the nearest free hex of its region."""
    names = gazetteer()
    caps = capitals()
    taken, out = set(), []
    land = defaultdict(list)
    for cell, o in enumerate(owners):
        if o >= 0:
            land[o].append(cell)

    def place(region, lon, lat):
        x, y = (float(v) for v in xy(lon, lat))
        cell = grid.cell_at(x, y)
        if cell < 0 or owners[cell] != region or cell in taken:
            free = [c for c in land[region] if c not in taken] or land[region]
            cell = min(free, key=lambda c: math.dist(grid.center(*grid.col_row(c)), (x, y)))
        taken.add(cell)
        return round(x, 1), round(y, 1), int(cell)

    def city(id, name, full, code, people, lon, lat, footprint=None, since=None, **extra):
        region = regions.index(code)
        row = state_rows[region]
        x, y, cell = place(region, lon, lat)
        return dict(id=id, name=name, full=full, states=[row["abbr"]], metro=people >= METRO_MIN,
                    capital=code == "UA80", x=x, y=y, cell=cell, footprint=sorted(footprint or [cell]),
                    **{**economy.blank(), "population": people, "population_year": POP_YEAR,
                       **economy.city_fields(code, row, people, since), **extra})

    kyiv, sev = state_rows[regions.index("UA80")], state_rows[regions.index("UA85")]
    out.append(city("ua-kyiv", "Kyiv", "Kyiv, the capital, a city with the status of a region (its own published figures)",
                    "UA80",
                    kyiv["population"], *caps["UA80"], land[regions.index("UA80")],
                    growth=kyiv["growth"], growth_years=kyiv["growth_years"]))
    out.append(city("ua-sevastopol", "Sevastopol", "Sevastopol, a city with the status of a region (no SSSU figures "
                    "since 1 January 2014)", "UA85", sev["population"], *caps["UA85"],
                    land[regions.index("UA85")], population_year=sev["population_year"]))
    missing = []
    for code, ua_name, people in sorted(settlements, key=lambda s: -s[2]):
        if people < CITY_MIN:
            break
        if code not in names:
            missing.append(ua_name)
            continue
        name, former, lon, lat = names[code]
        region = economy.region_of(code)
        row = state_rows[regions.index(region)]
        since = economy.is_occupied(code, occupied)  # by KATOTTG code, never by name
        note = economy.occupied_note(since) if since else economy.estimate_note(row["name"], region)
        title = f"{name} (formerly {former})" if former else name
        out.append(city(f"ua-{code[2:14]}", name, f"{title}, {row['name']} · {note}", region, people, lon, lat,
                        since=since))
    if missing:
        raise ValueError(f"settlements with no gazetteer point: {missing}")
    return sorted(out, key=lambda c: -c["population"])


def raion_name(feature):
    """'Horlivskyi Raion', as 'Donetsk Oblast': OCHA gives the bare adjective. Kyiv and Sevastopol, regions that are
    their own raion, keep their names."""
    p = feature["properties"]
    return p["adm2_name"] if p["adm1_pcode"] in economy.CITY_REGIONS else f"{p['adm2_name']} Raion"


def controlled_population(pop_regions, settlements, occupied):
    """{region: residents of its government-controlled part} for Donetsk and Luhansk (rule 4): the oblast's 1 January
    2022 population minus its settlements that the Ministry's list gives as occupied before that day."""
    out = {}
    for code in economy.PARTIAL_ECONOMY:
        mine = [(c, n) for c, _, n in settlements if c.startswith(code)]
        if sum(n for _, n in mine) != pop_regions[code]:
            raise ValueError(f"{code}: settlements do not add up to the oblast")
        out[code] = pop_regions[code] - sum(n for c, n in mine if economy.is_occupied(c, occupied))
        print(f"    {code}: government-controlled population {out[code]:,} of {pop_regions[code]:,}")
    return out


def build(radius):
    from .malaysia_layers import read_xlsx

    regions_f = sorted(ocha(1), key=lambda f: f["properties"]["adm1_pcode"])
    raions_f = sorted(ocha(2), key=lambda f: f["properties"]["adm2_pcode"])
    regions = [f["properties"]["adm1_pcode"] for f in regions_f]
    if regions != sorted(REGIONS):
        raise ValueError(f"OCHA regions differ from the edition's table: {regions}")
    region_shapes = [project(shape(f["geometry"]).buffer(0)) for f in regions_f]
    raion_shapes = [project(shape(f["geometry"]).buffer(0)) for f in raions_f]
    raion_codes = [f["properties"]["adm2_pcode"] for f in raions_f]
    raion_region = [regions.index(f["properties"]["adm1_pcode"]) for f in raions_f]
    grid, xy, width, height, owners, county, metrics, pct, rivers = hex_world(radius, region_shapes, raion_shapes,
                                                                             raion_region)

    def inside(lons, lats):  # the region index of each point (-1 outside Ukraine): rule 1, by position
        if not len(lons):
            return np.array([], int)
        return classify_points(region_shapes, *TO_MAP.transform(np.asarray(lons), np.asarray(lats)))

    pop_regions, pop_raions, settlements = read_population_2022(read_xlsx(SOURCE_DIR / "population_2022.xlsx"))
    series, ages = read_population_series(SOURCE_DIR / "population_structure.json")
    for code, people in pop_regions.items():  # the two SSSU tables must agree on 1 January 2022
        if series[code].get(POP_YEAR) != people:
            raise ValueError(f"{code}: table 225 has {people}, the series {series[code].get(POP_YEAR)}")
    unknown = set(pop_raions) - set(raion_codes)
    if unknown:
        raise ValueError(f"SSSU raions with no OCHA raion: {sorted(unknown)}")
    econ = economy.Economy(SOURCE_DIR)
    states = [{"abbr": REGIONS[c][0], "name": REGIONS[c][1], "code": REGIONS[c][2], "pcode": c} for c in regions]
    occupied = economy.occupied_prefixes((SOURCE_DIR / "occupied_territories.html").read_text(encoding="utf-8"))
    controlled = controlled_population(pop_regions, settlements, occupied)
    state_data = [{**s, **figures(c, series[c], econ, controlled.get(c)), "ranks": {}} for s, c in zip(states, regions)]
    national = series["UA00"][POP_YEAR]
    if national != sum(pop_regions.values()):
        raise ValueError("Ukraine's population is not the sum of its 25 published regions")
    places = city_sites(settlements, regions, state_data, grid, xy, owners, occupied)
    ukraine_cityview.grow_footprints(places, grid, owners, ukraine_cityview.built_share(SOURCE_DIR, grid, xy))
    economy.add_ranks(state_data, places)
    cover_table = [{"id": 0, "key": "none", "name": "No cover sample"}] + [
        {"id": i, "key": key, "name": name, "color": color, "rule": "Dominant among Sentinel-2 land-cover samples."}
        for i, key, name, color, _, _ in COVER if i not in (1, 3, 6)]
    water_table = [dict(t, rule=rule) for t, rule in zip(WATER_TABLE, (
        "OCHA region boundaries or Natural Earth land sampled seven times per hex.",
        "Sea averaging more than 200 m deep and not beside land.",
        "Sea beside land, or averaging up to 200 m deep (the whole Sea of Azov).",
        "Inland water from Natural Earth and the land-cover map; a lake hex's depth is shown as 0 m or below.",
    ))]
    resources = ukraine_resources.resources_doc(SOURCE_DIR, grid, xy, owners, states, inside, places, pct,
                                                 NO_DATA_SINCE_2014)
    ukraine_resources.state_fields(state_data, owners, pct, metrics["cover"], resources, NO_DATA_SINCE_2014)
    write("resources", resources)
    counties = [{"geoid": c, "name": raion_name(f), "state": REGIONS[f["properties"]["adm1_pcode"]][0]}
                for c, f in zip(raion_codes, raions_f)]
    ukraine_layers.write_layers(write, SOURCE_DIR, grid, xy, owners, metrics["water"], states, county, counties, places,
                                inside)
    write("world", dict(version=2, grid=grid.to_dict(), width=round(width, 1), height=round(height, 1), margin=MARGIN,
                        owner=owners, county=county, **metrics, pct=pct, states=states, counties=counties,
                        rivers=rivers, tables={"water": water_table, "relief": RELIEF_TABLE, "cover": cover_table}))
    write("states", state_data)
    write("cities", places)
    ukraine_culture.write_culture(write, SOURCE_DIR, [s["abbr"] for s in states])
    taken = {c for p in places for c in p.get("footprint") or [p["cell"]]}
    taken |= {w["cell"] for w in json.loads((OUT / "wonders.json").read_text(encoding="utf-8"))["wonders"]}
    write("animals", ukraine_wildlife.animals_doc(SOURCE_DIR, grid, owners, metrics["water"], pct, states, taken))
    ukraine_people.write_people(write, SOURCE_DIR, states, places, inside)
    published = [r for r, c in zip(state_data, regions) if c not in NO_DATA_SINCE_2014]
    nation_row = {**econ.nation(published, national - sum(pop_regions[c] - n for c, n in controlled.items())),
                  "population": national, "growth": economy.national_growth(series),
                  "growth_years": [economy.GROWTH_START, POP_YEAR], "population_year": POP_YEAR}
    write("nation", {
        "country": "Ukraine", "year": POP_YEAR, "vintage": "SSSU estimates, 1 January 2022",
        "population_vintage": "SSSU present population, 1 January 2022 (Crimea and Sevastopol: 1 January 2014)",
        "nation": nation_row, "yields": economy.YIELDS, **econ.meta()})
    ukraine_cityview.write_city_view(write, SOURCE_DIR, grid, xy, places, state_data, nation_row,
                                     econ.meta()["industries"], resources)
    area_km2 = [s.area / 1e6 for s in raion_shapes]
    build_lenses(regions, raion_codes, raion_region, area_km2, pop_raions, state_data, ages, econ, county, owners, pct)
    write("counties", counties_table(regions, raion_codes, raion_region, raions_f, area_km2, pop_raions, econ, county,
                                     grid, xy, raion_shapes, places))
    land = sum(1 for o in owners if o >= 0)
    empty = [states[o]["abbr"] for o in range(len(states)) if o not in owners]
    print(f"Ukraine: {len(states)} regions, {len(counties)} raions, {len(places)} cities, {grid.size} hexes "
          f"({grid.cols}×{grid.rows}), {land} land hexes; regions without a hex: {empty or 'none'}")


LENS_GROUPS = [{"id": "people", "name": "People"}, {"id": "prosperity", "name": "Prosperity"},
               {"id": "land", "name": "Land"}]
RAMPS = {
    "density": ["#1b1035", "#4b2377", "#9a3b8a", "#e0645e", "#f9b24a", "#fff3a8"],
    "growth": ["#23548b", "#508db3", "#efe1ae", "#c56d38", "#a92d2a"],
    "urban": ["#121218", "#2c2c3c", "#4b4b66", "#727294", "#a3a3c2", "#e2e2f0"],
    "children": ["#1d2b3a", "#24506b", "#2f7f8f", "#5bb3a0", "#a6dcb0", "#eef8d8"],
    "older": ["#2a1b2e", "#4f2a55", "#7d3f78", "#b05f8f", "#dc96a8", "#f8dcd0"],
    "wage": ["#3a1c0b", "#7a4413", "#b8781f", "#e3b23c", "#f6e27f", "#fffbe0"],
    "unemployment": ["#03051a", "#4c1d4b", "#a11a5b", "#e83f3f", "#f69c73", "#faebdd"],
    "forest": ["#0b1f0f", "#14401c", "#1f6b2b", "#3a9443", "#7fc07a", "#d5efcd"],
    "crop": ["#141d05", "#2f4510", "#557019", "#84a02a", "#b8cf55", "#eef7b8"],
    "developed": ["#121218", "#2c2c3c", "#4b4b66", "#727294", "#a3a3c2", "#e2e2f0"],
}
NO_DATA = " Crimea and Sevastopol have no value: SSSU has published nothing for them since 2014."


def build_lenses(regions, raion_codes, raion_region, area_km2, pop_raions, state_data, ages, econ, county, owners, pct):
    """The lenses: by raion where SSSU publishes by raion (density, urban share, wage), else by oblast (growth, ages,
    unemployment), and land cover by hex. Each description says which."""
    def by_raion(values):
        return [values[k] if k >= 0 else None for k in county]

    def by_region(values):
        return [values[o] if o >= 0 else None for o in owners]

    def lens(id, name, icon, emoji, unit, fmt, higher, description, values, source, group="people", scale="linear",
             domain=None):
        return {"id": id, "group": group, "name": name, "icon": icon, "emoji": emoji, "unit": unit, "format": fmt,
                "scale": scale, "higher_is": higher, "ramp": RAMPS[id if id in RAMPS else "developed"],
                "source": source, "description": description,  # the percentile note is in almanac.lenses_intro
                "domain": domain or percentile_domain(values, scale == "log"), "values": values}

    raion_pop = [pop_raions.get(c, {}).get("total") for c in raion_codes]
    wages = [econ.wages.get(c) if c[:4] not in economy.CITY_REGIONS else econ.wages.get(c[:4]) for c in raion_codes]
    for i, c in enumerate(raion_codes):  # rule 3, and no figure a region's own row does not carry
        if c[:4] in NO_DATA_SINCE_2014:
            raion_pop[i] = wages[i] = None
    region_ages = [ages.get(c) if c not in NO_DATA_SINCE_2014 else None for c in regions]
    lenses = [
        lens("density", "Population", "l-people", "👥", "people / km²", "int", "neutral",
             "Residents on 1 January 2022 (SSSU estimate of the present population) per km² of the raion that covers "
             "most of the hex, measured on the OCHA raion boundary. By raion." + NO_DATA,
             by_raion([round(p / a, 1) if p else None for p, a in zip(raion_pop, area_km2)]), "sssu_population_2022",
             scale="log"),
        lens("growth", "Population change", "l-growth", "📈", "%", "pct", "neutral",
             f"Population change from 1 January {economy.GROWTH_START} to 1 January 2022 (SSSU present population) in "
             "the oblast that covers most of the hex. By oblast: the 2020 raion reform left no raion series that far "
             "back." + NO_DATA, by_region([r["growth"] for r in state_data]), "sssu_population_series"),
        lens("urban", "Urban share", "l-developed", "🏙️", "share of residents", "pct", "neutral",
             "Urban residents ÷ all residents of the raion that covers most of the hex, 1 January 2022 (SSSU). By "
             "raion; Kyiv is all urban." + NO_DATA,
             by_raion([pop_raions[c]["urban"] / pop_raions[c]["total"] if raion_pop[i] and "urban" in pop_raions[c]
                       else None for i, c in enumerate(raion_codes)]), "sssu_population_2022", domain=[0, 1]),
        lens("children", "Children (0-14)", "l-people", "🧒", "share of residents", "pct", "neutral",
             "Residents aged 0-14 ÷ all residents of the oblast that covers most of the hex (SSSU permanent population, "
             "1 January 2022, single years of age). By oblast." + NO_DATA,
             by_region([a and round(a["children"], 4) for a in region_ages]), "sssu_population_series"),
        lens("older", "Older people (65+)", "l-people", "🧓", "share of residents", "pct", "neutral",
             "Residents aged 65 and over ÷ all residents of the oblast that covers most of the hex (SSSU permanent "
             "population, 1 January 2022). By oblast." + NO_DATA,
             by_region([a and round(a["older"], 4) for a in region_ages]), "sssu_population_series"),
        lens("wage", "Average wage", "l-income", "💵", "average monthly wage of employees, UAH", "usd", "good",
             "Average monthly wage of employees in 2021 in the raion that covers most of the hex (SSSU Enterprise "
             "Labour Survey: legal entities with 10 or more employees). By raion. SSSU publishes no 2021 raion wage "
             "for Kyiv and Kirovohrad oblasts, nor for the raions of Donetsk and Luhansk oblasts outside government "
             "control: they are blank." + NO_DATA,
             by_raion([None if w is None else round(w) for w in wages]), "sssu_enterprise_labour", group="prosperity"),
        lens("unemployment", "Unemployment", "l-poverty", "📉", "unemployed ÷ labour force, ages 15-70", "pct", "bad",
             "ILO unemployment rate of residents aged 15-70 in 2021 (SSSU Labour Force Survey) in the oblast that covers "
             "most of the hex. By oblast. Donetsk and Luhansk cover the government-controlled parts only." + NO_DATA,
             by_region([r["unemployment"] for r in state_data]), "sssu_lfs", group="prosperity"),
    ]
    for id, key, name, icon, emoji, text in (
            ("forest", "forest", "Forest", "l-forest", "🌲", "trees"),
            ("farmland", "crop", "Cropland", "l-farmland", "🚜", "cropland"),
            ("developed", "developed", "Built-up", "l-developed", "🏘️", "built-up land")):
        values = [round(pct[key][i] / 100, 3) if owners[i] >= 0 else None for i in range(len(owners))]
        lenses.append({"id": id, "group": "land", "name": name, "icon": icon, "emoji": emoji, "unit": "share of land",
                       "format": "pct", "scale": "linear", "higher_is": "neutral", "ramp": RAMPS[key],
                       "source": "esri_cover", "domain": [0, 1], "values": values,
                       "description": f"Share of the hex's land samples in {text} (Sentinel-2 10 m land cover, latest "
                                      "annual map, 7 samples per hex). By hex; drawn in Crimea too, as terrain."})
    write("lenses", {"vintage": "SSSU, 1 January 2022 and 2021; Sentinel-2 land cover", "groups": LENS_GROUPS,
                     "lenses": lenses})


def counties_table(regions, raion_codes, raion_region, raions_f, area_km2, pop_raions, econ, county, grid, xy,
                   raion_shapes, places):
    """counties.json: one row per raion, in world.json `counties` order, column-oriented (DATA_CONTRACTS.md)."""
    mine = defaultdict(list)
    for cell, k in enumerate(county):
        if k >= 0:
            mine[k].append(cell)
    city_of = {"UA8000": "ua-kyiv", "UA8500": "ua-sevastopol"}  # the two regions that are cities
    fields = [
        ("geoid", "Raion code", "text", None, "neutral", "ocha_boundaries", "OCHA COD-AB code (KATOTTG-based)."),
        ("name", "Raion", "text", None, "neutral", "ocha_boundaries", "Raion name (OCHA, English)."),
        ("state", "Oblast", "text", None, "neutral", "ocha_boundaries", "Oblast or city with the status of a region."),
        ("population", "Population", "int", "people", "neutral", "sssu_population_2022",
         "Present population, 1 January 2022 (SSSU). Null in Crimea and Sevastopol."),
        ("land_km2", "Area", "km2", "km²", "neutral", "ocha_boundaries", "Area of the OCHA raion boundary."),
        ("density", "Density", "float", "people / km²", "neutral", "sssu_population_2022", "Residents ÷ area."),
        ("urban", "Urban share", "pct", "share of residents", "neutral", "sssu_population_2022",
         "Urban residents ÷ all residents, 1 January 2022."),
        ("wage", "Average wage", "usd", "average monthly wage of employees, UAH", "good", "sssu_enterprise_labour",
         "2021; legal entities with 10 or more employees; null where SSSU publishes none."),
        ("cbsa", "City", "text", None, "neutral", "sssu_population_2022", "cities.json id of the city that is this raion."),
        ("cell", "Hex", "int", None, "neutral", "ocha_boundaries", "A land hex of the raion, nearest its centre."),
    ]
    rows = []
    for i, (c, f) in enumerate(zip(raion_codes, raions_f)):
        p = None if c[:4] in NO_DATA_SINCE_2014 else pop_raions.get(c)
        cell = None
        if mine[i]:
            pt = raion_shapes[i].representative_point()
            x, y = (float(v) for v in xy(*FROM_MAP.transform(pt.x, pt.y)))
            cell = min(mine[i], key=lambda k: math.dist(grid.center(*grid.col_row(k)), (x, y)))
        wage = None if c[:4] in NO_DATA_SINCE_2014 else econ.wages.get(c if c[:4] not in economy.CITY_REGIONS else c[:4])
        rows.append([c, raion_name(f), REGIONS[c[:4]][0], p and p["total"], round(area_km2[i], 1),
                     p and round(p["total"] / area_km2[i], 1),
                     round(p["urban"] / p["total"], 4) if p and "urban" in p else None,
                     None if wage is None else round(wage), city_of.get(c), cell])
    return {"vintage": "SSSU, 1 January 2022; Enterprise Labour Survey 2021",
            "fields": [{"key": k, "label": label, "format": fmt, "unit": unit, "higher_is": hi, "source": src,
                        "description": desc} for k, label, fmt, unit, hi, src, desc in fields],
            "columns": [f[0] for f in fields], "rows": rows}


def write(name, data):
    atomic_write_text(OUT / f"{name}.json", json.dumps(data, ensure_ascii=False, separators=(",", ":"), allow_nan=False))


def download_inputs(force):
    ukraine_cityview.fetch_buildings(SOURCE_ID, force)  # a query, not a download: cached like one
    ukraine_wildlife.fetch(force)  # GBIF and the Ramsar service, with their own client name
    ukraine_people.fetch_inputs(force)  # Wikidata queries, sent with the project's User-Agent
    for _, files in INPUTS.values():
        for name, url in files.items():
            if name == ukraine_cityview.BUILDINGS_FILE or name in ukraine_wildlife.FILES:
                continue
            download(SOURCE_ID, url, name, force=force, timeout=900,
                     expect_binary=name.endswith((".png", ".json", ".csv", ".zip", ".xlsx", ".shp", ".dbf", ".pbf")))


def record_provenance():
    """The Almanac catalog (sources.json) from the download log, as pipeline/malaysia.py does."""
    catalog, manifest, changed = [], read_manifest(SOURCE_ID), False
    for info, files in INPUTS.values():
        provenance = []
        for name, url in files.items():
            entry = manifest.get(name)
            if not entry or entry.get("url") != url:
                path = SOURCE_DIR / name
                entry = manifest[name] = {
                    "url": url, "sha256": hashlib.sha256(path.read_bytes()).hexdigest(), "bytes": path.stat().st_size,
                    "retrieved": datetime.fromtimestamp(path.stat().st_mtime, UTC).isoformat(timespec="seconds")}
                changed = True
            provenance.append({"file": name, "url": entry["url"], "retrieved": entry["retrieved"],
                               "sha256": entry["sha256"], "bytes": entry["bytes"]})
        catalog.append(dict(info, files=provenance,
                            vintage=info["vintage"].format(retrieved=ukraine_layers.retrieved_on(provenance[0]["retrieved"]))
                            if provenance else info["vintage"]))
    if changed:
        atomic_write_text(manifest_path(SOURCE_ID), json.dumps(manifest, indent=2, sort_keys=True))
    return catalog


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--force", action="store_true", help="Refresh the cached publisher files")
    parser.add_argument("--radius", type=float, default=RADIUS, help="Hex radius in km")
    parser.add_argument("--download-only", action="store_true", help="Fetch the inputs and stop")
    args = parser.parse_args()
    OUT.mkdir(parents=True, exist_ok=True)
    download_inputs(args.force)
    if args.download_only:
        return
    build(args.radius)
    write("sources", record_provenance())
    build_world_outlines.apply_point_of_view(SOURCE_DIR / "admin_0_countries_ukr.json")  # the world map too (rule 1)


if __name__ == "__main__":
    main()
