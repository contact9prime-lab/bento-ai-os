"""The town somebody built: what the Town's game and its editor leave behind.

The Town (24t-island.js) draws the office as a place. Asked for as "build it in the form of a
game … enter the game mode just to have fun … and whatever you leave it at becomes the shape of
the town, also editing of the town". So there is ONE saved town, and two ways to change it:
Play (24tc/24td: gather, build, grow through four ages, hold off raiders) and Edit (the same
pieces, free). This module is what may be saved, and the one table of the pieces.

Five rules:

- **A closed set, read field by field** (`clean`). A piece is an id from TYPES, a place and a
  turn; the land is dabs; a district's place is two numbers. What is not in the set is dropped
  and counted. No string from a page reaches a painter.
- **One table.** TYPES travels in `view()`, so the page's costs, sizes and words are these.
  The page keeps only how each one is drawn; tests/test_town_game.py checks none is missing.
- **It is a game, so it means nothing.** Townsfolk are not agents, wood is not money, and
  nothing here starts, slows or answers work. No agent tool reaches it: it is the person's.
- **Each company has its own**, as each has its own office: kept under the company's id in
  `<home>/town.json`, beside the person's database, never in config.json (it is saved every
  few seconds while somebody plays, and config is watched and sealed).
- **Nothing is lost.** The town as it was when a session started is kept as `before`, and
  `restore` swaps the two, from the page or `bento office town undo`.

Kept free of HTTP and asyncio, like office.py: `bento office town` works with the server down.
"""
from __future__ import annotations

import json
import os
import re
import tempfile
from pathlib import Path

FILE = "town.json"
KINDS = ("food", "wood", "stone", "gold")
JOBS = ("idle",) + KINDS
#: what the town has grown to. `cost` is what the step INTO this age takes, `homes` how many
#: houses it wants first. The land grows with it (24t islWild).
AGES = [
    {"id": "camp", "label": "Camp", "cost": {}, "homes": 0},
    {"id": "village", "label": "Village", "cost": {"food": 120, "wood": 80}, "homes": 3},
    {"id": "town", "label": "Town", "cost": {"food": 260, "wood": 160, "stone": 80}, "homes": 6},
    {"id": "city", "label": "City", "cost": {"food": 420, "stone": 220, "gold": 160}, "homes": 10},
]
CATS = {"home": "Homes", "work": "Work", "defend": "Defend", "pretty": "Pretty"}


def _t(label, cat, age, cost, w, d, hp, secs, blurb, **more):
    return {"label": label, "cat": cat, "age": age, "cost": cost, "w": w, "d": d, "hp": hp,
            "secs": secs, "blurb": blurb, **more}


#: every piece there is. w and d are its ground, in the town's units (a person is about .3 tall).
TYPES: dict[str, dict] = {
    "hall": _t("Town hall", "home", 0, {}, 1.5, 1.2, 600, 20, "Everyone brings what they gather here.", room=5, one=1),
    "house": _t("House", "home", 0, {"wood": 30}, .8, .7, 120, 7, "Room for 4 more people.", room=4),
    "well": _t("Well", "home", 0, {"stone": 15}, .42, .42, 80, 4, "Room for 2 more people.", room=2),
    "inn": _t("Inn", "home", 2, {"wood": 90, "stone": 40}, 1.0, .85, 200, 14, "Travellers come more often, and leave gold.", room=2),
    "farm": _t("Farm", "work", 0, {"wood": 40}, 1.3, 1.0, 60, 6, "Food that never runs out. Two can work it.", flat=1, feeds=1),
    "store": _t("Storehouse", "work", 0, {"wood": 50}, .9, .7, 160, 8, "A closer place to bring wood, stone and gold.", drop=["wood", "stone", "gold"]),
    "mill": _t("Mill", "work", 0, {"wood": 60}, .8, .8, 160, 9, "A closer place to bring food. Farms give more.", drop=["food"]),
    "dock": _t("Fishing dock", "work", 0, {"wood": 60}, .6, 1.2, 120, 9, "Stands at the shore. Fish that never run out.", shore=1, feeds=1, drop=["food"]),
    "market": _t("Market", "work", 1, {"wood": 80, "stone": 20}, 1.3, .9, 180, 11, "Swap what you have for what you need."),
    "school": _t("School", "work", 2, {"wood": 110, "stone": 60}, 1.15, .9, 220, 16, "Everyone works a quarter faster."),
    "barracks": _t("Barracks", "defend", 1, {"wood": 90, "stone": 30}, 1.2, .9, 260, 13, "Train guards here."),
    "tower": _t("Watchtower", "defend", 1, {"wood": 30, "stone": 50}, .5, .5, 260, 11, "Shoots raiders that come near."),
    "wall": _t("Wall", "defend", 1, {"stone": 4}, .5, .5, 160, 2, "Drag to draw a line. Raiders must break it.", grid=1),
    "gate": _t("Gate", "defend", 1, {"wood": 10, "stone": 6}, .5, .5, 200, 3, "Your people pass through a wall. Raiders don't.", grid=1),
    "smithy": _t("Smithy", "defend", 2, {"wood": 80, "stone": 60, "gold": 30}, 1.0, .8, 220, 14, "Guards and towers hit harder."),
    "monument": _t("Great monument", "pretty", 3, {"wood": 260, "stone": 320, "gold": 220}, 1.7, 1.7, 900, 40, "The last thing a city builds.", one=1),
    "fountain": _t("Fountain", "pretty", 1, {"stone": 40, "gold": 10}, .8, .8, 120, 6, "For the middle of a square."),
    "statue": _t("Statue", "pretty", 1, {"stone": 30, "gold": 15}, .45, .45, 120, 5, "Somebody important, probably."),
    "garden": _t("Garden", "pretty", 0, {"food": 15, "wood": 5}, .9, .7, 40, 3, "Flower beds with a low hedge.", flat=1),
    "flowers": _t("Flowers", "pretty", 0, {"food": 4}, .3, .3, 10, 1, "A patch of colour.", flat=1),
    "tree": _t("Tree", "pretty", 0, {"food": 4}, .3, .3, 20, 1, "The kind that grows here."),
    "lamp": _t("Street lamp", "pretty", 0, {"wood": 8}, .2, .2, 30, 1, "Lights up at night."),
    "bench": _t("Bench", "pretty", 0, {"wood": 5}, .34, .2, 20, 1, "Somewhere to sit."),
    "flag": _t("Flag", "pretty", 0, {"wood": 8}, .2, .2, 30, 1, "In your agent's colour."),
    "bridge": _t("Footbridge", "pretty", 0, {"wood": 25}, .5, 1.5, 120, 5, "Lies over water. People can cross it.", water=1, flat=1),
}
MAX_ITEMS, MAX_LAND, MAX_PATH, MAX_CLEAR, MAX_ROOMS = 320, 80, 400, 600, 14
MAX_STOCK, MAX_FOLK, MAX_GUARDS = 9999, 60, 24
REACH = 60.0           # how far from the middle anything may stand, in the town's units
_ROOM = re.compile(r"^(lead|dept|floor|meeting|lounge):.{0,60}$", re.S)


def blank() -> dict:
    """A town nobody has touched: nothing here is drawn any differently from before."""
    return {"items": [], "land": [], "paths": [], "clear": [], "rooms": {}, "game": None}


def empty(t: dict | None) -> bool:
    t = t or {}
    return not (t.get("items") or t.get("land") or t.get("paths") or t.get("clear") or t.get("rooms") or t.get("game"))


def _n(v, lo: float, hi: float, places: int = 2) -> float:
    if isinstance(v, bool) or not isinstance(v, (int, float)) or v != v:
        raise ValueError("not a number")
    return round(max(lo, min(hi, float(v))), places)


def _dabs(raw, limit: int, anchor: bool = True) -> tuple[list, int]:
    """[x, z, radius, anchor, (1 land or -1 water)] each; anything else is dropped."""
    out, lost = [], 0
    for d in raw if isinstance(raw, list) else []:
        try:
            if len(out) >= limit:
                lost += 1
                continue
            row = [_n(d[0], -REACH, REACH), _n(d[1], -REACH, REACH), _n(d[2], .05, 2.5), 1 if d[3] else 0]
            if not anchor:
                row.append(1 if d[4] > 0 else -1)
            out.append(row)
        except (ValueError, TypeError, IndexError, KeyError):
            lost += 1
    return out, lost


def _game(raw) -> dict | None:
    if not isinstance(raw, dict):
        return None

    def num(k, lo, hi, default=0, whole=True):
        try:
            v = _n(raw.get(k, default), lo, hi, 1)
        except ValueError:
            v = default
        return int(v) if whole else v
    stock, folk = raw.get("stock") or {}, raw.get("folk") or {}
    g = {"age": num("age", 0, len(AGES) - 1), "day": num("day", 1, 99999, 1), "clock": num("clock", 0, 24, 8, False),
         "seed": num("seed", 1, 2_000_000_000, 7), "raids": num("raids", 0, 9999), "raid_in": num("raid_in", 0, 3600, 240),
         "guards": num("guards", 0, MAX_GUARDS), "peace": bool(raw.get("peace")), "won": bool(raw.get("won")),
         "stock": {}, "folk": {}, "done": []}
    for k in KINDS:
        try:
            g["stock"][k] = int(_n(stock.get(k, 0), 0, MAX_STOCK))
        except (ValueError, AttributeError):
            g["stock"][k] = 0
    left = MAX_FOLK
    for k in JOBS:
        try:
            n = int(_n(folk.get(k, 0), 0, left))
        except (ValueError, AttributeError):
            n = 0
        g["folk"][k], left = n, left - n
    g["done"] = [str(x) for x in (raw.get("done") or [])[:40] if re.fullmatch(r"[a-z0-9_]{1,24}", str(x))]
    return g


def clean(raw) -> tuple[dict, int]:
    """The only way a town is kept. Returns (the town, how many things were not in the set)."""
    if not isinstance(raw, dict):
        raise ValueError("a town is a set of fields: items, land, paths, clear, rooms, game")
    out, lost, ones = blank(), 0, set()
    for it in raw.get("items") if isinstance(raw.get("items"), list) else []:
        try:
            t = str(it["t"])
            if t not in TYPES or len(out["items"]) >= MAX_ITEMS or (TYPES[t].get("one") and t in ones):
                raise ValueError(t)
            row = {"t": t, "x": _n(it["x"], -REACH, REACH), "z": _n(it["z"], -REACH, REACH),
                   "r": _n(it.get("r", 0), -7, 7), "a": 1 if it.get("a") else 0}
            if it.get("hp") is not None:
                hp = int(_n(it["hp"], 1, TYPES[t]["hp"]))
                if hp < TYPES[t]["hp"]:
                    row["hp"] = hp
            if it.get("p") is not None and _n(it["p"], 0, 1) < 1:
                row["p"] = _n(it["p"], 0, 1)         # still being built
            ones.add(t)
            out["items"].append(row)
        except (ValueError, TypeError, KeyError):
            lost += 1
    for key, limit, anchor in (("land", MAX_LAND, False), ("paths", MAX_PATH, True), ("clear", MAX_CLEAR, True)):
        out[key], n = _dabs(raw.get(key), limit, anchor)
        lost += n
    rooms = raw.get("rooms")
    for k, v in (rooms.items() if isinstance(rooms, dict) else []):
        try:
            if not _ROOM.match(str(k)) or len(out["rooms"]) >= MAX_ROOMS:
                raise ValueError(k)
            out["rooms"][str(k)] = [_n(v[0], -4000, 4000, 0), _n(v[1], -4000, 4000, 0)]
        except (ValueError, TypeError, IndexError, KeyError):
            lost += 1
    out["game"] = _game(raw.get("game"))
    return out, lost


# ---- keeping it ---------------------------------------------------------------------

def _path(store) -> Path:
    """Beside the person's own database, so whose town it is is whose store it is."""
    return Path(store.path).parent / FILE


def _cid(cfg: dict) -> str:
    return str(((cfg or {}).get("company") or {}).get("id") or "")


def _read(store) -> dict:
    try:
        d = json.loads(_path(store).read_text())
        return d if isinstance(d, dict) else {}
    except (OSError, ValueError):
        return {}


def _write(store, doc: dict) -> None:
    p = _path(store)
    fd, tmp = tempfile.mkstemp(dir=str(p.parent), prefix=".town-")
    try:
        with os.fdopen(fd, "w") as f:
            json.dump(doc, f, separators=(",", ":"))
        os.replace(tmp, p)
    except BaseException:
        Path(tmp).unlink(missing_ok=True)
        raise


def _which(cfg: dict, company) -> str:
    """The company whose town this is: the open one, or one of the person's parked ones (they
    switched while it was being played, and what they built belongs where they built it)."""
    cid = _cid(cfg)
    if company is None or str(company) == cid:
        return cid
    if str(company) in ((cfg or {}).get("companies") or {}):
        return str(company)
    raise ValueError("there is no such company here")


def load(cfg: dict, store) -> dict:
    """The open company's town: {items, …, rev}. Never raises: what can't be read is a town
    nobody has built."""
    row = _read(store).get(_cid(cfg)) or {}
    try:
        t = clean(row.get("town") or {})[0]
    except ValueError:
        t = blank()
    t["rev"] = int(row.get("rev") or 0) if isinstance(row.get("rev"), (int, float)) else 0
    t["company"] = _cid(cfg)
    return t


class Moved(Exception):
    """The town was changed somewhere else since the caller read it."""


def save(cfg: dict, store, raw: dict, base: int | None = None, start: bool = False, force: bool = False,
         company=None) -> tuple[dict, int]:
    """Keep a town. `base` is the rev the caller started from: a newer one is refused (Moved)
    unless forced. `start` marks the first save of a session, which keeps the town from before it."""
    town, lost = clean(raw)
    doc, cid = _read(store), _which(cfg, company)
    row = doc.get(cid) if isinstance(doc.get(cid), dict) else {}
    rev = int(row.get("rev") or 0)
    if base is not None and not force and int(base) != rev:
        raise Moved()
    if start:
        row["before"] = row.get("town") or blank()
    row["town"], row["rev"] = town, rev + 1
    doc[cid] = row
    _write(store, doc)
    return {**town, "rev": rev + 1}, lost


def restore(cfg: dict, store) -> dict | None:
    """Swap the town with the one from before the last session. None when there is none."""
    doc, cid = _read(store), _cid(cfg)
    row = doc.get(cid)
    if not isinstance(row, dict) or "before" not in row:
        return None
    row["town"], row["before"] = row["before"], row.get("town") or blank()
    row["rev"] = int(row.get("rev") or 0) + 1
    _write(store, doc)
    return load(cfg, store)


def table() -> dict:
    """What the page needs to know about the pieces, once."""
    return {"types": TYPES, "ages": AGES, "cats": CATS, "kinds": list(KINDS),
            "max": {"items": MAX_ITEMS, "land": MAX_LAND, "paths": MAX_PATH, "clear": MAX_CLEAR,
                    "folk": MAX_FOLK, "guards": MAX_GUARDS, "stock": MAX_STOCK}}


# ---- said in words -------------------------------------------------------------------

def counts(t: dict) -> dict[str, int]:
    out: dict[str, int] = {}
    for it in t.get("items") or []:
        out[it["t"]] = out.get(it["t"], 0) + 1
    return out


def summary(t: dict) -> str:
    """One line: "Village, day 4 · 9 buildings, 14 people"."""
    if empty(t):
        return "nothing built yet"
    g = t.get("game") or {}
    n = len(t.get("items") or [])
    bits = []
    if g:
        bits.append(f"{AGES[g['age']]['label']}, day {g['day']}")
    bits.append(f"{n} {'piece' if n == 1 else 'pieces'} built")
    if g:
        folk = sum(g["folk"].values())
        bits.append(f"{folk} {'person' if folk == 1 else 'people'}" + (f", {g['guards']} guards" if g["guards"] else ""))
    if t.get("rooms"):
        bits.append(f"{len(t['rooms'])} districts moved")
    return " · ".join(bits)


def text(t: dict) -> str:
    """`bento office town`: a terminal has the plan, not the game."""
    lines = ["  " + summary(t)]
    if not empty(t):
        c = counts(t)
        for cat, label in CATS.items():
            row = [f"{TYPES[k]['label']}{f' ×{c[k]}' if c[k] > 1 else ''}" for k in TYPES if k in c and TYPES[k]["cat"] == cat]
            if row:
                lines.append(f"    {label:<8} {', '.join(row)}")
        g = t.get("game")
        if g:
            lines.append("    Stores   " + " · ".join(f"{k} {g['stock'][k]}" for k in KINDS)
                         + (" · raids off" if g["peace"] else f" · {g['raids']} raids held off"))
    lines.append("\n  Playing and editing need the picture: on the desktop, the Town's Play and Edit buttons.")
    return "\n".join(lines)
