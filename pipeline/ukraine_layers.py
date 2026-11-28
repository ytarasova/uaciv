"""Map layers for the Ukraine edition: infrastructure.json (roads, rail, airports) and wonders.json (UNESCO World
Heritage). Called from pipeline/ukraine.py (`register_inputs` once, `write_layers` from build()).

Contracts: docs/DATA_CONTRACTS.md; the worked example is pipeline/malaysia_layers.py, whose shapefile readers and site
placer are reused. Every point is kept by its position inside Ukraine's OCHA borders, never by a country code (rule 1,
docs/UKRAINE.md). Ports are left out (no open tonnage by port), as are trade, military and disasters.
"""

from __future__ import annotations

import csv
import json
import re
from collections import Counter
from urllib.parse import quote

import numpy as np

from .malaysia_layers import EARTH, OURAIRPORTS_URL, RAIL_MAIN_SCALERANK, RAIL_TIERS, ROAD_CLASSES, Places, dbf_rows, shp_lines

HUBS = {"L": "Large airport", "M": "Medium airport", "S": "Small airport", "N": "Other airport"}
HUB_OF_TYPE = {"large_airport": "L", "medium_airport": "M", "small_airport": "S"}
WINDOW = (18.8, 43.2, 42.7, 53.8)  # lon/lat of the hex grid, as pipeline/ukraine.py BBOX
# OurAirports' names and towns where they are Russian-style or old transliterations, in Ukraine's national
# transliteration (Cabinet of Ministers resolution No. 55 of 27 January 2010) and the town's current name (Kirovohrad
# has been Kropyvnytskyi since 14 July 2016). KCP's OurAirports town, "Kamyan'ka", is another place: the airfield is
# Kamianets-Podilskyi's. IATA code -> (name, town).
AIRPORT_NAMES = {
    "ERD": ("Berdiansk Airport", "Berdiansk"),
    "IEV": ("Ihor Sikorskyi Kyiv International Airport (Zhuliany)", "Kyiv"),
    "KCP": ("Kamianets-Podilskyi Airfield", "Kamianets-Podilskyi"),
    "KGO": ("Kropyvnytskyi Airport", "Kropyvnytskyi"),
    "KHU": ("Kremenchuk Airfield (Kakhnivka)", "Kremenchuk"),
    "OZH": ("Zaporizhzhia International Airport", "Zaporizhzhia"),
    "PLV": ("Poltava Airport (Suprunivka)", "Poltava"),
    "VIN": ("Vinnytsia International Airport (Havryshivka)", "Vinnytsia"),
}
INFRA_RULES = {
    "roads": "Natural Earth 1:10m roads at scale rank 8 or less, sampled every 4 km and snapped to hex-centre links. "
             "Class 0 (main highways): scale rank 5 or less; class 1: scale rank 6 to 8. Natural Earth is map art, not "
             "a survey (an older alignment, roughly of the 2010s): roads it omits are missing.",
    "rail": "Natural Earth 1:10m railroads, sampled every 4 km and snapped to hex-centre links; tier 0 (main line) is "
            "scale rank 5 or less, as in the U.S. edition, and lower ranks are secondary lines.",
    "ports": "Not shown: no open dataset gives cargo by port for 2021 (the Ukrainian Sea Ports Authority's statistics "
             "are published only as press releases), and a list without a measure would be an arbitrary one.",
    "airports": "Every airport with an IATA code that OurAirports places inside Ukraine's borders, Crimea included. No "
                "open source gives passengers by airport for 2021, so airports are not ranked by traffic: their class "
                "is OurAirports' own type (large, medium or small airport), and the list is ordered by that type, then "
                "by name. Closed airports and heliports are left out.",
}

# UNESCO World Heritage: Wikidata (CC0) lists the properties with a P17 of Ukraine. Fixes, each from the property's
# UNESCO page (whc.unesco.org/en/list/<id>), placing a serial or transboundary property at one Ukrainian component:
UNESCO_SPARQL = """SELECT ?i ?l ?c ?id ?inc WHERE { ?i p:P1435 ?st . ?st ps:P1435 wd:Q9259 . ?i wdt:P17 wd:Q212 .
 OPTIONAL { ?i wdt:P625 ?c } OPTIONAL { ?i wdt:P757 ?id } OPTIONAL { ?st pq:P580 ?inc }
 ?i rdfs:label ?l . FILTER(LANG(?l) = "en") }"""
UNESCO_URL = "https://query.wikidata.org/sparql?format=json&query=" + quote(UNESCO_SPARQL)
UNESCO_FILE = "wikidata_unesco.json"
SERIAL_COMPONENTS = {  # UNESCO id -> (component, lon, lat, short name)
    "1187": ("Staro-Nekrasivka point, Odesa Oblast (whc.unesco.org/en/list/1187)", 28.933, 45.333, "Struve Arc"),
    "1133": ("Uholka-Shyrokyi Luh massif, Carpathian Biosphere Reserve, Zakarpattia Oblast (whc.unesco.org/en/list/1133)",
             23.625, 48.27, "Carpathian beech forests"),
    "1424": ("St George's Church, Drohobych, Lviv Oblast (whc.unesco.org/en/list/1424)", 23.504, 49.35, "Wooden tserkvas"),
}
SHORT = {"527": "Kyiv Sophia & Lavra", "865": "Old Town of Lviv", "1330": "Chernivtsi Residence",
         "1411": "Tauric Chersonese", "1703": "Odesa centre"}
# What each property looks like on the map: a motif of render/art/sites.js WONDER_MOTIFS, picked from what the site is.
MOTIF = {"1411": "ruins", "1133": "forest", "527": "domes", "865": "quarter", "1330": "brickhall", "1187": "obelisk",
         "1424": "tserkva", "1703": "quarter"}
NOT_UKRAINIAN = {"588": "Danube Delta: a property of Romania alone on UNESCO's list (Wikidata gives Ukraine as a country "
                        "of the delta, not of the property)"}


def register_inputs(source):
    source("natural_earth_transport", "Natural Earth v5.1.2 roads and railroads", "Natural Earth",
           "https://www.naturalearthdata.com/", "Public domain", "v5.1.2 (1:10m)", ["Roads and rail on the map"],
           "Roads and railroads at 1:10m as map art, read from the shapefiles of the pinned release.", {
               f"ne_{layer}.{ext}": f"{EARTH}/10m_cultural/ne_10m_{layer}.{ext}"
               for layer in ("roads", "railroads") for ext in ("shp", "dbf")})
    source("ourairports", "OurAirports", "OurAirports (David Megginson)", "https://ourairports.com/data/",
           "Public domain", "As retrieved", ["Airports and their classes"],
           "Airport reference points, IATA codes and types; no passenger figures.", {"ourairports.csv": OURAIRPORTS_URL})
    source("wikidata_unesco", "Wikidata: UNESCO World Heritage properties in Ukraine", "Wikidata contributors",
           "https://www.wikidata.org/", "CC0", "Query result at build time", ["World Heritage wonders"],
           "Items with the heritage designation 'World Heritage Site' whose country is Ukraine, with UNESCO id, "
           "inscription year and coordinates. Serial and transboundary properties are placed at one Ukrainian "
           "component from the property's UNESCO page (a small hand table in pipeline/ukraine_layers.py).",
           {UNESCO_FILE: UNESCO_URL})


# -------------------------------------------------------------------------------------- infrastructure.json
def road_rail_links(source_dir, grid, xy, owners):
    """{"roads": [[a, b, class]], "rail": [[a, b, tier]]}: Natural Earth lines snapped to links between Ukrainian
    land hexes, as pipeline/malaysia_layers.py does."""
    from .build.infrastructure import links_of, sample_cells

    def keep(x, y):
        cell = grid.cell_at(x, y)
        return cell >= 0 and owners[cell] >= 0

    out = {}
    for layer, filename, main, last in (("roads", "roads", 5, 8), ("rail", "railroads", RAIL_MAIN_SCALERANK, 99)):
        edges = {}
        for row, shp in zip(dbf_rows(source_dir / f"ne_{filename}.dbf"), shp_lines(source_dir / f"ne_{filename}.shp")):
            rank = int(row["scalerank"] or 0)
            if shp is None or rank > last or row.get("featurecla") == "Ferry":
                continue
            x0, y0, x1, y1 = shp[0]
            if x1 < WINDOW[0] or x0 > WINDOW[2] or y1 < WINDOW[1] or y0 > WINDOW[3]:
                continue
            tier = int(rank > main)
            for line in shp[1]:
                lon, lat = zip(*line)
                px, py = xy(np.array(lon), np.array(lat))
                for run in sample_cells(grid, list(zip(px.tolist(), py.tolist())), keep):
                    for a, b in links_of(grid, run):
                        if owners[a] >= 0 and owners[b] >= 0:
                            edges[(a, b)] = min(edges.get((a, b), tier), tier)
        out[layer] = [[a, b, tier] for (a, b), tier in sorted(edges.items())]
    return out


def airport_rows(source_dir, where, inside):
    """Airports with an IATA code inside Ukraine's borders (by position), classed by OurAirports type. An airport
    OurAirports names "[CLOSED]" (Mykolaiv) is left out, as are its "closed" types."""
    with (source_dir / "ourairports.csv").open(encoding="utf-8-sig", newline="") as f:
        rows = [r for r in csv.DictReader(f) if r["iata_code"] and r["type"] in HUB_OF_TYPE and "[CLOSED]" not in r["name"]
                and WINDOW[0] < float(r["longitude_deg"]) < WINDOW[2] and WINDOW[1] < float(r["latitude_deg"]) < WINDOW[3]]
    regions = inside([float(r["longitude_deg"]) for r in rows], [float(r["latitude_deg"]) for r in rows])
    out = []
    for r, region in zip(rows, regions):
        if region < 0:
            continue
        at = where.place(float(r["longitude_deg"]), float(r["latitude_deg"]), settle=False)
        if at is None:
            continue
        name, city = AIRPORT_NAMES.get(r["iata_code"], (r["name"], r["municipality"] or None))
        out.append(dict(id=r["iata_code"], name=name, city=city, hub=HUB_OF_TYPE[r["type"]],
                        enplanements=None, enplanements_prev=None, cargo_t=None, year=None, **at))
    return sorted(out, key=lambda a: ("LMS".index(a["hub"]), a["name"]))


def infrastructure_doc(source_dir, grid, xy, owners, where, inside):
    links = road_rail_links(source_dir, grid, xy, owners)
    airports = airport_rows(source_dir, where, inside)
    print(f"    infrastructure: {len(links['roads'])} road links, {len(links['rail'])} rail links, "
          f"{len(airports)} airports ({Counter(a['hub'] for a in airports)})")
    return dict(version=1, vintage={"roads": "Natural Earth v5.1.2 (1:10m)", "rail": "Natural Earth v5.1.2 (1:10m)",
                                    "ports": "Not shown (no open port statistics)",
                                    "airports": "OurAirports positions and types; no passenger figures"},
                sources=["natural_earth_transport", "ourairports"], road_classes=ROAD_CLASSES, rail_tiers=RAIL_TIERS,
                rules=INFRA_RULES, hubs=HUBS, ports=[], airports=airports, **links)


# ----------------------------------------------------------------------------------------------- wonders.json
def unesco_properties(source_dir):
    """[(UNESCO id, name, lon, lat, inscribed, component or None)]: one per property, sub-items (527-001) and
    extensions (1133bis) merged into their property, serial ones moved to their Ukrainian component."""
    rows = json.loads((source_dir / UNESCO_FILE).read_text(encoding="utf8"))["results"]["bindings"]
    props = {}
    for b in rows:
        uid = b.get("id", {}).get("value")
        if not uid:
            continue
        base = re.match(r"\d+", uid).group()
        if base in NOT_UKRAINIAN:
            continue
        lon, lat = map(float, re.findall(r"-?\d+\.?\d*", b["c"]["value"])) if "c" in b else (None, None)
        year = int(b["inc"]["value"][:4]) if "inc" in b else None
        main = uid == base
        if base not in props or (main and not props[base][5]):
            props[base] = [base, b["l"]["value"], lon, lat, year, main]
    out = []
    for base, name, lon, lat, year, _ in props.values():
        component = None
        if base in SERIAL_COMPONENTS:
            component, lon, lat, _ = SERIAL_COMPONENTS[base]
        if lon is None:
            raise ValueError(f"UNESCO {base} {name}: no coordinates")
        out.append((base, name, lon, lat, year, component))
    return sorted(out, key=lambda p: p[1])


def wonders_doc(source_dir, where):
    out = []
    for k, (uid, name, lon, lat, year, component) in enumerate(unesco_properties(source_dir), 1):
        at = where.place(lon, lat)
        if at is None:
            raise ValueError(f"{name} has no land hex within reach")
        short = SERIAL_COMPONENTS[uid][3] if uid in SERIAL_COMPONENTS else SHORT.get(uid, name)
        metrics = {"inscribed": year, "unesco_id": uid, **({"component": component} if component else {})}
        out.append(dict(id=f"unesco-{uid}", name=name, short=short, kind="landmark" if uid != "1133" else "natural",
                        rule="world_heritage", rank=k, metrics=metrics, motif=MOTIF[uid], **at, cells=None,
                        curated=False))
    print(f"    wonders: {len(out)} World Heritage properties")
    return {
        "version": 1, "vintage": {"world_heritage": "UNESCO World Heritage List, via Wikidata, as retrieved"},
        "sources": ["wikidata_unesco"], "national": {},
        "rules": [{"id": "world_heritage", "kind": "landmark", "kinds": ["natural", "landmark"],
                   "listed": "UNESCO World Heritage Site",
                   "text": "Every UNESCO World Heritage property of Ukraine (Wikidata's list), ordered by name, not "
                           "ranked. Serial properties shared with other countries (the Struve Geodetic Arc, the "
                           "Carpathian beech forests, the wooden tserkvas) are drawn at one Ukrainian component, named "
                           "in the wonder. The historic centre of Odesa was inscribed in 2023, after the map's 2022 "
                           "baseline; it is shown as a listed site. The Danube Delta is Romania's property and is not "
                           "shown."}],
        "wonders": out}


def write_layers(write, source_dir, grid, xy, owners, states, county, counties, places, inside):
    """Build and write infrastructure.json and wonders.json."""
    where = Places(grid, xy, owners, states, county, counties, places)
    write("infrastructure", infrastructure_doc(source_dir, grid, xy, owners, where, inside))
    write("wonders", wonders_doc(source_dir, where))
