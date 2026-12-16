"""What the person adds while a turn works, handed to whoever is working on it now.

Reported with a screenshot: the lead on Codex had handed work to a department, two specialists
were talking, and "use INDmoney for the datasource" sat under UP NEXT as "queued". "I should
also be able to immediately send my message to the agent loop as well with additional
information as that may be important."

A message sent into a busy chat had three fates, by brain: the built-in lead decided at its next
step whether it belonged to the run; Claude Code read it between steps; every other CLI left it
queued until the turn was over. And in all three the people actually working, the specialists a
hand-over started, never heard it, while the lead sat inside that hand-over for minutes.

So a note can be put here for a chat, and every agent working for that chat reads it at its own
next step: the built-in loop between steps (`Agent._take_asides`), an agent on a CLI with the
answer to its next Bento tool call (`mcpbridge.handle`). Three rules:

- **Only the person's own words, for their own chat.** The server puts a note here from a
  message the chat's owner sent into it; nothing else writes one. It is not outside content.
- **`for` says who reads it.** "lead": the person's own agent only, which is what a message
  sent mid-run means by default (a CLI lead that cannot read its input mid-run gets it this
  way). "all": the person pressed Send now, so the specialists working for the chat read it
  too. Nothing sends a note to specialists without that press: an unrelated new request would
  derail work that is half done.
- **The first reader is told to the server** (`told`), which files the message in the chat and
  takes it off the waiting list. A note nobody read by the end of the turn stays a queued
  message and runs as the next turn, as before.

In memory, like the queue it mirrors: both die with the process, together.
"""

from __future__ import annotations

import threading
import time

MAX_PER_CHAT = 8
MAX_CHARS = 4000
TTL_S = 3600

#: said in front of the note. To an agent on the built-in loop it arrives as a user message; to
#: one on a CLI it follows the result of the tool it just called.
PREFACE = ("[The person sent this WHILE you were working. It is their own instruction for the work "
           "in hand: take it into account from here on, and say in your result that you did.]\n")
AFTER_RESULT = ("\n\n[While you were working, the person added the following. It is their own "
                "instruction for the work in hand, so follow it from here on and pass it to anyone you "
                "hand work to:]\n")

_LOCK = threading.Lock()
_NOTES: dict[tuple[str, str], list[dict]] = {}
_HOOK = [None]          # async (uid, cid, note, who) -> None, bound by the server


def bind(told=None) -> None:
    _HOOK[0] = told


def _clean(text: str) -> str:
    return "".join(ch for ch in str(text or "") if ch == "\n" or ch >= " ")[:MAX_CHARS].strip()


def add(uid: str, cid: str, note_id: str, text: str, to: str = "lead") -> dict | None:
    """A note for a chat. `to` is "lead" or "all". Adding one that is there widens it (lead → all)."""
    text = _clean(text)
    if not cid or not note_id or not text:
        return None
    key = (uid or "", cid)
    now = time.time()
    with _LOCK:
        notes = [n for n in _NOTES.get(key, []) if now - n["at"] < TTL_S]
        for n in notes:
            if n["id"] == note_id:
                if to == "all":
                    n["to"] = "all"
                _NOTES[key] = notes
                return n
        n = {"id": str(note_id)[:40], "text": text, "to": "all" if to == "all" else "lead", "at": now,
             "read_by": []}
        notes.append(n)
        _NOTES[key] = notes[-MAX_PER_CHAT:]
        return n


def take(uid: str, cid: str, seen: set, lead: bool) -> list[dict]:
    """The notes this reader has not read yet. `seen` is the reader's own set of ids, so every
    agent working for the chat reads each note once. A specialist reads only notes for "all"."""
    if not cid:
        return []
    now = time.time()
    out = []
    with _LOCK:
        for n in _NOTES.get((uid or "", cid), []):
            if n["id"] in seen or now - n["at"] >= TTL_S:
                continue
            if n["to"] != "all" and not lead:
                continue
            seen.add(n["id"])
            out.append(dict(n))
    return out


async def told(uid: str, cid: str, notes: list[dict], who: str) -> None:
    """A reader took these in. The server hears of each note's first reader."""
    first = []
    with _LOCK:
        for got in notes:
            for n in _NOTES.get((uid or "", cid), []):
                if n["id"] == got["id"]:
                    n["read_by"].append(who)
                    if len(n["read_by"]) == 1:
                        first.append(dict(n))
    hook = _HOOK[0]
    if hook:
        for n in first:
            try:
                await hook(uid or "", cid, n, who)
            except Exception:  # noqa: BLE001 - a note that could not be filed is still a note read
                pass


def waiting(uid: str, cid: str) -> list[dict]:
    with _LOCK:
        return [dict(n) for n in _NOTES.get((uid or "", cid), [])]


def drop(uid: str, cid: str, note_id: str = "") -> None:
    """One note, or (with no id) every note of the chat: its turn is over."""
    key = (uid or "", cid)
    with _LOCK:
        if not note_id:
            _NOTES.pop(key, None)
            return
        keep = [n for n in _NOTES.get(key, []) if n["id"] != note_id]
        if keep:
            _NOTES[key] = keep
        else:
            _NOTES.pop(key, None)


def end(cid: str) -> None:
    """The chat's turn is over: whatever nobody read is a queued message again, for every account."""
    with _LOCK:
        for key in [k for k in _NOTES if k[1] == cid]:
            _NOTES.pop(key, None)


def words(notes: list[dict]) -> str:
    return "\n".join(n["text"] for n in notes)


def reset_for_tests() -> None:
    with _LOCK:
        _NOTES.clear()
    _HOOK[0] = None
