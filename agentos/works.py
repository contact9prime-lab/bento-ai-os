"""What is being worked on now, and the plan of it: the big picture while something is made.

Asked for as "when it builds something it shows as a blueprint in the big picture, that needs to
drastically improve", after a measured website build that ran for fifteen minutes behind one word
("working"). A blueprint of a finished thing is the Stage's; this is the thing BEING made: its
parts, which are done, which one is being made this minute and by whom, what it looks like so
far, and how long it has taken.

Fed by the events every screen already gets (`observe`, beside playground's and phonelive's), so
it can't say something is happening that isn't. A work is a chat turn, an App Studio build or a
mission's run. Its parts come from one of two places, both the worker's own: the `work_plan` tool
(`set_plan`), or the to-do list an agent CLI keeps for itself (`TodoWrite`). A part is never
marked done by a guess: a work that ends with parts still open says so.

Kept in memory while it runs. A finished one is written to `<home>/works.json` (the last KEEP), so
Home can say what was done while the person was away, across a restart.

No HTTP, no asyncio. GUI and SUI: Home's Working now and the Work window (28-workboard.js).
TUI: `bento home`.
"""
from __future__ import annotations

import contextlib
import json
import os
import re
import threading
import time
from pathlib import Path

from . import phonelive

KEEP = 30                       # finished works kept
FRESH_S = 48 * 3600             # how long one is news on Home
MAX_PARTS = 14
LONG_S = 60                     # a turn that made nothing is only news when it took this long
# App Studio's own turns, in order, as a person would say them (server._run_build)
STAGES = (("planning", "Plan"), ("building", "Build"), ("reviewing", "Check"), ("fixing", "Polish"))
STATES = ("todo", "doing", "done", "stuck")
_TODO = {"pending": "todo", "in_progress": "doing", "completed": "done"}
_LOCK = threading.RLock()
_LIVE: dict[tuple[str, str], "Work"] = {}
SERVING = [False]               # this process is the server: a live row nobody is working on was cut off


def _plain(v, n: int) -> str:
    from .teamlink import plain
    return " ".join(plain(str(v or "")).split())[:n]


class Work:
    def __init__(self, uid: str, wid: str, kind: str, title: str = ""):
        self.uid, self.id, self.kind, self.title = uid, wid, kind, title
        self.started = time.time()
        self.tap = phonelive.listen(wid) if kind == "chat" else phonelive.Tap(wid)
        self.plan: dict = {}
        self.app_id = self.cid = ""
        self.made = None
        self.stage = -1                  # a build's: which of STAGES it is in

    def row(self) -> dict:
        parts = self.plan.get("parts") or []
        now = next((p["name"] for p in parts if p["state"] == "doing"), "")
        step = next((ln.strip(" •↳▦▶") for ln in reversed(self.tap.lines) if ln.strip()), "")
        return {"id": self.id, "kind": self.kind, "title": self.plan.get("title") or self.title,
                "started": self.started, "now": now or self.tap.now or plain_step(step), "step": plain_step(step),
                "lines": [x for x in map(plain_step, self.tap.lines[-12:]) if x], "parts": parts,
                "done": sum(p["state"] == "done" for p in parts), "total": len(parts),
                "app_id": self.app_id, "live": True, "stage": self.stage,
                "stages": [w for _, w in STAGES] if self.kind == "build" else []}


#: A step in the words of somebody watching. The first thing a new person saw Bento do was "app_list".
STEP_WORDS = {"Read": "Reading", "read_file": "Reading", "Grep": "Looking through files", "Glob": "Looking through files", "list_dir": "Looking through files",
              "search_files": "Looking through files", "Write": "Writing", "write_file": "Writing", "Edit": "Changing", "edit_file": "Changing",
              "WebSearch": "Searching the web for", "web_search": "Searching the web for", "WebFetch": "Opening", "fetch_url": "Opening",
              "registry_search": "Looking for one already made", "app_list": "Looking at your apps", "create_app": "Making the app", "find_tools": "Looking for the right tool",
              "find_services": "Looking for services you could use", "Bash": "Running a command", "run_command": "Running a command", "run_python": "Working it out with code",
              "make_document": "Making a document", "make_deck": "Making slides", "make_sheet": "Making a spreadsheet", "make_page": "Drawing a page",
              "past_chats": "Looking at your earlier chats", "tidy_folder": "Looking through a folder"}
#: …whose detail says something to a person: a file's name, what was searched for, an address
STEP_DETAIL = ("Reading", "Writing", "Changing", "Searching the web for", "Opening")
_STEP = re.compile(r"^\s*([•✗])\s+(?:@[\w-]+ )?(\w+)(?: · (.*?))?( didn't go through)?$")


def plain_step(line: str) -> str:
    """"• registry_search · app" → "Looking for one already made". A line that is words already is left alone."""
    m = _STEP.match(line if line[:1] in "•✗" else "• " + line)
    if not m:
        return line
    mark, name, detail, failed = m.groups()
    if name in ("work_plan", "TodoWrite"):
        return ""                            # the plan is on screen itself
    if name not in STEP_WORDS and "_" not in name:
        return line
    if name in STEP_WORDS:
        say = STEP_WORDS[name]
    else:
        from . import approvalcard
        say = approvalcard.GOALS.get(name) or name.replace("_", " ").capitalize()
    if "APP_BRIEF" in (detail or ""):
        return "Reading how apps are made here"
    if detail and detail.endswith("app.html") and say in ("Writing", "Changing", "Reading"):
        return say + " the app"
    if detail and say in STEP_DETAIL:
        say += " " + detail
    elif say in STEP_DETAIL:
        say = {"Reading": "Reading a file", "Writing": "Writing a file", "Changing": "Changing a file", "Opening": "Opening a page"}.get(say, "Searching the web")
    return say + (": that didn't work, so it goes on without it" if failed or mark == "✗" else "")


# ---------------------------------------------------------------------------
# The plan: a closed set, read field by field
# ---------------------------------------------------------------------------

def clean_plan(raw: dict | None) -> tuple[dict, list[str]]:
    """({title, parts}, what was left out). Each part: name, does, state, who, file."""
    raw, dropped, parts, seen = raw if isinstance(raw, dict) else {}, [], [], set()
    for p in raw.get("parts") or []:
        if isinstance(p, str):
            p = {"name": p}
        name = _plain((p or {}).get("name"), 60) if isinstance(p, dict) else ""
        if not name:
            dropped.append("a part with no name")
            continue
        if name.lower() in seen:
            continue
        if len(parts) >= MAX_PARTS:
            dropped.append(f"{name} (a plan holds {MAX_PARTS} parts)")
            continue
        seen.add(name.lower())
        st = str(p.get("state") or "todo").strip().lower()
        st = {"in_progress": "doing", "working": "doing", "now": "doing", "completed": "done", "finished": "done",
              "blocked": "stuck", "waiting": "stuck", "pending": "todo"}.get(st, st)
        parts.append({"name": name, "does": _plain(p.get("does"), 160), "state": st if st in STATES else "todo",
                      "who": _plain(p.get("who"), 40), "file": _plain(p.get("file"), 160)})
    return {"title": _plain(raw.get("title"), 80), "parts": parts}, dropped


def _merge(old: dict, new: dict) -> dict:
    """The new list wins; a part it names keeps what it doesn't say again, and one it leaves out
    stays when only some parts were sent (an update of one part isn't a new plan)."""
    had = {p["name"].lower(): p for p in old.get("parts") or []}
    out = []
    for p in new["parts"]:
        was = had.get(p["name"].lower()) or {}
        out.append({**p, **{k: p[k] or was.get(k, "") for k in ("does", "who", "file")}})
    names = {p["name"].lower() for p in out}
    if had and names <= set(had) and len(names) < len(had):
        by = {p["name"].lower(): p for p in out}
        out = [by.get(k, p) for k, p in had.items()]
    return {"title": new["title"] or old.get("title", ""), "parts": out}


def set_plan(uid: str, wid: str, raw: dict) -> dict:
    """What `work_plan` does. {ok, said, plan} — the words go back to the worker."""
    plan, dropped = clean_plan(raw)
    with _LOCK:
        b = _LIVE.get((uid, "build"))
        w = _LIVE.get((uid, wid)) or (b if b and b.cid == wid else None)
        if not w:
            return {"ok": False, "said": "There's no work running here to put a plan on."}
        if not plan["parts"]:
            return {"ok": False, "said": "A plan needs parts: the pieces of the thing you're making, each with a name."}
        w.plan = {**_merge({} if not w.plan.get("told") else w.plan, plan), "told": True}
        p, ev = w.plan, _ev(w)
        _keep(uid, {**w.row(), "cid": w.cid})
    done, total = sum(x["state"] == "done" for x in p["parts"]), len(p["parts"])
    return {"ok": True, "plan": p, "event": ev, "said": f"The person sees the plan: {done} of {total} parts done."
            + (" Left out: " + ", ".join(dropped) + "." if dropped else "")
            + ("" if done == total else " Call this again when a part starts or is done.")}


# ---------------------------------------------------------------------------
# The seam
# ---------------------------------------------------------------------------

def observe(event: dict, uid: str = "") -> dict | None:
    """Every event a screen gets. Returns {"type": "work", …} when the picture changed enough for
    the page to be told: a start, an end, a new plan."""
    if not isinstance(event, dict):
        return None
    t = event.get("type") or ""
    if t == "work":
        return None
    cid = str(event.get("conversation_id") or "")
    if t == "turn_start" and cid:
        return _start(uid, cid, "chat")
    if t == "build_start":
        return _start(uid, "build", "build", cid)
    if t in ("build_done", "build_error"):
        return _end(uid, "build", ok=t == "build_done", app_id=str(event.get("app_id") or ""),
                    title=str(event.get("name") or ""), why=str(event.get("message") or ""))
    if t == "made" and cid and (uid, cid) in _LIVE:
        _LIVE[(uid, cid)].made = event.get("items")      # what the turn made comes just before its end
        return None
    if t == "turn_end" and cid:
        return _end(uid, cid, made=getattr(_LIVE.get((uid, cid)), "made", None))
    w = _LIVE.get((uid, "build")) if t.startswith("build_") else _LIVE.get((uid, cid))
    if not w:
        return None
    if t == "error":
        w.plan["why"] = _plain(event.get("message"), 200)
        return None
    if t.startswith("build_"):
        _build_line(w, event)
        at = next((i for i, (k, _) in enumerate(STAGES) if t == "build_status" and event.get("message") == k), -1)
        if at > w.stage:
            w.stage = at
            _keep(uid, {**w.row(), "cid": w.cid})
            return _ev(w)
        if t == "build_first":           # the first version is saved: it can be opened while the rest goes on
            w.app_id, w.title = str(event.get("app_id") or ""), str(event.get("name") or w.title)
            return _ev(w)
    name = event.get("name") or ""
    if t in ("tool_start", "build_tool") and name == "TodoWrite":
        todos = [{"name": x.get("content"), "state": _TODO.get(str(x.get("status")), "todo")}
                 for x in (event.get("args") or {}).get("todos") or [] if isinstance(x, dict)]
        plan, _ = clean_plan({"parts": todos})
        # its own parts win: a CLI's to-do list is the worker's notes, work_plan is the picture
        if len(plan["parts"]) >= 2 and not w.plan.get("told"):
            w.plan = {**w.plan, **{"parts": plan["parts"]}}
            return _ev(w)
    return None


def _build_line(w: Work, ev: dict) -> None:
    t = ev.get("type")
    if t == "build_tool":
        if ev.get("name") in ("work_plan", "TodoWrite"):
            return                       # that is the plan being told, and the plan is on screen
        w.tap.add(f"• {ev.get('name') or 'a step'}" + (f" · {_plain(ev.get('detail'), 60)}" if ev.get("detail") else ""))
        w.tap.now = ""
    elif t == "build_status":
        # the heartbeat says a tool's name; what a person reads is the last thing done
        said = _plain(ev.get("message") or ev.get("text"), 110)
        w.tap.now = "" if " · step " in said else said
    elif t == "build_text":
        w.tap.now = "Writing it"
    elif t == "build_thinking":
        w.tap.now = "Thinking it through"


def _ev(w: Work, **kw) -> dict:
    return {"type": "work", "id": w.id, **w.row(), **kw}


def _start(uid: str, wid: str, kind: str, cid: str = "") -> dict | None:
    with _LOCK:
        if (uid, wid) in _LIVE:
            return None
        w = _LIVE[(uid, wid)] = Work(uid, wid, kind)
        w.cid = cid or wid
        was = next((r for r in _rows(uid) if r.get("id") == wid and r.get("live") and kind == "chat"), None)
        if was and was.get("parts"):          # the same turn carrying on after a restart (turnresume.py)
            w.plan = {"title": was.get("title", ""), "parts": was["parts"], "told": True}
            w.started = was.get("started") or w.started
    return _ev(w, phase="start")


def _end(uid: str, wid: str, ok: bool = True, made=None, app_id: str = "", title: str = "", why: str = "") -> dict | None:
    with _LOCK:
        w = _LIVE.pop((uid, wid), None)
    if not w:
        return None
    if w.kind == "chat":
        phonelive.close(w.tap)
    why = why or w.plan.get("why", "")
    made = [m for m in made or [] if isinstance(m, dict)][:6]
    apps = [m.get("id") for m in made if m.get("kind") == "app" and m.get("id")]
    if app_id or len(apps) == 1:
        w.app_id = app_id or str(apps[0])
    if title:
        w.title = title
    if w.kind == "build" and ok and w.stage >= 2:
        # Check reads the app against every part of its spec, and Polish fixes what it found, so a
        # part still open here is one the worker forgot to tick. Not true of a chat's own work.
        for p in w.plan.get("parts") or []:
            if p["state"] in ("todo", "doing"):
                p["state"] = "done"
    row = {**w.row(), "live": False, "ended": time.time(), "ok": bool(ok and not why), "why": _plain(why, 200),
           "made": made, "cid": w.cid, "seconds": round(time.time() - w.started)}
    row["lines"] = row["lines"][-4:]
    # worth telling somebody about later: it made something, had a plan, or took a while
    if made or w.kind == "build" or row["total"] or row["seconds"] >= LONG_S:
        _keep(uid, row)
    else:
        _drop_live(uid, wid)
    return {"type": "work", "phase": "end", **row}


# ---------------------------------------------------------------------------
# What is kept
# ---------------------------------------------------------------------------

def _path(uid: str) -> Path:
    from . import users
    return Path(users.home_for(uid)) / "works.json"


def _rows(uid: str) -> list[dict]:
    try:
        rows = json.loads(_path(uid).read_text())
        return [r for r in rows if isinstance(r, dict)]
    except Exception:                                                # noqa: BLE001
        return []


def finished(uid: str) -> list[dict]:
    """The kept ones that ended. One still marked live with nobody working on it was cut off."""
    out = []
    for r in _rows(uid):
        if r.get("live"):
            if not SERVING[0] or (uid, r.get("id")) in _LIVE:
                continue
            r = {**r, "live": False, "ok": False, "ended": r.get("at") or r.get("started") or 0, "made": [],
                 "why": "Bento stopped while it was being made. What was done is kept; ask it to carry on."}
        out.append(r)
    return out


def _write(uid: str, rows: list[dict]) -> None:
    p = _path(uid)
    with contextlib.suppress(OSError):
        tmp = p.with_suffix(".tmp")
        fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
        with os.fdopen(fd, "w") as f:
            json.dump(rows[-KEEP:], f)
        os.replace(tmp, p)


def _keep(uid: str, row: dict) -> None:
    with _LOCK:
        rows = [r for r in _rows(uid) if r.get("id") != row["id"] or (r.get("kind") == "build" and not r.get("live"))]
        _write(uid, rows + [{**row, "at": time.time()}])


def _drop_live(uid: str, wid: str) -> None:
    with _LOCK:
        rows = _rows(uid)
        if any(r.get("live") and r.get("id") == wid for r in rows):
            _write(uid, [r for r in rows if not (r.get("live") and r.get("id") == wid)])


def seen(uid: str, wid: str, ended: float = 0) -> bool:
    """The person opened it, or put it away: it stops being news."""
    with _LOCK:
        rows, hit = _rows(uid), False
        for r in rows:
            if r.get("id") == wid and (not ended or abs((r.get("ended") or r.get("at") or 0) - ended) < 1):
                r["seen"] = hit = True
        if hit:
            _write(uid, rows)
    return hit


def one(uid: str, wid: str) -> dict | None:
    with _LOCK:
        w = _LIVE.get((uid, wid))
    if w:
        return {**w.row(), "cid": w.cid}
    return next((r for r in reversed(finished(uid)) if r.get("id") == wid), None)


def named(store, row: dict) -> dict:
    """A work's own words for what it is: its plan's title, the app, or the chat's name."""
    app = next((m.get("name") for m in row.get("made") or [] if m.get("kind") == "app" and m.get("name")), "")
    if app and row.get("kind") == "chat" and not row.get("total"):
        row["title"] = app                   # what was made has a name of its own by now; the chat is named for the question
    if not row.get("title"):
        cid = row.get("cid") or (row["id"] if row["kind"] == "chat" else "")
        with contextlib.suppress(Exception):
            r = store.db.execute("SELECT title FROM conversations WHERE id=?", (cid,)).fetchone()
            t = re.sub(r"^(build: |✦ |◉ )", "", (r["title"] if r else "") or "")
            row["title"] = "A new app" if t == "new app" else t
    row["title"] = (row.get("title") or ("An app" if row["kind"] == "build" else "Your chat"))[:80]
    return row


def live(store, uid: str) -> list[dict]:
    with _LOCK:
        rows = [{**w.row(), "cid": w.cid} for (u, _), w in _LIVE.items() if u == uid]
    if not SERVING[0]:                   # a terminal: what the server last wrote down
        rows = [r for r in _rows(uid) if r.get("live") and time.time() - (r.get("at") or 0) < 3600]
    return [named(store, r) for r in sorted(rows, key=lambda r: r["started"])]


def news(store, uid: str, now: float | None = None) -> list[dict]:
    """Finished lately and not opened since, newest first."""
    t = now if now is not None else time.time()
    return [named(store, dict(r)) for r in reversed(finished(uid))
            if not r.get("seen") and t - (r.get("ended") or 0) < FRESH_S]
