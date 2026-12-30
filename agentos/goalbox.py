"""The Goals scene's box: what stands in each compartment, counted from the person's own rows.

Home as a real bento box, seen from above. Each compartment holds one thing the person is after, and what
lies in it is its count: twenty-one stepping stones for a half marathon, five of them walked. The Town shows
your agents at work; this scene shows what the work is for. The drawing is assets/stage/box.js on the Stage's
engine, in the Stage's locked frame (bigscene). This module decides what is drawn and keeps the finished
pictures. Story: docs/desktop.md. Six rules:

- **Nothing is counted here.** A goal's number, its steps and its pace are goals.py's and pursuit.py's own
  answers (`goals.view`, `pursuit.standing`), so the box and the page can't disagree.
- **The things are a closed set** (`THINGS`), each one drawn properly at every size. Who picks: the person,
  else the lead when it made the goal, else plain words (`guess`). A pick changes the picture and no number.
- **A thing stands for something said.** Past `MARKS` one thing stands for several, by a round number, and
  the compartment says how many (`each`).
- **The words never wait for the picture.** The page has them from `view`; the picture is asked for after.
- **A picture is made for one state of the box** (`sig`): the same counts are never drawn twice, and a
  picture of an older count is never shown as the newest.
- **A machine too small to draw one shows plain compartments**, with the same words and counts.

`view`, `words` and `picture` are free of HTTP. `draw` runs the photographer (bigshoot). Faces: GUI, phone and
SUI draw it; TUI is `words()` in `bento home` and `bento goals box`.
"""
from __future__ import annotations

import asyncio
import contextlib
import hashlib
import json
import math
import re
import time
from functools import lru_cache
from pathlib import Path

#: What a compartment can hold, with what each is good for. The page and the tool read this.
THINGS = {
    "stones": "a path of stepping stones: distance, days, any road with steps",
    "parcels": "wrapped parcels: customers, sales, orders",
    "bowls": "glazed bowls: places, bookings, guests, meals",
    "pages": "sheets of paper: writing, a website, slides, documents",
    "books": "books: reading, study, exams, a language",
    "coins": "brass coins: money saved, earned or paid back",
    "plants": "pots that sprout: health, habits, a garden, anything that grows",
    "blocks": "wooden blocks: building, a product, a home, a move",
    "letters": "sealed letters: applications, people to write to",
}
MARKS = 48                  # past this many, one thing stands for several
CELLS = 6
LETTERS = 6
KEEP = 4                    # how many states of the box have their pictures kept
SIZES = {"wide": (1960, 1060), "tall": (430, 932)}
PAD = {"wide": [86, 230, 180, 230], "tall": [40, 14, 40, 14]}      # room left round the box, so any window can be filled
SAMPLES = 12
RETRY_S = 600
PICTURES = ".goalbox-pictures"        # beside the account's database; made again from its rows, so no backup carries them

_DDL = "CREATE TABLE IF NOT EXISTS box_things (ref TEXT PRIMARY KEY, thing TEXT, who TEXT DEFAULT '', at REAL)"
# The thought behind each one: why this thing, what one of them does when it is reached, how it looks before.
_THOUGHT = {
    "stones": ("A raked garden with one path through it. A long way is only ever the next stone, and you can see the last one from here.", "stone", "turns red when you have crossed it", "crossed", "a grey one, ahead of you"),
    "parcels": ("Something wrapped with care for one person at a time. A big number is only ever the next parcel handed over.", "parcel", "is wrapped and tied when it counts", "wrapped", "a sheet of paper laid out"),
    "bowls": ("A table being laid. Each bowl is a place for somebody, and the table is ready when none is missing.", "bowl", "is glazed and set down when it is filled", "on the table", "a ring where a bowl will stand"),
    "pages": ("Loose sheets on a desk. A big piece of work is a stack of pages, and each finished one stays finished.", "page", "is printed when it is done", "written", "an outline where a page will lie"),
    "books": ("A shelf you are filling. What you have learned doesn't go back to blank.", "book", "is put down when you have it", "yours", "an outline where a book will lie"),
    "coins": ("Old brass coins with a hole in them, once kept on a string. Money grows in ones, and the string is what keeps them.", "coin", "is minted when it is saved or earned", "in", "a ring where a coin will lie"),
    "plants": ("A bench of pots in window light. You can't pull a thing taller, you can only look after it, and then one morning it is up.", "pot", "sprouts when you pass it", "growing", "a pot of soil, planted"),
    "blocks": ("A set of wooden blocks. Nothing here is difficult by itself, and it stands because each one was put down square.", "block", "is set down when that part is made", "in place", "an outline where a block will stand"),
    "letters": ("Letters with a seal on them. Asking is the whole of it: each one sent is a door that can open.", "letter", "is sealed when it has gone", "sent", "an outline where a letter will lie"),
}
_SAID = (          # what somebody may call it when they say how they'd rather see it
    ("stones", r"stones?|path|road|garden path|steps?|journey|walk|river|mountain|climb"), ("parcels", r"parcels?|gifts?|presents?|box(es)?|packages?"), ("bowls", r"bowls?|cups?|table|plates?|chairs?|seats?"),
    ("pages", r"pages?|paper|sheets?|screens?|pictures?|photos?|film|videos?"), ("books", r"books?|shelf|library"), ("coins", r"coins?|gold|money|treasure"),
    ("plants", r"plants?|pots?|flowers?|trees?|garden|forest|seeds?|grow\w*"), ("blocks", r"blocks?|bricks?|tower|house|lego|build\w*|city"), ("letters", r"letters?|envelopes?|mail|post|messages?"),
)
_GUESS = (
    ("letters", r"job|apply|applications?|interviews?|letters?|invit\w+|thank"),
    ("parcels", r"customers?|clients?|sales|sell|sold|orders?|subscribers?|leads?|users?|paying|shop|signups?"),
    ("bowls", r"places?|seats?|bookings?|booked|guests?|tickets?|class|workshop|dinner|cook\w*|recipes?|meals?|attend\w*|wedding|party"),
    ("coins", r"save|savings?|money|debt|loan|mortgage|earn|income|revenue|profit|invest\w*|budget|usd|inr|eur|gbp|dollars?|rupees?|euros?|pounds? a month|mrr|\$|€|£|₹"),
    ("books", r"read|books?|study|learn|exams?|course|language|spanish|french|german|japanese|degree|certificat\w+|revise|lessons?"),
    ("pages", r"write|draft|novel|thesis|essay|blog|website|site|landing|slides?|deck|report|portfolio|chapters?|words|paper|launch"),
    ("blocks", r"build|house|home|renovat\w*|move|moving|kitchen|product|app|prototype|garage|room|repair|fix|ship"),
    ("plants", r"garden|grow|healthy?|weight|kg|lose|sleep|habits?|meditat\w*|yoga|stop smoking|quit|water|calm|eat"),
    ("stones", r"run|marathon|walk|swim|cycl\w*|hike|km|miles?|trip|travel|days?|climb|race|triathlon"),
)
_WORDS = ("no", "one", "two", "three", "four", "five", "six", "seven", "eight", "nine", "ten", "eleven", "twelve")
_READY: set = set()

# ---------------------------------------------------------------------------
# Where the compartments are, for one to six of them: fractions of the box (x0, x1, y0, y1).
# The first is the goal that matters now. `small` is where letters go, `long` where pages go.
# ---------------------------------------------------------------------------
_WIDE = {
    1: [(0, 1, 0, 1)],
    2: [(0, .56, 0, 1), (.56, 1, 0, 1)],
    3: [(0, .45, 0, 1), (.45, 1, 0, .53), (.45, 1, .53, 1)],
    4: [(0, .395, 0, 1), (.395, 1, 0, .53), (.395, .64, .53, 1), (.64, 1, .53, 1)],
    5: [(0, .392, 0, 1), (.392, .733, 0, .565), (.733, 1, 0, .565), (.392, .604, .565, 1), (.604, 1, .565, 1)],
    6: [(0, .37, 0, 1), (.37, .69, 0, .54), (.69, 1, 0, .54), (.37, .57, .54, 1), (.57, .785, .54, 1), (.785, 1, .54, 1)],
}
_TALL = {
    1: [(0, 1, 0, 1)],
    2: [(0, 1, 0, .58), (0, 1, .58, 1)],
    3: [(0, 1, 0, .5), (0, .5, .5, 1), (.5, 1, .5, 1)],
    4: [(0, .6, 0, .63), (.6, 1, 0, .28), (.6, 1, .28, .63), (0, 1, .63, 1)],
    5: [(0, .6, 0, .56), (.6, 1, 0, .26), (.6, 1, .26, .56), (0, .5, .56, 1), (.5, 1, .56, 1)],
    6: [(0, .56, 0, .38), (.56, 1, 0, .38), (0, .5, .38, .69), (.5, 1, .38, .69), (0, .5, .69, 1), (.5, 1, .69, 1)],
}
_SMALL = {"wide": {2: 1, 3: 2, 4: 2, 5: 3, 6: 3}, "tall": {2: 1, 3: 2, 4: 1, 5: 1, 6: 1}}
_LONG = {"wide": {5: 4, 4: 3, 3: 1}, "tall": {4: 3}}


class BoxError(ValueError):
    """Said to the person as it is."""


def ensure(store) -> None:
    key = (id(store.db), getattr(store, "path", ""))
    if key not in _READY:
        store.db.execute(_DDL)
        store.db.commit()
        _READY.add(key)


# ---------------------------------------------------------------------------
# What stands for a goal
# ---------------------------------------------------------------------------

def guess(*text: str) -> str:
    """Plain words to a thing: the one with the most of its words in the text, the title counting twice."""
    title, rest = (str(text[0] or "") if text else "").lower(), " ".join(str(t or "") for t in text[1:]).lower()
    best, n = "stones", 0
    for thing, rx in _GUESS:
        r = re.compile(r"(?<!\w)(?:" + rx + r")(?!\w)")
        k = 2 * len(set(r.findall(title))) + len(set(r.findall(rest)))
        if k > n:
            best, n = thing, k
    return best


def picked(store) -> dict[str, dict]:
    ensure(store)
    return {r["ref"]: dict(r) for r in store.db.execute("SELECT * FROM box_things").fetchall() if r["thing"] in THINGS}


def pick(store, ref: str, thing: str, who: str = "you") -> str:
    """What stands for a goal or a mission. '' goes back to Bento's own choice; the person's pick is only
    ever replaced by the person's."""
    ref, thing = str(ref or "")[:80], str(thing or "").strip().lower()
    if not re.fullmatch(r"(goal|mission):[\w-]{1,64}", ref):
        raise BoxError("say which goal")
    if thing and thing not in THINGS:
        raise BoxError("it can be shown as " + ", ".join(THINGS))
    had = picked(store).get(ref)
    if who != "you" and had and had["who"] == "you":
        return had["thing"]
    if thing:
        store.db.execute("INSERT INTO box_things (ref, thing, who, at) VALUES (?,?,?,?) ON CONFLICT(ref) DO UPDATE SET "
                         "thing=excluded.thing, who=excluded.who, at=excluded.at", (ref, thing, who, time.time()))
    else:
        store.db.execute("DELETE FROM box_things WHERE ref=?", (ref,))
    store.db.commit()
    return thing


# ---------------------------------------------------------------------------
# The count
# ---------------------------------------------------------------------------

def _num(v) -> str:
    v = float(v)
    return f"{int(v):,}" if v.is_integer() else f"{v:,.1f}"


def marks(done: float, total: float) -> dict:
    """{done, total, each}: how many things lie there, how many are finished, and what one stands for."""
    done, total = max(0.0, float(done or 0)), float(total or 0)
    if total <= 0:
        return {"done": 0, "total": 0, "each": 1}
    if total < 2:                                             # a rating, half a kilo: tenths of the way
        return {"done": min(10, int(done / total * 10 + 1e-6)), "total": 10, "each": total / 10}
    each, k = 1.0, 0
    while total / each > MARKS:
        each = (2, 5, 10, 20, 25, 50, 100)[k % 7] * 100.0 ** (k // 7)
        k += 1
    n = max(1, math.ceil(total / each - .5)) if each == 1 else math.ceil(total / each - 1e-6)
    return {"done": n if done >= total else min(n - 1, int(done / each + 1e-6)), "total": n, "each": each}


def _cap(t: str) -> str:
    return t[:1].upper() + t[1:]


def _stop(t: str) -> str:
    t = str(t or "").strip()
    return t if not t or t[-1] in ".?!…" else t + "."


def of_words(done: float, total: float, unit: str = "") -> str:
    """"Two of ten customers", "19 of 40 places": small counts in words, the rest in figures."""
    small = float(done).is_integer() and float(total).is_integer() and 0 <= done <= 12 and total <= 12
    a, b = (_WORDS[int(done)] if done else "none", _WORDS[int(total)]) if small else (_num(done), _num(total))
    return _cap(f"{a} of {b}" + (f" {unit}" if unit else ""))


def _count(title_unit: str, a, b, n) -> tuple[float, float, str]:
    """(done, total, words) of a number on its way from a to b."""
    a, b = float(a or 0), float(b)
    n = a if n is None else float(n)
    if b >= a and a >= 0:
        return n, b, of_words(n, b, title_unit)
    u = f" {title_unit}" if title_unit else ""
    left = abs(n - b) if (n - b) * (a - b) > 0 else 0
    return abs(a - n) if (n - a) * (b - a) > 0 else 0, abs(b - a), (f"{_num(n)}{u}, {_num(left)} to go" if left else f"{_num(n)}{u}")


# ---------------------------------------------------------------------------
# The compartments
# ---------------------------------------------------------------------------

def _tint(ref: str) -> int:
    return int(hashlib.sha256(ref.encode()).hexdigest()[:6], 16) % 6


def _cell(ref: str, kind: str, name: str, point: str, sub: str, thing: str, done: float, total: float, unit: str = "", **more) -> dict:
    m = marks(done, total)
    return {"ref": ref, "kind": kind, "name": name, "point": _stop(point), "sub": sub, "thing": thing, "tint": _tint(ref), "unit": unit, "_done": done, "_total": total,
            "marks": m["done"], "of": m["total"],
            "each": f"Each is {_num(m['each'])}{' ' + unit if unit else ''}." if m["each"] != 1 and m["total"] and float(m["each"]) >= 1 else "", **more}


def _next_mark(c: dict, a, unit: str) -> str:
    """The count at which the next one changes, in the person's own numbers: "at 200,000 subscribers"."""
    if c["marks"] >= c["of"]:
        return ""
    step = marks(c["_done"], c["_total"])["each"]
    at = min(c["_total"], (c["marks"] + 1) * step)
    a = float(a or 0)
    n = at if a <= 0 or c["_up"] else a - at
    return f"at {_num(n)}{' ' + unit if unit else ''}"


def thought(c: dict, v: dict | None = None) -> dict | None:
    """Why this stands for what they are after, what one of them is, and how it will change: the picture
    explained by whoever chose it. From the counts, never from a model, so it can't promise a picture that isn't drawn."""
    t = _THOUGHT.get(c["thing"])
    if not t or c["kind"] not in ("goal", "mission"):
        return None
    idea, one, does, state, before = t
    unit, n, of = c.get("unit") or "", c["marks"], c["of"]
    counted = c.get("_total") and c.get("_n")
    out = {"idea": idea, "thing": c["thing"], "as": one}
    if of:
        each = marks(c["_done"], c["_total"])["each"]
        out["one"] = (f"One {one} is {_num(each)}{' ' + unit if unit else ''}." if each != 1 and unit else f"One {one} is one {unit[:-1] if unit.endswith('s') else unit}." if unit else f"One {one} is one step of your plan.")
        out["now"] = f"{_cap(str(n))} of {of} {'is' if n == 1 else 'are'} {state}." if n else f"None of the {of} {'is' if of == 1 else 'are'} {state} yet, so each is {before}."
        when = _next_mark(c, c.get("_from"), unit) if counted else "when you finish the next step"
        out["change"] = (f"The next one {does}" + (f", {when}" if when else "") + f". When all {of} are {state}, you are there.") if n < of else "All of them are. You got there."
    else:
        out["now"] = f"There is no number yet, so nothing is counted. Say how you'll know, and every {one} here gets a meaning."
    text = (c["name"] + " " + unit).lower()
    more = [k for k, rx in _GUESS if k != c["thing"] and re.search(rf"\b({rx})\b", text)] + ["plants", "stones", "blocks", "coins"]
    out["others"] = [k for k in dict.fromkeys(more) if k != c["thing"]][:2]
    return out


def of_goal(store, v: dict) -> dict | None:
    """The same thought for a goal's own page."""
    return thought(_goal_cell(v, picked(store)))


def see(store, ref: str, words: str) -> dict:
    """How the person would rather see it, in their words: one of the things here when they name one, else {"own": True}:
    a picture made for it alone (big.py), which is theirs to ask for."""
    said = " ".join(str(words or "").split())[:200].lower()
    if not said:
        raise BoxError("say how you'd like to see it")
    hits = [(m.start(), -len(m.group(0)), k) for k, rx in _SAID if (m := re.search(rf"\b({rx})\b", said))]
    if not hits or len(said.split()) > 6:                  # more than a name is a picture of its own
        return {"own": True, "words": said}
    return {"thing": pick(store, ref, min(hits)[2])}


def _goal_cell(v: dict, had: dict) -> dict:
    ref, st, n = "goal:" + v["id"], v["standing"], v.get("next")
    unit = v.get("unit") or ""
    if v.get("to_n") is not None:
        done, total, words = _count(unit, v.get("from_n"), v["to_n"], v.get("now_n"))
    else:
        done, total = st["done"], st["total"]
        words = of_words(done, total, "steps") if total else ""
        aims = [a for a in v.get("aims") or [] if a["state"] != "dropped"]
        if not total and aims:                                    # one Bento works on has no steps of its own: its smaller goals are what is counted
            done, total = sum(a["state"] == "done" for a in aims), len(aims)
            words = of_words(done, total, "smaller goals")
    if v["state"] == "reached":
        done, total = total or 1, total or 1
    due = bool(n and n.get("due_now") and n["kind"] != "work" and v["state"] == "active")
    how = "" if st["state"] in ("on", "new") else st["words"]
    p = had.get(ref) or {}
    if v["state"] == "reached":
        point, sub = "Reached", v["title"]
    elif due:
        point, sub = n["title"], ". ".join(x for x in (words, v["left"]) if x)
    elif v.get("to_n") is None and n and not done:            # nothing done yet: what's next says more than "none of three"
        point, sub = n["title"], ". ".join(x for x in (how, _cap(n["when"]), _cap(v["left"])) if x)
    else:
        point, sub = words or "No plan yet", ". ".join(x for x in (how, _cap(v["left"])) if x)
    ask = {"question": "Bento has a question for you", "fit": "Who should do this?", "mission": "Bento needs a yes from you"}.get((v.get("now") or {}).get("kind"))
    if ask and v["state"] == "active":
        sub = " ".join(_stop(x) for x in (ask, _cap(v["left"])) if x)
    return _cell(ref, "goal", v["title"], point, _stop(sub), p.get("thing") or guess(v["title"], v.get("target"), unit), done, total, unit,
                 _n=v.get("to_n") is not None, _from=v.get("from_n"), _up=(v.get("to_n") or 0) >= (v.get("from_n") or 0),
                 id=v["id"], who=p.get("who") or "", said=words, tone="warn" if ask else st["tone"],
                 step={"id": n["id"], "title": n["title"], "kind": n["kind"]} if due else None,
                 ends=[_num(v["to_n"]) + (" " + unit if unit else "") if v.get("to_n") is not None else "", v["due_words"]],
                 now=(_num(v["now_n"] if v.get("now_n") is not None else v.get("from_n") or 0) + (" " + unit if unit else "")) if v.get("to_n") is not None else "",
                 waiting=(v.get("working") or {}).get("waiting") or 0, mission=(v.get("working") or {}).get("id") or "")


def _mission_cell(store, p: dict, had: dict, now: float) -> dict:
    from . import pursuit as pm
    st, ref = pm.standing(p, pm.points(store, p["id"]), now), "mission:" + p["id"]
    asks = len(pm.asks(store, p["id"]) + pm.asks(store, p["id"], "unsure"))
    unit = p["unit"] or ""
    if p["to_n"] is not None:
        done, total, words = _count(unit, p["from_n"], p["to_n"], p["now_n"])
    else:
        done, total, words = 0, 0, ""
    on = {"paused": "Paused", "reached": "Reached"}.get(p["state"]) or (_cap(st["state"]) if st["state"] not in ("none", "going", "there") else "")
    k = had.get(ref) or {}
    sub = "Waiting for you" if asks else ". ".join(x for x in (on, "" if p["state"] == "paused" else "Bento is on it") if x)
    return _cell(ref, "mission", p["title"], words or p["title"], _stop(sub), k.get("thing") or guess(p["title"], p["target"], unit), done, total, unit,
                 _n=p["to_n"] is not None, _from=p["from_n"], _up=(p["to_n"] or 0) >= (p["from_n"] or 0),
                 id=p["id"], who=k.get("who") or "", said=words, tone="warn" if asks or st["state"].startswith(("behind", "out of")) else "", step=None,
                 ends=[_num(p["to_n"]) + (" " + unit if unit else "") if p["to_n"] is not None else "", _day(p["due"])],
                 now=_num(p["now_n"]) + (" " + unit if unit else "") if p["now_n"] is not None and p["to_n"] is not None else "", waiting=asks, mission=p["id"])


def _day(iso: str) -> str:
    from . import goals as gm
    return gm.day_words(iso) if iso else ""


def mine(cfg: dict | None) -> tuple[str, dict[str, str]]:
    """(the open company's id, {id: name} of the others) when there are several, else ('', {}).

    Reported with a picture: a company was open and the box held another company's goals. The scene is the company's, so what
    stands in it is the company's and what is only the person's, as everywhere (coHere in 01m-companyscope.js); the rest is
    said beside it, with a way there."""
    from . import company as companymod
    with contextlib.suppress(Exception):
        rows = companymod.companies(cfg or {})
        here = next((r["id"] for r in rows if r["active"]), "")
        if here and len(rows) > 1:
            return here, {r["id"]: r["name"] for r in rows if r["id"] != here}
    return "", {}


def cells(store, cfg: dict | None, waiting: list[dict] | None = None, working: list[dict] | None = None, now: float | None = None) -> tuple[list[dict], int]:
    """(what stands in the box, how many more there are), the one that matters now first."""
    from . import goals as gm, pursuit as pm
    now = time.time() if now is None else now
    had, out = picked(store), []
    here, others = mine(cfg)
    ours = lambda c: str(c or "") not in others                                          # noqa: E731
    goals = [gm.view(store, g, cfg, now) for g in gm.listing(store) if ours(g.get("company"))]
    home = {"goal:" + g["id"]: str(g.get("company") or "") == here for g in goals} if here else {}
    on = [_goal_cell(v, had) for v in goals if v["state"] == "active"]
    out += sorted(on, key=lambda c: (not home.get(c["ref"], True), 0 if c["step"] else 1 if c["waiting"] else 2))       # the open company's before what is only yours; listing() has them soonest finish first
    tied = {v["working"]["id"] for v in goals if v.get("working")}
    out += [_mission_cell(store, p, had, now) for p in pm.listing(store) if p["state"] in ("active", "paused") and p["id"] not in tied and not p["goal_id"] and ours(p.get("company"))]
    fresh = [_goal_cell(v, had) for v in goals if v["state"] == "reached" and now - (v.get("ended_at") or 0) < 7 * 86400]
    # what waits is the company's, and whatever is nobody's: a step that needs a yes, a sign-in
    wait, work = [w for w in waiting or [] if ours(w.get("company"))], next((w for w in working or [] if w.get("total")), None)
    extra = []
    if work:
        extra.append(_cell("work:" + work["id"], "work", "Being made now", work["title"], f"{of_words(work['done'], work['total'], 'parts')}. {_cap(work['now'] or '')}".strip(),
                           "pages", work["done"], work["total"], id=work["id"], who="", said="", tone="", step=None, ends=["", ""], now="", waiting=0, mission=""))
    if wait:
        n = len(wait)
        first = [str(w.get("title") or "").strip() for w in wait[:1]]
        extra.append(_cell("mail", "mail", "Waiting for you", f"{_cap(_WORDS[n]) if n <= 12 else n} {'needs' if n == 1 else 'need'} you", first[0][:60] if first else "",
                           "letters", 0, min(n, LETTERS), id="", who="", said="", tone="warn", step=None, ends=["", ""], now="", waiting=n, mission=""))
    if not out:                                                          # nothing kept yet: the box asks
        out.append(_cell("new", "new", "", "What do you want to reach?", "Say it once. Bento plans it with you and shows today's step.", "stones", 0, 0,
                         id="", who="", said="", tone="", step=None, ends=["", ""], now="", waiting=0, mission=""))
    room = CELLS - len(extra)
    keep = (out + fresh)[:room]
    return keep + extra, max(0, len(out) - room)


def place(rows: list[dict], shape: str) -> list[dict]:
    """Which compartment each one gets on this shape of screen: {ref: (x0, x1, y0, y1)} as a list in order."""
    n = len(rows)
    slots = list((_WIDE if shape == "wide" else _TALL)[max(1, min(CELLS, n))])
    left, at = list(range(len(slots))), {}
    first = next((i for i, r in enumerate(rows) if r["kind"] in ("goal", "mission")), 0)
    if rows:
        at[first] = 0
        left.remove(0)
    for want, table in (("mail", _SMALL), ("work", _LONG)):
        s = table[shape].get(n)
        for i, r in enumerate(rows):
            if r["kind"] == want and i not in at and s in left:
                at[i] = s
                left.remove(s)
    for i in range(n):
        if i not in at:
            at[i] = left.pop(0)
    return [{**r, "at": slots[at[i]]} for i, r in enumerate(rows)]


@lru_cache(maxsize=1)
def _drawing() -> str:
    from . import bigscene
    return "\n".join((bigscene._ENGINE / f).read_text(encoding="utf-8") for f in ("things.js", "box.js"))


def sig_of(rows: list[dict]) -> str:
    """One state of the box: what is drawn in it, never the words beside it."""
    from . import bigscene
    seen = [[r["kind"], r["thing"], r["marks"], r["of"], r["tint"], bool(r["step"]), r["now"], r["ends"]] for r in rows]
    made = hashlib.sha256((_drawing() + bigscene._parts()["engine"] + bigscene._parts()["surfaces"]).encode()).hexdigest()[:12]
    return hashlib.sha256(json.dumps([made, seen]).encode()).hexdigest()[:20]


def view(store, cfg: dict | None, waiting: list[dict] | None = None, working: list[dict] | None = None, now: float | None = None) -> dict:
    """The scene's whole answer: the compartments in order with where each stands, and which picture is theirs."""
    rows, more = cells(store, cfg, waiting, working, now)
    wide, tall = place(rows, "wide"), place(rows, "tall")
    out = [{**w, "wide": w["at"], "tall": t["at"]} for w, t in zip(wide, tall)]
    for r in out:
        r.pop("at", None)
        r["thought"] = thought(r)
        for k in [k for k in r if k.startswith("_")]:
            r.pop(k)
    return {"cells": out, "more": more, "sig": sig_of(rows), "things": THINGS, "elsewhere": away(store, cfg)}


def away(store, cfg: dict | None) -> list[dict]:
    """What you are after in your other companies: [{id, name, n}], the most first."""
    from . import goals as gm, pursuit as pm
    _, others = mine(cfg)
    if not others:
        return []
    ids = [str(g.get("company") or "") for g in gm.listing(store) if g["state"] == "active"] + [str(p.get("company") or "") for p in pm.listing(store) if p["state"] in ("active", "paused") and not p["goal_id"]]
    return sorted(({"id": k, "name": v, "n": ids.count(k)} for k, v in others.items() if k in ids), key=lambda r: -r["n"])


def away_words(rows: list[dict]) -> str:
    """'2 in Clay Room and 1 in Open Air', or ''."""
    parts = [f"{r['n']} in {r['name']}" for r in rows]
    return (", ".join(parts[:-1]) + " and " + parts[-1] if len(parts) > 1 else parts[0]) if parts else ""


def words(v: dict) -> str:
    """The same box in a terminal."""
    if not v["cells"]:
        return "Nothing in the box yet. Say what you want to reach: bento goals add"
    out = []
    for c in v["cells"]:
        bar = "●" * c["marks"] + "○" * (c["of"] - c["marks"])
        out.append(f"{c['name']}\n  {c['point']}" + (f"  {c['sub']}" if c["sub"] else "") + (f"\n  {bar}" if bar else "") + (f"  {c['each']}" if c["each"] else ""))
    if v["more"]:
        out.append(f"and {v['more']} more: bento goals")
    if v.get("elsewhere"):
        out.append("In your other companies: " + away_words(v["elsewhere"]) + ". See them all: bento goals")
    return "\n\n".join(out)


# ---------------------------------------------------------------------------
# The picture
# ---------------------------------------------------------------------------

def page(v: dict, night: bool = False, pad: list | None = None, mode: str = "live", level: str = "full", dpr: float = 0) -> str:
    """The box as a page of its own that needs nothing from anywhere (bigscene). `pad` keeps it clear of the
    menu bar, the dock and the ask bar: top, right, bottom, left in pixels."""
    from . import bigscene
    pad = [max(0, min(900, int(x))) for x in (list(pad or []) + [0, 0, 0, 0])[:4]]
    keep = ("ref", "kind", "thing", "marks", "of", "tint", "now", "ends", "wide", "tall")
    # a finished picture has no names in it: it is shown small as well, on a page that says them
    more = {"night": bool(night), "names": mode == "live", "cells": [{**{k: c[k] for k in keep}, "acts": bool(c["step"])} for c in v["cells"]]}
    return bigscene.document(_drawing(), [], {}, None, mode=mode, level=level, dpr=dpr, title="Goals", more={"box": more, "pad": pad, "quiet": True})


def folder(store) -> Path:
    return Path(store.path).parent / PICTURES


def _name(sig: str, shape: str, night: bool) -> str:
    return f"{sig}-{shape}-{'night' if night else 'day'}"


def picture(store, sig: str, shape: str, night: bool, shot: str = "") -> Path | None:
    """The finished picture of this state of the box, or of one compartment from inside."""
    if not re.fullmatch(r"[0-9a-f]{20}", str(sig or "")) or shape not in SIZES or not re.fullmatch(r"[\w:-]{0,72}", shot or ""):
        return None
    f = folder(store) / f"{_name(sig, shape, night)}{'-' + hashlib.sha256(shot.encode()).hexdigest()[:10] if shot else ''}.jpg"
    return f if f.is_file() else None


def ready(store, sig: str, shape: str, night: bool) -> dict:
    """{ready, whole, spots, shots, failed}: whether this state has its picture, where each compartment is on it,
    and whether every one has been taken from inside too. A failure is tried again after a while."""
    f = folder(store) / f"{_name(sig, shape, night)}.json"
    try:
        d = json.loads(f.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        d = {}
    failed = str(d.get("failed") or "") if time.time() - float(d.get("at") or 0) < RETRY_S else ""
    return {"ready": bool(d.get("spots")), "whole": bool(d.get("whole")), "spots": d.get("spots") or {}, "shots": d.get("shots") or [], "size": list(SIZES[shape]), "failed": failed}


_ONE = asyncio.Semaphore(1)
_BUSY: dict = {}


def can_draw(cfg: dict) -> str:
    """Why this machine doesn't make the pictures itself, or ''."""
    from . import cdpbrowser, profile
    if profile.resolve(cfg) == "light":
        return "This machine is too small to draw it."
    return "" if cdpbrowser.binary(cfg) else "No browser here can draw it."


def busy(store, sig: str, shape: str, night: bool) -> bool:
    return _BUSY.get((str(folder(store)), _name(sig, shape, night))) is not None


async def draw(cfg: dict, store, v: dict, shape: str, night: bool, tell=None) -> bool:
    """Photograph the box and say so, then every compartment from inside. The box of every screen that waits
    comes before anybody's insides, and a phone goes to the goal's own page instead of inside."""
    key = (str(folder(store)), _name(v["sig"], shape, night))
    had = ready(store, v["sig"], shape, night)
    if key in _BUSY or not v["cells"] or had["whole"] or had["failed"]:
        return False
    _BUSY[key] = time.time()
    d, note = folder(store), folder(store) / f"{key[1]}.json"
    html = await asyncio.to_thread(page, v, night, PAD[shape], "still")
    dpr, inside = (1.5 if shape == "wide" else 2), [c["ref"] for c in v["cells"]] if shape == "wide" else []

    async def take(shots: tuple, samples: int, dpr: float, each=None) -> list[dict]:
        from . import bigshoot
        async with _ONE, bigshoot.Eye(cfg) as eye:
            return await eye.shoot(html, SIZES[shape], shots, samples, dpr, each=each)
    try:
        d.mkdir(mode=0o700, parents=True, exist_ok=True)
        spots, good = had["spots"], [n for n in had["shots"] if n in inside]
        if not had["ready"]:                                         # a stop half-way carries on from what was taken
            try:
                got = (await take(("box",), SAMPLES, dpr))[0]
                if not got["jpeg"] or got["report"].get("errors"):
                    raise RuntimeError("; ".join(got["report"].get("errors") or []) or "there was no picture")
            except Exception as e:                                   # noqa: BLE001 - the words are on screen either way
                _put(note, json.dumps({"failed": str(e)[:200], "at": time.time()}).encode())
                raise
            spots = got["report"].get("spots") or {}
            _put(d / f"{key[1]}.jpg", got["jpeg"])
            _put(note, json.dumps({"spots": spots, "shots": []}).encode())
            if tell:
                await tell(v["sig"])
            await asyncio.sleep(0)
        rest = tuple(n for n in inside if n not in good)
        if rest:

            async def kept(g: dict) -> None:                         # each one is there as soon as it is taken
                if g["jpeg"] and not g["report"].get("errors"):
                    _put(d / f"{key[1]}-{hashlib.sha256(g['name'].encode()).hexdigest()[:10]}.jpg", g["jpeg"])
                    good.append(g["name"])
                    _put(note, json.dumps({"spots": spots, "shots": good}).encode())
                    if tell:
                        await tell(v["sig"])
            await take(rest, SAMPLES - 4, 1, kept)
        _put(note, json.dumps({"spots": spots, "shots": good, "whole": True}).encode())
        _tidy(d, v["sig"])
        return True
    finally:
        _BUSY.pop(key, None)


def _put(f: Path, data: bytes) -> None:
    import os
    tmp = f.with_name(f.name + ".new")
    fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(fd, "wb") as h:
        h.write(data)
    os.replace(tmp, f)


def _tidy(d: Path, sig: str, keep: int = 0) -> None:
    """The newest few states keep their pictures."""
    seen: dict[str, float] = {}
    for f in d.glob("*.j*"):
        with contextlib.suppress(OSError):
            seen[f.name[:20]] = max(seen.get(f.name[:20], 0), f.stat().st_mtime)
    for s in sorted(seen, key=lambda s: (s == sig, seen[s]), reverse=True)[keep or KEEP:]:
        for f in d.glob(s + "-*"):
            with contextlib.suppress(OSError):
                f.unlink()
