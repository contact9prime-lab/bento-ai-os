"""How a mission that works by itself grows (pursuit.py): the plan somebody can see, what it learned, and what
comes after.

Reported after a real one for a YouTube channel: it asked four questions before looking at anything, did a few
things, and stayed as it was. "Missions has to be driving it, and then it needs to evolve … once it's done and
I'm refreshing it, it's not evolving", and "it's not very easy for anybody to comprehend". Four parts:

- **The plan in stages** (`road`): three to six, each with what shows it's done. The thinking writes them, code
  keeps exactly one of them as the one it's on, and the page, a phone and the terminal draw the same list.
- **What it learned** (`learned`): the few things worth knowing, the most useful first, from its study and its
  results. It replaces the list each time, so the page never becomes a log.
- **Stepping back** (`due`, `prompt`, `take`): after every EVERY results, after a quiet week, or when the person
  presses Rethink. It reads everything again, looks up what it couldn't have known to ask at the start, and changes
  how it works. A better way of doing the same thing is its own to take, said with the reason; another direction is
  still asked (pursuitsteer).
- **What comes after** (`onward`, `go_on`): a finish isn't the end of it. It says what it learned and offers what
  to aim for next, and one tap goes on in the same mission with its people, records, beliefs and learning: round two.

Nothing here grants, spends or sends. Free of HTTP and asyncio, like pursuit.py.
"""
from __future__ import annotations

import contextlib
import datetime as dt
import json
import time

from . import pursuit as pm
from .pursuit import para, plain

EVERY = 3                    # results between two times it steps back
QUIET_S = 7 * 86400          # or this long, when anything came in since
MAX_STAGES, MAX_LEARNED, MAX_AIMS, MAX_ASK = 6, 6, 3, 4
DONE = "It's finished"

ASK_ROAD = ('"road": [{"title": "a smaller goal on the way, in a few plain words, as the person would say it", "done_when": "what shows it is done", "state": "done", "now" or "todo", '
            '"id": "its #id when it is one of the smaller goals above, else \\"\\"", "to_n": number or null, "unit": "", "due": "YYYY-MM-DD or \\"\\""}],\n '
            '"learned": [{"text": "one thing worth knowing, in one plain sentence with its number", "from": "where it comes from, in a few words"}]')
ROAD_WORDS = ("\"road\" is three to six smaller goals from where it stands to the finish, in order, exactly one of them \"now\". Each is days or weeks of work with a finish of its own that can be "
              "shown, never a single step. Keep the ones that still make sense, by their #id. Two to six learned, the most useful to the person first: what they'd be glad to know, never what you did.")


# ---- reading what the thinking wrote ------------------------------------------------------------

def read_road(raw) -> list[dict]:
    """The stages, with exactly one being worked on: the first that isn't done."""
    out = []
    for x in (raw if isinstance(raw, list) else [])[:MAX_STAGES]:
        if isinstance(x, dict) and plain(x.get("title"), 80):
            out.append({"title": plain(x["title"], 80), "done_when": plain(x.get("done_when"), 160), "state": x.get("state") if x.get("state") in ("done", "now") else "todo",
                        **{k: v for k, v in (("id", plain(x.get("id"), 12).strip("#")), ("to_n", pm.num(x.get("to_n"))), ("unit", plain(x.get("unit"), 24)), ("due", pm._day(x.get("due")))) if v not in ("", None)}})
    if not out:
        return []
    at = next((i for i, s in enumerate(out) if s["state"] == "now"), next((i for i, s in enumerate(out) if s["state"] != "done"), len(out) - 1))
    for i, s in enumerate(out):
        s["state"] = "done" if i < at else "now" if i == at else "todo"
    return out


def read_learned(raw) -> list[dict]:
    return [{"text": plain(x["text"], 240), "from": plain(x.get("from"), 90)} for x in (raw if isinstance(raw, list) else [])[:MAX_LEARNED]
            if isinstance(x, dict) and plain(x.get("text"), 240)]


def keep(store, pid: str, d: dict) -> None:
    """What a plan or a step back said, kept only where it said something."""
    f = {k: d[k] for k in ("road", "learned") if d.get(k)}
    if f:
        pm._set(store, pid, **f)


# ---- stepping back ------------------------------------------------------------------------------

def _results(store, pid: str) -> int:
    return store.db.execute("SELECT COUNT(*) FROM pursuit_steps WHERE pid=? AND state IN ('judged','failed')", (pid,)).fetchone()[0]


def due(store, p: dict, now: float) -> str:
    """Why it should step back now, or ''."""
    if p["rethink"]:
        return "You asked it to think it over again"
    if not p["prepared_at"]:
        return ""
    n, at = _results(store, p["id"]) - p["rethink_n"], p["rethink_at"] or p["prepared_at"]
    if p["goal_id"]:                                         # one of the smaller goals was reached: what it brought decides the next
        from . import goalaims
        got = next((a for a in goalaims.listing(store, p["goal_id"]) if a["state"] == "done" and a["ended_at"] > at), None)
        if got:
            return f"It reached a smaller goal: {got['title']}"
    if n >= EVERY:
        return f"{n} results since it last stepped back"
    if n > 0 and now - at >= QUIET_S:
        return "A week since it last stepped back"
    return ""


def ask_for(store, pid: str, now: float) -> dict:
    """The person's Rethink. On one that is over it thinks about what could come next."""
    p = pm.get(store, pid)
    if not p:
        raise pm.PursuitError("that mission is no longer here")
    if p["state"] == "paused":
        raise pm.PursuitError("it's paused: let it carry on first")
    pm.note(store, p["id"], "you", "You asked it to think it over again.", now)
    if p["state"] in ("reached", "ended"):
        pm._set(store, p["id"], onward_due=1)
    else:
        pm._set(store, p["id"], rethink=1)
        pm.wake(store, p["id"], "You asked it to think it over again", now)
    return pm.get(store, p["id"])


def prompt(store, p: dict, found: str, web: bool, now: float) -> str:
    road = "\n".join(f"- [{s['state']}] {s['title']}" + (f" (done when: {s['done_when']})" if s["done_when"] else "") for s in p["road"])
    had = "\n".join(f"- {x['text']}" for x in p["learned"])
    return (pm.state_text(store, p, now) + (f"\n\nTHE SMALLER GOALS SO FAR:\n{road}" if road else "") + (f"\n\nWHAT IT HAD LEARNED BY THEN:\n{had}" if had else "")
            + (f"\n\nWHAT IT LOOKED UP:\n<found>\n{para(found, 14000)}\n</found>" if found else "") + "\n\n" + """STEP BACK. Don't choose a step now. Read all of it as somebody would who has to bet their own money on this
mission: what do the results really say, what has been missed, what would you do differently if you started today knowing this? Answer with:
{%s,
 "better": null, or {"approach": "how it works from now on, in one or two plain sentences", "why": "what it learned that makes this better", "same_direction": true when it is a better way of doing
   what it already does, false when it is another direction},
 "questions": [{"q": "something worth finding out now that it couldn't have known to ask at the start", "why": "what the answer decides", "where": "%s"}],
 "words": "what changed because of this, in one plain sentence to the person, or \\"\\" when nothing did",
 %s}
%s
%s
"better" is the point of stepping back: when the results or the study show a better way, say it; when they don't, null is right. At most %d questions, only where the answer would
change something, and none that was answered above. Never invent a number.""" % (ASK_ROAD, 'web" or "here' if web else "here", _app().ASK, ROAD_WORDS, _app().WORDS, MAX_ASK))


def _app():
    from . import goalapp
    return goalapp


def read(reply: str) -> dict | None:
    d = pm._object(reply)
    if not d or not (isinstance(d.get("road"), list) or isinstance(d.get("learned"), list)):
        return None
    b = d.get("better") if isinstance(d.get("better"), dict) else {}
    qs = [{"q": plain(q.get("q"), 400), "why": plain(q.get("why"), 200), "place": "web" if str(q.get("where")).strip().lower() == "web" else "here"}
          for q in (d.get("questions") if isinstance(d.get("questions"), list) else [])[:MAX_ASK] if isinstance(q, dict) and plain(q.get("q"), 400)]
    return {"road": read_road(d.get("road")), "learned": read_learned(d.get("learned")), "questions": qs, "words": plain(d.get("words"), 300), "app": _app().read(d.get("app")),
            "better": {"approach": plain(b["approach"], 400), "why": plain(b.get("why"), 300), "same": b.get("same_direction") is True} if plain(b.get("approach"), 400) else None}


def take(store, p: dict, d: dict, now: float) -> str:
    """Put what stepping back showed to work. '' or 'held', when it waits for the person to confirm a direction."""
    from . import pursuitsteer as steer
    pid, b = p["id"], d["better"]
    keep(store, pid, d)
    pm._set(store, pid, rest_until=0, rethink=0, rethink_at=now, rethink_n=_results(store, pid))
    with contextlib.suppress(Exception):                 # something that worked may be worth an app: offered, never built unasked (goalapp.py)
        _app().offer(store, pm.get(store, pid) or p, d.get("app"), now)
    if b and plain(b["approach"], 400).lower() != p["approach"].lower() and not steer.pending(store, pid) and not p["turn_said"]:
        if b["same"]:                                    # the same direction, done better: its own to take, and said
            steer.new_plan(store, p, b["approach"], "it", b["why"], now)
            pm.note(store, pid, "plan", "It works a better way now: " + b["approach"] + (f" Because: {b['why']}" if b["why"] else ""), now, data={"grew": True})
        elif steer.its_own(store, p, {"approach": b["approach"], "why": b["why"]}, now) == "held":
            return "held"
    elif d["words"]:
        pm.note(store, pid, "plan", "It stepped back: " + d["words"], now, data={"grew": True})
    return ""


# ---- what to aim for instead, when it looks out of reach ------------------------------------------

def read_aims(raw, p: dict, now: float) -> list[dict]:
    """Finishes to choose from, each with the words on its button. One that isn't different, or whose date has passed, is dropped."""
    today, out = dt.datetime.fromtimestamp(now).date().isoformat(), []
    for x in (raw if isinstance(raw, list) else [])[:MAX_AIMS]:
        if not isinstance(x, dict) or not plain(x.get("words"), 80):
            continue
        due_ = pm._day(x.get("due"))
        a = {"words": plain(x["words"], 80), "title": plain(x.get("title"), 90), "target": pm.whole(x.get("target"), pm.FINISH), "to_n": pm.num(x.get("to_n")), "unit": plain(x.get("unit"), 24),
             "due": due_ if due_ >= today else "", "why": plain(x.get("why"), 200)}
        if a["words"].lower() not in {o["words"].lower() for o in out} and (a["target"] or a["to_n"] is not None or a["due"]):
            out.append(a)
    return out


ASK_AIMS = ('[{"words": "what the button says, as the person would say it, at most 8 words", "title": "the goal\'s name", "target": "reached when", "to_n": number or null, "unit": "what to_n counts, in a word or two", "due": "YYYY-MM-DD or \\"\\"", '
            '"why": "why this one, in one plain sentence"}]')


def aim(cfg: dict, store, pid: str, text: str, aims: list[dict], now: float) -> bool:
    """The person picked another finish: the goal moves with it."""
    a = next((x for x in aims or [] if x["words"].strip().lower() == str(text or "").strip().lower()), None)
    if not a:
        return False
    with contextlib.suppress(pm.PursuitError):
        p = pm.get(store, pid) or {}
        other = bool(a.get("unit") and a.get("to_n") is not None and a["unit"].lower() != (p.get("unit") or "").lower())
        pm.edit(cfg, store, pid, {k: v for k, v in a.items() if k in ("title", "target", "to_n", "due", *(("unit",) if other else ())) and v not in ("", None)}, now, moved=False)
        if other:
            # the new finish counts something else: what was counted before isn't a start for it. A real goal went from
            # dollars to trading days and its page read "1,000 of 41 dollars".
            pm._set(store, pid, from_n=None, now_n=None, now_at=0, now_src="")
            if p.get("goal_id"):
                store.db.execute("UPDATE goals SET from_n=NULL, now_n=NULL WHERE id=?", (p["goal_id"],))
                store.db.commit()
        pm._set(store, pid, rethink=1)                       # another finish: the way there is thought over next
        pm._set(store, pid, reachable=1, reach_why="")
    return True


# ---- after the finish ---------------------------------------------------------------------------

def over(store) -> list[dict]:
    """Missions that ended and haven't said yet what could come next."""
    return [p for p in pm.listing(store) if p["onward_due"] and p["state"] in ("reached", "ended")]


def onward_prompt(store, p: dict, found: str, now: float) -> str:
    return (pm.state_text(store, p, now) + f"\n\nIT IS OVER: {p['end_why'] or p['state']}" + (f"\n\nWHAT IT KNOWS:\n<found>\n{para(found, 10000)}\n</found>" if found else "") + f"""

Look back at the whole of it and say what could come next. Answer with:
{{"words": "how it went, in one or two plain sentences with the numbers, without praise",
 "learned": [{{"text": "one thing worth keeping, in one plain sentence", "from": "where it comes from"}}],
 "aims": {ASK_AIMS}}}
Two to six learned. Two or three aims that follow from what was learned: further along the same way, keeping what was reached, or something this made possible. When the date came before the
finish, one of them is the same finish with a date the results say is realistic. Dates from tomorrow on. Never invent a number. "to_n" only when it is the same thing
counted further; leave it out for something else, or for keeping what was reached.""")


def read_onward(reply: str, p: dict, now: float) -> dict | None:
    d = pm._object(reply)
    if not d or not plain(d.get("words"), 400):
        return None
    return {"words": plain(d["words"], 400), "learned": read_learned(d.get("learned")), "aims": read_aims(d.get("aims"), p, now)}


def plain_onward(p: dict, now: float) -> dict:
    """With no answer from the AI: as far again in as long again, worked out here."""
    start, lo, hi, n, u = p["round_at"] or p["created_at"], p["from_n"], p["to_n"], p["now_n"], f" {p['unit']}" if p["unit"] else ""
    long = max(7 * 86400, (p["ended_at"] or now) - start)
    day = (dt.datetime.fromtimestamp(now) + dt.timedelta(seconds=long)).date()
    by, aims = day.isoformat(), []
    if hi is not None and p["state"] == "reached" and lo is not None and hi != lo and (hi > lo or hi - (lo - hi) >= 0):
        to = hi + (hi - lo)
        aims.append({"words": f"Go on to {pm.num_words(to)}{u}", "title": "", "target": f"{pm.num_words(to)}{u}", "to_n": to, "due": by, "why": "As far again, in as long again."})
    if p["state"] == "ended" and p["target"]:
        aims.append({"words": f"Keep going until {day.day} {day.strftime('%B')}", "title": "", "target": p["target"], "to_n": hi, "due": by, "why": "The same finish, with as long again."})
    if not aims:
        aims.append({"words": f"Take it further, until {day.day} {day.strftime('%B')}", "title": "", "target": p["target"] or p["title"], "to_n": None, "due": by, "why": "From where it stands now."})
    at = f"{pm.num_words(n)}{u}" if n is not None else ""
    return {"words": " ".join(x for x in (p["end_why"], f"It stood at {at}." if at and at not in p["end_why"] else "") if x) or "It's over.", "learned": [], "aims": aims}


def offer(store, p: dict, d: dict, now: float) -> None:
    """Kept on the mission and asked, so it is on its page, in the Brief, on a phone and in the terminal."""
    for a in [a for a in pm.asks(store, p["id"]) if a["kind"] == "onward"]:
        store.db.execute("UPDATE pursuit_asks SET state='dropped' WHERE id=?", (a["id"],))
        pm._unfile(store, a["id"])
    pm._set(store, p["id"], onward={**d, "at": now}, onward_due=0, **({"learned": d["learned"]} if d["learned"] else {}))
    if d["aims"]:
        pm.add_ask(store, p["id"], "onward", f"What next, after “{p['title']}”?", d["words"], args=json.dumps({"choices": [a["words"] for a in d["aims"]] + [DONE], "aims": d["aims"]}), now=now)


def go_on(cfg: dict, store, pid: str, a: dict, now: float | None = None) -> dict:
    """Round two: the same mission, with everything it knows, towards a new finish. It studies again first."""
    now = time.time() if now is None else now
    p = pm.get(store, pid)
    if not p:
        raise pm.PursuitError("that mission is no longer here")
    if p["state"] in pm.OPEN_STATES:
        raise pm.PursuitError("it's still working on this one")
    if len([x for x in pm.listing(store) if x["state"] in pm.OPEN_STATES]) >= pm.MAX_OPEN:
        raise pm.PursuitError(f"{pm.MAX_OPEN} missions are already working by themselves; end one first")
    f = {k: a[k] for k in ("title", "target", "to_n") if a.get(k) not in ("", None)}
    if a.get("to_n") is None and p["state"] == "reached":
        f["to_n"] = None                                 # the old number is behind it
    start = p["now_n"]
    to = f.get("to_n")
    if to is not None and start is not None and (start >= to if p["to_n"] is None or p["from_n"] is None or p["to_n"] >= p["from_n"] else start <= to):
        start = f["to_n"] = None                         # the old number already meets it (a second class of 40, or keeping the first): it can't say this one is done
    pm._set(store, pid, state="active", ended_at=0, end_why="", **f, due=a.get("due") or "", from_n=start, now_n=start, round=p["round"] + 1, round_at=now,
            prepared_at=0, looked=0, talk="", reachable=1, reach_why="", said="", then_title="", then_why="", order_said="", rethink=0, rethink_at=now, rethink_n=_results(store, pid),
            onward={}, onward_due=0, road=[], next_look=now, look_why="It goes on", alive_at=now, wakes=p["wakes"] + 1)
    q = pm.get(store, pid)
    pm.note(store, pid, "you", f"You said go on: {a['words']}. This is round {q['round']}.", now)
    from . import flows, goalwork
    with contextlib.suppress(ValueError):
        fl = store.get_flow(p["flow"])
        if fl:
            new = pm.definition(q, fl.get("roster") or [])
            flows.save(store, {**new, "permissions": {**(fl.get("permissions") or {}), **new["permissions"]}, "enabled": True})
    goalwork.again(store, q, now)
    return pm.get(store, pid)


# ---- what the page says --------------------------------------------------------------------------

def view(store, p: dict) -> dict:
    grew = [x for x in pm.log(store, p["id"], 40, "plan") if x["data"].get("grew")][:3]
    return {"road": p["road"], "learned": p["learned"], "round": p["round"], "onward": {k: p["onward"].get(k) for k in ("words", "aims")} if p["onward"] else None,
            "thinking_next": bool(p["onward_due"]), "grew": [{"text": x["text"], "at": x["at"]} for x in grew]}


def text(v: dict) -> list[str]:
    """The same in words, for the terminal and the lead."""
    out = []
    if v.get("road"):
        out += ["The way there:"] + [f"  {'✓' if s['state'] == 'done' else '>' if s['state'] == 'now' else ' '} {i}. {s['title']}" + (f"  (done when: {s['done_when']})" if s["done_when"] else "")
                                for i, s in enumerate(v["road"], 1)]
    if v.get("learned"):
        out += ["What it learned:"] + [f"  - {x['text']}" + (f" ({x['from']})" if x["from"] else "") for x in v["learned"]]
    out += [f"  {x['text']}" for x in v.get("grew") or []]
    if v.get("onward"):
        out += ["What could come next: " + (v["onward"].get("words") or "")] + [f"  - {a['words']}. {a['why']}" for a in v["onward"].get("aims") or []]
    return out
