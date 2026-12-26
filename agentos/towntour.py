"""A tour of the office: who is where, and what each of them is doing right now.

Asked for as "people should be able to take the tour of what's happening". Every sentence is read
from the rows the department board reads (company.py: runs, approvals, schedules), so the tour
can't disagree with it, and nothing is made up: a room with nothing on says so. No AI writes it.

One list of stops for every face: the camera walks it in the Town (24ti-towntour.js), a voice may
read it, and `bento office tour` prints it. Reading it changes nothing.
"""
from __future__ import annotations

import time

from . import company as companymod
from . import office as officemod

MAX_NOW, MAX_TASK = 3, 110


def _short(text) -> str:
    s = officemod._plain(str(text or ""), 400)
    return s if len(s) <= MAX_TASK else s[:MAX_TASK].rsplit(" ", 1)[0].rstrip(" ,.;:") + "…"


def ago(ts, now: float) -> str:
    s = max(0, now - float(ts or now))
    for size, word in ((86400, "day"), (3600, "hour"), (60, "minute")):
        if s >= size:
            n = int(s // size)
            return f"{n} {word}{'' if n == 1 else 's'} ago"
    return "just now"


def _count(n: int, one: str, many: str) -> str:
    return f"{n} {one if n == 1 else many}"


def _work(rows: list[dict], now: float) -> tuple[list[str], int, int]:
    """(what to say, how many are running, how many wait for the person)."""
    run = [r for r in rows if r["status"] == "in_progress"]
    wait = [r for r in rows if r["status"] == "waiting"]
    say = [f"{r['who'] or 'Somebody'} is working on: {_short(r['task'])}" for r in run[:MAX_NOW]]
    if len(run) > MAX_NOW:
        say.append(f"And {len(run) - MAX_NOW} more running.")
    say += [f"Waiting for you: {_short(r['task'])}" for r in wait[:MAX_NOW]]
    if len(wait) > MAX_NOW:
        say.append(f"And {len(wait) - MAX_NOW} more waiting for you.")
    if not run and not wait:
        say.append("Nothing is running here right now.")
    ended = sorted((r for r in rows if r["status"] in ("done", "failed") and r.get("finished_at")),
                   key=lambda r: -float(r["finished_at"]))
    if ended and now - float(ended[0]["finished_at"]) < companymod.WEEK:
        r = ended[0]
        say.append(f"{'Last finished' if r['status'] == 'done' else 'The last one failed'}, "
                   f"{ago(r['finished_at'], now)}: {_short(r['task'])}")
    return say, len(run), len(wait)


def stops(cfg: dict, store, waiting: list | None = None, now: float | None = None) -> list[dict]:
    """[{room, kind, title, say: [...], people, running, waiting}], in the order they are walked:
    the whole town, the lead, the rooms with something on, the quiet ones."""
    now = time.time() if now is None else now
    v = officemod.view(cfg, store)
    lead = officemod._plain((cfg or {}).get("agent_name") or "Aria")
    tasks = companymod._task_rows(cfg, store, waiting, now)
    cards = {s["name"]: s for s in companymod.stats(cfg, store, waiting, now)}
    out = []
    for r in v["rooms"]:
        if r["kind"] not in ("dept", "floor"):
            continue
        people = list(r["members"])
        if r["kind"] == "dept":
            rows = [t for t in tasks if t["department"] == r["name"]]
        else:                       # nobody's department: work handed straight to one of these people
            mine, stale = {m.lower() for m in people}, companymod._stale_s()
            rows = []
            for f in store.fabric_runs(limit=400):
                st = {"running": "in_progress", "parked": "waiting", "ok": "done", "error": "failed",
                      "timeout": "failed"}.get(f.get("status") or "")
                if f.get("kind") != "delegate" or (f.get("ref") or "").lower() not in mine or not st \
                        or (st == "in_progress" and now - float(f.get("started_at") or now) > stale):
                    continue
                if st == "in_progress" and any(str(w.get("run_id") or "") == f["id"] for w in waiting or []):
                    st = "waiting"
                rows.append({"who": f["ref"], "task": f.get("input"), "status": st, "finished_at": f.get("finished_at")})
        say, running, held = _work(rows, now)
        if not people:
            say = ["Nobody sits here yet."] + (say if running or held else [])
        elif r["kind"] == "dept" and (r.get("lead") or r.get("about")):
            say.insert(0, " ".join(x for x in (f"{r['lead']} leads {_count(len(people), 'person', 'people')} here."
                                               if r.get("lead") else "", _short(r.get("about"))) if x))
        c = cards.get(r["name"]) or {}
        if c.get("next_at") and float(c["next_at"]) > now:
            say.append("Its next scheduled work is " + time.strftime("%A at %H:%M", time.localtime(float(c["next_at"]))) + ".")
        out.append({"room": r["name"], "kind": r["kind"], "title": r["name"], "say": say, "people": people,
                    "running": running, "waiting": held})
    out.sort(key=lambda s: (not (s["waiting"] or s["running"]), not s["people"]))     # stable: the office's own order inside
    run, held = sum(s["running"] for s in out), sum(s["waiting"] for s in out)
    asks = len(waiting or [])
    n = len({p for s in out for p in s["people"]})
    head = [f"{_count(n, 'agent works', 'agents work')} here with {lead}." if n else f"Only {lead} works here so far.",
            f"{_count(run, 'task is', 'tasks are')} running." if run else "No task is running right now."]
    mine = [f"{lead} is your own agent. It answers you and hands work out."]
    mine.append(f"{_count(max(asks, held), 'thing waits', 'things wait')} for your answer."
                if asks or held else "Nothing waits for your answer.")
    first = next((r for r in v["rooms"] if r["kind"] == "lead"), {"name": lead})
    return [{"room": "", "kind": "town", "title": v["office"]["name"], "say": head, "people": [], "running": run,
             "waiting": held},
            {"room": first["name"], "kind": "lead", "title": first["name"], "say": mine, "people": ["@agent"],
             "running": 0, "waiting": asks}, *out]


def text(rows: list[dict]) -> str:
    return "\n\n".join("\n".join([("  ▶ " if s["running"] else "  ! " if s["waiting"] and s["kind"] != "town" else "  ") + s["title"],
                                  *("    " + x for x in s["say"])]) for s in rows)
