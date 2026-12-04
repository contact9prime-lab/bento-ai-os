"""Oversight: what is working, who can reach what, what looks wrong, and what was done.

Asked for as "a tool that monitors internal systems to see what is working and what has
access to what … we get the complete update on this time to time and quarantine it and
take actions … enterprise observability and reporting and controlling".

Everything here is READ from records this OS already keeps. Nothing new is stored about a
principal: its reach is its grants, its tools and its hands, its activity is the ledger,
and a hold is a quarantine row the gate already refuses on. A second list of "who may do
what" would be the place the report and the gate disagree, and the report is what people
would trust.

  systems()     what is working: the gate, the keys, the doors, the services
  principals()  one row for everything that can act here, with what it can reach
  exposures()   what works with nobody there: secrets, signed-in sites, shared folders
  findings()    plain rules over the three above, each with the one thing to do about it
  snapshot()    all of it, one computation, for the page, the CLI and the report
  report()      a kept snapshot and what changed since the one before
  hold()        stop one principal (a quarantine row); pause() stops every agent

The rules are code over facts, never a model: no AI decides what is a finding, and no agent
tool reads or changes any of this (an injected agent that could read the whole access map
could plan with it, and one that could clear a hold has no hold).

Kept free of HTTP and asyncio, so `bento oversight` reads the same answer with the server
down. What only a running server knows (is the bot polling, is the brain answering) is
handed in as `live`, the way `executors.brains` is handed the model list.
"""
from __future__ import annotations

import json
import os
import re
import textwrap
import time
from pathlib import Path

LEVELS = ("critical", "high", "medium", "low", "info")
_RANK = {lv: i for i, lv in enumerate(LEVELS)}

# What can be stopped on its own. The person's own agent acts as the person (policy.MAIN),
# so it has no row of its own to hold: pause() is what stops it.
HOLDABLE = ("app", "subagent", "flow", "peer", "team", "pool")

DAY = 86400
STALE_DAYS = 30               # a permission nobody used for this long is worth a look
SPIKE_HOUR = 15               # refusals in an hour that make a principal a finding
BURST_N, BURST_S = 25, 600    # refusals in ten minutes that may hold it by itself (auto_hold)
ALERT_S = DAY                 # how long a security alert stays a finding
KEEP_REPORTS = 60
VERIFY_TTL = 600              # the ledger's chain is walked at most this often here
STATE = "oversight.json"      # in the person's home: what they acknowledged, what was told
FOLDER = "oversight"          # in the person's home: kept reports
PAUSE = "oversight-pause.json"

DEFAULTS = {"report": "weekly", "hour": 8, "weekday": 0, "notify": "high", "auto_hold": False}
REPORTS = ("off", "daily", "weekly")
NOTIFY = ("off", "critical", "high", "medium")

# Wildcards wide enough that the grant says "anything" for its action.
_WIDE = {"*", "fs:*", "fs:/*", "fs:/", "tool:*", "net:*", "mcp:*", "agent:*", "device:*", "site:*"}
# Actions where "anything" matters. Reading memory everywhere is ordinary; writing files
# everywhere or running any tool is not.
_RISKY_ACTION = re.compile(r"^(\*|fs\.write|tool\.use|mcp\.use|mcp\.install|net\.\w+|mail\.send|"
                           r"browser\.(act|commit)|device\.set|code\.run|file\.send|plugin\.\w+|"
                           r"skill\.install|registry\.\w+|capability\.grant|model\.train)$")
_PERSON_SOURCES = ("user", "auto", "remember", "matrix", "legacy", "share", "device", "files")

_FAMILIES = (("files", "fs."), ("web", "net."), ("browser", "browser."), ("tools", "tool."),
             ("tool servers", "mcp."), ("memory", "memory."), ("memory", "kg."),
             ("agents", "agent."), ("mail", "mail."), ("calendar", "calendar."),
             ("devices", "device."), ("media", "media."), ("models", "model."),
             ("skills", "skill."), ("apps", "app."), ("code", "code."), ("files out", "file."),
             ("plugins", "plugin."), ("registry", "registry."), ("team", "team."))


def _family(action: str) -> str:
    if action == "*":
        return "everything"
    for name, prefix in _FAMILIES:
        if action.startswith(prefix):
            return name
    return "other"


def _home(uid: str = "") -> Path:
    from . import users as usersmod
    return Path(usersmod.home_for(uid or ""))


def _machine_home() -> Path:
    from . import config as cfgmod
    return Path(cfgmod.AGENTOS_HOME)


def _ago(ts: float, now: float | None = None) -> str:
    if not ts:
        return "never"
    s = max(0, (now or time.time()) - ts)
    if s < 90:
        return "just now"
    if s < 5400:
        return f"{int(s // 60)} min ago"
    if s < 2 * DAY:
        return f"{int(s // 3600)} h ago"
    return f"{int(s // DAY)} days ago"


def _plain(text, limit: int = 160) -> str:
    """Names here can be another machine's or a publisher's words. No controls, bounded."""
    try:
        from . import teamlink
        return teamlink.plain(str(text or ""))[:limit]
    except Exception:  # noqa: BLE001
        return re.sub(r"[\x00-\x1f\x7f-\x9f]", " ", str(text or ""))[:limit]


# ---------------------------------------------------------------- settings and state

def settings(cfg: dict) -> dict:
    """The person's choices, read field by field. Anything else is the default."""
    raw = (cfg or {}).get("oversight") if isinstance((cfg or {}).get("oversight"), dict) else {}
    out = dict(DEFAULTS)
    if raw.get("report") in REPORTS:
        out["report"] = raw["report"]
    if raw.get("notify") in NOTIFY:
        out["notify"] = raw["notify"]
    try:
        out["hour"] = min(23, max(0, int(raw.get("hour", out["hour"]))))
        out["weekday"] = min(6, max(0, int(raw.get("weekday", out["weekday"]))))
    except (TypeError, ValueError):
        pass
    out["auto_hold"] = raw.get("auto_hold") is True
    return out


def clean_settings(patch: dict, cfg: dict) -> tuple[dict, list[str]]:
    """(settings to save, what was dropped). A closed set, so a page can't write anything else."""
    cur = settings(cfg)
    dropped = []
    for k, v in (patch or {}).items():
        if k == "report" and v in REPORTS:
            cur[k] = v
        elif k == "notify" and v in NOTIFY:
            cur[k] = v
        elif k in ("hour", "weekday"):
            try:
                n = int(v)
            except (TypeError, ValueError):
                dropped.append(k)
                continue
            if 0 <= n <= (23 if k == "hour" else 6):
                cur[k] = n
            else:
                dropped.append(k)
        elif k == "auto_hold" and isinstance(v, bool):
            cur[k] = v
        else:
            dropped.append(str(k)[:40])
    return cur, dropped


def _state_path(uid: str = "") -> Path:
    return _home(uid) / STATE


def load_state(uid: str = "") -> dict:
    try:
        d = json.loads(_state_path(uid).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        d = {}
    if not isinstance(d, dict):
        d = {}
    d.setdefault("acks", {})
    d.setdefault("told", {})
    d.setdefault("last_report", 0)
    return d


def save_state(st: dict, uid: str = "") -> None:
    p = _state_path(uid)
    p.parent.mkdir(parents=True, exist_ok=True)
    tmp = p.with_suffix(".tmp")
    tmp.write_text(json.dumps(st), encoding="utf-8")
    os.chmod(tmp, 0o600)
    os.replace(tmp, p)


def acknowledge(fid: str, note: str = "", uid: str = "", by: str = "", on: bool = True) -> dict:
    """Mark a finding as seen and accepted, or take the mark back. It stays listed, greyed:
    an accepted risk that disappears is one nobody reviews again."""
    st = load_state(uid)
    fid = str(fid or "")[:200]
    if on:
        st["acks"][fid] = {"at": time.time(), "note": _plain(note, 300), "by": _plain(by, 80)}
    else:
        st["acks"].pop(fid, None)
    save_state(st, uid)
    return st["acks"]


# ---------------------------------------------------------------- pause: every agent stops

def _pause_path(uid: str | None) -> Path:
    return (_machine_home() if uid is None else _home(uid)) / PAUSE


_pause_cache: dict[str, tuple[int, dict | None]] = {}


def _read_pause(path: Path) -> dict | None:
    try:
        st = os.stat(path)
    except OSError:
        _pause_cache.pop(str(path), None)
        return None
    hit = _pause_cache.get(str(path))
    if hit and hit[0] == st.st_mtime_ns:
        return hit[1]
    try:
        d = json.loads(path.read_text(encoding="utf-8"))
        val = d if isinstance(d, dict) and d.get("on") else None
    except (OSError, ValueError):
        # A pause file that can't be read is still somebody saying stop.
        val = {"on": True, "by": "", "at": st.st_mtime, "reason": "the pause record can't be read"}
    _pause_cache[str(path)] = (st.st_mtime_ns, val)
    return val


def paused(uid: str = "") -> dict | None:
    """Is every agent paused here: for the whole machine, or for this account. Read by the
    gate on every decision, so it is a stat and a cached read."""
    m = _read_pause(_pause_path(None))
    if m:
        return {**m, "scope": "machine"}
    if uid:
        a = _read_pause(_pause_path(uid))
        if a:
            return {**a, "scope": "account"}
    return None


def pause(on: bool, *, machine: bool, uid: str = "", by: str = "", reason: str = "") -> dict | None:
    """Stop every agent (the machine's, or this account's), or let them run again. A person's
    act: the routes and the CLI call it, no tool does."""
    path = _pause_path(None if machine else uid)
    if on:
        path.parent.mkdir(parents=True, exist_ok=True)
        tmp = path.with_suffix(".tmp")
        tmp.write_text(json.dumps({"on": True, "by": _plain(by, 80), "at": time.time(),
                                   "reason": _plain(reason, 300)}), encoding="utf-8")
        os.chmod(tmp, 0o600)
        os.replace(tmp, path)
    else:
        try:
            path.unlink()
        except FileNotFoundError:
            pass
    _pause_cache.pop(str(path), None)
    return paused(uid)


def pause_words(p: dict) -> str:
    who = f" by {p['by']}" if p.get("by") else ""
    where = "on this machine" if p.get("scope") == "machine" else "for this account"
    why = f": {p['reason']}" if p.get("reason") else ""
    return (f"Every agent {where} was paused{who}{why}. Nothing runs until a person resumes "
            f"them in Oversight, or with `bento oversight resume`.")


# ---------------------------------------------------------------- what is working

def _sys(sid, name, group, state, line, door="", fix=""):
    return {"id": sid, "name": name, "group": group, "state": state, "line": line,
            "door": door, "fix": fix}


_verify_cache: dict[str, tuple[float, dict]] = {}


def _ledger_check(store) -> dict:
    key = str(getattr(store, "path", "") or id(store))
    hit = _verify_cache.get(key)
    if hit and time.time() - hit[0] < VERIFY_TTL:
        return hit[1]
    res = store.audit_verify()
    _verify_cache[key] = (time.time(), res)
    return res


def systems(cfg: dict, store, live: dict | None = None, uid: str = "") -> list[dict]:
    """Each thing this machine depends on to be safe or to work, in one line. `state` is
    ok, note (works, worth knowing), warn, bad, off (not in use) or unknown (can't tell here)."""
    from . import users as usersmod
    out: list[dict] = []

    def add(fn):
        try:
            r = fn()
        except Exception as e:  # noqa: BLE001 - one broken reader must not blank the rest
            name = fn.__name__.strip("_").replace("_", " ")
            out.append(_sys("err:" + fn.__name__, name, "Protection", "unknown",
                            f"Couldn't be read: {type(e).__name__}"))
            return
        if r:
            out.extend(r if isinstance(r, list) else [r])

    def _agents():
        p = paused(uid)
        if p:
            where = "on this machine" if p.get("scope") == "machine" else "for this account"
            return _sys("pause", "Agents", "Protection", "warn",
                        f"Paused {where}. Nothing runs until somebody resumes them.", "oversight:pause")
        return _sys("pause", "Agents", "Protection", "ok", "Running. You can pause every agent from here.")

    def _watcher():
        from . import integrity
        held = integrity.held()
        if held:
            return _sys("watcher", "Security watcher", "Protection", "bad",
                        "A security file changed, so agents are stopped until an admin accepts or undoes it.",
                        "settings:permissions:Security")
        if not integrity.armed():
            return _sys("watcher", "Security watcher", "Protection", "unknown" if live is None else "warn",
                        "It runs with Bento's server." if live is None else
                        "It isn't watching. It starts with the server; restart Bento.",
                        "settings:permissions:Security")
        return _sys("watcher", "Security watcher", "Protection", "ok",
                    "Watching Bento's code and security files for changes.", "settings:permissions:Security")

    def _ledger():
        res = _ledger_check(store)
        if res.get("ok"):
            n = res.get("rows") or res.get("checked") or 0
            return _sys("ledger", "Ledger", "Protection", "ok",
                        f"The record of every decision verifies ({n:,} rows)." if n else
                        "The record of every decision verifies.", "app:permissions:ledger")
        return _sys("ledger", "Ledger", "Protection", "bad",
                    "The record of decisions doesn't verify: " + _plain(res.get("error") or res.get("note") or
                                                                         "a row was changed or removed", 200),
                    "app:permissions:ledger")

    def _jail():
        from . import tools
        j = tools.jail_state(cfg)
        on, _root = tools.sandbox_conf(cfg)
        if not on:
            return _sys("jail", "Sandbox", "Protection", "bad",
                        "The folder sandbox is off, so agents' file tools reach the whole disk.",
                        "settings:permissions")
        if j.get("working"):
            return _sys("jail", "Sandbox", "Protection", "ok",
                        f"Commands run in a jail ({j.get('mechanism')}).", "settings:permissions")
        return _sys("jail", "Sandbox", "Protection", "bad",
                    _plain(j.get("words") or j.get("why") or "No working jail on this machine.", 240),
                    "settings:permissions")

    def _autonomy():
        a = (cfg or {}).get("autonomy") or "balanced"
        if a == "full":
            return _sys("autonomy", "Autonomy", "Protection", "warn",
                        "Full: your agent runs risky steps without asking.", "settings:permissions")
        return _sys("autonomy", "Autonomy", "Protection", "ok",
                    f"{a.capitalize()}: risky steps ask you first." if a != "paranoid" else
                    "Paranoid: everything but reading asks you first.", "settings:permissions")

    def _vault():
        from . import vault
        v = vault.status()
        if v.get("locked"):
            return _sys("vault", "Secrets", "Data", "bad", _plain(v.get("detail"), 240), "settings:system")
        state = "ok" if v.get("mechanism") in ("keyring", "sealed", "service", "") else "note"
        return _sys("vault", "Secrets", "Data", state,
                    f"{v.get('count', 0)} kept. " + _plain(v.get("detail"), 200), "settings:system")

    def _db():
        from . import dbcrypt
        d = dbcrypt.status()
        st = {"encrypted": "ok", "partly": "warn", "plain": "warn"}.get(d.get("state"), "note")
        return _sys("db", "Databases", "Data", st, _plain(d.get("line"), 240), "settings:system:Encryption")

    def _disk():
        from . import diskcrypt
        d = diskcrypt.state()
        st = {"on": "ok", "off": "note"}.get(d.get("state"), "unknown")
        return _sys("disk", "Disk", "Data", st, _plain(d.get("line"), 260), "settings:system:Encryption")

    def _offsite():
        from . import offsite
        o = offsite.state(cfg=cfg)
        st = {"ok": "ok", "warn": "warn", "bad": "warn"}.get(o.get("level"), "note")
        return _sys("offsite", "Copy elsewhere", "Data", st, _plain(o.get("line"), 240),
                    "settings:system:Backup")

    def _remote():
        from . import remote
        r = remote.status(cfg)
        if not r.get("enabled"):
            return _sys("remote", "Remote access", "Doors", "off",
                        "Off. Only this computer can open Bento.", "settings:system:Remote access")
        lock = r.get("lock") or ""
        if not lock:
            return _sys("remote", "Remote access", "Doors", "bad",
                        "On with no lock. Anyone who can reach this machine can use it.",
                        "settings:system:Remote access")
        return _sys("remote", "Remote access", "Doors", "note",
                    f"On, locked by {'accounts' if lock == 'accounts' else 'a shared passphrase'}"
                    + (f", listening on {r.get('listening_on')}" if r.get("listening_on") else "") + ".",
                    "settings:system:Remote access")

    def _accounts():
        if not usersmod.enabled():
            return _sys("accounts", "Accounts", "Doors", "off",
                        "None. Whoever is at this computer is the machine.", "app:users")
        us = usersmod.list_users()
        admins = sum(1 for u in us if u.get("role") == "admin" and not u.get("tenant"))
        return _sys("accounts", "Accounts", "Doors", "ok",
                    f"{len(us)} account{'s' if len(us) != 1 else ''}, {admins} admin"
                    f"{'s' if admins != 1 else ''}. Each has its own home.", "app:users")

    def _share():
        from . import agentbundle
        sc = agentbundle.share_conf(dict(cfg or {}))
        live_peers = [n for n, p in (sc.get("peers") or {}).items() if not p.get("revoked_at")]
        if not sc.get("enabled"):
            return _sys("share", "Agent sharing", "Doors", "off", "Not hosted.", "settings:agents")
        return _sys("share", "Agent sharing", "Doors", "note",
                    f"Hosted for {len(live_peers)} peer key{'s' if len(live_peers) != 1 else ''}.",
                    "settings:agents")

    def _hooks():
        hooks = [t for t in store.flow_triggers(kind="webhook") if t.get("enabled")]
        if not hooks:
            return _sys("hooks", "Webhooks", "Doors", "off", "No mission can be started from outside.",
                        "app:mission")
        return _sys("hooks", "Webhooks", "Doors", "note",
                    f"{len(hooks)} address{'es' if len(hooks) != 1 else ''} can start a mission "
                    "for anyone who holds one.", "app:mission")

    def _firewall():
        from . import exposure
        fw = exposure.firewall()
        st = {"on": "ok", "off": "warn", "unknown": "unknown"}[fw["state"]]
        return _sys("firewall", "Firewall", "Doors", st, _plain(fw["words"], 260), "oversight:exposure")

    def _strict():
        from . import exposure
        r = exposure.reach(cfg, uid or None)
        if not r["enabled"]:
            return None                     # the sandbox row already says it is off
        st = "ok" if r["strict"] and r["mechanism"] == "bwrap" else "note"
        return _sys("strict", "Folders agents reach", "Protection", st, _plain(r["shell"], 260),
                    "oversight:exposure")

    for fn in (_agents, _watcher, _ledger, _jail, _strict, _autonomy, _vault, _db, _disk, _offsite,
               _remote, _firewall, _accounts, _share, _hooks):
        add(fn)
    ports = (live or {}).get("ports")
    if isinstance(ports, dict) and ports.get("known"):
        net = [p for p in ports.get("ports") or [] if p.get("scope") == "network"]
        mine = [p for p in ports.get("ports") or [] if p.get("scope") != "network"]
        if net:
            line = (f"{len(net)} port{'s' if len(net) != 1 else ''} other machines can reach: "
                    + ", ".join(f"{p['proto'].upper()} {p['port']} ({_plain(p['name'], 40)})" for p in net[:5])
                    + (f". {len(mine)} more only for this computer." if mine else "."))
            out.append(_sys("ports", "Listening", "Doors", "note", line, "oversight:exposure"))
        else:
            out.append(_sys("ports", "Listening", "Doors", "ok",
                            f"Only this computer can reach Bento ({len(mine)} port{'s' if len(mine) != 1 else ''}).",
                            "oversight:exposure"))

    if live is None or "services" not in live:
        out.append(_sys("server", "Bento's server", "Services", "unknown",
                        "Not asked from here, so the services that only run with it aren't listed."))
        return out
    for row in live.get("services") or []:
        if isinstance(row, dict) and row.get("id"):
            out.append(_sys(str(row["id"])[:40], _plain(row.get("name"), 60), "Services",
                            row.get("state") if row.get("state") in ("ok", "note", "warn", "bad", "off", "unknown")
                            else "unknown", _plain(row.get("line"), 260), str(row.get("door") or "")[:80]))
    return out


# ---------------------------------------------------------------- who can reach what

def _activity_by_principal(store, now: float) -> dict:
    """(kind, id) -> {n7, denied7, denied_hour, denied_burst, last}: one pass over 30 days."""
    out: dict = {}
    since = now - STALE_DAYS * DAY
    rows = store.db.execute(
        "SELECT principal_kind k, principal_id i, COUNT(*) n, MAX(ts) last, "
        "SUM(CASE WHEN ts>=? THEN 1 ELSE 0 END) n7, "
        "SUM(CASE WHEN ts>=? AND effect='deny' THEN 1 ELSE 0 END) d7, "
        "SUM(CASE WHEN ts>=? AND effect='deny' AND rule!='quarantined' THEN 1 ELSE 0 END) dh, "
        "SUM(CASE WHEN ts>=? AND effect='deny' AND rule!='quarantined' THEN 1 ELSE 0 END) db "
        "FROM audit WHERE ts>=? AND action NOT LIKE 'grant.%' GROUP BY principal_kind, principal_id",
        (now - 7 * DAY, now - 7 * DAY, now - 3600, now - BURST_S, since)).fetchall()
    for r in rows:
        k, i = r["k"] or "", r["i"] or ""
        if k == "team" and "/" in i:          # every agent of one linked team is that team
            i = i.split("/", 1)[0]
        d = out.setdefault((k, i), {"n7": 0, "denied7": 0, "denied_hour": 0, "denied_burst": 0, "last": 0.0})
        d["n7"] += int(r["n7"] or 0)
        d["denied7"] += int(r["d7"] or 0)
        d["denied_hour"] += int(r["dh"] or 0)
        d["denied_burst"] += int(r["db"] or 0)
        d["last"] = max(d["last"], float(r["last"] or 0))
    return out


def _grants_by_principal(store, now: float) -> dict:
    out: dict = {}
    for g in store.list_grants():
        if g.get("expires_at") and g["expires_at"] <= now:
            continue
        k, i = g.get("principal_kind") or "", g.get("principal_id") or ""
        if k == "team" and "/" in i:
            i = i.split("/", 1)[0]
        out.setdefault((k, i), []).append(g)
    return out


def _is_wide(g: dict) -> bool:
    if g.get("effect") == "deny":
        return False
    action, res = str(g.get("action") or ""), str(g.get("resource") or "")
    if action == "*" and res in _WIDE | {""}:
        return True
    return bool(_RISKY_ACTION.match(action)) and (res in _WIDE or res == "")


def _reach(grants: list[dict]) -> tuple[list[dict], dict]:
    """A principal's grants as families, with how many are wide. Mission-written rows count
    only inside that mission's runs, so they're counted apart."""
    fams: dict = {}
    c = {"allow": 0, "deny": 0, "wide": 0, "in_missions": 0}
    for g in grants:
        if g.get("source") == "definition":
            c["in_missions"] += 1
            continue
        eff = "deny" if g.get("effect") == "deny" else "allow"
        c[eff] += 1
        f = fams.setdefault(_family(str(g.get("action") or "")), {"allow": 0, "deny": 0, "wide": 0})
        f[eff] += 1
        if _is_wide(g):
            f["wide"] += 1
            c["wide"] += 1
    reach = [{"family": k, **v} for k, v in sorted(fams.items())]
    return reach, c


def _risky_tools(tools_list) -> list[str]:
    from . import tools as toolsmod
    return sorted(t for t in (tools_list or []) if isinstance(t, str) and t not in toolsmod.SAFE_TOOLS
                  and t != "*")


def _row(kind, pid, what, name, **kw) -> dict:
    base = {"key": f"{kind}:{pid}", "kind": kind, "id": pid, "what": what, "name": _plain(name, 80),
            "reach": [], "words": "", "allow": 0, "deny": 0, "wide": 0, "in_missions": 0,
            "tools": [], "hands": "", "autonomy": "", "last": 0.0, "n7": 0, "denied7": 0,
            "denied_hour": 0, "denied_burst": 0, "held": None, "holdable": kind in HOLDABLE,
            "door": "", "extra": {}}
    base.update(kw)
    return base


def principals(cfg: dict, store, uid: str = "", now: float | None = None) -> list[dict]:
    """Everything that can act on this account's behalf or reach into it, one row each."""
    from . import users as usersmod
    now = now or time.time()
    cfg = cfg or {}
    acts = _activity_by_principal(store, now)
    grants = _grants_by_principal(store, now)
    held = {(q["principal_kind"], q["principal_id"]): q for q in store.quarantine_list()}
    rows: list[dict] = []

    def fill(r: dict, akey=None) -> dict:
        k = akey or (r["kind"], r["id"])
        a = acts.get(k) or {}
        r.update({f: a.get(f, 0) for f in ("n7", "denied7", "denied_hour", "denied_burst")})
        r["last"] = a.get("last", 0.0)
        reach, c = _reach(grants.get(k, []) + (grants.get((k[0], "*"), []) if k[1] != "*" else []))
        r["reach"] = reach
        r.update(c)
        own = [float(g.get("created_at") or 0) for g in grants.get(k, [])
               if g.get("effect") != "deny" and g.get("source") != "definition" and g.get("created_at")]
        r["granted_at"] = min(own) if own else 0.0
        q = held.get((r["kind"], r["id"])) or held.get((r["kind"], r["id"] + "/*"))
        if q:
            r["held"] = {"id": q["id"], "reason": _plain(q.get("reason"), 200), "at": q.get("created_at") or 0,
                         "how": q.get("kind") or "rate"}
        return r

    # the person's own agent
    lead = _row("user", "", "Your agent", cfg.get("agent_name") or "Bento",
                autonomy=cfg.get("autonomy") or "balanced",
                hands=str(cfg.get("agent_profile") or "default"),
                words="Acts as you. Its limits are your autonomy level, its hands and the sandbox.",
                door="settings:agents", holdable=False)
    rows.append(fill(lead))

    try:
        for d in store.list_subagents():
            risky = _risky_tools(d.get("tools"))
            r = _row("subagent", d["name"], "Specialist", d["name"],
                     tools=risky, hands=str(d.get("profile") or "default"),
                     autonomy=str(d.get("autonomy_cap") or "balanced"), door="settings:agents",
                     words=("Can " + ", ".join(risky[:6]) + (f" and {len(risky) - 6} more" if len(risky) > 6 else "")
                            if risky else "Reads and answers. No tool that changes anything."))
            r["extra"] = {"tools_total": len(d.get("tools") or []), "builtin": bool(d.get("builtin"))}
            rows.append(fill(r))
    except Exception:  # noqa: BLE001
        pass

    try:
        for a in store.list_apps():
            r = _row("app", a["id"], "App", a.get("name") or a["id"], door="app:permissions",
                     words="A page in a sandbox. It reaches only what its permissions list.")
            if a.get("suspended_at"):
                r["extra"]["suspended"] = _plain(a.get("suspended_reason"), 160)
            rows.append(fill(r))
    except Exception:  # noqa: BLE001
        pass

    try:
        trig = {}
        for t in store.flow_triggers():
            if t.get("enabled"):
                trig.setdefault(t.get("flow") or "", []).append(t.get("kind") or "")
        for f in store.list_flows():
            roster = [x.get("subagent") if isinstance(x, dict) else str(x) for x in (f.get("roster") or [])]
            kinds = sorted(set(trig.get(f["name"], [])))
            on = bool(f.get("enabled"))
            r = _row("flow", f["name"], "Mission", f["name"], door="app:mission",
                     autonomy=str(f.get("autonomy_cap") or "balanced"),
                     words=("On" if on else "Off, so it holds no permission") +
                           (f". Starts on: {', '.join(kinds)}" if on and kinds else "") +
                           (f". Team: {', '.join(_plain(x, 30) for x in roster[:5])}" if roster else "") + ".")
            r["extra"] = {"enabled": on, "triggers": kinds, "roster": len(roster)}
            r = fill(r)
            # a mission's own permissions are its definition rows
            r["in_missions"] = sum(1 for g in store.list_grants()
                                   if g.get("source") == "definition"
                                   and str(g.get("source_ref") or "") == f"flow:{f['name']}") if on else 0
            rows.append(r)
    except Exception:  # noqa: BLE001
        pass

    try:
        from . import teamlink, fabric
        for lk in teamlink.links(uid or ""):
            label = lk.get("label") or ""
            acc = fabric.link_access(store, label)
            theirs = acc.get("theirs_may_ask") or []
            standing = fabric.standing(store, label)
            is_zero = bool(lk.get("zero") or lk.get("execution") == "hub" or lk.get("talks_to"))
            what = "Guest pass" if lk.get("pass") else ("Device" if is_zero else
                                                         ("Linked account" if lk.get("kind") == "account" else "Linked team"))
            parts = []
            if theirs:
                parts.append("May ask: " + ", ".join(_plain(t, 30) for t in theirs[:6]))
            else:
                parts.append("May ask nobody here")
            if standing:
                parts.append(f"{len(standing)} standing permission{'s' if len(standing) != 1 else ''}")
            if acc.get("mine_may_ask"):
                parts.append("your agents may ask theirs")
            r = _row("team", label, what, label, door="settings:network", words=". ".join(parts) + ".")
            r["extra"] = {"may_ask": [_plain(t, 40) for t in theirs], "standing": len(standing),
                          "lead": any(t in ("lead", "main", fabric.LEAD) for t in theirs),
                          "link_kind": lk.get("kind") or "", "since": lk.get("created_at") or lk.get("at") or 0}
            rows.append(fill(r, ("team", label)))
    except Exception:  # noqa: BLE001
        pass

    try:
        from . import agentbundle
        sc = agentbundle.share_conf(dict(cfg))
        for name, p in sorted((sc.get("peers") or {}).items()):
            if p.get("revoked_at"):
                continue
            exp = p.get("expires_at") or 0
            r = _row("peer", name, "Peer key", name, door="settings:agents",
                     words="Can take a copy of your shared agent"
                           + (f" until {time.strftime('%d %b %Y', time.localtime(exp))}." if exp else ". Its key never expires."))
            r["extra"] = {"expires_at": exp, "created_at": p.get("created_at") or 0}
            rows.append(fill(r))
    except Exception:  # noqa: BLE001
        pass

    if not uid or usersmod.is_admin(uid):
        try:
            from . import pool
            pv = pool.view(cfg)
            for m in pv.get("machines") or []:
                fp = str(m.get("fp") or m.get("id") or "")[:16]
                if not fp or m.get("me"):
                    continue
                r = _row("pool", fp, "Community machine", m.get("name") or fp, door="settings:network",
                         words="Uses this machine's models while it leads the community."
                         if pv.get("role") == "leader" else "A member of the community this machine is in.")
                rows.append(fill(r))
        except Exception:  # noqa: BLE001
            pass

    for label, lister, idk, namek in (("Telegram chat", "tg_list_chats", "chat_id", "title"),
                                      ("WhatsApp chat", "wa_list_chats", "wa_id", "name")):
        try:
            for c in getattr(store, lister)():
                if not c.get("allowed"):
                    continue
                r = _row("chat", f"{'tg' if idk == 'chat_id' else 'wa'}:{c[idk]}", label,
                         c.get(namek) or str(c[idk]), door="settings:channels", holdable=False,
                         words="Can talk to your agent from a phone. What it does still asks you.")
                r["last"] = float(c.get("last_seen") or 0)
                r["extra"] = {"messages": int(c.get("msg_count") or 0), "decided_by": _plain(c.get("decided_by"), 80)}
                rows.append(r)
        except Exception:  # noqa: BLE001
            pass

    try:
        for t in store.flow_triggers(kind="webhook"):
            if not t.get("enabled"):
                continue
            exp = float(t.get("secret_expires_at") or 0)
            r = _row("hook", t["id"], "Webhook", f"starts {t.get('flow')}", door="app:mission", holdable=False,
                     words="Anyone holding its address can start the mission"
                           + (f". Its key ends {time.strftime('%d %b %Y', time.localtime(exp))}." if exp
                              else ". Its key never expires."))
            r["last"] = float(t.get("last_fired") or 0)
            r["extra"] = {"flow": t.get("flow"), "fires": int(t.get("fires") or 0), "expires_at": exp}
            rows.append(r)
    except Exception:  # noqa: BLE001
        pass
    return rows


def accounts_rows(viewer: str = "") -> list[dict]:
    """The people, for an admin: who can sign in and as what. Never a password or a key."""
    from . import users as usersmod
    if not usersmod.enabled() or not (usersmod.is_admin(viewer) or usersmod.is_tenant_admin(viewer)):
        return []
    t = usersmod.tenant_of(viewer)
    out = []
    for u in usersmod.list_users():
        if not usersmod.is_admin(viewer) and str(u.get("tenant") or "") != t:
            continue
        role = u.get("role") or "user"
        r = _row("account", u["id"], "Account", u.get("name") or u["id"], door="app:users", holdable=False,
                 words=("Machine admin: can change this machine and every account." if role == "admin" and not u.get("tenant")
                        else "Admin of its own tenant." if role == "admin" else "Uses its own home, agents and keys."))
        r["extra"] = {"role": role, "tenant": u.get("tenant") or ""}
        out.append(r)
    return out


def exposures(cfg: dict, store, uid: str = "") -> list[dict]:
    """What keeps working with nobody there. Not principals: standing arrangements."""
    out: list[dict] = []
    try:
        from . import vault
        for s in vault.away_list():
            mode = s.get("mode") or s.get("away") or ""
            if mode and mode != "off":
                out.append({"kind": "secret", "name": _plain(s.get("name"), 80), "door": "settings:system",
                            "words": {"always": "Usable by missions with nobody signed in, until you stop it.",
                                      "once": "Usable once with nobody signed in.",
                                      "until": "Usable with nobody signed in until its date."}.get(mode, _plain(mode, 60))})
    except Exception:  # noqa: BLE001
        pass
    try:
        from . import cdpbrowser
        for s in cdpbrowser.signed_in(_home(uid)):
            host = s.get("site") or s.get("host") or ""
            if host:
                out.append({"kind": "site", "name": _plain(host, 80), "door": "settings:accounts",
                            "words": "Signed in, in Bento's own browser. A mission that names it can act there."})
    except Exception:  # noqa: BLE001
        pass
    try:
        from . import tools
        for sh in tools.shares_for(cfg, uid or None):
            out.append({"kind": "folder", "name": _plain(sh.get("path"), 160), "door": "app:users",
                        "words": "Shared with this account, " + ("read and write." if sh.get("mode") == "rw" else "read only.")})
    except Exception:  # noqa: BLE001
        pass
    try:
        servers = (cfg or {}).get("mcp_servers") or {}
        for name, conf in sorted(servers.items()):
            if not isinstance(conf, dict) or conf.get("enabled") is False or conf.get("disabled"):
                continue
            if conf.get("command"):
                out.append({"kind": "program", "name": _plain(name, 80), "door": "app:mcp",
                            "words": "A tool server that runs as a program on this machine."})
            else:
                out.append({"kind": "service", "name": _plain(name, 80), "door": "app:mcp",
                            "words": "A tool server on the network. Your agents can call its tools."})
    except Exception:  # noqa: BLE001
        pass
    return out


# ---------------------------------------------------------------- findings

def _finding(fid, level, title, words, subject="", fix=None, door="") -> dict:
    return {"id": fid, "level": level, "title": title, "words": words, "subject": subject,
            "fix": fix or {}, "door": door}


_SYS_LEVEL = {  # system id -> (level when bad, level when warn)
    "pause": ("info", "info"), "watcher": ("critical", "medium"), "ledger": ("critical", "high"),
    "jail": ("high", "high"), "autonomy": ("medium", "medium"), "vault": ("high", "medium"),
    "db": ("medium", "medium"), "offsite": ("medium", "medium"), "remote": ("critical", "medium"),
}
_ALERT_LEVEL = {"login.code_failed": "high", "account.totp_off": "medium", "session.moved": "high", "login.new_place": "medium", "api.unauthed": "medium", "login.locked": "high", "session.forged": "high", "child.refused": "high",
                "peer.other_user": "high", "ledger.broken": "critical", "integrity.changed": "critical",
                "pool.claim": "high", "ws.foreign_turn": "high", "develop.refused": "high",
                "protected.refused": "high", "account.reach": "high", "timetravel.forged": "high",
                "token.forged": "medium", "taint.steering": "medium", "gate.forged_field": "medium",
                "gate.refused_burst": "medium", "net.refused": "medium", "login.failed": "medium",
                "integrity.accepted": "info", "integrity.undone": "info", "integrity.code": "info",
                "integrity.dev": "info", "integrity.unsigned": "info", "account.role": "low",
                "pool.leader": "low"}


def findings(cfg: dict, store, sysrows: list[dict], prows: list[dict], exps: list[dict],
             *, uid: str = "", machine: bool = True, now: float | None = None) -> list[dict]:
    """Rules over what was just read. `machine` is whether the viewer may see the machine's
    own record (an admin, or a machine with no accounts)."""
    now = now or time.time()
    out: list[dict] = []
    for s in sysrows:
        if s["state"] not in ("bad", "warn"):
            continue
        lv = _SYS_LEVEL.get(s["id"], ("medium", "low"))[0 if s["state"] == "bad" else 1]
        if s["group"] == "Services":
            lv = "medium" if s["state"] == "bad" else "low"
        out.append(_finding(f"sys:{s['id']}", lv, s["name"], s["line"], subject=s["id"], door=s["door"]))

    by_key = {r["key"]: r for r in prows}
    existing = {(r["kind"], r["id"]) for r in prows}
    for r in prows:
        k = r["key"]
        if r["held"]:
            out.append(_finding(f"held:{k}", "info", f"{r['name']} is held",
                                f"{r['what']} stopped: {r['held']['reason'] or 'held by a person'}. "
                                "Nothing it asks for runs until it's released.",
                                subject=k, fix={"do": "release", "qid": r["held"]["id"]}, door="app:permissions:quarantine"))
            continue
        if r["wide"] and r["kind"] != "user":
            lv = "high" if r["kind"] in ("app", "peer", "team", "pool") else "medium"
            out.append(_finding(f"wide:{k}", lv, f"{r['name']} has a permission for anything",
                                f"{r['what']} holds {r['wide']} rule{'s' if r['wide'] != 1 else ''} that allow"
                                f"{'' if r['wide'] != 1 else 's'} an action on anything at all. Narrow it to what it needs.",
                                subject=k, fix={"do": "open", "door": "app:permissions"}, door="app:permissions"))
        if r["holdable"] and r["denied_burst"] >= BURST_N:
            out.append(_finding(f"burst:{k}", "high", f"{r['name']} keeps being refused",
                                f"{r['denied_burst']} refusals in ten minutes. Something that keeps trying what it "
                                "isn't allowed is looping or probing.", subject=k,
                                fix={"do": "hold", "kind": r["kind"], "id": r["id"]}, door="app:permissions:ledger"))
        elif r["holdable"] and r["denied_hour"] >= SPIKE_HOUR:
            out.append(_finding(f"spike:{k}", "medium", f"{r['name']} was refused {r['denied_hour']} times in an hour",
                                "Look at what it asked for in the Ledger. Hold it if that isn't its job.",
                                subject=k, fix={"do": "hold", "kind": r["kind"], "id": r["id"]}, door="app:permissions:ledger"))
        if (r["kind"] in ("app", "subagent", "team", "peer") and r["allow"] and not r["last"]
                and not r["extra"].get("builtin")
                and 0 < float(r.get("granted_at") or 0) < now - STALE_DAYS * DAY):
            out.append(_finding(f"stale:{k}", "low", f"{r['name']} hasn't been used in {STALE_DAYS} days",
                                f"It still holds {r['allow']} permission{'s' if r['allow'] != 1 else ''}. "
                                "Take back what nobody uses.", subject=k,
                                fix={"do": "open", "door": "app:permissions"}, door="app:permissions"))
        if r["kind"] == "subagent" and r["autonomy"] == "full" and r["tools"]:
            out.append(_finding(f"full:{k}", "medium", f"{r['name']} may run at full autonomy",
                                "Its cap is full, so when you run at full it changes things without asking: "
                                + ", ".join(r["tools"][:5]) + ".", subject=k, door="settings:agents"))
        if r["kind"] == "team" and r["extra"].get("lead"):
            out.append(_finding(f"lead:{k}", "medium", f"{r['name']} can hand work to your own agent",
                                "Your agent reaches every specialist and department. Point this link at one "
                                "department if that is all it needs.", subject=k, door="settings:network"))
        if r["kind"] == "peer" and not r["extra"].get("expires_at"):
            out.append(_finding(f"peerkey:{k}", "low", f"{r['name']}'s key never expires",
                                "Rotate it with a lifetime, or revoke it when the arrangement ends.",
                                subject=k, door="settings:agents"))
        if r["kind"] == "hook" and not r["extra"].get("expires_at"):
            out.append(_finding(f"hookkey:{k}", "low", f"The webhook that {r['name']} never expires",
                                "Its address is a key. `bento flow rotate --days N` gives it a lifetime.",
                                subject=k, door="app:mission"))

    # plain HTTP on the network (lantls.py): passwords and the session cookie cross it readable
    try:
        from . import lantls, remote as remotemod
        from . import users as usersmod
        mcfg = cfg if not usersmod.enabled() else (usersmod._machine[0] or cfg)
        if machine and remotemod.enabled(mcfg) and not lantls.on(mcfg):
            out.append(_finding("doors:plain-http", "medium", "Remote access speaks plain HTTP",
                                "Passwords and sign-ins cross your network readable by anything on it. Switch "
                                "on HTTPS, or reach this machine through Tailscale.",
                                subject="https", door="settings:system:Remote access"))
    except Exception:  # noqa: BLE001
        pass

    # a password alone, on a machine other machines can reach (totp.py)
    try:
        from . import remote as remotemod, totp
        from . import users as usersmod
        if remotemod.enabled(cfg if not usersmod.enabled() else (usersmod._machine[0] or cfg)):
            if usersmod.enabled():
                bare = [u for u in usersmod.list_users() if not u.get("two_step")]
                if machine and bare:
                    out.append(_finding("signin:password-only", "medium",
                                        f"{len(bare)} account{'s' if len(bare) != 1 else ''} sign in with a password alone",
                                        "Remote access is on. " + ", ".join(u["name"] for u in bare[:6])
                                        + (" has" if len(bare) == 1 else " have") + " no two-step sign-in, so a "
                                        "leaked password opens the desktop from anywhere it reaches.",
                                        subject="totp", door="settings:system:Remote access"))
                elif uid and not totp.on(uid):
                    out.append(_finding("signin:password-only", "medium", "You sign in with a password alone",
                                        "Remote access is on. Add two-step sign-in so a leaked password opens nothing.",
                                        subject="totp", door="settings:system:Remote access"))
            elif not totp.on(""):
                out.append(_finding("signin:password-only", "medium", "The passphrase alone opens this machine",
                                    "Remote access is on. Add two-step sign-in so a leaked passphrase opens nothing.",
                                    subject="totp", door="settings:system:Remote access"))
    except Exception:  # noqa: BLE001
        pass

    sysmap = {x["id"]: x for x in sysrows}
    fw, lst = sysmap.get("firewall"), sysmap.get("ports")
    if fw and fw["state"] == "warn" and lst and lst["state"] == "note":
        out.append(_finding("doors:nofirewall", "high", "Bento listens on the network with no firewall",
                            "Any machine that can reach this one reaches those ports, and so does anything else "
                            "this computer runs. Switch a firewall on and allow only what you use.",
                            subject="firewall", fix={"do": "open", "door": "oversight:exposure"},
                            door="oversight:exposure"))
    st = sysmap.get("strict")
    if st and st["state"] == "note" and "Open:" in st["line"]:
        out.append(_finding("reach:open", "low", "Commands can read the whole disk outside the homes",
                            "A strict jail shows them only the folders they were given and the system's programs.",
                            subject="strict", fix={"do": "strict"}, door="oversight:exposure"))

    # permissions left behind by something that is gone
    try:
        gone: dict = {}
        for g in store.list_grants():
            k, i = g.get("principal_kind") or "", g.get("principal_id") or ""
            if k in ("app", "subagent", "flow") and i not in ("", "*") and (k, i) not in existing \
                    and g.get("source") != "definition":
                gone.setdefault((k, i), []).append(g["id"])
        for (k, i), ids in sorted(gone.items()):
            out.append(_finding(f"orphan:{k}:{i}", "low", f"Permissions for {k} “{_plain(i, 40)}”, which is gone",
                                f"{len(ids)} rule{'s name' if len(ids) != 1 else ' names'} something that no longer exists. "
                                "Anything made under that name later would inherit them.",
                                subject=f"{k}:{i}", fix={"do": "revoke", "grants": ids[:50]}, door="app:permissions"))
    except Exception:  # noqa: BLE001
        pass

    programs = [e for e in exps if e["kind"] == "program"]
    if programs:
        out.append(_finding("mcp:programs", "info",
                            (f"{len(programs)} tool servers run as programs here" if len(programs) != 1
                             else "1 tool server runs as a program here"),
                            ("Each one is" if len(programs) != 1 else "It is") + " code from somebody else running as you: "
                            + ", ".join(e["name"] for e in programs[:6]) + ".", door="app:mcp"))
    always = [e for e in exps if e["kind"] == "secret" and "until you stop it" in e["words"]]
    if always:
        out.append(_finding("away:always", "info",
                            f"{len(always)} secret{'s' if len(always) != 1 else ''} work with nobody signed in",
                            "That is what lets missions run on their own. Root on this machine could open them.",
                            door="settings:system"))

    if machine:
        try:
            from . import secevents
            seen: dict = {}
            for ev in secevents.recent(400, alerts_only=True):
                if now - float(ev.get("at") or 0) > ALERT_S:
                    break
                d = seen.setdefault(ev.get("kind") or "", {"n": 0, "last": 0.0, "words": ev.get("words"), "src": set()})
                d["n"] += 1
                d["last"] = max(d["last"], float(ev.get("at") or 0))
                if ev.get("source"):
                    d["src"].add(_plain(ev["source"], 60))
            said = {f["id"] for f in out}
            for kind, d in sorted(seen.items()):
                if (kind == "integrity.changed" and "sys:watcher" in said) \
                        or (kind == "ledger.broken" and "sys:ledger" in said):
                    continue                 # the row above already says it: one finding, not two
                lv = _ALERT_LEVEL.get(kind, "medium")
                src = (" From " + ", ".join(sorted(d["src"])[:3]) + ".") if d["src"] else ""
                out.append(_finding(f"alert:{kind}", lv, _plain(d["words"], 120),
                                    f"{d['n']} alert{'s' if d['n'] != 1 else ''} in the last day, the latest "
                                    f"{_ago(d['last'], now)}.{src}", subject=kind, door="settings:permissions:Security"))
        except Exception:  # noqa: BLE001
            pass
    out.sort(key=lambda f: (_RANK.get(f["level"], 9), f["title"]))
    return out


# ---------------------------------------------------------------- activity

def activity(store, now: float | None = None, days: int = 14) -> dict:
    """What the gate decided lately: totals, a series by day, and who asked for the most."""
    now = now or time.time()
    out = {"day": {}, "week": {}, "series": [], "top": [], "refused": []}
    try:
        for name, since in (("day", now - DAY), ("week", now - 7 * DAY)):
            s = store.audit_summary(since=since)
            eff = s.get("effects") or s.get("by_effect") or {}
            out[name] = {"allowed": int(eff.get("allow", 0)), "asked": int(eff.get("ask", 0)),
                         "denied": int(eff.get("deny", 0)), "changes": int(s.get("changes") or 0)}
            if name == "week":
                out["refused"] = [{"resource": _plain(r.get("resource"), 120), "action": r.get("action"),
                                   "n": r.get("n")} for r in (s.get("top_denied") or [])[:6]]
        start = now - days * DAY
        rows = store.db.execute(
            "SELECT CAST((ts-?)/86400 AS INTEGER) d, effect, COUNT(*) n FROM audit "
            "WHERE ts>=? AND action NOT LIKE 'grant.%' GROUP BY d, effect", (start, start)).fetchall()
        # each bar is 24 hours ending now, named for the day it ends on, so the last one is today
        series = [{"day": time.strftime("%d %b", time.localtime(start + (i + 1) * DAY - 1)),
                   "allowed": 0, "asked": 0, "denied": 0} for i in range(days)]
        for r in rows:
            i = int(r["d"] or 0)
            if 0 <= i < days:
                series[i][{"allow": "allowed", "ask": "asked", "deny": "denied"}.get(r["effect"], "allowed")] += int(r["n"])
        out["series"] = series
        top = store.db.execute(
            "SELECT principal_kind k, principal_id i, COUNT(*) n, SUM(effect='deny') d FROM audit "
            "WHERE ts>=? AND action NOT LIKE 'grant.%' GROUP BY k, i ORDER BY n DESC LIMIT 8",
            (now - 7 * DAY,)).fetchall()
        out["top"] = [{"who": (r["k"] or "?") + (":" + _plain(r["i"], 60) if r["i"] else ""),
                       "n": int(r["n"]), "denied": int(r["d"] or 0)} for r in top]
    except Exception:  # noqa: BLE001
        pass
    return out


# ---------------------------------------------------------------- the one computation

def snapshot(cfg: dict, store, live: dict | None = None, uid: str = "", now: float | None = None) -> dict:
    from . import users as usersmod
    now = now or time.time()
    machine = (not usersmod.enabled()) or usersmod.is_admin(uid)
    sysrows = systems(cfg, store, live, uid)
    if not machine:
        # A non-admin sees their own agents and what protects them; the machine's doors and
        # record are its admin's.
        sysrows = [s for s in sysrows if s["id"] in ("pause", "watcher", "jail", "autonomy", "vault")]
    prows = principals(cfg, store, uid, now)
    exps = exposures(cfg, store, uid)
    fnds = findings(cfg, store, sysrows, prows, exps, uid=uid, machine=machine, now=now)
    st = load_state(uid)
    for f in fnds:
        a = st["acks"].get(f["id"])
        f["ack"] = a or None
    open_ = [f for f in fnds if not f["ack"] and f["level"] != "info"]
    counts = {lv: sum(1 for f in open_ if f["level"] == lv) for lv in LEVELS}
    worst = next((lv for lv in LEVELS if counts.get(lv)), "")
    state = "attention" if worst in ("critical", "high") else "review" if worst in ("medium", "low") else "ok"
    working = sum(1 for s in sysrows if s["state"] in ("ok", "note"))
    line = {"attention": f"{counts['critical'] + counts['high']} thing"
                         f"{'s' if counts['critical'] + counts['high'] != 1 else ''} need you now.",
            "review": f"Nothing urgent. {counts['medium'] + counts['low']} to look at when you can.",
            "ok": "Nothing needs you."}[state]
    return {"at": now, "state": state, "line": line, "counts": counts, "machine": machine,
            "systems": sysrows, "working": working, "principals": prows, "exposures": exps,
            "findings": fnds, "activity": activity(store, now), "paused": paused(uid),
            "settings": settings(cfg), "holdable": list(HOLDABLE),
            "exposure": exposure_view(cfg, live, uid, machine)}


def exposure_view(cfg: dict, live: dict | None, uid: str = "", machine: bool = True) -> dict:
    """The Exposure tab: what the network sees (ports, firewall; the machine's, so an admin's) and
    what agents reach on the disk (everyone sees their own)."""
    from . import exposure
    out: dict = {"reach": None, "ports": None, "firewall": None, "commands": []}
    try:
        out["reach"] = exposure.reach(cfg, uid or None)
    except Exception as e:  # noqa: BLE001
        out["reach_error"] = type(e).__name__
    if machine:
        fw = exposure.firewall()
        out["firewall"] = fw
        out["commands"] = exposure.firewall_commands(fw)
        ports = (live or {}).get("ports")
        out["ports"] = ports if isinstance(ports, dict) else {
            "known": False, "ports": [], "why": "Ask with Bento's server running to see what it listens on."}
    return out


def everyone(viewer: str, live: dict | None = None, now: float | None = None) -> dict:
    """An admin's view across accounts: the machine's systems once, then each account's
    principals and findings read from its own database, marked with whose they are. The
    machine's admin sees every account, a tenant's admin its own tenant's."""
    from . import users as usersmod
    now = now or time.time()
    if not usersmod.enabled():
        with usersmod.as_user(""):
            snap = snapshot(usersmod.cfg_for(""), usersmod.store_for(""), live, "", now)
        snap["scope"] = "machine"
        return snap
    if not (usersmod.is_admin(viewer) or usersmod.is_tenant_admin(viewer)):
        raise PermissionError("only an admin sees every account")
    with usersmod.as_user(viewer):
        base = snapshot(usersmod.cfg_for(viewer), usersmod.store_for(viewer), live, viewer, now)
    t = usersmod.tenant_of(viewer)
    me = next((u for u in usersmod.list_users() if u["id"] == viewer), {})
    for r in base["principals"]:
        r["owner"], r["owner_name"] = viewer, me.get("name") or "you"
    for f in base["findings"]:
        f["owner"], f["owner_name"] = viewer, me.get("name") or "you"
    for u in usersmod.list_users():
        if u["id"] == viewer or (not usersmod.is_admin(viewer) and str(u.get("tenant") or "") != t):
            continue
        try:
            with usersmod.as_user(u["id"]):
                cfg_u, st_u = usersmod.cfg_for(u["id"]), usersmod.store_for(u["id"])
                prows = principals(cfg_u, st_u, u["id"], now)
                exps = exposures(cfg_u, st_u, u["id"])
                fnds = findings(cfg_u, st_u, [], prows, exps, uid=u["id"], machine=False, now=now)
        except Exception:  # noqa: BLE001 - one unreadable home never hides the others
            base["findings"].append({**_finding(f"account:{u['id']}", "low",
                                                f"{u.get('name') or u['id']}'s records couldn't be read",
                                                "Its database didn't open, so nothing of it is listed here."),
                                     "ack": None, "owner": u["id"], "owner_name": u.get("name") or u["id"]})
            continue
        name = u.get("name") or u["id"]
        for r in prows:
            r["owner"], r["owner_name"] = u["id"], name
        for f in fnds:
            f["owner"], f["owner_name"], f["ack"] = u["id"], name, None
        base["principals"].extend(prows)
        base["findings"].extend(fnds)
        base["exposures"].extend({**e, "owner": u["id"], "owner_name": name} for e in exps)
    base["principals"].extend(accounts_rows(viewer))
    base["findings"].sort(key=lambda f: (_RANK.get(f["level"], 9), f["title"]))
    open_ = [f for f in base["findings"] if not f.get("ack") and f["level"] != "info"]
    base["counts"] = {lv: sum(1 for f in open_ if f["level"] == lv) for lv in LEVELS}
    base["scope"] = "everyone"
    base["viewer"] = viewer            # whose own rows these are, so a page offers Acknowledge only on those
    return base


# ---------------------------------------------------------------- actions

def hold(store, kind: str, pid: str, reason: str = "", by: str = "", how: str = "manual") -> tuple[str, str]:
    """Stop one principal: (quarantine id, error). The gate refuses a held principal at its
    rate step, so this is the existing Quarantine, reached by a person instead of a ceiling."""
    kind, pid = str(kind or ""), str(pid or "")
    if kind not in HOLDABLE:
        return "", ("your own agent acts as you, so it has no hold of its own: pause every agent instead"
                    if kind == "user" else f"a {kind or 'thing like that'} can't be held from here")
    if not pid or len(pid) > 200 or re.search(r"[\x00-\x1f]", pid):
        return "", "that isn't a name this machine knows"
    if kind == "team" and not pid.endswith("/*"):
        pid = pid.split("/", 1)[0] + "/*"            # the whole link, whichever agent of theirs asks
    label = pid
    if kind == "app":
        app = store.get_app(pid)
        if not app:
            return "", "there is no app with that id"
        label = app.get("name") or pid
    why = _plain(reason, 300) or "held by a person"
    qid = store.quarantine_add(kind, pid, why, label=_plain(label, 120), kind=how,
                               evidence={"by": _plain(by, 80)})
    if not qid:
        return "", "it is already held"
    if kind == "app":
        store.suspend_app(pid, why)
    return qid, ""


def auto_holds(cfg: dict, store, prows: list[dict], by: str = "oversight") -> list[dict]:
    """With auto_hold on, hold what is being refused in a burst. Plain counting, and only
    this one rule: anything else is a person's call."""
    if not settings(cfg)["auto_hold"]:
        return []
    done = []
    for r in prows:
        if r["holdable"] and not r["held"] and r["denied_burst"] >= BURST_N:
            qid, _err = hold(store, r["kind"], r["id"],
                             f"refused {r['denied_burst']} times in ten minutes", by=by, how="auto")
            if qid:
                done.append({"key": r["key"], "name": r["name"], "qid": qid, "n": r["denied_burst"]})
    return done


# ---------------------------------------------------------------- reports

def _reports_dir(uid: str = "") -> Path:
    return _home(uid) / FOLDER


def _trim(snap: dict) -> dict:
    """What a kept report holds: enough to compare and to read, never a secret (there is
    none in a snapshot) and never the per-day series."""
    return {"at": snap["at"], "state": snap["state"], "line": snap["line"], "counts": snap["counts"],
            "scope": snap.get("scope") or "mine",
            "systems": [{k: s[k] for k in ("id", "name", "group", "state", "line")} for s in snap["systems"]],
            "findings": [{k: f.get(k) for k in ("id", "level", "title", "words", "subject", "owner_name")}
                         | {"ack": bool(f.get("ack"))} for f in snap["findings"]],
            "principals": [{k: r.get(k) for k in ("key", "kind", "what", "name", "words", "allow", "deny", "wide",
                                                  "in_missions", "n7", "denied7", "last", "autonomy", "hands",
                                                  "owner_name")}
                           | {"held": bool(r.get("held")), "tools": list(r.get("tools") or [])[:12],
                              "reach": [x["family"] for x in r.get("reach") or []]} for r in snap["principals"]],
            "exposures": [{k: e.get(k) for k in ("kind", "name", "words", "owner_name")} for e in snap["exposures"]],
            "activity": {k: snap["activity"].get(k) for k in ("day", "week", "top", "refused")},
            "exposure": snap.get("exposure") or {}}


def compare(new: dict, old: dict | None) -> dict:
    """What changed since the report before: plain set differences over stable ids."""
    if not old:
        return {"first": True, "new_findings": [], "resolved": [], "new_principals": [],
                "gone_principals": [], "systems": []}
    of, nf = {f["id"]: f for f in old.get("findings") or []}, {f["id"]: f for f in new.get("findings") or []}
    op, np_ = {r["key"]: r for r in old.get("principals") or []}, {r["key"]: r for r in new.get("principals") or []}
    osys = {s["id"]: s for s in old.get("systems") or []}
    return {"first": False, "since": old.get("at") or 0,
            "new_findings": [nf[i] for i in nf if i not in of],
            "resolved": [of[i] for i in of if i not in nf],
            "new_principals": [np_[k] for k in np_ if k not in op],
            "gone_principals": [op[k] for k in op if k not in np_],
            "systems": [{"name": s["name"], "was": osys[s["id"]]["state"], "now": s["state"], "line": s["line"]}
                        for s in new.get("systems") or [] if s["id"] in osys and osys[s["id"]]["state"] != s["state"]]}


def list_reports(uid: str = "") -> list[dict]:
    out = []
    try:
        names = sorted((p for p in _reports_dir(uid).glob("report-*.json")), reverse=True)
    except OSError:
        names = []
    for p in names[:KEEP_REPORTS]:
        try:
            d = json.loads(p.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            continue
        ch = d.get("changes") or {}
        out.append({"name": p.stem, "at": d.get("at") or 0, "state": d.get("state"), "line": d.get("line"),
                    "counts": d.get("counts") or {}, "how": d.get("how") or "",
                    "new": len(ch.get("new_findings") or []), "resolved": len(ch.get("resolved") or [])})
    return out


_NAME = re.compile(r"report-\d{8}-\d{6}")


def read_report(name: str, uid: str = "") -> dict | None:
    if not _NAME.fullmatch(str(name or "")):
        return None
    try:
        d = json.loads((_reports_dir(uid) / f"{name}.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    return d if isinstance(d, dict) else None


def keep_report(snap: dict, uid: str = "", how: str = "asked") -> dict:
    """Write this snapshot down with what changed since the last one kept."""
    folder = _reports_dir(uid)
    folder.mkdir(parents=True, exist_ok=True)
    os.chmod(folder, 0o700)
    prev = None
    kept = list_reports(uid)
    if kept:
        prev = read_report(kept[0]["name"], uid)
    rep = _trim(snap)
    rep["how"] = how
    rep["changes"] = compare(rep, prev)
    name = "report-" + time.strftime("%Y%m%d-%H%M%S", time.localtime(snap["at"]))
    path = folder / f"{name}.json"
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(rep), encoding="utf-8")
    os.chmod(tmp, 0o600)
    os.replace(tmp, path)
    for old in sorted(folder.glob("report-*.json"), reverse=True)[KEEP_REPORTS:]:
        try:
            old.unlink()
        except OSError:
            pass
    st = load_state(uid)
    st["last_report"] = snap["at"]
    save_state(st, uid)
    rep["name"] = name
    return rep


def due(cfg: dict, uid: str = "", now: float | None = None) -> bool:
    """Is a scheduled report due: the chosen hour has passed today (and it is the chosen
    weekday, for weekly) and none was kept since."""
    s = settings(cfg)
    if s["report"] == "off":
        return False
    now = now or time.time()
    lt = time.localtime(now)
    if lt.tm_hour < s["hour"]:
        return False
    if s["report"] == "weekly" and lt.tm_wday != s["weekday"]:
        return False
    slot = time.mktime((lt.tm_year, lt.tm_mon, lt.tm_mday, s["hour"], 0, 0, 0, 0, -1))
    return float(load_state(uid).get("last_report") or 0) < slot


def to_tell(snap: dict, cfg: dict, uid: str = "") -> list[dict]:
    """Findings worth interrupting somebody for, each told once: new, not acknowledged, and
    at least as serious as the person asked to hear about."""
    floor = settings(cfg)["notify"]
    if floor == "off":
        return []
    st = load_state(uid)
    told = st["told"]
    out = []
    live_ids = set()
    for f in snap["findings"]:
        live_ids.add(f["id"])
        if f.get("ack") or f["level"] == "info" or _RANK[f["level"]] > _RANK[floor]:
            continue
        if f["id"] in told:
            continue
        told[f["id"]] = snap["at"]
        out.append(f)
    # a finding that went away and comes back is news again
    for fid in [k for k in told if k not in live_ids]:
        told.pop(fid, None)
    save_state(st, uid)
    return out


# ---------------------------------------------------------------- words

_MARK = {"ok": "✓", "note": "·", "warn": "!", "bad": "✗", "off": "–", "unknown": "?"}


def report_md(rep: dict, machine_name: str = "") -> str:
    """A report as Markdown: for a file, a ticket or a mail. Words and tables only."""
    when = time.strftime("%d %b %Y, %H:%M", time.localtime(rep.get("at") or time.time()))
    L = [f"# Oversight report{(' for ' + machine_name) if machine_name else ''}", "", f"{when}. {rep.get('line', '')}", ""]
    c = rep.get("counts") or {}
    L += ["| Critical | High | Medium | Low |", "|---|---|---|---|",
          f"| {c.get('critical', 0)} | {c.get('high', 0)} | {c.get('medium', 0)} | {c.get('low', 0)} |", ""]
    ch = rep.get("changes") or {}
    if ch and not ch.get("first"):
        L += ["## Since the last report", ""]
        any_ = False
        for title, key, fmt in (("New findings", "new_findings", lambda f: f"**{f['level']}** {f['title']}"),
                                ("Resolved", "resolved", lambda f: f["title"]),
                                ("New here", "new_principals", lambda r: f"{r['what']} {r['name']}"),
                                ("Gone", "gone_principals", lambda r: f"{r['what']} {r['name']}")):
            rows = ch.get(key) or []
            if rows:
                any_ = True
                L += [f"**{title}**", ""] + [f"- {fmt(x)}" for x in rows] + [""]
        for s in ch.get("systems") or []:
            any_ = True
            L.append(f"- {s['name']}: {s['was']} → {s['now']}. {s['line']}")
        if not any_:
            L.append("Nothing changed.")
        L.append("")
    L += ["## Findings", ""]
    fs = rep.get("findings") or []
    if not fs:
        L += ["None.", ""]
    for f in fs:
        who = f" ({f['owner_name']})" if f.get("owner_name") else ""
        L.append(f"- **{f['level']}**{' (acknowledged)' if f.get('ack') else ''}: {f['title']}{who}. {f['words']}")
    L += ["", "## What is working", "", "| | System | State |", "|---|---|---|"]
    for s in rep.get("systems") or []:
        L.append(f"| {_MARK.get(s['state'], '?')} | {s['name']} | {str(s['line']).replace('|', '/')} |")
    L += ["", "## Who can reach what", "", "| Who | What | Reach | Used in 7 days | Refused |", "|---|---|---|---|---|"]
    for r in rep.get("principals") or []:
        who = r["name"] + (f" ({r['owner_name']})" if r.get("owner_name") else "") + (" [held]" if r.get("held") else "")
        reach = ", ".join(r.get("reach") or []) or "-"
        if r.get("wide"):
            reach += f" ({r['wide']} for anything)"
        L.append(f"| {who.replace('|', '/')} | {r['what']} | {reach} | {r.get('n7', 0)} | {r.get('denied7', 0)} |")
    ex = rep.get("exposures") or []
    if ex:
        L += ["", "## Works with nobody there", ""] + [f"- {e['kind']}: {e['name']}. {e['words']}" for e in ex]
    L += exposure_lines(rep.get("exposure") or {}, md=True)
    a = (rep.get("activity") or {}).get("week") or {}
    if a:
        L += ["", "## The gate, last 7 days", "",
              f"{a.get('allowed', 0):,} allowed, {a.get('asked', 0):,} asked of a person, {a.get('denied', 0):,} refused, "
              f"{a.get('changes', 0):,} permission changes."]
    return "\n".join(L) + "\n"


def exposure_lines(ex: dict, md: bool = False) -> list[str]:
    """Ports, the firewall and folder reach, for a terminal (`md=False`) or a report."""
    from . import exposure as exmod
    L: list[str] = []
    h, b, ind = ("## ", "- ", "") if md else ("  ", "    ", "      ")
    ports = ex.get("ports")
    if ports is not None:
        L += ["", f"{h}What the network sees", ""] if md else [f"{h}What the network sees"]
        if not ports.get("known"):
            L.append(b + str(ports.get("why") or "Not known."))
        for p_ in ports.get("ports") or []:
            L.append(b + exmod.port_words(p_))
    fw = ex.get("firewall")
    if fw:
        L.append(b + "Firewall: " + str(fw.get("words") or fw.get("state")))
        for c in ex.get("commands") or []:
            L.append(ind + ("  " if md else "") + c)
    r = ex.get("reach")
    if r:
        L += ["", f"{h}What agents reach on this disk", ""] if md else [f"{h}What agents reach on this disk"]
        for a in r.get("allowed") or []:
            L.append(b + f"{'read and write' if a['mode'] == 'rw' else 'read only'}: {a['path']} ({a['why']})")
        L.append(b + "File tools: " + str(r.get("files") or ""))
        L.append(b + "Commands: " + str(r.get("shell") or ""))
        L.append(b + "Never shown to a command: " + ", ".join(x["path"] for x in r.get("hidden") or []))
        if not r.get("strict"):
            L.append(ind + ("  " if md else "") + "Strict: bento oversight strict on")
    return L


def text(snap: dict, section: str = "") -> str:
    """The same answer for a terminal."""
    L: list[str] = []
    if section in ("", "status"):
        L += [snap["line"], ""]
        group = ""
        for s in snap["systems"]:
            if s["group"] != group:
                group = s["group"]
                L.append(f"  {group}")
            # a terminal gets the first sentence; the app and a report have the rest
            first = re.split(r"(?<=[.!?])\s", str(s["line"]), maxsplit=1)[0]
            L.append(f"    {_MARK.get(s['state'], '?')} {s['name']:<18} {first}")
        L.append("")
    if section in ("", "findings"):
        fs = snap["findings"]
        L.append(f"  Findings ({sum(1 for f in fs if not f.get('ack') and f['level'] != 'info')} open)")
        if not fs:
            L.append("    none")
        for f in fs:
            who = f" [{f['owner_name']}]" if f.get("owner_name") else ""
            L.append(f"    {f['level']:<8} {f['title']}{who}{'  (acknowledged)' if f.get('ack') else ''}")
            L += textwrap.wrap(str(f["words"]), 84, initial_indent=" " * 13, subsequent_indent=" " * 13)
            L.append(f"             id: {f['id']}")
        L.append("")
    if section in ("", "access"):
        L.append("  Who can reach what")
        for r in snap["principals"]:
            who = f" [{r['owner_name']}]" if r.get("owner_name") else ""
            held = "  HELD" if r.get("held") else ""
            L.append(f"    {r['what']:<18} {r['name']}{who}{held}")
            L += textwrap.wrap(str(r["words"]), 90, initial_indent=" " * 6, subsequent_indent=" " * 6)
            bits = []
            if r["reach"]:
                bits.append("rules: " + ", ".join(f"{x['family']} {x['allow']}✓{(' ' + str(x['deny']) + '✗') if x['deny'] else ''}"
                                                  for x in r["reach"]))
            if r["in_missions"]:
                bits.append(f"{r['in_missions']} inside missions")
            if r["kind"] not in ("chat", "hook", "account"):
                bits.append(f"7 days: {r['n7']} steps, {r['denied7']} refused, last {_ago(r['last'], snap['at'])}")
            if r["holdable"]:
                bits.append(f"hold: bento oversight hold {r['kind']} {r['id']}")
            for b in bits:
                L.append(f"      {b}")
        if snap["exposures"]:
            L += ["", "  Works with nobody there"]
            for e in snap["exposures"]:
                L.append(f"    {e['kind']:<8} {e['name']}: {e['words']}")
        L.append("")
    if section in ("", "exposure"):
        L += exposure_lines(snap.get("exposure") or {}) + [""]
    return "\n".join(L).rstrip() + "\n"


def export_lines(store, days: float = 7, now: float | None = None):
    """Ledger rows and security alerts as JSON lines, oldest first, for a log collector.
    The ledger never holds a secret (trace.mask is not needed here: reasons and resources
    are what the gate decided on, and tool arguments aren't kept in it)."""
    from . import secevents
    now = now or time.time()
    since = now - max(0.01, float(days)) * DAY
    rows = store.db.execute(
        "SELECT ts, uid, principal_kind, principal_id, surface, action, resource, effect, rule, risk, "
        "reason, outcome, run_id, conversation_id, seq FROM audit WHERE ts>=? ORDER BY ts", (since,)).fetchall()
    for r in rows:
        d = dict(r)
        d["type"] = "decision"
        yield json.dumps(d, default=str)
    for ev in reversed(secevents.recent(2000)):
        if float(ev.get("at") or 0) >= since:
            yield json.dumps({"type": "security", "ts": ev.get("at"), "kind": ev.get("kind"),
                              "words": ev.get("words"), "source": ev.get("source"), "alert": bool(ev.get("alert")),
                              "detail": ev.get("detail")})
