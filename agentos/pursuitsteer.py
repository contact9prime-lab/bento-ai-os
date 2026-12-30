"""Steering a mission that works by itself (pursuit.py), while it works.

The person can correct what it believes, choose or drop its next step, stop the one in hand, send it another
way, and take it back to an approach it had before. Seven rules:

- **The person's word wins, and the results are still counted.** A belief they marked, reworded or added stays
  as they said it. What results alone would say is kept beside it (`seen`), and when the two part company they
  are told once. It goes on following them.
- **A change of direction is said back before it happens.** `propose` keeps what was understood, what stops,
  what starts, what comes next and what it does to the limits, as a question (pursuit_asks, kind `turn`), so
  it is on the page, in the Brief, on a phone and in the terminal with one yes. Nothing changes until then,
  and nothing new starts when the change was theirs.
- **It may ask to change direction too**, once a day at most and not after a no. `confirms` is how often it asks:
  every step, a change of direction (the default), or never. Asked by itself or not, it can't change the goal.
- **Limits and permissions are not in here.** A redirect can't move a limit: the card says they stay as they
  are, and names any new kind of step it may lead to, each of which still asks.
- **Every approach is a version** (`pursuit_plans`) with when it ran and where the number was, and every step
  carries the version it was part of, so a result is judged by the plan that was in force.
- **A chosen next step is code's to keep** (`follow`): whatever the AI answers, that step is the one picked, and
  one they turned down is never picked.
- **A goal that changed realigns its missions** (`goal_moved`). Every one at work is listed with what happens to it, worked out
  by goalmission.realign. When nothing going on stops or changes it just happens and is told; otherwise it waits for a yes, and a
  no puts the goal back the way it was.
- **None of this is a tool of an agent but the person's own**, passing on what they said (parts.mission_tell).

Free of HTTP and asyncio, like pursuit.py: `bento mission` does all of it with the server down.
"""
from __future__ import annotations

import contextlib
import datetime as dt
import json
import re
import time

from . import pursuit as pm
from .pursuit import PursuitError, para, plain

CONFIRMS = {"each": "Before every step", "direction": "When it changes direction", "never": "Never, it tells me after"}
CHANGE_GAP_S = 86400         # between two changes of direction it asks for itself
MAX_SKIPS = 8
#: Results alone would say the opposite of the person: how sure, and after how many of them.
DISAGREE, DISAGREE_N = 25, 3


def _mission(store, pid: str, working: bool = True) -> dict:
    p = pm.get(store, pid)
    if not p:
        raise PursuitError("that mission is no longer here")
    if working and p["state"] not in pm.OPEN_STATES:
        raise PursuitError("it isn't working any more; start it again first")
    return p


# ---- approaches ---------------------------------------------------------------------------------

def plans(store, p: dict) -> list[dict]:
    """Every approach it has had, the one now first. One that began before versions were kept is written now."""
    pm.ensure(store)
    q = "SELECT * FROM pursuit_plans WHERE pid=? ORDER BY ver DESC"
    rows = [dict(r) for r in store.db.execute(q, (p["id"],)).fetchall()]
    if not rows and p["approach"]:
        new_plan(store, p, p["approach"], "it", "", p["prepared_at"] or p["created_at"], p["plan_ver"])
        rows = [dict(r) for r in store.db.execute(q, (p["id"],)).fetchall()]
    return rows


def new_plan(store, p: dict, approach: str, by: str, why: str, now: float, ver: int = 0) -> int:
    """The approach from now on. The one before is closed with where the number was."""
    ver = ver or p["plan_ver"] + 1
    store.db.execute("UPDATE pursuit_plans SET ended_at=?, n1=? WHERE pid=? AND ended_at=0", (now, p["now_n"], p["id"]))
    store.db.execute("INSERT OR REPLACE INTO pursuit_plans (pid, ver, approach, by_who, why, at, n0) VALUES (?,?,?,?,?,?,?)",
                     (p["id"], ver, plain(approach, 400), by, plain(why, 300), now, p["now_n"]))
    store.db.commit()
    pm._set(store, p["id"], approach=plain(approach, 400), plan_ver=ver)
    return ver


def approach_of(store, p: dict, ver: int) -> str:
    return next((x["approach"] for x in plans(store, p) if x["ver"] == ver), "")


def plans_view(store, p: dict, now: float) -> list[dict]:
    n = {r["plan_ver"]: r["c"] for r in store.db.execute("SELECT plan_ver, COUNT(*) c FROM pursuit_steps WHERE pid=? GROUP BY plan_ver", (p["id"],))}
    u = f" {p['unit']}" if p["unit"] else ""
    out = []
    for x in plans(store, p):
        here = x["ver"] == p["plan_ver"]
        a, b = x["n0"], p["now_n"] if here else x["n1"]
        out.append({"ver": x["ver"], "approach": x["approach"], "by": x["by_who"], "why": x["why"], "now": here, "steps": n.get(x["ver"], 0),
                    "when": f"Since {_day(x['at'])}" if here else f"{_day(x['at'])} to {_day(x['ended_at'])}",
                    "moved": f"{pm.num_words(a)} to {pm.num_words(b)}{u}" if a is not None and b is not None and a != b else ""})
    return out


def _day(at: float) -> str:
    t = dt.datetime.fromtimestamp(at)
    return f"{t.day} {t.strftime('%b')}"


# ---- a change of direction ----------------------------------------------------------------------

def pending(store, pid: str) -> dict | None:
    """The change of direction waiting for a yes."""
    return next((a for a in pm.asks(store, pid) if a["kind"] == "turn"), None)


def holding(store, p: dict) -> str:
    """Why nothing new may start, or ''. Only a change the person asked for holds it: one it asked for
    itself lets it carry on as it was."""
    if p["turn_said"]:
        return "It's reading what you asked it to change"
    a = pending(store, p["id"])
    return "Waiting for you to confirm the change" if a and a["args"].get("by") == "you" else ""


def redirect(store, pid: str, words: str, now: float) -> dict:
    """Send it another way. The words are read by the AI at once (Engine.read_turn) and said back; the step in
    hand carries on meanwhile. Said again while one waits, it corrects how that one was understood."""
    p = _mission(store, pid)
    t = para(words, 900)
    if len(t) < 3:
        raise PursuitError("say where it should go instead")
    was = pending(store, pid)
    if was and was["args"].get("by") == "you":
        t = para(f"{was['args'].get('words') or was['title']}\n(That was read as: {was['args'].get('understood') or ''} They correct it:) {t}", 1800)
    _drop(store, was)
    kept = (was["args"].get("was") if was else None) or (p["turn_was"] if p["turn_from"] == "goal" else {})      # said another way: a no still puts the goal back
    pm._set(store, pid, turn_said=t, turn_from="goal" if kept else "", turn_was=kept)
    pm.note(store, pid, "you", "You asked it to change direction: " + para(words, 500), now, data={"turn": True, "words": para(words, 500)})
    return pm.get(store, p["id"])


#: What of a goal, when it changes, can make the way there wrong.
MOVES = ("title", "target", "due", "unit", "to_n", "measure")


def goal_moved(store, pid: str, was: dict, now: float) -> bool:
    """The person changed the goal itself. What that means for each of its missions is read next (Engine.read_turn)."""
    p = pm.get(store, pid)
    was = {k: v for k, v in was.items() if k in MOVES and v != p[k]}
    if not was or p["state"] not in pm.OPEN_STATES or not p["prepared_at"]:      # still getting ready: it reads the goal as it is now
        return False
    words = "; ".join(goal_words({**p, **{k: was.get(k, p[k]) for k in MOVES}}, {k: p[k] for k in was})) or "The goal changed"
    pend = pending(store, pid)
    if pend and pend["args"].get("was"):                         # changed again before the first change was agreed: one change, from where it stood
        was = {**was, **pend["args"]["was"]}
    if p["turn_from"] == "goal":
        was = {**was, **p["turn_was"]}
    _drop(store, pend)
    pm._set(store, pid, turn_said=para(words + ".", 900), turn_from="goal", turn_was=was)
    pm.note(store, pid, "you", "You changed the goal. " + para(words, 500) + ".", now, data={"turn": True, "goal": True, "words": para(words, 500)})
    return True


def put_back(store, pid: str, was: dict, now: float) -> None:
    """They said no to where a changed goal leads: the goal is what it was."""
    if was:
        with contextlib.suppress(PursuitError):
            pm.edit({}, store, pid, was, now, moved=False)


def _drop(store, a: dict | None) -> None:
    if a:
        store.db.execute("UPDATE pursuit_asks SET state='dropped' WHERE id=?", (a["id"],))
        store.db.commit()
        pm._unfile(store, a["id"])


def turn_prompt(store, p: dict, now: float) -> str:
    from . import goalaims, goalmission, pursuitgrow
    cur, moved = goalmission.out_text(store, p, now), p["turn_from"] == "goal"
    head = (f"THE PERSON CHANGED THE GOAL. It is already as above. What moved:\n<wanted>\n{p['turn_said']}\n</wanted>\nWork out what that means for the way there and for each mission. Leave alone what still makes sense."
            if moved else f"THE PERSON WANTS TO CHANGE DIRECTION. Their words:\n<wanted>\n{p['turn_said']}\n</wanted>")
    aims = bool(p["goal_id"]) and bool(goalaims.listing(store, p["goal_id"]))
    return (pm.state_text(store, p, now) + (f"\n\n{cur}" if cur else "") + f"\n\n{head}\n\n" + """Say back what you understood, so they can check it before anything changes. Answer with:
{"understood": "what they want now, in one or two short plain sentences, to them as you. The change first",
 "approach": "the approach from now on, in one or two plain sentences",
 "stops": ["what you will no longer do, a few words each"], "starts": ["what you will do instead"]%missions
 "stop_now": true only when the step being done right now no longer makes sense,
 "next": {"title": "the first step on the new way, in a few words", "why": "one line"},
 "effect": "what it does to the time or the cost, in one plain sentence, or \\"\\" when nothing",
 "risks": which of "money", "post", "message", "device" (switching lights, plugs or machines, never files or programs), "outside" the new way could involve,
 "wrong": [numbers of the beliefs above that no longer matter],
 "goal": {} or only what THEY changed about the goal itself: {"title": "", "target": "", "measure": "", "to_n": number, "due": "YYYY-MM-DD"}}
At most four stops and four starts. Keep what they didn't mention. You can't change limits or permissions, so never promise it.""".replace(
        "%missions", goalmission.ASK.rstrip(" ") + (pursuitgrow.ASK_ROAD.split(",\n")[0] + ",\n" if aims else "")) + ("\n" + pursuitgrow.ROAD_WORDS.split(" Two to six learned")[0] if aims else ""))


def _lines(raw, n: int = 4) -> list[str]:
    return [t for t in (plain(x, 120) for x in (raw if isinstance(raw, list) else [])[:n] if isinstance(x, str)) if t]


def read_turn(reply: str, now: float) -> dict | None:
    """What the AI understood, field by field."""
    d = pm._object(reply)
    if not d or not plain(d.get("understood"), 400) or not plain(d.get("approach"), 400):
        return None
    nx, g = (d.get(k) if isinstance(d.get(k), dict) else {} for k in ("next", "goal"))
    goal = {k: plain(g.get(k), m) for k, m in (("title", 90), ("target", 200), ("measure", 200)) if plain(g.get(k), m)}
    if pm.num(g.get("to_n")) is not None:
        goal["to_n"] = pm.num(g["to_n"])
    due = pm._day(g.get("due"))
    if due and dt.date.fromisoformat(due) >= dt.datetime.fromtimestamp(now).date():
        goal["due"] = due
    from . import goalmission, pursuitgrow
    return {**goalmission.read(d), "road": pursuitgrow.read_road(d.get("road")), "understood": pm.whole(d["understood"], 700), "approach": pm.whole(d["approach"], 700), "stops": _lines(d.get("stops")), "starts": _lines(d.get("starts")),
            "stop_now": d.get("stop_now") is True, "next": {"title": plain(nx.get("title"), 100), "why": plain(nx.get("why"), 200)}, "effect": plain(d.get("effect"), 240),
            "risks": pm.clean_risks(d.get("risks")), "wrong": [int(pm.num(x)) for x in (d.get("wrong") if isinstance(d.get("wrong"), list) else [])[:12] if pm.num(x)], "goal": goal}


def plain_turn(words: str) -> dict:
    """When no AI answered: their own words are the approach, and the card says so."""
    t = plain(words, 400)
    return {"missions": [], "new": [], "road": [], "understood": t, "approach": t, "stops": [], "starts": [], "stop_now": False, "next": {"title": "", "why": ""}, "effect": "", "risks": [], "wrong": [], "goal": {},
            "unread": True}


def goal_words(p: dict, g: dict) -> list[str]:
    u = f" {p['unit']}" if p["unit"] else ""
    say = {"title": lambda v: f"The goal becomes: {v}", "target": lambda v: f"Reached when: {v}", "measure": lambda v: f"Counted by: {v}",
           "to_n": lambda v: f"To reach {pm.num_words(v)}{u}" + (f", it was {pm.num_words(p['to_n'])}" if p["to_n"] is not None else ""),
           "due": lambda v: f"By {v}" + (f", it was {p['due']}" if p["due"] else "")}
    return [say[k](v) for k, v in g.items() if k in say]


def propose(store, p: dict, t: dict, by: str, now: float) -> str:
    """Ask the person before the direction changes. What it does to the limits and to the step in hand is worked
    out here, never taken from the AI."""
    from . import goalmission
    pid, moved, was = p["id"], p["turn_from"] == "goal" and by == "you", p["turn_was"]
    _drop(store, pending(store, pid))
    if moved and t.get("unread"):                                # no AI answered: the way there stays, and it is thought over at the next look
        t = {**t, "approach": p["approach"]}
    rows = goalmission.realign(store, p, t) if by == "you" else []
    if t.get("stop_now") and not any(r["do"] == "stop" for r in rows):      # it named the step in hand and not by its id
        one = next((r for r in rows[::-1] if r["kind"] == "goal" and r["do"] != "new"), None)
        if one:
            one["do"] = "stop"
    cur = next((s for s in pm.at_work(store, pid, planned=True)[::-1] if any(r["id"] == s["id"] and r["do"] == "stop" for r in rows)), None) or (pm.at_work(store, pid, planned=True) or [None])[-1]
    held = pm.beliefs(store, pid)
    new = [r for r in t.get("risks") or [] if r not in p["risks"]]
    d = {**{k: t.get(k) for k in ("understood", "approach", "stops", "starts", "next", "effect", "unread")}, "by": by, "words": p["turn_said"],
         "rows": rows, "road": t.get("road") or [], "was": was if moved else {},
         "goal": t.get("goal") or {} if by == "you" and not moved else {}, "risks": t.get("risks") or [], "step": cur["id"] if cur and t.get("stop_now") else "",
         "step_title": cur["title"] if cur else "", "beliefs": [held[n - 1]["id"] for n in t.get("wrong") or [] if 1 <= n <= len(held) and held[n - 1]["source"] != "you"],
         "back": int(t.get("back") or 0)}
    d["goal_words"] = goal_words(p, d["goal"]) if not moved else goal_words({**p, **was}, {k: p[k] for k in was})
    if moved and goalmission.light(rows) and (not new or not p["brief_at"]) and p["confirms"] != "each":
        # nothing that is going on stops or changes: it just happens, and they are told. Before the brief is agreed there is nothing to
        # realign either, and the brief is the yes: measured, a goal reworded at that point was one more stop on the way to its first work
        pm._set(store, pid, turn_said="", turn_from="", turn_was={})
        apply(store, pid, {**d, "why": "The goal changed"}, now)
        pm.note(store, pid, "plan", "The goal changed, and nothing at work had to: " + plain(d["understood"], 300), now, data={"grew": True})
        return ""
    d["keeps"] = ["Your limits stay as they are: " + ", ".join(pm.limit_words(k, p["limits"][k]) for k in ("looks_day", "sends_day")) + "."]
    if new:
        d["keeps"].append("It may lead to something new here: " + ", ".join(pm.RISKS[r] for r in new) + ". Each one still asks you.")
    moves = {r["id"] for r in rows if r["do"] in ("stop", "change")}
    waiting = [a for a in pm.asks(store, pid) if a["kind"] == "action" and a["step_id"] not in moves]
    if waiting:
        d["keeps"].append(f"What already waits for your yes stays where it is: {len(waiting)}.")
    body = "\n".join(x for x in (
        ("It stops: " + "; ".join(([cur["title"] + " (being done now)"] if d["step"] else []) + (d["stops"] or [])) + ".") if d["step"] or d["stops"] else "",
        ("It starts: " + "; ".join(d["starts"]) + ".") if d["starts"] else "", f"Next: {d['next']['title']}." if (d["next"] or {}).get("title") else "",
        *(f"{goalmission.DO[r['do']]}: {r['title']}" + (f". {r['how']}" if r["how"] else "") + (f"{'' if r['how'][-1:] in '.!?' and r['how'] else '.'} {r['note']}" if r.get("note") else "") for r in rows if r["do"] != "stop" or r["id"] != d["step"]), *d["goal_words"],
        "A no puts the goal back the way it was." if moved else "", d["effect"] or "", d["keeps"][-1] if new else "Your limits stay as they are.") if x)
    title = ("The goal changed, so its missions would too. " if moved else "Change direction? " if by == "you" else "It wants to change direction: ") + (d["understood"] or d["approach"])
    aid = pm.add_ask(store, pid, "turn", title, body, args=json.dumps(d), now=now)
    if by == "you":
        pm._set(store, pid, turn_said="", turn_from="", turn_was={})
    return aid


def apply(store, pid: str, d: dict, now: float) -> dict:
    """The change happens: after a yes, or at once when they said it needn't ask."""
    p = _mission(store, pid, working=False)
    from . import goalaims, goalmission
    rows = [r for r in d.get("rows") or [] if r["do"] != "new"]
    if d.get("step"):
        pm.stop_step(store, pid, "You changed direction.", now, drop=True, sid=d["step"])
    did = goalmission.apply(store, p, rows, now)
    g = {k: v for k, v in (d.get("goal") or {}).items() if k in ("title", "target", "measure", "to_n", "due")}
    if g and d.get("by") == "you":
        with contextlib.suppress(PursuitError):
            pm.edit({}, store, pid, g, now, moved=False)
    p = pm.get(store, pid)
    if d.get("road") and p["goal_id"]:
        goalaims.put(store, p["goal_id"], d["road"], now, agreed=d.get("by") == "you")
    did += goalmission.apply(store, p, [r for r in d.get("rows") or [] if r["do"] == "new"], now)
    same = plain(d.get("approach"), 400) == p["approach"]
    ver = p["plan_ver"] if same else new_plan(store, p, d.get("approach") or p["approach"], d.get("by") or "it", d.get("why") or d.get("words") or d.get("understood") or "", now)
    for b in d.get("beliefs") or []:
        store.db.execute("UPDATE pursuit_beliefs SET state='gone', gone_ver=? WHERE id=? AND pid=? AND source!='you'", (ver, b, pid))
    if d.get("back"):                                    # what it had set aside since then counts again
        store.db.execute("UPDATE pursuit_beliefs SET state='held', gone_ver=0 WHERE pid=? AND state='gone' AND gone_ver>?", (pid, d["back"]))
    store.db.commit()
    nx = d.get("next") or {}
    f = {"then_title": plain(nx.get("title"), 100), "then_why": plain(nx.get("why"), 200), "order_said": ""}
    if d.get("by") == "you":
        f["risks"] = pm.clean_risks([*p["risks"], *(d.get("risks") or [])])
    pm._set(store, pid, **f)
    if not same:
        pm.note(store, pid, "plan", "It works another way now: " + plain(d.get("approach"), 400), now, data={"ver": ver})
    if did:
        pm.note(store, pid, "plan", "Its missions: " + "; ".join(did) + ".", now)
    if d.get("was") and not d.get("road"):                # the goal moved and nobody drew the way again: that is its next thought
        pm._set(store, pid, rethink=1)
    if p["state"] == "active":
        pm.wake(store, pid, "Its direction changed", now)
    return pm.get(store, pid)


def its_own(store, p: dict, change: dict, now: float) -> str:
    """The AI asked to change direction while deciding. '' when nothing came of it, `asked`, `held` when it
    answers something the person wrote (so nothing new starts first), or `done`."""
    if pending(store, p["id"]):
        return ""
    # what they wrote since its last decision is where this came from: theirs, and confirmed as theirs
    last = store.db.execute("SELECT MAX(id) m FROM pursuit_log WHERE pid=? AND kind='decision'", (p["id"],)).fetchone()["m"] or 0
    theirs = [x for x in pm.log(store, p["id"], 20, "you") if x["id"] > last and x["data"].get("said")]
    if not theirs:
        r = store.db.execute("SELECT MAX(COALESCE(NULLIF(answered_at,0),at)) m FROM pursuit_asks WHERE pid=? AND kind='turn' AND state!='dropped'", (p["id"],)).fetchone()
        gap = max(r["m"] or 0, max([x["at"] for x in plans(store, p) if x["by_who"] == "it" and x["ver"] > 1] or [0]))
        if now - gap < CHANGE_GAP_S:
            return ""
    t = {**plain_turn(change["approach"]), "understood": change["why"] or change["approach"], "unread": False}
    if theirs:
        pm._set(store, p["id"], turn_said=para("\n".join(x["text"] for x in theirs[::-1]), 900))
        return "held"                                     # read and said back as a change they asked for
    if p["confirms"] == "never":
        apply(store, p["id"], {**t, "by": "it", "why": change["why"]}, now)
        return "done"
    propose(store, p, t, "it", now)
    return "asked"


def back(store, pid: str, ver, now: float) -> dict:
    """Go back to an approach it had. Asked like any change of direction, and worked out without the AI."""
    p = _mission(store, pid)
    v = int(pm.num(ver) or 0)
    x = next((x for x in plans(store, p) if x["ver"] == v), None)
    if not x:
        raise PursuitError("it never worked that way")
    if v == p["plan_ver"]:
        raise PursuitError("that is how it works now")
    pm._set(store, pid, turn_said="", turn_from="", turn_was={})
    t = {**plain_turn(x["approach"]), "understood": f"Go back to: {x['approach']}", "unread": False, "back": v, "stops": [plain(p["approach"], 160)] if p["approach"] else [],
         "starts": [], "effect": "What it learned since is kept, and it plans its next step from where things stand today."}
    propose(store, p, t, "you", now)
    return pm.get(store, pid)


# ---- the next step ------------------------------------------------------------------------------

def set_next(store, pid: str, words: str, now: float, at_once: bool = False) -> dict:
    """The person chooses the next step. It runs at the next look, or now."""
    p = _mission(store, pid)
    t = para(words, 500)
    if len(t) < 3:
        raise PursuitError("say what it should do next")
    pm._set(store, pid, order_said=t, then_title="", then_why="", skips=[x for x in p["skips"] if x.lower() != t.lower()])
    pm.note(store, pid, "you", f"You chose the next step: {t}", now, data={"next": True, "words": t})
    if at_once and p["state"] == "active":
        pm.wake(store, pid, "You chose the next step", now)
    return pm.get(store, pid)


def skip(store, pid: str, now: float) -> dict:
    """Not this one: the step in hand stops, or the one it had in mind is dropped, and it decides again now."""
    p = _mission(store, pid)
    cur = next(iter(pm.at_work(store, pid, planned=True)[::-1]), None)
    title = cur["title"] if cur else p["order_said"] or p["then_title"]
    if not title:
        raise PursuitError("it hasn't decided on a next step yet")
    if cur:
        pm.stop_step(store, pid, "You stopped it.", now, drop=True, sid=cur["id"])
    # what they chose themselves isn't something they never want
    keep = p["skips"] if not cur and p["order_said"] else [*[x for x in p["skips"] if x.lower() != title.lower()], plain(title, 100)][-MAX_SKIPS:]
    pm._set(store, pid, then_title="", then_why="", skips=keep, **({} if cur else {"order_said": ""}))
    pm.note(store, pid, "you", (f"You stopped: {title}." if cur else f"You dropped the next step: {title}."), now, cur["id"] if cur else "")
    if p["state"] == "active":
        pm.wake(store, pid, "You turned a step down", now)
    return pm.get(store, pid)


def follow(p: dict, d: dict) -> dict:
    """What the person chose or turned down, kept by code whatever the AI answered."""
    opts = [{k: v for k, v in o.items() if k != "theirs" or p["order_said"]} for o in d["options"]]
    d = {**d, "options": opts}
    if p["order_said"]:
        i = next((i for i, o in enumerate(opts) if o.get("theirs")), None)
        if i is None:
            opts.insert(0, {"title": plain(p["order_said"], 100), "brief": p["order_said"], "why": "You asked for this.", "value": 3, "evidence": 3, "cost": 3, "risk": 3, "theirs": True})
            d["expect"] = {"what": "", "low": None, "high": None, "unit": "", "judge_in": 0}
            i = 0
        for j, o in enumerate(opts):
            if j != i:
                o.pop("theirs", None)
        d["pick"], d["why"] = i, "You chose this step."
        return d
    no = {x.lower() for x in p["skips"]}
    if d["pick"] is not None and opts[d["pick"]]["title"].lower() in no:
        left = [i for i, o in enumerate(opts) if o["title"].lower() not in no]
        d["pick"] = max(left, key=lambda i: pm.score(opts[i])) if left else None
        d["why"] = "You turned its first choice down." if left else "You turned down the only step it had."
        d["expect"] = {"what": "", "low": None, "high": None, "unit": "", "judge_in": 0}
    return d


def ask_first(store, p: dict, s: dict, now: float) -> str:
    """`confirms` is every step: the step is written down and waits for a yes."""
    e = pm.expect_words(s["expect"])
    return pm.add_ask(store, p["id"], "step", s["title"], "\n".join(x for x in (s["why"], f"It expects: {e}" if e else "") if x), step_id=s["id"], now=now)


def set_confirms(store, pid: str, how: str, now: float) -> dict:
    p = _mission(store, pid, working=False)
    if how not in CONFIRMS:
        raise PursuitError("each, direction or never")
    if how != p["confirms"]:
        pm._set(store, pid, confirms=how)
        pm.note(store, pid, "you", {"each": "You want it to ask before every step.", "direction": "You want it to ask when it changes direction.",
                                    "never": "You let it change direction by itself. It tells you after."}[how], now)
    return pm.get(store, pid)


# ---- what it believes ---------------------------------------------------------------------------

def _belief(store, pid: str, bid: str) -> dict:
    r = store.db.execute("SELECT * FROM pursuit_beliefs WHERE pid=? AND id=?", (pid, str(bid or ""))).fetchone()
    if not r or r["state"] != "held":
        raise PursuitError("it doesn't think that any more")
    return dict(r)


def mark(store, pid: str, bid: str, how: str, now: float) -> dict:
    """`right`, `wrong`, or `` to leave it to the evidence again."""
    _mission(store, pid, working=False)
    b = _belief(store, pid, bid)
    if how not in ("right", "wrong", ""):
        raise PursuitError("right, wrong, or neither")
    if not how and b["mark"] in ("added", "edited"):
        raise PursuitError("you told it this one; take it out instead")
    seen = b["seen"] if b["source"] == "you" and b["seen"] is not None else b["sure"]
    if how:
        store.db.execute("UPDATE pursuit_beliefs SET source='you', mark=?, seen=?, seen_n=0, told=0, at=? WHERE id=?", (how, seen, now, b["id"]))
    else:
        store.db.execute("UPDATE pursuit_beliefs SET source='guess', mark='', sure=?, seen=NULL, told=0, at=? WHERE id=?", (seen, now, b["id"]))
    store.db.commit()
    pm.note(store, pid, "you", {"right": "You said this is right: ", "wrong": "You said this isn't true: ", "": "You left this to the evidence again: "}[how] + b["text"], now,
            data={"belief": b["id"]})
    _heard(store, pid, now)
    return pm.get(store, pid)


def reword(store, pid: str, bid: str, text: str, now: float) -> dict:
    _mission(store, pid, working=False)
    b, t = _belief(store, pid, bid), plain(text, 160)
    if not t:
        raise PursuitError("say what is true instead")
    if t == b["text"]:
        return pm.get(store, pid)
    store.db.execute("UPDATE pursuit_beliefs SET text=?, source='you', mark='edited', seen=?, seen_n=0, told=0, evidence='', wrong_if='', at=? WHERE id=?", (t, 50, now, b["id"]))
    store.db.commit()
    pm.note(store, pid, "you", f"You corrected it: {t} (it was: {b['text']})", now, data={"belief": b["id"]})
    _heard(store, pid, now)
    return pm.get(store, pid)


def add_belief(store, pid: str, text: str, now: float) -> dict:
    """Something it doesn't know. When its list is full, its least sure guess makes room."""
    p, t = _mission(store, pid, working=False), plain(text, 160)
    if not t:
        raise PursuitError("say what it should know")
    held = pm.beliefs(store, pid)
    if any(b["text"].lower() == t.lower() for b in held):
        raise PursuitError("it has that already")
    if len(held) >= pm.MAX_BELIEFS:
        weak = min((b for b in held if b["source"] != "you"), key=lambda b: b["sure"], default=None)
        if not weak:
            raise PursuitError(f"it already keeps {pm.MAX_BELIEFS} things from you; take one out first")
        store.db.execute("UPDATE pursuit_beliefs SET state='gone', gone_ver=? WHERE id=?", (p["plan_ver"], weak["id"]))
    import secrets
    store.db.execute("INSERT INTO pursuit_beliefs (id,pid,text,sure,evidence,wrong_if,source,mark,seen,at) VALUES (?,?,?,?,?,?,?,?,?,?)",
                     (secrets.token_hex(5), pid, t, 95, "", "", "you", "added", 50, now))
    store.db.commit()
    pm.note(store, pid, "you", f"You told it: {t}", now)
    _heard(store, pid, now)
    return pm.get(store, pid)


def forget(store, pid: str, bid: str, now: float) -> dict:
    _mission(store, pid, working=False)
    b = _belief(store, pid, bid)
    store.db.execute("UPDATE pursuit_beliefs SET state='gone', gone_ver=0 WHERE id=?", (b["id"],))
    store.db.commit()
    pm.note(store, pid, "you", f"You took this out: {b['text']}", now)
    _heard(store, pid, now)
    return pm.get(store, pid)


def _heard(store, pid: str, now: float) -> None:
    p = pm.get(store, pid)
    if p and p["state"] == "active":
        pm.wake(store, pid, "You changed what it believes", now)


def results_say(store, p: dict, b: dict, got: dict, now: float, sid: str) -> None:
    """A step showed something about a belief the person decided. Theirs stands; the evidence is counted beside
    it, and they are told once when it points the other way."""
    was = b["seen"] if b["seen"] is not None else b["sure"]
    seen, n = max(was - 15, min(was + 10, got["sure"])), b["seen_n"] + 1
    off = n >= DISAGREE_N and (seen >= 100 - DISAGREE if b["mark"] == "wrong" else seen <= DISAGREE)
    store.db.execute("UPDATE pursuit_beliefs SET seen=?, seen_n=?, evidence=?, cases=cases+1, told=? WHERE id=?",
                     (seen, n, got["evidence"] or b["evidence"], 1 if off or b["told"] else 0, b["id"]))
    store.db.commit()
    if off and not b["told"]:
        words = f"Results don't agree with you about this: {b['text']}. It keeps to what you said."
        pm.note(store, p["id"], "belief", words, now, sid)
        from . import brief
        with contextlib.suppress(Exception):
            brief.add(store, p["flow"], "", "fyi", words, body=got["evidence"], key="missiondoubt:" + b["id"], who=p["title"],
                      source={"type": "mission", "ref": "", "mission": p["id"], "place": "mission:" + p["id"]}, space_id=p["space_id"])


_MON = "jan feb mar apr may jun jul aug sep oct nov dec".split()


def day_gone(text: str, at: float, now: float) -> bool:
    """Whether what it says was about a day that is over: "25 Dec is a holiday, so nothing trades today" stood at the top
    of a goal's page on the 28th. It is still kept; it is only no longer the first thing said."""
    t, today = str(text or "").lower(), dt.datetime.fromtimestamp(now).date()
    if at and now - at > 20 * 3600 and re.search(r"\b(today|tonight|tomorrow|this (?:morning|afternoon|evening))\b", t):
        return True
    days = [(int(y), int(m), int(d)) for y, m, d in re.findall(r"\b(20\d\d)-(\d\d)-(\d\d)\b", t)]
    days += [(int(y or today.year), _MON.index(m[:3]) + 1, int(d)) for d, m, y in re.findall(rf"\b(\d{{1,2}}) ({'|'.join(_MON)})[a-z]*\.?(?: (20\d\d))?\b", t)]
    try:
        return bool(days) and all(dt.date(*x) < today for x in days)
    except ValueError:
        return False


def belief_view(b: dict) -> dict:
    you, k = b["source"] == "you", b["mark"]
    doubt = you and b["seen_n"] >= DISAGREE_N and ((b["seen"] or 50) >= 100 - DISAGREE if k == "wrong" else (b["seen"] or 50) <= DISAGREE)
    label = {"wrong": "You said no", "right": "You agreed", "edited": "Your words", "added": "From you"}.get(k, "From you") if you else "Learned" if b["source"] == "learned" else "Guess"
    say = ({"wrong": "It works as if this isn't true.", "right": "You said this is right."}.get(k, "You told it this.") if you
           else f"{b['sure']}% sure. " + (b["evidence"] or "Nothing behind it yet."))
    if doubt:
        say += " Results so far say otherwise" + (f": {b['evidence']}" if b["evidence"] else ".")
    return {"old": day_gone(b["text"], b.get("at") or 0, time.time()), **{x: b[x] for x in ("id", "text", "sure", "evidence", "wrong_if", "source", "cases", "mark")}, "label": label, "words": say, "doubt": bool(doubt)}
