"""Wildlife for the Ukraine edition: Ramsar wetlands as wonders (wonders.json) and one signature animal per region
(animals.json). Inputs are registered from pipeline/ukraine.py (`register_inputs`) and fetched by `fetch`; the
Ramsar rule is added to wonders.json by pipeline/ukraine_layers.py, animals.json is written by pipeline/ukraine.py.
docs/UKRAINE.md ("Wildlife") gives the method notes.

1. Ramsar wetlands: the RAMSAR_TOP largest of Ukraine's 50 Wetlands of International Importance by official area,
   from the Ramsar Sites Information Service's site centroids. Its licence is not stated, so only the points, names
   and areas are read: no boundary is fetched or shipped. A site inside a reserve or park another rule already shows
   is named on that wonder (`metrics.ramsar`) instead of becoming a second wonder (SAME_SITE).
2. Signature animals: for each region, the shortlisted species (SPECIES) with the most usable GBIF records there in
   1990-2021. Usable = CC0 or CC BY 4.0, with coordinates and no geospatial issue, present (not absence) records,
   located by GBIF's GADM region (UKR.*), never by the country code, which keeps Crimea's records coded RU.
   Only counts are fetched (GBIF facets, limit=0): no occurrence and no coordinate is read or shipped.
3. Sensitivity: every animal is shown for its region, on a hex of suitable land cover chosen from the map's own
   land cover (HABITAT), never at a record's place. Species on the Red Data Book of Ukraine (GBIF checklist, CC0),
   sturgeons and colony-nesting birds are marked sensitive.
"""

from __future__ import annotations

import json
import re
from urllib.parse import urlencode

from .core.fetch import download

SOURCE_ID = "ukraine"
HEADERS = {"User-Agent": "UACiv-pipeline/1.0"}  # a polite, named client for GBIF and the Ramsar service

# ------------------------------------------------------------------------------------------------ 1. Ramsar
RAMSAR_FILE = "ramsar_centroids.json"
# The centroid layer only (features_centroid_published), never the boundary layer (features_published).
RAMSAR_URL = ("https://rsis.ramsar.org/geoserver/wfs?service=WFS&version=2.0.0&request=GetFeature"
              "&typeNames=ramsar_sdi:features_centroid_published&outputFormat=application/json"
              "&CQL_FILTER=iso3=%27UKR%27")
RAMSAR_TOP = 25
# Ramsar id -> the wonder that already shows the place (the reserve or park the wetland lies in).
SAME_SITE = {
    115: "park-Q3743102",      # Central Syvash: the Syvash islands of the Azov-Syvash park
    768: "reserve-Q864774",    # Tendrivska Bay: the Black Sea Biosphere Reserve
    116: "reserve-Q864774",    # Yagorlytska Bay: the Black Sea Biosphere Reserve
    113: "reserve-Q7277101",   # Kyliiske Mouth: the Danube Biosphere Reserve
    776: "park-Q63284229",     # Prypiat River Floodplains: the Nobel park on the Prypiat
    767: "park-Q25434630",     # Dnipro River Delta: the Lower Dnipro park
    775: "park-Q1321012",      # Shatsk Lakes: the Shatsk park
    770: "park-Q891589",       # Molochnyi Liman: the Azov park (Pryazovskyi)
    763: "park-Q154678",       # Shagany-Alibei-Burnas: the Tuzly Lagoons park
    765: "park-Q4318770",      # Northern Dniester Liman: the Lower Dniester park
    764: "park-Q4318770",      # Dniester-Turunchuk Crossrivers Area: the Lower Dniester park
    1402: "reserve-Q4395251",  # Perebrody Peatlands: a tract of the Rivne reserve
    2275: "reserve-Q4395251",  # Somyne Swamps: a tract of the Rivne reserve
    2274: "reserve-Q4395251",  # Syra Pogonia Bog: a tract of the Rivne reserve
    777: "park-Q12132944",     # Stokhid River Floodplains: the Prypiat-Stokhid park
}
SAME_SITE_KM = 45  # a merged wetland's point must lie this close to the wonder it is named on
# Ramsar id -> (name in the national transliteration, short name, motif, description in this project's words)
RAMSAR = {
    769: ("Eastern Syvash", "Eastern Syvash", "coast",
          "The eastern basin of the Syvash, the shallow salt lagoon behind the Arabat Spit between Crimea and the "
          "mainland, where great flocks of waders and ducks stop on migration."),
    114: ("Karkinitska and Dzharylhatska Bays", "Karkinitska Bay", "coast",
          "Shallow bays of the north-western Black Sea between the Kherson coast and northern Crimea, with "
          "eelgrass meadows, sandy islands and the Dzharylhach spit, where swans moult and terns nest."),
    766: ("Tylihulskyi Lyman", "Tylihul lyman", "delta",
          "The long, narrow estuary of the Tylihul river between Odesa and Mykolaiv Oblasts, closed off from the "
          "sea by a sand bar, with salt meadows and islands where water birds breed."),
    762: ("Lake Sasyk", "Lake Sasyk", "delta",
          "A large lagoon on the Danube side of Odesa Oblast, dammed off from the sea in the late 1970s to store "
          "water for irrigation; herons and migrating ducks use its reed beds."),
    760: ("Lake Kuhurlui", "Lake Kuhurlui", "delta",
          "The largest of the Danube's floodplain lakes, between Reni and Izmail, joined to the river by channels, "
          "with reed beds where pelicans, cormorants and herons feed."),
    774: ("Kryva Bay and Kryva Spit", "Kryva Spit", "coast",
          "A sandy spit and the bay behind it on the Sea of Azov east of Mariupol, where terns and gulls nest on "
          "the shell banks."),
    773: ("Bilosaraiska Bay and Bilosaraiska Spit", "Bilosaraiska Spit", "coast",
          "A long spit of sand and shell on the Sea of Azov south-west of Mariupol, with salt marshes and a "
          "shallow bay where water birds nest and rest on migration."),
    772: ("Berda River Mouth, Berdianska Spit and Berdianska Bay", "Berdianska Spit", "coast",
          "The mouth of the Berda, the long Berdiansk spit and the bay it shelters on the Sea of Azov, with salt "
          "lakes, reed beds and nesting colonies of terns and gulls."),
    2281: ("Bile Lake and Koza Berezyna Mire", "Bile Lake", "delta",
           "A lake and a wide open mire of the Polissia lowland among pine forest, a breeding and resting ground "
           "for marsh birds."),
    2282: ("Velyki and Mali Kuchuhury Archipelago", "Kuchuhury islands", "delta",
           "Sandy islands of the upper Kakhovka Reservoir on the Dnipro south of Zaporizhzhia, with floodplain woods "
           "and reed beds where herons and cormorants nest."),
}


def ramsar_sites(source_dir):
    """[(Ramsar id, official name, area in ha, lon, lat)], largest first."""
    doc = json.loads((source_dir / RAMSAR_FILE).read_text(encoding="utf-8"))
    out = []
    for f in doc["features"]:
        p = f["properties"]
        if p["iso3"] != "UKR" or f["geometry"]["type"] != "Point":
            raise ValueError(f"Ramsar {p.get('ramsarid')}: not a Ukrainian centroid")
        lon, lat = f["geometry"]["coordinates"]
        out.append((int(p["ramsarid"]), p["officialname"].strip(), float(p["area_off"]), lon, lat))
    return sorted(out, key=lambda s: (-s[2], s[0]))


def add_ramsar(doc, source_dir, where, region_of):
    """Add the Ramsar rule to wonders.json `doc` (after the national parks), naming a wetland on the wonder that already
    shows it (SAME_SITE) instead of adding it twice."""
    sites = ramsar_sites(source_dir)
    if len(sites) != 50:
        raise ValueError(f"RSIS lists {len(sites)} Ukrainian Ramsar sites, the rule text says 50")
    top = sites[:RAMSAR_TOP]
    by_id = {w["id"]: w for w in doc["wonders"]}
    rows = []
    for rid, official, area, lon, lat in top:
        if rid in SAME_SITE:
            w = by_id[SAME_SITE[rid]]
            at = where.place(lon, lat, settle=False)
            gap = ((at["x"] - w["x"]) ** 2 + (at["y"] - w["y"]) ** 2) ** 0.5
            if gap > SAME_SITE_KM:
                raise ValueError(f"Ramsar {rid} {official} is {gap:.0f} km from {w['id']}")
            w["metrics"].setdefault("ramsar", []).append({"id": rid, "name": official, "area_ha": round(area, 1)})
            continue
        if rid not in RAMSAR:
            raise ValueError(f"Ramsar {rid} {official}: no entry in RAMSAR (name, motif, description)")
        name, short, motif, text = RAMSAR[rid]
        at = where.place(lon, lat, settle=False)  # a bay's centroid keeps its spot; its hex is the nearest land
        if at is None:
            raise ValueError(f"Ramsar {rid} {official} has no land hex within reach")
        at["state"] = region_of(lon, lat) or at["state"]
        rows.append(dict(id=f"ramsar-{rid}", name=name, short=short, kind="habitat", rule="ramsar", rank=len(rows) + 1,
                         metrics={"area_ha": round(area, 1), "ramsar_id": rid}, motif=motif, description=text, **at,
                         cells=None, curated=False))
    unused = set(RAMSAR) - {r["metrics"]["ramsar_id"] for r in rows}
    if unused:
        raise ValueError(f"RAMSAR entries outside the top {RAMSAR_TOP}: {sorted(unused)}")
    merged = sum(rid in SAME_SITE for rid, *_ in top)
    rule = {"id": "ramsar", "tile": "Ramsar wetlands", "kind": "natural", "kinds": ["habitat"], "measure": "area_ha",
            "measure_name": "hectares", "measure_by": "area", "kind_name": "Ramsar wetland",
            "title": "Ramsar wetlands", "label": "A wetland of international importance (Ramsar)",
            "text": f"The {RAMSAR_TOP} largest of Ukraine's 50 Ramsar Wetlands of International Importance, by official "
                    f"area. The {merged} that lie in a reserve or park shown above are named on it, so {len(rows)} "
                    f"appear here."}
    k = next(i for i, r in enumerate(doc["rules"]) if r["id"] == "national_park") + 1
    doc["rules"].insert(k, rule)
    after = max(i for i, w in enumerate(doc["wonders"]) if w["rule"] == "national_park") + 1
    doc["wonders"][after:after] = rows
    doc["sources"].append("ramsar_rsis")
    doc["vintage"]["ramsar"] = "Ramsar Sites Information Service, retrieved " + _retrieved(source_dir, RAMSAR_FILE)
    print(f"    wonders: Ramsar {len(rows)} shown, {merged} named on a reserve or park")
    return doc


# ----------------------------------------------------------------------------------------- 2. animals
GBIF = "https://api.gbif.org/v1/"
YEARS = (1990, 2021)
MIN_RECORDS = 5
CLOSE = 0.5  # a runner-up with at least this share of the leader's records counts as close: see `choose`
CREDIT = "GBIF.org occurrence data, CC0/CC BY datasets"
REDBOOK_DATASET = "bca0cf23-b459-4164-a552-9b90825ee255"  # Red Data Book of Ukraine, animals (GBIF checklist, CC0)
REDBOOK_PAGES = (0, 1000)
# GBIF's GADM level-1 regions of Ukraine -> the edition's region abbreviations (Kyiv and Sevastopol are their own).
GADM_REGION = {
    "UKR.1_1": "CHK", "UKR.2_1": "CHN", "UKR.3_1": "CHV", "UKR.4_1": "CRI", "UKR.5_1": "DNI", "UKR.6_1": "DON",
    "UKR.7_1": "IVF", "UKR.8_1": "KHA", "UKR.9_1": "KHE", "UKR.10_1": "KHM", "UKR.11_1": "KYV", "UKR.12_1": "KYO",
    "UKR.13_1": "KIR", "UKR.14_1": "LVI", "UKR.15_1": "LUH", "UKR.16_1": "MYK", "UKR.17_1": "ODE", "UKR.18_1": "POL",
    "UKR.19_1": "RIV", "UKR.20_1": "SEV", "UKR.21_1": "SUM", "UKR.22_1": "TER", "UKR.23_1": "ZAK", "UKR.24_1": "VIN",
    "UKR.25_1": "VOL", "UKR.26_1": "ZAP", "UKR.27_1": "ZHY",
}
# The shortlist: species with an art-kit animal icon (docs/ART_KIT.md). (GBIF backbone key, scientific name, common
# name, icon, group (a sensitive group, or None), habitat (HABITAT), one line in this project's words)
SPECIES = [
    (2433433, "Ursus arctos", "Brown bear", "brown_bear", None, "forest",
     "Europe's largest land predator, living in the beech and fir forests of the Carpathians."),
    (2435240, "Lynx lynx", "Eurasian lynx", "lynx", None, "forest",
     "A shy forest cat of the Carpathians and Polissia that hunts roe deer and hares."),
    (5219173, "Canis lupus", "Grey wolf", "wolf", None, "forest",
     "The grey wolf roams the forests and river valleys and has spread back across the Chornobyl zone."),
    (2441184, "Bison bonasus", "European bison", "bison", None, "forest",
     "The wisent, Europe's heaviest land animal, brought back to the forests of Volyn, Podillia and Polissia."),
    (5787169, "Equus przewalskii", "Przewalski's horse", "przewalski_horse", None, "grass",
     "The last wild horse, set free in the Chornobyl zone in 1998 from Askania-Nova; the herd now breeds there "
     "on its own."),
    (2480353, "Pelecanus crispus", "Dalmatian pelican", "pelican", "a colony-nesting bird", "wetland",
     "The largest pelican, nesting in a few colonies in the Danube delta and on Black Sea islands."),
    (2480350, "Pelecanus onocrotalus", "Great white pelican", "pelican", "a colony-nesting bird", "wetland",
     "Pink-white pelicans that breed in colonies in the Danube delta and fish in flocks on the lagoons."),
    (2437375, "Marmota bobak", "Steppe marmot", "steppe_marmot", None, "steppe",
     "The baibak, a burrowing marmot of the virgin steppe that lives in colonies on hillsides and pastures."),
    (2481909, "Ciconia nigra", "Black stork", "black_stork", None, "forest_wetland",
     "A shy stork of old forest by rivers and bogs that nests high in big trees, far from the villages of the "
     "white stork."),
    (2440447, "Tursiops truncatus", "Bottlenose dolphin", "dolphin", None, "sea",
     "The large dolphin of the Black Sea's coastal waters, often seen off the Crimean shore."),
    (8324617, "Delphinus delphis", "Common dolphin", "dolphin", None, "sea",
     "A small, fast dolphin of the open Black Sea that hunts anchovy and sprat in schools."),
    (2440669, "Phocoena phocoena", "Harbour porpoise", "dolphin", None, "sea",
     "The smallest whale of the Black Sea, living in shallow coastal water and the Sea of Azov."),
    (2402129, "Acipenser gueldenstaedtii", "Russian sturgeon", "sturgeon", "a sturgeon", "river",
     "An ancient fish that leaves the Black Sea to spawn far up the Danube and the Dnipro."),
    (2402105, "Huso huso", "Beluga", "sturgeon", "a sturgeon", "river",
     "The giant among sturgeons, now very rare, that once ran up the Dnipro and the Danube to spawn."),
    (2402168, "Acipenser ruthenus", "Sterlet", "sturgeon", "a sturgeon", "river",
     "A small sturgeon of the Danube, the Dnipro and the Desna that spends its whole life in fresh water."),
]
# The query behind every count: usable records only. limit=0 asks for counts, never for a single occurrence.
COUNT_PARAMS = {"gadmLevel0Gid": "UKR", "license": ["CC0_1_0", "CC_BY_4_0"], "hasCoordinate": "true",
                "hasGeospatialIssue": "false", "occurrenceStatus": "PRESENT", "year": "1990,2021",  # YEARS
                "facet": ["gadmLevel1Gid", "datasetKey"], "facetLimit": 1000, "limit": 0}


if COUNT_PARAMS["year"] != f"{YEARS[0]},{YEARS[1]}":
    raise ValueError("COUNT_PARAMS year differs from YEARS")


def count_file(key):
    return f"gbif_counts_{key}.json"


def count_url(key):
    return GBIF + "occurrence/search?" + urlencode({"taxonKey": key, **COUNT_PARAMS}, doseq=True)


def redbook_file(offset):
    return f"gbif_redbook_animals_{offset}.json"


def redbook_url(offset):
    return GBIF + f"species?datasetKey={REDBOOK_DATASET}&limit=1000&offset={offset}"


COUNT_FILES = {count_file(s[0]): count_url(s[0]) for s in SPECIES}
REDBOOK_FILES = {redbook_file(o): redbook_url(o) for o in REDBOOK_PAGES}
FILES = {RAMSAR_FILE: RAMSAR_URL, **COUNT_FILES, **REDBOOK_FILES}  # fetched here, with HEADERS
DATASETS = []  # the GBIF datasets behind the shown counts, filled by animals_doc; listed in sources.json


def fetch(force=False):
    for name, url in FILES.items():
        download(SOURCE_ID, url, name, force=force, timeout=300, headers=HEADERS, expect_binary=True)


def register_inputs(source):
    source("ramsar_rsis", "Ramsar Sites Information Service: Wetlands of International Importance in Ukraine",
           "Ramsar Convention Secretariat", "https://rsis.ramsar.org/", "Not stated (site points and facts only)",
           "Retrieved {retrieved}", ["Ramsar wetland wonders"],
           "The 50 Ukrainian Ramsar sites with their official names, areas and centre points. No licence is stated, "
           "so the map shows only each site's point, name and area, never its boundary.", {RAMSAR_FILE: RAMSAR_URL})
    source("gbif_occurrences", "GBIF occurrence counts for Ukraine's signature animals", "GBIF.org",
           "https://www.gbif.org/", "CC0 1.0 and CC BY 4.0 datasets only", f"Records from {YEARS[0]} to {YEARS[1]}, "
           "retrieved {retrieved}", ["Signature animal of each region and its record count"],
           f"How many records of 15 shortlisted species each region holds from {YEARS[0]} to {YEARS[1]}, counted "
           "by GBIF's map of Ukraine's regions, from datasets under CC0 or CC BY 4.0 only. Only the counts are "
           "used: no sighting and no place of one is shown.", COUNT_FILES, datasets=DATASETS)
    source("gbif_redbook", "List of animal species included into the Red Data Book of Ukraine",
           "GBIF.org checklist dataset bca0cf23-b459-4164-a552-9b90825ee255", f"https://www.gbif.org/dataset/{REDBOOK_DATASET}",
           "CC0 1.0", "Checklist of 9 March 2023, retrieved {retrieved}", ["Red Data Book status of each animal"],
           "The animals of the Red Data Book of Ukraine as a checklist, with their scientific names.", REDBOOK_FILES)


def _retrieved(source_dir, name):
    from .ukraine_layers import retrieved
    return retrieved(source_dir, name)


def read_counts(source_dir):
    """({species key: {region abbr: usable records}}, {species key: {dataset key: records}})."""
    counts, datasets = {}, {}
    for key, *_ in SPECIES:
        doc = json.loads((source_dir / count_file(key)).read_text(encoding="utf-8"))
        if doc["results"]:
            raise ValueError(f"{count_file(key)} holds occurrences: only counts may be fetched")
        facets = {f["field"]: f["counts"] for f in doc["facets"]}
        counts[key] = {GADM_REGION[c["name"]]: c["count"] for c in facets.get("GADM_LEVEL_1_GID", [])
                       if c["name"] in GADM_REGION}
        datasets[key] = {c["name"]: c["count"] for c in facets.get("DATASET_KEY", [])}
    return counts, datasets


def red_data_book(source_dir):
    """The GBIF backbone keys of the checklist's species."""
    keys = set()
    for name in REDBOOK_FILES:
        for r in json.loads((source_dir / name).read_text(encoding="utf-8"))["results"]:
            if r.get("rank") == "SPECIES" and r.get("nubKey"):
                keys.add(r["nubKey"])
    if len(keys) < 600:
        raise ValueError(f"the Red Data Book checklist has {len(keys)} species, expected about 687")
    return keys


def choose(counts, abbr):
    """The signature species of region `abbr`: the one with the most records (at least MIN_RECORDS). When another
    has at least CLOSE of the leader's records, the closest ones are compared by the share of their Ukrainian
    records the region holds, so the species most characteristic of the region wins. (key, records) or None."""
    national = {k: sum(v.values()) for k, v in counts.items()}
    here = [(k, v[abbr]) for k, v in counts.items() if v.get(abbr, 0) >= MIN_RECORDS]
    if not here:
        return None
    top = max(n for _, n in here)
    close = [(k, n) for k, n in here if n >= CLOSE * top]
    return max(close, key=lambda c: (c[1] / national[c[0]], c[1], -c[0]))


# Land cover a species is placed on (world.json pct shares, 0-100): a score per hex. "sea" and "river" also count the
# hex's neighbours that are sea or lake.
HABITAT = {
    "forest": lambda p, sea, lake: p["forest"],
    "forest_wetland": lambda p, sea, lake: p["forest"] + 2 * p["wetland"],
    "grass": lambda p, sea, lake: p["grass"],
    "steppe": lambda p, sea, lake: p["grass"] + 0.3 * p["crop"],
    "wetland": lambda p, sea, lake: 2 * p["wetland"] + 12 * (sea + lake),
    "sea": lambda p, sea, lake: 20 * sea,
    "river": lambda p, sea, lake: p["wetland"] + 12 * (sea + lake),
}


def habitat_cell(grid, owners, region, water, pct, habitat, taken):
    """The land hex of `region` whose own and neighbouring land cover suits `habitat` best (ties: the lowest index),
    skipping `taken` hexes (cities, wonders). Never a record's place: the choice reads the map's land cover only."""
    def score(c):
        nb = grid.neighbours(c)
        sea = sum(water[j] in (1, 2) for j in nb)
        lake = sum(water[j] == 3 for j in nb)
        return HABITAT[habitat]({k: (pct[k][c] or 0) for k in ("forest", "crop", "grass", "wetland")}, sea, lake)

    cells = [c for c, o in enumerate(owners) if o == region and water[c] == 0]
    own = {c: score(c) for c in cells}
    best, best_s = None, -1.0
    for c in cells:
        if c in taken:
            continue
        s = own[c] + 0.5 * sum(own.get(j, 0) for j in grid.neighbours(c))
        if s > best_s:
            best, best_s = c, s
    return best


def records_licence(url):
    """The licence of a dataset's counted records. GBIF filters by each record's own licence, so a dataset under a
    stricter licence (iNaturalist's is CC BY-NC as a whole, its observations each carry their own) adds only its
    CC0 and CC BY records."""
    if "publicdomain/zero/1.0" in url:
        return "CC0 1.0"
    if "licenses/by/4.0" in url:
        return "CC BY 4.0"
    m = re.search(r"licenses/([a-z-]+)/(\d\.\d)", url)
    whole = f"CC {m.group(1).upper()} {m.group(2)}" if m else "unstated"
    return f"CC0 1.0 or CC BY 4.0 records only (the dataset as a whole: {whole})"


def dataset_credits(source_dir, keys_records):
    """[{key, title, publisher, license, records}] for the datasets behind the shown counts, from GBIF's registry."""
    out = []
    orgs = {}
    for key, records in sorted(keys_records.items(), key=lambda kv: (-kv[1], kv[0])):
        meta = json.loads(download(SOURCE_ID, GBIF + f"dataset/{key}", f"gbif/dataset_{key}.json", headers=HEADERS,
                                   expect_binary=True).read_text(encoding="utf-8"))
        org = meta["publishingOrganizationKey"]
        if org not in orgs:
            orgs[org] = json.loads(download(SOURCE_ID, GBIF + f"organization/{org}", f"gbif/organization_{org}.json",
                                            headers=HEADERS, expect_binary=True).read_text(encoding="utf-8"))["title"]
        out.append({"key": key, "title": meta["title"].strip(), "publisher": orgs[org].strip(),
                    "license": records_licence(meta.get("license", "")), "records": records,
                    **({"doi": meta["doi"]} if meta.get("doi") else {})})
    return out


def animals_doc(source_dir, grid, owners, water, pct, states, taken):
    """animals.json: one signature animal per region with records. `taken`: hexes an animal should not stand on."""
    counts, by_dataset = read_counts(source_dir)
    rdb = red_data_book(source_dir)
    species = {s[0]: s for s in SPECIES}
    regions, used, shown = {}, set(taken), set()
    for k, st in enumerate(states):
        pick = choose(counts, st["abbr"])
        if pick is None:
            print(f"    animals: {st['abbr']} has no species with {MIN_RECORDS} records")
            continue
        key, records = pick
        _, sci, common, icon, group, habitat, text = species[key]
        # a city region (Kyiv, Sevastopol) whose land is all city: the best of its hexes, beside the city tile
        cell = habitat_cell(grid, owners, k, water, pct, habitat, used) or habitat_cell(
            grid, owners, k, water, pct, habitat, used - set(taken))
        if cell is None:
            raise ValueError(f"{st['abbr']}: no free land hex for {common}")
        used.add(cell)
        shown.add(key)
        listed = key in rdb
        x, y = grid.center(*grid.col_row(cell))
        regions[st["abbr"]] = {
            "species": sci, "name": common, "icon": icon, "gbif_key": key, "records": records,
            "share": round(records / sum(counts[key].values()), 3), "text": text,
            "red_data_book": listed, "sensitive": listed or group is not None,
            "sensitive_why": "listed in the Red Data Book of Ukraine" if listed else group,
            "cell": cell, "x": round(x, 1), "y": round(y, 1), "credit": CREDIT}
    contributing = {}
    for key in shown:
        for d, n in by_dataset[key].items():
            contributing[d] = contributing.get(d, 0) + n
    DATASETS[:] = dataset_credits(source_dir, contributing)
    from collections import Counter
    tally = Counter(r["name"] for r in regions.values())
    print(f"    animals: {len(regions)} regions; " + ", ".join(f"{n} {c}" for n, c in tally.most_common())
          + f"; {len(DATASETS)} GBIF datasets credited")
    return {
        "version": 1,
        "vintage": f"GBIF.org records from {YEARS[0]} to {YEARS[1]}, retrieved "
                   f"{_retrieved(source_dir, count_file(SPECIES[0][0]))}; Red Data Book of Ukraine checklist of "
                   f"9 March 2023",
        "sources": ["gbif_occurrences", "gbif_redbook"],
        "credit": CREDIT,
        "rule": f"Each region's animal is the one of {len(SPECIES)} shortlisted species with the most GBIF records "
                f"there from {YEARS[0]} to {YEARS[1]}, from openly licensed datasets. When two are close, the one "
                f"more typical of the region wins.",
        "placement": "Shown for the oblast, not at a site: the icon stands on suitable land, never where an animal "
                     "was recorded.",
        "years": list(YEARS), "min_records": MIN_RECORDS,
        "regions": regions,
    }
