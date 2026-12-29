"""An ordinary answer on the Stage, made of real things: a model of the city with a pin on each place, a relief map,
blocks as tall as the numbers, thread on a wall, cards, a print (assets/stage/story.js on the Stage's engine).

Reported as "the stage isn't showing the new uplift functionality on basic chats like show me the best cafés in
Bangalore, it should show with the new look and feel in stage". Only a BIG answer had the new look, and one takes many
minutes of an AI's work. Here nobody draws anything: the scene the agent showed is the whole description, so the
picture is there with the answer.

Rules:
- **Everything in the picture is in the scene** (or, for a city, on the open map). Nothing is asked of an AI.
- **One drawing, three ways**, as the workroom has: live in the locked frame, finished pictures where that is too much
  (a phone, no graphics card, Telegram and WhatsApp), and the same scene on paper until one of them is there.
- A scene names its places to stand (`shots`): the whole of it, and each place on a map.
- Pictures belong to one state of one scene (`sig`), are kept for the newest few, and are never backed up.

Faces: GUI, phone and SUI draw it (24zo). TUI: the words, as `bento stage` prints them. No agent tool."""
from __future__ import annotations

import asyncio
import contextlib
import hashlib
import json
import re
import time
from functools import lru_cache
from pathlib import Path

KINDS = ("map", "numbers", "chart", "steps", "timeline", "table", "image")
PICTURES = ".story-pictures"                    # in backup.SKIP_NAMES: every one can be taken again
SIZES = {"wide": (1440, 900), "mid": (944, 752), "tall": (400, 690), "back": (400, 690), "phone": (430, 760)}
KEEP = 120                                      # pictures and maps, the newest
PLACES = 12
PHONE_S = 75
VERSION = 10                                     # raise it when the drawing changes, and every picture is taken again
_ONE = asyncio.Semaphore(1)
_FIRST: set = set()                              # scenes somebody is looking at and hasn't seen yet: they go before another's close-ups
_BUSY: dict = {}
_NOW: dict = {}                                  # the shape a scene was last asked for in: a window made bigger doesn't wait for the small one's
_CITY: dict = {}


def folder(store) -> Path:
    return Path(store.path).parent / PICTURES


@lru_cache(maxsize=1)
def _countries() -> dict:
    from . import bigsource, stage
    d = json.loads((Path(stage.__file__).parent / "ui" / "assets" / "world-110m.json").read_text(encoding="utf-8"))
    out: dict = {}
    for c in d["countries"]:
        ring = max(c["r"], key=len)
        k = d.get("scale") or 10
        xs, ys = [v / k for v in ring[::2]], [v / k for v in ring[1::2]]
        row = {"country": c["n"], "lon": round((min(xs) + max(xs)) / 2, 2), "lat": round((min(ys) + max(ys)) / 2, 2), "box": [min(xs), min(ys), max(xs), max(ys)]}
        for n in (c["n"], c.get("a2"), c.get("a3"), *(c.get("alt") or [])):
            if n:
                out.setdefault(bigsource.plain(n), row)
    return out


#: On a phone's own Stage these stay real words to read and scroll, and the picture is the place behind them (`back`).
READ = ("steps", "timeline", "table")


def drawable(sc: dict) -> bool:
    if sc.get("kind") not in KINDS:
        return False
    if sc["kind"] == "image":
        return bool(sc.get("asset") or sc.get("url"))
    if sc["kind"] == "map":
        from . import bigsource
        return bool(sc.get("points") or any(bigsource.plain(r["country"]) in _countries() for r in sc.get("regions") or []))
    return True


def tint(sc: dict) -> int:
    return int(hashlib.sha256(str(sc.get("title") or "").encode()).hexdigest(), 16) % 4


#: What stands on each place of a city, and the words it is known by. The agent may name one (`thing`).
THINGS = {
    "cup": r"caf[eé]s?|coffee|espresso|tea ?(?:house|room|shop)s?|teas?|chai|roaster(?:y|ies)?",
    "glass": r"bars?|pubs?|cocktails?|wine|brewer(?:y|ies)|rooftops?|beer|nightlife|clubs?",
    "bowl": r"restaurants?|food|eat(?:ing|eries)?|dinner|lunch|breakfast|biryani|ramen|noodles?|pizza|sushi|dosas?|street ?food|baker(?:y|ies)|brunch|kebabs?|thal[iy]s?",
    "bed": r"hotels?|hostels?|stays?|resorts?|bed and breakfast|bnbs?|where to sleep|lodges?|inns?",
    "book": r"books?(?:shops?|stores?)?|librar(?:y|ies)|schools?|universit(?:y|ies)|colleges?|study|coworking",
    "bag": r"shops?|shopping|malls?|markets?|boutiques?|stores?|groceries|supermarkets?",
    "tree": r"parks?|gardens?|walks?|hikes?|trails?|picnics?|nature|forests?|playgrounds?|lakes?",
    "house": r"homes?|houses?|flats?|apartments?|rent(?:als?)?|neighbou?rhoods?|property|properties|areas? to live",
    "temple": r"museums?|galler(?:y|ies)|monuments?|temples?|churches|sights?|landmarks?|palaces?|forts?|history|heritage|things to see|tourist|theatres?|theaters?",
    "health": r"hospitals?|clinics?|pharmac(?:y|ies)|doctors?|dentists?|chemists?",
    "ball": r"gyms?|football|cricket|stadiums?|sports?|courts?|pools?|turfs?|yoga|climbing",
}


#: Which world an answer that isn't a place stands in, and the words that say so. The agent may name one (`look`).
#: Asked for after everything stood in one room of paper and wood: "why is it looking like medieval earth everywhere".
LOOKS = {
    "space": r"space|moon|mars|planets?|stars?|galax(?:y|ies)|rockets?|nasa|isro|spacex|satellites?|orbit(?:s|al)?|astronauts?|asteroids?|telescopes?|voyager|apollo|universe|solar system|black holes?|eclipse",
    "sea": r"sea|ocean|coral|fish(?:ing|eries)?|whales?|ships?|shipping|islands?|beach(?:es)?|surf(?:ing)?|tides?|waves?|coast(?:al|s)?|sail(?:ing|s)?|monsoon",
    "night": r"ai|tech(?:nology)?|chips?|gpus?|nvidia|software|cod(?:e|ing)|data|cyber(?:security)?|crypto|bitcoin|stocks?|shares?|market(?:s| cap)?|invest(?:ing|ments?)?|portfolio|nifty|sensex|nasdaq|money|revenue|profit|sales|startups?|funding|energy|electric(?:ity)?|power|batter(?:y|ies)|evs?|robots?|internet|users?|traffic|tokens?|servers?",
    "paper": r"histor(?:y|ic|ical)|ancient|medieval|empires?|king(?:s|doms?)?|queens?|dynast(?:y|ies)|wars?|centur(?:y|ies)|roman|mughal|books?|novels?|poems?|letters?|recipes?|bak(?:e|ing)|bread|sourdough|cook(?:ing)?|loaf|knit(?:ting)?|craft|pottery|wedding|family tree",
}


def look_of(sc: dict) -> str:
    """studio, unless the subject has a world of its own. A map is its own place."""
    if sc.get("kind") == "map":
        return "orbit"
    if sc.get("look") in (*LOOKS, "studio"):
        return sc["look"]
    words = [sc.get("title") or "", sc.get("caption") or "", " ".join(str(i.get(k) or "") for i in [*(sc.get("items") or []), *(sc.get("events") or [])] for k in ("title", "label", "text", "note")),
             " ".join(str(x.get("name") or "") for x in sc.get("series") or [])]
    for text in words:
        n = {k: len(re.findall(rf"\b(?:{w})\b", text.lower())) for k, w in LOOKS.items()}
        best = max(n, key=n.get)
        if n[best] > (text not in words[:2]):                        # one word in the small print isn't the subject
            return best
    return "studio"


def _coasts() -> list:
    from . import stage
    d = json.loads((Path(stage.__file__).parent / "ui" / "assets" / "world-110m.json").read_text(encoding="utf-8"))
    k = d.get("scale") or 10
    return [[round(v / k, 1) for v in r] for c in d["countries"] for r in c["r"] if len(r) > 11]


def thing_of(sc: dict) -> str:
    """What the answer is about, to stand on each place: the one the agent named, else read from the words."""
    if sc.get("thing") in THINGS:
        return sc["thing"]
    for text in (sc.get("title") or "", sc.get("caption") or "", " ".join(f"{p.get('label') or ''} {p.get('note') or ''}" for p in sc.get("points") or [])):
        n = {k: len(re.findall(rf"\b(?:{w})\b", text.lower())) for k, w in THINGS.items()}
        best = max(n, key=n.get)
        if n[best]:
            return best
    return "beacon"


#: A metro stop beside four cafés is there to find them by, so it gets a light and not a cup.
WAY = re.compile(r"\b(?:metro|subway|stations?|airport|terminal|bus stop|junction|parking)\b", re.I)


def signposts(sc: dict) -> list[int]:
    """The places that only show the way, by number: a station, unless its name says it is the thing itself."""
    own = THINGS.get(thing_of(sc))
    return [i for i, p in enumerate(sc.get("points") or []) if WAY.search(p.get("label") or "") and not (own and re.search(rf"\b(?:{own})\b", (p.get("label") or "").lower()))]


def in_city(sc: dict) -> bool:
    from . import stageplace
    p = sc.get("points") or []
    return sc.get("kind") == "map" and 0 < len(p) <= 40 and not sc.get("regions") and (len(p) > 1 or not sc.get("view")) and stageplace.span(p) <= stageplace.MAX_SPAN


def sig(sc: dict) -> str:
    keep = {k: v for k, v in sc.items() if k not in ("caption", "say", "source", "illustrative")}
    return hashlib.sha256(json.dumps([VERSION, keep], sort_keys=True, default=str).encode()).hexdigest()[:20]


def shots(sc: dict) -> list[dict]:
    """The places to stand, each with its words. The first is the whole of it."""
    out = [{"shot": "all", "name": "All of it", "title": sc.get("title") or "", "text": sc.get("caption") or ""}]
    if sc.get("kind") != "map":
        return out
    from . import bigsource
    unit, pts, regs = sc.get("unit") or "", sc.get("points") or [], sc.get("regions") or []
    rows = [(i, p, p.get("label") or f"Place {i + 1}", p.get("note") or "") for i, p in enumerate(pts)]
    known = [r for r in regs if bigsource.plain(r["country"]) in _countries()]
    rows += [(len(pts) + i, r, r["country"], r.get("label") or "") for i, r in enumerate(known)]
    if any(r[1].get("value") is not None for r in rows) and not in_city(sc):
        rows.sort(key=lambda r: -(r[1]["value"] if r[1].get("value") is not None else -1e18))
    for i, p, name, note in rows[:PLACES]:
        out.append({"shot": f"p{i}", "name": name, "title": name, "text": " ".join(x for x in (worth(p.get("value"), unit), note) if x)})
    return out


def worth(v, unit: str) -> str:
    if v is None:
        return ""
    n = f"{v:,.0f}" if abs(v) >= 1000 else f"{round(v, 2):g}"
    return f"{unit}{n}." if unit[:1] in "$€£₹¥" and unit else f"{n}{'' if unit[:1] in '%°' else ' '}{unit}".strip() + "."


def _city_file(store, sc: dict) -> Path:
    return folder(store) / ("city-" + hashlib.sha256(json.dumps([VERSION, [[p["lat"], p["lon"], p.get("label")] for p in sc["points"]]]).encode()).hexdigest()[:20] + ".json")


def ways(store, sc: dict) -> dict:
    """The way to each place of a city's map, for the person's own map app: {places: [{map, go}], all, modes}. Sharper
    once the streets were read (the place's own position, and the part of the city it is in)."""
    from . import stageplace
    known = {}
    with contextlib.suppress(OSError, ValueError):
        known = json.loads(_city_file(store, sc).with_suffix(".where").read_text(encoding="utf-8"))
    pts = sc["points"][:PLACES]
    known = {k: v[:PLACES] for k, v in known.items()}
    return {"places": stageplace.links(pts, known), "all": stageplace.round_trip(pts, known), "modes": stageplace.TRAVEL}


async def _city(store, sc: dict) -> dict | None:
    """The town under the places, kept beside the pictures. None when the map can't be had: then it is the country's map."""
    from . import stageplace
    f = _city_file(store, sc)
    s = f.stem
    if s in _CITY:
        return _CITY[s]
    try:
        d = json.loads(await asyncio.to_thread(f.read_text, encoding="utf-8"))
    except (OSError, ValueError):
        try:
            d = await asyncio.wait_for(stageplace.city(sc["points"]), 25)
        except Exception:                                             # noqa: BLE001 - no network, no town there: the map of the country says it too
            return None
        with contextlib.suppress(OSError):
            await asyncio.to_thread(_put, f.with_suffix(".where"), json.dumps({"where": d["where"], "areas": [a[3] for a in d["at"]]}).encode())
            await asyncio.to_thread(_put, f, json.dumps(d, separators=(",", ":")).encode())
    _CITY.clear()                                                     # one at a time: a town is two megabytes
    _CITY[s] = d
    return d


def _put(f: Path, b: bytes) -> None:
    from . import goalbox
    f.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    goalbox._put(f, b)


async def _photo(store, cfg: dict, sc: dict) -> str:
    """The photograph's own bytes: an asset of this account, or the address the scene already shows, fetched once."""
    from . import netguard
    if sc.get("asset"):
        from . import assets
        a = await asyncio.to_thread(store.asset_get, sc["asset"])
        f = Path(str((assets.path_of(a) if a else "") or "/nothing"))
        if not a or not f.is_file() or f.stat().st_size > 14_000_000:
            return ""
        b = await asyncio.to_thread(f.read_bytes)
    else:
        f = folder(store) / ("pic-" + hashlib.sha256(sc["url"].encode()).hexdigest()[:20])
        try:
            b = await asyncio.to_thread(f.read_bytes)
        except OSError:
            try:
                code, _type, b = await netguard.read_capped(sc["url"], 14_000_000, strict=True, timeout=20, headers={"User-Agent": "BentoStage/1.0"})
                if code != 200:
                    return ""
            except Exception:                                         # noqa: BLE001 - the page shows it by its address then
                return ""
            await asyncio.to_thread(_put, f, b)
    return await asyncio.to_thread(as_url, b)


def as_url(b: bytes) -> str:
    """The picture as an address of its own, or '': only what really is a picture, by its first bytes."""
    import base64
    kind = "jpeg" if b[:3] == b"\xff\xd8\xff" else "png" if b[:8] == b"\x89PNG\r\n\x1a\n" else "webp" if b[:4] == b"RIFF" and b[8:12] == b"WEBP" else ""
    if not kind:
        return None
    return f"data:image/{kind};base64," + base64.b64encode(b).decode()


async def read(cfg: dict, store, sc: dict) -> dict:
    """What the drawing is handed: the scene, and what stands under it."""
    from . import bigsource
    if not drawable(sc):
        raise ValueError("this one is drawn its own way")
    x = {k: v for k, v in sc.items() if k in ("kind", "points", "regions", "unit", "route", "items", "ordered", "events", "columns", "rows", "chart_type", "series", "marks", "x_label", "y_label")}
    d: dict = {"scene": x, "tint": tint(sc), "sources": {}, "assets": {}, "credit": ""}
    x["look"] = look_of(sc)
    if x["look"] == "space":
        x["earth"] = await asyncio.to_thread(_coasts)
    if sc["kind"] == "map":
        city = await _city(store, sc) if in_city(sc) else None
        if city:
            import base64
            x["city"], d["credit"] = {k: city[k] for k in ("r", "reach", "at", "discs", "wide")}, city.get("credit") or ""
            x["thing"], x["signposts"] = thing_of(sc), signposts(sc)
            d["sources"]["town"] = {"kind": "place", "file": "town", "credit": d["credit"]}
            d["assets"]["town"] = "data:application/json;base64," + base64.b64encode(json.dumps(city["map"], separators=(",", ":")).encode()).decode()
        x["regions"] = [{**r, **_countries()[bigsource.plain(r["country"])]} for r in x.get("regions") or [] if bigsource.plain(r["country"]) in _countries()]
    if sc["kind"] == "image":
        p = await _photo(store, cfg, sc)
        if not p:
            raise ValueError("the picture couldn't be fetched")
        d["sources"], d["assets"] = {"pic": {"kind": "photo", "file": "pic", "credit": sc.get("credit") or ""}}, {"pic": p}
    return d


def _drawing() -> str:
    from . import bigscene
    return "\n".join((bigscene._ENGINE / f).read_text(encoding="utf-8") for f in ("paper.js", "world.js", "story.js"))


def page(d: dict, night: bool = False, pad: list | None = None, mode: str = "live", level: str = "full", dpr: float = 0, empty: bool = False) -> str:
    from . import bigscene
    pad = [max(0, min(900, int(x))) for x in (list(pad or []) + [0, 0, 0, 0])[:4]]
    # the map of the world is a lot to carry for a city or a chart, so only a drawing that needs it takes it
    code = _drawing()
    if not (d["scene"]["kind"] == "map" and not d["scene"].get("city")):
        code = code.replace("B.map(", "B['map'](")
    return bigscene.document(code, [], d["sources"], None, mode=mode, level=level, dpr=dpr, title="Stage", more={"box": {"scene": d["scene"], "tint": d["tint"], "night": bool(night), "empty": empty}, "assets": d["assets"], "pad": pad, "quiet": True})


def picture(store, sig_: str, shape: str, night: bool, shot: str = "all") -> Path | None:
    if not re.fullmatch(r"[0-9a-f]{20}", str(sig_ or "")) or shape not in SIZES or not re.fullmatch(r"all|p\d{1,3}", shot or ""):
        return None
    f = folder(store) / f"{sig_}-{shape}-{'night' if night else 'day'}-{shot}.jpg"
    return f if f.is_file() else None


def taken(store, sc: dict, shape: str, night: bool) -> list[str]:
    s = sig(sc)
    return [x["shot"] for x in shots(sc) if picture(store, s, shape, night, x["shot"])]


def cant(cfg: dict) -> str:
    from . import goalbox
    return goalbox.can_draw(cfg)


def _tidy(at: Path) -> None:
    old = []
    for f in at.iterdir():
        with contextlib.suppress(OSError):                             # another picture is being put in place meanwhile
            if f.is_file() and f.suffix != ".new":
                old.append((f.stat().st_mtime, f))
    for _, f in sorted(old, key=lambda x: x[0], reverse=True)[KEEP:]:
        with contextlib.suppress(OSError):
            f.unlink()


async def draw(cfg: dict, store, sc: dict, shape: str, night: bool = False, only: tuple = (), tell=None) -> bool:
    """Take the pictures of this scene that aren't there yet, the whole of it first. True when all of them are."""
    from . import bigshoot
    s = sig(sc)
    want = [x for x in (only or [x["shot"] for x in shots(sc)]) if not picture(store, s, shape, night, x)]
    key = (str(folder(store)), s, shape, night)
    if not want:
        return True
    if key in _BUSY or cant(cfg):
        return False
    _BUSY[key] = time.time()
    seen = key[:2]
    if shape != "phone":
        if len(_NOW) > 200:
            _NOW.clear()
        _NOW[seen] = key
    try:
        d = await read(cfg, store, sc)
        await asyncio.to_thread(lambda: folder(store).mkdir(mode=0o700, parents=True, exist_ok=True))
        dpr = {"wide": 1.25, "mid": 1.6}.get(shape, 2)
        html = await asyncio.to_thread(page, d, night, pad_of(sc, shape), "still", "full", dpr, shape == "back")

        class Yield(Exception):
            """Somebody is waiting for the first picture of another scene."""

        async def kept(g: dict) -> None:
            if g["jpeg"] and not g["report"].get("errors"):
                await asyncio.to_thread(_put, folder(store) / f"{s}-{shape}-{'night' if night else 'day'}-{g['name']}.jpg", g["jpeg"])
                if tell:
                    await tell(s, g["name"])
            elif g["report"].get("errors"):
                with contextlib.suppress(Exception):
                    store.log("stage", f"a scene couldn't be drawn: {g['report']['errors'][0]}"[:300])
            tried.add(g["name"])
            _FIRST.discard(key)
            if (_FIRST or _NOW.get(seen, key) != key and shape != "phone") and set(want) - tried:
                raise Yield
        tried: set = set()
        while left := [x for x in want if x not in tried]:
            if tried and shape != "phone" and _NOW.get(seen, key) != key:
                break
            if not tried:
                _FIRST.add(key)
            with contextlib.suppress(Yield):
                async with _ONE, bigshoot.Eye(cfg) as eye:
                    await eye.shoot(html, SIZES[shape], tuple(left), 5, dpr, bare=True, each=kept)
                    break
            await asyncio.sleep(.05)
        await asyncio.to_thread(_tidy, folder(store))
        return all(picture(store, s, shape, night, x) for x in want)
    finally:
        _BUSY.pop(key, None)
        _FIRST.discard(key)


def pad_of(sc: dict, shape: str) -> list[int]:
    """What a finished picture of this shape leaves clear, in its own pixels: [top, right, bottom, left]. The words lie over the
    bottom of it and the question over the top, so what the picture is about stands between them."""
    return {"wide": [70, 0, 220, 0], "mid": [78, 0, 270, 0], "tall": [70 if in_city(sc) else 100, 0, 372 if in_city(sc) else 320, 0]}.get(shape, [14, 0, 14, 0])


def frame_of(sc: dict, shape: str) -> dict:
    """The same for the page that shows it: how big the picture is and how much of its top and bottom is left clear. The room
    it is shown in may be another shape by now (a window made wider, the chat opened beside it), and the page fits it whole."""
    w, h = SIZES.get(shape, SIZES["wide"])
    p = pad_of(sc, shape)
    return {"shape": shape, "w": w, "h": h, "top": p[0], "bottom": p[2]}


def view(store, cfg: dict, sc: dict, shape: str, night: bool) -> dict:
    """What the page asks: whether it's drawn this way, the places to stand, and which pictures are taken."""
    if not drawable(sc):
        return {"sig": "", "shots": [], "taken": [], "cant": "It is drawn its own way.", "credit": ""}
    from . import bigsource
    return {"sig": sig(sc), "shots": shots(sc), "taken": taken(store, sc, shape, night), "cant": cant(cfg), "credit": bigsource.OSM if in_city(sc) else "", "frame": frame_of(sc, shape),
            "look": "city" if in_city(sc) else look_of(sc), "tint": tint(sc), **({"ways": ways(store, sc)} if in_city(sc) else {})}


async def for_phone(cfg: dict, store, sc: dict, shot: str = "all") -> bytes | None:
    """The scene as a picture for a chat, or None: then the older drawing goes."""
    try:
        if not drawable(sc) or not await asyncio.wait_for(draw(cfg, store, sc, "phone", False, (shot,)), 90):
            return None
        f = picture(store, sig(sc), "phone", False, shot)
        return await asyncio.to_thread(f.read_bytes) if f else None
    except Exception as e:                                            # noqa: BLE001 - the story goes without it
        with contextlib.suppress(Exception):
            store.log("stage", f"a scene couldn't be drawn for a phone: {e}"[:300])
        return None


async def dress(cfg: dict, store, items: list, pngs: list) -> list:
    """The pictures of a story for a chat, with each ordinary scene in the Stage's own look (stage.still_items' order)."""
    out, by = list(pngs), time.time() + PHONE_S                       # a phone doesn't wait for ever: what isn't drawn by then goes as it was
    for i, (sc, _v) in enumerate(items):
        if i < len(out) and drawable(sc) and time.time() < by:
            out[i] = await for_phone(cfg, store, sc) or out[i]
    return out
