"""What a BIG scene is made from: the map of a place, photographs, scanned things and the facts.

Real things come first. Every source keeps who made it, and the picture prints that. An address is
never the AI's: it gives words (a place with a rough position, a picture to look for, a thing to
find), and this asks a closed list of open libraries through netguard, size-capped.

  place   OpenStreetMap through OpenFreeMap's vector tiles (ODbL: credited, fetched, never bundled)
  photo   NASA's image library, then Wikimedia Commons (free licences only, bppicture's rules)
  model   Poly Haven's scans (CC0, stagemodels)
"""
from __future__ import annotations

import asyncio
import contextlib
import gzip
import json
import math
import re
import struct
import unicodedata
from pathlib import Path
from urllib.parse import quote, urlencode, urlsplit

TILES = "https://tiles.openfreemap.org/planet"
TILE_HOST = "tiles.openfreemap.org"
NASA = "https://images-api.nasa.gov/search"
NASA_HOSTS = ("images-api.nasa.gov", "images-assets.nasa.gov")
UA = "BentoStage/1.0"
OSM = "Map: © OpenStreetMap contributors, OpenMapTiles, OpenFreeMap"
RADIUS = (300, 2400)
CAP_TILE, CAP_PHOTO = 6 * 1024 * 1024, 12 * 1024 * 1024
MAX_SOURCES = 12


# --- a vector tile, read by hand: protobuf is a few lines and a library would be a dependency ----------

def _vint(b, i):
    r = s = 0
    while True:
        c = b[i]
        i += 1
        r |= (c & 127) << s
        s += 7
        if c < 128:
            return r, i
        if s > 63:
            raise ValueError("bad tile")


def _fields(b):
    i, n = 0, len(b)
    while i < n:
        k, i = _vint(b, i)
        w = k & 7
        if w == 0:
            v, i = _vint(b, i)
        elif w == 1:
            v, i = b[i:i + 8], i + 8
        elif w == 5:
            v, i = b[i:i + 4], i + 4
        elif w == 2:
            ln, i = _vint(b, i)
            v, i = b[i:i + ln], i + ln
        else:
            raise ValueError("bad tile")
        yield k >> 3, v


def _packed(b):
    out, r, s = [], 0, 0
    for c in b:                                                                          # most of a tile is this, so it is one plain loop
        if c < 128:
            out.append(r | c << s if s else c)
            r = s = 0
        else:
            r |= (c & 127) << s
            s += 7
            if s > 63:
                raise ValueError("bad tile")
    return out


def _zz(n):
    return (n >> 1) ^ -(n & 1)


def _val(b):
    for f, v in _fields(b):
        if f == 1:
            return v.decode("utf-8", "replace")
        if f == 2:
            return struct.unpack("<f", v)[0]
        if f == 3:
            return struct.unpack("<d", v)[0]
        return _zz(v) if f == 6 else bool(v) if f == 7 else v
    return None


WANT = {"building", "poi", "water", "park", "landcover", "transportation", "transportation_name", "place"}


def read_tile(b: bytes, x: int, y: int, to, want=WANT) -> list:
    """[(layer, kind, properties, parts)], points through `to(tile x, tile y)`."""
    if b[:2] == b"\x1f\x8b":
        b = gzip.decompress(b)
    out = []
    for f, layer in _fields(b):
        if f != 3:
            continue
        fs = list(_fields(layer))
        name = next((v.decode() for k, v in fs if k == 1), "")
        if name not in want:
            continue
        keys = [v.decode("utf-8", "replace") for k, v in fs if k == 3]
        vals = [_val(v) for k, v in fs if k == 4]
        ext = next((v for k, v in fs if k == 5), 4096)
        for k, feat in fs:
            if k != 2:
                continue
            ff = dict(_fields(feat))
            tg = _packed(ff.get(2, b""))
            props = {keys[tg[i]]: vals[tg[i + 1]] for i in range(0, len(tg) - 1, 2) if tg[i] < len(keys) and tg[i + 1] < len(vals)}
            g, parts, cur, px, py, i = _packed(ff.get(4, b"")), [], None, 0, 0, 0
            while i < len(g):
                c = g[i]
                i += 1
                for _ in range(c >> 3):
                    if c & 7 == 7:
                        if cur:
                            cur.append(cur[0])
                        break
                    if i + 1 >= len(g):
                        break
                    px += _zz(g[i])
                    py += _zz(g[i + 1])
                    i += 2
                    pt = to(x + px / ext, y + py / ext)
                    if c & 7 == 1:
                        cur = [pt]
                        parts.append(cur)
                    elif cur is not None:
                        cur.append(pt)
            out.append((name, ff.get(3), props, parts))
    return out


def _xy(lon, lat, z=14):
    n = 2 ** z
    return (lon + 180) / 360 * n, (1 - math.asinh(math.tan(math.radians(lat))) / math.pi) / 2 * n


def _area(r):
    return sum(r[i][0] * r[i + 1][1] - r[i + 1][0] * r[i][1] for i in range(len(r) - 1)) / 2


def plain(s: str) -> str:
    t = "".join(c for c in unicodedata.normalize("NFD", str(s or "")) if not unicodedata.combining(c))
    return " ".join(re.findall(r"[^\W_]+", t.lower()))


async def _get(client, url: str, cap: int) -> bytes | None:
    from . import netguard
    try:
        r = await netguard.get_capped(client, url, cap)
        return r.content if r.status_code == 200 else None
    except Exception:
        return None


def _client(timeout=30.0):
    from . import netguard
    return netguard.client(timeout=timeout, headers={"User-Agent": UA})


async def place(q: dict, get=None) -> dict:
    """The map of a place: {name, radius, B, P, S, N, G, W}. `q` is {place, city, lat, lon, radius}.

    The AI's position is a claim, so a named place has to be ON the map near it, or it's refused:
    a wrong city drawn beautifully would be the worst thing this could do."""
    try:
        lat, lon = float(q["lat"]), float(q["lon"])
    except (KeyError, TypeError, ValueError):
        raise ValueError("a place needs lat and lon") from None
    if not (-80 < lat < 80 and -180 <= lon <= 180):
        raise ValueError("that isn't a position on the map")
    rad = max(RADIUS[0], min(RADIUS[1], float(q.get("radius") or 1200)))
    cx, cy = _xy(lon, lat)
    k = math.cos(math.radians(lat)) * 40075016.686 / 2 ** 14
    to = lambda x, y: (round((x - cx) * k, 1), round((y - cy) * k, 1))  # noqa: E731
    reach = rad / k
    tiles = [(x, y) for x in range(int(cx - reach), int(cx + reach) + 1) for y in range(int(cy - reach), int(cy + reach) + 1)]
    owned = None
    if get is None:
        owned = _client()
        async def get(url, cap):  # noqa: E306
            return await _get(client, url, cap)
    rows = []
    async with (owned or contextlib.nullcontext()) as client:
        tj = json.loads(await get(TILES, 1 << 20) or b"{}")
        tpl = next((t for t in tj.get("tiles") or [] if urlsplit(t).scheme == "https" and urlsplit(t).hostname == TILE_HOST), "")
        if not tpl:
            raise ValueError("the map service didn't answer")
        gate = asyncio.Semaphore(6)

        async def one(t):
            async with gate:
                b = await get(tpl.replace("{z}", "14").replace("{x}", str(t[0])).replace("{y}", str(t[1])), CAP_TILE)
            return t, b
        for t, b in await asyncio.gather(*(one(t) for t in tiles)):
            if b:
                with contextlib.suppress(ValueError, IndexError, struct.error):
                    rows += [(*r, t) for r in read_tile(b, t[0], t[1], to)]
    out = tidy(rows, rad, k, cx, cy)
    out["name"] = str(q.get("city") or q.get("place") or "")[:80]
    want = plain(q.get("place"))
    if want:
        hit = _match(want, out)
        if hit is None:
            raise ValueError(f"the map near {lat:.4f}, {lon:.4f} has no “{q.get('place')}”. "
                             "Check the position, or name something the map does have there: "
                             + ", ".join(p["n"] for p in sorted(out["P"], key=lambda p: math.hypot(*p["p"]))[:14]))
        out["here"] = {"n": hit["n"], "p": hit["p"]}
    if not out["B"]:
        raise ValueError("the map has no buildings there")
    return out


def _match(want: str, d: dict):
    names = d["P"] + [{"n": s["n"], "p": s["l"][len(s["l"]) // 2]} for s in d["N"]] + d.get("places", [])
    near = lambda p: math.hypot(*p["p"])  # noqa: E731
    for test in (lambda n: n == want, lambda n: want in n or (len(n) > 5 and n in want),
                 lambda n: len(set(want.split()) & set(n.split())) >= max(2, len(want.split()) * .6)):
        hits = [p for p in names if test(plain(p["n"]))]
        if hits:
            return min(hits, key=lambda p: (len(p["n"]) > len(want) + 14, near(p)))
    return None


def tidy(rows: list, rad: float, k: float, cx: float, cy: float) -> dict:
    own = lambda p, t: t[0] <= cx + p[0] / k < t[0] + 1 and t[1] <= cy + p[1] / k < t[1] + 1  # noqa: E731
    d = {x: [] for x in ("B", "P", "S", "N", "G", "W", "places")}
    seen, names = set(), {}
    for name, ty, p, parts, t in rows:
        if name == "building" and ty == 3:
            polys = []
            for r in parts:
                if len(r) < 4:
                    continue
                if _area(r) > 0 or not polys:
                    polys.append([r])
                else:
                    polys[-1].append(r)
            for q in polys:
                n = len(q[0]) - 1
                c = (sum(a[0] for a in q[0][:-1]) / n, sum(a[1] for a in q[0][:-1]) / n)
                if own(c, t) and math.hypot(*c) < rad:
                    d["B"].append({"r": q, "h": round(float(p.get("render_height") or 8), 1), "b": round(float(p.get("render_min_height") or 0), 1)})
        elif name == "poi" and p.get("name") and parts:
            c = parts[0][0]
            key = (p["name"], round(c[0]), round(c[1]))
            if key not in seen and own(c, t) and math.hypot(*c) < rad:
                seen.add(key)
                d["P"].append({"n": str(p["name"])[:80], "c": str(p.get("class") or "")[:24], "s": str(p.get("subclass") or "")[:24], "p": c})
        elif name == "place" and p.get("name") and parts:
            d["places"].append({"n": str(p["name"])[:80], "c": str(p.get("class") or "")[:24], "p": parts[0][0]})
        elif name == "water" and ty == 3:
            d["W"] += [r for r in parts if len(r) > 3]
        elif name in ("park", "landcover") and ty == 3 and p.get("class") in ("grass", "wood", "park", "public_park", None):
            d["G"] += [r for r in parts if len(r) > 3 and abs(_area(r)) > 300]
        elif name == "transportation" and ty == 2 and p.get("class") in ("minor", "path", "service", "tertiary", "secondary", "primary", "pedestrian", "street", "trunk", "motorway"):
            d["S"] += [{"k": p["class"], "l": ln} for ln in parts if len(ln) > 1 and math.hypot(*ln[0]) < rad * 1.1]
        elif name == "transportation_name" and p.get("name"):
            for ln in parts:
                if len(ln) > 1 and math.hypot(*ln[0]) < rad:
                    names.setdefault(str(p["name"])[:80], []).append(ln)
    d["N"] = [{"n": n, "l": ln} for n, ls in names.items() for ln in ls]
    d["radius"] = rad
    return d


def place_words(d: dict) -> str:
    """What the writer is told is there, so it names real things."""
    near = sorted(d["P"], key=lambda p: math.hypot(*p["p"]))
    big = sorted((b for b in d["B"]), key=lambda b: -b["h"])[:5]
    streets = sorted({s["n"] for s in d["N"] if min(math.hypot(*a) for a in s["l"]) < 260})[:40]
    here = f"“{d['here']['n']}” is at {[round(v) for v in d['here']['p']]}. " if d.get("here") else ""
    return (f"{here}{len(d['B'])} buildings within {round(d['radius'])} m, tallest {', '.join(str(b['h']) + ' m' for b in big)}. "
            f"{len(d['W'])} stretches of water, {len(d['G'])} of green. Nearest named: "
            + ", ".join(f"{p['n']} ({p['s'] or p['c']}, {round(p['p'][0])},{round(p['p'][1])})" for p in near[:60])
            + ". Streets near the middle: " + ", ".join(streets))


# --- photographs --------------------------------------------------------------------------------------

_NOT_PHOTO = re.compile(r"artist|concept|illustration|animation|rendering|diagram|logo|portrait of|press\b|briefing|anniversary|celebrat|ceremony|administrator|award|visits|museum|exhibit|employees|mockup|training|simulat", re.I)


def pick_nasa(answer: dict, words: str, n: int = 3) -> list[dict]:
    want = {w for w in plain(words).split() if len(w) > 2}
    rows = []
    for i, it in enumerate(((answer or {}).get("collection") or {}).get("items") or []):
        d = (it.get("data") or [{}])[0]
        title, desc = str(d.get("title") or ""), re.sub(r"<[^>]+>|\s+", " ", str(d.get("description") or ""))
        nid = str(d.get("nasa_id") or "")
        if d.get("media_type") != "image" or not re.fullmatch(r"[\w.\- ()~]{3,120}", nid) or _NOT_PHOTO.search(title + " " + desc[:160]):
            continue
        hit = sum(2 for w in want if w in plain(title).split()) + sum(1 for w in want if w in plain(desc).split())
        if want and hit < max(1, len(want) * .5):
            continue
        rows.append((hit - i * .12, {"nasa_id": nid, "title": title[:120], "about": desc[:420].strip(),
                                     "day": str(d.get("date_created") or "")[:10], "by": str(d.get("photographer") or d.get("secondary_creator") or d.get("center") or "")[:60]}))
    return [r for _, r in sorted(rows, key=lambda r: -r[0])[:n]]


def jpeg_size(b: bytes) -> tuple[int, int]:
    """(wide, high) of a JPEG or PNG, read from its header; (0, 0) when it can't be."""
    if b[:4] == b"\x89PNG":
        return struct.unpack(">II", b[16:24]) if len(b) > 24 else (0, 0)
    i = 2
    while i + 9 < len(b) and b[i] == 0xFF:
        m, n = b[i + 1], struct.unpack(">H", b[i + 2:i + 4])[0]
        if 0xC0 <= m <= 0xCF and m not in (0xC4, 0xC8, 0xCC):
            h, w = struct.unpack(">HH", b[i + 5:i + 9])
            return w, h
        i += 2 + n
    return 0, 0


_LOOSE = set("photo photograph image picture view views panorama panoramic mosaic close closeup up close-up surface wide angle high resolution real from the of on at in a an and with "
             "seen showing lunar reconnaissance orbiter lro camera hirise mastcam rover true colour color".split())


def shorter(words: str) -> list[str]:
    """The searches to make, longest first. An archive wants every word, so six exact ones find nothing where two find a hundred."""
    w = [x for x in re.findall(r"[\w'-]+", words) if x]
    core = [x for x in w if x.lower() not in _LOOSE] or w
    out = [" ".join(w)] + [" ".join(core[:n]) for n in (5, 4, 3, 2)] + ([f"{core[0]} {core[-1]}"] if len(core) > 2 else []) + [" ".join(w[:3]), " ".join(core[1:4])]
    return [q for i, q in enumerate(out) if q and q not in out[:i] and (i == 0 or len(q) > 4)][:7]


def taken_in(day: str, text: str) -> str:
    """The year a photograph was taken, or nothing. The archive's date is sometimes the day it was put online (Apollo 11's
    bootprint is dated 2009), so a recent one is only believed when the archive's own words say that year too."""
    y = (day or "")[:4]
    return y if y.isdigit() and (int(y) < 2000 or y in text) else ""


async def nasa(words: str, n: int = 1, get=None, seen: set | None = None) -> list[dict]:
    """[{bytes, ext, title, about, credit, page}], the sharp ones first. `seen` keeps two searches from bringing the same picture."""
    owned, seen = None, seen if seen is not None else set()
    if get is None:
        owned = _client()
        async def get(url, cap):  # noqa: E306
            return await _get(client, url, cap)
    out, spare = [], []
    async with (owned or contextlib.nullcontext()) as client:
        for q in shorter(words):
            a = json.loads(await get(NASA + "?" + urlencode({"q": q[:90], "media_type": "image", "page_size": 60}), 4 << 20) or b"{}")
            for p in pick_nasa(a, q, n + 3):
                if len(out) >= n or p["nasa_id"] in seen:
                    continue
                seen.add(p["nasa_id"])
                nid, best = quote(p["nasa_id"]), b""
                for size in ("large", "orig", "medium"):
                    b = await get(f"https://images-assets.nasa.gov/image/{nid}/{nid}~{size}.jpg", CAP_PHOTO)
                    if b and b[:2] == b"\xff\xd8" and jpeg_size(b)[0] >= jpeg_size(best)[0]:
                        best = b
                    if best and jpeg_size(best)[0] >= 1600:
                        break
                if best:
                    who = "NASA" + (f"/{p['by']}" if p["by"] and "nasa" not in p["by"].lower() else "")
                    row = {"bytes": best, "ext": ".jpg", "title": p["title"], "about": p["about"],
                           "credit": ", ".join(x for x in (p["title"], taken_in(p["day"], p["title"] + " " + p["about"])) if x) + ": " + who, "short": who,
                           "page": f"https://images.nasa.gov/details/{nid}"}
                    (out if jpeg_size(best)[0] >= 1100 else spare).append(row)
            if len(out) >= n:
                break
    return (out + sorted(spare, key=lambda r: -jpeg_size(r["bytes"])[0]))[:n]


async def commons(words: str, contact: str, seen: set | None = None) -> dict | None:
    """One free photograph from Wikimedia Commons. It needs the person's contact (their rule)."""
    if not contact:
        return None
    from . import bppicture, netguard
    try:
        st, _c, body = await netguard.read_capped(
            bppicture.search_url(bppicture.query(words)).replace("filetype%3Adrawing%7Cbitmap", "filetype%3Abitmap"),
            bppicture.CAP, timeout=20, headers={"User-Agent": bppicture.user_agent(contact)})
        got = bppicture.pick(json.loads(body.decode("utf-8", "replace")), words) if st == 200 else None
        if not got or got["url"] in (seen or ()):
            return None
        st, _c, img = await netguard.read_capped(got["url"], CAP_PHOTO, timeout=30, headers={"User-Agent": bppicture.user_agent(contact)})
    except Exception:
        return None
    ext = ".jpg" if img[:2] == b"\xff\xd8" else ".png" if img[:4] == b"\x89PNG" else ""
    if st != 200 or not ext:
        return None
    return {"bytes": img, "ext": ext, "title": got["title"], "about": "", "page": got["page"], "credit": f"{got['title']}: {got['credit']}, {got['licence']}", "short": f"{got['credit']}, {got['licence']}"}


# --- gathering ----------------------------------------------------------------------------------------

_ID = re.compile(r"[a-z][a-z0-9_]{0,23}")


def clean_wants(raw) -> tuple[list[dict], list[str]]:
    """The direction's list of real things, read field by field."""
    out, said = [], []
    for w in raw if isinstance(raw, list) else []:
        if not isinstance(w, dict):
            continue
        kind = w.get("kind")
        nm = re.sub(r"[^a-z0-9_]+", "_", str(w.get("name") or "").lower()).strip("_")[:24]
        if kind not in ("place", "photo", "model") or not _ID.fullmatch(nm) or any(o["name"] == nm for o in out):
            said.append(f"“{str(w.get('name'))[:40]}” isn't something that can be gathered")
            continue
        row = {"name": nm, "kind": kind, "words": " ".join(str(w.get("words") or w.get("place") or nm).split())[:90]}
        if kind == "place":
            row |= {f: w.get(f) for f in ("place", "city", "lat", "lon", "radius")}
        out.append(row)
    return out[:MAX_SOURCES], said + ([f"only {MAX_SOURCES} things are gathered"] if len(out) > MAX_SOURCES else [])


async def gather(wants: list[dict], folder: Path, models: Path, contact: str = "", tell=None) -> tuple[dict, dict, list[str]]:
    """(sources for the scene, notes for its writer, what couldn't be found)."""
    folder.mkdir(parents=True, exist_ok=True)
    sources, notes, missed, seen = {}, {}, [], set()

    async def one(w):
        n = w["name"]
        if w["kind"] == "place":
            try:
                d = await asyncio.wait_for(place(w), 90)
            except (ValueError, asyncio.TimeoutError) as e:
                missed.append(f"{n}: {e or 'the map took too long'}")
                return
            (folder / f"{n}.json").write_text(json.dumps({k: v for k, v in d.items() if k != "places"}, separators=(",", ":"), ensure_ascii=False), encoding="utf-8")
            sources[n] = {"kind": "place", "file": f"{n}.json", "files": [f"{n}.json"], "credit": OSM, "page": "https://www.openstreetmap.org/copyright"}
            notes[n] = place_words(d)
        elif w["kind"] == "photo":
            got = (await nasa(w["words"], seen=seen) or [None])[0] or await commons(w["words"], contact, seen)
            if not got:
                missed.append(f"{n}: no free photograph of “{w['words']}” was found" + ("" if contact else " (Wikimedia Commons needs a contact address: Settings, Stage)"))
                return
            seen.add(got["page"])
            f = f"{n}{got['ext']}"
            (folder / f).write_bytes(got["bytes"])
            sources[n] = {"kind": "photo", "file": f, "files": [f], "credit": got["credit"][:200], "short": got["short"][:90], "page": got["page"], "title": got["title"]}
            w0, h0 = jpeg_size(got["bytes"])
            notes[n] = f"photograph, {w0} wide by {h0} high: “{got['title']}”. {got['about']}"
        else:
            from . import stagemodels
            meta = await stagemodels.find(models, w["words"])
            if not meta:
                missed.append(f"{n}: no scan of “{w['words']}” in the library, so it has to be built")
                return
            src, dst = models / meta["id"], folder / meta["id"]
            files = []
            for f in src.rglob("*"):
                if f.is_file() and f.name != "meta.json":
                    rel = f.relative_to(src)
                    (dst / rel).parent.mkdir(parents=True, exist_ok=True)
                    (dst / rel).write_bytes(f.read_bytes())
                    files.append(f"{meta['id']}/{rel.as_posix()}")
            sources[n] = {"kind": "model", "file": f"{meta['id']}/{meta['file']}", "base": meta["id"] + "/", "files": files,
                          "credit": f"{meta['name']}: {meta['credit']}, Poly Haven, CC0", "short": f"{meta['name']}: Poly Haven", "page": meta["source"], "title": meta["name"]}
            notes[n] = f"3D scan of a real {meta['name']} from Poly Haven"
        if tell:
            tell(n)
    await asyncio.gather(*(one(w) for w in wants))
    return sources, notes, missed
