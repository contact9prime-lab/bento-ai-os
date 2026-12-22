"""A map as shapes: the countries from the Stage's own world file, cut to where the places are.

Drawn as outlines the deck can keep (PowerPoint's own freeform shapes), so a map on a slide is the
deck's colours and sharp at any size, and not a photograph of the Stage's dark card."""
from __future__ import annotations

import functools
import json
import math
from pathlib import Path

WORLD = Path(__file__).parent.parent / "ui" / "assets" / "world-110m.json"
SAME = {"usa": "united states of america", "us": "united states of america", "united states": "united states of america", "uk": "united kingdom",
        "britain": "united kingdom", "uae": "united arab emirates", "south korea": "south korea", "czech republic": "czechia"}


@functools.lru_cache(maxsize=4)
def world(pov: str = "") -> list[dict]:
    d = json.loads(WORLD.read_text())
    own = (d.get("pov") or {}).get(pov.upper()) or {}
    return [{"name": c["n"], "keys": {str(k).lower() for k in [c["n"], c.get("a2"), c.get("a3"), *(c.get("alt") or [])] if k},
             "rings": [[(r[i] / 10, r[i + 1] / 10) for i in range(0, len(r) - 1, 2)] for r in own.get(c["a3"], c["r"])]} for c in d["countries"]]


def country(name: str, pov: str = "") -> dict | None:
    k = str(name).strip().lower()
    return next((c for c in world(pov) if k in c["keys"] or SAME.get(k) in c["keys"]), None)


def _cut(ring, box):
    """The ring inside the box (Sutherland-Hodgman): clamped to it, a far country became a wedge across the sea."""
    x0, y0, x1, y1 = box
    for axis, lim, low in ((0, x0, True), (0, x1, False), (1, y0, True), (1, y1, False)):
        out, n = [], len(ring)
        for i, b in enumerate(ring):
            a = ring[i - 1] if n else b
            ina, inb = (a[axis] >= lim) == low or a[axis] == lim, (b[axis] >= lim) == low or b[axis] == lim
            if ina != inb:
                f = (lim - a[axis]) / ((b[axis] - a[axis]) or 1e-9)
                p = [a[0] + (b[0] - a[0]) * f, a[1] + (b[1] - a[1]) * f]
                p[axis] = lim
                out.append(tuple(p))
            if inb:
                out.append(b)
        ring = out
        if not ring:
            return []
    return ring


def draw(places: list[dict], regions: list[str], w: float, h: float, pov: str = "") -> dict:
    """Outlines in inches inside w x h: {land: [[(x, y)…]…], hot: {name: rings}, at: [(x, y)…]}."""
    hot = [c for c in (country(r, pov) for r in regions) if c]
    pts = [(p["lon"], p["lat"]) for p in places] + [q for c in hot for r in c["rings"] for q in r]
    if not pts:
        pts = [(-170, -50), (180, 75)]
    a, b, c, d = min(p[0] for p in pts), max(p[0] for p in pts), min(p[1] for p in pts), max(p[1] for p in pts)
    pw, ph = max(9.0, (b - a) * .14), max(6.0, (d - c) * .16)
    a, b, c, d = a - pw, b + pw, c - ph, d + ph
    k = math.cos(math.radians(max(-70, min(70, (c + d) / 2)))) or 1
    bw, bh = (b - a) * k, d - c
    if bw / bh > w / h:
        n = bw * h / w
        c, d = (c + d) / 2 - n / 2, (c + d) / 2 + n / 2
    else:
        n = bh * w / h / k
        a, b = (a + b) / 2 - n / 2, (a + b) / 2 + n / 2

    def at(p):
        return round((p[0] - a) / (b - a) * w, 4), round((d - p[1]) / (d - c) * h, 4)
    names = {c_["name"] for c_ in hot}
    land, lit = [], {}
    for co in world(pov):
        for r in co["rings"]:
            for off in ((0,) if a >= -180 and b <= 180 else (-360, 0, 360)):          # a map that crosses the date line
                got = _cut([(x + off, y) for x, y in r], (a, c, b, d))
                if len(got) > 2:
                    (lit.setdefault(co["name"], []) if co["name"] in names else land).append([at(q) for q in got])
    return {"land": land, "hot": lit, "at": [at((p["lon"], p["lat"])) for p in places]}


def clean(x: dict, said: list) -> dict | None:
    """{places: [{label, lat, lon, value, note}], regions: [{name, value, note}], unit}"""
    from . import charts
    out = []
    for p in (x.get("places") or x.get("points") or [])[:12]:
        if not isinstance(p, dict):
            continue
        la, lo = charts.num(p.get("lat")), charts.num(p.get("lon"))
        name = str(p.get("label") or p.get("name") or p.get("title") or "").strip()[:60]
        if la is None or lo is None or not -90 <= la <= 90 or not -180 <= lo <= 180:
            said.append(f"the map leaves out “{name}”: it needs lat and lon")
            continue
        out.append({"label": name, "lat": la, "lon": lo, "value": p.get("value"), "note": str(p.get("note") or p.get("text") or "").strip()[:200]})
    regs = [{"label": str(r.get("country") or r.get("name") or r.get("label") or "").strip()[:60], "value": r.get("value"), "note": str(r.get("note") or r.get("label") or "").strip()[:200]}
            for r in (x.get("regions") or [])[:12] if isinstance(r, dict)]
    for r in regs:
        if r["note"] == r["label"]:
            r["note"] = ""
        if not country(r["label"]):
            said.append(f"the map has no country called “{r['label']}”")
    regs = [r for r in regs if country(r["label"])]
    return {"places": out, "regions": regs, "unit": str(x.get("unit") or "").strip()[:12]} if out or regs else None
