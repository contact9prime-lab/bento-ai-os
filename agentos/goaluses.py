"""The services a goal names, how each stands here, and who on its team uses them.

A goal that says "on INDmoney" is about a service. The goal is the orchestrator: it has a company
working for it, led by the lead, and each agent reaches a service through its own executor. So
Bento's part of a step is done by the agent whose step it is, with the goal's services in its
hands; and when that agent can't reach one (not connected, not signed in, not answering), the
goal says so to the person with the way to fix it. Nobody works round a service with a form to
fill in.

Reported with a screenshot of a goal on INDmoney whose next step was a sheet to fill in by hand:
"instead of connecting to mcp it is throwing issues … those things are not getting thrown back at
me to check … the connection seems missing", and "the connections should be done through the
agents … the goal is the orchestrator and it has company to work on its behalf which is led by the
lead agents and agents have executors".

Nothing is stored. The names are read from the goal's own words, how each stands from the running
MCP manager (None in a terminal, where no server runs), and what went wrong from the ledger.

Faces. GUI: the goal's page (the card on top, Who is on it). TUI: `bento goals show`. Phone: the
Brief item it files. SUI: the same page.
"""
from __future__ import annotations

import contextlib
import contextvars
import re
import time

#: The services lent to whoever works for a goal right now, as "mcp:<server>" entries. Set by the
#: server around a goal's own work, read by `ControlPlane.run_subagent`. A contextvar on purpose:
#: a desk's master hands work to its people in tasks of their own, and each inherits it.
LENT: contextvars.ContextVar = contextvars.ContextVar("goal_uses", default=())

#: Server names that are ordinary words: a goal that says "save time" isn't about a server called time.
PLAIN = frozenset("filesystem files file memory fetch time git search browser everything notes calendar mail email maps weather drive "
                  "docs sheets slides database postgres sqlite test demo local server tools web".split())
#: Catalogue names that are ordinary words too: they count as a name (written with a capital), or
#: when the goal is about that kind of work.
ORDINARY = frozenset("kite runway replicate fal linear notion".split())
TROUBLE_S = 86400
WAITS = ("signin", "missing", "off", "error", "held")
#: What a lookup may call besides the services' own reading tools.
LOOK_TOOLS = ("recall", "kg_query", "fetch_url", "read_file", "list_dir", "search_files", "use_skill")


def _low(text) -> str:
    return " ".join(str(text or "").lower().replace("_", " ").replace("-", " ").split())


def _hit(low: str, name: str) -> bool:
    n = _low(name)
    return bool(n) and bool(re.search(r"(?<![a-z0-9])" + re.escape(n) + r"(?![a-z0-9])", low))


def text_of(store, goal: dict) -> str:
    """Every word of the goal that can name a service: what it is, its finish, its steps and what was answered."""
    out = [goal.get(k) or "" for k in ("title", "target", "start", "why")]
    with contextlib.suppress(Exception):
        from . import goals
        for s in goals.steps(store, goal["id"]):
            if s["state"] in ("todo", "doing") or s["kind"] == "question":
                out += [s["title"], s.get("detail") or "", s.get("note") or ""]
    return "\n".join(str(x) for x in out if x)[:6000]


def named(cfg: dict, text: str) -> list[dict]:
    """The services these words name: ones set up here (by their own name, or the name people call them), then
    known ones that aren't set up. Each: name, server ('' when not set up), key, registry."""
    from . import mcp_catalog, needs
    low, out, seen = _low(text), [], set()
    servers = {str(n): c for n, c in ((cfg or {}).get("mcp_servers") or {}).items() if isinstance(c, dict)}
    kind = (needs.kind_of(text) or {}).get("id") or ""
    cat = {e["key"]: e for e in mcp_catalog.all_candidates()}

    def of_server(key: str, ent: dict) -> str:
        for n, c in servers.items():
            if n.lower() in (key, _low(ent["title"]).replace(" ", "-"), _low(ent["title"])) or (ent.get("remote_url") and str(c.get("url") or "").rstrip("/") == ent["remote_url"].rstrip("/")):
                return n
        return ""
    for key, ent in cat.items():
        row = needs.CATALOG_KINDS.get(key) or {}
        names = list(dict.fromkeys([ent["title"], key, *(row.get("aliases") or [])]))
        got = False
        for a in names:
            if not _hit(low, a):
                continue
            if _low(a) in ORDINARY and not (kind and kind in (row.get("kinds") or [])) and not re.search(r"(?<![A-Za-z0-9])" + re.escape(a[:1].upper() + a[1:]) + r"(?![A-Za-z0-9])", text or ""):
                continue
            got = True
            break
        srv = of_server(key, ent)
        if (got or (srv and srv.lower() not in PLAIN and _hit(low, srv))) and key not in seen:
            seen.add(key)
            out.append({"name": ent["title"], "server": srv, "key": key, "registry": ent["registry_name"]})
    taken = {r["server"] for r in out if r["server"]}
    for n in servers:
        if n in taken or n.lower() in PLAIN or len(n) < 3 or not _hit(low, n):
            continue
        out.append({"name": n, "server": n, "key": "", "registry": ""})
    return out[:6]


def _why(err: str) -> str:
    """A server's error, as one short plain clause."""
    s = " ".join(str(err or "").split())
    s = re.split(r"(?<=[.!?])\s", s)[0] if s else ""
    return s[:160].rstrip(".")


def _signin_words(err: str) -> bool:
    return bool(re.search(r"\b(sign[ -]?in|signed out|log ?in|401|unauthor|token (has )?expired|expired token|invalid[_ ]token|not authenti)", str(err or ""), re.I))


def state_of(cfg: dict, row: dict, live: list | None) -> dict:
    """How one named service stands here, in a word and a sentence, with what the person can do about it."""
    name, srv = row["name"], row["server"]
    out = {**row, "state": "", "say": "", "act": "", "tools": 0}
    if not srv:
        return {**out, "state": "missing", "say": f"{name} isn’t connected here yet.", "act": "connect" if row["registry"] else "open"}
    conf = ((cfg or {}).get("mcp_servers") or {}).get(srv) or {}
    if conf.get("enabled") is False:
        return {**out, "state": "off", "say": f"{name} is switched off here.", "act": "open"}
    if live is None:
        return {**out, "state": "setup", "say": f"{name} is set up here."}
    x = next((s for s in live if str(s.get("name") or "") == srv), None)
    if x is None:
        return {**out, "state": "error", "say": f"{name} is set up here and isn’t running.", "act": "retry"}
    st, err = str(x.get("status") or ""), str(x.get("error") or "")
    if x.get("held"):
        return {**out, "state": "held", "say": f"{name} was stopped here: {_why(err) or 'it connected somewhere nobody allowed'}.", "act": "open"}
    if st == "authorizing" or (x.get("auth") == "oauth" and not x.get("authorized")) or (st == "error" and _signin_words(err)):
        return {**out, "state": "signin", "say": f"{name} isn’t signed in here.", "act": "signin"}
    if st == "error":
        return {**out, "state": "error", "say": f"{name} isn’t answering" + (f": {_why(err)}." if _why(err) else "."), "act": "retry"}
    if st != "connected":
        return {**out, "state": "starting", "say": f"{name} is still connecting."}
    n = len(x.get("tools") or [])
    return {**out, "state": "ready", "say": f"{name} is connected.", "tools": n}


def trouble(store, cid: str, server: str, now: float | None = None) -> dict | None:
    """What this goal's agents were refused or failed at on one service in the last day, from the ledger:
    how many times, and the last one in the service's own words. None when nothing went wrong."""
    if not cid or not server:
        return None
    now = now or time.time()
    try:
        rows = store.db.execute(
            "SELECT outcome, detail, ts, principal_kind, principal_id FROM audit WHERE conversation_id=? AND action='mcp.use' AND resource LIKE ? "
            "AND ts>? AND outcome='error' ORDER BY ts DESC LIMIT 20", (cid, f"mcp:{server}/%", now - TROUBLE_S)).fetchall()
        ok = store.db.execute("SELECT MAX(ts) AS t FROM audit WHERE conversation_id=? AND action='mcp.use' AND resource LIKE ? AND outcome='ok'",
                              (cid, f"mcp:{server}/%")).fetchone()
    except Exception:                                                 # noqa: BLE001
        return None
    rows = [r for r in rows if not (ok and ok["t"] and ok["t"] > r["ts"])]          # it has worked since: that was then
    if not rows:
        return None
    last = " ".join(str(rows[0]["detail"] or "").replace("[error]", "").split())
    who = rows[0]["principal_id"] if rows[0]["principal_kind"] == "subagent" else ""
    return {"n": len(rows), "last": last[:200], "at": rows[0]["ts"], "who": who, "signin": _signin_words(last)}


def of(cfg: dict, store, goal: dict, live: list | None = None, now: float | None = None) -> list[dict]:
    """Every service this goal names, as it stands now. A connected one its agents were refused by says so."""
    out = []
    for row in named(cfg, text_of(store, goal)):
        r = state_of(cfg, row, live)
        if r["state"] == "ready":
            t = trouble(store, goal.get("conversation_id") or "", r["server"], now)
            if t:
                n = "once" if t["n"] == 1 else "twice" if t["n"] == 2 else f"{t['n']} times"
                who = ("@" + t["who"]) if t["who"] else "Your agents"
                # it is connected, so it stays in its agents' hands: trying again is how this clears
                if t["signin"]:
                    r.update(trouble=True, act="signin", say=f"{r['name']} asked {who.replace('Your agents', 'your agents')} to sign in again.")
                else:
                    r.update(trouble=True, act="retry", say=f"{who} got an error from {r['name']} {n} today" + (f": {t['last'][:140].rstrip('.')}." if t["last"] else "."))
        out.append(r)
    return out


def waits(rows: list) -> list[dict]:
    """The ones the person has to look at: nobody can use them, or they refused the goal's agents today."""
    return [r for r in rows or [] if r["state"] in WAITS or r.get("trouble")]


def hands(rows: list) -> tuple:
    """What whoever works for this goal gets to see: each connected service, as an agent's kit names one."""
    return tuple("mcp:" + r["server"] for r in rows or [] if r["state"] == "ready" and r["server"])


def sig(rows: list) -> str:
    """What Bento's part of a step was made with. A service connected since then is a reason to do it again."""
    return ",".join(sorted(f"{r['server'] or r['key'] or r['name']}:{'ready' if r['state'] == 'ready' else 'no'}" for r in rows or []))


def note(rows: list, prefix: str = "") -> str:
    """What whoever does the work hears about this goal's services. Empty when it names none."""
    if not rows:
        return ""
    out = ["The services this goal names, and how each stands on this computer:"]
    for r in rows:
        if r["state"] == "ready":
            if r.get("trouble"):
                out.append(f"- {r['name']}: connected, and it went wrong today. {r['say']} Try it once more. If it refuses again, say exactly what it said and stop.")
                continue
            out.append(f"- {r['name']}: connected. Its tools are yours for this goal (they start {prefix}mcp_{re.sub(r'[^A-Za-z0-9_]', '_', r['server'])}_). "
                       "Read what the work needs from it yourself. Never ask the person to copy by hand what it can give you.")
        elif r["state"] in ("setup", "starting"):
            out.append(f"- {r['name']}: {r['say']}")
        else:
            out.append(f"- {r['name']}: {r['say']} Nobody can read from it until the person puts that right, and Bento shows them the button for it. "
                       "Say plainly that this is what holds the work up and what you will read once it works. Don't design a way round it by hand, "
                       "and don't go looking for another door to the same service.")
    out.append("If one of them refuses you or answers with an error, stop and say exactly what it said. That is passed to the person as it is.")
    return "\n".join(out)


def doer(cfg: dict, store, goal: dict, step: dict) -> dict:
    """Who on this goal's team does the looking for a step: the specialist it fits, a department's head, or the
    lead. {"name", "defn" (None for the lead), "words"}: the same choice Bento's own steps are given out by."""
    from . import goals
    lead = str((cfg or {}).get("agent_name") or "Bento")
    owner = ""
    with contextlib.suppress(Exception):
        owner = goals.owner_for(cfg, store, f"{step.get('title') or ''} {step.get('detail') or ''}", goal.get("company") or "")
    kind, _, name = (owner or "lead").partition(":")
    if kind == "department":
        with contextlib.suppress(Exception):
            from . import company
            d = next((x for x in company.departments_of(cfg, store, goal.get("company") or "") if x["name"] == name), None)
            head = (d or {}).get("lead") or next(iter((d or {}).get("members") or []), "")
            defn = store.get_subagent(head) if head else None
            if defn and defn.get("enabled") is not False:
                return {"name": head, "defn": defn, "words": f"@{head}, {name}"}
    if kind == "agent":
        defn = store.get_subagent(name)
        if defn and defn.get("enabled") is not False:
            return {"name": name, "defn": defn, "words": "@" + name}
    return {"name": lead, "defn": None, "words": lead}


def words(rows: list) -> str:
    """For a terminal: one line for each."""
    return "\n".join(f"  {'!' if r['state'] in WAITS or r.get('trouble') else '✓' if r['state'] == 'ready' else '·'} {r['say']}"
                     + ({"signin": "  Sign in: Store → Connectors.", "connect": "  Connect it: Store → Connectors.", "retry": "  Try again: Store → Connectors.",
                         "open": "  See Store → Connectors."}.get(r["act"], "")) for r in rows or [])
