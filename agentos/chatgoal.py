"""Which goal a chat is about, how it stands, and what waits for the person there.

Reported with a screenshot: somebody asked an ordinary chat how a goal was doing and then where the holdup was. The answer was
right and useless: it named the permission and the page in Settings, and quoted two request numbers. "The chat should be
intuitive enough to ask for the permissions if missing", then "I should be able to see the permissions which are pending, and the
context of the chat should move to that goal as well. If it's a new chat and the goal is there, you can ask: such a goal is
already there. The goal is something which they can query and see the status."

Three things follow, all worked out by code from the records:

- **A chat about a goal is that goal's.** Naming one, or the agent looking one up, ties the chat to it (`hear`, `after`): from then
  on whoever answers there has its plan and what happened to it every turn (goals.line), and the chat says which goal it is
  about and how that stands. Naming another goal moves it. The person can untie it, and then it stays untied from that one.
- **An answer about it ends with what waits, as buttons** (`card`): its questions, the permissions on hold, the steps it wants a yes for.
  The message keeps only the goal's id. How it stands is read again each time it is drawn, so nothing answered is asked twice.
- **A wish that is already a goal is asked about** (`twin`), before a second one is made of it (`meet`, in goal_save).

Nothing here answers anything: the buttons are the person's, and go through the routes a goal's page uses. No agent tool reaches
it. No HTTP and no asyncio."""
from __future__ import annotations

import contextlib
import json
import re
import time

#: The most that waits on one card. The rest are on the goal's page, and the card says how many.
MOST = 3
#: The lead's tools that say which goal a turn was about, and where in their arguments it is named.
READS = {"goal_status": "goal", "goal_update": "goal", "mission_status": "mission", "mission_tell": "mission", "goal_save": "title", "work_on_goal": "title"}
#: Asking how something is going, or why it isn't. With it a goal needs naming less exactly.
ASKS = re.compile(r"\b(how('s| is| are| did| far)?|status|update|progress|where (is|are|did|do)|what('s| is) (happening|going|the (hold ?up|status|problem|delay|news))|hold ?up|stuck|block(ed|ing|er)?|"
                  r"wait(ing|s)?|pending|approv\w*|permissions?|allow(ed)?|limit|stalled|delay\w*|going|doing|why)\b", re.I)
#: Asking about the wait itself: worth the card again even when the last answer had it.
WAITS = re.compile(r"\b(hold ?up|stuck|block(ed|ing|er)?|wait(ing|s)?|pending|approv\w*|permissions?|allow(ed)?|limit|stalled|delay\w*|why)\b", re.I)
OTHER = "It's a different goal. Keep it as a new one."
NEW = re.compile(r"\b(different|another|separate|new|second) (goal|one)\b|\bnot (that|the same)( one)?\b", re.I)
LIVE = ("active", "paused")


def ensure(store) -> None:
    if getattr(store, "_chatgoal_ready", False):
        return
    # how: "" tied, "off" untied by the person, "asked" asked whether a wish is this goal
    store.db.execute("CREATE TABLE IF NOT EXISTS chat_goals (conversation_id TEXT PRIMARY KEY, goal_id TEXT, how TEXT DEFAULT '', at REAL)")
    store.db.commit()
    with contextlib.suppress(Exception):
        store._chatgoal_ready = True


def _row(store, cid: str) -> dict:
    ensure(store)
    r = store.db.execute("SELECT goal_id, how, at FROM chat_goals WHERE conversation_id=?", (cid,)).fetchone() if cid else None
    return dict(r) if r else {}


def _set(store, cid: str, gid: str, how: str = "") -> None:
    ensure(store)
    store.db.execute("INSERT INTO chat_goals (conversation_id, goal_id, how, at) VALUES (?,?,?,?) "
                     "ON CONFLICT(conversation_id) DO UPDATE SET goal_id=excluded.goal_id, how=excluded.how, at=excluded.at", (cid, gid, how, time.time()))
    store.db.commit()


def own(store, cid: str) -> dict | None:
    """The goal whose own chat this is."""
    from . import goals
    return next((g for g in goals.listing(store) if g["conversation_id"] == cid), None) if cid else None


def of(store, cid: str) -> dict | None:
    """The goal this chat is about: the one whose own chat it is, or the one it was tied to."""
    from . import goals
    mine = own(store, cid)
    if mine:
        return mine
    r = _row(store, cid)
    return goals.get(store, r["goal_id"]) if r and not r["how"] else None


def tie(cfg: dict, store, cid: str, gid: str, by_person: bool = False) -> dict | None:
    """This chat is about that goal from now on. Nothing when it is another goal's own chat, a chat of something else (a phone's, a
    project's), or one the person untied from it."""
    from . import goals
    g, c = goals.get(store, gid), store.get_conversation(cid) if cid else None
    if not g or not c or own(store, cid):
        return None
    r = _row(store, cid)
    if r and r["how"] == "off" and r["goal_id"] == gid and not by_person:
        return None
    _set(store, cid, gid)
    # a chat that belongs nowhere yet goes where the goal is, so what is said there is remembered beside it. One that is a company's
    # or a project's stays there: what was said in it before isn't this goal's. And asking after a goal of a company that isn't open
    # doesn't open it
    if g["space_id"] and not c.get("space_id"):
        from . import company
        co = company.of_space(cfg, g["space_id"])
        if not co or co.get("active"):
            store.set_conversation_space(cid, g["space_id"])
    return g


def untie(store, cid: str) -> bool:
    r = _row(store, cid)
    if not r or r["how"]:
        return False
    _set(store, cid, r["goal_id"], "off")
    return True


# ---- which goal a message is about -----------------------------------------------------------------

def _bare(words: set) -> set:
    """One word for one thing: "classes" and "class", "trades" and "trade"."""
    return {w[:-2] if re.search(r"(ss|sh|ch|x|z)es$", w) else w[:-1] if len(w) > 3 and w.endswith("s") and not w.endswith("ss") else w for w in words}


def named(store, text: str, states=LIVE) -> dict | None:
    """The one goal these words name, or None when they name none or could be two."""
    from . import goals
    said, low = _bare(goals._words(text)), " ".join(str(text or "").lower().split())
    asks, best = bool(ASKS.search(low)), []
    live = [g for g in goals.listing(store) if g["state"] in states]
    for g in live:
        mine = _bare(goals._words(g["title"]))
        hit, whole = said & mine, len(g["title"]) > 5 and g["title"].lower() in low
        n = len(hit) / len(mine) if mine else 0
        if whole or (len(hit) >= 2 and n >= .5) or (hit and n >= .34 and asks and re.search(r"\b(goal|mission)s?\b", low)):
            best.append((2 if whole else n, g))
    best.sort(key=lambda x: -x[0])
    if best and (len(best) == 1 or best[0][0] > best[1][0]):
        return best[0][1]
    if not best and len(live) == 1 and asks and re.search(r"\b(my|the|this|our) goal\b", low):
        return live[0]
    return None


def twin(store, text: str) -> dict | None:
    """A goal they already keep that this wish sounds like, whatever its state: one they let go is worth asking about too."""
    from . import goals
    said, best = _bare(goals._words(text)), []
    for g in goals.listing(store):
        mine = _bare(goals._words(g["title"]))
        hit = said & mine
        # its finish says the same thing in other words ("40 students", "pottery")
        far = said & _bare(goals._words(g["target"]))
        if mine and len(hit | far) >= 2 and hit and (len(hit) / len(mine) >= .5 or len(hit | far) >= 4):
            best.append((len(hit) / len(mine) + .1 * len(far) + (.5 if g["state"] in LIVE else 0), g))
    return max(best, key=lambda x: x[0])[1] if best else None


#: "Carry on with that one", said to the question whether a wish is a goal they keep.
SAME = re.compile(r"\b(that (one|goal)|carry on|continue|the same|same (one|goal)|existing|it is|yes|yep|yeah)\b", re.I)


def pending(store, cid: str) -> dict | None:
    """The goal this chat is being asked about right now: is their wish that one? Until they say something."""
    from . import goals
    r = _row(store, cid)
    return goals.get(store, r["goal_id"]) if r.get("how") == "asked" and not _said_since(store, cid, r["at"]) else None


def hear(cfg: dict, store, cid: str, text: str) -> dict:
    """The person said something in this chat, before anybody answers: {goal, twin}. Ties the chat when they named a goal."""
    from . import goals
    here = of(store, cid)
    if here and own(store, cid):
        return {"goal": here, "twin": None}
    wish = goals.looks_like_goal(text) and not NEW.search(text or "")
    if wish and not here:
        t = twin(store, text)
        if t and _row(store, cid).get("goal_id") != t["id"]:
            _set(store, cid, t["id"], "asked")
            return {"goal": None, "twin": t}
    r = _row(store, cid)
    if r.get("how") == "asked":                                # they are answering that
        if NEW.search(text or ""):
            return {"goal": None, "twin": None}
        if len((text or "").split()) <= 12 and SAME.search(text or ""):
            return {"goal": tie(cfg, store, cid, r["goal_id"], True), "twin": None}
    g = None if wish and not here else named(store, text)
    if g and (not here or g["id"] != here["id"]):
        here = tie(cfg, store, cid, g["id"]) or here
    return {"goal": here, "twin": None}


def meet(store, cid: str, title: str, target: str = "") -> str:
    """goal_save is about to make a goal. What to do instead when they already keep one like it and nobody has asked them; '' to go
    ahead. Asked once in a chat: their answer decides, and the same call then goes through."""
    t = twin(store, f"{title} {target}")
    if not t or not cid:
        return ""
    r = _row(store, cid)
    if r.get("how") == "asked" and _said_since(store, cid, r["at"]):
        return ""
    if own(store, cid) and own(store, cid)["id"] != t["id"]:
        return ""
    if r.get("how") != "asked":
        _set(store, cid, t["id"], "asked")
    return ("[ask them first] Nothing was made. " + twin_words(store, t) + " Ask whether to carry on with that one or keep this as a new goal; both are buttons under your answer. "
            "If they say it's a different one, call this again.")


def _said_since(store, cid: str, at: float) -> bool:
    return any(m["role"] == "user" and (m.get("created_at") or 0) > at for m in store.get_messages(cid)[-6:])


# ---- after the answer --------------------------------------------------------------------------------

def _args(s: dict) -> dict:
    a = s.get("args")
    if isinstance(a, str):
        with contextlib.suppress(Exception):
            a = json.loads(a)
    return a if isinstance(a, dict) else {}


def read_of(store, steps: list | None) -> dict | None:
    """The one goal this turn's own calls were about."""
    from . import goalmission, goals, parts, pursuit
    seen: dict[str, dict] = {}
    for s in steps or []:
        name = str((s or {}).get("name") or "").removeprefix("mcp__bento__")
        if name not in READS:
            continue
        ref, g = str(_args(s).get(READS[name]) or "").strip().strip("#"), None
        with contextlib.suppress(Exception):
            if name.startswith("mission"):
                one = pursuit.step(store, ref) or goalmission.find(store, ref) if ref else None
                p = pursuit.get(store, one["pid"]) if one else parts.thinking_of(store, ref) if ref else None
                g = goals.get(store, p["goal_id"]) if p else None
            elif ref or name == "goal_update":
                g = goals.find(store, ref)
        if g:
            seen[g["id"]] = g
    return next(iter(seen.values())) if len(seen) == 1 else None


def after(cfg: dict, store, cid: str, text: str, steps: list | None) -> dict | None:
    """A turn ended. What its answer keeps (`meta.goal`): {id} for a card with how the goal stands and what waits, {id, twin} for "you
    already keep this", {holds} for a permission of this chat's own that is on hold. None when there is nothing to show."""
    from . import holds
    asked = pending(store, cid)                              # their wish, or a goal the agent was about to make, sounds like one they keep
    if asked:
        return {"id": asked["id"], "twin": True}
    read, here = read_of(store, steps), of(store, cid)
    if read and not (here and own(store, cid)) and (not here or here["id"] != read["id"]):
        here = tie(cfg, store, cid, read["id"]) or here
    if here and (read or named(store, text) or ASKS.search(text or "")):
        c = card(cfg, store, here["id"], cid)
        if c and (c["waits"] or not own(store, cid)):
            return {"id": here["id"]}
    hs = [h for h in holds.held(store) if h["conversation_id"] == cid and holds.can_yes(h) and not _goal_of_flow(store, h["flow"])]
    return {"holds": [h["id"] for h in hs]} if hs else None


def _goal_of_flow(store, flow: str) -> dict | None:
    from . import pursuit
    return pursuit.by_flow(store, flow) if flow else None


# ---- what is drawn -----------------------------------------------------------------------------------

def _state(store, g: dict, v: dict) -> tuple[str, str]:
    """(what it is doing, the line under it): the page's own words for this minute."""
    s = ((v.get("working") or {}).get("status")) or {}
    if s.get("title"):
        return s["title"], s.get("line") or ""
    if g["state"] != "active":
        return {"paused": "Paused", "reached": "Reached", "dropped": "Let go"}.get(g["state"], g["state"]), ""
    n = v.get("next")
    return (v["standing"]["words"], f"Next: {n['title']}{', ' + n['when'] if n.get('when') else ''}" if n else "")


def _asked_here(store, g: dict, cid: str) -> set:
    """What this chat already shows as a card of its own near its end: only a goal's own chat has those."""
    if g["conversation_id"] != cid:
        return set()
    return {((m.get("meta") or {}).get("goal_work") or {}).get("ask") for m in store.get_messages(cid)[-5:]} - {None}


def waits(cfg: dict, store, g: dict, cid: str = "") -> list[dict]:
    """Everything this goal waits for the person on, oldest first with a hold before the rest: {ask} drawn with a goal's own answer buttons,
    or {brief} for a step that was refused because nobody was there."""
    from . import goalwork, holds, pursuit
    p, now, out = goalwork.mission(store, g["id"]), time.time(), []
    if p:
        if p["state"] == "active":
            holds.ask(cfg, store, now)                      # one made a moment ago is asked about here too
        here = _asked_here(store, g, cid)
        rows = [a for a in pursuit.asks(store, p["id"]) + pursuit.asks(store, p["id"], "unsure") if a["id"] not in here and a["kind"] != "onward"]
        rows.sort(key=lambda a: (a["kind"] != "hold", a["at"]))
        out = [{"ask": pursuit.ask_view(p, a, now, store)} for a in rows]
        for i in store.brief_items(limit=80):
            if i["state"] in ("open", "later") and i.get("mission") == p["flow"] and str(i.get("key") or "").startswith("approval:"):
                out.append({"brief": {"id": i["id"], "title": i["title"], "options": i.get("options") or []}})
    return out


def card(cfg: dict, store, gid: str, cid: str = "") -> dict | None:
    """One goal as a chat shows it: its name, how it stands, and what waits. Read when it is drawn."""
    from . import goals
    g = goals.get(store, gid)
    if not g:
        return None
    v = goals.view(store, g, cfg)
    title, line = _state(store, g, v)
    w = waits(cfg, store, g, cid) if g["state"] in LIVE else []
    return {"id": g["id"], "title": g["title"], "state": g["state"], "now": title, "line": line, "far": v["progress_words"], "left": v["left"],
            "tone": v["standing"].get("tone") or "", "waits": w[:MOST], "more": max(0, len(w) - MOST), "own": g["conversation_id"] == cid}


def show(cfg: dict, store, cid: str, keep: dict) -> dict:
    """What an answer's `meta.goal` is drawn from, now."""
    from . import holds
    if keep.get("holds"):
        hs = [h for h in holds.held(store) if h["id"] in keep["holds"] and h["conversation_id"] == cid]
        return {"holds": [{"id": h["id"], **{k: q[k] for k in ("title", "body")}} for h in hs for q in [holds.question(cfg, store, [h], goal=False)]]}
    c = card(cfg, store, str(keep.get("id") or ""), cid)
    return {"goal": c, "twin": bool(keep.get("twin")) and _row(store, cid).get("how") == "asked"}


def banner(cfg: dict, store, cid: str) -> dict | None:
    """The line over a chat that is about a goal, on top of what goals.chat_index says for the goal's own."""
    g = of(store, cid)
    c = card(cfg, store, g["id"], cid) if g else None
    if not c:
        return None
    n = len(c["waits"]) + c["more"]
    return {**{k: c[k] for k in ("id", "title", "state", "far", "now", "own")}, "waits": n, "words": {"paused": "Paused", "reached": "Reached", "dropped": "Let go"}.get(c["state"], "")}


def tied_index(store) -> dict:
    """{conversation id: {id, title}} for the ordinary chats tied to a goal: Chat lists them with the goal's own."""
    from . import goals
    ensure(store)
    names = {g["id"]: g["title"] for g in goals.listing(store)}
    return {r["conversation_id"]: {"id": r["goal_id"], "title": names[r["goal_id"]]} for r in
            store.db.execute("SELECT conversation_id, goal_id FROM chat_goals WHERE how=''").fetchall() if r["goal_id"] in names}


# ---- what the agent hears ------------------------------------------------------------------------------

def twin_words(store, g: dict) -> str:
    from . import goals
    v = goals.view(store, g, None)
    how = {"paused": "It is paused", "reached": "They reached it", "dropped": "They let it go"}.get(g["state"]) or f"It stands at: {v['standing']['words'].rstrip('.')}"
    return f"They already keep a goal like this: “{g['title']}”. {how}{', ' + v['progress_words'] if v['progress_words'] else ''}."


def twin_line(store, cid: str, g: dict) -> str:
    return ("\n\nTHEY MAY ALREADY KEEP THIS GOAL. " + twin_words(store, g) + " Don't plan or keep a second one yet. Say in your first sentence that they already have it and how it "
            "stands, then ask in one line: carry on with that one, or is this a different goal? Both are buttons under your answer. Make a new one only when they say it's different.\n")


def waits_line(cfg: dict, store, g: dict, cid: str = "") -> str:
    """Said with the goal's plan. No title rides in: what a goal asks may be in a web page's words, and goal_status marks those."""
    n = waits(cfg, store, g, "")
    if not n:
        return ""
    held = sum(1 for x in n if (x.get("ask") or {}).get("kind") == "hold")
    many = f"{len(n)} thing{'s' if len(n) != 1 else ''}"
    return (f"\nWAITING FOR THEM: {many}" + (", one of them a permission on hold" if held else "") + ". Under your answer they get a card with how this goal stands and "
            "a button for each. So when they ask how it is or what holds it up, say in a sentence or two what it waits for and what their yes changes, and that they can answer right below. "
            "NEVER send them to Settings, Permissions, Quarantine or a page for it, and never quote an id or a request number. You can't press these yourself.\n")
