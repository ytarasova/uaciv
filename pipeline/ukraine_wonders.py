"""wonders.json for the Ukraine edition: seven published rules, about 150 sites. Called from pipeline/ukraine_layers.py
(`write_layers`); its inputs are registered from pipeline/ukraine.py (`register_inputs`).

The rules, in the order the map lists them (docs/UKRAINE.md, "Wonders", gives the method notes):

1. UNESCO World Heritage: the 8 properties (Wikidata, CC0).
2. UNESCO Tentative List: the 17 entries, each at one Ukrainian site (positions from Wikidata, hand-matched items).
3. Strict nature reserves: the 5 biosphere reserves and 19 nature reserves of the Ministry of Environment's cadastre
   (CC BY 4.0, 1 January 2025), ranked by the cadastre's area.
4. National nature parks: the 20 largest by the cadastre's area.
5. Monuments of national significance: the 2 in each region with the most Wikidata sitelinks, after the review below.
6. Universities: the 10 with the most full-time entrants in 2019 (Ministry of Education admissions data, CC BY 4.0) and
   the one with the most in each region not yet covered.
7. Landmarks hand-picked by this project (at most 12), for famous places no rule catches.

A site appears once, under the first rule that holds it (Askania-Nova is a Tentative List entry, not a reserve). Every
point is kept by its position inside Ukraine's OCHA borders, never by a country code (rule 1, docs/UKRAINE.md); Crimea
and Sevastopol are Ukraine's. Names are this project's own, in the national transliteration, and every description is
written here from the cited pages (UNESCO's, the Ministries' and Wikipedia's text is never copied).
"""

from __future__ import annotations

import csv
import hashlib
import json
import math
import re
from collections import defaultdict
from urllib.parse import quote

from .malaysia_layers import column, read_xlsx

WIKIDATA = "https://query.wikidata.org/sparql?format=json&query="


def sparql_file(stem, query):
    """A pinned Wikidata query result: the file name carries a hash of the query, so a changed query is fetched anew
    and an unchanged one is read from data/raw/ukraine/ (offline, reproducible)."""
    return f"{stem}_{hashlib.sha1(query.encode()).hexdigest()[:8]}.json", WIKIDATA + quote(query)


def bindings(source_dir, name):
    return json.loads((source_dir / name).read_text(encoding="utf8"))["results"]["bindings"]


def qid(b, key="s"):
    return b[key]["value"].rsplit("/", 1)[1]


def point(b, key="c"):
    return tuple(map(float, re.findall(r"-?\d+\.?\d*", b[key]["value"]))) if key in b else None


# ------------------------------------------------------------------------------------------- 1. World Heritage
# UNESCO World Heritage: Wikidata (CC0) lists the properties with a P17 of Ukraine. Fixes, each from the property's
# UNESCO page (whc.unesco.org/en/list/<id>), placing a serial or transboundary property at one Ukrainian component:
UNESCO_SPARQL = """SELECT ?i ?l ?c ?id ?inc WHERE { ?i p:P1435 ?st . ?st ps:P1435 wd:Q9259 . ?i wdt:P17 wd:Q212 .
 OPTIONAL { ?i wdt:P625 ?c } OPTIONAL { ?i wdt:P757 ?id } OPTIONAL { ?st pq:P580 ?inc }
 ?i rdfs:label ?l . FILTER(LANG(?l) = "en") }"""
UNESCO_URL = WIKIDATA + quote(UNESCO_SPARQL)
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


def unesco_properties(source_dir):
    """[(UNESCO id, name, lon, lat, inscribed, component or None, Wikidata items)]: one per property, sub-items
    (527-001) and extensions (1133bis) merged into their property, serial ones moved to their Ukrainian component."""
    props, items = {}, defaultdict(set)
    for b in bindings(source_dir, UNESCO_FILE):
        uid = b.get("id", {}).get("value")
        if not uid:
            continue
        base = re.match(r"\d+", uid).group()
        if base in NOT_UKRAINIAN:
            continue
        items[base].add(qid(b, "i"))
        lon, lat = point(b) or (None, None)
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
        out.append((base, name, lon, lat, year, component, items[base]))
    return out


def short_name(uid, name):
    return SERIAL_COMPONENTS[uid][3] if uid in SERIAL_COMPONENTS else SHORT.get(uid, name)


# ------------------------------------------------------------------------------------------- 2. Tentative List
# UNESCO's Tentative List for Ukraine (whc.unesco.org/en/tentativelists/<id>; the site refuses scripts, so the ids,
# years and Ukrainian components were read from each entry's page as the English Wikipedia list "List of World
# Heritage Sites in Ukraine" cites it, facts only). Each entry is shown at the Wikidata item named: the site itself, or
# for an entry of several sites one Ukrainian component (named in `component`). 5117 and 5575 both nominate the Sudak
# fortress (5575 is the Genoese trading posts around the Mediterranean, whose Ukrainian site is Sudak), so they share
# one wonder. Names are this project's English, in the national transliteration.
# (UNESCO ids, year submitted, name, short, Wikidata item shown, component or None, kind, motif, description)
TENTATIVE = [
    (("668",), 1989, "Historic Centre of Chernihiv, 9th-13th centuries", "Old Chernihiv", "Q1165571",
     "Transfiguration Cathedral", "landmark", "domes",
     "Chernihiv's old centre above the Desna, a princely capital of Kyivan Rus', with the 11th-century Transfiguration "
     "Cathedral and the 12th-century Cathedral of Saints Borys and Hlib."),
    (("670",), 1989, "Cultural Landscape of the Canyon in Kamianets-Podilskyi", "Kamianets-Podilskyi", "Q2375603",
     "Kamianets-Podilskyi Castle", "landmark", "castle_rock",
     "The old town of Kamianets-Podilskyi on a rock island in a loop of the Smotrych canyon, joined by a bridge to its "
     "medieval castle on the cliff opposite."),
    (("672",), 1989, "Taras Shevchenko's Grave and Museum-Reserve", "Shevchenko's grave", "Q13365510", None,
     "landmark", "column_statue",
     "The grave of the poet Taras Shevchenko on Chernecha Hill above the Dnipro at Kaniv, where he was reburied in "
     "1861, with his statue, a museum and a park around it."),
    (("673",), 1989, "Askania-Nova Biosphere Reserve", "Askania-Nova", "Q708096", None, "natural", "steppe_horses",
     "Virgin feather-grass steppe in Kherson Oblast, protected since Friedrich Falz-Fein set it aside in 1898, with "
     "an old zoo park and free-roaming herds of Przewalski's horses."),
    (("674",), 2000, "Sofiyivka Dendrological Park", "Sofiyivka park", "Q2297522", None, "natural", "landscape_park",
     "The landscape park at Uman laid out from 1796 by Count Stanisław Szczęsny Potocki for his wife Sofia, with "
     "ponds, grottoes, waterfalls and some two thousand kinds of plants."),
    (("1820",), 2003, "Bakhchysarai Palace of the Crimean Khans", "Khan's Palace", "Q743881", None, "landmark",
     "khan_palace",
     "The palace of the Crimean Khans in Bakhchysarai, built from the 16th century, with its mosques, harem, "
     "walled courtyards and the Fountain of Tears; their residence for some 250 years."),
    (("5075",), 2006, "Kamiana Mohyla Archaeological Site", "Kamiana Mohyla", "Q926255", None, "landmark",
     "stone_hill",
     "A low hill of sandstone blocks by the Molochna river near Melitopol, whose caves and grottoes hold thousands of "
     "rock carvings, the oldest from the Old Stone Age."),
    (("5116",), 2007, "Mykolaiv Astronomical Observatory", "Mykolaiv Observatory", "Q4320429", None, "landmark",
     "observatory",
     "Founded in 1821 as a naval observatory at the shipbuilding port of Mykolaiv, with a Classical main building and "
     "telescope pavilions from the early 20th century."),
    (("5117", "5575"), 2007, "Sudak Fortress, 6th-16th centuries", "Sudak Fortress", "Q4135567", None, "landmark",
     "castle_rock",
     "Walls and towers on a sea cliff at Sudak, begun by the Byzantines and mostly built by Genoa in the 14th-15th "
     "centuries; also put forward with Genoa's other trading posts."),
    (("5267",), 2008, "Astronomical Observatories of Ukraine", "Crimean Observatory", "Q936126",
     "Crimean Astrophysical Observatory", "landmark", "observatory",
     "Four Ukrainian observatories of the 19th and 20th centuries put forward with others abroad; the map shows the "
     "Crimean Astrophysical Observatory in the hills near Bakhchysarai."),
    (("5423",), 2009, "Kyiv: St Cyril's and St Andrew's Churches", "Kyiv churches", "Q167321",
     "St Andrew's Church", "landmark", "baroque_church",
     "Two churches proposed for Kyiv's World Heritage site: 12th-century St Cyril's, and St Andrew's, built in "
     "1747-1762 to Bartolomeo Rastrelli's design on a hill above Podil."),
    (("5773",), 2012, "Cave Towns of Crimean Gothia", "Crimean Gothia", "Q988400", "Mangup", "landmark", "cave_town",
     "The cave towns of the Crimean Goths cut into flat-topped hills: Mangup, capital of the Principality of Theodoro "
     "until 1475, and Eski-Kermen."),
    (("5774",), 2012, "Historical Surroundings of the Crimean Khans' Capital in Bakhchysarai", "Bakhchysarai surroundings",
     "Q1017178", "Chufut-Kale", "landmark", "cave_town",
     "The old Crimean Tatar capital around Bakhchysarai: the cliff-top town of Chufut-Kale, later home of the "
     "Karaites, and the Salachik and Eski-Yurt quarters below it."),
    (("6249",), 2017, "Derzhprom, the State Industry Building", "Derzhprom", "Q1975624", None, "landmark",
     "constructivist",
     "Kharkiv's State Industry Building on Freedom Square, put up in 1925-1928 as one of the first big constructivist "
     "buildings, its blocks joined by bridges high above the street."),
    (("6426",), 2019, "Tyras-Bilhorod (Akkerman)", "Akkerman Fortress", "Q1968086", "Bilhorod-Dnistrovskyi Fortress",
     "landmark", "fortress_river",
     "The Greek colony of Tyras, founded in the 6th century BC on the Dniester estuary, and beside it the Akkerman "
     "fortress with Genoese, Moldavian and Ottoman walls."),
    (("7016",), 2026, "Cucuteni-Trypillia Culture", "Trypillia culture", "Q20081879", "Maidanetske settlement",
     "landmark", "ruins",
     "Settlements of the Trypillia farmers of about 5500-2750 BC, put forward with Moldova and Romania; the map shows "
     "Maidanetske, one of their giant towns of some 3,000 houses."),
]

# ------------------------------------------------------------------------------------- 3-4. reserves and parks
CADASTRE_FILE = "pzf_cadastre_2025.xlsx"
CADASTRE_URL = ("https://data.gov.ua/dataset/b82cd3eb-7e9c-49cd-9f26-8fb28ab3dd4e/resource/"
                "0e316f90-e97e-44ef-9e8f-ba0b1099b677/download/dani2024.xlsx")
CADASTRE_YEAR = 2025  # the cadastre is as of 1 January 2025; Crimea's and Sevastopol's sheets are as of 2014
# Each reserve and park is found by name in its oblast sheets of the cadastre (one sheet per oblast, with different
# layouts); its area is the hectares of its row there, summed over the sheets it spans. The Wikidata items were matched
# by hand from the cadastre's names (Wikidata types them unevenly). (Wikidata item, kind, [(sheet, name pattern)],
# name, short, motif, description)
STRICT = [
    ("Q864741", "habitat", [("Закарпатська", r"Карпатський біосферний")], "Carpathian Biosphere Reserve",
     "Carpathian reserve", "peak",
     "Separate massifs of the Zakarpattia Carpathians, from beech forest to the alpine meadows of Chornohora; founded "
     "in 1968 and a UNESCO biosphere reserve since 1992."),
    ("Q864774", "habitat", [("Херсонська", r"^Чорноморський$"), ("Миколаївська", r"Чорноморського біосферного")],
     "Black Sea Biosphere Reserve", "Black Sea reserve", "coast",
     "Bays, sandy islands and spits of the north-western Black Sea, from Tendra to the Yahorlyk bay, where sea birds "
     "nest and winter; protected since 1927."),
    ("Q7277101", "habitat", [("Одеська", r"Дунайський біосферний")], "Danube Biosphere Reserve", "Danube reserve",
     "delta",
     "Ukraine's part of the Danube delta around Vylkove: reed beds, willow islands and new land the river builds each "
     "year, with pelicans and other water birds; founded in 1998."),
    ("Q23928179", "habitat", [("Київська", r"Чорнобильський радіаційно-екологічний")],
     "Chornobyl Radiation and Ecological Biosphere Reserve", "Chornobyl reserve", "forest",
     "Created in 2016 in the zone emptied after the 1986 Chornobyl disaster, where forest and wetland have returned "
     "with wolves, elk and Przewalski's horses."),
    ("Q708096", "habitat", [("Херсонська", r"Асканія")], "Askania-Nova Biosphere Reserve", "Askania-Nova", None, None),
    ("Q4242947", "natural", [("АР Крим", r"^Кримський$")], "Crimean Nature Reserve", "Crimean reserve", "peak",
     "Beech and pine forest and high mountain plateaus of the Crimean Mountains around Roman-Kosh, Crimea's highest "
     "peak; protected since 1923."),
    ("Q4369780", "natural", [("Житомирська", r"Поліський природний заповідник")], "Polissia Nature Reserve",
     "Polissia reserve", "forest",
     "Pine forest, sand dunes and raised bogs of the Polissia lowland on the Belarusian border in Zhytomyr Oblast, "
     "protected since 1968."),
    ("Q4167847", "natural", [("Житомирська", r"Древлянський")], "Drevlianskyi Nature Reserve", "Drevlianskyi reserve",
     "forest",
     "Polissia forests and bogs in Zhytomyr Oblast along the edge of the Chornobyl zone, made a nature reserve in "
     "2009 and named after the Derevlianians who lived here."),
    ("Q4395251", "natural", [("Рівненська", r"Рівненський природний заповідник")], "Rivne Nature Reserve",
     "Rivne reserve", "delta",
     "Four tracts of Polissia raised bog, lakes and pine forest in the north of Rivne Oblast, founded in 1999."),
    ("Q4537466", "natural", [("АР Крим", r"^Ялтинськ")], "Yalta Mountain-Forest Nature Reserve", "Yalta reserve",
     "peak",
     "Pine and beech forest on the mountain slopes above Yalta, up to the cliffs of the Ai-Petri plateau; protected "
     "since 1973."),
    ("Q7225713", "natural", [("Тернопільська", r"Медобори")], "Medobory Nature Reserve", "Medobory reserve",
     "forest",
     "Wooded limestone hills of the Tovtry ridge, the remains of an ancient coral reef, in Ternopil Oblast; protected "
     "since 1990."),
    ("Q4212392", "natural", [("Черкаська", r"Канівський природний заповідник")], "Kaniv Nature Reserve",
     "Kaniv reserve", "forest",
     "Wooded hills, ravines and islands on the Dnipro by Kaniv, run by Kyiv University and protected since 1923."),
    ("Q4267931", "natural", [("Луганська", r"Луганський природний заповідник")], "Luhansk Nature Reserve",
     "Luhansk reserve", "steppe",
     "Separate tracts of virgin steppe and of the Siverskyi Donets floodplain in Luhansk Oblast, protected since "
     "1968."),
    ("Q4143781", "natural", [("Івано-Франківська", r"Горгани")], "Gorgany Nature Reserve", "Gorgany reserve", "peak",
     "Old spruce and Swiss pine forest on the scree-covered ridges of the Gorgany in Ivano-Frankivsk Oblast, "
     "protected since 1996."),
    ("Q778759", "natural", [("Дніпропетровська", r"Дніпровсько-Орільський")], "Dnipro-Oril Nature Reserve",
     "Dnipro-Oril reserve", "delta",
     "Floodplain woods, lakes and river channels where the Oril meets the Dnipro upstream of Dnipro city, protected "
     "since 1990."),
    ("Q4470604", "natural", [("Донецька", r"^Український степовий"), ("Запорізька", r"Кам.яні могили.*Український")],
     "Ukrainian Steppe Nature Reserve", "Ukrainian Steppe", "steppe",
     "Separate tracts of virgin steppe in Donetsk and Zaporizhzhia oblasts, among them Khomutovskyi Steppe and the "
     "granite outcrops of Kamiani Mohyly."),
    ("Q12073274", "natural", [("Миколаївська", r"Єланецький степ")], "Yelanets Steppe Nature Reserve",
     "Yelanets Steppe", "steppe",
     "Feather-grass steppe on the slopes of the Yelanets valley in Mykolaiv Oblast, a nature reserve since 1996."),
    ("Q4512747", "natural", [("Волинська", r"Черемський")], "Cheremskyi Nature Reserve", "Cheremskyi reserve",
     "delta", "Lakes, bogs and pine woods of the Polissia lowland in Volyn Oblast, made a nature reserve in 2001."),
    ("Q4213742", "natural", [("АР Крим", r"^Карадазький")], "Karadag Nature Reserve", "Karadag reserve", "peak",
     "An extinct volcano on the Black Sea coast by Koktebel, with sea cliffs, rock arches and a research station "
     "founded in 1914; a nature reserve since 1979."),
    ("Q12123792", "natural", [("Сумська", r"Михайлівська цілина")], "Mykhailivska Tsilyna Nature Reserve",
     "Mykhailivska Tsilyna", "steppe",
     "A patch of never-ploughed meadow steppe in Sumy Oblast, protected since 1928 and a nature reserve since 2009."),
    ("Q4390628", "natural", [("Львівська", r"^Розточчя$")], "Roztochia Nature Reserve", "Roztochia reserve", "forest",
     "Beech and pine forest on the Roztochia hills west of Lviv, run by the Lviv forestry university and protected "
     "since 1984."),
    ("Q4335539", "natural", [("АР Крим", r"^Опукський")], "Opuk Nature Reserve", "Opuk reserve", "coast",
     "Mount Opuk and its cliffs on the south coast of the Kerch peninsula, with steppe slopes, the ruins of an "
     "ancient town and the Ship Rocks islets offshore."),
    ("Q4207875", "natural", [("АР Крим", r"^Казантипський")], "Kazantyp Nature Reserve", "Kazantyp reserve", "coast",
     "Cape Kazantyp on the Azov coast of the Kerch peninsula, a ring of limestone reef ridges with steppe flowers; "
     "protected since 1998."),
    ("Q4309484", "natural", [("АР Крим", r"Март.ян")], "Cape Martyan Nature Reserve", "Cape Martyan", "coast",
     "A small cape near Yalta with Crimean juniper, wild pistachio and strawberry-tree forest above a protected strip "
     "of sea; a reserve since 1973."),
]
# The national nature parks of the cadastre down to 15,000 ha (a full scan of its sheets found no other park that
# large; the 20th largest has 21,311 ha), so the 20 largest are among them. Parks below the cut need no drawing.
# ponytail: smaller parks are not listed; list them if the cut ever falls below 15,000 ha.
PARKS = [
    ("Q1964845", [("Хмельницька", r"Подільські Товтри")], "Podilski Tovtry National Nature Park", "Podilski Tovtry",
     "canyon",
     "Ukraine's largest national park, created in 1996 along the Dniester and its canyons in Khmelnytskyi Oblast, "
     "with the Tovtry limestone ridge, old towns and castles."),
    ("Q25434630", [("Херсонська", r"^Нижньодніпровський$")], "Lower Dnipro National Nature Park", "Lower Dnipro",
     "delta",
     "The lower Dnipro below Kherson, with floodplain forest, channels, islands and reed beds of the Dnipro delta; "
     "created in 2015."),
    ("Q891589", [("Запорізька", r"Приазовський")], "Azov National Nature Park", "Azov park", "coast",
     "Sand spits, lagoons and the Molochnyi estuary on the Sea of Azov coast of Zaporizhzhia Oblast, on a great bird "
     "migration route; created in 2010."),
    ("Q3743102", [("Херсонська", r"Азово-Сиваськ")], "Azov-Syvash National Nature Park", "Azov-Syvash", "coast",
     "The Biriuchyi Island spit and the shallow, salty Syvash lagoons of the Sea of Azov, with steppe, salt flats "
     "and red deer; a national park since 1993."),
    ("Q4215646", [("Івано-Франківська", r"^Карпатський$")], "Carpathian National Nature Park", "Carpathian park",
     "peak",
     "Ukraine's first national park, created in 1980 around Yaremche and reaching up to Hoverla, the country's "
     "highest peak."),
    ("Q1321012", [("Волинська", r"Шацький")], "Shatsk National Nature Park", "Shatsk lakes", "forest",
     "The Shatsk lakes in pine forest near the Polish and Belarusian borders of Volyn Oblast, among them Svitiaz, one "
     "of Ukraine's deepest lakes; created in 1983."),
    ("Q4469611", [("Закарпатська", r"^Ужанський")], "Uzhanskyi National Nature Park", "Uzhanskyi park", "forest",
     "Beech forest and mountain meadows of the upper Uzh valley in the far west of the Ukrainian Carpathians, by the "
     "Polish and Slovak borders; created in 1999."),
    ("Q4420168", [("Закарпатська", r"Синевир")], "Synevyr National Nature Park", "Synevyr", "forest",
     "Carpathian forest in Zakarpattia around Lake Synevyr, the largest mountain lake in Ukraine; created in 1989."),
    ("Q4411701", [("Донецька", r"^Святі Гори")], "Holy Mountains National Nature Park", "Holy Mountains", "forest",
     "Chalk cliffs and pine forest along the Siverskyi Donets around the Sviatohirsk Lavra in Donetsk Oblast; "
     "created in 1997."),
    ("Q12132944", [("Волинська", r"Прип.ять-Стохід")], "Prypiat-Stokhid National Nature Park", "Prypiat-Stokhid",
     "delta",
     "The braided channels, oxbows and wet meadows of the Stokhid and Prypiat in Volyn Oblast, a breeding ground for "
     "water birds; created in 2007."),
    ("Q12501413", [("Львівська", r"Сколівські Бескиди")], "Skole Beskids National Nature Park", "Skole Beskids",
     "forest",
     "Beech and fir forest of the Beskids around Skole in Lviv Oblast, with waterfalls and the rock fortress of "
     "Tustan; created in 1999."),
    ("Q12132939", [("Миколаївська", r"Білобережжя Святослава")], "Sviatoslav's White Coast National Nature Park",
     "Sviatoslav's Coast", "coast",
     "The Kinburn spit and the shores of the Dnipro-Buh estuary in Mykolaiv Oblast, with sandy steppe, salt lakes "
     "and wild orchids; created in 2009."),
    ("Q16722736", [("Волинська", r"Цуманська пуща")], "Tsumanska Pushcha National Nature Park", "Tsumanska Pushcha",
     "forest",
     "Oak, pine and alder forest with lakes and springs around Tsuman in Volyn Oblast, created in 2010."),
    ("Q117974", [("Івано-Франківська", r"^.?Гуцульщина")], "Hutsulshchyna National Nature Park", "Hutsulshchyna",
     "peak",
     "The Carpathian foothills of the Hutsul region around Kosiv, with forest, river valleys and old Hutsul villages; "
     "created in 2002."),
    ("Q4288990", [("Чернігівська", r"^Мезинський")], "Mezyn National Nature Park", "Mezyn park", "forest",
     "The hilly right bank of the Desna in Chernihiv Oblast, with old oak woods and the Mezyn Stone Age site, known "
     "for its dwellings of mammoth bones; created in 2006."),
    ("Q154678", [("Одеська", r"Тузловські лимани")], "Tuzly Lagoons National Nature Park", "Tuzly Lagoons", "coast",
     "A chain of salt lagoons between the Danube and Dniester mouths, cut off from the Black Sea by sandbars, a "
     "stopover for migrating birds; created in 2010."),
    ("Q63284229", [("Рівненська", r"^Нобельський$")], "Nobel National Nature Park", "Nobel park", "delta",
     "Polissia lakes, bogs and forest along the Prypiat and Styr in the north of Rivne Oblast, around Lake Nobel; "
     "created in 2019."),
    ("Q116977273", [("Рівненська", r"Пуща Радзівіла")], "Pushcha Radzivila National Nature Park",
     "Pushcha Radzivila", "forest",
     "A large Polissia forest in the north of Rivne Oblast that once belonged to the Radziwiłł princes, made a "
     "national park in 2022."),
    ("Q12095915", [("Сумська", r"^.?Гетьманський.?$")], "Hetman National Nature Park", "Hetman park", "forest",
     "Floodplain meadows, oxbow lakes and oak woods along the Vorskla near Okhtyrka in Sumy Oblast; created in 2009."),
    ("Q4318770", [("Одеська", r"^Нижньодністровський")], "Lower Dniester National Nature Park", "Lower Dniester",
     "delta",
     "The floodplain of the lower Dniester and its estuary in Odesa Oblast, with flooded forest, reed beds and "
     "lakes; created in 2008."),
    ("Q4290708", [("Донецька", r"^Меотида")], "Meotyda National Nature Park", "Meotyda", None, None),
    ("Q6372740", [("Вінницька", r"Кармелюкове Поділля")], "Karmeliukove Podillia National Nature Park", None, None,
     None),
    ("Q12133699", [("Полтавська", r"Нижньосульськ"), ("Черкаська", r"Нижньосульськ")], "Lower Sula", None, None, None),
    ("Q12088338", [("Запорізька", r"Великий Луг")], "Velykyi Luh", None, None, None),
    ("Q12100595", [("Сумська", r"Деснянсько-Старогутськ")], "Desna-Stara Huta", None, None, None),
    ("Q4315069", [("Львівська", r"Північне Поділля")], "Northern Podillia", None, None, None),
]


def cadastre_areas(source_dir, table):
    """{Wikidata item: hectares} for the reserves or parks of `table`: the largest row whose name (one of a row's first
    three cells) matches the pattern, in each sheet named, summed over the sheets."""
    book = read_xlsx(source_dir / CADASTRE_FILE)
    num = re.compile(r"^\s*(\d+(?:[.,]\d+)?)")
    out = {}
    for item, *rest in table:
        places = rest[0] if isinstance(rest[0], list) else rest[1]
        total = 0.0
        for sheet, pattern in places:
            best = None
            for row in book[sheet]:
                cells = [row[k].strip() for k in sorted(row, key=column) if row[k].strip()]
                for i, cell in enumerate(cells[:3]):
                    if re.search(pattern, cell.strip("«»\"“”„ *")):
                        area = next((float(num.match(v).group(1).replace(",", ".")) for v in cells[i + 1:i + 4]
                                     if num.match(v)), None)
                        if area and (best is None or area > best):
                            best = area
                        break
            if best is None:
                raise ValueError(f"cadastre: no row for {item} /{pattern}/ in {sheet}")
            total += best
        out[item] = round(total, 2)
    return out


# --------------------------------------------------------------------------- 5. monuments of national significance
# Wikidata's designations of the State Register of Immovable Monuments, national significance (architecture,
# archaeology, history, urban planning, monumental art, gardens and parks, science and technology). The Ministry of
# Culture's register (mincult.gov.ua, CC BY 4.0) is the designation itself; Wikidata (CC0) gives positions and
# sitelinks. Each item's region is the OCHA region polygon its point falls in (not its hex's). Ranking: sitelinks, then the older item.
DESIGNATIONS = ("Q45301843", "Q130453959", "Q8516550", "Q130454354", "Q108305779", "Q135191723", "Q135192079")
MONUMENTS_SPARQL = ("SELECT ?s ?c ?sl ?p WHERE { VALUES ?d { " + " ".join(f"wd:{d}" for d in DESIGNATIONS) + " }"
                    " ?s wdt:P1435 ?d ; wikibase:sitelinks ?sl . OPTIONAL { ?s wdt:P625 ?c }"
                    " OPTIONAL { ?s wdt:P361 ?p } }")
MONUMENTS_FILE, MONUMENTS_URL = sparql_file("wikidata_monuments", MONUMENTS_SPARQL)
PER_REGION = 2
# The owner's review, before ranking: never anything glorifying the Soviet or Russian state.
EXCLUDED = {
    "Q902605": "Duga radar: a Soviet military installation",
    "Q972731": "Legendary Tachanka: a Soviet monument to the Red Army's cavalry of the civil war",
    "Q12100452": "Battle for Kyiv in 1943 museum-reserve: a Soviet military memorial",
    "Q12137429": "Hill of Glory, Cherkasy: a Soviet war memorial",
    "Q14825313": "Mius-Front: a Soviet war memorial",
    "Q48953269": "Young Guard memorial: a Soviet propaganda memorial",
    "Q122296552": "'Ukraine to Liberators' memorial: a Soviet war memorial",
    "Q122296053": "Memorial to Soviet soldiers, Zaporizhzhia",
    "Q122295739": "House of the Red Guard headquarters, Zaporizhzhia: a Soviet revolutionary site",
    "Q4411424": "St Nicholas church at Sevastopol's Brotherhood cemetery: a memorial of the Russian imperial army",
    "Q122302989": "Catherine II's milestones: Russian imperial monuments",
    "Q4148085": "Grafska Wharf: the ceremonial pier of the Russian Black Sea Fleet",
    "Q122729211": "Historic Boulevard: Russian imperial and Soviet military memorials in Sevastopol",
    "Q122729222": "Malakhov Kurgan: Russian imperial and Soviet military memorials in Sevastopol",
}
# Added to the candidates by hand: its national designation is missing from Wikidata.
ADDED = {"Q2375603": "Kamianets-Podilskyi Castle (shown with the Tentative List's canyon landscape)"}
# A monument is part of an earlier wonder when its item, or the item it is part of (P361), is one an earlier rule
# shows, or one of these; or when it stands inside a historic centre that is a wonder (within these km of its point).
PART_OF = {"Q242711": "unesco-527", "Q830054": "unesco-527", "Q953715": "unesco-527", "Q8032604": "unesco-1424",
           "Q17095302": "tentative-5423", "Q2660180": "tentative-5423", "Q122727755": "tentative-6426",
           "Q166800": "unesco-1411", "Q122297772": "unesco-1411", "Q1551183": "unesco-1330",
           "Q1774485": "unesco-865"}  # St George's Cathedral, Lviv: part of the Lviv property
CENTRE_KM = {"unesco-865": 1.2, "unesco-1703": 1.5, "tentative-668": 2.5}
# The chosen monuments, in this project's words: name, short, motif, description. A chosen item missing here stops
# the build, so every monument on the map has been looked at.
MONUMENT_TEXT = {
    "Q732489": ("Mariinskyi Palace", "Mariinskyi Palace", "hall",
                "A Baroque palace above the Dnipro in Kyiv, begun in 1752 to a design by Bartolomeo Rastrelli and now "
                "the ceremonial residence of the President of Ukraine."),
    "Q1353643": ("Swallow's Nest", "Swallow's Nest", "castle_rock",
                 "A small neo-Gothic castle of 1912 on the edge of Aurora Cliff at Haspra, between Yalta and Alupka, "
                 "high above the Black Sea."),
    "Q1427503": ("Golden Gate of Kyiv", "Golden Gate", "castle_brick",
                 "The main gate of Yaroslav the Wise's walls of Kyiv, built in the 11th century; its ruins stand inside "
                 "a pavilion of 1982 that shows how the gate may have looked."),
    "Q943794": ("Pidhirtsi Castle", "Pidhirtsi Castle", "castle_brick",
                "A palace-fortress in Lviv Oblast built in 1635-1640 for Hetman Stanisław Koniecpolski, with bastions, "
                "a terraced Italian garden and a Baroque church nearby."),
    "Q772781": ("Yeni-Kale Fortress", "Yeni-Kale", "fortress_river",
                "The ruins of an Ottoman fortress built about 1700 on the shore of the Kerch Strait to guard the way "
                "from the Black Sea into the Sea of Azov."),
    "Q785544": ("Olesko Castle", "Olesko Castle", "castle_rock",
                "A castle on a hill in Lviv Oblast first recorded in the 14th century, birthplace of King Jan III "
                "Sobieski and now a museum of the Lviv Art Gallery."),
    "Q1013472": ("Palanok Castle", "Palanok Castle", "castle_rock",
                 "A castle on a volcanic hill above Mukachevo, rebuilt in the 14th-17th centuries, famous for Ilona "
                 "Zrínyi's three-year defence against the Habsburg army in 1685-1688."),
    "Q140998": ("Ostroh Castle", "Ostroh Castle", "castle_brick",
                "The seat of the Ostrozkyi princes in Rivne Oblast, with its 14th-century Murovana Tower, the New "
                "Tower and the Epiphany Church on a hill above the Viliia."),
    "Q4369380": ("Intercession Cathedral, Kharkiv", "Intercession Cathedral", "domes",
                 "Kharkiv's oldest surviving building, built in 1689 in the Ukrainian Baroque style with three "
                 "domes, next to the monastery of the Intercession."),
    "Q2015425": ("Transfiguration Cathedral, Dnipro", "Transfiguration Cathedral", "domes",
                 "Dnipro's Classical cathedral with its tall dome and bell tower, finished in 1835 on the city's "
                 "Cathedral Square."),
    "Q4423856": ("Slovo Building", "Slovo Building", "constructivist",
                 "A constructivist block of flats built in Kharkiv in 1927-1930 for Ukrainian writers, many of whom "
                 "were arrested and shot in the Stalinist terror of the 1930s."),
    "Q832656": ("Uzhhorod Castle", "Uzhhorod Castle", "castle_brick",
                "A stone castle on a hill above the Uzh, rebuilt by the Drugeth family in the 16th-17th centuries "
                "with four corner bastions; today the Zakarpattia regional museum."),
    "Q1473716": ("Great Synagogue of Lutsk", "Lutsk Synagogue", "castle_brick",
                 "A fortified stone synagogue built in Lutsk in 1626-1629, with a tower and battlements so that it "
                 "could serve in the town's defence."),
    "Q2658050": ("Dubno Castle", "Dubno Castle", "castle_brick",
                 "The castle of the Ostrozkyi princes at Dubno in Rivne Oblast, founded in 1492 on a cape in the "
                 "Ikva marshes, with bastions and a palace of the Lubomirskis."),
    "Q4504808": ("Dominican Church, Ternopil", "Ternopil Cathedral", "baroque_church",
                 "A Late Baroque church with two towers built in Ternopil in 1749-1779 for the Dominicans, now the "
                 "Greek Catholic cathedral of the Immaculate Conception."),
    "Q4463558": ("Holy Trinity Cathedral, Samar", "Samar Trinity Cathedral", "tserkva",
                 "A nine-domed wooden cathedral built in 1775-1778 in Samar by the Cossack master Yakym Pohribniak, "
                 "without a single nail, legend says."),
    "Q2387627": ("Medzhybizh Castle", "Medzhybizh Castle", "castle_brick",
                 "A stone castle where the Buh meets the Buzhok in Khmelnytskyi Oblast, rebuilt in the 16th "
                 "century; the town was also home to the Baal Shem Tov, founder of Hasidism."),
    "Q6403227": ("Khutir Nadia", "Khutir Nadia", "landscape_park",
                 "The farmstead near Kropyvnytskyi where the playwright Ivan Karpenko-Karyi lived and wrote, with his "
                 "house, garden and the trees he planted; a museum-reserve."),
    "Q4081707": ("Bilhorod Kyivskyi", "Bilhorod Kyivskyi", "ruins",
                 "The ramparts of a Kyivan Rus' fortress town founded by Prince Volodymyr in 991 on the Irpin river, "
                 "now the village of Bilohorodka near Kyiv."),
    "Q4240405": ("Exaltation of the Cross Monastery, Poltava", "Poltava Monastery", "monastery",
                 "A Cossack Baroque convent on a hill outside Poltava, founded in 1650, whose cathedral of the "
                 "Exaltation of the Cross has seven domes."),
    "Q12085299": ("Poltava Zemstvo Building", "Poltava Zemstvo", "hall",
                  "Built in 1903-1908 to Vasyl Krychevskyi's design, the first big building of the Ukrainian Art "
                  "Nouveau, with folk ornament in its majolica tiles; now the regional museum."),
    "Q2075617": ("Nikonion", "Nikonion", "ruins",
                 "Remains of an ancient Greek town founded in the 6th century BC on the left bank of the Dniester "
                 "estuary, across the water from Tyras."),
    "Q2629344": ("Berezhany Castle", "Berezhany Castle", "castle_brick",
                 "The castle of the Sieniawski family in Berezhany, Ternopil Oblast, built in 1534-1554 on an island "
                 "in the Zolota Lypa, with a Renaissance chapel."),
    "Q3087789": ("Cathedral of the Resurrection, Ivano-Frankivsk", "Resurrection Cathedral", "baroque_church",
                 "A Baroque church with two towers and a central dome, built in Ivano-Frankivsk in 1752-1763 for the "
                 "Jesuits; now the Greek Catholic cathedral."),
    "Q1571231": ("Halych Castle", "Halych Castle", "castle_rock",
                 "The ruins of a 14th-17th-century castle on a hill above the Dniester at Halych, the town that gave "
                 "the old principality of Galicia its name."),
    "Q2424081": ("Oleksandriia Arboretum", "Oleksandriia", "landscape_park",
                 "A landscape park laid out from 1793 at Bila Tserkva for Countess Oleksandra Branicka, with ponds, "
                 "follies and colonnades; run by the Academy of Sciences."),
    "Q4299085": ("Mohyla Mechetna", "Mohyla Mechetna", "mound",
                 "The highest point of the Donets ridge and of Luhansk Oblast, 367 m, crowned by an ancient burial "
                 "mound in the steppe."),
    "Q187699": ("Lutsk Brotherhood Church of the Holy Cross", "Lutsk Brotherhood", "domes",
                "The church of the Orthodox brotherhood of Lutsk, built in the 17th century in the old town, where "
                "the brotherhood also ran a school and a hospital."),
    "Q1327066": ("Transfiguration Cathedral, Zhytomyr", "Zhytomyr Cathedral", "domes",
                 "Zhytomyr's Orthodox cathedral of the Transfiguration, built in 1866-1874 with five domes in the "
                 "city centre."),
    "Q4178404": ("Zhvanets Castle", "Zhvanets Castle", "fortress_river",
                 "A ruined castle tower above the Dniester at Zhvanets in Khmelnytskyi Oblast, facing Khotyn across "
                 "the river; the Cossacks besieged the Polish camp here in 1653."),
    "Q4800841": ("Intercession Cathedral, Okhtyrka", "Okhtyrka Cathedral", "domes",
                 "A Baroque cathedral with five domes on a hill at Okhtyrka in Sumy Oblast, built in 1753-1768."),
    "Q12143967": ("Transfiguration Cathedral, Bolhrad", "Bolhrad Cathedral", "domes",
                  "The cathedral of Bolhrad in Odesa Oblast, built in 1833-1838 for the Bulgarian settlers who "
                  "founded the town in southern Bessarabia."),
    "Q12168504": ("Church of the Presentation, Beryslav", "Beryslav Church", "domes",
                  "A Classical church of the late 18th century in Beryslav on the high right bank of the Dnipro, "
                  "Kherson Oblast."),
    "Q12170034": ("Olha Kobylianska Theatre", "Chernivtsi Theatre", "opera",
                  "Chernivtsi's theatre, built in 1904-1905 by the Viennese architects Fellner and Helmer, with a "
                  "sculpted front and a bust of Schiller; named after the writer Olha Kobylianska."),
    "Q4104846": ("St Basil's Church, Ovruch", "St Basil's, Ovruch", "domes",
                 "A 12th-century church of the Kyivan Rus' prince Riuryk Rostyslavych at Ovruch, Zhytomyr Oblast, "
                 "rebuilt on its old walls in 1907-1909."),
    "Q4320534": ("St Nicholas Cathedral, Nizhyn", "Nizhyn Cathedral", "domes",
                 "A Cossack Baroque cathedral of 1658-1668 in Nizhyn, Chernihiv Oblast, with five domes, one of the "
                 "first stone churches of the Hetmanate."),
    "Q4463567": ("Holy Trinity Cathedral, Sumy", "Sumy Cathedral", "domes",
                 "Sumy's cathedral, built in 1902-1914 in the Classical style with a great dome and a tall bell "
                 "tower, on the city's central square."),
    "Q7288415": ("St George's Cathedral, Kaniv", "Kaniv Cathedral", "domes",
                 "A stone cathedral built in 1144 by Prince Vsevolod Olhovych at Kaniv on the Dnipro, later rebuilt "
                 "in the Baroque style; Taras Shevchenko lay in state here."),
    "Q12170025": ("Chernivtsi City Hall", "Chernivtsi City Hall", "spire",
                  "The town hall on Chernivtsi's Central Square, built in 1843-1847 with a tall tower from which a "
                  "trumpeter plays a tune every day at noon."),
    "Q4211337": ("Kamianska Sich", "Kamianska Sich", "cossack_fort",
                 "The site of a Zaporozhian Sich by the Dnipro in Kherson Oblast, where the Cossacks lived in exile "
                 "after Hetman Mazepa's rising, in 1709-1711 and 1728-1734."),
    "Q4211418": ("Kamianske Hillfort", "Kamianske Hillfort", "mound",
                 "The earth ramparts of a vast Scythian town of the 5th-3rd centuries BC on the Dnipro near "
                 "Kamianka-Dniprovska, a centre of their iron working."),
    "Q4238477": ("Krasnohirskyi Monastery", "Krasnohirskyi Monastery", "monastery",
                 "An Orthodox convent on the Red Hill at Zolotonosha in Cherkasy Oblast, known since the 17th "
                 "century, with churches of the 18th to the early 20th century."),
    "Q4411438": ("Transfiguration Cathedral, Vinnytsia", "Vinnytsia Cathedral", "baroque_church",
                 "Built in 1758-1761 as the church of a Dominican monastery in the walled 'Mury' quarter of "
                 "Vinnytsia, now the Orthodox cathedral."),
    "Q4505075": ("St Nicholas Church, Vinnytsia", "Vinnytsia St Nicholas", "tserkva",
                 "A wooden church built in 1746 on the bank of the Southern Buh in Vinnytsia, with tiered roofs in "
                 "the Podillia folk style."),
    "Q12085263": ("Kochubei House, Baturyn", "Kochubei House", "brickhall",
                  "The brick house of the 17th century that belonged to Vasyl Kochubei, general judge of the "
                  "Hetmanate, in Baturyn, the hetmans' capital; now a museum."),
    "Q4186919": ("Zaporizhzhia Regional Museum", "Zaporizhzhia Museum", "hall",
                 "The regional museum of Zaporizhzhia, founded in 1921, in a building listed as an architectural "
                 "monument; its collections reach from the Scythians to the Cossacks."),
    "Q4425961": ("Nativity Cathedral, Kropyvnytskyi", "Kropyvnytskyi Cathedral", "domes",
                 "A Classical church of the early 19th century in Kropyvnytskyi, built for the town's Greek "
                 "merchants and known as the Greek church."),
    "Q12151121": ("St Nicholas Greek Church, Mykolaiv", "Mykolaiv Greek Church", "domes",
                  "A Classical church built in 1817 for the Greek community of Mykolaiv, the oldest church in the "
                  "city."),
    "Q20719686": ("Church of Saints Peter and Paul, Sevastopol", "Peter and Paul Church", "hall",
                  "A church built in 1840-1844 in the form of an ancient Greek temple, ringed by Doric columns, on "
                  "one of Sevastopol's central hills."),
    "Q4306165": ("Nemyrovych-Danchenko Estate Museum", "Neskuchne estate", "hall",
                 "The manor at Neskuchne in Donetsk Oblast where the theatre director Volodymyr Nemyrovych-Danchenko "
                 "spent his summers and wrote; a museum since 1993."),
    "Q12168598": ("Church of the Dormition, Osynove", "Osynove Church", "domes",
                  "A village church of the Dormition at Osynove in the north of Luhansk Oblast, listed as an "
                  "architectural monument of national significance."),
    "Q30017836": ("St Nicholas Cathedral, Ochakiv", "Ochakiv Cathedral", "domes",
                  "Ochakiv's Orthodox cathedral, built in the early 19th century from a former Ottoman mosque of the "
                  "fortress town at the mouth of the Dnipro estuary."),
    "Q19688965": ("Mosaics of School No. 5, Donetsk", "Donetsk school mosaics", "brickhall",
                  "Nine mosaic panels made in 1965-1966 on the walls of a Donetsk school by artists led by H. Synytsia, "
                  "showing the nature and working people of the region."),
    "Q122729194": ("Tower of the Winds, Sevastopol", "Tower of the Winds", "spire",
                   "A small octagonal tower of 1849 in Sevastopol, modelled on the Tower of the Winds in Athens, "
                   "built to ventilate the stacks of the city's old library."),
}

# ------------------------------------------------------------------------------------------------ 6. universities
ENTRANTS_FILE = "mon_entrants_2012_2020.csv"
ENTRANTS_URL = ("https://data.gov.ua/dataset/caa6a9a2-16b9-491d-8a49-6fa64ef770ed/resource/"
                "ae7b629b-f3e4-430d-92c6-3e3a8174e1d3/download/"
                "dani-shchodo-faktichnogo-priiomu-za-spetsialnostiami-u-zakladakh-vishchoyi-osviti.csv")
ENTRANTS_YEAR = 2019
TOP_UNIVERSITIES = 10
# The Ministry's region names (its `region_name`) -> region abbreviations.
MON_REGIONS = {"ВІННИЦЬКА": "VIN", "ВОЛИНСЬКА": "VOL", "ДНІПРОПЕТРОВСЬКА": "DNI", "ДОНЕЦЬКА": "DON",
               "ЖИТОМИРСЬКА": "ZHY", "ЗАКАРПАТСЬКА": "ZAK", "ЗАПОРІЗЬКА": "ZAP", "ІВАНО-ФРАНКІВСЬКА": "IVF",
               "КИЇВСЬКА": "KYO", "КІРОВОГРАДСЬКА": "KIR", "ЛУГАНСЬКА": "LUH", "ЛЬВІВСЬКА": "LVI",
               "МИКОЛАЇВСЬКА": "MYK", "ОДЕСЬКА": "ODE", "ПОЛТАВСЬКА": "POL", "РІВНЕНСЬКА": "RIV", "СУМСЬКА": "SUM",
               "ТЕРНОПІЛЬСЬКА": "TER", "ХАРКІВСЬКА": "KHA", "ХЕРСОНСЬКА": "KHE", "ХМЕЛЬНИЦЬКА": "KHM",
               "ЧЕРКАСЬКА": "CHK", "ЧЕРНІВЕЦЬКА": "CHV", "ЧЕРНІГІВСЬКА": "CHN", "М.КИЇВ": "KYV"}
# The chosen universities by the Ministry's institution id: Wikidata item, current name, short, motif, description,
# and a settlement (OCHA gazetteer code) where the university stood in 2019 if Wikidata's point is elsewhere.
UNIVERSITIES = {
    "41": ("Q84151", "Taras Shevchenko National University of Kyiv", "Kyiv University", "university_red",
           "Ukraine's leading classical university, founded in 1834, whose red main building on Volodymyrska Street "
           "is one of Kyiv's landmarks.", None),
    "174": ("Q85449", "Ihor Sikorskyi Kyiv Polytechnic Institute", "Kyiv Polytechnic", "redhall",
            "Ukraine's largest technical university, founded in 1898, on a park campus in western Kyiv; named after "
            "the aircraft designer Ihor Sikorskyi, its graduate.", None),
    "97": ("Q1817355", "Lviv Polytechnic National University", "Lviv Polytechnic", "hall",
           "One of the oldest engineering schools in Central Europe, founded in 1844 as a technical academy, with a "
           "neo-Renaissance main building of the 1870s.", None),
    "282": ("Q80207", "Ivan Franko National University of Lviv", "Lviv University", "hall",
            "Founded in 1661, one of the oldest universities in Central Europe; its main building is the former "
            "Galician Diet of 1881, facing Ivan Franko Park.", None),
    "62": ("Q1458695", "Vasyl Karazin Kharkiv National University", "Karazin University", "spire",
           "Founded in 1804 on the initiative of the scholar Vasyl Karazin, the oldest university of eastern Ukraine, "
           "on Freedom Square in Kharkiv.", None),
    "7": ("Q4315124", "National University of Life and Environmental Sciences of Ukraine", "Life Sciences University",
          "hall",
          "Ukraine's main university of farming, forestry and veterinary science, in the Holosiiv woods of Kyiv; it "
          "traces its roots to 1898.", None),
    "183": ("Q2387454", "Kyiv Aviation University", "Aviation University", "hall",
            "Founded in 1933 as an aviation institute, it trains pilots, engineers and air-traffic controllers on a "
            "campus in Kyiv's Solomianskyi district.", None),
    "196": ("Q694219", "State University of Trade and Economics", "Trade University", "hall",
            "Kyiv's university of trade, economics and law, founded in 1946 and until 2022 the Kyiv National "
            "University of Trade and Economics.", None),
    "104": ("Q1164068", "National Technical University \"Kharkiv Polytechnic Institute\"", "Kharkiv Polytechnic",
            "redhall",
            "Founded in 1885 as the Kharkiv Technological Institute, one of the oldest engineering universities in "
            "Ukraine.", None),
    "61": ("Q1551183", "Yurii Fedkovych Chernivtsi National University", "Chernivtsi University", None, None, None),
    "341": ("Q1131169", "Vasyl Stefanyk Carpathian National University", "Carpathian University", "hall",
            "Ivano-Frankivsk's classical university, founded in 1940 as a teachers' institute and named after the "
            "writer Vasyl Stefanyk.", None),
    "20": ("Q4111614", "Mykola Pyrohov Vinnytsia National Medical University", "Vinnytsia Medical", "hall",
           "Vinnytsia's medical university, named after the surgeon Mykola Pyrohov, who spent his last years on his "
           "estate by the city.", None),
    "44": ("Q43659", "Lesia Ukrainka Volyn National University", "Volyn University", "hall",
           "Lutsk's classical university, founded in 1940 as a teachers' institute and named after the poet Lesia "
           "Ukrainka, who grew up in Volyn.", None),
    "111": ("Q1989628", "Oles Honchar Dnipro National University", "Dnipro University", "hall",
            "The classical university of Dnipro, founded in 1918 and named after the writer Oles Honchar, one of its "
            "graduates.", None),
    "42": ("Q4377610", "Pryazovskyi State Technical University", "Pryazovskyi University", "hall",
           "Mariupol's technical university, founded in 1930 as a metallurgical institute for the city's steelworks; "
           "it moved to Dnipro in 2022.", None),
    "229": ("Q12104644", "Polissia National University", "Polissia University", "hall",
            "Zhytomyr's university of farming, forestry and veterinary science, founded in 1922 and formerly Zhytomyr "
            "National Agroecological University.", None),
    "207": ("Q4469637", "Uzhhorod National University", "Uzhhorod University", "hall",
            "The main university of Zakarpattia, founded in Uzhhorod in 1945, with faculties from medicine to "
            "Hungarian studies.", None),
    "73": ("Q4186920", "Zaporizhzhia National University", "Zaporizhzhia University", "hall",
           "Zaporizhzhia's classical university, founded in 1930 as a teachers' institute in the city of the "
           "DniproHES dam.", None),
    "362": ("Q12086829", "Bila Tserkva National Agrarian University", "Bila Tserkva Agrarian", "hall",
            "An agricultural university in Bila Tserkva, the largest in Kyiv Oblast by 2019 entrants, tracing its "
            "roots to 1920.", None),
    "90": ("Q4221598", "Central Ukrainian National Technical University", "Central Ukrainian Technical", "hall",
           "Kropyvnytskyi's technical university, which grew from an institute of farm machinery and trains "
           "engineers for the farming region around it.", None),
    "21": ("Q1960862", "Volodymyr Dahl East Ukrainian National University", "East Ukrainian University", "hall",
           "Named after the lexicographer Volodymyr Dahl, born in Luhansk; it moved from Luhansk to Sievierodonetsk in "
           "2014, where the map shows it, and to Kyiv in 2022.", "UA4412011001"),
    "105": ("Q348791", "Admiral Makarov National University of Shipbuilding", "Shipbuilding University", "hall",
            "Mykolaiv's university of shipbuilding and marine engineering, founded in 1920 in a city that has built "
            "ships since the 18th century.", None),
    "192": ("Q4314963", "National University \"Odesa Law Academy\"", "Odesa Law Academy", "hall",
            "A law university in Odesa that traces its roots to the law department of the Richelieu Lyceum, opened in "
            "1847.", None),
    "225": ("Q15008084", "Yurii Kondratiuk Poltava Polytechnic National University", "Poltava Polytechnic", "hall",
            "Poltava's technical university, founded in 1930 and named after Yurii Kondratiuk, the self-taught space "
            "flight pioneer born in Poltava.", None),
    "9": ("Q4315125", "National University of Water and Environmental Engineering", "Water University", "hall",
          "Rivne's university of water management, land reclamation, building and the environment, which traces its "
          "roots to 1915.", None),
    "168": ("Q4446047", "Sumy State University", "Sumy University", "spire",
            "The main university of Sumy, founded in 1948 as a branch of the Kharkiv Polytechnic Institute.", None),
    "171": ("Q4456097", "West Ukrainian National University", "West Ukrainian University", "hall",
            "Ternopil's university of economics, law and computing, founded in 1966 and formerly Ternopil National "
            "Economic University.", None),
    "48": ("Q4497356", "Kherson State University", "Kherson University", "hall",
           "Kherson's classical university, founded in 1917 as a teachers' institute; it worked from Ivano-Frankivsk "
           "while Kherson was occupied in 2022.", None),
    "138": ("Q23985", "Khmelnytskyi National University", "Khmelnytskyi University", "hall",
            "The main university of Khmelnytskyi, founded in 1962 as a technological institute.", None),
    "88": ("Q3700286", "Pavlo Tychyna Uman State Pedagogical University", "Uman Pedagogical", "hall",
           "A teachers' university in Uman, founded in 1930 and named after the poet Pavlo Tychyna; the largest in "
           "Cherkasy Oblast by 2019 entrants.", None),
    "140": ("Q4513533", "Chernihiv Polytechnic National University", "Chernihiv Polytechnic", "hall",
            "Chernihiv's technical university, founded in 1960 as a branch of the Kyiv Polytechnic Institute.", None),
}

# --------------------------------------------------------------------------------------- 7. curated landmarks
CURATED_MAX = 12
# (Wikidata item, name, short, motif, description): famous places none of the rules above shows.
CURATED = [
    ("Q914907", "Khortytsia Island", "Khortytsia", "cossack_fort",
     "The largest island on the Dnipro, at Zaporizhzhia, where the Zaporozhian Cossacks had their first Sich in the "
     "16th century; a national reserve with a rebuilt Cossack fortress."),
    ("Q1246092", "Lviv Opera House", "Lviv Opera", "opera",
     "Lviv's opera and ballet theatre, opened in 1900 to designs by Zygmunt Gorgolewski, with a richly sculpted front "
     "at the head of Svobody Avenue."),
    ("Q1857990", "Pyrohiv Museum of Folk Architecture", "Pyrohiv", "tserkva",
     "An open-air museum in the south of Kyiv with some 300 wooden houses, churches and windmills brought from every "
     "region of Ukraine."),
    ("Q1595364", "Pochaiv Lavra", "Pochaiv Lavra", "monastery",
     "An Orthodox monastery on a hill above Pochaiv in Ternopil Oblast, with the Baroque Dormition Cathedral of "
     "1771-1783 and its tall bell tower."),
    ("Q141012", "Khotyn Fortress", "Khotyn Fortress", "fortress_river",
     "A stone fortress on a cliff over the Dniester at Khotyn, rebuilt in the 13th-15th centuries, where Polish and "
     "Cossack armies held off the Ottomans in 1621."),
    ("Q1866166", "Lubart's Castle", "Lutsk Castle", "castle_brick",
     "The brick castle of Lutsk, built in the 14th century by Prince Liubart of Lithuania and Volhynia, its walls and "
     "three towers around the cathedral yard."),
    ("Q3917633", "Independence Monument", "Independence Monument", "column_statue",
     "A column topped by the figure of a woman holding a guelder-rose branch, put up on Kyiv's Maidan Nezalezhnosti "
     "in 2001 for ten years of independence."),
    ("Q177817", "Pip Ivan Observatory", "White Elephant", "observatory",
     "A stone astronomical and weather observatory built in 1938 on the 2,028 m summit of Pip Ivan in Chornohora, "
     "known as the White Elephant."),
]

# ------------------------------------------------------------------------------------------ Wikidata items
# One query for every item the tables above name (positions, English labels, sitelinks).
ITEM_IDS = sorted({t[4] for t in TENTATIVE} | {s[0] for s in STRICT} | {p[0] for p in PARKS}
                  | {u[0] for u in UNIVERSITIES.values()} | {c[0] for c in CURATED} | set(ADDED),
                  key=lambda q: int(q[1:]))
ITEMS_SPARQL = ("SELECT ?s ?c ?sl WHERE { VALUES ?s { " + " ".join(f"wd:{q}" for q in ITEM_IDS) + " }"
                " ?s wikibase:sitelinks ?sl . OPTIONAL { ?s wdt:P625 ?c } }")
ITEMS_FILE, ITEMS_URL = sparql_file("wikidata_wonder_items", ITEMS_SPARQL)
# Hand positions where Wikidata has none: the settlement (OCHA gazetteer code) the park is run from.
AT_SETTLEMENT = {"Q116977273": "UA5608015022"}  # Pushcha Radzivila: Rokytne, Rivne Oblast


# ------------------------------------------------------------------------------------------------ inputs
def register_inputs(source):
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
    source("unesco_tentative", "UNESCO Tentative List: Ukraine", "UNESCO World Heritage Centre",
           "https://whc.unesco.org/en/tentativelists/state=ua", "Facts as published by UNESCO", "As of 2026",
           ["Tentative List wonders"],
           "The 17 sites Ukraine has submitted for the World Heritage List, with the year each was submitted. Each is "
           "shown at one site in Ukraine; the Sudak fortress stands for two entries.", {})
    source("wikidata_wonders", "Wikidata: wonder sites in Ukraine", "Wikidata contributors",
           "https://www.wikidata.org/", "CC0", "Retrieved {retrieved}",
           ["Positions of the Tentative List sites, reserves, parks, universities and landmarks",
            "Monuments of national significance and their Wikimedia pages"],
           "Coordinates of the sites the wonder rules name, and every item with a heritage designation of national "
           "significance in Ukraine with its coordinates and the number of Wikipedia and other Wikimedia pages about "
           "it.", {ITEMS_FILE: ITEMS_URL, MONUMENTS_FILE: MONUMENTS_URL})
    source("mincult_register", "State Register of Immovable Monuments of Ukraine: national significance",
           "Ministry of Culture and Strategic Communications of Ukraine",
           "https://mincult.gov.ua/kulturna-spadshchyna/derzhavnyy-reiestr-nerukhomykh-pam-iatok-ukrainy/",
           "CC BY 4.0", "Lists by region, 2023-2026", ["Which monuments are of national significance"],
           "The register's lists of monuments of national significance, one per region: the designation each "
           "monument wonder holds.", {})
    source("mepr_cadastre", "State cadastre of the nature reserve fund", "Ministry of Environmental Protection and "
           "Natural Resources of Ukraine, via data.gov.ua", "https://data.gov.ua/dataset/b82cd3eb-7e9c-49cd-9f26-8fb28ab3dd4e",
           "CC BY 4.0", "As of 1 January 2025", ["Areas of the strict reserves and national nature parks"],
           "Every protected territory by region, with its category and area in hectares. Crimea's and Sevastopol's "
           "lists are as of 2014.", {CADASTRE_FILE: CADASTRE_URL})
    source("mon_entrants", "Admissions to higher education by specialty, 2012-2020", "Ministry of Education and "
           "Science of Ukraine (EDEBO), via data.gov.ua", "https://data.gov.ua/dataset/caa6a9a2-16b9-491d-8a49-6fa64ef770ed",
           "Creative Commons Attribution (data.gov.ua)", "2019 admissions", ["Universities by full-time entrants"],
           "Students admitted to each institution by year, specialty and mode of study. The map counts full-time "
           "entrants (state-funded and fee-paying) of 2019 by institution, without its separate branches.",
           {ENTRANTS_FILE: ENTRANTS_URL})


# ------------------------------------------------------------------------------------------------ the document
def km(a, b):
    """Great-circle km between two (lon, lat)."""
    (lo1, la1), (lo2, la2) = (map(math.radians, p) for p in (a, b))
    h = math.sin((la2 - la1) / 2) ** 2 + math.cos(la1) * math.cos(la2) * math.sin((lo2 - lo1) / 2) ** 2
    return 12742 * math.asin(math.sqrt(h))


def wikidata_items(source_dir):
    """{item: (lon, lat) or None} for the items the tables name."""
    out = {}
    for b in bindings(source_dir, ITEMS_FILE):
        out[qid(b)] = out.get(qid(b)) or point(b)
    return out


def settlement(source_dir, code):
    with (source_dir / "gazetteer_adm4.csv").open(encoding="utf-8-sig", newline="") as f:
        for r in csv.DictReader(f):
            if r["ADM4_PCODE"] == code:
                return float(r["ADM4_RP_LON"]), float(r["ADM4_RP_LAT"])
    raise ValueError(f"no settlement {code} in the gazetteer")


def university_entrants(source_dir):
    """{institution id: (full-time entrants in ENTRANTS_YEAR, region abbreviation)}, branches left out."""
    total, region = defaultdict(int), {}
    with (source_dir / ENTRANTS_FILE).open(encoding="cp1251", newline="") as f:
        for r in csv.DictReader(f, delimiter=";"):
            if r["year"] != str(ENTRANTS_YEAR) or r["university_parent_id"]:
                continue
            abbr = MON_REGIONS.get(r["region_name"].replace(" ОБЛАСТЬ", "").strip())
            if abbr:
                total[r["university_id"]] += int(r["entrant_fulltime_budget"] or 0) + int(r["entrant_fulltime_contract"] or 0)
                region[r["university_id"]] = abbr
    return {u: (n, region[u]) for u, n in total.items()}


def monument_candidates(source_dir):
    """{item: {"at": (lon, lat), "sl": sitelinks, "parts": {items it is part of}}} with a position."""
    out = {}
    for b in bindings(source_dir, MONUMENTS_FILE):
        it = out.setdefault(qid(b), {"at": None, "sl": int(b["sl"]["value"]), "parts": set()})
        it["at"] = it["at"] or point(b)
        if "p" in b:
            it["parts"].add(qid(b, "p"))
    return {q: it for q, it in out.items() if it["at"]}


def choose_monuments(candidates, where, region_of, used, centres, log):
    """The PER_REGION monuments of each region with the most sitelinks, after the review (EXCLUDED), passing over
    those an earlier wonder holds. Returns [(item, sitelinks, region rank, place)] by sitelinks."""
    by_region = defaultdict(list)
    for q, it in candidates.items():
        if q in EXCLUDED:
            log.append(f"left out {q}: {EXCLUDED[q]}")
            continue
        held = next((x for x in [q, *sorted(it["parts"])] if x in used or x in PART_OF), None)
        near = next((w for w, (at, r) in centres.items() if km(it["at"], at) <= r), None)
        if held or near:
            if it["sl"] >= 5:
                log.append(f"passed over {q} ({it['sl']}): part of {PART_OF.get(held) or used.get(held) or near}")
            continue
        at = where.place(*it["at"])
        if at:  # a point just off the coast (Yeni-Kale) takes its land hex's region
            region = region_of(*it["at"]) or at["state"]
            by_region[region].append((q, it["sl"], region))
    out = []
    for rows in by_region.values():
        rows.sort(key=lambda r: (-r[1], int(r[0][1:])))
        out += [(q, sl, k, at) for k, (q, sl, at) in enumerate(rows[:PER_REGION], 1)]
    return sorted(out, key=lambda r: (-r[1], int(r[0][1:])))


def wonders_doc(source_dir, where, region_of):
    """wonders.json. `where` places a point on the map; `region_of(lon, lat)` is the region abbreviation of the OCHA
    polygon a point falls in (None outside Ukraine), which ranks the monuments by region."""
    items = wikidata_items(source_dir)
    rows, used, log = [], {}, []  # used: item -> wonder id holding it

    def add(wid, name, short, kind, rule, rank, metrics, motif, description, lonlat, curated=False):
        if not (motif and description):
            raise ValueError(f"{wid} {name}: no motif or description")
        at = where.place(*lonlat, settle=False)  # a point by the shore keeps its spot; its hex is the nearest land
        if at is None:
            raise ValueError(f"{name} has no land hex within reach")
        # its region is the OCHA polygon its point falls in (rule 1); the hex's owner where the point is just offshore
        at["state"] = region_of(*lonlat) or at["state"]
        rows.append(dict(id=wid, name=name, short=short, kind=kind, rule=rule, rank=rank, metrics=metrics, motif=motif,
                         description=description, **at, cells=None, curated=curated, _at=lonlat))

    def position(q):
        at = items.get(q) or (settlement(source_dir, AT_SETTLEMENT[q]) if q in AT_SETTLEMENT else None)
        if at is None:
            raise ValueError(f"{q}: no position")
        return at

    # 1. World Heritage, alphabetical
    props = sorted(unesco_properties(source_dir), key=lambda p: short_name(p[0], p[1]).casefold())
    for k, (uid, name, lon, lat, year, component, its) in enumerate(props, 1):
        name = NAMES.get(uid, name)
        for q in its:
            used[q] = f"unesco-{uid}"
        add(f"unesco-{uid}", name, short_name(uid, name), "landmark" if uid != "1133" else "natural",
            "world_heritage", k, {"inscribed": year, "unesco_id": uid, **({"component": component} if component else {})},
            MOTIF[uid], DESCRIPTION[uid], (lon, lat))
    n_heritage = len(rows)
    # 2. Tentative List, alphabetical
    for k, (ids, year, name, short, q, component, kind, motif, text) in enumerate(
            sorted(TENTATIVE, key=lambda t: t[3].casefold()), 1):
        used[q] = f"tentative-{ids[0]}"
        add(f"tentative-{ids[0]}", name, short, kind, "tentative", k,
            {"submitted": year, "unesco_id": ids[0], **({"unesco_ids": list(ids)} if len(ids) > 1 else {}),
             **({"component": component} if component else {}), "qid": q}, motif, text, position(q))
    # 6-7 hold their items before the monuments are ranked, so no monument repeats a university or a landmark
    entrants = university_entrants(source_dir)
    ranked = sorted(entrants, key=lambda u: (-entrants[u][0], int(u)))
    chosen = ranked[:TOP_UNIVERSITIES]
    covered = {entrants[u][1] for u in chosen}
    for abbr in sorted(set(MON_REGIONS.values()) - covered):
        chosen.append(next(u for u in ranked if entrants[u][1] == abbr))
    missing = [u for u in chosen if u not in UNIVERSITIES]
    if missing:
        raise ValueError(f"universities with no entry: {missing}")
    for u in chosen:  # a university whose main building an earlier rule shows (Chernivtsi) is shown there
        q = UNIVERSITIES[u][0]
        used.setdefault(q, PART_OF.get(q, f"university-{u}"))
    if len(CURATED) > CURATED_MAX:
        raise ValueError("too many hand-picked landmarks")
    for c in CURATED:
        if c[0] in used:
            raise ValueError(f"hand-picked {c[1]} is already {used[c[0]]}")
        used[c[0]] = f"landmark-{c[0]}"
    # 3. strict reserves and 4. national parks, by the cadastre's area
    for rule, table, kinds, top in (("strict_reserve", STRICT, None, None), ("national_park", PARKS, None, 20)):
        areas = cadastre_areas(source_dir, table)
        listed = sorted(table, key=lambda t: -areas[t[0]])
        if top:
            listed = listed[:top]
        k = 0
        for t in listed:
            q = t[0]
            if q in used:
                log.append(f"{rule}: {q} is shown as {used[q]}")
                continue
            k += 1
            name, short, motif, text = (t[3], t[4], t[5], t[6]) if rule == "strict_reserve" else t[2:]
            kind = t[1] if rule == "strict_reserve" else "natural"
            wid = f"{'reserve' if rule == 'strict_reserve' else 'park'}-{q}"
            used[q] = wid
            add(wid, name, short, kind, rule, k, {"area_ha": areas[q], "year": CADASTRE_YEAR, "qid": q}, motif, text,
                position(q))
    # 5. monuments
    centres = {w["id"]: (w["_at"], CENTRE_KM[w["id"]]) for w in rows if w["id"] in CENTRE_KM}
    candidates = monument_candidates(source_dir)
    for q in ADDED:
        candidates.setdefault(q, {"at": items[q], "sl": 0, "parts": set()})
    monuments = choose_monuments(candidates, where, region_of, used, centres, log)
    missing = [(q, sl, region) for q, sl, _, region in monuments if q not in MONUMENT_TEXT]
    if missing:
        raise ValueError(f"monuments with no text: {missing}")
    for k, (q, sl, region_rank, _) in enumerate(monuments, 1):
        name, short, motif, text = MONUMENT_TEXT[q]
        used[q] = f"monument-{q}"
        add(f"monument-{q}", name, short, "landmark", "monument", k,
            {"sitelinks": sl, "region_rank": region_rank, "qid": q}, motif, text, candidates[q]["at"])
    # 6. universities, by entrants
    shown = [u for u in chosen if used[UNIVERSITIES[u][0]] == f"university-{u}"]
    for u in chosen:
        if u not in shown:
            log.append(f"university {u} is shown as {used[UNIVERSITIES[u][0]]}")
    for k, u in enumerate(sorted(shown, key=lambda u: -entrants[u][0]), 1):
        q, name, short, motif, text, at = UNIVERSITIES[u]
        lonlat = settlement(source_dir, at) if at else position(q)
        add(f"university-{u}", name, short, "university", "university", k,
            {"entrants": entrants[u][0], "year": ENTRANTS_YEAR, "qid": q, "edebo_id": u}, motif, text, lonlat)
        if rows[-1]["state"] != entrants[u][1]:
            raise ValueError(f"{name} stands in {rows[-1]['state']}, the Ministry files it in {entrants[u][1]}")
    # 7. hand-picked landmarks, alphabetical
    for k, (q, name, short, motif, text) in enumerate(sorted(CURATED, key=lambda c: c[2].casefold()), 1):
        add(f"landmark-{q}", name, short, "landmark", "landmark", k, {"qid": q}, motif, text, position(q), curated=True)
    for w in rows:
        del w["_at"]
    for line in log:
        print("    wonders review:", line)
    count = {r: sum(w["rule"] == r for w in rows) for r in
             ("world_heritage", "tentative", "strict_reserve", "national_park", "monument", "university", "landmark")}
    print(f"    wonders: {len(rows)} ({', '.join(f'{r} {n}' for r, n in count.items())})")
    return {"version": 1, "vintage": vintage(source_dir), "national": {},
            "sources": ["wikidata_unesco", "unesco_tentative", "mepr_cadastre", "wikidata_wonders", "mincult_register",
                        "mon_entrants"],
            "rules": rules(n_heritage, count), "wonders": rows}


def vintage(source_dir):
    from .ukraine_layers import retrieved
    return {"world_heritage": "UNESCO World Heritage List, via Wikidata, retrieved " + retrieved(source_dir, UNESCO_FILE),
            "tentative": "UNESCO Tentative List for Ukraine, as of 2026",
            "reserves": "State cadastre of the nature reserve fund, 1 January 2025",
            "monuments": "Wikidata, retrieved " + retrieved(source_dir, MONUMENTS_FILE),
            "universities": f"Ministry of Education admissions, {ENTRANTS_YEAR}"}


def rules(n_heritage, count):
    return [
        {"id": "world_heritage", "tile": "World Heritage", "kind": "landmark", "kinds": ["natural", "landmark"], "listed": "UNESCO World Heritage Site",
         "title": "World Heritage", "label": f"One of Ukraine's {n_heritage} World Heritage properties",
         "text": f"Ukraine's {n_heritage} UNESCO World Heritage properties, in alphabetical order. Those shared with "
                 "other countries are each shown at one site in Ukraine."},
        {"id": "tentative", "tile": "Tentative List", "kind": "landmark", "kinds": ["natural", "landmark"], "listed": "On UNESCO's Tentative List",
         "title": "Tentative List", "label": "On Ukraine's UNESCO Tentative List",
         "text": "The 17 sites Ukraine has put forward for the World Heritage List, in alphabetical order. Those "
                 "shared with other countries are shown at one site in Ukraine, and the Sudak fortress stands for two."},
        {"id": "strict_reserve", "tile": "reserves", "kind": "natural", "kinds": ["habitat", "natural"], "measure": "area_ha",
         "measure_name": "hectares", "measure_by": "area", "title": "Strict nature reserves",
         "label": "A biosphere or nature reserve, the strictest protection",
         "text": f"Ukraine's 5 biosphere reserves and 19 nature reserves, the strictest protected land, by area in "
                 f"the state cadastre of 1 January 2025. Askania-Nova is shown with the Tentative List, so "
                 f"{count['strict_reserve']} appear here."},
        {"id": "national_park", "tile": "national parks", "kind": "natural", "kinds": ["natural"], "measure": "area_ha", "measure_name": "hectares",
         "measure_by": "area", "title": "National nature parks", "label": "One of Ukraine's 20 largest national parks",
         "text": "The 20 largest of Ukraine's national nature parks, by area in the state cadastre of 1 January 2025."},
        {"id": "monument", "tile": "monuments", "kind": "landmark", "kinds": ["landmark"], "measure": "sitelinks",
         "measure_name": "pages on Wikipedia and its sister sites", "measure_by": "how widely Wikipedia covers it",
         "title": "Monuments of national significance", "label": "A monument of national significance",
         "text": f"The {PER_REGION} monuments of national significance in each region with the most pages about them on "
                 "Wikipedia and its sister projects. Soviet and Russian imperial military memorials are left out, and a "
                 "site another rule shows is passed over."},
        {"id": "university", "tile": "universities", "kind": "university", "kinds": ["university"], "measure": "entrants",
         "measure_name": "full-time entrants", "measure_by": "full-time entrants", "title": "Universities",
         "label": "One of Ukraine's largest universities",
         "text": f"The {TOP_UNIVERSITIES} universities with the most full-time entrants in {ENTRANTS_YEAR}, and the "
                 "largest in each other region; there are no Ukrainian figures for Crimea and Sevastopol. Chernivtsi "
                 "University is shown as the World Heritage residence that is its main building."},
        {"id": "landmark", "tile": "landmarks", "kind": "landmark", "kinds": ["landmark"], "curated": True, "title": "Landmarks",
         "label": "Hand-picked by this project",
         "text": "Hand-picked by this project: famous places that none of the rules above includes."},
    ]
