"""Flows: standing missions, their permissions, and what starts them.

A flow is the definition; `fabric.ControlPlane.run_flow` is the execution. This module
holds neither — it turns a definition into the two things the rest of the OS enforces:

  - GRANTS. What a flow may do is declared when it is defined, and materialised as real
    `grants` rows (source='definition'). There is no second permission system: the PDP
    that gates the main agent gates a flow's roster too, reading the same table the
    Permissions app shows. Re-saving a definition reconciles only the rows that
    definition wrote — a grant a person added by hand, or tapped "Always" on, is
    source='user' and is never touched.

  - TRIGGERS. What starts a flow is declared the same way. Cron and OS-event triggers
    materialise a real `tasks` row, because the scheduler already owns due-polling,
    claim-on-fire, cooldowns and the file/idle/notification/login pollers; a second
    implementation of any of that is a second set of bugs. Message and webhook triggers
    have no time dimension and are dispatched where the message or the request arrives.

Everything here is deliberately pure or store-only: no HTTP, no asyncio, no agent. That
is what lets the UI ask "what would saving this grant?" before anything is written.
"""

import json
import os
import re
import secrets
import time

TRIGGER_KINDS = ("cron", "message", "webhook", "os_event", "flow_done", "device", "repo")
FLOW_DONE_STATUSES = ("any", "ok", "failed")
OS_EVENTS = ("notification", "file_change", "login", "idle")
CRON_TYPES = ("interval", "daily", "weekly", "once")
# Monday first, as Python counts them; a name is what a person writes, the number is
# what the task row stores.
WEEKDAYS = ("monday", "tuesday", "wednesday", "thursday", "friday", "saturday", "sunday")

# Which run modes can actually DELIVER each OS event.
#
# Two of the four need AgentOS to own the Linux session, and the reason is in
# server.py: the notification daemon only claims org.freedesktop.Notifications in
# DE mode (claiming it as a guest would steal the host desktop's), and the
# session-start hook that fires `login` runs only in DE or KIOSK. `file_change`
# and `idle` are polled by the scheduler, so they work on a headless box too.
#
# An empty tuple means "every mode". Offering the other two on a hosted or
# headless machine is exactly the dead control this repo's honesty rule forbids:
# the trigger saves, sits in the editor looking armed, and can never once fire.
OS_EVENT_MODES = {
    "notification": ("de",),
    "login": ("de", "kiosk"),
    "file_change": (),
    "idle": (),
}


def os_event_problem(event: str, mode: str | None = None) -> str:
    """"" if this machine can deliver that OS event, else the sentence why not.

    One answer for every surface — the Flows editor greys the option with it, the
    save refuses with it, and the TUI and CLI can print it — so a machine can never
    offer a trigger it cannot fire. `mode` is resolved from the machine when not
    given, which is what lets a caller with no config ask.
    """
    need = OS_EVENT_MODES.get(event)
    if not need:                       # unknown event, or one that works anywhere
        return ""
    if mode is None:
        from . import runmode
        mode = runmode.resolve()[0]
    if mode in need:
        return ""
    return (f"'{event}' needs AgentOS to be your Linux session — this machine is "
            f"running it as an app on another desktop. Install the session "
            f"(`bento install-session`) and pick it at login, or use a webhook, a "
            f"file_change or an idle trigger instead.")
SINK_KINDS = ("origin", "telegram", "whatsapp", "gui", "notify", "report", "conversation")
MEMORY_SCOPES = ("none", "read", "read-space", "read-write")

DEFINITION_SOURCE = "definition"


def source_ref(flow_name: str) -> str:
    return f"flow:{flow_name}"


# ---------------------------------------------------------------------------
# Validation
# ---------------------------------------------------------------------------

_NAME_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_-]{0,48}$")


def validate(body: dict, store=None, pending: set | None = None) -> dict:
    """Normalise an incoming definition, or raise ValueError with a sentence a human can
    act on. Roster members are checked against the store because a flow whose roster
    names a subagent that does not exist is a flow that will fail at its first
    delegation, and it should fail at Save instead.

    `pending` names agents this definition is about to create (see `ensure_agents`), so a
    draft can be previewed before its specialists exist without the check going soft."""
    pending = pending or {a.get("name") for a in (body.get("new_agents") or [])
                          if isinstance(a, dict)}
    name = (body.get("name") or "").strip()
    if not _NAME_RE.match(name):
        raise ValueError("a flow name is 1-49 characters of letters, digits, '-' or '_'")
    mission = (body.get("mission") or "").strip()
    if not mission:
        raise ValueError("a flow needs a mission — what it is for, in your own words")
    roster = []
    for item in (body.get("roster") or []):
        if isinstance(item, str):
            item = {"subagent": item}
        sub = (item.get("subagent") or "").strip()
        if not sub:
            continue
        if "@" in sub:
            # an agent on a LINKED team (analyst@office): it works on that machine, so the
            # check is that the link exists here, not that the agent does
            agent, _, label = sub.partition("@")
            if not re.fullmatch(r"[A-Za-z0-9_.-]{1,64}", agent) or not label:
                raise ValueError(f"'{sub}' is not an agent on a linked team — write it as agent@link")
            if store is not None:
                from . import teamlink
                from . import users as _users
                if not teamlink.find(_users.current() or "", label):
                    raise ValueError(f"there is no linked team called '{label}' — link it first "
                                     f"(Settings → Team & Communications → Linked teams)")
        elif store is not None and sub not in pending and not store.get_subagent(sub):
            raise ValueError(f"no subagent named '{sub}' — create it in Workflows → Agents first")
        roster.append({"subagent": sub, "why": (item.get("why") or "").strip()[:200]})
    own_raw = (body.get("permissions") or {}).get("own") if isinstance(body.get("permissions"), dict) else None
    calls_raw = (body.get("permissions") or {}).get("calls") if isinstance(body.get("permissions"), dict) else None
    if not roster and not clean_own(own_raw or {}).get("tools") and not clean_calls(calls_raw or []):
        raise ValueError("a mission needs agents on its roster, tools of its own that it "
                         "uses itself (its executor), or missions and departments it starts")
    sinks = []
    for s in (body.get("sinks") or []):
        if isinstance(s, str):
            s = {"kind": s}
        kind = (s.get("kind") or "").strip()
        if kind not in SINK_KINDS:
            raise ValueError(f"unknown delivery sink '{kind}' — one of {', '.join(SINK_KINDS)}")
        sinks.append({k: v for k, v in s.items() if k in ("kind", "chat_id", "id", "to_telegram")})
    perms = body.get("permissions") or {}
    if not isinstance(perms, dict):
        raise ValueError("permissions must be an object")
    mem = str(perms.get("memory") or "read-space")
    if mem not in MEMORY_SCOPES:
        raise ValueError(f"memory must be one of {', '.join(MEMORY_SCOPES)}")
    perms = {**perms, "memory": mem, "talk": bool(perms.get("talk"))}
    if perms.get("devices"):
        perms["devices"] = clean_devices(perms["devices"])
    if perms.get("sites"):
        perms["sites"] = clean_sites(perms["sites"])
    if perms.get("recordings"):
        perms["recordings"] = clean_recordings(perms["recordings"])
    if perms.get("db"):
        perms["db"] = clean_db(perms["db"])
        if not perms["db"]:
            perms.pop("db")
    if perms.get("own"):
        perms["own"] = clean_own(perms["own"])
        if not any(perms["own"].values()):
            perms.pop("own")
    if perms.get("apps"):
        perms["apps"] = clean_apps(perms["apps"])
    if perms.get("off"):
        perms["off"] = clean_off(perms["off"])
        if not perms["off"]:
            perms.pop("off")
    if "calls" in perms:
        perms["calls"] = clean_calls(perms["calls"])
        for c in perms["calls"]:
            if c.lower() == name.lower():
                raise ValueError("a mission cannot start itself; name another mission or department")
            if store is not None and not store.get_flow(c):
                raise ValueError(f"there is no mission or department desk called '{c}'")
        if not perms["calls"]:
            perms.pop("calls")
    out = {
        "name": name,
        "description": (body.get("description") or "").strip()[:500],
        "mission": mission,
        "roster": roster,
        "model": (body.get("model") or "").strip(),
        "permissions": perms,
        "sinks": sinks,
        "autonomy_cap": body.get("autonomy_cap") or "balanced",
        "max_delegations": max(1, int(body.get("max_delegations") or 12)),
        "max_steps": max(2, int(body.get("max_steps") or 24)),
        "max_seconds": max(30, int(body.get("max_seconds") or 1800)),
        "space_id": body.get("space_id") or "",
        "enabled": int(bool(body.get("enabled", 1))),
        "builtin": int(body.get("builtin") or 0),
        # which jobs.py recipe this came out of, '' when it was written by hand. Carried
        # rather than dropped, so re-saving a job from the editor does not orphan it.
        "job": re.sub(r"[^a-z0-9-]", "", str(body.get("job") or "").lower())[:48],
        "triggers": [_validate_trigger(t) for t in (body.get("triggers") or [])],
        "new_agents": [a for a in (body.get("new_agents") or []) if isinstance(a, dict)],
    }
    # A flow that starts when it itself finishes is a loop with no exit, and the
    # cooldown only slows it down. Refused at the save, where the flow's own name is
    # finally known — _validate_trigger sees one trigger at a time and cannot.
    for t in out["triggers"]:
        if t["kind"] == "flow_done" and \
                (t["config"].get("flow") or "").lower() == out["name"].lower():
            raise ValueError("a flow cannot start itself when it finishes — that is a "
                             "loop with no way out. Name the flow it should follow.")
    return out


def _at_time(v) -> str:
    """A time of day as 'HH:MM', from whatever was written.

    `_next_daily` splits on ':' and silently falls back to 09:00 when that fails, so `730`
    or `7.30` would become a job that runs at the wrong time and never says why. Anything
    unreadable is refused here instead, where there is somebody to tell."""
    s = str(v if v is not None else "").strip()
    if not s:
        return "08:00"
    m = re.fullmatch(r"(\d{1,2})\s*[:.h]\s*(\d{2})", s) or re.fullmatch(r"(\d{1,2})(\d{2})", s)
    if m:
        hh, mm = int(m.group(1)), int(m.group(2))
    elif re.fullmatch(r"\d{1,2}", s):
        hh, mm = int(s), 0
    else:
        raise ValueError(f"'{v}' is not a time of day — write it as HH:MM, e.g. 08:00")
    if hh > 23 or mm > 59:
        raise ValueError(f"'{v}' is not a time of day — write it as HH:MM, e.g. 08:00")
    return f"{hh:02d}:{mm:02d}"


def _weekday(v) -> int:
    """A day of the week as 0 (Monday) … 6 (Sunday), from a name, a prefix or a number.

    Refused with a sentence rather than defaulted: a weekly job that quietly runs on
    Monday because 'Fri' was not understood is a job that is wrong once a week."""
    s = str(v if v is not None else "").strip().lower()
    if not s:
        return 4        # Friday: the day a week's work is looked back on
    if re.fullmatch(r"[0-6]", s):
        return int(s)
    for i, name in enumerate(WEEKDAYS):
        if len(s) >= 3 and name.startswith(s[:3]):
            return i
    raise ValueError(f"'{v}' is not a day of the week — write it as monday … sunday")


def schedule_words(store, name: str) -> str:
    """How a flow starts, in the words a person on ANOTHER team reads in their record of
    it ("every Monday at 09:00", "when a message matches"). Only what is armed here."""
    days = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]
    out = []
    for t in store.flow_triggers(flow=name, enabled_only=True):
        c = t.get("config") or {}
        if isinstance(c, str):
            try:
                c = json.loads(c)
            except ValueError:
                c = {}
        k = t.get("kind")
        if k == "cron":
            ty = c.get("type")
            if ty == "daily":
                out.append(f"every day at {c.get('at', '')}")
            elif ty == "weekly":
                d = c.get("day")
                d = days[d] if isinstance(d, int) and 0 <= d < 7 else str(d or "")
                out.append(f"every {d} at {c.get('at', '')}")
            elif ty == "interval":
                out.append(f"every {c.get('minutes')} minutes")
            else:
                out.append("once")
        elif k == "message":
            out.append("when a message matches")
        elif k == "webhook":
            out.append("when its web address is called")
        elif k == "os_event":
            out.append(f"on {c.get('event', 'an OS event')}")
        elif k == "flow_done":
            out.append("after another mission")
        elif k == "device":
            from . import devtrig
            out.append(devtrig.words(c))
        elif k == "repo":
            from . import projects
            out.append(projects.trigger_words(c))
    return ", ".join(dict.fromkeys(out)) or "when started by hand"


def linked_members(flow: dict) -> dict:
    """{link label: [their agents]} — the roster members that live on linked teams."""
    out: dict = {}
    for r in flow.get("roster") or []:
        sub = r.get("subagent") if isinstance(r, dict) else str(r)
        if sub and "@" in sub:
            agent, _, label = sub.partition("@")
            out.setdefault(label, []).append(agent)
    return out


def _validate_trigger(t: dict) -> dict:
    kind = (t.get("kind") or "").strip()
    if kind not in TRIGGER_KINDS:
        raise ValueError(f"trigger kind must be one of {', '.join(TRIGGER_KINDS)}")
    conf = dict(t.get("config") or {})
    if kind == "cron":
        ctype = conf.get("type") or "daily"
        if ctype not in CRON_TYPES:
            raise ValueError(f"a cron trigger's type is one of {', '.join(CRON_TYPES)}")
        conf["type"] = ctype
        if ctype == "daily":
            conf["at"] = _at_time(conf.get("at"))
        elif ctype == "weekly":
            conf["at"] = _at_time(conf.get("at"))
            conf["day"] = _weekday(conf.get("day"))
        elif ctype == "interval":
            conf["minutes"] = max(1, int(conf.get("minutes") or 60))
        else:
            conf["delay_minutes"] = max(0, int(conf.get("delay_minutes") or 0))
    elif kind == "message":
        if not str(conf.get("pattern") or "").strip():
            raise ValueError("a message trigger needs a pattern to match")
        mode = conf.get("mode") or "prefix"
        if mode not in ("prefix", "substring", "regex"):
            raise ValueError("a message trigger's mode is prefix, substring or regex")
        if mode == "regex":
            try:
                re.compile(conf["pattern"])
            except re.error as e:
                raise ValueError(f"that regex does not compile: {e}") from None
        conf["mode"] = mode
        conf["surfaces"] = [s for s in (conf.get("surfaces") or []) if s] or ["telegram", "gui"]
    elif kind == "os_event":
        ev = conf.get("event")
        if ev not in OS_EVENTS:
            raise ValueError(f"an OS event is one of {', '.join(OS_EVENTS)}")
        if ev == "notification" and not str(conf.get("match") or "").strip():
            raise ValueError("a notification trigger needs `match`")
        if ev == "file_change" and not str(conf.get("path") or "").strip():
            raise ValueError("a file_change trigger needs `path`")
        # Refuse at the save, with the same sentence the editor greys it with. A
        # stored trigger that can never fire is worse than no trigger: it reads as
        # armed for as long as the flow lives.
        problem = os_event_problem(ev)
        if problem:
            raise ValueError(problem)
    elif kind == "flow_done":
        # Chaining: this flow starts when ANOTHER one finishes. Expressed in the OS
        # rather than by making the first flow POST the second one's webhook, which
        # was an HTTP round trip (and a shared secret) to say something local.
        upstream = str(conf.get("flow") or "").strip()
        if not upstream:
            raise ValueError("a flow_done trigger needs the name of the flow to follow")
        st = (conf.get("status") or "any").strip().lower()
        if st not in FLOW_DONE_STATUSES:
            raise ValueError(f"a flow_done status is one of {', '.join(FLOW_DONE_STATUSES)}")
        conf["flow"], conf["status"] = upstream, st
    elif kind == "device":
        # A device did something (devtrig.py): read field by field, a closed set of conditions.
        from . import devtrig
        conf = devtrig.clean(conf)
    elif kind == "repo":
        # a push, a pull request or a release in one of the account's projects (projects.py),
        # read from GitHub by the server's watch, never a webhook from outside
        from . import projects
        conf = projects.clean_trigger(conf)
    return {"kind": kind, "config": conf,
            "cooldown_secs": max(0, int(t.get("cooldown_secs") or 60)),
            "enabled": int(bool(t.get("enabled", 1))),
            "rotate": bool(t.get("rotate"))}


# ---------------------------------------------------------------------------
# Permissions: a definition, expressed as grants
# ---------------------------------------------------------------------------

SITE_RE = re.compile(r"[a-z0-9]([a-z0-9-]{0,61}[a-z0-9])?(\.[a-z0-9]([a-z0-9-]{0,61}[a-z0-9])?)+")
PUBLISH = ("ask", "auto")


def clean_sites(items) -> list[dict]:
    """The signed-in sites a mission's roster may use in the shared browser, read field by
    field: `site` (a host, "www." and any path dropped), `act` (click and type there, not only
    read) and `publish` ("ask": every post, send, submit, pay or delete is a person's yes;
    "auto": the roster may do them on its own). Anything else is dropped. A site the person is
    not signed in to is still allowed here: the mission says so before it runs (sites_ready)."""
    out, seen = [], set()
    for it in (items or [])[:12]:
        if isinstance(it, str):
            it = {"site": it}
        if not isinstance(it, dict):
            continue
        raw = str(it.get("site") or "").strip().lower()
        raw = raw.split("://")[-1].split("/")[0].split("?")[0]
        raw = raw[4:] if raw.startswith("www.") else raw
        if not SITE_RE.fullmatch(raw) or raw in seen:
            continue
        seen.add(raw)
        act = bool(it.get("act"))
        pub = str(it.get("publish") or "ask").lower()
        out.append({"site": raw, "act": act, "publish": pub if (act and pub in PUBLISH) else "ask"})
    return out


RECORDINGS_MAX = 8


# ---- a mission's own database ----------------------------------------------------------------
# Asked for as "the flow … is like an app with permissions so to say and may have a db and may
# look into the db to innerself and execution and may come back with result and work on it like
# a loop". An app has had a database of its own for a while (appdb.py): a file apart from
# Bento's, tables declared up front, rows only. A mission gets the same thing, through the same
# module, so there is one authorizer and one set of ceilings:
#  - the tables are declared in the mission (`permissions.db`), a closed set read field by
#    field; a wrong table or column is refused at the save in a sentence;
#  - the file is `<home>/appdb/mission-<flow>/app.db`, made the first time the mission uses
#    it, encrypted and backed up with every other Bento database (dbcrypt knows the folder);
#  - only that mission's own run reaches it, through `mission_db_query` / `mission_db_run`,
#    and WHICH mission is the agent loop's (`_flow`), never the model's;
#  - what the mission leaves there is what its next run reads first: that is the loop.
# What it is not: a way into Bento's own database, or another mission's. Schema changes are
# made by changing the mission (a new table or column is added on the next use; nothing is
# dropped by a save).
DB_PREFIX = "mission-"


def db_id(flow_name: str) -> str:
    """The id a mission's database is kept under (appdb's folder name)."""
    return (DB_PREFIX + re.sub(r"[^A-Za-z0-9_-]", "-", str(flow_name or "")))[:64]


def db_from_lines(text: str) -> dict:
    """Tables written the way a person writes them, one a line: `runs: day text, title text,
    views integer`. The terminal's `--table` and anybody typing by hand."""
    tables: dict = {}
    for line in str(text or "").splitlines():
        name, _, cols = line.partition(":")
        name = name.strip().lower()
        if not name:
            continue
        out = {}
        for c in cols.split(","):
            bits = c.split()
            if bits:
                out[bits[0].lower()] = (bits[1] if len(bits) > 1 else "text").lower()
        tables[name] = out
    return {"tables": tables}


# A mission's own executor (docs/design/blocks.md): what the mission may do ITSELF, without
# handing to an agent. Its master gets these tools beside delegate and finish, and each is
# a grant for the flow principal, counted only inside its own runs. Plus the apps it may call
# (ask_app), and how many times a day it may run at most. A run limit is a cap on runs; what
# a run can spend is the account's LLM quota underneath (usage.quota_refusal).
OWN_MAX = 30
APPS_MAX = 12
RUNS_MAX = 10000
_OWN_NAME = re.compile(r"[a-z][a-z0-9_]{1,59}")
_OWN_MCP = re.compile(r"mcp:[A-Za-z0-9_.-]{1,64}")


def clean_own(raw) -> dict:
    """{"tools": [...], "runs_per_day": n} read field by field. A tool is a built-in tool's name
    or "mcp:<server>" (every tool of that connected server). Anything else is dropped."""
    if not isinstance(raw, dict):
        raw = {"tools": raw} if isinstance(raw, list) else {}
    tools, seen = [], set()
    for t in raw.get("tools") or []:
        t = str(t or "").strip()
        if (_OWN_NAME.fullmatch(t) or _OWN_MCP.fullmatch(t)) and t not in seen and t not in (
                "delegate", "finish", "note", "read_handle", "run_flow", "department_task"):
            seen.add(t)
            tools.append(t)
        if len(tools) >= OWN_MAX:
            break
    try:
        runs = int(raw.get("runs_per_day") or 0)
    except (TypeError, ValueError):
        runs = 0
    return {"tools": tools, "runs_per_day": max(0, min(RUNS_MAX, runs))}


def clean_apps(raw) -> list[str]:
    """The apps a mission may call (ask_app), by name as the person wrote it, without repeats
    (compared without case). The permission's resource is the lower-case name (`action_of`)."""
    out = []
    for a in raw if isinstance(raw, list) else [raw]:
        a = re.sub(r"\s+", " ", str(a or "")).strip()[:60]
        if a and a.lower() not in {x.lower() for x in out} and not any(c in a for c in "\n\r\t"):
            out.append(a)
        if len(out) >= APPS_MAX:
            break
    return out


OFF_MAX = 200


def grant_key(g: dict) -> str:
    """One permission of a mission's executor, as a person turns it off: who|action|resource."""
    return f"{g.get('principal_kind')}:{g.get('principal_id')}|{g.get('action')}|{g.get('resource')}"


# The missions and departments a mission may start while it runs (`run_flow` on each, by name).
# A department is reached through its desk, which is a flow: its head leads it, its bosses sign
# it off and the auditor checks it, as for any department task. Each name is one
# `agent.invoke agent:flow/<name>` grant for the mission's orchestrator, so the gate refuses any
# other flow by the roster rule. Starting a flow is never an own tool (`clean_own` drops
# run_flow and department_task): with no name it would be a permission for every flow.
CALLS_MAX = 8


def clean_calls(raw) -> list[str]:
    """The flows (missions, desks) a mission may start, by name, without repeats."""
    out = []
    for n in raw if isinstance(raw, list) else [raw]:
        n = str(n or "").strip()
        if _NAME_RE.match(n) and n.lower() not in {x.lower() for x in out}:
            out.append(n)
        if len(out) >= CALLS_MAX:
            break
    return out


def calls_words(store, names: list) -> list[str]:
    """Each flow a mission may start, in words: a department's desk by the department's name
    (its description starts "<Department>: …", company.desk_for), a mission by its own."""
    out = []
    for n in names or []:
        f = None
        try:
            f = store.get_flow(n) if store is not None else None
        except Exception:
            f = None
        dept = ((f or {}).get("description") or "").split(":", 1)[0].strip()
        if n.lower().endswith("-desk") and dept:
            out.append(f"the {dept} department")
        else:
            out.append(f"the {n} mission")
    return out


def clean_off(raw) -> list[str]:
    """The permissions a person turned off in a mission's executor (keys from grant_key)."""
    out = []
    for k in raw if isinstance(raw, list) else []:
        k = str(k or "").strip()[:400]
        if k.count("|") >= 2 and ":" in k.split("|", 1)[0] and k not in out and "\n" not in k:
            out.append(k)
        if len(out) >= OFF_MAX:
            break
    return out


def own_words(own: dict, apps: list) -> list[str]:
    """The mission's own executor in plain words, for the consent card and the detail view."""
    out = []
    tools = (own or {}).get("tools") or []
    if tools:
        names = [t[4:] + " (all its tools)" if t.startswith("mcp:") else t for t in tools]
        out.append("Uses itself, without an agent: " + ", ".join(names))
    if apps:
        out.append("May call the app" + ("s " if len(apps) > 1 else " ") + ", ".join(apps))
    if (own or {}).get("runs_per_day"):
        n = own["runs_per_day"]
        out.append("Runs at most " + ("once" if n == 1 else "twice" if n == 2 else f"{n} times") + " a day")
    return out


def own_tool_names(flow: dict, schemas: list) -> list[str]:
    """The tool names the mission's master may call itself: its own tools, every tool of an
    "mcp:<server>" entry that is connected (from the live schemas), and ask_app when it
    declared apps."""
    perms = (flow or {}).get("permissions") or {}
    own = clean_own(perms.get("own") or {})
    have = [s.get("name") or "" for s in schemas or []]
    out = []
    for t in own["tools"]:
        if t.startswith("mcp:"):
            pre = "mcp_" + re.sub(r"[^A-Za-z0-9_]", "_", t[4:]) + "_"
            out += [n for n in have if n.startswith(pre) and n not in out]
        elif t not in out:
            out.append(t)
    if perms.get("apps") and "ask_app" not in out:
        out.append("ask_app")
    if clean_calls(perms.get("calls") or []) and "run_flow" not in out:
        out.append("run_flow")
    return out


def expand_mcp(names: list, schemas: list, cfg: dict | None = None) -> list[str]:
    """An agent's tool list with every "mcp:<server>" entry turned into that server's tools
    as they are connected now (from the live schemas). A server may be named by its KIT_MCP id
    (`supabase`), which is looked up as it is set up here (company.kit_server). A server that
    isn't connected gives nothing: the agent then has no tool to call, never a dead one. Each
    call still goes through the gate as `mcp.use`, so an extension in a kit is visibility,
    not permission."""
    have = [s.get("name") or "" for s in schemas or []]
    out: list[str] = []
    for t in names or []:
        t = str(t or "")
        if not t.startswith("mcp:"):
            if t and t not in out:
                out.append(t)
            continue
        server = t[4:]
        try:
            from . import company as _co
            server = _co.kit_server(cfg or {}, server) or server
        except Exception:
            pass
        pre = "mcp_" + re.sub(r"[^A-Za-z0-9_]", "_", server) + "_"
        out += [n for n in have if n.startswith(pre) and n not in out]
    return out


def runs_today(store, name: str, now: float | None = None) -> int:
    """How many runs this mission started since local midnight."""
    import datetime as _dt
    now = now or time.time()
    start = _dt.datetime.fromtimestamp(now).replace(hour=0, minute=0, second=0, microsecond=0).timestamp()
    try:
        row = store.db.execute("SELECT COUNT(*) FROM fabric_runs WHERE kind='flow' AND ref=? "
                               "AND started_at>=? AND status!='skipped'", (name, start)).fetchone()
        return int(row[0] or 0)
    except Exception:                                            # noqa: BLE001
        return 0


def clean_db(raw) -> dict:
    """A mission's declared tables through appdb's own reader: {"tables": {name: {column:
    type}}}, or {} for none. Anything it would drop is a ValueError naming it: a mission
    saved with a table it silently lost would fail at its first run instead."""
    from . import appdb
    if isinstance(raw, str):
        raw = db_from_lines(raw)
    if isinstance(raw, dict) and "tables" not in raw and raw:
        raw = {"tables": raw}            # {"runs": {...}} said without the wrapper
    schema, dropped = appdb.clean(raw or {})
    if dropped:
        raise ValueError("the mission's database: " + "; ".join(dropped[:4]))
    return schema if schema.get("tables") else {}


def db_words(schema: dict) -> str:
    """What a mission's database is, in the consent's words."""
    t = (schema or {}).get("tables") or {}
    if not t:
        return ""
    return ("keeps a database of its own, apart from Bento's, to remember its work between runs: "
            + "; ".join(f"{n} ({', '.join(cols) or 'no columns yet'})" for n, cols in sorted(t.items())))


def db_note(flow: dict) -> str:
    """What a mission's agents are told about its database: the tables, and to read what
    earlier runs left before deciding and to record what this one did."""
    t = (((flow or {}).get("permissions") or {}).get("db") or {}).get("tables") or {}
    if not t:
        return ""
    return ("This mission keeps a database of its own between runs. Tables (each also has an `id`): "
            + "; ".join(f"{n}({', '.join(f'{c} {ty}' for c, ty in cols.items())})" for n, cols in sorted(t.items()))
            + ". Read what earlier runs left with `mission_db_query` (a SELECT) before you decide what "
              "to do, so you carry on from there and never repeat finished work. Record what this run "
              "did with `mission_db_run` (INSERT, UPDATE or DELETE, with ? parameters) before you "
              "finish. It holds rows only: no other tables, and nothing of Bento's.")


def db_info(store, flow_name: str) -> dict:
    """What a person may see of a mission's database without reading its rows."""
    from . import appdb
    flow = store.get_flow(flow_name) or {}
    schema = ((flow.get("permissions") or {}).get("db") or {})
    home = appdb.home_of_store(store)
    info = appdb.info(home, db_id(flow_name))
    return {"declared": schema.get("tables") or {}, "words": db_words(schema), **info}


def clean_recordings(items) -> list[dict]:
    """The person's recordings (recordings.py) a mission's roster may replay, read field by
    field: which one (its name or id) and `publish` ("ask": a step that posts, sends, pays
    or deletes is a person's yes each time; "auto": the roster may press it). Each is looked
    up in THIS account and kept with what the consent was given for: its id, its name, the
    sites it works on, whether it posts, what it still asks a person for, and `pin`
    (recordings.digest). A replay inside the mission is refused once the recording's steps
    no longer match the pin, so re-recording it can't run steps nobody was shown.

    Raises ValueError for one that isn't kept here: a mission that names a recording it
    can never replay would fail at its first run, and it should fail at Save instead."""
    from . import recordings as recmod
    from . import users as usersmod
    home = usersmod.home_for(usersmod.current() or "")
    out, seen = [], set()
    for it in (items or [])[:RECORDINGS_MAX]:
        if isinstance(it, str):
            it = {"name": it}
        if not isinstance(it, dict):
            continue
        key = str(it.get("id") or it.get("name") or "").strip()
        rec = recmod.get(home, key) if key else None
        if not rec:
            kept = ", ".join(r["name"] for r in recmod.all_(home)[:12]) or "none yet"
            raise ValueError(f"there is no recording called '{key[:80]}'. Kept here: {kept}")
        if rec["id"] in seen:
            continue
        seen.add(rec["id"])
        posts = recmod.commits(rec)
        pub = str(it.get("publish") or "ask").lower()
        need = recmod.needs(rec)
        out.append({"id": rec["id"], "name": rec["name"], "pin": recmod.digest(rec),
                    "sites": recmod.sites_of(rec), "steps": len(rec.get("steps") or []),
                    "posts": [str(p)[:80] for p in posts][:6],
                    "asks": int(need.get("secret") or 0), "values": sorted(need.get("values") or {})[:12],
                    # what it types from the person's vault with nobody there: said in the consent
                    "kept": sum(1 for st in (rec.get("steps") or []) if st.get("secret") and st.get("kept")),
                    "publish": pub if (posts and pub in PUBLISH) else "ask"})
    return out


def recording_words(r: dict) -> str:
    """What a mission may do with one recording, in a sentence (the consent and the CLI)."""
    where = " and ".join(r.get("sites") or []) or "your browser"
    s = f"replays your recording “{r['name']}” ({r.get('steps', 0)} steps on {where}) as you"
    if r.get("posts"):
        s += (", and presses " + ", ".join(r["posts"][:3]) + " on its own" if r.get("publish") == "auto"
              else ", and asks you before it presses " + ", ".join(r["posts"][:3]))
    if r.get("kept"):
        s += (f". It types {r['kept']} password{'s' if r['kept'] != 1 else ''} or code{'s' if r['kept'] != 1 else ''} "
              "your vault keeps for it, with nobody there")
    if r.get("asks"):
        s += f". It stops {r['asks']} time{'s' if r['asks'] != 1 else ''} for something only you type"
    return s


def site_words(site: dict) -> str:
    """What a mission may do on one site, in a sentence (the consent screen and the CLI)."""
    s = site["site"]
    if not site.get("act"):
        return f"reads pages on {s}, signed in as you"
    if site.get("publish") == "auto":
        return f"reads, clicks and types on {s} as you, and posts, sends or submits there on its own"
    return f"reads, clicks and types on {s} as you; every post, send or submit there asks you first"


DEVICE_SCOPE = re.compile(r"([A-Za-z0-9][\w .'-]{0,39})/(\*|[a-z0-9_.-]{1,64})")


def clean_devices(d) -> dict:
    """What a mission's roster may read and ask to set on machines' hardware, as
    "machine/item" ("zone-cold/*" for everything a machine permits). Read field by field;
    anything else is dropped. A set is still asked of a person every time (agent.py) and the
    machine still lends only what it permits (devio): this only says the roster MAY ask."""
    from .hardware import _ID
    d = d if isinstance(d, dict) else {}
    out = {}
    for verb in ("read", "set"):
        keep = []
        for x in (d.get(verb) or [])[:40]:
            m = DEVICE_SCOPE.fullmatch(str(x or "").strip())
            if m and (m.group(2) == "*" or _ID.fullmatch(m.group(2))) and not (verb == "set" and m.group(2) == "*"):
                keep.append(f"{m.group(1)}/{m.group(2)}")
        if keep:
            out[verb] = list(dict.fromkeys(keep))
    return out


def declared_grants(flow: dict, with_off: bool = False) -> list[dict]:
    """The exact grant rows this definition implies.

    Pure — no database. That is what lets the UI show "saving this will grant …" before
    a single row is written, and what makes the reconciler testable without a server.

    A permission the person turned off in the mission's executor (`permissions.off`) is not
    granted; `with_off` lists them too, marked, for the detail view's switches. Only an allow
    can be turned off: a deny only ever narrows.
    """
    rows = _declared(flow)
    off = set(clean_off(((flow or {}).get("permissions") or {}).get("off") or []))
    if not off:
        return rows
    out = []
    for g in rows:
        is_off = g["effect"] == "allow" and grant_key(g) in off
        if with_off:
            out.append({**g, "off": is_off})
        elif not is_off:
            out.append(g)
    return out


def _declared(flow: dict) -> list[dict]:
    name = flow.get("name") or ""
    perms = flow.get("permissions") or {}
    surfaces = str(perms.get("surfaces") or "*") or "*"
    roster = [r["subagent"] if isinstance(r, dict) else str(r) for r in (flow.get("roster") or [])]
    out: list[dict] = []

    def add(kind, pid, action, resource, effect="allow", note=""):
        out.append({"principal_kind": kind, "principal_id": pid, "action": action,
                    "resource": resource, "effect": effect, "surfaces": surfaces,
                    "note": note[:300]})

    # 1. the flow's own roster: the only thing that satisfies the `roster` deny default
    for sub in roster:
        if "@" in sub:
            agent, _, label = sub.partition("@")
            add("flow", name, "agent.invoke", f"agent:subagent/{sub}",
                note=f"sends tasks — and the handles passed with them — to {agent} on the linked "
                     f"team '{label}'; what it does there is {label}'s decision, and its answers "
                     f"are untrusted here")
            continue
        add("flow", name, "agent.invoke", f"agent:subagent/{sub}",
            note=f"on the roster of the '{name}' flow")
    # a member on another team gets no envelope HERE: it runs there, under their gate
    roster = [r for r in roster if "@" not in r]

    # 1b. the mission's own executor: what it may do itself, as the flow principal. Each row
    #     counts only inside this flow's own runs (PDP._matching(flow=)).
    from .policy import TOOL_ACTIONS as _TA
    own = clean_own(perms.get("own") or {})
    for tool in own["tools"]:
        if tool.startswith("mcp:"):
            add("flow", name, "mcp.use", f"mcp:{tool[4:]}/*", note=f"the '{name}' mission's own executor")
            continue
        add("flow", name, "tool.use", f"tool:{tool}*", note=f"the '{name}' mission's own executor")
        if tool in _TA:
            act, res = _TA[tool]
            add("flow", name, act, res or f"{act.split('.')[0]}:*", note=f"the '{name}' mission's own executor")
    for c in clean_calls(perms.get("calls") or []):
        add("flow", name, "agent.invoke", f"agent:flow/{c}",
            note=f"the '{name}' mission may start '{c}'")
    for app in clean_apps(perms.get("apps") or []):
        add("flow", name, "app.call", f"app:{app.lower()}", note=f"may call the app {app} for the '{name}' mission")
        for sub in roster:
            add("subagent", sub, "app.call", f"app:{app.lower()}", note=f"may call the app {app} for flow '{name}'")

    # 2. what the roster may do. The flow declares once; every member gets the same
    #    envelope, because "who may fetch" is a property of the mission, not of which
    #    specialist happens to be holding it.
    from .policy import TOOL_ACTIONS
    for sub in roster:
        for tool in (perms.get("tools") or []):
            add("subagent", sub, "tool.use", f"tool:{tool}*", note=f"granted by flow '{name}'")
            if tool in TOOL_ACTIONS:
                # mail_search is gated as `mail.read`, not `tool.use`: without this
                # row the flow would grant a tool its specialist is then refused,
                # and the consent block would not say "reads your mail".
                act, res = TOOL_ACTIONS[tool]
                add("subagent", sub, act, res or f"{act.split('.')[0]}:*",
                    note=f"granted by flow '{name}'")
        for m in (perms.get("mcp") or []):
            add("subagent", sub, "mcp.use", f"mcp:{m}", note=f"granted by flow '{name}'")
        for sk in (perms.get("skills") or []):
            add("subagent", sub, "skill.use", f"skill:{sk}", note=f"granted by flow '{name}'")
        for url in (perms.get("net") or []):
            add("subagent", sub, "net.fetch", f"net:{url}", note=f"granted by flow '{name}'")
        for p in (perms.get("fs_read") or []):
            add("subagent", sub, "fs.read", f"fs:{os.path.expanduser(p)}",
                note=f"granted by flow '{name}'")
        for p in (perms.get("fs_write") or []):
            add("subagent", sub, "fs.write", f"fs:{os.path.expanduser(p)}",
                note=f"granted by flow '{name}'")
        # "Specialists may consult each other": every roster member may message every
        # other, inside THIS mission only (the gate counts these rows only in its run).
        # Declared here so the consent screen says it and Enable is what grants it.
        if perms.get("talk"):
            for other in roster:
                if other != sub:
                    add("subagent", sub, "agent.message", f"agent:subagent/{other}",
                        note=f"may consult {other} inside flow '{name}'")
        # hardware on machines this hub set up (or its own boards): read, and asking to set.
        # The machine still lends only what it permits, and every set is still asked.
        dev = perms.get("devices") or {}
        for scope in dev.get("read") or []:
            machine, _, item = scope.partition("/")
            add("subagent", sub, "device.get", f"device:{machine.lower()}/{item}",
                note=f"may read {'everything ' + machine + ' permits' if item == '*' else item + ' on ' + machine} "
                     f"for flow '{name}'")
        for scope in dev.get("set") or []:
            machine, _, item = scope.partition("/")
            add("subagent", sub, "device.get", f"device:{machine.lower()}/{item}", note=f"granted by flow '{name}'")
            add("subagent", sub, "device.set", f"device:{machine.lower()}/{item}",
                note=f"may ask you to set {item} on {machine} for flow '{name}' (you say yes to every set)")
        # signed-in sites in the shared browser: looking, acting, and (only when the mission
        # says "auto") what can't be taken back. Without the last row every post is asked.
        for site in clean_sites(perms.get("sites") or []):
            from .cdpbrowser import strict_words
            warn = strict_words(site["site"])
            add("subagent", sub, "browser.read", f"site:{site['site']}",
                note=f"{site_words(site)} for flow '{name}'" + (f". {warn}" if warn else ""))
            if site["act"]:
                add("subagent", sub, "browser.act", f"site:{site['site']}", note=f"granted by flow '{name}'")
            if site["act"] and site["publish"] == "auto":
                add("subagent", sub, "browser.commit", f"site:{site['site']}",
                    note=f"may post, send or submit on {site['site']} on its own for flow '{name}'")
        # the person's recordings: replaying one, and acting on the sites it works on. A
        # step that can't be taken back is the roster's only when the mission says "auto".
        for r in (perms.get("recordings") or []):
            add("subagent", sub, "recording.replay", f"recording:{r['id']}",
                note=f"{recording_words(r)} for flow '{name}'")
            for host in r.get("sites") or []:
                add("subagent", sub, "browser.read", f"site:{host}", note=f"granted by flow '{name}'")
                add("subagent", sub, "browser.act", f"site:{host}", note=f"granted by flow '{name}'")
                if r.get("publish") == "auto":
                    add("subagent", sub, "browser.commit", f"site:{host}",
                        note=f"may post, send or submit on {host} on its own when replaying "
                             f"“{r['name']}” for flow '{name}'")
        # its own database: the two tools that reach it, for this mission's runs only
        if (perms.get("db") or {}).get("tables"):
            for t in ("mission_db_query", "mission_db_run"):
                add("subagent", sub, "tool.use", f"tool:{t}", note=f"{db_words(perms['db'])} (flow '{name}')")
        for m in (perms.get("models_deny") or []):
            add("subagent", sub, "model.use", f"model:{m}", effect="deny",
                note=f"denied by flow '{name}'")
        # memory is a scope, not a list: it says how far into the user's world a
        # specialist working on this mission may reach
        mem = perms.get("memory") or "read-space"
        if mem == "none":
            add("subagent", sub, "memory.read", "memory:*", effect="deny",
                note=f"flow '{name}' runs without memory")
            add("subagent", sub, "kg.read", "kg:*", effect="deny",
                note=f"flow '{name}' runs without memory")
        if mem in ("none", "read", "read-space"):
            add("subagent", sub, "memory.write", "memory:*", effect="deny",
                note=f"flow '{name}' may read memory but not write it")
            add("subagent", sub, "kg.write", "kg:*", effect="deny",
                note=f"flow '{name}' may read facts but not write them")
    return out


def reconcile_grants(store, flow: dict) -> dict:
    """Regenerate a definition's grants, leaving everything a human wrote alone.

    The filter is `source='definition' AND source_ref='flow:<name>'`. A grant the user
    wrote by hand, or tapped "Always" on, is source='user' and is never in this set —
    which is the whole point: editing a flow must not quietly undo a permission somebody
    deliberately gave it.

    A DISABLED flow holds nothing. Permissions exist so that a flow can act; one that
    cannot run has no business keeping standing access to anything, and a drafted flow
    waiting to be looked at must not have granted itself tools in the meantime. Enabling
    is what grants; disabling is what takes it back.
    """
    ref = source_ref(flow["name"])
    want = declared_grants(flow) if flow.get("enabled") else []
    have = [g for g in store.list_grants()
            if g.get("source") == DEFINITION_SOURCE and (g.get("source_ref") or "") == ref]

    def key(g):
        return (g["principal_kind"], g["principal_id"], g["action"], g["resource"],
                g.get("effect") or "allow", (g.get("surfaces") or "*"))

    wk = {key(w): w for w in want}
    hk = {key(h): h for h in have}
    revoked = sum(1 for k, h in hk.items() if k not in wk and store.revoke_grant(h["id"]))
    added = 0
    for k, w in wk.items():
        if k not in hk:
            store.add_grant(w["principal_kind"], w["principal_id"], w["action"], w["resource"],
                            effect=w.get("effect", "allow"), source=DEFINITION_SOURCE,
                            note=w.get("note", ""), surfaces=w.get("surfaces", "*"),
                            source_ref=ref)
            added += 1
    return {"added": added, "revoked": revoked, "kept": len(set(wk) & set(hk))}


def revoke_definition_grants(store, flow_name: str) -> int:
    """Everything a deleted flow was granted goes with it. Grants outlive the thing that
    asked for them otherwise, and an orphaned allow is the kind of permission nobody ever
    goes looking for."""
    ref = source_ref(flow_name)
    n = 0
    for g in store.list_grants():
        if g.get("source") == DEFINITION_SOURCE and (g.get("source_ref") or "") == ref:
            n += int(bool(store.revoke_grant(g["id"])))
    return n


# ---------------------------------------------------------------------------
# Triggers: a definition, expressed as rows the rest of the OS already polls
# ---------------------------------------------------------------------------

def _canonical(kind: str, config: dict) -> str:
    """What makes two triggers 'the same one' across a save. Deliberately not the whole
    config: a webhook's secret and a cooldown may change without the trigger becoming a
    different trigger — otherwise every edit would mint a new URL."""
    c = config or {}
    if kind == "cron":
        if c.get("type") == "weekly":
            return f"cron:weekly:{c.get('day')}:{c.get('at')}"
        return f"cron:{c.get('type')}:{c.get('at') or c.get('minutes') or c.get('delay_minutes')}"
    if kind == "message":
        return f"message:{c.get('mode')}:{c.get('pattern')}"
    if kind == "os_event":
        return (f"os_event:{c.get('event')}:{c.get('match') or c.get('path') or ''}"
                f"{c.get('glob') or ''}{c.get('minutes') or ''}")
    if kind == "flow_done":
        return f"flow_done:{(c.get('flow') or '').lower()}:{c.get('status') or 'any'}"
    if kind == "device":
        from . import devtrig
        return devtrig.canonical(c)
    if kind == "repo":
        return f"repo:{c.get('project')}:{c.get('event')}"
    return "webhook"


def _task_fields(flow: dict, trig: dict) -> dict | None:
    """The `tasks` row a trigger needs, or None when it needs none."""
    kind, conf = trig["kind"], trig["config"]
    now = time.time()
    prompt = flow.get("mission") or ""
    common = {"prompt": prompt, "flow": flow["name"], "space_id": flow.get("space_id") or "",
              "cooldown_secs": trig.get("cooldown_secs", 60)}
    if kind == "cron":
        ctype = conf.get("type") or "daily"
        if ctype == "interval":
            secs = max(60, int(conf.get("minutes", 60)) * 60)
            return {**common, "schedule_type": "interval", "interval_seconds": secs,
                    "at_time": None, "next_run": now + secs}
        if ctype == "daily":
            from .scheduler import _next_daily
            at = conf.get("at") or "08:00"
            return {**common, "schedule_type": "daily", "interval_seconds": None,
                    "at_time": at, "next_run": _next_daily(at, now)}
        if ctype == "weekly":
            from .scheduler import _next_weekly
            at = conf.get("at") or "08:00"
            day = int(conf.get("day", 4) or 0)
            return {**common, "schedule_type": "weekly", "interval_seconds": None,
                    "at_time": at, "weekday": day, "next_run": _next_weekly(at, day, now)}
        return {**common, "schedule_type": "once", "interval_seconds": None, "at_time": None,
                "next_run": now + max(0, int(conf.get("delay_minutes", 0))) * 60}
    if kind == "os_event":
        ev = conf.get("event")
        tconf = {k: v for k, v in conf.items() if k in ("match", "path", "glob", "minutes")}
        return {**common, "schedule_type": "trigger", "interval_seconds": None, "at_time": None,
                "next_run": None, "trigger": ev, "trigger_config": tconf}
    # message / webhook / flow_done / device: nothing polls a clock for these. flow_done is
    # dispatched in-process the moment the upstream run ends, so a tasks row would
    # only be a second thing to keep in step.
    return None


def reconcile_triggers(store, flow: dict, triggers: list[dict]) -> dict:
    """Same algorithm as the grants, over `flow_triggers` — keyed on what makes a trigger
    that trigger, so a save that only changes a cooldown keeps the row (and, for a
    webhook, its secret: rotating on every save would break every caller).

    A disabled flow keeps its trigger DECLARATIONS but none of them are armed: the rows
    stay so enabling restores exactly what you wrote, and the `tasks` rows that make a
    clock tick are removed. The declaration is what you meant; the task row is what fires.
    """
    import json as _json
    live = bool(flow.get("enabled"))
    have = {(_canonical(t["kind"], t["config"])): t for t in store.flow_triggers(flow["name"])}
    want = {(_canonical(t["kind"], t["config"])): t for t in triggers}
    added = removed = updated = 0
    for k, old in have.items():
        if k not in want:
            if old.get("task_id"):
                store.delete_task(old["task_id"])
            store.delete_flow_trigger(old["id"])
            removed += 1
    for k, t in want.items():
        old = have.get(k)
        fields = _task_fields(flow, t) if live else None
        if old:
            upd = {"config": t["config"], "cooldown_secs": t["cooldown_secs"],
                   "enabled": int(bool(t["enabled"])) if live else 0}
            if t["kind"] == "webhook" and (t.get("rotate") or not old.get("secret")):
                upd["secret"] = secrets.token_urlsafe(24)
                upd["secret_rotated_at"] = time.time()   # so "how old is this key?" has an answer
            if not live and old.get("task_id"):
                store.delete_task(old["task_id"])       # disarm the clock, keep the words
                upd["task_id"] = ""
            store.update_flow_trigger(old["id"], **upd)
            if fields and old.get("task_id"):
                tf = dict(fields)
                if "trigger_config" in tf:
                    tf["trigger_config"] = _json.dumps(tf["trigger_config"])
                tf["enabled"] = t["enabled"]
                store.update_task(old["task_id"], **tf)
            elif fields and not old.get("task_id"):
                store.update_flow_trigger(old["id"],
                                          task_id=_new_task(store, fields, _json))
            updated += 1
            continue
        task_id = _new_task(store, fields, _json) if fields else ""
        store.add_flow_trigger(flow["name"], t["kind"], t["config"], task_id=task_id,
                               secret=secrets.token_urlsafe(24) if t["kind"] == "webhook" else "",
                               cooldown_secs=t["cooldown_secs"],
                               enabled=int(bool(t["enabled"])) if live else 0)
        added += 1
    return {"added": added, "removed": removed, "updated": updated, "armed": live}


def _new_task(store, fields: dict, _json) -> str:
    tf = dict(fields)
    return store.add_task(
        tf.pop("prompt"), tf.pop("schedule_type"), tf.pop("interval_seconds"),
        tf.pop("at_time"), tf.pop("next_run"), trigger=tf.pop("trigger", ""),
        trigger_config=_json.dumps(tf.pop("trigger_config", {})),
        cooldown_secs=tf.pop("cooldown_secs"), flow=tf.pop("flow"),
        space_id=tf.pop("space_id"), weekday=tf.pop("weekday", -1))


def delete_triggers(store, flow_name: str) -> int:
    n = 0
    for t in store.flow_triggers(flow_name):
        if t.get("task_id"):
            store.delete_task(t["task_id"])
        store.delete_flow_trigger(t["id"])
        n += 1
    return n


# ---------------------------------------------------------------------------
# The one save path — used by the API route, the CLI and the seeder
# ---------------------------------------------------------------------------

def ensure_agents(store, specs: list) -> list[str]:
    """Create the roster members a definition asks for and that do not exist yet.

    A flow and the specialists it needs are one thought, so they are one save: making
    somebody leave the editor, create three subagents, and come back to re-pick them is
    how a good idea becomes a chore. An existing name is never overwritten — a flow
    saying "I need a researcher" must not silently rewrite the researcher you already
    have and every other flow that uses it.
    """
    created = []
    for spec in specs or []:
        if isinstance(spec, str):
            spec = {"name": spec}
        name = (spec.get("name") or "").strip()
        if not _NAME_RE.match(name) or store.get_subagent(name):
            continue
        store.save_subagent({
            "name": name,
            "soul": (spec.get("soul") or "").strip(),
            "model": (spec.get("model") or "").strip(),
            "tools": [str(t) for t in (spec.get("tools") or [])],
            "skills": [str(s) for s in (spec.get("skills") or [])],
            "autonomy_cap": spec.get("autonomy_cap") or "balanced",
            "max_steps": int(spec.get("max_steps") or 12),
            "max_seconds": int(spec.get("max_seconds") or 300),
        })
        created.append(name)
    return created


def save(store, body: dict) -> tuple[dict, dict]:
    """Validate → persist → reconcile grants and triggers. Returns (flow, report).

    One path, so the permissions a flow has can never depend on which door it was
    created through."""
    created = ensure_agents(store, body.get("new_agents") or [])
    if not body.get("space_id"):
        # a save that says nothing about the space keeps the one the mission is in: its
        # space is its company's (company.of_flow), and a re-save must not take it out
        was = store.get_flow(str(body.get("name") or ""))
        if was and was.get("space_id"):
            body = {**body, "space_id": was["space_id"]}
    d = validate(body, store)
    triggers = d.pop("triggers")
    d.pop("new_agents", None)      # they exist now; the flow row does not record them
    store.save_flow(d)
    flow = store.get_flow(d["name"])
    report = {"grants": reconcile_grants(store, flow),
              "triggers": reconcile_triggers(store, flow, triggers),
              "agents_created": created}
    try:
        store.log("policy", f"flow '{flow['name']}' saved: "
                            f"{report['grants']['added']} grants added, "
                            f"{report['grants']['revoked']} revoked, "
                            f"{report['triggers']['added']} triggers added"
                            + (f", agents created: {', '.join(created)}" if created else ""),
                  {"flow": flow["name"], **report})
    except Exception:
        pass
    return flow, report


def set_enabled(store, flow_name: str, on: bool) -> tuple[dict, dict]:
    """Turn a flow on or off. This is where permissions are granted and taken back, and
    where triggers are armed and disarmed — see `reconcile_grants`."""
    flow = store.get_flow(flow_name)
    if not flow:
        raise ValueError(f"no flow '{flow_name}'")
    triggers = [_validate_trigger({"kind": t["kind"], "config": t["config"],
                                   "cooldown_secs": t["cooldown_secs"], "enabled": 1})
                for t in store.flow_triggers(flow_name)]
    flow["enabled"] = 1 if on else 0
    if on:
        flow["draft"] = {}      # once you have enabled it, it is yours, not a draft
    store.save_flow(flow)
    flow = store.get_flow(flow_name)
    report = {"grants": reconcile_grants(store, flow),
              "triggers": reconcile_triggers(store, flow, triggers)}
    store.log("policy", f"flow '{flow_name}' {'enabled' if on else 'disabled'}: "
                        f"{report['grants']['added']} granted, "
                        f"{report['grants']['revoked']} revoked",
              {"flow": flow_name, **report})
    return flow, report


def set_permission(store, flow_name: str, key: str, on: bool) -> tuple[dict, dict]:
    """Turn one permission of a mission's executor on or off (a key from grant_key). It edits
    the definition (`permissions.off`) and reconciles, so the grants rows follow and each change
    is a grant.write or grant.revoke ledger row. Only a permission the definition declares can
    be switched: a key it doesn't hold is refused."""
    flow = store.get_flow(flow_name)
    if not flow:
        raise ValueError(f"no mission '{flow_name}'")
    keys = {grant_key(g) for g in declared_grants(flow, with_off=True) if g["effect"] == "allow"}
    if key not in keys:
        raise ValueError("that isn't one of this mission's permissions")
    perms = dict(flow.get("permissions") or {})
    off = [k for k in clean_off(perms.get("off") or []) if k != key]
    if not on:
        off.append(key)
    perms["off"] = off
    flow["permissions"] = perms
    store.save_flow(flow)
    flow = store.get_flow(flow_name)
    report = {"grants": reconcile_grants(store, flow)}
    store.log("policy", f"mission '{flow_name}': {'turned on' if on else 'turned off'} {key}",
              {"flow": flow_name, "permission": key, **report})
    return flow, report


def set_parts(store, flow_name: str, parts: dict) -> tuple[dict, dict]:
    """A person changing what a mission's executor holds beyond its agents' tools, from the
    mission's executor panel: its signed-in sites (`[{site, mode: read|ask|auto}]`), the
    recordings it may replay (names), the tools it uses itself and its daily run limit. Only
    the keys given change. It goes through `save`, so the same cleaners decide (a recording
    that isn't kept is refused) and the grants follow."""
    flow = store.get_flow(flow_name)
    if not flow:
        raise ValueError(f"no mission '{flow_name}'")
    perms = dict(flow.get("permissions") or {})
    parts = parts or {}
    if "sites" in parts:
        perms["sites"] = [{"site": str(s.get("site") or ""), "act": s.get("mode") != "read",
                           "publish": "auto" if s.get("mode") == "auto" else "ask"}
                          for s in (parts.get("sites") or []) if isinstance(s, dict)]
    if "recordings" in parts:
        was = {str(r.get("name") or "").lower(): r for r in perms.get("recordings") or [] if isinstance(r, dict)}
        perms["recordings"] = [{"name": str(n), "publish": (was.get(str(n).lower()) or {}).get("publish") or "ask"}
                               for n in (parts.get("recordings") or []) if str(n).strip()]
    if "calls" in parts:
        perms["calls"] = [str(n) for n in (parts.get("calls") or []) if str(n).strip()]
    if "tools" in parts or "runs_per_day" in parts:
        own = clean_own(perms.get("own") or {})
        if "tools" in parts:
            own["tools"] = [str(x) for x in (parts.get("tools") or [])]
        if "runs_per_day" in parts:
            own["runs_per_day"] = parts.get("runs_per_day") or 0
        perms["own"] = own
    for k in ("sites", "recordings", "calls"):
        if k in perms and not perms[k]:
            perms.pop(k)
    return save(store, {**flow, "permissions": perms})


def save_draft(store, draft: dict) -> tuple[dict, dict]:
    """Persist a composed draft as a DISABLED flow, so it shows up as a real card you can
    read rather than a modal you have to answer.

    Disabled means it holds no permissions and no armed trigger, so a draft sitting in the
    list is inert — which is what makes it safe to create one without asking first.
    """
    body = {k: v for k, v in draft.items()
            if k not in ("grants", "warnings", "model", "notes", "request", "new_agents")}
    body["enabled"] = 0
    body["new_agents"] = draft.get("new_agents") or []
    name = (body.get("name") or "").strip()
    if name and store.get_flow(name):
        body["name"] = _unique_name(store, name)
    flow, report = save(store, body)
    # provenance, kept on the row: which model, what it assumed, what it dropped, and the
    # agents that came with it (so Discard can take them away again)
    flow["draft"] = {"model": draft.get("model", ""), "notes": draft.get("notes", ""),
                     "warnings": draft.get("warnings") or [],
                     "request": draft.get("request", ""),
                     "agents_created": report.get("agents_created") or []}
    store.save_flow(flow)
    return store.get_flow(flow["name"]), report


def _unique_name(store, name: str) -> str:
    for n in range(2, 50):
        candidate = f"{name}-{n}"
        if not store.get_flow(candidate):
            return candidate
    return f"{name}-{secrets.token_hex(3)}"


def discard(store, flow_name: str) -> dict:
    """Throw a draft away, including the agents it brought with it — but only those that
    nothing else is using. An agent you have since put on another flow's roster stays."""
    flow = store.get_flow(flow_name)
    if not flow:
        return {"ok": False}
    mine = set((flow.get("draft") or {}).get("agents_created") or [])
    used = {r["subagent"] for f in store.list_flows() if f["name"] != flow_name
            for r in (f.get("roster") or [])}
    res = delete(store, flow_name)
    removed = []
    for nm in sorted(mine - used):
        defn = store.get_subagent(nm)
        if defn and not defn.get("builtin"):
            store.delete_subagent(defn["id"])
            removed.append(nm)
    res["agents_removed"] = removed
    return res


def delete(store, flow_name: str) -> dict:
    flow = store.get_flow(flow_name)
    if not flow:
        return {"ok": False}
    n_t = delete_triggers(store, flow_name)
    n_g = revoke_definition_grants(store, flow_name)
    store.delete_flow(flow["id"])
    try:
        # its own database goes with it, as an app's does
        from . import appdb
        appdb.drop(appdb.home_of_store(store), db_id(flow_name))
    except Exception:
        pass
    try:
        store.log("policy", f"flow '{flow_name}' deleted: {n_g} grants revoked, "
                            f"{n_t} triggers removed", {"flow": flow_name})
    except Exception:
        pass
    return {"ok": True, "grants_revoked": n_g, "triggers_removed": n_t}


# ---------------------------------------------------------------------------
# Message triggers
# ---------------------------------------------------------------------------

def match_message(store, text: str, surface: str = "") -> tuple[dict, dict] | None:
    """(trigger, flow) for the first enabled message trigger this text matches, or None.

    Cooldowns are checked here rather than at dispatch, so a chat that repeats itself
    cannot start ten runs — and the refusal is counted, not silently dropped."""
    text = (text or "").strip()
    if not text:
        return None
    now = time.time()
    for t in store.flow_triggers(kind="message", enabled_only=True):
        conf = t.get("config") or {}
        surfaces = conf.get("surfaces") or []
        if surface and surfaces and surface not in surfaces:
            continue
        pat, mode = str(conf.get("pattern") or ""), conf.get("mode") or "prefix"
        if not pat:
            continue
        hit = False
        if mode == "prefix":
            hit = text.lower().startswith(pat.lower())
        elif mode == "substring":
            hit = pat.lower() in text.lower()
        else:
            try:
                hit = bool(re.search(pat, text, re.I))
            except re.error:
                hit = False
        if not hit:
            continue
        flow = store.get_flow(t["flow"])
        if not flow or not flow.get("enabled"):
            continue
        if now - (t.get("last_fired") or 0) < (t.get("cooldown_secs") or 0):
            store.flow_trigger_fired(t["id"], dropped=True)
            continue
        store.flow_trigger_fired(t["id"])
        return t, flow
    return None


# ---------------------------------------------------------------------------
# Composing a flow from a sentence
# ---------------------------------------------------------------------------

COMPOSE_PROMPT = """You design FLOWS for AgentOS, an agent operating system.

A flow is a standing mission. A master orchestrator is given the mission and picks which
specialists to use, and in what order, WHILE IT RUNS — so you do not write steps. You write
the mission, the roster it may call on, exactly what that roster is allowed to touch, and
what starts it.

{intent}

WHAT THIS MACHINE ALREADY HAS

Existing agents (reuse these by name wherever one fits — do not invent a near-duplicate):
{agents}

Tools the roster may be granted (use these names EXACTLY; anything not listed does not exist):
{tools}

Installed skills:
{skills}

MCP servers this machine could connect (NOT connected yet — a part the person would have to
add; if the mission genuinely needs one, name it under `suggested_mcp` with one line of why,
and do NOT put it in permissions.mcp or invent tools from it):
{parts}

RULES
- The master orchestrates and has no tools that act. All real work is delegated, so a flow
  needs at least one agent on its roster.
- Grant the FEWEST permissions that let the mission succeed. Every tool you list is a
  standing permission the user is being asked to approve. If the mission only reads and
  reports, do not grant anything that writes.
- `memory` is one of: none | read | read-space | read-write. Prefer "read-space".
- `talk: true` lets the roster's specialists consult each other mid-task. Only when the
  mission needs a second opinion inside it; the orchestrator already routes the work.
- Only create a new agent when no existing one fits. A new agent needs a `soul` written in
  the second person that says what it does and how ("You research. Gather real information,
  verify it, return a dense sourced summary.").
- Triggers: cron {{"type":"daily","at":"HH:MM"}}, {{"type":"weekly","day":"friday","at":"HH:MM"}} or {{"type":"interval","minutes":N}};
  message {{"pattern":"...","mode":"prefix|substring|regex"}}; webhook {{}};
  os_event {{"event":"notification|file_change|login|idle", ...}};
  device {{"machine":"<as Devices lists it>","item":"<its inventory item>","when":"on|off|above|below|changes|offline|online","value":N,"for":SECONDS}}
  (for example "when cold room B is above -15 for 2 minutes").
  Add a trigger ONLY if the user asked for one. A flow with no trigger runs when they say so.
- `permissions.sites`: websites the roster uses in the person's own signed-in browser, for
  anything with no API (a social account, a supplier portal, a store's admin, a page behind a
  login). Each is {{"site":"instagram.com","act":true,"publish":"ask"}}: `act` false only reads;
  `publish` "ask" (the default) makes every post, send, submit, payment or delete a person's
  yes, "auto" only when the user clearly said it may post on its own. The roster's agents need
  the browser_* tools in their own `tools` and in permissions.tools. Sites signed in here: {sites}
- `permissions.db`: tables of the mission's OWN, kept between runs, as {{"tables": {{"name": {{"column":
  "text|integer|real"}}}}}}. Declare one when the mission has to remember what it already did (what
  it published, which items it has seen, how each one did) so the next run carries on from
  there. Names are lower-case words; every table has an `id` already. Leave it empty otherwise.
- Sinks: origin (answer wherever it was triggered from — the usual choice), telegram, gui,
  notify, report.
- If the request is vague, choose the smallest thing that is unmistakably useful and say what
  you assumed in `notes`. Do not ask questions; there is nobody to answer them.

- `roster` and `permissions.tools` must NOT be empty. Naming an agent in the mission text is
  not the same as putting it on the roster: the mission is prose the orchestrator reads, the
  roster is what it is actually allowed to call. Same for tools — a tool mentioned in the
  mission but missing from `permissions.tools` is a tool the agent will be denied.

WORKED EXAMPLE — for "watch my downloads folder and file anything that looks like an invoice":

{{"name": "invoice-filer",
 "description": "Files invoices that land in Downloads.",
 "mission": "When a new file appears in ~/Downloads, decide whether it is an invoice. If it is, read it, extract the supplier, date and amount, and file a one-line summary. If it is not, do nothing and finish saying so.",
 "new_agents": [{{"name": "filer", "soul": "You sort documents. Read what you are given, decide what it is, and return a single structured line: supplier, date, amount. Say 'not an invoice' rather than guessing.", "tools": ["read_file", "list_dir"], "max_steps": 8, "max_seconds": 240}}],
 "roster": [{{"subagent": "filer", "why": "reads the file and decides what it is"}}],
 "permissions": {{"tools": ["read_file", "list_dir"], "skills": [], "net": [], "fs_read": ["~/Downloads/*"], "fs_write": [], "memory": "read-space"}},
 "sinks": [{{"kind": "notify"}}],
 "triggers": [{{"kind": "os_event", "config": {{"event": "file_change", "path": "~/Downloads"}}}}],
 "notes": "Only reads; it summarises rather than moving anything, since you did not say where filed invoices should go."}}

NOW ANSWER. JSON only, exactly this shape:
{{"name": "short-kebab-name",
 "description": "one line",
 "mission": "what the orchestrator is told, in the second person, specific enough to act on",
 "new_agents": [{{"name": "...", "soul": "...", "tools": ["..."], "max_steps": 12,
                 "max_seconds": 300}}],
 "roster": [{{"subagent": "name", "why": "what it is for here"}}],
 "permissions": {{"tools": ["..."], "skills": [], "net": [], "fs_read": [], "fs_write": [],
                 "sites": [], "memory": "read-space",
                 "db": {{"tables": {{}}}}}},
 "sinks": [{{"kind": "origin"}}],
 "triggers": [],
 "suggested_mcp": [{{"key": "a key from the list above", "why": "one line"}}],
 "notes": "one sentence on what you assumed or left out"}}
"""


_STOP = {"the", "and", "for", "with", "that", "this", "from", "into", "every", "when", "what",
         "then", "them", "they", "have", "will", "make", "want", "send", "tell", "about", "each",
         "mine", "your", "you", "are", "our", "its", "who", "all", "any", "one", "two", "day",
         "morning", "week", "daily", "please", "also", "just", "like", "look", "read", "list"}


def parts_for(cfg: dict, request: str, limit: int = 6) -> list[dict]:
    """MCP servers the mission might need, found from the request's own words in the
    curated catalogue (first-party servers; tiny, in memory). The 21k-server index is
    NOT parsed for this — a compose must not cost a Pi 35 MB — and the Store's search
    is one click away for the long tail. Connected servers are marked, so the editor
    can say "already here" rather than "connect".

    OFFERED, never installed: a part shows up as a sentence with a Connect button.
    The draft's permissions never gain a server the person did not add themselves."""
    from . import mcp_catalog
    words = [w for w in re.findall(r"[a-z][a-z0-9+.-]{2,}", (request or "").lower())
             if w not in _STOP]
    have = set(((cfg or {}).get("mcp_servers") or {}).keys())
    seen, out = set(), []
    for w in words:
        for c in mcp_catalog.search(w, limit=3):
            if c["key"] in seen:
                continue
            seen.add(c["key"])
            out.append({"key": c["key"], "title": c.get("title") or c["key"],
                        "description": (c.get("description") or "")[:140],
                        "connected": c["key"] in have or c.get("registry_name") in have,
                        "matched": w})
    return out[:limit]


def _lift_trigger(t) -> dict | None:
    """Accept the flatter trigger shape a model naturally writes and lift it into
    {kind, config}.

    Asked for `{"kind":"cron","config":{"type":"daily","at":"06:30"}}`, models reliably
    write `{"type":"cron","at":"06:30"}` instead. That is a wrapper key, not a
    misunderstanding — throwing away an otherwise correct draft over it would be pedantry.
    """
    if not isinstance(t, dict):
        return None
    if t.get("kind") in TRIGGER_KINDS and isinstance(t.get("config"), dict):
        return t
    known = {"kind", "config", "cooldown_secs", "enabled", "rotate"}
    conf = dict(t.get("config") or {})
    conf.update({k: v for k, v in t.items() if k not in known})
    kind = t.get("kind") or conf.pop("type", "") or ""
    if kind not in TRIGGER_KINDS:
        # infer from what the fields say it is, before giving up on it
        if conf.get("when") in ("on", "off", "above", "below", "changes", "offline", "online") \
                and conf.get("machine"):
            kind = "device"
        elif conf.get("event") in OS_EVENTS:
            kind = "os_event"
        elif conf.get("pattern"):
            kind = "message"
        elif conf.get("at") or conf.get("minutes") or conf.get("cron"):
            kind = "cron"
        else:
            return None
    if kind == "cron" and "type" not in conf:
        conf["type"] = "interval" if conf.get("minutes") else "daily"
    out = {"kind": kind, "config": conf}
    for k in ("cooldown_secs", "enabled"):
        if k in t:
            out[k] = t[k]
    return out


async def compose(cfg: dict, store, request: str, tools: list, model: str = "",
                  current: dict | None = None) -> dict:
    """Draft a flow from a sentence, or revise one you already have. Writes NOTHING.

    The draft is a proposal the user reads and saves themselves. That is not timidity about
    model quality — a flow's definition IS its permissions, and something that grants
    standing access to tools should never appear without a person having looked at it.

    `current` turns this into an edit: "also send it to Telegram" and "make me one that
    sends to Telegram" are the same question from two starting points, so they take one path.
    """
    from . import knowledge as _k
    from . import executors as _ex

    if current:
        keep = ("name", "description", "mission", "roster", "permissions", "sinks",
                "autonomy_cap", "max_delegations", "max_steps", "max_seconds")
        intent = ("REVISE this existing flow. Keep its name. Change only what the request asks "
                  "for — leave everything else exactly as it is — and return the WHOLE "
                  "definition:\n"
                  + json.dumps({k: current.get(k) for k in keep}, indent=1)
                  + "\n\nIts triggers right now: "
                  + (json.dumps(current.get("triggers") or []) or "none")
                  + f"\n\nTHE CHANGE ASKED FOR:\n{(request or '').strip()[:1000]}")
    else:
        intent = f"THE USER WANTS:\n{(request or '').strip()[:2000]}"
    # a mission is its company's: people who work in another of the person's companies
    # are not offered (company.outsiders refuses them at the save too)
    try:
        from . import company as _co
        away = _co.elsewhere(cfg, store=store)
    except Exception:
        away = set()
    agents = "\n".join(
        f"  - {s['name']}: {' '.join((s.get('soul') or '(no persona)').split())[:150]}"
        for s in store.list_subagents() if s["name"].lower() not in away
    ) or "  (none yet — you will have to create them)"
    tool_lines = "\n".join(f"  - {t['name']}: {' '.join((t.get('description') or '').split())[:90]}"
                           for t in (tools or [])[:120]) or "  (none)"
    skills = ", ".join(s["name"] for s in store.list_skills()) or "(none installed)"
    parts = parts_for(cfg, request)
    part_lines = "\n".join(f"  - {p['key']}: {p['description']}"
                           + (" (already connected)" if p["connected"] else "")
                           for p in parts) or "  (nothing in the catalogue matches this request)"
    try:
        from . import cdpbrowser as _cb
        from . import users as _um
        signed = ", ".join(r["site"] for r in _cb.signed_in(_um.home_for(_um.current() or ""))) or "none yet"
    except Exception:
        signed = "none yet"
    prompt = COMPOSE_PROMPT.format(intent=intent, agents=agents, sites=signed,
                                   tools=tool_lines, skills=skills, parts=part_lines)
    # the MACHINE's brain (executors.ask_brain) — Claude Code when that is what answers
    # here; a named `model` still wins. When nothing answers, the sentence says why.
    raw, model, why = await _ex.ask_brain(cfg, "You are a systems designer. Answer with JSON only.",
                                          prompt, model=model)
    if why:
        return {"error": why}
    draft = _k._parse_json(raw)
    if not draft:
        return {"error": f"{model} did not return a usable design — try again, or write it "
                         f"by hand", "raw": raw[:600]}

    # Keep the model honest about the inventory: a roster naming an agent that neither
    # exists nor is being created would fail validation later with a worse message, and a
    # tool that does not exist would become a grant for something unreachable.
    known_tools = {t["name"] for t in (tools or [])}
    have = {s["name"] for s in store.list_subagents() if s["name"].lower() not in away}
    new_agents, dropped_agents = [], []
    for a in (draft.get("new_agents") or []):
        nm = (a.get("name") or "").strip()
        if not _NAME_RE.match(nm) or nm in have:
            continue
        a["tools"] = [t for t in (a.get("tools") or []) if t in known_tools]
        new_agents.append(a)
        have.add(nm)
    draft["new_agents"] = new_agents
    roster = []
    for r in (draft.get("roster") or []):
        if isinstance(r, str):
            r = {"subagent": r}
        sub = r.get("subagent") or ""
        if sub in have:
            roster.append(r)
        elif "@" in sub:
            # an agent on a linked team — kept when that link exists here
            from . import teamlink
            from . import users as _users
            if teamlink.find(_users.current() or "", sub.partition("@")[2]):
                roster.append(r)
            else:
                dropped_agents.append(sub)
        else:
            dropped_agents.append(sub or "?")
    draft["roster"] = roster
    perms = draft.get("permissions") or {}
    dropped_tools = [t for t in (perms.get("tools") or []) if t not in known_tools]
    perms["tools"] = [t for t in (perms.get("tools") or []) if t in known_tools]
    # A blank entry becomes a grant for `net:` or `fs:`, which means nothing and reads as
    # something. Models emit them when they have no answer for a field they were shown.
    for k in ("skills", "net", "fs_read", "fs_write", "mcp"):
        perms[k] = [str(v).strip() for v in (perms.get(k) or []) if str(v).strip()]
    draft["permissions"] = perms
    # Parts it suggested: only keys that were actually offered, carried with the
    # catalogue's own words so the editor can show them — and never into `mcp`.
    by_key = {p["key"]: p for p in parts}
    sugg = []
    for sm in (draft.get("suggested_mcp") or []):
        key = (sm.get("key") if isinstance(sm, dict) else str(sm or "")).strip()
        if key in by_key and key not in {s["key"] for s in sugg}:
            sugg.append({**by_key[key], "why": str((sm.get("why") if isinstance(sm, dict) else "") or "")[:160]})
    draft["suggested_mcp"] = sugg
    perms["mcp"] = [m for m in perms["mcp"] if m not in by_key or by_key[m]["connected"]]
    draft["triggers"] = [_lift_trigger(t) for t in (draft.get("triggers") or [])]
    draft["triggers"] = [t for t in draft["triggers"] if t]
    warnings = []
    if dropped_tools:
        warnings.append(f"dropped tools this machine does not have: {', '.join(dropped_tools)}")
    if dropped_agents:
        warnings.append(f"dropped roster entries with no agent behind them: "
                        f"{', '.join(dropped_agents)}")
    if not roster:
        warnings.append("no usable roster — pick or create at least one agent before saving")
    # A revision returns the WHOLE definition, and models fill the fields they did not
    # touch with null. Merged as-is that quietly resets a max_delegations somebody tuned,
    # so "I did not change this" must not arrive looking like "set this to nothing".
    for k in [k for k, v in list(draft.items()) if v is None]:
        draft.pop(k, None)
    if current:
        draft = {**current, **draft, "name": current.get("name") or draft.get("name", "")}
    draft["warnings"] = warnings
    draft["model"] = model
    draft["request"] = (request or "").strip()[:2000]   # so "draft again" can re-ask
    return draft


SUBAGENT_PROMPT = """You design SUBAGENTS for AgentOS, an agent operating system.

A subagent is one specialist: a persona, a model, and an explicit list of tools it may use.
It is called by a flow's orchestrator or addressed directly as `@name`. It does ONE job well.

{intent}

Tools it can be given (use these names EXACTLY; anything not listed does not exist):
{tools}

Installed skills: {skills}

How it can LOOK — a small pixel character, chosen ONLY from these values:
{look}

RULES
- The `soul` is written in the second person and says what it does AND how it behaves when
  unsure: "You research. Gather real information with your tools, verify it, and return a
  dense, sourced summary. Never pad; never invent."
- Give it the FEWEST tools that let it do its job. Memory and skills access
  (use_skill, recall, kg_query, remember) is always included — never list those.
- `max_steps` 4-20, `max_seconds` 120-600. A validator needs fewer than a researcher.
- `autonomy_cap` is paranoid | balanced | full. Prefer balanced.
- `skills` names INSTALLED skills only. When the job needs know-how none of them gives
  (a house style, a checklist, the steps of a procedure), propose it in `new_skills`: at
  most two, each a name, one-line description and the instructions themselves in
  markdown (under 1500 characters). Propose none when the installed ones cover it.
- `look` picks a face that fits the job from the values above; leave out what does not
  matter. {look_rule}

Reply with JSON only:
{{"name": "short-kebab-name", "soul": "...", "tools": ["..."], "skills": [],
  "new_skills": [{{"name": "kebab-name", "description": "...", "content": "## When ...\\n1. ..."}}],
  "look": {{"hair": "...", "style": "...", "shirt": "...", "glasses": false, "note": "..."}},
  "autonomy_cap": "balanced", "max_steps": 12, "max_seconds": 300,
  "notes": "one sentence on what you assumed"}}
"""

_SKILL_NAME = re.compile(r"^[a-z0-9][a-z0-9-]{1,47}$")
MAX_NEW_SKILLS = 2


def _look_lines() -> str:
    from . import avatars as _av
    pal = _av.palette()
    return "\n".join((
        f"- skin: {', '.join(x['name'] for x in pal['skin'])}",
        f"- hair (colour): {', '.join(x['name'] for x in pal['hair'])}",
        f"- style (hair): {', '.join(pal['style'])}",
        f"- shirt (the colour it wears): {', '.join(x['name'] for x in pal['shirt'])}",
        f"- outfit: {', '.join(o for o in pal['outfit'] if o != 'blazer')} (the blazer is the lead's)",
        f"- pants: {', '.join(x['name'] for x in pal['pants'])}",
        "- glasses, blush: true or false"))


def read_new_skills(raw, installed: set) -> tuple[list, list, list]:
    """A model's `new_skills` -> (proposals, already_installed, warnings).

    A proposal is only ever shown, never written: the editor lists it with its full
    text and a tick, and the person's Save creates it. A name that is already
    installed is ATTACHED, never proposed — `save_skill` would overwrite the one the
    person has, which is the silent loss this refuses."""
    props, attach, warn = [], [], []
    for sk in (raw if isinstance(raw, list) else [])[:MAX_NEW_SKILLS * 2]:
        if not isinstance(sk, dict):
            continue
        name = re.sub(r"[^a-z0-9-]+", "-", str(sk.get("name") or "").lower()).strip("-")[:48]
        content = str(sk.get("content") or "").strip()[:4000]
        if not _SKILL_NAME.match(name) or len(content) < 20:
            warn.append(f"a proposed skill was unusable and left out ({name or 'no name'})")
            continue
        if name in installed:
            attach.append(name)
            continue
        if len(props) >= MAX_NEW_SKILLS or any(p["name"] == name for p in props):
            continue
        props.append({"name": name, "content": content,
                      "description": " ".join(str(sk.get("description") or "").split())[:200]})
    return props, attach, warn


def read_look(raw) -> tuple[dict, list, str]:
    """A model's `look` -> (patch, dropped, note), through the ONE designer's validator
    (avatars.read_design), so a drafted face is the closed set like any other. The
    blazer is the lead's, and a specialist never takes it."""
    from . import avatars as _av
    if not isinstance(raw, dict) or not raw:
        return {}, [], ""
    patch, dropped, note = _av.read_design(json.dumps(raw))
    if patch.get("outfit") == "blazer":
        patch.pop("outfit")
        dropped.append("outfit=blazer (the lead's)")
    return patch, dropped, note


async def compose_subagent(cfg: dict, store, request: str, tools: list,
                           current: dict | None = None, model: str = "") -> dict:
    """Draft (or revise) one specialist. Writes nothing — same contract as `compose`.

    Revision is the same call with the existing definition in the prompt, because "make it
    also read files" and "make me one that reads files" are the same question asked from
    two different starting points.
    """
    from . import knowledge as _k
    from . import executors as _ex

    if current:
        intent = ("REVISE this existing subagent. Keep its name. Change only what the request "
                  "asks for, and return the WHOLE definition:\n"
                  + json.dumps({k: current.get(k) for k in
                                ("name", "soul", "tools", "skills", "autonomy_cap",
                                 "max_steps", "max_seconds")}, indent=1)
                  + f"\n\nTHE CHANGE ASKED FOR:\n{(request or '').strip()[:1000]}")
    else:
        intent = f"THE USER WANTS:\n{(request or '').strip()[:1000]}"
    tool_lines = "\n".join(f"  - {t['name']}: {' '.join((t.get('description') or '').split())[:90]}"
                           for t in (tools or [])[:120]) or "  (none)"
    installed = {s["name"] for s in store.list_skills()}
    skills = ", ".join(sorted(installed)) or "(none installed)"
    look_rule = ("This is a REVISION: include `look` only if the change asks about how it "
                 "looks." if current else "Always include it.")
    raw, model, why = await _ex.ask_brain(
        cfg, "You are a systems designer. Answer with JSON only.",
        SUBAGENT_PROMPT.format(intent=intent, tools=tool_lines, skills=skills,
                               look=_look_lines(), look_rule=look_rule), model=model)
    if why:
        return {"error": why}
    d = _k._parse_json(raw)
    if not d:
        return {"error": f"{model} did not return a usable design — try again, or write it by hand"}
    known = {t["name"] for t in (tools or [])}
    dropped = [t for t in (d.get("tools") or []) if t not in known]
    d["tools"] = [t for t in (d.get("tools") or []) if t in known]
    new, attach, skill_warn = read_new_skills(d.get("new_skills"), installed)
    d["skills"] = [s["name"] for s in store.list_skills()
                   if s["name"] in set(d.get("skills") or []) | set(attach)]
    d["new_skills"] = new
    look, look_dropped, look_note = read_look(d.get("look"))
    d["look"], d["look_note"] = look, look_note
    if current:
        d["name"] = current.get("name") or d.get("name") or ""
    if not _NAME_RE.match((d.get("name") or "").strip()):
        d["name"] = re.sub(r"[^A-Za-z0-9_-]+", "-", (d.get("name") or "specialist")).strip("-")[:48] \
            or "specialist"
    d["autonomy_cap"] = d.get("autonomy_cap") if d.get("autonomy_cap") in \
        ("paranoid", "balanced", "full") else "balanced"
    d["max_steps"] = max(2, min(int(d.get("max_steps") or 12), 40))
    d["max_seconds"] = max(30, min(int(d.get("max_seconds") or 300), 1800))
    d["warnings"] = ([f"dropped tools this machine does not have: {', '.join(dropped)}"]
                     if dropped else []) + skill_warn + (
        [f"left out of the look: {', '.join(look_dropped)}"] if look_dropped else [])
    d["model_used"] = model
    d["request"] = (request or "").strip()[:1000]
    return d


def save_specialist(store, cfg: dict, d: dict) -> dict:
    """Save an agent from the editor (or `bento team add`): the definition, the new
    skills the person kept, and the look — one computation for every door.

    `new_skills` are the drafted proposals the person TICKED, as edited on screen. Each
    is created only if no skill of that name exists: `save_skill` updates by name, so
    writing through it would replace a skill somebody already relies on. A collision is
    attached instead and said. `look` is a patch of the closed set, applied after the
    agent exists (a face belongs to somebody on this machine)."""
    from . import avatars as _av
    name = str(d.get("name") or "").strip()
    if not _NAME_RE.match(name):
        raise ValueError("a name is one word: letters, digits, - or _")
    created, kept = [], []
    skills = [s for s in (d.get("skills") or []) if isinstance(s, str)]
    for sk in (d.get("new_skills") or [])[:MAX_NEW_SKILLS]:
        if not isinstance(sk, dict):
            continue
        nm = re.sub(r"[^a-z0-9-]+", "-", str(sk.get("name") or "").lower()).strip("-")[:48]
        content = str(sk.get("content") or "").strip()[:8000]
        if not _SKILL_NAME.match(nm) or not content:
            continue
        if store.get_skill(nm):
            kept.append(nm)
        else:
            store.save_skill(nm, " ".join(str(sk.get("description") or "").split())[:200],
                             content, source=f"drafted for {name}")
            created.append(nm)
        if nm not in skills:
            skills.append(nm)
    defn = {k: v for k, v in d.items() if k not in ("new_skills", "look")}
    defn["skills"] = skills
    sid = store.save_subagent(defn)
    look, look_error = None, ""
    if d.get("look"):
        try:
            look = _av.update(store, cfg, name, d["look"])
        except (KeyError, ValueError) as e:
            look_error = f"its look was not applied: {e}"
    return {"id": sid, "skills_created": created, "skills_kept": kept,
            "look": look, "look_error": look_error}


def seed_builtin(store) -> bool:
    """One flow out of the box, so the control plane has something to show.

    Seeded WITHOUT triggers on purpose: a fresh install that starts doing things
    unattended at 08:00 because it was installed is a surprise, not a feature. The
    trigger is one click away in Missions → Build, made deliberately.
    """
    if store.list_flows():
        return False
    have = {s["name"] for s in store.list_subagents()}
    roster = [n for n in ("researcher", "writer") if n in have]
    if not roster:
        return False
    save(store, {
        "name": "daily-briefing", "builtin": 1,
        "description": "Daily briefing: what happened, what needs you and what is worth reading, on one page.",
        "mission": "Produce a short briefing for the user: what changed on this machine, "
                   "anything that needs their attention, and a few lines on the topics they "
                   "follow. Use `recall` and `kg_query` to find out what they actually care "
                   "about before deciding what belongs in it. Keep it to one page.",
        "roster": [{"subagent": n, "why": "research the material" if n == "researcher"
                    else "write the briefing itself"} for n in roster],
        "permissions": {"tools": ["fetch_url", "system_info"], "memory": "read-space"},
        "sinks": [{"kind": "origin"}],
        "triggers": [],
    })
    try:
        store.log("system", "flows: seeded the built-in 'daily-briefing' flow (no trigger — "
                            "add one in Missions → Build to make it run by itself)")
    except Exception:
        pass
    return True


def hook_url(cfg: dict, flow: str, trigger: dict, base: str = "") -> str:
    """The full URL a service posts to. Handed over complete with its secret, so the copy
    button gives you something that works rather than something to assemble.

    `base` is how the caller actually reached this server; it wins over the configured
    port, because a server started on another port or reached from another machine would
    otherwise be told to post somewhere that does not answer."""
    base = (base or f"http://localhost:{int(cfg.get('port') or 8765)}").rstrip("/")
    return f"{base}/api/hooks/{flow}/{trigger['id']}?k={trigger.get('secret') or ''}"
