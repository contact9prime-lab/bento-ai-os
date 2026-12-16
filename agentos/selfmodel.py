"""What this Bento is, what it can do here right now, and what isn't working: one answer.

Asked for as "my tool is better but it is not self aware and intuitive". The knowledge was all
here and spread over a dozen places (Oversight's systems, each account's readiness, the brain
picker, the missions list), so the agent answering a chat knew none of it: the owner's record
has replies saying the Stage couldn't do what it does, and a lead that read a Pi's inventory
file with its own shell because it didn't know a tool existed. This module reads those places
and says it once:

- `capabilities` is what the agent can do for this person on this machine, each row ready,
  waiting on something (with the sentence and the place that fixes it), or off;
- `snapshot` adds what Oversight says isn't working, how the last days went (gaps.py), the
  last self-check (selfcheck.py) and how many suggestions wait (suggest.py);
- `line` is the few sentences both leads hear every turn, and `text` is what the `about_me`
  tool and `bento self` print.

It stores nothing: every row is read from the thing it describes, so it can't disagree with
it. Kept free of HTTP and asyncio; what only a running server knows arrives as `live`
(the rows Oversight already takes), and without it those rows say they weren't checked.
"""
from __future__ import annotations

import json
import time

STATES = ("ready", "needs", "off", "unknown")
# what the lead is told about, in this order; anything else is in `text`
LINE_ORDER = ("brain", "missions", "team", "mail", "calendar", "telegram", "whatsapp", "browser",
              "code", "servers", "voice", "hearing")
LINE_MAX = 1100
CACHE_S = 60.0
_CACHE: dict = {}


def _row(cid: str, name: str, state: str, line: str, place: str = "", n: int = 0) -> dict:
    return {"id": cid, "name": name, "state": state if state in STATES else "unknown",
            "line": " ".join(str(line or "").split())[:260], "place": place, "n": int(n or 0)}


def _live_row(live: dict | None, sid: str) -> dict | None:
    return next((r for r in ((live or {}).get("services") or []) if r.get("id") == sid), None)


def _from_live(live: dict | None, sid: str, cid: str, name: str, place: str) -> dict:
    """A capability whose state only the running server knows (a bot polling, a server
    connected)."""
    r = _live_row(live, sid)
    if r is None:
        return _row(cid, name, "unknown", "Not checked: Bento's server isn't running.", place)
    st = {"ok": "ready", "note": "ready", "off": "off"}.get(r.get("state"), "needs")
    return _row(cid, name, st, r.get("line") or "", place)


def capabilities(cfg: dict, store, live: dict | None = None, home=None) -> list[dict]:
    """What the agent can do here, one row each. Every reader is on its own: one that breaks
    says so and the rest still answer."""
    out: list[dict] = []

    def add(fn):
        try:
            got = fn()
        except Exception as e:                                       # noqa: BLE001
            got = _row("err:" + fn.__name__, fn.__name__.strip("_"), "unknown",
                       f"Couldn't be read ({type(e).__name__}).")
        for r in (got if isinstance(got, list) else [got]):
            if r:
                out.append(r)

    def brain():
        from . import executors, fallback
        eng = executors.resolve_engine(cfg)
        want = str(cfg.get("engine") or "aria")
        title = next((e["title"] for e in executors.EXECUTOR_CATALOGUE if e["id"] == eng), eng)
        backs = [fallback.words(f) for f in fallback.chain(cfg)][:3]
        more = (" If it isn't available, " + ", then ".join(backs) + " answers.") if backs else ""
        if eng != "aria":
            return _row("brain", "Brain", "ready", f"{title} answers.{more}", "settings:providers")
        model = str(cfg.get("default_model") or "")
        if want not in ("", "aria"):
            return _row("brain", "Brain", "needs" if not model else "ready",
                        f"{want} was chosen but isn't installed here"
                        + (f", so {model} answers." if model else ", and no model is set.") + more,
                        "settings:providers")
        if not model:
            return _row("brain", "Brain", "needs", "No AI is set up, so nothing can answer.",
                        "settings:providers")
        return _row("brain", "Brain", "ready", f"{model} answers.{more}", "settings:providers")

    def missions():
        from . import jobs
        r = jobs.readiness(cfg)
        flows = store.list_flows()
        on = [f for f in flows if f.get("enabled")]
        if not r.get("ok"):
            return _row("missions", "Missions", "needs", r.get("note") or "", "app:mission", len(flows))
        if not flows:
            return _row("missions", "Missions", "off",
                        "Can run work on a schedule or when something happens. None is set up.",
                        "app:mission")
        return _row("missions", "Missions", "ready",
                    f"{len(on)} on" + (f", {len(flows) - len(on)} switched off" if len(flows) > len(on) else "")
                    + ".", "app:mission", len(on))

    def team():
        from . import company
        subs = [s for s in store.list_subagents() if s.get("name")]
        depts = company.membership(cfg, store)["departments"]
        if not subs:
            return _row("team", "Team", "off", "One agent, no specialists.", "settings:agents")
        line = f"{len(subs)} specialist" + ("s" if len(subs) != 1 else "")
        if depts:
            line += f" in {len(depts)} department" + ("s" if len(depts) != 1 else "") \
                    + " (" + ", ".join(d["name"] for d in depts[:6]) + ")"
        return _row("team", "Team", "ready", line + ".", "settings:agents", len(subs))

    def accounts():
        from . import accounts as acc
        rows = []
        for aid, r in acc.readiness(cfg).items():
            name = "Mail" if aid == "mail" else "Calendar"
            c = cfg.get(aid) or {}
            touched = any(str(c.get(k) or "").strip() for k in ("host", "user", "url", "via", "kind")
                          if str(c.get(k) or "") not in ("", "imap", "ics"))
            rows.append(_row(aid, name, "ready" if r["ready"] else ("needs" if touched else "off"),
                             ("Can read your " + ("mail" if aid == "mail" else "calendar") + ".")
                             if r["ready"] else (r["detail"] if touched else "Not connected."),
                             "settings:accounts"))
        return rows

    def channels():
        return [_from_live(live, "telegram", "telegram", "Telegram", "settings:channels"),
                _from_live(live, "whatsapp", "whatsapp", "WhatsApp", "settings:channels")]

    def servers():
        return _from_live(live, "mcp", "servers", "Tool servers", "app:mcp")

    def browser():
        from . import cdpbrowser
        st = cdpbrowser.status(cfg)
        if not st.get("ok"):
            return _row("browser", "Browser", "needs", st.get("why") or "", "app:web")
        sites = []
        if home is not None:
            try:
                sites = [s.get("site") or s.get("host") or "" for s in cdpbrowser.signed_in(home)]
            except Exception:                                        # noqa: BLE001
                sites = []
        sites = [s for s in sites if s]
        return _row("browser", "Browser", "ready",
                    "Can use a real browser window with you"
                    + (", signed in to " + ", ".join(sites[:6]) if sites else "") + ".", "app:web", len(sites))

    def code():
        from . import tools as toolsmod
        jail = bool(getattr(toolsmod, "bwrap_path", lambda: "")()) if hasattr(toolsmod, "bwrap_path") else None
        if jail is None:
            import shutil
            jail = bool(shutil.which("bwrap"))
        return _row("code", "Code", "ready" if jail else "needs",
                    "Can run commands and Python in a sandbox." if jail else
                    "Can run commands, with no sandbox on this machine (bubblewrap isn't installed).",
                    "settings:permissions")

    def voice():
        from . import hearing, speech
        sp = speech.status(cfg)
        eng = str(sp.get("engine") or "")
        hr = hearing.status(cfg)
        return [_row("voice", "Voice", "ready" if eng else "off",
                     ("Speaks with " + str((sp.get("titles") or {}).get(eng) or eng) + ".") if eng
                     else "Not set up.", "settings:voice"),
                _row("hearing", "Hearing", "ready" if hr.get("engine") else "off",
                     hr.get("line") or ("Understands speech." if hr.get("engine") else "Can't hear yet."),
                     "settings:voice")]

    def knows():
        n = store.db.execute("SELECT COUNT(*) FROM memories").fetchone()[0]
        sk = len(store.list_skills())
        apps = len(store.list_apps())
        return [_row("memory", "Memory", "ready", f"{n} thing" + ("s" if n != 1 else "") + " remembered"
                     + (f", {sk} skill" + ("s" if sk != 1 else "") if sk else "") + ".", "app:profile", n),
                _row("apps", "Apps", "ready" if apps else "off",
                     (f"{apps} app" + ("s" if apps != 1 else "") + " you built or installed.") if apps
                     else "Can build an app when you describe one. None yet.", "app:studio", apps)]

    for fn in (brain, missions, team, accounts, channels, servers, browser, code, voice, knows):
        add(fn)
    return out


def _not_working(cfg: dict, store, live: dict | None, uid: str) -> list[dict]:
    """What Oversight says is wrong, as it says it. Never decided twice."""
    try:
        from . import oversight
        rows = oversight.systems(cfg, store, live, uid)
    except Exception:                                                # noqa: BLE001
        return []
    return [{"id": r["id"], "name": r["name"], "state": r["state"], "line": r["line"],
             "place": r.get("door") or ""} for r in rows if r.get("state") in ("bad", "warn")]


def me(cfg: dict, uid: str = "") -> dict:
    from . import __version__
    name = str(cfg.get("agent_name") or "Bento")
    who = ""
    try:
        from . import users
        if users.enabled() and uid:
            who = str((users.get(uid) or {}).get("name") or "")
    except Exception:                                                # noqa: BLE001
        who = ""
    return {"name": name, "version": __version__, "autonomy": str(cfg.get("autonomy") or "balanced"),
            "person": who}


def snapshot(cfg: dict, store, live: dict | None = None, uid: str = "", home=None,
             now: float | None = None) -> dict:
    """The whole self-model. Reads; writes nothing."""
    now = now if now is not None else time.time()
    caps = capabilities(cfg, store, live, home)
    snap = {"at": now, "me": me(cfg, uid), "can": caps,
            "not_working": _not_working(cfg, store, live, uid), "live": live is not None}
    try:
        from . import gaps
        snap["lately"] = gaps.summary(gaps.scan(store, now=now), store, now=now)
    except Exception:                                                # noqa: BLE001
        snap["lately"] = {}
    try:
        from . import selfcheck
        snap["check"] = selfcheck.last(store)
    except Exception:                                                # noqa: BLE001
        snap["check"] = None
    try:
        from . import suggest
        snap["ideas"] = suggest.waiting_count(store, now=now)
    except Exception:                                                # noqa: BLE001
        snap["ideas"] = 0
    return snap


def _by_id(snap: dict) -> dict:
    return {r["id"]: r for r in snap.get("can") or []}


def line(snap: dict, tool: str = "about_me") -> str:
    """What both leads hear every turn: who they are here and what they can reach, so "I can't
    do that" is said only when it is true. Short, because it rides on every turn."""
    by = _by_id(snap)
    m = snap.get("me") or {}
    ready, needs, off = [], [], []
    for cid in LINE_ORDER:
        r = by.get(cid)
        if not r:
            continue
        if r["state"] == "ready":
            ready.append(f"{r['name']}: {r['line']}")
        elif r["state"] == "needs":
            needs.append(f"{r['name']}: {r['line']}")
        elif r["state"] == "off":
            off.append(r["name"])
    bad = [f"{r['name']}: {r['line']}" for r in snap.get("not_working") or [] if r.get("state") == "bad"][:3]
    parts = [f"\n\nABOUT YOU, HERE AND NOW. You are {m.get('name') or 'the agent'}, running on Bento "
             f"{m.get('version') or ''}. This was read from the machine a moment ago, so trust it over "
             f"what you assume."]
    if ready:
        parts.append("Working: " + " ".join(ready))
    if needs:
        parts.append("Waiting on something: " + " ".join(needs))
    if off:
        parts.append("Not set up: " + ", ".join(off) + ".")
    if bad:
        parts.append("Not working right now: " + " ".join(bad))
    parts.append(f"Before you tell the person you can't do something, check this list and call {tool} "
                 f"for the full picture. When something they ask for is waiting on a setup step, say "
                 f"which step and offer to open it.")
    return " ".join(parts)[:LINE_MAX + 400]


# What only the running server knows (a bot polling, a tool server connected), as the rows
# Oversight takes. The server binds it at start; a terminal has none and says "not checked".
_LIVE = [None]


def bind_live(fn) -> None:
    _LIVE[0] = fn


def live_now(light: bool = True) -> dict | None:
    fn = _LIVE[0]
    if fn is None:
        return None
    try:
        return fn(light)
    except Exception:                                                # noqa: BLE001
        return None


def light(cfg: dict, store, uid: str = "", home=None) -> dict:
    """What `line` needs and nothing that could make a turn wait: no ledger check, no ports,
    no scan of the chats."""
    return {"me": me(cfg, uid), "can": capabilities(cfg, store, live_now(True), home), "not_working": []}


def lead_line(cfg: dict, store, uid: str = "", home=None, tool: str = "about_me") -> str:
    """The lines for a lead's context, at most once a minute per account. '' when it can't
    be read: a turn never fails for this."""
    key = f"{uid}|{getattr(store, 'path', '')}"
    return cached_line(key, lambda: light(cfg, store, uid, home), tool)


def cached_line(key: str, build, tool: str = "about_me") -> str:
    """`line` for a turn, read at most once a minute per account: a turn must never wait on
    this, and it changes slowly."""
    hit = _CACHE.get((key, tool))
    if hit and time.time() - hit[0] < CACHE_S:
        return hit[1]
    try:
        text = line(build(), tool)
    except Exception:                                                # noqa: BLE001
        text = ""
    _CACHE[(key, tool)] = (time.time(), text)
    if len(_CACHE) > 200:
        for k in sorted(_CACHE, key=lambda k: _CACHE[k][0])[:100]:
            _CACHE.pop(k, None)
    return text


def forget_cache() -> None:
    _CACHE.clear()


_MARK = {"ready": "✓", "needs": "!", "off": "·", "unknown": "?"}


def text(snap: dict) -> str:
    """The full picture in words: the `about_me` tool's answer and `bento self`."""
    m = snap.get("me") or {}
    out = [f"{m.get('name') or 'Bento'} on Bento {m.get('version') or ''}"
           + (f", for {m['person']}" if m.get("person") else "") + f". Autonomy: {m.get('autonomy')}.", ""]
    out.append("What I can do here")
    for r in snap.get("can") or []:
        out.append(f"  {_MARK.get(r['state'], '?')} {r['name']}: {r['line']}"
                   + (f"  [{r['place']}]" if r["state"] in ("needs", "off") and r.get("place") else ""))
    nw = [r for r in snap.get("not_working") or [] if r.get("state") == "bad"]
    look = [r for r in snap.get("not_working") or [] if r.get("state") != "bad"]
    out += ["", "Not working right now" if nw else "Nothing is reported as not working."]
    for r in nw:
        out.append(f"  ✗ {r['name']}: {r['line']}" + (f"  [{r['place']}]" if r.get("place") else ""))
    if look:
        out += ["", "Worth a look"]
        for r in look:
            out.append(f"  ! {r['name']}: {r['line']}" + (f"  [{r['place']}]" if r.get("place") else ""))
    lt = snap.get("lately") or {}
    if lt.get("turns"):
        out += ["", f"The last {lt.get('days', 14)} days: {lt['words']}"]
    ck = snap.get("check")
    if ck:
        out += ["", "Last self-check: " + ck.get("words", "")]
    if snap.get("ideas"):
        n = snap["ideas"]
        out += ["", f"{n} suggestion" + ("s" if n != 1 else "") + " waiting for the person in the Brief."]
    if not snap.get("live"):
        out += ["", "Bento's server isn't running, so channels and tool servers weren't checked."]
    return "\n".join(out)


def as_json(snap: dict) -> str:
    return json.dumps(snap, indent=1, default=str)
