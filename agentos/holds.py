"""A permission on hold is one question for the person, not a dead end.

The gate holds a permission that was asked for or refused ten times in ten minutes (policy._perm_hold), so nobody is asked
the same thing over and over. Holding it was right. What came after wasn't: one toast went by, and from then on nothing
asked. A goal's missions came back unfinished one after another, and when the person asked their chat what the holdup was, it
explained it well and sent them to Settings, Permissions, Quarantine. Reported as "the chat should be intuitive enough to ask
for the permissions if missing".

So a hold that stops a goal is a question on that goal (pursuit asks, kind `hold`). That road already goes everywhere a goal
asks: its page, its chat, any chat about it (chatgoal.py), the Brief, Telegram's buttons, WhatsApp's numbers, the terminal.

- **One question for one thing.** Five agents whose code is held is one question about code, and that yes is the goal's, so it covers
  all five. A yes that remembers something for an agent covers the agents the card named and nobody held since.
- **The yes takes away the reason.** For code it is the same yes the goal's start screen has (pursuitfree.py: inside its
  limits, sealed where the sandbox works, never what leaves this computer) and the hold is let go. For a tool whose card offered a
  "remember", that remember. For anything else it is let go and asks one at a time again, and the words say which.
- **Something a rule refuses isn't asked about.** A yes here wouldn't change it, and a button that changes nothing is a lie.
- **A no is kept.** It stays held, and that thing isn't asked about again for a day.

Only a person answers: no agent tool reaches this. No HTTP and no asyncio."""
from __future__ import annotations

import contextlib
import json
import re
import time

from .policy import PERM_KIND, SEALABLE_TOOLS, perm_words

#: What the buttons say, on a screen and on the Brief, a phone and the terminal.
YES, NO = "Yes, let it", "No, keep it on hold"
DAY_S = 86400
#: Holds the gate made by itself. One a person pressed (Oversight, Hold) is theirs, and nobody asks them to undo it.
MADE_BY_GATE = ("permission", "rate")


def _split(key: str) -> tuple[str, str, str, str]:
    """(who's kind, who, action, on what) of a held permission."""
    who, _, rest = str(key).partition("|")
    action, _, res = rest.partition("|")
    kind, _, pid = who.partition(":")
    return kind, pid, action, res


def _evidence(row: dict) -> dict:
    e = row.get("evidence")
    if isinstance(e, dict):
        return e
    with contextlib.suppress(Exception):
        return json.loads(e or "{}")
    return {}


def _tool(res: str) -> str:
    kind, _, name = res.partition(":")
    return re.split(r"[ *]", name, maxsplit=1)[0] if kind in ("tool", "mcp") else ""


def about(store, row: dict) -> dict:
    """What a hold is about, read from its row and the run it happened in."""
    ev = _evidence(row)
    if row["principal_kind"] == PERM_KIND:
        kind, who, action, res = _split(row["principal_id"])
    else:
        kind, who, action, res = row["principal_kind"], row["principal_id"], "", ""
    tool = _tool(res) or str(ev.get("tool") or "")
    flow, cid, rid = str(ev.get("flow") or ""), str(ev.get("conversation_id") or ""), str(ev.get("run_id") or "")
    for _ in range(4):                                       # a hold from before this was kept says only which run it was
        if not rid or (flow and cid):
            break
        run = store.fabric_run(rid) or {}
        flow, cid, rid = flow or run.get("flow") or "", cid or run.get("conversation_id") or "", run.get("parent_run") or ""
    code = tool in SEALABLE_TOOLS or action == "script.run"
    return {"id": row["id"], "key": row["principal_id"], "kind": row["principal_kind"], "who_kind": kind, "who": who, "action": action, "resource": res, "tool": tool,
            "flow": flow, "conversation_id": cid, "code": code, "effect": str(ev.get("effect") or "ask"), "offer": ev.get("offer") or None,
            "count": int(ev.get("count") or 0), "reason": row.get("reason") or "", "why": str(ev.get("why") or ""), "at": row.get("created_at") or 0,
            "what": "code" if code else (f"{action}|{res}" if action else f"{kind}:{who}")}


def phrase(h: dict) -> str:
    """The step in words, after "let it": "run code", "write a file"."""
    if h["code"]:
        return "run code"
    if not h["action"]:
        return "carry on"
    from . import approvalcard
    said = approvalcard.GOALS.get(h["tool"], "")
    if said:
        return said[:1].lower() + said[1:]
    if h["resource"].startswith("mcp:"):
        return "use " + h["tool"].replace("mcp_", "", 1).replace("_", " ").strip()
    if h["tool"]:
        return "use " + h["tool"].replace("_", " ")
    return "do that: " + perm_words(f"{h['who_kind']}:{h['who']}|{h['action']}|{h['resource']}").partition(": ")[2]


def can_yes(h: dict) -> bool:
    """Whether a yes would change anything: not when it was a rule that refused it."""
    return h["effect"] != "deny"


def held(store) -> list[dict]:
    return [about(store, r) for r in store.quarantine_list() if (r.get("kind") or "") in MADE_BY_GATE and r["principal_kind"] in (PERM_KIND, "subagent", "flow", "user")]


def of_goal(store, p: dict, rows: list[dict] | None = None) -> list[dict]:
    return [h for h in (held(store) if rows is None else rows) if h["flow"] and h["flow"] == p["flow"]]


def _names(hs: list[dict]) -> str:
    who = list(dict.fromkeys("Your agent" if h["who_kind"] == "user" else "Bento" if h["who"].endswith("-master") else h["who"] or "An agent" for h in hs))
    return who[0] if len(who) == 1 else f"{who[0]} and {who[1]}" if len(who) == 2 else f"{who[0]} and {len(who) - 1} others"


def _how_often(hs: list[dict]) -> str:
    n = max(h["count"] for h in hs)
    return f"{n} times in ten minutes" if n else "again and again"


def question(cfg: dict, store, hs: list[dict], goal: bool = True) -> dict:
    """{title, body, terms, free, open, once}: what is asked about these holds. `body` is two short sentences (what stopped, what a yes
    changes), `terms` the exact reach of the yes, one press away."""
    from . import pursuitfree
    h, who, one = hs[0], _names(hs), len({(x["who_kind"], x["who"]) for x in hs}) == 1
    does = phrase(h)
    stopped = f"{who[:1].upper() + who[1:]} asked to {does} {_how_often(hs)} and nobody was there, so it's on hold. " if h["action"] else f"{who[:1].upper() + who[1:]} was put on hold: {h['reason'].rstrip('.')}. "
    if h["code"] and goal:
        gap = pursuitfree.gap(cfg)
        already = bool(h["flow"]) and pursuitfree.state(cfg, store, h["flow"])
        if already and not already["asks"]:
            return {"title": "Its code is on hold again. Let it ask you?", "free": False, "open": False, "once": True,
                    "body": stopped + "With a yes, each one asks you again.",
                    "terms": "This goal may already run its own calculations. These are the ones that still ask, because they read as deleting, installing, going online or touching keys."}
        return {"title": "Let this goal run code?", "free": True, "open": bool(gap), "once": False,
                "body": stopped + "Until you say yes, its missions come back unfinished."
                        + (" There is no sandbox on this computer, so its code runs with your own access." if gap else " Its code runs shut in, with no internet."),
                "terms": pursuitfree.covers(not gap) + " Nothing leaves this computer without asking you. You can take it back on the goal, under Limits."}
    if h["offer"] and h["action"]:
        return {"title": f"Let {who} {does}?" if one else f"Let them {does}?", "free": False, "open": False, "once": False,
                "body": stopped + "With a yes, it may do that from now on without asking. You can take it back in Permissions."}
    return {"title": f"Let {who} {does}?" if h["action"] else f"Let {who} carry on?", "free": False, "open": False, "once": True,
            "body": stopped + ("With a yes, it asks you again, one at a time." if h["action"] else "With a yes it works again, and is still watched.")}


def ask(cfg: dict, store, now: float | None = None) -> list[str]:
    """Put every hold that stops a goal to the person, once each. Called when one is made and once a minute, so a hold from before
    this was asked about, or one made while Bento was stopping, still reaches them."""
    from . import pursuit as pm
    now = time.time() if now is None else now
    rows, out = held(store), []
    if not rows:
        return out
    for p in pm.listing(store, "active"):
        what: dict[str, list[dict]] = {}
        for h in of_goal(store, p, rows):
            if can_yes(h):
                what.setdefault(h["what"], []).append(h)
        for w, hs in what.items():
            if _asked(store, p["id"], w, now):
                continue
            q = question(cfg, store, hs)
            out.append(pm.add_ask(store, p["id"], "hold", q["title"], q["body"], now=now,
                                  args=json.dumps({"what": w, "free": q["free"], "open": q["open"], "terms": q.get("terms") or "", "holds": [h["id"] for h in hs]})))
    return out


def _asked(store, pid: str, what: str, now: float) -> bool:
    """It is waiting already, or they said no to this today."""
    for r in store.db.execute("SELECT state, args, answered_at FROM pursuit_asks WHERE pid=? AND kind='hold' ORDER BY at DESC", (pid,)).fetchall():
        with contextlib.suppress(Exception):
            if json.loads(r["args"] or "{}").get("what") == what:
                return r["state"] == "waiting" or r["state"] == "refused" and now - (r["answered_at"] or 0) < DAY_S
    return False


def settle(store, hs: list[dict], free: bool = False, open_: bool = False, flow: str = "", via: str = "a question about it", remember: bool = True) -> list[str]:
    """The person said yes: take away why it asked, then let it go. The ids let go. `remember=False` only lets go: a lasting
    permission is written for a yes to a question that named it, never as part of something else."""
    from . import policy, pursuitfree
    if free and flow:
        pursuitfree.on(store, flow, open_, via)
    done = []
    for h in hs:
        if remember and not free and h["offer"]:
            with contextlib.suppress(Exception):
                policy.write_remembered(store, h["offer"], "always", via)
        if store.quarantine_release(h["id"], "once"):
            done.append(h["id"])
    return done


def answered(store, p: dict, args: dict, yes: bool) -> list[str]:
    """A goal's question about a hold was answered, on any face. A yes for the goal's code covers whoever of it is held for that now; any
    other yes covers only what the card named: somebody held since is a question of their own."""
    if not yes:
        return []
    hs = [h for h in of_goal(store, p) if can_yes(h) and h["what"] == args.get("what") and (args.get("free") or h["id"] in (args.get("holds") or []))]
    return settle(store, hs, bool(args.get("free")), bool(args.get("open")), p["flow"], "a question on its goal")


def drop_settled(store, now: float | None = None) -> int:
    """A question about a hold that was let go somewhere else (Permissions, the terminal) is no longer a question."""
    from . import pursuit as pm
    live, n = {(h["flow"], h["what"]) for h in held(store)}, 0
    for a in pm.asks(store):
        p = pm.get(store, a["pid"]) if a["kind"] == "hold" else None
        if p and (p["flow"], a["args"].get("what")) not in live:
            pm.drop_ask(store, a["id"], now)
            n += 1
    return n
