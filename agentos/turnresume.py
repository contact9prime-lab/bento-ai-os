"""A chat turn the server stopped under carries on when it starts again.

Reported as "whenever the conversation is going on and the server restarts, there's no point
to start that conversation again: Bento should pick it up". A turn ran in memory only, so a
restart (an update, a crash, the laptop closing) left the question in the chat with nothing
under it, and the person had to notice and ask again.

Each account's home keeps one small file of the turns running now (`OPEN`): written when a
turn starts, removed when it ends, or when the person stops it. A turn the server stopped under
leaves its line there. At the next start the line is read and the turn runs again in the same
chat, told that the server restarted while it worked, so it checks before doing a step twice.

Three limits keep that safe:
  - only a turn that started within `MAX_AGE` seconds: a question from yesterday carried on
    by surprise is worse than one that waits to be asked again;
  - once (`TRIES`): a turn that brings the server down every time must not do it forever;
  - only while the question is still the last thing in the chat: a reply that was saved, or a
    new message the person sent, means there is nothing left to pick up.

Kept free of HTTP and asyncio, like jobs.py: the server calls it.
"""
from __future__ import annotations

import json
import os
import time
from pathlib import Path

OPEN = ".open-turns.json"
MAX_AGE = 30 * 60
TRIES = 1
# What a turn needs to run again. Pictures stay on the saved message; the run reads them
# from there, so a marker never holds a photo.
KEEP = ("text", "model", "surface", "origin", "context", "stage_at", "uid", "space_id")

NOTE = ("Bento restarted while you were answering this message, so your answer was cut off. "
        "Carry on from where you were. Some steps of it may already have happened (a file "
        "written, a message sent, a hand-over started): check before doing one again, and "
        "say in one line that you are carrying on after a restart.")


def _path(home) -> Path:
    return Path(home) / OPEN


def _read(home) -> dict:
    try:
        got = json.loads(_path(home).read_text())
        return got if isinstance(got, dict) else {}
    except (OSError, ValueError):
        return {}


def _write(home, rows: dict) -> None:
    p = _path(home)
    if not rows:
        try:
            p.unlink()
        except OSError:
            pass
        return
    tmp = p.with_name(p.name + ".tmp")
    try:
        tmp.write_text(json.dumps(rows))
        os.chmod(tmp, 0o600)
        os.replace(tmp, p)
    except OSError:
        pass


def mark(home, cid: str, data: dict, now: float | None = None) -> None:
    """A turn started in this chat. A turn run again after a restart keeps its count."""
    if not cid:
        return
    rows = _read(home)
    was = rows.get(cid) or {}
    keep = {k: data.get(k) for k in KEEP if data.get(k) not in (None, "")}
    again = bool(data.get("_resumed") and was)
    rows[cid] = {"data": keep, "started": was.get("started") if again else (now or time.time()),
                 "tries": int(was.get("tries") or 0) if again else 0}
    _write(home, rows)


def clear(home, cid: str) -> None:
    """The turn ended, or the person stopped it."""
    rows = _read(home)
    if rows.pop(cid, None) is not None:
        _write(home, rows)


def take(home, last_role_of, now: float | None = None) -> tuple[list[dict], list[dict]]:
    """The turns to run again here, and the ones left alone with why.

    `last_role_of(cid)` answers the role of the newest message in that chat ('' when the chat
    is gone). Every line is removed from the file or counted as tried, so a start that dies
    again does not loop."""
    now = now or time.time()
    rows = _read(home)
    go, skipped = [], []
    for cid, row in list(rows.items()):
        data = dict((row or {}).get("data") or {})
        age = now - float((row or {}).get("started") or 0)
        tries = int((row or {}).get("tries") or 0)
        why = ""
        if age > MAX_AGE:
            why = f"it started {int(age // 60)} minutes before the restart"
        elif tries >= TRIES:
            why = "it was already carried on once after a restart"
        else:
            try:
                role = last_role_of(cid)
            except Exception:                                   # noqa: BLE001
                role = ""
            if not role:
                why = "the chat is gone"
            elif role != "user":
                why = "its answer was saved before the restart"
        if why:
            rows.pop(cid, None)
            skipped.append({"cid": cid, "why": why, "text": str(data.get("text") or "")[:80]})
            continue
        rows[cid] = {**row, "tries": tries + 1}
        go.append({"cid": cid, "data": data})
    _write(home, rows)
    return go, skipped
