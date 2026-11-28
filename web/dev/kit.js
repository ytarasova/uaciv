// Art kit page: every kit part, every motif of the shared library (data/motifs.json) on map hexes at four zooms beside
// its neighbours and on its own with its reference photo, every data-row icon at 16, 24 and 48 px, and skylines made
// from OSM building tags. Drawn by the real modules (render/art/kit.js, kit-icons.js, skyline.js, sites.js), so a
// change shows on reload. Open http://127.0.0.1:8765/dev/kit.html.
import { PARTS, TIERS, partShapes, paintShapes, bounds, loadMotifLibrary, motifIds, motifSpec, lintMotif, drawParts } from "../js/render/art/kit.js";
import { ICON_KINDS, iconFor, drawKitIcon, kitIconSVG } from "../js/render/art/kit-icons.js";
import { skylineFromBuildings } from "../js/render/art/skyline.js";
import { drawWonder, MOTIF_LABELS } from "../js/render/art/sites.js";
import { SITE_RULES } from "../js/ext/layers/model.js";

const DPR = Math.min(2, window.devicePixelRatio || 1);
const RPX = [8, 14, 28, 60]; // hex radius in css px: far, mid, near, close (as in art.html)
const R = 25;
const GRASS = "rgb(150,170,92)";
const dim = () => getComputedStyle(document.body).getPropertyValue("--ink-dim").trim() || "#b9ab88";
const esc = (s) => String(s).replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" })[c]);
const commons = (file) => `https://commons.wikimedia.org/wiki/${encodeURI(file.replace(/ /g, "_"))}`;

function makeCanvas(host, w, h, wrap = true) {
  const cv = document.createElement("canvas");
  cv.width = Math.ceil(w * DPR); cv.height = Math.ceil(h * DPR);
  cv.style.width = `${w}px`; cv.style.height = `${h}px`;
  if (wrap) {
    const d = document.createElement("div");
    d.className = "scroll";
    d.appendChild(cv);
    host.appendChild(d);
  } else host.appendChild(cv);
  const ctx = cv.getContext("2d");
  ctx.setTransform(DPR, 0, 0, DPR, 0, 0);
  return ctx;
}
function section(id, title, text) {
  const s = document.createElement("section");
  s.id = id;
  s.innerHTML = `<h2>${title}</h2>${text ? `<p>${text}</p>` : ""}`;
  document.getElementById("gallery").appendChild(s);
  return s;
}
function label(ctx, str, x, y, align = "center") {
  ctx.setTransform(DPR, 0, 0, DPR, 0, 0);
  ctx.font = "10.5px -apple-system, system-ui, sans-serif";
  ctx.fillStyle = dim();
  ctx.textAlign = align;
  ctx.textBaseline = "middle";
  ctx.fillText(str, x, y);
}
function hex(ctx, x, y, r, fill = GRASS) {
  ctx.beginPath();
  for (let j = 0; j < 6; j++) {
    const a = ((60 * j - 30) * Math.PI) / 180;
    j ? ctx.lineTo(x + r * Math.cos(a), y + r * Math.sin(a)) : ctx.moveTo(x + r * Math.cos(a), y + r * Math.sin(a));
  }
  ctx.closePath();
  ctx.fillStyle = fill;
  ctx.fill();
  ctx.strokeStyle = "rgba(0,0,0,.2)";
  ctx.lineWidth = 1;
  ctx.stroke();
}

// --- parts ------------------------------------------------------------------------------------------------------

function renderParts() {
  const sec = section("parts", "Parts",
    "Every part of <code>render/art/kit.js</code> with its default parameters, fitted to its cell, at close zoom (large) and far zoom (small). " +
    "The kit applies the palette, the ink outline, the shadow on the right and the light on the left.");
  const names = Object.keys(PARTS), cw = 132, ch = 150;
  const per = Math.max(1, Math.floor((Math.min(window.innerWidth, 1800) - 60) / cw));
  const ctx = makeCanvas(sec, per * cw + 8, Math.ceil(names.length / per) * ch + 8);
  names.forEach((name, k) => {
    const px = (k % per) * cw + 4, py = Math.floor(k / per) * ch + 4;
    const shapes = partShapes({ part: name }, 3);
    const b = shapes.reduce((a, sh) => { const c = bounds(sh.d); return [Math.min(a[0], c[0]), Math.min(a[1], c[1]), Math.max(a[2], c[2]), Math.max(a[3], c[3])]; }, [Infinity, Infinity, -Infinity, -Infinity]);
    const clipped = shapes.some((sh) => sh.clip);
    if (clipped) { b[0] = -1; b[1] = Math.min(b[1], 0); b[2] = 1; b[3] = 0.72; }
    const s = Math.min((cw - 30) / (b[2] - b[0] || 1), (ch - 56) / (b[3] - b[1] || 1), 120);
    ctx.fillStyle = "rgba(150,170,92,.35)";
    ctx.fillRect(px, py, cw - 6, ch - 20);
    const draw = (scale, ox, oy, tier) => {
      ctx.setTransform(DPR * scale, 0, 0, DPR * scale, DPR * (ox - ((b[0] + b[2]) / 2) * scale), DPR * (oy - b[3] * scale));
      paintShapes(ctx, DPR * scale, partShapes({ part: name }, tier));
    };
    draw(s, px + (cw - 6) / 2 - 10, py + ch - 46, 3);
    draw(s * 0.28, px + cw - 24, py + ch - 28, 0);
    label(ctx, `${PARTS[name].label} · ${name}`, px + (cw - 6) / 2, py + ch - 10);
  });
}

// --- motifs on the map ---------------------------------------------------------------------------------------------

const NEIGHBOURS = ["quarter", "brickhall"]; // hand-painted motifs of the Ukraine edition, for comparison

function renderMotifRows(ids) {
  const sec = section("motifs", "Motifs on the map",
    "Every kit motif on adjacent hexes at the four zoom tiers, at the size the map draws wonders (<code>SITE_RULES.wonder</code>), " +
    `beside its neighbours; the first ${NEIGHBOURS.length} are hand-painted motifs (${NEIGHBOURS.map((m) => MOTIF_LABELS[m]).join(", ")}) for comparison.`);
  const row = [...NEIGHBOURS, ...ids];
  for (const Rpx of RPX) {
    const h = document.createElement("div");
    h.className = "tier";
    h.innerHTML = `<h3>${TIERS[RPX.indexOf(Rpx)]} · R ${Rpx}px</h3>`;
    sec.appendChild(h);
    const W = Math.sqrt(3) * Rpx, colW = Math.max(W, 20);
    const per = Math.max(1, Math.floor((Math.min(window.innerWidth, 1800) - 60) / colW));
    const rows = Math.ceil(row.length / per), rowH = Rpx * 1.5;
    const ctx = makeCanvas(h, per * colW + colW / 2 + 12, rows * rowH + Rpx * 2.6 + (Rpx >= 28 ? 16 * rows : 0));
    const s = Rpx / R;
    row.forEach((id, k) => {
      const r = Math.floor(k / per), c = k % per;
      const x = 8 + colW * (c + 0.5 + (r % 2) * 0.5), y = Rpx * 1.3 + r * (rowH + (Rpx >= 28 ? 16 : 0));
      ctx.setTransform(DPR, 0, 0, DPR, 0, 0);
      hex(ctx, x, y, Rpx);
      const size = SITE_RULES.wonder.size(1, Rpx);
      ctx.setTransform(DPR * s, 0, 0, DPR * s, DPR * x, DPR * y);
      drawWonder(ctx, motifSpec(id)?.kind || "landmark", 0, 0, size / s, { motif: id, rank: 9 });
      if (Rpx >= 60) label(ctx, id, x, y + Rpx * 0.95);
    });
  }
}

function renderSheet(ids) {
  const sec = section("sheet", "Motif sheet",
    "Each kit motif at the four zoom sizes, with its reference (a public-domain or CC0 photo or print on Wikimedia Commons, looked at, never traced) and the lint result.");
  const cards = document.createElement("div");
  cards.className = "cards";
  sec.appendChild(cards);
  for (const id of ids) {
    const spec = motifSpec(id);
    const card = document.createElement("div");
    card.className = "card";
    const problems = lintMotif(spec);
    card.innerHTML = `<h4>${esc(spec.label)} <code>${esc(id)}</code></h4>`;
    cards.appendChild(card);
    const sizes = RPX.map((Rpx) => SITE_RULES.wonder.size(1, Rpx));
    const ctx = makeCanvas(card, sizes.reduce((a, b) => a + b + 10, 0) + 6, sizes[3] * 1.25 + 6, false);
    let x = 6;
    for (const sz of sizes) {
      ctx.setTransform(DPR, 0, 0, DPR, 0, 0);
      drawWonder(ctx, spec.kind || "landmark", x + sz / 2, 4 + sz * 0.62 + (sizes[3] - sz) * 0.62, sz, { motif: id, rank: 9 });
      x += sz + 10;
    }
    const ref = spec.ref ? `Drawn from <a href="${commons(spec.ref.file)}" target="_blank" rel="noopener">${esc(spec.ref.file)}</a> (${esc(spec.ref.license)}), ${esc(spec.ref.of || "")}.` : "Re-expressed from the hand-painted motif of the same name.";
    card.insertAdjacentHTML("beforeend", `<p>${ref}</p><p>${spec.parts.length} parts · ${problems.length ? `<span class="bad">${esc(problems.join("; "))}</span>` : '<span class="ok">lint clean</span>'}</p>`);
  }
}

// --- icons ---------------------------------------------------------------------------------------------------------

function renderIcons() {
  const sec = section("icons", "Icons from data rows",
    "<code>render/art/kit-icons.js iconFor(kind, id)</code>: resources, animals, Great People classes and kinds of culture, drawn with the kit on canvas at 16, 24 and 48 px, on a disk at 24 px, then as inline SVG (<code>kitIconSVG</code>) at 24 px.");
  for (const [kind, ids] of Object.entries(ICON_KINDS)) {
    const h = document.createElement("div");
    h.className = "tier";
    h.innerHTML = `<h3>${kind} <span class="muted">${ids.length} icons</span></h3>`;
    sec.appendChild(h);
    const colW = 140, rowH = 74;
    const per = Math.max(1, Math.floor((Math.min(window.innerWidth, 1800) - 60) / colW));
    const ctx = makeCanvas(h, per * colW + 8, Math.ceil(ids.length / per) * rowH + 6);
    ids.forEach((id, k) => {
      const x0 = (k % per) * colW + 6, y0 = Math.floor(k / per) * rowH + 4;
      ctx.setTransform(DPR, 0, 0, DPR, 0, 0);
      let x = x0;
      for (const sz of [16, 24, 48]) { drawKitIcon(ctx, kind, id, x + sz / 2, y0 + 50 - sz / 2, sz); x += sz + 5; }
      drawKitIcon(ctx, kind, id, x + 12, y0 + 38, 24, { disk: "stone-dim" });
      label(ctx, iconFor(kind, id).label, x0, y0 + 62, "left");
    });
    const svgs = document.createElement("div");
    svgs.className = "scroll svgrow";
    svgs.innerHTML = ids.map((id) => kitIconSVG(kind, id, { size: 24, title: iconFor(kind, id).label })).join("");
    h.appendChild(svgs);
  }
}

// --- skylines ------------------------------------------------------------------------------------------------------

const SAMPLE_CITIES = {
  "Orthodox centre": [
    { building: "cathedral", amenity: "place_of_worship", denomination: "ukrainian_orthodox", "roof:shape": "onion", "roof:colour": "gold", height: "40" },
    { building: "church", "roof:shape": "onion", "roof:colour": "green", height: "26" },
    { building: "apartments", "building:levels": "5", "roof:shape": "hipped" }, { building: "house" }, { building: "yes", "building:levels": "3", "roof:shape": "gabled" },
  ],
  "Old town": [
    { building: "church", amenity: "place_of_worship", denomination: "roman_catholic", height: "58" },
    { building: "yes", "building:levels": "4", "roof:shape": "gabled", "building:colour": "yellow" },
    { building: "yes", "building:levels": "3", "roof:shape": "hipped", "building:colour": "blue" },
    { building: "yes", "building:levels": "4", "roof:shape": "dome", "roof:colour": "green" },
  ],
  "Industrial city": [
    { building: "apartments", "building:levels": "16" }, { building: "apartments", "building:levels": "9" }, { building: "industrial" },
    { building: "office", height: "70" }, { building: "church", "roof:shape": "onion" },
  ],
  "Village": [{ building: "house" }, { building: "house", "roof:colour": "blue" }, { building: "church", "roof:shape": "onion", "roof:colour": "blue" }],
};

function renderSkylines() {
  const sec = section("skylines", "Skylines from OSM building tags",
    "<code>render/art/skyline.js skylineFromBuildings(tags)</code> picks kit parts for a city hex's notable buildings: onion roofs give domes in their roof colour, tall blocks give modern blocks, pitched roofs give roofs. Shown at three sizes.");
  const names = Object.keys(SAMPLE_CITIES);
  const ctx = makeCanvas(sec, names.length * 260 + 10, 190);
  names.forEach((name, k) => {
    const parts = skylineFromBuildings(SAMPLE_CITIES[name]);
    const x0 = k * 260 + 10;
    ctx.setTransform(DPR, 0, 0, DPR, 0, 0);
    ctx.fillStyle = "rgba(150,170,92,.35)";
    ctx.fillRect(x0, 4, 250, 160);
    drawParts(ctx, `sample:${k}`, parts, x0 + 82, 118, 150);
    drawParts(ctx, `sample:${k}`, parts, x0 + 190, 128, 60);
    drawParts(ctx, `sample:${k}`, parts, x0 + 232, 140, 30);
    label(ctx, `${name} · ${parts.length} parts`, x0 + 125, 176);
  });
}

// --- go ------------------------------------------------------------------------------------------------------------

async function renderAll() {
  const main = document.getElementById("gallery");
  main.innerHTML = '<p class="muted" id="status">Rendering…</p>';
  const t0 = performance.now();
  try {
    await loadMotifLibrary();
  } catch (err) {
    main.insertAdjacentHTML("beforeend", `<p class="err">motifs.json failed to load: ${esc(err.message || err)}</p>`);
  }
  const ids = motifIds();
  for (const step of [renderParts, () => renderMotifRows(ids), () => renderSheet(ids), renderIcons, renderSkylines]) {
    try {
      step();
    } catch (err) {
      console.error(err);
      main.insertAdjacentHTML("beforeend", `<p class="err">${esc(err.message || err)}</p>`);
    }
  }
  document.getElementById("status").textContent = `${Object.keys(PARTS).length} parts, ${ids.length} motifs, ${Object.values(ICON_KINDS).flat().length} icons · rendered in ${Math.round(performance.now() - t0)} ms · device pixel ratio ${DPR}.`;
  document.body.dataset.ready = "1";
}

document.getElementById("opt-light")?.addEventListener("change", (e) => { document.body.classList.toggle("light", e.target.checked); renderAll(); });
document.getElementById("btn-reload")?.addEventListener("click", () => location.reload());
renderAll();
