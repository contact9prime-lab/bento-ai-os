"""The real place under a map scene: the neighbourhoods its places stand in, read from the open map.

A map answer ("the best cafés in Bangalore") had a flat outline of a country with dots on it. When its points stand in
one city, this reads the streets round them (OpenStreetMap through OpenFreeMap, a second or two, no key) and the Stage
builds them (assets/stage/story.js): every building where it stands and as high as it is, out of the morning mist, with
the thing the answer is about standing on each place.

- **The answer's positions are claims, so they are looked up.** A place the map knows by that name near there is put
  exactly where the map has it (`found`); one it doesn't know stays where the answer said.
- **Neighbourhoods keep their true directions from each other; the empty way between them is shortened**, and the
  picture says so. Without it a city is twelve kilometres of roofs with eight dots on it.
- Only what was asked for is fetched: the streets round the points, never the person's own position.
- It is a file per set of places, kept with the pictures, and never backed up."""
from __future__ import annotations

import asyncio
import contextlib
import json
import math
import struct
from urllib.parse import urlsplit

from . import bigsource as bs

MAX_SPAN = 60_000             # metres: further apart than this they stand on the map of the country
MAX_PARTS, MAX_TILES = 6, 40
MAX_BLOCKS = 15000            # in all; the nearest to a place first
NEAR = 1500                   # how far from its claimed position a name may be found
ROOM = 130                    # what stands on two places never touches


def span(points: list) -> float:
    """The longer side of the box round the points, in metres."""
    la, lo = [p["lat"] for p in points], [p["lon"] for p in points]
    k = math.cos(math.radians(sum(la) / len(la)))
    return max((max(la) - min(la)) * 111_320, (max(lo) - min(lo)) * 111_320 * k)


def _parts(at: list, join: float = 950) -> list[list[int]]:
    """Which places share a neighbourhood: at most MAX_PARTS of them, the threshold raised until they do."""
    while True:
        left, out = list(range(len(at))), []
        while left:
            g, grew = [left.pop(0)], True
            while grew:
                grew = False
                for j in list(left):
                    if any(math.dist(at[i], at[j]) < join for i in g):
                        g.append(j)
                        left.remove(j)
                        grew = True
            out.append(g)
        if len(out) <= MAX_PARTS:
            return sorted(out, key=len, reverse=True)
        join *= 1.35


def _lay(mid: list, rad: list) -> list:
    """Where each neighbourhood stands: its true direction from the first, as near as the others leave room."""
    put = [(0.0, 0.0)]
    for i in range(1, len(mid)):
        dx, dy = mid[i][0] - mid[0][0], mid[i][1] - mid[0][1]
        far = math.hypot(dx, dy) or 1.0
        d = min(far, rad[0] + rad[i] + 60)
        while d < far and any(math.dist((dx / far * d, dy / far * d), q) < rad[i] + r + 60 for q, r in zip(put, rad)):
            d += 40
        put.append((dx / far * min(d, far), dy / far * min(d, far)))
    return put


def _clip(r: list, R: float) -> list:
    """A water's or a park's edge, cut to the square its neighbourhood is drawn in."""
    for ax, sign in ((0, 1), (0, -1), (1, 1), (1, -1)):
        out = []
        for i, p in enumerate(r):
            q = r[(i + 1) % len(r)]
            a, b = R - sign * p[ax], R - sign * q[ax]
            if a >= 0:
                out.append(p)
            if (a > 0 > b) or (a < 0 < b):
                t = a / (a - b)
                out.append((round(p[0] + (q[0] - p[0]) * t, 1), round(p[1] + (q[1] - p[1]) * t, 1)))
        r = out
        if len(r) < 3:
            return []
    return r


async def city(points: list, get=None) -> dict:
    """{parts: [{x, z, r, n}], at: [[x, z, found, part]], map: {B, P, S, N, G, W, radius}, credit}. Metres, x east and z
    south, from the middle of the first neighbourhood. ValueError when there is no city to build."""
    if not points or span(points) > MAX_SPAN:
        raise ValueError("these places aren't in one city")
    lat = sum(p["lat"] for p in points) / len(points)
    k = math.cos(math.radians(lat)) * 40075016.686 / 2 ** 14
    tile = [bs._xy(p["lon"], p["lat"]) for p in points]
    flat = [(x * k, y * k) for x, y in tile]
    parts = _parts(flat)
    mid, rad = [], []
    for g in parts:
        x0, x1 = min(flat[i][0] for i in g), max(flat[i][0] for i in g)
        y0, y1 = min(flat[i][1] for i in g), max(flat[i][1] for i in g)
        mid.append(((x0 + x1) / 2, (y0 + y1) / 2))
        rad.append(max(430.0, min(1500.0, math.hypot(x1 - x0, y1 - y0) / 2 + 330)))
    need = {(tx, ty) for (mx, my), r in zip(mid, rad) for tx in range(int((mx - r) / k), int((mx + r) / k) + 1) for ty in range(int((my - r) / k), int((my + r) / k) + 1)}
    if len(need) > MAX_TILES:
        raise ValueError("these places are too far apart to draw")
    owned = None
    if get is None:
        owned = bs._client(20)

        async def get(url, cap):
            return await bs._get(owned, url, cap)
    try:
        tj = json.loads(await get(bs.TILES, 1 << 20) or b"{}")
        tpl = next((t for t in tj.get("tiles") or [] if urlsplit(t).scheme == "https" and urlsplit(t).hostname == bs.TILE_HOST), "")
        if not tpl:
            raise ValueError("the map service didn't answer")
        gate = asyncio.Semaphore(8)

        async def one(t):
            async with gate:
                return t, await get(tpl.replace("{z}", "14").replace("{x}", str(t[0])).replace("{y}", str(t[1])), bs.CAP_TILE)
        got = await asyncio.gather(*(one(t) for t in sorted(need)))
    finally:
        if owned is not None:
            await owned.aclose()
    return await asyncio.to_thread(_read, got, points, flat, parts, mid, rad, k)


def _read(got: list, points: list, flat: list, parts: list, mid: list, rad: list, k: float) -> dict:
    out: dict = {"B": [], "P": [], "S": [], "N": [], "G": [], "W": []}
    put, at, rows_of = _lay(mid, rad), [None] * len(points), []
    for (mx, my), r in zip(mid, rad):
        cx, cy = mx / k, my / k
        to = lambda x, y, cx=cx, cy=cy: (round((x - cx) * k, 1), round((y - cy) * k, 1))          # noqa: E731
        rows = []
        for t, b in got:
            if b and abs((t[0] + .5) * k - mx) < r + k and abs((t[1] + .5) * k - my) < r + k:
                with contextlib.suppress(ValueError, IndexError, struct.error):
                    rows += [(*q, t) for q in bs.read_tile(b, t[0], t[1], to)]
        rows_of.append(bs.tidy(rows, r, k, cx, cy))
    if not any(d["B"] for d in rows_of):
        raise ValueError("the map has no buildings there")
    room = sum(r * r for r in rad)
    for g, (mx, my), r, (px, py), d in zip(parts, mid, rad, put, rows_of):
        here = {}
        for i in g:
            q = (flat[i][0] - mx, flat[i][1] - my)
            hit = _find(points[i].get("label") or "", q, d["P"])
            here[i] = [*(hit if hit and math.hypot(*hit) < r - 90 else q), bool(hit)]
        for _ in range(12):                                          # what stands on them never touches
            for i in g:
                for j in g:
                    a, b = here[i], here[j]
                    gap = math.hypot(b[0] - a[0], b[1] - a[1])
                    if i < j and gap < ROOM:
                        ux, uy = ((b[0] - a[0]) / gap, (b[1] - a[1]) / gap) if gap > 1 else (1.0, 0.0)
                        m = (ROOM - gap) / 2 + 1
                        a[0], a[1], b[0], b[1] = a[0] - ux * m, a[1] - uy * m, b[0] + ux * m, b[1] + uy * m
        for i in g:
            at[i] = [round(here[i][0] + px), round(here[i][1] + py), here[i][2], parts.index(g)]
        mv = lambda p, px=px, py=py: (round(p[0] + px, 1), round(p[1] + py, 1))          # noqa: E731
        near = sorted(d["B"], key=lambda b: min(math.hypot(b["r"][0][0][0] - q[0], b["r"][0][0][1] - q[1]) for q in here.values()))[:max(700, round(MAX_BLOCKS * r * r / room))]
        out["B"] += [{"r": [[mv(p) for p in ring] for ring in b["r"]], "h": b["h"], "b": b["b"]} for b in near]
        out["S"] += [{"k": s["k"], "l": [mv(p) for p in s["l"]]} for s in d["S"] if all(math.hypot(*p) < r for p in s["l"])]
        out["G"] += [[mv(p) for p in c] for c in (_clip(x, r) for x in d["G"]) if c]
        out["W"] += [[mv(p) for p in c] for c in (_clip(x, r) for x in d["W"]) if c]
    pr = [{"x": round(q[0]), "z": round(q[1]), "r": round(r)} for q, r in zip(put, rad)]
    out["radius"] = round(max(math.hypot(p["x"], p["z"]) + p["r"] for p in pr))
    out["name"] = ""
    return {"parts": pr, "at": at, "map": out, "short": any(math.dist(mid[0], m) - math.hypot(*q) > 200 for m, q in zip(mid, put)), "credit": bs.OSM}


def _find(label: str, q: tuple, pois: list) -> tuple | None:
    """Where the map has this name, when it does and it is near where the answer put it."""
    want = bs.plain(label)
    if len(want) < 4:
        return None
    here = [{"n": p["n"], "p": (p["p"][0] - q[0], p["p"][1] - q[1]), "at": p["p"]} for p in pois if math.dist(p["p"], q) < NEAR]
    hit = bs._match(want, {"P": here, "N": []}) if here else None
    return tuple(hit["at"]) if hit else None
