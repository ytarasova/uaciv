"""City View data for the Ukraine edition: city extents (cities.json `footprint`), districts.json and citizens.json.

* Extents: Overture's buildings (OpenStreetMap and Microsoft footprints, ODbL) summed on a 0.01° grid by a DuckDB
  query on the release's bounding-box columns (never the geometry), cached as a pipeline input. A hex's built-up share
  is the buildings' box area over the hex's area. Each city, largest first, grows from its own hex onto touching land
  hexes of Ukraine whose built-up share is at least BUILT_MIN, densest first, within REACH rings of its hex, never onto
  a hex another city holds, and to at most one hex per PER_HEX residents (so towns stay one hex).
* districts.json: OpenStreetMap land use (Geofabrik's extract of 1 January 2022) inside each footprint, by area, as
  the engine's districts. Each stands on the footprint hex holding most of its kind of land (`cell`). The job figures
  are the city's employees in the matching industries, which are its oblast's by population share (Kyiv's own).
* citizens.json: ages from UNFPA's 2022 file for its 30 cities, Kyiv's own (SSSU, a region) and the oblast's mix
  elsewhere; education by oblast (SSSU Labour Force Survey 2021, ages 15-70); occupation Ukraine's urban mix (LFS).

The owner's rules (docs/UKRAINE.md): Sevastopol and the cities occupied since 2014 have no district or citizen row
(their only figure is the population); UNFPA's Crimea and Sevastopol projections are never read; a figure that is not
published is left out, never zero.
"""

from __future__ import annotations

import csv
import hashlib
import heapq
import io
import math
from collections import defaultdict

from .core.fetch import _download_with
from .ukraine_economy import CITY_REGIONS, PARTIAL_ECONOMY, REGIONS, sdmx

OVERTURE_RELEASE = "2026-11-18.0"
OVERTURE_URL = f"s3://overturemaps-us-west-2/release/{OVERTURE_RELEASE}/theme=buildings/type=building/*"
BUILDINGS_FILE = "overture_buildings_grid.csv"
BUILDINGS_BBOX = (22.1, 44.3, 40.3, 52.4)  # Ukraine's lon/lat window; neighbours' slivers drop out on the hex grid
BUILDINGS_QUERY = f"""
SELECT round((bbox.xmin + bbox.xmax) / 2, 2) AS lon, round((bbox.ymin + bbox.ymax) / 2, 2) AS lat, count(*) AS n,
       sum((bbox.xmax - bbox.xmin) * (bbox.ymax - bbox.ymin)) AS deg2
FROM read_parquet('{OVERTURE_URL}')
WHERE bbox.xmin BETWEEN {BUILDINGS_BBOX[0]} AND {BUILDINGS_BBOX[2]}
  AND bbox.ymin BETWEEN {BUILDINGS_BBOX[1]} AND {BUILDINGS_BBOX[3]}
GROUP BY 1, 2 ORDER BY 2, 1
"""
BUILT_MIN = 0.02  # a hex joins a city when buildings cover at least 2% of it (the rural median is 0.5%)
REACH = 2  # rings of hexes around the city's own
PER_HEX = 100_000  # residents per hex at most: a town of 40,000 cannot fill two 166 km² hexes

UNFPA_FILE = "unfpa_population_2022.xlsx"
UNFPA_URL = ("https://data.humdata.org/dataset/3a1dda7a-f4a5-4e69-9d48-f8149c002068/resource/"
             "ab307012-08ff-42c6-b794-3b9c5c0594a1/download/ukr_admpop_2022.xlsx")
LFS_YEAR = 2021


def register_sources(source):
    """Add this module's inputs to pipeline.ukraine's source table (`source` is its `source()` function). The
    OpenStreetMap extract is the one the roads read (ukraine_layers): one download, one manifest entry."""
    from .ukraine_layers import OSM_CREDIT, OSM_FILE, OSM_URL

    source("overture_buildings", "Overture Maps: buildings", "Overture Maps Foundation, from OpenStreetMap contributors "
           "and Microsoft", "https://docs.overturemaps.org/guides/buildings/", "ODbL", f"Release {OVERTURE_RELEASE}",
           ["City extents"],
           "Building footprints from OpenStreetMap and Microsoft's machine-traced footprints, counted on a grid of "
           "0.01° by the area of their bounding boxes. A hex joins its city where buildings cover at least 2% of it. "
           "Some Microsoft footprints were traced after 2022.", {BUILDINGS_FILE: OVERTURE_URL})
    source("osm_landuse", "OpenStreetMap land use: Ukraine on 1 January 2022", "OpenStreetMap contributors, via Geofabrik",
           "https://www.openstreetmap.org/copyright", "ODbL", "Snapshot of 1 January 2022",
           ["City districts and their positions"],
           f"City districts: {OSM_CREDIT}. Land mapped as industrial, commercial or retail, universities and colleges, "
           "stadiums, ports and airports, by area, inside each city, from the same extract as the roads. Military "
           "land is never read.", {OSM_FILE: OSM_URL})
    source("unfpa_population", "Ukraine: subnational population statistics (COD-PS), 2022", "UNFPA",
           "https://data.humdata.org/dataset/cod-ps-ukr", "CC BY (Creative Commons Attribution International)",
           "1 January 2022", ["Ages of the 30 largest cities other than Kyiv"],
           "Residents by sex and five-year age group of the 30 cities of more than 100,000 residents that UNFPA lists, "
           "from SSSU's post-censal projections. Its rows for Crimea and Sevastopol are not used.",
           {UNFPA_FILE: UNFPA_URL})


# ------------------------------------------------------------------------------------------------ extents
def fetch_buildings(source_id, force=False):
    """Run the bounding-box query once (about 4 minutes) and cache its 0.01° grid as a pipeline input, with its own
    manifest entry (core.fetch), so later builds and --offline runs read the file."""

    def attempt(tmp):
        import duckdb

        con = duckdb.connect()
        con.execute("INSTALL httpfs; LOAD httpfs; SET s3_region='us-west-2';")
        out = io.StringIO()
        w = csv.writer(out, lineterminator="\n")
        w.writerow(["lon", "lat", "n", "deg2"])
        for lon, lat, n, deg2 in con.execute(BUILDINGS_QUERY).fetchall():
            w.writerow([f"{lon:.2f}", f"{lat:.2f}", n, f"{deg2:.9g}"])
        data = out.getvalue().encode()
        tmp.write_bytes(data)
        return hashlib.sha256(data).hexdigest(), len(data)

    return _download_with(source_id, OVERTURE_URL, BUILDINGS_FILE, attempt, force=force,
                          note=" (DuckDB bounding-box query, about 4 minutes)")


def hex_km2(grid):
    return 3 * math.sqrt(3) / 2 * grid.radius ** 2


def built_share(source_dir, grid, xy):
    """Per hex: the share of its area under buildings (their bounding boxes), from the cached Overture grid."""
    import numpy as np

    rows = np.loadtxt(source_dir / BUILDINGS_FILE, delimiter=",", skiprows=1)
    lon, lat, deg2 = rows[:, 0], rows[:, 1], rows[:, 3]
    km2 = deg2 * 111.32 ** 2 * np.cos(np.radians(lat))
    xs, ys = xy(lon, lat)
    share = [0.0] * grid.size
    for x, y, a in zip(xs.tolist(), ys.tolist(), km2.tolist()):
        cell = grid.cell_at(x, y)
        if cell >= 0:
            share[cell] += a
    area = hex_km2(grid)
    return [round(s / area, 5) for s in share]


def grow_footprints(places, grid, owners, share):
    """Each city's `footprint` (largest first, so `places` in population order): its current footprint (its own hex;
    Kyiv's and Sevastopol's region) plus touching land hexes (owner >= 0) with a built-up share of at least BUILT_MIN,
    densest first, within REACH rings, never one another city holds, up to one hex per PER_HEX residents."""
    taken = {k for c in places for k in c["footprint"]}
    reach = REACH * math.sqrt(3) * grid.radius + 1e-6
    for c in places:
        mine = set(c["footprint"])
        cap = max(len(mine), int(c["population"] / PER_HEX + 0.5))
        home = grid.center(*grid.col_row(c["cell"]))
        heap = []

        def push(k):
            for n in grid.neighbours(k):
                if (n not in taken and owners[n] >= 0 and share[n] >= BUILT_MIN
                        and math.dist(grid.center(*grid.col_row(n)), home) <= reach):
                    heapq.heappush(heap, (-share[n], n))

        for k in sorted(mine):
            push(k)
        while heap and len(mine) < cap:
            _, n = heapq.heappop(heap)
            if n in taken:
                continue
            mine.add(n)
            taken.add(n)
            push(n)
        c["footprint"] = sorted(mine)


# ------------------------------------------------------------------------------------------------ districts
# OpenStreetMap tags -> the engine's district (DATA_CONTRACTS.md, districts.json ids), first match wins. Military land
# and military airfields are never read (martial-law guidance; docs/UKRAINE.md).
LANDUSE = [
    ("aerodrome", [("aeroway", "aerodrome")]),  # with an IATA or ICAO code
    ("harbor", [("industrial", "port"), ("landuse", "port"), ("landuse", "harbour"), ("harbour", "yes")]),
    ("campus", [("amenity", "university"), ("amenity", "college")]),
    ("entertainment_complex", [("leisure", "stadium")]),
    ("industrial_zone", [("landuse", "industrial")]),
    ("commercial_hub", [("landuse", "commercial"), ("landuse", "retail")]),
]
# District -> (cities.json `jobs` keys whose employees it shows, description, city-type nickname). Ports and airfields
# have no jobs: SSSU publishes transport as a whole.
DISTRICTS = {
    "campus": (["education", "professional", "information"], "Universities and colleges. Jobs: education, "
               "professional and scientific work, information and communication.", "University city"),
    "commercial_hub": (["retail", "finance", "real_estate"], "Land for shops and offices. Jobs: trade, finance and "
                       "insurance, real estate.", "Market town"),
    "industrial_zone": (["mining", "manufacturing"], "Factories, works and depots. Jobs: mining and manufacturing.",
                        "Factory town"),
    "harbor": ([], "Port land. SSSU publishes no port employees, so it has no job figure.", "Port city"),
    "entertainment_complex": (["arts"], "Stadiums. Jobs: arts, sport and recreation.", "Sports city"),
    "aerodrome": ([], "Airports with an IATA or ICAO code (military ones are left out). SSSU publishes no airport employees.",
                  "Air hub"),
}
MIN_AREA_KM2 = 0.1  # 10 hectares
MAX_PER_CITY = 5
BADGE_RATIO = 2.0
DISTRICT_RULE = (
    "Each district is a kind of land OpenStreetMap mapped inside the city on 1 January 2022 (industry, shops and "
    f"offices, universities and colleges, stadiums, ports, airports) once it covers {MIN_AREA_KM2 * 100:g} hectares, "
    f"shown on or near the hex holding most of it (one district per hex), up to {MAX_PER_CITY} per city, largest "
    f"first, and the city type is the one whose share of the city's land is at least {BADGE_RATIO:g} times its share in all the map's cities. Jobs are the "
    "city's 2021 employees in the matching industries, estimated from its oblast's figures by population share (Kyiv's "
    "are its own); ports and airports have none, as SSSU publishes no such split."
)


def land_class(tags):
    """The district a tagged area stands for, or None (military land never counts)."""
    if "military" in tags or tags.get("landuse") == "military":
        return None
    if tags.get("aeroway") == "aerodrome" and not ("iata" in tags or "icao" in tags):
        return None  # an airstrip with no airport code (crop-spraying and club fields) is no Aerodrome
    for district, pairs in LANDUSE:
        if any(tags.get(k) == v for k, v in pairs):
            return district
    return None


def read_landuse(path):
    """[(district, shapely geometry in lon/lat)] of every OSM area (closed way or multipolygon) that land_class()
    maps to a district."""
    import osmium
    import shapely

    pairs = [p for _, ps in LANDUSE for p in ps]
    wkb = osmium.geom.WKBFactory()
    out = []
    for o in osmium.FileProcessor(str(path)).with_areas(osmium.filter.TagFilter(*pairs)).with_filter(
            osmium.filter.TagFilter(*pairs)):
        if not o.is_area():
            continue
        district = land_class({t.k: t.v for t in o.tags})
        if district is None:
            continue
        try:
            out.append((district, shapely.from_wkb(wkb.create_multipolygon(o))))
        except RuntimeError:  # a ring osmium cannot close
            continue
    return out


def hex_polygon(grid, cell):
    import shapely

    x, y = grid.center(*grid.col_row(cell))
    r = grid.radius
    return shapely.Polygon([(x + r * math.cos(math.radians(60 * k - 30)), y + r * math.sin(math.radians(60 * k - 30)))
                            for k in range(6)])


def landuse_by_cell(landuse, xy, grid, cells):
    """{cell: {district: km²}} of the land-use areas inside the given hexes (overlaps within a district counted
    once)."""
    import numpy as np
    import shapely

    cells = sorted(cells)
    hexes = np.array([hex_polygon(grid, c) for c in cells])
    geoms = shapely.make_valid(np.array([g for _, g in landuse]))
    geoms = shapely.transform(geoms, lambda p: np.column_stack(xy(p[:, 0], p[:, 1])))
    kinds = [d for d, _ in landuse]
    gi, hi = shapely.STRtree(hexes).query(geoms, predicate="intersects")
    pieces = shapely.intersection(geoms[gi], hexes[hi])
    groups = defaultdict(list)
    for g, h, piece in zip(gi.tolist(), hi.tolist(), pieces):
        groups[(cells[h], kinds[g])].append(piece)
    out = defaultdict(dict)
    for (cell, kind), parts in sorted(groups.items()):
        area = float(shapely.area(shapely.union_all(parts)))
        if area > 0:
            out[cell][kind] = area
    return out


def district_catalog():
    from .build.districts import BY_ID, IDS

    out = []
    for id in IDS:
        if id not in DISTRICTS:
            continue
        d, (jobs, description, nickname) = BY_ID[id], DISTRICTS[id]
        out.append({"id": id, "name": d["name"], "icon": d["icon"], "color": d["color"], "naics": jobs, "own": [],
                    "sub": {}, "badge": {"id": d["badge"]["id"], "label": nickname, "labels": {}},
                    "description": description, "caveat": None})
    return out


FIRST = ("aerodrome", "harbor")  # placed first: an airport or a port is where it is


def place_districts(found, city, grid, blocked):
    """Each district's `cell`, one district per hex, as a strategy game's district tiles. A footprint hex is free
    unless it is the city's own (its banner), holds a resource site (`blocked`) or another district. Aerodrome and
    Harbor come first, then the rest largest first; each takes its `land_cell` (the hex with most of its land) when
    free, else the free hex nearest it (ties: nearest the city), and only when none is left the city's own hex (the
    City View draws those in a row inside it)."""
    free = {k for k in city["footprint"] if k != city["cell"] and k not in blocked}
    centre = {k: grid.center(*grid.col_row(k)) for k in city["footprint"]}
    for d in sorted(found, key=lambda d: d["id"] not in FIRST):
        want = centre[d["land_cell"]]
        if d["land_cell"] in free:
            d["cell"] = d["land_cell"]
        elif free:
            d["cell"] = min(free, key=lambda k: (math.dist(centre[k], want), math.dist(centre[k], centre[city["cell"]]),
                                                 k))
        else:
            d["cell"] = city["cell"]
        free.discard(d["cell"])


def districts_doc(places, land, grid, nation, industries, blocked=frozenset()):
    """districts.json: the land-use districts of every city with figures (Sevastopol and the cities occupied since
    2014 are null, rule 3 and 4), each on a hex of its own (place_districts), on or near where its land is."""
    cat = district_catalog()
    by_id = {d["id"]: d for d in cat}
    hex_area = hex_km2(grid)
    areas = {}
    for c in places:
        if c.get("employed") is None:
            continue
        per = defaultdict(float)
        best = {}
        for cell in c["footprint"]:
            for kind, a in land.get(cell, {}).items():
                per[kind] += a
                if a > best.get(kind, (0, None))[0]:
                    best[kind] = (a, cell)
        areas[c["id"]] = (per, best)
    total_land = sum(len(c["footprint"]) for c in places if c["id"] in areas) * hex_area
    national = {k: sum(per.get(k, 0) for per, _ in areas.values()) / total_land for k in DISTRICTS}
    cities = {}
    for c in places:
        if c["id"] not in areas:
            cities[c["id"]] = None
            continue
        per, best = areas[c["id"]]
        land_km2 = len(c["footprint"]) * hex_area
        found = []
        for kind in sorted(per, key=lambda k: (-per[k], k)):
            if per[kind] < MIN_AREA_KM2:
                continue
            jobs = by_id[kind]["naics"]
            emp = sum(c["jobs"][k] for k in jobs) if jobs else None
            found.append({"id": kind, "cell": None, "land_cell": best[kind][1], "area_km2": round(per[kind], 2),
                          "area_share": round(per[kind] / land_km2, 4),
                          "ratio": round(per[kind] / land_km2 / national[kind], 2),
                          "emp": emp, "share": None if emp is None else round(emp / c["employed"], 4),
                          "lq": None, "avg_pay": None, "strength": None, "sub": None, "sub_lq": None, "sub_emp": None,
                          "sub_lower_bound": None, "via": "landuse", "suppressed": 0, "lower_bound": False})
        found = found[:MAX_PER_CITY]
        place_districts(found, c, grid, blocked)
        top = max((d for d in found if d["ratio"] >= BADGE_RATIO), key=lambda d: (d["ratio"], d["area_km2"]),
                  default=None)
        badge = None
        if top:
            d = by_id[top["id"]]
            badge = {"id": d["badge"]["id"], "label": d["badge"]["label"], "district": d["id"], "basis": "landuse",
                     "text": f"{d['name']}: {top['ratio']:.1f}× its share of the land of the map's cities"}
        cities[c["id"]] = {"emp": c["employed"], "avg_pay": None, "counties": None, "top": [], "districts": found,
                           "badge": badge}
    return {
        "version": 1, "vintage": "OpenStreetMap land use, 1 January 2022; jobs estimated from SSSU's 2021 oblast "
                                 "figures", "year": 2021,
        "sources": ["osm_landuse", "overture_buildings", "sssu_enterprise_labour"],
        "rule": {"min_area_km2": MIN_AREA_KM2, "max_per_city": MAX_PER_CITY, "badge_ratio": BADGE_RATIO,
                 "harbor_needs_water": False, "positions": "real", "military_encampments": False, "estimated": True,
                 "text": DISTRICT_RULE, "county_note": "Raions get no districts in the Ukrainian edition."},
        "catalog": cat,
        "industries": {k: {"title": label} for k, label in industries.items()},
        "national": {"emp": nation["employed"], "avg_pay": None,
                     "land_share": {k: round(v, 5) for k, v in national.items()}},
        "cities": cities, "counties": {},
    }


# ------------------------------------------------------------------------------------------------ citizens
FIVE = [f"{a}-{a + 4}" for a in range(0, 80, 5)] + ["80-84"]  # 80-84 holds everyone 80 and over (UNFPA's 80Plus)
EDUCATION = {  # SSSU LFS EDUC_LEVEL -> the City View's education key
    "PRIMARY": "less_than_hs", "SECONDARY": "high_school", "VOCATIONAL": "some_college",
    "INCOMPLETE_HIGHER": "some_college", "BASIC_HIGHER": "bachelors", "HIGHER": "graduate"}
OCCUPATIONS = {  # SSSU LFS OCCUP_GROUP (ISCO-08 major groups 1-9) -> the City View's workforce key
    "OFFICIAL_MANAG": "executive", "PROFESSIONAL": "scholar", "EXPERT": "engineer",
    "CLERICAL_SUPPORT_WORKERS": "clerk", "SALES_WORKERS": "service", "AGR_FOR_FISH_WORKER": "farmer",
    "SKILLED_WORKER": "builder", "MACHINE_OPERATOR": "maker", "ELEMENTARY_OCCUPATION": "laborer"}


def _g(key, label, icon, lines):
    return {"key": key, "label": label, "icon": icon, "lines": lines}


GROUPS = {
    "workforce": [
        _g("executive", "Managers", "c-executive", "ISCO 1"),
        _g("scholar", "Professionals", "c-scholar", "ISCO 2"),
        _g("engineer", "Technicians and associate professionals", "c-engineer", "ISCO 3"),
        _g("clerk", "Clerical support workers", "c-clerk", "ISCO 4"),
        _g("service", "Service and sales workers", "c-service", "ISCO 5"),
        _g("farmer", "Skilled farm, forestry and fishery workers", "c-farmer", "ISCO 6"),
        _g("builder", "Craft and related trades workers", "c-builder", "ISCO 7"),
        _g("maker", "Plant and machine operators and assemblers", "c-maker", "ISCO 8"),
        _g("laborer", "Elementary occupations", "c-laborer", "ISCO 9"),
    ],
    "age": [
        _g("child", "Children (0-14)", "c-child", "ages 0 to 14"),
        _g("young", "Young adults (15-34)", "c-young", "ages 15 to 34"),
        _g("midlife", "Middle-aged (35-64)", "c-midlife", "ages 35 to 64"),
        _g("elder", "Elders (65+)", "c-elder", "ages 65 and over"),
    ],
    "education": [
        _g("less_than_hs", "Basic secondary, primary or none", "c-edu0", "LFS: primary or basic secondary"),
        _g("high_school", "Complete general secondary", "c-edu1", "LFS: complete general secondary"),
        _g("some_college", "Vocational, or junior specialist (incomplete higher)", "c-edu2",
           "LFS: vocational; incomplete higher"),
        _g("bachelors", "Bachelor's (basic higher)", "c-edu3", "LFS: basic higher"),
        _g("graduate", "Specialist or master's (complete higher)", "c-edu4", "LFS: complete higher"),
    ],
}
ROWS = {
    "workforce": "Employed residents aged 15-70 by occupation: Ukraine's urban mix (Labour Force Survey 2021)",
    "age": "Residents by age, 1 January 2022: the city's own where published, else its oblast's mix",
    "education": "Residents aged 15-70 by highest education: the oblast's mix (Labour Force Survey 2021)",
}
ROW_LABELS = {
    "workforce": {"sub": "by occupation, Ukraine's urban mix", "noun": ["employed resident", "employed residents"]},
    "education": {"sub": "residents 15-70, oblast mix", "noun": ["resident aged 15-70", "residents aged 15-70"]},
}
FIGURES = {"workforce": 20, "age": 10, "education": 10}
CITIZEN_RULE = (
    "Ages are the city's own on 1 January 2022 for the 30 cities in UNFPA's file and for Kyiv, and the oblast's mix "
    "elsewhere; education is the oblast's (Labour Force Survey 2021, ages 15-70) and occupation Ukraine's urban mix, "
    "so only ages are compared with the nation. Figures are rounded so each row adds up, and how people get to work "
    "and where they were born are not published for cities."
)


def read_unfpa(source_dir):
    """{KATOTTG code: {five-year band: residents}} of UNFPA's 30 cities (1 January 2022). Their COD p-codes are joined
    to KATOTTG through OCHA's gazetteer. The file's region sheets (Crimea and Sevastopol among them) are not read."""
    from .malaysia_layers import read_xlsx

    with (source_dir / "gazetteer_adm4.csv").open(encoding="utf-8-sig", newline="") as f:
        katottg = {r["ADM4_PCODE"]: r["Minrehion"] for r in csv.DictReader(f) if r["Minrehion"]}
    rows = read_xlsx(source_dir / UNFPA_FILE)["ukr_admpop_100k_cities_2022"]
    head = rows[0]
    col = {v: k for k, v in head.items()}
    out = {}
    for r in rows[1:]:
        pcode = r.get(col["ADM4_PCODE"])
        if not pcode:
            continue
        if pcode[:4] in ("UA01", "UA85"):  # rule 3: no figure for Crimea or Sevastopol after 2014
            continue
        bands = {}
        for band in FIVE:
            lo, hi = band.split("-")
            name = "T_80Plus" if lo == "80" else f"T_{int(lo):02d}_{int(hi):02d}"
            bands[band] = float(r[col[name]])
        out[katottg[pcode]] = bands
    if len(out) != 30:
        raise ValueError(f"UNFPA's city sheet has {len(out)} cities, not 30")
    return out


def read_region_ages(source_dir):
    """{region: {five-year band: residents}} from SSSU's permanent population by single year of age, 1 January 2022
    (the same series as the age lenses): years 0-79, and 80+ as the total less those."""
    from .ukraine_economy import POP_YEAR, region_of

    years, totals = defaultdict(dict), {}
    want = {"INDICATOR": "PNMI_02", "GENDER": "_T", "TERRAIN_TYPE": "_T", "FREQ": "A"}
    for dims, period, v in sdmx(source_dir / "population_structure.json", want):
        if period != str(POP_YEAR) or v is None:
            continue
        age, region = dims["AGE"], region_of(dims["REGION"])
        if age == "_T":
            totals[region] = v
        elif len(age) == 4 and age[0] == "Y" and age[1:].isdigit():
            years[region][int(age[1:])] = v
    out = {}
    for region, by_year in years.items():
        if region in ("UA01", "UA85") or len(by_year) != 80:
            continue
        bands = {b: sum(by_year[a] for a in range(int(b.split("-")[0]), int(b.split("-")[0]) + 5)) for b in FIVE[:-1]}
        bands["80-84"] = totals[region] - sum(by_year.values())
        out[region] = bands
    return out


def read_lfs(source_dir):
    """({region: {education key: people aged 15-70}}, {region: employed 15-70}, {terrain: {occupation key: employed}})
    from SSSU's Labour Force Survey, LFS_YEAR. The population by education is the labour force plus the people
    outside it."""
    from .ukraine_economy import region_of

    path = source_dir / "lfs_annual.json"
    base = {"AGE_GROUP": "Y15_70", "GENDER": "_T", "UNITS_OF_MEASURE": "1760"}
    education = defaultdict(lambda: defaultdict(float))
    parts = defaultdict(set)
    for dims, period, v in sdmx(path, {**base, "INDICATOR": ("LABOUR_FORCE", "PERSON_OUTSIDE_LABOUR_FORCE"),
                                       "BREAKDOWN_CATEGORY": "EDUC_LEVEL", "TERRAIN_TYPE": "_T"}):
        if period == str(LFS_YEAR) and v is not None:
            region = region_of(dims["REGION"])
            education[region][EDUCATION[dims["BREAKDOWN"]]] += v * 1000
            parts[region].add((dims["INDICATOR"], dims["BREAKDOWN"]))
    education = {r: dict(v) for r, v in education.items() if len(parts[r]) == 2 * len(EDUCATION)}
    employed = {}
    for dims, period, v in sdmx(path, {**base, "INDICATOR": "EMPL_POPUL_PERS", "BREAKDOWN_CATEGORY": "_T",
                                       "TERRAIN_TYPE": "_T"}):
        if period == str(LFS_YEAR) and v is not None:
            employed[region_of(dims["REGION"])] = v * 1000
    occupations = defaultdict(dict)
    for dims, period, v in sdmx(path, {**base, "INDICATOR": "EMPL_POPUL_PERS", "BREAKDOWN_CATEGORY": "OCCUP_GROUP",
                                       "REGION": "UA00000000000000000"}):
        if period == str(LFS_YEAR) and v is not None:
            occupations[dims["TERRAIN_TYPE"]][OCCUPATIONS[dims["BREAKDOWN"]]] = v * 1000
    return education, employed, dict(occupations)


def mix_row(counts, n, note):
    from .build.citizens import largest_remainder

    exact = sum(counts.values())  # shares and figures from the mix itself, so one mix gives one set of shares
    return {"total": round(exact), "counts": {k: round(v) for k, v in counts.items()},
            "shares": {k: round(v / exact, 3) for k, v in counts.items()},
            "figures": largest_remainder(counts, n), "note": note}


def age_mix(bands, population, basis, note):
    from .malaysia_cityview import age_row

    scale = population / sum(bands.values())
    row = age_row({b: v * scale for b, v in bands.items()}, None)
    return {**row, "basis": basis, "note": note}


def citizens_doc(places, state_rows, nation_population, source_dir):
    """citizens.json: age, education and occupation rows for every city with figures; Sevastopol and the cities
    occupied since 2014 are null (rules 3 and 4)."""
    from .build.citizens import MAX_HIGH, MAX_LOW, MIN_SHARE, SPECIALIST_HIGH, SPECIALIST_LOW, specialists

    cities_age = read_unfpa(source_dir)
    region_ages = read_region_ages(source_dir)
    education, employed, occupations = read_lfs(source_dir)
    regions = {r["pcode"]: r for r in state_rows}
    urban = occupations["URB"]
    national = {
        "age": age_mix(region_ages["UA00"], nation_population, "nation", "Ukraine (SSSU, 1 January 2022)"),
        "education": mix_row(education["UA00"], FIGURES["education"], "Ukraine (Labour Force Survey 2021)"),
        "workforce": mix_row(occupations["_T"], FIGURES["workforce"], "Ukraine (Labour Force Survey 2021)"),
        "specialists": [],
    }
    cities = {}
    for c in places:
        if c.get("employed") is None:  # Sevastopol and the cities occupied since 2014: their population only
            cities[c["id"]] = None
            continue
        code = next(p for p, r in regions.items() if r["abbr"] == c["states"][0])
        oblast = REGIONS[code][1]
        own = code in CITY_REGIONS
        katottg = None if own else "UA" + c["id"][3:]
        city_bands = next((b for k, b in cities_age.items() if katottg and k.startswith(katottg)), None)
        if own:
            age = age_mix(region_ages[code], c["population"], "city", f"{c['name']}'s own (SSSU, 1 January 2022)")
        elif city_bands:
            age = age_mix(city_bands, c["population"], "city", f"{c['name']}'s own (UNFPA, 1 January 2022)")
        else:
            age = age_mix(region_ages[code], c["population"], "oblast", f"{oblast}'s mix (SSSU, 1 January 2022)")
        share = 1 if own else c["estimate_share"]
        whose = f"{oblast}'s own" if own else f"{oblast}'s mix"
        if code in PARTIAL_ECONOMY:
            whose += " (government-controlled part)"
        edu = mix_row({k: v * share for k, v in education[code].items()}, FIGURES["education"],
                      f"{whose} (Labour Force Survey 2021)")
        people = employed[code] * share
        total_urban = sum(urban.values())
        work = mix_row({k: people * v / total_urban for k, v in urban.items()}, FIGURES["workforce"],
                       "Ukraine's urban mix (Labour Force Survey 2021)")
        row = {"age": age, "education": edu, "workforce": work, "reliable": True}
        # Only an age row of the city's own can stand out: an oblast or national mix is no city's trait.
        row["specialists"] = specialists({"age": age}, national) if age["basis"] == "city" else []
        cities[c["id"]] = row
    return {
        "version": 1, "vintage": "SSSU and UNFPA, 1 January 2022; SSSU Labour Force Survey 2021", "year": 2022,
        "sources": ["unfpa_population", "sssu_population_series", "sssu_lfs"], "figures": FIGURES,
        "rows": dict(ROWS), "row_labels": ROW_LABELS, "groups": GROUPS,
        "rule": {"specialist_high": SPECIALIST_HIGH, "specialist_low": SPECIALIST_LOW, "min_share": MIN_SHARE,
                 "max_high": MAX_HIGH, "max_low": MAX_LOW, "text": CITIZEN_RULE},
        "national": national, "cities": cities,
    }


def write_city_view(write, source_dir, grid, xy, places, state_rows, nation, industries, resources):
    from .ukraine_layers import OSM_FILE

    landuse = read_landuse(source_dir / OSM_FILE)
    land = landuse_by_cell(landuse, xy, grid, {k for c in places for k in c["footprint"]})
    sites = {it["cell"] for it in resources["items"] if it.get("cell") is not None}  # the City View's site hexes
    doc = districts_doc(places, land, grid, nation, industries, sites)
    write("districts", doc)
    kinds = defaultdict(int)
    for row in doc["cities"].values():
        for d in (row or {}).get("districts", []):
            kinds[d["id"]] += 1
    print(f"    districts: {len(landuse)} OSM areas; cities per district {dict(sorted(kinds.items()))}")
    write("citizens", citizens_doc(places, state_rows, nation["population"], source_dir))
