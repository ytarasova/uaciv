"""Great People of Ukraine (web/data/ua/people.json): people born on Ukrainian land, ranked by Wikipedia editions.

The owner's rule:

1. A Great Person of a region is a deceased human (Wikidata P31 Q5, a date of death P570) whose birthplace (P19)
   lies inside the region's OCHA polygon by its coordinates (P625). A birthplace without coordinates counts where
   its country (P17) is Ukraine and its P131 chain reaches exactly one region. A birthplace that is a country, governorate, historical region or the
   like (COARSE) is skipped: its coordinate is a centroid, not a birthplace. Any era; Wikidata's nationality labels
   play no part.
2. Left out by rule (EXCLUDE_PATTERNS, HAND_EXCLUDED): the Soviet nomenklatura (Politburo and Central Committee of
   the CPSU, people's commissars and ministers of the USSR, Cheka, NKVD and KGB), leaders of Russian proxy entities
   and occupation administrations, people known for service in the Soviet armed forces (the Red Army, Soviet Army,
   Navy and Air Force, Soviet partisans; cosmonauts stay, known for spaceflight), and people convicted of violent
   crimes. Each exclusion and its reason is written
   to docs/UKRAINE_PEOPLE_EXCLUDED.md.
3. Contested national figures stay, each with a one-line neutral note naming what is disputed (NOTES).
   The owner's review (ukraine_people_review.tsv) comes first: `out` leaves a person out; `feature` (people who kept
   Ukrainian culture alive or worked for independence, and the hetmans) puts a person outranked off a list in place
   of its lowest-ranked Soviet-era person who is not featured, a scientist, an engineer or a national figure; `add`
   and `feature` place by hand a person rule 1 cannot; `keep` overrides rule 2; `years` overrides the shown years.
4. Ranking: the number of Wikipedia language editions, then all sitelinks; the top 5 per region, the top 3 per city
   (birthplace inside the settlement's OCHA admin-4 polygon; Kyiv and Sevastopol are their regions).
5. Class: the earliest class word of the English description, else the majority of the occupations (P106), then
   checked by hand (CLASS_OVERRIDES, each with its reason).
6. Works: up to two of "notable work" (P800) and of things the person discovered or invented (reverse P61), with
   their year. A painting shows its picture only when it is in the public domain.
7. Portraits: P18 from Wikimedia Commons under a free licence, credited; downloaded as ~120 px thumbnails into
   web/data/ua/people/ (the page's CSP allows only its own images). Without one, the class icon.

Every line of text is this project's own (ukraine_people_texts.tsv). Every query result is a pinned download in
data/raw/ukraine/people/, so a rebuild is offline and gives the same file.
"""

from __future__ import annotations

import csv
import hashlib
import html
import io
import json
import re
import time
import urllib.error
import zipfile
from collections import Counter, defaultdict
from pathlib import Path
from urllib.parse import quote, urlencode

import shapely
from PIL import Image
from shapely.geometry import shape

from .core.fetch import discard, download
from .core.paths import WEB
from .core.store import atomic_write_text

SOURCE_ID = "ukraine"
DIR = "people"  # under data/raw/ukraine/
OUT_IMG = WEB / "data" / "ua" / "people"
HERE = Path(__file__).resolve().parent
TEXTS = HERE / "ukraine_people_texts.tsv"
REVIEW = HERE / "ukraine_people_review.tsv"
EXCLUDED_DOC = HERE.parent / "docs" / "UKRAINE_PEOPLE_EXCLUDED.md"
HEADERS = {"User-Agent": "UACiv-pipeline/1.0"}  # format=json is in the URL (an Accept header is rate-limited)
SPARQL = "https://query.wikidata.org/sparql?format=json&query="
COMMONS = "https://commons.wikimedia.org/w/api.php?"
PER_REGION, PER_CITY = 5, 3
SHORT_REGION, SHORT_CITY = 14, 7  # candidates read in detail per unit; the build stops if exclusions use them up
THUMB_PX = 120
WORKS_PER_PERSON = 2

# Birthplace types whose coordinate is a centroid: country, sovereign state, historical country, governorate of the
# Russian Empire, uezd, voivodeship, historical, ethnographic or cultural region, territory.
COARSE = ("Q47530375 Q86622 Q3024240 Q368716 Q1620908 Q84582639 Q82794 Q18867465 Q4835091 Q183366 Q7270 Q6256 "
          "Q3624078 Q179164 Q3502482 Q57450823 Q19698023 Q934951 Q619610 Q4209223 Q19953632").split()
# Wikipedias in constructed languages, left out of the rank (the owner's review): Esperanto, Ido, Interlingua,
# Interlingue (Occidental), Volapuk, Novial, Lingua Franca Nova, Lojban and Kotava. A person counts the Wikipedias of
# natural languages only, so a constructed language's makers and speakers do not rise on its own wikis.
CONSTRUCTED = ("eo", "io", "ia", "ie", "vo", "nov", "lfn", "jbo", "avk")
NATURAL_WP = ('FILTER(CONTAINS(STR(?site), ".wikipedia.org") && ?site NOT IN ('
              + ", ".join(f"<https://{c}.wikipedia.org/>" for c in CONSTRUCTED) + "))")
# Longitude bands (lat 44-53) small enough for the query service's 60-second limit.
BANDS = ((22, 24), (24, 26), (26, 29), (29, 32), (32, 36), (36, 41))
BAND_RQ = """SELECT ?p ?place ?coord ?sl (COUNT(DISTINCT ?a) AS ?wp) WHERE {
  SERVICE wikibase:box { ?place wdt:P625 ?coord .
    bd:serviceParam wikibase:cornerSouthWest "Point(%d 44)"^^geo:wktLiteral ;
                    wikibase:cornerNorthEast "Point(%d 53)"^^geo:wktLiteral . }
  ?p wdt:P19 ?place ; wdt:P31 wd:Q5 ; wdt:P570 [] ; wikibase:sitelinks ?sl .
  FILTER(?sl >= 5)
  FILTER NOT EXISTS { ?place wdt:P31 ?coarse . VALUES ?coarse { %s } }
  OPTIONAL { ?a schema:about ?p ; schema:isPartOf ?site . NATURAL_WP }
} GROUP BY ?p ?place ?coord ?sl""".replace("NATURAL_WP", NATURAL_WP)
# The 27 regions' Wikidata items, for birthplaces in Ukraine (P17) without coordinates (rule 1).
REGION_ITEMS = {
    "Q756294": "CRI", "Q166709": "VIN", "Q167859": "VOL", "Q170672": "DNI", "Q2012050": "DON", "Q40637": "ZHY",
    "Q170213": "ZAK", "Q171334": "ZAP", "Q178269": "IVF", "Q170036": "KYO", "Q180981": "KIR", "Q171965": "LUH",
    "Q164193": "LVI", "Q181633": "MYK", "Q171852": "ODE", "Q169501": "POL", "Q174187": "RIV", "Q170446": "SUM",
    "Q173407": "TER", "Q170666": "KHA", "Q163271": "KHE", "Q171331": "KHM", "Q161808": "CHK", "Q168856": "CHV",
    "Q167874": "CHN", "Q1899": "KYV", "Q7525": "SEV",
}
FALLBACK_RQ = """SELECT ?p ?place ?region ?sl (COUNT(DISTINCT ?a) AS ?wp) WHERE {
  hint:Query hint:optimizer "None" .
  ?place wdt:P17 wd:Q212 . FILTER NOT EXISTS { ?place wdt:P625 [] }
  ?p wdt:P19 ?place ; wdt:P31 wd:Q5 ; wdt:P570 [] ; wikibase:sitelinks ?sl . FILTER(?sl >= 5)
  ?place wdt:P131+ ?region . FILTER(?region IN (%s))
  FILTER NOT EXISTS { ?place wdt:P31 ?coarse . VALUES ?coarse { %s } }
  OPTIONAL { ?a schema:about ?p ; schema:isPartOf ?site . NATURAL_WP }
} GROUP BY ?p ?place ?region ?sl""".replace("NATURAL_WP", NATURAL_WP)
# Details of the candidates: labels, descriptions, dates with their precision, and the claims the rules read.
CLAIMS = ("P106", "P39", "P102", "P463", "P108", "P1399", "P800", "P18", "P19")
DETAILS_RQ = """SELECT ?p ?k ?v ?l WHERE {
  VALUES ?p { %s }
  { ?p rdfs:label ?l . FILTER(LANG(?l) IN ("en", "uk")) BIND(CONCAT("label_", LANG(?l)) AS ?k) }
  UNION { ?p schema:description ?l . FILTER(LANG(?l) = "en") BIND("desc_en" AS ?k) }
  UNION { VALUES (?k ?prop) { %s } ?p ?prop ?v . OPTIONAL { ?v rdfs:label ?l . FILTER(LANG(?l) = "en") } }
  UNION { VALUES (?k ?pp ?ps) { ("P569" p:P569 psv:P569) ("P570" p:P570 psv:P570) }
          ?p ?pp [ wikibase:rank ?rank ; ?ps [ wikibase:timeValue ?v ; wikibase:timePrecision ?l ] ] .
          FILTER(?rank != wikibase:DeprecatedRank) }
  UNION { ?v wdt:P61 ?p . BIND("P61" AS ?k) OPTIONAL { ?v rdfs:label ?l . FILTER(LANG(?l) = "en") } }
}"""
WORKS_RQ = """SELECT ?w ?k ?v ?l WHERE {
  VALUES ?w { %s }
  { ?w rdfs:label ?l . FILTER(LANG(?l) IN ("en", "uk")) BIND(CONCAT("label_", LANG(?l)) AS ?k) }
  UNION { ?w wikibase:sitelinks ?v . BIND("sl" AS ?k) }
  UNION { VALUES (?k ?prop) { ("P31" wdt:P31) ("P18" wdt:P18) ("P170" wdt:P170) ("P577" wdt:P577) ("P571" wdt:P571)
                              ("P575" wdt:P575) ("P585" wdt:P585) ("P580" wdt:P580) } ?w ?prop ?v . }
}"""
PAINTING = {"Q3305213", "Q93184", "Q11060274"}  # painting, drawing, print

FILES: dict[str, str] = {}  # the Wikidata query results, extended during the build (sources.json lists them all)
IMAGE_FILES: dict[str, str] = {}  # the Commons file-information results


def _q(query):
    return SPARQL + quote(re.sub(r"\s+", " ", query).strip())


def band_file(lo, hi):
    return f"{DIR}/born_lon{lo}-{hi}.json"


for _lo, _hi in BANDS:
    FILES[band_file(_lo, _hi)] = _q(BAND_RQ % (_lo, _hi, " ".join(f"wd:{c}" for c in COARSE)))
FALLBACK_FILE = f"{DIR}/born_no_coordinates.json"
FILES[FALLBACK_FILE] = _q(FALLBACK_RQ % (", ".join(f"wd:{q}" for q in REGION_ITEMS), " ".join(f"wd:{c}" for c in COARSE)))


def register_inputs(source):
    source("wikidata_people", "Wikidata: people born in Ukraine, their works and inventions", "Wikidata contributors",
           "https://www.wikidata.org/", "CC0 1.0", "Retrieved {retrieved}", ["Great People"],
           "Every deceased person with a Wikipedia or other Wikimedia page in five or more languages whose birthplace "
           "lies in Ukraine, with the number of Wikipedia editions about them, their dates, occupations, offices "
           "held, notable works and inventions.", FILES)
    source("commons_people", "Wikimedia Commons: portraits and paintings of the Great People",
           "Wikimedia Commons contributors, each picture credited beside it", "https://commons.wikimedia.org/",
           "Public domain, CC0, CC BY or CC BY-SA, as each picture is credited", "Retrieved {retrieved}",
           ["Great People portraits", "Great Works pictures"],
           "Small copies of freely licensed portraits and of public-domain paintings, kept with the site, with each "
           "author and licence.", IMAGE_FILES)


QUERY_GAP = 10  # seconds between two Wikidata queries, to be polite
_last_query = [0.0]


def fetch(rel, url):
    """A pinned download with the project's User-Agent. Queries to the Wikidata query service go at most one a minute,
    and a 429 (too many requests) waits and tries again; a cached file needs no request."""
    from .core.paths import RAW
    if (RAW / SOURCE_ID / rel).exists():
        return RAW / SOURCE_ID / rel
    for attempt in range(12):
        if url.startswith(SPARQL):
            time.sleep(max(0.0, _last_query[0] + QUERY_GAP - time.monotonic()))
            _last_query[0] = time.monotonic()
        try:
            return download(SOURCE_ID, url, rel, headers=HEADERS, timeout=120)
        except urllib.error.HTTPError as exc:
            if exc.code != 429 or attempt == 11:
                raise
            print(f"      429 from {url[:40]}…; waiting {exc.headers.get('Retry-After')} s")
            time.sleep(min(int(exc.headers.get("Retry-After") or 60), 1800))
    raise AssertionError


def fetch_inputs(force=False):
    for rel, url in FILES.items():
        if force:
            discard(SOURCE_ID, rel)
        fetch(rel, url)


def rows(source_dir, rel):
    out = []
    for b in json.loads((source_dir / rel).read_text(encoding="utf-8"))["results"]["bindings"]:
        out.append({k: v["value"] for k, v in b.items()})
    return out


def qid(uri):
    return uri.rsplit("/", 1)[1]


def qnum(q):
    return int(q[1:]) if q[1:].isdigit() else 0


def batched_query(source_dir, kind, template, ids, size, extra=()):
    """Run `template` over `ids` in batches; each result is a pinned file named by its batch's content."""
    out = []
    ids = sorted(set(ids), key=qnum)
    for i in range(0, len(ids), size):
        chunk = ids[i:i + size]
        query = template % ((" ".join(f"wd:{q}" for q in chunk),) + tuple(extra))
        rel = f"{DIR}/{kind}-{hashlib.sha256(query.encode()).hexdigest()[:12]}.json"
        FILES[rel] = _q(query)
        fetch(rel, FILES[rel])
        out += rows(source_dir, rel)
    return out


# --- rule 1: where each person was born ------------------------------------------------------------------------------

def city_polygons(source_dir, cities):
    """{city id: shapely polygon} from OCHA's admin-4 settlement polygons; the city's KATOTTG code finds its polygon
    through OCHA's gazetteer. Kyiv and Sevastopol, regions that are cities, are their regions (CITY_REGION)."""
    want = {c["id"][3:]: c["id"] for c in cities if c["id"] not in CITY_REGION}
    pcode = {}
    with (source_dir / "gazetteer_adm4.csv").open(encoding="utf-8-sig", newline="") as f:
        for r in csv.DictReader(f):
            if r["Minrehion"][2:14] in want:
                pcode[r["ADM4_PCODE"]] = want[r["Minrehion"][2:14]]
    with zipfile.ZipFile(source_dir / "ukr_admin_boundaries.geojson.zip") as z:
        feats = json.loads(z.read("ukr_admin4.geojson"))["features"]
    out = {pcode[f["properties"]["adm4_pcode"]]: shape(f["geometry"]).buffer(0) for f in feats
           if f["properties"]["adm4_pcode"] in pcode}
    missing = set(want.values()) - set(out)
    if missing:
        raise ValueError(f"cities with no OCHA settlement polygon: {sorted(missing)}")
    return out


CITY_REGION = {"ua-kyiv": "KYV", "ua-sevastopol": "SEV"}
POINT = re.compile(r"Point\(([-\d.eE]+) ([-\d.eE]+)\)")


def birthplaces(source_dir, inside, abbrs, cities):
    """{qid: {"region", "city", "place", "wp", "sl"}} for everyone born in Ukraine (rule 1)."""
    hits = defaultdict(list)  # qid -> [(place, lon, lat)]
    counts = {}
    for lo, hi in BANDS:
        for r in rows(source_dir, band_file(lo, hi)):
            m = POINT.search(r["coord"])
            if not m:
                continue
            q = qid(r["p"])
            hits[q].append((qid(r["place"]), float(m.group(1)), float(m.group(2))))
            counts[q] = (int(r["wp"]), int(r["sl"]))
    qs = sorted(hits, key=qnum)
    flat = [(q, *h) for q in qs for h in sorted(set(hits[q]), key=lambda h: (qnum(h[0]), h[1], h[2]))]
    where = inside([f[2] for f in flat], [f[3] for f in flat])
    polys = city_polygons(source_dir, cities)
    tree_ids = sorted(polys)
    tree = shapely.STRtree([polys[c] for c in tree_ids])
    out = {}
    for (q, place, lon, lat), k in zip(flat, where):
        if k < 0 or q in out:  # the first birthplace inside Ukraine, by the place's item number
            continue
        region = abbrs[k]
        city = next((c for c, r in CITY_REGION.items() if r == region), None)
        if city is None:
            found = tree.query(shapely.Point(lon, lat), predicate="within")
            city = tree_ids[found[0]] if len(found) else None
        out[q] = {"region": region, "city": city, "place": place, "wp": counts[q][0], "sl": counts[q][1]}
    chains = defaultdict(set)
    fb = {}
    for r in rows(source_dir, FALLBACK_FILE):
        q = qid(r["p"])
        chains[(q, qid(r["place"]))].add(REGION_ITEMS[qid(r["region"])])
        fb[q] = (int(r["wp"]), int(r["sl"]))
    for (q, place), regions in sorted(chains.items(), key=lambda kv: (qnum(kv[0][0]), qnum(kv[0][1]))):
        if q in out or len(regions) != 1:  # coordinates first; a chain to two regions places no one
            continue
        region = next(iter(regions))
        out[q] = {"region": region, "city": next((c for c, r in CITY_REGION.items() if r == region), None),
                  "place": place, "wp": fb[q][0], "sl": fb[q][1]}
    return out


def rank_key(q, born):
    return (-born[q]["wp"], -born[q]["sl"], qnum(q))


# --- details ---------------------------------------------------------------------------------------------------------

def details(source_dir, qids):
    """{qid: {"label_en", "label_uk", "desc_en", "P569": [(iso, precision)], claim: [(value qid, en label)]}}."""
    props = " ".join(f'("{p}" wdt:{p})' for p in CLAIMS)
    out = defaultdict(lambda: defaultdict(list))
    for r in batched_query(source_dir, "details", DETAILS_RQ, qids, 250, (props,)):
        d, k = out[qid(r["p"])], r["k"]
        if k.startswith(("label_", "desc_")):
            d[k] = r["l"]
        elif k in ("P569", "P570"):
            d[k].append((r["v"], int(r["l"])))
        else:
            v = r["v"]
            d[k].append((qid(v) if "/entity/" in v else v, r.get("l", "")))
    for d in out.values():
        for k, v in d.items():
            if isinstance(v, list):
                v.sort()
    return out


def year(values):
    """(year, approximate) from Wikidata time values: the earliest of the most precise; None for an unknown value."""
    dated = [(iso, p) for iso, p in values if re.match(r"[+-]?\d", iso)]
    if not dated:
        return None, False
    best = max(p for _, p in dated)
    if best < 8:  # a century or coarser: too vague to print as a year
        return None, True
    years = sorted({int(re.match(r"([+-]?\d+)", iso).group(1)) for iso, p in dated if p == best})
    return years[0], best < 9 or len(years) > 1


def years_text(born, died):
    def one(y, approx):
        return "?" if y is None else f"c. {y}" if approx else str(y)
    return f"{one(*born)}–{one(*died)}"


# --- rule 2: exclusions ----------------------------------------------------------------------------------------------

# Offices, memberships and employers (P39, P463, P108) and occupations (P106) of the Soviet nomenklatura.
NOMENKLATURA = re.compile(
    r"Politburo|Orgburo|Presidium of the Central Committee|Communist Party of the Soviet Union|\bCPSU\b|"
    r"All-Union Communist Party|Russian Communist Party \(Bolsheviks\)|People's Commissar|Council of People's Commissars|"
    r"Council of Ministers of the (USSR|Soviet Union)|Minister .*of the (USSR|Soviet Union)|"
    r"(USSR|Soviet) Minister|Presidium of the Supreme Soviet of the (USSR|Soviet Union)|"
    r"Chairman of the Supreme Soviet of the (USSR|Soviet Union)|Head of State of the Soviet Union|"
    r"Cheka|\bVChK\b|\bOGPU\b|\bGPU\b|\bNKVD\b|\bNKGB\b|\bMGB\b|\bMVD\b|\bKGB\b|SMERSH|Chekist|"
    r"state security officer|intelligence officer of the Soviet", re.I)
# Russian proxy entities and occupation administrations (P39, P102, P463, P108).
PROXY = re.compile(
    r"Donetsk People's Republic|Luhansk People's Republic|Lugansk People's Republic|Donetsk Republic|\bDPR\b|\bLPR\b|"
    r"Novorossiya|Peace to Luhanshchyna|Republic of Crimea \(Russia\)|Head of the Republic of Crimea|"
    r"State Council of the Republic of Crimea|military-civil(ian)? administration|occupation administration", re.I)
# Collaboration with Nazi occupation administrations (the owner's review): heads of collaborationist administrations
# or units in occupied territory, by office (P39, P463, P102) or by the English description.
NAZI_COLLABORATION = re.compile(
    r"collaborat\w* with (the )?(Nazi|German)|Nazi collaborat|German collaborat|collaborationist|"
    r"Lokot|Russian Liberation Army|Committee for the Liberation of the Peoples of Russia|Reichskommissariat|"
    r"auxiliary police|Hilfspolizei|Schutzmannschaft", re.I)
# Pro-Russian separatists and officials who sided with Russia against Ukraine (the owner's review): Crimean separatist
# leaders, officials of Russian occupation administrations, MPs who went over to Russia after 2014.
SIDED_WITH_RUSSIA = re.compile(
    r"President of Crimea|Republic of Crimea \(Russia\)|pro-Russian|separatist|sided with Russia|defected to Russia|"
    r"Russian occupation|occupation authorit|Governor of Sevastopol|"
    r"Zaporozhye Oblast \(Russia\)|Kherson Oblast \(Russia\)", re.I)
# Service in the Soviet armed forces (the owner's review: "remove all the red army stuff"): a military person (class
# "general") whose English description names Soviet service. Cosmonauts (P106 astronaut) stay: they are known for
# spaceflight.
SOVIET_FORCES = re.compile(r"Soviet|Sovetsk|Red Army|partisan|Young Guard", re.I)
# Convictions for violent crimes (P1399).
VIOLENT = re.compile(r"murder|homicide|manslaughter|rape|assault|war crime|crimes? against humanity|genocide|"
                     r"terroris|robbery|banditry|kidnapping|torture|bodily (harm|injury)|killing", re.I)

# By hand, each with its reason: what the data rules cannot see (Wikidata gives these people no such office).
HAND_EXCLUDED = {
    "Q4292458": "Soviet nomenklatura: an NKVD officer (by hand: Wikidata's description, no office statement)",  # Meshyk
    "Q487650": "Soviet nomenklatura: an NKVD and KGB foreign intelligence officer (by hand: Wikidata lists only "
               "'spy' and 'diplomat')",  # Anatoli Yatskov
    "Q1990775": "Soviet nomenklatura: deputy People's Commissar for Military and Naval Affairs (by hand)",  # Sklyansky
    "Q366790": "Soviet nomenklatura: chairman of the Petrograd Cheka (by hand)",  # Moisei Uritsky
    "Q294234": "Soviet nomenklatura: Deputy Chairman of the Supreme Soviet of the USSR (owner's review: Wikidata has no "
               "office statement for it)",
    "Q12104870": "sided with Russia: a Verkhovna Rada member who went over to Russia after 2014 (owner's review)",
    # Soviet armed forces, by hand where the description does not say so (owner's review: no Red Army figures).
    "Q15065903": "Soviet armed forces: a Red Army captain named Hero of the Soviet Union (by hand: no description)",
    "Q740269": "Soviet armed forces: a Soviet Strategic Rocket Forces commander, later Russia's defence minister "
               "(by hand)",  # Igor Sergeyev
    "Q463412": "Soviet armed forces: known for his diaries as a Red Army officer (owner's review)",  # Gelfand
    "Q361163": "Soviet armed forces: a Red Army and navy war photographer, known for the Reichstag flag picture "
               "(owner's review)",  # Yevgeny Khaldei
    "Q153322": "Soviet armed forces: a Red Army officer, known for the Sobibor uprising (owner's review)",  # Pechersky
    "Q2914832": "Soviet armed forces: a Red Army scout known for his novels of Red Army scouts and the march to the Oder "
                "(owner's review)",  # Emmanuil Kazakevich
    "Q2029001": "Soviet nomenklatura: a People's Commissar of Soviet Russia and Soviet Ukraine (by hand: Wikidata "
                "has no office statement)",  # Alexander Schlichter
    "Q56311985": "Russian proxy entity: prosecutor general of the 'Luhansk People's Republic' (by hand: Wikidata has no "
                 "office statement)",  # Sergei Gorenko
    "Q713943": "Soviet nomenklatura: prosecutor and commandant of the Crimean Cheka in 1920 (by hand: Wikidata has no "
               "office statement)",  # Ivan Papanin
}


def exclusion(q, d, review=None):
    """The reason `q` is left out (rule 2), or None."""
    r = (review or {}).get(q)
    if r and r["decision"] in ("feature", "keep"):  # the owner's featured and kept people are never left out by a rule
        return None
    if r and r["decision"] == "out":
        return f"{r['reason']} (owner's review)"
    if q in HAND_EXCLUDED:
        return HAND_EXCLUDED[q]
    for prop, what in (("P39", "held"), ("P463", "was a member of"), ("P108", "worked for")):
        for v, label in d.get(prop, []):
            if NOMENKLATURA.search(label):
                cc = " (a member of the CPSU Central Committee)" if "Central Committee" in label else ""
                return f"Soviet nomenklatura{cc}: {what} {label} ({prop})"
    for v, label in d.get("P106", []):
        if re.search(r"Chekist|NKVD|KGB", label):
            return f"Soviet nomenklatura: occupation {label} (P106)"
    for prop, what in (("P39", "held"), ("P102", "member of"), ("P463", "member of"), ("P108", "worked for")):
        for v, label in d.get(prop, []):
            if PROXY.search(label):
                return f"Russian proxy entity: {what} {label} ({prop})"
    claims = [(prop, label) for prop in ("P39", "P102", "P463") for _, label in d.get(prop, [])]
    desc = d.get("desc_en") or ""
    for rx, why in ((NAZI_COLLABORATION, "collaborated with the Nazi occupation"),
                    (SIDED_WITH_RUSSIA, "sided with Russia against Ukraine")):
        for prop, label in claims:
            if rx.search(label):
                return f"{why}: {label} ({prop})"
        if rx.search(desc):
            return f"{why}: \"{desc}\" (description)"
    if (person_class(q, d)[0] == "general" and SOVIET_FORCES.search(desc)
            and not any("astronaut" in label for _, label in d.get("P106", []))):
        return f"Soviet armed forces: \"{desc}\" (description)"
    for v, label in d.get("P1399", []):
        if VIOLENT.search(label):
            return f"convicted of a violent crime: {label} (P1399)"
    return None


# --- rule 3: contested national figures, each with a neutral note naming what is disputed -----------------------------

NOTES = {
    "Q203808": "His legacy is disputed: the killings of Jews and Poles during his 1648 uprising, and the 1654 "
               "Pereiaslav agreement with Muscovy.",  # Bohdan Khmelnytsky
    "Q212676": "His legacy is disputed: the pogroms of 1919 by troops of the Ukrainian People's Republic, which he "
               "led.",  # Symon Petliura
    "Q47900": "His legacy is disputed: his anarchist army's violence during the civil war, and accusations of "
              "pogroms.",  # Nestor Makhno
    "Q157280": "His legacy is disputed: the OUN's role in the Second World War, including violence against Poles and "
               "Jews.",  # Stepan Bandera
    "Q463766": "His legacy is disputed: his service in the Nachtigall battalion, and the UPA's killings of Poles in "
               "Volhynia in 1943.",  # Roman Shukhevych
    "Q2493856": "His legacy is disputed: the integral nationalism he preached, which shaped the OUN.",  # Dmytro Dontsov
    "Q2379444": "His legacy is disputed: the newspaper Volyn he edited under German occupation in 1941-1943.",  # Samchuk
    "Q294234": "His legacy is disputed: Lysenkoism, which set back Soviet biology and led to the persecution of "
               "geneticists.",  # Trofim Lysenko
}
NOTES["Q2620128"] = ("His legacy is disputed: the OUN-B's role in the Second World War, including violence against "
                     "Poles and Jews.")  # Yaroslav Stetsko
# The contested national figures the owner keeps even where a data rule of rule 2 matches them.
NATIONAL_FIGURES = {"Q203808", "Q212676", "Q47900", "Q157280", "Q463766", "Q2493856", "Q2379444", "Q2620128"}


# --- rule 5: classes -------------------------------------------------------------------------------------------------

CLASSES = [  # in priority order when one occupation matches several
    ("prophet", r"\b(priest|bishop|archbishop|metropolitan|patriarch|rabbi|theolog|monk|nun|hegumen|archimandrite|"
                r"cleric|clergy|preacher|missionary|religious|saint|imam|mufti|tzadik|rebbe|hieromonk|deacon|pastor|"
                r"abbot|abbess|presbyter|occultist|mystic)"),
    ("general", r"\b(military|soldier|officer|general(?! secretary)|admiral|commander|army|naval|partisan|cossack|"
                r"ataman|fighter pilot|military pilot|guerrilla|warrior|insurgent|lieutenant|colonel|sergeant|sniper|"
                r"flying ace|marshal|aviator|pilot\b|underground resistance)"),
    ("athlete", r"(\bplayer\b|athlete|boxer|wrestler|gymnast|swimmer|cyclist|fencer|skier|skater|weightlifter|sprinter|"
                r"runner|jumper|vaulter|thrower|rower|canoeist|kayaker|sport|coach|chess|footballer|biathlete|judoka|"
                r"sambo|decathlete|sport shooter|tennis|hockey|racing driver|mountaineer|referee|bodybuilder|archer|"
                r"equestrian|competitor|strongman|diver\b)"),
    ("musician", r"(compos|singer|musician|pianist|violinist|cellist|conductor|guitarist|bandura|kobzar|lirnyk|"
                 r"vocalist|songwriter|organist|music|opera|tenor|baritone|soprano|\bbass\b|drummer|accordion|"
                 r"harpist|flutist|rapper)"),
    ("engineer", r"(?<!fashion )(engineer|inventor|architect|(?<!fashion )designer|aircraft design|rocket|shipbuild|"
                 r"technologist|constructor|mechanic|urban planner)"),
    ("writer", r"(writer|poet|novelist|playwright|dramatist|journalist|essayist|translator|screenwriter|lyricist|"
               r"author|publicist|literary(?! scholar| critic| historian)|editor|memoirist|fabulist|short story|columnist|chronicler|feuilleton)"),
    ("artist", r"(painter|sculptor|artist(?!ic)|illustrator|photographer|engraver|graphic|printmaker|iconograph|cartoonist|"
               r"animator|film director|theatre director|stage director|actor|actress|dancer|ballet|choreograph|"
               r"cinematograph|ceramic|fashion|stage|theatre|filmmaker|comedian|model|puppeteer|mosaic|caricatur)"),
    ("merchant", r"(business|entrepreneur|merchant|banker|industrialist|trader|philanthrop|patron|manufacturer|"
                 r"financier|investor|landowner|sugar|executive|manager|publisher|magnate)"),
    ("statesman", r"(politician|secretary|party leader|hetman|ambassador|envoy|statesperson|statesman|diplomat|monarch|"
                  r"\bking\b|queen|prince|princess|ruler|president|minister|revolutionary|activist|lawyer|jurist|"
                  r"judge|civil servant|official|governor|mayor|noble|aristocrat|duke|tsar|emperor|empress|dissident|"
                  r"human rights|trade unionist|political|resistance|public figure|advocate|bureaucrat|regent|"
                  r"anarchist)"),
    ("scientist", r"(scien(?!ce fiction)|physic|chemist|mathematic|biolog|astronom|geolog|botan|zoolog|histor|philosoph|linguist|"
                  r"philolog|archaeolog|ethnograph|anthropolog|psycholog|sociolog|geograph|economist|physician|"
                  r"surgeon|doctor|medic|pharmac|professor|scholar|researcher|academic|teacher|pedagog|educator|"
                  r"folklor|orientalist|slavist|critic|musicolog|statistic|virolog|epidemiolog|microbiolog|biochem|"
                  r"genetic|ornitholog|entomolog|lexicograph|librarian|bibliograph|archivist|agronom|veterinar|"
                  r"astronaut|cosmonaut|explorer|naturalist|polymath|nurse)"),
]
CLASS_RX = [(c, re.compile(p, re.I)) for c, p in CLASSES]
# By hand, after reading every person on the lists: {qid: (class, reason)}.
CLASS_OVERRIDES = {
    "Q255809": ("statesman", "Hurrem Sultan: the Sultan's consort, of political weight; the occupations gave Writer"),
    "Q379724": ("statesman", "Menli I Giray: Khan of Crimea; Wikidata gives no occupation"),
    "Q2623661": ("statesman", "Islam II Giray: Khan of Crimea"),
    "Q4519437": ("athlete", "Georgi Shayduko: a racing yachtsman ('sailor' in the sporting sense)"),
    "Q15065903": ("general", "Ivan Dobrikov: an infantry captain, Hero of the Soviet Union; Wikidata gives no occupation"),
    "Q4316579": ("scientist", "Zot Nekrasov: a metallurgist; Wikidata gives no occupation"),
    "Q330752": ("merchant", "Abraham Zapruder: a clothing manufacturer who filmed the Kennedy assassination, not an "
                            "artist"),
    "Q720022": ("statesman", "Ber Borochov: founder and leader of Labor Zionism, not a scholar"),
    "Q550785": ("statesman", "Cyril Genik: organiser of Ukrainian settlement in Canada, not a writer"),
    "Q189454": ("prophet", "Helena Blavatsky: founder of Theosophy, a religious movement"),
    "Q336801": ("merchant", "Lew Grade: a media proprietor and impresario"),
    "Q333468": ("merchant", "Robert Maxwell: a media proprietor, not a writer"),
    "Q2561085": ("general", "Maria Nikiforova: a commander of anarchist detachments"),
    "Q47900": ("general", "Nestor Makhno: commander of the Revolutionary Insurgent Army"),
    "Q212676": ("statesman", "Symon Petliura: head of the Directorate, the Ukrainian People's Republic's leader"),
    "Q203808": ("statesman", "Bohdan Khmelnytsky: hetman and founder of the Cossack state, as Mazepa is a statesman"),
    "Q55198": ("artist", "Oleksandr Dovzhenko: known as a film director"),
    "Q2447379": ("writer", "Olena Pchilka: a writer and publisher; Wikidata's 'academic' undersells it"),
    "Q428378": ("engineer", "Jacob Millman: an electrical engineer (Millman's theorem)"),
    "Q716293": ("scientist", "Moshe Feldenkrais: known for his method of movement education, not for engineering"),
    "Q4097210": ("engineer", "Nikolay Brusentsov: designer of the Setun ternary computer"),
    "Q329302": ("engineer", "Sergei Izotov: a jet engine designer"),
    "Q963002": ("general", "Jeremi Wisniowiecki: a magnate known as a military commander"),
    "Q49086": ("statesman", "Simon Wiesenthal: a Nazi hunter, known for his public work rather than his books"),
    "Q4256794": ("general", "Irina Levchenko: a tank officer and wartime medic, Hero of the Soviet Union"),
    "Q12074246": ("general", "Olha Ilkiv: a member of the UPA underground, as other underground fighters are"),
    "Q4152919": ("general", "Daria Husiak: a UPA courier, as other underground fighters are"),
    "Q182417": ("statesman", "Yuriy Kravchenko: Minister of Internal Affairs; 'police officer' gave General"),
    "Q175372": ("statesman", "Rachel Yanait Ben-Zvi: a Zionist leader and First Lady of Israel, not a scientist"),
    "Q168125": ("statesman", "Zbigniew Messner: Prime Minister of Poland"),
    "Q4189896": ("statesman", "Valentyn Zghursky: mayor of Kyiv"),
    "Q9369207": ("statesman", "Vaclav Girsa: a diplomat and foreign minister of Czechoslovakia"),
    "Q2388914": ("writer", "Wiktor Poliszczuk: a political writer, not a politician"),
    "Q109337139": ("artist", "Maks Levin: a photojournalist, known for his photographs"),
    "Q2268464": ("artist", "Sergei Pankejeff: Freud's 'Wolf Man', who painted; 'aristocrat' gave Statesman"),
    "Q284230": ("statesman", "Arthur Burns: Chairman of the US Federal Reserve and ambassador"),
}
# English names, in the national transliteration, for people Wikidata names only in Ukrainian.
NAMES = {"Q4189557": "Hryhorii Zvierev", "Q16708332": "Nataliia Mirza-Avakiants"}


def occupation_class(label):
    return next((c for c, rx in CLASS_RX if rx.search(label or "")), None)


def description_class(desc):
    """The class whose word comes first in the English description (the editors' lead role)."""
    found = [(m.start(), i, c) for i, (c, rx) in enumerate(CLASS_RX) if (m := rx.search(desc or ""))]
    return min(found)[2] if found else None


def person_class(q, d):
    """(class, how it was chosen)."""
    if q in CLASS_OVERRIDES:
        return CLASS_OVERRIDES[q][0], "hand"
    c = description_class(d.get("desc_en"))
    if c:
        return c, "description"
    votes = Counter(c for _, label in d.get("P106", []) if (c := occupation_class(label)))
    if votes:
        top = max(votes.values())
        return next(c for c, _ in CLASSES if votes.get(c) == top), "occupations"
    return None, "none"


# --- rule 6: works and inventions ------------------------------------------------------------------------------------

def works_details(source_dir, ids):
    out = defaultdict(lambda: defaultdict(list))
    for r in batched_query(source_dir, "works", WORKS_RQ, ids, 400):
        d, k, v = out[qid(r["w"])], r["k"], r.get("v")
        if k.startswith("label_"):
            d[k] = r["l"]
        elif k == "sl":
            d[k] = int(v)
        else:
            d[k].append(qid(v) if "/entity/" in v else v)
    return out


def work_year(d):
    """The year of publication, else of discovery, inception, the point in time or the start (the first one given)."""
    for k in ("P577", "P575", "P571", "P585", "P580"):
        found = [int(m.group(1)) for v in d.get(k, []) if (m := re.match(r"(\d{3,4})-", v.lstrip("+")))]
        if found:
            return min(found)
    return None


def work_name(d):
    """The work's name, without a year Wikidata puts in its label ("Black Square (1915)"): the year is shown apart."""
    return re.sub(r"\s*\(\d{4}\)$", "", name_of(d) or "")


def pick_works(d, wd):
    """Up to two works: the notable works and the inventions with the most sitelinks, dated first."""
    ids = sorted({v for v, _ in d.get("P800", []) + d.get("P61", []) if v in wd and ("label_en" in wd[v] or
                                                                                    "label_uk" in wd[v])})
    ids.sort(key=lambda w: (work_year(wd[w]) is None, -wd[w].get("sl", 0), qnum(w)))
    return ids[:WORKS_PER_PERSON]


# --- rule 7: pictures ------------------------------------------------------------------------------------------------

FREE = re.compile(r"^(Public domain|PD\b|PD-|CC0|CC BY(-SA)? \d|CC BY(-SA)?$|CC-BY|Attribution|Copyrighted free use|"
                  r"FAL|GFDL|No restrictions)", re.I)
CREDIT = re.compile(r"^(CC BY|CC-BY|Attribution|GFDL|FAL)", re.I)  # licences that ask for the author's name
PD = re.compile(r"^(Public domain|PD\b|PD-|CC0|No restrictions)", re.I)


def needs_credit(pic):
    """A licence that asks for the author's name; a picture that needs one and names none is not used."""
    return bool(CREDIT.search(pic["licence"]) or pic["credit"])


def commons_name(url):
    from urllib.parse import unquote
    return unquote(url.rsplit("/", 1)[1]).replace("_", " ")


def image_info(source_dir, names):
    """{file name: {"licence", "author", "credit", "thumb", "page"}} from Commons, batched and pinned."""
    out = {}
    names = sorted(set(names))
    for i in range(0, len(names), 40):
        chunk = names[i:i + 40]
        url = COMMONS + urlencode({"action": "query", "format": "json", "prop": "imageinfo",
                                   "iiprop": "url|extmetadata", "iiurlwidth": THUMB_PX,
                                   "iiextmetadatafilter": "LicenseShortName|Artist|AttributionRequired",
                                   "titles": "|".join(f"File:{n}" for n in chunk)}, quote_via=quote)
        rel = f"{DIR}/commons-{hashlib.sha256(url.encode()).hexdigest()[:12]}.json"
        IMAGE_FILES[rel] = url
        fetch(rel, url)
        q = json.loads((source_dir / rel).read_text(encoding="utf-8"))["query"]
        back = {n["to"]: n["from"] for n in q.get("normalized", [])}
        for page in q["pages"].values():
            info = (page.get("imageinfo") or [None])[0]
            if not info:
                continue
            meta = {k: v.get("value", "") for k, v in info.get("extmetadata", {}).items()}
            author = re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", meta.get("Artist", "")))).strip()
            out[back.get(page["title"], page["title"])[5:]] = {
                "licence": meta.get("LicenseShortName", "").strip(), "author": author[:100],
                "credit": meta.get("AttributionRequired") == "true", "thumb": info.get("thumburl"),
                "page": info.get("descriptionurl")}
    return out


def save_thumb(source_dir, info, name):
    """Download the Commons thumbnail (pinned) and keep a small JPEG of it at web/data/ua/people/<name>.jpg."""
    thumb = info["thumb"]
    ext = Path(thumb).suffix.lower() or ".jpg"
    rel = f"{DIR}/img/{hashlib.sha256(thumb.encode()).hexdigest()[:16]}{ext}"
    raw = fetch(rel, thumb)
    with Image.open(raw) as im:
        im = im.convert("RGB")
        w, h = im.size
        if w > THUMB_PX:
            im = im.resize((THUMB_PX, round(h * THUMB_PX / w)), Image.LANCZOS)
            w, h = im.size
        if h > w * 1.4:  # a tall portrait: keep the head end
            im = im.crop((0, 0, w, round(w * 1.4)))
        buf = io.BytesIO()
        im.save(buf, "JPEG", quality=80, optimize=True)
    OUT_IMG.mkdir(parents=True, exist_ok=True)
    path = OUT_IMG / f"{name}.jpg"
    if not path.exists() or path.read_bytes() != buf.getvalue():
        path.write_bytes(buf.getvalue())
    return f"people/{name}.jpg"


# --- texts -----------------------------------------------------------------------------------------------------------

def read_texts():
    """{qid: one line} from ukraine_people_texts.tsv (qid, name for the reader, text)."""
    if not TEXTS.exists():
        return {}
    with TEXTS.open(encoding="utf-8", newline="") as f:
        return {r[0]: r[2] for r in csv.reader(f, delimiter="\t") if r and not r[0].startswith("#")}


# --- people.json -----------------------------------------------------------------------------------------------------

LABELS_RQ = """SELECT ?p ?k ?l WHERE { VALUES ?p { %s }
  ?p rdfs:label ?l . FILTER(LANG(?l) IN ("en", "uk")) BIND(CONCAT("label_", LANG(?l)) AS ?k) }"""
RULE = ("Great People are deceased people born on the land of today's Ukraine, of any era, ranked by the number of "
        "Wikipedias in natural languages about them: five per region, three per city. Left out: Soviet party and "
        "security officials (members of the CPSU Central Committee among them), Nazi collaborators, people who sided "
        "with Russia against Ukraine, leaders of Russian proxy entities, Red Army and other Soviet military figures, "
        "and people convicted of violent crimes.")
VINTAGE = "Wikidata and Wikimedia Commons, retrieved {retrieved}."
INTERIM = HERE.parent / "data" / "interim"


def labels(source_dir, ids):
    out = defaultdict(dict)
    for r in batched_query(source_dir, "labels", LABELS_RQ, ids, 300):
        out[qid(r["p"])][r["k"]] = r["l"]
    return out


def name_of(d):
    """The English label (Kyiv, not Kiev: the national transliteration), else the Ukrainian one."""
    name = d.get("label_en") or d.get("label_uk")
    return name and re.sub(r"\bKiev(an)?\b", lambda m: "Kyivan" if m.group(1) else "Kyiv", name)


def unit_lists(pools, size, excluded, featured=frozenset(), soviet_era=lambda q: False):
    """{unit: shown qids} and {unit: excluded qids ranked above the unit's last shown person}.

    A featured person (the owner's review) outranked off the list takes the place of the lowest-ranked person of the
    Soviet era who is not featured (`soviet_era`); people of other eras keep their places."""
    shown, left_out = {}, {}
    for unit, qs in pools.items():
        picked, skipped = [], []
        for q in qs:
            if len(picked) == size:
                break
            (skipped if q in excluded else picked).append(q)
        for f in [q for q in qs if q in featured and q not in excluded and q not in picked]:
            victims = [q for q in picked if q not in featured and soviet_era(q)]
            if not victims:
                break
            picked[picked.index(victims[-1])] = f
        picked.sort(key=qs.index)
        shown[unit], left_out[unit] = picked, skipped
    return shown, left_out


def read_review():
    """{qid: row} from ukraine_people_review.tsv: the owner's decisions (out, feature, add, keep, fix) with reason and
    source, a birthplace by hand (region, city, birthplace) for a person rule 1 does not place, and shown years."""
    if not REVIEW.exists():
        return {}
    with REVIEW.open(encoding="utf-8", newline="") as f:
        rows_ = [r for r in csv.DictReader((l for l in f if not l.startswith("#")), delimiter="\t")]
    return {r["qid"]: r for r in rows_}


SITELINKS_RQ = """SELECT ?p ?sl (COUNT(DISTINCT ?a) AS ?wp) WHERE { VALUES ?p { %s } ?p wikibase:sitelinks ?sl .
  OPTIONAL { ?a schema:about ?p ; schema:isPartOf ?site . NATURAL_WP } } GROUP BY ?p ?sl""".replace("NATURAL_WP",
                                                                                                 NATURAL_WP)


def soviet_era(d):
    """Lived in the Soviet era: died after 1917 and born before 1991 (rule 2's featured places)."""
    b, dd = year(d.get("P569", []))[0], year(d.get("P570", []))[0]
    return b is not None and dd is not None and dd > 1917 and b < 1991


def people_doc(source_dir, inside, abbrs, cities):
    born = birthplaces(source_dir, inside, abbrs, cities)
    review = read_review()
    featured = {q for q, r in review.items() if r["decision"] == "feature"}
    extra = sorted((q for q, r in review.items() if r["decision"] in ("feature", "add") and q not in born and r["region"]),
                   key=qnum)
    counts = {qid(r["p"]): (int(r["wp"]), int(r["sl"])) for r in batched_query(source_dir, "sitelinks", SITELINKS_RQ,
                                                                               extra, 250)} if extra else {}
    for q in extra:  # featured or added people rule 1 does not place: placed by hand (the review)
        region = review[q]["region"]
        born[q] = {"region": region, "city": review[q].get("city") or next(
            (c for c, r in CITY_REGION.items() if r == region), None), "place": None,
            "place_label": review[q].get("birthplace"), "wp": counts.get(q, (0, 0))[0], "sl": counts.get(q, (0, 0))[1]}
    ordered = sorted(born, key=lambda q: rank_key(q, born))
    regions = {a: [q for q in ordered if born[q]["region"] == a] for a in abbrs}
    city_ids = [c["id"] for c in cities]
    city_pools = {c: [q for q in ordered if born[q]["city"] == c] for c in city_ids}
    short = {q for qs in regions.values() for q in qs[:SHORT_REGION]} | \
            {q for qs in city_pools.values() for q in qs[:SHORT_CITY]} | (featured & set(born))
    d = details(source_dir, short)
    reasons = {q: r for q in short if (r := exclusion(q, d[q], review))}
    owner_out = {q for q, r in review.items() if r["decision"] == "out"}  # the owner's review overrides rule 3
    kept_contested = {q: r for q, r in reasons.items() if q in NATIONAL_FIGURES and q not in owner_out}  # with a note
    excluded = {q: r for q, r in reasons.items() if q not in NATIONAL_FIGURES or q in owner_out}
    # a featured person takes a Soviet-era place, never a scientist's or engineer's (the owner: "keep them") nor a
    # national figure's (rule 3)
    era = lambda q: (soviet_era(d[q]) and q not in NATIONAL_FIGURES  # noqa: E731
                     and person_class(q, d[q])[0] not in ("scientist", "engineer"))
    shown_r, out_r = unit_lists(regions, PER_REGION, excluded, featured, era)
    shown_c, out_c = unit_lists(city_pools, PER_CITY, excluded, featured, era)
    for unit, qs in {**shown_r, **shown_c}.items():
        pool = regions.get(unit) or city_pools.get(unit) or []
        size = PER_REGION if unit in regions else PER_CITY
        limit = SHORT_REGION if unit in regions else SHORT_CITY
        if len(qs) < min(size, len(pool)) and len(pool) > limit:
            raise ValueError(f"{unit}: exclusions used up the {limit} candidates read in detail; raise the limit")
    listed = sorted({q for qs in [*shown_r.values(), *shown_c.values()] for q in qs}, key=qnum)
    left = sorted({q for qs in [*out_r.values(), *out_c.values()] for q in qs}, key=qnum)

    # Works and place names are read for the whole shortlist, so a change in who is left out needs no new query.
    wd = works_details(source_dir, {v for q in short for v, _ in d[q].get("P800", []) + d[q].get("P61", [])})
    for q in extra:  # a hand-placed person's birthplace item, when Wikidata gives one (P19)
        if d[q].get("P19"):
            born[q]["place"] = d[q]["P19"][0][0]
    place_names = labels(source_dir, {born[q]["place"] for q in short} - {None})
    texts = read_texts()
    portraits = {q: commons_name(d[q]["P18"][0][0]) for q in listed if d[q].get("P18")}
    works = {q: pick_works(d[q], wd) for q in listed}
    people, missing = {}, []
    paintings = {w: commons_name(wd[w]["P18"][0]) for q in listed for w in works[q]
                 if wd[w].get("P18") and PAINTING & set(wd[w].get("P31", []))}
    info = image_info(source_dir, list(portraits.values()) + list(paintings.values()))
    kept_images = set()
    for q in listed:
        p = d[q]
        cls, how = person_class(q, p)
        b, dd = year(p.get("P569", [])), year(p.get("P570", []))
        row = {"qid": q, "name": NAMES.get(q) or name_of(p), "name_uk": p.get("label_uk"), "born": b[0], "died": dd[0],
               "years": review.get(q, {}).get("years") or years_text(b, dd), "birthplace": name_of(place_names.get(born[q]["place"], {})) or born[q].get("place_label"),
               "region": born[q]["region"],
               "class": cls, "sitelinks": born[q]["wp"], "text": texts.get(q)}
        if not row["text"]:
            missing.append(q)
        if q in NOTES:
            row["note"] = NOTES[q]
        pic = info.get(portraits.get(q))
        if pic and pic["thumb"] and FREE.search(pic["licence"]) and (pic["author"] or not needs_credit(pic)):
            row["portrait"] = {"file": save_thumb(source_dir, pic, q), "url": pic["page"], "licence": pic["licence"],
                               "author": pic["author"] if needs_credit(pic) else None}
            kept_images.add(q)
        items = []
        for w in works[q]:
            wrow = {"qid": w, "name": work_name(wd[w]), "year": work_year(wd[w]),
                    "kind": "invention" if w in {v for v, _ in p.get("P61", [])} else "work"}
            art = info.get(paintings.get(w))
            if art and art["thumb"] and PD.search(art["licence"]) and (art["author"] or not needs_credit(art)):
                wrow["image"] = {"file": save_thumb(source_dir, art, w), "url": art["page"], "licence": art["licence"],
                                 "author": art["author"] if needs_credit(art) else None}
                kept_images.add(w)
            items.append(wrow)
        if items:
            row["works"] = items
        people[q] = {k: v for k, v in row.items() if v is not None or k in ("born", "died")}
    for stale in OUT_IMG.glob("*.jpg"):
        if stale.stem not in kept_images:
            stale.unlink()
    if missing:
        dump_missing(missing, d, wd, works, people)
        raise ValueError(f"{len(missing)} people have no text in {TEXTS.name}: see data/interim/people_missing.tsv")
    records = []
    for q in left:
        units = [u for u, qs in {**out_r, **out_c}.items() if q in qs]
        records.append((q, name_of(d[q]), years_text(year(d[q].get("P569", [])), year(d[q].get("P570", []))),
                        born[q]["wp"], units, excluded[q]))
    return {"rule": RULE, "sources": ["wikidata_people", "commons_people"], "excluded": len(left),
            "people": people, "regions": shown_r, "cities": {c: qs for c, qs in shown_c.items() if qs}}, \
        records, kept_contested, d


def dump_missing(missing, d, wd, works, people):
    INTERIM.mkdir(parents=True, exist_ok=True)
    with (INTERIM / "people_missing.tsv").open("w", encoding="utf-8", newline="") as f:
        w = csv.writer(f, delimiter="\t")
        for q in missing:
            p = d[q]
            w.writerow([q, people[q]["name"], people[q]["years"], people[q]["class"], p.get("desc_en", ""),
                        "; ".join(sorted({l for _, l in p.get("P106", []) if l})),
                        "; ".join(wd[x].get("label_en") or wd[x].get("label_uk") or x for x in works[q])])


def excluded_markdown(records, kept_contested, unit_names):
    lines = ["# Great People: who the rule leaves out", "",
             "Generated by `pipeline/ukraine_people.py` (rule 2). Each person below ranks high enough to be on a "
             "region's or city's list of Great People but is left out by the rule; the reason names the Wikidata "
             "statement it reads, or says the exclusion was made by hand. Left out: Soviet party, state and security "
             "officials (members of the CPSU Central Committee among them), Nazi collaborators, people who sided with "
             "Russia against Ukraine, leaders of Russian proxy entities, Red Army and other Soviet military figures, "
             "and people convicted of violent crimes.", "",
             "| Person | Years | Wikipedias | Would be on | Reason |", "| --- | --- | --- | --- | --- |"]
    for q, name, years, wp, units, reason in sorted(records, key=lambda r: (-r[3], qnum(r[0]))):
        lines.append(f"| [{name}](https://www.wikidata.org/wiki/{q}) | {years} | {wp} | "
                     f"{', '.join(unit_names.get(u, u) for u in units)} | {reason} |")
    if kept_contested:
        lines += ["", "## Matched a rule but kept as contested national figures (rule 3)", "",
                  "| Person | Rule matched |", "| --- | --- |"]
        lines += [f"| [{q}](https://www.wikidata.org/wiki/{q}) | {r} |" for q, r in sorted(kept_contested.items())]
    return "\n".join(lines) + "\n"


def write_people(write, source_dir, states, cities, inside):
    from .ukraine_layers import retrieved

    abbrs = [s["abbr"] for s in states]
    doc, records, kept_contested, _ = people_doc(source_dir, inside, abbrs, cities)
    write("people", {"version": 1, "vintage": VINTAGE.format(retrieved=retrieved(source_dir, band_file(*BANDS[0]))),
                     **doc})
    names = {s["abbr"]: s["name"] for s in states} | {c["id"]: c["name"] for c in cities}
    atomic_write_text(EXCLUDED_DOC, excluded_markdown(records, kept_contested, names))
    n_city = sum(len(v) for v in doc["cities"].values())
    print(f"    people: {len(doc['people'])} Great People ({sum(map(len, doc['regions'].values()))} region places, "
          f"{n_city} city places in {len(doc['cities'])} cities), {doc['excluded']} left out by the rule, "
          f"{sum('portrait' in p for p in doc['people'].values())} portraits")
