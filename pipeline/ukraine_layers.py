"""Map layers for the Ukraine edition: infrastructure.json (roads, rail, metro, ports, airports) and wonders.json
(UNESCO World Heritage). Called from pipeline/ukraine.py (`register_inputs` once, `write_layers` from build()).

Contracts: docs/DATA_CONTRACTS.md; the worked example is pipeline/malaysia_layers.py, whose shapefile readers and site
placer are reused. Every point is kept by its position inside Ukraine's OCHA borders, never by a country code (rule 1,
docs/UKRAINE.md). Roads, rail and metro come from OpenStreetMap's 1 January 2022 snapshot (Geofabrik), the margin's
from Natural Earth; docs/UKRAINE.md ("Roads, rail and metro") gives the snapping and topology rules. Trade, military
and disasters are left out.
"""

from __future__ import annotations

import csv
import json
import re
from collections import Counter, deque
from datetime import date
from urllib.parse import quote

import numpy as np

from .build.infrastructure import hex_distance, hex_walk, links_of, sample_cells
from .malaysia_layers import EARTH, OURAIRPORTS_URL, RAIL_MAIN_SCALERANK, Places, dbf_rows, shp_lines

HUBS = {"L": "5 million passengers or more in 2021", "M": "1 to 5 million passengers", "S": "100,000 to 1 million passengers",
        "N": "Under 100,000 passengers, or no 2021 figure"}
HUB_PAX = {"L": 5_000_000, "M": 1_000_000, "S": 100_000}
AIRPORT_TYPES = ("large_airport", "medium_airport", "small_airport")
PAX_YEAR = 2021
# 2021 passengers (arrivals and departures) by airport: CFTS's 2021 table, as the Ukrainian Wikipedia article
# "Пасажиропотік аеропортів України" gives it (uk.wikipedia.org, CC BY-SA 4.0; the figures are CFTS's). The 11 sum to
# 16.18 million of the national 16.22 million. Crimea's airports have no Ukrainian figure since 2014: none is shown,
# and Russian statistics are never used.
AIRPORT_PAX = {"KBP": 9_433_000, "LWO": 1_834_100, "IEV": 1_418_153, "ODS": 1_328_326, "HRK": 1_159_889,
               "OZH": 617_518, "DNK": 267_829, "KHE": 83_553, "IFO": 31_831, "CWC": 6_379, "VIN": 489}
# Seaports: 2021 cargo in million tonnes from the Ukrainian Sea Ports Authority (USPA, 11 January 2022, as quoted by
# UkrAgroConsult; Pivdennyi from USPA's own news of the year, 53.47). The rest of the 153.076 Mt total, 4.35 Mt, is
# Kherson, Berdiansk, Bilhorod-Dnistrovskyi and Skadovsk together, so those four have no figure of their own. Crimea's
# ports have no Ukrainian figure since 2014. Positions: the port's area in OpenStreetMap (1 January 2022 snapshot) where
# it is mapped as one (Olvia, Reni, Izmail, Skadovsk, Kherson, Yalta, Ust-Dunaisk, Kerch), else its harbour basin.
# (name, Mt or None, "coastal" or "inland" (the Danube ports), lon, lat)
PORTS = [
    ("Pivdennyi", 53.47, "coastal", 31.03, 46.62), ("Mykolaiv", 29.8, "coastal", 31.98, 46.95),
    ("Chornomorsk", 25.63, "coastal", 30.67, 46.31), ("Odesa", 22.55, "coastal", 30.75, 46.50),
    ("Mariupol", 6.8, "coastal", 37.50, 47.06), ("Olvia", 5.14, "coastal", 31.961, 46.836),
    ("Izmail", 3.9, "inland", 28.854, 45.319), ("Reni", 1.37, "inland", 28.291, 45.434),
    ("Ust-Dunaisk", 0.0643, "inland", 29.597, 45.397),
    ("Kherson", None, "coastal", 32.605, 46.626), ("Berdiansk", None, "coastal", 36.80, 46.74),
    ("Bilhorod-Dnistrovskyi", None, "coastal", 30.36, 46.18), ("Skadovsk", None, "coastal", 32.912, 46.107),
    ("Sevastopol", None, "coastal", 33.52, 44.62), ("Kerch", None, "coastal", 36.462, 45.337),
    ("Feodosiia", None, "coastal", 35.39, 45.03), ("Yalta", None, "coastal", 34.204, 44.501),
    ("Yevpatoriia", None, "coastal", 33.37, 45.19),
]
PORT_YEAR = 2021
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
# OpenStreetMap: Geofabrik's snapshot of 1 January 2022, the map's pre-war baseline. OSM never gives a border here:
# every hex keeps its owner from OCHA's regions (world.json).
OSM_FILE = "ukraine-220101.osm.pbf"
OSM_URL = f"https://download.geofabrik.de/europe/ukraine/{OSM_FILE}"
OSM_CREDIT = "© OpenStreetMap contributors, ODbL (openstreetmap.org/copyright)"
ROAD_TYPES = ("motorway", "trunk", "primary", "motorway_link", "trunk_link", "primary_link")
ROAD_CLASSES = [{"id": "national", "name": "International or national road (М, Н)"},
                {"id": "regional", "name": "Regional or other main road"}]
RAIL_TIERS = [{"id": "main", "name": "Main line"}, {"id": "branch", "name": "Branch line"}]
LATIN_REF = str.maketrans("MHPTE", "МНРТЕ")  # Latin letters typed for Cyrillic in some refs
GAP_HEXES = 2  # a break of up to this many hexes between two lines is closed with a hex walk
SPUR_HEXES = 3  # a spur shorter than this that ends nowhere is dropped
CARRY_HEXES = 12  # a dead end may be carried on along held-back lines this far to a city or the sea
# Metro: SSSU's 2021 passengers by system (Transport of Ukraine 2021, table 2.52; CC BY 4.0). The Kryvyi Rih
# metro-tram is counted with trams, so it has no figure here.
METRO_PASSENGERS = {"Kyiv": 319_000_000, "Kharkiv": 159_000_000, "Dnipro": 5_000_000}
METRO_YEAR = 2021
METRO_TRAM = "Швидкісний трамвай"  # the Kryvyi Rih metro-tram's route names; Kyiv's light rail is a tram line
LINE_NAMES = {("Kyiv", "M1"): "Sviatoshynsko-Brovarska line", ("Kyiv", "M2"): "Obolonsko-Teremkivska line",
              ("Kyiv", "M3"): "Syretsko-Pecherska line", ("Kharkiv", "1"): "Kholodnohirsko-Zavodska line",
              ("Kharkiv", "2"): "Saltivska line", ("Kharkiv", "3"): "Oleksiivska line",
              ("Dnipro", "1"): "Tsentralno-Zavodska line"}
SSSU_TRANSPORT = "State Statistics Service of Ukraine (SSSU)"
# OSM tags metro colours as plain web colours (red, #00ff00); the map draws them in the systems' own signage tones
# (Kyiv Metro's red, blue and green lines), which sit with the map's painted palette.
CSS_COLOURS = {"red": "#d6402f", "#ff0000": "#d6402f", "blue": "#2f78c4", "#0000ff": "#2f78c4",
               "green": "#3a9b52", "#008000": "#3a9b52", "#00ff00": "#3a9b52"}
# The selection rules as a visitor reads them (Commerce). The method is in docs/UKRAINE.md.
INFRA_RULES = {
    "roads": "Main roads from OpenStreetMap on 1 January 2022: the international and national highways (М, Н) and "
             "the regional roads (Р), with the neighbours' main roads from Natural Earth around the edge.",
    "rail": "Main rail lines from OpenStreetMap on 1 January 2022, with branch lines only where they join two parts of "
            "the network, and the neighbours' main lines from Natural Earth around the edge.",
    "metro": "The Kyiv, Kharkiv and Dnipro metros and the Kryvyi Rih metro-tram from OpenStreetMap, in their own "
             "colours, drawn wider for more 2021 passengers.",
    "ports": "The seaports with their 2021 cargo from the Ukrainian Sea Ports Authority. Crimea's ports, and four small "
             "ports whose cargo is published only together, are shown without a figure.",
    "airports": "The {n} airports with an IATA code inside Ukraine's borders, sized by 2021 passengers (CFTS). Crimea's "
                "airports are shown without a figure: Ukraine has had no statistics for them since 2014.",
}


def retrieved_on(iso):
    """'2026-11-28T03:10:45+00:00' -> '28 November 2026': the date a source was downloaded, for its vintage."""
    d = date.fromisoformat(iso[:10])
    return f"{d.day} {d:%B %Y}"


def retrieved(source_dir, name):
    """The retrieval date of a downloaded file, from the download log (data/raw/ukraine/manifest.json)."""
    return retrieved_on(json.loads((source_dir / "manifest.json").read_text(encoding="utf-8"))[name]["retrieved"])


# UNESCO World Heritage: Wikidata (CC0) lists the properties with a P17 of Ukraine. Fixes, each from the property's
# UNESCO page (whc.unesco.org/en/list/<id>), placing a serial or transboundary property at one Ukrainian component:
UNESCO_SPARQL = """SELECT ?i ?l ?c ?id ?inc WHERE { ?i p:P1435 ?st . ?st ps:P1435 wd:Q9259 . ?i wdt:P17 wd:Q212 .
 OPTIONAL { ?i wdt:P625 ?c } OPTIONAL { ?i wdt:P757 ?id } OPTIONAL { ?st pq:P580 ?inc }
 ?i rdfs:label ?l . FILTER(LANG(?l) = "en") }"""
UNESCO_URL = "https://query.wikidata.org/sparql?format=json&query=" + quote(UNESCO_SPARQL)
UNESCO_FILE = "wikidata_unesco.json"
SERIAL_COMPONENTS = {  # UNESCO id -> (component, lon, lat, short name); each from whc.unesco.org/en/list/<id>
    "1187": ("Staro-Nekrasivka point, Odesa Oblast", 28.933, 45.333, "Struve Arc"),
    "1133": ("Uholka-Shyrokyi Luh massif, Carpathian Biosphere Reserve, Zakarpattia Oblast", 23.625, 48.27,
             "Carpathian beech forests"),
    "1424": ("St George's Church, Drohobych, Lviv Oblast", 23.504, 49.35, "Wooden tserkvas"),
}
# UNESCO's own names where Wikidata's English label differs (whc.unesco.org/en/list/1703 and /1424).
NAMES = {"1703": "The Historic Centre of Odesa", "1424": "Wooden Tserkvas of the Carpathian Region in Poland and Ukraine"}
SHORT = {"527": "Kyiv Sophia & Lavra", "865": "Old Town of Lviv", "1330": "Chernivtsi Residence",
         "1411": "Tauric Chersonese", "1703": "Odesa centre"}
# What each property looks like on the map: a motif of render/art/sites.js WONDER_MOTIFS, picked from what the site is.
MOTIF = {"1411": "ruins", "1133": "forest", "527": "domes", "865": "quarter", "1330": "brickhall", "1187": "obelisk",
         "1424": "tserkva", "1703": "quarter"}
# What each property is, in this project's own words (facts from each property's UNESCO page,
# whc.unesco.org/en/list/<id>; UNESCO's own descriptions are not copied). Shown in the wonder's tooltip.
DESCRIPTION = {
    "1411": "Ruins of a Greek city founded by Dorian settlers in the 5th century BC on the Heracles peninsula, with the "
            "farmland around it still divided into the plots its citizens laid out.",
    "1133": "Old-growth beech forest of the Carpathians, untouched since the last Ice Age; part of a property shared "
            "by 18 European countries.",
    "527": "Saint Sophia Cathedral, built in the 11th century under Yaroslav the Wise with its mosaics and frescoes, "
           "and the Kyiv-Pechersk Lavra, the cave monastery founded in 1051.",
    "865": "Lviv's old centre: a medieval trading town around Market Square, with Renaissance and Baroque houses and "
           "the cathedrals of the Armenian, Catholic and Orthodox churches side by side.",
    "1330": "The brick and coloured-tile residence the Czech architect Josef Hlávka built in 1864-1882 for the "
            "Orthodox metropolitans of Bukovina; today the main building of Chernivtsi University.",
    "1187": "A chain of survey points that Friedrich Georg Wilhelm Struve laid out in 1816-1855 across 2,820 km, from "
            "Norway to the Black Sea, to measure the shape of the Earth.",
    "1424": "Wooden churches of the Ukrainian and Polish Carpathians, built from the 16th to the 19th century in log, "
            "with tiered roofs and domes; eight of the sixteen are in Ukraine.",
    "1703": "The port city founded in 1794, laid out on a grid, with its Opera House, the Potemkin Stairs and streets "
            "of 19th-century buildings; listed as World Heritage in Danger in 2023.",
}
NOT_UKRAINIAN = {"588": "Danube Delta: a property of Romania alone on UNESCO's list (Wikidata gives Ukraine as a country "
                        "of the delta, not of the property)"}


def register_inputs(source):
    source("osm_transport", "OpenStreetMap: Ukraine on 1 January 2022", "OpenStreetMap contributors, via Geofabrik",
           "https://www.openstreetmap.org/copyright", "ODbL", "Snapshot of 1 January 2022",
           ["Roads, rail and metro on the map"],
           f"Roads, rail and metro: {OSM_CREDIT}. Geofabrik's extract of Ukraine as OpenStreetMap stood on "
           "1 January 2022: motorways, trunk and primary roads, main and branch rail lines, and the metro and "
           "metro-tram lines with their stops and colours. Borders never come from it.", {OSM_FILE: OSM_URL})
    source("natural_earth_transport", "Natural Earth v5.1.2 roads and railroads", "Natural Earth",
           "https://www.naturalearthdata.com/", "Public domain", "v5.1.2 (1:10m)", ["Neighbours' roads and rail"],
           "Roads and railroads at 1:10m, drawn only in the neighbouring countries around the map's edge, so that "
           "Ukraine's lines run on to the frame.", {
               f"ne_{layer}.{ext}": f"{EARTH}/10m_cultural/ne_10m_{layer}.{ext}"
               for layer in ("roads", "railroads") for ext in ("shp", "dbf")})
    source("ourairports", "OurAirports", "OurAirports (David Megginson)", "https://ourairports.com/data/",
           "Public domain", "Retrieved {retrieved}", ["Airport positions and codes"],
           "Airport reference points, IATA codes and types. Every large, medium or small airport with an IATA code "
           "inside Ukraine's borders is shown; closed airports are left out. Names are given in Ukraine's national "
           "transliteration.", {"ourairports.csv": OURAIRPORTS_URL})
    source("cfts_airports", "Airport passengers in 2021", "CFTS, via Ukrainian Wikipedia",
           "https://uk.wikipedia.org/wiki/Пасажиропотік_аеропортів_України", "CC BY-SA 4.0", "2021",
           ["Airport sizes"], "Passengers (arrivals and departures) at the 11 airports with 2021 traffic, from CFTS's "
           "table of 2021 as the Ukrainian Wikipedia article on airport traffic gives it. Crimea's airports have no "
           "Ukrainian figure since 2014.", {})
    source("uspa_ports", "Cargo of Ukraine's seaports in 2021", "Ukrainian Sea Ports Authority (USPA), via UkrAgroConsult",
           "https://ukragroconsult.com/en/news/grain-is-a-leader-in-transshipment-volumes-in-ukrainian-seaports/",
           "Facts as published by a state enterprise", "2021", ["Port sizes"],
           "Cargo handled in 2021 by the nine seaports USPA gives one by one (153.1 million tonnes in all). Kherson, "
           "Berdiansk, Bilhorod-Dnistrovskyi and Skadovsk are published together, and Crimea's ports not at all "
           "since 2014: they are shown without a figure.", {})
    source("sssu_transport", "Transport of Ukraine 2021: metro passengers", SSSU_TRANSPORT,
           "https://ukrstat.gov.ua/", "CC BY 4.0", "2021", ["Metro line widths"],
           "Passengers carried by the Kyiv, Kharkiv and Dnipro metros in 2021 (statistical yearbook, table 2.52).", {})
    source("wikidata_unesco", "Wikidata: UNESCO World Heritage properties in Ukraine", "Wikidata contributors",
           "https://www.wikidata.org/", "CC0", "Retrieved {retrieved}", ["World Heritage wonders"],
           "Items with the heritage designation 'World Heritage Site' whose country is Ukraine, with UNESCO id, "
           "inscription year and coordinates; parts and extensions of a property are merged into it, under UNESCO's "
           "name. The three properties shared with other countries are each shown at one component in Ukraine, as "
           "UNESCO's page for the property lists it: the Struve Geodetic Arc at the Staro-Nekrasivka point, the beech "
           "forests at the Uholka-Shyrokyi Luh massif and the wooden tserkvas at St George's Church, Drohobych. The "
           "Danube Delta, which Wikidata links to Ukraine, is Romania's property on UNESCO's list and is left out. The "
           "Historic Centre of Odesa was inscribed in 2023, after the map's 2022 baseline.",
           {UNESCO_FILE: UNESCO_URL})


# -------------------------------------------------------------------------------------- infrastructure.json
def road_class(tags):
    """0: an international or national road (ref М-.. or Н-..); 1: a regional road (Р-..) or another main road; 2: a
    territorial road (Т-..), used only to join the network."""
    refs = [r.strip().translate(LATIN_REF) for r in (tags.get("ref") or "").split(";")]
    if any(r[:1] in "МН" for r in refs if r):
        return 0
    return 2 if refs[0][:1] == "Т" and tags.get("highway", "").startswith("primary") else 1


def read_osm(path):
    """Lines and metro routes of the OpenStreetMap snapshot, as lon/lat: {"roads": [(class, pts)], "rail": [(tier,
    pts)], "routes": [{route, ref, name, colour, ways: [pts], stops: [(lon, lat)]}]}. Rail tier 0 is `usage=main`,
    tier 1 a branch line or one with no usage (only to join the network); sidings, yards and spurs (`service`) are
    left out."""
    import osmium

    pairs = [("highway", v) for v in ROAD_TYPES] + [("railway", v) for v in ("rail", "subway", "light_rail")] + [
        ("route", "subway"), ("route", "light_rail")]
    nodes = osmium.index.create_map("flex_mem")
    roads, rail, tracks, routes = [], [], {}, []
    for o in osmium.FileProcessor(str(path)).with_locations(nodes).with_filter(osmium.filter.TagFilter(*pairs)):
        if o.is_way():
            t = o.tags
            pts = [(n.lon, n.lat) for n in o.nodes if n.location.valid()]
            if len(pts) < 2:
                continue
            if t.get("highway") in ROAD_TYPES:
                roads.append((road_class(t), pts))
            elif t.get("railway") == "rail" and "service" not in t and t.get("usage") in ("main", "branch", None):
                rail.append((0 if t.get("usage") == "main" else 1, pts))
            elif t.get("railway") in ("subway", "light_rail"):
                tracks[o.id] = pts
        elif o.is_relation():
            t = o.tags
            if t.get("route") == "subway" or (t.get("route") == "light_rail" and t.get("name", "").startswith(METRO_TRAM)):
                routes.append({"route": t["route"], "ref": t.get("ref", ""), "colour": t.get("colour", ""),
                               "ways": [m.ref for m in o.members if m.type == "w" and m.role == ""],
                               "stops": [m.ref for m in o.members if m.type == "n" and m.role.startswith("stop")]})
    for r in routes:
        r["ways"] = [tracks[w] for w in r["ways"] if w in tracks]
        r["stops"] = [(loc.lon, loc.lat) for loc in (nodes.get(n) for n in r["stops"])]
    return {"roads": roads, "rail": rail, "routes": routes}


def project_lines(xy, lines):
    """[(tag, [(lon, lat)])] -> [(tag, [(x, y)])], projected in one call."""
    if not lines:
        return []
    flat = np.array([p for _, pts in lines for p in pts])
    px, py = xy(flat[:, 0], flat[:, 1])
    out, k = [], 0
    for tag, pts in lines:
        out.append((tag, list(zip(px[k:k + len(pts)].tolist(), py[k:k + len(pts)].tolist()))))
        k += len(pts)
    return out


def taman_cells(grid, owners, crimea):
    """Russian land on the Taman peninsula: the foreign land within 4 hexes of Crimea or Sevastopol (across the
    Kerch Strait; Crimea has no other foreign land near it). No line may touch it: the Kerch bridge is never drawn."""
    ours = [c for c, o in enumerate(owners) if o in crimea]
    return {c for c, o in enumerate(owners) if o == -2 and any(hex_distance(grid, c, k) <= 4 for k in ours)}


def snap(grid, lines, keep, accept):
    """{(a, b): class} for projected lines [(class, pts)]: sampled onto hex links (the best class wins a pair)."""
    edges = {}
    for cls, pts in lines:
        for run in sample_cells(grid, pts, keep):
            for a, b in links_of(grid, run):
                if accept(a, b):
                    edges[(a, b)] = min(edges.get((a, b), cls), cls)
    return edges


class Network:
    """One layer's links, and the topology pass that keeps any line from leading nowhere."""

    def __init__(self, grid, owners, water, ends_ok, edges):
        self.grid, self.owners, self.water, self.ends_ok = grid, owners, water, ends_ok
        self.edges = dict(edges)
        self.adj = {}
        for a, b in self.edges:
            self.adj.setdefault(a, set()).add(b)
            self.adj.setdefault(b, set()).add(a)

    def add(self, a, b, cls):
        key = (a, b) if a < b else (b, a)
        if key not in self.edges:
            self.adj.setdefault(a, set()).add(b)
            self.adj.setdefault(b, set()).add(a)
        self.edges[key] = min(self.edges.get(key, cls), cls)

    def drop(self, a, b):
        self.edges.pop((a, b) if a < b else (b, a), None)
        for u, v in ((a, b), (b, a)):
            self.adj[u].discard(v)
            if not self.adj[u]:
                del self.adj[u]

    def class_at(self, c):
        return min(self.edges[(c, n) if c < n else (n, c)] for n in self.adj[c])

    def bad_ends(self):
        return [c for c, nb in self.adj.items() if len(nb) == 1 and not self.ends_ok(c)]

    def components(self):
        comp = {}
        for s in self.adj:
            if s in comp:
                continue
            comp[s], stack = s, [s]
            while stack:
                for v in self.adj[stack.pop()]:
                    if v not in comp:
                        comp[v] = s
                        stack.append(v)
        return comp

    def near(self, start, limit):
        """{cell: links away} for cells of the network within `limit` links of start."""
        dist, queue = {start: 0}, deque([start])
        while queue:
            u = queue.popleft()
            if dist[u] < limit:
                for v in self.adj.get(u, ()):
                    if v not in dist:
                        dist[v] = dist[u] + 1
                        queue.append(v)
        return dist

    def join_with(self, extra, limit=40):
        """Add the fewest links of `extra` ({(a, b): class}, lines kept back) that join two parts of the network, or
        carry a dead end on to the rest of it (a shortcut of 4 or more links over the network's own way round) or to a
        city or the sea up to CARRY_HEXES away, by breadth-first search through `extra` and the network."""
        adj = {}
        for (a, b), cls in extra.items():
            if (a, b) not in self.edges:
                adj.setdefault(a, set()).add(b)
                adj.setdefault(b, set()).add(a)

        def path_from(sources, is_goal):
            prev, queue = {s: None for s in sources}, deque((s, 0) for s in sources)
            while queue:
                u, d = queue.popleft()
                if u not in sources and is_goal(u, d):
                    out = [u]
                    while prev[out[-1]] is not None:
                        out.append(prev[out[-1]])
                    return out
                if d < limit:
                    for v in adj.get(u, set()) | self.adj.get(u, set()):
                        if v not in prev:
                            prev[v] = u
                            queue.append((v, d + 1))
            return None

        def take(path):
            for u, v in zip(path, path[1:]):
                key = (u, v) if u < v else (v, u)
                self.add(u, v, self.edges.get(key, extra.get(key)))

        while True:  # join the pieces, smallest first
            comp = self.components()
            sizes = Counter(comp.values())
            for root, _ in sorted(sizes.items(), key=lambda kv: kv[1]):
                mine = {c for c, r in comp.items() if r == root}
                path = path_from(mine, lambda u, d: comp.get(u, root) != root)
                if path:
                    take(path)
                    break
            else:
                break
        for end in self.bad_ends():
            home = self.near(end, 2 * limit)
            path = path_from({end}, lambda u, d: (u in self.adj and (u not in home or home[u] - d >= 4))
                             or (u not in self.adj and d <= CARRY_HEXES and self.ends_ok(u)))
            if path:
                take(path)

    def close_gaps(self, blocked):
        """Join each dead end to the nearest cell of the network up to GAP_HEXES + 1 hexes away (a gap of up to
        GAP_HEXES hexes) that is not just back along its own line, by a hex walk."""
        cells = list(self.adj)
        for end in self.bad_ends():
            if len(self.adj.get(end, ())) != 1:
                continue
            home = self.near(end, 4 * (GAP_HEXES + 1))
            best = None
            for c in cells:
                d = hex_distance(self.grid, end, c)
                if 1 <= d <= GAP_HEXES + 1 and (c not in home or home[c] > d + 3):
                    walk = hex_walk(self.grid, end, c)
                    if not blocked.intersection(walk) and (best is None or d < best[0]):
                        best = (d, walk)
            if best:
                cls = self.class_at(end)
                for u, v in zip(best[1], best[1][1:]):
                    self.add(u, v, cls)

    def cut_back(self, keep_in_ukraine):
        """Cut lines that end nowhere back to their last junction, link by link (only abroad and in water when
        keep_in_ukraine)."""
        changed = True
        while changed:
            changed = False
            for end in self.bad_ends():
                if end in self.adj and len(self.adj[end]) == 1 and not (keep_in_ukraine and self.owners[end] >= 0):
                    self.drop(end, next(iter(self.adj[end])))
                    changed = True

    def prune(self):
        """Drop what leads nowhere: lines that end in water or on foreign land away from the frame and the sea (cut
        back to the last junction), spurs shorter than SPUR_HEXES that end at no city, frame or coast, then any line
        that still ends nowhere (cut back to its last junction) and pieces that never touch Ukraine."""
        self.cut_back(keep_in_ukraine=True)
        for end in self.bad_ends():
            chain = [end]
            while len(self.adj.get(chain[-1], ())) <= 2 and len(chain) <= SPUR_HEXES:
                nxt = [v for v in self.adj[chain[-1]] if len(chain) < 2 or v != chain[-2]]
                if not nxt:
                    break
                chain.append(nxt[0])
            far = len(self.adj.get(chain[-1], ()))
            if len(chain) - 1 < SPUR_HEXES and (far >= 3 or (far == 1 and not self.ends_ok(chain[-1]))):
                for u, v in zip(chain, chain[1:]):
                    self.drop(u, v)
        cut = len(self.edges)
        self.cut_back(keep_in_ukraine=False)
        self.cut = cut - len(self.edges)
        comp = self.components()
        ours = {comp[c] for c in comp if self.owners[c] >= 0}
        for (a, b) in [k for k in self.edges if comp[k[0]] not in ours]:
            self.drop(a, b)

    def links(self):
        return [[a, b, cls] for (a, b), cls in sorted(self.edges.items())]


def road_rail_links(source_dir, grid, xy, owners, water, crimea, places, osm):
    """{"roads": [[a, b, class]], "rail": [[a, b, tier]]}: OpenStreetMap's lines inside Ukraine (and across its
    rivers, reservoirs and borders), Natural Earth's in the neighbouring countries, through the topology pass."""
    blocked = taman_cells(grid, owners, crimea)
    city = {c for p in places for c in p.get("footprint") or [p["cell"]]}

    def ends_ok(c):  # a line may end at a city, at the frame or on land by the sea
        col, row = grid.col_row(c)
        if col in (0, grid.cols - 1) or row in (0, grid.rows - 1):
            return True
        return owners[c] != -1 and (c in city or any(water[n] in (1, 2) for n in grid.neighbours(c)))

    def osm_keep(x, y):
        return grid.cell_at(x, y) not in blocked

    def osm_accept(a, b):  # inside Ukraine, across its border or coast, or over water (bridges): not abroad
        return not owners[a] == owners[b] == -2

    def margin_keep(x, y):
        cell = grid.cell_at(x, y)
        return cell >= 0 and owners[cell] < 0 and cell not in blocked

    def margin_accept(a, b):
        return owners[a] < 0 and owners[b] < 0

    out = {}
    for layer, filename, main, last in (("roads", "roads", 5, 8), ("rail", "railroads", RAIL_MAIN_SCALERANK, 99)):
        # Kept: OSM's main lines (roads class 0-1, rail tier 0) and Natural Earth's main lines abroad (scale rank
        # `main` or less). Held back, to join pieces or carry a dead end on: OSM's territorial roads and branch rail,
        # OSM's lines just across the border (the extract runs a little past it), Natural Earth's lesser lines abroad
        # (rank up to `last`).
        lines = project_lines(xy, osm[layer])
        best = snap(grid, [(cls, pts) for cls, pts in lines if cls < (2 if layer == "roads" else 1)], osm_keep, osm_accept)
        extra = snap(grid, [(min(cls, 1), pts) for cls, pts in lines], osm_keep, lambda a, b: True)  # abroad too
        margin = []
        for row, shp in zip(dbf_rows(source_dir / f"ne_{filename}.dbf"), shp_lines(source_dir / f"ne_{filename}.shp")):
            rank = int(row["scalerank"] or 0)
            if shp is None or rank > last or row.get("featurecla") == "Ferry":
                continue
            x0, y0, x1, y1 = shp[0]
            if x1 < WINDOW[0] or x0 > WINDOW[2] or y1 < WINDOW[1] or y0 > WINDOW[3]:
                continue
            margin += [(int(rank > main), line) for line in shp[1]]
        for key, cls in snap(grid, project_lines(xy, margin), margin_keep, margin_accept).items():
            if cls == 0:
                best.setdefault(key, 0)
            extra.setdefault(key, cls)
        net = Network(grid, owners, water, ends_ok, best)
        net.join_with(extra)
        net.close_gaps(blocked)
        net.prune()
        out[layer] = net.links()
        print(f"    {layer}: {len(out[layer])} links, {len(set(net.components().values()))} components, "
              f"{net.cut} links cut back from lines that still ended nowhere")
    return out


def metro_systems(xy, places, routes):
    """infrastructure.json `metro`: per city, its lines (OSM route relations of both directions merged) with their
    track as map-km polylines and their stops, merged within 400 m."""
    import shapely

    by_line = {}
    for r in routes:
        pts = r["stops"] or [p for w in r["ways"] for p in w]
        cx, cy = (float(v) for v in xy(*np.mean(np.array(pts), axis=0)))
        city = min((p for p in places), key=lambda p: (p["x"] - cx) ** 2 + (p["y"] - cy) ** 2)
        ref = r["ref"].split()[0].translate(str.maketrans("М", "M"))
        line = by_line.setdefault((city["id"], ref), {"city": city, "route": r["route"], "ref": ref, "colour": r["colour"],
                                                      "ways": [], "stops": []})
        line["ways"] += r["ways"]
        line["stops"] += r["stops"]
    systems = {}
    for (cid, ref), line in sorted(by_line.items()):
        city = line["city"]
        tracks = [pts for _, pts in project_lines(xy, [(0, w) for w in line["ways"]])]
        merged = shapely.line_merge(shapely.MultiLineString(tracks)).simplify(0.05)
        paths = [[round(v, 2) for p in g.coords for v in p] for g in getattr(merged, "geoms", [merged])]
        stops = []
        for x, y in (project_lines(xy, [(0, line["stops"])])[0][1] if line["stops"] else []):
            if all((x - a) ** 2 + (y - b) ** 2 > 0.16 for a, b in stops):  # 400 m: both directions' stops are one
                stops.append((x, y))
        colour = CSS_COLOURS.get(line["colour"].lower(), line["colour"].lower())
        name = LINE_NAMES.get((city["name"], ref)) or f"Metro-tram route {ref}"
        system = systems.setdefault(cid, {
            "city": cid, "name": f"{city['name']} {'Metro' if line['route'] == 'subway' else 'Metro-tram'}",
            "kind": line["route"], "passengers": METRO_PASSENGERS.get(city["name"]),
            "year": METRO_YEAR if city["name"] in METRO_PASSENGERS else None, "lines": []})
        system["lines"].append({"ref": ref, "name": name, "colour": colour, "paths": paths,
                                "stations": [round(v, 2) for p in stops for v in p]})
    out = sorted(systems.values(), key=lambda m: -(m["passengers"] or 0))
    print("    metro: " + ", ".join(f"{m['name']} ({len(m['lines'])} lines, "
                                     f"{sum(len(ln['stations']) // 2 for ln in m['lines'])} stops)" for m in out))
    return out


def airport_rows(source_dir, where, inside):
    """Airports with an IATA code inside Ukraine's borders (by position), with their 2021 passengers where CFTS gives
    them and a size class by passengers. An airport OurAirports names "[CLOSED]" (Mykolaiv) is left out, as are its
    "closed" types. `enplanements` is half the passengers (boardings, an estimate), as the Malaysia edition does."""
    with (source_dir / "ourairports.csv").open(encoding="utf-8-sig", newline="") as f:
        rows = [r for r in csv.DictReader(f) if r["iata_code"] and r["type"] in AIRPORT_TYPES and "[CLOSED]" not in r["name"]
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
        pax = AIRPORT_PAX.get(r["iata_code"])
        hub = next((h for h in "LMS" if pax and pax >= HUB_PAX[h]), "N")
        out.append(dict(id=r["iata_code"], name=name, city=city, hub=hub, passengers=pax,
                        enplanements=round(pax / 2) if pax else None, enplanements_prev=None, cargo_t=None,
                        year=PAX_YEAR if pax else None, **at))
    if {a["id"] for a in out if a["passengers"]} != set(AIRPORT_PAX):
        raise ValueError("an airport with 2021 passengers is not on the map")
    return sorted(out, key=lambda a: (-(a["passengers"] or 0), a["name"]))


def port_rows(where):
    """The seaports of PORTS, ranked by 2021 cargo; those without a figure after them."""
    out = []
    for k, (name, mt, kind, lon, lat) in enumerate(PORTS, 1):
        at = where.place(lon, lat, settle=False)
        if at is None:
            raise ValueError(f"port {name}: no land hex within reach")
        out.append(dict(id=re.sub(r"\W+", "-", name.lower()), name=name, type=kind, rank=k if mt else None,
                        tons=round(mt * 1e6) if mt else None, domestic=None, foreign=None, imports=None, exports=None,
                        year=PORT_YEAR if mt else None, **at))
    return out


def infrastructure_doc(source_dir, grid, xy, owners, water, crimea, places, where, inside):
    osm = read_osm(source_dir / OSM_FILE)
    links = road_rail_links(source_dir, grid, xy, owners, water, crimea, places, osm)
    airports = airport_rows(source_dir, where, inside)
    ports = port_rows(where)
    print(f"    infrastructure: {len(links['roads'])} road links, {len(links['rail'])} rail links, "
          f"{len(ports)} ports, {len(airports)} airports ({Counter(a['hub'] for a in airports)})")
    return dict(version=1, vintage={"roads": "OpenStreetMap, 1 January 2022", "rail": "OpenStreetMap, 1 January 2022",
                                    "metro": "OpenStreetMap, 1 January 2022; SSSU passengers, 2021",
                                    "ports": "USPA cargo, 2021",
                                    "airports": f"CFTS passengers, 2021; OurAirports positions, retrieved "
                                                f"{retrieved(source_dir, 'ourairports.csv')}"},
                sources=["osm_transport", "natural_earth_transport", "ourairports", "cfts_airports", "uspa_ports",
                         "sssu_transport"], road_classes=ROAD_CLASSES, rail_tiers=RAIL_TIERS,
                rules={**INFRA_RULES, "airports": INFRA_RULES["airports"].format(n=len(airports))}, hubs=HUBS,
                ports=ports, airports=airports, metro=metro_systems(xy, places, osm["routes"]), **links)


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
    return out


def short_name(uid, name):
    return SERIAL_COMPONENTS[uid][3] if uid in SERIAL_COMPONENTS else SHORT.get(uid, name)


def wonders_doc(source_dir, where):
    """The World Heritage wonders in alphabetical order of the names the list shows (`short`), not ranked."""
    out = []
    props = sorted(unesco_properties(source_dir), key=lambda p: short_name(p[0], p[1]).casefold())
    for k, (uid, name, lon, lat, year, component) in enumerate(props, 1):
        name = NAMES.get(uid, name)
        at = where.place(lon, lat)
        if at is None:
            raise ValueError(f"{name} has no land hex within reach")
        short = short_name(uid, name)
        metrics = {"inscribed": year, "unesco_id": uid, **({"component": component} if component else {})}
        out.append(dict(id=f"unesco-{uid}", name=name, short=short, kind="landmark" if uid != "1133" else "natural",
                        rule="world_heritage", rank=k, metrics=metrics, motif=MOTIF[uid], description=DESCRIPTION[uid], **at, cells=None,
                        curated=False))
    print(f"    wonders: {len(out)} World Heritage properties")
    return {
        "version": 1, "vintage": {"world_heritage": "UNESCO World Heritage List, via Wikidata, retrieved "
                                                    + retrieved(source_dir, UNESCO_FILE)},
        "sources": ["wikidata_unesco"], "national": {},
        "rules": [{"id": "world_heritage", "kind": "landmark", "kinds": ["natural", "landmark"],
                   "listed": "UNESCO World Heritage Site",
                   "label": f"One of Ukraine's {len(out)} World Heritage properties",
                   "text": f"Ukraine's {len(out)} UNESCO World Heritage properties, in alphabetical order. Those "
                           "shared with other countries are each shown at one site in Ukraine."}],
        "wonders": out}


def write_layers(write, source_dir, grid, xy, owners, water, states, county, counties, places, inside):
    """Build and write infrastructure.json and wonders.json."""
    where = Places(grid, xy, owners, states, county, counties, places)
    crimea = {k for k, s in enumerate(states) if s["abbr"] in ("CRI", "SEV")}
    write("infrastructure", infrastructure_doc(source_dir, grid, xy, owners, water, crimea, places, where, inside))
    write("wonders", wonders_doc(source_dir, where))
