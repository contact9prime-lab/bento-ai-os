"""Go all in: a goal that doesn't stop, doesn't pop up, and keeps watch when it is done.

Asked for with two pictures of a goal held up by its daily limit, a question and one approval card after another: "sometimes we may want it to run until it
has completed everything and goes on the loop to monitor … that mode where do not stop, Go All In mode, to get me my results. It keeps on popping".

One switch, the person's. On, until they turn it off or the goal ends:

- **No daily limit.** It thinks and works as often as it needs to. Their AI plan's own limit still counts.
- **Nothing pops up.** Its calculations run without a card (pursuitfree.py). A step that would still need a yes isn't asked about: it is turned down at once,
  the agent hears why and what to do instead, and what the goal went on without is listed on its page (`without`). So the gate is as strict as before, and
  nobody is asked at three in the morning whether a script may delete a file.
- **It decides for itself.** A question it would have asked becomes an assumption it makes and says (`assumed`). A change of approach is made and told.
- **It keeps going.** With nothing holding it up it looks for the next thing within the quarter of an hour, not tomorrow.
- **Reached isn't the end.** It says so, once, and keeps watch: it checks that the number still holds, and goes back to work when it slipped (`watching`).

What it never changes: posts, messages, orders and spending wait for the person or for what they allowed in advance with amounts (pursuit.held, pursuitallow.py);
a rule that refuses still refuses; ethics, protected files, hands and the speed limit stand; and what must be settled before a goal starts is still asked first.

Turning it off puts back the limits and the asking as they were. No agent tool reaches it. No HTTP and no asyncio."""
from __future__ import annotations

import contextlib
import json
import re
import time

from . import pursuit as pm

SOON_MIN, LONG_MIN = 15, 60         # with nothing holding it up, and while something does
WATCH_MIN, WATCH_MAX = 180, 24 * 60       # between two looks at a goal that is reached
IDLE_TIMES = 6                      # after this many waits running it may rest as long as it says
SETTLED = ("more", "step")        # questions that turning it on answers

TITLE = "Go all in"
WORDS = ("It works until this is done, with no daily limit, and doesn’t stop to ask. When it’s done it keeps watch, and starts again if it slips. "
         "Your AI plan’s own limit still counts. Posts, messages and money still wait for you.")
#: The other half, on a computer whose sandbox can't start. Asked with the switch, off unless they tick it.
OPEN_TITLE = "Let its code run with my own access"
OPEN_WORDS = ("This computer has no sandbox, so its code would run with your own access. It can read and change your files. Bento reads the code first, and that can "
              "miss something written to hide. Without this, steps that need code are skipped and listed.")
HEARD = ("[not done] This goal is all in: the person said to get on with it and not to ask. This step needs a yes ({why}), so it wasn't done, and nobody was asked. "
         "Don't try the same step again. Get the same result another way: read pages with the web tools instead of code, keep files in this mission's own folder, write a new "
         "file instead of deleting or changing one, work the numbers out in a script with no internet. If it truly can't be done without that yes, finish everything else and "
         "name it in one line of what you hand back.")


def of(p: dict | None) -> dict:
    d = pm._j((p or {}).get("allin"), {}) if p else {}
    return d if isinstance(d, dict) else {}


def is_on(p: dict | None) -> bool:
    return bool(of(p).get("at")) and (p or {}).get("state") in pm.OPEN_STATES


def watching(p: dict | None) -> bool:
    return is_on(p) and bool(of(p).get("watching"))


def _put(store, pid: str, d: dict) -> None:
    pm._set(store, pid, allin=json.dumps(d))


def turn_on(cfg: dict, store, pid: str, now: float | None = None, via: str = "its page", open_: bool = False) -> dict:
    """The person's switch. What was held up is let go in the same step, or the first thing they'd see is the card it was held by.
    `open_` is a yes of its own: on a computer with no sandbox, its code may run with the person's own access. Never assumed: the
    first version gave it with the switch, and a page the goal read could then have code run here with nothing said."""
    from . import holds, pursuitfree
    now = time.time() if now is None else now
    p = pm.get(store, pid)
    if not p or p["state"] not in pm.OPEN_STATES:
        raise pm.PursuitError("that goal isn't being worked on, so there is nothing to go all in on")
    if is_on(p):
        return p
    free = pursuitfree.state(cfg, store, p["flow"])
    _put(store, p["id"], {"at": now, "was": {"limits": p["limits"], "confirms": p["confirms"], "free": bool(free["on"]), "open": bool(free["open"])}})
    pm._set(store, p["id"], limits=pm.clean_limits({**p["limits"], "tokens_day": 0, "looks_day": 0, "gap_min": 1}, p["limits"], free=True), confirms="never", rest_until=0)
    pursuitfree.on(store, p["flow"], bool(pursuitfree.gap(cfg)) and (bool(open_) or bool(free["open"])), "Go all in")
    pm.note(store, p["id"], "you", "You went all in: it works until this is done and doesn’t stop to ask.", now)
    for a in pm.asks(store, p["id"]):
        if a["kind"] in SETTLED or a["kind"] == "turn" and a["args"].get("by") != "you":
            with contextlib.suppress(pm.PursuitError):
                pm.answer(store, a["id"], True, "", now)
        elif a["kind"] == "hold":                    # its hold is let go below. The lasting permission it also offered stays unasked
            pm.drop_ask(store, a["id"], now)
        elif a["kind"] == "question" and not a["args"].get("clear") and not a["args"].get("aims"):      # what it asked while it worked: its own best answer from here
            pm.drop_ask(store, a["id"], now)
            store.db.execute("UPDATE pursuit_asks SET answer=? WHERE id=?", ("Bento decided: " + ((a["args"].get("choices") or ["its best guess"])[0]) + ".", a["id"]))
            store.db.commit()
            assumed(store, p, {"q": a["title"], "choices": a["args"].get("choices") or []}, now)
    mine = [h for h in holds.of_goal(store, p) if holds.can_yes(h)]
    holds.settle(store, mine, remember=False)          # let go, and nothing more: a permission is given on its own card
    if p["state"] == "paused":
        pm.set_state(store, p["id"], "active", now=now)
    pm.wake(store, p["id"], "You went all in", now)
    return pm.get(store, p["id"])


def turn_off(cfg: dict, store, pid: str, now: float | None = None) -> dict:
    from . import pursuitfree
    now = time.time() if now is None else now
    p = pm.get(store, pid)
    d = of(p)
    if not p or not d.get("at"):
        raise pm.PursuitError("it isn't all in")
    was = d.get("was") or {}
    _put(store, p["id"], {})
    pm._set(store, p["id"], limits=pm.clean_limits(was.get("limits") or {}, free=True), confirms=was.get("confirms") or "direction")
    if was.get("free"):
        pursuitfree.on(store, p["flow"], bool(was.get("open")))
    else:
        pursuitfree.off(store, p["flow"])
    pm.note(store, p["id"], "you", "You turned all in off. Its limits are back, and it asks you again.", now)
    return pm.get(store, p["id"])


# ---- in a run ------------------------------------------------------------------------------------

def of_run(store, run_id: str) -> dict | None:
    """The goal a run works for, when that goal is all in. A specialist's run is inside its mission's."""
    rid = str(run_id or "")
    try:
        for _ in range(6):
            if not rid:
                return None
            r = store.fabric_run(rid) or {}
            if r.get("flow"):
                p = pm.by_flow(store, r["flow"])
                if p:
                    return p if is_on(p) else None
            rid = r.get("parent_run") or ""
    except Exception:                                                     # noqa: BLE001  no goal's run: it is asked as always
        pass
    return None


def of_flow(store, flow: str) -> dict | None:
    if not flow:
        return None
    try:
        p = pm.by_flow(store, flow)
    except Exception:                                                     # noqa: BLE001  a store with no goals yet
        return None
    return p if is_on(p) else None


def turned_down(store, run_id: str, tool: str, args: dict, why: str, now: float | None = None) -> bool:
    """A step that needs a yes, in a goal that is all in: True means nobody is asked. What it was is kept, once each, for the person to read."""
    p = of_run(store, run_id)
    if not p:
        return False
    from . import approvalcard
    now = time.time() if now is None else now
    said = ""
    with contextlib.suppress(Exception):
        c = approvalcard.card(tool, args or {}, "")
        said = c.get("goal") or c.get("title") or ""
    said = pm.plain(said or tool.replace("_", " "), 160)
    if not any(x["words"] == said for x in without(store, p["id"], now)):
        pm.note(store, p["id"], "gap", f"Went on without: {said}. " + (f"It needs your yes: {pm.plain(why, 160)}." if why else "It needs your yes."), now, data={"without": said, "tool": tool, "why": pm.plain(why, 200)})
    return True


def heard(why: str) -> str:
    return HEARD.format(why=re.sub(r"\s+", " ", str(why or "it reaches further than this goal may by itself")).strip().rstrip(".")[:240])


def without(store, pid: str, now: float, days: float = 3) -> list[dict]:
    """What it went on without, newest first: a yes the person could still give."""
    return [{"words": x["data"]["without"], "why": x["data"].get("why") or "", "tool": x["data"].get("tool") or "", "at": x["at"]}
            for x in pm.log(store, pid, 40, "gap", since=now - days * 86400) if (x.get("data") or {}).get("without")]


# ---- in its thinking -----------------------------------------------------------------------------

def assumed(store, p: dict, q: dict, now: float) -> str:
    """A question it would have asked, answered by itself: its own first choice, said where the person can put it right."""
    pick = (q.get("choices") or [""])[0]
    t = f"Decided by itself: {q['q']} " + (f"It goes with “{pick}”." if pick else "It goes with its best guess.") + " Tell it if that’s wrong."
    pm.note(store, p["id"], "decision", t, now, data={"assumed": q["q"], "pick": pick})
    return t


def prompt(store, p: dict, now: float) -> str:
    if not is_on(p):
        return ""
    made = [x["data"] for x in pm.log(store, p["id"], 40, "decision") if (x.get("data") or {}).get("assumed")][:8]
    lack = without(store, p["id"], now)[:6]
    out = ["THE PERSON WENT ALL IN ON THIS. They want it finished without being asked. Never end on a question: when something is unclear take the most sensible answer, say which "
           "you took, and go on. Work in parallel where parts don't need each other, and start the next thing as soon as one is back. \"wait\" is right only for something in the "
           "world that hasn't happened yet."]
    if watching(p):
        out.append("IT IS REACHED, AND YOU ARE KEEPING WATCH. Don't start new work for its own sake. Choose one small check that reads the number again, or \"wait\" with what should "
                   "wake you. When it has slipped, or is about to, go back to work on it. Say plainly in \"going\" whether it still holds.")
    if made:
        out.append("You decided by yourself:\n" + "\n".join(f"- {d['assumed']} -> {d.get('pick') or 'your best guess'}" for d in made))
    if lack:
        out.append("Turned down because each needs a yes nobody is asked for, so plan round them:\n" + "\n".join(f"- {x['words']} ({x['why']})" for x in lack))
    return "\n".join(out)


def rest(store, p: dict, minutes, why: str, now: float) -> tuple[float | None, str]:
    """How long it may sleep. Closed doors and long idleness are respected; otherwise it is back soon."""
    if watching(p):
        m = pm.num(minutes) or WATCH_MAX
        return min(WATCH_MAX, max(WATCH_MIN, m)), why or "To check that it still holds"
    m = pm.num(minutes)
    if m is None or m <= SOON_MIN or pm.open_at(p["hours"], now) > now:
        return minutes, why
    idle = 0
    for x in pm.log(store, p["id"], 20, "decision"):
        if not (x.get("data") or {}).get("wait"):
            break
        idle += 1
    if idle > IDLE_TIMES:
        return minutes, why
    due = [s["judge_at"] for s in pm.steps(store, p["id"], 10) if s["state"] == "judging" and s["judge_at"] > now]
    return (min(m, LONG_MIN), why) if due else (SOON_MIN, "All in, so it looks for the next useful thing")


def reached(store, p: dict, words: str, now: float) -> dict:
    """Said once, and then it keeps watch instead of ending."""
    d = of(p)
    if not d.get("watching"):
        _put(store, p["id"], {**d, "watching": now})
        pm.note(store, p["id"], "end", f"Reached. {words} It keeps watch, and starts again if it slips.", now)
    return pm.get(store, p["id"])


def slipped(store, p: dict, words: str, now: float) -> dict:
    d = of(p)
    if d.get("watching"):
        _put(store, p["id"], {k: v for k, v in d.items() if k != "watching"})
        pm.note(store, p["id"], "gap", f"It slipped: {words} It is working on it again.", now)
    return pm.get(store, p["id"])


def view(cfg: dict, store, p: dict, now: float) -> dict:
    d = of(p)
    from . import pursuitfree
    gap = pursuitfree.gap(cfg)
    return {"on": is_on(p), "open": bool(gap) and pursuitfree.state(cfg, store, p["flow"])["open"], "gap": OPEN_WORDS if gap else "", "at": d.get("at") or 0, "watching": d.get("watching") or 0 if is_on(p) else 0, "title": TITLE, "words": WORDS, "without": without(store, p["id"], now) if is_on(p) else [],
            "since": pm.ago_words(d["at"], now) if is_on(p) else ""}
