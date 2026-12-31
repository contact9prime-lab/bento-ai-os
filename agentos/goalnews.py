"""What a goal or a mission has to tell the person reaches their phone: Telegram and WhatsApp.

Asked for as "anything to do with the mission goals are also triggered via the channels. So that
should be done by default, and the user should get a setting to mute that". Before, only the
questions of a mission that works by itself went to a phone. Today's step, what Bento did, a goal
reached, a scheduled mission's result and a failure were in the Brief or a toast on the desktop.

One place decides it, from the records (Brief items, runs, a mission's own log). No feature sends
its own message. `due()` says what goes to one channel now, the server sends it, `sent()` writes
down that it did. Free of HTTP and asyncio.

  once      each piece of news goes to a channel once, written down BEFORE it is sent
  waking    nothing that can wait is sent at night (DAY)
  rolled up what one goal or mission did is one message, at most every ROLL_S
  HOUR_MAX  messages an hour on one channel, questions first
  no flood  a channel hears only what happened after it was first seen connected

The other notices Bento gives (a schedule's answer, a finished app, a linked team's message, an update) are
filed by notices.py and go through the same sending. What goes where is one grid, a kind by a channel, and
it is each account's own; whoever may manage an account may set it there too.

A goal or a mission may have a chat of its own on a channel (`places`): a group, so that several goals don't all
talk in the one chat. Asked for as "for different goals we should be able to assign different groups on the channels
to avoid flooding the place". It is only ever a chat of the account's own, checked again each time something is
sent (`due(chats=)`); one that is gone falls back to the person's own chat. Everyone there reads it, and only the
owner answers: buttons are the owner's on Telegram, and a number answers nothing outside their own WhatsApp chat.

GUI: Settings → Channels → What Bento tells you, and the bell on a goal's and a mission's page.
TUI: `bento channels news`, `bento channels news --place`. On the phone: /news, /mute, /unmute, /here and a button.
SUI: the page's. No agent tool changes it: a mission that could mute itself, or move where it talks, could go
wrong quietly.
"""
from __future__ import annotations

import contextlib
import datetime as dt
import json
import re
import time

from . import brief

KINDS = {
    "ask": "Questions from goals and missions",
    "step": "Today’s step for a goal",
    "done": "Finished work and results",
    "trouble": "What failed or fell behind",
    "reminder": "Reminders you asked for",
    "people": "People and machines asking for you",
    "note": "Notes from your agents and apps",
    "bento": "Updates and news about Bento",
}
HINTS = {
    "ask": "With the answers to tap, or a number on WhatsApp.",
    "step": "In the morning, with I did it and Not today.",
    "done": "Missions, schedules, apps you asked for, and long answers when you’ve left the page.",
    "trouble": "A mission, a schedule or a build that didn’t work, and anything put on hold.",
    "reminder": "Muting everything doesn’t stop these.",
    "people": "A message from a linked team, or a machine that wants to join.",
    "note": "What they send with a notice of their own.",
    "bento": "A new version, a suggestion, a machine that’s ready.",
}
#: What can be muted by itself, and how it is said.
MUTABLE = {"goal": "This goal", "mission": "This mission", "task": "This schedule", "app": "This app", "agent": "This agent", "team": "This team",
           "machine": "This machine", "bento": "This"}
CHANNELS = ("telegram", "whatsapp")
TITLES = {"telegram": "Telegram", "whatsapp": "WhatsApp"}
DAY = (8, 22)
DAY_S = 86400
ROLL_S = 7200
HOUR_MAX = 12
LONG_S = 300              # a run somebody started at the desk is told too when it took this long
TRIES = 4
#: How many goals and missions may have a chat of their own, and what a chat's id looks like on either channel.
PLACES_MAX = 60
_CHAT = re.compile(r"-?\d{3,24}")
#: Said wherever a chat is chosen, and under the first message that goes there.
PLACE_WORDS = "Everyone in that chat reads it. Only you can answer."
KEEP_S = 30 * DAY_S
BRIEF_SOON_S = 5400       # the scheduled Brief is about to say it
#: Where a run starts with somebody there: its answer is already in front of them.
WITH_YOU = ("chat", "telegram", "whatsapp", "tui", "api", "team")

SCHEMA = """
CREATE TABLE IF NOT EXISTS phone_news (
    id INTEGER PRIMARY KEY AUTOINCREMENT, ident TEXT, channel TEXT, ref TEXT DEFAULT '', kind TEXT DEFAULT '',
    at REAL, how TEXT DEFAULT 'sent', tries INTEGER DEFAULT 0, batch TEXT DEFAULT '', chat TEXT DEFAULT '',
    title TEXT DEFAULT '', words TEXT DEFAULT '', item TEXT DEFAULT '', opts TEXT DEFAULT '[]', UNIQUE(ident, channel)
);
CREATE INDEX IF NOT EXISTS phone_news_at ON phone_news(channel, at);
"""
_READY: set = set()


def ensure(store) -> None:
    key = (str(getattr(store, "path", "")), id(store.db))
    if key not in _READY:
        store.db.executescript(SCHEMA)
        store.db.commit()
        _READY.add(key)


# -- the setting ------------------------------------------------------------------------------

def conf(cfg: dict) -> dict:
    """The person's choice, every field checked. Absent is on, everywhere, for everything."""
    raw = (cfg or {}).get("phone_news")
    raw = raw if isinstance(raw, dict) else {}
    muted = []
    for m in raw.get("muted") or []:
        if isinstance(m, dict) and str(m.get("ref") or "").partition(":")[0] in MUTABLE and m["ref"] not in [x["ref"] for x in muted]:
            muted.append({"ref": str(m["ref"])[:140], "title": " ".join(str(m.get("title") or "").split())[:120]})
    until = raw.get("until")
    no = [f"{k}:{c}" for k in KINDS for c in CHANNELS if f"{k}:{c}" in (raw.get("no") or [])]
    places = []
    for p in raw.get("places") or []:
        if not isinstance(p, dict):
            continue
        ref, ch, chat = str(p.get("ref") or "")[:140], str(p.get("channel") or ""), str(p.get("chat") or "")
        if ref.partition(":")[0] in MUTABLE and ref.partition(":")[2] and ch in CHANNELS and _CHAT.fullmatch(chat) and not any(x["ref"] == ref and x["channel"] == ch for x in places):
            places.append({"ref": ref, "channel": ch, "chat": chat, "name": " ".join(str(p.get("name") or "").split())[:80],
                           "title": " ".join(str(p.get("title") or "").split())[:120]})
    return {"on": raw.get("on") is not False, "places": places[:PLACES_MAX],
            "off": [c for c in CHANNELS if c in (raw.get("off") or [])],
            "no": no, "quiet": [k for k in KINDS if all(f"{k}:{c}" in no for c in CHANNELS)],
            "muted": muted[:200], "pics": raw.get("pics") is not False,
            "until": float(until) if isinstance(until, (int, float)) and not isinstance(until, bool) else 0.0}


def wants(c: dict, kind: str, channel: str) -> bool:
    """Is this kind sent on this channel? The one cell of the grid, `c` from conf()."""
    return channel not in c["off"] and f"{kind}:{channel}" not in c["no"]


def place_of(c: dict, refs, channel: str) -> dict | None:
    """The chat of its own that one of these has on this channel: the closest first, so a mission's beats its goal's."""
    for ref in refs or ():
        hit = next((p for p in c["places"] if p["ref"] == ref and p["channel"] == channel), None)
        if hit:
            return hit
    return None


def morning(now: float) -> float:
    """The next morning anything is sent again."""
    t = dt.datetime.fromtimestamp(now)
    at = t.replace(hour=DAY[0], minute=0, second=0, microsecond=0)
    return (at if at > t else at + dt.timedelta(days=1)).timestamp()


def change(cfg: dict, patch: dict, now: float | None = None) -> str:
    """One change by a person, and what it did in words. ValueError says what isn't understood."""
    now = time.time() if now is None else now
    c, said = conf(cfg), []
    if "chat" in patch:                                # a chat of its own for one goal or mission, or back to the person's own
        ref, ch, chat = str(patch.get("ref") or ""), str(patch.get("channel") or ""), str(patch.get("chat") or "")
        title = " ".join(str(patch.get("title") or "").split())[:120]
        if ref.partition(":")[0] not in MUTABLE or not ref.partition(":")[2]:
            raise ValueError("name a goal, a mission, a schedule or an app")
        if ch not in CHANNELS:
            raise ValueError("the channel is telegram or whatsapp")
        if chat and not _CHAT.fullmatch(chat):
            raise ValueError("that isn’t a chat")
        was = next((p for p in c["places"] if p["ref"] == ref and p["channel"] == ch), None)
        rest = [p for p in c["places"] if p is not was]
        if chat and len(rest) >= PLACES_MAX:
            raise ValueError(f"at most {PLACES_MAX} goals and missions can have a chat of their own")
        name = " ".join(str(patch.get("name") or "").split())[:80]
        c["places"] = rest + ([{"ref": ref, "channel": ch, "chat": chat, "name": name, "title": title or (was or {}).get("title", "")}] if chat else [])
        what = title or (was or {}).get("title") or "It"
        cfg["phone_news"] = {k: v for k, v in c.items() if k != "quiet"}
        return (f"“{what}” tells you in {('“' + name + '”') if name else 'that chat'} on {TITLES[ch]} from now on. {PLACE_WORDS}" if chat
                else f"“{what}” tells you in your own {TITLES[ch]} chat again.")
    if "on" in patch:
        c["on"] = bool(patch["on"])
        if c["on"]:
            c["until"] = 0
        said.append("Bento tells you on your phone again." if c["on"] else
                    "Muted. Bento won’t message you. What waits for you stays in the Brief. Approvals, security and reminders you asked for still come.")
    if "pics" in patch:
        c["pics"] = bool(patch["pics"])
        said.append("A mission’s and a goal’s message comes with its picture." if c["pics"] else "Words only: no pictures with these messages. “Show me” still sends one.")
    if "until" in patch:
        c["until"] = morning(now) if patch["until"] == "morning" else 0
        said.append(f"Quiet until {clock(c['until'], now)}. What waits then comes after it." if c["until"] else "Not quiet any more.")
    ch = str(patch.get("channel") or "")
    if "channel" in patch and ch not in CHANNELS:
        raise ValueError("the channel is telegram or whatsapp")
    if "channel" in patch and "kind" not in patch:
        c["off"] = [x for x in c["off"] if x != ch] + ([] if patch.get("tell") else [ch])
        said.append(f"Bento {'also tells you' if patch.get('tell') else 'won’t message you'} on {TITLES[ch]}.")
    if "kind" in patch:
        k = str(patch["kind"])
        if k not in KINDS:
            raise ValueError("the kind is one of " + ", ".join(KINDS))
        cells = [f"{k}:{x}" for x in ([ch] if ch else CHANNELS)]
        c["no"] = [x for x in c["no"] if x not in cells] + ([] if patch.get("tell") else cells)
        where = TITLES[ch] if ch else "your phone"
        said.append(f"{KINDS[k]}: {'sent to' if patch.get('tell') else 'not sent to'} {where}.")
    if "ref" in patch:
        ref, title = str(patch["ref"] or ""), " ".join(str(patch.get("title") or "").split())[:120]
        if ref.partition(":")[0] not in MUTABLE or not ref.partition(":")[2]:
            raise ValueError("name a goal, a mission, a schedule or an app")
        was = next((m["title"] for m in c["muted"] if m["ref"] == ref), "")
        c["muted"] = [m for m in c["muted"] if m["ref"] != ref] + ([] if patch.get("tell") else [{"ref": ref, "title": title or was}])
        said.append(f"“{title or was or 'It'}” {'tells you on your phone again' if patch.get('tell') else 'won’t message you any more'}.")
    if not said:
        raise ValueError("nothing to change")
    cfg["phone_news"] = {k: v for k, v in c.items() if k != "quiet"}
    return " ".join(said)


def record(store, said: str, where: str, uid: str = "") -> None:
    """Each change is a row in the ledger, with where the person made it."""
    from . import users
    with contextlib.suppress(Exception):
        store.audit_add(uid=uid or users.current() or "", principal_kind="user", principal_id="", surface=where.lower(), action="phone_news.write",
                        resource="phone:news", effect="allow", rule="person", reason=said[:300], outcome="ok")


def clock(at: float, now: float) -> str:
    t, n = dt.datetime.fromtimestamp(at), dt.datetime.fromtimestamp(now)
    day = "" if t.date() == n.date() else "tomorrow " if (t.date() - n.date()).days == 1 else t.strftime("%d %b ")
    return day + t.strftime("%H:%M")


def view(cfg: dict, phones: list | None = None, now: float | None = None, theirs: bool = False) -> dict:
    """The setting for a page or a terminal. `theirs`: it is somebody else's, seen by an admin, who may change what
    is sent but isn't shown what that person's goals and schedules are called."""
    now = time.time() if now is None else now
    c = conf(cfg)
    c["until"] = c["until"] if c["until"] > now else 0
    muted = [{**m, "what": MUTABLE[m["ref"].partition(":")[0]]} for m in c["muted"]]
    places = [{**p, "what": MUTABLE[p["ref"].partition(":")[0]], "where": TITLES[p["channel"]]} for p in c["places"]]
    return {**c, "muted": [] if theirs else muted, "muted_n": len(muted), "places": [] if theirs else places, "places_n": len(places),
            "kinds": [{"id": k, "title": w, "hint": HINTS[k], "on": k not in c["quiet"], "cells": {x: f"{k}:{x}" not in c["no"] for x in CHANNELS}} for k, w in KINDS.items()],
            "until_words": clock(c["until"], now) if c["until"] else "",
            "channels": [{**{k: p[k] for k in ("id", "title", "connected", "why")}, "on": p["id"] not in c["off"]} for p in phones or []]}


def words(cfg: dict, now: float | None = None) -> str:
    """The setting in a few lines, for a phone and the terminal."""
    v = view(cfg, now=now)
    if not v["on"]:
        return "🔕 Bento doesn’t message you by itself. /unmute turns it back on. What waits for you is in the Brief."
    out = [f"🔕 Quiet until {v['until_words']}. /unmute ends it now." if v["until"] else
           "🔔 Bento messages you: questions, today’s step, what’s finished or failed, reminders, people who ask for you, notes from your agents and its own news. "
           "Nothing that can wait comes at night."]
    for k in v["kinds"]:
        no = [TITLES[c] for c in CHANNELS if not k["cells"][c]]
        if no:
            out.append(f"Not sent{'' if len(no) == len(CHANNELS) else ' to ' + no[0]}: {k['title']}.")
    if not v["pics"]:
        out.append("Words only, no pictures. /unmute pictures brings them back.")
    if v["off"]:
        out.append("Nothing goes to " + " or ".join(TITLES[c] for c in v["off"]) + ".")
    if v["places"]:
        out.append("In a chat of their own: " + "; ".join(f"“{p['title'] or p['ref']}” in “{p['name'] or p['chat']}” on {p['where']}" for p in v["places"][:8])
                   + ". /here with a name, said in a chat, moves one there. /here not with its name brings it back to you.")
    if v["muted"]:
        out.append("Muted: " + "; ".join(f"“{m['title'] or m['ref']}”" for m in v["muted"][:8]) + ". /unmute with its name brings one back.")
    else:
        out.append("/mute stops it all, /mute today until the morning, /mute results for one kind, /mute with a name only that one. "
                   "Add “on whatsapp” or “on telegram” for one phone.")
    return "\n".join(out)


KIND_WORDS = {"questions": "ask", "question": "ask", "steps": "step", "step": "step", "results": "done", "result": "done",
              "problems": "trouble", "problem": "trouble", "failures": "trouble", "finished": "done", "reminders": "reminder", "people": "people", "messages": "people",
              "requests": "people", "notes": "note", "updates": "bento", "news": "bento"}


def find(store, said: str) -> dict | None:
    """The goal or mission somebody named, or None when none or several fit."""
    want = " ".join(str(said or "").lower().replace("“", "").replace("”", "").split())
    if len(want) < 2:
        return None
    all_ = things(store) + _named(store)
    for test in (lambda t: t == want, lambda t: t.startswith(want), lambda t: want in t):
        hit = [x for x in all_ if test(x["title"].lower()) or test(x["ref"].partition(":")[2].lower())]
        refs = {x["ref"] for x in hit}
        if len(refs) == 1:
            return hit[0]
        # a goal Bento works on has a mission of the same name: they are one thing to the person, and the goal is it
        whole = [r for r in refs if r.startswith("goal:")]
        if len(whole) == 1:
            with contextlib.suppress(Exception):
                own = {"mission:" + r["flow"] for r in store.db.execute("SELECT flow FROM pursuits WHERE goal_id=?", (whole[0][5:],)).fetchall()}
                if refs - {whole[0]} <= own:
                    return next(x for x in hit if x["ref"] == whole[0])
        if hit:
            return None
    return None


def _named(store) -> list[dict]:
    """What messaged them lately and can be muted by name: a schedule, an app, an agent."""
    ensure(store)
    return [{"ref": r["ref"], "title": r["title"]} for r in store.db.execute("SELECT ref, title, MAX(at) FROM phone_news WHERE how='sent' AND title<>'' GROUP BY ref").fetchall()
            if r["ref"].partition(":")[0] in MUTABLE and r["ref"].partition(":")[0] not in ("goal", "mission")]


def things(store) -> list[dict]:
    """Every open goal and every mission, as {ref, title}."""
    from . import goals, pursuit
    goals.ensure(store)
    pursuit.ensure(store)
    ps = {r["flow"]: r["title"] for r in store.db.execute("SELECT flow, title FROM pursuits").fetchall()}
    return ([{"ref": "goal:" + g["id"], "title": g["title"]} for g in goals.listing(store) if g["state"] in ("active", "paused")]
            + [{"ref": "mission:" + f["name"], "title": ps.get(f["name"]) or flow_title(f)} for f in store.list_flows()])


def command(cfg: dict, store, text: str, now: float | None = None) -> tuple[str, dict] | None:
    """/news, /mute …, /unmute … from the owner's phone: (what to say, the change or {}). None when it isn't one."""
    head, _, rest = str(text or "").strip().partition(" ")
    head, rest = head.lower().partition("@")[0], " ".join(rest.split())
    if head not in ("/news", "/mute", "/unmute"):
        return None
    if head == "/news":
        return words(cfg, now), {}
    tell, low, ch = head == "/unmute", rest.lower(), ""
    for c in CHANNELS:                                 # "results on whatsapp"
        if low.endswith(" on " + c):
            ch, low, rest = c, low[:-len(c) - 4].strip(), rest[:-len(c) - 4].strip()
    if not ch and (not low or low in ("all", "everything")):
        patch = {"on": tell}
    elif not tell and low in ("today", "tonight", "for today", "until tomorrow"):
        patch = {"until": "morning"}
    elif low in ("pictures", "picture", "photos", "images"):
        patch = {"pics": tell}
    elif low in KIND_WORDS:
        patch = {"kind": KIND_WORDS[low], "tell": tell, **({"channel": ch} if ch else {})}
    elif ch and low in ("all", "everything"):
        patch = {"channel": ch, "tell": tell}
    elif low in CHANNELS:
        patch = {"channel": low, "tell": tell}
    else:
        hit = find(store, rest) or next(({"ref": m["ref"], "title": m["title"]} for m in conf(cfg)["muted"] if low in m["title"].lower()), None)
        if not hit:
            return f"I can’t tell what “{rest[:60]}” is. Say a goal’s, mission’s or schedule’s name as it’s written in Bento, a kind like results or updates, or /mute alone for all of it.", {}
        patch = {**hit, "tell": tell}
    said = change(cfg, patch, now)
    if patch.get("on") is False or patch.get("until"):
        said += " /unmute brings it back."
    elif tell and patch.get("on") and conf(cfg)["muted"]:
        said += " Still muted: " + "; ".join(f"“{m['title']}”" for m in conf(cfg)["muted"][:6]) + "."
    return said, patch


def chats_known(cfg: dict, store) -> list[dict]:
    """The chats of this account a goal could talk in, read from its settings and its store with no bridge: for the
    terminal, which has none. [{channel, chat, name, kind}] without the person's own. The server asks its bridges
    (phoneforward.targets), which also know whether a chat can be written to right now."""
    out = []
    with contextlib.suppress(Exception):
        t = cfg.get("telegram") or {}
        rows = store.tg_list_chats()
        groups = t.get("groups")
        groups = any(c.get("allowed") and (c.get("type") or "private") != "private" for c in rows) if groups is None else bool(groups)
        for c in rows:
            private = (c.get("type") or "private") == "private"
            if c["chat_id"] != (t.get("owner_chat_id") or 0) and c.get("allowed") and (private or groups):
                out.append({"channel": "telegram", "chat": str(c["chat_id"]), "kind": "person" if private else "group",
                            "name": c.get("title") or (("@" + c["username"]) if c.get("username") else str(c["chat_id"]))})
    with contextlib.suppress(Exception):
        w = cfg.get("whatsapp") or {}
        for c in store.wa_list_chats():
            if str(c["wa_id"]) != str(w.get("owner_wa_id") or "") and c.get("allowed"):
                out.append({"channel": "whatsapp", "chat": str(c["wa_id"]), "kind": "person", "name": c.get("name") or ("+" + str(c["wa_id"]))})
    return out


def here(cfg: dict, store, text: str, channel: str, chat: str, name: str = "", own: bool = False) -> tuple[str, dict] | None:
    """/here from the owner, said in the chat it is about: (what to say, the change or {}). None when it isn't one.
    `/here` alone says what talks in this chat, `/here Name` sends that goal's or mission's news to it, and
    `/here not Name` brings it back to the person's own chat. Said in their own chat, it brings one back too."""
    head, _, rest = str(text or "").strip().partition(" ")
    if head.lower().partition("@")[0] != "/here":
        return None
    rest, c = " ".join(rest.split()), conf(cfg)
    if not rest:
        has = [p for p in c["places"] if p["channel"] == channel and p["chat"] == str(chat)]
        if own:
            away = [p for p in c["places"] if p["channel"] == channel]
            return ("This is your own chat: everything comes here unless it has a chat of its own."
                    + (" Elsewhere: " + "; ".join(f"“{p['title'] or p['ref']}” in “{p['name'] or p['chat']}”" for p in away[:8]) + "." if away else "")
                    + " Say /here with a goal’s name in a group to move its news there."), {}
        return (("Here: " + "; ".join(f"“{p['title'] or p['ref']}”" for p in has[:8]) + ". /here not with a name sends one back to your own chat." if has
                 else "Nothing has this chat as its own yet. /here with a goal’s or a mission’s name sends its news here.") + " " + PLACE_WORDS), {}
    back = rest.lower().startswith("not ") or own
    said = rest[4:].strip() if rest.lower().startswith("not ") else rest
    hit = find(store, said) or next(({"ref": p["ref"], "title": p["title"]} for p in c["places"] if said.lower() in p["title"].lower()), None)
    if not hit or hit["ref"].partition(":")[0] not in ("goal", "mission"):
        return f"I can’t tell what “{said[:60]}” is. Say a goal’s or a mission’s name as it’s written in Bento.", {}
    patch = {"ref": hit["ref"], "title": hit["title"], "channel": channel, "chat": "" if back else str(chat), "name": name}
    return change(cfg, patch), patch


# -- the news ----------------------------------------------------------------------------------

def _plain(v, n: int, lines: bool = False) -> str:
    from . import teamlink
    t = teamlink.plain(v, n * 4, newlines=lines)
    t = "\n".join(" ".join(x.split()) for x in t.split("\n")).strip() if lines else " ".join(t.split())
    if len(t) <= n:
        return t
    cut = max(t.rfind("\n", n // 2, n), t.rfind(". ", n // 2, n) + 1, 0) or t.rfind(" ", 0, n)
    return t[:cut if cut > 0 else n].rstrip() + (" …" if lines else "…")


def flow_title(f: dict) -> str:
    from . import jobs
    rid = f.get("job") or ""
    return _plain(jobs.BY_ID[rid].title if rid in jobs.BY_ID else f.get("description") or f["name"], 80)


def _opts(item: dict, kind: str) -> list:
    """The answers a phone can give with one tap: [words, action, choice]."""
    if item["kind"] == "decide":
        got = [[str(o)[:60], "decide", str(o)] for o in item.get("options") or ["Yes", "No"]][:4]
        # Telegram cuts a button's answer at 64 bytes: then it is said in words instead
        return got if all(len(f"br:{item['id']}:decide:{o[2]}".encode()) <= 64 for o in got) else []
    if kind == "step":
        return [["I did it", "done", ""], ["Not today", "later", ""]]
    if (item.get("source") or {}).get("type") in ("goal", "mission"):
        return []                                    # an open question: its answer is words
    return [["Done", "done", ""], ["Later", "later", ""]]


def _items(store, now: float) -> list[dict]:
    """Goals' and missions' Brief items of the last day that say something new."""
    from . import goals, pursuit
    out = []
    ps = {r["id"]: dict(r) for r in store.db.execute("SELECT id, flow, title, goal_id, tainted FROM pursuits").fetchall()}
    flows = {f["name"]: f for f in store.list_flows()}
    for i in store.brief_items(limit=400):
        at, key, src = i.get("updated_at") or 0, str(i.get("key") or ""), i.get("source") or {}
        if at < now - DAY_S or i["state"] not in ("open", "later"):
            continue
        base = {"item": i["id"], "at": at, "title": i["title"], "text": _plain(i.get("body"), 700, True), "urgent": False, "run": "", "own": True}
        if i["mission"] == goals.MISSION:
            g = goals.get(store, src.get("goal") or "")
            if not g:
                continue
            s = store.db.execute("SELECT due FROM goal_steps WHERE id=?", (src.get("ref") or "",)).fetchone()
            kind = ("done" if key.startswith("goalwork:") else "trouble" if key.startswith("goalfail:")
                    else "step" if key.startswith("goal:") and i["kind"] == "needs_you" else "ask")
            tail = f"For your goal: {g['title']}"
            if kind == "step":
                base["text"] = _plain(str(i.get("body") or "").split(tail)[0], 700, True)
            out.append({**base, "ident": f"{key}:{s['due'] if s else ''}:{i['title'][:80]}", "kind": kind, "refs": ["goal:" + g["id"]], "of": g["title"], "mark": "🎯",
                        "opts": _opts(i, kind) if kind in ("ask", "step") else []})
        elif key.startswith("mission:"):
            a = pursuit.ask_get(store, key.partition(":")[2])
            p = ps.get(src.get("mission") or "")
            if not a or not p:
                continue
            choices = [str(c) for c in a["args"].get("choices") or []][:4]
            opts = _opts(i, "ask")
            if choices and not opts:
                base["text"] = (base["text"] + "\nFor example: " + "; ".join(choices)).strip()
            out.append({**base, "ident": key + ":" + a["state"], "kind": "ask", "refs": _refs(p), "of": p["title"], "mark": "🏳️", "opts": opts,
                        "urgent": a["kind"] == "action", "soon": a["kind"] == "more", "own": not (p["tainted"] or a["taint"])})
        elif i["mission"] == "standby" and i["kind"] in brief.ASKS:
            out.append({**base, "ident": f"standby:{key}", "kind": "ask", "refs": ["bento:standby"], "of": "Cloud standby", "mark": "☁️", "opts": []})
        elif i["mission"] in flows and i["kind"] in brief.ASKS and not key.startswith("missionend:"):
            f = flows[i["mission"]]
            out.append({**base, "ident": f"{i['mission']}:{key}:{i['title'][:80]}", "kind": "ask", "refs": ["mission:" + f["name"]], "of": flow_title(f), "mark": "🏳️",
                        "opts": _opts(i, "ask"), "run": i.get("run_id") or "", "urgent": key.startswith("parked:"), "own": False})
    return out


def _refs(p: dict) -> list:
    return ["mission:" + p["flow"], *(["goal:" + p["goal_id"]] if p.get("goal_id") else [])]


BAD = {"error": "It didn’t work", "timeout": "It ran out of time", "denied": "It wasn’t allowed to finish", "interrupted": "It was cut off when Bento stopped",
       "partial": "It finished only part of it"}


def _runs(store, now: float, own_flows: set) -> list[dict]:
    """Missions that ran without somebody waiting for the answer."""
    rows = store.db.execute("SELECT id, ref, flow, status, output, fault, origin_surface, started_at, finished_at FROM fabric_runs WHERE kind='flow' AND finished_at>? "
                            "AND COALESCE(parent_run,'')='' AND status NOT IN ('running','parked','skipped','cancelled') ORDER BY finished_at", (now - DAY_S,)).fetchall()
    out = []
    for r in rows:
        f = store.get_flow(r["flow"] or r["ref"])
        where = r["origin_surface"] or "gui"
        if not f or f["name"] in own_flows or where in WITH_YOU or (where == "gui" and (r["finished_at"] or 0) - (r["started_at"] or 0) < LONG_S):
            continue
        ok = r["status"] == "ok"
        text = _plain(r["output"], 1200, True) if r["output"] and (ok or r["status"] == "partial") else ""
        if not ok:
            text = "\n".join(x for x in (BAD.get(r["status"], "It ended: " + str(r["status"])) + (". " + _plain(r["fault"], 300) if r["fault"] else "."), text) if x)
        out.append({"ident": "run:" + r["id"], "kind": "done" if ok else "trouble", "refs": ["mission:" + f["name"]], "of": flow_title(f), "mark": "🏳️",
                    "title": "", "text": text or "Finished, with nothing to show.", "at": r["finished_at"], "item": "", "opts": [], "urgent": False, "run": r["id"], "own": False,
                    "skip": [s.get("kind") for s in f.get("sinks") or []]})
    return out


def _log(store, now: float) -> list[dict]:
    """What a mission that works by itself did, what went wrong, and its end."""
    out = []
    for r in store.db.execute("SELECT l.id, l.at, l.kind, l.text, p.id AS pid, p.flow, p.title, p.goal_id, p.tainted, p.state FROM pursuit_log l JOIN pursuits p ON p.id=l.pid "
                              "WHERE l.at>? AND l.kind IN ('result','limit','gap','end','plan') ORDER BY l.id", (now - DAY_S,)).fetchall():
        t = str(r["text"] or "")
        if r["kind"] == "end" and t.partition(". ")[2].startswith("You "):
            continue                                   # they did it themselves
        if r["kind"] == "plan":                        # its plan, or a better one: how it thinks stays on its page
            if not t.startswith(("The plan: ", "It works a better way now: ", "It works another way now: ")):
                continue
            t = "Its plan is ready. " + t[10:] if t.startswith("The plan: ") else t
        bad = r["kind"] in ("limit", "gap") or t.startswith(("Didn't work", "Not finished", "It didn't work"))
        out.append({"ident": f"log:{r['pid']}:{r['id']}", "kind": "trouble" if bad else "done", "refs": _refs(dict(r)), "of": r["title"], "mark": "🏁" if r["kind"] == "end" else "🏳️",
                    "title": "", "text": _plain(t, 400), "at": r["at"], "item": "", "opts": [], "urgent": False, "run": "", "own": not r["tainted"], "final": r["kind"] == "end",
                    **({"roll": 0} if r["kind"] == "limit" else {})})           # it has stopped: that isn't kept for the next round-up
    return out


def news(store, now: float | None = None) -> list[dict]:
    """Everything of the last day a phone could be told, oldest first."""
    from . import goals, pursuit
    now = time.time() if now is None else now
    goals.ensure(store)
    pursuit.ensure(store)
    own = {r["flow"] for r in store.db.execute("SELECT flow FROM pursuits").fetchall()}
    runs, items = _runs(store, now, own), _items(store, now)
    byrun = {r["run"]: r for r in runs}
    out = []
    for i in items:
        r = byrun.get(i["run"]) if i["run"] else None
        if r and not i["urgent"]:
            r.setdefault("asks", []).append(i)         # one message for the run, with its items in it
            continue
        if i["run"] and not i["urgent"]:
            row = store.db.execute("SELECT status, origin_surface FROM fabric_runs WHERE id=?", (i["run"],)).fetchone()
            if row and (row["status"] == "running" or (row["origin_surface"] or "gui") in (*WITH_YOU, "gui")):
                continue                               # it comes with the run's end, or they were there
        out.append(i)
    for r in runs:
        if r.get("asks"):
            r["kind"] = "ask"
    from . import notices
    return sorted(out + runs + _log(store, now) + notices.rows(store, now - DAY_S), key=lambda x: x["at"])


# -- what goes to one channel now ----------------------------------------------------------------

#: What is read last is what they answer: news first, questions at the end.
ORDER = ("bento", "note", "done", "trouble", "people", "reminder", "step", "ask")


def _since(store, channel: str, now: float) -> float:
    r = store.db.execute("SELECT at FROM phone_news WHERE ident='since' AND channel=?", (channel,)).fetchone()
    if r:
        return r["at"]
    first = now - 120                                  # what was filed in the same minute the phone was connected counts
    store.db.execute("INSERT INTO phone_news (ident, channel, at, how) VALUES ('since',?,?,'since')", (channel, first))
    store.db.commit()
    return first


def _put(store, n: dict, channel: str, how: str, now: float, batch: str = "", chat: str = "", said: str = "") -> None:
    store.db.execute("INSERT INTO phone_news (ident, channel, ref, kind, at, how, batch, chat, title, words, item, opts) VALUES (?,?,?,?,?,?,?,?,?,?,?,?) "
                     "ON CONFLICT(ident, channel) DO UPDATE SET at=excluded.at, how=excluded.how, batch=excluded.batch, chat=excluded.chat, words=excluded.words, "
                     "item=excluded.item, opts=excluded.opts, tries=phone_news.tries+1",
                     (n["ident"], channel, n["refs"][0], n["kind"], now, how, batch, chat, n["of"], said, n["item"], json.dumps(n["opts"])))


def told(store, channel: str, items: list, now: float | None = None) -> None:
    """The Brief just said these there (server._brief_deliver), so they aren't said twice."""
    ensure(store)
    now = time.time() if now is None else now
    ids = {i["id"] for i in items}
    for n in news(store, now):
        if n["item"] in ids:
            _put(store, n, channel, "brief", now)
    store.db.commit()


def due(cfg: dict, store, channel: str, chat: str = "", now: float | None = None, numbers: bool = True, chats: dict | None = None) -> list[dict]:
    """The messages that go to this channel now, each claimed. {batch, text, rows, opts, kind, to, own}. `numbers` is off
    while an approval waits on a linked WhatsApp, where a typed 1 already means yes to that.

    `chat` is the person's own. `chats` is every chat of this account something may be sent to on this channel right
    now, {id: {kind, name, ready}} (phoneforward.targets, looked up by the server each time). A goal's or a mission's
    own chat is used only while it is one of them. Without it, or once that chat is gone, the news comes to `chat`:
    it is never lost and never sent to a chat the account can't use."""
    ensure(store)
    now = time.time() if now is None else now
    c, since = conf(cfg), _since(store, channel, now)
    mine = str(chat)

    def where(n: dict) -> tuple:
        p = place_of(c, n["refs"], channel)
        ok = p and p["chat"] != mine and ((chats or {}).get(p["chat"]) or {}).get("ready")
        return (p["chat"], False) if ok else (mine, True)
    if c["until"] > now:
        return []
    hour = dt.datetime.fromtimestamp(now).hour
    awake = DAY[0] <= hour < DAY[1]
    have = {r["ident"]: r for r in store.db.execute("SELECT ident, at, how, tries FROM phone_news WHERE channel=?", (channel,)).fetchall()}
    muted = {m["ref"] for m in c["muted"]}
    closed = _company_off(cfg, store)
    ready, waits = [], channel == "telegram" and _brief_soon(cfg, now)
    for n in news(store, now):
        was = have.get(n["ident"])
        if n["at"] < since:
            continue
        if was and not (was["how"] == "failed" and was["tries"] < TRIES and now > was["at"] + 120 * 3 ** was["tries"]):
            continue
        if not c["on"] or not wants(c, n["kind"], channel) or muted & set(n["refs"]) or (closed & set(n["refs"]) and n["kind"] in ("done", "trouble")) or channel in n.get("skip", ()):
            _put(store, n, channel, "muted", now)
            for a in n.get("asks", ()):
                _put(store, a, channel, "muted", now)
            continue
        if not n["urgent"] and (not awake or (waits and n["kind"] in ("ask", "step") and not n.get("asks") and not n.get("soon"))):
            continue
        to, own = where(n)
        ready.append({**n, "_to": to, "_own": own})
    # an hour's most is each chat's own: a busy goal in its group never uses up what the person's own chat may hear
    used = {r["chat"]: r["n"] for r in store.db.execute("SELECT chat, COUNT(DISTINCT batch) n FROM phone_news WHERE channel=? AND how='sent' AND at>? GROUP BY chat", (channel, now - 3600)).fetchall()}
    out = []
    groups = [[n] for n in ready if n["kind"] == "ask"]
    steps: dict = {}
    for n in ready:
        if n["kind"] == "step":                        # the morning's steps are one message in each chat they go to
            steps.setdefault(n["_to"], []).append(n)
    groups += list(steps.values())
    rest: dict = {}
    for n in ready:
        if n["kind"] not in ("ask", "step"):
            rest.setdefault((n["refs"][0], n["_to"]), []).append(n)
    for (ref, _to), ns in rest.items():
        got = store.db.execute("SELECT MAX(at) t, COUNT(DISTINCT CASE WHEN at>? THEN batch END) n FROM phone_news WHERE channel=? AND ref=? AND how='sent' AND kind NOT IN ('ask','step')",
                               (now - 3600, channel, ref)).fetchone()
        full = ns[-1].get("hour") and got["n"] >= ns[-1]["hour"]
        if (now - (got["t"] or 0) >= min(n.get("roll", ROLL_S) for n in ns) and not full) or any(n.get("final") for n in ns):
            groups.append(ns)
    # questions go first when the hour is nearly full, and are sent last, so what waits for them is what they read last
    keep = []
    for g in groups:
        to = g[0]["_to"]
        if used.get(to, 0) < HOUR_MAX:
            used[to] = used.get(to, 0) + 1
            keep.append(g)
    go = sorted(keep, key=lambda g: ORDER.index(g[0]["kind"]))
    asks = [k for k, g in enumerate(go) if g[0]["_own"] and any(n["opts"] or any(a["opts"] for a in n.get("asks", ())) for n in g)]
    for k, g in enumerate(go):
        to, own = g[0]["_to"], g[0]["_own"]
        group = not own and ((chats or {}).get(to) or {}).get("kind") == "group"
        # one message at a time may be answered with a number: two that both offer a 1 would take the wrong answer.
        # And never in a chat that isn't the person's own: a number there would be somebody else's yes
        if channel != "telegram" and (not numbers or not own or (k in asks and k != asks[-1])):
            g = [{**n, "opts": [], **({"asks": [{**a, "opts": []} for a in n["asks"]]} if n.get("asks") else {})} for n in g]
        m = _message(g, channel, store, own)
        if not own and not (channel == "telegram" and group):
            m = {**m, "rows": [], "opts": []}          # buttons are the owner's, and the owner isn't in somebody else's private chat
        batch = f"{int(now * 1000)}-{len(out)}"
        for n in g:
            _put(store, n, channel, "sent", now, batch, to, m["heard"])
            for a in n.get("asks", ()):
                _put(store, a if len(n["asks"]) == 1 else {**a, "opts": []}, channel, "sent", now, batch, to, "")
        out.append({**m, "batch": batch, "look": _look(store, g), "to": to, "own": own, "buttons": own or (channel == "telegram" and group)})
    store.db.execute("DELETE FROM phone_news WHERE at<? AND ident<>'since'", (now - KEEP_S,))
    store.db.commit()
    for m in out:
        if not m.pop("buttons"):
            continue
        r = store.db.execute("SELECT id FROM phone_news WHERE batch=? AND channel=? ORDER BY id LIMIT 1", (m["batch"], channel)).fetchone()
        mute = {"text": "🔕 Mute", "callback_data": f"mn:{r['id']}:ask"}
        # beside two short answers, on a row of its own under anything longer
        m["rows"] = [[*m["rows"][0], {**mute, "text": "🔕"}]] if m["kind"] == "step" and len(m["rows"]) == 1 else [*m["rows"], [mute]]
    return out


def _look(store, g: list) -> dict | None:
    """Whose room to show with this message (workroom.py): the mission it is about, or the goal. The morning's steps go
    without: one line a day is enough."""
    from . import pursuit
    n = g[0]
    if n["kind"] == "step" or n.get("notice"):
        return None
    for ref in n["refs"]:
        kind, _, name = str(ref).partition(":")
        if kind == "mission":
            r = store.db.execute("SELECT id FROM pursuits WHERE flow=?", (name,)).fetchone() if pursuit else None
            if r:
                return {"kind": "mission", "id": r["id"], "shot": "you" if n["kind"] == "ask" else "room"}
        elif kind == "goal" and len(g) == 1:
            return {"kind": "goal", "id": name, "shot": "room"}
    return None


def _company_off(cfg: dict, store) -> set:
    """Missions of a company whose Brief the person switched off: they asked it not to come to them."""
    from . import company
    with contextlib.suppress(Exception):
        off = {str(x).lower() for x in company.brief_off(cfg)}
        if off:
            whose = company.of_mission(cfg, store)
            return {"mission:" + f["name"] for f in store.list_flows() if str(whose(f["name"]) or "").lower() in off}
    return set()


def failed(store, channel: str, batch: str, now: float | None = None) -> None:
    """It didn't get there: tried again a few times, a little later each time."""
    store.db.execute("UPDATE phone_news SET how='failed', at=? WHERE channel=? AND batch=?", (time.time() if now is None else now, channel, batch))
    store.db.commit()


def _brief_soon(cfg: dict, now: float) -> bool:
    """The scheduled Brief is about to go to Telegram, or is being made: it says what waits, once."""
    s = brief.schedule(cfg)
    if not s.get("telegram") or s.get("on") is False:
        return False
    nxt = brief.next_at(s, now)
    return bool(brief.due_at(s, now)) or bool(nxt and nxt - now < BRIEF_SOON_S) or 0 <= now - (s.get("last_at") or 0) < 600


def _numbered(opts: list) -> str:
    return "\n".join(f"{n}. {o[0]}" for n, o in enumerate(opts, 1))


#: Under a question or a step that went to a chat other people read.
ONLY_OWNER = "Only the person whose goal this is can answer."


def hello(title: str) -> str:
    """The first thing said in a chat that becomes a goal's or a mission's own. It is how a chat the bot can't
    write to is found out when it is chosen, and how everyone there learns what will be said."""
    return f"🎯 “{' '.join(str(title or '').split())[:120] or 'A goal'}” tells its news here from now on. {ONLY_OWNER}"


def _message(g: list, channel: str, store, own: bool = True) -> dict:
    """One message. Its words, Telegram's buttons, and what a WhatsApp number would mean. `own` is false in a chat
    that isn't the person's own, where it says who can answer instead of how."""
    n, tg = g[0], channel == "telegram"
    if n.get("asks"):
        items = [x for x in (store.brief_get(a["item"]) for a in n["asks"]) if x]
        opts = [[*o, items[0]["id"]] for o in n["asks"][0]["opts"]] if len(items) == 1 else []
        text = f"{n['mark']} {n['of']}\n\n" + brief.digest(items).partition("\n")[2].strip()
        if not own:
            text = text.replace("Answer with a button below (✓ done, ⏸ later, or a choice), or open the Brief.", ONLY_OWNER)
            text += "" if ONLY_OWNER in text else "\n\n" + ONLY_OWNER
        elif not tg:
            text = text.replace("Answer with a button below (✓ done, ⏸ later, or a choice), or open the Brief.",
                                "Answer here in your own words, or open the Brief.") + ("\n\nReply with a number:\n" + _numbered(opts) if opts else "")
        return {"text": text, "rows": brief.telegram_rows(items), "opts": opts, "kind": "ask", "heard": ""}
    if n["kind"] == "ask":
        opts = [[*o, n["item"]] for o in n["opts"]]
        how = ("Tap an answer, or say it in your own words." if opts and tg else "Reply with a number, or in your own words:\n" + _numbered(opts) if opts
               else "Answer here in your own words, or ask me anything about it.")
        how = how if own else ONLY_OWNER
        return {"text": f"{n['mark']} {n['of']}\n\n{n['title']}" + (f"\n{n['text']}" if n["text"] and n["text"] != n["title"] else "") + "\n\n" + how,
                "rows": [[{"text": o[0], "callback_data": f"br:{n['item']}:{o[1]}" + (f":{o[2]}" if o[2] else "")}] for o in opts], "opts": opts, "kind": "ask",
                "heard": f"You asked them, for “{n['of']}” ({n['refs'][0]}): " + (f"“{_plain(n['title'], 300)}”" if n["own"] else "a question; read it with mission_status")}
    if n["kind"] == "step":
        one = len(g) == 1
        lines, rows, opts = [], [], []
        for k, s in enumerate(g, 1):
            lines.append((f"{s['mark']} {s['of']}\n\nToday: {s['title']}" if one else f"{k}. {s['title']}\n   For {s['of']}") + (f"\n{s['text']}" if s["text"] and one else ""))
            rows.append([{"text": o[0] if one else f"{k}: {o[0]}", "callback_data": f"br:{s['item']}:{o[1]}"} for o in s["opts"]])
            opts += [[o[0] if one else f"{o[0]}: {_plain(s['title'], 50)}", *o[1:], s["item"]] for o in s["opts"]]
        text = ("" if one else "🎯 Today, for your goals\n\n") + ("\n\n" if one else "\n").join(lines)
        text += "\n\n" + ONLY_OWNER if not own else "\n\nTell me how it went, or ask for help with it." if tg else "\n\nReply with a number, or tell me how it went:\n" + _numbered(opts) if opts else "\n\nTell me how it went, in your own words."
        return {"text": text, "rows": rows, "opts": opts, "kind": "step",
                "heard": "You told them today’s step: " + "; ".join(f"“{_plain(s['title'], 160)}” for “{s['of']}” ({s['refs'][0]})" for s in g)}
    if n.get("notice"):
        shown = g[-4:]
        text = "\n\n".join(f"{x['mark']} {x['of']}\n{chr(10) if len(g) == 1 else ''}{_plain(x['text'], 1200 if len(g) == 1 else 260, True)}" for x in shown)
        more = f"\n\nAnd {len(g) - len(shown)} more in Bento." if len(g) > len(shown) else ""
        last, ref = g[-1], g[-1]["refs"][0]
        what = {"task": f"what the schedule “{last['of']}” found ({ref}); past_chats has it", "chat": f"the answer to “{last['of']}” (conversation {ref[5:]}); past_chats has it"}.get(
            ref.partition(":")[0], f"“{last['of']}: {_plain(last['text'], 300)}”" if last["own"] else f"a notice about {ref}, in somebody else's words")
        return {"text": text + more, "rows": [], "opts": [], "kind": last["kind"], "heard": "You passed on " + what}
    end = next((x for x in g if x.get("final")), None)
    last = g[-1]
    if last["run"]:                                    # a mission's result: the newest in full, the others counted
        more = len(g) - 1
        body = last["text"] + (f"\n\nIt ran {more} more time{'s' if more > 1 else ''} since I last told you. They’re in Missions, History." if more else "")
    else:
        rows_ = [x for x in g if x is not end][-(3 if end else 4):]
        lines = [(("⚠️ " if x["kind"] == "trouble" else "✅ ") + ((x["title"] + ("\n" + x["text"] if x["text"] else "")) if x["title"] else x["text"])) for x in rows_]
        hidden = len(g) - len(rows_) - (1 if end else 0)
        body = "\n\n".join(([end["text"]] if end else []) + lines) + (f"\n\nAnd {hidden} more on its page." if hidden else "")
    mark = end["mark"] if end else last["mark"]
    said = "Bento finished something there" if not all(x["own"] for x in g) else "“" + _plain(body, 300) + "”"
    return {"text": f"{mark} {last['of']}\n\n{body}", "rows": [], "opts": [], "kind": last["kind"], "heard": f"You told them about “{last['of']}” ({last['refs'][0]}): {said}"}


def again(store, channel: str, chat: str, items: list[str], now: float | None = None) -> dict | None:
    """The first of these questions once more, with its buttons or numbers, under an answer about its goal: "what's the holdup?" asked from a
    phone is answered where it was asked. {text, rows}, or None when none of them is a question this phone can answer."""
    ensure(store)
    now = time.time() if now is None else now
    asked = [n for n in news(store, now) if n["kind"] == "ask" and not n.get("asks") and n["item"] in items]
    asked.sort(key=lambda n: items.index(n["item"]))
    if not asked:
        return None
    m = _message(asked[:1], channel, store)
    more = len(items) - 1
    _put(store, asked[0], channel, "sent", now, f"{int(now * 1000)}-again", str(chat), m["heard"])
    store.db.commit()
    return {"text": m["text"] + (f"\n\n{more} more wait{'s' if more == 1 else ''} on this goal. They come after this one." if more > 0 else ""), "rows": m["rows"]}


# -- what the person does with it -----------------------------------------------------------------

def by_number(store, channel: str, chat: str, text: str, now: float | None = None) -> dict | None:
    """A bare number from the chat that was just asked: {item, action, choice, words}, else None."""
    t = str(text or "").strip().rstrip(".)")
    if t not in ("1", "2", "3", "4", "5", "6", "7", "8"):
        return None
    ensure(store)
    now = time.time() if now is None else now
    # the newest message that offered numbers: a result that came after it has none, and takes none
    r = store.db.execute("SELECT batch, at FROM phone_news WHERE channel=? AND chat=? AND how='sent' AND item<>'' AND opts NOT IN ('','[]') "
                         "ORDER BY at DESC, batch DESC LIMIT 1", (channel, str(chat))).fetchone()
    if not r or now - r["at"] > DAY_S:
        return None
    opts = _batch_opts(store, channel, r["batch"])
    if int(t) > len(opts):
        return None
    label, action, choice, bid = opts[int(t) - 1]
    it = store.brief_get(bid)
    return {"item": bid, "action": action, "choice": choice, "words": label} if it and it["state"] in ("open", "later") else None


def last_asked(store, channel: str, chat: str) -> float:
    """When the newest numbered message went to this chat, so a number answers whichever list came last."""
    ensure(store)
    r = store.db.execute("SELECT MAX(at) AS at FROM phone_news WHERE channel=? AND chat=? AND how='sent' AND item<>'' AND opts NOT IN ('','[]')", (channel, str(chat))).fetchone()
    return float((r and r["at"]) or 0)


def _batch_opts(store, channel: str, batch: str) -> list:
    """What each number meant in that message, in its order."""
    out = []
    for r in store.db.execute("SELECT item, opts, kind FROM phone_news WHERE channel=? AND batch=? AND item<>'' ORDER BY id", (channel, batch)).fetchall():
        with contextlib.suppress(ValueError):
            out += [[*o, r["item"]] for o in json.loads(r["opts"] or "[]")]
    return out


def mute_menu(store, row_id: str) -> dict | None:
    """What the Mute button offers: this one, until the morning, all of it."""
    ensure(store)
    r = store.db.execute("SELECT id, ref, kind, channel, title FROM phone_news WHERE id=?", (row_id if str(row_id).isdigit() else 0,)).fetchone()
    if not r:
        return None
    title = next((t["title"] for t in things(store) if t["ref"] == r["ref"]), "")
    if not title and r["ref"].partition(":")[0] in MUTABLE and r["ref"].partition(":")[0] not in ("goal", "mission"):
        title = r["title"]
    return {"ref": r["ref"], "title": title, "kind": r["kind"], "channel": r["channel"], "rows": [
        *([[{"text": f"Only “{_plain(title, 34)}”", "callback_data": f"mn:{r['id']}:this"}]] if title else []),
        *([[{"text": f"{KINDS[r['kind']]}, here"[:60], "callback_data": f"mn:{r['id']}:kind"}]] if r["kind"] in KINDS else []),
        [{"text": "All of it until the morning", "callback_data": f"mn:{r['id']}:day"}],
        [{"text": "All of it", "callback_data": f"mn:{r['id']}:all"}]]}


def heard(store, cid: str, surface: str, now: float | None = None) -> str:
    """What this phone was just told, for the agent that reads the reply. The messages aren't in the
    conversation, so without this “yes, the second one” would answer nothing."""
    if surface not in CHANNELS:
        return ""
    now = time.time() if now is None else now
    try:
        ensure(store)
        conv = store.get_conversation(cid) or {}
        chat = str(conv.get("channel_ref") or "").partition(":")[2]
        if not chat:
            chats = store.tg_list_chats() if surface == "telegram" else store.wa_list_chats()
            chat = next((str(c.get("chat_id") or c.get("wa_id")) for c in chats if c.get("conversation_id") == cid), "")
        before = [m for m in store.get_messages(cid) if m["role"] == "user"][:-1]
        since = max(now - DAY_S / 2, (before[-1].get("created_at") or 0) if before else 0)
        rows = store.db.execute("SELECT words, MAX(at) at FROM phone_news WHERE channel=? AND chat=? AND how='sent' AND at>? AND words<>'' GROUP BY batch ORDER BY at DESC LIMIT 3",
                                (surface, chat, since)).fetchall()
    except Exception:                                                # noqa: BLE001
        return ""
    if not rows:
        return ""
    return ("[Just before this message, Bento messaged this phone:\n" + "\n".join("- " + r["words"] for r in reversed(rows))
            + "\nIf they are answering that, use it: for a goal or a mission record it first with goal_update or mission_tell, then reply. If not, ignore this note.]\n\n")
