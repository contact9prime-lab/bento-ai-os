"""What an app calls, as one map: what its source asks for, what it was granted, and what the
ledger saw it do.

Asked for as "in the app builder can I see the complete map of what are the things it calls".
App Studio had a tab for each piece (Permissions, Schedules, the database card, Versions) and no
one place that put them together, and none of them said what the app had actually DONE. This
reads the records that already exist and decides nothing:

- the source (`appsource`'s patterns, `appdb.declared`, `appservices.scan`), for what it asks;
- the app's grants (the `grants` table, principal kind `app`), for what it may do;
- the ledger (`audit` rows for `app:<id>`), for what it did, how often, and what was refused;
- its schedules (`tasks.app_id`), its data keys and the chats that built it.

An item is one thing the app reaches. Its `state` says whether it may: `allowed` (a grant or a
free door), `blocked` (a deny row), or `not granted` (it would be refused or asked). `used` and
`refused` count ledger rows of the last `DAYS` days. Something the ledger saw that the source no
longer names is kept, under "Seen in the ledger", because a map that hides what happened is the
one map nobody can trust.

No HTTP and no asyncio: `bento studio map` reads the same thing with the server down.
"""
from __future__ import annotations

import json
import re
import time

#: how far back the ledger is read for "used" and "refused"
DAYS = 30
#: at most this many ledger rows are read for one app (the newest)
LEDGER_MAX = 5000

_TOOL = re.compile(r"appTool\(\s*['\"]([\w.-]+)['\"]")
_AI = re.compile(r"\bapp(?:LLM|Chat)\s*[.(]")
_AGENT = re.compile(r"\bapp(?:Agent\s*\(|Copilot\.mount\s*\()")
_DATA = re.compile(r"\bappData\.(?:get|set)")
_DBUSE = re.compile(r"\bappDB\.(?:query|run|info)")
_ROUTE = re.compile(r"fetch\(\s*['\"`](/api/[\w/-]+)")
# what a schedule's prompt or the source names as a way to reach the person
_CHANNELS = (("telegram", "Telegram"), ("whatsapp", "WhatsApp"), ("notify", "a desktop notice"),
             ("mail_send", "email"))
# words a person reads for the kinds of conversation an app was built in
_ORIGIN = {"telegram": "Telegram", "whatsapp": "WhatsApp", "omni": "the prompt bar", "studio": "App Studio",
           "kiosk": "this machine's screen", "user": "Chat", "": "Chat"}


def _covers(grants: list[dict], action: str, resource: str) -> str:
    """'allow', 'deny' or '' for one action on one resource, by the app's own grants."""
    from . import policy
    hit = ""
    for g in grants or ():
        if g.get("revoked_at") or g.get("revoked"):
            continue
        if not (policy._match(g.get("action") or "*", action) and policy._match(g.get("resource") or "*", resource)):
            continue
        if g.get("effect") == "deny":
            return "deny"
        hit = "allow"
    return hit


def _ledger(store, aid: str, since: float) -> dict:
    """{(action, resource): {used, refused, last, tool}} from the app's audit rows."""
    out: dict = {}
    try:
        rows = store.db.execute(
            "SELECT action, resource, effect, outcome, ts, detail FROM audit WHERE principal_kind='app' "
            "AND principal_id=? AND ts>=? ORDER BY ts DESC LIMIT ?", (aid, since, LEDGER_MAX)).fetchall()
    except Exception:
        return out
    for r in rows:
        r = dict(r)
        k = (r.get("action") or "", r.get("resource") or "")
        e = out.setdefault(k, {"used": 0, "refused": 0, "last": 0.0})
        if r.get("effect") == "deny" or r.get("outcome") in ("denied",):
            e["refused"] += 1
        elif r.get("effect") == "allow":
            e["used"] += 1
        e["last"] = max(e["last"], float(r.get("ts") or 0))
    return out


def _take(seen: dict, action: str, pattern: str) -> dict:
    """Ledger counts for every row whose resource the pattern covers, taken out of `seen`."""
    from . import policy
    got = {"used": 0, "refused": 0, "last": 0.0}
    for k in [k for k in seen if k[0] == action and policy._match(pattern, k[1])]:
        e = seen.pop(k)
        got["used"] += e["used"]
        got["refused"] += e["refused"]
        got["last"] = max(got["last"], e["last"])
    return got


def _state(how: str, free: bool = False) -> str:
    if how == "deny":
        return "blocked"
    if how == "allow" or free:
        return "allowed"
    return "not granted"


def _item(iid: str, label: str, kind: str, state: str, why: str, use: dict | None = None, **more) -> dict:
    use = use or {}
    return {"id": iid, "label": label, "kind": kind, "state": state, "why": why,
            "used": int(use.get("used") or 0), "refused": int(use.get("refused") or 0),
            "last": float(use.get("last") or 0), **more}


def gather(store, aid: str, cfg: dict | None = None, mcp=None, now: float | None = None) -> dict | None:
    """The whole map of one app, or None when there is no such app."""
    from . import appdb, appservices, policy
    a = store.get_app(aid)
    if not a:
        return None
    now = now if now is not None else time.time()
    html = a.get("html") or ""
    grants = []
    try:
        grants = store.list_grants("app", aid)
    except Exception:
        pass
    seen = _ledger(store, aid, now - DAYS * 86400)
    groups = []

    # OS tools it calls by name
    items = []
    for t in sorted(set(_TOOL.findall(html))):
        action, resource = policy.action_of(t, {}, mcp=mcp)
        if action == "mcp.use":
            continue          # a server's tool is under Connected services
        pat = f"tool:{t}*" if action == "tool.use" else resource or "*"
        free = t in policy.APP_FREE_TOOLS or action in policy.APP_FREE_ACTIONS
        how = _covers(grants, action, pat if action == "tool.use" else resource)
        use = _take(seen, action, pat if action == "tool.use" else "*")
        items.append(_item("tool:" + t, t, "tool", _state(how, free),
                           "always open to apps" if free and how != "deny" else f"{action} on {resource or t}",
                           use, action=action, resource=resource))
    if items:
        groups.append({"id": "tools", "label": "Bento tools", "glyph": "⚙", "items": items,
                       "words": "Tools of this machine the app calls with appTool."})

    # the AI and your agent
    items = []
    if _AI.search(html):
        how = _covers(grants, "tool.use", "tool:llm_generate")
        use = _take(seen, "tool.use", "tool:llm_generate*")
        mu = _take(seen, "model.use", "*")
        use = {"used": use["used"] + mu["used"], "refused": use["refused"] + mu["refused"],
               "last": max(use["last"], mu["last"])}
        items.append(_item("ai", "The AI model", "ai", _state(how),
                           "appLLM or appChat: answered by this machine's brain", use))
    if _AGENT.search(html):
        how = _covers(grants, "agent.invoke", "agent:main")
        items.append(_item("agent", "Your agent", "agent", _state(how),
                           "appAgent or the ✦ assistant: every step it takes is checked again",
                           _take(seen, "agent.invoke", "*")))
    if items:
        groups.append({"id": "ai", "label": "AI", "glyph": "✦", "items": items,
                       "words": "What thinks for the app."})

    # MCP servers
    items = []
    by_server: dict[str, list[str]] = {}
    for t in sorted(set(_TOOL.findall(html))):
        action, resource = policy.action_of(t, {}, mcp=mcp)
        if action == "mcp.use":
            server, tool = _mcp_split(resource[4:], cfg, _manifest(a))
            by_server.setdefault(server, []).append(tool)
    for p in (_manifest(a).get("permissions") or []):
        if p.get("action") == "mcp.use":
            server, _, tool = str(p.get("resource") or "")[4:].partition("/")
            if server and tool and tool != "*" and tool not in by_server.get(server, []):
                by_server.setdefault(server, []).append(tool)
    have = set((cfg or {}).get("mcp_servers") or {})
    for server, tools in sorted(by_server.items()):
        how = _covers(grants, "mcp.use", f"mcp:{server}/{tools[0] if tools else '*'}")
        use = _take(seen, "mcp.use", f"mcp:{server}/*")
        more = _take(seen, "mcp.use", f"mcp:{server}_*")      # asked for before it was connected
        use = {"used": use["used"] + more["used"], "refused": use["refused"] + more["refused"],
               "last": max(use["last"], more["last"])}
        items.append(_item("mcp:" + server, server, "mcp", _state(how),
                           ("connected here" if server in have else "not connected on this machine")
                           + (": " + ", ".join(tools[:8]) if tools else ""), use,
                           tools=tools, connected=server in have))
    if items:
        groups.append({"id": "mcp", "label": "Connected services", "glyph": "⧉", "items": items,
                       "words": "MCP servers whose tools the app calls."})

    # its own data and database
    items = []
    if _DATA.search(html):
        keys = []
        try:
            got = json.loads(store.get_app_data(aid) or "{}")
            keys = sorted(got)[:20] if isinstance(got, dict) else []
        except Exception:
            pass
        items.append(_item("data", "Its saved data", "data", "allowed",
                           "appData: a small store only this app reads" + (f" ({', '.join(keys)})" if keys else ""),
                           _take(seen, "app.data.*", "*"), keys=keys))
    schema, _dropped = appdb.declared(html)
    if schema.get("tables") or _DBUSE.search(html):
        made = {}
        try:
            made = appdb.info(appdb.home_of_store(store), aid)
        except Exception:
            pass
        how = _covers(grants, "app.db.query", f"app:{aid}/db")
        for t, cols in sorted((schema.get("tables") or {}).items()):
            rows = (made.get("rows") or {}).get(t)
            items.append(_item("db:" + t, f"table {t}", "db",
                               _state(how) if made.get("exists") else "not made yet",
                               ", ".join(cols) + (f" · {rows} rows" if rows is not None else ""),
                               columns=list(cols), rows=rows))
        _take(seen, "app.db.query", "*")
        _take(seen, "app.db.run", "*")
    if items:
        groups.append({"id": "store", "label": "Its data", "glyph": "▤", "items": items,
                       "words": "What the app keeps, apart from Bento's own databases."})

    # what runs for it while it is closed
    items = []
    try:
        from . import runlog
        rows = [r for r in runlog.schedules(store, now) if r.get("app_id") == aid]
    except Exception:
        rows = []
    for r in rows:
        prompt = (r.get("prompt") or "").lower()
        reach = [w for k, w in _CHANNELS if k in prompt]
        items.append(_item("task:" + str(r.get("id")), r.get("words") or "a schedule", "schedule",
                           "on" if r.get("enabled") else "paused",
                           (f"tells you on {', '.join(reach)} · " if reach else "") + (r.get("title") or "")[:160],
                           {"used": r.get("runs_7d") or 0, "refused": r.get("failed_7d") or 0,
                            "last": r.get("last_at") or 0},
                           task_id=r.get("id"), last_status=r.get("last_status") or ""))
    if items:
        groups.append({"id": "sched", "label": "On a schedule", "glyph": "◷", "items": items,
                       "words": "What runs for the app with the app closed (Missions → Schedule)."})

    # what it offers your agent
    items = [_item("svc:" + s["name"], s["name"], "service", "offered", s.get("description") or "")
             for s in appservices.scan(html)]
    if items:
        groups.append({"id": "serves", "label": "Offers your agent", "glyph": "⇄", "items": items,
                       "words": "appServe: things your agent can ask this app to do."})

    # where it was made
    items = []
    try:
        for c in store.app_conversations(aid)[:12]:
            where = _ORIGIN.get(c.get("origin") or "", (c.get("origin") or "Chat").capitalize())
            items.append(_item("conv:" + c["id"], c.get("title") or "a chat", "chat", where,
                               f"built in {where}, versions {c.get('first_version')} to {c.get('last_version')}",
                               conversation_id=c["id"], last=float(c.get("at") or 0)))
    except Exception:
        pass
    if items:
        groups.append({"id": "made", "label": "Built in", "glyph": "✎", "items": items,
                       "words": "The chats that built it. Ask in one of them to change it."})

    # anything the ledger saw that the source no longer names
    items = []
    for (action, resource), e in sorted(seen.items(), key=lambda kv: -kv[1]["last"])[:20]:
        if not (e["used"] or e["refused"]):
            continue
        items.append(_item(f"seen:{action}:{resource}", f"{action} {resource}".strip(), "seen",
                           "blocked" if e["refused"] and not e["used"] else "seen",
                           "in the ledger, not named in the source now", e))
    if items:
        groups.append({"id": "seen", "label": "Seen in the ledger", "glyph": "≡", "items": items,
                       "words": f"What it did in the last {DAYS} days that the source above doesn't name."})

    allitems = [i for g in groups for i in g["items"]]
    return {"app": {"id": aid, "name": a.get("name") or "", "icon": a.get("icon") or ""},
            "status": a.get("manifest_status") or "none", "days": DAYS, "groups": groups,
            "counts": {"things": len(allitems),
                       "used": sum(i["used"] for i in allitems if i["kind"] != "schedule"),
                       "refused": sum(i["refused"] for i in allitems if i["kind"] != "schedule"),
                       "not_granted": sum(1 for i in allitems if i["state"] == "not granted")}}


def _mcp_split(rest: str, cfg: dict | None, man: dict) -> tuple[str, str]:
    """(server, tool) for an MCP tool name. A connected server resolves itself
    ("server/tool"); one that isn't connected here is named `mcp_<server>_<tool>`, so the
    server is whichever configured or declared name it starts with, else its first word."""
    if "/" in rest:
        server, _, tool = rest.partition("/")
        return server, tool or "*"
    from .mcp_client import _safe
    names = list((cfg or {}).get("mcp_servers") or {})
    names += [str(p.get("resource") or "")[4:].partition("/")[0] for p in (man.get("permissions") or [])
              if p.get("action") == "mcp.use"]
    for n in sorted({n for n in names if n}, key=len, reverse=True):
        if rest == _safe(n) or rest.startswith(_safe(n) + "_"):
            return n, rest[len(_safe(n)) + 1:] or "*"
    server, _, tool = rest.partition("_")
    return server, tool or "*"


def _manifest(a: dict) -> dict:
    try:
        m = a.get("manifest")
        return json.loads(m) if isinstance(m, str) else (m or {})
    except ValueError:
        return {}


def _ago(t: float, now: float) -> str:
    s = max(1, int(now - t))
    return f"{s}s" if s < 60 else f"{s // 60}m" if s < 3600 else f"{s // 3600}h" if s < 86400 else f"{s // 86400}d"


def text(m: dict, now: float | None = None) -> str:
    """The map for a terminal."""
    now = now if now is not None else time.time()
    c = m["counts"]
    out = [f"{m['app']['name']}: {c['things']} things it reaches · {c['used']} uses and "
           f"{c['refused']} refused in the last {m['days']} days"
           + (f" · {c['not_granted']} not granted" if c["not_granted"] else "")]
    if not m["groups"]:
        out.append("  It calls nothing outside itself.")
    for g in m["groups"]:
        out.append("")
        out.append(f"{g['glyph']} {g['label']}")
        for i in g["items"]:
            use = []
            if i["used"]:
                use.append(f"{i['used']} {'runs' if i['kind'] == 'schedule' else 'uses'}")
            if i["refused"]:
                use.append(f"{i['refused']} {'failed' if i['kind'] == 'schedule' else 'refused'}")
            if i["last"]:
                use.append(f"last {_ago(i['last'], now)} ago")
            out.append(f"  {i['label']:<28} {i['state']:<12} {i['why'][:70]}"
                       + (f"  ({', '.join(use)})" if use else ""))
    return "\n".join(out)
