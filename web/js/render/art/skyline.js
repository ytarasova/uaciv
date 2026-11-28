// City skylines from OSM building tags: picks art-kit parts (render/art/kit.js) for the notable buildings of a city
// hex, so a city whose churches have onion roofs shows gold domes, one with towers shows blocks, and so on. Pure
// functions: the caller gives the tags (from an OSM extract) and paints the parts with kit.js drawParts/paintParts.
//
//   buildingClass(tags) → {type, height, roof, role, roofRole}   type: church | domed | tower | block | midrise | house | industrial
//   skylineFromBuildings(buildings, {max, maxParts}) → parts              a kit parts list in plinth units, on the ground at y 0.36
//
// Tags read: building, building:levels, height, roof:shape (onion, dome, gabled, hipped, pyramidal, flat …),
// roof:colour, building:colour, amenity=place_of_worship, religion, denomination, man_made=tower, tower:type.

const GROUND = 0.36;
const ROOF_ROLE = [
  [/gold|yellow|ochre|#?(ffd700|d4af37|e3b23c)/i, "gold"], [/green|teal|turquoise/i, "copper"], [/blue|cyan|navy/i, "blue"],
  [/red|brown|maroon|terracotta|orange/i, "roof"], [/grey|gray|silver|black|dark/i, "slate"], [/white|cream/i, "wall"],
];
const WALL_ROLE = [[/red|brick|brown/i, "brick"], [/yellow|ochre|beige|orange/i, "plaster"], [/blue|cyan/i, "azure"], [/grey|gray|concrete/i, "stone"]];
const roleOf = (table, v) => (v ? table.find(([re]) => re.test(v))?.[1] ?? null : null);
const num = (v) => {
  const n = parseFloat(String(v ?? "").replace(",", "."));
  return Number.isFinite(n) && n > 0 ? n : null;
};

/** What a building is, for the skyline. */
export function buildingClass(t = {}) {
  const b = t.building || "";
  const levels = num(t["building:levels"]);
  const roof = (t["roof:shape"] || "").toLowerCase();
  const worship = /^(church|cathedral|chapel|monastery|temple)$/.test(b) || t.amenity === "place_of_worship";
  const orthodox = /orthodox|greek_catholic|ukrainian/i.test(t.denomination || "");
  let type;
  if (worship) type = roof === "dome" && !orthodox ? "domed" : "church";
  else if (t.man_made === "tower" || /bell_tower|clock/.test(t["tower:type"] || "")) type = "tower";
  else if (roof === "onion") type = "church";
  else if (roof === "dome") type = "domed";
  else if (/^(industrial|warehouse|factory|manufacture)$/.test(b)) type = "industrial";
  else if ((levels ?? 0) >= 9 || (num(t.height) ?? 0) >= 30) type = "block";
  else if ((levels ?? 0) >= 4) type = "midrise";
  else type = "house";
  const height = num(t.height) ?? (levels ? levels * 3.2 : { church: 24, domed: 18, tower: 30, block: 40, midrise: 15, house: 7, industrial: 10 }[type]);
  const onion = type === "church" && (roof === "onion" || (orthodox && roof !== "spire" && roof !== "pyramidal"));
  return {
    type: type === "church" && !onion ? "spire" : type, height, roof,
    role: roleOf(WALL_ROLE, t["building:colour"]) || (type === "block" || type === "industrial" ? "stone" : type === "house" ? "plaster" : "wall"),
    roofRole: roleOf(ROOF_ROLE, t["roof:colour"]) || (onion ? "gold" : type === "domed" ? "copper" : type === "house" ? "roof" : "slate"),
  };
}

const WIDTH = { church: 0.5, spire: 0.42, domed: 0.5, tower: 0.2, block: 0.32, midrise: 0.36, house: 0.3, industrial: 0.5 };
const NOTABLE = { church: 3, spire: 3, domed: 3, tower: 2, block: 1, industrial: 0, midrise: 0, house: 0 };
const unitsTall = (m) => Math.min(1.5, 0.22 + m / 60);

function partsFor(c, x, w) {
  const h = unitsTall(c.height), top = GROUND - h;
  const pitched = /gabled|hipped|pyramidal|gambrel|mansard/.test(c.roof);
  switch (c.type) {
    case "church": {
      const body = Math.min(0.5, h * 0.5), drumH = Math.max(0.12, h - body - 0.36);
      return [
        { part: "wall", x, y: GROUND, w, h: body, role: c.role, windows: 2, door: true },
        { part: "drum", x, y: GROUND - body, w: w * 0.4, h: drumH, role: c.role, windows: 2 },
        { part: "onion", x, y: GROUND - body - drumH, w: w * 0.56, h: 0.3, role: c.roofRole },
      ];
    }
    case "spire": {
      const body = Math.min(0.42, h * 0.4), towerH = Math.max(0.16, h * 0.32);
      return [
        { part: "wall", x: x - w * 0.12, y: GROUND, w: w * 0.76, h: body, role: c.role, windows: 2 },
        { part: "roof", x: x - w * 0.12, y: GROUND - body, w: w * 0.8, h: 0.14, role: "slate" },
        { part: "tower", x: x + w * 0.3, y: GROUND, w: w * 0.3, h: body + towerH, role: c.role, windows: 1 },
        { part: "spire", x: x + w * 0.3, y: GROUND - body - towerH, w: w * 0.34, h: Math.max(0.2, h - body - towerH), role: c.roofRole, finial: "cross" },
      ];
    }
    case "domed": {
      const body = Math.max(0.2, h * 0.6);
      return [
        { part: "wall", x, y: GROUND, w, h: body, role: c.role, windows: 3 },
        { part: "dome", x, y: GROUND - body, w: w * 0.7, h: Math.max(0.12, h - body), role: c.roofRole, lantern: c.roofRole },
      ];
    }
    case "tower":
      return [
        { part: "tower", x, y: GROUND, w, h: h * 0.78, role: c.role, windows: 2 },
        { part: "spire", x, y: top + h * 0.22, w: w * 1.2, h: h * 0.22, role: c.roofRole },
      ];
    case "block":
      return [{ part: "block", x, y: GROUND, w, h, role: c.role, floors: Math.max(4, Math.min(10, Math.round(c.height / 3.2))), depth: 0.08 }];
    case "industrial":
      return [
        { part: "tower", x: x + w * 0.32, y: GROUND, w: 0.07, h: Math.max(h * 1.8, 0.5), role: "brick", windows: 0 },
        { part: "wall", x, y: GROUND, w, h, role: c.role, windows: 3, arched: false },
      ];
    default: {
      const out = [{ part: "wall", x, y: GROUND, w, h, role: c.role, windows: c.type === "midrise" ? 3 : 2, rows: Math.max(1, Math.min(4, Math.round(h / 0.22))), arched: false }];
      if (pitched || c.type === "house") out.push({ part: "roof", x, y: top, w: w + 0.06, h: Math.min(0.24, w * 0.5), ridge: c.roof === "pyramidal" ? 0 : w * 0.3, role: c.roofRole });
      return out;
    }
  }
}

/**
 * The skyline for a city hex: up to `max` of the most notable buildings, in at most `maxParts` kit parts (churches and domes first, then the tallest), the
 * tallest in the middle and the rest alternating outwards, scaled to fit the tile. Deterministic for the same input.
 */
export function skylineFromBuildings(buildings, { max = 7, maxParts = 12 } = {}) {
  const ranked = [];
  let parts = 0;
  for (const it of (buildings || []).map((t, i) => ({ c: buildingClass(t), i }))
    .sort((a, b) => NOTABLE[b.c.type] - NOTABLE[a.c.type] || b.c.height - a.c.height || a.i - b.i)) {
    const n = partsFor(it.c, 0, 0.3).length;
    if (ranked.length >= max) break;
    if (parts + n > maxParts) continue;
    ranked.push(it);
    parts += n;
  }
  if (!ranked.length) return [];
  // the tallest in the middle, the rest alternating right and left
  const byHeight = [...ranked].sort((a, b) => b.c.height - a.c.height || a.i - b.i);
  const row = [];
  byHeight.forEach((it, k) => (k % 2 ? row.unshift(it) : row.push(it)));
  const gap = 0.04;
  const total = row.reduce((s, it) => s + WIDTH[it.c.type] + gap, -gap);
  const k = Math.min(1, 1.9 / total);
  let x = -(total * k) / 2;
  const slots = row.map((it) => {
    const w = WIDTH[it.c.type] * k, cx = x + w / 2;
    x += w + gap * k;
    return { it, cx: +cx.toFixed(3), w: +w.toFixed(3) };
  });
  // paint the tallest last, so it stands in front of its neighbours' eaves
  return slots.sort((a, b) => a.it.c.height - b.it.c.height || a.it.i - b.it.i).flatMap(({ it, cx, w }) => partsFor(it.c, cx, w));
}
