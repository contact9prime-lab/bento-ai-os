"""The next important thing, and a plan for it that is ready before anybody asks.

Asked for as "it needs that intuitiveness to guess the next important thing and start planning".
Bento did what it was told and stopped: an app was made and the screen went back to an empty
desktop, a project was set up and sat there with a list of tabs.

Two halves, and only the second one asks an AI:

- `candidates` is plain code over records that exist: a project with no first version, a site
  that is built and only on this computer, a goal with no plan, something made that nobody has
  opened, a machine that has work on it and no copy anywhere else. Each has a weight, and the
  heaviest is THE next thing. It is one answer, drawn the same on Home, at the end of a build and
  on the thing's own page.
- `think` asks the machine's brain, with no tools, what would make the thing somebody just
  finished better, and for a plan of two to five steps. Once per finished piece of work, at most
  `PER_DAY` a day, kept in `<home>/next.json`. It fills a candidate in; it can't add an action.

**Nothing here is ever carried out by itself.** Start sends the plan as the person's own message to
the chat the thing was made in, where every step passes the gate as usual. Not now puts it away for
three days, Never for good. No agent tool reads or answers any of it. The switch is `next.think`
(Settings, a USER_KEY).

GUI and SUI: Home, a finished work (28-workboard.js), a project and an app. TUI: `bento next`.
No HTTP and no asyncio but `think`, which awaits the brain.
"""
from __future__ import annotations

import contextlib
import json
import os
import re
import time
from pathlib import Path

LATER_S = 3 * 86400
PER_DAY = 6
KEEP = 60
MAX_STEPS = 5


def _plain(v, n: int) -> str:
    from .teamlink import plain
    return " ".join(plain(str(v or "")).split())[:n]


def settings(cfg: dict) -> dict:
    n = (cfg or {}).get("next")
    return {"think": not (isinstance(n, dict) and n.get("think") is False)}


# ---------------------------------------------------------------------------
# What is kept: the drafted plans, and what the person put away
# ---------------------------------------------------------------------------

def _path(home) -> Path:
    return Path(home) / "next.json"


def load(home) -> dict:
    try:
        d = json.loads(_path(home).read_text())
    except Exception:                                                # noqa: BLE001
        d = {}
    return {"plans": d.get("plans") if isinstance(d.get("plans"), dict) else {},
            "away": d.get("away") if isinstance(d.get("away"), dict) else {},
            "asked": [t for t in d.get("asked") or [] if isinstance(t, (int, float))][-40:]}


def _save(home, d: dict) -> None:
    d["plans"] = dict(sorted(d["plans"].items(), key=lambda kv: kv[1].get("at") or 0)[-KEEP:])
    p = _path(home)
    with contextlib.suppress(OSError):
        tmp = p.with_suffix(".tmp")
        with os.fdopen(os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600), "w") as f:
            json.dump(d, f)
        os.replace(tmp, p)


def put_away(home, key: str, never: bool = False, now: float | None = None) -> None:
    d = load(home)
    d["away"][str(key)[:120]] = -1 if never else (now if now is not None else time.time()) + LATER_S
    _save(home, d)


# ---------------------------------------------------------------------------
# The candidates
# ---------------------------------------------------------------------------

def row(key: str, weight: int, title: str, why: str, about: dict, steps: list | None = None, ask: str = "",
        go: str = "", button: str = "Start") -> dict:
    """`ask` is what Start says for the person, in the thing's own chat; `go` is a place it opens
    instead (setup, a page). `steps` is [{what, who}]: who is `you` or `bento`."""
    return {"key": key, "weight": weight, "title": title, "why": why, "about": about,
            "steps": [{"what": s, "who": "bento"} if isinstance(s, str) else s for s in steps or []],
            "ask": ask, "go": go, "button": button, "by": "bento"}


def _projects(cfg, store) -> list[dict]:
    from . import projects as pm
    out = []
    for p in pm.load_all():
        about = {"kind": "project", "id": p["name"], "name": p.get("title") or p["name"], "cid": next(
            (c for c in p.get("chats") or [] if isinstance(c, str)), "")}
        name, key = about["name"], f"project:{p['name']}:"
        said = _said_in(store, about["cid"])
        k = pm.kind_of(p)
        built = pm.site_folder(cfg, p) is not None or _has_work(cfg, p)
        if not said and p.get("intake"):
            out.append(row(key + "intake", 90, f"Answer {name}'s questions",
                           "A few answers now save a rebuild later: who it's for, what it should say, whose pictures.",
                           about, [{"what": "Answer the questions in its chat", "who": "you"},
                                   "Build the first version from your answers",
                                   {"what": "Look at it and say what to change", "who": "you"}],
                           go="project-chat", button="Answer them"))
        elif not built:
            out.append(row(key + "first", 80, f"Build the first version of {name}",
                           "It has a team and a plan, and nothing to look at yet.", about,
                           ["Work out the parts", "Build each part", "Check it on a phone and a desktop",
                            {"what": "Look at it and say what to change", "who": "you"}],
                           ask=f"Build the first version of {name} now, from what you know about it. "
                               "Show me the plan of its parts as you go."))
        elif k.get("preview") and not _online(cfg, store, p):
            out.append(row(key + "online", 70, f"Put {name} online",
                           "It's built, and only this computer can see it.", about,
                           ["Check it one last time", {"what": "Pick where it lives and sign in once", "who": "you"},
                            "Put it there", "Send you the address"],
                           ask=f"{name} is built. Help me put it online: find the simplest place for it, "
                               "tell me the one thing I have to do, and do the rest."))
    return out


def _said_in(store, cid: str) -> int:
    if not cid:
        return 0
    with contextlib.suppress(Exception):
        return store.db.execute("SELECT count(*) c FROM messages WHERE conversation_id=? AND role='user'", (cid,)).fetchone()["c"]
    return 0


def _has_work(cfg, p: dict) -> bool:
    """Something was committed after the starting files."""
    from . import projects as pm
    with contextlib.suppress(Exception):
        return int(pm.git(pm.folder_of(cfg, p), "rev-list", "--count", "HEAD").strip() or 0) > 1
    return False


def _online(cfg, store, p: dict) -> bool:
    """A deploy that went through, read from the ledger: a Netlify or Render tool that worked."""
    with contextlib.suppress(Exception):
        r = store.db.execute("SELECT 1 FROM audit WHERE action='mcp.use' AND outcome='ok' AND ts>=? AND "
                             "(resource LIKE '%netlify%deploy%' OR resource LIKE '%render%' OR resource LIKE '%vercel%') LIMIT 1",
                             (p.get("created") or 0,)).fetchone()
        return bool(r)
    return False


def _goals(cfg, store) -> list[dict]:
    from . import goals as gm, goalwork
    out = []
    for g in gm.listing(store, "active"):
        rows = gm.steps(store, g["id"])
        about = {"kind": "goal", "id": g["id"], "name": g["title"], "cid": ""}
        if not [s for s in rows if s["kind"] != "question"]:
            out.append(row(f"goal:{g['id']}:plan", 65, f"Make a plan for “{g['title']}”",
                           "It has a finish and no steps, so nothing brings it to you.", about,
                           ["Work out the steps and their dates", {"what": "Say what doesn't suit you", "who": "you"},
                            "Bring you each one on its day"],
                           ask=f"Make a plan for my goal “{g['title']}”, with dates."))
        elif g["id"] not in goalwork.looked_after(store) and goalwork.share(rows)["worth"]:
            n = goalwork.share(rows)["bento"]
            out.append(row(f"goal:{g['id']}:start", 69, f"Let Bento get on with “{g['title']}”",
                           f"{n} of the steps left {'is' if n == 1 else 'are'} Bento's to do. It can work through them by itself and bring you yours.", about,
                           ["Study what has to be known first", "Do its steps one at a time, and see what each one did", "Bring you your steps on their day",
                            {"what": "Say yes before anything is sent or spent", "who": "you"}], go="goal-start", button="Look and start"))
    return out


#: Where pressing Start only opens a page the person still has to finish. The offer is there until that is done.
STAYS = ("mission-new", "goal-start")


def _company(cfg, store) -> list[dict]:
    """The open company says what it is for, and nothing is working on that."""
    from . import pursuit
    c = pursuit.for_company(cfg, store)
    if not c:
        return []
    return [row(f"mission:company:{c['id']}", 68, f"Let {c['name']} work on what it's for",
                f"It's for: {c['objective']} Its people can work on that by themselves, one step at a time.",
                {"kind": "mission", "id": c["id"], "name": c["name"], "cid": "", "say": c["objective"]},
                [{"what": "Check the goal and its limits", "who": "you"}, "Get ready and pick the first step",
                 "Do it, see if it worked, and pick the next", {"what": "Say yes before anything is sent or spent", "who": "you"}],
                go="mission-new", button="Set it up")]


def _made(home, news: list[dict]) -> list[dict]:
    """The thing just finished: what would make it better, from the plan drafted ahead."""
    out, plans = [], load(home)["plans"]
    for w in news[:4]:
        key = work_key(w)
        p = plans.get(key)
        if p and p.get("title"):
            about = about_work(w)
            out.append({**row(key, 60 if p.get("strong") else 50, p["title"], p["why"], about, p["steps"], ask=p["ask"]), "by": "ai"})
    return out


def work_key(w: dict) -> str:
    return f"work:{w.get('app_id') or w.get('id')}:{int(w.get('ended') or 0)}"


def about_work(w: dict) -> dict:
    app = w.get("app_id") or next((m.get("id") for m in w.get("made") or [] if m.get("kind") == "app"), "")
    return {"kind": "app" if app else "chat", "id": app or w.get("cid") or w.get("id"), "name": w.get("title") or "",
            "cid": w.get("cid") or ""}


SETTLED_S = 2 * 86400


def settled(store, now: float | None = None) -> bool:
    """Has this account been here a couple of days? A question about buckets and standbys three minutes after
    somebody arrived covered the goal they were in the middle of making."""
    with contextlib.suppress(Exception):
        first = store.db.execute("SELECT min(created_at) m FROM conversations").fetchone()["m"]
        return first is not None and (now or time.time()) - float(first) > SETTLED_S
    return False


def _machine(cfg, store, made_any: bool, admin: bool, extra: dict) -> list[dict]:
    """The steps setup no longer asks, each once it is worth something (onboarding.py)."""
    out, m = [], {"kind": "machine", "id": "", "name": "", "cid": ""}
    if not extra.get("brain", True):
        out.append(row("machine:brain", 100, "Give Bento a brain", "It can't answer or make anything until it has one.",
                       m, go="setup:model", button="Choose one"))
    if made_any and admin:
        from . import fallback
        o = fallback.offer(cfg)
        if o:
            out.append(row("machine:backup-brain", 38, f"Let {o['words']} carry on when {o['main']} can't",
                           f"{o['main']} has a usage limit. When it's reached, your chats and missions would wait. {o['words']} is here too and could do the work until it's back.",
                           {**m, "kind": "brain", "id": o["executor"]}, go="brain-backup", button="Yes, let it"))
    if made_any and not extra.get("phone"):
        out.append(row("machine:phone", 40, "Have this on your phone",
                       "Ask from anywhere, and say yes to a step without walking back to this screen.", m,
                       [{"what": "Pick Telegram, WhatsApp or the web app", "who": "you"}, {"what": "Scan or paste one thing", "who": "you"}],
                       go="setup:channel", button="Set it up"))
    if made_any and admin and extra.get("offsite") is False and settled(store):
        out.append(row("machine:copy", 35, "Keep a copy somewhere else",
                       "What you've made is on this disk only.", m,
                       [{"what": "Pick a cloud standby, a bucket or a file on another disk", "who": "you"}, "Keep it up to date"],
                       go="setup:copy", button="Choose where"))
    return out


def candidates(cfg: dict, store, news: list[dict] | None = None, admin: bool = True, extra: dict | None = None,
               now: float | None = None) -> list[dict]:
    """Every next thing there is, heaviest first, without what was put away."""
    home, news, extra = Path(store.path).parent, news or [], extra or {}
    t = now if now is not None else time.time()
    rows: list[dict] = []
    apps = 0
    with contextlib.suppress(Exception):
        apps = store.db.execute("SELECT count(*) c FROM user_apps").fetchone()["c"]
    for part in (lambda: _projects(cfg, store), lambda: _goals(cfg, store), lambda: _company(cfg, store), lambda: _made(home, news),
                 lambda: _machine(cfg, store, bool(apps or news), admin, extra)):
        with contextlib.suppress(Exception):             # one part that can't be read is one part missing
            rows += part()
    kept = load(home)
    plans = kept["plans"]
    out = []
    for r in rows:
        until = kept["away"].get(r["key"], 0)
        if until == -1 or until > t:
            continue
        p = plans.get(r["key"])
        if p and p.get("steps") and r["by"] == "bento" and r["ask"]:
            r = {**r, "steps": p["steps"], "ask": p.get("ask") or r["ask"], "by": "ai"}
        out.append(r)
    return sorted(out, key=lambda r: -r["weight"])


# ---------------------------------------------------------------------------
# Thinking ahead
# ---------------------------------------------------------------------------

SYSTEM = ("You are the planner inside a personal assistant called Bento. Something was just finished for a person. "
          "Say the ONE next thing that would matter most to them, and a short plan for it. Think about what they are "
          "really after, not about polishing. Never suggest anything about passwords, permissions, security settings, "
          "payments or sending messages to other people. Answer with JSON only: "
          '{"title": "up to 8 words, starts with a verb", "why": "one short sentence about what it gives them", '
          '"steps": [{"what": "up to 10 words", "who": "bento" or "you"}], '
          '"ask": "the message the person would send to start it, one or two plain sentences", '
          '"matters": 1 to 5}')
_NO = re.compile(r"password|passcode|permission|credential|api key|secret|autonomy|sandbox|firewall|payment|credit card", re.I)


def prompt_for(facts: dict) -> str:
    from .agent import fence
    lines = [f"{k}: {v}" for k, v in facts.items() if v]
    return "What was just finished:\n" + fence("the record of the work", "\n".join(lines)[:6000]) + "\n\nThe next thing, as JSON."


def read_plan(text: str) -> dict | None:
    """The answer, field by field. None when it isn't one, or touches what a plan may not."""
    m = re.search(r"\{.*\}", str(text or ""), re.S)
    try:
        d = json.loads(m.group(0)) if m else {}
    except ValueError:
        return None
    if not isinstance(d, dict):
        return None
    title, why, ask = _plain(d.get("title"), 70), _plain(d.get("why"), 160), _plain(d.get("ask"), 400)
    steps = []
    for s in d.get("steps") or []:
        s = {"what": s} if isinstance(s, str) else s
        what = _plain((s or {}).get("what"), 90) if isinstance(s, dict) else ""
        if what and len(steps) < MAX_STEPS:
            steps.append({"what": what, "who": "you" if str(s.get("who") or "").lower().startswith("y") else "bento"})
    if not title or not ask or len(steps) < 2 or _NO.search(" ".join([title, why, ask] + [s["what"] for s in steps])):
        return None
    try:
        strong = int(d.get("matters") or 0) >= 4
    except (TypeError, ValueError):
        strong = False
    return {"title": title, "why": why, "steps": steps, "ask": ask, "strong": strong}


def may_think(cfg: dict, home, key: str, now: float | None = None) -> bool:
    if not settings(cfg)["think"]:
        return False
    d, t = load(home), now if now is not None else time.time()
    return key not in d["plans"] and sum(t - a < 86400 for a in d["asked"]) < PER_DAY


async def think(cfg: dict, toolbox, home, key: str, facts: dict) -> dict | None:
    """Draft the plan for one finished thing. Counted before it is asked, so a brain that fails
    can't be asked forever."""
    from . import executors
    from .policy import Principal
    d = load(home)
    d["asked"].append(time.time())
    _save(home, d)
    text, _who, why = await executors.ask_fenced(
        cfg, toolbox, [{"role": "system", "content": SYSTEM}, {"role": "user", "content": prompt_for(facts)}],
        principal=Principal("system", "nextup"), timeout=120)
    got = read_plan(text)
    d = load(home)
    d["plans"][key] = {**(got or {"title": "", "why": why or "nothing usable came back", "steps": [], "ask": ""}), "at": time.time()}
    _save(home, d)
    return got


def words(rows: list[dict]) -> str:
    if not rows:
        return "Nothing pressing. Ask for anything."
    out = []
    for i, r in enumerate(rows[:3]):
        out.append(("Next: " if not i else "Then: ") + r["title"] + f"\n      {r['why']}")
        out += [f"      {n}. {s['what']}" + (" (you)" if s["who"] == "you" else "") for n, s in enumerate(r["steps"], 1)] if not i else []
    return "\n".join(out)
