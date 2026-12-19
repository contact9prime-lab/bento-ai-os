"""Connectors found from the chat, in the order to try them, each saying why it is there.

Asked for as "the chat needs to also search MCP and order this". Before, the MCP Store ranked by
how well the name matched (exact, starts with, contains, then alphabetical), so a stranger's
server named exactly like the search sat above the service's own, and a server already working
here was not in the list at all. The chat's ＋ → Connect a tool, `/connect`, the `/api/mcp/find`
route and `bento mcp find` read this one list.

The order is servicefind.ORDER, the agent's own (`find_services`), so the person and the agent
see connectors ranked the same way:

1. connected here and working
2. set up here, waiting for a sign-in or a switch
3. checked by Bento (the curated catalogue: sign in, nothing runs here)
4. published by the service itself in the public registry
5. in the registry, written by somebody else
6. an npm package: a program that would run on this machine
7. a GitHub repository, to be read before anything is installed

Inside a tier: what you have used in the last 30 days (read from the ledger, never counted beside
it), then a name that IS the search, starts with it, holds it, then only a description that does.
It reads; it never connects. Connecting is the MCP Store's own install route on the person's tap.
"""

from __future__ import annotations

import asyncio
import re
import time

from . import servicefind

USE_DAYS = 30
FIND_S = 12.0
DEEP_WHEN = 4          # fewer good hits than this and npm/GitHub are asked too
LIMIT = 24

#: one line under each row, in words a person reads (servicefind.WORDS is written for the agent)
TIER = {
    "connected": "Connected and working",
    "setup": "Set up here",
    "waiting": "Set up, needs a sign-in or a switch",
    "checked": "Checked by Bento",
    "vendor": "The service's own server",
    "registry": "In the registry, written by somebody else",
    "npm": "A program that would run on this computer",
    "github": "A GitHub project to read first",
}

#: what tapping its button does
ACTION = {
    "connected": "use", "setup": "open", "waiting": "signin", "checked": "connect",
    "vendor": "connect", "registry": "connect", "npm": "connect", "github": "read",
}


def _norm(s: str) -> str:
    return re.sub(r"[^a-z0-9]+", " ", (s or "").lower()).strip()


def fit(query: str, cand: dict) -> int:
    """0 the name IS the search, 1 starts with it, 2 holds it, 3 only its words say it, 4 neither."""
    q = _norm(query)
    if not q:
        return 3
    name = _norm(" ".join(str(cand.get(k) or "") for k in ("key", "title", "registry_name")))
    tail = _norm(str(cand.get("registry_name") or cand.get("key") or "").split("/")[-1])
    if q in (tail, _norm(cand.get("key") or ""), _norm(cand.get("title") or "")):
        return 0
    if tail.startswith(q) or _norm(cand.get("title") or "").startswith(q):
        return 1
    if q in name:
        return 2
    words = q.split()
    hay = name + " " + _norm(cand.get("description") or "")
    return 3 if words and all(w in hay for w in words) else 4


def uses(store, days: int = USE_DAYS) -> dict[str, int]:
    """{server key: tool calls the gate allowed in the last `days`}, from the ledger."""
    try:
        rows = store.db.execute(
            "SELECT resource, COUNT(*) AS n FROM audit WHERE action='mcp.use' AND effect='allow' "
            "AND ts>? GROUP BY resource", (time.time() - days * 86400,)).fetchall()
    except Exception:                                                # noqa: BLE001
        return {}
    out: dict[str, int] = {}
    for r in rows:
        res = str(r["resource"] or "")
        if res.startswith("mcp:"):
            key = res[4:].split("/")[0]
            out[key] = out.get(key, 0) + int(r["n"] or 0)
    return out


def _configured(cfg: dict, live: dict | None, query: str) -> list[dict]:
    """Servers already set up here, as candidates the ranking reads like any other."""
    out = []
    for key, conf in ((cfg or {}).get("mcp_servers") or {}).items():
        conf = conf or {}
        cand = {"key": key, "registry_name": str(conf.get("origin") or key), "title": key,
                "description": str(conf.get("description") or conf.get("url") or ""), "here": True,
                "off": conf.get("enabled") is False}
        if query and fit(query, cand) > 3:
            continue
        out.append(cand)
    return out


def row(query: str, cand: dict, cfg: dict, live: dict | None, used: dict[str, int]) -> dict:
    """One candidate as the chat shows it. The kind is servicefind's, the agent's own reading."""
    h = servicefind._hit(query, cand, cfg, live)
    kind = h["kind"]
    if cand.get("here") and kind not in ("connected", "setup", "waiting"):
        kind = "waiting"
    key = h["key"] or str(cand.get("key") or "")
    n = used.get(key, 0)
    notes = []           # what the tier's heading doesn't already say
    if n:
        notes.append(f"used {n} time{'' if n == 1 else 's'} in the last {USE_DAYS} days")
    if cand.get("off"):
        notes.append("switched off here")
    elif cand.get("remote_url") and kind in ("checked", "vendor", "registry"):
        notes.append("sign in, nothing installs here")
    if h["needs"] and kind not in ("connected", "setup"):
        notes.append("needs " + ", ".join(h["needs"][:2]))
    why = " · ".join([TIER[kind]] + notes)
    action = "open" if cand.get("off") else ACTION[kind]
    title = str(cand.get("title") or cand.get("registry_name") or key).split("/")[-1][:60]
    return {"key": key, "registry_name": h["registry_name"] or key, "title": title,
            "says": h["says"], "tier": kind, "rank": servicefind.ORDER.index(kind),
            "why": why, "notes": " · ".join(notes), "action": action, "uses": n, "fit": fit(query, cand),
            "homepage": h["homepage"], "remote": h["remote"]}


def order(rows: list[dict]) -> list[dict]:
    """Tier first; inside it, used before, then how well the name fits. One row per server."""
    seen, out = set(), []
    for r in sorted(rows, key=lambda r: (r["rank"], -min(r["uses"], 999), r["fit"], r["title"].lower())):
        k = r["key"] or r["registry_name"]
        if k in seen or r["fit"] > 3 and r["rank"] > 2:
            continue
        seen.add(k)
        out.append(r)
    return out


async def find(cfg: dict, store, query: str, live: dict | None = None, limit: int = LIMIT,
               deep: bool = True) -> dict:
    """What can be connected for `query`, ranked. Never raises: a source that fails is one fewer
    place looked in, and `looked` says which were."""
    from . import mcp_store
    query = " ".join(str(query or "").split())[:80]
    used = uses(store)
    cands = _configured(cfg, live, query)
    looked = ["here"]
    if query:
        try:
            got = await asyncio.wait_for(mcp_store.search_any(query, limit=30, store=store), FIND_S)
            looked.append("catalogue and registry")
        except Exception:                                            # noqa: BLE001
            got = []
        have = {c["key"] for c in cands}
        cands += [c for c in got if c.get("key") not in have]
    else:
        from . import mcp_catalog
        have = {c["key"] for c in cands}
        cands += [c for c in mcp_catalog.all_candidates() if c.get("key") not in have]
        looked.append("catalogue")
    rows = order([row(query, c, cfg, live, used) for c in cands])
    if deep and query and sum(1 for r in rows if r["rank"] <= 3) < DEEP_WHEN:
        try:
            more = await asyncio.wait_for(
                mcp_store.search_deep(query, limit=8, exclude={r["registry_name"] for r in rows}), FIND_S)
            looked.append("npm and GitHub")
        except Exception:                                            # noqa: BLE001
            more = []
        rows = order(rows + [row(query, c, cfg, live, used) for c in more])
    return {"query": query, "rows": rows[:max(1, int(limit))], "looked": looked,
            "tiers": [{"id": k, "words": TIER[k]} for k in servicefind.ORDER]}


def text(found: dict) -> str:
    """The same list for a terminal."""
    rows = found.get("rows") or []
    if not rows:
        return f"Nothing found for {found.get('query')!r}. Looked in: {', '.join(found.get('looked') or [])}."
    out, tier = [], None
    for r in rows:
        if r["tier"] != tier:
            tier = r["tier"]
            out.append(f"\n{TIER[tier]}")
        out.append(f"  {r['title']:<28} {r['registry_name'][:48]}")
        if r["says"]:
            out.append(f"  {'':<28} {r['says'][:90]}")
    return "\n".join(out).lstrip("\n")
