"""Ukraine edition: the SSSU figures (population, GRP, workers, wages, unemployment) and the rules that shape them.

Standard library only, so the tests can run every rule without the build dependency group. pipeline/ukraine.py
calls in here; this module never imports it. The owner's rules (docs/UKRAINE.md) that live here:

* Pre-war baseline: population on 1 January 2022 (SSSU), the economy in 2021.
* Crimea and Sevastopol: SSSU's 1 January 2014 population, with `population_year: 2014`; every other figure null.
* Donetsk and Luhansk: population is the whole oblast; GRP, workers and wages only the government-controlled part.
* A city's figures are its oblast's apportioned by its share of the oblast's population (an estimate, and labelled
  so); Kyiv and Sevastopol are regions, so theirs are the region's own.
* A figure not published is null, never zero.
"""

from __future__ import annotations

import html
import json
import math
import re
from collections import defaultdict
from datetime import date

from .core.paths import RAW

SOURCE_DIR = RAW / "ukraine"
SSSU = "State Statistics Service of Ukraine (SSSU), via data.gov.ua"
DATA_GOV = "https://data.gov.ua/dataset"
POP_YEAR = 2022  # 1 January 2022: the pre-war baseline
OCCUPIED_POP_YEAR = 2014  # SSSU's last figure for Crimea and Sevastopol
GROWTH_START = 2011  # the widest window on today's borders the SDMX series gives for every region
ECON_YEAR = 2021
USD_RATE_2021 = 27.2835  # NBU official rate, mean of the 365 daily rates of 2021 (UAH per USD); checked at build time

# OCHA / KATOTTG region code -> (abbr, English name, ISO 3166-2:UA). Order is OCHA's (and SSSU's).
REGIONS = {
    "UA01": ("CRI", "Autonomous Republic of Crimea", "UA-43"),
    "UA05": ("VIN", "Vinnytsia Oblast", "UA-05"),
    "UA07": ("VOL", "Volyn Oblast", "UA-07"),
    "UA12": ("DNI", "Dnipropetrovsk Oblast", "UA-12"),
    "UA14": ("DON", "Donetsk Oblast", "UA-14"),
    "UA18": ("ZHY", "Zhytomyr Oblast", "UA-18"),
    "UA21": ("ZAK", "Zakarpattia Oblast", "UA-21"),
    "UA23": ("ZAP", "Zaporizhzhia Oblast", "UA-23"),
    "UA26": ("IVF", "Ivano-Frankivsk Oblast", "UA-26"),
    "UA32": ("KYO", "Kyiv Oblast", "UA-32"),
    "UA35": ("KIR", "Kirovohrad Oblast", "UA-35"),
    "UA44": ("LUH", "Luhansk Oblast", "UA-09"),
    "UA46": ("LVI", "Lviv Oblast", "UA-46"),
    "UA48": ("MYK", "Mykolaiv Oblast", "UA-48"),
    "UA51": ("ODE", "Odesa Oblast", "UA-51"),
    "UA53": ("POL", "Poltava Oblast", "UA-53"),
    "UA56": ("RIV", "Rivne Oblast", "UA-56"),
    "UA59": ("SUM", "Sumy Oblast", "UA-59"),
    "UA61": ("TER", "Ternopil Oblast", "UA-61"),
    "UA63": ("KHA", "Kharkiv Oblast", "UA-63"),
    "UA65": ("KHE", "Kherson Oblast", "UA-65"),
    "UA68": ("KHM", "Khmelnytskyi Oblast", "UA-68"),
    "UA71": ("CHK", "Cherkasy Oblast", "UA-71"),
    "UA73": ("CHV", "Chernivtsi Oblast", "UA-77"),
    "UA74": ("CHN", "Chernihiv Oblast", "UA-74"),
    "UA80": ("KYV", "Kyiv", "UA-30"),
    "UA85": ("SEV", "Sevastopol", "UA-40"),
}
NO_DATA_SINCE_2014 = ("UA01", "UA85")  # SSSU has published nothing for them since 1 January 2014
PARTIAL_ECONOMY = ("UA14", "UA44")  # GRP, workers, wages: government-controlled parts only
# The Ministry for Reintegration's list of temporarily occupied territories (order No. 309 of 22.12.2022, registered
# z1668-22), the edition of 20.03.2025 pinned: each unit's KATOTTG code and the date its occupation began (and ended).
# A unit occupied on BASELINE_DAY is outside government control for the baseline, so SSSU's oblast economy has no
# share of it (docs/UKRAINE.md, rule 4).
OCCUPIED_URL = "https://zakon.rada.gov.ua/laws/show/z1668-22/ed20250320/print"
BASELINE_DAY = date(2022, 1, 1)
CITY_REGIONS = ("UA80", "UA85")  # regions that are cities: a city there takes the region's own figures

# KVED 2010 section (NACE rev. 2) -> industry key (Canada's and Malaysia's keys, so the industry icons resolve)
INDUSTRIES = {
    "agriculture": ("Agriculture, forestry & fishing", ["A"]),
    "mining": ("Mining & quarrying", ["B"]),
    "manufacturing": ("Manufacturing", ["C"]),
    "utilities": ("Electricity, gas, water & waste", ["D", "E"]),
    "construction": ("Construction", ["F"]),
    "retail": ("Wholesale & retail trade", ["G"]),
    "transportation": ("Transportation, storage & post", ["H"]),
    "accommodation": ("Accommodation & food service", ["I"]),
    "information": ("Information & communication", ["J"]),
    "finance": ("Finance & insurance", ["K"]),
    "real_estate": ("Real estate", ["L"]),
    "professional": ("Professional, scientific & technical", ["M"]),
    "admin": ("Administrative & support services", ["N"]),
    "public_admin": ("Public administration & defence", ["O"]),
    "education": ("Education", ["P"]),
    "health": ("Health & social work", ["Q"]),
    "arts": ("Arts, entertainment & recreation", ["R"]),
    "other": ("Other services", ["S"]),
}
YIELD_INDUSTRIES = {"food": ["agriculture"], "production": ["mining", "manufacturing", "utilities", "construction"],
                    "science": ["information", "professional", "education"], "culture": ["accommodation", "arts"]}
WORKERS_NOTE = ("Average registered employees in 2021 (SSSU Enterprise Labour Survey), counted where they work. The survey "
                "covers only legal entities with 10 or more employees: small firms, sole proprietors and the informal "
                "sector are not in it. Donetsk and Luhansk cover the government-controlled parts only; Crimea and "
                "Sevastopol have no figures. A city's figure is its oblast's shared out by its share of the oblast's "
                "people: an estimate.")
YIELDS = [
    {"key": "food", "icon": "y-food", "emoji": "🌾", "label": "Food", "color": "#7fbf3f", "unit": "workers",
     "industries": YIELD_INDUSTRIES["food"],
     "description": "Employees in agriculture, forestry and fishing (KVED section A). " + WORKERS_NOTE},
    {"key": "production", "icon": "y-production", "emoji": "⚙️", "label": "Production", "color": "#d9823b",
     "unit": "workers", "industries": YIELD_INDUSTRIES["production"],
     "description": "Employees in mining, manufacturing, energy, water and construction (KVED sections B to F). "
                    + WORKERS_NOTE},
    {"key": "gold", "icon": "y-gold", "emoji": "💰", "label": "Gold", "color": "#f2c94c", "unit": "uah",
     "industries": [],
     "description": "Gross regional product in 2021 at current prices, in hryvnias (SSSU). Donetsk and Luhansk cover the "
                    "government-controlled parts only; Crimea and Sevastopol have none since 2014. A city's GRP is its "
                    "oblast's shared out by its share of the oblast's people: an estimate. At the NBU's 2021 average "
                    f"rate, {USD_RATE_2021} hryvnias buy one U.S. dollar."},
    {"key": "science", "icon": "y-science", "emoji": "🔬", "label": "Science", "color": "#4fa3e0", "unit": "workers",
     "industries": YIELD_INDUSTRIES["science"],
     "description": "Employees in information & communication, professional, scientific & technical activities and "
                    "education (KVED sections J, M and P). " + WORKERS_NOTE},
    {"key": "culture", "icon": "y-culture", "emoji": "🎭", "label": "Culture", "color": "#b07ce0", "unit": "workers",
     "industries": YIELD_INDUSTRIES["culture"],
     "description": "Employees in accommodation & food service and in arts, entertainment & recreation (KVED sections "
                    "I and R). " + WORKERS_NOTE},
]
YIELD_KEYS = ("food", "production", "gold", "science", "culture")


def register_sources(source):
    """Add this module's inputs to pipeline.ukraine's source table (`source` is its `source()` function)."""
    licence = "Creative Commons Attribution (data.gov.ua)"
    source("sssu_grp", "Gross regional product at current prices, UAH million", SSSU,
           f"{DATA_GOV}/6e24b7d1-218f-4899-b187-19de3ad1ded6", licence, str(ECON_YEAR),
           ["Gold (GRP) of regions and Ukraine; city estimates"],
           "Gross regional product by region, 2005-2021, at current prices. Crimea and Sevastopol are 'NA' since 2014; "
           "Donetsk and Luhansk cover the government-controlled parts. The 25 regions add up to Ukraine's GDP.", {
               "grp_nominal.json": f"{DATA_GOV}/6e24b7d1-218f-4899-b187-19de3ad1ded6/resource/"
                                   "95e2d0d6-d87a-4d28-8fb3-761853aae1ce/download/"
                                   "14-valovii-regionalnii-produkt-u-faktichnikh-tsinakh-mln-grn.json"})
    source("sssu_enterprise_labour", "Enterprise Labour Survey (labour statistics of enterprises)", SSSU,
           f"{DATA_GOV}/857e0f8d-c1d8-4fd2-a43b-5016e46435b1", licence, f"{ECON_YEAR} annual",
           ["Food, Production, Science and Culture yields (employees by KVED section)", "Jobs by industry",
            "Average wage"],
           "Average registered employees by KVED section and average monthly wages by region and raion, from SSSU's "
           "survey of legal entities with 10 or more employees. 2014-2021 exclude Crimea, Sevastopol and part of "
           "Donetsk and Luhansk oblasts.", {
               "enterprise_labour.json": f"{DATA_GOV}/857e0f8d-c1d8-4fd2-a43b-5016e46435b1/resource/"
                                         "755d26fb-a750-468c-b6ac-1b4ba7d08e5d/download/"
                                         "dataset_default_integration_sssu_df_enterprise_labor_statistics_latest.json"})
    source("sssu_lfs", "Labour Force Survey, annual (ILO definitions)", SSSU,
           f"{DATA_GOV}/64f52dac-f2a8-4d84-9e26-294a92746828", licence, f"{ECON_YEAR} annual",
           ["Unemployment"],
           "ILO unemployment rate of the population aged 15-70 by region, 2015-2021. From 2015 without Crimea, "
           "Sevastopol and part of Donetsk and Luhansk oblasts.", {
               "lfs_annual.json": f"{DATA_GOV}/64f52dac-f2a8-4d84-9e26-294a92746828/resource/"
                                  "d0938af7-2917-4c30-bf44-3a55b0081486/download/"
                                  "dataset_default_integration_sssu_df_labor_force_a_latest.json"})
    source("mintot_occupied", "List of territories where hostilities are (were) conducted or temporarily occupied by "
           "the Russian Federation (order No. 309 of 22.12.2022), section II",
           "Ministry for Reintegration of the Temporarily Occupied Territories of Ukraine, via the Verkhovna Rada's "
           "legislation portal", "https://zakon.rada.gov.ua/laws/show/z1668-22",
           "No licence stated (an official act, which Ukrainian copyright law does not protect)",
           "Edition of 20 March 2025", ["Which settlements were outside government control on 1 January 2022"],
           "Each temporarily occupied raion, hromada or settlement with its KATOTTG code and the date its occupation "
           "began. Units occupied before 1 January 2022 (from 2014 and 2015: parts of Donetsk and Luhansk oblasts, "
           "Crimea, Sevastopol) are outside government control for the baseline.", {
               "occupied_territories.html": OCCUPIED_URL})
    source("nbu_rate", "Official hryvnia exchange rate, U.S. dollar, 2021", "National Bank of Ukraine",
           "https://bank.gov.ua/en/markets/exchangerates", "Cited as the National Bank of Ukraine's (no licence stated)",
           str(ECON_YEAR), ["The 2021 dollar rate given beside hryvnia figures"],
           "The NBU's official rate for each day of 2021; the edition quotes their mean.", {
               "nbu_usd_2021.json": "https://bank.gov.ua/NBU_Exchange/exchange_site?start=20210101&end=20211231"
                                    "&valcode=usd&sort=exchangedate&order=asc&json"})


# ---------------------------------------------------------------------------------------------------- readers
def region_of(code):
    """'UA05000000000010236' (KATOTTG) or '0500000000' (the GRP table's older code) -> 'UA05'."""
    return code[:4] if code.startswith("UA") else f"UA{code[:2]}"


# KATOTTG: UA + oblast (2) + raion (2) + hromada (3) + settlement (3) + city district (2) + check digits (5)
def is_region_code(code):
    return code.startswith("UA") and code[2:4] != "00" and code[4:14] == "0" * 10


def is_raion_code(code):
    return code.startswith("UA") and code[4:6] != "00" and code[6:14] == "0" * 8


def is_settlement_code(code):
    return code.startswith("UA") and code[9:12] != "000" and code[12:14] == "00"


def unit_prefix(code):
    """The KATOTTG prefix every settlement of a listed unit starts with: region, raion, hromada or settlement."""
    if is_region_code(code):
        return code[:4]
    if is_raion_code(code):
        return code[:6]
    return code[:9] if code[9:12] == "000" else code[:12]


def occupied_prefixes(page, day=BASELINE_DAY):
    """{KATOTTG prefix: year occupation began} of the units section II of the Ministry's list (the zakon.rada.gov.ua
    page, HTML) gives as occupied on `day`: begun before it, and not ended by it. Section I (combat areas) is not read."""
    start = page.find("II. Тимчасово окуповані")
    if start < 0:
        raise ValueError("the occupied-territories page has no section II")

    def day_of(text):
        m = re.fullmatch(r"(\d{2})\.(\d{2})\.(\d{4})", text)
        return date(int(m[3]), int(m[2]), int(m[1])) if m else None

    out = {}
    for row in re.findall(r"<tr[^>]*>(.*?)</tr>", page[start:], re.S):
        cells = [html.unescape(re.sub(r"<[^>]+>", "", c)).strip() for c in re.findall(r"<td[^>]*>(.*?)</td>", row, re.S)]
        if len(cells) < 3 or not re.fullmatch(r"UA\d{17}", cells[0]):
            continue
        began, ended = day_of(cells[2]), day_of(cells[3]) if len(cells) > 3 else None
        if began and began < day and not (ended and ended <= day):
            out[unit_prefix(cells[0])] = began.year
    return out


def is_occupied(code, prefixes):
    """The year a settlement's occupation began if `prefixes` (occupied_prefixes) covers it, else None."""
    return next((year for p, year in prefixes.items() if code.startswith(p)), None)


def sdmx(path, want):
    """Observations of an SSSU SDMX-JSON file: [(dims, period, value)] for series whose dimensions match `want`
    ({dimension: value or tuple of values}). A missing or non-numeric value is None, never 0."""
    data = json.loads(path.read_text(encoding="utf-8"))["data"]
    structure = data["structures"][0]["dimensions"]
    names = [d["id"] for d in structure["series"]]
    values = [[v["id"] for v in d["values"]] for d in structure["series"]]
    periods = [v.get("id", v.get("value")) for v in structure["observation"][0]["values"]]
    out = []
    for key, series in data["dataSets"][0]["series"].items():
        dims = {n: values[i][int(j)] for i, (n, j) in enumerate(zip(names, key.split(":")))}
        if any(dims.get(k) not in (v if isinstance(v, tuple) else (v,)) for k, v in want.items()):
            continue
        for o, obs in series["observations"].items():
            out.append((dims, periods[int(o)], number(obs[0])))
    return out


def number(v):
    try:
        x = float(v)
    except (TypeError, ValueError):
        return None
    return x if math.isfinite(x) else None


def read_population_2022(rows_by_sheet):
    """From SSSU table 225 ({sheet: [{column letter: text}]}, read_xlsx's shape):
    ({region: people}, {raion code UAxxyy: {"total", "urban", "rural"}}, [(KATOTTG, Ukrainian name, people)]).
    Settlements are rows whose code names a settlement (code[9:12] != '000'). Kyiv is a region with one row."""
    regions, raions, settlements = {}, {}, []
    for sheet, rows in rows_by_sheet.items():
        current = None
        for r in rows[2:]:
            name, code, value = (r.get("A") or "").strip(), (r.get("B") or "").strip(), number(r.get("C"))
            if code.startswith("UA") and len(code) == 19 and value is not None:
                current = None
                if is_region_code(code):
                    regions[region_of(code)] = int(value)
                    if region_of(code) in CITY_REGIONS:  # a city region is its own raion (OCHA UA8000)
                        current = raions.setdefault(region_of(code) + "00", {"total": int(value)})
                elif is_raion_code(code):
                    current = raions.setdefault(code[:6], {"total": int(value)})
                elif is_settlement_code(code) and "усього" not in name:
                    settlements.append((code, name, int(value)))
            elif current is not None and value is not None and name.startswith("Міське"):
                current["urban"] = int(value)
            elif current is not None and value is not None and name.startswith("Сільське"):
                current["rural"] = int(value)
    return regions, raions, settlements


def read_population_series(path):
    """({region: {year: present population on 1 January}}, {region: {"children", "older", "total"}}) from SSSU's
    population-structure SDMX file. Ages are the permanent population on 1 January 2022, single years summed:
    children 0-14, older people 65+ (= all ages minus 0-64)."""
    series = defaultdict(dict)
    base = {"GENDER": "_T", "TERRAIN_TYPE": "_T", "FREQ": "A", "AGE": "_T"}
    for dims, period, v in sdmx(path, {"INDICATOR": "PNMI_01", **base}):
        if v is not None and period.isdigit():
            series[region_of(dims["REGION"])][int(period)] = int(v)
    ages = defaultdict(lambda: defaultdict(float))
    want = {"INDICATOR": "PNMI_02", "GENDER": "_T", "TERRAIN_TYPE": "_T", "FREQ": "A"}
    for dims, period, v in sdmx(path, want):
        if period != str(POP_YEAR) or v is None:
            continue
        age, region = dims["AGE"], region_of(dims["REGION"])
        if age == "_T":
            ages[region]["total"] += v
        elif len(age) == 4 and age[0] == "Y" and age[1:].isdigit():
            years = int(age[1:])
            ages[region]["children" if years <= 14 else "working" if years <= 64 else "unused"] += v
    shares = {}
    for region, a in ages.items():
        if a.get("total") and a.get("children"):
            shares[region] = {"children": a["children"] / a["total"],
                              "older": (a["total"] - a["children"] - a["working"]) / a["total"]}
    return dict(series), shares


def read_grp(path):
    """{region: GRP in UAH} for ECON_YEAR, and Ukraine's; 'NA' (not published) is None."""
    rows = json.loads(path.read_text(encoding="utf-8"))[1]
    out, nation = {}, None
    for r in rows[1:]:
        if r.get("period") != ECON_YEAR:
            continue
        v = number(r["data"])
        if r["code"] == "0000000000":
            nation = v * 1e6
        else:
            out[region_of(r["code"])] = None if v is None else v * 1e6
    return out, nation


def read_enterprise(path):
    """({region: {industry: employees}}, {'UA00', region 'UA05' or raion 'UA0502': average monthly wage, UAH}) for
    ECON_YEAR. A suppressed wage is None."""
    obs = sdmx(path, {"INDICATOR": ("REG_WKRS_AVG_NUM", "AVG_MTH_SALARY_UAH"), "FREQ": "A",
                      "BREAKDOWN": ("_T", "_Z"), "BASE": ("_Z", "UNADJ")})
    section = {s: key for key, (_, sections) in INDUSTRIES.items() for s in sections}
    jobs, wages, seen = defaultdict(dict), {}, set()
    for dims, period, v in obs:
        if period != str(ECON_YEAR):
            continue
        key = (dims["INDICATOR"], dims["REGION"], dims["NACE"])
        if key in seen:
            raise ValueError(f"enterprise survey: two {ECON_YEAR} values for {key}")
        seen.add(key)
        code = dims["REGION"]
        if dims["INDICATOR"] == "AVG_MTH_SALARY_UAH" and dims["NACE"] == "_T":
            if code == "UA" + "0" * 17:
                wages["UA00"] = v
            elif is_region_code(code):
                wages[region_of(code)] = v
            elif is_raion_code(code):
                wages[code[:6]] = v
        elif dims["INDICATOR"] == "REG_WKRS_AVG_NUM" and dims["NACE"] in section and is_region_code(dims["REGION"]):
            ind = section[dims["NACE"]]
            if v is not None:
                jobs[region_of(dims["REGION"])][ind] = jobs[region_of(dims["REGION"])].get(ind, 0) + v
    return {k: dict(v) for k, v in jobs.items()}, wages


def read_unemployment(path):
    """{region or 'UA00': ILO unemployment rate 15-70 (fraction)} for ECON_YEAR."""
    out = {}
    for dims, period, v in sdmx(path, {"INDICATOR": "UNEMPL_POPUL_PERC", "AGE_GROUP": "Y15_70", "GENDER": "_T",
                                        "TERRAIN_TYPE": "_T", "BREAKDOWN_CATEGORY": "_T", "FREQ": "A"}):
        if period == str(ECON_YEAR) and v is not None:
            out[region_of(dims["REGION"])] = round(v / 100, 4)
    return out


def read_usd_rate(path):
    rates = [r["rate"] for r in json.loads(path.read_text(encoding="utf-8")) if r["cc"] == "USD"]
    return round(sum(rates) / len(rates), 4), len(rates)


# ---------------------------------------------------------------------------------------------------- figures
def blank():
    """The economic shape every area shares (DATA_CONTRACTS.md), all null: nothing is known until it is read."""
    return {"population": None, "growth": None, "growth_years": None, "employed": None, "jobs": None,
            "median_income": None, "median_rent": None, "home_value": None, "unemployment": None,
            "unemployment_year": None, "rent_burden": None, "gdp": None, "gdp_year": None, "gdp_population": None,
            "avg_wage": None, "avg_wage_year": None, "yields": {k: None for k in YIELD_KEYS}}


def yields_of(jobs, gdp):
    def total(keys):
        return round(sum(jobs.get(k, 0) for k in keys)) if jobs else None
    return {"food": total(YIELD_INDUSTRIES["food"]), "production": total(YIELD_INDUSTRIES["production"]),
            "gold": None if gdp is None else round(gdp), "science": total(YIELD_INDUSTRIES["science"]),
            "culture": total(YIELD_INDUSTRIES["culture"])}


def figures(code, series, econ, controlled=None):
    """A region's row (states.json shape). `series` is its {year: population}; `econ` an Economy; `controlled` the
    population of the government-controlled part, for Donetsk and Luhansk (rule 4): GRP per person and the share of
    residents in work divide by it, as the economic figures cover only that part.

    Crimea and Sevastopol (rule 3): the 1 January 2014 population with `population_year` 2014, everything else null.
    """
    out = blank()
    if code in NO_DATA_SINCE_2014:
        out.update(population=series.get(OCCUPIED_POP_YEAR), population_year=OCCUPIED_POP_YEAR)
        return out
    people, start = series.get(POP_YEAR), series.get(GROWTH_START)
    out.update(population=people, growth_years=[GROWTH_START, POP_YEAR],
               growth=round(people / start - 1, 4) if people and start else None)
    out.update(econ.region(code, people))
    if controlled is not None:
        out.update(controlled_population=controlled, gdp_population=controlled, employed_population=controlled)
    return out


def national_growth(series, start=GROWTH_START, end=POP_YEAR):
    """Ukraine's population change from `start` to `end` over the regions with both years' figures, so both totals
    cover the same land: the 25 regions, without Crimea and Sevastopol (rule 3; their series ends in 2014). SSSU's own
    national series (UA00) is not used, as its 2011 total includes them and its 2022 total does not."""
    both = [s for code, s in series.items()
            if code != "UA00" and code not in NO_DATA_SINCE_2014 and s.get(start) and s.get(end)]
    return round(sum(s[end] for s in both) / sum(s[start] for s in both) - 1, 4)


class Economy:
    """The 2021 economy of the regions and the nation, read once."""

    def __init__(self, source_dir=SOURCE_DIR):
        self.grp, self.nation_grp = read_grp(source_dir / "grp_nominal.json")
        self.jobs, self.wages = read_enterprise(source_dir / "enterprise_labour.json")
        self.unemployment = read_unemployment(source_dir / "lfs_annual.json")
        self.usd_rate, days = read_usd_rate(source_dir / "nbu_usd_2021.json")
        if days != 365 or abs(self.usd_rate - USD_RATE_2021) > 1e-4:
            raise ValueError(f"NBU 2021 mean is {self.usd_rate} over {days} days, not {USD_RATE_2021}")
        published = [c for c in REGIONS if c not in NO_DATA_SINCE_2014]
        for name, table in (("GRP", self.grp), ("employees", self.jobs), ("unemployment", self.unemployment)):
            missing = [c for c in published if table.get(c) is None]
            if missing:
                raise ValueError(f"{name}: no {ECON_YEAR} figure for {missing}")
        for c in NO_DATA_SINCE_2014:  # rule 3: nothing from the source may leak into their rows
            if self.grp.get(c) is not None or self.jobs.get(c) or self.unemployment.get(c) is not None:
                raise ValueError(f"{c}: SSSU published a {ECON_YEAR} figure; check rule 3 in docs/UKRAINE.md")
        total = sum(self.grp[c] for c in published)
        if abs(total - self.nation_grp) > 1e6:
            raise ValueError(f"regions' GRP {total:,.0f} != Ukraine's {self.nation_grp:,.0f}")

    def region(self, code, population):
        jobs = {k: round(v) for k, v in self.jobs[code].items()}
        gdp = None if self.grp[code] is None else round(self.grp[code])
        return {"jobs": jobs, "employed": sum(jobs.values()), "gdp": gdp, "gdp_year": ECON_YEAR,
                "gdp_population": population, "gdp_industry_year": None,
                "unemployment": self.unemployment[code], "unemployment_year": ECON_YEAR,
                "avg_wage": self.wages.get(code), "avg_wage_year": ECON_YEAR,
                "yields": yields_of(jobs, gdp)}

    def nation(self, regions, population):
        """Ukraine: GRP as published (= the sum of the 25 regions), employees summed over the regions. `population` is
        the residents the economic figures cover (without the parts of Donetsk and Luhansk occupied before 2022)."""
        jobs = defaultdict(int)
        for r in regions:
            for k, v in (r["jobs"] or {}).items():
                jobs[k] += v
        rate = self.unemployment["UA00"]
        return {**blank(), "jobs": dict(jobs), "employed": sum(jobs.values()), "gdp": self.nation_grp,
                "gdp_year": ECON_YEAR, "gdp_population": population, "employed_population": population,
                "unemployment": rate,
                "unemployment_year": ECON_YEAR, "unemployment_by_year": {str(ECON_YEAR): rate},
                "avg_wage": self.wages.get("UA00"), "avg_wage_year": ECON_YEAR,
                "yields": yields_of(dict(jobs), self.nation_grp)}

    def meta(self):
        return {"gdp_vintage": f"SSSU gross regional product, {ECON_YEAR}, current prices",
                "unemployment_vintage": f"Labour Force Survey (ILO), {ECON_YEAR}, ages 15-70",
                "employed_year": ECON_YEAR,
                "employed_vintage": f"Enterprise Labour Survey, {ECON_YEAR} (employees of firms with 10+ employees)",
                "usd_rate": {"year": ECON_YEAR, "uah_per_usd": self.usd_rate, "source": "nbu_rate"},
                "industries": {k: label for k, (label, _) in INDUSTRIES.items()}}


# ---------------------------------------------------------------------------------------------------- cities
def estimate_note(region_name, code):
    """The words every place that shows a city's estimated figures uses (rule 5), with rule 4's caveat."""
    note = f"estimated from {region_name} figures by population share"
    if code in PARTIAL_ECONOMY:
        note += (" of the oblast's government-controlled population (its economic figures cover only the "
                 "government-controlled part)")
    return note


def occupied_note(region_name, year):
    """The label of a city outside government control before the baseline (rule 4)."""
    return (f"outside government control from {year}; SSSU's {region_name} figures cover only the government-controlled "
            "part, so it has no economic figures")


def city_fields(code, region_row, people, occupied=None):
    """A city's figures: a city region's own (Kyiv; Sevastopol's are null), else its oblast's apportioned by its share
    of the population the oblast's figures cover (rule 5): the government-controlled part's in Donetsk and Luhansk.
    A city occupied before the baseline (`occupied`: the year it began) has no share: every figure null (rule 4).
    Rates (unemployment, wages) are not apportioned: not published, so null."""
    if code in CITY_REGIONS:
        own = {k: region_row[k] for k in ("employed", "jobs", "gdp", "gdp_year", "gdp_population", "unemployment",
                                          "unemployment_year", "avg_wage", "avg_wage_year", "yields")}
        return {**own, "estimated": False}
    if occupied:
        return {"jobs": None, "employed": None, "gdp": None, "gdp_year": None, "gdp_population": None,
                "unemployment": None, "unemployment_year": None, "avg_wage": None, "avg_wage_year": None,
                "yields": {k: None for k in YIELD_KEYS}, "estimated": False,
                "occupied_since": 2014 if occupied is True else occupied}
    share = people / (region_row.get("controlled_population") or region_row["population"])
    jobs = region_row["jobs"]
    gdp = region_row["gdp"]
    scaled = {k: round(v * share) for k, v in jobs.items()} if jobs else None
    return {"jobs": scaled, "employed": sum(scaled.values()) if scaled else None,
            "gdp": None if gdp is None else round(gdp * share), "gdp_year": ECON_YEAR if gdp is not None else None,
            "gdp_population": people if gdp is not None else None, "unemployment": None, "unemployment_year": None,
            "avg_wage": None, "avg_wage_year": None,
            "yields": {k: None if region_row["yields"][k] is None else round(region_row["yields"][k] * share)
                       for k in YIELD_KEYS},
            "estimated": True, "estimate_share": round(share, 5)}


def add_ranks(states, places):
    """As pipeline.malaysia_economy.add_ranks: yield ranks for regions; population, GDP, growth and yield ranks and
    the nearest-in-population peers for cities."""
    from .malaysia_economy import add_ranks as ranks
    ranks(states, places)
