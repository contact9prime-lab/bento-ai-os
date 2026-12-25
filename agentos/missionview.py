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

import time

from . import flows as flowsmod
from . import together

# what a sink is, in words (a mission may deliver to several)
SINK_WORDS = {
    "origin": "back to whoever asked",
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
    # the missions and departments it started (permissions.calls): each is a run of its own,
    # marked as started by this mission, so it is read back from there with its answer
    try:
        end = r.get("finished_at") or time.time()
        started = store.db.execute(
            "SELECT ref, status, output, fault, started_at, finished_at FROM fabric_runs WHERE kind='flow' "
            "AND origin_surface='mission' AND origin_ref=? AND started_at>=? AND started_at<=? "
            "ORDER BY started_at LIMIT 20", (name, float(r.get("started_at") or 0), float(end))).fetchall()
    except Exception:  # noqa: BLE001
        started = []
    for c in started:
        c = dict(c)
        said = flowsmod.calls_words(store, [c["ref"]])[0]
        lines.append({"t": float(c["started_at"] or 0), "kind": "hand", "who": master, "to": c["ref"],
                      "text": f"starts {said}"})
        if c.get("finished_at"):
            ok = c.get("status") == "ok"
            lines.append({"t": float(c["finished_at"]), "kind": "back" if ok else "fail", "who": c["ref"],
                          "text": (f"answers: “{_cut(c.get('output'), 160)}”" if ok else
                                   f"stopped ({c.get('status')}): {_cut(c.get('fault'), 140)}")})
    lines.sort(key=lambda x: x["t"])
    more = max(0, len(lines) - MAX_STEPS)
    return {"run_id": rid, "status": r.get("status") or "", "fault": _cut(r.get("fault") or "", 200),
            "started": r.get("started_at") or 0,
            "finished": r.get("finished_at") or 0,
            "tokens": int(r.get("tokens_in") or 0) + int(r.get("tokens_out") or 0),
            "steps": lines[:MAX_STEPS], "more": more}


def link_of(store, g: dict, rec_names: dict, apps_by_name: dict) -> dict | None:
    """What a permission names that can be opened (an agent, an app, a mission or a flow), so the
    studio can make that name a door. Read from the permission itself; a thing that no longer
    exists here gets no door."""
    act, res = str(g.get("action") or ""), str(g.get("resource") or "")
    if act == "agent.invoke" and res.startswith("agent:subagent/"):
        name = res[len("agent:subagent/"):]
        if "@" not in name and store.get_subagent(name):
            return {"kind": "agent", "name": name, "label": "@" + name}
    if act == "agent.invoke" and res.startswith("agent:flow/") and store.get_flow(res[11:]):
        return {"kind": "mission", "name": res[11:], "label": res[11:]}
    if act == "app.call" and res.startswith("app:"):
        a = apps_by_name.get(res[4:])
        if a:
            return {"kind": "app", "id": a.get("id"), "name": a.get("name"), "label": a.get("name")}
    if act == "recording.replay" and res.startswith("recording:"):
        rid = res[len("recording:"):]
        if rec_names.get(rid):
            return {"kind": "flow", "id": rid, "name": rec_names[rid], "label": rec_names[rid]}
    return None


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
    if act == "agent.invoke" and res.startswith("agent:flow/"):
        said = (g.get("_calls") or {}).get(res[11:].lower()) or f"the {res[11:]} mission"
        return f"{who}: {no}start {said}"
    if act == "agent.invoke":
        return f"{who}: {no}hand work to @{res.rsplit('/', 1)[-1]}"
    if act.startswith("memory."):
        return f"{who}: {no}{'write' if act.endswith('write') else 'read'} memory"
    if act.startswith("kg."):
        return f"{who}: {no}{'add to' if act.endswith('write') else 'read'} the knowledge graph"
    if act == "net.fetch":
        place = res[4:] if res.startswith("net:") else res
        place = place.split("://", 1)[-1].rstrip("*").rstrip("/") or "the web"
        return f"{who}: {no}fetch pages from {place}"
    if act == "fs.read" or act == "fs.write":
        return f"{who}: {no}{'write' if act == 'fs.write' else 'read'} files in {res[3:] if res.startswith('fs:') else res}"
    site = res[5:] if res.startswith("site:") else res
    if act == "browser.read":
        return f"{who}: {no}read {site} in your browser"
    if act == "browser.act":
        return f"{who}: {no}click and type on {site}"
    if act == "browser.commit":
        return f"{who}: {no}post, send or pay on {site} without asking"
    if act == "recording.replay":
        name = names.get(res[10:], "") if (names := (g.get("_rec_names") or {})) else ""
        return f"{who}: {no}replay the recording {name or res[10:]}"
    return f"{who}: {no}{act} on {res}"


USAGE_DAYS = 30              # how far back "what it has used" reads the ledger
USAGE_REFUSED = 8            # refusals outside its executor, listed at most


def _run_ids(store, name: str, since: float) -> list[str]:
    """This mission's runs since `since`, and the runs inside them (its specialists' hand-overs,
    two levels down): the runs whose ledger rows are the mission's."""
    try:
        top = [r[0] for r in store.db.execute(
            "SELECT id FROM fabric_runs WHERE kind='flow' AND ref=? AND started_at>=?", (name, since))]
    except Exception:                                            # noqa: BLE001
        return []
    out, layer = list(top), list(top)
    for _ in range(2):
        if not layer:
            break
        q = ",".join("?" * len(layer))
        try:
            layer = [r[0] for r in store.db.execute(f"SELECT id FROM fabric_runs WHERE parent_run IN ({q})", layer)]
        except Exception:                                        # noqa: BLE001
            layer = []
        out += layer
    return out[:2000]


def usage(store, name: str, grants: list[dict], days: int = USAGE_DAYS) -> dict:
    """What the mission has actually done with its executor, read from the ledger: for each
    permission (by its key) how many steps it allowed and when last, and the steps it refused
    that no permission covers. Asked for as "the executors of the mission should be the same way
    as the app and agents, with the permission list and what has been permitted to execute"."""
    import fnmatch
    since = time.time() - days * 86400
    ids = _run_ids(store, name, since)
    per = {g["key"]: {"used": 0, "refused": 0, "last": 0.0} for g in grants}
    stray: dict = {}
    if not ids:
        return {"by_key": per, "refused": [], "days": days, "runs": 0}
    rows = []
    for i in range(0, len(ids), 500):
        part = ids[i:i + 500]
        q = ",".join("?" * len(part))
        try:
            rows += store.db.execute(f"SELECT action, resource, effect, ts FROM audit WHERE run_id IN ({q}) "
                                     f"AND ts>=? AND action NOT IN ('model.use','grant.write','grant.revoke')",
                                     (*part, since)).fetchall()
        except Exception:                                        # noqa: BLE001
            pass
    for action, resource, effect, ts in rows:
        hit = next((g for g in grants if g.get("effect") != "deny" and g["action"] == action
                    and fnmatch.fnmatchcase(str(resource or ""), str(g["resource"] or ""))), None)
        if hit:
            u = per[hit["key"]]
            if effect == "allow":
                u["used"] += 1
                u["last"] = max(u["last"], float(ts or 0))
            elif effect == "deny":
                u["refused"] += 1
        elif effect == "deny":
            k = f"{action} {resource}"
            say = grant_words({"action": action, "resource": resource, "principal_kind": "flow"}, name)
            s = stray.setdefault(k, {"action": action, "resource": resource, "times": 0, "last": 0.0,
                                     "say": say.split(": ", 1)[-1]})
            s["times"] += 1
            s["last"] = max(s["last"], float(ts or 0))
    refused = sorted(stray.values(), key=lambda s: -s["last"])[:USAGE_REFUSED]
    return {"by_key": per, "refused": refused, "days": days,
            "runs": len([1 for _ in ids])}


def detail(store, cfg: dict, name: str) -> dict | None:
    """Everything a mission is, in the order it happens. None when there is no such mission."""
    f = store.get_flow(name)
    if not f:
        return None
    perms = f.get("permissions") or {}
    grants, seen = [], set()
    rec_names = {str(r.get("id") or ""): str(r.get("name") or "") for r in perms.get("recordings") or []
                 if isinstance(r, dict)}
    apps_by_name = {}
    try:
        apps_by_name = {str(a.get("name") or "").lower(): a for a in store.list_apps()}
    except Exception:  # noqa: BLE001
        pass
    call_names = flowsmod.clean_calls(perms.get("calls") or [])
    call_words = flowsmod.calls_words(store, call_names)
    calls = [{"name": n, "words": w, "kind": "department" if w.endswith(" department") else "mission",
              "missing": not store.get_flow(n)} for n, w in zip(call_names, call_words)]
    for g in flowsmod.declared_grants(f, with_off=True):
        # a site the mission names and a recording that works on it grant the same row: say it once
        k = (g["principal_kind"], g["principal_id"], g["action"], g["resource"], g["effect"])
        if k in seen:
            continue
        seen.add(k)
        g = {**g, "_rec_names": rec_names, "_calls": {c["name"].lower(): c["words"] for c in calls}}
        grants.append({"who": f"{g['principal_kind']}:{g['principal_id']}", "action": g["action"],
                       "resource": g["resource"], "effect": g["effect"], "note": g.get("note") or "",
                       "key": flowsmod.grant_key(g), "on": not g.get("off"),
                       "say": grant_words(g, f["name"]),
                       **({"link": lk} if (lk := link_of(store, g, rec_names, apps_by_name)) else {})})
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
    roster = [_member(store, cfg, m) for m in f.get("roster") or []]
    # Each part carries the keys of the permissions it holds (`who` is the principal the gate
    # decides for), so the mission's flow can say what every part may do, as App Studio does for
    # an app. A permission written for nobody on the flow (an older row) is the mission's own.
    held = {f"subagent:{m['name']}": m for m in roster if not m.get("linked")}
    mine = []
    for g in grants:
        m = held.get(g["who"])
        (m.setdefault("grants", []) if m is not None else mine).append(g["key"])
    for m in roster:
        m.setdefault("grants", [])
    sinks = sinks or [{"kind": "report", "words": SINK_WORDS["report"]}]
    starts = trig or [{"kind": "hand", "words": "when you start it", "armed": True, "fires": 0}]
    return {
        "name": f["name"], "title": f.get("description") or f["name"], "recipe": f.get("job") or "",
        "enabled": bool(f.get("enabled")), "space": f.get("space_id") or "",
        "starts": starts,
        "told": f.get("mission") or "",
        "master": {"name": f"{f['name']}-master",
                   "words": ("reads the brief, hands pieces to the people below, checks what comes "
                             "back and finishes") if f.get("roster") else
                            ("reads the brief and does the work itself, with its own executor below, "
                             "then finishes"),
                   "grants": mine},
        "roster": roster,
        "tools": list(perms.get("tools") or []),
        "memory": perms.get("memory") or "",
        "net": list(perms.get("net") or []),
        "reads": list(perms.get("fs_read") or []),
        "writes": list(perms.get("fs_write") or []),
        "sites": sites, "recordings": recs, "db": db,
        "devices": perms.get("devices") or {},
        "grants": grants,
        # what each permission was used for, and what it was refused outside them (the ledger)
        "usage": usage(store, f["name"], grants),
        # what the executor holds that a person may add to or take from (PUT …/executor/parts)
        "parts": {"sites": [{"site": s.get("site"), "mode": "read" if not s.get("act") else
                             ("auto" if s.get("publish") == "auto" else "ask")}
                            for s in perms.get("sites") or [] if isinstance(s, dict)],
                  "recordings": [str(r.get("name") or "") for r in perms.get("recordings") or [] if isinstance(r, dict)],
                  "tools": list(own["tools"]), "runs_per_day": own["runs_per_day"],
                  "calls": call_names},
        # the missions and departments it may start while it runs (permissions.calls)
        "calls": calls,
        # its own executor: what the mission does itself, the apps it may call, its run limit
        "own": {"tools": own["tools"], "apps": apps, "runs_per_day": own["runs_per_day"],
                "runs_today": flowsmod.runs_today(store, f["name"]) if own["runs_per_day"] else 0,
                "words": flowsmod.own_words(own, apps)
                + (["May start " + _and([c["words"] for c in calls])] if calls else [])},
        "limits": {"steps": f.get("max_steps"), "seconds": f.get("max_seconds"),
                   "hand_overs": f.get("max_delegations"), "autonomy": f.get("autonomy_cap") or ""},
        "delivers": sinks,
        "summary": summary(f["name"], starts, roster, grants, sinks, bool(f.get("enabled")),
                           calls=[c["words"] for c in calls]),
        "last": last_run(store, f["name"]),
        "belongs": together.of(store, "mission", f["name"]),
        # what the AI assumed when it drafted this one, until a person turns it on (flows.save_draft)
        "draft": {k: (f.get("draft") or {}).get(k) for k in ("notes", "warnings", "agents_created")}
                 if (f.get("draft") or {}).get("model") else None,
    }


def _and(words: list[str]) -> str:
    words = [w for w in words if w]
    return words[0] if len(words) < 2 else ", ".join(words[:-1]) + " and " + words[-1]


def summary(name: str, starts: list[dict], roster: list[dict], grants: list[dict],
            sinks: list[dict], enabled: bool, calls: list[str] | None = None) -> str:
    """What the mission does, in three or four short sentences, built from its definition. The
    head of the Mission Studio and of `bento job show`, so a person reads the whole flow before
    any of its parts ("today it is very vague in terms of the flow")."""
    when = " or ".join(s.get("words") or "" for s in starts[:3]) or "when you start it"
    people = [m["name"] for m in roster]
    out = [f"It starts {when}."
           + ("" if enabled else " It is switched off, so nothing starts it until you turn it on.")]
    if people:
        out.append(f"Its orchestrator reads the brief and hands work to {_and(people[:6])}"
                   + (f" and {len(people) - 6} more" if len(people) > 6 else "") + ".")
    else:
        out.append("Its orchestrator reads the brief and does the work itself.")
    if calls:
        out.append(f"It may start {_and(calls[:6])}" + (f" and {len(calls) - 6} more" if len(calls) > 6 else "")
                   + (", each as its own run." if len(calls) > 1 else ", as its own run."))
    allow = [g for g in grants if g.get("effect") != "deny"]
    on = sum(1 for g in allow if g.get("on", True))
    off = len(allow) - on
    out.append(f"It may use {on} permission{'' if on == 1 else 's'}"
               + (f" ({off} turned off)" if off else "") + ", and asks you about anything else.")
    out.append("Its result: " + _and([s.get("words") or s.get("kind") or "" for s in sinks]) + ".")
    return " ".join(out)


def text(d: dict) -> str:
    """The same answer for a terminal (`bento job show NAME`)."""
    if not d:
        return "No mission by that name."
    out = [f"{d['title']}  ({d['name']}{', switched off' if not d['enabled'] else ''})", ""]
    for k in ("project", "goal"):
        if (d.get("belongs") or {}).get(k):
            out.append(f"For the {k} {d['belongs'][k]['title']}.")
    if d.get("summary"):
        out += [d["summary"], ""]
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
    out.append("4. Its executor")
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
