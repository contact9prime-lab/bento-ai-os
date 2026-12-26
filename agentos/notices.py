"""Every other notice Bento gives, for the person's Telegram and WhatsApp.

Asked for as "make sure that all the notifications on the channels are taken care of as well", after goals and
missions got there (goalnews.py). A schedule's answer, a finished app, a message from a linked team, a machine
asking to join and an update were a toast on the desktop: with nobody at it, they were said to nobody.

- **One seam.** `from_event` is asked once in each of the server's broadcasts, as web push is, and reads a closed
  set of events. An agent's `notify` tool is the one other door (`note`). A feature never messages a phone itself.
- **It only files.** What, when and whether it is sent is goalnews.due: the same grid of kinds and channels, the
  same quiet night, hourly limit, mute and claim before sending.
- **Not twice, and not to somebody who is there.** Work somebody waited for on a screen isn't repeated on their
  phone (`here`), nor is what the schedule's own agent already sent there, nor what goalnews reads for itself.
- **What isn't here has its own door**: approvals, security, alarms, sign-in walls and the scheduled Brief.
- **Whose words.** `own` is false for what a page, an app or another team may have written, and the agent that
  reads the reply is then told only that something was said (goalnews.heard), never the words.

Free of HTTP and asyncio. GUI: Settings → Channels → What Bento tells you. TUI: `bento channels news`.
"""
from __future__ import annotations

import contextlib
import contextvars
import json
import time

KEEP_S = 3 * 86400
LONG_TURN_S = 60.0          # a shorter answer has somebody waiting at it (the push notices' own number)
NOTE_HOUR = 4               # one agent's or app's notes in an hour; more are put together
CHAT_ROLL_S = 300           # a person on a linked team writing several lines is one message
#: Schedules that speak each time. One that runs every few minutes speaks through its own `notify` or send.
CLOCK = ("daily", "weekdays", "weekly", "once")

EVENTS = frozenset({"task_finished", "turn_end", "build_done", "build_error", "project_done", "big", "team_message", "team_link_request", "pool",
                    "provision", "update", "zero_behind", "self", "quarantined", "train", "arena", "model_pull"})
#: True for the whole computer: on one with accounts its admins hear it.
MACHINE = frozenset({"update", "pool", "provision", "team_link_request", "model_pull"})

SCHEMA = """
CREATE TABLE IF NOT EXISTS phone_notices (
    ident TEXT PRIMARY KEY, kind TEXT, ref TEXT DEFAULT '', of_ TEXT DEFAULT '', mark TEXT DEFAULT '', text TEXT DEFAULT '',
    at REAL, own INTEGER DEFAULT 1, roll REAL DEFAULT 0, hour INTEGER DEFAULT 0, skip TEXT DEFAULT '[]'
);
"""
_READY: set = set()
#: Which app is calling, set by the server around an app's own call: an agent's is netwatch.ORIGIN.
FROM: contextvars.ContextVar = contextvars.ContextVar("notice_from", default=None)
#: The server's own sender, set when it is running: (title, message, kind) -> the channels it goes to.
PHONES = None


def ensure(store) -> None:
    key = (str(getattr(store, "path", "")), id(store.db))
    if key not in _READY:
        store.db.executescript(SCHEMA)
        store.db.commit()
        _READY.add(key)


def _plain(v, n: int, lines: bool = False) -> str:
    from . import brand, goalnews
    return brand.words(goalnews._plain(v, n, lines))


def make(ident: str, kind: str, ref: str, of: str, text: str, mark: str = "▲", own: bool = True, roll: float = 0, hour: int = 0, skip=()) -> dict:
    return {"ident": ident[:200], "kind": kind, "ref": ref[:140], "of": _plain(of, 90) or "Bento", "mark": mark, "text": _plain(text, 1200, True), "own": own,
            "roll": roll, "hour": hour, "skip": list(skip)}


def file(store, n: dict, now: float | None = None) -> bool:
    """Keep one for the phones. False when this very thing was kept before."""
    ensure(store)
    now = time.time() if now is None else now
    got = store.db.execute("INSERT OR IGNORE INTO phone_notices (ident, kind, ref, of_, mark, text, at, own, roll, hour, skip) VALUES (?,?,?,?,?,?,?,?,?,?,?)",
                           (n["ident"], n["kind"], n["ref"], n["of"], n["mark"], n["text"], now, int(n["own"]), n["roll"], n["hour"], json.dumps(n["skip"]))).rowcount
    store.db.execute("DELETE FROM phone_notices WHERE at<?", (now - KEEP_S,))
    store.db.commit()
    return got > 0


def rows(store, since: float) -> list[dict]:
    """What was filed since then, in goalnews' shape."""
    ensure(store)
    out = []
    for r in store.db.execute("SELECT * FROM phone_notices WHERE at>? ORDER BY at", (since,)).fetchall():
        out.append({"ident": "notice:" + r["ident"], "kind": r["kind"], "refs": [r["ref"] or "bento:"], "of": r["of_"], "mark": r["mark"], "title": "", "text": r["text"],
                    "at": r["at"], "item": "", "opts": [], "urgent": False, "run": "", "own": bool(r["own"]), "notice": True, "roll": r["roll"], "hour": r["hour"],
                    "skip": json.loads(r["skip"] or "[]")})
    return out


# -- what an event says -------------------------------------------------------------------------

def _sent_itself(store, cid: str) -> list:
    """The channels the schedule's own agent already messaged in that conversation."""
    got = set()
    with contextlib.suppress(Exception):
        for r in store.db.execute("SELECT DISTINCT resource FROM audit WHERE conversation_id=? AND outcome='ok' AND (resource LIKE 'tool:telegram_send%' "
                                  "OR resource LIKE 'tool:whatsapp_send%' OR resource LIKE 'tool:notify%')", (cid,)).fetchall():
            name = str(r["resource"])[5:]
            got |= {"telegram", "whatsapp"} if name.startswith("notify") else {name.partition("_")[0]}
    return sorted(got)


def _task(ev: dict, store) -> dict | None:
    if ev.get("run_id") or not ev.get("conversation_id"):
        return None                                    # a mission's run is goalnews' to tell; nothing ran at all otherwise
    tid = str(ev.get("task_id") or "")
    r = store.db.execute("SELECT prompt, result, status FROM task_runs WHERE task_id=? AND conversation_id=? ORDER BY started_at DESC LIMIT 1", (tid, ev["conversation_id"])).fetchone()
    t = next((x for x in store.list_tasks() if x["id"] == tid), {})
    text = str((r["result"] if r else "") or ev.get("result") or "")
    bad = text.startswith("[error]") or bool(r and r["status"] == "failed")
    if not bad and (ev.get("every") not in CLOCK or t.get("app_id") or not text.strip()):
        return None
    of = (r["prompt"] if r else "") or t.get("prompt") or "Something you scheduled"
    return make(f"task:{ev['conversation_id']}", "trouble" if bad else "done", "task:" + tid, of,
                "It didn’t work. " + text[7:].strip() if text.startswith("[error]") else text, "⏱", own=False,
                roll=0 if ev.get("every") in CLOCK else 7200, skip=_sent_itself(store, ev["conversation_id"]))


def _turn(ev: dict, store) -> dict | None:
    if float(ev.get("seconds") or 0) < LONG_TURN_S or ev.get("background") or not ev.get("message_id"):
        return None
    cid = str(ev.get("conversation_id") or "")
    conv = store.get_conversation(cid) or {}
    if str(conv.get("channel_ref") or "") or conv.get("origin") in ("telegram", "whatsapp", "kiosk", "zero"):
        return None
    m = store.db.execute("SELECT content, meta FROM messages WHERE id=?", (ev["message_id"],)).fetchone()
    if not m or not str(m["content"] or "").strip() or '"stopped": true' in str(m["meta"] or ""):
        return None
    return make(f"turn:{ev['message_id']}", "done", "chat:" + cid, conv.get("title") or "Your question", str(m["content"]), "💬", own=False)


def _provision(ev: dict) -> dict | None:
    k, name = ev.get("kind"), _plain(ev.get("name"), 60) or "A machine"
    why = _plain(ev.get("error"), 200) or "it stopped"
    said = {"new": ("people", f"{name} turned on and waits to be set up. Settings → Network has it."),
            "device": ("people", f"{name} joined your network without Bento. Settings → Network can install it."),
            "enabled": ("bento", f"{name} was set up with your key."), "failed": ("trouble", f"{name} couldn’t be set up: {why}"),
            "installed": ("bento", f"Bento is installed on {name}."), "install_failed": ("trouble", f"Bento couldn’t be installed on {name}: {why}")}.get(k)
    return make(f"machine:{k}:{ev.get('fp') or ev.get('ip') or name}:{time.strftime('%Y%m%d')}", said[0], "machine:" + name, "Your machines", said[1], "🖥", own=False) if said else None


def from_event(ev: dict, store, here: bool = False) -> dict | None:
    """The notice an event is worth, or None. `here`: a Bento page is in front of the person now, so what a page
    already shows them isn't repeated. The words are Bento's or the work's own, plain text, and cut to size."""
    t = ev.get("type")
    if t not in EVENTS:
        return None
    if t == "task_finished":
        return _task(ev, store)
    if t == "update":
        if not ev.get("update_available"):
            return None
        n = int(ev.get("behind") or 0)
        what = f"Bento {_plain(ev.get('latest') or ev.get('current'), 20)} is ready" + (f", with {n} change{'' if n == 1 else 's'}" if n else "") + "."
        return make(f"update:{ev.get('mark') or ev.get('latest')}", "bento", "bento:update", "An update", what + " Settings → System → Update installs it.", "⬆️")
    if t == "quarantined":
        if ev.get("kind") != "permission":
            return None                                # said by the notify beside it (server._announce_quarantine)
        return make(f"held:{ev.get('id')}", "trouble", "bento:held", "One permission is on hold", f"{_plain(ev.get('label'), 120)}: {_plain(ev.get('reason'), 200)}. "
                    "Permissions → Quarantine lets it go.", "⏸", own=False)
    if t == "self":
        got = [_plain(s.get("title"), 120) for s in ev.get("suggested") or [] if isinstance(s, dict)]
        keys = "-".join(str(s.get("key")) for s in ev.get("suggested") or [] if isinstance(s, dict))
        return make("suggest:" + keys, "bento", "bento:suggest", "A suggestion", "\n".join(got) + "\nIt’s in your Brief, under Suggested.", "💡") if got else None
    if t == "zero_behind":
        return make(f"behind:{ev.get('label')}:{ev.get('hub')}", "bento", "machine:" + str(ev.get("label")), "Your machines",
                    f"{_plain(ev.get('peer') or ev.get('label'), 60)} runs {_plain(ev.get('version'), 20)}, this one {_plain(ev.get('hub'), 20)}. Settings → Network updates it.", "🖥")
    if here:
        return None
    if t == "turn_end":
        return _turn(ev, store)
    if t == "build_done":
        return make(f"app:{ev.get('app_id')}:{int(time.time() // 60)}", "done", "app:" + str(ev.get("app_id") or ""), _plain(ev.get("name"), 60) or "Your app", "It’s built, and you can open it.", "📦")
    if t == "build_error":
        said = str(ev.get("message") or "")
        return None if "cancel" in said.lower() or "already running" in said else make(
            f"build:{int(time.time() // 60)}", "trouble", "app:" + str(ev.get("app_id") or ""), "Your app isn’t finished", _plain(said, 300) + "\nApp Studio has it.", "📦", own=False)
    if t == "project_done":
        name = _plain(ev.get("name"), 60) or "Your project"
        return make(f"project:{name}:{int(time.time() // 60)}", "done" if ev.get("ok") else "trouble", "project:" + name, name,
                    "It’s set up. Its chat has the first questions." if ev.get("ok") else "It couldn’t be set up. " + _plain(ev.get("error"), 200), "🧱")
    if t == "big":
        b = ev.get("big") or {}
        if b.get("state") != "ready" or str((store.get_conversation(b.get("conversation_id") or "") or {}).get("channel_ref") or ""):
            return None
        return make(f"big:{b.get('id')}", "done", "big:" + str(b.get("id")), _plain(b.get("question"), 90) or "Your picture", "It’s drawn. Open the Stage to see it BIG.", "🎬")
    if t == "team_message":
        if ev.get("dir") == "out":
            return None
        who = _plain(ev.get("sender"), 40) or "Somebody"
        return make(f"team:{ev.get('id')}", "people", "team:" + str(ev.get("link") or ev.get("label") or ""), who + (f", {_plain(ev.get('link') or ev.get('label'), 40)}" if ev.get("link") or ev.get("label") else ""),
                    f"“{_plain(ev.get('text'), 400, True)}”\nAnswer in Team Chat.", "👤", own=False, roll=CHAT_ROLL_S)
    if t == "team_link_request":
        return make(f"link:{ev.get('id')}", "people", "bento:link", "Somebody wants to link teams", f"{_plain(ev.get('name'), 60)} asks. Check the code and answer on a Bento screen.", "🔗", own=False)
    if t == "pool":
        return make(f"pool:{ev.get('name')}:{int(time.time() // 3600)}", "people", "bento:pool", "Your community", f"{_plain(ev.get('name'), 60) or 'A machine'} asks to join. Settings → Network lets it in.",
                    "🖥", own=False) if ev.get("kind") == "pool_request" else None
    if t == "provision":
        return _provision(ev)
    if t == "train":
        ok = {"done": True, "ready": True, "failed": False}.get(str(ev.get("status") or ev.get("state") or ""))
        return None if ok is None else make(f"train:{ev.get('id')}:{ok}", "done" if ok else "trouble", "train:" + str(ev.get("id")), "Your model", "The training is finished. Train shows how it did."
                                            if ok else "The training stopped. Train says why.", "🧠")
    if t == "arena":
        return make(f"arena:{ev.get('id')}", "done", "arena:" + str(ev.get("id")), "The Arena", "Every contender is finished. The Arena has what each one did.", "🏟") if ev.get("done") else None
    if t == "model_pull" and ev.get("done"):
        bad = str(ev.get("status") or "").startswith("error")
        return make(f"model:{ev.get('name')}:{int(time.time() // 60)}", "trouble" if bad else "done", "bento:model", _plain(ev.get("name"), 60),
                    "It couldn’t be downloaded: " + _plain(str(ev.get("status"))[6:], 200) if bad else "It’s downloaded and ready.", "🧠")
    return None


def note(title: str, message: str, who: dict | None = None, kind: str = "note") -> dict:
    """What somebody asked to be shown with the notify tool. `who` is netwatch.ORIGIN's reading of the agent, or an app's."""
    who = who or {}
    pk, pid = str(who.get("principal_kind") or ""), str(who.get("principal_id") or "")
    if kind != "note":
        ref, by = "bento:self", ""
    elif pk == "app":
        ref, by = "app:" + pid, _plain(who.get("name"), 40) or "An app"
    elif pk == "subagent":
        ref, by = "agent:" + pid, _plain(pid, 40)
    else:
        ref, by = "agent:main", ""
    body = (_plain(message, 900, True) or "") + (f"\nFrom {by}" if by else "")
    return make(f"note:{ref}:{int(time.time() * 1000)}", kind, ref, title or "A note", body.strip() or "It has nothing more to say.", "🔔", own=False, hour=NOTE_HOUR)
