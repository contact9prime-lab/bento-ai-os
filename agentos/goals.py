"""Goals: what the person is trying to reach, by when, and what happens next.

Asked for after a walk with one goal ("run a half marathon on 14 March"). Bento made an excellent
plan and kept it in five places: a chat, two files, a schedule, a memory and a Stage story. On the
morning of the first run the phone and the Brief both said nothing was waiting. It knew, and it
didn't say so, because nothing here WAS the goal. "Goals must be updated from time to time, there
can be goals added to it, and they must be tied to the lead agent, which decides the company and
the agents automatically."

A goal is where you are, where you want to be, by when, and the steps between. Each step is one of
four kinds, and one of two people does it:

- `step`        something to do, on a day;
- `checkpoint`  a yes or no question about how it's going, on a day ("11 km comfortably?");
- `question`    something Bento needs to know, open until it's answered;
- `work`        Bento's own part: done by the lead, a department or a specialist, on its day.

Seven rules:

- **The Brief is how a step reaches the person** (`file_due`). On its day a step is a Brief item
  (`source.type` "goal"), so it is on the Brief, the phone's Home, Telegram and WhatsApp and in
  `bento brief`, with the buttons those already have. Done there is done here (`brief_acted`), and
  done here closes the item. There is no second list of what is due.
- **The lead chooses the company and the people** (`company_for`, `owner_for`). A goal belongs to
  the company whose words fit it best, or to none; each of Bento's steps goes to the department or
  specialist dispatch.py ranks first in that company, or to the lead when nobody clearly fits. The
  lead can name them when it writes the plan. Nothing here grants anything: the work is an
  ordinary department task, specialist run or chat turn, and every step of it passes the gate.
- **It is looked after without being asked** (`due_reviews`): once a week by default, and sooner
  when two steps have slipped, a checkpoint was missed, a question was answered or the plan has
  run out. The lead reads where it stands and changes the steps ahead. What changed is a log line
  the person can read. A review never moves the finish line: the title, the target and the date
  are the person's.
- **How it is going is arithmetic** (`standing`), never a model's opinion: steps due and done,
  checkpoints, the date.
- **No guilt.** A step not done is moved or dropped, never counted at somebody. There are no
  streaks and no "you missed 3 days".
- **A plan is read field by field** (`clean_plan`): a closed set of kinds, dates that are dates,
  capped lists, and what is dropped is named.
- **Everything is the account's own rows** (`goals`, `goal_steps`, `goal_log` in its database), so
  they are encrypted, backed up and copied to a standby like the rest.

Free of HTTP and asyncio, like brief.py: `bento goals` reads and changes the same rows with the
server down. The model calls (a draft, a review, Bento's own work) are the server's.
"""

from __future__ import annotations

import contextlib
import datetime as dt
import json
import re
import secrets
import time

KINDS = ("step", "checkpoint", "question", "work")
STATES = ("active", "paused", "reached", "dropped")
STEP_STATES = ("todo", "doing", "done", "skipped", "missed")
CHECKS = ("weekly", "daily", "off")
LEAD = "lead"
MAX_GOALS = 40
MAX_STEPS = 80
SHOW_DUE = 3                 # of one goal, how many due steps reach the Brief at once
SLIP_DAYS = 2                # a step this many days past is one that slipped
SLIPS = 2                    # and this many of them ask for a look at the plan
REVIEW_GAP_S = 20 * 3600     # never two unasked looks closer than this
LOG_KEEP = 200
DAYS = ("Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun")

_DDL = """
CREATE TABLE IF NOT EXISTS goals (
    id TEXT PRIMARY KEY, title TEXT, why TEXT DEFAULT '', start TEXT DEFAULT '', target TEXT DEFAULT '',
    due TEXT DEFAULT '', state TEXT DEFAULT 'active', unit TEXT DEFAULT '', from_n REAL, to_n REAL, now_n REAL,
    company TEXT DEFAULT '', space_id TEXT DEFAULT '', conversation_id TEXT DEFAULT '',
    look TEXT DEFAULT 'weekly', look_day INTEGER DEFAULT 6, look_at TEXT DEFAULT '18:00',
    looked_at REAL DEFAULT 0, look_why TEXT DEFAULT '', created_at REAL, updated_at REAL, ended_at REAL DEFAULT 0
);
CREATE TABLE IF NOT EXISTS goal_steps (
    id TEXT PRIMARY KEY, goal_id TEXT, pos INTEGER, kind TEXT, title TEXT, detail TEXT DEFAULT '',
    due TEXT DEFAULT '', state TEXT DEFAULT 'todo', owner TEXT DEFAULT '', options TEXT DEFAULT '[]',
    note TEXT DEFAULT '', result TEXT DEFAULT '', agreed INTEGER DEFAULT 0, moved INTEGER DEFAULT 0, created_at REAL, done_at REAL DEFAULT 0
);
CREATE INDEX IF NOT EXISTS goal_steps_goal ON goal_steps(goal_id, pos);
CREATE TABLE IF NOT EXISTS goal_log (
    id INTEGER PRIMARY KEY AUTOINCREMENT, goal_id TEXT, at REAL, who TEXT, kind TEXT, text TEXT
);
CREATE INDEX IF NOT EXISTS goal_log_goal ON goal_log(goal_id, at);
"""
_READY: set = set()


class GoalError(ValueError):
    """Said to the person or the model as it is."""


def ensure(store) -> None:
    key = (id(store.db), getattr(store, "path", ""))
    if key in _READY:
        return
    store.db.executescript(_DDL)
    have = {r["name"] for r in store.db.execute("PRAGMA table_info(goal_steps)").fetchall()}
    # what a step waits for (goalorder.py), and when Bento began it
    for col, kind in (("needs", "TEXT DEFAULT '[]'"), ("only_on", "TEXT DEFAULT ''"), ("judged", "INTEGER DEFAULT 0"), ("go", "INTEGER DEFAULT 0"),
                      ("early", "INTEGER DEFAULT 0"), ("began_at", "REAL DEFAULT 0")):
        if col not in have:
            store.db.execute(f"ALTER TABLE goal_steps ADD COLUMN {col} {kind}")
    if "mission_no" not in {r["name"] for r in store.db.execute("PRAGMA table_info(goals)").fetchall()}:
        store.db.execute("ALTER TABLE goals ADD COLUMN mission_no REAL DEFAULT 0")      # when they last said not now (goalwork.ask_brief)
    store.db.commit()
    _READY.add(key)


# ---------------------------------------------------------------------------
# Reading
# ---------------------------------------------------------------------------

def _plain(text, n: int) -> str:
    t = "".join(ch for ch in str(text or "") if ch >= " " or ch in "\n\t")
    t = " ".join(t.split())
    return t if len(t) <= n else t[:n - 1].rsplit(" ", 1)[0].rstrip(",;:") + "…"


def _para(text, n: int) -> str:
    t = "".join(ch for ch in str(text or "") if ch >= " " or ch == "\n").strip()
    return t[:n]


def today(now: float | None = None) -> str:
    return dt.date.fromtimestamp(now if now is not None else time.time()).isoformat()


def clean_day(v) -> str:
    """A date as YYYY-MM-DD, or '' when it isn't one. '2026-12-24T09:00' is the 24th."""
    s = str(v or "").strip()[:10]
    try:
        return dt.date.fromisoformat(s).isoformat()
    except ValueError:
        return ""


def day_words(day: str, now: float | None = None) -> str:
    """'today', 'tomorrow', 'Sunday', '14 March': how a person says it."""
    d = clean_day(day)
    if not d:
        return ""
    date, base = dt.date.fromisoformat(d), dt.date.fromisoformat(today(now))
    n = (date - base).days
    if n == 0:
        return "today"
    if n == 1:
        return "tomorrow"
    if n == -1:
        return "yesterday"
    if 1 < n < 7:
        return date.strftime("%A")
    out = f"{date.day} {date.strftime('%B')}"
    return out if date.year == base.year or 0 < n < 300 else f"{out} {date.year}"


def _num(v):
    try:
        f = float(v)
        return f if f == f and abs(f) < 1e12 else None
    except (TypeError, ValueError):
        return None


def num_words(v) -> str:
    return "" if v is None else (f"{int(v):,}" if float(v).is_integer() else f"{v:,.1f}")


def _step(r) -> dict:
    d = dict(r)
    try:
        d["options"] = json.loads(d.get("options") or "[]")
    except ValueError:
        d["options"] = []
    d["mine"] = d["kind"] == "work"          # Bento's to do
    return d


def steps(store, gid: str) -> list[dict]:
    ensure(store)
    rows = store.db.execute("SELECT * FROM goal_steps WHERE goal_id=? ORDER BY pos, created_at", (gid,)).fetchall()
    out = [_step(r) for r in rows]
    # in the order they happen: a dated plan by its dates, undated ones where they were put
    return sorted(out, key=lambda s: (s["due"] or "9999", s["pos"]))


def log(store, gid: str, limit: int = 40) -> list[dict]:
    ensure(store)
    return [dict(r) for r in store.db.execute(
        "SELECT at, who, kind, text FROM goal_log WHERE goal_id=? ORDER BY at DESC, id DESC LIMIT ?", (gid, limit)).fetchall()]


def note_change(store, gid: str, text: str, kind: str = "change", who: str = "you") -> None:
    ensure(store)
    store.db.execute("INSERT INTO goal_log (goal_id, at, who, kind, text) VALUES (?,?,?,?,?)",
                     (gid, time.time(), who, kind, _para(text, 600)))
    store.db.execute("DELETE FROM goal_log WHERE goal_id=? AND id NOT IN (SELECT id FROM goal_log WHERE goal_id=? "
                     "ORDER BY id DESC LIMIT ?)", (gid, gid, LOG_KEEP))
    store.db.execute("UPDATE goals SET updated_at=? WHERE id=?", (time.time(), gid))
    store.db.commit()


def get(store, gid: str) -> dict | None:
    ensure(store)
    r = store.db.execute("SELECT * FROM goals WHERE id=?", (str(gid or ""),)).fetchone()
    return dict(r) if r else None


def find(store, ref: str) -> dict | None:
    """By id, by title, or by the words of the title when only one goal has them. With one goal
    kept, no name at all means that one."""
    ref = str(ref or "").strip()
    g = get(store, ref)
    if g:
        return g
    live = [x for x in listing(store) if x["state"] in ("active", "paused")] or listing(store)
    low = ref.lower()
    if not low:
        return live[0] if len(live) == 1 else None
    exact = [x for x in live if x["title"].lower() == low]
    if exact:
        return exact[0]
    want = _words(ref)
    hits = [x for x in live if low in x["title"].lower() or (want and want <= _words(x["title"] + " " + x["target"]))]
    return hits[0] if len(hits) == 1 else None


def listing(store, state: str = "") -> list[dict]:
    ensure(store)
    rows = store.db.execute("SELECT * FROM goals" + (" WHERE state=?" if state else "")
                            + " ORDER BY CASE state WHEN 'active' THEN 0 WHEN 'paused' THEN 1 ELSE 2 END, "
                              "CASE WHEN due='' THEN '9999' ELSE due END, created_at", (state,) if state else ()).fetchall()
    return [dict(r) for r in rows]


# ---------------------------------------------------------------------------
# How it is going: arithmetic over the rows
# ---------------------------------------------------------------------------

def late_days(s: dict, now: float | None = None) -> int:
    if not s.get("due") or s.get("state") not in ("todo", "doing"):
        return 0
    return max(0, (dt.date.fromisoformat(today(now)) - dt.date.fromisoformat(s["due"])).days)


def standing(goal: dict, rows: list[dict], now: float | None = None) -> dict:
    """{state, words, tone, days_left, done, total, late, progress}. `state` is new, on, slipping,
    date (the finish date has passed), or the goal's own (paused, reached, dropped)."""
    acts = [s for s in rows if s["kind"] in ("step", "checkpoint", "work")]
    counted = [s for s in acts if s["state"] != "skipped"]
    done = [s for s in counted if s["state"] == "done"]
    slipped = [s for s in counted if s["kind"] != "work" and late_days(s, now) >= SLIP_DAYS]
    missed = [s for s in counted if s["kind"] == "checkpoint" and s["state"] == "missed"
              and (s["done_at"] or 0) > (goal.get("looked_at") or 0)]
    left = None
    if goal.get("due"):
        left = (dt.date.fromisoformat(goal["due"]) - dt.date.fromisoformat(today(now))).days
    prog = moved = None
    if goal.get("to_n") is not None:
        a, b, n = goal.get("from_n") or 0.0, goal["to_n"], goal.get("now_n")
        n = a if n is None else n
        if b != a:
            moved = (n - a) / (b - a)
            # a count that climbs reads as what it says: "3 of 10" is 30%, not how far 2 to 10 has come
            prog = max(0.0, min(1.0, n / b if b > a >= 0 else moved))
    out = {"days_left": left, "done": len(done), "total": len(counted), "late": len(slipped),
           "progress": prog, "missed": len(missed)}
    if goal["state"] != "active":
        return {**out, "state": goal["state"], "tone": {"reached": "ok"}.get(goal["state"], ""),
                "words": {"paused": "Paused", "reached": "Reached", "dropped": "Let go"}[goal["state"]]}
    if left is not None and left < 0:
        return {**out, "state": "date", "tone": "warn", "words": "The date has passed"}
    if missed or len(slipped) >= SLIPS:
        return {**out, "state": "slipping", "tone": "warn", "words": "Needs a look"}
    if not done and (moved or 0) <= 0:
        return {**out, "state": "new", "tone": "", "words": "Just started"}
    return {**out, "state": "on", "tone": "ok", "words": "On track"}


def next_up(rows: list[dict], now: float | None = None) -> dict | None:
    """The one thing to show: what's due and theirs, else the next dated step of theirs, else the
    first undated one, else Bento's next piece of work. A step or a checkpoint of theirs that still waits
    for something isn't theirs yet (goalorder.for_you): a check meant for the 9th was asked on the 29th."""
    from . import goalorder
    t = today(now)
    todo = [s for s in rows if s["state"] in ("todo", "doing") and s["kind"] != "question"]
    theirs = [s for s in todo if s["kind"] != "work" and goalorder.for_you(s, rows, t)]
    due = [s for s in theirs if s["due"] and s["due"] <= t]
    # the newest thing due is what today is about; an older one is shown as still open
    if due:
        return due[-1]
    dated = [s for s in theirs if s["due"]]
    work = [s for s in todo if s["kind"] == "work"]
    going = [s for s in work if s["state"] == "doing"] or [s for s in work if goalorder.wait(s, rows, t)["state"] == "now"]
    return (dated or theirs or going or work or todo or [None])[0]


def when_words(s: dict, now: float | None = None) -> str:
    if not s.get("due"):
        return ""
    n = late_days(s, now)
    if n:
        return f"from {day_words(s['due'], now)}, still open"
    return day_words(s["due"], now)


def left_words(left) -> str:
    if left is None:
        return ""
    if left < 0:
        return f"{-left} day{'s' if left != -1 else ''} past the date"
    return "today" if left == 0 else f"{left} day{'s' if left != 1 else ''} to go"


def progress_words(goal: dict) -> str:
    if goal.get("to_n") is None:
        return ""
    n = goal.get("now_n")
    n = goal.get("from_n") or 0 if n is None else n
    # one cut short when it was kept ("net profit per…") is said without its loose end
    unit = re.sub(r"(\s+(per|a|an|of|in|for|the|each|after))*…$", "", goal.get("unit") or "")
    unit = " " + unit if unit else ""
    if (goal.get("from_n") or 0) > goal["to_n"]:                     # it has to come down: "1,240 of 0 photos" says nothing
        return f"{num_words(n)}{unit}, down from {num_words(goal['from_n'])}" + (f", to {num_words(goal['to_n'])}" if goal["to_n"] else "")
    return f"{num_words(n)} of {num_words(goal['to_n'])}{unit}"


def did_today(rows: list[dict], now: float | None = None) -> list[dict]:
    return [s for s in rows if s["state"] == "done" and s["kind"] == "work" and s["done_at"] and today(s["done_at"]) == today(now)]


def today_words(rows: list[dict], now: float | None = None) -> str:
    """What happened on this goal today, what is being done and what is next to start, in a line or two. Asked by
    somebody looking at a page that had none of it: what is it doing today, did it set up a mission."""
    from . import goalorder
    t = today(now)
    names = lambda xs: "; ".join(_plain(s["title"], 70) for s in xs[:3]) + (f"; and {len(xs) - 3} more" if len(xs) > 3 else "")      # noqa: E731
    did = did_today(rows, now)
    on = [s for s in rows if s["kind"] == "work" and s["state"] == "doing"]
    left = [s for s in rows if s["kind"] == "work" and s["state"] == "todo"]
    out = [f"Bento did today: {names(did)}."] if did else []
    if on:
        out.append(f"It is on now: {names(on)}." if did else f"Bento is on now: {names(on)}.")
    elif left:
        nxt = next((s for s in left if goalorder.wait(s, rows, t)["state"] == "now"), left[0])
        say = goalorder.words(nxt, rows, t, lambda d: day_words(d, now))
        out.append(f"{'Nothing is running now' if did else 'Nothing has run today'}. Next is {_plain(nxt['title'], 70)}" + (f": {say[:1].lower() + say[1:]}" if say else "") + ".")
    return " ".join(out)


def view(store, goal: dict, cfg: dict | None = None, now: float | None = None, full: bool = False) -> dict:
    """What every face draws for one goal."""
    rows = steps(store, goal["id"])
    st = standing(goal, rows, now)
    nxt = next_up(rows, now) if goal["state"] == "active" else None
    t = today(now)
    out = {**goal, "standing": st, "left": left_words(st["days_left"]), "due_words": day_words(goal["due"], now),
           "progress_words": progress_words(goal),
           "next": {**nxt, "when": when_words(nxt, now), "due_now": bool(nxt["due"] and nxt["due"] <= t)} if nxt else None,
           "questions": [s for s in rows if s["kind"] == "question" and s["state"] == "todo"],
           "company_name": _company_name(cfg, goal.get("company") or ""),
           "look_words": look_words(goal, now)}
    from . import goalorder, goalwork
    if nxt and nxt["kind"] == "work":
        out["next"].update(wait=goalorder.words(nxt, rows, t, lambda d: day_words(d, now)), owner_words=owner_words(nxt["owner"]))
    out["working"] = goalwork.brief(store, goal)
    out["standing"] = goalwork.pace(st, out["working"])
    from . import goalguide
    out["now"] = goalguide.focus(store, goal, out, now)
    f = goalguide.fit(store, goal["id"])
    from . import goalaims, goalmission
    out["aims"] = [{**a, "words": goalaims.words(a)} for a in goalaims.listing(store, goal["id"])]
    out["fit"] = f
    if full:
        out["today"] = today_words(rows, now) if goal["state"] == "active" and goal["id"] not in goalwork.looked_after(store) else ""
        out["did_today"] = [s["title"] for s in did_today(rows, now)]
        alone = goal["state"] == "active" and goal["id"] not in goalwork.looked_after(store)      # with a mission on it, the mission decides what is next
        by = goalwork.links(store, goal["id"])
        out["steps"] = [{**s, "mission": by.get(s["id"]), "when": when_words(s, now), "late": late_days(s, now),
                         "wait": goalorder.words(s, rows, t, lambda d: day_words(d, now)) if s["kind"] == "work" and alone else "",
                         "waits": alone and s["kind"] == "work" and s["state"] == "todo" and goalorder.wait(s, rows, t)["state"] != "now",
                         "owner_words": owner_words(s["owner"]) if s["kind"] == "work" else ""} for s in rows]
        out["log"] = log(store, goal["id"])
        out["belongs"] = belongs(store, goal["id"])
        out["joined"] = goalmission.joined_view(store, goal["id"], time.time() if now is None else now)
        out.update(goalwork.view(cfg or {}, store, goal, rows, now))
        if out["mission"]:
            out["look_words"] = "Bento thinks about it by itself"
    return out


def belongs(store, gid: str) -> dict:
    """The projects working towards this goal, and the apps, missions and schedules made for it or
    for them (together.py): what is being done about it, wherever it was asked for."""
    from . import together
    try:
        return together.for_goal(store, gid)
    except Exception:                                                # noqa: BLE001
        return {"projects": [], "apps": [], "missions": [], "schedules": []}


def due_now(store, cfg: dict | None = None, now: float | None = None) -> list[dict]:
    """What today is about, for Home and the phone: one card per active goal that has a step of
    the person's due, soonest finish first. Then the questions."""
    out = []
    for g in listing(store, "active"):
        v = view(store, g, cfg, now)
        if (v["next"] and v["next"]["due_now"] and v["next"]["kind"] != "work") or v["questions"]:
            out.append(v)
    return out


# ---------------------------------------------------------------------------
# Who does it: the lead's choice, worked out from the team
# ---------------------------------------------------------------------------

_STOP = frozenset("the and for with that this from into your our you are was were will would could should want need get "
                  "make more than then when what who how can has have not but all any some over under before after "
                  "every each by to of in on at is it my me we us an a i be as or so do does did go no if am he she up out "
                  "goal help today tomorrow yesterday now".split())


def _words(text: str) -> set:
    return {w for w in re.findall(r"[a-z0-9]{2,}", str(text or "").lower()) if w not in _STOP}


def _company_name(cfg: dict | None, cid: str) -> str:
    if not cfg or not cid:
        return ""
    with contextlib.suppress(Exception):
        from . import company as companymod
        return next((c["name"] for c in companymod.companies(cfg) if c["id"] == cid), "")
    return ""


def company_for(cfg: dict, store, text: str, named: str = "") -> dict | None:
    """The company this goal belongs to: the one named, else the one whose business and people
    the words fit, else None (it is the person's own). A company is chosen on its own words
    (name, what it does, its objective) or on a department clearly owning the work."""
    from . import company as companymod, dispatch
    try:
        rows = companymod.companies(cfg)
    except Exception:                                                # noqa: BLE001
        return None
    if named:
        return next((c for c in rows if named.lower() in (c["name"].lower(), c["id"])), None)
    want, best = _words(text), (0.0, None)
    for c in rows:
        ccfg = companymod.cfg_of(cfg, c["id"]) or cfg
        rec = ccfg.get("company") or {}
        about = " ".join(str(x or "") for x in (rec.get("about"), rec.get("objective")))
        name = _words(c["name"])
        score = 2.0 * len(want & name) + 1.0 * len(want & _words(about))
        d = dispatch.decide({**ccfg, "company": {**rec, "handoff": "advise"}}, store, text)
        o = d.get("owner")
        if o and o["type"] == "department" and d.get("confident") and score:
            score += 1.0
        if score > best[0]:
            best = (score, c)
    # one shared word is a coincidence ("run a half marathon" and "we run a shop")
    return best[1] if best[0] >= 2.0 else None


def owner_for(cfg: dict, store, text: str, company: str = "") -> str:
    """'department:Sales', 'agent:researcher' or 'lead': who does a piece of Bento's work."""
    from . import company as companymod, dispatch
    ccfg = (companymod.cfg_of(cfg, company) if company else {**cfg, "company": {}, "office": {}}) or cfg
    with contextlib.suppress(Exception):
        d = dispatch.decide(ccfg, store, text)
        o = d.get("owner")
        if o and d.get("confident") and not d.get("self"):
            if o["type"] == "department" and company:
                return "department:" + o["name"]
            if o["type"] != "department":
                return "agent:" + o["name"]
    return LEAD


def clean_owner(cfg: dict, store, v, company: str = "") -> str:
    """An owner somebody named, or '' when there is no such department or specialist here."""
    s = str(v or "").strip()
    if not s:
        return ""
    if s.lower() in (LEAD, "you", "bento", "me", "main"):
        return LEAD
    kind, _, name = s.partition(":")
    name = (name if _ else s).strip().lstrip("@").lower()
    if company and kind != "agent":
        with contextlib.suppress(Exception):
            from . import company as companymod
            hit = next((d["name"] for d in companymod.departments_of(cfg, store, company)
                        if d["name"].lower() == name and d.get("members")), "")
            if hit:
                return "department:" + hit
    with contextlib.suppress(Exception):
        a = store.get_subagent(name)
        if a and a.get("enabled") is not False:
            return "agent:" + a["name"]
    return ""


def owner_words(owner: str) -> str:
    kind, _, name = str(owner or "").partition(":")
    return {"department": f"the {name} department", "agent": f"@{name}"}.get(kind, "Bento")


# ---------------------------------------------------------------------------
# Writing
# ---------------------------------------------------------------------------

_YOU = ("you", "person", "me", "user", "them", "i")


def clean_plan(raw, now: float | None = None, limit: int = MAX_STEPS) -> tuple[list[dict], list[str]]:
    """Steps from a model, a form or a file, each field read alone. Returns (steps, dropped)."""
    out, dropped = [], []
    for i, s in enumerate(raw if isinstance(raw, list) else []):
        if isinstance(s, str):
            s = {"title": s}
        if not isinstance(s, dict):
            dropped.append(f"step {i + 1}: not a step")
            continue
        title = _plain(s.get("title") or s.get("question") or s.get("text"), 140)
        if not title:
            dropped.append(f"step {i + 1}: no title")
            continue
        if len(out) >= limit:
            dropped.append(f"{len(raw) - i} more steps: {limit} is the most a goal holds")
            break
        by = str(s.get("by") or s.get("owner") or "").strip()
        kind = str(s.get("kind") or "").strip().lower()
        if kind not in KINDS:
            if kind:
                dropped.append(f"“{title}”: there is no kind '{_plain(kind, 20)}', so it is a step")
            kind = "work" if by and by.lower() not in _YOU else "step"
        elif kind == "step" and by and by.lower() not in _YOU:
            kind = "work"                  # somebody else's name on it is Bento's part
        raw_due = s.get("due") or s.get("when") or s.get("date")
        due = clean_day(raw_due)
        if raw_due and not due:
            dropped.append(f"“{title}”: '{_plain(raw_due, 30)}' isn't a date, so it has none")
        opts = [_plain(o, 40) for o in (s.get("options") or []) if str(o).strip()][:4] if isinstance(s.get("options"), list) else []
        out.append({**{k: s[k] for k in ("needs", "only_on") if k in s}, "kind": kind, "title": title, "detail": _para(s.get("detail") or s.get("note"), 600), "due": due,
                    "owner": "" if by.lower() in _YOU else by, "options": opts if kind in ("question", "checkpoint") else []})
    return out, dropped


def _add_step(store, gid: str, pos: int, s: dict, agreed: bool = False) -> str:
    """`agreed`: the person saw this step and who does it when they said yes, so a department
    given it needs no second yes to hand it to its own people. One Bento added by itself isn't."""
    sid = secrets.token_hex(5)
    store.db.execute("INSERT INTO goal_steps (id, goal_id, pos, kind, title, detail, due, owner, options, agreed, created_at) "
                     "VALUES (?,?,?,?,?,?,?,?,?,?,?)",
                     (sid, gid, pos, s["kind"], s["title"], s["detail"], s["due"], s.get("owner") or "",
                      json.dumps(s.get("options") or []), int(agreed and s["kind"] == "work"), time.time()))
    return sid


def _order(store, gid: str, made: dict[str, dict]) -> None:
    """What each new step waits for, once they all have an id: a plan names the steps it needs by their titles."""
    from . import goalorder
    store.db.commit()
    goalorder.settle(store, gid, {sid: goalorder.of_plan(s) for sid, s in made.items()}, steps(store, gid))


def _place(cfg: dict, store, goal: dict, s: dict, dropped: list) -> dict:
    """Who does one of Bento's steps: the one named, when they exist, else worked out."""
    if s["kind"] != "work":
        return {**s, "owner": ""}
    who = clean_owner(cfg, store, s.get("owner"), goal.get("company") or "")
    if s.get("owner") and not who:
        dropped.append(f"“{s['title']}”: nobody here is called {_plain(s['owner'], 40)}, so Bento chose")
    if not who or who == LEAD and not s.get("owner"):
        who = owner_for(cfg, store, f"{s['title']} {s['detail']}", goal.get("company") or "")
    return {**s, "owner": who}


def create(cfg: dict, store, title: str, target: str = "", due: str = "", start: str = "", why: str = "",
           plan=None, company: str = "", unit: str = "", from_n=None, to_n=None, look: str = "",
           conversation_id: str = "", who: str = "you", now: float | None = None, made: bool = False) -> dict:
    """Keep a goal. `company` names one of the person's companies; '' lets the words decide and
    'none' keeps it out of every company. Returns {goal, dropped, company}."""
    ensure(store)
    title = _plain(title, 120)
    if not title:
        raise GoalError("a goal needs a name: what do you want to reach?")
    day = clean_day(due)
    if due and not day:
        raise GoalError(f"'{_plain(due, 30)}' isn't a date. Write it as 2027-03-14.")
    live = [g for g in listing(store) if g["state"] in ("active", "paused")]
    twin = next((g for g in live if g["title"].lower() == title.lower()), None)
    if twin:
        raise GoalError(f"“{twin['title']}” is already one of your goals. Change that one, or give this another name.")
    if len(live) >= MAX_GOALS and not made:            # one Bento was asked to work on is always kept
        raise GoalError(f"{MAX_GOALS} goals at once is the most. Finish or let one go first.")
    if look and look not in CHECKS:
        raise GoalError("how often to look at it is weekly, daily or off")
    rows, dropped = clean_plan(plan or [], now)
    co = None
    if str(company).strip().lower() not in ("none", "no", "-"):
        text = " ".join([title, target, why] + [s["title"] for s in rows if s["kind"] == "work"])
        co = company_for(cfg, store, text, str(company or "").strip())
        if company and not co:
            dropped.append(f"you keep no company called {_plain(company, 40)}, so this goal is in none")
    gid = secrets.token_hex(6)
    t = now if now is not None else time.time()
    g = {"id": gid, "title": title, "why": _para(why, 600), "start": _plain(start, 160), "target": _plain(target, 300),
         "due": day, "unit": _plain(unit, 48), "from_n": _num(from_n), "to_n": _num(to_n),
         "company": (co or {}).get("id") or "", "space_id": _space_of(cfg, store, (co or {}).get("id") or ""),
         "look": look or "weekly"}
    store.db.execute("INSERT INTO goals (id, title, why, start, target, due, unit, from_n, to_n, now_n, company, space_id, "
                     "conversation_id, look, look_day, looked_at, created_at, updated_at) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                     (gid, g["title"], g["why"], g["start"], g["target"], g["due"], g["unit"], g["from_n"], g["to_n"],
                      g["from_n"], g["company"], g["space_id"], conversation_id or "", g["look"], 6, t, t, t))
    _order(store, gid, {_add_step(store, gid, i, _place(cfg, store, g, s, dropped), agreed=True): s for i, s in enumerate(rows)})
    note_change(store, gid, f"Goal kept{', with ' + _n(len(rows), 'step') if rows else ''}.", "made", who)
    return {"goal": get(store, gid), "dropped": dropped, "company": (co or {}).get("name") or ""}


def _space_of(cfg: dict, store, cid: str) -> str:
    if not cid:
        return ""
    with contextlib.suppress(Exception):
        from . import company as companymod
        sid = str(((companymod.cfg_of(cfg, cid) or {}).get("company") or {}).get("space_id") or "")
        return sid if sid and store.get_space(sid) else ""
    return ""


def _n(n: int, one: str, many: str = "") -> str:
    return f"{n} {one if n == 1 else many or one + 's'}"


#: What only the person changes. The lead may, in a chat where they asked for it; a look never.
FINISH = ("title", "target", "due")
EDITABLE = FINISH + ("why", "start", "unit", "from_n", "to_n", "now_n", "look", "look_day", "look_at", "state", "company")


def edit(cfg: dict, store, gid: str, patch: dict, who: str = "you") -> dict:
    g = get(store, gid)
    if not g:
        raise GoalError("that goal is no longer here")
    out, said = {}, []
    for k, v in (patch or {}).items():
        if k not in EDITABLE or v is None:
            continue
        if k == "due":
            d = clean_day(v)
            if v and not d:
                raise GoalError(f"'{_plain(v, 30)}' isn't a date. Write it as 2027-03-14.")
            out[k] = d
            if d != g["due"]:
                said.append(f"the date is {day_words(d)}" if d else "it has no date")
        elif k == "title":
            t = _plain(v, 120)
            if not t:
                raise GoalError("a goal needs a name")
            out[k] = t
            if t != g["title"]:
                said.append(f"it is called “{t}”")
        elif k in ("why",):
            out[k] = _para(v, 600)
        elif k in ("start", "target", "unit"):
            out[k] = _plain(v, 200)
            if k == "target" and out[k] != g["target"]:
                said.append(f"the finish is {out[k]}")
        elif k in ("from_n", "to_n", "now_n"):
            out[k] = None if v == "" else _num(v)
            if v != "" and out[k] is None:
                raise GoalError("that isn't a number")
        elif k == "look":
            if v not in CHECKS:
                raise GoalError("how often to look at it is weekly, daily or off")
            out[k] = v
        elif k == "look_day":
            out[k] = max(0, min(6, int(_num(v) or 0)))
        elif k == "look_at":
            if not re.match(r"^([01]\d|2[0-3]):[0-5]\d$", str(v)):
                raise GoalError("a time is HH:MM, like 18:00")
            out[k] = str(v)
        elif k == "state":
            if v not in STATES:
                raise GoalError("a goal is active, paused, reached or let go")
            out[k] = v
            if v != g["state"]:
                out["ended_at"] = time.time() if v in ("reached", "dropped") else 0
                said.append({"active": "it is on again", "paused": "it is paused", "reached": "reached",
                             "dropped": "let go"}[v])
        elif k == "company":
            cid = ""
            if str(v).strip().lower() not in ("", "none"):
                co = company_for(cfg, store, "", str(v).strip())
                if not co:
                    raise GoalError(f"you keep no company called {_plain(v, 40)}")
                cid = co["id"]
            out[k] = cid
            out["space_id"] = _space_of(cfg, store, cid)
    if "target" in out and "to_n" not in out and g["to_n"] is not None:       # "40 students" became "60 students": the number is the finish too
        was, now_ = (list(dict.fromkeys(_num(x) for x in re.findall(r"\d[\d,]*(?:\.\d+)?", t))) for t in (g["target"], out["target"]))
        if g["to_n"] in was and g["to_n"] not in now_ and len(now_) == 1:
            out["to_n"] = now_[0]
    if not out:
        return g
    store.db.execute("UPDATE goals SET " + ", ".join(f"{k}=?" for k in out) + ", updated_at=? WHERE id=?",
                     (*out.values(), time.time(), gid))
    if "company" in out and out["company"] != g["company"]:
        fresh = get(store, gid)
        for s in steps(store, gid):
            if s["kind"] == "work" and s["state"] == "todo":
                store.db.execute("UPDATE goal_steps SET owner=? WHERE id=?",
                                 (owner_for(cfg, store, f"{s['title']} {s['detail']}", fresh["company"]), s["id"]))
        said.append(f"it is {_company_name(cfg, out['company'])}'s" if out["company"] else "it is in no company")
    store.db.commit()
    if out.get("state") in ("paused", "reached", "dropped"):
        _close_brief(store, gid)
    if said:
        note_change(store, gid, _cap("; ".join(said)) + ".", "change", who)
    from . import goalwork
    goalwork.goal_changed(cfg, store, g, get(store, gid))
    return get(store, gid)


def _cap(s: str) -> str:
    return s[:1].upper() + s[1:]


def add_steps(cfg: dict, store, gid: str, raw, who: str = "you", now: float | None = None) -> tuple[list[dict], list[str]]:
    g = get(store, gid)
    if not g:
        raise GoalError("that goal is no longer here")
    have = steps(store, gid)
    rows, dropped = clean_plan(raw, now, max(0, MAX_STEPS - len([s for s in have if s["state"] == "todo"])))
    pos = max([s["pos"] for s in have], default=-1) + 1
    same = {(s["title"].lower(), s["due"]) for s in have if s["state"] == "todo"}
    made = []
    for s in rows:
        if (s["title"].lower(), s["due"]) in same:
            continue                       # asked again: the step is there already
        s = _place(cfg, store, g, s, dropped)
        sid = _add_step(store, gid, pos, s, agreed=who == "you")
        pos += 1
        made.append({**s, "id": sid})
    _order(store, gid, {s["id"]: s for s in made})
    if made and who == "you":
        from . import goalwork
        goalwork.heard(store, gid, "added " + "; ".join(f"“{s['title']}”" for s in made[:6]) + ".", now)
    if made:
        note_change(store, gid, "Added " + "; ".join(
            f"“{s['title']}”" + (f" for {day_words(s['due'], now)}" if s["due"] else "") for s in made[:6])
            + (f" and {len(made) - 6} more" if len(made) > 6 else "") + ".", "plan", who)
    return made, dropped


def find_step(store, gid: str, ref: str) -> dict | None:
    rows = steps(store, gid)
    ref = str(ref or "").strip().strip("#\"'` ")          # an id is shown to them as #id
    hit = next((s for s in rows if s["id"] == ref), None)
    if hit:
        return hit
    todo = [s for s in rows if s["state"] in ("todo", "doing")] or rows
    low = ref.lower()
    if not low or low in ("today", "next", "it", "today's step"):
        return next_up(rows)
    d = clean_day(ref)
    if d:
        return next((s for s in todo if s["due"] == d), None)
    exact = [s for s in todo if s["title"].lower() == low]
    if exact:
        return exact[0]
    part = [s for s in todo if low in s["title"].lower() or s["title"].lower() in low]
    return part[0] if part else None


def set_step(store, sid: str, action: str, note: str = "", due: str = "", who: str = "you",
             now: float | None = None, result: str = "") -> dict:
    """done, skip, move (needs a date), reopen, answer (a question, or a checkpoint's yes/no),
    edit. Returns {step, goal, look} where `look` says the plan should be looked at now."""
    ensure(store)
    r = store.db.execute("SELECT * FROM goal_steps WHERE id=?", (str(sid or ""),)).fetchone()
    if not r:
        raise GoalError("that step is no longer here")
    s = _step(r)
    g = get(store, s["goal_id"])
    note = _para(note, 1000)
    t = now if now is not None else time.time()
    look, line = "", ""
    from . import goalorder
    if s["kind"] == "checkpoint" and s["state"] == "todo" and s["due"] > today(now) and (
            action == "miss" or action == "answer" and not _yes(note)) and not goalorder.for_you(s, steps(store, s["goal_id"]), today(now)):
        # "not yet", said before its day, is what everybody knew: it stays open and is asked then. Taken as a miss it had the plan rewritten
        note_change(store, s["goal_id"], f"Not yet: {s['title']}" + (f" ({note})" if note and note.lower() not in ("not yet", "no") else "") + f". It is asked again {_on(s['due'], now)}.", "step", who)
        return {"step": s, "goal": g, "look": ""}
    if action == "answer":
        if not note:
            raise GoalError("what is the answer?")
        if s["kind"] == "checkpoint":
            yes = _yes(note)
            return set_step(store, sid, "done" if yes else "miss", note if note.lower() not in ("yes", "not yet", "no") else "", who=who, now=now)
        store.db.execute("UPDATE goal_steps SET state='done', note=?, done_at=? WHERE id=?", (note, t, sid))
        line, look = f"Answered “{s['title']}”: {note}", f"They answered “{s['title']}”: {note}"
    elif action == "done":
        store.db.execute("UPDATE goal_steps SET state='done', note=CASE WHEN ?='' THEN note ELSE ? END, "
                         "result=CASE WHEN ?='' THEN result ELSE ? END, done_at=? WHERE id=?",
                         (note, note, result, _para(result, 8000), t, sid))
        line = f"Done: {s['title']}" + (f" ({note})" if note else "")
    elif action == "miss":
        store.db.execute("UPDATE goal_steps SET state='missed', note=?, done_at=? WHERE id=?", (note, t, sid))
        line = f"Not yet: {s['title']}" + (f" ({note})" if note else "")
        look = f"The checkpoint “{s['title']}” wasn't reached" + (f": {note}" if note else "")
    elif action == "skip":
        store.db.execute("UPDATE goal_steps SET state='skipped', note=?, done_at=? WHERE id=?", (note, t, sid))
        line = f"Dropped: {s['title']}" + (f" ({note})" if note else "")
    elif action == "move":
        d = clean_day(due) or (dt.date.fromisoformat(today(now)) + dt.timedelta(days=1)).isoformat()
        store.db.execute("UPDATE goal_steps SET due=?, state='todo', moved=moved+1, go=0 WHERE id=?", (d, sid))
        if s["kind"] == "work" and who != "Bento":
            goalorder.hold(store, sid, "you chose that day")
        line = f"Moved “{s['title']}” to {day_words(d, now)}" + (f" ({note})" if note else "")
    elif action == "reopen":
        store.db.execute("UPDATE goal_steps SET state='todo', done_at=0 WHERE id=?", (sid,))
        line = f"Open again: {s['title']}"
    elif action == "doing":
        store.db.execute("UPDATE goal_steps SET state='doing', began_at=?, early=? WHERE id=?", (t, int(goalorder.early(s, today(now)) and not s["go"]), sid))
    elif action == "now":
        if s["kind"] != "work":
            raise GoalError("that one is yours to do, so Bento can't start it")
        if s["state"] != "todo":
            raise GoalError("Bento is on that one already" if s["state"] == "doing" else "open it again first")
        store.db.execute("UPDATE goal_steps SET go=1 WHERE id=?", (sid,))
        line = f"Start now: {s['title']}"
    else:
        raise GoalError("a step can be done, skipped, moved, started now, answered or opened again")
    store.db.commit()
    if line:
        note_change(store, s["goal_id"], line + ("." if line[-1] not in ".!?)" else ""), "step", who)
        if who != "Bento":
            from . import goalwork
            goalwork.heard(store, s["goal_id"], line + ("." if line[-1] not in ".!?)" else ""), now)
    if action not in ("doing", "now"):
        _close_brief(store, s["goal_id"], sid, "open" if action == "reopen" else "done")
    fresh = steps(store, s["goal_id"])
    if not look and g["state"] == "active" and action in ("done", "skip", "miss") \
            and not [x for x in fresh if x["state"] in ("todo", "doing") and x["kind"] != "question"]:
        look = "Every step in the plan is done or dropped"
    if look and g["state"] == "active" and g["look"] != "off":
        store.db.execute("UPDATE goals SET look_why=? WHERE id=?", (look[:300], g["id"]))
        store.db.commit()
    return {"step": next(x for x in fresh if x["id"] == sid), "goal": get(store, s["goal_id"]), "look": look}


def _yes(note: str) -> bool:
    return note.strip().lower().rstrip(".!") in ("yes", "y", "done", "reached") or note.strip().lower().startswith("yes")


def _on(day: str, now: float | None = None) -> str:
    w = day_words(day, now)
    return w if w in ("today", "tomorrow", "yesterday") else f"on {w}"


def edit_step(cfg: dict, store, sid: str, patch: dict, who: str = "you") -> dict:
    ensure(store)
    r = store.db.execute("SELECT * FROM goal_steps WHERE id=?", (str(sid or ""),)).fetchone()
    if not r:
        raise GoalError("that step is no longer here")
    s, g = _step(r), get(store, r["goal_id"])
    out = {}
    if "title" in patch:
        out["title"] = _plain(patch["title"], 140) or s["title"]
    if "detail" in patch:
        out["detail"] = _para(patch["detail"], 600)
    if "due" in patch:
        d = clean_day(patch["due"])
        if patch["due"] and not d:
            raise GoalError("that isn't a date. Write it as 2027-03-14.")
        out["due"] = d
    if "owner" in patch and s["kind"] == "work":
        o = clean_owner(cfg, store, patch["owner"], g["company"])
        if not o:
            raise GoalError(f"nobody here is called {_plain(patch['owner'], 40)}")
        out["owner"] = o
    if s["kind"] == "work" and out.keys() & {"title", "detail", "owner"}:
        out["agreed"] = int(who == "you")          # words the person hasn't seen aren't agreed to
    if out:
        store.db.execute("UPDATE goal_steps SET " + ", ".join(f"{k}=?" for k in out) + " WHERE id=?", (*out.values(), sid))
        store.db.commit()
        if s["kind"] == "work" and who == "you" and out.get("due", s["due"]) != s["due"]:
            from . import goalorder
            goalorder.hold(store, sid, "you chose that day" if out["due"] else "")
        note_change(store, g["id"], f"Changed “{out.get('title', s['title'])}”.", "plan", who)
        if who == "you":
            from . import goalwork
            goalwork.heard(store, g["id"], f"changed “{out.get('title', s['title'])}”.")
        _close_brief(store, g["id"], sid)
    return _step(store.db.execute("SELECT * FROM goal_steps WHERE id=?", (sid,)).fetchone())


def set_progress(store, gid: str, n, note: str = "", who: str = "you") -> dict:
    g, v = get(store, gid), _num(n)
    if not g:
        raise GoalError("that goal is no longer here")
    if v is None:
        raise GoalError("that isn't a number")
    store.db.execute("UPDATE goals SET now_n=? WHERE id=?", (v, gid))
    store.db.commit()
    old, g = g, get(store, gid)
    from . import goalwork
    goalwork.goal_changed({}, store, old, g)
    note_change(store, gid, f"Now {progress_words(g) or num_words(v)}" + (f" ({_plain(note, 200)})" if note else "") + ".", "progress", who)
    return g


def remove(store, gid: str) -> bool:
    from . import goalguide
    goalguide.ensure(store)
    store.db.execute("DELETE FROM goal_prep WHERE goal_id=?", (gid,))
    store.db.execute("DELETE FROM goal_fit WHERE goal_id=?", (gid,))
    ensure(store)
    if not get(store, gid):
        return False
    _close_brief(store, gid)
    from . import goalwork
    from . import goalaims, goalmission
    for p in [p for p in goalwork.pm.listing(store) if p["goal_id"] == gid]:      # its thinking is the goal's own, and goes with it
        goalwork.pm._set(store, p["id"], goal_id="")
        goalwork.pm.remove(store, p["id"])
    goalaims.forget(store, gid)
    goalmission.forget(store, gid)                    # missions of the person's own stay as they are
    for t in ("goal_steps", "goal_log"):
        store.db.execute(f"DELETE FROM {t} WHERE goal_id=?", (gid,))
    store.db.execute("DELETE FROM goals WHERE id=?", (gid,))
    store.db.commit()
    return True


# ---------------------------------------------------------------------------
# The Brief: how a step reaches the person
# ---------------------------------------------------------------------------

MISSION = "your goals"
YES_NO = ["Yes", "Not yet"]


def file_due(store, now: float | None = None) -> int:
    """Put what is due into the Brief: today's steps, checkpoints and open questions, for every
    active goal. Called every minute; a step already there is left as the person left it."""
    from . import brief
    t, n = today(now), 0
    for g in listing(store, "active"):
        rows = steps(store, g["id"])
        due = [s for s in rows if s["kind"] in ("step", "checkpoint") and s["state"] == "todo"
               and s["due"] and s["due"] <= t][-SHOW_DUE:]
        asks = [s for s in rows if s["kind"] == "question" and s["state"] == "todo"][:SHOW_DUE]
        left = left_words(standing(g, rows, now)["days_left"])
        for s in due + asks:
            key = ("goalq:" if s["kind"] == "question" else "goal:") + s["id"]
            have = store.db.execute("SELECT id, state, title FROM brief_items WHERE mission=? AND key=?", (MISSION, key)).fetchone()
            if have and have["state"] in ("open", "later") and have["title"] == s["title"]:
                continue
            opts = (s["options"] or YES_NO) if s["kind"] == "checkpoint" else s["options"]
            about = f"For your goal: {g['title']}{', ' + left if left else ''}."
            got = brief.add(store, MISSION, "", "decide" if opts else "needs_you", s["title"],
                            body=(s["detail"].rstrip() + ("" if s["detail"].rstrip()[-1:] in ".!?" else ".") + " " if s["detail"] else "") + about,
                            due="" if s["kind"] == "question" else day_words(s["due"], now),
                            options=opts or None, key=key, space_id=g["space_id"],
                            source={"type": "goal", "ref": s["id"], "goal": g["id"], "place": "goals:" + g["id"]})
            if not got["created"]:
                store.brief_set(got["id"], state="open", decision="")
            n += 1
        if standing(g, rows, now)["state"] == "date":
            key = "goaldate:" + g["id"] + ":" + g["due"]
            if not store.db.execute("SELECT 1 FROM brief_items WHERE mission=? AND key=?", (MISSION, key)).fetchone():
                brief.add(store, MISSION, "", "decide", f"{g['title']}: did you get there?",
                          body=f"The date was {day_words(g['due'], now)}. Not yet keeps the goal, and Bento plans on from here.",
                          options=["Yes, I did", "Not yet", "Let it go"], key=key, space_id=g["space_id"],
                          source={"type": "goal", "ref": "", "goal": g["id"], "place": "goals:" + g["id"]})
                n += 1
    return n


def _close_brief(store, gid: str, sid: str = "", state: str = "done") -> None:
    """What was settled on the goal's page or in a chat leaves the Brief too."""
    with contextlib.suppress(Exception):
        for r in store.db.execute("SELECT id, source, state FROM brief_items WHERE mission=? AND state IN ('open','later')", (MISSION,)).fetchall():
            try:
                src = json.loads(r["source"] or "{}")
            except ValueError:
                continue
            if src.get("goal") == gid and (not sid or src.get("ref") == sid):
                store.brief_set(r["id"], state=state)


def is_goal_item(item: dict) -> bool:
    return ((item or {}).get("source") or {}).get("type") == "goal"


def brief_acted(cfg: dict, store, item: dict, action: str, choice: str = "") -> dict | None:
    """A Brief item of a goal was answered, on any face: the same answer on the goal. None when
    the item is not a goal's. The Brief's own row is already set by brief.act."""
    from . import pursuit
    if pursuit.brief_acted(store, item, action, choice):
        return {"goal": None, "look": "mission"}      # a mission that works by itself asked (pursuit.py)
    if not is_goal_item(item):
        return None
    src = item["source"]
    g = get(store, src.get("goal") or "")
    if not g:
        return {"goal": None, "look": ""}
    sid = src.get("ref") or ""
    if sid == "mission":                              # shall Bento run a mission on it?
        from . import goalwork
        return goalwork.answered(cfg, store, g, choice.strip().lower().startswith("yes")) if action in ("decide", "done") else {"goal": g, "look": ""}
    try:
        if not sid and not str(item.get("key") or "").startswith("goaldate:"):
            return {"goal": g, "look": ""}            # something Bento finished or couldn't do: read, no more
        if not sid:                                   # did you get there?
            c = choice.lower()
            if c.startswith("yes"):
                return {"goal": edit(cfg, store, g["id"], {"state": "reached"}), "look": ""}
            if c.startswith("let"):
                return {"goal": edit(cfg, store, g["id"], {"state": "dropped"}), "look": ""}
            store.db.execute("UPDATE goals SET look_why=? WHERE id=?", ("The date has passed and they are not there yet", g["id"]))
            store.db.commit()
            return {"goal": get(store, g["id"]), "look": "date"}
        if action == "decide":
            from . import goalguide
            c = (goalguide.preps(store, g["id"]).get(sid) or {}).get("body", {}).get("choose")
            if c and store.db.execute("SELECT 1 FROM goal_steps WHERE id=? AND kind='step'", (sid,)).fetchone():
                full = next((o["title"] for o in c["options"] if o["title"][:60] == choice[:60]), choice)
                goalguide.chose(store, g["id"], sid, full)
                return {"goal": g, "look": "prep"}       # Bento gets the rest ready with it
            return set_step(store, sid, "answer", choice)
        if action == "later":
            r = store.db.execute("SELECT kind FROM goal_steps WHERE id=?", (sid,)).fetchone()
            return set_step(store, sid, "move") if r and r["kind"] == "step" else {"goal": g, "look": ""}
        if action == "reopen":
            return set_step(store, sid, "reopen")
        r = store.db.execute("SELECT kind FROM goal_steps WHERE id=?", (sid,)).fetchone()
        if r and r["kind"] == "question":
            return set_step(store, sid, "skip")       # Done with no answer: they'd rather not say
        return set_step(store, sid, "done")
    except GoalError:
        return {"goal": g, "look": ""}


# ---------------------------------------------------------------------------
# What Bento does on its own: its steps, and the look at the plan
# ---------------------------------------------------------------------------

def due_work(store, now: float | None = None, room: int = 3, skip=()) -> list[dict]:
    """Bento's steps that wait for nothing (goalorder.py), at most `room` of them, each claimed (`doing`) so it starts
    once. Independent ones go side by side, one for each doer. A goal whose plan is about to be looked at starts nothing."""
    from . import goalorder, goalwork
    t, out, busy = today(now), [], goalwork.looked_after(store)
    for g in listing(store, "active"):
        if len(out) >= room:
            break
        if g["id"] in busy or g["id"] in skip or g["look_why"]:
            continue                                  # its mission does Bento's steps, or the plan is being changed
        for s in goalorder.ready(steps(store, g["id"]), t, goalorder.started_today(store, g["id"], t), room - len(out)):
            set_step(store, s["id"], "doing", now=now)
            out.append({"goal": g, "step": s})
    return out


def to_sort(store, now: float | None = None) -> dict | None:
    """A goal of Bento's with steps ahead that nobody has said what they wait for."""
    from . import goalorder, goalwork
    busy = goalwork.looked_after(store)
    return next((g for g in listing(store, "active") if g["id"] not in busy and goalorder.unsorted(steps(store, g["id"]), today(now))), None)


def unstick(store) -> int:
    """At start: work that was running when the server stopped is to do again."""
    ensure(store)
    from . import goalwork
    busy = [*goalwork.looked_after(store)]            # a mission's step is put right by the mission
    n = store.db.execute(f"UPDATE goal_steps SET state='todo' WHERE state='doing' AND goal_id NOT IN ({','.join('?' * len(busy))})", busy).rowcount
    for sid in goalwork.in_hand(store):
        n += store.db.execute("UPDATE goal_steps SET state='todo' WHERE id=?", (sid,)).rowcount
    store.db.commit()
    return n


def look_words(goal: dict, now: float | None = None) -> str:
    if goal["look"] == "off" or goal["state"] != "active":
        return "Bento doesn't look at this goal on its own"
    if goal["look"] == "daily":
        return f"Bento looks at this every day at {goal['look_at']}"
    return f"Bento looks at this every {dt.date(2024, 1, 1 + int(goal['look_day'])).strftime('%A')} at {goal['look_at']}"


def _last_slot(goal: dict, now: float) -> float:
    t = dt.datetime.fromtimestamp(now)
    h, m = map(int, (goal["look_at"] or "18:00").split(":"))
    at = t.replace(hour=h, minute=m, second=0, microsecond=0)
    if goal["look"] == "weekly":
        at -= dt.timedelta(days=(t.weekday() - int(goal["look_day"])) % 7)
        if at.timestamp() > now:
            at -= dt.timedelta(days=7)
    elif at.timestamp() > now:
        at -= dt.timedelta(days=1)
    return at.timestamp()


def due_reviews(store, now: float | None = None, skip=(), limit: int = 99) -> list[dict]:
    """Goals whose plan should be looked at now, each with why. Claimed: `looked_at` moves here. One with work going on
    (`skip`) is looked at when that is back, so a step isn't moved from under whoever is doing it."""
    from . import goalwork
    t, out, busy = now if now is not None else time.time(), [], goalwork.looked_after(store)
    for g in listing(store, "active"):
        if g["look"] == "off" or g["id"] in busy or g["id"] in skip:
            continue
        since = t - (g["looked_at"] or 0)
        why = g["look_why"]
        if not why and since >= REVIEW_GAP_S:
            st = standing(g, steps(store, g["id"]), t)
            if st["state"] == "slipping":
                why = f"{_n(st['late'], 'step has', 'steps have')} slipped" if st["late"] else "a checkpoint was missed"
            elif _last_slot(g, t) > (g["looked_at"] or 0):
                why = "the regular look"
        if why and len(out) < limit:
            store.db.execute("UPDATE goals SET looked_at=?, look_why='' WHERE id=?", (t, g["id"]))
            store.db.commit()
            out.append({"goal": get(store, g["id"]), "why": why})
    return out


def from_outside(store, gid: str) -> bool:
    """Whether its thinking has read a page: then what it found out, chose and asks may be that page's words."""
    from . import goalwork
    p = goalwork.mission(store, gid) or goalwork.last(store, gid)
    return bool(p and p["tainted"])


def _own_words(store, v: dict) -> dict:
    """The goal as the lead's own instructions may carry it. What came from a page is left out and pointed at: goal_status
    has it, and its answer marks the turn, as reading the page would have."""
    if not from_outside(store, v["id"]):
        return v
    return {**v, "aims": [a for a in v.get("aims") or [] if a.get("by_who") == "you"], "joined": [], "outside": True,
            "mission": {**v["mission"], "say": "its missions have read pages on the web, so what they found and what waits is in goal_status", "doing": None, "next": None, "missions": [], "waiting": []}
            if v.get("mission") else None}


def text(v: dict) -> str:
    """One goal in words, for the lead, a tool's answer and the terminal. `v` is view(full=True)."""
    st = v["standing"]
    head = [f"{v['title']}  [{st['words']}]"]
    facts = [x for x in (v["target"], v["due_words"] and f"by {v['due_words']}", v["left"], v["progress_words"],
                         v.get("company_name") and f"{v['company_name']}'s") if x]
    if facts:
        head.append("  " + " · ".join(facts))
    if v.get("today"):
        head.append(f"  {v['today']} No mission is running on it: Bento does the steps of the plan and no more.")
    if v.get("start"):
        head.append(f"  Started from: {v['start']}")
    if v.get("why"):
        head.append(f"  Why: {_plain(v['why'], 300)}")
    if v.get("aims"):
        head.append("  Smaller goals: " + "; ".join(f"[{a['state']}] {a['title']}" + (f" ({a['words']})" if a["words"] else "") for a in v["aims"]))
    head += [f"  Feeds it: {j['title']}" + (f", last {j['ago']}: {j['last']}" if j["last"] else "") for j in v.get("joined") or []]
    from . import goalwork, together
    head += goalwork.words(v)
    head += [f"  For it already: {x}" for x in together.words(v.get("belongs") or {})[:10]]
    mark = {"done": "✓", "skipped": "–", "missed": "✗", "doing": "…"}
    for s in v.get("steps") or []:
        who = f" ({s['owner_words']} does this)" if s["kind"] == "work" else " (checkpoint)" if s["kind"] == "checkpoint" \
            else " (question for them)" if s["kind"] == "question" else ""
        head.append(f"  {mark.get(s['state'], '○')} {s['due'] or '          '}  {s['title']}{who}  #{s['id']}"
                    + (f"\n      {s['wait']}" if s.get("waits") else "") + (f"\n      Mission #{s['mission']['id']}: {s['mission']['title']} ({s['mission']['words'].lower()})" if s.get("mission") else "")
                    + (f"\n      they said: {_plain(s['note'], 200)}" if s["note"] else ""))
    if v.get("has"):
        from . import goalhas
        head += ["", goalhas.text(v["has"], v.get("people"))]
    return "\n".join(head)


def _state_text(store, goal: dict, cfg: dict, now: float | None = None) -> str:
    v = view(store, goal, cfg, now, full=True)
    recent = [f"- {dt.date.fromtimestamp(r['at']).isoformat()} {r['text']}" for r in v["log"][:12]]
    return text(v) + ("\n\nWhat happened lately:\n" + "\n".join(recent) if recent else "")


def review_prompt(store, goal: dict, cfg: dict, why: str, now: float | None = None, prefix: str = "") -> str:
    """The lead's look at a goal, in the goal's own chat."""
    d = today(now)
    return (f"\n\nLOOKING AFTER A GOAL. Today is {d} ({dt.date.fromisoformat(d).strftime('%A')}). You are looking at one of "
            f"the person's goals because: {why}. They are not here, so do not wait for an answer.\n\n"
            + _state_text(store, goal, cfg, now)
            + f"\n\nDecide what the next stretch should be and write it with {prefix}goal_update {{\"goal\": \"{goal['id']}\", ...}}:\n"
              "- move or drop steps that no longer fit (`move`, `skip`), with no blame: a missed step is a reason to re-plan;\n"
              "- add the steps for the next one or two weeks when the plan is thin (`add`), each with a date and one plain line "
              "of detail; give the parts you or your team can do to `by` (a department, an agent or \"lead\"), and only things "
              "the person must do to them. A date is by when: work starts as soon as what it needs is done, so give each its `needs` and `only_on`;\n"
              "- ask at most one question (`ask`), only when the answer changes the plan;\n"
              "- if the plan is right, change nothing.\n"
              "The goal's name, its finish and its date are the person's: never change them. If the date can't be met, say so "
              "and ask. Finish with two or three plain sentences to them: where they stand, what you changed, what is next.")


def work_prompt(store, goal: dict, s: dict, cfg: dict, now: float | None = None) -> str:
    """The brief for one of Bento's own steps, for whoever does it."""
    from . import goalorder
    rows, need = steps(store, goal["id"]), goalorder.needs_of(s)
    known = [f"- {x['title']}: {_plain(x['note'], 300)}" for x in rows if x["kind"] == "question" and x["note"]]
    known += [f"- {x['title']}: {_plain(x['note'], 300)}" for x in rows if x["id"] in need and x["kind"] != "work" and x["note"]]
    back = [x for x in rows if x["kind"] == "work" and x["result"]]
    # what it builds on comes whole enough to build on; the rest is the last few, short
    done = [f"- {x['title']}: {_plain(x['result'], 2500)}" for x in back if x["id"] in need] + [f"- {x['title']}: {_plain(x['result'], 500)}" for x in back if x["id"] not in need][-3:]
    v = view(store, goal, cfg, now)
    return (f"{s['title']}\n\n{s['detail']}".strip()
            + f"\n\nToday is {today(now)}. This is one step towards a goal: {goal['title']}"
            + "".join(f"\n- {k}: {val}" for k, val in (("The finish", goal["target"]), ("By", goal["due"]),
                                                       ("Where they started", goal["start"]), ("Why", goal["why"]),
                                                       ("So far", v["progress_words"])) if val)
            + ("\n\nWhat they told us:\n" + "\n".join(known) if known else "")
            + ("\n\nDone before this:\n" + "\n".join(done) if done else "")
            + "\n\nDo the whole step, not a plan for it, and hand back the finished thing: what you made or found, the file "
              "or link, and anything they must decide. This runs on its own and nobody is at the screen, so work with the tools "
              "you have rather than asking for another one. If you can save a file, save it in the workspace and name it. If you "
              "can't, hand back the finished text itself, in full. End with a line of its own: FINISHED when the whole step "
              "is done, or NOT FINISHED: and what is missing, when it isn't. A guess in place of what was asked for is not finished.")


#: A step's work that says of itself it didn't get done. Read from its own last line (the brief asks for one) or
#: its opening words. Plain code: a run that ends well isn't a finished step.
_NOT_DONE = re.compile(r"^\W*(this step|this|it|the step)\s+(isn't|is not|wasn't|was not|is only partly|isn't fully)\s+(done|finished|complete)"
                       r"|^\W*(i|we)\s+(couldn't|could not|wasn't able to|was not able to|was unable to|were unable to)\s+(do|finish|complete)\b", re.I)
_LAST = re.compile(r"^\W*(NOT FINISHED|FINISHED)\b[:.\s]*(.*)$")


def unfinished(said: str) -> str:
    """Why this work isn't the finished step, in its own words, or '' when it doesn't say so."""
    lines = [x.strip() for x in str(said or "").strip().splitlines() if x.strip()]
    if not lines:
        return ""
    m = _LAST.match(lines[-1])
    if m:
        return (m.group(2).strip() or "it said it isn't finished") if m.group(1) == "NOT FINISHED" else ""
    return lines[0].strip("*# ")[:300] if _NOT_DONE.search(lines[0]) else ""


def without_mark(said: str) -> str:
    """The work without its closing FINISHED line, which is for Bento and not for the person."""
    lines = str(said or "").rstrip().splitlines()
    return "\n".join(lines[:-1]).rstrip() if lines and re.match(r"^\W*FINISHED\W*$", lines[-1].strip()) else str(said or "")


# ---------------------------------------------------------------------------
# What the lead hears
# ---------------------------------------------------------------------------

# Something wanted with an end to it. Whole phrases: "I want to see the logs" is not a goal.
OUTCOME = re.compile(
    r"\b(my goal|a goal|goals?:|resolution|i want to (be able to|become|learn|lose|gain|save|run|earn|grow|launch|start|build up|"
    r"get (to|into|from|my|our|better|\d+)|reach|hit|finish|pass|quit|stop|write a book|find|raise|sell|double|publish)|"
    r"(help me|get me|get us) (to |there|reach|become|learn|lose|save|pass|grow|get )|"
    r"we (want|need) to (reach|grow|hit|launch|raise|double|sell|open|find))\b", re.I)
BY_WHEN = re.compile(
    r"\b(by|before|until|on|this|next|in|within|over)\s+(the\s+)?(end of\s+(the\s+)?)?((\d+|a|an|one|two|three|four|five|six|"
    r"nine|ten|twelve)\s+(days?|weeks?|months?|years?)|jan\w*|feb\w*|mar(ch)?|apr\w*|may|june?|july?|aug\w*|sep\w*|oct\w*|"
    r"nov\w*|dec\w*|year|month|quarter|summer|autumn|fall|winter|spring|christmas|new year|q[1-4]|20\d\d|"
    r"\d{1,2}(st|nd|rd|th)?\s+(of\s+)?(jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)\w*)\b", re.I)
SAYS_GOAL = re.compile(r"\b(my goals?|a goal|goals?:|set (up )?(me )?a goal|new goal|resolution)\b", re.I)


def looks_like_goal(message: str) -> bool:
    """A finish somebody wants to reach, over time. Both halves, or the word goal itself."""
    t = " ".join(str(message or "").split())[:1200]
    if SAYS_GOAL.search(t) and OUTCOME.search(t):
        return True
    return bool(OUTCOME.search(t) and BY_WHEN.search(t))


#: Somebody telling you what they did, or didn't.
DID = re.compile(r"\b(i|i've|i have|we|we've)( just| finally| already)? (did|done|ran|went|finished|wrote|made|called|sent|read|"
                 r"booked|signed|missed|skipped|got|paid|saved|lost|practised|practiced|met|didn't|couldn't|did not|could not)\b|^done\b", re.I)


def about(store, message: str, space_id: str = "") -> list[dict]:
    """The active goals a message touches: its words are in the goal or in a step of it."""
    want = _words(message)
    told = DID.search(message or "")            # they are saying what happened: one shared word is enough
    out = []
    for g in listing(store, "active"):
        if g["space_id"] and space_id and g["space_id"] != space_id:
            continue
        rows = steps(store, g["id"])
        mine = _words(g["title"] + " " + g["target"])
        near = _words(" ".join(s["title"] for s in rows if s["state"] == "todo"))
        if len(want & mine) >= 2 or (want & mine and want & near) or len(want & near) >= (1 if told else 2) \
                or (re.search(r"\bgoals?\b", message or "", re.I)):
            out.append(g)
    return out[:4]


def uses_note(cfg: dict, store, goal: dict, toolbox=None, prefix: str = "") -> str:
    """What the lead hears about the services this goal names (goaluses): which are connected, which the person
    has to put right. For the lead they are reached as every connected service is."""
    try:
        from . import goaluses
        mcp = getattr(toolbox, "mcp", None)
        rows = goaluses.of(cfg, store, goal, mcp.status() if mcp else None)
        note = goaluses.note(rows, prefix)
        if note and any(r["state"] == "ready" for r in rows):
            note += (f"\nYou reach a connected one with {prefix}find_tools and {prefix}use_connected_tool. Whoever on your team you hand this goal's work to "
                     "gets its tools too, so hand it on with the service named.")
        return ("\n" + note) if note else ""
    except Exception:                                                # noqa: BLE001
        return ""


def _no_mission(cfg: dict, store, g: dict, prefix: str) -> str:
    """Said when nothing works on a goal by itself, so "is it checking the trades?" is answered truly and a yes in chat starts it."""
    from . import goalwork
    try:
        if goalwork.mission(store, g["id"]) or g["state"] != "active":
            return ""
        o = goalwork.from_goal(cfg, store, g)
    except Exception:                                                # noqa: BLE001
        return ""
    return ("\nNO MISSION IS RUNNING ON THIS GOAL: Bento does its own steps of the plan, once each, and nothing watches or repeats anything. Never say or imply that something is being checked. "
            + (f"When they ask for something to be watched, checked or done day after day, or say yes to a mission, start one with {prefix}work_on_goal (they see a card first)." if o["people"] else ""))


def line(cfg: dict, store, message: str, conversation_id: str = "", space_id: str = "", prefix: str = "", toolbox=None) -> str:
    """What the lead hears about goals for this message, said before who does the work."""
    from . import goalguide
    ensure(store)
    from . import chatgoal
    wish = chatgoal.pending(store, conversation_id)                   # what they want sounds like a goal they keep: that is asked first
    if wish:
        return chatgoal.twin_line(store, conversation_id, wish)
    here = chatgoal.of(store, conversation_id)
    here = here if here and here["state"] in ("active", "paused") else None
    near = [here] if here else about(store, message, space_id)
    if near:
        out = ("\n\nTHIS IS ABOUT A GOAL THE PERSON KEEPS" + ("" if len(near) == 1 else " (one of these)") + ":\n"
               + "\n\n".join(text(_own_words(store, view(store, g, cfg, full=True))) for g in near[:2])
               + "".join("\nWhat their page shows them now, for " + g["title"] + ":\n" + goalguide.words(goalguide.focus(store, g)) for g in near[:1] if g["state"] == "active" and not from_outside(store, g["id"]))
               + "".join(uses_note(cfg, store, g, toolbox, prefix) for g in near[:1])
               + "".join(_no_mission(cfg, store, g, prefix) for g in near[:1])
               + "".join(chatgoal.waits_line(cfg, store, g, conversation_id) for g in near[:1] if here or len(near) == 1)
               + "\nHELP, don't assign. Never answer with a task and stop: do your part of it first and bring it ready to use. When something is theirs to "
                 "choose (a name, a language, a price), offer three or four real ones and say which you'd take and why. When they ask what you'd recommend, answer "
                 "with your pick in the first sentence, then record it as the answer if they agree. Do small thinking yourself: don't hand a question like that to somebody else. "
                 "End with the one thing that comes next, and who does it."
               + f"\nWhen they say what they did, how it went, or that something changed, record it with {prefix}goal_update "
                 f"in this same turn (done, move, skip, add, progress, answer), then say what is next. The plan is kept there, "
                 f"never in a file, a memory or a separate schedule. Change the finish or the date only when they ask.\n")
        return out
    if looks_like_goal(message):
        return ("\n\nTHIS IS A GOAL: something they want to reach over time. If they said what they want and not how (grow my money, get known), it is "
                "YOUR job to find the ways: ask at most two or three things only they can say, each with what you'd answer for them, then lay out two to four real, "
                "different ways with what each takes from them, what it could bring and what can go wrong, and say which you'd take. Plan the one they choose. When its steps are theirs to do, work out the plan, then KEEP it with "
                f"{prefix}goal_save, in this same turn. That is what puts today's step on their Home, their phone and their Brief, "
                "remembers what they did, and has you look at it every week. Do not make a schedule, a mission, a plan file, a "
                "calendar file or a memory for it: the goal is all of those, and they would be five places to look instead of one. "
                "Give it: a short title, the finish, the date, where they are now, and the steps. The first two weeks in detail, "
                "each with its date and one plain line of how; then checkpoints (kind \"checkpoint\") on the way that show whether "
                "it's working; later steps in broad strokes, because you will plan them when they get near. Steps are what THEY "
                "must do. What you or your team can do is a step of kind \"work\", with `by` naming the department or agent when "
                "you know who. A date is BY when: Bento starts its work as soon as what it needs is done, several at once, so nothing you can do yourself waits for tomorrow: say in `needs` which "
                "steps' results it can't do without, and in `only_on` why it must wait for its day, if it must. Something you need to know is kind \"question\": ask at most two, in the "
                "goal, and don't wait for the answer to make the plan. Look things up first when the plan depends on facts. Then "
                "answer in a few lines: the finish, what they do first and when, and what you will do. Don't repeat the whole plan: "
                "it is on the goal's page.\n")
    n = [g for g in listing(store, "active") if not g["space_id"] or not space_id or g["space_id"] == space_id]
    if not n:
        return ""
    rows = []
    for g in n[:5]:
        v = view(store, g, cfg)
        rows.append(f"- {g['title']}{' (' + v['left'] + ')' if v['left'] else ''}"
                    + (f": next, {v['next']['title']}{', ' + v['next']['when'] if v['next']['when'] else ''}" if v["next"] else ""))
    return ("\n\nTHE PERSON'S GOALS (kept in Bento; " + f"{prefix}goal_status has each plan, {prefix}goal_update records what "
            "they did or changes it):\n" + "\n".join(rows) + "\n")


TOOLS = ("goal_save", "goal_update", "goal_status")


# ---------------------------------------------------------------------------
# A plan from a sentence, for the page and for setup
# ---------------------------------------------------------------------------

DRAFT_SYSTEM = ("You turn something a person wants into a plan they can start today. You answer with one JSON object and "
                "nothing else.")


def draft_prompt(cfg: dict, store, said: str, start: str = "", due: str = "", now: float | None = None, answers=None, way: str = "") -> str:
    from . import company as companymod, goalguide
    d = today(now)
    who = []
    with contextlib.suppress(Exception):
        for c in companymod.companies(cfg):
            depts = [x["name"] for x in companymod.departments_of(cfg, store, c["id"]) if x.get("members")]
            who.append(f"- company {c['name']}: {_plain(c.get('about'), 120)}" + (f" (departments: {', '.join(depts)})" if depts else ""))
    with contextlib.suppress(Exception):
        who += [f"- agent {s['name']}: {_plain(s.get('soul'), 100)}" for s in store.list_subagents() if s.get("enabled") is not False][:12]
    return (f"Today is {d} ({dt.date.fromisoformat(d).strftime('%A')}). {goalguide.where(cfg)}{goalguide.said_so_far(said, start, due, answers, way)}\n"
            + ("\nWho can do parts of it for them:\n" + "\n".join(who) + "\n" if who else "")
            + ("\nTheir companies, with who is in them:\n" + goalguide.team_text(cfg, store) + "\n")
            + """
Answer with this JSON:
{"title": "short name of the goal, a verb first, no date in it",
 "target": "the finish in one short sentence, fifteen words at most, so clear that anybody could say whether it was reached",
 "due": "YYYY-MM-DD, or \\"\\" when they gave no date and none is implied",
 "start": "where they are now, from what they said, or \\"\\"",
 "why": "their reason, only if they said one, or \\"\\"",
 "unit": "what is counted, such as customers or km, or \\"\\"", "from": number or null, "to": number or null,
 "who": """ + goalguide.FIT_SHAPE + """,
 "steps": [{"kind": "step", "title": "Run 4 km, easy", "detail": "one plain line: how, and what good looks like", "due": "YYYY-MM-DD", "needs": [], "only_on": ""},
           {"kind": "work", "title": "Find three races that fit", "detail": "...", "due": "YYYY-MM-DD", "by": "researcher", "needs": [], "only_on": ""},
           {"kind": "checkpoint", "title": "Can you run 11 km comfortably?", "detail": "what to do if not", "due": "YYYY-MM-DD", "needs": ["Run 10 km, easy"], "only_on": ""},
           {"kind": "question", "title": "Any injury I should plan around?"}]}

Rules. Something happens TODAY: the first of the person's steps is small and is today unless the thing itself needs another day, and at least one "work" step needs nothing and starts now. Never spread out what could
be done sooner. The next two weeks are in detail, every step dated; after that only
checkpoints and broad steps, because the plan is looked at every week. Between 6 and 20 steps, on days that suit the thing.
"step" is only what needs the person: their hands, body, face, voice, sign-in, money or taste. "work" is what their AI agents can do for them (find out, compare,
name, write, design, build, watch); give it to somebody above when one fits, and never put on the person what an agent could do. "due" is by when, not a start: agents begin their
work as soon as they can, several at once. "needs" is the titles of the steps whose result it can't be done without, not whatever comes earlier; research and drafts seldom need any.
"only_on" is a few words on why it can't be done before its date even then (that day's session, an event), or "". A step that needs something made first
comes after the "work" that makes it: names are proposed before the account is opened, a text is written before it is posted. Judge "who" by what the goal needs and what those people do; use
their company's name exactly. One to three checkpoints. At most two
questions, only those whose answer changes the plan. A checkpoint's title is a question with a yes or no answer. Plain words,
no pep talk. If it touches health, money or the law, keep to widely accepted practice and say in a detail when to ask a professional.""")


def read_draft(reply: str, now: float | None = None) -> dict | None:
    """The JSON a model answered with, each field read alone, or None when there is no goal in it."""
    m = re.search(r"\{.*\}", str(reply or ""), re.S)
    if not m:
        return None
    try:
        raw = json.loads(m.group(0))
    except ValueError:
        return None
    if not isinstance(raw, dict) or not _plain(raw.get("title"), 120):
        return None
    rows, dropped = clean_plan(raw.get("steps"), now, 30)
    who = raw.get("who") if isinstance(raw.get("who"), dict) else {}
    return {"title": _plain(raw["title"], 120), "target": _plain(raw.get("target"), 300), "due": clean_day(raw.get("due")),
            "start": _plain(raw.get("start"), 160), "why": _para(raw.get("why"), 600), "unit": _plain(raw.get("unit"), 48),
            "from_n": _num(raw.get("from")), "to_n": _num(raw.get("to")), "company": _plain(raw.get("company") or who.get("company"), 60),
            "who_does": who, "plan": rows, "dropped": dropped}


def from_words(said: str, start: str = "", due: str = "") -> dict:
    """A goal with no plan yet, for a machine whose brain didn't answer: the person's own words."""
    t = re.sub(r"^\s*(i|we) (want|need|would like) to\s+|^\s*(help|get) (me|us)( to)?\s+", "", str(said or "").strip(), flags=re.I)
    first = re.split(r"(?<=[.!?])\s|\n", t, maxsplit=1)[0].rstrip(".!?")
    return {"title": _cap(_plain(first, 100)), "target": "", "due": clean_day(due), "start": _plain(start, 160), "why": "",
            "unit": "", "from_n": None, "to_n": None, "company": "", "plan": [], "dropped": []}


def _offer(cfg: dict, store, g: dict, rows: list[dict], now) -> dict | None:
    """What letting Bento start on it would be, beside the plan that is about to be kept."""
    from . import goalwork
    o = goalwork.from_goal(cfg, store, g, rows, now)
    return o if o["people"] and o["bento"] else None


def preview(cfg: dict, store, d: dict, now: float | None = None) -> dict:
    """What keeping a draft would make: which company, and who does each of Bento's steps. The
    same functions `create` runs, so the page shows what it will do."""
    rows, dropped = clean_plan(d.get("plan") or d.get("steps") or [], now)
    co = None
    if str(d.get("company") or "").lower() not in ("none", "-"):
        named = str(d.get("company") or "").strip()
        words_ = " ".join([str(d.get("title") or ""), str(d.get("target") or ""), str(d.get("why") or "")]
                          + [s["title"] for s in rows if s["kind"] == "work"])
        co = (company_for(cfg, store, words_, named) if named else None) or company_for(cfg, store, words_)
    from . import goalguide
    judged = goalguide.read_fit(cfg, d.get("who_does") or {}) if d.get("who_does") else None
    if judged and judged["verdict"] in ("new", "you") and not str(d.get("company") or "").strip():
        co = None                                    # judged on what they do: shared words are no reason to give it to somebody
    g = {"company": (co or {}).get("id") or ""}
    placed = [_place(cfg, store, g, s, dropped) for s in rows]
    return {**d, "due_words": day_words(d.get("due") or "", now) if d.get("due") else "",
            "company": (co or {}).get("name") or "none", "company_name": (co or {}).get("name") or "",
            "plan": [{**s, "when": when_words({**s, "state": "todo"}, now),
                      "owner_words": owner_words(s["owner"]) if s["kind"] == "work" else ""} for s in placed],
            "offer": _offer(cfg, store, {**d, **g}, placed, now), "fit": judged,
            "dropped": list(d.get("dropped") or []) + dropped}


def made(store, goal: dict) -> list[dict]:
    """What has been made in the goal's chat so far (chatmade's own record on each answer)."""
    from . import chatmade
    out, seen = [], set()
    if not goal.get("conversation_id"):
        return []
    with contextlib.suppress(Exception):
        for m in reversed(store.get_messages(goal["conversation_id"])):
            for it in chatmade.clean(((m.get("meta") or {}) if isinstance(m.get("meta"), dict) else {}).get("made")):
                key = json.dumps(it, sort_keys=True)
                if key not in seen:
                    seen.add(key)
                    out.append(it)
    return out[:12]


def chat_index(store) -> dict:
    """Which goal each conversation is the chat of, for Chat's Goals tab (chattabs) and the line over that chat:
    {conversation id: {id, title, state, far, words}}. Read from the goals themselves, never from a chat's title or space,
    so a chat is a goal's only because that goal opened it."""
    out: dict = {}
    for g in listing(store):
        if g.get("conversation_id"):
            out[g["conversation_id"]] = {"id": g["id"], "title": g["title"], "state": g["state"], "far": progress_words(g),
                                         "words": {"active": "", "paused": "Paused", "reached": "Reached", "dropped": "Let go"}.get(g["state"], "")}
    return out


def chat(store, gid: str) -> str:
    """The goal's own conversation, made the first time and opened again after."""
    g = get(store, gid)
    if not g:
        raise GoalError("that goal is no longer here")
    if g["conversation_id"]:
        with contextlib.suppress(Exception):
            if store.get_conversation(g["conversation_id"]):
                return g["conversation_id"]
    cid = store.create_conversation(g["title"], origin="user", space_id=g["space_id"] or "")
    store.db.execute("UPDATE goals SET conversation_id=? WHERE id=?", (cid, gid))
    store.db.commit()
    return cid


def hello(store, gid: str) -> None:
    """The first message in the chat of a goal kept from the app: what was kept and what comes
    next, from the rows. A goal kept in a chat already has the conversation that made it."""
    v = view(store, get(store, gid) or {}, None, full=True)
    cid = chat(store, gid)
    if store.get_messages(cid):
        return
    work = [s for s in v["steps"] if s["kind"] == "work"]
    said = [f"Your goal is kept: **{v['title']}**" + (f", by {v['due_words']}." if v["due"] else ".")]
    if v["next"] and v["next"]["kind"] != "work":
        said.append(f"Next is {v['next']['title']}" + (f", {v['next']['when']}" if v["next"]["when"] else "") + ". I'll bring it to you on the day.")
    if work:
        said.append("I'm doing " + _n(len(work), "step") + " of it: " + "; ".join(s["title"] for s in work[:4]) + ".")
    said += ["I'd like to know: " + q["title"] for q in v["questions"][:3]]
    if v["next"] and v["next"]["kind"] == "step":               # a check has nothing to get ready, and a step that waits isn't next
        said.append(f"I'm getting “{v['next']['title']}” ready for you now, so there is less left for you to do.")
    said.append("Tell me here when you've done something, or when something changes, and I'll change the plan.")
    store.add_message(cid, "assistant", "\n\n".join(said))


def starters(store, cfg: dict | None = None, now: float | None = None) -> list[str]:
    """What to say first in an empty chat: about the goals kept, or an invitation to have one."""
    out = []
    for g in listing(store, "active")[:2]:
        v = view(store, g, cfg, now)
        if v["next"] and v["next"]["due_now"] and v["next"]["kind"] == "step":
            out.append(f"I did it: {v['next']['title']}")
        out.append(f"How am I doing on “{g['title']}”, and what's next?")
    return out[:3]


def ledger(store, uid: str, action: str, g: dict | None, words: str, surface: str = "gui") -> None:
    """A person's change to a goal, on the record. The lead's go through the gate and have a row already."""
    with contextlib.suppress(Exception):
        store.audit_add(uid=uid or "", principal_kind="user", principal_id="", surface=surface, action=action,
                        resource=f"goal:{(g or {}).get('title') or ''}"[:200], effect="allow", rule="person",
                        reason=words[:300], outcome="ok")
