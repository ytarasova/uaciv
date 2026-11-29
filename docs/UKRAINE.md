# Ukraine edition (`ua`)

A Ukraine edition of EarthCiv: Ukraine within its internationally recognised borders, its 24 oblasts, the Autonomous
Republic of Crimea and the two cities with the status of a region (Kyiv and Sevastopol), their 136 raions and 183
cities and towns, as they were before the full-scale invasion: population on 1 January 2022, the economy in 2021. Built
by `pipeline/ukraine.py` (with `ukraine_economy.py`, `ukraine_resources.py`, `ukraine_layers.py`, `ukraine_cityview.py`, `ukraine_culture.py` and `ukraine_wildlife.py`) into
`web/data/ua/`. This fork opens on it by default (`web/data/editions.json` `"default": "ua"`).

Run `uv run python -m pipeline serve` from the project root and open
[the local site](http://127.0.0.1:8765/?country=ua).

## Release notes

**First version (27 November 2026).** Adds the `ua` edition and makes it this fork's default: the map (3,568 land hexes
at 8 km), the 27 regions and 139 raions, 183 cities and towns, the five yields from SSSU's 2021 figures, ten lenses,
48 power plants, roads, rail, 32 airports and 8 World Heritage properties. The 26 cities of Donetsk and Luhansk
oblasts occupied since 2014 (by the Ministry for Reintegration's list, by KATOTTG code) have no economic figures, and
the other cities there are apportioned on the government-controlled population. Engine: panels and the hex tooltip read a
row's `population_year` (for Crimea's and Sevastopol's 2014 count). The world map now draws Ukraine and Russia from
Natural Earth's Ukraine point of view, so Crimea is in Ukraine there too. Not yet built: City View districts and
citizens, trade, military, disasters, ports, mines and oil and gas fields (see "Left out").

**Text review (28 November 2026).** Fixes the edition's own data and words after a review of every visitor-facing text:

* Ukraine's population change is −5.2% from 2011 to 2022, over the 25 regions with both years (it said −10.1%, as
  SSSU's national 2011 total includes Crimea and Sevastopol and its 2022 total does not). The People advisor says so.
* Names are in the national transliteration: power plants (Kyiv HPP, Zaporizhzhia NPP, Kremenchuk HPP, Middle Dnipro
  HPP), airports (Kropyvnytskyi, Berdiansk, Ihor Sikorskyi) and the Kamianets-Podilskyi airfield's own town. Mykolaiv
  airport, which OurAirports marks closed, is left out (31 airports).
* Cities take their current official names from COD-AB v05, like the raions: Sheptytskyi (formerly Chervonohrad),
  Samar, Shakhtarske, Pivdennoukrainsk, Pivdenne, Zlatopil, Siverskodonetsk, Sokolohirsk, Otamanivka.
* Shorter city labels ("estimated from Donetsk Oblast figures by population share (government-controlled part only)";
  "occupied since 2014: no economic figures"), Almanac paragraph on Donetsk and Luhansk, and advisor blurbs that only
  promise what the edition has.
* Wonders in alphabetical order under UNESCO's names (The Historic Centre of Odesa). Rule texts are one or two
  sentences, each wonders rule has a short `label` for tooltips, and the method notes moved here and to the Almanac's
  source entries. Each yield and plant type has one line; the long caveats are said once. Vintages give the date
  retrieved. The browser tab reads "UACiv — Ukraine".

**Roads, rail and metro from OpenStreetMap (28 November 2026).** Roads and rail now come from OpenStreetMap as it
stood on 1 January 2022 (Geofabrik's snapshot, ODbL) instead of Natural Earth, so the lines join up and none leads
nowhere: before, 93 road and 195 rail dead ends (45 and 48 at the land border, 32 and 13 by water where bridges were
dropped, the rest snapping breaks), 14 road pieces; now every dead end is at a city, the frame or the coast, roads are
one network, and rail two (the mainland and Crimea, whose lines across the isthmuses do not join up in OSM). The
neighbours' main roads and rail are drawn in the margin from Natural Earth, so lines run on to the frame. New:

* the Kyiv, Kharkiv and Dnipro metros and the Kryvyi Rih metro-tram, in their line colours, drawn wider for more
  2021 passengers (SSSU: Kyiv 319 million, Kharkiv 159 million, Dnipro 5 million), from the region view in;
* airports sized by 2021 passengers (CFTS: 11 airports, Boryspil 9.4 million);
* 18 seaports, nine with USPA's 2021 cargo (Pivdennyi 53.5 million tonnes); Crimea's ports and airports are shown
  without a figure.

The Kerch bridge is never drawn. Engine: a generic `metro` layer (any edition may ship `infrastructure.json`
`metro`; none must), drawn with the rail switch; `check()` accepts links abroad and over water.

**City View: city extents, districts and citizens (28 November 2026).** Cities now take the land their buildings
cover: Kyiv 9 hexes, Dnipro 7, Kharkiv 6, Odesa, Donetsk and Lviv 5, Zaporizhzhia, Kryvyi Rih and Mykolaiv 4 (249 hexes in
all; the 156 towns and smaller cities stay one hex). The City View's Districts and Citizens tabs are filled:

* **Districts** are OpenStreetMap land use inside the city on 1 January 2022 (industrial land in 150 cities, shops and
  offices in 59, universities and colleges in 45, airports in 35, stadiums in 18, ports in 4), each on a hex of its
  own, the one that holds most of its land or the free one nearest it, with the city's estimated employees in the matching industries. Military land is never read.
* **Citizens**: ages (the city's own for UNFPA's 30 cities and Kyiv, the oblast's mix for the other 125), education
  (the oblast's, Labour Force Survey 2021) and occupations (Ukraine's urban mix). Sevastopol and the 26 cities occupied
  since 2014 have neither tab's figures (rules 3 and 4).

Engine: a district may carry the hex its data puts it on (`cell`) and its land (`area_km2`); `rule.positions: "real"`
says so in the City View. A citizens row may carry a `note` (its basis). See "City View" below.

**Using the City View.** Click a city's banner, then "City View" (or open a city panel's "City View" button). The map
zooms to the city's hexes, outlined in its oblast's colour; each district's plaque stands on a hex of
its own, on or near its land. In the dock,
Districts lists each district's land (km² and share of the city's hexes) and its estimated jobs, with the rule under
"How districts are chosen"; Citizens shows rows of figures for ages, education and occupations, each line naming its
basis ("Kharkiv's own", "Lviv Oblast's mix", "Ukraine's urban mix"). Hover or tap a figure for its share.

**What a visitor sees.** Open Culture for the wonders list, People for the population change, Energy and Commerce for
the renamed plants and airports, and any Donbas city's banner for the shorter label. Almanac › Sources gives each
source's method and retrieval date.

**Regional culture (28 November 2026).** Each oblast's panel, each city's City View and the Culture advisor show the
region's dishes, crafts, music, rites and festivals (`culture.json`):

* **All 129 elements of the National List of Intangible Cultural Heritage** (Ministry of Culture, order of 25 September
  2026), each under the region the list places it in and badged with its protection number ("National list No. 044").
  Lviv Oblast has 16, Ivano-Frankivsk 19, Chernivtsi 15.
* **UNESCO's 7 Ukrainian elements** (Petrykivka painting, the Cossack songs of Dnipropetrovsk Oblast, Kosiv ceramics,
  ornek, borscht, pysanka and the kobza and lira programme) carry a UNESCO badge linking UNESCO's page.
* **Across Ukraine**: borscht, pysanka, holubtsi, the Generous Evening, Christmas Eve and Christmas, the Holy Evening
  supper and two country-wide safeguarding practices are shown once, on one line under every region, not as its own.
* **Crimean Tatar heritage is Crimea's**: ornek, chiberek and yantyk, the coffee tradition and Agyr ava.
* **Selected by this project**, marked as such and each linking its source: two picks each for the four regions with
  fewer than two official elements (Kherson, Sevastopol, Khmelnytskyi, Kirovohrad). See "Culture" below.

Engine: a new optional file, `culture.json`, any edition may ship (`docs/DATA_CONTRACTS.md`); without it the panel
section, the City View tab and the advisor section are not shown.

**Using the culture.** Click an oblast for its Culture section (each entry's badge opens its source), open a city's City
View and its Culture tab ("Culture of Lviv Oblast"), or open the Culture advisor and pick a region.

**Wonders by seven rules (28 November 2026).** The map's wonders grow from the 8 World Heritage properties to 159
sites, each chosen by a published rule (`wonders.json` `rules`, the Culture advisor's "Wonders" list):

* **World Heritage**: the 8 properties, as before.
* **Tentative List**: Ukraine's 17 UNESCO Tentative List entries at 16 sites (the Sudak fortress stands for two), from
  the Kamianets-Podilskyi canyon and castle to Derzhprom and the Trypillia settlements.
* **Strict nature reserves**: the 5 biosphere reserves (a new wonder kind, `habitat`, on a teal plinth) and 19 nature
  reserves of the Ministry of Environment's cadastre of 1 January 2025, ranked by area; Askania-Nova is shown with the
  Tentative List, so 23.
* **National nature parks**: the 20 largest by the cadastre's area, from Podilski Tovtry (261,316 ha) down.
* **Monuments of national significance**: the 2 in each of the 27 regions with the most Wikipedia and sister-project
  pages (Wikidata sitelinks), after the owner's review (Soviet and Russian imperial military memorials are left out;
  see "Wonders" below). 54.
* **Universities**: the 10 with the most full-time entrants in 2019 (Ministry of Education admissions data) and the
  largest in each other region: 30, with Chernivtsi University shown as the World Heritage residence it occupies.
* **Landmarks**: 8 chosen by hand: Khortytsia, the Lviv Opera, Pyrohiv, Pochaiv Lavra,
  Khotyn Fortress, Lubart's Castle, the Independence Monument and the Pip Ivan observatory.

Every wonder has a description written for this map and a drawing from the art kit; a new kit motif, **steppe**
(feather grass and a kurgan with a stone idol), draws the steppe reserves. Engine: a wonder kind `habitat`, a rule's
`measure_by` ("#3 by area"), a Tentative List entry's `metrics.submitted`, and a rule's own `title` and `tile` word in
the Culture advisor (`docs/DATA_CONTRACTS.md`).

**Using the wonders.** Turn on Wonders in the Map menu (it is on by default). Zoomed out, the top-ranked site of each
rule shows first; zoom in for the rest. Hover a wonder for what it is, its rule and its figure (area, entrants, Wikipedia
pages or the year UNESCO listed it). Open the Culture advisor for the seven lists: pick a kind (Nature, Biosphere
reserves, Universities, Landmarks), hover a row to find it on the map, click it to fly there.

**Using the roads, rail and metro.** Zoom to the region view to see the main roads and rail lines; zoom in further for
regional roads and branch lines. Lines now run across the Dnipro on its bridges and on into the neighbouring countries
to the map's edge. Zoom into Kyiv, Kharkiv, Dnipro or Kryvyi Rih (or open its City View) to see the metro lines in
their colours, with a dot at each stop; the Map menu's Railroads switch shows or hides them with the rail. Hover an
airport or a port for its 2021 passengers or cargo, and open Commerce to rank them.

**Resources and industry in 2021 (28 November 2026).** The resource layer shows Ukraine's power, industry, mines and
farms as they stood in 2021, from public international datasets, in place of WRI's 48 power plants:

* 156 power plants from Global Energy Monitor's Integrated Power Tracker, their units in service in 2021 summed per
  plant: 54.3 GW (coal 21,477 MW, nuclear 13,835, gas 8,277, hydro 4,597, solar 2,899, pumped storage 1,985, wind
  1,231). Wind farms and gas-fired heat and power plants, which WRI lacked, are now there.
* 10 steel works with their 2021 crude steel output and 16 gas fields with their 2019 output (Global Energy Monitor).
* 77 mines from OpenStreetMap: coal in the Donbas, the Lviv-Volyn basin and the Dnipro lignite basin, iron ore in the
  Kryvbas and at Horishni Plavni, manganese at Pokrov and Marhanets, uranium, titanium and salt. 16 are sized by the
  explored reserves of the one balance entry that has exactly their name (Derzhgeonadra), marked "derived": no open
  dataset gives a mine's output. Every name is in the national transliteration; Soviet-era names give way to the
  mineral and the nearest city.
* 61 farm markers: each oblast's two or three leading products of 2021 (wheat, maize, sunflower, sugar beet, cattle,
  pigs, poultry), on its cropland, with the oblast's harvest or herd and its share of Ukraine's (SSSU).
* The app says "Pre-war (2021) data from public international datasets" in the Energy advisor and the Almanac.
  Substations, lines, depots, pipelines, military land, elevators and bridges are left out (martial-law guidance).

Engine: an icon id that `icons.js` lacks but the art kit draws as a resource icon (`wheat`, `coal`, `steel`…) is drawn
by the kit, on the map's medallion, in panels and in the advisor; the Energy advisor sizes any unit.

**Using the resources.** Press **R** or the Resources button. At the country view each oblast shows its two headline
sites; zoom in for every site, up to three per hex. Hover a marker for its name, size and source year. Open the
Energy & Resources advisor to filter by type (Power plants, Hydro, Wind & solar, Steel works, Gas fields, Mines, Farm
products), rank the sites and read "Read with care". A farm marker stands for its whole oblast, not one farm.

**Wildlife (28 November 2026).** Wetlands and a signature animal for every region:

* **Ramsar wetlands**: the 25 largest of Ukraine's 50 Wetlands of International Importance, by official area, from the
  Ramsar Sites Information Service. 10 of them lie inside the OpenStreetMap boundary of a reserve or park the map
  already shows (Tendrivska Bay in the Black Sea reserve, the Kyliiske Mouth in the Danube reserve, four Polissia
  mires in the Rivne reserve …): they are named in that wonder's tooltip. The other 15 are new habitat wonders, each
  described from its own Ramsar summary, from the Eastern Syvash (165,000 ha) and Karkinitska Bay in Crimea and
  Kherson to the Azov spits, the Dniester delta and the Polissia floodplains. Only points, names and areas are used:
  the service states no licence, so no Ramsar boundary is shipped.
* **Signature animals**: each of the 27 regions shows the animal most typical of it, by open records 1990-2021: of
  18 shortlisted species, the one whose openly licensed GBIF records are most concentrated in the region compared
  with the country (with at least 10 records there). The brown bear in Ivano-Frankivsk, the lynx in Zakarpattia,
  Przewalski's horse in Kyiv Oblast, the moose in Zhytomyr and Rivne, the common crane in Volyn, Poltava,
  Dnipropetrovsk and Kirovohrad, the great bustard in Donetsk, Zaporizhzhia and Mykolaiv, the steppe marmot in
  Kharkiv and Luhansk, the Dalmatian pelican in Odesa, the great white pelican in Kherson, the harbour porpoise in
  Crimea, the common dolphin in Sevastopol, the sterlet in Chernihiv, Sumy and Chernivtsi, the grey wolf in Cherkasy
  and the black stork in Lviv, Ternopil, Khmelnytskyi, Vinnytsia and Kyiv. The icon stands on suitable land in the
  region, never where an animal was recorded.
* Turn on **Wildlife** in the Map menu (on by default) for the icons; hover one for the animal, its records and its
  Red Data Book status. Click a region for its "Signature animal" line, or open the Land advisor's Wildlife section to
  compare regions and fly to one.

Engine: an optional `animals.json` any edition may ship (`docs/DATA_CONTRACTS.md`), drawn as its own map layer with a
Wildlife switch, a Wildlife section in the region panel and the Land advisor; a wonder rule's own `kind_name` for its
tooltip, a wonder's `metrics.ramsar`, and the Culture advisor's kind "Habitats" (biosphere reserves and Ramsar
wetlands). New kit icons: the **black stork**, the **moose**, the **great bustard** and the **common crane**.

**Great People (28 November 2026).** Each oblast's panel, each city's City View and the Culture advisor show the Great
People born there: 447 people in all, five for each of the 27 regions and up to three for each of the 146 cities with
anyone on record, by the number of Wikipedia language editions about them. Any era counts, from the princes of Kyivan
Rus' to people killed in the full-scale war; Wikidata's nationality labels play no part, so Gogol, Malevich, Korolyov
and Repin are Great People of Ukraine. Each has a medallion (a freely licensed portrait kept with the site, 348 of them,
its author credited once in the advisor, or the class's icon), years, a class, one line in this project's words and up
to two notable works or inventions. The Soviet nomenklatura, leaders of Russian proxy entities and people convicted of
violent crimes are left out by rule (35 who would otherwise be listed; see "Great People"). Contested national figures
(Khmelnytsky, Petliura, Makhno, Bandera and others) stay, each with a one-line note naming what is disputed.

Engine: a new optional file, `people.json`, any edition may ship (`docs/DATA_CONTRACTS.md`); without it the panel
section, the City View tab and the advisor section are not shown.

**Using the Great People.** Click an oblast and scroll its panel to Great People; open a city's City View and its Great
People tab for the people born inside the city's boundary and the rest of its region's five; or open the Culture
advisor and pick a region; its "Picture credits" list names every portrait's author and licence, linking its
Commons page.

## Rules

These are the owner's rules; `tests/test_ukraine_edition.py` has one test class for each.

1. **Internationally recognised borders.** The 27 first-level regions of OCHA's COD-AB and their raions. Neighbouring
   land comes from Natural Earth v5.1.2's Ukraine point-of-view file `ne_10m_admin_0_countries_ukr.geojson`, never the
   default countries file (which draws Crimea in Russia). Every point layer (power plants, airports, wonders) is kept
   by its position inside the OCHA borders, never by a country code. (`BordersTest`)
2. **Pre-war baseline.** Population on 1 January 2022, the economy in 2021; `label_years` is on, so every figure shows
   its year. (`BaselineTest`)
3. **Crimea and Sevastopol.** SSSU has published nothing for them since 1 January 2014. Their rows show SSSU's 1 January
   2014 population, with `population_year: 2014`, and every other figure is null ("no data"), never zero and never an
   occupation-era figure. (`CrimeaAndSevastopolTest`)
4. **Donetsk and Luhansk.** Population covers the whole oblast (SSSU's estimates); GRP, employees and wages cover only
   the government-controlled parts. The cities of the parts occupied since 2014 therefore have no economic figures; the
   other cities there are apportioned on the government-controlled part's population, and the two oblasts' GRP per
   person divides by it. The text pack and the Almanac say so. (`DonbasTest`)
5. **City economy is an estimate.** No city-level economic figures are published. A city's yields, jobs and GRP are its
   oblast's apportioned by its share of the oblast's population, and the banner tooltip and City View (through the
   city's `full` name: "estimated from <oblast> figures by population share"), the city panel and the Almanac say so.
   Kyiv is a region, so Kyiv's are its own published figures. (`CityEstimateTest`)
6. **A figure not published is null, never zero.** (`NoZeroForUnpublishedTest`)
7. **Licences.** Only sources whose licence allows redistribution of what the map shows; never WDPA. Each is cited
   below and in `sources.json` with its licence as the publisher states it. (`SourcesTest`)

## Data and map methods

| Publisher and dataset | Vintage | Licence | What the map uses |
| --- | --- | --- | --- |
| [OCHA, from the State Scientific Production Enterprise Kartographia: Ukraine Subnational Administrative Boundaries (COD-AB)](https://data.humdata.org/dataset/cod-ab-ukr) | v05, valid from 1 September 2025 | CC BY-IGO | Oblast and raion of every hex; Ukraine's borders |
| [SSSU, via data.gov.ua: Present population by region, raion and territorial hromada, 1 January 2022 (table 225)](https://data.gov.ua/dataset/cae08549-20f4-403d-9ce0-dd306ed9095c) | 1 January 2022 | Creative Commons Attribution (data.gov.ua) | Population of Ukraine, its regions, raions and cities; urban share |
| [SSSU, via data.gov.ua: Population size and structure, 1989-2022 (SDMX)](https://data.gov.ua/dataset/7b2cffb7-28f9-488b-85c6-fe364a42adde) | 1989-2022 | Creative Commons Attribution (data.gov.ua) | Population change 2011-2022; children and older people; Crimea and Sevastopol on 1 January 2014; ages of Kyiv and the oblasts (City View) |
| [OCHA, from Kartographia: Ukraine settlements gazetteer (COD-GZ), admin level 4](https://data.humdata.org/dataset/cod-gz-ukr) | 5 March 2024 | CC BY-IGO | City positions and English names |
| [SSSU, via data.gov.ua: Gross regional product at current prices](https://data.gov.ua/dataset/6e24b7d1-218f-4899-b187-19de3ad1ded6) | 2021 | Creative Commons Attribution (data.gov.ua) | Gold (GRP) |
| [SSSU, via data.gov.ua: Enterprise Labour Survey](https://data.gov.ua/dataset/857e0f8d-c1d8-4fd2-a43b-5016e46435b1) | 2021 annual | Creative Commons Attribution (data.gov.ua) | Food, Production, Science and Culture (employees by KVED section); jobs by industry; average wage |
| [SSSU, via data.gov.ua: Labour Force Survey, annual](https://data.gov.ua/dataset/64f52dac-f2a8-4d84-9e26-294a92746828) | 2021 annual | Creative Commons Attribution (data.gov.ua) | Unemployment; education by oblast and occupations (City View) |
| [Ministry for Reintegration of the Temporarily Occupied Territories, via the Verkhovna Rada's legislation portal: List of territories where hostilities are (were) conducted or temporarily occupied by the Russian Federation (order No. 309 of 22.12.2022), section II](https://zakon.rada.gov.ua/laws/show/z1668-22) | Edition of 20 March 2025 | No licence stated (an official act, which Ukrainian copyright law does not protect) | Which settlements were outside government control on 1 January 2022 |
| [National Bank of Ukraine: official hryvnia rate](https://bank.gov.ua/en/markets/exchangerates) | 2021 | Cited as the National Bank of Ukraine's (no licence stated) | The 2021 dollar rate quoted in the Almanac |
| [NOAA NCEI (via ERDDAP): ETOPO1 Global Relief Model](https://www.ncei.noaa.gov/products/etopo-global-relief-model) | ETOPO1, 1 arc-minute | Public domain | Elevation, relief and water depth |
| [Impact Observatory, Microsoft and Esri: Sentinel-2 10m Land Use/Land Cover](https://livingatlas.arcgis.com/landcover/) | Latest annual map | CC BY 4.0 | Terrain colours; Forest, Cropland and Built-up lenses |
| [Natural Earth v5.1.2 (Ukraine point of view)](https://www.naturalearthdata.com/) | v5.1.2 | Public domain | Neighbouring land, lakes and rivers |
| [OpenStreetMap contributors, via Geofabrik: Ukraine on 1 January 2022](https://download.geofabrik.de/europe/ukraine.html) | Snapshot of 1 January 2022 (`ukraine-220101.osm.pbf`) | ODbL | Roads, rail and metro; City View districts (land use) |
| [Overture Maps Foundation, from OpenStreetMap contributors and Microsoft: buildings](https://docs.overturemaps.org/guides/buildings/) | Release 2026-11-18.0 | ODbL | City extents (footprints) |
| [UNFPA, via HDX: Ukraine subnational population statistics (COD-PS)](https://data.humdata.org/dataset/cod-ps-ukr) | 1 January 2022 | CC BY (Creative Commons Attribution International) | Ages of 30 cities in the City View |
| [Natural Earth v5.1.2 roads and railroads](https://www.naturalearthdata.com/) | v5.1.2 (1:10m) | Public domain | The neighbours' roads and rail, in the margin |
| [OurAirports (David Megginson)](https://ourairports.com/data/) | Date retrieved (in the Almanac) | Public domain | Airport positions and codes |
| [CFTS, via Ukrainian Wikipedia: airport passengers](https://uk.wikipedia.org/wiki/Пасажиропотік_аеропортів_України) | 2021 | CC BY-SA 4.0 | Airport sizes |
| [Ukrainian Sea Ports Authority, via UkrAgroConsult: seaport cargo](https://ukragroconsult.com/en/news/grain-is-a-leader-in-transshipment-volumes-in-ukrainian-seaports/) | 2021 | Facts as published by a state enterprise | Port sizes |
| [SSSU: Transport of Ukraine 2021, table 2.52](https://ukrstat.gov.ua/) | 2021 | CC BY 4.0 | Metro line widths |
| [Global Energy Monitor: Global Integrated Power Tracker](https://globalenergymonitor.org/projects/global-integrated-power-tracker/), via a [Zenodo mirror](https://zenodo.org/records/23943099) | September 2026 release, read at 2021 status | CC BY 4.0 | Power plants |
| [Global Energy Monitor: Global Steel Plant Tracker](https://globalenergymonitor.org/projects/global-steel-plant-tracker/), via [Zenodo](https://zenodo.org/records/16893375) | April 2024 (V1), 2021 crude steel | CC BY 4.0 | Steel works |
| [Global Energy Monitor: Europe Gas Tracker](https://globalenergymonitor.org/projects/europe-gas-tracker/), via [Zenodo](https://zenodo.org/records/16893480) | May 2024, 2019 output | CC BY 4.0 | Gas fields |
| [SSSU, via data.gov.ua: area, harvest and yield of crops by region](https://data.gov.ua/dataset/e1b16ae7-9ab0-45e8-99c4-4cce58f0e60c), checked against [table 168](https://data.gov.ua/dataset/aa008d78-a343-4822-b665-643770f8928c) | 2021 | Creative Commons Attribution (data.gov.ua) | Farm markers (crops) |
| [SSSU, via data.gov.ua: livestock by region](https://data.gov.ua/dataset/da1b072b-4013-46da-ab14-498855949c7f) | End of 2021 | Creative Commons Attribution (data.gov.ua) | Farm markers (livestock) |
| [Derzhgeonadra, via data.gov.ua: state balance of mineral reserves, solid minerals](https://data.gov.ua/dataset/b196ead2-873f-4afe-a665-248ff098d82e) | Reserves on 1 January 2021 | Creative Commons Attribution (data.gov.ua) | Size of mine sites (derived) |
| [OpenStreetMap contributors, via Geofabrik: mines and quarries](https://download.geofabrik.de/europe/ukraine.html) | Snapshot of 1 January 2022 | ODbL | Mine sites |
| [Wikidata contributors: UNESCO World Heritage properties in Ukraine](https://www.wikidata.org/) | Date retrieved (in the Almanac) | CC0 | World Heritage wonders |
| [UNESCO World Heritage Centre: Tentative List of Ukraine](https://whc.unesco.org/en/tentativelists/state=ua) | As of 2026 | Facts as published by UNESCO | Tentative List wonders (ids, years, components) |
| [Ministry of Environmental Protection and Natural Resources, via data.gov.ua: State cadastre of the nature reserve fund](https://data.gov.ua/dataset/b82cd3eb-7e9c-49cd-9f26-8fb28ab3dd4e) | 1 January 2025 (`dani2024.xlsx`) | CC BY 4.0 | Strict reserves and national nature parks, and their areas |
| [Wikidata contributors: wonder sites and monuments of national significance](https://www.wikidata.org/) | Date retrieved (in the Almanac) | CC0 | Positions of the wonders; monuments and their sitelinks |
| [Ministry of Culture and Strategic Communications: State Register of Immovable Monuments, national significance](https://mincult.gov.ua/kulturna-spadshchyna/derzhavnyy-reiestr-nerukhomykh-pam-iatok-ukrainy/) | Regional lists of 2023-2026 | CC BY 4.0 | The designation of the monument wonders |
| [Ministry of Education and Science (EDEBO), via data.gov.ua: Admissions to higher education by specialty](https://data.gov.ua/dataset/caa6a9a2-16b9-491d-8a49-6fa64ef770ed) | 2019 admissions | Creative Commons Attribution (data.gov.ua) | University wonders |
| [Ministry of Culture of Ukraine: National List of Intangible Cultural Heritage Elements of Ukraine](https://mincult.gov.ua/kulturna-spadshchyna/natsionalnyy-perelik-elementiv-nematerialnoi-kulturnoi-spadshchyny-ukrainy/) | Consolidated list, order of 25 September 2026 | CC BY 4.0 | Culture: the 129 elements and their regions |
| [Ramsar Convention Secretariat: Ramsar Sites Information Service](https://rsis.ramsar.org/), site centroids (WFS) | Date retrieved (in the Almanac) | Not stated (site points and facts only) | Ramsar wetland wonders: point, name and area only |
| [GBIF.org: occurrence counts](https://www.gbif.org/), from datasets under CC0 1.0 or CC BY 4.0 (each listed in the Almanac) | Records 1990-2021, date retrieved | CC0 1.0 and CC BY 4.0 datasets only | Signature animals and their record counts |
| [GBIF.org: List of animal species included into the Red Data Book of Ukraine](https://www.gbif.org/dataset/bca0cf23-b459-4164-a552-9b90825ee255) | Checklist of 9 March 2023 | CC0 1.0 | Red Data Book status of the animals |
| [UNESCO: Intangible Cultural Heritage elements of Ukraine](https://ich.unesco.org/en/state/ukraine-UA), via data.unesco.org (dataset ich001) | Date retrieved (in the Almanac) | CC BY-SA 4.0 | Culture: the 7 elements on UNESCO's lists, their titles and years |
| Regional picks, each citing its page (Ukrainian and English Wikipedia, Dzerkalo Tyzhnia, UNIAN, Ukrainer) | As each page states | Facts cited from each page, text written by this project | Culture of Kherson, Sevastopol, Khmelnytskyi and Kirovohrad |

Licences are as each publisher's page states them. data.gov.ua gives SSSU's datasets "Creative Commons Attribution"
(its CKAN `license_title`, linking the Open Definition's cc-by page); stat.gov.ua's footer says its content is under
CC BY 4.0 unless stated otherwise. HDX lists the COD-GZ gazetteer as "Creative Commons Attribution for
Intergovernmental Organisations"; HDX's pages answered automated requests with a challenge at build time (HTTP 202 or
403), so the COD-AB licence is taken to be the same as the gazetteer's (both are OCHA's Ukraine CODs from Kartographia):
check it on the dataset page before publishing. The NBU states no licence for its rate archive; the edition quotes one
mean rate as a fact, with attribution. The Ministry's list is an official act published on the Verkhovna Rada's portal; the portal states no
licence, and the Law of Ukraine "On Copyright and Related Rights" does not extend copyright to official acts of state
bodies, so the edition reads it and cites it. WDPA (Protected Planet) is not used: its terms forbid commercial use.
OpenStreetMap is credited as ODbL asks: "Roads, rail and metro: © OpenStreetMap contributors, ODbL
(openstreetmap.org/copyright)", in the Almanac and in the source's entry; the hex links derived from it are a derivative
database under the same licence. So are the City View's footprints (from Overture's buildings, which are ODbL as
OpenStreetMap's derivative; Microsoft's footprints in it are CDLA Permissive 2.0 at their source) and districts, each
credited in its Almanac entry. UNFPA's COD-PS is "Creative Commons Attribution International (CC BY)" on HDX. CFTS asks for a link when its figures are reprinted, and the ports' press pages say
the same: the figures are used as facts, each cited with its page. Pivdennyi's 53.47 million tonnes is USPA's own news
title of January 2022 (archived on the Wayback Machine); the other eight ports are USPA's 11 January 2022 release as
UkrAgroConsult quotes it.

**Map.** Lambert azimuthal equal-area centred at 31.2°E 48.5°N (`+proj=laea +lat_0=48.5 +lon_0=31.2 +datum=WGS84`).
Hexes have an 8 km radius: **3,568 land hexes** on a 119×100 grid (Ukraine is about 7.5% of the lower 48's area, so the
U.S. 25 km hexes would leave too few). A margin of 150 km shows Poland, Slovakia, Hungary, Romania, Moldova, Belarus and
Russia as neighbouring land, and the Black Sea and the Sea of Azov as water. Each hex takes the region holding most of
its seven samples, and the raion of that region holding most of them.

**Sevastopol** is 57 km² in OCHA's v05 boundaries (the land around the city belongs to Crimea's Bakhchysarai raion in
the 2020 reform), too small to win an 8 km hex: it is given the hex at its representative point, so it has one hex.
Kyiv has five.

**Population.** SSSU's present (наявне) population on 1 January 2022, table 225: every oblast, raion, hromada and
settlement, split urban and rural. It has no rows for Crimea and Sevastopol, and its Donetsk and Luhansk figures are
SSSU's whole-oblast estimates from birth, death and registration records. Ukraine's total, 41,167,335, is the sum of
the 25 other regions, as SSSU publishes it. The SDMX series (table 225's figures to the person for 2022, checked at build
time) gives 1 January 2011 for population change, the permanent population by single year of age for the age lenses,
and Crimea's and Sevastopol's 1 January 2014 populations (1,967,259 and 385,870), the last SSSU published.

## Cities

A city is a settlement of **20,000 or more residents** on 1 January 2022 (SSSU table 225; 181 settlements), placed at the
representative point that OCHA's gazetteer gives for its KATOTTG code. Its English name is COD-AB v05's (valid from 1
September 2025), the same naming date as the raions, so the towns renamed in 2024-2025 take their current names, with
the gazetteer's (5 March 2024) as the former one in the `full` name: Sheptytskyi (formerly Chervonohrad), Samar
(formerly Novomoskovsk), Shakhtarske (formerly Pershotravensk), Pivdennoukrainsk, Pivdenne, Zlatopil, Siverskodonetsk,
and the occupied Sokolohirsk (formerly Pervomaisk) and Otamanivka (formerly Molodohvardiisk).
50,000 or more is a city (`metro`, 78 of them), the rest towns (`micro`). Kyiv and Sevastopol are added as the regions
they are: Kyiv's footprint starts from its five hexes, Sevastopol's from its one (see "City View" for how footprints
grow). That makes 183. Each banner takes the hex at its point
if that hex is its region's and free, else the nearest free hex of its region, so satellite towns of Kyiv sit on nearby
Kyiv Oblast hexes.

Crimean towns are not on the map: SSSU has no settlement figures for them after 2014, and no Ukrainian source for their
1 January 2014 counts was found in machine-readable form.

**Economy of a city (rule 5).** SSSU publishes no economic figures for cities. A city's employees by industry, its
yields and its GRP are its oblast's multiplied by its share of the oblast's residents (`estimate_share`, with
`estimated: true`), so a city's GRP per person is its oblast's. Its `full` name ends "estimated from <oblast> figures by
population share", which the banner tooltip, the City View header and the city panel show; in Donetsk and Luhansk
oblasts the share is of the **government-controlled part's** residents, and the label adds "(government-controlled
part only)". Kyiv's reads "Kyiv, the capital, a city with the status of a region (its own published figures)". Rates are not apportioned: cities other than Kyiv have no unemployment or wage. Raion-level figures exist only
for wages, which are not a yield, so no raion apportioning is used. Kyiv's figures are its own; Sevastopol's are null.

**Cities occupied since 2014 (rule 4).** SSSU's 2021 Donetsk and Luhansk figures cover only the government-controlled
parts, so a city outside government control before 2022 has no share of them. Which settlements those are comes from
section II of the Ministry for Reintegration's list of temporarily occupied territories (order No. 309 of 22.12.2022,
edition of 20 March 2025 pinned, `pipeline/ukraine_economy.py` `occupied_prefixes`): every unit, by KATOTTG code (a
whole raion, a hromada or a settlement), whose occupation began before 1 January 2022 and had not ended by then. In
Donetsk Oblast that is the Horlivskyi, Donetskyi and Kalmiuskyi raions and seven villages; in Luhansk Oblast the
Alchevskyi, Dovzhanskyi, Luhanskyi and Rovenkivskyi raions and two villages (from 2015). A settlement is matched by its
code prefix, never by name, so the Pervomaisk in Luhansk Oblast (now Sokolohirsk) is on the list and the one in Mykolaiv Oblast is not.
These **26 cities** keep SSSU's population estimate and have every yield, job and GRP figure null, with
`occupied_since: 2014` and the label "occupied since 2014: no economic figures" (SSSU's oblast figures cover only the
government-controlled part): Donetsk, Luhansk, Makiivka, Horlivka, Alchevsk, Khrustalnyi, Yenakiieve,
Kadiivka, Dovzhansk, Khartsyzk, Chystiakove, Antratsyt, Shakhtarsk, Snizhne, Rovenky, Brianka, Sorokyne, Sokolohirsk
(formerly Pervomaisk), Yasynuvata, Khrestivka, Holubivka, Perevalsk, Debaltseve, Dokuchaievsk, Otamanivka (formerly Molodohvardiisk) and
Sukhodilsk. (The list dates Debaltseve's raion from 7 April 2014, though the town itself was taken in February 2015.)

**The government-controlled population** of each oblast is its 1 January 2022 population minus its settlements on that
list (SSSU table 225's settlements add up to the oblast exactly; checked at build time): **1,789,844 of 4,059,372** in
Donetsk Oblast and **627,294 of 2,102,921** in Luhansk Oblast. It is `controlled_population`, and also the oblast's
`gdp_population` and `employed_population`, so GRP per person (₴158,296 and ₴83,111) and the share of residents in work
divide by it. The other cities of the two oblasts are apportioned on it: Kramatorsk's share is 8.2% of the controlled
population. Ukraine's `gdp_population` and `employed_population` likewise leave the occupied parts out (37,422,180
residents), while its population stays SSSU's 41,167,335.

## Economy

Built by `pipeline/ukraine_economy.py` (standard library only, so the tests run its rules without the build group).

| Yield or figure | Source | Year | Geography |
|---|---|---|---|
| **Gold** = GRP | SSSU gross regional product, current prices | 2021 | region |
| **Food** = KVED A; **Production** = B, C, D, E, F; **Science** = J, M, P; **Culture** = I, R | SSSU Enterprise Labour Survey, average registered employees | 2021 | region; cities are estimates |
| Jobs by industry | the same, all 18 KVED sections (D and E merged as utilities) | 2021 | region |
| Unemployment | SSSU Labour Force Survey, ILO rate, ages 15-70 | 2021 | region |
| Average wage | SSSU Enterprise Labour Survey, average monthly wage | 2021 | region and raion |

**Gold is GRP in current 2021 hryvnias.** The 25 regions add up exactly to Ukraine's GDP, ₴5,450,849 million (checked
at build time). Crimea and Sevastopol are "NA" since 2014; Donetsk and Luhansk cover the government-controlled parts
(₴283,326 million and ₴52,135 million). GRP per person divides by the residents on 1 January 2022 (`gdp_population`): in
Donetsk and Luhansk, those of the government-controlled part (see "Cities"). SSSU publishes no GRP by industry for regions, so there is no GDP-by-industry
breakdown.

**Employees.** The Enterprise Labour Survey covers legal entities and their units with **10 or more employees**: small
firms, sole proprietors, farms run by households and informal work are not in it, so Food (399,222 employees in 2021) is
far below the Labour Force Survey's 2.7 million people working in agriculture. Employees are counted where they work.
The survey's 2014-2021 figures exclude Crimea, Sevastopol and part of Donetsk and Luhansk oblasts. `nation.json`
`employed_year` (2021) labels every worker figure.

**Unemployment** is the ILO rate of residents aged 15-70 (Ukraine 9.9%; Kyiv 7.1%). Its Donetsk and Luhansk figures
cover the government-controlled parts.

**Dollars.** The engine shows one currency, so figures are in hryvnias (₴) and the Almanac and the Gold yield quote the
NBU's 2021 average, **27.2835 UAH per USD** (the mean of its 365 daily official rates, checked against the downloaded
rates at build time; `nation.json` `usd_rate`): Ukraine's GDP was about $199.8 billion and Kyiv's GRP about $46.8 billion.

**National and Kyiv totals, 2021:**

| Yield | Ukraine | Kyiv |
|---|---|---|
| Food (employees) | 399,222 | 3,726 |
| Production (employees) | 1,983,788 | 166,995 |
| Gold (GRP, ₴) | 5,450,849 million | 1,276,376 million |
| Science (employees) | 1,465,342 | 277,930 |
| Culture (employees) | 184,992 | 50,594 |

## Lenses

| Lens | Geography | Source |
|---|---|---|
| Population (density) | raion | table 225 ÷ OCHA raion area |
| Population change, 1 January 2011 to 1 January 2022 | oblast (the 2020 raion reform left no raion series that far back) | SDMX series |
| Urban share | raion | table 225 |
| Children (0-14), older people (65+) | oblast | SDMX permanent population by single year of age, 1 January 2022 |
| Average wage | raion (Kyiv: its own) | Enterprise Labour Survey 2021 |
| Unemployment | oblast | Labour Force Survey 2021 |
| Forest, Cropland, Built-up | hex | Sentinel-2 land cover |

Each lens description says which. Crimea and Sevastopol have no value on any population or economic lens; land cover is
terrain and is drawn on their hexes too. SSSU publishes no 2021 raion wage for Kyiv and Kirovohrad oblasts (their raions are in its
file with no 2021 value), nor for the raions of Donetsk and Luhansk oblasts outside government control (Horlivskyi,
Donetskyi, Kalmiuskyi, Alchevskyi, Dovzhanskyi, Luhanskyi, Rovenkivskyi): those raions are blank. `counties.json` has one row per raion
(population, area, density, urban share, wage, the city it is, a representative hex). There are no ethnicity, language
or religion lenses in this version.

## Resources (`resources.json`; regions' `energy` and `land`)

Built by `pipeline/ukraine_resources.py`. Every site is kept by its position inside Ukraine's OCHA borders, never by a
country field (rule 1); each type's `description` is one visitor line with its source and year.

* **Power plants**: Global Energy Monitor's Integrated Power Tracker (the September 2026 release, from a Zenodo mirror
  that keeps GEM's fields). A unit counts when it ran in 2021: started by 2021, and operating, mothballed since, or
  retired after 2021. Units are summed per plant and map type (a plant with coal and gas units is two items), placed at
  their capacity-weighted point. GEM's `type` gives the map type: `oil/gas` is gas or oil by the first fuel, hydropower
  is pumped storage by `technology`. Totals at 2021 (`tests/test_ukraine_edition.py` checks them against the file):
  coal 21,477 MW, nuclear 13,835, gas 8,277, hydro 4,597, pumped storage 1,985, solar 2,898.8, wind 1,231.2. Left out:
  one 19 MW biogas plant (no map type), and the 1,500 MW of gas units and 246 MW of wind in Crimea and Sevastopol
  started since 2014, which no Ukrainian source covers (rule 3); Crimea's earlier plants are drawn, without owners.
* **The mirror's Russia-frame columns**: the mirror adds `iso3_frame`, `iso3_frame_rule` and `control_iso3`, which file
  31 Crimean units under Russia. They are dropped as the file is read (`MIRROR_COLUMNS`) and never written; GEM's own
  `country_area` says Ukraine. WRI's database is no longer used.
* **Names**: GEM's plant names are mapped to the national transliteration (`PLANT_NAMES`: Burshtynska TPP, Kyiv PSPP,
  Middle Dnipro HPP (Kamianske)); Russian forms in solar and wind names are replaced word by word (`PLACE_WORDS`:
  Mytiaieve, Perove, Mykolaivka). Owners keep at most two companies; private persons and occupation bodies are never
  named.
* **Steel works**: GEM's Global Steel Plant Tracker, April 2024: the 11 Ukrainian works with a production row (10 shown, see below), sized by
  2021 crude steel (thousand tonnes). Alchevsk and Yenakiieve have ">0" for 2021 and show no figure; Donetsk's 0 is
  GEM's. The Donetsk works filed again under an occupation body at the same point is shown once (`STEEL_SKIP`).
* **Gas fields**: GEM's Europe Gas Tracker, May 2024: the 16 fields inside Ukraine with an output, all in the
  Dnipro-Donetsk basin, sized by their 2019 output (million m³ a year; the latest year GEM gives).
* **Mines**: OpenStreetMap on 1 January 2022. A feature counts when it is a mine shaft, adit, quarry or `industrial=mine`
  (or industrial land named as a mine) and either carries a `resource` that maps to a type (coal, iron ore, manganese,
  uranium, salt, ilmenite as titanium, amber) or is named as a mine and stands in a basin (`BASINS`: lon/lat boxes of
  the Donbas, Lviv-Volyn and Dnipro lignite coal basins, the Kryvbas and Kremenchuk iron-ore basins, the Nikopol
  manganese basin and Soledar's salt mines, each with the words its workings are named by). Building stone, sand,
  clay, illegal pits, shafts, service yards and old workings are left out by name (`NOT_A_MINE`), and so is Zhovti
  Vody (SkhidGZK's uranium town inside the Kryvbas box). One item per mineral and hex, named after its largest named
  feature in Latin letters ("Shakhta X" reads "X mine").
* **Mine names**: the OSM name (`name:uk` first) in the national transliteration, company forms and quotes dropped,
  "Shakhta X" read as "X mine". Russian-language names are replaced from a hand table (`MINE_NAMES`: Rosiia,
  Novodonetska, Yasynivska-Hlyboka, ArcelorMittal Kryvyi Rih); names honouring Soviet figures or dates, which the
  2015 decommunisation laws removed and whose current name was not found (Oktiabrska, Karla Marksa, Sverdlova,
  Artema, Komsomolets Donbasa, Krasnoluchska), become "Coal mine near <nearest city>". A name that still matches the
  Russian-form pattern (`RUSSIAN_FORM`: -skaya, -skoye, -aia, Krasno-, Dzerzh-, Artyom, Kirov, ye or yo inside a word)
  falls back the same way, and a test rejects the pattern in every name and detail of `resources.json`.
* **Mine sizes are derived, and only from one entry**: Derzhgeonadra's balance of reserves (1 January 2021) has no
  positions and no output. Its rows are summed per entry: a deposit, or a mine field or block of one. A site takes
  the A+B+C1 reserves (thousand tonnes) of the entry of its mineral whose normalised name equals that of the site's
  naming feature (lower case, Russian letters folded, kinds of working, company forms, honorifics and bracketed notes
  dropped: 'ВП Шахта "Межирічанська"' and 'Межирічанська' are equal), only when that name is one entry in the balance
  and no other mapped site claims it. Otherwise the site has no size; an entry two sites claim is stated once, on the
  first of them, as the entry's total. The detail says "deposit reserves" or "mine field reserves" by what the entry
  is. 16 of the 72 coal, iron-ore and manganese sites are sized (15 coal, 1 manganese), the largest Zakhidno-Donbaska
  at 201,729 kt; a test holds each under the largest entry of its mineral in the balance (Dobropilska Kapitalna mine
  field, 898,780 kt of coal; the Huliaipilske iron-ore deposit, 1,522,939 kt) and rejects a figure on two sites. The
  balance lists no uranium or titanium, and OpenStreetMap has no amber workings and neither titanium mine at Irshansk
  or Vilnohirsk, so those types have few or no sites. The file's quoting is broken; lines are read from both ends.
* **Farm markers**: wheat (C_0040), maize (C_0110), sunflower (C_0520) and sugar beet (C_0750) from SSSU's SDMX crop
  file, which ships no code list: the codes are those whose 2021 national totals match SSSU's published harvests, and
  the build checks grain, sunflower and sugar beet against table 168 (the SDMX file counts thousand centners). Cattle,
  pigs and poultry at the end of 2021 from table 51. For each oblast with figures, its products ranked by share of
  Ukraine's output: those above an even split (1/24), at least two and at most three. Each goes on its own hex of the
  oblast, the most cropland (cropland and grassland for livestock) among the hexes farthest from the oblast's other
  farm markers, never a city hex or one holding another resource. The item carries the oblast's output (`value`) and
  its share (`share`). Crimea, Sevastopol and Kyiv have none.
* Regions' `energy` sums the MW types; Crimea's and Sevastopol's rows carry no `energy` or `land` total (rule 3).
  Regions' `land` is the mean of the hex land-cover shares, as in the other editions.

## Map layers (`infrastructure.json`, `wonders.json`)

Built by `pipeline/ukraine_layers.py`, reusing `malaysia_layers.py`'s shapefile readers and site placer.

| Layer | Source | Rule |
|---|---|---|
| Roads | OpenStreetMap, 1 January 2022; Natural Earth 1:10m abroad | `highway=motorway`, `trunk`, `primary` and their `_link`s, classed by the official `ref`: class 0 a road with an М- or Н- ref (international or national), class 1 a Р- (regional) road or any other main road; a primary Т- (territorial) road is held back and used only to join the network. Abroad, Natural Earth roads of scale rank 5 or less (rank up to 8 held back) |
| Rail | OpenStreetMap, 1 January 2022; Natural Earth 1:10m abroad | `railway=rail` with `usage=main` (tier 0); branch lines and lines without `usage` are held back and kept (tier 1) only to join the network. Sidings, yards and spurs (`service=*`) are left out. Abroad, Natural Earth rail of scale rank 5 or less (any rank held back) |
| Metro | OpenStreetMap, 1 January 2022; SSSU 2021 passengers | Route relations `route=subway`, and `route=light_rail` named "Швидкісний трамвай" (the Kryvyi Rih metro-tram; Kyiv's light-rail lines are tram lines). Both directions of a line are merged by `ref`; its member tracks are merged into polylines (simplified to 50 m) and its stops merged within 400 m. Each system is given to the nearest city; colours are the relation's `colour`, CSS names as hex. Line names in the national transliteration (`LINE_NAMES`) |
| Airports | OurAirports; CFTS 2021 passengers | Every large, medium or small airport with an IATA code inside Ukraine's borders (31, Simferopol and Sevastopol-Belbek among them). OurAirports names Mykolaiv "[CLOSED]": it is left out. Names and towns OurAirports gives in Russian-style or old spellings are mapped to the national transliteration (`AIRPORT_NAMES`). `passengers` are CFTS's 2021 arrivals and departures for 11 airports (`AIRPORT_PAX`); `enplanements` is half of them, an estimate, as the Malaysia edition does. Size class (`hub`) by passengers: L 5 million or more, M 1 million, S 100,000, N under that or no figure. Crimea's airports have no Ukrainian figure after 2014 and get none |
| Ports | USPA 2021 cargo; positions from OpenStreetMap | 18 seaports (`PORTS`): the nine USPA gives one by one, ranked by 2021 cargo in tonnes; Kherson, Berdiansk, Bilhorod-Dnistrovskyi and Skadovsk (4.35 million tonnes together, split unknown) and Crimea's five without a figure. Danube ports are typed `inland`. A port's position is its area in OpenStreetMap where it is mapped as one, else its harbour basin |
| Wonders | Seven rules, see "Wonders" below | Built by `pipeline/ukraine_wonders.py`. World Heritage: the eight properties of Ukraine in alphabetical order of their short names (case-insensitive), not ranked, under UNESCO's names (`NAMES`: The Historic Centre of Odesa, Wooden Tserkvas…). Sub-items (527-001) and extensions (1133bis) are merged into their property. A hand table (`SERIAL_COMPONENTS`, each row citing the property's UNESCO page) places the three serial properties at one Ukrainian component: the Struve Geodetic Arc at the Staro-Nekrasivka point (Odesa Oblast), the Carpathian beech forests at the Uholka-Shyrokyi Luh massif (Zakarpattia), the wooden tserkvas at St George's Church, Drohobych (Lviv Oblast); the component is in the wonder's `metrics.component`. The Danube Delta, which Wikidata gives Ukraine as a country of, is Romania's property on UNESCO's list and is left out |

**Snapping and topology** (`road_rail_links`, `Network`). Each line is sampled every 4 km onto links between
neighbouring hex centres (`pipeline/build/infrastructure.py`'s `sample_cells` and `links_of`). OSM links are kept inside
Ukraine, across its land border and coast and over water (bridges: the Dnipro crossings); Natural Earth links only
outside Ukraine. Then, in order: held-back lines join the pieces of the network (shortest first) and carry a dead end on
to the network (a shortcut of 4 links or more) or to a city or the sea up to 12 hexes away; a dead end up to 3 hexes
from the network (a gap of 2 hexes or less) is joined by a hex walk; lines ending in water or abroad short of the frame
are cut back to their last junction; spurs under 3 hexes that end at no city, frame or coast are dropped; then any line
that still ends nowhere is cut back (4 road and 15 rail links on 1 January 2022), and pieces that never touch Ukraine
are dropped. A dead end is acceptable at a city's hexes, at the map's frame, or on land beside the sea.

**The Kerch bridge is never drawn**: no line may touch Russian land on the Taman peninsula (the foreign land within 4
hexes of Crimea), so a line across the strait breaks there and its stub over the water is cut back. OSM never gives a
border: every hex keeps its owner from OCHA's regions.

**Counts on 1 January 2022**: roads 3,368 links (2,082 class 0, 1,286 class 1; 1,275 of them in the margin), 1 piece;
rail 1,756 links (1,368 main, 388 branch; 494 in the margin), 2 pieces (the mainland and Crimea: the branch lines across the Chonhar and Perekop
isthmuses do not join up in the snapshot, part of the Chonhar track being `railway=disused`; Ukrainian trains to
Crimea stopped in December 2014). `tests/test_ukraine_edition.py` `NetworkTest` holds these rules.

The rule texts the visitor sees (`infrastructure.json` `rules`, `wonders.json` `rules[].text`) are one or two plain
sentences; each wonders rule also has a short `label` for the wonder tooltip. The method above is kept here and in
the Almanac's source entries (`sources.json` descriptions), whose vintages give the date each file was retrieved.

A wonder's tooltip says what the site is, not how it was chosen (owner's review, 29 November 2026). Every rule but the
two UNESCO lists is `ranked: false`: the tooltip and the Culture advisor show no rank and no count of Wikipedia pages
or entrants, only the kind (`kind_name`, "Monument of national significance") and, for reserves, parks and Ramsar
wetlands, the area (`measure_unit: "ha"`). Each description is two or three sentences, 170 to 420 characters, written
from the site's Wikipedia article (English, or Ukrainian where the English is thin) or, for the Ramsar wetlands, its
RSIS page; only facts those pages give are kept.

## City View (`cities.json` `footprint`, `districts.json`, `citizens.json`)

Built by `pipeline/ukraine_cityview.py`.

**City extents.** Overture's buildings (release 2026-11-18.0: OpenStreetMap's and Microsoft's footprints, 51
million in the query's lon/lat window, neighbours' slivers included) are summed on a 0.01° grid by a DuckDB query that reads only the bounding-box columns (never the
geometry; about 4 minutes), cached as `overture_buildings_grid.csv` with its own manifest entry, so a rebuild needs no
query. A hex's built-up share is its buildings' box area over the hex's 166 km² (the median land hex: 0.5%; Kyiv's
centre 29%). Each city, largest first, grows from its own hex (Kyiv's and Sevastopol's: their regions' hexes) onto
touching land hexes of Ukraine with a built-up share of at least **2%**, densest first, at most **two rings** from its
hex, never onto a hex another city holds (its own hex or a bigger city's), to at most **one hex per 100,000
residents**. So footprints never cross the national border, never take a water hex (only `owner >= 0` hexes join),
never overlap, and a town of under 150,000 stays one hex (Zakarpattia's dense villages would otherwise give Khust
nine). Oblast borders are crossed: Kyiv's footprint takes four Kyiv Oblast hexes of its suburbs. The threshold and
the cap were chosen so that the four largest cities reach 5-12 hexes:

| City | Hexes | | City | Hexes |
|---|---|---|---|---|
| Kyiv | 9 | | Lviv | 5 |
| Kharkiv | 6 | | Zaporizhzhia | 4 |
| Odesa | 5 | | Kryvyi Rih | 4 |
| Dnipro | 7 | | Mykolaiv | 4 |
| Donetsk | 5 | | Mariupol | 3 |

The footprint is read by the City View (its outline, the tiles' estimated residents: raion density × hex area), the
advisors' city lenses (a city's figure on each of its hexes) and the power plants, airports and wonders tagged with
the city they stand in (`cbsa`), all of which follow.

**Districts.** Every OpenStreetMap area (closed way or multipolygon) in Geofabrik's 1 January 2022 extract is read with
pyosmium and mapped to the engine's district ids, first match wins: `aeroway=aerodrome` with an IATA or ICAO code →
Aerodrome; `industrial=port`, `landuse=port`, `landuse=harbour` or `harbour=yes` → Harbor; `amenity=university` or
`college` → Campus; `leisure=stadium` → Entertainment complex; `landuse=industrial` → Industrial zone;
`landuse=commercial` or `retail` → Commercial hub. Anything tagged `military` or `landuse=military` is never read. Each
area is cut by the footprint's hexes and the pieces of one kind on one hex are merged (overlaps count once). A kind is
a district when it covers at least 10 hectares of the footprint; up to five, largest first. Its `land_cell` is the hex holding
most of that land; its `cell`, where the plaque stands (`rule.positions: "real"`), is that hex when it is free, else the
free footprint hex nearest it (ties: nearest the city), one district per hex, as a strategy game's district tiles. A
hex is free unless it is the city's own (its banner), holds a power plant, airport or wonder, or already has a
district; Aerodrome and Harbor are placed first, then the rest largest first. Only when no free hex is left does a
district join the row of badges inside the city's own hex. Its jobs are the city's 2021 employees in the
matching KVED sections (Industrial zone: mining and manufacturing; Commercial hub: trade, finance, real estate; Campus:
education, professional and information; Entertainment complex: arts, sport and recreation), which are the oblast's by
population share (rule 5; Kyiv's own); Harbor and Aerodrome have none, as SSSU publishes transport as a whole. No
location quotient is given: the city's industry mix is its oblast's. The city type is the district whose share of the
city's land is at least twice its share of all footprints' land (Odesa: Port city, its port land 22×), else none.
Sevastopol and the cities occupied since 2014 have no row (rules 3 and 4).

**Citizens.** Three rows, each with its basis in a `note`:

| Row | Real | Estimated | Null |
|---|---|---|---|
| Age (child 0-14, young 15-34, midlife 35-64, elder 65+) | the city's own: UNFPA's 2022 file (from SSSU's projections) for its 30 cities of over 100,000, joined by p-code through OCHA's gazetteer; Kyiv's from SSSU (it is a region) | the oblast's mix (SSSU, 1 January 2022) for the other 125 cities | Sevastopol, the 26 cities occupied since 2014 |
| Education (residents 15-70) | Kyiv's own (LFS 2021) | the oblast's mix by population share (the government-controlled part's in Donetsk and Luhansk) | as above |
| Occupation (ISCO major groups 1-9) | none | Ukraine's urban mix (LFS 2021, national only), on the oblast's employed by population share | as above |
| Commute, origins | none | none | every city: not published |

Counts in a row are scaled to the city's 1 January 2022 population (age) or its share of the oblast (education,
occupation); UNFPA's totals differ slightly from SSSU table 225 (Kharkiv 1,401,558 against 1,421,125), so only its mix is
used. Education maps LFS's levels: primary or basic secondary → `less_than_hs`, complete general secondary →
`high_school`, vocational and incomplete higher (junior specialist) → `some_college`, basic higher (bachelor's) →
`bachelors`, complete higher (specialist or master's) → `graduate`. Only a city's own age row is compared with the
nation (the ▲▼ marks): an oblast or national mix is no city's trait. UNFPA's rows for Crimea and Sevastopol (a 2022
projection) are never read (rule 3).

## Culture (`culture.json`)

Built by `pipeline/ukraine_culture.py`. The owner's rule, in order:

1. **Official lists first.** Every element of the Ministry of Culture's National List, cited by its protection number
   (the "No. 044" of the badge), and UNESCO's 7 elements, cited as UNESCO's. The List's site is CC BY 4.0 ("Весь
   контент доступний за ліцензією Creative Commons Attribution 4.0 International license, якщо не зазначено інше").
   UNESCO's open dataset is CC BY-SA 4.0, so only titles, years and addresses are read from it.
2. **National elements once.** The 8 elements the List gives to the whole country (022 borscht, 046 pysanka, 066
   holubtsi, 079 safeguarding crafts, 085 the Generous Evening, 093 Hutsul patterns, 105 Christmas Eve and Christmas,
   106 the Holy Evening) are in `national` and shown on one line, "Across Ukraine", never per region.
3. **Home regions as the List gives them.** An element the List places in several oblasts (Hutsul elements, the Lemko
   kyselytsia and kryvulka, Panair, kobzarstvo) is shown in each. Crimean Tatar elements (009, 049, 091, 092) are
   Crimea's, although the List also names the places where displaced families keep them.
4. **Picks only where a region has fewer than two official entries**, two each, marked "Selected by this project".
   Optional extras for regions with exactly two (Kyiv cake, Nizhyn cucumbers, Melitopol cherries) are left out: the
   rule allows picks only below two.
5. **Own words.** Every line is this project's, from the facts of the cited source; nothing is copied from the
   Ministry, UNESCO or Wikipedia.

The List is a PDF with no machine-readable copy. Its 129 rows were read by hand into the module's `ELEMENTS` table
(home regions checked one by one); the PDF is downloaded through the pipeline's fetch and the build stops if its
SHA-256 is not the one the table was read from. UNESCO's elements come from data.unesco.org and must match the table.

| Region | Official | Selected |
| --- | ---: | ---: |
| Ivano-Frankivsk | 19 | 0 |
| Lviv | 16 | 0 |
| Chernivtsi | 15 | 0 |
| Zakarpattia, Odesa | 11 each | 0 |
| Luhansk | 8 | 0 |
| Vinnytsia, Donetsk, Sumy | 7 each | 0 |
| Kyiv Oblast, Poltava, Rivne | 6 each | 0 |
| Dnipropetrovsk, Mykolaiv, Ternopil, Kharkiv | 5 each | 0 |
| Crimea, Volyn, Zaporizhzhia | 4 each | 0 |
| Cherkasy | 3 | 0 |
| Zhytomyr, Chernihiv, Kyiv | 2 each | 0 |
| Kherson (kobzarstvo) | 1 | 2 |
| Khmelnytskyi | 1 | 2 |
| Kirovohrad | 1 | 2 |
| Sevastopol | 0 | 2 |

**Picks for the owner's review.** The research flagged the chumak salt route (Kherson) and both Sevastopol picks
(southern-coast Crimean Tatars, Crimean Tatar cuisine) as weak; each was replaced by a better-sourced pick, and
Crimean Tatar heritage stays with Crimea.

| Region | Pick | Kind | Source |
| --- | --- | --- | --- |
| Kherson | Watermelon festival, Hola Prystan (since 2003) | festival | [uk.wikipedia: Фестиваль «Український кавун — солодке диво»](https://uk.wikipedia.org/wiki/Фестиваль_«Український_кавун_—_солодке_диво») |
| Kherson | Tavria Games, Kakhovka (1992-2008) | festival | [uk.wikipedia: Таврійські ігри](https://uk.wikipedia.org/wiki/Таврійські_ігри) |
| Sevastopol | Khersones Games, theatre festival of the Black Sea countries, a state festival from 1994 | festival | [Dzerkalo Tyzhnia, 14 July 1995](https://zn.ua/ART/teatralnyy_gorod_sevastopol.html) |
| Sevastopol | Art Wine Fest, Chersonesus reserve, August 2012 (weakest: one commercial festival) | festival | [UNIAN, 22 May 2012](https://www.unian.ua/economics/agro/652575-u-sevastopoli-proyde-mijnarodniy-festival-vinnogo-mistetstva-art-wine-fest.html) |
| Khmelnytskyi | Hasidic pilgrimage to the Baal Shem Tov's grave, Medzhybizh, 6 Sivan, since the late 1980s | rite | [uk.wikipedia: Єврейська громада Меджибожа](https://uk.wikipedia.org/wiki/Єврейська_громада_Меджибожа) |
| Khmelnytskyi | Balloon festivals over Kamianets-Podilskyi fortress, May and October | festival | [Ukrainer: Balloons over the Fortress](https://www.ukrainer.net/en/kamianets-balloons/) |
| Kirovohrad | Theatre of Coryphaei, Yelysavethrad, 1882 | music | [en.wikipedia: Theatre of Coryphaei](https://en.wikipedia.org/wiki/Theatre_of_Coryphaei) |
| Kirovohrad | Veresnevi samotsvity theatre festival (30th in 2000) | festival | [Dzerkalo Tyzhnia, 6 October 2000](https://zn.ua/ART/teatralnaya_mekka_ukrainy.html) |

Wikipedia (CC BY-SA), Dzerkalo Tyzhnia, UNIAN and Ukrainer are cited for facts only; no text is copied.

## Wonders (`wonders.json`)

Built by `pipeline/ukraine_wonders.py`, called from `ukraine_layers.write_layers`. Seven rules, in this order; a site is
shown once, under the first rule that holds it (by Wikidata item, by the item it is part of, `P361`, or by `PART_OF`).
Each wonder's `metrics.qid` is its Wikidata item. A wonder's `state` is the OCHA region its point falls in (its hex's owner only for a
point just offshore), so Ostroh Castle is Rivne's though its hex is Khmelnytskyi's; Pip Ivan's observatory, on the
Zakarpattia border, is Ivano-Frankivsk's. Names are this project's English in the national transliteration
(current official names: the Kyiv Aviation University, the State University of Trade and Economics), and every
`description` is written here from the cited pages, never copied.

1. **World Heritage** (8): as before; alphabetical.
2. **Tentative List** (17 entries, 16 wonders): `TENTATIVE`. whc.unesco.org refuses scripts, so the ids, years and
   Ukrainian components were read from each entry's page as the English Wikipedia list "List of World Heritage Sites in
   Ukraine" cites it (facts only). Each is shown at one Wikidata item: the site, or for a multi-site entry one Ukrainian
   component in `metrics.component` (the Crimean Astrophysical Observatory for the observatories, St Andrew's Church for
   the Kyiv extension, Mangup for the cave towns, Chufut-Kale for Bakhchysarai's surroundings, Maidanetske for
   Cucuteni-Trypillia, the castle for the Kamianets-Podilskyi canyon). 5117 and 5575 both nominate the Sudak fortress
   (in Ukraine the Genoese trade-route entry names only Sudak): one wonder with `metrics.unesco_ids`. The year is
   `metrics.submitted`.
3. **Strict nature reserves** (24, 23 shown): `STRICT`, the 5 biosphere reserves (`kind: "habitat"`) and 19 nature
   reserves of the cadastre (`dani2024.xlsx`, as of 1 January 2025; Crimea's and Sevastopol's sheets are as of 2014).
   The cadastre has one sheet per region with different layouts and no coordinates: each reserve is found by a name
   pattern in its regions' sheets, its area is the largest matching row's hectares in each, summed (the Black Sea
   reserve's Mykolaiv part, the Ukrainian Steppe's Zaporizhzhia part). Positions from Wikidata items matched by hand from
   the cadastre's names (Wikidata types reserves unevenly: Kaniv and Medobory are only "protected area"). Askania-Nova
   is held by the Tentative List.
4. **National nature parks** (20): `PARKS`, the parks of the cadastre down to 15,000 ha (a scan of every sheet found
   no other park that large), ranked by area; the 20th has 21,311 ha. Nobel and Pushcha Radzivila (2019, 2022) are not
   typed as parks in Wikidata; Pushcha Radzivila has no coordinates there and is placed at Rokytne, its forestry town
   (OCHA gazetteer).
5. **Monuments of national significance** (54): every Wikidata item with one of the register's seven designations
   (`DESIGNATIONS`; the Ministry of Culture's register, CC BY 4.0, is the designation itself), with coordinates,
   sitelinks and `P361`. Each item's region is the OCHA polygon its point falls in; the 2 per region with the most sitelinks are kept, ties to the older item.
   `metrics.region_rank` is the rank in its region, `rank` the rank by sitelinks among the 54. Passed over: parts of an
   earlier wonder (the wooden tserkvas of the World Heritage property, the Lavra's and St Sophia's buildings, St
   George's Cathedral in Lviv, the Chersonese cathedral and necropolis, St Cyril's in Kyiv) and anything within 1.2 km
   of Lviv's, 1.5 km of Odesa's and 2.5 km of Chernihiv's historic-centre wonders (`CENTRE_KM`: the Potemkin Stairs,
   the Odesa Philharmonic, Chernihiv's cathedrals and Boldyni Hills). **The owner's review** (`EXCLUDED`, each with its
   reason): the Duga radar (a Soviet military installation), "Legendary Tachanka" (a Soviet civil-war monument), the
   Battle for Kyiv 1943 museum, the Hill of Glory in Cherkasy, Mius-Front, the Young Guard and "Ukraine to Liberators"
   memorials, the Zaporizhzhia memorial to Soviet soldiers and Red Guard headquarters, and in Sevastopol the Brotherhood
   cemetery's St Nicholas church, Catherine II's milestones, Grafska Wharf and the Historic Boulevard and Malakhov
   Kurgan memorials. **Added** (`ADDED`): Kamianets-Podilskyi Castle, whose designation Wikidata lacks; it is the
   Tentative List's canyon wonder. Every chosen monument has a hand entry (`MONUMENT_TEXT`): a new one stops the build
   until it is reviewed.
6. **Universities** (31, 30 shown): `UNIVERSITIES`. The Ministry's admissions open data (`OPENDATA_02_ENTRANT.csv`,
   cp1251): full-time entrants of 2019 (state-funded and fee-paying) by institution, separate branches
   (`university_parent_id`) left out. The 10 with the most, then the one with the most in each region they do not
   cover. Crimea and Sevastopol have no figures since 2014. Each university's hex must be in the region the Ministry
   files it in. The East Ukrainian University worked in Sievierodonetsk in 2019 (Wikidata's point is its old Luhansk
   building): placed there from the OCHA gazetteer. Chernivtsi University's main building is the World Heritage
   residence, so it is shown as that wonder.
7. **Landmarks** (8, at most 12): `CURATED`, `curated: true`, "A famous place", chosen by hand for famous places no rule
   above catches. The Motherland Monument is Soviet and not picked; the Potemkin Stairs and the Odesa Opera are part of
   Odesa's World Heritage centre, Sofiyivka and Derzhprom are on the Tentative List, and Swallow's Nest is one of
   Crimea's two monuments.

**On the map.** Wonders are drawn by the engine's existing rules: each on its own hex where it can (`model.js`
`place`, nudged off city tiles), and zoomed out the lower `rank` of each rule wins a crowded spot, so the first of each
list shows first. Kyiv holds 11 wonders; at the oblast view a few of them show, the rest from the city view in.

## Wildlife (`wonders.json` rule `ramsar`, `animals.json`)

Built by `pipeline/ukraine_wildlife.py`: `add_ramsar` from `ukraine_layers.write_layers`, `animals_doc` from
`ukraine.build`. Inputs are fetched with the client name `UACiv-pipeline/1.0` over HTTPS and pinned under
`data/raw/ukraine/` (`manifest.json` logs each file's URL, date and SHA-256).

**Ramsar wetlands** (rule `ramsar`, kind `habitat`, after the national parks).

1. The Ramsar Sites Information Service's WFS layer `features_centroid_published`, filtered to `iso3='UKR'`: all 50
   Ukrainian sites, each a point with its Ramsar id, official name and area. Crimea's sites (the Syvash,
   Karkinitska Bay, Cape Opuk, Kazantyp, Karadag) are Ukraine's, as the service lists them. The service states no
   licence (its capabilities say only "AccessConstraints: NONE", which is not a licence), so the map uses each site's
   point, name and area as facts with the credit "Ramsar Sites Information Service": no Ramsar boundary is shipped,
   and the boundary layer (`features_published`) is never fetched. Ask boundaries@ramsar.org before adding them.
2. The 25 largest by official area (`RAMSAR_TOP`): all 50 would crowd the Carpathians with sites of a few hectares
   (Black Bog 15 ha, Romania-Friendship Cave 0.13 ha), most of them inside the Carpathian reserve or a park already
   shown.
3. A wetland whose RSIS centroid lies inside the OpenStreetMap boundary (`boundary=protected_area`,
   `leisure=nature_reserve` or `boundary=national_park` in the pinned 1 January 2022 extract) of a reserve or park
   another rule shows is named on that wonder (`metrics.ramsar`, the tooltip's "Ramsar wetland: …") instead of drawn
   twice. `SAME_SITE` names each pair with the boundary's OSM id, and the build checks the centroid is inside it:
   Central Syvash (Azov-Syvash park), Tendrivska Bay (Black Sea reserve), the Kyliiske Mouth (Danube reserve), the
   Dnipro delta (Lower Dnipro park), the Shatsk Lakes (Shatsk park), the Shagany-Alibei-Burnas lakes (Tuzly Lagoons)
   and the Perebrody, Somyne, Syra Pohonia and Bile Lake mires (Rivne reserve). Near misses are wonders of their own:
   Yahorlytska Bay (3 km outside the Black Sea reserve's boundary), the Prypiat floodplains (1.8 km outside
   Prypiat-Stokhid), the Stokhid floodplains (17 km), Molochnyi Lyman (11 km outside the Azov park) and the northern
   Dniester Lyman and Dniester-Turunchuk area (0.8 and 0.3 km outside the Lower Dniester park). 15 remain, ranked by
   area; each has a name in the national transliteration, a motif (`coast` for bays, spits and lagoons, `delta` for
   lakes, estuaries and floodplains) and a description written here from the facts of the site's own summary in the
   Ramsar Sites Information Service (`https://rsis.ramsar.org/ris/<id>`, cited beside each entry of `RAMSAR`).

**Signature animals** (`animals.json`).

1. **The shortlist** (`SPECIES`): 18 species the art kit can draw: brown bear, lynx, wolf, European bison,
   Przewalski's horse, moose, Dalmatian and great white pelican, steppe marmot, great bustard, black stork, common
   crane, bottlenose and common dolphin, harbour porpoise, Russian sturgeon, beluga and sterlet. The moose, the great
   bustard and the common crane were added (with new icons) so that no species holds most regions. The saker falcon
   has no icon and is left out; the white stork is left out on purpose (a village bird found everywhere).
2. **Usable records**, counted by GBIF's occurrence API (`COUNT_PARAMS`): licence CC0 1.0 or CC BY 4.0 only (CC BY-NC
   and unlicensed records are dropped), with coordinates and no geospatial issue, recorded as present, from 1990 to
   2021 (the pre-war baseline; records from 2022 on are thin for steppe and sea species). They are located by GBIF's
   GADM regions (`gadmLevel0Gid=UKR`, `UKR.*`), never by the `country` code: about 2,300 records inside Crimea are
   coded RU and are kept, Ukraine's internationally recognised borders apply (rule 1). Kyiv (`UKR.11_1`) and
   Sevastopol (`UKR.20_1`) are GBIF regions of their own and get their own animal. Each request asks for facets
   only (`limit=0`): no occurrence, no coordinate and no date is downloaded.
3. **The rule** (`choose`), for visitors "the animal most typical of the oblast, by open records 1990-2021": among
   the species with at least 10 usable records in the region (`MIN_RECORDS`), the highest specialisation,
   (the species' records in the region / its records in Ukraine) ÷ (all shortlisted records in the region / all
   shortlisted records in Ukraine); ties by records. Every region has a candidate. The result: black stork 5 regions,
   common crane 4, great bustard 3, sterlet 3, moose 2, steppe marmot 2, and one each for the brown bear, lynx, grey
   wolf, Przewalski's horse, both pelicans, the harbour porpoise and the common dolphin. A rare species with few
   records can win where they cluster (the sterlet in Chernivtsi, 19 records, over the brown bear's 102): that is
   what "most typical" means here, and the record count is shown beside every animal.
4. **Sensitivity.** No occurrence point is ever shown or shipped. Every animal is shown for its region: the icon goes
   on a hex of suitable land cover in the region (`HABITAT`: forest for the bear, lynx, wolf and bison, forest and
   wetland for the black stork and the moose, grassland for Przewalski's horse, grassland and cropland for the marmot
   and the bustard, wetland and water for the pelicans and the crane, the coast for dolphins and the porpoise, water
   for the sturgeons), the best-scoring hex with its neighbours from the map's own Sentinel-2 cover, off city and
   wonder hexes, never at a record's location. The visitor text says "shown for the oblast, not at a site". Species on
   the Red Data Book of Ukraine (GBIF checklist bca0cf23-b459-4164-a552-9b90825ee255, CC0, 687 species: it has no
   regions and no categories, so only "listed" is shown), sturgeons, cranes, bustards and colony-nesting birds
   (pelicans) are marked `sensitive`; raptors are not on the shortlist.
5. **Credits**: "GBIF.org occurrence data, CC0/CC BY datasets" under every animal; the Almanac's GBIF entry lists the
   datasets behind the shown species' counts with their keys, titles, publishers, licences and record counts
   (`sources.json` `datasets`, from GBIF's registry). GBIF filters by each record's own licence, so a dataset under a
   stricter licence as a whole (iNaturalist's, CC BY-NC) adds only its CC0 and CC BY records, and says so. The Red
   Data Book checklist and the Ramsar service are cited as their own sources.

## Great People (`people.json`)

Built by `pipeline/ukraine_people.py` from Wikidata (CC0) and Wikimedia Commons. The owner's rule:

1. **Born on Ukrainian land, of any era.** A deceased person (Wikidata P570) whose birthplace (P19) lies inside a
   region's OCHA polygon by its coordinates (P625). A birthplace without coordinates counts where its country (P17) is
   Ukraine and its P131 chain reaches exactly one region (a handful of people; an open P131 query over all places times out on
   the query service). A birthplace that is a country, a governorate of the Russian
   Empire, a voivodeship, an uezd or a historical region is skipped: its coordinate is a centroid. Kyivan Rus' princes,
   hetmans, and people Wikidata labels Russian or Soviet are Great People of Ukraine like anyone else: Wikidata's
   nationality labels play no part.
2. **Left out by rule.** The Soviet nomenklatura (offices, memberships or employers whose names are the CPSU's
   Politburo, Orgburo or Central Committee, people's commissars and ministers of the USSR, the Presidium of the Supreme
   Soviet of the USSR, the Cheka, OGPU, NKVD, NKGB, MGB, MVD or KGB: P39, P463, P108), leaders of Russian proxy
   entities and occupation administrations (P39, P102, P463, P108) and people convicted of violent crimes (P1399),
   plus a short hand list where Wikidata lacks the statement. Each person the rule leaves out who would otherwise be
   on a list, with the statement it read, is in [UKRAINE_PEOPLE_EXCLUDED.md](UKRAINE_PEOPLE_EXCLUDED.md); `excluded`
   counts them.
3. **Contested national figures stay**, each with a one-line neutral note naming what is disputed (Khmelnytsky,
   Petliura, Makhno, Bandera, Stetsko, Shukhevych, Dontsov, Samchuk; and Lysenko, for Lysenkoism, a note without that
   protection). A national figure the data rules of rule 2 match is kept; the record says which.
4. **Ranking**: the number of Wikipedia language editions about the person (sitelinks whose site is a Wikipedia), then
   all sitelinks. Five per region; three per city, for each city in `cities.json` whose OCHA settlement polygon
   (admin level 4, found through the gazetteer by KATOTTG code) holds the birthplace. Kyiv and Sevastopol are their
   regions. A person with birthplaces in two regions is placed by the first, in the order of the places' item numbers.
5. **Classes** (the art kit's ten): the earliest class word of the English description, else the majority of the
   occupations (P106); then every listed person was read by hand and the wrong ones fixed (`CLASS_OVERRIDES`, each
   with its reason).
6. **Works**: up to two notable works (P800) or things the person discovered or invented (reverse P61), dated first,
   then by sitelinks, with the year of publication, inception or discovery. A painting shows its picture only when
   it is public domain (the painter died more than 70 years ago, or Commons tags it so).
7. **Portraits**: the person's image (P18) from Commons, kept only under a free licence. The Almanac gives it as
   "Public domain, CC0, CC BY or CC BY-SA, as each picture is credited" (GFDL and FAL would be accepted too; none is
   used). A picture whose licence asks for credit and names no author is not used. Authors are credited once, in the
   Culture advisor's picture credits. The 120-pixel thumbnails are downloaded by the build into `web/data/ua/people/`
   (the page's CSP allows only its own images), never hot-linked. Without one, the medallion is the class's art-kit
   icon.
8. **Own words.** Every line (`pipeline/ukraine_people_texts.tsv`, at most 160 characters) is this project's, on
   why the person is known; nothing is copied from Wikipedia.

Every query result is a pinned download in `data/raw/ukraine/people/` (manifest entries with SHA-256), so a rebuild
runs offline and writes the same file. Queries go at most one every ten seconds and wait out a 429 (too many
requests); they send no Accept header (the URL asks for JSON), as the query service rate-limits that header heavily.

## Left out, and why

* **Substations, power lines, fuel depots, pipeline routes, military land, grain elevators and bridges as markers**:
  left out on purpose, following the martial-law guidance of the OpenStreetMap Ukraine community and the owner's
  decision. GEM's pipelines and OpenStreetMap's 17,869 substations are not read.
* **Per-mine output**: no open dataset gives it (GEM's coal and iron-ore mine trackers sit behind a form, and the
  iron-ore one starts in 2023). Mines are sized by reserves, marked derived.
* **Oil fields, offshore and Carpathian gas fields, amber**: GEM's gas tracker has only the 16 large onshore fields;
  OpenStreetMap maps no amber workings.
* **Per-plant generation**: not open for 2021 (Energoatom and Ukrenergo pages are not reachable); plants are sized by
  installed capacity.
* **River ports**: no figures by port (SSSU gives national river freight only).
* **Trade, military, disasters**: not built (`edition.json` `files` omits them). The engine renders without them.
* **City View rows not published for cities**: how people get to work and where they were born (no open table below
  the nation); a Government plaza, Theater square, Aqueduct or Encampment district (no OpenStreetMap land use stands
  for them, and military land is never read); job counts for ports and airports (SSSU publishes transport as a whole).
* **Visitor numbers for parks and reserves**: none are open for 2019-2021, so parks and reserves rank by area.
  Polygons of the reserves and parks: the cadastre has none, and WDPA is not usable; the wonders are points.
* **Ramsar boundaries and Emerald sites**: the Ramsar service states no licence for its data, so only its site points,
  names and areas are used and no Ramsar boundary is shipped; the Emerald Network's licence (Council of Europe) could
  not be confirmed.
* **Occurrence points**: GBIF records are never shown or shipped, not even generalised: only counts by region are
  fetched (see "Wildlife"). BirdLife's bird areas, the Key Biodiversity Areas and IUCN range maps forbid
  redistribution.
* **Ethnicity, language and religion lenses**: not in this first version.
* **Crimean towns**: see "Cities".
* **Household income, poverty, rent, home value**: not published by region as open data; the fields are null.

## Choices

Each is the smallest choice the rules allow.

* **Engine change (City View)**: `ext/cityView/model.js` `placeDistricts` puts a district with a `cell` on that hex
  (or in the row inside the city's own hex, when that is the city's), the rest as before; the dock and map key say the
  positions are real when `districts.json` `rule.positions` is `"real"`. District cards show `area_km2` and
  `area_share` when present; a citizens row's `note` follows its caption; the workforce row may have a `laborer`
  category (ISCO 9); the Districts lead and the Explorer's district fields read their words from the text pack.
  Other editions' files have none of these, so they show what they showed (harness diff: see the pull request).
* **Footprints by buildings, not boundaries**: a city's hromada boundary is not in COD-AB, and Kyiv's region alone is
  five hexes; built-up land gives each city its real size at the map's scale.
* **Kyiv's ages from SSSU, not UNFPA**: Kyiv is a region, so its own SSSU figures are used (rule 5), the same series as
  the age lenses.
* **Engine change**: `web/js/app/years.js` `popYear()` reads a row's `population_year` before the end of `growth_years`,
  so Crimea's and Sevastopol's 2014 population is shown "in 2014" (rule 3) without a growth window. Generic: no edition
  id is compared (`tests/test_editions.py`). Used by the panels' population line and the hex tooltip.
* **Rule 5's wording** is carried by each city's `full` name, which the banner tooltip, City View header and city panel
  already show: no engine change was needed for it.
* **Sevastopol as a city**: it is a region and a city, so it has a banner with its 2014 population and no figures; it is
  ranked by population with the 2022 cities.
* **Odesa's historic centre** (inscribed 2023) is shown as a World Heritage property although it postdates the 2022
  baseline: the baseline applies to statistics; the tooltip says "inscribed 2023" and the Almanac's source entry
  says it postdates the baseline.
* **Occupied before 2022**: the Ministry's current list (edition of 20 March 2025) read for units whose occupation
  began before 1 January 2022 and had not ended by then. It lists the 2014 raions whole, as the 2020 raion reform drew
  them along the 2014-2022 contact line. No machine-readable copy was found on data.gov.ua, so the pipeline reads the
  portal's printable HTML.
* **Growth window**: 2011 to 2022, the widest window the SDMX series gives on current methodology for every region.
  Ukraine's change is summed over the 25 regions with both years' figures (−5.2%: 43.4 million to 41.2 million),
  never SSSU's national series, whose 2011 total includes Crimea and Sevastopol and whose 2022 total does not
  (`ukraine_economy.national_growth`).
* **Employees as the base for a share of residents**: the residents on 1 January 2022 (no `employed_population`), the
  nearest published count to the 2021 survey.
* **Natural Earth "Ferry" features** are dropped from roads.
* **The margin from Natural Earth, not OSM**: Geofabrik's 1 January 2022 extracts of the seven neighbours run to
  several gigabytes (Russia alone is over 3 GB) for lines that only reach the frame 150 km out, and a bounded extract
  would need a second tool or a live query that cannot be pinned. Natural Earth's 1:10m roads and railroads were
  already downloaded and pinned; their main lines are enough for the margin.
* **Metro as polylines**: `infrastructure.json` `metro` carries each line's track as map-km polylines and its stops,
  not hex cells: at 8 km a metro is one to four hexes (Dnipro's is one), too few to draw its lines.
* **ETOPO1** is read from NOAA's `upwell.pfeg.noaa.gov` ERDDAP: the `coastwatch` server Malaysia uses did not answer on
  27 November 2026. Same dataset (`etopo180`).
* **OCHA COD-AB licence**: see "Data and map methods" (HDX could not be read by script at build time).

## Rebuild

```sh
uv run --group build python -m pipeline.ukraine
```

The rebuild downloads public files without API keys and caches them under `data/raw/ukraine/` (about 1 GB, mostly
OpenStreetMap's 678 MB snapshot, the OCHA boundaries, the SSSU population series and Natural Earth's shapefiles); pass `--force` to refresh them, or
`--download-only` to fetch and stop. Publisher URLs, SHA-256 fingerprints and retrieval dates are logged in
`data/raw/ukraine/manifest.json` and listed in the Almanac (`sources.json`).
