"""Resources for the Ukraine edition: resources.json and the `energy` and `land` fields of states.json. Called from
pipeline/ukraine.py (`register_inputs` once, `resources_doc` and `state_fields` from build()).

Only power plants are placed: the WRI Global Power Plant Database v1.3.0 (CC BY 4.0, the same pinned file as Malaysia's
and Canada's), plants of 25 MW or more. A plant is kept by its position inside Ukraine's OCHA borders, never by WRI's
country code (rule 1, docs/UKRAINE.md). Coal mines, oil and gas fields and ports are left out: no open dataset gives
their output with positions (docs/UKRAINE.md, "Left out").
"""

from __future__ import annotations

import csv
from collections import Counter, defaultdict

from .malaysia_resources import FUELS, MIN_PLANT_MW, WRI_URL, Land, summarize

FUELS = {**FUELS, "Nuclear": ("nuclear", "Nuclear power plant", "#e8d44d", "r-nuclear", "☢️")}
PLANT_NOTE = ("Capacity of at least 25 MW as listed in WRI's Global Power Plant Database v1.3.0, which records no capacity "
              "year for Ukrainian plants (its data are of about 2017-2019, before the full-scale invasion). It has no wind "
              "farms and few gas-fired combined heat and power plants; plants built, closed or destroyed since are not "
              "reflected.")

# WRI's plant names in Ukraine's national transliteration (Cabinet of Ministers resolution No. 55 of 27 January 2010),
# as the operators name them in English (Energoatom, Ukrhydroenergo, DTEK, Centrenergo, Donbasenergo), with the town's
# current name: Dniprodzerzhynsk has been Kamianske since 2016, and COD-AB v05 names Sievierodonetsk Siverskodonetsk.
# WRI's own spellings are Russian forms ("Kiev", "Zaporozhye", "Kremenchug") or typos ("Dneipro", "Karkov").
PLANT_NAMES = {
    "Bolgrad": "Bolhrad", "Burshtyn power station": "Burshtynska TPP", "Cherkasy power station": "Cherkasy CHP",
    "Chernihiv power station": "Chernihiv CHP", "Darnytska power station": "Darnytsia CHP",
    "Dneipro HPP 2": "Dnipro HPP-2", "Dniester": "Dnister HPP", "Dniester (pumped storage)": "Dnister PSPP",
    "Dniprodzerzhynsk": "Middle Dnipro HPP (Kamianske)", "Dobrotvir power station": "Dobrotvirska TPP",
    "Dunayskaya": "Dunaiska", "Kakhovka": "Kakhovka HPP", "Kalush power station": "Kalush CHP", "Kaniv": "Kaniv HPP",
    "Karkov CHP-5": "Kharkiv CHP-5", "Khmelnytska": "Khmelnytskyi NPP", "Kiev": "Kyiv HPP",
    "Kiev (pumped storage)": "Kyiv PSPP", "Kiev CHP-5": "Kyiv CHP-5", "Kramatorskaya power station": "Kramatorska TPP",
    "Kremenchug": "Kremenchuk HPP", "Kryvorizka power station": "Kryvorizka TPP",
    "Kurakhov power station": "Kurakhivska TPP", "Ladyzhyn power station": "Ladyzhynska TPP", "Limanskaya": "Lymanska",
    "Luhanska": "Luhanska TPP", "Mironovskaya": "Myronivska TPP", "Mityaevo": "Mytiaieve", "Nikolayevka": "Mykolaivka",
    "Ohotnikovo": "Okhotnykove", "Perovo": "Perove", "Perovo V": "Perove V", "Priozernaya": "Pryozerna",
    "Prydniprovska power station": "Prydniprovska TPP", "Rivne (Rouno)": "Rivne NPP",
    "Sievierodonetsk CHP power station": "Siverskodonetsk CHP", "Slavyansk power station": "Slovianska TPP",
    "South Ukraine": "South Ukraine NPP", "Starobeshivska": "Starobeshivska TPP", "Tashlyk": "Tashlyk PSPP",
    "Trypilska": "Trypilska TPP", "Voznesenk": "Voznesensk", "Vuglegirska power station": "Vuhlehirska TPP",
    "Zaporizhia power station": "Zaporizka TPP", "Zaporozhye": "Zaporizhzhia NPP",
    "Zmiivska power station": "Zmiivska TPP", "Zuevskaya power station": "Zuivska TPP",
}
OWNER_NAMES = {"Donbascenergo": "Donbasenergo", "JSC Severodonetsk CHP": "JSC Siverskodonetsk CHP"}


def register_inputs(source):
    source("wri_plants", "Global Power Plant Database", "World Resources Institute",
           "https://datasets.wri.org/datasets/global-power-plant-database", "CC BY 4.0",
           "Database v1.3.0; WRI records no capacity year for Ukrainian plants", ["Power plants"],
           "Generating stations of 25 MW or more inside Ukraine's borders as WRI listed them (v1.3.0; solar from "
           "Wiki-Solar). Kept by position, not by country code.", {"wri_plants.csv": WRI_URL})


def plant_rows(source_dir, inside):
    """WRI rows of MIN_PLANT_MW or more whose point `inside(lon, lat)` places in a Ukrainian region (index >= 0):
    [(type, name, lon, lat, mw, detail, region)]."""
    rows = [r for r in csv.DictReader((source_dir / "wri_plants.csv").open(encoding="utf-8-sig"))
            if float(r["capacity_mw"] or 0) >= MIN_PLANT_MW and 18 < float(r["longitude"]) < 43
            and 43 < float(r["latitude"]) < 54]
    regions = inside([float(r["longitude"]) for r in rows], [float(r["latitude"]) for r in rows])
    out = []
    for r, region in zip(rows, regions):
        if region < 0:
            continue
        fuel = r["primary_fuel"]
        if fuel not in FUELS:
            raise ValueError(f"unknown fuel {fuel!r} for {r['name']}")
        year = f"{float(r['commissioning_year']):.0f}" if r["commissioning_year"] else ""
        owner = OWNER_NAMES.get(r["owner"], r["owner"])
        out.append((FUELS[fuel][0], PLANT_NAMES.get(r["name"].strip(), r["name"].strip()), float(r["longitude"]),
                    float(r["latitude"]), float(r["capacity_mw"]),
                    " · ".join(filter(None, [fuel, owner, f"since {year}" if year else ""])),
                    int(region)))
    return out


def resources_doc(source_dir, grid, xy, owners, states, inside, places):
    land = Land(grid, owners, states)
    types, items = {}, []
    for key, name, lon, lat, mw, detail, region in plant_rows(source_dir, inside):
        fuel = next(k for k, v in FUELS.items() if v[0] == key)
        _, tname, colour, icon, emoji = FUELS[fuel]
        types.setdefault(key, {"id": key, "name": tname, "category": "energy", "emoji": emoji, "icon": icon,
                               "color": colour, "unit": "MW", "description": PLANT_NOTE, "source": "wri_plants"})
        cell, x, y, _ = land.place(*xy(lon, lat), name)
        items.append({"type": key, "name": name, "x": x, "y": y, "cell": cell, "value": mw, "detail": detail,
                      "state": states[region]["abbr"], "cbsa": None})
    owner_of = {}
    for c in places:  # biggest first
        for cell in c.get("footprint") or []:
            owner_of.setdefault(cell, c["id"])
    for it in items:
        it["cbsa"] = owner_of.get(it["cell"])
    print(f"    {len(items)} power plants ({Counter(i['type'] for i in items)})")
    order = sorted(types.values(), key=lambda t: t["id"])
    return {"types": order, "items": items, "summary": summarize(
        items, {t["id"]: t for t in order},
        "Power plants of 25 MW or more as WRI listed them (v1.3.0, before 2022). Coal mines, oil and gas fields and "
        "ports are not mapped: no open dataset gives their output with positions.")}


LAND_SHARES = ("forest", "crop", "pasture", "grass", "shrub", "wetland", "developed")


def state_fields(state_data, owners, pct, cover, resources, no_figures=()):
    """`energy` and `land` of each region row (states.json), as pipeline/malaysia_resources.py. Regions in
    `no_figures` (Crimea and Sevastopol, rule 3) keep their plants and terrain on the map, but their rows carry no
    `energy` or `land` figure."""
    capacity, sites = defaultdict(Counter), defaultdict(Counter)
    mw_types = [t["id"] for t in resources["types"]]
    for it in resources["items"]:
        capacity[it["state"]][it["type"]] += it["value"]
        sites[it["state"]][it["type"]] += 1
    cells = defaultdict(list)
    for cell, o in enumerate(owners):
        if o >= 0:
            cells[o].append(cell)
    for i, row in enumerate(state_data):
        row["energy"] = row["land"] = None
        if row["pcode"] in no_figures:
            continue
        by_type = {t: capacity[row["abbr"]][t] for t in mw_types}
        row["energy"] = {"unit": "MW", "total": sum(by_type.values()), "by_type": by_type,
                         "sites": {t: sites[row["abbr"]][t] for t in mw_types},
                         "note": "Only the mapped plants of 25 MW or more as WRI listed them (before 2022), not the "
                                 "region's total generating capacity."}
        sampled = [c for c in cells[i] if cover[c]]
        if sampled:
            row["land"] = {k: None if k == "pasture" else round(sum(pct[k][c] for c in sampled) / len(sampled) / 100, 3)
                           for k in LAND_SHARES}
