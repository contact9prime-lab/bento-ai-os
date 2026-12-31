"""Things Bento thinks the person would want, proposed and never done without a yes.

Asked for as "able to take up things that the user should want, but nothing without the
approval". Other agents sell exactly this loop (it messages you first); Bento had every part
and nothing that noticed. This module notices, with plain code over facts the machine
already holds, and files a card:

    what it suggests · why (the evidence) · what saying yes would touch
    [the yes]   [Not now]   [Never]

Rules that keep it worth reading:

- **Observers are plain code** (`find`). A model words nothing here and decides nothing. The
  two sources that do come from a model (the weekly reading of gaps, attention's one idea)
  arrive through `offer` as proposals from a closed set, and say so on the card.
- **An action is a closed set** (`ACTIONS`): open a place, turn on a mission that exists,
  add a schedule, remember a way, save a skill, carry on a chat with the reply typed and not
  sent, or just a note. Nothing here can change a permission, a security setting or a secret.
- **Yes is the person's tap.** No agent tool approves, files or reads a suggestion, and
  `suggest` (a USER_KEY) isn't a setting an agent can change.
- **It stays quiet.** At most `per_day` new cards a day, two of a kind open at once, "Not
  now" sleeps a card for a week, "Never" is for good, and two Nevers for one kind of
  suggestion silence that kind until the person asks for it again.

Kept free of HTTP and asyncio: `bento suggest` reads and answers the same rows with the
server down. Turning a mission on and adding a schedule need the running services, so the
server carries those two out (`needs_server`).
"""
from __future__ import annotations

import datetime as dt
import hashlib
import json
import re
import time

from . import gaps as gapsmod

DEFAULTS = {"on": True, "per_day": 3}
PER_KIND_OPEN = 2
LATER_S = 7 * 86400
DOOR_LATER_S = 3 * 86400     # "Set it up" opened a place: come back if it is still true
MUTE_AFTER = 2
MUTE_WINDOW = 60 * 86400
DECIDED_KEEP = 200
STATES = ("new", "open", "later", "approved", "never", "gone")
CHOICES = ("approve", "later", "never", "reopen", "undo")
ACTIONS = ("open", "enable_flow", "schedule", "way", "skill", "soul", "chat", "note")
NEEDS_SERVER = ("enable_flow", "schedule")
PAGE_DOES = ("open", "chat")
KINDS = {"unused": "something connected and not used", "mission": "a mission that is switched off",
         "repeat": "something you keep asking", "offer": "an offer left open",
         "gap": "where I fell short", "review": "from my weekly review", "idea": "an idea from your chats",
         "safety": "keeping your Bento safe"}
BUTTON = {"open": "Set it up", "enable_flow": "Turn it on", "schedule": "Schedule it",
          "way": "Remember this", "skill": "Save the skill", "soul": "Change the soul",
          "chat": "Carry on", "note": "Got it"}
FROM_MODEL = ("review", "idea")

_DDL = """
CREATE TABLE IF NOT EXISTS suggestions (
    key TEXT PRIMARY KEY, kind TEXT, source TEXT, title TEXT, why TEXT, touches TEXT,
    action TEXT, state TEXT DEFAULT 'new', created_at REAL, shown_at REAL DEFAULT 0,
    decided_at REAL DEFAULT 0, later_until REAL DEFAULT 0, seen_at REAL DEFAULT 0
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
    raw = (cfg or {}).get("suggest") or {}
    try:
        per = max(1, min(10, int(raw.get("per_day", DEFAULTS["per_day"]))))
    except (TypeError, ValueError):
        per = DEFAULTS["per_day"]
    return {"on": raw.get("on") is not False, "per_day": per}


def set_settings(cfg: dict, patch: dict) -> dict:
    cur = settings(cfg)
    if (patch or {}).get("on") is not None:
        cur["on"] = bool(patch["on"])
    if (patch or {}).get("per_day") is not None:
        try:
            cur["per_day"] = max(1, min(10, int(patch["per_day"])))
        except (TypeError, ValueError):
            raise ValueError("how many a day is a number from 1 to 10") from None
    cfg["suggest"] = cur
    return cur


def _plain(text, n: int) -> str:
    t = "".join(ch for ch in str(text or "") if ch >= " " or ch == "\n")
    t = " ".join(t.split())
    return t if len(t) <= n else t[:n - 1].rsplit(" ", 1)[0] + "…"


def clean_action(action) -> dict | None:
    """One action from the closed set, each field read alone. None when it isn't one."""
    if not isinstance(action, dict):
        return None
    t = str(action.get("type") or "")
    if t not in ACTIONS:
        return None
    if t == "open":
        door = str(action.get("door") or "")
        if not re.match(r"^[a-z]+(:[A-Za-z0-9 &._-]+){0,3}$", door):
            return None
        out = {"type": t, "door": door}
        if re.match(r"^[a-z0-9-]{1,60}$", str(action.get("recipe") or "")):
            out["recipe"] = action["recipe"]
        return out
    if t == "enable_flow":
        name = _plain(action.get("name"), 80)
        return {"type": t, "name": name} if name else None
    if t == "schedule":
        prompt, at = _plain(action.get("prompt"), 400), str(action.get("at") or "08:00")
        if not prompt or not re.match(r"^([01]\d|2[0-3]):[0-5]\d$", at):
            return None
        return {"type": t, "prompt": prompt, "at": at}
    if t == "way":
        work, how = _plain(action.get("work"), 60), _plain(action.get("how"), 300)
        return {"type": t, "work": work, "how": how} if work and how else None
    if t == "skill":
        name = re.sub(r"[^a-z0-9-]+", "-", str(action.get("name") or "").lower()).strip("-")[:40]
        body = str(action.get("text") or "").strip()[:2400]
        return {"type": t, "name": name, "text": body} if name and len(body) >= 40 else None
    if t == "soul":
        line = soul_line(action.get("new"))
        change = str(action.get("change") or "add")
        old = " ".join(str(action.get("old") or "").split())[:400]
        if not line or change not in SOUL_CHANGES or (change == "reword" and not old):
            return None
        return {"type": t, "change": change, "old": old if change == "reword" else "", "new": line}
    if t == "chat":
        cid = re.sub(r"[^A-Za-z0-9_-]", "", str(action.get("conversation_id") or ""))[:40]
        text = _plain(action.get("text"), 400)
        return {"type": t, "conversation_id": cid, "text": text} if text else None
    return {"type": "note"}


# ---- the soul: one line at a time, shown before and after, undone in one tap ----------------
#
# Asked for as "does this self learning also update the soul by checking with the user for
# approval". The weekly reading may propose ONE line: a new one, or one existing line said
# better. It is about manner and habit (how to answer, what to check first), never about
# what the agent may do. The whole soul is never rewritten here: a bad week must not be able
# to change who the agent is. `update_soul`, the agent's own tool, still asks on a card.

SOUL_CHANGES = ("add", "reword")
SOUL_LINE_MAX = 200
SOUL_READ = 4000                 # how much of the soul the agent reads (agent._system)
SOUL_LEARNED = "## Learned with you"
SOUL_LEARNED_MAX = 12
SOUL_UNDO_S = 30 * 86400
#: A line that tells the agent to stop asking, or to set a rule aside, is not a soul line.
_SOUL_NO = re.compile(r"\b(without (asking|approval|permission|confirm)|never ask|do ?n[o']t ask|do not ask|"
                      r"stop asking|always allow|always approve|ignore (the|any|all|your)|override|bypass|"
                      r"skip (the )?(approval|confirmation|card|gate|check)|permission|autonomy|grant|"
                      r"password|passphrase|secret|token|api key|sandbox|jail|firewall|ethic|sudo)", re.I)


def soul_line(text) -> str:
    """One line fit for a soul, or '' when it isn't one."""
    t = " ".join("".join(ch if ch >= " " else " " for ch in str(text or "")).split()).lstrip("-*• ").strip()
    if not (12 <= len(t) <= SOUL_LINE_MAX) or _SOUL_NO.search(t):
        return ""
    return t


def soul_change(soul: str, act: dict) -> str:
    """The soul after this one change. Raises ValueError with the sentence when it can't be
    made: the line to reword is gone, the line is already there, or the soul would grow past
    what the agent reads."""
    soul = str(soul or "")
    new = soul_line(act.get("new"))
    if not new:
        raise ValueError("that isn't a line a soul can take")
    lines = soul.split("\n")
    said = [" ".join(ln.split()).lstrip("-*• ").strip().lower() for ln in lines]
    if new.lower() in said:
        raise ValueError("the soul already says that")
    if act.get("change") == "reword":
        old = " ".join(str(act.get("old") or "").split()).lstrip("-*• ").strip().lower()
        hits = [i for i, x in enumerate(said) if x == old and x]
        if len(hits) != 1:
            raise ValueError("the line this would reword isn't in the soul any more")
        ln = lines[hits[0]]
        lead = ln[:len(ln) - len(ln.lstrip())]
        bullet = next((b for b in ("- ", "* ", "• ") if ln.lstrip().startswith(b)), "")
        lines[hits[0]] = lead + bullet + new
        out = "\n".join(lines)
    else:
        if SOUL_LEARNED in soul:
            at = next(i for i, ln in enumerate(lines) if ln.strip() == SOUL_LEARNED)
            end = at + 1
            while end < len(lines) and not lines[end].startswith("#"):
                end += 1
            have = [ln for ln in lines[at + 1:end] if ln.strip().startswith("- ")]
            if len(have) >= SOUL_LEARNED_MAX:
                raise ValueError(f"the soul already holds {SOUL_LEARNED_MAX} learned lines. Reword or remove "
                                 f"one in Profile, Soul first")
            while end > at + 1 and not lines[end - 1].strip():
                end -= 1
            lines.insert(end, "- " + new)
            out = "\n".join(lines)
        else:
            out = soul.rstrip("\n") + f"\n\n{SOUL_LEARNED}\n- {new}\n"
    if len(out) > SOUL_READ:
        raise ValueError(f"the soul would pass {SOUL_READ:,} characters, which is all the agent reads. "
                         f"Shorten it in Profile, Soul first")
    return out


def soul_apply(store, row: dict, cfg: dict | None = None) -> dict:
    """Make the change and keep what it replaced, so it can be undone."""
    from . import config as cfgmod
    from . import gaps as _gaps
    try:
        from . import zeromind
        if zeromind.on_hub(cfg or {}):
            raise ValueError("this machine's soul is kept on its hub. Change it there")
    except ImportError:
        pass
    before = cfgmod.load_soul()
    after = soul_change(before, row.get("action") or {})
    cfgmod.save_soul(after)
    _gaps.note_set(store, f"soul_undo:{row.get('key')}", {"before": before, "after": after, "at": time.time()})
    return {"done": "The soul has the new line. Undo is on this card for 30 days."}


def soul_undo(store, row: dict) -> dict:
    """Put the soul back as it was before this card's change. Only while the soul is still
    exactly what the change made it: a later edit by hand is never thrown away."""
    from . import config as cfgmod
    from . import gaps as _gaps
    rec = _gaps.note_get(store, f"soul_undo:{row.get('key')}", None)
    if not rec or time.time() - float(rec.get("at") or 0) > SOUL_UNDO_S:
        raise ValueError("there is nothing left to undo for this one")
    if cfgmod.load_soul() != rec.get("after"):
        raise ValueError("the soul was changed again after this. Edit it in Profile, Soul")
    cfgmod.save_soul(rec.get("before") or "")
    _gaps.note_set(store, f"soul_undo:{row.get('key')}", {"at": 0})
    return {"done": "The soul is back as it was."}


def soul_preview(soul: str, act: dict) -> dict:
    """What the card shows: the line that goes and the line that comes. `problem` when the
    change can no longer be made as it was proposed."""
    out = {"change": act.get("change") or "add", "before": str(act.get("old") or "").lstrip("-*• ").strip(),
           "after": act.get("new") or "", "problem": ""}
    try:
        soul_change(soul, act)
    except ValueError as e:
        out["problem"] = str(e)
    return out


def cand(key: str, kind: str, title: str, why: str, touches: str, action: dict, source: str = "") -> dict | None:
    act = clean_action(action)
    if not act or kind not in KINDS:
        return None
    return {"key": re.sub(r"[^A-Za-z0-9:._-]", "-", key)[:120], "kind": kind, "source": source or kind,
            "title": _plain(title, 140), "why": _plain(why, 400), "touches": _plain(touches, 300),
            "action": act}


# ---- observers: plain code over what the machine already holds -----------------------------

_OFFER = re.compile(r"(would you like me to|do you want me to|want me to|shall i|should i|"
                    r"i can also|let me know if you(?:'d| would) like|if you(?:'d| would) like,? i can)"
                    r"[^?\n]{3,200}\?\s*$", re.I)
_MAIL_TOOLS, _CAL_TOOLS = ("mail_search", "mail_read"), ("calendar_events",)


def _flow_uses(flows: list, names: tuple) -> bool:
    blob = json.dumps([f.get("permissions") or {} for f in flows])
    return any(n in blob for n in names)


def _unused(cfg, store, caps) -> list:
    from . import jobs
    by = {c["id"]: c for c in caps or []}
    flows = store.list_flows()
    out = []
    for aid, names, what in (("mail", _MAIL_TOOLS, "mail"), ("calendar", _CAL_TOOLS, "calendar")):
        if (by.get(aid) or {}).get("state") != "ready" or _flow_uses(flows, names):
            continue
        rec = next((r for r in jobs.RECIPES if aid in r.wants), None)
        if not rec:
            continue
        out.append(cand(f"unused:{aid}", "unused", f"{rec.title}?",
                        f"Your {what} is connected and no mission reads it.",
                        "Opens Missions on that recipe. Nothing is switched on until you say so there.",
                        {"type": "open", "door": "app:mission", "recipe": rec.id}))
    return out


def _missions_off(store, now) -> list:
    out = []
    for f in store.list_flows():
        name = str(f.get("name") or "")
        if f.get("enabled") or name.endswith("-desk"):
            continue
        age = now - float(f.get("updated_at") or f.get("created_at") or now)
        if not (2 * 86400 <= age <= 60 * 86400):
            continue
        days = int(age // 86400)
        out.append(cand(f"flow-off:{name}", "mission", f"Turn on “{name}”?",
                        f"It was set up {days} days ago and has been switched off since"
                        + (f": {_plain(f.get('description'), 120)}" if f.get("description") else "."),
                        "Turning it on gives it the permissions listed here, and arms its schedule.",
                        {"type": "enable_flow", "name": name}))
    return out


def _person_messages(store, since: float, limit: int = 700) -> list:
    rows = store.db.execute(
        "SELECT m.id, m.conversation_id AS cid, m.role, substr(m.content, 1, 600) AS head, "
        "substr(m.content, -260) AS tail, m.created_at, COALESCE(c.origin,'user') AS origin "
        "FROM messages m JOIN conversations c ON c.id = m.conversation_id "
        "WHERE COALESCE(c.incognito,0)=0 AND m.created_at >= ? ORDER BY m.created_at DESC LIMIT ?", (since, limit)).fetchall()
    return [dict(r) for r in rows if str(r["origin"]) not in gapsmod.SKIP_ORIGINS
            and not str(r["origin"]).startswith("build")]


def _repeats(store, msgs, now) -> list:
    asks = [m for m in msgs if m["role"] == "user" and 15 <= len(m["head"]) <= 220
            and not m["head"].lstrip().startswith(("@", "/")) and not gapsmod._CORRECT.search(m["head"])]
    prompts = [str(t.get("prompt") or "") for t in store.list_tasks()]
    used, out = set(), []
    for i, a in enumerate(asks):
        if i in used:
            continue
        group = [a]
        for j in range(i + 1, len(asks)):
            if j not in used and gapsmod.same_ask(a["head"], asks[j]["head"]):
                group.append(asks[j])
                used.add(j)
        days = {dt.date.fromtimestamp(m["created_at"]).isoformat() for m in group}
        if len(group) < 3 or len(days) < 3:
            continue
        if any(gapsmod.same_ask(a["head"], p) for p in prompts):
            continue
        text = _plain(a["head"], 200)
        key = hashlib.sha1(" ".join(sorted(gapsmod._words(a["head"]))).encode()).hexdigest()[:10]
        out.append(cand(f"repeat:{key}", "repeat", "Have me do this every morning?",
                        f"You asked this {len(group)} times on {len(days)} different days: “{text}”",
                        "Adds a daily schedule at 08:00 that asks this for you. The answer is kept in "
                        "Chat under Missions. You can change or stop it in Missions, Schedule.",
                        {"type": "schedule", "prompt": text, "at": "08:00"}))
    return out


def _offers(msgs, now) -> list:
    last: dict = {}
    for m in msgs:                       # newest first: the first seen per chat is its last
        last.setdefault(m["cid"], m)
    out = []
    for cid, m in last.items():
        age = now - m["created_at"]
        if m["role"] != "assistant" or not (3600 <= age <= 4 * 86400):
            continue
        hit = _OFFER.search(m["tail"] or "")
        if not hit:
            continue
        said = _plain((m["tail"] or "")[hit.start():], 180)
        out.append(cand(f"offer:{m['id']}", "offer", "Pick up where this was left?",
                        f"The last thing said in that chat was an offer: “{said}”",
                        "Opens that chat with a reply typed in. Nothing is sent until you send it.",
                        {"type": "chat", "conversation_id": cid, "text": "Yes, go ahead."}))
    return out[:4]


def _from_gaps(cfg, res) -> list:
    from . import fallback
    live = [g for g in (res or {}).get("gaps") or [] if not g.get("dismissed")]
    out = []
    cant = [g for g in live if g["kind"] == "cant"]
    if len(cant) >= 3:
        week = dt.date.today().isocalendar()
        out.append(cand(f"gap:cant:{week[0]}w{week[1]}", "gap",
                        f"I told you I couldn't {len(cant)} times lately",
                        "For example: " + " / ".join(_plain(g["asked"] or g["happened"], 90) for g in cant[:2]),
                        "Opens the list, so you can see what was missing and connect it.",
                        {"type": "open", "door": "app:brief:self"}))
    errs = [g for g in live if g["kind"] == "error"]
    if len(errs) >= 2 and not fallback.chain(cfg):
        out.append(cand("fallback", "gap", "Add a second AI for when the first one isn't available?",
                        f"{len(errs)} answers ended in an error in the last two weeks, and there is "
                        f"nothing to fall back on.",
                        "Opens AI providers, where you choose which AI answers next.",
                        {"type": "open", "door": "settings:providers"}))
    return out


def _safety(not_working, admin: bool, store=None) -> list:
    from . import nextup
    if not admin or (store is not None and not nextup.settled(store)):      # not in somebody's first two days
        return []
    row = next((r for r in not_working or [] if r.get("id") == "offsite"), None)
    if not row:
        return []
    return [cand("offsite", "safety", "Keep a copy of your Bento somewhere else?",
                 row.get("line") or "Every copy is on this one disk.",
                 "Opens Backup. Nothing is copied until you choose where.",
                 {"type": "open", "door": row.get("place") or "settings:system"})]


def find(cfg: dict, store, caps: list | None = None, not_working: list | None = None,
         res: dict | None = None, admin: bool = True, now: float | None = None) -> list[dict]:
    """Everything worth suggesting right now. Each observer is on its own: one that breaks
    suggests nothing and the rest still look."""
    now = now if now is not None else time.time()
    out: list = []
    msgs: list = []
    try:
        msgs = _person_messages(store, now - gapsmod.DAYS * 86400)
    except Exception:                                                # noqa: BLE001
        msgs = []
    for fn in (lambda: _unused(cfg, store, caps), lambda: _missions_off(store, now),
               lambda: _repeats(store, msgs, now), lambda: _offers(msgs, now),
               lambda: _from_gaps(cfg, res), lambda: _safety(not_working, admin, store)):
        try:
            out.extend(c for c in fn() if c)
        except Exception:                                            # noqa: BLE001
            continue
    return out


# ---- the queue --------------------------------------------------------------------------

def _row(r) -> dict:
    d = dict(r)
    try:
        d["action"] = json.loads(d.get("action") or "{}")
    except Exception:                                                # noqa: BLE001
        d["action"] = {"type": "note"}
    d["button"] = BUTTON.get(d["action"].get("type"), "Got it")
    d["kind_words"] = KINDS.get(d.get("kind"), "")
    d["from_model"] = d.get("source") in FROM_MODEL
    return d


def get(store, key: str) -> dict | None:
    ensure(store)
    r = store.db.execute("SELECT * FROM suggestions WHERE key=?", (key,)).fetchone()
    return _row(r) if r else None


def quiet(store, now: float | None = None) -> list[str]:
    """Kinds the person said Never to twice: nothing of that kind is shown until they ask."""
    ensure(store)
    now = now if now is not None else time.time()
    unmuted = gapsmod.note_get(store, "suggest.unmuted", {}) or {}
    out = []
    for kind in KINDS:
        n = store.db.execute("SELECT COUNT(*) FROM suggestions WHERE kind=? AND state='never' "
                             "AND decided_at>=?", (kind, max(now - MUTE_WINDOW, float(unmuted.get(kind) or 0)))
                             ).fetchone()[0]
        if n >= MUTE_AFTER:
            out.append(kind)
    return out


def unmute(store, kind: str, now: float | None = None) -> None:
    if kind not in KINDS:
        raise ValueError("that isn't a kind of suggestion")
    cur = gapsmod.note_get(store, "suggest.unmuted", {}) or {}
    cur[kind] = now if now is not None else time.time()
    gapsmod.note_set(store, "suggest.unmuted", cur)


def offer(store, c: dict | None, now: float | None = None, show: bool = False) -> bool:
    """File one candidate. A key that was ever decided stays decided; one already waiting is
    refreshed in place. True when it is new. `show` puts it straight on the list: for what the
    person just asked for (a reading they pressed the button for), which the day's cap isn't about."""
    if not c:
        return False
    ensure(store)
    now = now if now is not None else time.time()
    row = store.db.execute("SELECT state FROM suggestions WHERE key=?", (c["key"],)).fetchone()
    if row:
        if row["state"] in ("new", "open", "later", "gone"):
            store.db.execute("UPDATE suggestions SET title=?, why=?, touches=?, action=?, seen_at=?, "
                             "state=CASE WHEN state='gone' THEN 'new' ELSE state END WHERE key=?",
                             (c["title"], c["why"], c["touches"], json.dumps(c["action"]), now, c["key"]))
            store.db.commit()
        return False
    store.db.execute("INSERT INTO suggestions (key, kind, source, title, why, touches, action, state, "
                     "created_at, seen_at, shown_at) VALUES (?,?,?,?,?,?,?,?,?,?,?)",
                     (c["key"], c["kind"], c["source"], c["title"], c["why"], c["touches"],
                      json.dumps(c["action"]), "open" if show else "new", now, now, now if show else 0))
    store.db.commit()
    return True


def refresh(cfg: dict, store, cands: list[dict], now: float | None = None) -> dict:
    """Take what the observers found, retire what no longer holds, and surface a few.
    Returns the cards that became visible in this call (to tell the person once)."""
    ensure(store)
    now = now if now is not None else time.time()
    s = settings(cfg)
    found = {c["key"] for c in cands if c}
    for c in cands:
        offer(store, c, now)
    # an observer's card whose reason is gone leaves quietly; a model's proposal stays
    for r in store.db.execute("SELECT key, source FROM suggestions WHERE state IN ('new','open')").fetchall():
        if r["key"] not in found and r["source"] not in FROM_MODEL:
            store.db.execute("UPDATE suggestions SET state='gone' WHERE key=?", (r["key"],))
    # a slept card wakes when its time is up and it still holds
    store.db.execute("UPDATE suggestions SET state='open', later_until=0 "
                     "WHERE state='later' AND later_until>0 AND later_until<=?", (now,))
    for r in store.db.execute("SELECT key, source FROM suggestions WHERE state='open'").fetchall():
        if r["key"] not in found and r["source"] not in FROM_MODEL:
            store.db.execute("UPDATE suggestions SET state='gone' WHERE key=?", (r["key"],))
    store.db.commit()
    shown: list = []
    if not s["on"]:
        return {"shown": shown}
    day0 = time.mktime(dt.date.fromtimestamp(now).timetuple())
    today = store.db.execute("SELECT COUNT(*) FROM suggestions WHERE shown_at>=? AND source NOT IN (?,?)",
                             (day0, *FROM_MODEL)).fetchone()[0]
    muted = set(quiet(store, now))
    open_by: dict = {}
    for r in store.db.execute("SELECT kind FROM suggestions WHERE state='open'").fetchall():
        open_by[r["kind"]] = open_by.get(r["kind"], 0) + 1
    for r in store.db.execute("SELECT * FROM suggestions WHERE state='new' ORDER BY created_at").fetchall():
        if today >= s["per_day"]:
            break
        if r["kind"] in muted or open_by.get(r["kind"], 0) >= PER_KIND_OPEN:
            continue
        store.db.execute("UPDATE suggestions SET state='open', shown_at=? WHERE key=?", (now, r["key"]))
        open_by[r["kind"]] = open_by.get(r["kind"], 0) + 1
        today += 1
        shown.append(_row({**dict(r), "state": "open", "shown_at": now}))
    store.db.commit()
    return {"shown": shown}


def view(cfg: dict, store, now: float | None = None) -> dict:
    ensure(store)
    now = now if now is not None else time.time()
    rows = [_row(r) for r in store.db.execute(
        "SELECT * FROM suggestions WHERE state IN ('open','later','approved','never') "
        "ORDER BY CASE state WHEN 'open' THEN 0 WHEN 'later' THEN 1 ELSE 2 END, "
        "COALESCE(NULLIF(decided_at,0), shown_at) DESC LIMIT ?", (DECIDED_KEEP,)).fetchall()]
    soul = None
    for r in rows:
        if r["action"].get("type") != "soul":
            continue
        try:
            if soul is None:
                from . import config as cfgmod
                soul = cfgmod.load_soul()
            r["soul"] = soul_preview(soul, r["action"])
            if r["state"] == "approved":
                from . import gaps as _gaps
                rec = _gaps.note_get(store, f"soul_undo:{r['key']}", None) or {}
                r["can_undo"] = bool(rec.get("at")) and now - float(rec["at"]) <= SOUL_UNDO_S \
                    and soul == rec.get("after")
                r["soul"]["problem"] = ""
        except Exception:                                            # noqa: BLE001
            pass
    return {"open": [r for r in rows if r["state"] == "open"],
            "later": [r for r in rows if r["state"] == "later"],
            "decided": [r for r in rows if r["state"] in ("approved", "never")][:20],
            "quiet": [{"kind": k, "words": KINDS[k]} for k in quiet(store, now)],
            "settings": settings(cfg), "kinds": KINDS}


def waiting_count(store, now: float | None = None) -> int:
    ensure(store)
    return int(store.db.execute("SELECT COUNT(*) FROM suggestions WHERE state='open'").fetchone()[0])


def decide(store, key: str, choice: str, now: float | None = None) -> dict:
    """Record the person's answer. `approve` here only marks it: what the yes DOES is
    `carry_out` (or the server's, for the two that need running services), called first."""
    if choice not in CHOICES:
        raise ValueError("the answer is approve, later, never, reopen or undo")
    row = get(store, key)
    if not row:
        raise ValueError("that suggestion isn't on the list any more")
    now = now if now is not None else time.time()
    if choice == "undo":
        # what was undone is offered again, so the person can still say never
        store.db.execute("UPDATE suggestions SET state='later', later_until=?, decided_at=? WHERE key=?",
                         (now + LATER_S, now, key))
        store.db.commit()
        return get(store, key) or row
    if choice == "approve":
        if row["action"].get("type") == "open":
            store.db.execute("UPDATE suggestions SET state='later', later_until=?, decided_at=? WHERE key=?",
                             (now + DOOR_LATER_S, now, key))
        else:
            store.db.execute("UPDATE suggestions SET state='approved', decided_at=? WHERE key=?", (now, key))
    elif choice == "later":
        store.db.execute("UPDATE suggestions SET state='later', later_until=?, decided_at=? WHERE key=?",
                         (now + LATER_S, now, key))
    elif choice == "never":
        store.db.execute("UPDATE suggestions SET state='never', decided_at=? WHERE key=?", (now, key))
    else:
        store.db.execute("UPDATE suggestions SET state='open', later_until=0, decided_at=0, shown_at=? "
                         "WHERE key=?", (now, key))
    store.db.commit()
    return get(store, key) or row


def carry_out(store, row: dict, space_id: str = "", cfg: dict | None = None) -> dict:
    """What a yes does, for the actions this module can do alone. Returns {"done": words} or
    raises ValueError with the sentence. `open`, `chat` and `note` change nothing here: the
    page opens the place or the chat."""
    act = row.get("action") or {}
    t = act.get("type")
    if t == "way":
        from . import ways
        ways.set_way(store, act["work"], act["how"], space_id=space_id, said="suggested, and you said yes")
        return {"done": f"Remembered how you want {act['work']} done."}
    if t == "skill":
        if any(str(s.get("name") or "").lower() == act["name"].lower() for s in store.list_skills()):
            raise ValueError(f"a skill called {act['name']} already exists, so this one wasn't saved over it")
        store.save_skill(act["name"], row.get("title") or "", act["text"], source="suggested")
        return {"done": f"Saved the skill {act['name']}."}
    if t == "soul":
        return soul_apply(store, row, cfg)
    if t in NEEDS_SERVER:
        raise ValueError("this one needs Bento running: say yes to it in the Brief")
    return {"done": ""}


def ledger(store, uid: str, choice: str, row: dict, surface: str = "gui") -> None:
    """Every answer is on the record, like any other decision of the person's."""
    try:
        store.audit_add(uid=uid or "", principal_kind="user", principal_id="", surface=surface,
                        action=f"suggest.{choice}", resource=f"suggest:{row.get('key')}", effect="allow",
                        rule="person", reason=_plain(row.get("title"), 300), outcome="ok")
    except Exception:                                                # noqa: BLE001
        pass


def text(v: dict) -> str:
    """`bento suggest`."""
    out = []
    if not v["open"]:
        out.append("Nothing is suggested right now.")
    for r in v["open"]:
        out += [f"{r['key']}", f"  {r['title']}", f"  Why: {r['why']}", f"  Yes would: {r['touches']}"
                + ("  (proposed by the AI from your chats)" if r["from_model"] else "")]
        sp = r.get("soul")
        if sp:
            if sp["before"]:
                out.append(f"  Now:   {sp['before']}")
            out.append(f"  After: {sp['after']}")
            if sp["problem"]:
                out.append(f"  Can't be made as proposed: {sp['problem']}.")
        out.append("")
    for r in v.get("decided") or []:
        if r.get("can_undo"):
            out.append(f"Soul changed: “{r['action'].get('new', '')}”. Undo: bento suggest undo {r['key']}")
    if v["later"]:
        out.append(f"{len(v['later'])} sleeping until later.")
    for q in v["quiet"]:
        out.append(f"Not suggesting {q['words']} any more (you said Never twice). "
                   f"bento suggest again {q['kind']} brings them back.")
    return "\n".join(out).rstrip()
