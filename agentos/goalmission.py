"""The missions of a goal: one order each, done and handed back (goals think, missions do).

The user's words: "the brain would sit on the goal and mission would just be executor". So a mission here has no plan and no
opinion. It is a row of `pursuit_steps` read as what it is: the order it was given, who has it, what it did, what waits for a yes,
what it handed back and what the goal made of that. pursuitrun.py sends them out, `pursuit.judge` weighs them.

A mission of the person's own (an ordinary flow, a market summary every morning) can **join** a goal: the goal hears what each run
brings back, and can say what it needs from it (`note`), which goes in front of the mission's task at its next run. The goal never
rewrites it and never switches it off. What a change of the goal does to any of them is `realign`.

Nothing here grants, spends or sends. Free of HTTP and asyncio, like pursuit.py.
"""
from __future__ import annotations

import contextlib
import time

from . import goalaims, goals as gm, pursuit as pm

_DDL = """
CREATE TABLE IF NOT EXISTS goal_joins (
    flow TEXT PRIMARY KEY, goal_id TEXT, note TEXT DEFAULT '', at REAL, last_at REAL DEFAULT 0, last TEXT DEFAULT ''
);
"""
_READY: set = set()
#: How long a mission that was handed back stays in the lists.
SHOWN_S = 3 * 86400
TRACK = ("Order", "Working", "You check", "Handed back")
OFF = "OFF COURSE:"
SAY_OFF = (f"You carry out this order and nothing else: where the goal goes next is decided there, not here. If what you find shows the order itself is wrong or no use now, finish what still makes sense "
           f"and add a line starting {OFF} saying what is off and what you saw. ")


def ensure(store) -> None:
    key = (id(store.db), getattr(store, "path", ""))
    if key not in _READY:
        store.db.executescript(_DDL)
        _READY.add(key)


# ---- one of them ---------------------------------------------------------------------------------

def off_course(text: str) -> str:
    """What it says is wrong with its order, or ''."""
    for x in str(text or "").split("\n"):
        x = x.strip(" *_#>-`")
        if x.upper().startswith(OFF):
            return pm.plain(x[len(OFF):], 300)
    return ""


def standing(store, s: dict, cards: dict | None = None) -> dict:
    """{state, words, tone, at}: where it is, in the words every list uses. `at` is its place in TRACK."""
    held, st = pm.held_back(store, s["id"]), s["state"]
    if st == "planned":
        ask = any(a["step_id"] == s["id"] for a in pm.asks(store, s["pid"]))
        return {"state": "yes", "words": "Waiting for your go-ahead", "tone": "warn", "at": 0} if ask else {"state": "next", "words": "Goes out next", "tone": "", "at": 0}
    if (cards or {}).get(s["id"]) or st == "waiting" or held:
        return {"state": "yes", "words": "Waiting for your yes", "tone": "warn", "at": 2}
    if st == "doing":
        return {"state": "working", "words": "Working", "tone": "ok", "at": 1}
    if st == "judging":
        later = s["judge_at"] > (s["ended_at"] or 0) + 120
        return {"state": "back", "words": "Handed back" if s["whole"] >= 0 else "Not finished", "tone": "" if s["whole"] >= 0 else "warn", "at": 3, "later": later}
    if st == "failed" and pm.fail_words(s["result"])[1]:               # cut short with work in hand isn't the same as nothing
        return {"state": "failed", "words": "Not finished", "tone": "warn", "at": 3}
    return {"judged": {"state": "done", "words": "Not finished" if s["whole"] < 0 else "Done", "tone": "warn" if s["whole"] < 0 else "ok", "at": 3},
            "failed": {"state": "failed", "words": "Didn't work", "tone": "err", "at": 3}, "cut": {"state": "cut", "words": "Cut off", "tone": "warn", "at": 1},
            "skipped": {"state": "stopped", "words": "Stopped", "tone": "", "at": 1}}[st]


def _track(at: int, state: str) -> list[dict]:
    end = state in ("done", "back")
    return [{"label": x, "state": "done" if i < at or end else "now" if i == at else ""} for i, x in enumerate(TRACK)]


def line(store, p: dict, s: dict, now: float, st: dict) -> str:
    """The one line under its name: what is being done, what waits, or what came of it."""
    if st["state"] == "working":
        from . import pursuitmind
        r = next((x for x in pursuitmind.rows_of(store, s, now, 6)[::-1] if x["what"]), None)
        return pm.plain(r["what"] + (f": {r['detail']}" if r["detail"] else ""), 120) if r else "It has just gone out."
    if st["state"] == "yes":
        a = next((a for a in pm.asks(store, p["id"]) + pm.asks(store, p["id"], "unsure") if a["step_id"] == s["id"]), None)
        over = a and a["body"].startswith("You allowed steps like this")                 # why a kind they allowed asks after all: said where the yes is
        return (pm.plain(a["title"], 140) + (". " + pm.plain(a["body"], 160) if over else "")) if a and (over or a["title"] != s["title"]) else "Ready, and it needs your yes."
    if st["state"] == "next":
        return pm.plain(s["why"], 140)
    did = pm._did(s, now)
    return pm.plain(did["sub"], 200)


def _who(store, s: dict, now: float) -> str:
    """Who has it: the last of the company seen on its run. Read from the run's own events, never from the order."""
    from . import pursuitmind
    with contextlib.suppress(Exception):
        return next((x["who"] for x in pursuitmind.rows_of(store, s, now, 12)[::-1] if x["who"] and x["who"] != "Bento"), "")
    return ""


def goal_stands(p: dict) -> dict:
    """How far the goal itself is, for a mission's page and a list's heading: its number in words and as a share."""
    lo, hi, n = p.get("from_n") or 0, p.get("to_n"), p.get("now_n")
    n = lo if n is None else n
    frac = None if hi is None or hi == lo else max(0.0, min(1.0, (n - lo) / (hi - lo)))
    return {"words": gm.progress_words(p), "frac": frac}


def brief(store, p: dict, s: dict, now: float, cards: dict | None = None) -> dict:
    st, a = standing(store, s, cards), goalaims.get(store, s["aim_id"]) if s["aim_id"] else None
    v = s["verdict"] or {}
    return {"id": s["id"], "pid": p["id"], "title": s["title"], "goal": {"id": p["goal_id"], "title": p["title"]}, "aim": {"id": a["id"], "title": a["title"]} if a else None, "standing": {k: st[k] for k in ("state", "words", "tone")},
            "line": line(store, p, s, now, st), "at": s["ended_at"] or s["started_at"], "since": s["started_at"], "ago": pm.ago_words(s["ended_at"] or s["started_at"], now), "changed": s["changed"], "why": pm.plain(s["why"], 220),
            "who": _who(store, s, now) if st["state"] in ("working", "yes") else "",
            # what the goal made of what came back: the half of the loop a list never showed
            "made": pm.plain(v.get("words") or "", 200) if s["state"] == "judged" else "",
            "asks": [a["id"] for a in pm.asks(store, p["id"]) if a["step_id"] == s["id"]]}


def listing(store, p: dict, now: float, cards: dict | None = None, recent: float | None = SHOWN_S) -> list[dict]:
    """A goal's missions: those that wait for the person first, then those at work, then the ones just handed back.
    `recent=None` is every one it has kept, for the way there, where an old smaller goal still says what was sent for it."""
    held = {a["step_id"] for a in pm.asks(store, p["id"]) + pm.asks(store, p["id"], "unsure") if a["step_id"]}       # one that waits for a yes is there however long it has waited
    rows = [s for s in pm.steps(store, p["id"], 40) if recent is None or s["state"] in (*pm.WORKING, "planned") or s["id"] in held or now - (s["ended_at"] or s["started_at"]) < recent]
    out = [brief(store, p, s, now, cards) for s in rows]
    rank = {"yes": 0, "working": 1, "next": 2}
    return sorted(out, key=lambda x: (rank.get(x["standing"]["state"], 3), -x["at"]))


def thread(store, p: dict, s: dict, now: float, cards: dict | None = None) -> dict:
    """Where one mission sits, both ways: the goal and how far it is, the smaller goal and which of them it is, the other missions
    out for the same goal, and what the goal sent once this one was back. Every part is a record; nothing here is a model's."""
    aims = [a for a in goalaims.listing(store, p["goal_id"]) if a["state"] != "dropped"] if p["goal_id"] else []
    at = next((i for i, a in enumerate(aims) if a["id"] == s["aim_id"]), -1)
    rest = [x for x in pm.steps(store, p["id"], 40) if x["id"] != s["id"]]
    # still open is read as every list reads it: one whose work is done and whose yes is waited for is out too
    beside = [b for b in listing(store, p, now, cards) if b["id"] != s["id"] and b["standing"]["state"] in ("yes", "working", "next")][:4]
    then = sorted((x for x in rest if s["ended_at"] and x["n"] > s["n"] and (x["started_at"] or 0) >= s["ended_at"]), key=lambda x: x["n"])[:2] if s["state"] not in (*pm.WORKING, "planned") else []
    return {"goal": goal_stands(p), "aim": {"at": at + 1, "of": len(aims), "state": aims[at]["state"],
                                            "frac": (max(0.0, min(1.0, aims[at]["n"] / aims[at]["to_n"])) if aims[at]["to_n"] and aims[at]["n"] is not None else None)} if at >= 0 else None,
            "beside": beside, "then": [brief(store, p, x, now, cards) for x in then]}


def every(store, now: float, cards: dict | None = None) -> list[dict]:
    """Of every goal: at work or waiting, and what came back in the last day."""
    out = []
    for p in pm.listing(store):
        if p["state"] in pm.OPEN_STATES:
            out += listing(store, p, now, cards, 86400)
    rank = {"yes": 0, "working": 1, "next": 2}
    return sorted(out, key=lambda x: (rank.get(x["standing"]["state"], 3), -x["at"]))


def view(cfg: dict, store, sid: str, now: float | None = None, cards: list[dict] | None = None) -> dict | None:
    """Its page: what it is for, its order, what it does, what it handed back and what the goal made of it."""
    now = time.time() if now is None else now
    s = pm.step(store, sid)
    p = pm.get(store, s["pid"]) if s else None
    if not p:
        return None
    from . import pursuitmind, pursuitfree
    mine = {c["step"]: c for c in cards or [] if c.get("step")}
    b, st, e = brief(store, p, s, now, mine), standing(store, s, mine), s["expect"]
    rows = pursuitmind.rows_of(store, s, now, 150)
    a, v = goalaims.get(store, s["aim_id"]) if s["aim_id"] else None, s["verdict"]
    fl, lim = store.get_flow(p["flow"]) or {}, p["limits"]
    may = [w for w in pm.grant_words(p, fl.get("roster") or [])][:5] if fl else []
    whole, missing, said = pm.said_whole(s["result"])
    th = thread(store, p, s, now, mine)
    return {**b, "n": s["n"], "track": _track(st["at"], st["state"]), "aim": {"id": a["id"], "title": a["title"], "words": goalaims.words(a), "done_when": a["done_when"], **(th["aim"] or {})} if a else None,
            "goal": {**b["goal"], "target": p["target"], "due": p["due"], "tied": bool(p["goal_id"]), "progress": th["goal"]["words"], "frac": th["goal"]["frac"], "state": p["state"]},
            "beside": th["beside"], "then": th["then"],
            "who": next((x["who"] for x in rows[::-1] if x["who"] != "Bento"), ""), "order": {"what": pm.para(s["brief"], 2500), "why": s["why"], "expect": pm.expect_words(e), "changed": s["changed"]},
            "may": may, "asks_words": [pm.RISKS[r] for r in p["risks"]], "limits": [pm.limit_words("sends_day", lim["sends_day"])], "free": bool(pursuitfree.rows(store, p["flow"])),
            "rows": rows, "waiting": [pm.ask_view(p, x, now, store) for x in pm.asks(store, p["id"]) + pm.asks(store, p["id"], "unsure") if x["step_id"] == s["id"]], "card": (mine.get(s["id"]) or {}).get("id") or "",
            "result": pm.para(said, 8000) if s["state"] not in pm.WORKING else "", "missing": missing, "off": s["off"], "file": pm.file_of(cfg, s["file"]),
            "made_of_it": {"words": v.get("words") or "", "hit": v.get("hit") or "", "fair": v.get("fair") or "", "brought": a["came"] if a and s["state"] == "judged" else ""} if v else None, "at_now": now, "open": s["state"] in (*pm.WORKING, "planned")}


def text(v: dict) -> str:
    """The same in words, for the terminal, a phone and the lead."""
    g = v["goal"]
    far, a = f" ({g['progress']})" if g.get("progress") else "", v["aim"]
    out = [v["title"], f"{v['standing']['words'].upper()}. {v['line']}",
           f"Goal: {g['title']}{far}",
           (f"Smaller goal {a['at']} of {a['of']}: {a['title']}" if a.get("at") else f"Smaller goal: {a['title']}") + (f" ({a['words']})" if a.get("words") else "") if a else "",
           f"This mission: {v['title']}" + (f", {v['who']} is on it" if v.get("who") and v.get("open") else ""),
           f"Its order: {v['order']['what']}", f"Done when: {v['order']['expect']}" if v["order"]["expect"] else "", f"Changed since: {v['order']['changed']}" if v["order"]["changed"] else ""]
    out += [f"WAITING FOR YOU [{a['id']}] {a['title']}" for a in v["waiting"]]
    out += [f"  {'>' if x['going'] else '-' if x['ok'] else 'x'} {x['who']}: {x['what']}" + (f", {x['detail']}" if x["detail"] else "") + (f" -> {x['came']}" if x["came"] else "") for x in v["rows"][-10:]]
    if v["off"]:
        out.append(f"It says something is off: {v['off']}")
    if v["result"]:
        out += ["What it handed back:", pm.para(v["result"], 1500)]
    if v["made_of_it"]:
        out.append(f"What the goal made of it: {v['made_of_it']['words']}")
    if v.get("then"):
        out.append("Then the goal sent: " + "; ".join(f"{x['title']} [{x['standing']['words']}]" for x in v["then"]))
    if v.get("beside"):
        out.append("Also out for this goal: " + "; ".join(f"{x['title']} [{x['standing']['words']}]" for x in v["beside"]))
    return "\n".join(x for x in out if x)


def find(store, ref: str) -> dict | None:
    """A goal's mission by its id, or by its name when exactly one at work or the newest has it."""
    ref = str(ref or "").strip().strip("#")
    s = pm.step(store, ref) if ref else None
    if s or not ref:
        return s
    r = store.db.execute("SELECT id FROM pursuit_steps WHERE lower(title)=? ORDER BY started_at DESC, n DESC LIMIT 1", (ref.lower(),)).fetchone()
    return pm.step(store, r["id"]) if r else None


def tell(store, sid: str, words: str, now: float) -> dict:
    """The person says something about one mission: the goal hears it, because where it goes is decided there."""
    s = pm.step(store, sid)
    t = pm.para(words, 600)
    if not s or not t:
        raise pm.PursuitError("say what is off" if s else "that mission is no longer here")
    return pm.say(store, s["pid"], f"About the mission “{s['title']}”: {t}", now)


def stop(store, sid: str, now: float) -> dict:
    """The person stops one. The others go on, and the goal decides again with that in mind."""
    s = pm.step(store, sid)
    if not s or s["state"] not in (*pm.WORKING, "planned"):
        raise pm.PursuitError("it isn't at work any more")
    pm.stop_step(store, s["pid"], "You stopped it.", now, drop=True, sid=sid)
    pm.note(store, s["pid"], "you", f"You stopped: {s['title']}.", now, sid)
    p = pm.get(store, s["pid"])
    from . import pursuitsteer as steer
    pm._set(store, p["id"], skips=[*[x for x in p["skips"] if x.lower() != s["title"].lower()], pm.plain(s["title"], 100)][-steer.MAX_SKIPS:])
    if p["state"] == "active":
        pm.wake(store, p["id"], "You stopped a mission", now)
    return pm.get(store, p["id"])


# ---- a mission of the person's own that feeds a goal -----------------------------------------------

def joins(store, gid: str = "") -> list[dict]:
    ensure(store)
    return [dict(r) for r in store.db.execute("SELECT * FROM goal_joins" + (" WHERE goal_id=?" if gid else "") + " ORDER BY at", (gid,) if gid else ()).fetchall()]


def joined(store, flow: str) -> dict | None:
    ensure(store)
    r = store.db.execute("SELECT * FROM goal_joins WHERE flow=?", (flow,)).fetchone()
    return dict(r) if r else None


def join(store, flow: str, gid: str, now: float | None = None) -> dict:
    now = time.time() if now is None else now
    ensure(store)
    g, f = gm.get(store, gid), store.get_flow(flow)
    if not g or not f:
        raise pm.PursuitError("that goal is no longer here" if not g else "that mission is no longer here")
    if pm.by_flow(store, flow) or flow.endswith("-desk"):
        raise pm.PursuitError("only a mission of your own can join a goal")
    store.db.execute("INSERT OR REPLACE INTO goal_joins (flow, goal_id, at) VALUES (?,?,?)", (flow, g["id"], now))
    store.db.commit()
    gm.note_change(store, g["id"], f"“{title(f)}” feeds this goal now.", "change", "you")
    from . import goalwork
    goalwork.heard(store, g["id"], f"the mission “{title(f)}” feeds it from now on. What each run brings back is told here.", now)
    return joined(store, flow)


def leave(store, flow: str, why: str = "", who: str = "you") -> bool:
    j = joined(store, flow)
    if not j:
        return False
    store.db.execute("DELETE FROM goal_joins WHERE flow=?", (flow,))
    store.db.commit()
    if gm.get(store, j["goal_id"]):
        gm.note_change(store, j["goal_id"], f"“{title(store.get_flow(flow) or {'name': flow})}” no longer feeds this goal." + (f" {why}" if why else ""), "change", who)
    return True


def title(f: dict) -> str:
    from .goalnews import flow_title
    with contextlib.suppress(Exception):
        return flow_title(f)
    return str(f.get("description") or f.get("name") or "").split(". ")[0][:90]


def handed(store, flow: str, ok: bool, output: str, now: float | None = None) -> str:
    """A joined mission's run is over: its goal hears what it brought. The goal's id, or ''."""
    j = joined(store, flow)
    if not j or not gm.get(store, j["goal_id"]):
        return ""
    now = time.time() if now is None else now
    said = pm.para(output, 2000) if ok else "It didn't work: " + pm.plain(output, 300)
    store.db.execute("UPDATE goal_joins SET last=?, last_at=? WHERE flow=?", (said, now, flow))
    store.db.commit()
    from . import goalwork
    p, name = goalwork.mission(store, j["goal_id"]), title(store.get_flow(flow) or {"name": flow})
    if p:
        pm.note(store, p["id"], "result", f"“{name}” {'brought' if ok else 'failed'}: {pm.plain(said, 300)}", now)
        pm._set(store, p["id"], tainted=1)                        # its words may be a page's: every mission after this is told so
        if p["state"] == "active":
            pm.wake(store, p["id"], f"“{pm.plain(name, 80)}” came back", now)
            pm.soon()
    return j["goal_id"]


def heading(store, flow: str) -> str:
    """What goes in front of a joined mission's task at its next run."""
    j = joined(store, flow)
    g = gm.get(store, j["goal_id"]) if j else None
    if not g or g["state"] not in ("active", "paused"):
        return ""
    return (f"What you hand back also feeds this goal: {g['title']}" + (f" (reached when: {g['target']})" if g["target"] else "") + "."
            + (f" What the goal needs from this run: {j['note']}" if j["note"] else "") + " Say in one line at the end what in it matters for that goal, or that nothing does.\n\n")


def joined_view(store, gid: str, now: float) -> list[dict]:
    out = []
    for j in joins(store, gid):
        f = store.get_flow(j["flow"])
        if f:
            out.append({"flow": j["flow"], "title": title(f), "on": bool(f.get("enabled")), "note": j["note"], "last": pm.plain(j["last"], 240), "ago": pm.ago_words(j["last_at"], now) if j["last_at"] else ""})
    return out


def joined_text(store, gid: str, now: float) -> str:
    rows = joined_view(store, gid, now) if gid else []
    return "" if not rows else ("MISSIONS OF THE PERSON'S OWN THAT FEED THIS GOAL (they run on their own time; you can't start or stop them):\n"
                                + "\n".join(f"- @{r['flow']} {r['title']}" + (f". Last ({r['ago']}): <found>{r['last']}</found>" if r["last"] else ". It hasn't run since it joined.") for r in rows))


def forget(store, gid: str) -> None:
    ensure(store)
    store.db.execute("DELETE FROM goal_joins WHERE goal_id=?", (gid,))
    store.db.commit()


# ---- the goal changed: what happens to each mission --------------------------------------------------

DO = {"carry": "Carries on", "change": "Changes", "stop": "Stops", "new": "New"}
ASK = """,
 "missions": [{"id": "the id of each mission above, #… or @…", "do": "carry" when it still makes sense as it is, "change" when it should do its work differently, "stop" when it is no use now, "how": "what changes, or why it stops, in one plain sentence"}],
 "new": [{"title": "a mission to send out for the new way, in a few words", "brief": "what it should do and hand back, in full", "done_when": "what shows it is done"}],
 """


def ready(store, p: dict) -> list[dict]:
    """Missions whose work is over and whose result still waits for the person's yes. Nothing of them has gone out yet."""
    held = {}
    for r in store.db.execute("SELECT step_id, state, title FROM pursuit_asks WHERE pid=? AND kind='action' AND step_id!='' AND state IN ('waiting','approved','started','unsure')", (p["id"],)).fetchall():
        held.setdefault(r["step_id"], []).append(r)
    return [{**s, "ask": held[s["id"]][0]["title"]} for s in pm.steps(store, p["id"], 40)[::-1] if s["state"] == "judging" and s["id"] in held and all(r["state"] == "waiting" for r in held[s["id"]])]


def out(store, p: dict) -> list[dict]:
    """Every mission of the goal a change could still reach."""
    return pm.at_work(store, p["id"], planned=True) + ready(store, p)


def out_text(store, p: dict, now: float) -> str:
    say = lambda s: "being done" if s["state"] in pm.WORKING else "ready, waiting for their yes" if s["state"] == "judging" else "about to go out"      # noqa: E731
    rows = out(store, p)
    return "" if not rows else "MISSIONS OUT NOW:\n" + "\n".join(f"- #{s['id']} {s['title']} [{say(s)}]: {pm.plain(s['brief'], 240)}" + (f" Ready to go: {s['ask']}." if s.get("ask") else "") for s in rows)


def read(d: dict) -> dict:
    """What the thinking wants of each mission, field by field."""
    rows = [{"id": str(x.get("id") or "").strip().lstrip("#@")[:80], "do": str(x.get("do") or "").strip().lower(), "how": pm.plain(x.get("how"), 240)}
            for x in (d.get("missions") if isinstance(d.get("missions"), list) else [])[:12] if isinstance(x, dict)]
    new = [{"title": pm.plain(x.get("title"), 100), "brief": pm.para(x.get("brief"), 2500), "done_when": pm.plain(x.get("done_when"), 200)}
           for x in (d.get("new") if isinstance(d.get("new"), list) else [])[:pm.OUT_AT_ONCE] if isinstance(x, dict) and pm.plain(x.get("title"), 100)]
    return {"missions": [r for r in rows if r["id"] and r["do"] in DO], "new": new}


def realign(store, p: dict, t: dict) -> list[dict]:
    """Every mission of the goal with what happens to it. Worked out here: one the thinking left out carries on, and one that isn't
    this goal's isn't touched."""
    want = {r["id"]: r for r in t.get("missions") or []}
    rows, waits = [], {a["step_id"] for a in pm.asks(store, p["id"]) if a["kind"] == "action"}
    for s in out(store, p):
        w = want.get(s["id"]) or {"do": "carry", "how": ""}
        do = w["do"] if w["do"] != "new" else "carry"
        rows.append({"id": s["id"], "kind": "goal", "title": s["title"], "do": do, "how": w["how"], "going": s["state"] in pm.WORKING,
                     "note": {"change": "What was ready is taken back, and comes to you again with that.", "stop": "What was ready to go is dropped."}.get(do, "") if s["id"] in waits else ""})
    for j in joined_view(store, p["goal_id"], time.time()):
        w = want.get(j["flow"]) or {"do": "carry", "how": ""}
        rows.append({"id": j["flow"], "kind": "own", "title": j["title"], "do": w["do"] if w["do"] != "new" else "carry", "how": w["how"], "going": False})
    return rows + [{"id": "", "kind": "goal", "title": x["title"], "do": "new", "how": x["done_when"] and f"Done when: {pm.inside(x['done_when'])}." or pm.plain(x["brief"], 200), "brief": x["brief"], "done_when": x["done_when"], "going": False}
                  for x in t.get("new") or []]


def light(rows: list[dict]) -> bool:
    """Nothing that is going on stops or changes, so nothing is lost by just doing it."""
    return not any(r["do"] in ("stop", "change") for r in rows)


def apply(store, p: dict, rows: list[dict], now: float) -> list[str]:
    """After the yes. Returns what was done, a line each."""
    said, room = [], pm.OUT_AT_ONCE - len(pm.at_work(store, p["id"], planned=True)) + sum(r["do"] == "stop" and r["kind"] == "goal" for r in rows)
    for r in rows:
        if r["kind"] == "own":
            if r["do"] == "stop":
                leave(store, r["id"], r["how"], "Bento")
                said.append(f"{r['title']} no longer feeds it, and carries on by itself")
            elif r["do"] == "change":
                store.db.execute("UPDATE goal_joins SET note=? WHERE flow=? AND goal_id=?", (r["how"], r["id"], p["goal_id"]))
                store.db.commit()
                said.append(f"{r['title']} hears this at its next run: {r['how']}")
            continue
        s = pm.step(store, r["id"]) if r["id"] else None
        over = bool(s) and s["pid"] == p["id"] and any(x["id"] == s["id"] for x in ready(store, p))       # its work is done, and nothing of it has gone out
        if r["do"] == "new" and room > 0:
            room -= 1
            pm.order(store, p, r["title"], r.get("brief") or r["title"], "It is part of the way you agreed to.", r.get("done_when") or "", now=now, by="bento")
            said.append(f"New: {r['title']}")
        elif not s or s["pid"] != p["id"] or not over and s["state"] not in (*pm.WORKING, "planned"):
            continue
        elif r["do"] == "stop":
            pm.stop_step(store, p["id"], r["how"] or "The goal changed.", now, drop=True, sid=s["id"], over=over)
            said.append(f"Stopped: {s['title']}")
        elif r["do"] == "change" and r["how"]:
            took = pm.take_back(store, p["id"], s["id"])                 # words written for the old goal are never what a yes sends
            if over:
                pm.stop_step(store, p["id"], r["how"], now, sid=s["id"], over=True)
                pm.order(store, p, s["title"], f"{s['brief']}\n\nThe goal has changed since this was first done: {r['how']} Get it ready again with that.\n\nWhat it came to the first time:\n{pm.plain(s['result'], 900)}",
                         "The goal changed, so it is got ready again.", (s["expect"] or {}).get("what") or "", now=now, by="bento")
            else:
                pm.step_set(store, s["id"], changed=r["how"] + (" What you had ready was taken back: get it ready again with this." if took else ""), changed_told=0)
            said.append(f"Changed: {s['title']}. {str(r['how']).rstrip('. ')}")
    return said


def changed_untold(store) -> list[dict]:
    """Changes whoever is working hasn't been told yet: the server passes them on (asides.py)."""
    pm.ensure(store)
    return [pm._step(r) for r in store.db.execute("SELECT * FROM pursuit_steps WHERE changed!='' AND changed_told=0 AND state='doing' AND run_id!=''").fetchall()]
