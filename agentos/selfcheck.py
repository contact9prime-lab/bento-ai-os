"""Bento checks itself once a night, and says what isn't working before the person finds it.

Asked for as "we should be able to make our tool flawless", and "the self evaluation may use
more tokens, but it is important to evaluate". Every broken thing in this project's history was
found by a person: a brain that stopped answering after an update, a CLI that could no longer
reach Bento's tools, a mission failing every morning with nobody told. This runs the checks a
person would, on the real install:

- plain ones, read from the machine (the database opens, the disk has room, each mission that
  is on finished its last runs, what Oversight calls broken);
- two that use the AI, which is the part worth its tokens: the brain answers at all, and the
  brain can still call one of Bento's tools through the gate (a real `recall`, a ledger row).

What it finds broken is filed in the Brief as "needs you" (key `selfcheck-<id>`), and marked
done by the next check that passes. It changes nothing else: it never restarts, reinstalls,
reconnects or edits a setting. Fixing is the person's, from the door on the item.

The AI checks are handed in by the server (`ask`, `use_tool`), so this module has no HTTP or
asyncio of its own beyond awaiting them, and `bento self check` runs the plain half with the
server down.
"""
from __future__ import annotations

import datetime as dt
import json
import re
import shutil
import time
from pathlib import Path

from . import gaps as _notes   # the small key/value table lives there

DEFAULTS = {"on": True, "at": "03:30", "model": True, "review": True}
STATES = ("ok", "warn", "bad", "skip")
KEEP = 60
MISSION = "Self-check"
COST_WORDS = ("Uses two short AI calls a night, and one longer one a week when something fell short. "
              "They are counted in Usage like any other.")
_HHMM = re.compile(r"^([01]?\d|2[0-3]):([0-5]\d)$")
BRAIN_ASK = ("You are being checked. Reply with the single word READY and nothing else.",
             "Are you there?")
NONCE = "bento-self-check"

_DDL = """
CREATE TABLE IF NOT EXISTS self_checks (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    at REAL, how TEXT, bad INTEGER, warn INTEGER, ok INTEGER, secs REAL, results TEXT
);
"""
_READY: set = set()


def ensure(store) -> None:
    key = (id(store.db), getattr(store, "path", ""))
    if key in _READY:
        return
    store.db.executescript(_DDL)
    store.db.commit()
    _READY.add(key)


def settings(cfg: dict) -> dict:
    c = {**DEFAULTS, **{k: v for k, v in ((cfg or {}).get("selfcheck") or {}).items() if k in DEFAULTS}}
    if not _HHMM.match(str(c["at"])):
        c["at"] = DEFAULTS["at"]
    for k in ("on", "model", "review"):
        c[k] = bool(c[k])
    return c


def set_settings(cfg: dict, patch: dict) -> dict:
    """The person's choice. A time that isn't a time is refused in a sentence."""
    cur = settings(cfg)
    for k in ("on", "model", "review"):
        if k in (patch or {}) and patch[k] is not None:
            cur[k] = bool(patch[k])
    if (patch or {}).get("at") is not None:
        at = str(patch["at"]).strip()
        m = _HHMM.match(at)
        if not m:
            raise ValueError("the time is hours and minutes, like 03:30")
        cur["at"] = f"{int(m.group(1)):02d}:{m.group(2)}"
    cfg["selfcheck"] = cur
    return cur


def _res(cid: str, name: str, state: str, line: str, place: str = "", secs: float = 0.0) -> dict:
    return {"id": cid, "name": name, "state": state if state in STATES else "skip",
            "line": " ".join(str(line or "").split())[:300], "place": place,
            "secs": round(float(secs or 0), 1)}


def plain_checks(cfg: dict, store, live: dict | None = None, uid: str = "", home=None) -> list[dict]:
    """Everything that can be checked without an AI call. Each on its own: one that can't be
    read is `skip` with the reason, never a pass."""
    out: list[dict] = []

    def add(fn):
        try:
            got = fn()
        except Exception as e:                                       # noqa: BLE001
            got = _res("err:" + fn.__name__, fn.__name__.strip("_"), "skip",
                       f"Couldn't be checked ({type(e).__name__}).")
        out.extend(got if isinstance(got, list) else [got])

    def database():
        row = store.db.execute("PRAGMA quick_check(1)").fetchone()
        ok = bool(row) and str(row[0]).lower() == "ok"
        return _res("db", "Database", "ok" if ok else "bad",
                    "Opens and reads cleanly." if ok else f"SQLite reports a problem: {row[0] if row else 'no answer'}",
                    "settings:system")

    def disk():
        where = Path(home) if home else Path(getattr(store, "path", ".") or ".").parent
        free = shutil.disk_usage(where).free / 2**30
        st = "bad" if free < 1 else "warn" if free < 5 else "ok"
        return _res("disk", "Disk space", st, f"{free:.1f} GB free where Bento keeps its data."
                    + (" Bento can stop saving when this runs out." if st != "ok" else ""), "settings:system")

    def missions():
        rows = []
        for f in store.list_flows():
            if not f.get("enabled"):
                continue
            runs = [r for r in store.fabric_runs_for(f["name"], limit=8)
                    if r.get("status") not in ("running", "parked", None, "")]
            last = runs[:3]
            if len(last) == 3 and all(r.get("status") != "ok" for r in last):
                why = " ".join(str(last[0].get("fault") or last[0].get("output") or "").split())[:140]
                rows.append(_res(f"mission:{f['name']}", f"Mission {f['name']}", "bad",
                                 "Its last three runs didn't finish." + (f" The last one said: {why}" if why else ""),
                                 "app:mission"))
        return rows or [_res("missions", "Missions", "ok", "Every mission that is on finished its last runs.",
                             "app:mission")]

    def systems():
        from . import oversight, users
        rows = []
        for r in oversight.systems(cfg, store, live, uid):
            st = r.get("state")
            if r.get("id") == "jail" and users.enabled() and not users.is_admin(uid):
                continue        # an admin's to mend (oversight.findings)
            if st == "bad" or (st == "warn" and r.get("group") in ("Services", "Data")):
                rows.append(_res("sys:" + str(r["id"]), r["name"], "bad" if st == "bad" else "warn",
                                 r.get("line") or "", r.get("door") or ""))
        return rows

    def accounts():
        from . import accounts as acc
        rows = []
        for aid, r in acc.readiness(cfg).items():
            c = cfg.get(aid) or {}
            if not r["ready"] and (c.get("last_test") or {}).get("ok"):
                rows.append(_res("account:" + aid, "Mail" if aid == "mail" else "Calendar", "warn",
                                 "It worked before and doesn't now: " + r["detail"], "settings:accounts"))
        return rows

    for fn in (database, disk, missions, systems, accounts):
        add(fn)
    return out


async def brain_check(ask) -> dict:
    """The brain answers at all. `ask(system, prompt)` returns (text, who, why)."""
    t0 = time.time()
    try:
        text, who, why = await ask(*BRAIN_ASK)
    except Exception as e:                                           # noqa: BLE001
        return _res("brain", "The AI answers", "bad", f"It raised {type(e).__name__}: {e}"[:260],
                    "settings:providers", time.time() - t0)
    secs = time.time() - t0
    if why or not (text or "").strip():
        return _res("brain", "The AI answers", "bad", why or "It answered with nothing.",
                    "settings:providers", secs)
    slow = secs > 45
    return _res("brain", "The AI answers", "warn" if slow else "ok",
                f"{who or 'It'} answered in {secs:.0f} s" + (", which is slow." if slow else "."),
                "settings:providers", secs)


async def tool_check(use_tool) -> dict:
    """The brain can still call one of Bento's tools through the gate. `use_tool()` returns
    {"called": bool, "said": str, "why": str}."""
    t0 = time.time()
    try:
        got = await use_tool()
    except Exception as e:                                           # noqa: BLE001
        return _res("tools", "The AI can use Bento's tools", "bad",
                    f"It raised {type(e).__name__}: {e}"[:260], "settings:providers", time.time() - t0)
    secs = time.time() - t0
    if got.get("called"):
        return _res("tools", "The AI can use Bento's tools", "ok",
                    f"It called a tool through the permission gate in {secs:.0f} s.", "settings:providers", secs)
    return _res("tools", "The AI can use Bento's tools", "bad",
                (got.get("why") or "It answered without calling the tool it was asked to call.")
                + (" It said: " + " ".join(str(got.get("said") or "").split())[:120] if got.get("said") else ""),
                "settings:providers", secs)


def words(results: list[dict], at: float | None = None) -> str:
    bad = [r for r in results if r["state"] == "bad"]
    warn = [r for r in results if r["state"] == "warn"]
    when = time.strftime("%d %b %H:%M", time.localtime(at)) + ". " if at else ""
    if not bad and not warn:
        return when + f"All {len([r for r in results if r['state'] == 'ok'])} checks passed."
    parts = []
    if bad:
        parts.append(f"{len(bad)} not working: " + ", ".join(r["name"] for r in bad[:4]))
    if warn:
        parts.append(f"{len(warn)} to look at: " + ", ".join(r["name"] for r in warn[:4]))
    return when + "; ".join(parts) + "."


def record(store, results: list[dict], how: str = "asked", now: float | None = None) -> dict:
    ensure(store)
    now = now if now is not None else time.time()
    n = {s: sum(1 for r in results if r["state"] == s) for s in STATES}
    store.db.execute("INSERT INTO self_checks (at, how, bad, warn, ok, secs, results) VALUES (?,?,?,?,?,?,?)",
                     (now, how, n["bad"], n["warn"], n["ok"], sum(r.get("secs") or 0 for r in results),
                      json.dumps(results)))
    store.db.execute("DELETE FROM self_checks WHERE id NOT IN "
                     "(SELECT id FROM self_checks ORDER BY id DESC LIMIT ?)", (KEEP,))
    store.db.commit()
    _notes.note_set(store, "check.day", dt.date.fromtimestamp(now).isoformat())
    return last(store)


def _row(r) -> dict:
    d = dict(r)
    try:
        d["results"] = json.loads(d.get("results") or "[]")
    except Exception:                                                # noqa: BLE001
        d["results"] = []
    d["words"] = words(d["results"], d.get("at"))
    return d


def last(store) -> dict | None:
    ensure(store)
    r = store.db.execute("SELECT * FROM self_checks ORDER BY id DESC LIMIT 1").fetchone()
    return _row(r) if r else None


def history(store, limit: int = 30) -> list[dict]:
    ensure(store)
    rows = store.db.execute("SELECT id, at, how, bad, warn, ok, secs FROM self_checks "
                            "ORDER BY id DESC LIMIT ?", (int(limit),)).fetchall()
    return [dict(r) for r in rows]


def due(cfg: dict, store, now: float | None = None) -> bool:
    """Once a day, at or after the chosen time. A machine that was off then checks when it is
    next on."""
    s = settings(cfg)
    if not s["on"]:
        return False
    now = now if now is not None else time.time()
    from . import nextup
    if not _notes.note_get(store, "check.day", "") and not nextup.settled(store, now):
        return False        # it spent money and raised an alarm within minutes of somebody's first sign-in
    lt = time.localtime(now)
    h, m = (int(x) for x in s["at"].split(":"))
    if (lt.tm_hour, lt.tm_min) < (h, m):
        return False
    return _notes.note_get(store, "check.day", "") != dt.date.fromtimestamp(now).isoformat()


def file_to_brief(store, results: list[dict]) -> dict:
    """Broken → a 'needs you' item, one per check, updated in place; passing again → done.
    A person's Done on one that is still broken stays done (the Brief's own rule)."""
    from . import brief
    bad = {r["id"]: r for r in results if r["state"] == "bad"}
    filed, cleared = [], []
    from . import nextup
    for cid, r in bad.items():
        # A sandbox this computer never had isn't somebody's first letter: each command asks them anyway, and
        # the installer, Settings and Oversight all say it. After a couple of days it is filed like the rest.
        if cid == "sys:jail" and not nextup.settled(store):
            continue
        got = brief.add(store, MISSION, "", "needs_you", f"Not working: {r['name']}",
                        body=r["line"], key="selfcheck-" + cid,
                        source={"place": r.get("place") or "", "check": cid})
        filed.append(got["id"])
    rows = store.db.execute("SELECT id, key FROM brief_items WHERE mission=? AND state IN ('open','later')",
                            (MISSION,)).fetchall()
    for row in rows:
        cid = str(row["key"] or "")[len("selfcheck-"):]
        if cid not in bad:
            store.brief_set(row["id"], state="done")
            cleared.append(row["id"])
    return {"filed": filed, "cleared": cleared}


def text(run: dict | None) -> str:
    """`bento self check` and the tab's list."""
    if not run:
        return "No self-check has run yet."
    mark = {"ok": "✓", "warn": "!", "bad": "✗", "skip": "?"}
    out = [run.get("words") or ""]
    for r in run.get("results") or []:
        out.append(f"  {mark.get(r['state'], '?')} {r['name']}: {r['line']}"
                   + (f"  [{r['place']}]" if r["state"] in ("bad", "warn") and r.get("place") else ""))
    return "\n".join(out)
