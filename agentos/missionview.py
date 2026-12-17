"""A mission taken apart: how it starts, what it is told, who works on it, what it may reach,
where its answer goes, and what its last run did, step by step.

Asked for as "the mission shows what is being executed, but I don't get the details, like
what the flow of the mission is, what are the things inside it". Missions → Run listed a
mission's last outcome and counts; the flow was only in Build's editor, as fields.

Every line is read from the records the mission already has (its flow row, its triggers,
the grants its definition writes, its runs and their events), never kept a second time.
Free of HTTP and asyncio, so `bento job show` reads the same answer with the server down.
"""
from __future__ import annotations

from . import flows as flowsmod

# what a sink is, in words (a mission may deliver to several)
SINK_WORDS = {
    "report": "left in Reports",
    "notify": "a notification on this machine",
    "telegram": "a message on Telegram",
    "whatsapp": "a message on WhatsApp",
    "email": "an email",
    "brief": "items in your Brief",
}

MAX_STEPS = 40          # lines of the last run shown; the run's own page has the rest
TEXT_CAP = 600


def _cut(s, n=TEXT_CAP) -> str:
    s = " ".join(str(s or "").split())
    return s if len(s) <= n else s[: n - 1].rsplit(" ", 1)[0] + "…"


def _trigger(t: dict) -> dict:
    """One way the mission starts, in words, with whether it is armed."""
    c = t.get("config") or {}
    k = t.get("kind") or ""
    days = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]
    if k == "cron":
        ty = c.get("type")
        if ty == "daily":
            w = f"every day at {c.get('at', '')}"
        elif ty == "weekly":
            d = c.get("day")
            w = f"every {days[d] if isinstance(d, int) and 0 <= d < 7 else d} at {c.get('at', '')}"
        elif ty == "interval":
            w = f"every {c.get('minutes')} minutes"
        else:
            w = "once, at a time set"
    elif k == "message":
        w = f"when a message says “{_cut(c.get('pattern') or c.get('text') or '…', 60)}”"
    elif k == "webhook":
        w = "when its web address is called"
    elif k == "os_event":
        w = f"on {c.get('event', 'an event on this machine')}"
    elif k == "flow_done":
        w = f"after the mission “{c.get('flow', '?')}” finishes"
    elif k == "device":
        from . import devtrig
        w = devtrig.words(c)
    else:
        w = k or "a trigger"
    return {"kind": k, "words": w, "armed": bool(t.get("enabled")), "fires": int(t.get("fires") or 0)}


def _member(store, cfg, m) -> dict:
    """One person on the roster: who, why they are there, what they can use, which brain."""
    name = m["subagent"] if isinstance(m, dict) else str(m)
    why = (m.get("why") if isinstance(m, dict) else "") or ""
    out = {"name": name, "why": _cut(why, 200), "tools": [], "brain": "", "linked": "@" in name,
           "missing": False}
    if "@" in name:
        out["brain"] = "on a linked team, under its gate"
        return out
    d = store.get_subagent(name)
    if not d:
        out["missing"] = True
        return out
    out["about"] = _cut(d.get("description") or "", 200)
    out["tools"] = list(d.get("tools") or [])[:30]
    try:
        from .fabric import agent_brain
        b = agent_brain(cfg, d)
        out["brain"] = (b.get("provider_name") or b.get("provider") or "") + \
            (f" · {b['model']}" if b.get("model") else "")
    except Exception:  # noqa: BLE001
        out["brain"] = ""
    return out


def _step(ev: dict, who: str) -> dict | None:
    """One event of a run as a line a person reads, or None for bookkeeping."""
    p = ev.get("payload") or {}
    k = ev.get("type") or ev.get("kind") or ""
    t = float(ev.get("ts") or 0)
    if k == "node_add":
        return {"t": t, "kind": "hand", "who": who, "to": p.get("agent", ""),
                "text": f"hands “{_cut(p.get('task'), 160)}” to {p.get('agent', '?')}"}
    if k == "artifact":
        st = p.get("status") or ""
        return {"t": t, "kind": "back" if st == "ok" else "fail", "who": p.get("agent", ""),
                "text": (f"hands back {p.get('bytes', 0)} characters"
                         + (f": “{_cut(p.get('preview'), 160)}”" if p.get("preview") else "")
                         + ("" if st == "ok" else f" ({st})"))}
    if k == "step" and p.get("status") == "start":
        return {"t": t, "kind": "tool", "who": who, "text": f"uses {p.get('tool', '?')}"
                + (f": {_cut(p.get('detail'), 100)}" if p.get("detail") else "")}
    if k == "approval":
        s = p.get("state")
        if s == "asked":
            return {"t": t, "kind": "ask", "who": who,
                    "text": f"asks you before {p.get('tool', 'a step')}"
                    + (f": {_cut(p.get('reason'), 140)}" if p.get("reason") else "")}
        return {"t": t, "kind": "ask", "who": who,
                "text": {"allowed": "you allowed it", "denied": "you said no",
                         "parked": "it waits for you in the Brief"}.get(s, s or "")}
    if k == "review" and p.get("phase") == "done":
        return {"t": t, "kind": "review", "who": p.get("reviewer", ""),
                "text": f"{p.get('outcome') or p.get('verdict') or 'reviewed it'}"
                + (f": {_cut(p.get('line'), 140)}" if p.get("line") else "")}
    if k == "audit" and p.get("phase") == "done":
        return {"t": t, "kind": "review", "who": p.get("auditor", "auditor"),
                "text": f"audit {p.get('verdict', '')}" + (f": {_cut(p.get('line'), 140)}" if p.get("line") else "")}
    if k == "fault":
        return {"t": t, "kind": "fail", "who": who, "text": f"stopped: {_cut(p.get('message'), 200)}"}
    if k == "log" and p.get("level") == "error":
        return {"t": t, "kind": "fail", "who": who, "text": _cut(p.get("text"), 200)}
    if k == "flow_end":
        st = p.get("status") or ""
        return {"t": t, "kind": "end" if st == "ok" else "fail", "who": who,
                "text": f"finished: {st}" + (f" · “{_cut(p.get('preview'), 200)}”" if p.get("preview") else "")
                + (f" · delivered to {', '.join(p['delivered'])}" if isinstance(p.get("delivered"), list)
                   and p.get("delivered") else "")}
    return None


def last_run(store, name: str) -> dict | None:
    """The newest run of the mission, read back as who did what, in order."""
    runs = store.fabric_runs_for(name, limit=1)
    if not runs:
        return None
    r = runs[0]
    rid = r.get("id") or ""
    master = f"{name}-master"
    lines = []
    for ev in store.fabric_events_for(rid, limit=400):
        s = _step(ev, master)
        if s:
            lines.append(s)
    # each specialist's own steps (a hand-over's run is a child of the mission's)
    for child in store.fabric_runs(limit=60, parent_run=rid):
        cid = child.get("id") or ""
        who = child.get("ref") or ""
        for ev in store.fabric_events_for(cid, limit=120):
            s = _step(ev, who)
            if s and s["kind"] in ("tool", "ask", "fail"):
                lines.append(s)
    lines.sort(key=lambda x: x["t"])
    more = max(0, len(lines) - MAX_STEPS)
    return {"run_id": rid, "status": r.get("status") or "", "fault": _cut(r.get("fault") or "", 200),
            "started": r.get("started_at") or 0,
            "finished": r.get("finished_at") or 0,
            "tokens": int(r.get("tokens_in") or 0) + int(r.get("tokens_out") or 0),
            "steps": lines[:MAX_STEPS], "more": more}


def grant_words(g: dict, mission: str) -> str:
    """One permission of a mission's executor, as a person says it: who, what, and where it runs
    (xray.where). The raw rule is still on the row for whoever wants it."""
    from .xray import where
    who = "the mission itself" if g.get("principal_kind") == "flow" else f"@{g.get('principal_id')}"
    act, res = str(g.get("action") or ""), str(g.get("resource") or "")
    no = "never " if g.get("effect") == "deny" else ""
    if act == "tool.use" and res.startswith("tool:"):
        t = res[5:].rstrip("*")
        return f"{who}: {no}use {t} (on {where(t)})"
    if act == "app.call":
        app = next((a for a in ((g.get("note") or "").split("the app ", 1)[1:2]) if a), "")
        app = app.split(" for ", 1)[0] if app else res[4:]
        return f"{who}: {no}call the app {app} (in its own executor)"
    if act == "mcp.use":
        return f"{who}: {no}use the server {res[4:].split('/', 1)[0]} (through the gate)"
    if act == "agent.invoke":
        return f"{who}: {no}hand work to @{res.rsplit('/', 1)[-1]}"
    if act.startswith("memory."):
        return f"{who}: {no}{'write' if act.endswith('write') else 'read'} memory"
    return f"{who}: {no}{act} on {res}"


def detail(store, cfg: dict, name: str) -> dict | None:
    """Everything a mission is, in the order it happens. None when there is no such mission."""
    f = store.get_flow(name)
    if not f:
        return None
    perms = f.get("permissions") or {}
    grants = []
    for g in flowsmod.declared_grants(f, with_off=True):
        grants.append({"who": f"{g['principal_kind']}:{g['principal_id']}", "action": g["action"],
                       "resource": g["resource"], "effect": g["effect"], "note": g.get("note") or "",
                       "key": flowsmod.grant_key(g), "on": not g.get("off"),
                       "say": grant_words(g, f["name"])})
    own = flowsmod.clean_own(perms.get("own") or {})
    apps = flowsmod.clean_apps(perms.get("apps") or [])
    sinks = []
    for s in f.get("sinks") or []:
        k = s.get("kind") if isinstance(s, dict) else str(s)
        sinks.append({"kind": k, "words": SINK_WORDS.get(k, k)})
    recs = []
    for r in perms.get("recordings") or []:
        try:
            recs.append({"id": r.get("id", ""), "words": flowsmod.recording_words(r)})
        except Exception:  # noqa: BLE001
            recs.append({"id": str(r.get("id", "")), "words": str(r.get("name", ""))})
    sites = []
    for s in perms.get("sites") or []:
        try:
            sites.append(flowsmod.site_words(s))
        except Exception:  # noqa: BLE001
            sites.append(str(s.get("host", "")) if isinstance(s, dict) else str(s))
    try:
        db = flowsmod.db_info(store, f["name"]) if perms.get("db") else None
    except Exception:  # noqa: BLE001
        db = None
    trig = [_trigger(t) for t in store.flow_triggers(flow=f["name"])]
    return {
        "name": f["name"], "title": f.get("description") or f["name"], "recipe": f.get("job") or "",
        "enabled": bool(f.get("enabled")), "space": f.get("space_id") or "",
        "starts": trig or [{"kind": "hand", "words": "when you start it", "armed": True, "fires": 0}],
        "told": f.get("mission") or "",
        "master": {"name": f"{f['name']}-master",
                   "words": ("reads the brief, hands pieces to the people below, checks what comes "
                             "back and finishes") if f.get("roster") else
                            ("reads the brief and does the work itself, with its own executor below, "
                             "then finishes")},
        "roster": [_member(store, cfg, m) for m in f.get("roster") or []],
        "tools": list(perms.get("tools") or []),
        "memory": perms.get("memory") or "",
        "net": list(perms.get("net") or []),
        "reads": list(perms.get("fs_read") or []),
        "writes": list(perms.get("fs_write") or []),
        "sites": sites, "recordings": recs, "db": db,
        "devices": perms.get("devices") or {},
        "grants": grants,
        # its own executor: what the mission does itself, the apps it may call, its run limit
        "own": {"tools": own["tools"], "apps": apps, "runs_per_day": own["runs_per_day"],
                "runs_today": flowsmod.runs_today(store, f["name"]) if own["runs_per_day"] else 0,
                "words": flowsmod.own_words(own, apps)},
        "limits": {"steps": f.get("max_steps"), "seconds": f.get("max_seconds"),
                   "hand_overs": f.get("max_delegations"), "autonomy": f.get("autonomy_cap") or ""},
        "delivers": sinks or [{"kind": "report", "words": SINK_WORDS["report"]}],
        "last": last_run(store, f["name"]),
    }


def text(d: dict) -> str:
    """The same answer for a terminal (`bento job show NAME`)."""
    if not d:
        return "No mission by that name."
    out = [f"{d['title']}  ({d['name']}{', switched off' if not d['enabled'] else ''})", ""]
    out.append("1. Starts")
    out += [f"   - {s['words']}{'' if s['armed'] else ' (not armed)'}" for s in d["starts"]]
    out.append("2. What it is told")
    out += ["   " + ln for ln in (d["told"] or "(nothing written)").splitlines()[:12]]
    out.append(f"3. Who works on it: {d['master']['name']} {d['master']['words']}")
    for m in d["roster"]:
        bits = [m.get("why") or m.get("about") or ""]
        if m.get("brain"):
            bits.append(m["brain"])
        out.append(f"   - {m['name']}{' (missing)' if m.get('missing') else ''}: "
                   + " · ".join(b for b in bits if b))
    out.append("4. What it may reach")
    for w in (d.get("own") or {}).get("words") or []:
        out.append(f"   {w}")
    if d["tools"]:
        out.append("   tools: " + ", ".join(d["tools"]))
    for k, w in (("net", "web"), ("reads", "reads folders"), ("writes", "writes folders")):
        if d[k]:
            out.append(f"   {w}: " + ", ".join(d[k]))
    for s in d["sites"]:
        out.append(f"   site: {s}")
    for r in d["recordings"]:
        out.append(f"   recording: {r['words']}")
    if d.get("db"):
        out.append(f"   its own database: {d['db'].get('words') if isinstance(d['db'], dict) else d['db']}")
    off = [g for g in d.get("grants") or [] if not g.get("on", True)]
    if off:
        out.append("   turned off: " + "; ".join(f"{g['action']} on {g['resource']}" for g in off))
    out.append("5. Delivers: " + ", ".join(s["words"] for s in d["delivers"]))
    last = d.get("last")
    out.append("6. Last run: " + ("none yet" if not last else f"{last['status']}, {last['tokens']} tokens"))
    for s in (last or {}).get("steps") or []:
        out.append(f"   {s['who'] or '·'}: {s['text']}")
    if last and last.get("more"):
        out.append(f"   …and {last['more']} more (bento flow events {last['run_id']})")
    return "\n".join(out)
