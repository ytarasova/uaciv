// Signature animals from animals.json (docs/DATA_CONTRACTS.md): one animal per region, with its art-kit icon, its
// record count and a one-line text. Used by the region panel, the map's Wildlife layer tooltip and the Land advisor; an
// edition without animals.json shows none of it. The icon stands for the region, never for where an animal was seen.
import { defaults, txt } from "../app/text.js";
import { esc } from "../app/escape.js";
import { kitIconSVG } from "../render/art/kit-icons.js";

defaults({
  "wildlife.title": "Wildlife",
  "wildlife.signature": "Signature animal",
  "wildlife.records": "{n} records, {from}–{to}",
  "wildlife.red_data_book": "Red Data Book",
  "wildlife.sensitive": "Sensitive: {why}",
});

/** The animals.json entry of region `abbr`, or null. */
export const animalOf = (doc, abbr) => doc?.regions?.[abbr] || null;

const fmt = (n) => Number(n).toLocaleString("en-US");

/** The record line: "503 records, 1990–2021". */
export const recordsText = (doc, a) => txt("wildlife.records", { n: fmt(a.records), from: doc?.years?.[0] ?? "", to: doc?.years?.[1] ?? "" });

/** The badges: Red Data Book, and why a species is sensitive when it is not on the book. */
export function badges(a) {
  const out = [];
  if (a.red_data_book) out.push(`<span class="cu-badge wl-rdb" title="${esc(a.sensitive_why || "")}">${esc(txt("wildlife.red_data_book"))}</span>`);
  else if (a.sensitive && a.sensitive_why) out.push(`<span class="cu-badge wl-sens">${esc(txt("wildlife.sensitive", { why: a.sensitive_why }))}</span>`);
  return out.join(" ");
}

/** A region's panel block: "Signature animal: …", its line, its records and where the icon stands. */
export function animalHtml(doc, abbr) {
  const a = animalOf(doc, abbr);
  if (!a) return "";
  return `<ul class="cu-list"><li class="cu-item">
    <span class="cu-ico">${kitIconSVG("animal", a.icon, { size: 26, title: a.name })}</span>
    <span class="cu-body"><b class="cu-name">${esc(txt("wildlife.signature"))}: ${esc(a.name)}</b> <i class="muted">${esc(a.species)}</i> ${badges(a)}
      <span class="cu-text">${esc(a.text)}</span>
      <span class="cu-text muted">${esc(recordsText(doc, a))} · ${esc(doc.credit || "")}</span></span>
  </li></ul><p class="muted cu-note">${esc(doc.placement || "")}</p>`;
}
