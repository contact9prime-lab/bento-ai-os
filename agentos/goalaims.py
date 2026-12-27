"""The smaller goals on the way to a goal: each with a finish of its own, and the missions sent out for it.

Asked for as "goals would make micro plans or goals and steps … the intuitiveness would sit on goals or micro goals". Before,
the way there was a list of words inside the mission's thinking, written over each time it stepped back, so nothing could
belong to a part of it. Four rules:

- **One list.** The pages, a phone, the terminal and the thinking read the same rows, in order, with one of them being worked on.
- **A smaller goal keeps its id** when the thinking writes the way again (`put`), so the missions done for it stay with it.
- **What the person added or reworded stays** (`by_who` you) until they agree to take it out. The thinking can't drop it.
- **Done keeps what came of it** (`came`), in one line, which is what the next one starts from.

Free of HTTP and asyncio, like goals.py: `bento goals` does all of it with the server down.
"""
from __future__ import annotations

import secrets
import time

from . import goals as gm

_DDL = """
CREATE TABLE IF NOT EXISTS goal_aims (
    id TEXT PRIMARY KEY, goal_id TEXT, pos INTEGER, title TEXT, done_when TEXT DEFAULT '', unit TEXT DEFAULT '',
    n REAL, from_n REAL, to_n REAL, due TEXT DEFAULT '', state TEXT DEFAULT 'todo', came TEXT DEFAULT '', by_who TEXT DEFAULT 'bento',
    at REAL, ended_at REAL DEFAULT 0
);
CREATE INDEX IF NOT EXISTS goal_aims_g ON goal_aims(goal_id, pos);
"""
MAX_AIMS = 8
OPEN = ("now", "todo")
_READY: set = set()


def ensure(store) -> None:
    key = (id(store.db), getattr(store, "path", ""))
    if key not in _READY:
        store.db.executescript(_DDL)
        _READY.add(key)


def listing(store, gid: str, all_: bool = False) -> list[dict]:
    """In order. Dropped ones are kept for the missions that were theirs, and shown nowhere."""
    if not gid:
        return []
    ensure(store)
    return [dict(r) for r in store.db.execute("SELECT * FROM goal_aims WHERE goal_id=?" + ("" if all_ else " AND state!='dropped'") + " ORDER BY pos, at", (gid,)).fetchall()]


def get(store, aid: str) -> dict | None:
    ensure(store)
    r = store.db.execute("SELECT * FROM goal_aims WHERE id=?", (str(aid or "").strip().strip("#"),)).fetchone()
    return dict(r) if r else None


def current(store, gid: str) -> dict | None:
    return next((a for a in listing(store, gid) if a["state"] == "now"), None)


def road(store, gid: str) -> list[dict]:
    """The way there, as every page draws it."""
    return [{k: a[k] for k in ("id", "title", "done_when", "state", "came", "unit", "n", "to_n", "due")} for a in listing(store, gid)]


def _one(unit: str, n) -> str:
    """"1 book", never "1 books"."""
    return unit[:-1] if n == 1 and len(unit) > 3 and unit.endswith("s") and not unit.endswith(("ss", "us", "is", "ies")) else unit


def words(a: dict) -> str:
    """Its finish in a few words: its number and its date, else what shows it is done."""
    n = (f"{gm.num_words(a['n'])} of {gm.num_words(a['to_n'])}" if a["n"] is not None else f"{gm.num_words(a['to_n'])}") + (f" {_one(a['unit'], a['to_n'])}" if a["unit"] else "") if a["to_n"] is not None else ""
    return ", ".join(x for x in (n, f"by {gm.day_words(a['due'])}" if a["due"] else "") if x)


def _settle(store, gid: str, now: float) -> None:
    """Exactly one is being worked on: the first that isn't done."""
    rows = listing(store, gid)
    at = next((a["id"] for a in rows if a["state"] == "now"), next((a["id"] for a in rows if a["state"] == "todo"), ""))
    for i, a in enumerate(rows):
        st = "now" if a["id"] == at else "todo" if a["state"] == "now" else a["state"]
        store.db.execute("UPDATE goal_aims SET pos=?, state=? WHERE id=?", (i, st, a["id"]))
    store.db.commit()


def _fields(x: dict) -> dict:
    from . import pursuit as pm
    return {"title": pm.plain(x.get("title"), 80), "done_when": pm.plain(x.get("done_when"), 160), "unit": pm.plain(x.get("unit"), 24), "to_n": pm.num(x.get("to_n")), "n": pm.num(x.get("n")),
            "due": pm._day(x.get("due"))}


def put(store, gid: str, rows: list[dict], now: float | None = None, agreed: bool = False) -> None:
    """The way there as the thinking has it now. One it names again keeps its id, one it leaves out goes, and one of the
    person's stays where it was unless they agreed to this very change."""
    now = time.time() if now is None else now
    have = listing(store, gid)
    if not gid or not rows:
        return
    by_id, by_name, used, order = {a["id"]: a for a in have}, {a["title"].lower(): a for a in have}, set(), []
    for x in rows[:MAX_AIMS]:
        f = _fields(x)
        if not f["title"]:
            continue
        old = by_id.get(str(x.get("id") or "").strip().strip("#")) or by_name.get(f["title"].lower())
        if old and old["id"] in used:
            continue
        st = x.get("state") if x.get("state") in ("done", "now", "todo") else "todo"
        if old:
            used.add(old["id"])
            keep = old["by_who"] == "you" and not agreed                       # their words, and their finish
            f = {k: (old[k] if keep and k != "n" else v if v not in ("", None) else old[k]) for k, v in f.items()}
            store.db.execute("UPDATE goal_aims SET title=?, done_when=?, unit=?, to_n=?, n=?, due=?, state=?, ended_at=? WHERE id=?",
                             (*(f[k] for k in ("title", "done_when", "unit", "to_n", "n", "due")), st, (old["ended_at"] or now) if st == "done" else 0, old["id"]))
            order.append(old["id"])
        else:
            aid = secrets.token_hex(4)
            store.db.execute("INSERT INTO goal_aims (id,goal_id,pos,title,done_when,unit,to_n,n,due,state,at,ended_at) VALUES (?,?,?,?,?,?,?,?,?,?,?,?)",
                             (aid, gid, 0, *(f[k] for k in ("title", "done_when", "unit", "to_n", "n", "due")), st, now, now if st == "done" else 0))
            order.append(aid)
    for a in have:
        if a["id"] in used:
            continue
        if a["state"] == "done" or (a["by_who"] == "you" and not agreed):      # what was reached stays reached
            order.insert(min(a["pos"], len(order)), a["id"])
        else:
            store.db.execute("UPDATE goal_aims SET state='dropped', ended_at=? WHERE id=?", (now, a["id"]))
    for i, aid in enumerate(order):
        store.db.execute("UPDATE goal_aims SET pos=? WHERE id=?", (i, aid))
    _settle(store, gid, now)


def over(store, gid: str, now: float | None = None) -> None:
    """The goal goes on to another finish: the way to the one before is behind it."""
    ensure(store)
    store.db.execute("UPDATE goal_aims SET state='dropped', ended_at=? WHERE goal_id=? AND state!='dropped'", (time.time() if now is None else now, gid))
    store.db.commit()


def heard(store, aid: str, d: dict | None, now: float) -> dict | None:
    """What a mission for it brought back: its number, what came of it, and whether it is reached. Its own number says so
    where it has one, whatever the thinking says. Returns it when it was reached just now."""
    a = get(store, aid) if d else None
    if not a or a["state"] not in OPEN:
        return None
    if d.get("n") is not None:
        store.db.execute("UPDATE goal_aims SET n=?, from_n=COALESCE(from_n, ?) WHERE id=?", (d["n"], a["n"] if a["n"] is not None else d["n"], aid))
        a = get(store, aid)
    store.db.commit()
    came(store, aid, d.get("came") or "")
    if a["to_n"] is None or a["n"] is None:
        there = d.get("done") and a["to_n"] is None
    elif a["from_n"] is not None and a["from_n"] > a["to_n"]:          # a number that has to come down
        there = a["n"] <= a["to_n"]
    else:
        there = a["n"] >= a["to_n"]
    if not there:
        return None
    store.db.execute("UPDATE goal_aims SET state='done', ended_at=? WHERE id=?", (now, aid))
    store.db.commit()
    _settle(store, a["goal_id"], now)
    return get(store, aid)


def came(store, aid: str, text: str) -> None:
    """What this one brought, in a line."""
    from . import pursuit as pm
    if aid and pm.plain(text, 240):
        store.db.execute("UPDATE goal_aims SET came=? WHERE id=?", (pm.plain(text, 240), aid))
        store.db.commit()


# ---- the person's hand on them ------------------------------------------------------------------

def change(store, gid: str, b: dict, now: float | None = None) -> str:
    """{add: title, …}, {id, title, done_when, due, to_n}, {id, done: true}, {id, now: true} or {id, drop: true}. Returns what was done, in words."""
    now = time.time() if now is None else now
    g = gm.get(store, gid)
    if not g:
        raise gm.GoalError("that goal is no longer here")
    if b.get("add"):
        f, rows = _fields({**b, "title": b["add"]}), listing(store, gid)
        if not f["title"]:
            raise gm.GoalError("say what the smaller goal is")
        if len(rows) >= MAX_AIMS:
            raise gm.GoalError(f"{MAX_AIMS} smaller goals are enough for one goal: take one out first")
        store.db.execute("INSERT INTO goal_aims (id,goal_id,pos,title,done_when,unit,to_n,n,due,state,by_who,at) VALUES (?,?,?,?,?,?,?,?,?,'todo','you',?)",
                         (secrets.token_hex(4), gid, len(rows), *(f[k] for k in ("title", "done_when", "unit", "to_n", "n", "due")), now))
        said = f"You added a smaller goal: {f['title']}"
    else:
        a = get(store, b.get("id"))
        if not a or a["goal_id"] != gid or a["state"] == "dropped":
            raise gm.GoalError("that smaller goal is no longer here")
        if b.get("drop"):
            store.db.execute("UPDATE goal_aims SET state='dropped', ended_at=? WHERE id=?", (now, a["id"]))
            said = f"You took out a smaller goal: {a['title']}"
        elif b.get("done"):
            store.db.execute("UPDATE goal_aims SET state='done', ended_at=? WHERE id=?", (now, a["id"]))
            said = f"You said this is reached: {a['title']}"
        elif b.get("now"):
            store.db.execute("UPDATE goal_aims SET state='todo' WHERE goal_id=? AND state='now'", (gid,))
            store.db.execute("UPDATE goal_aims SET state='now', ended_at=0 WHERE id=?", (a["id"],))
            said = f"You want this one worked on now: {a['title']}"
        else:
            f = {k: v for k, v in _fields({**a, **b}).items() if k in b}
            if "title" in f and not f["title"]:
                raise gm.GoalError("a smaller goal needs a name")
            f = {k: v for k, v in f.items() if v != a[k]}
            if not f:
                return ""
            store.db.execute(f"UPDATE goal_aims SET {', '.join(k + '=?' for k in f)}, by_who='you' WHERE id=?", (*f.values(), a["id"]))
            said = f"You changed a smaller goal: {f.get('title') or a['title']}" + (f", {words({**a, **f})}" if words({**a, **f}) else "")
    store.db.commit()
    _settle(store, gid, now)
    gm.note_change(store, gid, said + ".", "change", "you")
    from . import goalwork
    goalwork.heard(store, gid, said[:1].lower() + said[1:] + ".", now)
    return said


def forget(store, gid: str) -> None:
    ensure(store)
    store.db.execute("DELETE FROM goal_aims WHERE goal_id=?", (gid,))
    store.db.commit()


# ---- what the thinking reads and writes ----------------------------------------------------------

def text(store, gid: str) -> str:
    """The way there for the thinking, with the id it names each by."""
    rows = listing(store, gid)
    if not rows:
        return ""
    return "THE SMALLER GOALS, in order (you keep this list; a #id stays the same one):\n" + "\n".join(
        f"{i}. #{a['id']} [{a['state']}] {a['title']}" + (f", done when: {a['done_when']}" if a["done_when"] else "") + (f" ({words(a)})" if words(a) else "")
        + (f". It brought: {a['came']}" if a["came"] else "") + (" THE PERSON PUT THIS IN: keep it as they said it." if a["by_who"] == "you" else "") for i, a in enumerate(rows, 1))
