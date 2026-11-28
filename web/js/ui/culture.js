// Regional culture from culture.json (docs/DATA_CONTRACTS.md): a region's dishes, crafts, music, rites and festivals,
// each with its kind's art-kit icon, one line of text and a status badge that links its source. Used by the region
// panel, the City View and the Culture advisor; an edition without culture.json shows none of it.
import { defaults, txt } from "../app/text.js";
import { esc, parseSafeUrl } from "../app/escape.js";
import { kitIconSVG } from "../render/art/kit-icons.js";

defaults({
  "culture.title": "Culture",
  "culture.region_title": "Culture of {region}",
  "culture.national": "Across the country",
  "culture.badge.unesco": "UNESCO",
  "culture.badge.national_list": "National list No. {no}",
  "culture.badge.selected": "Selected by this project",
});

/** The entries culture.json gives region `abbr` (official first, then any selected picks). */
export const cultureOf = (doc, abbr) => doc?.regions?.[abbr] || [];

function badge(e) {
  const label = txt(`culture.badge.${e.status}`, { no: e.ref?.list_no ?? "" });
  const url = parseSafeUrl(e.ref?.url);
  const cls = `cu-badge cu-${esc(e.status)}`;
  const tip = esc(e.ref?.title || label);
  return url
    ? `<a class="${cls}" href="${esc(url.href)}" target="_blank" rel="noopener noreferrer" title="${tip}">${esc(label)}</a>`
    : `<span class="${cls}" title="${tip}">${esc(label)}</span>`;
}

/** A list of entries: icon, name, one line, badge. */
export function cultureList(entries) {
  return `<ul class="cu-list">${entries.map((e) => `<li class="cu-item">
    <span class="cu-ico">${kitIconSVG("culture", e.kind, { size: 22, title: e.kind.charAt(0).toUpperCase() + e.kind.slice(1) })}</span>
    <span class="cu-body"><b class="cu-name">${esc(e.name)}</b> ${badge(e)}<span class="cu-text">${esc(e.text)}</span></span>
  </li>`).join("")}</ul>`;
}

/** The national elements as one compact line: icon and name, the text in the tooltip. */
export function nationalLine(doc) {
  const list = doc?.national || [];
  if (!list.length) return "";
  return `<p class="cu-national"><span class="cu-nat-h">${esc(txt("culture.national"))}:</span> ${list.map((e) =>
    `<span class="cu-chip" title="${esc(e.text)}">${kitIconSVG("culture", e.kind, { size: 16 })}${esc(e.name)}</span>`).join(" ")}</p>`;
}

/** A region's whole culture block (its entries, then the national line), or "" when it has none. */
export function cultureHtml(doc, abbr) {
  const entries = cultureOf(doc, abbr);
  return entries.length ? cultureList(entries) + nationalLine(doc) : "";
}
