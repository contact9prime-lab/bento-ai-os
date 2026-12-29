"""A goal and the mission that works on it are one thing: the tie between goals.py and pursuit.py.

Asked for as "initiate the mission from the goal itself so it's aligned". Before, a mission started from a
goal re-guessed the goal from a line of text, the goal was paused so its page said nothing, its plan was never
ticked, and a date moved in one place stayed where it was in the other. Six rules:

- **The goal is where it starts and what the person looks at.** A mission is made from what the goal already
  says (`from_goal`, no AI asked), and the goal stays on, with the mission's loop on its page.
- **One of the two looks after the plan.** While a mission is open, Goals starts none of Bento's steps and
  makes no weekly look of its own (`looked_after`). It takes both up again when the mission ends.
- **The plan is the goal's.** The mission reads it with its ids, says which step it is doing, and code marks
  that step (`settle`), read from the mission's own step: never from what a model says was done.
- **The person's steps stay theirs.** They keep coming to them on the day. The mission can't tick, move or
  drop one, and hears it at once when they did it (`heard`).
- **The finish is one finish** (`goal_changed`, `mission_changed`): title, target, date, unit, number and
  state, written across only where they differ, so neither can start a loop.
- **One goal, one open mission.** An earlier mission about the same thing is offered to be tied (`tie`).

Free of HTTP and asyncio, like both of its sides.
"""

from __future__ import annotations

import contextlib
import re
import time

from . import goalaims, goals as gm, users
from . import pursuit as pm

#: What a goal and its mission say alike, with the longest each side keeps.
SHARED = {"title": 90, "target": 300, "due": 10, "unit": 24}
CHANGES = 3                  # steps a decision may add to the plan, and drop from it
_RISKS = (("money", re.compile(r"\b(buy|sell|trad(e|ing)|invest\w*|stocks?|shares?|spend|budget|ads?|advert\w*|pay)\b", re.I)),
          ("post", re.compile(r"\b(post|publish\w*|social|instagram|youtube|linkedin|tweet|blog|launch)\b", re.I)),
          ("message", re.compile(r"\b(e-?mail\w*|message\w*|invit\w*|reach out|outreach|customers?|clients?|students?|contact\w*|call)\b", re.I)))


def _open(p: dict | None) -> bool:
    return bool(p) and p["state"] in pm.OPEN_STATES


def mission(store, gid: str) -> dict | None:
    """The mission working on this goal now, paused or not."""
    return next((p for p in pm.listing(store) if p["goal_id"] == gid and _open(p)), None) if gid else None


def last(store, gid: str) -> dict | None:
    """The one that worked on it before, when it is over: what it found and made stays on the goal's page."""
    return next((x for x in sorted(pm.listing(store), key=lambda x: -(x["ended_at"] or 0)) if x["goal_id"] == gid and not _open(x)), None) if gid else None


def looked_after(store) -> set:
    """The goals a mission looks after, so Goals doesn't start work on them too."""
    pm.ensure(store)
    return {r["goal_id"] for r in store.db.execute("SELECT goal_id FROM pursuits WHERE goal_id!='' AND state IN ('active','paused')").fetchall()}


def in_hand(store, gid: str = "") -> set:
    """Steps Goals itself had begun when a mission took over: they finish where they are, and the mission
    leaves them alone. (Both once worked on "Pick ten companies" at the same time.)"""
    pm.ensure(store)
    return {r["id"] for r in store.db.execute("SELECT id FROM goal_steps WHERE state='doing' AND kind='work' AND (?='' OR goal_id=?) "
                                              "AND id NOT IN (SELECT goal_step FROM pursuit_steps WHERE goal_step!='')", (gid, gid)).fetchall()}


def goal_of(store, p: dict) -> dict | None:
    return gm.get(store, p["goal_id"]) if p.get("goal_id") else None


# ---- starting one from the goal -----------------------------------------------------------------

def share(rows: list[dict]) -> dict:
    """How much of what is left is Bento's to do: what decides whether to offer it."""
    left = [s for s in rows if s["kind"] in ("step", "work") and s.get("state", "todo") in ("todo", "doing")]
    mine = [s for s in left if s["kind"] == "work"]
    return {"bento": len(mine), "yours": len(left) - len(mine), "worth": bool(mine) and len(mine) * 2 >= len(left)}


def from_goal(cfg: dict, store, g: dict, rows: list[dict] | None = None, now: float | None = None) -> dict:
    """The set-up for a mission on this goal, from the goal as it is kept (or as it is about to be)."""
    now = time.time() if now is None else now
    rows = gm.steps(store, g["id"]) if rows is None and g.get("id") else rows or []
    said = " ".join([g.get("title") or "", g.get("target") or "", *(s["title"] for s in rows if s["kind"] == "work")])
    first = next((s for s in rows if s["kind"] == "work" and s.get("state", "todo") in ("todo", "doing")), None)
    n = g.get("now_n") if g.get("now_n") is not None else g.get("from_n")
    due = g.get("due") or ""
    d = {"title": pm.plain(g.get("title"), 90), "target": pm.whole(g.get("target"), pm.FINISH), "unit": pm.plain(g.get("unit"), 24), "from_n": n,
         "to_n": g.get("to_n"), "due": due if due >= gm.today(now) else "", "why": pm.para(g.get("why"), 600), "hours": {},
         "measure": f"The number kept on the goal{', ' + g['unit'] if g.get('unit') else ''}, and what its agents can read for themselves" if g.get("to_n") is not None else "",
         "risks": [k for k, rx in _RISKS if rx.search(said)] or list(pm.RISKS)[:3], "first": first["title"] if first else "",
         "company": gm._company_name(cfg, g.get("company") or "") or "none", "goal_id": g.get("id") or "", "limits": {}}
    return {**pm.offer(cfg, store, d, now), **share(rows), "goal": g.get("title") or ""}


def start(cfg: dict, store, gid: str, change: dict | None = None, now: float | None = None) -> dict:
    """The person's Start on the goal's page: the same offer they were shown, with what they changed."""
    g = gm.get(store, gid)
    if not g:
        raise pm.PursuitError("that goal is no longer here")
    d = from_goal(cfg, store, g, now=now)
    return pm.create(cfg, store, {**d, "company": d["company"] or "none", **{k: v for k, v in (change or {}).items() if k in ("measure", "limits", "hours", "free")}}, now)


#: The Brief's key for "shall I run a mission on this?", and how long a no is left alone.
ASK_KEY, NO_FOR_S = "goalmission:", 21 * 86400
YES, NO = "Yes, start it", "Not now"


def wants_to_start(cfg: dict, store, g: dict, now: float | None = None, o: dict | None = None) -> dict | None:
    """What starting a mission would be, when Bento should ASK for one: most of what is left is its own, nobody works on it,
    and the person hasn't said no lately. A button at the side was missed: "I don't see any linkages with the mission and
    neither it is asking"."""
    now = time.time() if now is None else now
    if g["state"] != "active" or mission(store, g["id"]) or now - (g.get("mission_no") or 0) < NO_FOR_S or untied(store, g):
        return None
    o = o or from_goal(cfg, store, g, now=now)
    # once asked it stays asked while there is anything of Bento's left: a question that goes away as the steps are done was never answered
    asked = store.db.execute("SELECT 1 FROM brief_items WHERE mission=? AND key=? AND state IN ('open','later')", (gm.MISSION, _ask_key(g))).fetchone()
    return o if o["people"] and (o["bento"] if asked else o["worth"] and o["bento"] > 1) else None


def _ask_key(g: dict) -> str:
    return f"{ASK_KEY}{g['id']}:{int(g.get('mission_no') or 0)}"


def ask_words(o: dict) -> str:
    """What a yes means, the same on the page, in the Brief, in the chat and on a phone."""
    lim, risks = o.get("limit_words") or {}, [x["words"] for x in o.get("risk_words") or []]
    before = (", ".join(risks[:-1]) + " or " + risks[-1]) if len(risks) > 1 else risks[0] if risks else "anything that leaves this computer"
    cap = ", ".join(x for x in (lim.get("looks_day"), lim.get("tokens_day")) if x)
    return ("No mission is running on it, so nobody checks how its steps turn out. A mission works on it every day and decides what is next. "
            f"It asks you before {before}." + (" Money starts on paper." if "money" in (o.get("risks") or []) else "") + (f" {cap[:1].upper() + cap[1:]}." if cap else ""))


def ask_brief(cfg: dict, store, now: float | None = None) -> bool:
    """Ask, once, where the person looks: the Brief (so Home and their phone too) and the goal's own chat. What no longer
    needs asking is taken back. True when something changed."""
    from . import brief as briefmod
    now, did, keep = time.time() if now is None else now, False, set()
    for g in gm.listing(store, "active"):
        o = wants_to_start(cfg, store, g, now)
        if not o:
            continue
        key = _ask_key(g)
        keep.add(key)
        if store.db.execute("SELECT 1 FROM brief_items WHERE mission=? AND key=?", (gm.MISSION, key)).fetchone():
            continue
        briefmod.add(store, gm.MISSION, "", "decide", f"Shall Bento run a mission on “{pm.plain(g['title'], 70)}”?", body=ask_words(o), options=[YES, NO], key=key,
                     space_id=g["space_id"], source={"type": "goal", "ref": "mission", "goal": g["id"], "place": "goals:" + g["id"]})
        store.add_message(gm.chat(store, g["id"]), "assistant", f"Shall I run a mission on this goal? {ask_words(o)}\n\nSay yes here, or answer it at the top of the goal.", {"goal": g["id"], "ask": "mission"})
        did = True
    for r in store.db.execute("SELECT id, key FROM brief_items WHERE mission=? AND key LIKE ? AND state IN ('open','later')", (gm.MISSION, ASK_KEY + "%")).fetchall():
        if r["key"] not in keep:
            store.brief_set(r["id"], state="done")
            did = True
    return did


def not_now(store, gid: str, now: float | None = None) -> None:
    gm.ensure(store)
    store.db.execute("UPDATE goals SET mission_no=? WHERE id=?", (time.time() if now is None else now, gid))
    store.db.commit()


def answered(cfg: dict, store, g: dict, yes: bool) -> dict:
    """The Brief's or a phone's answer: the same Start as on the page."""
    if not yes:
        not_now(store, g["id"])
        return {"goal": gm.get(store, g["id"]), "look": "no"}
    try:
        start(cfg, store, g["id"])
        gm.ledger(store, users.current() or "", "goal.write", g, "started a mission on a goal")
    except pm.PursuitError as e:                                    # said where they look next, and asked no more by itself
        gm.note_change(store, g["id"], f"Bento couldn't start a mission: {e}", "work", "Bento")
        not_now(store, g["id"])
        return {"goal": gm.get(store, g["id"]), "look": "no"}
    return {"goal": gm.get(store, g["id"]), "look": "mission"}


def links(store, gid: str) -> dict[str, dict]:
    """{step of the plan: the mission that does it, or did}, newest first: what makes a plan and its missions one thing."""
    from . import goalmission
    pm.ensure(store)
    out: dict[str, dict] = {}
    for r in store.db.execute("SELECT s.id, s.goal_step FROM pursuit_steps s JOIN pursuits p ON p.id=s.pid WHERE p.goal_id=? AND s.goal_step!='' ORDER BY s.started_at DESC", (gid,)).fetchall():
        if r["goal_step"] not in out:
            s = pm.step(store, r["id"])
            out[r["goal_step"]] = {"id": s["id"], "title": s["title"], "words": goalmission.standing(store, s)["words"]}
    return out


def may_start(store, gid: str) -> None:
    g = gm.get(store, gid)
    if not g:
        raise pm.PursuitError("that goal is no longer here")
    if g["state"] in ("reached", "dropped"):
        raise pm.PursuitError("that goal is over: open it again first")
    if mission(store, gid):
        raise pm.PursuitError("a mission already works on that goal")


def began(store, p: dict, now: float) -> None:
    """Bento took this goal on: Goals starts no more of Bento's steps, and the goal itself stays on."""
    store.db.execute("UPDATE goals SET state='active', look_why='', ended_at=0 WHERE id=?", (p["goal_id"],))
    store.db.commit()
    gm.note_change(store, p["goal_id"], "Bento works on this by itself now. Your own steps still come to you.", "change", "you")


def same(store, title: str, busy: bool = True) -> dict | None:
    """The open goal of this very name; with `busy`, only when Bento works on it already."""
    g = next((g for g in gm.listing(store) if g["title"].lower() == pm.plain(title, 90).lower() and g["state"] in ("active", "paused")), None)
    return g if g and bool(mission(store, g["id"])) == busy else None


#: `pursuits.goal_given`: it was the person's goal, or one made here for what they asked for in other words.
THEIRS, MADE = 1, 2


def give_goal(cfg: dict, store, p: dict, now: float) -> dict | None:
    """The thinking is a goal's, so whatever Bento works towards by itself is one. When the person keeps another goal that may be
    the same thing, its page offers to make them one (`twin`): that is theirs to say."""
    had = same(store, p["title"], busy=False)
    pm._set(store, p["id"], goal_given=THEIRS if had else MADE)
    try:
        g = had or gm.create(cfg, store, p["title"], target=p["target"], due=p["due"], why=p["why"], company=gm._company_name(cfg, p["company"]) if p["company"] else "none", unit=p["unit"],
                              from_n=p["from_n"], to_n=p["to_n"], look="off", conversation_id=p["conversation_id"], who="Bento", now=now, made=True)["goal"]
    except gm.GoalError:
        return None
    road = p.get("road") or []
    pm._set(store, p["id"], goal_id=g["id"])
    if road:
        goalaims.put(store, g["id"], road, now)
    if p["now_n"] is not None and g["now_n"] is None:
        store.db.execute("UPDATE goals SET now_n=? WHERE id=?", (p["now_n"], g["id"]))
        store.db.commit()
    began(store, pm.get(store, p["id"]), now)
    return g


def again(store, p: dict, now: float) -> None:
    """The mission goes on to another finish: its goal is open again, with that finish."""
    g = goal_of(store, p)
    if not g:
        return
    store.db.execute("UPDATE goals SET state='active', ended_at=0, title=?, target=?, due=?, to_n=?, from_n=?, now_n=? WHERE id=?",
                     (p["title"], p["target"], p["due"], p["to_n"], p["from_n"], p["now_n"], g["id"]))
    store.db.commit()
    gm.note_change(store, g["id"], f"On to the next finish: {p['target'] or p['title']}" + (f", by {p['due']}" if p["due"] else "") + ".", "change", "you")


def mend(store, cfg: dict | None = None) -> None:
    """At start: goals an earlier version paused when it handed them over are on again, and a mission that is in
    no goal gets its own once (never when a goal about the same thing is there: tying those is the person's)."""
    for p in pm.listing(store):
        with contextlib.suppress(Exception):
            if _open(p) and not (p["goal_id"] and gm.get(store, p["goal_id"])):
                pm._set(store, p["id"], goal_id="")
                give_goal(cfg or {}, store, pm.get(store, p["id"]), time.time())
            elif p["goal_id"] and p["road"] and not goalaims.listing(store, p["goal_id"], all_=True):      # its stages become smaller goals, once
                goalaims.put(store, p["goal_id"], p["road"])
    with contextlib.suppress(Exception):                             # the longer time a mission has now, for those made before
        store.db.execute("UPDATE flows SET max_seconds=? WHERE max_seconds=1500 AND name IN (SELECT flow FROM pursuits)", (pm.STEP_SECONDS,))
        store.db.commit()
    for p in pm.listing(store, "active"):
        g = goal_of(store, p)
        if g and g["state"] == "paused":
            store.db.execute("UPDATE goals SET state='active' WHERE id=?", (g["id"],))
            store.db.commit()


# ---- one that was already working, not tied to its goal ------------------------------------------

#: Words that tell two things of one kind apart: the Monday class isn't the Thursday class said another way.
APART = [set("monday tuesday wednesday thursday friday saturday sunday".split()), set("january february march april may june july august september october november december".split()),
         set("spring summer autumn winter".split()), set("morning afternoon evening night".split())]


def _alike(a: dict, b: dict) -> int:
    from . import pursuitstudy
    x, y = ({w.rstrip("s") if w.rstrip("s") in d else w for w in re.findall(r"[a-z]+", t["title"].lower()) for d in [set().union(*APART)]} for t in (a, b))
    if any(x & kind and y & kind and not x & y & kind for kind in APART):
        return 0
    return pursuitstudy._near(f"{a['title']} {a['target']}", f"{b['title']} {b['target']}")


def _made(p: dict) -> bool:
    """Its goal was made here for it, so it may still be another way of saying one they already kept."""
    return _open(p) and (p["goal_given"] == MADE or not p["goal_id"])


def untied(store, g: dict) -> dict | None:
    """Something Bento works on that is about the same thing and was started somewhere else."""
    best = max(((_alike(p, g), p) for p in pm.listing(store) if _made(p) and p["goal_id"] != g["id"]), key=lambda x: x[0], default=(0, None))
    return best[1] if best[0] >= 2 else None


def twin(store, p: dict) -> dict | None:
    """The goal the person kept that this one may really be."""
    return goal_for(store, p) if _made(p) else None


def goal_for(store, d: dict) -> dict | None:
    """The kept goal a mission asked for in words is about, when exactly one clearly is."""
    busy = looked_after(store)
    w = {"title": str(d.get("title") or ""), "target": str(d.get("target") or "")}
    rows = [g for g in gm.listing(store) if g["state"] in ("active", "paused") and g["id"] not in busy]
    same = [g for g in rows if g["title"].strip().lower() == w["title"].strip().lower()]
    rank = sorted(((_alike(w, g), g) for g in rows), key=lambda x: -x[0])
    if same:
        return same[0]
    return rank[0][1] if rank and rank[0][0] >= 2 and (len(rank) < 2 or rank[1][0] < rank[0][0]) else None


def tie(cfg: dict, store, pid: str, gid: str, now: float | None = None) -> dict:
    """Make a mission that is already working the one that works on this goal. The goal's finish wins
    where it has one, and the mission's fills what the goal left open."""
    now = time.time() if now is None else now
    p, g = pm.get(store, pid), gm.get(store, gid)
    goalaims.ensure(store)
    if not p or not g:
        raise pm.PursuitError("that mission is no longer here" if not p else "that goal is no longer here")
    may_start(store, gid)
    if not _open(p):
        raise pm.PursuitError("that is over")
    if p["goal_id"] and not _made(p):
        raise pm.PursuitError("it already works on a goal of yours")
    old = p["goal_id"]
    pm._set(store, p["id"], goal_id=gid, goal_given=THEIRS)
    if old:                                                   # the two become one: what was made for it moves over
        store.db.execute("UPDATE goal_aims SET goal_id=? WHERE goal_id=? AND NOT EXISTS (SELECT 1 FROM goal_aims WHERE goal_id=? AND state!='dropped')", (gid, old, gid))
        gm.remove(store, old)
    f = {k: g[k] for k in ("target", "due", "unit", "to_n") if g[k] not in ("", None) and g[k] != p[k]}
    if f:
        with contextlib.suppress(pm.PursuitError):             # a date that has passed stays the goal's to settle
            pm.edit(cfg, store, p["id"], f, now, moved=False)
    p = pm.get(store, p["id"])
    for k in ("target", "due", "unit", "to_n", "now_n", "from_n"):
        if g[k] in ("", None) and p[k] not in ("", None):
            store.db.execute(f"UPDATE goals SET {k}=? WHERE id=?", (p[k], gid))
    said = store.db.execute("SELECT MAX(at) FROM goal_log WHERE goal_id=? AND kind='progress'", (gid,)).fetchone()[0] or 0
    if p["now_n"] is not None and (g["now_n"] is None or (p["now_at"] or 0) >= said):    # one number, and the newest one is it
        numbered(store, p, p["now_n"], p["now_src"])
    elif g["now_n"] is not None:
        pm.measured(store, p, g["now_n"], "your goal", now, "said")
    store.db.commit()
    began(store, p, now)
    pm.note(store, p["id"], "you", f"You made it one with your goal “{g['title']}”: it works from that plan now.", now)
    if p["state"] == "active":
        pm.wake(store, p["id"], "It has your goal's plan now", now)
    return pm.get(store, p["id"])


# ---- the plan: read by the mission, marked by code ------------------------------------------------

def plan_text(store, p: dict) -> str:
    """The goal's plan as the thinking reads it, with who does what."""
    g = goal_of(store, p)
    rows = gm.steps(store, g["id"]) if g else []
    if not rows:
        return ""
    mine = in_hand(store, g["id"])
    old = [s for s in rows if s["state"] in ("done", "skipped", "missed")][-10:]
    keep = {s["id"] for s in old}
    out = []
    for s in rows:
        if s["state"] not in ("todo", "doing") and s["id"] not in keep:
            continue
        who = "already being done, not to pick: what comes of it is told here" if s["id"] in mine else {"work": "YOURS", "checkpoint": "a checkpoint for the person", "question": "asked of the person"}.get(s["kind"], "THE PERSON DOES THIS")
        out.append(f"- #{s['id']} [{s['state']}] {s['title']} ({who}{', ' + s['due'] if s['due'] else ''})" + (f": {pm.plain(s['detail'], 200)}" if s["detail"] else "")
                   + (f"\n  The person said: {pm.plain(s['note'], 300)}" if s["note"] and s["kind"] != "work" else "")
                   + (f"\n  <found>{pm.plain(s['result'], 300)}</found>" if s["result"] else ""))
    return ("THE PLAN KEPT ON THE GOAL. Work from it: the dates say by when, so do any step of yours as soon as what it really needs is done, several at once when they don't need each other, build on what the person did, and never do or "
            "wait on a step of theirs that you don't need:\n" + "\n".join(out[:gm.MAX_STEPS]))


#: What the decision may say about the plan, added to its question only when there is a goal behind it.
ASK_OPTION = ', "plan": "the #id of your step of the plan this does, or \\"\\"", "finishes": true when that step of the plan is done after this'
ASK_PLAN = (',\n "plan_change": null, or {"add": [{"title": "", "by": "you" for the person or "bento", "due": "YYYY-MM-DD or \\"\\"", "detail": "one line on how"}], '
            '"drop": [{"id": "#id of a step of YOURS", "why": ""}]} only when what came back shows the plan is missing a step or one of yours is no use now')


def read_change(raw) -> dict | None:
    d = raw if isinstance(raw, dict) else {}
    add = [{"title": pm.plain(x.get("title"), 140), "by": "" if str(x.get("by") or "").strip().lower() in ("you", "person", "the person") else "bento",
            "due": pm._day(x.get("due")), "detail": pm.plain(x.get("detail"), 300)}
           for x in (d.get("add") if isinstance(d.get("add"), list) else [])[:CHANGES] if isinstance(x, dict) and pm.plain(x.get("title"), 140)]
    drop = [{"id": str(x.get("id") or "").strip().strip("#"), "why": pm.plain(x.get("why"), 200)}
            for x in (d.get("drop") if isinstance(d.get("drop"), list) else [])[:CHANGES] if isinstance(x, dict) and x.get("id")]
    return {"add": add, "drop": drop} if add or drop else None


def change_plan(cfg: dict, store, p: dict, ch: dict | None) -> None:
    """The plan ahead moves with what was learned. Only Bento's own steps can be dropped, and none being done."""
    if not ch or not goal_of(store, p):
        return
    rows = {s["id"]: s for s in gm.steps(store, p["goal_id"])}
    for x in ch["drop"]:
        s = rows.get(x["id"])
        if s and s["kind"] == "work" and s["state"] == "todo":
            gm.set_step(store, s["id"], "skip", note=x["why"], who="Bento")
    open_ = {s["title"].lower() for s in rows.values() if s["state"] in ("todo", "doing")}
    add = [{"title": x["title"], "detail": x["detail"], "due": x["due"], "kind": "work" if x["by"] else "step", **({"by": "lead"} if x["by"] else {})}
           for x in ch["add"] if x["title"].lower() not in open_]
    if add:
        with contextlib.suppress(gm.GoalError):
            gm.add_steps(cfg, store, p["goal_id"], add, who="Bento")


def step_of(store, p: dict, ref) -> str:
    """The id of the plan's step an option names, only when it is Bento's and still to do."""
    ref = str(ref or "").strip().strip("#")
    if not ref or not p.get("goal_id"):
        return ""
    return next((s["id"] for s in gm.steps(store, p["goal_id"]) if s["id"] == ref and s["kind"] == "work" and s["state"] in ("todo", "doing")
                 and ref not in in_hand(store, p["goal_id"])), "")


def settle(store, sid: str) -> None:
    """Mark the plan's step from the mission's own: being done, done with what came of it, or to do again.
    Done takes all three: it was meant to finish that step, what it had to send went out, and the work says it
    is finished (or, when it doesn't say, the judging does)."""
    s = pm.step(store, sid)
    if not s or not s.get("goal_step"):
        return
    r = store.db.execute("SELECT state FROM goal_steps WHERE id=?", (s["goal_step"],)).fetchone()
    if not r or r["state"] in ("skipped", "missed"):
        return
    ended = s["state"] in ("judging", "judged")
    if ended and s["goal_ends"] and s["whole"] > 0 and not pm.held_back(store, sid):
        if r["state"] != "done":
            gm.set_step(store, s["goal_step"], "done", result=pm.para(s["result"], 4000), who="Bento")
    elif r["state"] != "done":
        to = "todo" if s["state"] in ("failed", "cut", "skipped") or (ended and s["whole"] < 0) else "doing"
        if to != r["state"]:
            store.db.execute("UPDATE goal_steps SET state=? WHERE id=?", (to, s["goal_step"]))
            store.db.commit()


# ---- the finish, the number and the state: one of each --------------------------------------------

def heard(store, gid: str, words: str, now: float | None = None) -> None:
    """Something the person did on the goal: the mission hears it now, not at its next look."""
    p = mission(store, gid)
    if not p:
        return
    now = time.time() if now is None else now
    pm.note(store, p["id"], "you", f"On the goal: {words}", now)
    if p["state"] == "active":
        pm.wake(store, p["id"], "You did something on the goal", now)
        pm.soon()


def finished(store, gid: str, title: str) -> None:
    """A step Goals had in hand when the mission began is done: its result is on the plan, so look now."""
    p, now = mission(store, gid), time.time()
    if p and p["state"] == "active":
        pm.note(store, p["id"], "result", f"Done on the goal: {title}.", now)
        pm.wake(store, p["id"], "A step that was already being done came back", now)


def goal_changed(cfg: dict, store, old: dict, new: dict, now: float | None = None) -> None:
    p = mission(store, new["id"])
    if not p:
        return
    now = time.time() if now is None else now
    f = {k: pm.plain(new[k], n) for k, n in SHARED.items() if new[k] != old[k] and pm.plain(new[k], n) != p[k]}
    if new["to_n"] != old["to_n"] and new["to_n"] != p["to_n"]:
        f["to_n"] = new["to_n"]
    if f:
        with contextlib.suppress(pm.PursuitError):
            pm.edit(cfg, store, p["id"], f, now)
    if new["now_n"] is not None and new["now_n"] != old["now_n"] and new["now_n"] != p["now_n"]:
        pm.measured(store, p, new["now_n"], "you", now, "said")
        heard(store, new["id"], f"the number is {pm.num_words(new['now_n'])} now.", now)
    if new["state"] != old["state"]:
        to = {"paused": "paused", "reached": "reached", "dropped": "ended"}.get(new["state"]) or ("active" if p["state"] == "paused" else "")
        if to and to != p["state"]:
            pm.set_state(store, p["id"], to, "You said so." if to == "reached" else "You let the goal go." if to == "ended" else "", now)
    pm.soon()


def mission_changed(store, old: dict, new: dict) -> None:
    g = goal_of(store, new)
    if not g:
        return
    f = {k: new[k] for k, n in SHARED.items() if new[k] != old[k] and new[k] != pm.plain(g[k], n)}
    if new["to_n"] != old["to_n"] and new["to_n"] != g["to_n"]:
        f["to_n"] = "" if new["to_n"] is None else new["to_n"]
    if new["state"] == "reached" and old["state"] != "reached" and g["state"] in ("active", "paused"):
        f["state"] = "reached"
    if f:
        with contextlib.suppress(gm.GoalError):
            gm.edit({}, store, g["id"], f)
    if new["state"] == "ended" and old["state"] != "ended" and g["state"] in ("active", "paused"):
        gm.note_change(store, g["id"], f"The mission on it is over. {new['end_why']} Bento goes back to looking at the plan with you.".replace("  ", " "), "change", "Bento")


def numbered(store, p: dict, n: float, source: str) -> None:
    """The mission read the goal's number somewhere: it is the same number here."""
    g = goal_of(store, p)
    if not g or g["now_n"] == n:
        return
    store.db.execute("UPDATE goals SET now_n=?, from_n=COALESCE(from_n, ?) WHERE id=?", (n, n, g["id"]))
    store.db.commit()
    gm.note_change(store, g["id"], f"Now {gm.progress_words(gm.get(store, g['id'])) or pm.num_words(n)} ({pm.plain(source, 80)}).", "progress", "Bento")


# ---- what a goal's page says about it --------------------------------------------------------------

def view(cfg: dict, store, g: dict, rows: list[dict], now: float | None = None) -> dict:
    """{mission, offer, untied}: the one at work, or what starting one would be."""
    now = time.time() if now is None else now
    p = mission(store, g["id"])
    if p:
        return {"mission": {**pm.view(store, p, cfg, now, full=True), "log": [], "goal": None}, "offer": None, "untied": None}
    over = last(store, g["id"])
    past = {**pm.view(store, over, cfg, now, full=True), "log": [], "goal": None} if over else None      # what it thought and learned stays readable
    if g["state"] != "active":
        return {"mission": None, "offer": None, "untied": None, "past": past}
    u = untied(store, g)
    o = from_goal(cfg, store, g, rows, now)
    ask = wants_to_start(cfg, store, g, now, o)
    return {"mission": None, "offer": o if o["people"] else None, "ask": ask_words(ask) if ask else "", "untied": {"id": u["id"], "title": u["title"]} if u else None, "past": past}


def brief(store, g: dict, now: float | None = None) -> dict | None:
    """One line for the list: that a mission works on it, what it is doing now, where what the person last asked of
    it is, and whether it waits for them."""
    from . import pursuitasked, pursuitmind
    p = mission(store, g["id"])
    if not p:
        return None
    now, live = time.time() if now is None else now, pm.live_of(p)
    st = pm.standing(p, pm.points(store, p["id"]), now)
    return {"status": pursuitmind.status(store, p, now, live), "asked": pursuitasked.last(store, p, now, live), "id": p["id"], "state": p["state"], "say": pm.say_words(store, p, st), "pace": st["state"],
            "waiting": len(pm.asks(store, p["id"]) + pm.asks(store, p["id"], "unsure"))}


def pace(st: dict, b: dict | None) -> dict:
    """One reading of how it goes. The mission's is the number against the date, so it wins over "a step
    was done": the page said On track above "Out of reach at this pace". A missed date or checkpoint stays."""
    said = (b or {}).get("pace") or ""
    if st["state"] not in ("new", "on") or said not in ("ahead", "on track", "a little behind", "behind", "out of reach at this pace"):
        return st
    low = said in ("behind", "out of reach at this pace")
    return {**st, "state": "slipping" if low else "on", "tone": "warn" if low else "" if said == "a little behind" else "ok", "words": said[:1].upper() + said[1:]}


def words(v: dict) -> list[str]:
    """The same in words, for the lead, the terminal and the goal's own text."""
    m = v.get("mission")
    if m:
        return ["  Bento works on it by itself" + (" (paused)" if m["state"] == "paused" else "") + f": {m['say']}",
                *([f"    Now: {m['doing']['title']}" + (f"  {m['doing']['sub']}" if m["doing"].get("sub") else "")] if m.get("doing") else []),
                *([f"    Next: {m['next']['title']}"] if m.get("next") else []),
                *[f"    Mission #{x['id']}: {x['title']} ({x['standing']['words'].lower()})" for x in m.get("missions") or []],
                *[f"    Waiting for them [{a['id']}]: {a['title']}" for a in m["waiting"][:4]]]
    if v.get("untied"):
        return [f"  A mission about the same thing isn't tied to it: {v['untied']['title']}"]
    return []
