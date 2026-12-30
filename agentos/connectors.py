"""One answer to "what have I connected, how does each stand, and what was it used for".

The Store's Connectors tab, a connector's own page and `bento mcp list` read this. It stores nothing: how a server stands is the MCP
manager's, what it is is the catalogue's, what it was used for is the ledger's, and who may use it is read off missions and agents.
It keeps no list of its own beside them (tests/test_connectors.py)."""

from __future__ import annotations

import json
import time

from . import connlogo, mcp_catalog

DAYS = 30

#: things to ask once it is connected, in the words a person would use. The first is the button on its page.
ASKS = {
    "zerodha-kite": ["What do I hold on Zerodha, and what moved most today?", "Show my holdings as a chart", "How much margin do I have free?"],
    "indmoney": ["What am I worth across INDmoney today?", "Which of my funds did worst this year?", "Show my US and Indian stocks side by side"],
    "upstox": ["What are my open positions on Upstox?", "Show this month's orders", "What funds do I have free?"],
    "supermetrics": ["How did our Instagram do last month?", "Compare Google Ads and Meta spend this quarter", "Make a one page marketing report"],
    "higgsfield": ["Make a 5 second video of a paper boat in the rain", "Upscale this picture", "What would a 10 second video cost me?"],
    "runway": ["Turn this photo into a moving picture", "Make a short product shot of a red kettle", "How many credits do I have left?"],
    "canva": ["Make an Instagram post for our summer sale", "Find my latest Canva designs", "Export the poster as a PDF"],
    "replicate": ["Find a model that removes backgrounds and use it on this", "Make a picture of a lighthouse at dusk", "Which models did I run last week?"],
    "fal": ["Make four variations of this picture", "Turn this text into speech", "Which video models are fastest?"],
    "figma": ["Turn the frame I have selected into a web page", "List the components in this file", "What changed in our design file?"],
    "notion": ["Find my notes about the launch", "Add today's decisions to our meeting notes", "What's in my reading list?"],
    "linear": ["What is assigned to me in Linear?", "Make an issue for this bug", "Summarise this cycle for the team"],
    "github": ["What pull requests are waiting for me?", "Summarise what changed this week", "Open an issue for this"],
}

WORDS = {"connected": "Connected", "signin": "Sign in", "waiting": "Waiting for you to sign in", "connecting": "Connecting", "off": "Switched off", "signed_out": "Signed out",
         "asking": "Waiting for your answer", "ended": "Stopped", "trouble": "Not answering"}


def stands(s: dict) -> str:
    """How one server stands (a key of WORDS), from its status row."""
    if s.get("signed_out"):
        return "signed_out"
    if not s.get("enabled", True) or s.get("status") == "disabled":
        return "off"
    st = s.get("status") or ""
    if st in ("connected", "asking"):
        return st
    if st == "authorizing":
        return "waiting" if s.get("auth_url") else "signin"
    if s.get("auth") == "oauth" and not s.get("authorized"):
        return "signin"
    return "ended" if s.get("held") else "connecting" if st == "connecting" else "trouble"


def known(name: str, conf: dict) -> dict:
    """The catalogue's entry for a server set up here: by its address first, then its name."""
    url = conf.get("url") or ""
    return next((e for e in mcp_catalog.CATALOG if url and e["remote_url"] == url), None) or next((e for e in mcp_catalog.CATALOG if e["key"] == name and not url), None) or {}


def used(store, days: int = DAYS) -> dict[str, dict]:
    """{server: {n, last, who: [(name, times)], tools: {tool: times}}} from the calls the gate allowed."""
    try:
        rows = store.db.execute("SELECT resource, principal_kind, principal_id, COUNT(*) AS n, MAX(ts) AS last FROM audit WHERE action='mcp.use' AND effect='allow' AND ts>? "
                                "GROUP BY resource, principal_kind, principal_id", (time.time() - days * 86400,)).fetchall()
    except Exception:                                                 # noqa: BLE001
        return {}
    out: dict[str, dict] = {}
    for r in rows:
        res = str(r["resource"] or "")
        if not res.startswith("mcp:"):
            continue
        name, _, tool = res[4:].partition("/")
        u, n = out.setdefault(name, {"n": 0, "last": 0.0, "who": {}, "tools": {}}), int(r["n"] or 0)
        who = str(r["principal_id"] or "") if r["principal_kind"] in ("subagent", "app", "flow") else ""
        u["n"] += n
        u["last"] = max(u["last"], float(r["last"] or 0))
        u["who"][who] = u["who"].get(who, 0) + n
        if tool and tool != "*":
            u["tools"][tool] = u["tools"].get(tool, 0) + n
    for u in out.values():
        u["who"] = sorted(u["who"].items(), key=lambda x: -x[1])[:5]
    return out


def needed_by(store) -> dict[str, list[dict]]:
    """{server: [{kind, name}]}: the missions whose own tools name it and the agents that were given it."""
    out: dict[str, list[dict]] = {}

    def add(kind, name, tools):
        for t in tools or []:
            t = str(t)
            if t.startswith("mcp:"):
                row, k = {"kind": kind, "name": name}, t[4:].split("/")[0]
                if row not in out.setdefault(k, []):
                    out[k].append(row)
    try:
        for r in store.db.execute("SELECT name, permissions FROM flows").fetchall():
            p = json.loads(r["permissions"] or "{}")
            add("mission", r["name"], [*((p.get("own") or {}).get("tools") or []), *(p.get("tools") or [])])
    except Exception:                                                 # noqa: BLE001
        pass
    try:
        for d in store.list_subagents():
            add("agent", d.get("name") or "", d.get("tools"))
    except Exception:                                                 # noqa: BLE001
        pass
    return out


def view(cfg: dict, store, live: list[dict]) -> dict:
    """{yours, signin}: what is set up here, and what can be connected by signing in."""
    from . import mcp_oauth
    U, N, yours, have = used(store), needed_by(store), [], set()
    for s in live:
        conf = (cfg.get("mcp_servers") or {}).get(s["name"]) or {}
        c, k = known(s["name"], conf), stands(s)
        have.add(c.get("key"))
        u = U.get(s["name"]) or {}
        yours.append({"name": s["name"], "title": c.get("title") or conf.get("title") or s["name"], "by": c.get("vendor") or "", "about": c.get("description") or "", "site": connlogo.site_of(s["name"], conf),
                      "key": c.get("key") or "", "checked": bool(c), "page": c.get("homepage") or "", "stands": k, "words": WORDS[k], "why": s.get("error") or "" if k in ("trouble", "ended", "asking") else "",
                      "how": "signin" if s.get("auth") == "oauth" else "key" if _keyed(conf) else "open", "online": s.get("transport") == "http",
                      "signed_at": mcp_oauth.signed_at(s["name"], conf.get("url") or "") if s.get("auth") == "oauth" else 0,
                      "reads": sum(1 for t in s.get("tools") or [] if t.get("reads")), "acts": sum(1 for t in s.get("tools") or [] if not t.get("reads")),
                      "used": {"n": u.get("n", 0), "last": u.get("last", 0), "who": u.get("who", []), "tools": u.get("tools", {})}, "needed": N.get(s["name"], []),
                      "asks": ASKS.get(c.get("key") or s["name"], [])})
    first = {"trouble": 0, "ended": 0, "asking": 0, "signin": 1, "waiting": 1, "connected": 2, "connecting": 2}
    yours.sort(key=lambda y: (first.get(y["stands"], 3), -y["used"]["n"], y["title"].lower()))
    return {"days": DAYS, "yours": yours, "signin": [{"key": e["key"], "title": e["title"], "by": e["vendor"], "about": e["description"], "cat": e["category"], "page": e["homepage"], "registry_name": e["registry_name"],
                                                       "asks": ASKS.get(e["key"], []), "have": e["key"] in have} for e in mcp_catalog.CATALOG]}


def _keyed(conf: dict) -> bool:
    """Is this one let in by a key kept here (a header, a secret setting, or an address that is one)?"""
    return bool(conf.get("headers")) or any(_secret(k, v) for k, v in (conf.get("env") or {}).items()) or str(conf.get("url") or "").startswith("vault:")


def _secret(name: str, value) -> bool:
    from . import trace
    return bool(value) and (str(value).startswith("vault:") or bool(trace.SECRET.search(str(name))))


def drop_key(conf: dict) -> tuple[dict, list[str]]:
    """(the settings with every key taken out and the server switched off, the vault's names for them)."""
    out, gone = {**conf, "enabled": False, "signed_out": True}, []
    for part, only in (("headers", False), ("env", True)):
        kept = {}
        for k, v in (conf.get(part) or {}).items():
            if only and not _secret(k, v):
                kept[k] = v
            elif str(v).startswith("vault:"):
                gone.append(str(v)[6:])
        if part in conf:
            out[part] = kept
    return out, gone


def text(v: dict) -> str:
    """The terminal's face of it."""
    if not v["yours"]:
        return "  Nothing connected yet. See what there is: bento mcp catalog"
    mark, out = {"connected": "✓", "connecting": "…", "waiting": "…", "off": "·", "signed_out": "·"}, []
    for y in v["yours"]:
        what = f"{y['reads'] + y['acts']} things it can do" if y["reads"] + y["acts"] else ""
        n = y["used"]["n"]
        out.append(f"  {mark.get(y['stands'], '✗')} {y['title']:<20} {y['words']:<27}{what}" + (f", used {n} time{'' if n == 1 else 's'} in {v['days']} days" if n else ""))
        if y["why"]:
            out.append(f"      {y['why']}")
        if y["stands"] in ("signin", "signed_out", "waiting"):
            out.append(f"      bento mcp connect {y['name']}")
    out.append("\n  Sign out of one: bento mcp signout NAME")
    return "\n".join(out)
