// Great People from people.json (docs/DATA_CONTRACTS.md): for a region or a city, its people, each with a medallion
// (a portrait kept with the site, or the class's art-kit icon), name, years, class badge, one line, a note where the
// person is contested, and up to two works. Used by the region panel, the City View and the Culture advisor; an
// edition without people.json shows none of it. The cards carry no method notes or per-picture credits: the rule and
// the picture credits are said once, in the Culture advisor's Great People section.
import { defaults, txt } from "../app/text.js";
import { esc, parseSafeUrl } from "../app/escape.js";
import { EDITION_URL } from "../app/edition.js";
import { kitIconSVG } from "../render/art/kit-icons.js";

defaults({
  "people.title": "Great People",
  "people.region_title": "Great People of {region}",
  "people.city_title": "Great People born in {city}",
  "people.none": "No Great People on record for this place.",
  "people.wikipedias_tip": "Wikipedia articles in {n} languages",
  "people.invention": "invention",
  "people.credits": "Picture credits",
  "people.credits_note": "Portraits and paintings from Wikimedia Commons; each links its page there.",
});

const CLASS = /^[a-z]+$/;
const LOCAL_IMG = /^people\/[A-Za-z0-9_-]+\.jpg$/;

/** The people.json records for `ids` (a region's or a city's list). */
export const peopleOf = (doc, ids) => (ids || []).map((q) => doc?.people?.[q]).filter(Boolean);
export const regionPeople = (doc, abbr) => peopleOf(doc, doc?.regions?.[abbr]);
export const cityPeople = (doc, id) => peopleOf(doc, doc?.cities?.[id]);

const label = (cls) => cls.charAt(0).toUpperCase() + cls.slice(1);
const img = (pic, cls, alt) => LOCAL_IMG.test(pic?.file || "")
  ? `<img class="gp-img ${cls}" src="${esc(new URL(pic.file, EDITION_URL).href)}" alt="${esc(alt)}" loading="lazy" decoding="async">`
  : "";

function medal(p) {
  const cls = CLASS.test(p.class || "") ? p.class : "statesman";
  return img(p.portrait, "gp-face", p.name)
    || kitIconSVG("person", cls, { size: 34, title: label(cls) });
}

function works(p) {
  if (!p.works?.length) return "";
  return `<ul class="gp-works">${p.works.map((w) => `<li>${img(w.image, "gp-work-img", w.name)}<span><i>${esc(w.name)}</i>${w.year != null ? ` (${esc(w.year)})` : ""}${w.kind === "invention" ? ` · ${esc(txt("people.invention"))}` : ""}</span></li>`).join("")}</ul>`;
}

/** A list of people: medallion, name and years, class badge, one line, note, works. */
export function peopleList(list) {
  return `<ul class="gp-list">${list.map((p) => {
    const cls = CLASS.test(p.class || "") ? p.class : "";
    return `<li class="gp-item">
    <span class="gp-medal">${medal(p)}</span>
    <span class="gp-body"><b class="gp-name" title="${esc(txt("people.wikipedias_tip", { n: p.sitelinks ?? "" }))}">${esc(p.name)}</b> <span class="gp-years">${esc(p.years || "")}</span>
      ${cls ? `<span class="gp-badge gp-${cls}">${esc(label(cls))}</span>` : ""}
      <span class="gp-text">${esc(p.text)}</span>
      ${p.note ? `<span class="gp-note">${esc(p.note)}</span>` : ""}
      ${works(p)}</span>
  </li>`;
  }).join("")}</ul>`;
}

/** A region's Great People block, or "" when it has none. */
export function regionPeopleHtml(doc, abbr) {
  const list = regionPeople(doc, abbr);
  return list.length ? peopleList(list) : "";
}

/** Every picture's credit, once: the person or work, its author where the licence names one, and its licence, each
 * linking its Commons page. */
export function creditsHtml(doc) {
  const rows = [];
  for (const p of Object.values(doc?.people || {})) {
    if (p.portrait) rows.push([p.name, p.portrait]);
    for (const w of p.works || []) if (w.image) rows.push([w.name, w.image]);
  }
  if (!rows.length) return "";
  rows.sort((a, b) => a[0].localeCompare(b[0]));
  const items = rows.map(([name, pic]) => {
    const url = parseSafeUrl(pic.url);
    const text = esc(`${name}: ${pic.author ? `${pic.author}, ` : ""}${pic.licence || ""}`);
    return `<li>${url ? `<a href="${esc(url.href)}" target="_blank" rel="noopener noreferrer">${text}</a>` : text}</li>`;
  }).join("");
  return `<details class="gp-credits"><summary>${esc(txt("people.credits"))} (${rows.length})</summary><p class="adv-note">${esc(txt("people.credits_note"))}</p><ul>${items}</ul></details>`;
}
