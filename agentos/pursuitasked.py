"""What the person last asked a mission for, and where that is now (pursuit.py, pursuitsteer.py).

Reported with two screenshots of a goal's page: "when I am asking it to do something it is not showing the
progress or some state that reflects that I have changed the direction or asked it to work, unless it populates
with output". The mission knew: it was reading the words, then working on them. Nothing said so where they were
asked. This is that one answer, for the goal's page, the mission's, the box, a phone and the terminal.

Nothing is stored for it. It is read back from what is kept anyway: the line of what they said (pursuit_log, with
`turn`, `said` or `next` on it), the change waiting for a yes, and the steps that began after it. So it can't say
one thing while the mission does another. Six rules of what is shown:

    reading    their words are being read                     nothing changes yet
    check      it says back what it understood                their yes is next
    heard      it has their words, and decides with them      after the step in hand, or now
    starting   agreed, and choosing the first step that way
    working    that step is being done
    done       the first thing that came of it                kept for DONE_FOR, then it goes

No HTTP and no asyncio."""
from __future__ import annotations

from . import pursuit as pm

#: How far back "what you asked" still means anything, and how long its first result stays on the page.
LAST_FOR, DONE_FOR = 3 * 86400, 12 * 3600
KINDS = ("turn", "said", "next")
ROUND = {"turn": ("Asked", "Read", "You check", "On it", "Result"), "said": ("Asked", "Taken in", "On it", "Result")}
AT = {"turn": {"reading": 1, "check": 2, "starting": 3, "working": 3, "held": 3, "done": 5}, "said": {"heard": 1, "starting": 2, "working": 2, "held": 1, "done": 4}}
_LEAD = ("You asked it to change direction: ", "You chose the next step: ")


def _words(row: dict) -> str:
    t = row["data"].get("words") or row["text"]
    for lead in _LEAD:
        t = t[len(lead):] if t.startswith(lead) else t
    return pm.plain(t, 260)


def _track(kind: str, state: str) -> list[dict]:
    way = "turn" if kind == "turn" else "said"
    at = AT[way][state]
    return [{"label": x, "state": "now" if i == at else "done" if i < at else ""} for i, x in enumerate(ROUND[way])]


def last(store, p: dict, now: float, live: dict | None = None) -> dict | None:
    """{kind, state, words, at, since, title, say, track}, or None when nothing they asked is still on its way."""
    if p["state"] not in pm.OPEN_STATES:
        return None
    row = next((r for r in pm.log(store, p["id"], 40, "you", since=now - LAST_FOR) if any(r["data"].get(k) for k in KINDS)), None)
    if not row:
        return None
    # something said in passing can turn out to be a change of direction: then it is read, said back and agreed like one
    a = store.db.execute("SELECT state, at, answered_at, args FROM pursuit_asks WHERE pid=? AND kind='turn' AND at>=? ORDER BY at DESC LIMIT 1", (p["id"], row["at"])).fetchone()
    theirs = a and pm._j(a["args"], {}).get("by") == "you"
    kind = "turn" if p["turn_said"] or theirs or row["data"].get("turn") else next(k for k in KINDS if row["data"].get(k))
    out = {"kind": kind, "words": _words(row), "at": row["at"], "since": row["at"], "goal": bool(row["data"].get("goal"))}      # goal: they changed the goal itself

    def is_(state: str, title: str, say: str = "", since: float = 0) -> dict:
        return {**out, "state": state, "title": title, "say": say, "since": since or row["at"], "track": _track(kind, state)}

    begun = row["at"]
    ss = pm.steps(store, p["id"], 12)
    hand = next((s for s in ss if s["state"] in ("planned", "doing", "waiting")), None)
    if kind == "turn":
        if p["turn_said"]:
            return is_("reading", "Reading what you asked", "It says back what it understood first. Nothing changes until you say yes."
                       + (f" Meanwhile it carries on with \u201c{hand['title']}\u201d." if hand and hand["state"] == "doing" else ""))
        if not theirs or a["state"] not in ("waiting", "answered"):         # a no, or taken back: it is as it was
            return None
        if a["state"] == "waiting":
            return is_("check", "Check what it understood", "", a["at"])
        begun = a["answered_at"]
    after = [s for s in ss if s["started_at"] >= begun][::-1]             # the oldest of them is what came of it first
    if after and after[0]["state"] in ("planned", "doing", "waiting"):
        s = after[0]
        if s["state"] == "waiting":
            return is_("working", "It needs a yes from you to go on", f"For \u201c{s['title']}\u201d.", s["started_at"])
        return is_("working", "Working on what you asked", s["title"].rstrip(".") + ".", s["started_at"])
    if after:
        s = after[0]
        if now - (s["ended_at"] or s["started_at"]) > DONE_FOR:
            return None
        did = pm._did(s, now, pm.held_back(store, s["id"]))
        return is_("done", {"failed": "It tried what you asked, and it didn\u2019t work", "cut": "It was cut off while it did what you asked"}.get(s["state"], "The first thing you asked for is done"),
                   f"{did['title'].rstrip('.')}. {did['sub']}".strip(), s["ended_at"])
    if p["state"] == "paused":
        return is_("held", "Paused, so what you asked waits", "Carry on, and it is the first thing it does.")
    if kind != "turn":
        d = next((x for x in pm.log(store, p["id"], 30, "decision", since=begun)), None)
        if d and not live:                                                 # it read it and chose to wait: that is its answer
            return is_("done", "It has taken in what you said", d["text"], d["at"]) if now - d["at"] < DONE_FOR else None
        who = row["data"].get("read_by")
        if hand and hand["state"] == "doing":
            return is_("heard", "It heard you", f"{who[:1].upper() + who[1:]} has read it and works with it now." if who else
                       (f"That goes out next, beside \u201c{hand['title']}\u201d." if kind == "next" and len(pm.at_work(store, p["id"])) < pm.OUT_AT_ONCE else
                        f"That goes out as soon as one of the missions at work is back." if kind == "next" else f"Whoever is on \u201c{hand['title']}\u201d reads it at their next step."))
        n = _studying(store, p)
        if n and live:                                                # said here, so the page needs no second banner about the same minute
            return is_("heard", "It heard you", f"It finishes looking things up first, {n[0]} of {n[1]} done, then decides what to do about it.")
        return is_("heard", "It heard you", "It is deciding what to do about it." if live or p["next_look"] <= now + 60 else f"It decides with that {pm.when_words(p['next_look'], now)}.")
    return is_("starting", "Going the way you said", "It is choosing the first step." if live or p["next_look"] <= now + 60 else f"Its first step that way comes {pm.when_words(p['next_look'], now)}.", begun)


def text(a: dict | None) -> str:
    """One line, for a phone and the terminal."""
    return ("You changed the goal: " if a["goal"] else "You asked: ") + f"{a['words']}\n  {a['title']}." + (f" {a['say']}" if a["say"] else "") if a else ""


def _studying(store, p: dict) -> tuple[int, int] | None:
    """(looked up, all) while it is still finding things out before it starts."""
    if p["prepared_at"]:
        return None
    n = store.db.execute("SELECT COUNT(*) c, SUM(state IN ('done','none')) d FROM pursuit_study WHERE pid=?", (p["id"],)).fetchone()
    return (n["d"] or 0, n["c"]) if n["c"] and (n["d"] or 0) < n["c"] else None
