"""Towns you can keep, swap and pass on: a shelf of them, and one file for each.

The Town (24t-island.js) draws the office as a place, and town.py keeps the one somebody built.
Asked for as "build your own worlds, with your agents inside … install or put in our own town
… customize the worlds inside that". So a town is now a thing by itself: where it stands, how it
looks (office.clean_look) and what is built on it, under a name. There is a shelf of them per
account: the ones that ship here, the ones the person kept, the ones they added from a file.

Seven rules (tests/test_townkit.py):

- **One reader** (`read`). A file goes through office.py's and town.py's own closed sets, here and
  where it lands. Nothing in a town runs, and no string of it reaches a painter.
- **Only the place travels.** Never a department's name, how many houses it has, where it was
  dragged, or the state of somebody's game beyond how far the town had grown.
- **What stands on the new land travels, the rest stays.** Pieces there are kept against that
  land's own origin (town.py `a`), so they fit under any company's departments. A piece among the
  publisher's own rooms could land on somebody else's desk: it is left behind, and counted.
- **Adding opens nothing.** A town from a file goes on the shelf; the person opens it.
- **Opening one keeps the way back.** The place and the town from before are kept whole, so
  `undo` is exact whatever was played in between, and asked again it swaps them back.
- **The people are untouched.** Departments, desks, houses and moved districts stay as they are:
  a town is where the office stands, never who works in it.
- **No agent tool.** An agent may restyle the place (set_office); which town stands is the person's.

No HTTP and no asyncio: `bento office towns` works with the server down.
"""
from __future__ import annotations

import json
import math
import os
import re
import secrets
import tempfile
import time
from pathlib import Path

from . import office as officemod
from . import town as townmod

FORMAT = "bento-town/1"
FILE = "towns.json"
MAX_TOWNS = 40
MAX_BYTES = 400_000
NAME_MAX, BLURB_MAX = 40, 160
PLACE = ("setting", "look", "trees", "train")
_ID = re.compile(r"^[a-z0-9-]{1,60}$")


#: Where a town on the shelf came from. Only "mine" is the person's own to publish.
SOURCES = ("mine", "file", "registry")


def is_look(pkg: dict) -> bool:
    """A look (a skin): the place and its parts and colours, with nothing built in it. Opening one
    changes how the town looks and leaves what stands in it."""
    return not any(pkg["town"].get(k) for k in ("items", "land", "paths", "clear"))


def _words(v, limit: int) -> str:
    return officemod._plain(v if isinstance(v, str) else "", limit)


# ---- the one reader ------------------------------------------------------------------

def read(raw) -> tuple[dict, list[str]]:
    """A town file, or its text, held to the closed sets. Returns (the town, what was left out)."""
    if isinstance(raw, (str, bytes)):
        if len(raw) > MAX_BYTES:
            raise ValueError("that file is too big to be a town")
        try:
            raw = json.loads(raw)
        except (ValueError, RecursionError):
            raise ValueError("that isn't a town file") from None
    if not isinstance(raw, dict) or raw.get("format") != FORMAT:
        raise ValueError("that isn't a town file")
    name = _words(raw.get("name"), NAME_MAX)
    if not name:
        raise ValueError("the town in that file has no name")
    left: list[str] = []
    src = raw.get("place") if isinstance(raw.get("place"), dict) else {}
    place = {k: officemod.ISLAND_DEFAULT.get(k) for k in ("setting", "trees", "train")}
    for k in ("setting", "trees", "train"):
        if k in src:
            try:
                place[k] = officemod.clean_island({k: src[k]})[k]
            except ValueError:
                left.append(f"its {k}")
    place["look"], lost = officemod.clean_look(src.get("look"), strict=False)
    left += [f"its {x}" for x in lost]
    body = raw.get("town") if isinstance(raw.get("town"), dict) else {}
    built, dropped = townmod.clean({k: body.get(k) for k in ("items", "land", "paths", "clear")})
    if dropped:
        left.append(f"{dropped} {'piece' if dropped == 1 else 'pieces'} Bento doesn't know")
    built, away = _portable(built)
    if away:
        left.append(f"{away} {'piece' if away == 1 else 'pieces'} that stood among somebody's departments")

    def whole(k, lo, hi, default):
        v = raw.get(k)
        return max(lo, min(hi, v)) if isinstance(v, int) and not isinstance(v, bool) else default
    return {"format": FORMAT, "name": name, "blurb": _words(raw.get("blurb"), BLURB_MAX), "place": place,
            "town": built, "age": whole("age", 0, len(townmod.AGES) - 1, 1),
            "seed": whole("seed", 1, 2_000_000_000, 7)}, left


def _portable(t: dict) -> tuple[dict, int]:
    """What can stand in anybody's town: the pieces on the new land, finished and whole."""
    items = [{k: it[k] for k in ("t", "x", "z", "r", "a")} for it in t["items"] if it.get("a")]
    out, away = {"items": items}, len(t["items"]) - len(items)
    for k in ("land", "paths", "clear"):
        out[k] = [d for d in t[k] if d[3]]
        away += len(t[k]) - len(out[k]) if k != "clear" else 0
    return out, away


def export(cfg: dict, store, ref: str = "now", name: str = "", blurb: str = "", look: bool = False) -> tuple[dict, list[str]]:
    """The file for one town: "now" is the one standing, anything else is one on the shelf."""
    if ref != "now":
        return read(dict(find(store, ref)["pkg"]))
    t = townmod.load(cfg, store)
    g = t.get("game") or {}
    isl = officemod.current(cfg)["island"]
    return read({"format": FORMAT, "name": name or "My town", "blurb": blurb,
                 "place": {k: isl[k] for k in PLACE if k in isl}, "town": {} if look else t,
                 "age": g.get("age", 1), "seed": g.get("seed", 7)})


# ---- the shelf -----------------------------------------------------------------------

def _path(store) -> Path:
    return Path(store.path).parent / FILE


def _load(store) -> dict:
    try:
        d = json.loads(_path(store).read_text())
    except (OSError, ValueError):
        d = {}
    d = d if isinstance(d, dict) else {}
    return {"towns": [r for r in d.get("towns") or [] if isinstance(r, dict) and _ID.match(str(r.get("id") or ""))]
            if isinstance(d.get("towns"), list) else [],
            **{k: d[k] if isinstance(d.get(k), dict) else {} for k in ("before", "opened", "kept")}}


def _write(store, doc: dict) -> None:
    p = _path(store)
    fd, tmp = tempfile.mkstemp(dir=str(p.parent), prefix=".towns-")
    try:
        with os.fdopen(fd, "w") as f:
            json.dump(doc, f, separators=(",", ":"))
        os.replace(tmp, p)
    except BaseException:
        Path(tmp).unlink(missing_ok=True)
        raise


def shelf(store) -> list[dict]:
    """Every town here: [{id, from: bento|mine|file, pkg}]. One that can't be read is not shown."""
    out = [{"id": k, "from": "bento", "pkg": read(p)[0]} for k, p in starters().items()]
    for r in _load(store)["towns"]:
        try:
            out.append({"id": r["id"], "from": r["from"] if r.get("from") in SOURCES else "mine", "pkg": read(r.get("pkg"))[0]})
        except ValueError:
            continue
    return out


def find(store, ref: str) -> dict:
    """A town on the shelf by its id or the name on screen."""
    ref = str(ref or "").strip()
    rows = shelf(store)
    hit = next((r for r in rows if r["id"] == ref), None) or \
        next((r for r in rows if r["pkg"]["name"].lower() == ref.lower()), None)
    if not hit:
        raise ValueError(f"there is no town called '{officemod._plain(ref, 60)}' here")
    return hit


def _free(store, name: str) -> str:
    taken = {r["pkg"]["name"].lower() for r in shelf(store)}
    base, n = name, 2
    while name.lower() in taken:
        name = f"{base[:NAME_MAX - 4]} {n}"
        n += 1
    return name


def _put(store, pkg: dict, source: str) -> dict:
    doc = _load(store)
    if len(doc["towns"]) >= MAX_TOWNS:
        raise ValueError(f"You already keep {MAX_TOWNS} towns. Remove one first.")
    pkg["name"] = _free(store, pkg["name"])
    slug = re.sub(r"[^a-z0-9]+", "-", pkg["name"].lower()).strip("-")[:40] or "town"
    row = {"id": f"{slug}-{secrets.token_hex(3)}", "from": source, "at": int(time.time()), "pkg": pkg}
    doc["towns"].append(row)
    _write(store, doc)
    return row


def keep(cfg: dict, store, name: str, blurb: str = "", look: bool = False) -> tuple[dict, list[str]]:
    """Put the town that stands now on the shelf, under a name; `look` keeps only how it looks."""
    if not _words(name, NAME_MAX):
        raise ValueError("give the town a name first")
    pkg, left = export(cfg, store, "now", name, blurb, look)
    row = _put(store, pkg, "mine")
    if not look:                    # a kept look has not kept what is built
        doc = _load(store)
        doc["kept"][townmod._cid(cfg)] = _mark(cfg, store)
        _write(store, doc)
    return row, left


def add(store, raw) -> tuple[dict, list[str]]:
    """Put a town from a file on the shelf. It is not opened."""
    pkg, left = read(raw)
    return _put(store, pkg, "file"), left


def remove(store, ref: str) -> str:
    row = find(store, ref)
    if row["from"] == "bento":
        raise ValueError(f"{row['pkg']['name']} ships with Bento, so it stays on the shelf")
    doc = _load(store)
    doc["towns"] = [r for r in doc["towns"] if r["id"] != row["id"]]
    _write(store, doc)
    return row["pkg"]["name"]


# ---- opening one ---------------------------------------------------------------------

def _mark(cfg: dict, store) -> dict:
    """Which town stands, to tell later whether somebody changed it."""
    isl = officemod.current(cfg)["island"]
    return {"rev": townmod.load(cfg, store)["rev"], "place": {k: isl[k] for k in PLACE if k in isl}}


def unkept(cfg: dict, store) -> bool:
    """Something is built here that is on no shelf: worth a word before another town is opened."""
    doc, cid, now = _load(store), townmod._cid(cfg), _mark(cfg, store)
    return not townmod.empty(townmod.load(cfg, store)) and now not in (doc["opened"].get(cid), doc["kept"].get(cid))


def _stands(cfg: dict, store) -> dict:
    cur = officemod.current(cfg)
    t = townmod.load(cfg, store)
    return {"look": cur["look"], "place": {k: cur["island"].get(k) for k in PLACE if k in cur["island"]},
            "town": {k: t[k] for k in townmod.blank()}}


def _stand(cfg: dict, store, look: str, place: dict, built: dict | None) -> None:
    """`built` None leaves what is built as it stands."""
    officemod.save(cfg, store, {"look": look, "island": {**place, "look": place.get("look") or {}}})
    if built is not None:
        townmod.save(cfg, store, built, start=True, force=True)


def use(cfg: dict, store, ref: str, look: bool = False) -> dict:
    """Open a town: the office stands in it from now on. A look, or `look`, changes only how it
    looks. The caller saves config."""
    row = find(store, ref)
    pkg, doc, was, cid = row["pkg"], _load(store), _stands(cfg, store), townmod._cid(cfg)
    # looking through the shelf: opening another without touching this one keeps the first way back
    looking = isinstance(doc["before"].get(cid), dict) and doc["opened"].get(cid) == _mark(cfg, store)
    built = {**townmod.blank(), **pkg["town"], "rooms": was["town"]["rooms"]}
    if pkg["town"]["items"]:
        # the land in front is as big as the town had grown (24td TG_LAND), so its age comes along
        built["game"] = {"age": pkg["age"], "seed": pkg["seed"], "day": 1, "clock": 9, "raid_in": 240,
                         "stock": {"food": 120, "wood": 140, "stone": 60, "gold": 20}, "folk": {"idle": 6}}
    look = look or is_look(pkg)
    _stand(cfg, store, "island", pkg["place"], None if look else built)
    if not looking:
        # after a look, the way back is the look alone: what is built meanwhile stays
        doc["before"][cid] = {k: was[k] for k in ("look", "place")} if look else was
    elif not look:
        doc["before"][cid].setdefault("town", was["town"])       # a look first, now a whole town
    doc["opened"][cid] = _mark(cfg, store)
    _write(store, doc)
    return row


def undo(cfg: dict, store) -> bool:
    """The place and the town from before one was opened; asked again, it swaps them back."""
    doc, cid = _load(store), townmod._cid(cfg)
    was = doc["before"].get(cid)
    if not isinstance(was, dict) or not isinstance(was.get("place"), dict):
        return False
    now, built = _stands(cfg, store), was.get("town")
    if not isinstance(built, dict):
        now.pop("town")
        built = None
    _stand(cfg, store, was.get("look") or "island", was["place"], built)
    doc["before"][cid] = now
    doc["opened"].pop(cid, None)
    _write(store, doc)
    return True


# ---- what the page and the terminal say ----------------------------------------------

def card(row: dict) -> dict:
    p = row["pkg"]
    return {"id": row["id"], "from": row["from"], "name": p["name"], "blurb": p["blurb"], "place": p["place"],
            "skin": is_look(p), "age": townmod.AGES[p["age"]]["label"] if p["town"]["items"] else "", "pieces": len(p["town"]["items"])}


def view(cfg: dict, store) -> dict:
    return {"towns": [card(r) for r in shelf(store)], "max": MAX_TOWNS,
            "undo": isinstance(_load(store)["before"].get(townmod._cid(cfg)), dict),
            "unkept": unkept(cfg, store)}


def text(cfg: dict, store) -> str:
    who, lines = {"bento": "ships with Bento", "mine": "yours", "file": "from a file", "registry": "from the registry"}, []
    for r in shelf(store):
        c = card(r)
        built = f"{c['age'].lower()}, {c['pieces']} pieces" if c["pieces"] else "a look"
        lines += [f"  {c['name']:<20} {officemod.setting_words(c['place'])} · {built} · {who[c['from']]}"]
        if c["blurb"]:
            lines.append(f"    {c['blurb']}")
    lines += ["", "  bento office towns use NAME · look NAME · keep NAME · keeplook NAME · add FILE · export NAME|now FILE · rm NAME · undo",
              "  Share one of yours: bento registry push town NAME"]
    return "\n".join(lines)


# ---- in the registry -----------------------------------------------------------------
# Kind `town` (registryhub.KINDS): a town or a look, as the same package a file is. Preview and
# install are one computation, a new row on the shelf, never opened by itself.

def publishable(store) -> list[dict]:
    """Only what this person kept: not Bento's, and not what somebody else made."""
    return [{"id": r["id"], "name": r["pkg"]["name"] + (" (a look)" if is_look(r["pkg"]) else "")}
            for r in shelf(store) if r["from"] == "mine"]


def package(cfg: dict, store, ref: str) -> dict:
    row = find(store, ref)
    if row["from"] != "mine":
        raise ValueError(f"{row['pkg']['name']} " + ("ships with Bento" if row["from"] == "bento" else
                         "was made by somebody else") + ". Keep a town of your own and publish that")
    return {**row["pkg"], "description": row["pkg"]["blurb"]}


def words(pkg: dict) -> list[str]:
    """What it is, in sentences, for the card, the terminal and the report."""
    place, n = pkg["place"], len(pkg["town"]["items"])
    look = place.get("look") or {}
    out = ["A look: it changes how your town looks and keeps everything you built." if is_look(pkg) else
           f"A whole town: {n} {'piece' if n == 1 else 'pieces'}, as far as the {townmod.AGES[pkg['age']]['label']} age.",
           f"Place: {officemod.setting_words(place)}."]
    if any(k in look for k in officemod.LOOK_COLORS):
        out.append("Its own colours for: " + ", ".join(k for k in officemod.LOOK_COLORS if k in look) + ".")
    return out + ["It carries no people, departments or work."]


def preview(store, raw) -> dict:
    """What getting it would put on the shelf. Writes nothing."""
    pkg, left = read(raw)
    name, full = _free(store, pkg["name"]), len(_load(store)["towns"]) >= MAX_TOWNS
    return {**card({"id": "", "from": "registry", "pkg": {**pkg, "name": name}}), "words": words(pkg), "dropped": left,
            "renamed": name != pkg["name"], "fits": not full,
            "why_not": f"You already keep {MAX_TOWNS} towns. Remove one first." if full else ""}


def install(store, raw) -> tuple[dict, list[str]]:
    pkg, left = read(raw)
    return _put(store, pkg, "registry"), left


def update(store, tid: str, raw) -> tuple[dict, list[str]]:
    """A newer version of one from the registry: the same row, under the name it has here."""
    pkg, left = read(raw)
    doc = _load(store)
    row = next((r for r in doc["towns"] if r["id"] == tid and r.get("from") == "registry"), None)
    if not row:
        raise ValueError("the town this listing put here is gone, so there is nothing to update")
    pkg["name"] = read(row["pkg"])[0]["name"]
    row["pkg"] = pkg
    _write(store, doc)
    return row, left


# ---- the ones that ship --------------------------------------------------------------
# Drawn as streets round a square, on the new land by (p, q): p to your right, q towards you as
# you look at the town. Streets are laid first, then the pieces in order: one that would stand on
# a street or in another piece is left out, so a plan can be generous. The test measures every
# finished one with the game's own rule (tgFits).

_S = .70711


def _turned(dp: float, dq: float) -> float:
    """The turn that makes a piece look along (dp, dq)."""
    return round(math.atan2(_S * (dp + dq), _S * (dq - dp)), 2)


def _corners(t, p, q, r, grow=0.0):
    k = townmod.TYPES[t]
    w, d, a = k["w"] / 2 + grow, k["d"] / 2 + grow, r - math.pi / 4
    c, s = math.cos(a), math.sin(a)
    return [(p + x * c + z * s, q - x * s + z * c)
            for x, z in ((0, 0), (-w, -d), (w, -d), (-w, d), (w, d), (0, -d), (0, d), (-w, 0), (w, 0))]


def _holds(t, p, q, r, x, z, grow=0.0) -> bool:
    k, a = townmod.TYPES[t], r - math.pi / 4
    c, s, dx, dz = math.cos(a), math.sin(a), x - p, z - q
    return abs(dx * c - dz * s) <= k["w"] / 2 + grow and abs(dx * s + dz * c) <= k["d"] / 2 + grow


def _lay(rows, lanes) -> dict:
    """rows: (type, p, q) looking at you, or (type, p, q, (dp, dq)). lanes: lists of points."""
    dabs, stand = [], []
    for lane in lanes:
        for (p0, q0), (p1, q1) in zip(lane, lane[1:]):
            n = max(1, round(math.hypot(p1 - p0, q1 - q0) / .34))
            dabs += [(p0 + (p1 - p0) * i / n, q0 + (q1 - q0) * i / n) for i in range(n + 1)]
    dabs = list(dict.fromkeys((round(p, 2), round(q, 2)) for p, q in dabs))[:townmod.MAX_PATH]
    for t, p, q, *look in rows:
        r, k = _turned(*(look[0] if look else (0, 1))), townmod.TYPES[t]
        if not k.get("grid"):
            pts = _corners(t, p, q, r, .04)
            if any(_holds(*o, x, z, .04) for o in stand for x, z in pts) or \
                    any(_holds(t, p, q, r, x, z, .04) for o in stand for x, z in _corners(*o)):
                continue
            if t in ("house", "farm", "garden", "tree", "inn", "school", "store", "mill") and \
                    any(_holds(t, p, q, r, x, z, .16) for x, z in dabs):
                continue
        stand.append((t, p, q, r))

    def at(p, q):
        return round(_S * (p + q), 2), round(_S * (q - p), 2)
    return {"items": [dict(zip(("x", "z"), at(p, q)), t=t, r=r, a=1) for t, p, q, r in stand],
            "paths": [[*at(p, q), .27, 1] for p, q in dabs], "land": [], "clear": []}


def _arc(cp, cq, rp, rq, a0, a1, n):
    """n points on an oval round (cp, cq); 0 is to the right, 90 towards you."""
    out = []
    for i in range(n):
        a = math.radians(a0 + (a1 - a0) * i / max(1, n - 1))
        out.append((cp + math.cos(a) * rp, cq + math.sin(a) * rq))
    return out


def _round(t, cp, cq, rp, rq, a0, a1, n):
    """Pieces along an oval, looking in at its middle."""
    return [(t, p, q, ((cp - p) / rp, (cq - q) / rq)) for p, q in _arc(cp, cq, rp, rq, a0, a1, n)]


def _square():
    """A market square with two rings of houses round it."""
    c = (0, 1.2)
    lanes = [_arc(*c, 1.75, 1.45, 0, 360, 34), [(0, -1.0), (0, -.2)], [(1.7, 1.5), (3.6, 2.2), (6.2, 2.0)],
             [(-1.7, 1.5), (-3.6, 2.2), (-6.2, 2.0)], [(.5, 2.6), (1.2, 4.0), (.8, 5.2)]]
    r = [("hall", 0, -1.9), ("fountain", *c), ("market", -.1, 3.45, (0, -1)), ("inn", 2.0, -1.6, (-.5, 1)), ("school", -2.1, -1.6, (.5, 1))]
    r += [("lamp", p, q) for p, q in _arc(*c, 1.25, 1.0, 45, 315, 4)] + _round("bench", *c, 1.0, .8, 0, 180, 2)
    r += _round("house", *c, 2.75, 2.35, -28, 208, 9) + _round("house", *c, 4.15, 3.3, -38, 218, 12) + _round("house", *c, 5.6, 3.9, -30, 210, 9)
    r += _round("garden", *c, 6.4, 3.4, -20, 200, 5) + _round("tree", *c, 3.45, 2.8, -40, 220, 13) + _round("flowers", *c, 2.1, 1.85, 10, 170, 5)
    return _lay(r, lanes)


def _walled():
    """A keep's yard inside a wall, and the village that grew outside its gate."""
    r = [("hall", 0, -1.7), ("statue", 0, -.1), ("barracks", 2.0, -1.6, (-.4, 1)), ("smithy", -2.0, -1.6, (.4, 1)), ("well", 1.8, .3),
         ("store", -1.9, .2, (1, .3))]
    for i in range(-6, 7):
        r.append(("gate" if i == 0 else "wall", i * .5, 1.5))
        if abs(i) == 6:
            r += [("wall", i * .5, 1.5 - k * .5) for k in range(1, 9)]
    r += [("tower", s * 3.62, q) for s in (1, -1) for q in (1.75, -2.4)] + [("flag", s * .55, 2.0) for s in (1, -1)]
    lanes = [[(0, -.9), (0, .2), (0, 2.4)], [(0, 2.4), (1.6, 3.2), (3.8, 3.3), (5.6, 2.2), (6.0, .4)], [(0, 2.4), (-1.6, 3.2), (-3.8, 3.3), (-5.6, 2.2), (-6.0, .4)],
             [(0, 2.4), (0, 3.6), (.3, 5.2)]]
    for s in (1, -1):
        r += [("house", s * 1.5, 2.35), ("house", s * 2.6, 2.5), ("house", s * 4.5, 2.2, (s * .5, 1)), ("house", s * 5.0, .9, (s, .2)),
              ("house", s * 4.9, -.4, (s, 0)), ("house", s * 1.2, 4.0, (-s, -.4)), ("house", s * 2.5, 4.1, (0, -1)), ("house", s * 3.8, 4.2, (0, -1)),
              ("house", s * 5.2, 3.7, (-s * .6, -1)), ("house", s * 1.5, 5.1, (-s, 0)), ("garden", s * 3.0, 5.1), ("lamp", s * .5, 3.0),
              ("tree", s * 4.4, 5.0), ("tree", s * 6.6, 1.6), ("tree", s * 6.7, -.6), ("tree", s * 5.9, -1.2), ("tree", s * 6.3, 3.1)]
    return _lay(r, lanes)


def _fields():
    """One bending street, a mill and farms between trees."""
    lanes = [[(0, -1.0), (.2, 0), (-.5, 1.3), (.3, 2.7), (-.3, 4.1), (.4, 5.3)], [(-.5, 1.3), (-2.4, 1.5), (-4.4, .8), (-6, 1.2)],
             [(.3, 2.7), (2.2, 2.4), (4.2, 3.0), (6, 2.5)]]
    r = [("hall", 0, -1.9), ("mill", 2.7, -1.0), ("store", -2.0, -1.6, (.5, 1)), ("well", 1.0, .2), ("bench", 1.0, .75)]
    r += [("house", 1.0, 1.5, (-1, -.1)), ("house", -1.4, .5, (1, .4)), ("house", 2.2, 1.6, (0, 1)), ("house", 3.5, 1.7, (-.2, 1)), ("house", -1.6, 2.4, (.3, -1)),
          ("house", -2.8, 2.4, (0, -1)), ("house", -2.8, .3, (.2, 1)), ("house", 1.3, 3.6, (-1, -.5)), ("house", 2.6, 3.4, (0, -1)), ("house", -1.4, 3.9, (1, .1)),
          ("house", 1.4, 4.9, (-1, 0)), ("house", -4.2, 1.9, (.1, -1)), ("house", 4.7, 2.0, (0, 1))]
    r += [("farm", 4.6, -.9), ("farm", 4.7, .4), ("farm", -4.6, -1.0), ("farm", -4.9, 3.2), ("farm", -3.2, 4.1), ("farm", 4.0, 4.4), ("garden", -.6, 3.0), ("garden", 1.9, .5)]
    r += [("tree", p, q) for p, q in ((1.5, -1.6), (-1.0, -.7), (3.4, .9), (6.2, -.4), (6.3, 1.1), (6.2, 3.7), (5.4, 4.0), (2.6, 4.6), (-.9, 5.2), (-2.0, 5.1), (-4.7, 4.5),
                                      (-6.3, 2.4), (-6.2, .2), (-3.4, -.6), (-3.2, -1.9), (1.7, 2.9), (-3.7, 2.7), (3.6, -1.9), (6.0, -1.7), (-6.2, -1.4))]
    r += [("flowers", p, q) for p, q in ((.8, -.6), (-.9, 2.3), (.9, 4.2), (-3.4, 1.8), (3.2, 2.9))] + [("lamp", .75, 2.3), ("lamp", -.95, 1.0), ("lamp", .35, 4.5)]
    return _lay(r, lanes)


def _gardens():
    """A city in crescents round its monument, with gardens between them."""
    c = (0, 1.7)
    lanes = [_arc(*c, 1.6, 1.5, 0, 360, 34), _arc(*c, 4.2, 3.3, -35, 215, 44), [(0, -1.1), (0, .2)]] + \
            [[(c[0] + math.cos(a) * 1.6, c[1] + math.sin(a) * 1.5), (c[0] + math.cos(a) * 7.0, c[1] + math.sin(a) * 4.6)]
             for a in map(math.radians, (0, 45, 90, 135, 180))]
    r = [("hall", 0, -2.0), ("monument", *c), ("school", 2.3, -1.8, (-.4, 1)), ("inn", -2.3, -1.8, (.4, 1)), ("market", 3.9, -1.7, (-.4, 1)), ("smithy", -3.9, -1.7, (.4, 1))]
    r += _round("fountain", *c, 2.75, 2.2, 22, 158, 4) + _round("garden", *c, 3.0, 2.35, -20, 200, 7) + _round("statue", *c, 2.2, 1.95, -30, 210, 2)
    r += _round("house", *c, 5.05, 4.0, -40, 220, 19) + _round("house", *c, 6.2, 4.75, -36, 216, 19) + _round("house", *c, 7.3, 4.9, -30, 210, 9)
    r += _round("tree", *c, 3.6, 2.8, -40, 220, 15) + _round("lamp", *c, 2.05, 1.85, 10, 170, 6) + _round("bench", *c, 2.1, 1.9, 0, 180, 4)
    return _lay(r, lanes)


#: id -> (name, what it is, the look in office.THEMES, layout, how far it has grown)
_STARTERS = {
    "emberwick": ("Emberwick", "A castle school over a winter lake: spires, lit halls and the Ember tower.", "emberwick", None, 0),
    "lantern-bay": ("Lantern Bay", "White houses under teal roofs, on small islands with lamps along the square.", "bay", _square, 2),
    "rosewall": ("Rosewall", "Pink stone inside a wall, slate-blue roofs and a yard for the guard.", "rose", _walled, 2),
    "blossom-vale": ("Blossom Vale", "Farms and a mill between trees in flower.", "blossom", _fields, 2),
    "sunstone-wells": ("Sunstone Wells", "Sand, clay walls and flat roofs round a cool square.", "desert", _square, 2),
    "frostlight": ("Frostlight", "Log houses with red roofs in deep snow.", "snow", _fields, 2),
    "copper-reach": ("Copper Reach", "A city on green canals, copper roofs and gardens round a monument.", "copper", _gardens, 3),
    "highstair": ("Highstair", "A hill town under the mountains at the blue hour, drawn like a photograph.", "peak", None, 0),
}


def starters() -> dict[str, dict]:
    return {k: {"format": FORMAT, "name": name, "blurb": blurb, "age": age, "seed": 7,
                "place": {"setting": officemod.THEMES[theme]["setting"], "look": officemod.THEMES[theme]["look"],
                          "trees": "some", "train": True}, "town": lay() if lay else {}}
            for k, (name, blurb, theme, lay, age) in _STARTERS.items()}
