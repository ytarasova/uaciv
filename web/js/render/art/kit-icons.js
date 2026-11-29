// Small icons from data rows, drawn with the art kit (render/art/kit.js): resources, animals, Great People classes
// and kinds of culture, in the map's palette with its ink outline, shadow and highlight. Each icon is a list of kit
// shapes in a 24 × 24 box (ground near y = 22), bold enough to read at 16 px. All original art.
//
//   ICON_KINDS                                   kind → [ids], in display order
//   iconFor(kind, id) → {kind, id, label, shapes} | null
//   drawKitIcon(ctx, kind, id, x, y, size, {disk})   canvas, centred at (x, y), sprite-cached; false if unknown
//   kitIconSVG(kind, id, {size, title, disk}) → "<svg …>" | ""   the same icon for HTML
//   disk: a palette role for a round backing (an icon over a busy map), or null
import { bucketPx, deviceScale, getSprite, drawSprite } from "./sprites.js";
import { rect, poly, line, circ, ell, fill, lines, place, paintShapes, color, toSvgPath, bounds, INK, SHADOW, LIGHT } from "./kit.js";

const TAU = Math.PI * 2;
const r2 = (v) => +v.toFixed(2);

/** A pointed grain or leaf: centre (cx, cy), length l, width w, its axis at deg (0 = right, 90 = up). */
function leaf(cx, cy, l, w, deg) {
  const a = (-deg * Math.PI) / 180, ux = Math.cos(a), uy = Math.sin(a), nx = -uy, ny = ux;
  const t1 = [cx + (ux * l) / 2, cy + (uy * l) / 2], t2 = [cx - (ux * l) / 2, cy - (uy * l) / 2];
  return [["M", ...t2], ["Q", cx + nx * w, cy + ny * w, ...t1], ["Q", cx - nx * w, cy - ny * w, ...t2], ["Z"]];
}
/** An ear of grain: n grains in pairs up a stalk from (x, y) along deg. */
function ear(x, y, deg, n, s) {
  const a = (-deg * Math.PI) / 180, ux = Math.cos(a), uy = Math.sin(a), out = [];
  for (let i = 0; i < n; i++) {
    const t = i * 2.1 * s, side = i % 2 ? 1 : -1;
    out.push(...leaf(x + ux * t - uy * side * 1.2 * s, y + uy * t + ux * side * 1.2 * s, 3.8 * s, 2.2 * s, deg + side * 24));
  }
  out.push(...leaf(x + ux * n * 2.1 * s, y + uy * n * 2.1 * s, 3.8 * s, 2.2 * s, deg));
  return out;
}
function gear(cx, cy, teeth, rOut, rIn) {
  const pts = [], step = TAU / teeth;
  for (let i = 0; i < teeth; i++) {
    const a = i * step - Math.PI / 2;
    for (const [da, r] of [[-0.3, rIn], [-0.22, rOut], [0.22, rOut], [0.3, rIn]]) pts.push(r2(cx + Math.cos(a + da * step) * r), r2(cy + Math.sin(a + da * step) * r));
  }
  return poly(...pts);
}
const FLAME = "M12.5 2C13 6 18.5 8.5 18.5 14.5C18.5 18.5 15.6 21.5 12 21.5C8.4 21.5 5.5 18.5 5.5 15C5.5 12 7.2 9.8 8.6 8.6C8.6 10.8 9.4 12.2 10.6 12.6C10 9 10.8 5 12.5 2Z";
const FLAME_CORE = "M12.3 11C13 13.5 15.5 14.5 15.5 17.2C15.5 19.2 14 20.5 12.2 20.5C10.4 20.5 9 19.2 9 17.4C9 15.6 10.6 14.6 11.2 13.4C11.6 14.4 12.2 14.6 12.4 14.6C12 13.4 11.8 12.2 12.3 11Z";
const eye = (x, y, r = 0.7) => fill(circ(x, y, r), "dark", { ink: 0 });
const HORSE_BODY = "M-.85-.95C-.6-1.08.3-1.05.45-.98L.75-1.45.9-1.5 1.2-1.2 1.15-1.1.95-1.15.62-.8.6-.55.55 0H.42V-.5H.3L.28 0H.16L.14-.52H-.45L-.5 0H-.62L-.66-.45-.74-.48-.72 0H-.84L-.9-.6C-.95-.75-.95-.9-.85-.95Z";

/** A Great Person's class: a medallion in the class colour with a cream symbol. */
const medal = (role, ...symbol) => [
  fill(circ(12, 12, 10.8), role, { shade: "round" }),
  lines(circ(12, 12, 9.4), "gold-light", 1, { wu: 0.9 }),
  ...symbol,
];

const ICONS = {
  resource: {
    wheat: { label: "Wheat", shapes: () => [
      lines("M12 22V12M12 22Q9.5 18 7.4 14.2M12 22Q14.5 18 16.6 14.2", "straw-dark", 1, { wu: 1.3 }),
      fill(ear(12, 12, 90, 4, 0.95), "straw"), fill(ear(7.2, 13.6, 118, 3, 0.8), "straw"), fill(ear(16.8, 13.6, 62, 3, 0.8), "straw"),
    ] },
    sunflower: { label: "Sunflower", shapes: () => [
      lines("M12 14V23", "foliage-dark", 1, { wu: 1.8 }), fill(leaf(15.6, 19.2, 6, 2.4, 30), "foliage"),
      fill(Array.from({ length: 12 }, (_, i) => leaf(12 + 6.6 * Math.cos((i * TAU) / 12), 9.6 + 6.6 * Math.sin((i * TAU) / 12), 5, 1.9, (-i * 360) / 12)).flat(), "gold"),
      fill(circ(12, 9.6, 4.4), "wood-dark", { shade: "round" }),
    ] },
    maize: { label: "Maize", shapes: () => [
      fill(leaf(12, 10.4, 17, 4.8, 90), "gold", { shade: "round" }),
      lines("M9.6 8H14.4M9.2 11H14.8M9.6 14H14.4M12 3.6V17", "gold-dark", 1, { wu: 0.5 }),
      fill("M12 23C7 20.5 5.4 15 7 8.6C8.2 14 9.6 17.6 12 19.6Z", "foliage"), fill("M12 23C17 20.5 18.6 15 17 8.6C15.8 14 14.4 17.6 12 19.6Z", "foliage-dark"),
    ] },
    sugar_beet: { label: "Sugar beet", shapes: () => [
      fill(leaf(8.6, 5.6, 7, 2.6, 125), "foliage"), fill(leaf(15.4, 5.6, 7, 2.6, 55), "foliage"), fill(leaf(12, 4.4, 7.6, 2.6, 90), "foliage-dark"),
      fill("M6.6 10C6.6 15.6 10.6 20.6 12 23C13.4 20.6 17.4 15.6 17.4 10C17.4 7.2 6.6 7.2 6.6 10Z", "straw-light", { shade: "round" }),
      lines("M8.4 12.6Q12 13.8 15.6 12.6M9.6 16Q12 17 14.4 16", "straw-dark", 1, { wu: 0.6 }),
    ] },
    cattle: { label: "Cattle", shapes: () => [
      fill("M8.4 6.6Q6 5 5.6 2.4Q8 3.4 10.2 5.4Z", "stone-light"), fill("M15.6 6.6Q18 5 18.4 2.4Q16 3.4 13.8 5.4Z", "stone-light"),
      fill(ell(5.4, 8.8, 2.8, 1.3), "wall-dim"), fill(ell(18.6, 8.8, 2.8, 1.3), "wall-dim"),
      fill("M7.6 7.4C7.6 4.8 16.4 4.8 16.4 7.4L15.6 15.4C15.4 19.6 8.6 19.6 8.4 15.4Z", "wall", { shade: "box" }),
      fill(ell(10.2, 9, 1.8, 1.6), "dark", { ink: 0 }),
      fill(ell(12, 17.2, 4.2, 3), "pink", { shade: "round" }), eye(10, 12), eye(14, 12), eye(10.6, 17.4, 0.6), eye(13.4, 17.4, 0.6),
    ] },
    pigs: { label: "Pigs", shapes: () => [
      fill(rect(5.6, 15.6, 2.2, 6), "pink-dim"), fill(rect(9.4, 16.6, 2.2, 5), "pink-dim"), fill(rect(13.2, 16.6, 2.2, 5), "pink-dim"), fill(rect(16.4, 15.6, 2.2, 6), "pink-dim"),
      lines("M3.8 12.6Q1.6 11.6 2.8 10Q3.8 9.4 3.4 8.6", "pink-dark", 1, { wu: 0.9 }),
      fill(ell(11.4, 13.4, 7.8, 5.4), "pink", { shade: "round" }),
      fill(ell(19.4, 12.8, 1.7, 2.2), "pink-dim"), fill(poly(14, 8.8, 16.2, 5.6, 16.8, 9.6), "pink-dark"), eye(16.6, 11.2),
    ] },
    poultry: { label: "Poultry", shapes: () => [
      fill("M5.6 12C3 10 2.4 7 4 4.6C5.2 7.8 7 9 8.2 10Z", "wall-dim"),
      lines("M10 18.4V22M13.2 18.4V22M9 22H11M12.2 22H14.2", "gold-dark", 1, { wu: 1 }),
      fill("M5 13C5 8.6 8.6 7.4 12 8.2L14 5.2C15 3.4 18 3.4 18.6 6L19.8 7.6 18.4 8.4C18.6 12.4 17 18.4 11.4 18.6C7.4 18.6 5 16.2 5 13Z", "wall", { shade: "round" }),
      fill("M14.6 4.6Q15 2.4 16.2 3.4Q16.8 1.8 17.8 3.2Q18.8 2.8 18.6 4.8Z", "red"),
      fill(poly(19.6, 6.4, 22.2, 7.4, 19.8, 8.4), "gold"), fill(ell(19, 9.6, 0.9, 1.3), "red"), eye(17, 6.2, 0.6),
    ] },
    iron_ore: { label: "Iron ore", shapes: () => [
      fill(poly(10, 21.6, 11, 12.6, 15.4, 8.6, 20.4, 11, 21.6, 21.6), "rust-dark", { shade: "box" }),
      fill(poly(2.4, 21.6, 4.6, 13.6, 9.8, 11.6, 13.2, 15.2, 12.2, 21.6), "rust", { shade: "box" }),
      fill(poly(6.6, 21.6, 8.6, 17.2, 13.4, 16.4, 16.4, 18.6, 15.4, 21.6), "rust-light", { shade: "box" }),
    ] },
    manganese: { label: "Manganese", shapes: () => [
      fill(ell(12.4, 10.4, 4.8, 4.2), "iron-dark", { shade: "round" }),
      fill(ell(7.6, 16.4, 5.2, 4.6), "iron-dark", { shade: "round" }),
      fill(ell(16.6, 16, 5.4, 5), "iron", { shade: "round" }),
    ] },
    coal: { label: "Coal", shapes: () => [
      fill(poly(1.6, 21.8, 9.6, 6, 12.8, 6.4, 22.4, 21.8), "dark", { shade: "box" }),
      lines("M5.4 16.4L9 15.6M14.8 13.4L17.2 15", "dark-light", 1, { wu: 0.6 }),
      fill(ell(5.6, 21, 2.4, 1.6), "dark-deep"), fill(ell(10.2, 21.6, 2, 1.3), "dark-deep"),
    ] },
    gas: { label: "Natural gas", shapes: () => [fill(FLAME, "blue", { shade: "round" }), fill(FLAME_CORE, "blue-light", { ink: 0 })] },
    oil: { label: "Oil", shapes: () => [fill("M12 2.2C12 2.2 4.8 10.4 4.8 15.2C4.8 19.2 8 22.4 12 22.4C16 22.4 19.2 19.2 19.2 15.2C19.2 10.4 12 2.2 12 2.2Z", "dark", { shade: "round" })] },
    salt: { label: "Salt", shapes: () => [
      fill("M1.8 22C4 15.4 8 12.4 12 12.4C16 12.4 20 15.4 22.2 22Z", "snow", { shade: "round" }),
      fill(poly(5, 13, 8, 11.4, 11, 13, 11, 16.4, 8, 18, 5, 16.4), "snow-dim", { shade: "box" }),
      fill(poly(12, 9.6, 15.4, 7.8, 18.8, 9.6, 18.8, 13.4, 15.4, 15.2, 12, 13.4), "snow", { shade: "box" }),
      lines("M5 13L8 14.6 11 13M8 14.6V18M12 9.6L15.4 11.4 18.8 9.6M15.4 11.4V15.2", "water-light", 1, { wu: 0.6 }),
    ] },
    titanium: { label: "Titanium", shapes: () => [
      fill(poly(3, 13.4, 7, 9.4, 21, 9.4, 17, 13.4), "snow-dim"),
      fill(poly(17, 13.4, 21, 9.4, 21, 15.4, 17, 19.4), "iron"),
      fill(rect(3, 13.4, 14, 6), "iron-light", { shade: "box" }),
    ] },
    uranium: { label: "Uranium", shapes: () => [
      lines("M12 2.4V5.4M4.4 5.6L6.4 7.6M19.6 5.6L17.6 7.6", "lime-dark", 1, { wu: 1.4 }),
      fill(poly(3.6, 21, 5.8, 12.6, 11, 8.6, 17.2, 9.4, 20.4, 14.2, 19.4, 21), "lime", { shade: "box" }),
      lines("M8 14L11.2 12.2 13.6 14.6", "lime-dark", 1, { wu: 0.6 }),
    ] },
    amber: { label: "Amber", shapes: () => [
      fill("M5 14C4 9 8 4 13 4.5C18 5 21 10 19.5 15C18 20 12 22 8.5 20C6.5 19 5.4 17 5 14Z", "amber", { shade: "round" }),
      fill(ell(13.2, 13.6, 1.6, 0.9), "wood-dark", { ink: 0 }), lines("M12 13L11 11.8M14.4 13L15.4 11.8", "wood-dark", 1, { wu: 0.5 }),
    ] },
    steel: { label: "Steel works", shapes: () => [
      fill("M16 6.6C14.6 4.2 17.6 2 19.6 3.6C21 1.8 24 3.2 23 5.6C22.6 7 20.6 7.4 19.6 6.6Z", "rock-light", { ink: 0.6 }),
      fill(rect(17.6, 6, 3.2, 16), "brick", { shade: "box" }),
      fill(poly(1.6, 22, 1.6, 13.4, 6.4, 10.4, 6.4, 13.4, 11.2, 10.4, 11.2, 13.4, 16, 10.4, 16, 22), "iron", { shade: "box" }),
      fill(rect(3.6, 16, 2, 2.6), "gold", { ink: 0 }), fill(rect(7.8, 16, 2, 2.6), "gold", { ink: 0 }), fill(rect(12, 16, 2, 2.6), "gold", { ink: 0 }),
    ] },
  },
  animal: {
    brown_bear: { label: "Brown bear", shapes: () => [
      fill("M3 15C3 10 6 8 10 8C12 6.5 15 7 16.5 8.5C18 8 19.5 8.5 20.5 10L22 11.5C22 12.5 21 13 20 13L19 13.4C18.8 15 18 16 17.5 17L17.5 21H15V17.5C13 18 10 18 8.5 17.6L8.2 21H5.8L5.6 17C4 16.5 3 16 3 15Z", "hide-dark", { shade: "round" }),
      fill(circ(17.2, 8.2, 1.2), "hide-dark"), eye(19, 10.4, 0.6),
    ] },
    lynx: { label: "Lynx", shapes: () => [
      lines("M16.4 6.6V4.6M20.4 6.4V4.4", "dark", 1, { wu: 0.9 }),
      fill("M3 12.5C4 11 6 10.5 9 10.5H15L16.5 9 16.4 6.5 17.8 8.3H19.2L20.4 6.4 20.6 9C21.6 10 21.8 11.6 21 12.6C20.4 13.4 19.4 13.6 18.6 13.4L17.6 15V21H15.6L15.2 16.4C13 17 10 17 8 16.4L7.4 21H5.4L5.2 15.4C4.6 15 4.2 14.4 4 13.8L3 14.2Z", "sand", { shade: "round" }),
      fill([...circ(8, 13, 0.6), ...circ(11, 12.4, 0.6), ...circ(13.4, 14, 0.6), ...circ(10, 15, 0.5)], "hide", { ink: 0 }), eye(19.6, 10.4, 0.55),
    ] },
    wolf: { label: "Wolf", shapes: () => [
      fill("M2 10.5C4 11 5.5 11.5 7 12C9 10.8 12 10.5 15 10.8L17 8.6 17.2 6 18.6 8 19.6 6.2 20.2 8.8C21 9.4 22.2 10.2 22.6 11L21.6 12C20.6 12.4 19.4 12.2 18.6 12.6L17.4 14.6V21H15.4L15 16C13 16.6 10.6 16.6 8.6 16L7.8 21H5.8L6 15.2C5 14 4.4 13 3.8 12.6C3 12.2 2.2 11.6 2 10.5Z", "iron-light", { shade: "round" }),
      eye(19.2, 9.8, 0.55),
    ] },
    bison: { label: "Bison", shapes: () => [
      fill("M2.5 14C2.5 11 4 9.5 6.5 9.2C8 6.2 11 5 14 5.6C16.4 6 18 7.6 18.8 9.4L20.6 10.2C21.6 11 21.8 12.6 21.4 14.2L20.4 16.4C19.6 17.2 18.4 17.2 17.6 16.6L17 21H15V17.4C12.6 18 9.6 18 7.4 17.4L7 21H5V16.8C3.4 16.4 2.5 15.4 2.5 14Z", "hide-dark", { shade: "round" }),
      fill("M12 6C15 5.6 17.6 7 18.8 9.4L20.6 10.2C21.6 11 21.8 12.6 21.4 14.2L20.4 16.4C19.6 17.2 18.4 17.2 17.6 16.6L17 21H15V17.4C13.6 17.8 12.6 17.8 12 17.6C11 14 11 9 12 6Z", "hide-deep", { ink: 0 }),
      lines("M19.2 9.8Q20.4 8.6 19.6 7.4", "snow", 1, { wu: 0.9 }), eye(19.4, 11.6, 0.55),
    ] },
    przewalski_horse: { label: "Przewalski's horse", shapes: () => [
      fill(place(HORSE_BODY, 11.8, 21.6, 8.6), "hide-light", { shade: "round" }),
      fill(place("M.45-1 .72-1.47.8-1.43.56-.97Z", 11.8, 21.6, 8.6), "dark", { ink: 0.6 }),
      fill(place("M-.86-.92Q-1.05-.8-1-.4L-.92-.45Q-.95-.75-.84-.86Z", 11.8, 21.6, 8.6), "dark", { ink: 0.6 }),
      fill(place("M1.2-1.2 1.15-1.1.98-1.14 1.04-1.3Z", 11.8, 21.6, 8.6), "straw-light", { ink: 0 }),
    ] },
    pelican: { label: "Pelican", shapes: () => [
      lines("M10 18.6V22M12.6 18.6V22", "gold-dark", 1, { wu: 1 }),
      fill("M4 15C4 11 7 9.5 10.5 10C12 10.2 13.4 11 14 12.4L14.6 8C14.8 5.6 16.4 4.4 18 4.8C19 5 19.6 5.8 19.6 6.8L19 13C18.8 17 15.6 19 11.6 19C7.2 19 4 17.6 4 15Z", "wall", { shade: "round" }),
      fill("M19 8.6L23 9.6Q21.6 12.6 19.2 12Z", "gold"), fill(poly(18.8, 5.4, 23, 9.2, 22.6, 9.8, 19, 8.6), "gold-dark", { ink: 0.8 }),
      lines("M6.4 13.6Q9.6 12 12.6 13.6", "wall-dark", 1, { wu: 0.7 }), eye(17.6, 6.6, 0.55),
    ] },
    steppe_marmot: { label: "Steppe marmot", shapes: () => [
      fill("M8 22C6.5 20 6 16.5 7 13C7.6 10.6 8.6 8.8 9.6 7.6C9.2 6.4 9.6 4.4 11.4 3.6C13.4 2.8 15.6 3.6 16 5.6C16.2 6.6 15.8 7.4 15.4 8C16.6 9.6 17.4 12 17.2 15C17 18 16.2 20.4 15 22Z", "sand", { shade: "round" }),
      fill(ell(12.4, 16, 2.6, 4.4), "sand-light", { ink: 0 }), fill(circ(10.4, 4.4, 0.9), "sand-dark"),
      lines("M10.4 11.6Q12 12.8 13.6 11.4", "sand-deep", 1, { wu: 0.9 }), eye(14, 5.4, 0.55),
    ] },
    stork: { label: "White stork", shapes: () => [
      lines("M13 15.8L12.6 22M14.6 15.8L15.6 18.4L13.2 19.4", "red", 1, { wu: 1 }),
      fill(ell(13.6, 12.6, 5.6, 3.4), "wall", { shade: "round" }),
      fill("M10 11.4C13 10.6 17 11 19.8 13.2L18.6 15.4C15.4 15.2 12 14.4 10 11.4Z", "dark"),
      fill("M8.6 11.6C7.2 9 7.4 6.4 8.4 5L9.8 5.6C9 7.4 9.2 9.4 10.4 11.2Z", "wall"),
      fill(poly(8.4, 4.6, 2.6, 7.4, 8.4, 6.2), "red"), fill(circ(9.2, 5.2, 1.5), "wall"), eye(9, 5, 0.45),
    ] },
    // the black stork of old forests: dark plumage with a white belly, red bill and legs
    black_stork: { label: "Black stork", shapes: () => [
      lines("M13 15.8L12.6 22M14.6 15.8L15.6 18.4L13.2 19.4", "red", 1, { wu: 1 }),
      fill(ell(13.6, 12.6, 5.6, 3.4), "dark", { shade: "round" }),
      fill("M11.4 14C13.6 15.6 16.4 15.8 18.4 14.8L17.6 15.6C15.4 16.2 13 15.8 11.4 14Z", "wall", { ink: 0 }),
      fill("M10 11.4C13 10.6 17 11 19.8 13.2L18.6 15.4C15.4 15.2 12 14.4 10 11.4Z", "iron-dark"),
      fill("M8.6 11.6C7.2 9 7.4 6.4 8.4 5L9.8 5.6C9 7.4 9.2 9.4 10.4 11.2Z", "dark"),
      fill(poly(8.4, 4.6, 2.6, 7.4, 8.4, 6.2), "red"), fill(circ(9.2, 5.2, 1.5), "dark"), fill(circ(9, 5, 0.5), "gold-light", { ink: 0 }),
    ] },
    // the moose (elk) of the Polissia forests and bogs: humped shoulders, a long muzzle, a dewlap, palmate antlers
    moose: { label: "Moose", shapes: () => [
      fill("M18.2 7.8C16.6 7.6 15.2 6.4 14.6 4.4L15.8 5.2 15.8 3.6 16.8 5 17.2 3.4C17.8 5 18.6 6.4 18.8 7.6Z", "straw-light", { ink: 0.8 }),
      fill("M19.2 7.6C19.6 5.8 20.8 4.4 22.4 3.8L22.2 5.2 23.6 4.8 23 6.4C22.2 7.2 21 7.8 19.8 8Z", "straw-light", { ink: 0.8 }),
      fill("M2.6 12.6C2.6 10.4 4.2 9.4 6.6 9.4C8.4 7.6 11.6 7.2 14 8L16.4 7.6C17.6 7.4 18.6 7.8 19.4 8.6L22.4 11C22.8 11.6 22.4 12.4 21.6 12.4L19.8 12.2L18.6 13.4L18.4 21.6H16.6L16.2 15.8C13.6 16.4 10.2 16.4 7.8 15.8L7.4 21.6H5.6L5.4 15.2C3.6 14.6 2.6 13.8 2.6 12.6Z", "hide-dark", { shade: "round" }),
      fill("M18.8 12.8L19.2 15.2 18 14.2Z", "hide-deep", { ink: 0.6 }), eye(19.4, 9.8, 0.55),
    ] },
    // the great bustard of the southern steppe: a heavy ground bird, grey head and neck, barred rufous back, white belly
    bustard: { label: "Great bustard", shapes: () => [
      lines("M10.6 17.2L10 22M13.4 17.2L13.8 22", "sand-deep", 1, { wu: 1 }),
      fill("M3 12.4C3.6 10.2 6 8.8 9.4 8.8C11.6 8.8 13.4 9.4 14.6 10.4L16 7.4C16.2 5.4 17.4 3.8 19 3.8C20.2 3.8 21 4.6 21.2 5.6L22.8 6.4 21 6.8C20.6 7.8 19.8 8.6 19 9.4L18.4 12.4C17.8 15.6 15.2 17.6 11.6 17.6C7.6 17.6 4.6 16 3 12.4Z", "plaster", { shade: "round" }),
      fill("M16 7.4C16.2 5.4 17.4 3.8 19 3.8C20.2 3.8 21 4.6 21.2 5.6L22.8 6.4 21 6.8C20.6 7.8 19.8 8.6 19 9.4L18.4 12 15 10.6Z", "rock-light", { ink: 0 }),
      fill("M7 15.6C9.6 17 13.6 17.2 16.4 15.4C15 17 13.4 17.6 11.6 17.6C9.8 17.6 8.2 17 7 15.6Z", "wall", { ink: 0 }),
      lines("M6 11.2L8 10.4M8.6 12.4L10.6 11.4M11.4 13.2L13.4 12.2", "wood-dark", 1, { wu: 0.7 }), eye(19.4, 5.6, 0.5),
    ] },
    // the common crane: tall and grey, a black and white neck, a red crown and a bushy tail
    crane: { label: "Common crane", shapes: () => [
      lines("M11.6 16L11 22.4M13.4 16L14.2 22.4", "dark", 1, { wu: 0.9 }),
      fill("M6 13.4C6 10.6 8.6 9.2 11.8 9.4C14.4 9.6 16 11 16.4 12.6L15.6 15.4C13.6 16.6 9.8 16.6 7.4 15.8C6.6 15.4 6 14.6 6 13.4Z", "rock-light", { shade: "round" }),
      fill("M5.2 13.6C4.4 15.2 4.8 17 6.2 18C6.6 16.6 7.4 15.8 8.4 15.4Z", "slate", { ink: 0.6 }),
      fill("M14.4 10.2C15.6 7.6 16 5.2 15.6 3.6L17.2 3.4C17.8 5.6 17.2 8.4 16.2 11Z", "dark"),
      lines("M15.9 6.6Q16.4 8.2 15.6 9.8", "wall", 1, { wu: 0.8 }),
      fill(circ(16.6, 3.6, 1.5), "dark"), fill(circ(16.8, 2.9, 0.7), "red", { ink: 0 }),
      fill(poly(17.8, 3.2, 21.8, 4.4, 17.8, 4.2), "rock-dark"), fill(circ(17, 3.7, 0.4), "gold-light", { ink: 0 }),
    ] },
    dolphin: { label: "Dolphin", shapes: () => [
      lines("M2 21.4Q5 19.8 8 21.4Q11 23 14 21.4Q17 19.8 20 21.4", "water", 1, { wu: 1.2 }),
      fill("M3 18.5L4.6 15.6C5.4 11.4 9.6 7.6 15 7.6C15.6 6.4 16.8 5.4 18 5.4L17.6 8C19.6 8.8 21.2 10.4 21.8 12.2L23.2 13 21.6 13.6C21 12.8 19.8 12.6 18.6 13C16 14.6 12 14.8 9.4 14.2L10.4 16.6 7.6 14.4C6.6 14.8 5.6 15.4 5.2 16.2L6 18.8 4.6 17.4Z", "slate-light", { shade: "round" }),
      eye(19, 10.6, 0.5),
    ] },
    sturgeon: { label: "Sturgeon", shapes: () => [
      fill("M1 7.8L5.6 11.6 1.8 15.6 3 12Z", "rock-dark"),
      fill("M4.6 12L8 10.2C11.6 8.8 15.6 8.8 19 9.8L23 11.6 23.2 12.4 18.8 13.8C14.6 15 10 15 6.6 14Z", "rock", { shade: "round" }),
      fill([...circ(8, 10.6, 0.5), ...circ(10.6, 9.8, 0.5), ...circ(13.2, 9.5, 0.5), ...circ(15.8, 9.6, 0.5)], "snow", { ink: 0 }),
      lines("M19.6 13.4L19.4 15.2M20.6 13.1L20.6 14.8", "rock-dark", 1, { wu: 0.5 }), eye(20.4, 11.4, 0.5),
    ] },
  },
  person: {
    writer: { label: "Writer", shapes: () => medal("blue-dark", fill("M17.5 5.5C13 6.5 9.5 10.5 8 16L7 18.6 8.4 18 9.4 15.4C13.6 14 16.6 10.2 17.5 5.5Z", "wall", { ink: 0.6 }), lines("M7 18.6L5.8 19.8", "wall", 1, { wu: 1 })) },
    artist: { label: "Artist", shapes: () => medal("red-dark",
      fill("M12 5.5C7.5 5.5 5 8.6 5 12C5 15.6 8 18.5 12 18.5C13.4 18.5 13.8 17.6 13.4 16.6C13 15.6 13.6 14.6 14.8 14.6H16.4C18 14.6 19 13.4 19 11.6C19 8 15.8 5.5 12 5.5Z", "wall", { ink: 0.6 }),
      fill(circ(8.8, 10, 1.2), "red", { ink: 0 }), fill(circ(12.2, 8.4, 1.2), "blue", { ink: 0 }), fill(circ(15.8, 10, 1.2), "gold", { ink: 0 }), fill(circ(8.6, 13.8, 1.2), "foliage", { ink: 0 })) },
    musician: { label: "Musician", shapes: () => medal("beet",
      fill("M8.4 16.8C8.4 15.4 9.8 14.6 11 14.8V7L17.2 5.6V14.4C17.2 15.8 15.8 16.6 14.6 16.4C13.4 16.2 12.8 15 13.6 14.2C14.2 13.6 15 13.5 15.6 13.6V8.4L12.6 9.1V16.2C12.6 17.6 11.2 18.4 10 18.2C9 18 8.4 17.5 8.4 16.8Z", "wall", { ink: 0.6 })) },
    scientist: { label: "Scientist", shapes: () => medal("copper-dark",
      fill("M10 5H14V6.2H13.4V10.4L17.6 17C18.2 18 17.6 19 16.4 19H7.6C6.4 19 5.8 18 6.4 17L10.6 10.4V6.2H10Z", "wall", { ink: 0.6 }),
      fill("M8.2 15.6H15.8L17 17.6C17.2 18 17 18.2 16.6 18.2H7.4C7 18.2 6.8 18 7 17.6Z", "lime", { ink: 0 })) },
    engineer: { label: "Engineer", shapes: () => medal("iron-dark", fill([...gear(12, 12, 8, 7, 5.2), ...circ(12, 12, 2.2)], "wall", { ink: 0.6, evenodd: true })) },
    general: { label: "General", shapes: () => medal("red-deep",
      fill(rect(11.2, 9.4, 1.6, 9.6), "wall", { ink: 0.6 }), fill(circ(12, 19.4, 1.2), "gold", { ink: 0.6 }),
      fill("M12 4C14.8 4 16 6 15.6 8C15.2 9.6 13.8 10.4 12 10.4C10.2 10.4 8.8 9.6 8.4 8C8 6 9.2 4 12 4Z", "gold", { ink: 0.6 }),
      lines("M9.4 6.4H14.6M9 8H15", "gold-dark", 1, { wu: 0.6 })) },
    statesman: { label: "Statesman", shapes: () => medal("slate",
      fill(rect(6.4, 5.6, 11.2, 12.8), "wall", { ink: 0.6 }), lines("M8.4 8.6H15.6M8.4 11H15.6M8.4 13.4H13", "slate", 1, { wu: 0.7 }),
      fill(circ(15.4, 17.2, 2.4), "red", { ink: 0.6 })) },
    merchant: { label: "Merchant", shapes: () => medal("wood-dark",
      fill("M9 7.6L8 5.4H16L15 7.6C18 9.2 19.4 12.4 19 15.4C18.6 18 16 19.5 12 19.5C8 19.5 5.4 18 5 15.4C4.6 12.4 6 9.2 9 7.6Z", "straw", { ink: 0.6 }),
      lines("M9 7.6H15", "wood-dark", 1, { wu: 0.8 }), fill(circ(16.4, 17, 2.6), "gold", { ink: 0.6 })) },
    prophet: { label: "Prophet", shapes: () => medal("bronze-dark",
      lines("M12 3.8V6.8M7.4 5.2L8.8 7.4M16.6 5.2L15.2 7.4", "gold-light", 1, { wu: 1 }),
      fill("M4.6 9.6C7 8.8 9.8 9 12 10.4C14.2 9 17 8.8 19.4 9.6V17.8C17 17 14.2 17.2 12 18.6C9.8 17.2 7 17 4.6 17.8Z", "wall", { ink: 0.6 }),
      lines("M12 10.4V18.6", "bronze", 1, { wu: 0.7 })) },
    athlete: { label: "Athlete", shapes: () => medal("foliage-dark",
      fill(Array.from({ length: 5 }, (_, i) => { const a = (Math.PI * (0.66 + i * 0.15)); return leaf(12 + 6.2 * Math.cos(a), 11.6 + 6.2 * Math.sin(a), 4.4, 2.6, (-a * 180) / Math.PI + 90); }).flat(), "gold", { ink: 0.5 }),
      fill(Array.from({ length: 5 }, (_, i) => { const a = (Math.PI * (0.34 - i * 0.15)); return leaf(12 + 6.2 * Math.cos(a), 11.6 + 6.2 * Math.sin(a), 4.4, 2.6, (-a * 180) / Math.PI - 90); }).flat(), "gold", { ink: 0.5 }),
      fill(circ(12, 11.6, 2.4), "wall", { ink: 0.6 })) },
  },
  culture: {
    dish: { label: "Dish", shapes: () => [
      lines("M9 8.6Q8 6.4 9.4 4.4M13 8.2Q12 6 13.4 4", "rock-light", 1, { wu: 0.9 }),
      fill("M3.4 12H20.6C20.6 16.8 16.8 20.4 12 20.4C7.2 20.4 3.4 16.8 3.4 12Z", "wall", { shade: "round" }),
      lines("M4.6 15.4H19.4", "red", 1, { wu: 1 }),
      fill(ell(12, 12, 8.6, 2.2), "red"), fill(ell(13.2, 11.9, 2.4, 0.9), "wall", { ink: 0 }),
    ] },
    craft: { label: "Craft", shapes: () => [
      fill("M12 2.8C8.2 2.8 5.6 9 5.6 13.6C5.6 18 8.4 21.2 12 21.2C15.6 21.2 18.4 18 18.4 13.6C18.4 9 15.8 2.8 12 2.8Z", "red", { shade: "round" }),
      lines("M6.4 11.2H17.6M5.8 16.2H18.2", "gold", 1, { wu: 1.1 }),
      lines("M6.4 13.8L7.8 12.4 9.2 13.8 10.6 12.4 12 13.8 13.4 12.4 14.8 13.8 16.2 12.4 17.6 13.8", "dark", 1, { wu: 0.7 }),
      fill(leaf(12, 7.4, 3, 1.6, 90), "gold", { ink: 0.4 }),
    ] },
    music: { label: "Music", shapes: () => [
      fill("M11 21C6.6 21 4.6 17.6 5.2 13.6C5.8 9.6 8.6 6.4 12.4 5.4L13.6 2.6 15.6 3.2 14.8 6C18 7.4 19.4 10.6 19 14C18.6 18.4 15.4 21 11 21Z", "wood", { shade: "round" }),
      fill(circ(11.6, 15, 1.7), "dark", { ink: 0 }),
      lines("M9 19.2L13.8 5.8M11 19.8L14.6 6.4M13 19.8L15.6 7.2", "gold-light", 1, { wu: 0.45 }),
    ] },
    rite: { label: "Rite", shapes: () => [
      lines("M5 14.6Q4.2 18.4 3.4 22.4M19 14.6Q19.8 18.4 20.6 22.4", "blue", 1, { wu: 1.3 }),
      lines("M6.4 15.2Q6.2 19 6.8 22.8M17.6 15.2Q17.8 19 17.2 22.8", "gold", 1, { wu: 1.3 }),
      fill(Array.from({ length: 8 }, (_, i) => { const a = Math.PI * (1.04 + i * 0.13); return leaf(12 + 7.6 * Math.cos(a), 14 + 7 * Math.sin(a), 4, 2.4, (-a * 180) / Math.PI + 90); }).flat(), "foliage", { ink: 0.5 }),
      ...[[0.5, "red"], [2, "gold"], [3.5, "red"], [5, "blue-light"], [6.5, "red"]].map(([i, c]) => { const a = Math.PI * (1.04 + i * 0.13); return fill(circ(12 + 7.2 * Math.cos(a), 14 + 6.6 * Math.sin(a), 2), c, { ink: 0.6 }); }),
    ] },
    festival: { label: "Festival", shapes: () => [
      fill(place(FLAME, 2.2, 1.2, 0.82), "amber", { shade: "round" }), fill(place(FLAME_CORE, 2.2, 1.2, 0.82), "gold-light", { ink: 0 }),
      fill(poly(3.4, 20.2, 4.4, 18.6, 20.6, 21.6, 19.6, 23.2), "wood"), fill(poly(20.6, 20.2, 19.6, 18.6, 3.4, 21.6, 4.4, 23.2), "wood-dark"),
      fill([...circ(5.4, 6, 0.6), ...circ(18.8, 4.6, 0.6), ...circ(17.4, 9, 0.5)], "gold", { ink: 0 }),
    ] },
  },
};

/** kind → ids, in display order. */
export const ICON_KINDS = Object.fromEntries(Object.entries(ICONS).map(([k, v]) => [k, Object.keys(v)]));

export function iconFor(kind, id) {
  const def = ICONS[kind]?.[id];
  return def ? { kind, id, label: def.label, shapes: def.shapes() } : null;
}

const diskShape = (role) => fill(circ(12, 12, 11.6), role, { ink: 0.8 });

/** Draw an icon centred at (x, y), `size` user units across. */
export function drawKitIcon(ctx, kind, id, x, y, size, { disk = null } = {}) {
  const icon = iconFor(kind, id);
  if (!icon || !(size > 0)) return false;
  const k = size / 24;
  const upx = bucketPx(deviceScale(ctx) * k, { min: 0.4, max: 24 });
  const spr = getSprite(`kit-icon:${kind}:${id}:${disk || ""}`, upx, { x0: -0.6, y0: -0.6, x1: 24.6, y1: 24.6 },
    (g, u) => paintShapes(g, u, disk ? [diskShape(disk), ...icon.shapes] : icon.shapes, { inkMin: 0.5 }));
  drawSprite(ctx, spr, x - size / 2, y - size / 2, k);
  return true;
}

const escAttr = (s) => String(s).replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" })[c]);
let svgSeq = 0;

/** The icon as an inline SVG string, `size` css px square (same shapes, shadow and outline). */
export function kitIconSVG(kind, id, { size = 24, title = "", disk = null } = {}) {
  const icon = iconFor(kind, id);
  if (!icon) return "";
  const unit = 24 / size; // svg units per css px
  const inkW = (w) => r2(Math.max(1.1 * w * unit, 0.5 * w));
  const out = [];
  if (title) out.push(`<title>${escAttr(title)}</title>`);
  for (const sh of disk ? [diskShape(disk), ...icon.shapes] : icon.shapes) {
    const d = toSvgPath(sh.d);
    if (sh.fill) {
      out.push(`<path d="${d}" fill="${color(sh.fill)}"${sh.evenodd ? ' fill-rule="evenodd"' : ""}/>`);
      if (sh.shade) {
        const id2 = `kit${++svgSeq}`, [x0, y0, x1, y1] = bounds(sh.d), w = x1 - x0, h = y1 - y0;
        const wash = sh.shade === "round"
          ? `<ellipse cx="${r2(x0 + w * 1.04)}" cy="${r2(y0 + h * 0.6)}" rx="${r2(w * 0.5)}" ry="${r2(h * 0.8)}" fill="${SHADOW}"/><ellipse cx="${r2(x0 + w * 0.32)}" cy="${r2(y0 + h * 0.42)}" rx="${r2(w * 0.09)}" ry="${r2(h * 0.2)}" fill="${LIGHT}"/>`
          : `<rect x="${r2(x0 + w * 0.7)}" y="${r2(y0)}" width="${r2(w * 0.31)}" height="${r2(h)}" fill="${SHADOW}"/>`;
        out.push(`<clipPath id="${id2}"><path d="${d}"/></clipPath><g clip-path="url(#${id2})">${wash}</g>`);
      }
    }
    if (sh.stroke) out.push(`<path d="${d}" fill="none" stroke="${color(sh.stroke)}" stroke-width="${r2(sh.wu ?? (sh.w ?? 1) * unit)}"/>`);
    const ink = sh.ink ?? (sh.fill ? 1 : 0);
    if (ink > 0) out.push(`<path d="${d}" fill="none" stroke="${INK}" stroke-width="${inkW(ink)}"/>`);
  }
  const a11y = title ? `role="img" aria-label="${escAttr(title)}"` : 'aria-hidden="true" focusable="false"';
  return `<svg class="kit-icon" xmlns="http://www.w3.org/2000/svg" viewBox="-0.6 -0.6 25.2 25.2" width="${size}" height="${size}" stroke-linecap="round" stroke-linejoin="round" ${a11y}>${out.join("")}</svg>`;
}
