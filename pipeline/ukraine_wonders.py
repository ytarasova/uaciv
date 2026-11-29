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
7. Landmarks chosen by hand (at most 12), for famous places no rule catches.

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
    "1411": "The ruins of Chersonesus, a Greek colony founded by Dorian settlers in the 5th century BC on "
            "the edge of present-day Sevastopol. For much of its history it was a democracy governed by "
            "elected archons, and the oath its citizens swore from the 3rd century BC survives.",
    "1133": "Old-growth European beech forest in the Zakarpattia Carpathians, part of a World Heritage "
            "property of 93 forests in 18 countries. Many of the Carpathian stands have grown without a "
            "break since the last ice age, and they record how beech spread back across Europe after the "
            "glaciers retreated.",
    "527": "Saint Sophia Cathedral, the 11th-century cathedral of Kyivan Rus' with its bell tower and the "
           "House of the Metropolitan, and the Kyiv Pechersk Lavra, a monastery that began in caves above "
           "the Dnipro in the 11th century. The Lavra's printing house was an early centre of printing in "
           "Ukraine.",
    "865": "The medieval centre of Lviv, with the High Castle hill, the Pidzamche quarter and Market Square "
           "with its town hall, plus St George's Cathedral on its hill. Communities of different faiths and "
           "origins built side by side here, mixing eastern European traditions with Italian and German "
           "ones; inscribed in 1998.",
    "1330": "A brick residence built in 1864-1882 for the Orthodox metropolitans of Bukovina, to designs by "
            "the Czech architect Josef Hlávka. Since the Second World War its buildings have housed "
            "Chernivtsi University, and the ensemble was inscribed as World Heritage in 2011.",
    "1187": "A chain of survey triangles that Friedrich Georg Wilhelm Struve laid out in 1816-1855 over "
            "2,820 km from Hammerfest in Norway to the Black Sea, giving the first accurate measurement of a "
            "meridian arc. Its southernmost point is in Ukraine; 34 of the original stations form the "
            "property.",
    "1424": "Sixteen wooden churches of the Carpathians, eight in Ukraine and eight in Poland, built of "
            "horizontal logs between the 16th and 19th centuries by Orthodox and Greek Catholic communities. "
            "Their tiered roofs, domes and painted interiors follow Orthodox church design with local "
            "building traditions; inscribed in 2013.",
    "1703": "The centre of Odesa, founded in 1794 as a warm-water port on the site of a Turkish fortress. "
            "Its grid of wide, tree-lined streets holds theatres, churches, palaces, banks and tenement "
            "houses built by architects from Italy and elsewhere; inscribed in 2023 and placed at once on "
            "the List of World Heritage in Danger.",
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
     "Chernihiv's old centre, a princely capital of Kyivan Rus', shown at the Transfiguration Cathedral in "
     "Dytynets Park. Begun in the 1030s by Prince Mstyslav and finished by Sviatoslav Yaroslavych, it is the "
     "oldest building in Chernihiv and was the burial church of the princes of Chernihiv."),
    (("670",), 1989, "Cultural Landscape of the Canyon in Kamianets-Podilskyi", "Kamianets-Podilskyi", "Q2375603",
     "Kamianets-Podilskyi Castle", "landmark", "castle_rock",
     "The canyon of the Smotrych at Kamianets-Podilskyi, whose loop forms a rock island holding the Old "
     "Town. Its castle, recorded since the early 14th century and rebuilt by each power that took it, guards "
     "the bridge between the town and the mainland."),
    (("672",), 1989, "Taras Shevchenko's Grave and Museum-Reserve", "Shevchenko's grave", "Q13365510", None,
     "landmark", "column_statue",
     "Chernecha Hill above the Dnipro at Kaniv, where the poet Taras Shevchenko was reburied in 1861 after "
     "his death in St Petersburg. A museum-reserve for him was created in 1926, and a bronze statue by "
     "Matvei Manizer and a new museum building were added in 1939."),
    (("673",), 1989, "Askania-Nova Biosphere Reserve", "Askania-Nova", "Q708096", None, "natural", "steppe_horses",
     "A biosphere reserve in the dry steppe of Kherson Oblast, founded in 1898 by Friedrich Falz-Fein. It "
     "keeps more than 33,000 ha of grassland, including untouched steppe, a zoological park, botanical "
     "gardens and herds of rare hoofed animals from around the world; it is also a research institute."),
    (("674",), 2000, "Sofiyivka Dendrological Park", "Sofiyivka park", "Q2297522", None, "natural", "landscape_park",
     "A landscape park at Uman laid out at the turn of the 19th century, with ponds, grottoes and waterfalls "
     "in the style of an English garden. It holds over 2,000 kinds of trees and shrubs, local and exotic, "
     "and is a research institute of the National Academy of Sciences."),
    (("1820",), 2003, "Bakhchysarai Palace of the Crimean Khans", "Khan's Palace", "Q743881", None, "landmark",
     "khan_palace",
     "The palace in Bakhchysarai that was home to the Crimean Khans of the Giray dynasty from 1532 to 1783, "
     "the only palace of Crimean Tatar architecture in the world. Its walls enclose a mosque, a harem, a "
     "cemetery, living quarters and gardens."),
    (("5075",), 2006, "Kamiana Mohyla Archaeological Site", "Kamiana Mohyla", "Q926255", None, "landmark",
     "stone_hill",
     "A hill of sandstone blocks up to 12 m high in the Molochna valley near Melitopol, once an island in "
     "the river. Its grottoes and caves hold petroglyphs from the Upper Palaeolithic to the Middle Ages; "
     "since 2008 it has been a national historical and archaeological reserve."),
    (("5116",), 2007, "Mykolaiv Astronomical Observatory", "Mykolaiv Observatory", "Q4320429", None, "landmark",
     "observatory",
     "The first observatory in Ukraine, founded in 1821 by Admiral Aleksey Greig to give the Black Sea Fleet "
     "time, charts and astronomical navigation. It stands on Spaskyi Hill, Mykolaiv's highest point, in a "
     "main building by Fyodor Wunsch, architect of the Black Sea Admiralty."),
    (("5117", "5575"), 2007, "Sudak Fortress, 6th-16th centuries", "Sudak Fortress", "Q4135567", None, "landmark",
     "castle_rock",
     "A fortress of the Genoese on a cone-shaped hill, an ancient coral reef, above the bay of Sudak. Its "
     "walls and towers were built from 1371 to 1460 and enclose almost 30 ha. It is also put forward with "
     "Genoa's other trading posts around the Mediterranean."),
    (("5267",), 2008, "Astronomical Observatories of Ukraine", "Crimean Observatory", "Q936126",
     "Crimean Astrophysical Observatory", "landmark", "observatory",
     "Ukraine's old astronomical observatories, put forward as one entry and shown at the Crimean "
     "Astrophysical Observatory at Nauchnyi near Bakhchysarai, 600 m up in the Crimean Mountains. It has "
     "worked there since the 1950s, before that at Simeiz, and is one of the world's most productive "
     "discovery sites for minor planets."),
    (("5423",), 2009, "Kyiv: St Cyril's and St Andrew's Churches", "Kyiv churches", "Q167321",
     "St Andrew's Church", "landmark", "baroque_church",
     "Two Kyiv churches put forward together: St Cyril's, from the 12th century, and St Andrew's, built in "
     "1747-1754 to a design by Bartolomeo Rastrelli on a steep hill above Podil. St Andrew's is a rare "
     "Ukrainian Baroque church, on the hill where Andrew the Apostle is said to have foretold Kyiv's rise."),
    (("5773",), 2012, "Cave Towns of Crimean Gothia", "Crimean Gothia", "Q988400", "Mangup", "landmark", "cave_town",
     "The cave towns of Crimean Gothia, shown at Mangup, a fortress town on a plateau near Bakhchysarai. It "
     "was the capital of the Principality of Theodoro and later an Ottoman fortress, and has stood empty for "
     "several centuries."),
    (("5774",), 2012, "Historical Surroundings of the Crimean Khans' Capital in Bakhchysarai", "Bakhchysarai surroundings",
     "Q1017178", "Chufut-Kale", "landmark", "cave_town",
     "The old surroundings of Bakhchysarai, capital of the Crimean Khanate, shown at Chufut-Kale, a ruined "
     "medieval fortress town on a cliff 3 km east of the town. Its Crimean Tatar name means Jewish Fortress, "
     "and the Crimean Karaites regard it as the historic centre of their community."),
    (("6249",), 2017, "Derzhprom, the State Industry Building", "Derzhprom", "Q1975624", None, "landmark",
     "constructivist",
     "Kharkiv's State Industry Building on Freedom Square, built in 1925-1928 in the Constructivist style as "
     "the first modern skyscraper of the Soviet Union. Its blocks rise to 13 storeys and are joined by "
     "bridges above the street. A Russian bomb badly damaged it on 28 October 2024."),
    (("6426",), 2019, "Tyras-Bilhorod (Akkerman)", "Akkerman Fortress", "Q1968086", "Bilhorod-Dnistrovskyi Fortress",
     "landmark", "fortress_river",
     "The Akkerman fortress at Bilhorod-Dnistrovskyi, the largest fortress in Ukraine, built in the "
     "13th-15th centuries under the Principality of Moldavia on the Dniester estuary. It stands on the ruins "
     "of Tyras, an ancient Greek city, which the nomination includes."),
    (("7016",), 2026, "Cucuteni-Trypillia Culture", "Trypillia culture", "Q20081879", "Maidanetske settlement",
     "landmark", "ruins",
     "Settlements of the Trypillia culture of about 5050-2950 BC, put forward with Moldova and Romania; the "
     "map shows Maidanetske in Cherkasy Oblast. Magnetic surveys there found up to 2,900 houses in four "
     "rings on about 200 ha, one of the largest settlements in Europe of its time."),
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
     "Eight separate massifs and two botanical reserves in eastern Zakarpattia, from beech forest to the "
     "alpine meadows of Chorna Hora. Founded in 1968 and a UNESCO biosphere reserve since 1992, it is mostly "
     "virgin forest, and much of it has been part of the World Heritage beech forests since 2007."),
    ("Q864774", "habitat", [("Херсонська", r"^Чорноморський$"), ("Миколаївська", r"Чорноморського біосферного")],
     "Black Sea Biosphere Reserve", "Black Sea reserve", "coast",
     "The coast and shallow waters of the north-western Black Sea in Kherson and Mykolaiv oblasts, including "
     "Tendra Bay and Yahorlyk Bay, with sandy islands and spits. It is run by the National Academy of "
     "Sciences of Ukraine."),
    ("Q7277101", "habitat", [("Одеська", r"Дунайський біосферний")], "Danube Biosphere Reserve", "Danube reserve",
     "delta",
     "The north-eastern Danube delta around Vylkove in Odesa Oblast, bordered by the Black Sea and Romania. "
     "It covers the young sea delta of the Kiliia arm, the Zhebriiany ridge, floodplain marshes and Yermakiv "
     "Island, and since 2004 also the upper Lake Sasyk and the Dzhantsheiskyi lyman."),
    ("Q23928179", "habitat", [("Київська", r"Чорнобильський радіаційно-екологічний")],
     "Chornobyl Radiation and Ecological Biosphere Reserve", "Chornobyl reserve", "forest",
     "A biosphere reserve created on 26 April 2016, thirty years after the disaster, inside the Chornobyl "
     "exclusion zone and resettlement zone in the Ivankiv and Polissia districts of Kyiv Oblast. Covering "
     "226,270 ha, it is the largest protected area in Ukraine."),
    ("Q708096", "habitat", [("Херсонська", r"Асканія")], "Askania-Nova Biosphere Reserve", "Askania-Nova", None, None),
    ("Q4242947", "natural", [("АР Крим", r"^Кримський$")], "Crimean Nature Reserve", "Crimean reserve", "peak",
     "One of the largest and oldest nature reserves in Ukraine, covering part of the Crimean Mountains above "
     "the south coast near Massandra. It protects oak, beech and Crimean pine forests, relict groves of yew "
     "and tall juniper, and nesting places of water birds."),
    ("Q4369780", "natural", [("Житомирська", r"Поліський природний заповідник")], "Polissia Nature Reserve",
     "Polissia reserve", "forest",
     "Pine forest and woodland marshes of the Polissia lowland in the Olevsk and Ovruch districts of "
     "Zhytomyr Oblast, on the Belarusian border, set aside to protect and study the forest bogs of the Pinsk "
     "Marshes region."),
    ("Q4167847", "natural", [("Житомирська", r"Древлянський")], "Drevlianskyi Nature Reserve", "Drevlianskyi reserve",
     "forest",
     "Forests and wetlands of Polissia along the Uzh river and its tributaries around Narodychi, Zhytomyr "
     "Oblast, about 80 km west of Chornobyl. The area was contaminated in the 1986 disaster and is now "
     "protected as a nature reserve."),
    ("Q4395251", "natural", [("Рівненська", r"Рівненський природний заповідник")], "Rivne Nature Reserve",
     "Rivne reserve", "delta",
     "The second-largest nature reserve in Ukraine, set up in 1999 in the north of Rivne Oblast to protect "
     "and study the landscape of Polissia: raised bogs, lakes and pine forest, in separate tracts in the "
     "Varash and Sarny districts."),
    ("Q4537466", "natural", [("АР Крим", r"^Ялтинськ")], "Yalta Mountain-Forest Nature Reserve", "Yalta reserve",
     "peak",
     "Pine and beech forest on the south-western ranges of the Crimean Mountains above Yalta, from near the "
     "coast up to the cliffs of the Ai-Petri plateau, in the Yalta municipality; a nature reserve since "
     "1973."),
    ("Q7225713", "natural", [("Тернопільська", r"Медобори")], "Medobory Nature Reserve", "Medobory reserve",
     "forest",
     "A reserve on the Tovtry, rocky limestone ridges of the Podolian Upland in the Chortkiv and Ternopil "
     "districts. Set up to keep the Medobory hills in their natural state, it has nature trails to Hostra "
     "Skelia and other rocks; the Kremenets Hills were its branch until 2010."),
    ("Q4212392", "natural", [("Черкаська", r"Канівський природний заповідник")], "Kaniv Nature Reserve",
     "Kaniv reserve", "forest",
     "Forest-steppe on the right bank of the Dnipro near Kaniv and two floodplain islands in the river, run "
     "by Taras Shevchenko National University of Kyiv. Its wooded hills and ravines are also rich in "
     "archaeological sites going back to the Palaeolithic."),
    ("Q4267931", "natural", [("Луганська", r"Луганський природний заповідник")], "Luhansk Nature Reserve",
     "Luhansk reserve", "steppe",
     "Four separate reserves in Luhansk Oblast, each showing a different kind of eastern steppe: floodplain "
     "forest-steppe at Stanytsia Luhanska, ravine steppe at Provallia, and the grass steppes of "
     "Striltsivskyi and Trokhizbenskyi. Public access is barred; the area has been hit by fighting since "
     "2014."),
    ("Q4143781", "natural", [("Івано-Франківська", r"Горгани")], "Gorgany Nature Reserve", "Gorgany reserve", "peak",
     "A strict reserve in the Gorgany range of the Outer Eastern Carpathians, Ivano-Frankivsk Oblast, "
     "created in 1996 to protect relict stands of Swiss stone pine. Almost half of it is old-growth forest, "
     "one of the last large stands of its kind in Europe."),
    ("Q778759", "natural", [("Дніпропетровська", r"Дніпровсько-Орільський")], "Dnipro-Oril Nature Reserve",
     "Dnipro-Oril reserve", "delta",
     "The Dnipro valley and floodplain of the Protovch, the old bed of the Oril, upstream of Dnipro city, "
     "protected since 1990. It keeps floodplain forests, groves and meadows with feather grass, pasque "
     "flowers and tulips, and 12 plant species of the Red Data Book of Ukraine."),
    ("Q4470604", "natural", [("Донецька", r"^Український степовий"), ("Запорізька", r"Кам.яні могили.*Український")],
     "Ukrainian Steppe Nature Reserve", "Ukrainian Steppe", "steppe",
     "Separate tracts of virgin steppe of the Azov Upland, each a different kind of Ukrainian steppe. The "
     "reserve joined Khomutovskyi Steppe (protected since 1926), Kamiani Mohyly (1927) and others in 1961, "
     "and later added a chalk-flora branch."),
    ("Q12073274", "natural", [("Миколаївська", r"Єланецький степ")], "Yelanets Steppe Nature Reserve",
     "Yelanets Steppe", "steppe",
     "Part of the largest virgin steppe tract on the northern Black Sea coast, in Mykolaiv Oblast; the only "
     "steppe nature reserve west of the Dnipro. A herd of American bison has been brought in and lives on "
     "its grassland."),
    ("Q4512747", "natural", [("Волинська", r"Черемський")], "Cheremskyi Nature Reserve", "Cheremskyi reserve",
     "delta", "Forest, lakes and bogs of Western Polissia in the north of the Manevychi district, Volyn "
              "Oblast. Lying where several ecological zones meet, the 2,976 ha reserve has a high variety of "
              "plants and animals."),
    ("Q4213742", "natural", [("АР Крим", r"^Карадазький")], "Karadag Nature Reserve", "Karadag reserve", "peak",
     "Mountains, forest-steppe, sea cliffs and coastal waters of an old volcanic massif on the south-east "
     "coast of Crimea, 36 km south-west of Feodosia. It holds many of Crimea's endemic species and large "
     "bird colonies, and has been studied by scientists for over a century."),
    ("Q12123792", "natural", [("Сумська", r"Михайлівська цілина")], "Mykhailivska Tsilyna Nature Reserve",
     "Mykhailivska Tsilyna", "steppe",
     "Meadow steppe and forest-steppe in the west of the Lebedyn district, Sumy Oblast, near the Russian "
     "border, where plants of both the northern and southern steppes grow. First protected in 1928, it "
     "became a nature reserve of its own in 2009."),
    ("Q4390628", "natural", [("Львівська", r"^Розточчя$")], "Roztochia Nature Reserve", "Roztochia reserve", "forest",
     "Beech and pine forest on the Roztochia hills in the Yavoriv district, about 20 km from Lviv, run by "
     "the National Forestry University of Ukraine. It lies at the heart of the Roztochia biosphere reserve, "
     "part of a UNESCO reserve shared with Poland since 2019."),
    ("Q4335539", "natural", [("АР Крим", r"^Опукський")], "Opuk Nature Reserve", "Opuk reserve", "coast",
     "Mount Opuk, a limestone massif rising from the plains of the Kerch peninsula on the Black Sea, with "
     "the salt lake Koiashske beside it. The reserve keeps typical Crimean steppe and its sea waters, and is "
     "a Ramsar wetland."),
    ("Q4207875", "natural", [("АР Крим", r"^Казантипський")], "Kazantyp Nature Reserve", "Kazantyp reserve", "coast",
     "Cape Kazantyp on the Azov coast of the Kerch peninsula and its coastal waters, a nature reserve since "
     "1998. Despite covering only 4.5 km2, it holds 486 species of Crimean vascular plants, most of them of "
     "the steppe."),
    ("Q4309484", "natural", [("АР Крим", r"Март.ян")], "Cape Martyan Nature Reserve", "Cape Martyan", "coast",
     "Cape Martyan on the south coast of Crimea, beside the Nikitsky Botanical Garden near Yalta. Its forest "
     "and coastal waters hold plants and animals of the region's Mediterranean climate, and it is used for "
     "conservation and research."),
]
# The national nature parks of the cadastre down to 15,000 ha (a full scan of its sheets found no other park that
# large; the 20th largest has 21,311 ha), so the 20 largest are among them. Parks below the cut need no drawing.
# ponytail: smaller parks are not listed; list them if the cut ever falls below 15,000 ha.
PARKS = [
    ("Q1964845", [("Хмельницька", r"Подільські Товтри")], "Podilski Tovtry National Nature Park", "Podilski Tovtry",
     "canyon",
     "The largest protected area in Ukraine, created in 1996 in the Khmelnytskyi and Kamianets-Podilskyi "
     "districts to protect the landscape of Podillia. It follows the Tovtry limestone ridge and the canyons "
     "of the Dniester's tributaries, past old towns and castles."),
    ("Q25434630", [("Херсонська", r"^Нижньодніпровський$")], "Lower Dnipro National Nature Park", "Lower Dnipro",
     "delta",
     "The lower Dnipro around Kherson and Nova Kakhovka, with floodplain forests, channels, islands and reed "
     "beds of the Dnipro delta, set up on 24 November 2015 across the Beryslav, Bilozerka, Hola Prystan and "
     "Oleshky districts."),
    ("Q891589", [("Запорізька", r"Приазовський")], "Azov National Nature Park", "Azov park", "coast",
     "The estuaries of the Molochna and Utliuk, coastal plains and spits on the north-west coast of the Sea "
     "of Azov, in Zaporizhzhia Oblast. It protects steppe and water habitats and the zones between them, "
     "where very large numbers of water birds nest and stop on migration."),
    ("Q3743102", [("Херсонська", r"Азово-Сиваськ")], "Azov-Syvash National Nature Park", "Azov-Syvash", "coast",
     "Biriuchyi Island, a spit in the north-western Sea of Azov in Henichesk district, Kherson Oblast, with "
     "steppe, salt flats and the shallow lagoons of the Syvash. Over a million migrating birds stop here "
     "each year; the park was created on 25 February 1993."),
    ("Q4215646", [("Івано-Франківська", r"^Карпатський$")], "Carpathian National Nature Park", "Carpathian park",
     "peak",
     "Ukraine's first national park, created on 3 June 1980 in Ivano-Frankivsk Oblast to protect landscapes "
     "of the Carpathian Mountains, with its headquarters at Yaremche. Its forests reach up to Hoverla, the "
     "highest peak in Ukraine."),
    ("Q1321012", [("Волинська", r"Шацький")], "Shatsk National Nature Park", "Shatsk lakes", "forest",
     "The Shatsk lakes in pine forest in the north-west of Volyn Oblast, near the Polish and Belarusian "
     "borders, among them Svitiaz, one of the deepest lakes in Ukraine. Created on 28 December 1983, it has "
     "the Svitiazianka and Lisova Pisnia nature trails."),
    ("Q4469611", [("Закарпатська", r"^Ужанський")], "Uzhanskyi National Nature Park", "Uzhanskyi park", "forest",
     "Primeval beech forest and mountain meadows of the upper Uzh valley in Zakarpattia, on the Polish and "
     "Slovak borders, created on 5 August 1999. Since 2007 its forests have been part of the World Heritage "
     "beech forests, and it belongs to the East Carpathian Biosphere Reserve."),
    ("Q4420168", [("Закарпатська", r"Синевир")], "Synevyr National Nature Park", "Synevyr", "forest",
     "Carpathian forest in the Khust district of Zakarpattia around Lake Synevyr, the largest mountain lake "
     "in Ukraine, with a brown bear sanctuary. Four of its forests have been part of the World Heritage "
     "beech forests since 13 July 2017."),
    ("Q4411701", [("Донецька", r"^Святі Гори")], "Holy Mountains National Nature Park", "Holy Mountains", "forest",
     "Chalk cliffs, pine forest and river terraces along the Siverskyi Donets in the north of Donetsk "
     "Oblast, created on 13 February 1997. It holds many archaeological and historic sites, among them the "
     "Sviatohirsk Lavra monastery on the chalk cliffs."),
    ("Q12132944", [("Волинська", r"Прип.ять-Стохід")], "Prypiat-Stokhid National Nature Park", "Prypiat-Stokhid",
     "delta",
     "The braided channels, oxbows and wet meadows of the Prypiat and Stokhid valleys in north-western Volyn "
     "Oblast, joined into one park in 2007. Its two Ramsar wetlands form, with Belarus, one cross-border "
     "Ramsar site, and its meadows and marshes are a breeding ground for water birds."),
    ("Q12501413", [("Львівська", r"Сколівські Бескиди")], "Skole Beskids National Nature Park", "Skole Beskids",
     "forest",
     "The Skole Beskids range of the Carpathians in the south of Lviv Oblast, around the upper Stryi and "
     "Opir rivers, created in 1999 to protect beech and beech-fir forest. It also takes in waterfalls and "
     "the rock fortress of Tustan."),
    ("Q12132939", [("Миколаївська", r"Білобережжя Святослава")], "Sviatoslav's White Coast National Nature Park",
     "Sviatoslav's Coast", "coast",
     "The Kinburn peninsula, parts of the Dnipro-Buh estuary and Yahorlyk Bay on the Black Sea coast of "
     "Mykolaiv Oblast, next to the Black Sea Biosphere Reserve. Its tracts keep the dry steppe of southern "
     "Ukraine, with sandy steppe and salt lakes, and the coastal waters beside it."),
    ("Q16722736", [("Волинська", r"Цуманська пуща")], "Tsumanska Pushcha National Nature Park", "Tsumanska Pushcha",
     "forest",
     "The Tsuman forest near the village of Tsuman in the east of Volyn Oblast, between the Styr and Horyn, "
     "with oak, pine and alder woods, lakes and springs. In 2023 the royal fern Osmunda regalis was found "
     "here for the first time in Ukraine."),
    ("Q117974", [("Івано-Франківська", r"^.?Гуцульщина")], "Hutsulshchyna National Nature Park", "Hutsulshchyna",
     "peak",
     "The Pokuttia-Bukovyna Carpathians of the Kosiv district, created on 14 May 2002 to keep the forests, "
     "river valleys and wildlife of the Hutsul region together with its ethnic culture and old Hutsul "
     "villages."),
    ("Q4288990", [("Чернігівська", r"^Мезинський")], "Mezyn National Nature Park", "Mezyn park", "forest",
     "Forest and floodplain terraces of the hilly right bank of the Desna in Novhorod-Siverskyi district, "
     "Chernihiv Oblast. The park protects sensitive ecological and archaeological sites, among them the "
     "Mezyn Stone Age site, known for its dwellings built of mammoth bones."),
    ("Q154678", [("Одеська", r"Тузловські лимани")], "Tuzly Lagoons National Nature Park", "Tuzly Lagoons", "coast",
     "The Tuzly group of salt lagoons between the Danube and Dniester mouths in Bilhorod-Dnistrovskyi "
     "district, cut off from the Black Sea by sandbars, and a stopover for migrating birds. The park was set "
     "up by presidential decree on 1 January 2010."),
    ("Q63284229", [("Рівненська", r"^Нобельський$")], "Nobel National Nature Park", "Nobel park", "delta",
     "Polissia lakes, bogs and forest along the Prypiat and Styr in the Varash district of Rivne Oblast, "
     "around Lake Nobel, created in 2019. It borders the Prypiat-Stokhid National Park and the Rivne Nature "
     "Reserve."),
    ("Q116977273", [("Рівненська", r"Пуща Радзівіла")], "Pushcha Radzivila National Nature Park",
     "Pushcha Radzivila", "forest",
     "A large Polissia forest in the Sarny district of Rivne Oblast that once belonged to the Radziwiłł "
     "princes and still bears their name. It was made a national park in 2022."),
    ("Q12095915", [("Сумська", r"^.?Гетьманський.?$")], "Hetman National Nature Park", "Hetman park", "forest",
     "Floodplain meadows, oxbow lakes and oak woods on the right bank of the Vorskla, from the Russian "
     "border downstream past Okhtyrka in Sumy Oblast. Created on 27 April 2009, it keeps typical landscapes "
     "of the Left Bank forest-steppe."),
    ("Q4318770", [("Одеська", r"^Нижньодністровський")], "Lower Dniester National Nature Park", "Lower Dniester",
     "delta",
     "Much of the lower Dniester and its estuary, about 30 km west of Odesa, with flooded forest, reed beds "
     "and lakes. Its waters are important for nesting and wintering water birds and for spawning fish, with "
     "over 70 fish species, and it includes two Ramsar wetlands."),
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
                "The official ceremonial residence of the President of Ukraine, a Baroque palace on the "
                "right bank of the Dnipro in Kyiv beside the parliament building. It was built in 1750-1755 "
                "to a model of a palace Bartolomeo Rastrelli designed, on a site Empress Elizabeth chose "
                "herself in 1744."),
    "Q1353643": ("Swallow's Nest", "Swallow's Nest", "castle_rock",
                 "A small neo-Gothic castle built in 1911-1912 by the architect Leonid Sherwood on the edge "
                 "of the 40 m Aurora Cliff at Haspra, between Yalta and Alupka. It looks out over Cape "
                 "Ai-Todor and the Black Sea, near the remains of the Roman fort of Charax, and has become "
                 "the emblem of Crimea's south coast."),
    "Q1427503": ("Golden Gate of Kyiv", "Golden Gate", "castle_brick",
                 "The main gate of the 11th-century walls of Kyiv, named after the Golden Gate of "
                 "Constantinople, and one of the oldest dated buildings in Eastern Europe. Its ruins are "
                 "enclosed in a full reconstruction of 1982, though no picture of the original survives, "
                 "which now holds a museum."),
    "Q943794": ("Pidhirtsi Castle", "Pidhirtsi Castle", "castle_brick",
                "A palace-fortress 80 km east of Lviv, built in 1635-1640 by Guillaume Le Vasseur de "
                "Beauplan for Hetman Stanisław Koniecpolski on the site of an older fortress. It is counted "
                "the most valuable palace and garden ensemble of the eastern borderlands of the old "
                "Polish-Lithuanian Commonwealth."),
    "Q772781": ("Yeni-Kale Fortress", "Yeni-Kale", "fortress_river",
                "An Ottoman fortress on the shore of the Kerch Strait, the New Fortress of its Turkish name. "
                "With Perekop and Arabat it guarded Crimea from the north and east and controlled the "
                "strait; it is the only fortress in Ukraine built in the Western European manner of the "
                "early 18th century."),
    "Q785544": ("Olesko Castle", "Olesko Castle", "castle_rock",
                "One of the oldest castles in Ukraine, on a hill at Olesko in the Zolochiv district, first "
                "recorded in 1390. Built and rebuilt from the 13th to the 18th century, it was the "
                "birthplace of King Jan III Sobieski and is now a museum of the Lviv Art Gallery."),
    "Q1013472": ("Palanok Castle", "Palanok Castle", "castle_rock",
                 "A castle on a 68 m former volcanic hill above Mukachevo, in three parts: the high, middle "
                 "and low castle. Mixing several styles of medieval fortification, it is famous for Ilona "
                 "Zrínyi's defence against the Habsburg army in 1685-1688."),
    "Q140998": ("Ostroh Castle", "Ostroh Castle", "castle_brick",
                "The seat of the Ostrozkyi princes on a 20 m hill above the Viliia in Ostroh, built on the "
                "site of a wooden fort the Mongols destroyed in 1241. Its oldest part is the Murovana Tower, "
                "a keep; the Round Tower, the fortress-church of the Epiphany and the gate tower complete "
                "it, and a local museum is inside."),
    "Q4369380": ("Intercession Cathedral, Kharkiv", "Intercession Cathedral", "domes",
                 "The oldest cathedral in Kharkiv, built in 1689 in the Ukrainian Baroque style, and the "
                 "only part of the town's 17th-century fortress to survive. It stands in the Intercession "
                 "Monastery with the seminary, the bishop's residence and the Ozerianska church."),
    "Q2015425": ("Transfiguration Cathedral, Dnipro", "Transfiguration Cathedral", "domes",
                 "The main Orthodox church of Dnipro, on Cathedral Square. Catherine II laid its first stone "
                 "in 1787 for a church Potemkin wanted taller than St Peter's in Rome; only the foundation "
                 "was built, and a smaller Classical cathedral was finished on a new site in 1835."),
    "Q4423856": ("Slovo Building", "Slovo Building", "constructivist",
                 "A block of flats in Kharkiv built in the late 1920s for Ukrainian writers, with more than "
                 "sixty flats, its plan shaped like the letter С for слово, word. Many of its writers and "
                 "poets were later shot by the Soviet authorities, the generation now called the Executed "
                 "Renaissance."),
    "Q832656": ("Uzhhorod Castle", "Uzhhorod Castle", "castle_brick",
                "A citadel on a hill in Uzhhorod, built in a mix of styles from the 13th to the 18th "
                "century; the city's name means the Uzh castle. Charles I of Hungary gave it to the Italian "
                "Drugeth family, who rebuilt it; today it houses the regional museum."),
    "Q1473716": ("Great Synagogue of Lutsk", "Lutsk Synagogue", "castle_brick",
                 "A Renaissance fortress synagogue in the Jewish quarter of Lutsk, built in 1626 with a "
                 "defensive tower. It was the religious, educational and community centre of the town's Jews "
                 "until the Second World War, was partly destroyed in 1942 and was restored in the 1970s."),
    "Q2658050": ("Dubno Castle", "Dubno Castle", "castle_brick",
                 "The castle Prince Konstantin Ostrozkyi founded in 1492 on a promontory over the Ikva at "
                 "Dubno, rebuilt in stone in the early 16th century. It had a church, a two-storey palace "
                 "and 73 cannon, and kept the Ostrozkyi family treasury; it later passed to the Lubomirskis."),
    "Q4504808": ("Dominican Church, Ternopil", "Ternopil Cathedral", "baroque_church",
                 "A Late Baroque church built in 1749-1779 for the Dominican monastery of Ternopil at the "
                 "order of Józef Potocki. Destroyed in the fighting of 1944 and rebuilt in 1957, it is now "
                 "the Greek Catholic cathedral of the Immaculate Conception."),
    "Q4463558": ("Holy Trinity Cathedral, Samar", "Samar Trinity Cathedral", "tserkva",
                 "A wooden cathedral built in 1772-1781 by the folk architect Yakym Pohribniak at Samar, "
                 "centre of the Samara district of the Zaporozhian Sich. It is the only surviving nine-domed "
                 "wooden church in Ukraine."),
    "Q2387627": ("Medzhybizh Castle", "Medzhybizh Castle", "castle_brick",
                 "A 16th-century fortress on the cape where the Buzhok meets the Southern Buh at Medzhybizh, "
                 "30 km east of Khmelnytskyi. Its long triangle of walls up to 4 m thick has corner towers "
                 "that jut out beyond the walls, in styles from Lithuanian masonry to the Renaissance; it is "
                 "now a historical reserve."),
    "Q6403227": ("Khutir Nadia", "Khutir Nadia", "landscape_park",
                 "The estate of the playwright and theatre man Ivan Karpenko-Karyi in the village of "
                 "Mykolaivka, 29 km west of Kropyvnytskyi, where he lived at the turn of the 20th century. "
                 "It is now a museum-reserve devoted to him."),
    "Q4081707": ("Bilhorod Kyivskyi", "Bilhorod Kyivskyi", "ruins",
                 "The site of a fortress town of Kyivan Rus' founded in 991 on the right bank of the Irpin, "
                 "on the road from Kyiv to Zhytomyr and Halych. Destroyed by the Tatars, its remains lie by "
                 "the village of Bilohorodka near Kyiv."),
    "Q4240405": ("Exaltation of the Cross Monastery, Poltava", "Poltava Monastery", "monastery",
                 "A convent founded in the 17th century on Monastyrska Hill in the Chervonyi Shliakh "
                 "neighbourhood of Poltava, which it dominates from above, with its cathedral of the "
                 "Exaltation of the Cross."),
    "Q12085299": ("Poltava Zemstvo Building", "Poltava Zemstvo", "hall",
                  "The building of the Poltava provincial zemstvo, put up in 1903-1908 to a design by Vasyl "
                  "Krychevskyi, the first work of Ukrainian Art Nouveau architecture. It now houses the "
                  "Poltava Museum of Local Lore."),
    "Q2075617": ("Nikonion", "Nikonion", "ruins",
                 "The ruins of Nikonion, an ancient Greek city on the east bank of the Dniester estuary, 300 "
                 "m north-west of the village of Roksolany in Odesa Oblast, across the water from Tyras."),
    "Q2629344": ("Berezhany Castle", "Berezhany Castle", "castle_brick",
                 "A castle built in the 1530s and 1540s by Mikołaj Sieniawski on an island in the Zolota "
                 "Lypa, around which the town of Berezhany grew up. Its Holy Trinity church of 1554 was the "
                 "family's mausoleum, and its walls, strengthened in 1630, held out against every siege."),
    "Q3087789": ("Cathedral of the Resurrection, Ivano-Frankivsk", "Resurrection Cathedral", "baroque_church",
                 "The former Jesuit church of Ivano-Frankivsk, built in the 18th century in the Baroque "
                 "style after an earlier church of 1720-1729 on the site had to be taken down. It has "
                 "belonged to the Greek Catholic Church since 1849 and is now its cathedral."),
    "Q1571231": ("Halych Castle", "Halych Castle", "castle_rock",
                 "The ruins of the castle of the Halych starostas on a high hill on the right bank of the "
                 "Dniester above Halych. The first castle here was built in the 14th century by King Casimir "
                 "III of Poland to guard the borders of his kingdom."),
    "Q2424081": ("Oleksandriia Arboretum", "Oleksandriia", "landscape_park",
                 "A landscape park of the late 18th century at Bila Tserkva, 80 km south of Kyiv, the "
                 "second-largest park in Ukraine. It combines plants with pavilions, colonnades, sculpture, "
                 "ponds and the river Ros, and is the state arboretum of the National Academy of Sciences."),
    "Q4299085": ("Mohyla Mechetna", "Mohyla Mechetna", "mound",
                 "The highest point of the Donets ridge, 367 m, near Petrovo-Krasnosillia in Luhansk Oblast, "
                 "on the divide between the Dnipro and the Don. It is crowned by a burial ground of mounds, "
                 "an archaeological site of the 4th millennium BC to the 10th century BC."),
    "Q187699": ("Lutsk Brotherhood Church of the Holy Cross", "Lutsk Brotherhood", "domes",
                "The church of the Holy Cross and the monastery of the Orthodox brotherhood of Lutsk, built "
                "in the 1630s and 1640s between Market Square and Bratskyi Mist. It was the political centre "
                "of the Orthodox of Volyn until the brotherhood declined at the turn of the 18th century."),
    "Q1327066": ("Transfiguration Cathedral, Zhytomyr", "Zhytomyr Cathedral", "domes",
                 "One of the largest Orthodox churches in Ukraine, on the old market square of Zhytomyr. "
                 "Building began in 1851 to a plan drawn in St Petersburg, but the nearly finished church "
                 "collapsed in 1853 because of errors in the calculations and had to be built again."),
    "Q4178404": ("Zhvanets Castle", "Zhvanets Castle", "fortress_river",
                 "The remains of a castle of the 15th century, rebuilt several times in the 16th-17th "
                 "centuries and badly damaged in the 20th, on the Zhvanchyk at Zhvanets, between "
                 "Kamianets-Podilskyi and Khotyn."),
    "Q4800841": ("Intercession Cathedral, Okhtyrka", "Okhtyrka Cathedral", "domes",
                 "A cathedral of the mid-18th-century Ukrainian Baroque on a hill in Okhtyrka, the centre of "
                 "an ensemble built in 1753-1825 with the Presentation church and bell tower of 1784 and the "
                 "Nativity church of 1825. It is a monument of national significance."),
    "Q12143967": ("Transfiguration Cathedral, Bolhrad", "Bolhrad Cathedral", "domes",
                  "The cathedral of Bolhrad, built in 1833-1838 to a design by Avraam Melnikov by the town's "
                  "Bulgarian community, who raised the whole cost themselves. Services were held in "
                  "Bulgarian, then Romanian and Church Slavonic; it is one of six Bolhrad buildings marked "
                  "with the Blue Shield."),
    "Q12168504": ("Church of the Presentation, Beryslav", "Beryslav Church", "domes",
                  "An oak church built in 1725 in the Cossack fortress of Perevolochna and floated down the "
                  "Dnipro by Cossacks to Beryslav in 1784. It burned down in 2026 after a Russian drone "
                  "strike."),
    "Q12170034": ("Olha Kobylianska Theatre", "Chernivtsi Theatre", "opera",
                  "Chernivtsi's theatre, a Neo-Baroque building of 1905 by the Viennese architects Fellner & "
                  "Helmer, listed as a monument of national significance. Its first professional company "
                  "came in 1940, and in 1954 it was named after the writer Olha Kobylianska."),
    "Q4104846": ("St Basil's Church, Ovruch", "St Basil's, Ovruch", "domes",
                 "A church of Kyivan Rus' in the centre of Ovruch, one of the oldest in Ukraine, with a "
                 "half-legendary history of over a thousand years. What stands today is a reconstruction of "
                 "the old church made in the early 20th century by the architect Oleksii Shchusev."),
    "Q4320534": ("St Nicholas Cathedral, Nizhyn", "Nizhyn Cathedral", "domes",
                 "The cathedral of Nizhyn, a five-domed brick church 55 m high from the early Ukrainian "
                 "Baroque, which reproduces the techniques of wooden folk churches. It became the model for "
                 "the stone five-domed cruciform churches of the Ukrainian Baroque."),
    "Q4463567": ("Holy Trinity Cathedral, Sumy", "Sumy Cathedral", "domes",
                 "The cathedral of Sumy, built on the model of St Isaac's and the Trinity cathedrals of St "
                 "Petersburg. A four-tier bell tower with Corinthian pilasters stands at its west end, and "
                 "its chapels and ornament mix Classical and Baroque styles."),
    "Q7288415": ("St George's Cathedral, Kaniv", "Kaniv Cathedral", "domes",
                 "The oldest building in Cherkasy Oblast, a cross-domed church built in 1144 by Prince "
                 "Vsevolod Olhovych at Kaniv. The Cossack leader Ivan Pidkova was buried here in 1587; in "
                 "1678 Tatar and Turkish troops set fire to it with townspeople sheltering inside."),
    "Q12170025": ("Chernivtsi City Hall", "Chernivtsi City Hall", "spire",
                  "Chernivtsi's Neoclassical town hall on Central Square, built in 1843-1847 by the "
                  "architect Andreas Mikulicz. It is still the seat of the city council and the mayor's "
                  "office."),
    "Q4211337": ("Kamianska Sich", "Kamianska Sich", "cossack_fort",
                 "The site of the Zaporozhian Sich at the mouth of the Kamianka on the Dnipro, near "
                 "Respublikanets in Kherson Oblast, the Cossacks' centre while they lived under the "
                 "protection of the Crimean Khanate in the early 18th century. A national nature park was "
                 "created around it in 2019."),
    "Q4211418": ("Kamianske Hillfort", "Kamianske Hillfort", "mound",
                 "The remains of a vast Scythian town on the left bank of the Dnipro at Kamianka-Dniprovska, "
                 "founded around 400 BC on a dune cape and probably the capital of King Ateas. Its 12 km2 "
                 "were walled off from the steppe by an earth rampart; most of it now lies under the "
                 "Kakhovka Reservoir."),
    "Q4238477": ("Krasnohirskyi Monastery", "Krasnohirskyi Monastery", "monastery",
                 "A convent near Zolotonosha in Cherkasy Oblast on Krasna Hirka, the Red Hill. By tradition "
                 "it began around 1600 with a monk from Constantinople living in a cave he dug, on land of "
                 "the Cossack Ivan Shebet-Sliuzhka, who turned it into a monastery."),
    "Q4411438": ("Transfiguration Cathedral, Vinnytsia", "Vinnytsia Cathedral", "baroque_church",
                 "Built as the Dominican church of the Annunciation in Mury, the walled quarter of Jesuit, "
                 "Dominican and Capuchin monasteries in the centre of Vinnytsia. It became an Orthodox "
                 "cathedral in 1990 and has belonged to the Orthodox Church of Ukraine since 2018."),
    "Q4505075": ("St Nicholas Church, Vinnytsia", "Vinnytsia St Nicholas", "tserkva",
                 "The oldest church in Vinnytsia and its only one in Ukrainian folk architecture: three log "
                 "cabins with three domes on the left bank of the Southern Buh, built without nails. Legend "
                 "says monks of the Kyiv Pechersk Lavra fleeing the Mongols built the first church here."),
    "Q12085263": ("Kochubei House, Baturyn", "Kochubei House", "brickhall",
                  "A brick house of the late 17th century in Baturyn, the hetmans' capital, that held the "
                  "General Court of Left-Bank Ukraine and belonged to the general judge Vasyl Kochubei. It "
                  "is now a museum of the Hetman's Capital reserve."),
    "Q4186919": ("Zaporizhzhia Regional Museum", "Zaporizhzhia Museum", "hall",
                 "The regional museum of Zaporizhzhia, founded in 1921 by the historian Yakiv Novytskyi, its "
                 "first director, whose name it has borne since 2025. Its collections cover the history, "
                 "culture and ethnography of the Zaporizhzhia land."),
    "Q4425961": ("Nativity Cathedral, Kropyvnytskyi", "Kropyvnytskyi Cathedral", "domes",
                 "The cathedral of Kropyvnytskyi in the city centre, a Classical church built for the town's "
                 "Greek community and still called the Greek church. It is the only church in the city that "
                 "never closed, even in Soviet times, and it keeps relics of saints of the Kyiv Pechersk "
                 "Lavra."),
    "Q12151121": ("St Nicholas Greek Church, Mykolaiv", "Mykolaiv Greek Church", "domes",
                  "A Classical church built for the Greek community of Mykolaiv, an architectural monument "
                  "of national significance. Plans for a church of St Nicholas in the city go back to "
                  "Potemkin in the late 18th century, when a monastery for veterans of the wars with the "
                  "Turks was proposed here."),
    "Q20719686": ("Church of Saints Peter and Paul, Sevastopol", "Peter and Paul Church", "hall",
                  "A church on Sevastopol's Central Hill above the South Bay, built in 1840-1844 by the "
                  "architect Vasilii Rulev in the form of an ancient Greek temple ringed by columns. It "
                  "replaced a small wooden church of 1792 that a storm destroyed in 1837."),
    "Q4306165": ("Nemyrovych-Danchenko Estate Museum", "Neskuchne estate", "hall",
                 "The manor at Neskuchne in Donetsk Oblast where the theatre director Volodymyr "
                 "Nemyrovych-Danchenko spent his summers. A memorial museum since 1992, a branch of the "
                 "Donetsk regional museum, it was destroyed in the fighting of the Russian invasion."),
    "Q12168598": ("Church of the Dormition, Osynove", "Osynove Church", "domes",
                  "A stone church with three side altars at Osynove, near where the Kamianka flows into the "
                  "Aidar in the north of Luhansk Oblast. It replaced a wooden church in the mid-18th century "
                  "and was rebuilt from 1791, probably because of the damp site by the rivers."),
    "Q30017836": ("St Nicholas Cathedral, Ochakiv", "Ochakiv Cathedral", "domes",
                  "Ochakiv's Orthodox cathedral, once a mosque built inside the Ottoman fortress of Ochakiv, "
                  "which the Crimean Khan Meñli I Giray had founded as Kara-Kermen in 1492 and the Turks "
                  "enlarged. Its wooden minarets were later rebuilt in brick; the Russian army stormed the "
                  "fortress in 1788."),
    "Q19688965": ("Mosaics of School No. 5, Donetsk", "Donetsk school mosaics", "brickhall",
                  "Nine mosaic panels made in 1965-1966 on the walls of School No. 5 in Donetsk by a team of "
                  "artists led by Hryhorii Synytsia, on the theme of the region's living nature and working "
                  "people. A first design for the central panel, Ukraine as a woman with children, was "
                  "banned by the authorities."),
    "Q122729194": ("Tower of the Winds, Sevastopol", "Tower of the Winds", "spire",
                   "A small octagonal tower of 1849 in Sevastopol, one of the few buildings left from the "
                   "city's early years, built to ventilate the stacks of the Naval Library. It copies the "
                   "Tower of the Winds in Athens, with a winged figure of the wind on each of its eight "
                   "sides."),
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
           "Ukraine's third-oldest university, founded in 1834 as the St Vladimir Imperial University of "
           "Kyiv and named after Taras Shevchenko since 1939. It has 15 faculties and five institutes, and "
           "its red main building on Volodymyrska Street is one of Kyiv's landmarks.", None),
    "174": ("Q85449", "Ihor Sikorskyi Kyiv Polytechnic Institute", "Kyiv Polytechnic", "redhall",
            "Ukraine's leading technical university, founded in Kyiv in 1898, long counted the country's "
            "best engineering school, with a major part in its science and technology. It is named after the "
            "aircraft designer Ihor Sikorskyi, one of its students.", None),
    "97": ("Q1817355", "Lviv Polytechnic National University", "Lviv Polytechnic", "hall",
           "An engineering university in Lviv founded in 1816, the largest place of study in Ukraine by "
           "number of students and one of the largest by faculties and departments. Times Higher Education "
           "ranked it first among Ukraine's technical universities in 2024.", None),
    "282": ("Q80207", "Ivan Franko National University of Lviv", "Lviv University", "hall",
            "One of the oldest universities in Central Europe, whose first royal charter was granted in 1661 "
            "by King John II Casimir. Its work was often broken off by political upheaval, yet it kept its "
            "traditions, and it has been named after the poet Ivan Franko since 1940.", None),
    "62": ("Q1458695", "Vasyl Karazin Kharkiv National University", "Karazin University", "spire",
           "Founded in Kharkiv in 1804 through the efforts of Vasyl Karazin, the second-oldest university of "
           "present-day Ukraine and the oldest to have worked without a break. During the Russian invasion "
           "every one of its buildings was partly or wholly destroyed.", None),
    "7": ("Q4315124", "National University of Life and Environmental Sciences of Ukraine", "Life Sciences University",
          "hall",
          "Ukraine's leading university of farming, forestry and veterinary science, in Kyiv, established in "
          "1898. It was the Ukrainian Agricultural Academy until 1992 and the National Agricultural "
          "University until 2008.", None),
    "183": ("Q2387454", "Kyiv Aviation University", "Aviation University", "hall",
            "Kyiv's aviation university, which began in 1933 as the Kyiv Aviation Institute, formed from the "
            "mechanical department of the Kyiv Machine-Building Institute. It has five institutes and ten "
            "faculties, with its own flight training centre and aviation medical centre.", None),
    "196": ("Q694219", "State University of Trade and Economics", "Trade University", "hall",
            "A university of trade and economics in Kyiv, founded in 1946 as a branch of the All-Union "
            "Correspondence Institute of Soviet Trade and known until 2022 as Kyiv National University of "
            "Trade and Economics. Its campus is in the Lisovyi Masyv area of Desnianskyi district.", None),
    "104": ("Q1164068", "National Technical University \"Kharkiv Polytechnic Institute\"", "Kharkiv Polytechnic",
            "redhall",
            "A technical university in Kharkiv founded in 1885 as the Kharkiv Technological Institute, the "
            "second-oldest technical university of the former Russian Empire, after St Petersburg's, and of "
            "Ukraine, after Lviv Polytechnic.", None),
    "61": ("Q1551183", "Yurii Fedkovych Chernivtsi National University", "Chernivtsi University", None, None, None),
    "341": ("Q1131169", "Vasyl Stefanyk Carpathian National University", "Carpathian University", "hall",
            "Ivano-Frankivsk's university, founded on 15 March 1940 as the Stanislav Teacher Training "
            "Institute and one of the oldest places of higher education in western Ukraine. It was named "
            "after the writer Vasyl Stefanyk in 1971 and renamed Carpathian National University in 2025.", None),
    "20": ("Q4111614", "Mykola Pyrohov Vinnytsia National Medical University", "Vinnytsia Medical", "hall",
           "Vinnytsia's medical university, founded in 1921 and named in 1960 after the surgeon Mykola "
           "Pyrohov, who spent his last years on his estate by the city. It became a university in 1994 and "
           "a national university in 2002.", None),
    "44": ("Q43659", "Lesia Ukrainka Volyn National University", "Volyn University", "hall",
           "Lutsk's university, founded in 1940 as the Lutsk State Teachers' Institute and named after the "
           "writer Lesia Ukrainka. It went through several names, among them Eastern European National "
           "University, before returning to Volyn National University in 2020.", None),
    "111": ("Q1989628", "Oles Honchar Dnipro National University", "Dnipro University", "hall",
            "The classical university of Dnipro, founded in 1918 with faculties of history and linguistics, "
            "law, medicine, and physics and mathematics. It now has 14 faculties and about 10,700 students, "
            "and is named after the writer Oles Honchar, one of its graduates.", None),
    "42": ("Q4377610", "Pryazovskyi State Technical University", "Pryazovskyi University", "hall",
           "One of the oldest universities of Donetsk Oblast, founded in Mariupol in 1930 as a metallurgical "
           "institute for the city's steelworks. Its buildings were hit by heavy aerial bombs in March 2022, "
           "some destroyed outright, and it moved to Dnipro.", None),
    "229": ("Q12104644", "Polissia National University", "Polissia University", "hall",
            "Zhytomyr's university of farming, forestry and veterinary science, founded on 1 September 1922 "
            "and known until 2020 as Zhytomyr National Agroecological University. Its eight faculties, from "
            "agronomy to veterinary medicine, train specialists for the Polissia oblasts.", None),
    "207": ("Q4469637", "Uzhhorod National University", "Uzhhorod University", "hall",
            "The main university of Zakarpattia, in Uzhhorod, a state university with faculties from "
            "medicine to Hungarian studies, founded in 1945. Since 2026 it has been called simply Uzhhorod "
            "University.", None),
    "73": ("Q4186920", "Zaporizhzhia National University", "Zaporizhzhia University", "hall",
           "Zaporizhzhia's classical university, with 12 faculties and colleges of economics and law, trade, "
           "hydropower and metallurgy, and an engineering institute named after Yurii Potebnia. It is a "
           "centre of education and Ukrainian culture for the Dnipro region.", None),
    "362": ("Q12086829", "Bila Tserkva National Agrarian University", "Bila Tserkva Agrarian", "hall",
            "An agricultural university in Bila Tserkva, Kyiv Oblast, joining five colleges, five research "
            "institutes, 13 laboratories and working farms, with about 10,000 students. It has Ukraine's "
            "only institute for the further training of veterinary managers and specialists.", None),
    "90": ("Q4221598", "Central Ukrainian National Technical University", "Central Ukrainian Technical", "hall",
           "Kropyvnytskyi's technical university, which began in April 1929 as an evening workers' institute "
           "of farm machine-building in what was then Zinovievsk. It trained engineers in foundry, forging "
           "and woodworking for the farm machinery works.", None),
    "21": ("Q1960862", "Volodymyr Dahl East Ukrainian National University", "East Ukrainian University", "hall",
           "A university founded in Luhansk in 1920, the first in which machine-building engineers were "
           "trained, and named in 1991 after the lexicographer Volodymyr Dahl, born in Luhansk. It moved to "
           "Sievierodonetsk, where the map shows it, after the occupation of 2014, and to Kyiv in 2022.",
           "UA4412011001"),
    "105": ("Q348791", "Admiral Makarov National University of Shipbuilding", "Shipbuilding University", "hall",
            "Mykolaiv's university of shipbuilding, founded in 1920, which trains engineers for "
            "shipbuilding, the maritime economy and allied industries. It is named after Admiral Stepan "
            "Makarov, who was born in the city.", None),
    "192": ("Q4314963", "National University \"Odesa Law Academy\"", "Odesa Law Academy", "hall",
            "A university of law in Odesa, set up as an academy in 1997 from the Law Institute of Odesa's "
            "Mechnikov University. It is now a centre of legal education, culture and science in Ukraine and "
            "one of its leading law schools.", None),
    "225": ("Q15008084", "Yurii Kondratiuk Poltava Polytechnic National University", "Poltava Polytechnic", "hall",
            "Poltava's technical university, named after Yurii Kondratiuk, the self-taught space-flight "
            "pioneer born in Poltava. Its main building, Classical work of the first half of the 19th "
            "century built as the Institute for Noble Maidens to a design by Aleksandr Shtaubert, is part of "
            "Poltava's Empire-style ensemble.", None),
    "9": ("Q4315125", "National University of Water and Environmental Engineering", "Water University", "hall",
          "The only university in Ukraine that trains specialists for water management, in Rivne. It grew "
          "from a hydrotechnical college into a university of water engineering, land reclamation, building "
          "and the environment.", None),
    "168": ("Q4446047", "Sumy State University", "Sumy University", "spire",
            "The main university of Sumy, founded in 1948 as a branch of the Kharkiv Polytechnic Institute. "
            "About 12,000 students study here in 55 majors, among them some 1,900 from almost 50 countries.", None),
    "171": ("Q4456097", "West Ukrainian National University", "West Ukrainian University", "hall",
            "Ternopil's university of economics, law and computing, founded in 1966 and formerly Ternopil "
            "National Economic University. It has signed the Magna Charta of European universities, and "
            "Viktor Yushchenko, President of Ukraine in 2005-2010, studied here.", None),
    "48": ("Q4497356", "Kherson State University", "Kherson University", "hall",
           "One of the oldest universities of southern Ukraine, in Kherson, founded in 1917 as a teachers' "
           "institute. It teaches 51 specialities to about 8,000 students, and while Kherson was occupied in "
           "2022 it worked from Ivano-Frankivsk.", None),
    "138": ("Q23985", "Khmelnytskyi National University", "Khmelnytskyi University", "hall",
            "The largest university of Khmelnytskyi Oblast, founded in 1962 as the general technical faculty "
            "of the Ukrainian Printing Institute. It has seven faculties teaching 154 programmes, with over "
            "5,000 students in 2019.", None),
    "88": ("Q3700286", "Pavlo Tychyna Uman State Pedagogical University", "Uman Pedagogical", "hall",
           "A teachers' university in Uman, Cherkasy Oblast, named after the poet Pavlo Tychyna, with 11 "
           "faculties, an institute and 38 departments. More than 10,000 students study here full-time and "
           "by correspondence, and since 2013 it has included the Kaniv college of culture and arts.", None),
    "140": ("Q4513533", "Chernihiv Polytechnic National University", "Chernihiv Polytechnic", "hall",
            "Chernihiv's technical university, founded in 1960 as the general technical faculty of the Kyiv "
            "Polytechnic Institute, now teaching engineering, economics and social sciences.", None),
}

# --------------------------------------------------------------------------------------- 7. curated landmarks
CURATED_MAX = 12
# (Wikidata item, name, short, motif, description): famous places none of the rules above shows.
CURATED = [
    ("Q914907", "Khortytsia Island", "Khortytsia", "cossack_fort",
     "The largest island on the Dnipro, 12.5 km long and up to 2.5 km wide, below the DniproHES dam in "
     "Zaporizhzhia. It played a central part in the history of the Zaporozhian Cossacks, and its oak groves, "
     "meadows and steppe are a national reserve with a rebuilt Cossack fortress."),
    ("Q1246092", "Lviv Opera House", "Lviv Opera", "opera",
     "Lviv's opera and ballet theatre, opened in 1900 to designs by Zygmunt Gorgolewski, at the head of "
     "Svobody Avenue in the UNESCO-listed old city. It is named after the soprano Solomiia Krushelnytska."),
    ("Q1857990", "Pyrohiv Museum of Folk Architecture", "Pyrohiv", "tserkva",
     "An open-air museum of 133.5 ha at Pyrohiv in the south of Kyiv, whose houses, churches and windmills "
     "come from every historical and ethnographic region of Ukraine, arranged by region in their own "
     "landscape."),
    ("Q1595364", "Pochaiv Lavra", "Pochaiv Lavra", "monastery",
     "An Orthodox monastery on a 60 m hill above Pochaiv, 18 km south-west of Kremenets, the largest "
     "Orthodox shrine of western Ukraine. It was Orthodox until 1720, Greek Catholic until 1831 and then "
     "Orthodox again; its Baroque Dormition Cathedral dates from 1771-1783."),
    ("Q141012", "Khotyn Fortress", "Khotyn Fortress", "fortress_river",
     "A stone fortress on the right bank of the Dniester at Khotyn, built by the Moldavian princes between "
     "the 13th and the 16th century. In 1621 Polish and Cossack armies held off the Ottomans here."),
    ("Q1866166", "Lubart's Castle", "Lutsk Castle", "castle_brick",
     "The upper castle of Lutsk, begun in the mid-14th century as the seat of Liubart, son of Gediminas and "
     "last ruler of united Galicia-Volhynia. One of the largest, oldest and best-preserved castles in "
     "Ukraine, it appears on the 200-hryvnia note."),
    ("Q3917633", "Independence Monument", "Independence Monument", "column_statue",
     "A 61 m column on Kyiv's Maidan Nezalezhnosti, put up in 2001 for the 10th anniversary of Ukraine's "
     "independence. It mixes Ukrainian Baroque and Empire style, is faced with white Italian marble, and is "
     "crowned by Berehynia, a woman holding a branch of guelder rose."),
    ("Q177817", "Pip Ivan Observatory", "White Elephant", "observatory",
     "An astronomical and weather observatory of the University of Warsaw, built in 1938 on the 2,028 m "
     "summit of Pip Ivan in Chornohora and known as the White Elephant. Long abandoned, it is now a mountain "
     "shelter with a rescue post, under restoration since 2012."),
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
         "measure_name": "hectares", "measure_by": "area", "ranked": False, "measure_unit": "ha",
         "kind_name": "Strict nature reserve", "title": "Strict nature reserves",
         "label": "A biosphere or nature reserve, the strictest protection",
         "text": f"Ukraine's 5 biosphere reserves and 19 nature reserves, the strictest protected land, by area in "
                 f"the state cadastre of 1 January 2025. Askania-Nova is shown with the Tentative List, so "
                 f"{count['strict_reserve']} appear here."},
        {"id": "national_park", "tile": "national parks", "kind": "natural", "kinds": ["natural"], "measure": "area_ha", "measure_name": "hectares",
         "measure_by": "area", "ranked": False, "measure_unit": "ha",
         "kind_name": "National nature park", "title": "National nature parks",
         "label": "One of Ukraine's 20 largest national parks",
         "text": "The 20 largest of Ukraine's national nature parks, by area in the state cadastre of 1 January 2025."},
        {"id": "monument", "tile": "monuments", "kind": "landmark", "kinds": ["landmark"], "measure": "sitelinks",
         "measure_name": "pages on Wikipedia and its sister sites", "measure_by": "how widely Wikipedia covers it",
         "ranked": False, "kind_name": "Monument of national significance",
         "title": "Monuments of national significance", "label": "A monument of national significance",
         "text": f"The {PER_REGION} monuments of national significance in each region with the most pages about them on "
                 "Wikipedia and its sister projects. Soviet and Russian imperial military memorials are left out, and a "
                 "site another rule shows is passed over."},
        {"id": "university", "tile": "universities", "kind": "university", "kinds": ["university"], "measure": "entrants",
         "measure_name": "full-time entrants", "measure_by": "full-time entrants", "ranked": False,
         "kind_name": "University", "title": "Universities",
         "label": "One of Ukraine's largest universities",
         "text": f"The {TOP_UNIVERSITIES} universities with the most full-time entrants in {ENTRANTS_YEAR}, and the "
                 "largest in each other region; there are no Ukrainian figures for Crimea and Sevastopol. Chernivtsi "
                 "University is shown as the World Heritage residence that is its main building."},
        {"id": "landmark", "tile": "landmarks", "kind": "landmark", "kinds": ["landmark"], "curated": True,
         "ranked": False, "kind_name": "Landmark", "title": "Landmarks", "label": "A famous place",
         "text": "Famous places that none of the rules above includes, chosen by hand."},
    ]
