"""Generate compact Natural Earth world country outlines for the All Ports atlas view.

Reads the archived Natural Earth 1:50m admin-0 GeoJSON in data/raw/canada/admin_0_countries.json
and writes a lightweight web/data/world-outlines.json (standard library only, deterministic output). Ukraine and
Russia are redrawn from Natural Earth's 1:10m Ukraine point-of-view file when it is cached
(data/raw/ukraine/admin_0_countries_ukr.json, from pipeline.ukraine), so Crimea is drawn in Ukraine.

Each country's `center` is where the world map draws its name and pans to. It is the centre of the bounding box
of the country's largest polygon, unless that point falls off the drawn country (Vietnam's is in Laos, Norway's in
Sweden), when it is the point of the largest drawn ring farthest from its edges instead.

Usage:
    uv run python -m pipeline.build_world_outlines
"""

from __future__ import annotations

import heapq
import json
import math
from pathlib import Path

from .core.paths import ROOT, WEB

SRC = ROOT / "data" / "raw" / "canada" / "admin_0_countries.json"
OUT = WEB / "data" / "world-outlines.json"
# Ukraine and Russia come from Natural Earth's Ukraine point-of-view file (cached by pipeline.ukraine), so the world
# map, like the Ukraine edition, draws Crimea in Ukraine (docs/UKRAINE.md, rule 1).
POV_SRC = ROOT / "data" / "raw" / "ukraine" / "admin_0_countries_ukr.json"
POV_CODES = ("UA", "RU")
POV_NOTE = ("Natural Earth 1:50m Admin 0 Countries (public domain); Ukraine and Russia from Natural Earth 1:10m "
            "Admin 0 Countries, Ukraine point of view (public domain)")

# Simplification tolerance in degrees (~0.22° ≈ 24 km at equator) and minimum ring area (deg²).
EPS_DEG = 0.22
MIN_RING_AREA = 0.04
MIN_LAT = -60.0  # omit Antarctica for a balanced world atlas framing
MAX_LAT = 84.0


def _perp_dist(px: float, py: float, x1: float, y1: float, x2: float, y2: float) -> float:
    dx, dy = x2 - x1, y2 - y1
    if dx == 0.0 and dy == 0.0:
        return math.hypot(px - x1, py - y1)
    t = max(0.0, min(1.0, ((px - x1) * dx + (py - y1) * dy) / (dx * dx + dy * dy)))
    return math.hypot(px - (x1 + t * dx), py - (y1 + t * dy))


def _rdp(pts: list[tuple[float, float]], eps: float) -> list[tuple[float, float]]:
    if len(pts) <= 3:
        return pts
    stack = [(0, len(pts) - 1)]
    keep = [False] * len(pts)
    keep[0] = keep[-1] = True
    while stack:
        a, b = stack.pop()
        x1, y1 = pts[a]
        x2, y2 = pts[b]
        best_i, best_d = -1, -1.0
        for i in range(a + 1, b):
            d = _perp_dist(pts[i][0], pts[i][1], x1, y1, x2, y2)
            if d > best_d:
                best_d = d
                best_i = i
        if best_d > eps and best_i >= 0:
            keep[best_i] = True
            stack.append((a, best_i))
            stack.append((best_i, b))
    return [p for p, k in zip(pts, keep) if k]


def _ring_area(pts: list[tuple[float, float]]) -> float:
    s = 0.0
    for i in range(len(pts)):
        x1, y1 = pts[i]
        x2, y2 = pts[(i + 1) % len(pts)]
        s += x1 * y2 - x2 * y1
    return abs(s) * 0.5


def _ring_bbox_center(pts: list[tuple[float, float]]) -> tuple[float, float]:
    xs = [p[0] for p in pts]
    ys = [p[1] for p in pts]
    return ((min(xs) + max(xs)) / 2.0, (min(ys) + max(ys)) / 2.0)


def _in_ring(x: float, y: float, flat: list[float]) -> bool:
    """Whether (x, y) is inside a drawn ring, given as a flat [lon, lat, lon, lat, ...] list (even-odd rule)."""
    inside = False
    n = len(flat) // 2
    for i in range(n):
        j = (i + 1) % n
        x1, y1, x2, y2 = flat[2 * i], flat[2 * i + 1], flat[2 * j], flat[2 * j + 1]
        if (y1 > y) != (y2 > y) and x < (x2 - x1) * (y - y1) / (y2 - y1) + x1:
            inside = not inside
    return inside


def _pole_of_inaccessibility(flat: list[float], precision: float = 0.02) -> tuple[float, float]:
    """The point inside a ring farthest from its edges, found by splitting cells best first (the polylabel method).
    Longitudes are scaled by the cosine of the ring's middle latitude, so distances are roughly true on the ground."""
    xs, ys = flat[0::2], flat[1::2]
    min_x, max_x, min_y, max_y = min(xs), max(xs), min(ys), max(ys)
    kx = math.cos(math.radians((min_y + max_y) / 2.0))
    reach = math.hypot(kx, 1.0)  # a cell's half-size times this is its centre's distance to a corner
    n = len(xs)

    def depth(x: float, y: float) -> float:
        d = min(_perp_dist(x * kx, y, xs[i] * kx, ys[i], xs[(i + 1) % n] * kx, ys[(i + 1) % n]) for i in range(n))
        return d if _in_ring(x, y, flat) else -d

    best_x, best_y = (min_x + max_x) / 2.0, (min_y + max_y) / 2.0
    best_d = depth(best_x, best_y)
    size = min(max_x - min_x, max_y - min_y)
    if size <= 0.0:
        return best_x, best_y
    heap: list[tuple[float, float, float, float, float]] = []

    def push(x: float, y: float, half: float) -> None:
        d = depth(x, y)
        heapq.heappush(heap, (-(d + half * reach), x, y, half, d))

    x = min_x
    while x < max_x:
        y = min_y
        while y < max_y:
            push(x + size / 2.0, y + size / 2.0, size / 2.0)
            y += size
        x += size
    while heap:
        _, x, y, half, d = heapq.heappop(heap)
        if d > best_d:
            best_x, best_y, best_d = x, y, d
        if d + half * reach - best_d <= precision:
            continue
        half /= 2.0
        for dx in (-half, half):
            for dy in (-half, half):
                push(x + dx, y + dy, half)
    return best_x, best_y


def _label_point(center: list[float], rings: list[list[float]]) -> list[float]:
    """Keep the box centre if it is on one of the country's drawn rings, else move it inside the largest one."""
    if any(_in_ring(center[0], center[1], ring) for ring in rings):
        return center
    ring = max(rings, key=lambda r: _ring_area(list(zip(r[0::2], r[1::2]))))
    if _ring_area(list(zip(ring[0::2], ring[1::2]))) == 0.0:
        return center  # a sliver with no inside at this scale, such as Andorra
    x, y = _pole_of_inaccessibility(ring)
    for digits in (1, 2):
        point = [round(x, digits), round(y, digits)]
        if _in_ring(point[0], point[1], ring):
            return point
    return [round(x, 3), round(y, 3)]


def _country_code(props: dict) -> str:
    for key in ("ISO_A2_EH", "ISO_A2", "WB_A2", "ADM0_A3"):
        val = str(props.get(key) or "").strip()
        if val and val != "-99":
            return val
    return str(props.get("NAME") or "XX")


def _extract_polygons(geom: dict) -> list[list[tuple[float, float]]]:
    gtype = geom.get("type")
    coords = geom.get("coordinates") or []
    rings: list[list[tuple[float, float]]] = []
    if gtype == "Polygon" and coords:
        rings.append([(float(x), float(y)) for x, y in coords[0]])
    elif gtype == "MultiPolygon":
        for poly in coords:
            if poly and poly[0]:
                rings.append([(float(x), float(y)) for x, y in poly[0]])
    return rings


def _clean_ring(pts: list[tuple[float, float]]) -> list[float]:
    if len(pts) >= 2 and pts[0] == pts[-1]:
        pts = pts[:-1]
    if len(pts) < 3:
        return []
    # Clamp latitudes to the atlas frame and simplify.
    clamped = [(max(-180.0, min(180.0, x)), max(MIN_LAT, min(MAX_LAT, y))) for x, y in pts]
    simp = _rdp(clamped, EPS_DEG)
    if len(simp) < 3:
        simp = clamped[:3]
    flat: list[float] = []
    last_x = last_y = None
    for x, y in simp:
        rx, ry = round(x, 1), round(y, 1)
        if rx == last_x and ry == last_y:
            continue
        flat.extend((rx, ry))
        last_x, last_y = rx, ry
    return flat if len(flat) >= 6 else []


def _collect(features: list[dict], codes: set[str] | None = None) -> dict[str, dict]:
    """{code: country entry} from Natural Earth admin-0 features (only `codes`, when given)."""
    by_code: dict[str, dict] = {}
    for feat in features:
        props = feat.get("properties") or {}
        code = _country_code(props)
        if code == "AQ" or (codes is not None and code not in codes):
            continue
        geom = feat.get("geometry") or {}
        rings_raw = _extract_polygons(geom)
        if not rings_raw:
            continue
        scored = [(_ring_area(r), r) for r in rings_raw]
        scored.sort(key=lambda item: item[0], reverse=True)
        # Keep the largest polygon even for tiny states (Singapore, Malta, Luxembourg, etc.)
        kept_rings: list[list[float]] = []
        best_area = scored[0][0]
        best_ring = scored[0][1]
        for idx, (area, ring) in enumerate(scored):
            if idx > 0 and area < MIN_RING_AREA:
                continue
            flat = _clean_ring(ring)
            if flat:
                kept_rings.append(flat)
        if not kept_rings:
            # Tiny island nation collapsed under simplification: keep a minimal diamond around its center
            cx, cy = _ring_bbox_center(best_ring)
            d = 0.2
            kept_rings.append([round(cx - d, 1), round(cy, 1), round(cx, 1), round(cy + d, 1),
                               round(cx + d, 1), round(cy, 1), round(cx, 1), round(cy - d, 1)])
        cx, cy = _ring_bbox_center(best_ring)
        entry = by_code.get(code)
        if entry is None:
            by_code[code] = {
                "id": code,
                "name": str(props.get("NAME") or props.get("ADMIN") or code),
                "continent": str(props.get("CONTINENT") or ""),
                "center": [round(cx, 1), round(cy, 1)],
                "rings": kept_rings,
                "_area": best_area,
            }
        else:
            entry["rings"].extend(kept_rings)
            if best_area > entry["_area"]:
                entry["_area"] = best_area
                entry["center"] = [round(cx, 1), round(cy, 1)]

    for item in by_code.values():
        item.pop("_area", None)
        item["center"] = _label_point(item["center"], item["rings"])
    return by_code


def _write(payload: dict, out: Path) -> None:
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(payload, separators=(",", ":"), ensure_ascii=False) + "\n", encoding="utf-8")


def build(src: Path = SRC, out: Path = OUT, pov: Path = POV_SRC) -> dict:
    by_code = _collect(json.loads(src.read_text(encoding="utf-8")).get("features", []))
    payload = {
        "version": 1,
        "source": "Natural Earth 1:50m Admin 0 Countries (public domain)",
        "bounds": [-180, MIN_LAT, 180, MAX_LAT],
        "countries": [by_code[code] for code in sorted(by_code)],
    }
    if pov.exists():
        payload = point_of_view(payload, pov)
    _write(payload, out)
    return payload


def point_of_view(payload: dict, pov: Path, codes: tuple[str, ...] = POV_CODES) -> dict:
    """`payload` with the countries in `codes` redrawn from Natural Earth's 1:10m Ukraine point-of-view file, which
    draws Ukraine within its internationally recognised borders (Crimea in Ukraine). Natural Earth publishes points of
    view at 1:10m only; at this simplification the scale makes no visible difference."""
    fresh = _collect(json.loads(pov.read_text(encoding="utf-8")).get("features", []), set(codes))
    if set(fresh) != set(codes):
        raise ValueError(f"{pov.name} lacks {sorted(set(codes) - set(fresh))}")
    countries = [fresh.get(c["id"], c) for c in payload["countries"]]
    return {**payload, "source": POV_NOTE, "countries": countries}


def apply_point_of_view(pov: Path = POV_SRC, out: Path = OUT) -> dict:
    """Redraw `codes` in the committed outlines in place (the 1:50m source need not be cached)."""
    payload = point_of_view(json.loads(out.read_text(encoding="utf-8")), pov)
    _write(payload, out)
    return payload


def main() -> None:
    payload = build()
    size_kb = OUT.stat().st_size / 1024.0
    print(f"Wrote {OUT.relative_to(ROOT)} ({len(payload['countries'])} countries, {size_kb:.1f} KB)")


if __name__ == "__main__":
    main()
