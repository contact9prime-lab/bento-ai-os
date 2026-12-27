"""The real place under a map scene: the city its places stand in, read from the open map.

A map answer ("the best cafés in Bangalore") had a flat outline of a country with dots on it. When its points stand in
one city, this reads the map round them (OpenStreetMap through OpenFreeMap, a second or two, no key) and the Stage
builds it (assets/stage/story.js): every building near a place where it stands and as high as it is, every street, and
the main roads, water and parks of the city all round, with the thing the answer is about standing on each place.

- **The answer's positions are claims, so they are looked up.** A place the map knows by that name near there is put
  exactly where the map has it (`found`); one it doesn't know stays where the answer said.
- **Distances are the real ones.** The first cut pulled neighbourhoods together and hid the seams under mist; asked "why
  is there so much cloud", it now draws the city between them, thinner the further it is from a place.
- **The names of the parts of the city come with it** (`area`), so a map app can be asked for the place by its name.
- Only what was asked for is fetched: the map round the points, never the person's own position.
- It is a file per set of places, kept with the pictures, and never backed up."""
from __future__ import annotations

import asyncio
import contextlib
import json
import math
import struct
from urllib.parse import quote, urlsplit

from . import bigsource as bs

MAX_SPAN = 60_000             # metres: further apart than this they stand on the map of the country
WHOLE = 3500                  # places within this of their middle get every building between them
MAX_TILES = 40
MAX_BLOCKS = 12000            # in all; the nearest to a place first
NEAR = 1500                   # how far from its claimed position a name may be found
MAIN = ("motorway", "trunk", "primary", "secondary", "tertiary", "minor")


def span(points: list) -> float:
    """The longer side of the box round the points, in metres."""
    la, lo = [p["lat"] for p in points], [p["lon"] for p in points]
    k = math.cos(math.radians(sum(la) / len(la)))
    return max((max(la) - min(la)) * 111_320, (max(lo) - min(lo)) * 111_320 * k)


def _discs(at: list) -> list:
    """The rounds of streets that are drawn whole, [x, y, r]: one over everything when the places stand close, else one
    round each place, smaller when there are many."""
    far = max(math.hypot(*p) for p in at)
    if far + 450 <= WHOLE:
        return [[0.0, 0.0, max(700.0, far + 450)]]
    r = 700 if len(at) < 7 else 560 if len(at) < 13 else 430
    out: list = []
    for p in at:
        if all(math.dist(p, q[:2]) > r * .3 for q in out):
            out.append([p[0], p[1], float(r)])
    return out


def _wide(R: float, tile: float) -> tuple[int, float]:
    """The zoom the city all round is read at, and how far it reaches."""
    reach, z = max(R * 2.6, 6500.0), 13
    while (2 * reach / (tile * 2 ** (14 - z)) + 1) ** 2 > 26 and z > 8:
        z -= 1
    return z, reach


def _thin(line: list, gap: float) -> list:
    out = [line[0]]
    for p in line[1:-1]:
        if math.dist(p, out[-1]) >= gap:
            out.append(p)
    return [*out, line[-1]]


async def city(points: list, get=None) -> dict:
    """{r, reach, at: [[x, z, found, area]], map: {B, S, G, W, P, N, radius}, wide: {S, G, W, names}, credit}. Metres,
    x east and z south, from the middle of the places. ValueError when there is no city to build."""
    if not points or span(points) > MAX_SPAN:
        raise ValueError("these places aren't in one city")
    lat = sum(p["lat"] for p in points) / len(points)
    k = math.cos(math.radians(lat)) * 40075016.686 / 2 ** 14
    tile = [bs._xy(p["lon"], p["lat"]) for p in points]
    cx, cy = [(min(t[i] for t in tile) + max(t[i] for t in tile)) / 2 for i in (0, 1)]
    flat = [((x - cx) * k, (y - cy) * k) for x, y in tile]
    discs = _discs(flat)
    for slack in (350, 0):                                                               # a place the map puts elsewhere still has its streets
        need = sorted({(14, tx, ty) for x, y, r in discs for tx in range(int(cx + (x - r - slack) / k), int(cx + (x + r + slack) / k) + 1)
                       for ty in range(int(cy + (y - r - slack) / k), int(cy + (y + r + slack) / k) + 1)})
        if len(need) <= MAX_TILES:
            break
    else:
        raise ValueError("these places are too far apart to draw")
    R = max(math.hypot(x, y) + r for x, y, r in discs)
    z, reach = _wide(R, k)
    f = 2 ** (14 - z)
    around = [(z, tx, ty) for tx in range(int((cx - reach / k) / f), int((cx + reach / k) / f) + 1) for ty in range(int((cy - reach / k) / f), int((cy + reach / k) / f) + 1)]
    far = 2 ** 6
    around.append((8, int(cx / far), int(cy / far)))                                    # read for the names of the towns only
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
                return t, await get(tpl.replace("{z}", str(t[0])).replace("{x}", str(t[1])).replace("{y}", str(t[2])), bs.CAP_TILE)
        got = await asyncio.gather(*(one(t) for t in [*need, *around]))
    finally:
        if owned is not None:
            await owned.aclose()
    return await asyncio.to_thread(_read, got, points, flat, discs, (cx, cy), k, R, reach)


def _read(got: list, points: list, flat: list, discs: list, mid: tuple, k: float, R: float, reach: float) -> dict:
    cx, cy = mid
    near, far, towns = [], [], []
    want = {14: bs.WANT - {"transportation_name"}, 8: {"place"}, 0: {"water", "park", "landcover", "transportation", "place"}}
    for t, b in got:
        if not b:
            continue
        f = 2 ** (14 - t[0])
        to = lambda x, y, f=f: (round((x * f - cx) * k, 1), round((y * f - cy) * k, 1))          # noqa: E731
        with contextlib.suppress(ValueError, IndexError, struct.error):
            (near if t[0] == 14 else towns if t[0] == 8 else far).extend((*q, (t[1] * f, t[2] * f)) for q in bs.read_tile(b, t[1], t[2], to, want[t[0] if t[0] in want else 0]))
    d = bs.tidy(near, 1e9, k, cx, cy)
    inside = lambda p, more=1.0: any(math.hypot(p[0] - x, p[1] - y) < r * more for x, y, r in discs)          # noqa: E731
    at = []
    for p, q in zip(points, flat):
        hit = _find(p.get("label") or "", q, d["P"])
        at.append([*(hit or q), bool(hit)])
    discs = _discs([a[:2] for a in at])                                               # round where they are, not where they were said to be
    R = max(math.hypot(x, y) + r for x, y, r in discs)
    dist = lambda b: min(math.hypot(b[0] - q[0], b[1] - q[1]) for q in at)          # noqa: E731

    def edge(p) -> float:
        """0 in the middle of a round of streets, 1 at its edge."""
        return min(math.hypot(p[0] - x, p[1] - y) / r for x, y, r in discs)
    blocks = []
    for i, b in enumerate(d["B"]):
        c = b["r"][0][0]
        e = edge(c)
        if e < 1 and (e < .7 or (i * 0.6180339887) % 1 > (e - .7) / .3):               # the houses thin out, there is no rim
            blocks.append((dist(c), b))
    blocks.sort(key=lambda x: x[0])
    if not blocks:
        raise ValueError("the map has no buildings there")
    w = bs.tidy(far, 1e9, k, cx, cy)
    box = lambda c: _clip(c, reach)          # noqa: E731
    names, seen = [], set()
    big = [q for q in bs.tidy([r for r in towns if r[0] == "place"], 1e9, k, cx, cy)["places"] if q["c"] in ("city", "town") and math.hypot(*q["p"]) < 60_000]
    for q in sorted([*w["places"], *d["places"], *big], key=lambda q: math.hypot(*q["p"])):
        if q["n"] not in seen and (math.hypot(*q["p"]) < reach or q in big) and q.get("c") in ("city", "town", "village", "suburb", "quarter", "neighbourhood", "hamlet"):
            seen.add(q["n"])
            names.append({"n": q["n"], "c": q["c"], "p": [round(v) for v in q["p"]]})
    mx = lambda s: {"k": s["k"], "l": [(round(x), round(y)) for x, y in s["l"]]}          # noqa: E731
    out = {"B": [b for _, b in blocks[:MAX_BLOCKS]], "S": [mx(s) for s in d["S"] if inside(s["l"][0], 1.25)], "P": [], "N": [],
           "G": [c for c in (_clip(x, R * 1.2) for x in d["G"]) if c], "W": [c for c in (_clip(x, R * 1.2) for x in d["W"]) if c], "radius": round(R), "name": ""}
    gap = reach / 700
    wide = {"S": [{"k": s["k"], "l": [(round(x), round(y)) for x, y in _thin(s["l"], gap)]} for s in w["S"] if s["k"] in MAIN and max(map(abs, s["l"][0])) < reach],
            "G": [_thin(c, gap) for c in map(box, w["G"]) if c and abs(bs._area([*c, c[0]])) > gap * gap * 12], "W": [_thin(c, gap) for c in map(box, w["W"]) if c and abs(bs._area([*c, c[0]])) > gap * gap * 8], "names": [q for q in names if max(map(abs, q["p"])) < reach][:40]}
    return {"r": round(R), "reach": round(reach), "at": [[round(a[0]), round(a[1]), a[2], area(a, names)] for a in at], "discs": [[round(v) for v in q] for q in discs], "map": out, "wide": wide, "where": [[round(v, 6) for v in _back(cx + a[0] / k, cy + a[1] / k)] for a in at], "credit": bs.OSM}


def _back(x: float, y: float, z: int = 14) -> tuple[float, float]:
    """A point of the map as latitude and longitude."""
    n = 2 ** z
    return math.degrees(math.atan(math.sinh(math.pi * (1 - 2 * y / n)))), x / n * 360 - 180


def area(p, names: list) -> str:
    """The part of the city a place is in, and the city, as somebody would write it after its name."""
    near = lambda kinds, far: min((q for q in names if q["c"] in kinds and math.dist(p[:2], q["p"]) < far), key=lambda q: math.dist(p[:2], q["p"]), default=None)          # noqa: E731
    part, town = near(("suburb", "quarter", "neighbourhood", "village"), 3000), near(("city", "town"), 40_000)
    big = near(("city",), 40_000)
    out = []
    for q in (part, big or town):
        if q and q["n"] not in out:
            out.append(q["n"])
    return ", ".join(out)


# ---------------------------------------------------------------- the way there, in the person's own map app

TRAVEL = {"driving": "Drive", "walking": "Walk", "transit": "Bus and train", "bicycling": "Cycle"}


def _named(p: dict, where: str) -> str:
    """What a map app is asked for: the place by its name and where that is, or the bare position."""
    name = " ".join(str(p.get("label") or "").split())[:90]
    return f"{name}, {where}" if name and where else f"{p['lat']:.5f},{p['lon']:.5f}"


def links(points: list, known: dict | None = None) -> list[dict]:
    """For each place, its page on Google Maps and the way there. Plain addresses in the form Google documents
    (developers.google.com/maps/documentation/urls): no key, and the start is left to the person's own map app."""
    out, known = [], known or {}
    for i, p in enumerate(points):
        if len(known.get("where") or []) == len(points):                                 # where the map has it
            p = {**p, "lat": known["where"][i][0], "lon": known["where"][i][1]}
        q = quote(_named(p, (known.get("areas") or [])[i] if len(known.get("areas") or []) == len(points) else ""), safe="")
        name = quote(" ".join(str(p.get("label") or "").split())[:90], safe="")
        out.append({"map": f"https://www.google.com/maps/search/{name}/@{p['lat']:.5f},{p['lon']:.5f},17z" if name else f"https://www.google.com/maps/search/?api=1&query={q}",
                    "go": f"https://www.google.com/maps/dir/?api=1&destination={q}&travelmode="})
    return out


def round_trip(points: list, known: dict | None = None) -> str:
    """One way past all of the places, nearest next, for the person's map app. '' for one place or too many: it takes
    nine stops on a computer and three in some phone browsers."""
    if not 2 <= len(points) <= 9:
        return ""
    every, left = links(points, known), list(range(len(points)))
    way = [left.pop(0)]
    while left:
        a = points[way[-1]]
        left.sort(key=lambda j: math.hypot(points[j]["lat"] - a["lat"], points[j]["lon"] - a["lon"]))
        way.append(left.pop(0))
    to = [every[i]["go"].split("destination=")[1].split("&")[0] for i in way]
    return f"https://www.google.com/maps/dir/?api=1&destination={to[-1]}&waypoints={'%7C'.join(to[:-1])}&travelmode="


def _clip(r: list, R: float) -> list:
    """A water's or a park's edge, cut to the square it is drawn in."""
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


def _find(label: str, q: tuple, pois: list) -> tuple | None:
    """Where the map has this name, when it does and it is near where the answer put it."""
    want = bs.plain(label)
    if len(want) < 4:
        return None
    here = [{"n": p["n"], "p": (p["p"][0] - q[0], p["p"][1] - q[1]), "at": p["p"]} for p in pois if math.dist(p["p"], q) < NEAR]
    hit = bs._match(want, {"P": here, "N": []}) if here else None
    return tuple(hit["at"]) if hit else None
