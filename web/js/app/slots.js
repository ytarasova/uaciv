// What a visitor reads when the data has no value. `null` means "no data" (docs/DATA_CONTRACTS.md), so a slot without
// a value is left out rather than printed as "null", "NaN" or "()", and a rank counts only the rows that have the
// value. No imports, so tests/js/slots.test.mjs can run it under Node.

/** True for a number the data actually gives (not null, not NaN). */
export const hasValue = (v) => typeof v === "number" && Number.isFinite(v);

/** "Unemployment (2021)", or just "Unemployment" when there is no note: never "Unemployment ()". */
export const withNote = (label, note) => (note == null || note === "" ? label : `${label} (${note})`);

/** How many of `rows` have a value for `get(row)`: what "#3 of N" counts. */
export const countValued = (rows, get) => (rows || []).reduce((n, r) => n + (hasValue(get(r)) ? 1 : 0), 0);

/** A rank, list of extremes or chart is worth showing only when at least two rows have the value. */
export const enoughToRank = (n) => n >= 2;

/** A row's own year where it differs from the year of the figures around it (Crimea's 2014 count among 2022's). */
export const ownYear = (year, mainYear) => (year != null && year !== "" && String(year) !== String(mainYear ?? "") ? year : null);

/** "1 point", "2 points". */
export const plural = (n, one, many = `${one}s`) => `${n.toLocaleString("en-US")} ${n === 1 ? one : many}`;
