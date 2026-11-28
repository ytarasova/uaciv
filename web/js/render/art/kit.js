// The art kit: wonder motifs, city skylines and small icons built from parametric parts, so every new piece of art
// is a list of data in the map's style instead of a hand-written painter. All original art drawn in code.
//
// Units. Motifs are drawn in plinth units, like the hand-painted motifs in render/art/sites.js: the ground (the top of
// the wonder plinth) is at y ≈ 0.36, the top of the sprite box at y = -1.45, x runs from -1.2 to 1.2 (BOX).
// Icons use a 24 × 24 box (render/art/kit-icons.js).
//
// A part is a function of its parameters that returns shapes. The kit, not the part, applies the look of the map:
//   colour   every fill and line names a palette role ("stone", "gold-dark"), never a colour (PALETTE, color())
//   shadow   "box" shapes get a shaded right side and a lit left edge (light from the upper left, as in city.js);
//            "round" ones a crescent of shadow on the right and a soft highlight on the upper left
//   ink      every filled shape gets the dark outline, a constant width in device pixels at every zoom
//
// Shapes: {d, fill?: role, stroke?: role, w?: line width in device px, min?: least line width in units,
//          shade?: "box" | "round", ink?: outline weight (default 1 for fills, 0 = none), clip?: true (clip to the
//          plinth's top, for water and ground), evenodd?: true, wu?: line width in units (icons)}. `d` is a list of ops or an SVG path string with
//          absolute or relative M L H V C Q Z: ops are ["M", x, y], ["L", x, y], ["Q", cx, cy, x, y],
//          ["C", c1x, c1y, c2x, c2y, x, y], ["A", cx, cy, r, a0, a1, ccw?], ["E", cx, cy, rx, ry, a0, a1, ccw?],
//          ["R", x, y, w, h], ["Z"].
//
// A motif spec is JSON: {label, kind, ref: {file, license, page}, parts: [{part: "onion", x, y, w, h, role, min?}]}.
// A part's `min` ("mid" | "near" | "close") leaves it out of the sprite when the motif is drawn smaller than that;
// parts also drop their own fine detail (windows, courses, ripples) at small sizes.
//
//   PALETTE, color(role) → css colour | null            the roles; a role may end in -light, -dim, -dark or -deep
//   PARTS                                              name → {label, defaults, shapes(params, tier)}
//   TIERS, tierForUpx(upx), PART_BUDGET                  zoom tiers by device px per unit, parts allowed per tier
//   partShapes(part, tier) → shapes                      one part's shapes with its defaults filled in
//   paintShapes(g, upx, shapes, {inkMin}), paintParts(g, upx, parts, {tier})
//   motifFromParts(spec) → (g, upx) => void              a painter for a spec (or a bare list of parts)
//   registerMotifs(lib), motifSpec(id), motifIds(), loadMotifLibrary()   the shared library, web/data/motifs.json
//   drawParts(ctx, key, parts, x, y, size)              stamp a list of parts as a cached sprite (city skylines)
//   lintMotif(spec) → [problem strings]                  unknown parts or roles, shapes outside BOX, over budget
//   bounds(d), toSvgPath(d), parsePath(str), place(d, x0, y0, sx, sy)
//   rect, poly, line, circ, ell, archOpen (→ ops), fill(d, role, o), lines(d, role, w, o) (→ shapes)   for kit-icons.js
import { bucketPx, deviceScale, getSprite, drawSprite } from "./sprites.js";

const TAU = Math.PI * 2;
const PI = Math.PI;

// --- palette ------------------------------------------------------------------------------------------------------

/** Colour roles, from the colours the map's hand-painted art already uses. */
export const PALETTE = Object.freeze({
  stone: "#e4d8c0", wall: "#f3eee2", marble: "#ece4d0", plaster: "#e8b96a", azure: "#86bccb", sand: "#d8c08a",
  roof: "#a8442e", gold: "#e3b23c", copper: "#5f9a72", brick: "#b5523a", red: "#b8433a", wood: "#8a5a34",
  shingle: "#4a3626", slate: "#4c5866", iron: "#5a5e66", bronze: "#8a6a2e", rust: "#9a4a2c", amber: "#e08a1e",
  foliage: "#4f7a3a", pine: "#2f5a32", grass: "#a8b46a", straw: "#e0c36a", earth: "#a8865a", rock: "#8a8478",
  water: "#4f9ccc", snow: "#f4f6fa", dark: "#3e3a36", window: "#4a5a6a", blue: "#2f68b0", hide: "#9a6434",
  pink: "#e8a39a", beet: "#8a2a4a", lime: "#a6c83a",
});
const VARIANT = { light: 0.32, dim: -0.12, dark: -0.28, deep: -0.5 };
/** The dark outline, and the kit's own shadow and light washes (the only colours not named by a role). */
export const INK = "rgba(28,20,10,.92)";
export const SHADOW = "rgba(30,16,4,.2)";
export const LIGHT = "rgba(255,248,222,.34)";

function shadeHex(hex, amt) {
  const n = parseInt(hex.slice(1), 16);
  const ch = (v) => Math.round(amt < 0 ? v * (1 + amt) : v + (255 - v) * amt);
  return `#${((1 << 24) | (ch(n >> 16) << 16) | (ch((n >> 8) & 255) << 8) | ch(n & 255)).toString(16).slice(1)}`;
}
const colorCache = new Map();
/** A role ("gold", "stone-dark") → css colour, or null for anything that is not a role. */
export function color(role) {
  if (colorCache.has(role)) return colorCache.get(role);
  const m = /^([a-z]+)(?:-(light|dim|dark|deep))?$/.exec(role || "");
  const c = m && PALETTE[m[1]] ? (m[2] ? shadeHex(PALETTE[m[1]], VARIANT[m[2]]) : PALETTE[m[1]]) : null;
  colorCache.set(role, c);
  return c;
}

// --- zoom tiers ---------------------------------------------------------------------------------------------------

export const TIERS = ["far", "mid", "near", "close"];
/** Device px per art unit → tier index (a wonder 15 css px wide at dpr 1 is far; 88 px at dpr 2 is close). */
export const tierForUpx = (upx) => (upx < 11 ? 0 : upx < 20 ? 1 : upx < 34 ? 2 : 3);
/** Parts a motif may draw at each tier: small sprites stay simple. */
export const PART_BUDGET = [12, 18, 24, 32];
const minTier = (p) => Math.max(0, TIERS.indexOf(p.min || "far"));

// --- paths --------------------------------------------------------------------------------------------------------

const parsed = new Map();
/** SVG path subset (M L H V C Q Z, absolute and relative) → ops. */
export function parsePath(str) {
  let ops = parsed.get(str);
  if (ops) return ops;
  ops = [];
  const tok = str.match(/[MmLlHhVvCcQqZz]|-?(?:\d+\.?\d*|\.\d+)(?:e[-+]?\d+)?/g) || [];
  let k = 0, cmd = "", x = 0, y = 0, sx = 0, sy = 0;
  const num = () => +tok[k++];
  while (k < tok.length) {
    if (/[a-z]/i.test(tok[k])) cmd = tok[k++];
    const rel = cmd === cmd.toLowerCase();
    const C = cmd.toUpperCase();
    const ox = rel ? x : 0, oy = rel ? y : 0;
    if (C === "Z") { ops.push(["Z"]); x = sx; y = sy; continue; }
    if (C === "M") { x = ox + num(); y = oy + num(); sx = x; sy = y; ops.push(["M", x, y]); cmd = rel ? "l" : "L"; }
    else if (C === "L") { x = ox + num(); y = oy + num(); ops.push(["L", x, y]); }
    else if (C === "H") { x = (rel ? x : 0) + num(); ops.push(["L", x, y]); }
    else if (C === "V") { y = (rel ? y : 0) + num(); ops.push(["L", x, y]); }
    else if (C === "Q") { const a = [ox + num(), oy + num(), ox + num(), oy + num()]; ops.push(["Q", ...a]); x = a[2]; y = a[3]; }
    else if (C === "C") { const a = [ox + num(), oy + num(), ox + num(), oy + num(), ox + num(), oy + num()]; ops.push(["C", ...a]); x = a[4]; y = a[5]; }
    else throw new Error(`kit: unsupported path command ${cmd}`);
  }
  parsed.set(str, ops);
  return ops;
}
const opsOf = (d) => (typeof d === "string" ? parsePath(d) : d);

/** Move and scale ops: x' = x0 + x·sx, y' = y0 + y·sy (sx < 0 mirrors). */
export function place(d, x0, y0, sx, sy = Math.abs(sx)) {
  const flip = sx < 0;
  return opsOf(d).map((o) => {
    const [c, ...a] = o;
    if (c === "Z") return o;
    if (c === "R") return ["R", x0 + (flip ? -a[0] - a[2] : a[0]) * Math.abs(sx), y0 + a[1] * sy, a[2] * Math.abs(sx), a[3] * sy];
    if (c === "A") return ["A", x0 + a[0] * sx, y0 + a[1] * sy, a[2] * Math.abs(sx), ...(flip ? [PI - a[3], PI - a[4], !a[5]] : a.slice(3))];
    if (c === "E") return ["E", x0 + a[0] * sx, y0 + a[1] * sy, a[2] * Math.abs(sx), a[3] * sy, ...(flip ? [PI - a[4], PI - a[5], !a[6]] : a.slice(4))];
    return [c, ...a.map((v, i) => (i % 2 ? y0 + v * sy : x0 + v * sx))];
  });
}

function trace(g, d) {
  for (const o of opsOf(d)) {
    switch (o[0]) {
      case "M": g.moveTo(o[1], o[2]); break;
      case "L": g.lineTo(o[1], o[2]); break;
      case "Q": g.quadraticCurveTo(o[1], o[2], o[3], o[4]); break;
      case "C": g.bezierCurveTo(o[1], o[2], o[3], o[4], o[5], o[6]); break;
      case "A": g.arc(o[1], o[2], o[3], o[4], o[5], !!o[6]); break;
      case "E": g.ellipse(o[1], o[2], o[3], o[4], 0, o[5], o[6], !!o[7]); break;
      case "R": g.rect(o[1], o[2], o[3], o[4]); break;
      case "Z": g.closePath(); break;
    }
  }
}

/** [x0, y0, x1, y1] around every point and control point (a safe outer box). */
export function bounds(d) {
  const b = [Infinity, Infinity, -Infinity, -Infinity];
  const add = (x, y) => { b[0] = Math.min(b[0], x); b[1] = Math.min(b[1], y); b[2] = Math.max(b[2], x); b[3] = Math.max(b[3], y); };
  for (const o of opsOf(d)) {
    const c = o[0];
    if (c === "A") { add(o[1] - o[3], o[2] - o[3]); add(o[1] + o[3], o[2] + o[3]); }
    else if (c === "E") { add(o[1] - o[3], o[2] - o[4]); add(o[1] + o[3], o[2] + o[4]); }
    else if (c === "R") { add(o[1], o[2]); add(o[1] + o[3], o[2] + o[4]); }
    else for (let k = 1; k < o.length; k += 2) add(o[k], o[k + 1]);
  }
  return b;
}

const n2 = (v) => +v.toFixed(3);
/** Ops → an SVG path string (canvas arcs become SVG arcs). */
export function toSvgPath(d) {
  const out = [];
  for (const o of opsOf(d)) {
    const c = o[0];
    if (c === "Z") out.push("Z");
    else if (c === "R") out.push(`M${n2(o[1])} ${n2(o[2])}h${n2(o[3])}v${n2(o[4])}h${n2(-o[3])}Z`);
    else if (c === "A" || c === "E") {
      const [cx, cy, rx, ry, a0, a1, ccw] = c === "A" ? [o[1], o[2], o[3], o[3], o[4], o[5], o[6]] : o.slice(1);
      const pt = (a) => `${n2(cx + rx * Math.cos(a))} ${n2(cy + ry * Math.sin(a))}`;
      let sweep = ccw ? a0 - a1 : a1 - a0;
      sweep = ((sweep % TAU) + TAU) % TAU || (Math.abs(a1 - a0) > 1e-9 ? TAU : 0);
      const dir = ccw ? -1 : 1;
      out.push(`L${pt(a0)}`);
      if (sweep >= TAU - 1e-6) {
        out.push(`A${n2(rx)} ${n2(ry)} 0 1 ${ccw ? 0 : 1} ${pt(a0 + dir * PI)}`, `A${n2(rx)} ${n2(ry)} 0 1 ${ccw ? 0 : 1} ${pt(a0)}`);
      } else out.push(`A${n2(rx)} ${n2(ry)} 0 ${sweep > PI ? 1 : 0} ${ccw ? 0 : 1} ${pt(a0 + dir * sweep)}`);
    } else out.push(c + o.slice(1).map(n2).join(" "));
  }
  // an SVG path must start with a move
  return out.join("").replace(/^L/, "M");
}

// --- painting -----------------------------------------------------------------------------------------------------

const PLINTH_TOP = [0, 0.36, 0.96, 0.33];

function shadeShape(g, d, mode) {
  const [x0, y0, x1, y1] = bounds(d);
  const w = x1 - x0, h = y1 - y0;
  g.save();
  g.clip();
  if (mode === "round") {
    g.fillStyle = SHADOW;
    g.beginPath(); g.ellipse(x0 + w * 1.04, y0 + h * 0.6, w * 0.5, h * 0.8, 0, 0, TAU); g.fill();
    g.fillStyle = LIGHT;
    g.beginPath(); g.ellipse(x0 + w * 0.32, y0 + h * 0.42, w * 0.09, h * 0.2, -0.3, 0, TAU); g.fill();
  } else {
    g.fillStyle = SHADOW;
    g.fillRect(x0 + w * 0.7, y0 - 0.01, w * 0.31, h + 0.02);
    g.fillStyle = LIGHT;
    g.fillRect(x0 - 0.01, y0 - 0.01, Math.min(w * 0.12, 0.06) + 0.01, h + 0.02);
  }
  g.restore();
}

/** Paint shapes; `inkMin` is the least outline width in units (icons keep a readable outline when tiny). */
export function paintShapes(g, upx, shapes, { inkMin = 0 } = {}) {
  for (const sh of shapes) {
    if (sh.clip) {
      g.save();
      g.beginPath(); g.ellipse(...PLINTH_TOP, 0, 0, TAU); g.clip();
    }
    if (sh.fill) {
      g.beginPath(); trace(g, sh.d);
      g.fillStyle = color(sh.fill) || "#f0f";
      g.fill(sh.evenodd ? "evenodd" : "nonzero");
      if (sh.shade) shadeShape(g, sh.d, sh.shade);
    }
    if (sh.stroke) {
      g.beginPath(); trace(g, sh.d);
      g.strokeStyle = color(sh.stroke) || "#f0f";
      g.lineWidth = sh.wu ?? Math.max((sh.w ?? 1) / upx, sh.min ?? 0);
      g.stroke();
    }
    const ink = sh.ink ?? (sh.fill ? 1 : 0);
    if (ink > 0) {
      g.beginPath(); trace(g, sh.d);
      g.strokeStyle = INK;
      g.lineWidth = Math.max((1.1 * ink) / upx, inkMin * ink);
      g.stroke();
    }
    if (sh.clip) g.restore();
  }
}

// --- shape helpers ------------------------------------------------------------------------------------------------

const M = (x, y) => ["M", x, y];
const L = (x, y) => ["L", x, y];
const Z = ["Z"];
const rect = (x, y, w, h) => [["R", x, y, w, h]];
const poly = (...xy) => [...xy.flatMap((v, k) => (k % 2 ? [] : [[k ? "L" : "M", v, xy[k + 1]]])), Z];
const line = (...xy) => xy.flatMap((v, k) => (k % 2 ? [] : [[k ? "L" : "M", v, xy[k + 1]]]));
const circ = (cx, cy, r) => [M(cx + r, cy), ["A", cx, cy, r, 0, TAU], Z];
const ell = (cx, cy, rx, ry) => [M(cx + rx, cy), ["E", cx, cy, rx, ry, 0, TAU], Z];
/** An arch-topped opening standing on yb: w wide, h tall. */
const archOpen = (cx, yb, w, h) => [M(cx - w / 2, yb), L(cx - w / 2, yb - h + w / 2), ["A", cx, yb - h + w / 2, w / 2, PI, TAU], L(cx + w / 2, yb), Z];
const fill = (d, role, o = {}) => ({ d, fill: role, ...o });
const lines = (d, role, w = 1, o = {}) => ({ d, stroke: role, w, ...o });
const dark = (role, v = "dark") => `${role.replace(/-(light|dim|dark|deep)$/, "")}-${v}`;
/** A crenellated top from (xl, top) to (xr, top): n merlons mh tall. Appends to d. */
function teeth(d, xl, xr, top, mh, n) {
  const u = (xr - xl) / (2 * n - 1);
  for (let i = 0; i < 2 * n - 1; i++) {
    const x0 = xl + i * u;
    if (i % 2 === 0) d.push(L(x0, top - mh), L(x0 + u, top - mh), L(x0 + u, top));
    else d.push(L(x0 + u, top));
  }
}
export { rect, poly, line, circ, ell, fill, lines, archOpen };

// a small deterministic jitter so rows of reeds or tufts do not look ruled
const jit = (i, k = 1) => (((Math.sin(i * 12.9898 + k * 78.233) * 43758.5453) % 1) + 1) % 1;

// --- parts --------------------------------------------------------------------------------------------------------

function finial({ x, y, h, role, style }) {
  const k = h / 0.16;
  if (style === "ball") return [lines(line(x, y, x, y - h * 0.6), role, 1.1, { min: 0.03 }), fill(circ(x, y - h * 0.75, 0.035 * k), role, { ink: 0.6 })];
  if (style === "crescent") {
    const r = 0.06 * k, cy = y - h * 0.7;
    return [lines(line(x, y, x, y - h * 0.45), role, 1.1, { min: 0.03 }),
      fill([M(x + r * Math.cos(0.15 * PI), cy + r * Math.sin(0.15 * PI)), ["A", x, cy, r, 0.15 * PI, 0.85 * PI], ["A", x, cy - r * 0.45, r * 0.85, 0.82 * PI, 0.18 * PI, true], Z], role, { ink: 0.5 })];
  }
  return [lines([M(x, y), L(x, y - h), M(x - 0.05 * k, y - h * 0.69), L(x + 0.05 * k, y - h * 0.69)], role, 1.1, { min: 0.035 })];
}

function onionShapes({ x, y, w, h, role, cross }) {
  const d = [M(x - w * 0.42, y), ["C", x - w * 0.78, y - h * 0.42, x - w * 0.2, y - h * 0.66, x, y - h], ["C", x + w * 0.2, y - h * 0.66, x + w * 0.78, y - h * 0.42, x + w * 0.42, y], Z];
  return [fill(d, role, { shade: "round", ink: 0.9 }), ...(cross ? finial({ x, y: y - h, h: Math.min(0.16, h * 0.55), role: "gold-dark", style: "cross" }) : [])];
}

function towerBody({ x, y, w, h, shape, crenels }) {
  const xl = x - w / 2, xr = x + w / 2, top = y - h;
  const d = [M(xl, top)];
  if (crenels) teeth(d, xl, xr, top, Math.min(0.08, w * 0.25), Math.max(2, Math.round(w / 0.09)));
  else d.push(L(xr, top));
  if (shape === "round") d.push(L(xr, y), ["E", x, y, w / 2, w * 0.12, 0, PI], Z);
  else d.push(L(xr, y), L(xl, y), Z);
  return d;
}

function slits(x, y, w, h, n, tier, role = "dark") {
  if (tier < 2 || !n) return [];
  const out = [];
  for (let k = 0; k < n; k++) {
    const cy = y - h + (h * (k + 1)) / (n + 1);
    out.push(fill(archOpen(x, cy + 0.06, Math.min(0.07, w * 0.22), 0.13), role, { ink: 0 }));
  }
  return out;
}

const pineD = (x, y, h) => poly(x, y - h, x + h * 0.32, y - h * 0.35, x + h * 0.18, y - h * 0.35, x + h * 0.38, y, x - h * 0.38, y, x - h * 0.18, y - h * 0.35, x - h * 0.32, y - h * 0.35);

// A standing figure in units of its height (feet at 0, the top of a raised hand at -1).
const FIGURE = {
  robe: poly(-0.2, 0, -0.13, -0.6, -0.03, -0.72, 0.07, -0.72, 0.15, -0.58, 0.2, 0),
  head: circ(0.02, -0.81, 0.09),
  right: poly(0.06, -0.68, 0.13, -0.7, 0.24, -0.98, 0.17, -1.0),
  left: poly(-0.02, -0.68, -0.09, -0.7, -0.2, -0.98, -0.13, -1.0),
};
// A stocky wild horse facing right, in units of its size (hooves at 0, ears at -1.5).
const HORSE = {
  body: "M-.85-.95C-.6-1.08.3-1.05.45-.98L.75-1.45.9-1.5 1.2-1.2 1.15-1.1.95-1.15.62-.8.6-.55.55 0H.42V-.5H.3L.28 0H.16L.14-.52H-.45L-.5 0H-.62L-.66-.45-.74-.48-.72 0H-.84L-.9-.6C-.95-.75-.95-.9-.85-.95Z",
  tail: "M-.86-.92Q-1.05-.8-1-.4L-.92-.45Q-.95-.75-.84-.86Z",
  mane: "M.45-1 .72-1.47.8-1.43.56-.97Z",
  muzzle: "M1.2-1.2 1.15-1.1.98-1.14 1.04-1.3Z",
};

/** Every part: label, default parameters, and shapes(params, tier). y is always the part's base (its ground line). */
export const PARTS = {
  onion: { label: "Onion dome", defaults: { x: 0, y: -0.3, w: 0.3, h: 0.32, role: "gold", cross: true }, shapes: (p) => onionShapes(p) },
  drum: {
    label: "Drum", defaults: { x: 0, y: -0.3, w: 0.24, h: 0.3, role: "wall", windows: 2 },
    shapes: (p, t) => {
      const out = [fill(rect(p.x - p.w / 2, p.y - p.h, p.w, p.h), p.role, { shade: "box", ink: 0.8 })];
      if (t >= 2) for (let k = 0; k < p.windows; k++) {
        const cx = p.x - p.w / 2 + (p.w * (k + 0.5)) / p.windows;
        out.push(fill(rect(cx - p.w * 0.07, p.y - p.h * 0.78, p.w * 0.14, p.h * 0.42), "window", { ink: 0 }));
      }
      return out;
    },
  },
  cupola: {
    label: "Baroque cupola", defaults: { x: 0, y: -0.3, w: 0.4, h: 0.5, role: "copper", lantern: "wall", cap: "gold" },
    shapes: ({ x, y, w, h, role, lantern, cap }) => [
      fill([M(x - w / 2, y), ["C", x - w / 2, y - h * 0.5, x - w * 0.14, y - h * 0.42, x - w * 0.12, y - h * 0.66], L(x + w * 0.12, y - h * 0.66),
        ["C", x + w * 0.14, y - h * 0.42, x + w / 2, y - h * 0.5, x + w / 2, y], Z], role, { shade: "round" }),
      fill(rect(x - w * 0.09, y - h * 0.84, w * 0.18, h * 0.18), lantern, { ink: 0.7 }),
      ...onionShapes({ x, y: y - h * 0.84, w: w * 0.26, h: h * 0.16, role: cap, cross: true }),
    ],
  },
  dome: {
    label: "Dome", defaults: { x: 0, y: -0.3, w: 0.6, h: 0.3, role: "copper", ribs: 0, slit: false, lantern: null },
    shapes: ({ x, y, w, h, role, ribs, slit, lantern }, t) => {
      const out = [fill([M(x - w / 2, y), ["E", x, y, w / 2, h, PI, TAU], Z], role, { shade: "round" })];
      if (t >= 2 && ribs) {
        const d = [];
        for (let k = 1; k <= ribs; k++) {
          const u = (k / (ribs + 1)) * 2 - 1;
          d.push(M(x + (u * w) / 2, y), ["Q", x + (u * w) / 2.6, y - h * 0.85, x, y - h]);
        }
        out.push(lines(d, dark(role), 0.8));
      }
      if (slit) out.push(fill(rect(x - w * 0.05, y - h * 0.96, w * 0.1, h * 0.8), "dark", { ink: 0 }));
      if (lantern) out.push(fill(rect(x - w * 0.06, y - h - 0.08, w * 0.12, 0.09), lantern, { ink: 0.7 }), ...finial({ x, y: y - h - 0.08, h: 0.1, role: "gold", style: "ball" }));
      return out;
    },
  },
  roof: {
    label: "Pitched roof", defaults: { x: 0, y: -0.3, w: 0.8, h: 0.3, role: "roof", ridge: 0 },
    shapes: ({ x, y, w, h, role, ridge }) => [fill(poly(x - w / 2, y, x - ridge / 2, y - h, x + ridge / 2, y - h, x + w / 2, y), role, { shade: "box" })],
  },
  tiers: {
    label: "Tiered shingle roof", defaults: { x: 0, y: -0.12, w: 0.56, tiers: 2, h: 0.2, role: "shingle", drum: "wood", top: true },
    shapes: ({ x, y, w, tiers, h, role, drum, top }) => {
      const out = [];
      let yy = y, half = w / 2;
      for (let t = 0; t < tiers; t++) {
        const next = half * 0.62;
        out.push(fill(poly(x - half, yy, x - next, yy - h, x + next, yy - h, x + half, yy), role, { shade: "box", ink: 0.9 }));
        yy -= h;
        if (t < tiers - 1) {
          out.push(fill(rect(x - next * 0.8, yy - 0.07, next * 1.6, 0.07), drum, { ink: 0.7 }));
          yy -= 0.07;
        }
        half = next;
      }
      if (top) out.push(...onionShapes({ x, y: yy, w: half * 2.2, h: 0.14, role, cross: true }));
      return out;
    },
  },
  tower: {
    label: "Tower", defaults: { x: 0, y: 0.36, w: 0.3, h: 0.8, role: "stone", shape: "square", crenels: false, windows: 1 },
    shapes: (p, t) => [fill(towerBody(p), p.role, { shade: "box" }), ...slits(p.x, p.y, p.w, p.h, p.windows, t)],
  },
  spire: {
    label: "Spire", defaults: { x: 0, y: -0.4, w: 0.3, h: 0.5, role: "slate", finial: null },
    shapes: ({ x, y, w, h, role, finial: f }) => [
      fill(poly(x - w / 2, y, x, y - h, x + w / 2, y), role, { shade: "box" }),
      ...(f ? finial({ x, y: y - h, h: 0.14, role: "gold-dark", style: f }) : []),
    ],
  },
  finial: { label: "Cross or finial", defaults: { x: 0, y: -0.8, h: 0.16, role: "gold-dark", style: "cross" }, shapes: (p) => finial(p) },
  wall: {
    label: "Wall with windows",
    defaults: { x: 0, y: 0.36, w: 1.2, h: 0.5, role: "wall", windows: 4, rows: 1, arched: true, door: false, doorRole: "wood-dark", cornice: null, courses: false, winRole: "window" },
    shapes: ({ x, y, w, h, role, windows, rows, arched, door, doorRole, cornice, courses, winRole }, t) => {
      const out = [fill(rect(x - w / 2, y - h, w, h), role, { shade: "box" })];
      if (courses && t >= 2) {
        const d = [];
        for (let yy = y - h + 0.08; yy < y - 0.02; yy += 0.08) d.push(M(x - w / 2, yy), L(x + w / 2, yy));
        out.push(lines(d, dark(role), 0.7));
      }
      if (cornice) out.push(fill(rect(x - w / 2 - 0.04, y - h - 0.06, w + 0.08, 0.07), cornice, { ink: 0.7 }));
      if (t >= 1 && windows) {
        const slots = windows + (door ? 1 : 0), sw = w / slots, mid = door ? Math.floor(slots / 2) : -1, hb = h / rows;
        for (let r = 0; r < rows; r++) for (let i = 0; i < slots; i++) {
          if (i === mid && r === rows - 1) continue;
          const cx = x - w / 2 + sw * (i + 0.5), ww = Math.min(sw * 0.38, 0.12), wh = Math.min(hb * 0.5, 0.24), yb = y - h + hb * (r + 1) - hb * 0.24;
          out.push(fill(arched && t >= 2 ? archOpen(cx, yb, ww, wh) : rect(cx - ww / 2, yb - wh, ww, wh), winRole, { ink: 0 }));
        }
      }
      if (door) out.push(fill(archOpen(x, y, Math.min(0.26, w * 0.18), Math.min(0.42, h * 0.62)), doorRole, { ink: 0.9 }));
      return out;
    },
  },
  colonnade: {
    label: "Colonnade", defaults: { x: 0, y: 0.36, w: 1.0, h: 0.5, n: 6, role: "stone", back: null, caps: null },
    shapes: ({ x, y, w, h, n, role, back, caps }, t) => {
      const out = [];
      if (back) out.push(fill(rect(x - w / 2, y - h, w, h), back, { ink: 0.8 }));
      const cw = Math.max(0.045, w / (n * 2.6));
      for (let i = 0; i < n; i++) {
        const cx = x - w / 2 + cw + (i * (w - 2 * cw)) / (n - 1);
        out.push(fill(rect(cx - cw / 2, y - h + 0.07, cw, h - 0.12), t >= 2 ? role : dark(role, "light"), { ink: t >= 2 ? 0.6 : 0 }));
        if (caps && t >= 2) out.push(fill(rect(cx - cw * 0.8, y - h + 0.07, cw * 1.6, 0.035), caps, { ink: 0 }));
      }
      out.push(fill(rect(x - w / 2 - 0.03, y - 0.05, w + 0.06, 0.05), role, { ink: 0.7 }));
      out.push(fill(rect(x - w / 2 - 0.02, y - h, w + 0.04, 0.08), role, { ink: 0.8 }));
      return out;
    },
  },
  pediment: {
    label: "Pediment", defaults: { x: 0, y: -0.2, w: 0.8, h: 0.22, role: "stone" },
    shapes: ({ x, y, w, h, role }, t) => [
      fill(poly(x - w / 2, y, x, y - h, x + w / 2, y), role, { shade: "box" }),
      ...(t >= 2 ? [lines(poly(x - w * 0.36, y - 0.025, x, y - h + 0.05, x + w * 0.36, y - 0.025), dark(role), 0.7)] : []),
    ],
  },
  arch: {
    label: "Arch or gate", defaults: { x: 0, y: 0.36, w: 0.5, h: 0.6, role: "stone", open: 0.5, openRole: "dark", crenels: false },
    shapes: ({ x, y, w, h, role, open, openRole, crenels }) => {
      const body = towerBody({ x, y, w, h, shape: "square", crenels });
      const hole = archOpen(x, y, w * open, h * 0.68);
      return openRole ? [fill(body, role, { shade: "box" }), fill(hole, openRole, { ink: 0.8 })] : [fill([...body, ...hole], role, { shade: "box", evenodd: true })];
    },
  },
  battlement: {
    label: "Castle wall", defaults: { x: 0, y: 0.36, w: 1.4, h: 0.36, role: "stone", merlons: 0, slits: true },
    shapes: ({ x, y, w, h, role, merlons, slits: sl }, t) => {
      const xl = x - w / 2, xr = x + w / 2, top = y - h + 0.07;
      const d = [M(xl, y), L(xl, top)];
      teeth(d, xl, xr, top, 0.07, merlons || Math.max(3, Math.round(w / 0.13)));
      d.push(L(xr, y), Z);
      const out = [fill(d, role, { shade: "box" })];
      if (t >= 3) {
        const c = [];
        for (let yy = top + 0.08; yy < y - 0.03; yy += 0.08) c.push(M(xl, yy), L(xr, yy));
        out.push(lines(c, dark(role, "dim"), 0.6));
      }
      if (sl && t >= 2) for (let k = 1; k < Math.round(w / 0.3); k++) out.push(fill(rect(xl + k * 0.3 - 0.015, top + (y - top) * 0.3, 0.03, 0.1), "dark", { ink: 0 }));
      return out;
    },
  },
  keep: {
    label: "Keep", defaults: { x: 0, y: 0.36, w: 0.5, h: 0.8, role: "stone", roof: null, roofH: 0.3, windows: 2 },
    shapes: (p, t) => [
      fill(towerBody({ ...p, shape: "square", crenels: !p.roof }), p.role, { shade: "box" }),
      fill(rect(p.x - p.w / 2 - 0.03, p.y - p.h + (p.roof ? 0 : 0.06), p.w + 0.06, 0.05), dark(p.role, "dim"), { ink: 0.7 }),
      ...slits(p.x, p.y, p.w, p.h, p.windows, t),
      ...(p.roof ? [fill(poly(p.x - p.w / 2 - 0.04, p.y - p.h, p.x, p.y - p.h - p.roofH, p.x + p.w / 2 + 0.04, p.y - p.h), p.roof, { shade: "box" })] : []),
    ],
  },
  ruin: {
    label: "Column or broken column", defaults: { x: 0, y: 0.08, w: 0.11, h: 0.6, role: "marble", broken: false, lying: false },
    shapes: ({ x, y, w, h, role, broken, lying }, t) => {
      if (lying) return [fill(rect(x - h / 2, y - w, h, w), dark(role, "dim"), { ink: 0.7 })];
      const top = y - h;
      const d = broken ? poly(x - w / 2, y, x - w / 2, top + 0.03, x - w * 0.1, top + 0.07, x + w * 0.15, top - 0.02, x + w / 2, top + 0.05, x + w / 2, y) : rect(x - w / 2, top, w, h);
      return [fill(d, role, { ink: 0.8 }), ...(t >= 2 ? [lines([M(x - w * 0.2, top + 0.08), L(x - w * 0.2, y - 0.02), M(x + w * 0.2, top + 0.08), L(x + w * 0.2, y - 0.02)], dark(role), 0.7)] : [])];
    },
  },
  figure: {
    label: "Statue", defaults: { x: 0, y: 0, h: 0.6, role: "copper", pose: "raised" },
    shapes: ({ x, y, h, role, pose }) => {
      const f = (d) => place(d, x, y, h);
      const out = [fill(f(FIGURE.robe), role, { shade: "box" })];
      if (pose === "raised" || pose === "both") out.push(fill(f(FIGURE.right), role, { ink: 0.8 }));
      if (pose === "both") {
        out.push(fill(f(FIGURE.left), role, { ink: 0.8 }));
        out.push(lines(f([M(-0.2, -1.0), ["Q", 0.02, -1.14, 0.24, -0.98]]), dark(role), 1.4, { min: 0.02 }));
      }
      out.push(fill(f(FIGURE.head), role, { ink: 0.8 }));
      return out;
    },
  },
  obelisk: {
    label: "Obelisk", defaults: { x: 0, y: 0.36, w: 0.28, h: 1.4, role: "stone" },
    shapes: ({ x, y, w, h, role }) => [fill(poly(x - w / 2, y, x - w * 0.32, y - h + w * 0.5, x, y - h, x + w * 0.32, y - h + w * 0.5, x + w / 2, y), role, { shade: "box" })],
  },
  bell: {
    label: "Bell", defaults: { x: 0, y: 0, w: 0.16, h: 0.22, role: "bronze" },
    shapes: ({ x, y, w, h, role }) => [fill([M(x - w / 2, y), ["Q", x - w / 2, y - h * 0.9, x, y - h], ["Q", x + w / 2, y - h * 0.9, x + w / 2, y], Z], role, { shade: "round", ink: 0.8 })],
  },
  tree: {
    label: "Tree", defaults: { x: 0, y: 0.36, h: 0.5, kind: "round", role: null },
    shapes: ({ x, y, h, kind, role }, t) => {
      if (kind === "pine") return [fill(pineD(x, y, h), role || "pine", { ink: 0.8 })];
      if (kind === "poplar") return [fill(rect(x - 0.015, y - h * 0.2, 0.03, h * 0.2), "wood", { ink: 0 }), fill(ell(x, y - h * 0.58, h * 0.13, h * 0.42), role || "foliage-dark", { shade: "round", ink: 0.8 })];
      if (kind === "willow") {
        const out = [fill(rect(x - 0.025, y - h * 0.5, 0.05, h * 0.5), "wood", { ink: 0.6 }),
          fill([M(x - h * 0.5, y - h * 0.12), ["C", x - h * 0.56, y - h * 1.12, x + h * 0.56, y - h * 1.12, x + h * 0.5, y - h * 0.12], L(x + h * 0.3, y - h * 0.3), L(x + h * 0.12, y - h * 0.1), L(x - h * 0.1, y - h * 0.3), L(x - h * 0.3, y - h * 0.08), Z], role || "foliage-light", { shade: "round", ink: 0.8 })];
        if (t >= 2) out.push(lines([M(x - h * 0.3, y - h * 0.7), ["Q", x - h * 0.36, y - h * 0.4, x - h * 0.3, y - h * 0.2], M(x + h * 0.25, y - h * 0.72), ["Q", x + h * 0.3, y - h * 0.45, x + h * 0.26, y - h * 0.28]], dark(role || "foliage"), 0.8));
        return out;
      }
      const r = h / 1.9;
      return [fill(rect(x - r * 0.12, y - r * 0.9, r * 0.24, r * 0.9), "wood", { ink: 0 }), fill(circ(x, y - r * 1.2, r * 0.7), role || "foliage", { shade: "round", ink: 0.8 })];
    },
  },
  hill: {
    label: "Hill or kurgan", defaults: { x: 0, y: 0.36, w: 1.6, h: 0.4, role: "grass" },
    shapes: ({ x, y, w, h, role }) => [fill([M(x - w / 2, y), ["C", x - w * 0.25, y - h * 1.33, x + w * 0.25, y - h * 1.33, x + w / 2, y], Z], role, { shade: "round" })],
  },
  rocks: {
    label: "Rocks, cliff or peak", defaults: { x: 0, y: 0.36, w: 1.0, h: 0.6, role: "rock", kind: "cliff", caves: 0 },
    shapes: ({ x, y, w, h, role, kind, caves }, t) => {
      const xl = x - w / 2, xr = x + w / 2;
      if (kind === "boulders") return [
        fill(ell(x - w * 0.24, y - h * 0.36, w * 0.27, h * 0.38), role, { shade: "round" }),
        fill(ell(x + w * 0.22, y - h * 0.3, w * 0.28, h * 0.32), role, { shade: "round" }),
        fill(ell(x - 0.02 * w, y - h * 0.56, w * 0.22, h * 0.44), role, { shade: "round" }),
      ];
      if (kind === "peak") return [fill(poly(xl, y, x - w * 0.12, y - h * 0.96, x - w * 0.04, y - h, x + w * 0.06, y - h, x + w * 0.16, y - h * 0.9, xr, y), role, { shade: "box" })];
      const out = [fill(poly(xl, y, xl + 0.04 * w, y - h * 0.8, xl + 0.15 * w, y - h, xl + 0.45 * w, y - h * 0.94, xl + 0.7 * w, y - h, xr - 0.06 * w, y - h * 0.86, xr, y - h * 0.4, xr, y), role, { shade: "box" })];
      if (t >= 2) out.push(lines([M(xl + 0.03 * w, y - h * 0.38), L(x - w * 0.1, y - h * 0.42), L(x + w * 0.2, y - h * 0.36), L(xr, y - h * 0.4), M(xl + 0.05 * w, y - h * 0.66), L(x, y - h * 0.7), L(xr - 0.05 * w, y - h * 0.64)], dark(role), 0.7));
      for (let k = 0; k < caves; k++) {
        const row = k % 2, col = Math.floor(k / 2), cols = Math.ceil(caves / 2);
        const cx = xl + w * (0.18 + (0.64 * (col + 0.5 * row)) / Math.max(1, cols)), cy = y - h * (0.18 + row * 0.38);
        out.push(fill(archOpen(cx, cy, Math.min(0.1, w * 0.08), Math.min(0.13, h * 0.2)), "dark", { ink: 0.5 }));
      }
      return out;
    },
  },
  water: {
    label: "Water", defaults: { y: 0.2, role: "water", x0: -1, x1: 1 },
    shapes: ({ y, role, x0, x1 }, t) => {
      const out = [fill(rect(x0, y, x1 - x0, 1), role, { ink: 0, clip: true })];
      if (t >= 1) {
        const d = [];
        for (const [x, dy] of [[-0.6, 0.14], [0.1, 0.24], [0.5, 0.12], [-0.25, 0.32]]) {
          if (x < x0 + 0.1 || x > x1 - 0.1) continue;
          d.push(M(x - 0.14, y + dy), ["Q", x - 0.07, y + dy - 0.05, x, y + dy], ["Q", x + 0.07, y + dy + 0.05, x + 0.14, y + dy]);
        }
        out.push(lines(d, dark(role, "light"), 0.9, { clip: true }));
      }
      return out;
    },
  },
  grass: {
    label: "Steppe grass", defaults: { y: 0.1, role: "grass", x0: -1, x1: 1, tufts: 7 },
    shapes: ({ y, role, x0, x1, tufts }, t) => {
      const out = [fill(rect(x0, y, x1 - x0, 1), role, { ink: 0, clip: true })];
      if (t >= 1) {
        const d = [];
        for (let i = 0; i < tufts; i++) {
          const tx = x0 + 0.1 + (x1 - x0 - 0.2) * ((i + 0.5 * jit(i)) / tufts), ty = y + 0.08 + 0.42 * jit(i, 2) * Math.min(1, 0.4 + 0.6 * Math.abs(i / tufts - 0.5) * 2);
          d.push(M(tx - 0.05, ty - 0.08), L(tx, ty), L(tx + 0.01, ty - 0.11), M(tx, ty), L(tx + 0.06, ty - 0.08));
        }
        out.push(lines(d, dark(role), 0.9, { clip: true }));
      }
      return out;
    },
  },
  flag: {
    label: "Flag", defaults: { x: 0, y: -0.6, h: 0.5, s: 1, role: "blue", role2: "gold" },
    shapes: ({ x, y, h, s, role, role2 }) => {
      const T = y - h;
      return [
        lines(line(x, y, x, T), "iron-dark", 1.2, { min: 0.03 }),
        fill([M(x, T), ["Q", x + 0.22 * s, T - 0.05 * s, x + 0.4 * s, T + 0.05 * s], L(x + 0.4 * s, T + 0.15 * s), ["Q", x + 0.22 * s, T + 0.07 * s, x, T + 0.11 * s], Z], role, { ink: 0.7 }),
        fill([M(x, T + 0.11 * s), ["Q", x + 0.22 * s, T + 0.07 * s, x + 0.4 * s, T + 0.15 * s], L(x + 0.4 * s, T + 0.25 * s), ["Q", x + 0.22 * s, T + 0.18 * s, x, T + 0.22 * s], Z], role2, { ink: 0.7 }),
      ];
    },
  },
  stairs: {
    label: "Stairs", defaults: { x: 0, y: 0.4, w: 1.2, h: 0.8, top: 0.5, steps: 12, landings: 0, role: "stone" },
    shapes: ({ x, y, w, h, top, steps, landings, role }, t) => {
      const out = [fill(poly(x - w / 2, y, x - top / 2, y - h, x + top / 2, y - h, x + w / 2, y), role, { shade: "box" })];
      const half = (f) => (w / 2) * (1 - f) + (top / 2) * f;
      if (t >= 1) {
        const d = [], n = t >= 2 ? steps : Math.ceil(steps / 2);
        for (let i = 1; i < n; i++) { const f = i / n; d.push(M(x - half(f), y - h * f), L(x + half(f), y - h * f)); }
        out.push(lines(d, dark(role), 0.7));
      }
      for (let k = 1; k <= landings; k++) {
        const f = k / (landings + 1);
        out.push(fill(rect(x - half(f) - 0.02, y - h * f - 0.025, half(f) * 2 + 0.04, 0.05), dark(role, "light"), { ink: 0.6 }));
      }
      return out;
    },
  },
  block: {
    label: "Modern block", defaults: { x: 0, y: 0.36, w: 0.5, h: 0.9, role: "stone", floors: 6, depth: 0.1, bands: true },
    shapes: ({ x, y, w, h, role, floors, depth, bands }, t) => {
      const xl = x - w / 2, xr = x + w / 2, T = y - h, dy = depth * 0.5;
      const out = [];
      if (depth) {
        out.push(fill(poly(xr, y, xr, T, xr + depth, T - dy, xr + depth, y - dy), dark(role), { ink: 0.8 }));
        out.push(fill(poly(xl, T, xl + depth, T - dy, xr + depth, T - dy, xr, T), dark(role, "light"), { ink: 0.8 }));
      }
      out.push(fill(rect(xl, T, w, h), role, { ink: 1 }));
      if (t >= 1) {
        const fh = h / floors;
        for (let f = 0; f < floors; f++) {
          if (bands) out.push(fill(rect(xl + 0.03, T + fh * (f + 0.3), w - 0.06, fh * 0.4), "window", { ink: 0 }));
          else for (let c = 0; c < Math.max(2, Math.round(w / 0.12)); c++) out.push(fill(rect(xl + 0.04 + c * 0.12, T + fh * (f + 0.3), 0.06, fh * 0.42), "window", { ink: 0 }));
        }
      }
      return out;
    },
  },
  horse: {
    label: "Horse", defaults: { x: 0, y: 0.36, s: 0.26, dir: 1, role: "hide", mane: "dark" },
    shapes: ({ x, y, s, dir, role, mane }, t) => {
      const f = (d) => place(d, x, y, s * dir, s);
      return [fill(f(HORSE.tail), mane, { ink: 0.6 }), fill(f(HORSE.body), role, { ink: 0.9 }), fill(f(HORSE.mane), mane, { ink: 0.5 }), ...(t >= 2 ? [fill(f(HORSE.muzzle), "straw-light", { ink: 0 })] : [])];
    },
  },
  reeds: {
    label: "Reeds", defaults: { x: 0, y: 0.3, w: 0.4, h: 0.4, n: 7, role: "grass" },
    shapes: ({ x, y, w, h, n, role }, t) => {
      const d = [], heads = [];
      for (let i = 0; i < n; i++) {
        const bx = x - w / 2 + (w * (i + 0.5)) / n, hh = h * (0.6 + 0.4 * jit(i)), lean = (jit(i, 3) - 0.5) * 0.12;
        d.push(M(bx, y), ["Q", bx + lean * 0.3, y - hh * 0.6, bx + lean, y - hh]);
        if (i % 2 === 0) heads.push(...ell(bx + lean * 0.9, y - hh * 0.88, 0.022, 0.06));
      }
      return [lines(d, dark(role), 1.1, { min: 0.015 }), ...(t >= 1 ? [fill(heads, "wood-dark", { ink: 0 })] : [])];
    },
  },
  idol: {
    label: "Stone idol", defaults: { x: 0, y: 0.36, h: 0.45, role: "stone" },
    shapes: ({ x, y, h, role }, t) => [
      fill([M(x - 0.18 * h, y), L(x - 0.2 * h, y - 0.62 * h), ["Q", x - 0.2 * h, y - 0.74 * h, x - 0.08 * h, y - 0.74 * h], L(x + 0.08 * h, y - 0.74 * h),
        ["Q", x + 0.2 * h, y - 0.74 * h, x + 0.2 * h, y - 0.62 * h], L(x + 0.18 * h, y), Z], role, { shade: "box" }),
      fill(circ(x, y - 0.85 * h, 0.13 * h), role, { ink: 0.8 }),
      ...(t >= 2 ? [lines([M(x - 0.17 * h, y - 0.6 * h), ["Q", x - 0.1 * h, y - 0.34 * h, x, y - 0.4 * h], ["Q", x + 0.1 * h, y - 0.34 * h, x + 0.17 * h, y - 0.6 * h]], dark(role), 0.8)] : []),
    ],
  },
  minaret: {
    label: "Minaret", defaults: { x: 0, y: 0.36, w: 0.1, h: 1.2, role: "wall", cap: "slate" },
    shapes: ({ x, y, w, h, role, cap }) => [
      fill(rect(x - w / 2, y - h * 0.82, w, h * 0.82), role, { shade: "box" }),
      fill(rect(x - w * 0.8, y - h * 0.64, w * 1.6, 0.05), role, { ink: 0.7 }),
      fill(poly(x - w * 0.62, y - h * 0.82, x, y - h, x + w * 0.62, y - h * 0.82), cap, { shade: "box", ink: 0.8 }),
      ...finial({ x, y: y - h, h: 0.14, role: "gold", style: "crescent" }),
    ],
  },
  platform: {
    label: "Platform or pedestal", defaults: { x: 0, y: 0.36, w: 1.2, h: 0.12, top: null, role: "stone" },
    shapes: ({ x, y, w, h, top, role }) => {
      const tw = top ?? w - 0.08;
      return [fill(poly(x - w / 2, y, x - tw / 2, y - h, x + tw / 2, y - h, x + w / 2, y), role, { shade: "box" })];
    },
  },
  palisade: {
    label: "Palisade", defaults: { x: 0, y: 0.36, w: 1.4, h: 0.3, role: "wood" },
    shapes: ({ x, y, w, h, role }, t) => {
      const n = Math.max(4, Math.round(w / 0.07)), u = w / n, xl = x - w / 2;
      const d = [M(xl, y)];
      for (let i = 0; i < n; i++) d.push(L(xl + i * u, y - h * 0.84), L(xl + (i + 0.5) * u, y - h), L(xl + (i + 1) * u, y - h * 0.84));
      d.push(L(xl + w, y), Z);
      const out = [fill(d, role, { shade: "box" })];
      if (t >= 2) {
        const s = [];
        for (let i = 1; i < n; i++) s.push(M(xl + i * u, y - h * 0.84), L(xl + i * u, y));
        out.push(lines(s, dark(role), 0.6));
      }
      return out;
    },
  },
  boat: {
    label: "Boat", defaults: { x: 0, y: 0.2, w: 0.5, role: "wood-dark" },
    shapes: ({ x, y, w, role }) => [fill(poly(x - w / 2, y - 0.07, x + w / 2, y - 0.07, x + w * 0.38, y, x - w * 0.4, y), role, { ink: 0.8 })],
  },
  bird: {
    label: "Bird in flight", defaults: { x: 0, y: -0.8, s: 0.08, role: "dark" },
    shapes: ({ x, y, s, role }) => [lines([M(x - s, y - s * 0.3), ["Q", x - s * 0.5, y - s * 0.75, x, y], ["Q", x + s * 0.5, y - s * 0.75, x + s, y - s * 0.3]], role, 1.2, { min: 0.012 })],
  },
};

/** One part's shapes, with its defaults filled in. Unknown parts give no shapes. */
export function partShapes(part, tier = 3) {
  const def = PARTS[part?.part];
  return def ? def.shapes({ ...def.defaults, ...part }, tier) : [];
}

const visible = (parts, tier) => parts.filter((p) => minTier(p) <= tier);

export function paintParts(g, upx, parts, { tier = tierForUpx(upx) } = {}) {
  for (const p of visible(parts, tier)) paintShapes(g, upx, partShapes(p, tier));
}

export function motifFromParts(spec) {
  const parts = Array.isArray(spec) ? spec : spec?.parts || [];
  return (g, upx) => paintParts(g, upx, parts);
}

// --- the motif library (web/data/motifs.json) ---------------------------------------------------------------------

const LIB = new Map();
export function registerMotifs(lib) {
  for (const [id, spec] of Object.entries(lib?.motifs || {})) LIB.set(id, { id, ...spec });
}
export const motifSpec = (id) => LIB.get(id) || null;
export const motifIds = () => [...LIB.keys()];

let loading = null;
/** Fetch and register the shared motif library once (web/data/motifs.json). */
export function loadMotifLibrary(url = new URL("../../../data/motifs.json", import.meta.url)) {
  loading ||= fetch(url)
    .then((r) => (r.ok ? r.json() : Promise.reject(new Error(`motifs.json: HTTP ${r.status}`))))
    .then((lib) => (registerMotifs(lib), lib))
    .catch((err) => { loading = null; throw err; });
  return loading;
}

/** Stamp parts as a sprite: `size` user units wide for the 2.4-unit box, anchored on the ground at (x, y). */
export function drawParts(ctx, key, parts, x, y, size) {
  const k = size / 2;
  const upx = bucketPx(deviceScale(ctx) * k, { min: 3, max: 220 });
  drawSprite(ctx, getSprite(`kit:${key}`, upx, BOX, (g, u) => paintParts(g, u, parts)), x, y, k);
}

// --- lint ---------------------------------------------------------------------------------------------------------

/** The wonder sprite's box (render/art/sites.js drawWonder), in plinth units. */
export const BOX = Object.freeze({ x0: -1.2, y0: -1.45, x1: 1.2, y1: 1.1 });

/** Problems with a spec: unknown parts or roles, shapes outside the box, too many parts for a zoom tier. */
export function lintMotif(spec, { box = BOX, budget = PART_BUDGET } = {}) {
  const problems = [];
  const parts = spec?.parts;
  if (!Array.isArray(parts) || !parts.length) return ["no parts"];
  parts.forEach((p, i) => {
    if (!PARTS[p.part]) return problems.push(`part ${i}: unknown part "${p.part}"`);
    for (const [k, v] of Object.entries(p)) {
      if (/^(role|role2|lantern|cap|back|caps|roof|cornice|doorRole|openRole|winRole|drum|mane)$/.test(k) && v != null && typeof v === "string" && !color(v)) problems.push(`part ${i} (${p.part}): ${k} "${v}" is not a palette role`);
    }
    if (p.min && !TIERS.includes(p.min)) problems.push(`part ${i}: min "${p.min}" is not a tier`);
    for (const sh of partShapes(p, 3)) {
      for (const r of [sh.fill, sh.stroke]) if (r && !color(r)) problems.push(`part ${i} (${p.part}): role "${r}" is not in the palette`);
      if (sh.clip) continue; // water and ground are clipped to the plinth
      const [x0, y0, x1, y1] = bounds(sh.d), e = 0.02;
      if (x0 < box.x0 - e || y0 < box.y0 - e || x1 > box.x1 + e || y1 > box.y1 + e) {
        problems.push(`part ${i} (${p.part}) leaves the box: [${[x0, y0, x1, y1].map((v) => v.toFixed(2)).join(", ")}]`);
      }
    }
  });
  TIERS.forEach((t, k) => {
    const n = visible(parts, k).length;
    if (n > budget[k]) problems.push(`${n} parts at ${t} zoom, over the budget of ${budget[k]}`);
  });
  return problems;
}
