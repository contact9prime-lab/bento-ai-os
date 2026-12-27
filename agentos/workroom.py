"""The room a mission (or a goal) is worked in, on a full screen, from its first minute.

Asked for as "when the machine starts up it doesn't open up in that way, it opens up in a very basic, nascent way",
and "the Telegram updates of the missions also comes in that amazing representation of the stage". The Stage could
draw one mission after about ten minutes of an AI's work, and only when somebody pressed for it. This is there at
once and for every mission: a wall its papers go up on and a table its work lies on (assets/stage/workroom.js, on
the Stage's engine). A question it looks into is a blank card until there's an answer, its plan is stamped as steps
finish, what it made lies there to be read, and a sealed letter means it needs a yes.

Rules:
- **Everything in the room is in the record.** `view` reads pursuit.py, goals.py and goalbox's count, and keeps nothing.
- **It is told in chapters** (`chapters`): where it stands, what it found, the plan, what it made, how far it is and
  what it needs. Each is a place to stand in the room and a few words. A chapter with nothing in it isn't there.
- **The same drawing everywhere**: live in the Stage's locked frame, finished pictures where that is too much, and a
  picture beside the news on Telegram and WhatsApp. The words of the frame are data; nothing in it can act.
- **Its own picture is an AI's work and is asked for** (big.py). When there is one, it is a chapter here too.
- **It stands in the world its subject has** (storyroom.look_of, as an answer does): a bright studio, a dark room of
  light for money and technology, the Moon, open water, or paper by a window. The person can choose another (`set_look`).
- Pictures belong to one state (`sig`) and are never backed up.

Faces: GUI, phone and SUI draw it (24zn). TUI: `text`, and `bento mission show`. No agent tool."""
from __future__ import annotations

import asyncio
import contextlib
import hashlib
import json
import re
import time
from pathlib import Path

PICTURES = ".workroom-pictures"                 # in backup.SKIP_NAMES: every one can be taken again
SIZES = {"wide": (1440, 900), "tall": (430, 860), "phone": (430, 760)}
KEEP = 6
CARDS, STEPS, PAGES = 6, 5, 3
_BUSY: dict = {}
_ONE = asyncio.Semaphore(1)      # its own turn: behind the Goals scene's many pictures the first minute was a black screen


def _cut(t, n: int) -> str:
    from .goals import _plain
    t = " ".join(re.sub(r"[*_`#>]+", "", str(t or "")).split())
    return t if len(t) <= n else _plain(t, n)


#: The worlds a room can stand in, in the words somebody chooses one by. The drawing is assets/stage/world.js.
WORLDS = {"studio": "Bright studio", "night": "Light in the dark", "space": "The Moon", "sea": "Open water", "paper": "Paper and wood"}
_DDL = "CREATE TABLE IF NOT EXISTS room_looks (ref TEXT PRIMARY KEY, look TEXT, at REAL)"


def _look(store, ref: str, title: str, about: str, more: str = "") -> dict:
    """Which world this one is in: the person's choice, else what it is about, the title first."""
    from . import storyroom
    store.db.execute(_DDL)
    r = store.db.execute("SELECT look FROM room_looks WHERE ref=?", (ref,)).fetchone()
    mine = r["look"] if r and r["look"] in WORLDS else ""
    return {"look": mine or storyroom.look_of({"title": title, "caption": about, "items": [{"text": more}]}), "chosen": bool(mine)}


def set_look(store, cfg: dict, kind: str, id_: str, look: str) -> str:
    """The person's choice of world. '' lets Bento choose again. A goal its mission works on has its mission's room."""
    look = str(look or "")
    if look and look not in WORLDS:
        raise ValueError("it can stand in " + ", ".join(WORLDS.values()))
    d = read(store, cfg, kind, id_)
    if look:
        store.db.execute("INSERT INTO room_looks (ref, look, at) VALUES (?,?,?) ON CONFLICT(ref) DO UPDATE SET look=excluded.look, at=excluded.at", (f"{d['kind']}:{d['id']}", look, time.time()))
    else:
        store.db.execute("DELETE FROM room_looks WHERE ref=?", (f"{d['kind']}:{d['id']}",))
    store.db.commit()
    return look


def _question(q: str) -> str:
    """The question itself: the first sentence that asks, without how to go about it."""
    m = re.match(r"(.{8,110}?\?)", " ".join(str(q or "").split()))
    return m[1] if m else _cut(q, 80)


def _lines(cfg: dict, rel: str) -> list[str]:
    """The first words of a page it made, read as text. A picture or a program has none."""
    from . import pursuit as pm
    at = pm.file_of(cfg, rel) if rel and str(rel).lower().endswith((".md", ".txt")) else ""
    try:
        body = Path(at).read_bytes()[:12000].decode("utf-8", "replace") if at else ""
    except OSError:
        return []
    out = [_cut(re.sub(r"^\s*(?:[-*+]|\d+[.)])\s+", "", ln), 150) for ln in str(body).splitlines() if ln.strip() and not re.match(r"^\s*[|\-=]{2,}", ln)]
    return [x for x in out if x][1:9] if len(out) > 1 else out[:8]


def _num(n, unit: str) -> str:
    from . import goalbox
    return goalbox._num(n) + (" " + unit if unit else "")


def _thing(cell: dict, title: str) -> dict:
    from . import goalbox
    thing = cell.get("thing") or goalbox.guess(title)
    return {"thing": thing if thing in goalbox.THINGS else "stones", "tint": int(hashlib.sha256(title.encode()).hexdigest(), 16) % 6, "marks": int(cell.get("marks") or 0), "of": int(cell.get("of") or 0)}


def _mission(store, cfg: dict, p: dict) -> dict:
    from . import goalbox, pursuit as pm
    live = pm.live_of(p)
    v = pm.view(store, p, cfg, full=True, live=live)
    g, s, qs = v["grow"], v["status"], (v.get("study") or {}).get("questions") or []
    cards = [{"q": "", "a": _cut(re.sub(r"^NOT FOUND\b", "Not found", x["text"]), 170), "src": _cut(x.get("from"), 60)} for x in g["learned"][:CARDS]]
    if not cards:
        cards = [{"q": _question(q["q"]), "a": _cut(re.sub(r"^NOT FOUND\b", "Not found", q["answer"]), 130), "src": q.get("where") or ""} for q in qs if q.get("answer")][:CARDS]
    cards += [{"q": _question(q["q"]), "a": "", "src": ""} for q in qs if not q.get("answer")]
    waits = [w for w in v["waiting"] if w.get("title")]
    cell = goalbox._mission_cell(store, p, goalbox.picked(store), time.time())
    made = [{"t": _cut(m["title"], 70), "lines": _lines(cfg, m.get("file") or ""), "file": m.get("file") or ""} for m in v["made"] if m.get("file")][:PAGES]
    counted = v["to_n"] is not None
    now = _num(v["now_n"] if v["now_n"] is not None else v["from_n"] or 0, v["unit"]) if counted else ""
    goal_ends = ((_num(v["to_n"], "") if counted else "") + (f" by {_day(p['due'])}" if p["due"] else "")).strip()
    return {"kind": "mission", "id": p["id"], "title": p["title"], "state": v["state"], "over": {"reached": "REACHED", "ended": "ENDED"}.get(v["state"], ""),
            "now": now or (f"by {_day(p['due'])}" if p["due"] else ""), "ends": goal_ends if now else "", "cards": cards[:CARDS],
            "road": [{"t": _cut(r["title"], 60), "s": "" if r["state"] == "todo" or v["state"] not in ("active", "paused") and r["state"] == "now" else r["state"], "done_when": r.get("done_when") or ""} for r in g["road"][:STEPS]],
            "made": made, "ask": {"t": _cut(waits[0]["title"], 200)} if waits else None, "status": s, "round": g["round"], "standing": v["standing"]["words"], "looked": len([q for q in qs if q.get("answer")]),
            "asking": len([q for q in qs if not q.get("answer")]), "step": (v["step"] or {}).get("title") or "", "waits": len(waits), **_look(store, "mission:" + p["id"], p["title"], p.get("target") or "", p.get("why") or ""), **_thing(cell, p["title"])}


def _goal(store, cfg: dict, g: dict) -> dict:
    from . import goalbox, goals as gm
    v = gm.view(store, g, cfg, full=True)
    m = v.get("mission") or v.get("working")
    if m:                                                             # its mission's room is the goal's: one place for one thing
        from . import pursuit as pm
        p = pm.get(store, m["id"])
        if p and p["state"] in ("active", "paused"):
            return _mission(store, cfg, p)
    steps, cell = v["steps"], goalbox._goal_cell(v, goalbox.picked(store))
    open_ = [s for s in steps if s["state"] in ("todo", "doing")]
    road = [s for s in steps if s["state"] == "done"][-2:] + open_
    n, asks = v["next"], v.get("questions") or []
    done = [s for s in steps if s["state"] == "done" and s.get("result")]
    title = v["title"]
    return {"kind": "goal", "id": g["id"], "title": title, "state": v["state"], "over": {"reached": "REACHED"}.get(v["state"], ""), "now": v["progress_words"], "ends": "",
            "cards": [{"q": _cut(s["title"], 60), "a": _cut(s["result"], 170), "src": s.get("when") or ""} for s in reversed(done)][:CARDS],
            "road": [{"t": _cut(s["title"], 60), "s": "done" if s["state"] == "done" else "now" if n and s["id"] == n["id"] else "", "done_when": ""} for s in road[:STEPS]],
            "made": [], "ask": {"t": _cut(asks[0]["title"], 200)} if asks else None, "round": 1, "standing": v["standing"]["words"], "looked": 0, "asking": 0, "step": n["title"] if n else "", "waits": len(asks),
            "status": {"state": "question" if asks else "working", "title": n["title"] if n else v["standing"]["words"], "line": " · ".join(x for x in (n["when"] if n else "", v["left"]) if x)}, **_look(store, "goal:" + g["id"], title, v.get("target") or "", v.get("why") or ""), **_thing(cell, title)}


def _day(iso: str) -> str:
    from .livescene import _day as d
    return d(iso)


def read(store, cfg: dict, kind: str, id_: str) -> dict:
    from . import goals as gm, pursuit as pm
    if kind == "mission":
        p = pm.get(store, id_)
        if p:
            return _mission(store, cfg, p)
    elif kind == "goal":
        g = gm.get(store, id_)
        if g:
            return _goal(store, cfg, g)
    raise ValueError("that isn't here any more")


def chapters(d: dict) -> list[dict]:
    """The telling: a place to stand, and what is said there."""
    s, road, n = d["status"], d["road"], len(d["cards"])
    at = next((r for r in road if r["s"] == "now"), None)
    got = [c for c in d["cards"] if c["a"]]
    first = d["kind"] == "mission" and not got and not road
    out = [{"shot": "room", "eye": s["title"] if not first else "It has just started", "say": d["title"],
            "line": f"It looks into {n} thing{'s' if n != 1 else ''} first, so its plan stands on something. Each card fills as an answer comes in." if first and n else _cut(s.get("line"), 220)}]
    if d["waits"]:
        out.append({"shot": "you", "eye": "It needs you", "say": d["ask"]["t"], "line": "" if d["waits"] == 1 else f"And {d['waits'] - 1} more after this one.", "ask": True})
    if d["cards"] and not first:
        out.append({"shot": "found", "eye": "What it found out" if d["kind"] == "mission" else "What came of it", "say": got[0]["a"] if got else "It is still looking",
                    "line": " ".join(x for x in (f"{d['looked']} looked into." if d["looked"] else "", f"{d['asking']} still open." if d["asking"] else "") if x)})
    if road:
        done = sum(1 for r in road if r["s"] == "done")
        out.append({"shot": "plan", "eye": "The plan" + (f", round {d['round']}" if d["round"] > 1 else ""), "say": at["t"] if at else "Every step is done" if done == len(road) else road[0]["t"],
                    "line": "Done when: " + _cut(at["done_when"], 170) if at and at["done_when"] else f"{done} of {len(road)} done." if done else ""})
    if d["made"]:
        out.append({"shot": "made", "eye": "What it made", "say": d["made"][0]["t"], "line": f"The newest of {len(d['made'])}, there to be read." if len(d["made"]) > 1 else "There to be read.", "files": [{"title": m["t"], "file": m["file"]} for m in d["made"] if m["file"]]})
    if d["of"] and d["now"]:
        out.append({"shot": "count", "eye": "How far it is", "say": d["now"] + (f" of {d['ends']}" if d["ends"] else ""), "line": d["standing"]})
    return out


def sig(d: dict) -> str:
    """One state of the room: what is drawn in it, never the words beside it."""
    from . import bigscene
    seen = {k: d[k] for k in ("title", "over", "now", "ends", "cards", "road", "made", "ask", "thing", "tint", "marks", "of", "look")}
    return hashlib.sha256((json.dumps(seen, sort_keys=True, default=str) + _drawing() + str(bigscene.__file__)).encode()).hexdigest()[:20]


def view(store, cfg: dict, kind: str, id_: str) -> dict:
    d = read(store, cfg, kind, id_)
    return {**{k: d[k] for k in ("kind", "id", "title", "state", "waits", "status")}, "sig": sig(d), "chapters": chapters(d), "wall": {k: d[k] for k in ("now", "ends", "cards", "over", "tint", "road", "look")}, "chosen": d["chosen"], "worlds": WORLDS, "own": own_picture(store, d), "cant": cant(cfg)}


def own_picture(store, d: dict) -> dict | None:
    """The scene an AI drew for this one, when it did: {id, state}."""
    from . import big
    with contextlib.suppress(Exception):
        r = next((x for x in big.listing(store) if x.get("mission") == d["id"]), None)
        return {"id": r["id"], "state": r["state"], "point": r.get("point") or ""} if r else None
    return None


def text(store, cfg: dict, kind: str, id_: str) -> str:
    return "\n\n".join(f"{c['eye']}\n  {c['say']}" + (f"\n  {c['line']}" if c["line"] else "") for c in chapters(read(store, cfg, kind, id_)))


# ---- the drawing ---------------------------------------------------------------------------------

def _drawing() -> str:
    from . import bigscene
    return "\n".join((bigscene._ENGINE / f).read_text(encoding="utf-8") for f in ("things.js", "paper.js", "world.js", "workroom.js"))


def page(d: dict, night: bool = False, pad: list | None = None, mode: str = "live", level: str = "full", dpr: float = 0) -> str:
    from . import bigscene
    pad = [max(0, min(900, int(x))) for x in (list(pad or []) + [0, 0, 0, 0])[:4]]
    box = {**{k: d[k] for k in ("title", "over", "now", "ends", "cards", "made", "ask", "thing", "tint", "marks", "of", "look")}, "road": [{"t": r["t"], "s": r["s"]} for r in d["road"]], "night": bool(night)}
    if d["look"] == "space":
        from . import storyroom
        box["earth"] = storyroom._coasts()
    return bigscene.document(_drawing(), [], {}, None, mode=mode, level=level, dpr=dpr, title="Mission", more={"box": box, "pad": pad, "quiet": True})


def folder(store) -> Path:
    return Path(store.path).parent / PICTURES


def picture(store, sig_: str, shape: str, night: bool, shot: str = "room") -> Path | None:
    if not re.fullmatch(r"[0-9a-f]{20}", str(sig_ or "")) or shape not in SIZES or not re.fullmatch(r"[a-z]{3,8}", shot or ""):
        return None
    f = folder(store) / f"{sig_}-{shape}-{'night' if night else 'day'}-{shot}.jpg"
    return f if f.is_file() else None


def cant(cfg: dict) -> str:
    from . import goalbox
    return goalbox.can_draw(cfg)


async def draw(cfg: dict, store, d: dict, shape: str, night: bool = False, shots: tuple = ("room",), tell=None) -> bool:
    """Take the pictures of this state that aren't there yet, the first asked for first. True when all of them are."""
    from . import bigshoot, goalbox
    s = sig(d)
    want = [x for x in shots if not picture(store, s, shape, night, x)]
    key = (str(folder(store)), s, shape, night)
    if not want:
        return True
    if key in _BUSY or cant(cfg):
        return False
    _BUSY[key] = time.time()
    try:
        folder(store).mkdir(mode=0o700, parents=True, exist_ok=True)
        # room for the words the page lays over it: at the foot of a wide screen, under the picture on a tall one
        html = await asyncio.to_thread(page, d, night, {"wide": [66, 0, 215, 0], "tall": [40, 0, 250, 0]}.get(shape, [0, 0, 0, 0]), "still", "full", 1.25 if shape == "wide" else 2)

        async def kept(g: dict) -> None:
            if g["jpeg"] and not g["report"].get("errors"):
                goalbox._put(folder(store) / f"{s}-{shape}-{'night' if night else 'day'}-{g['name']}.jpg", g["jpeg"])
                if tell:
                    await tell(s)
        async with _ONE, bigshoot.Eye(cfg) as eye:
            await eye.shoot(html, SIZES[shape], tuple(want), 6, 1.25 if shape == "wide" else 2.5, bare=True, each=kept)
        goalbox._tidy(folder(store), s, KEEP)
        return all(picture(store, s, shape, night, x) for x in want)
    finally:
        _BUSY.pop(key, None)


async def for_phone(cfg: dict, store, kind: str, id_: str, shot: str = "room") -> tuple[bytes, str] | None:
    """(jpeg, words) of the room as it stands, for a chat. None when this machine can't draw it."""
    try:
        d = await asyncio.to_thread(read, store, cfg, kind, id_)
        names = {c["shot"] for c in chapters(d)}
        shot = shot if shot in names else "room"
        if not await asyncio.wait_for(draw(cfg, store, d, "phone", False, (shot,)), 90):
            return None
        f = picture(store, sig(d), "phone", False, shot)
        c = next(c for c in chapters(d) if c["shot"] == shot)
        return (await asyncio.to_thread(f.read_bytes), f"{c['eye']}\n{c['say']}" + (f"\n{c['line']}" if c["line"] else "")) if f else None
    except Exception as e:                                            # noqa: BLE001 - the words go without it
        with contextlib.suppress(Exception):
            store.log("stage", f"a mission's picture couldn't be made: {e}"[:300])
        return None
