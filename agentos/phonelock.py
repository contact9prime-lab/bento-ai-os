"""A paired phone chat that has been quiet asks for the authenticator's code before it runs anything.

Asked for as "can Telegram and WhatsApp, if TOTP is enabled and the session timeout is done, also ask for
the TOTP?". A paired chat is a standing sign-in: whoever holds the phone, or the Telegram account, talks to
the agent as its owner. This puts a second step in front of it after `phone_lock.hours` with no message.

Five rules:
- **Only the owner's own chat, and only when that account has two-step sign-in on** (`totp.on`). People
  the owner let in are the owner's call and have no code to give.
- **The code is caught before anything else reads the message**: the bridge calls `needed`/`answer` before
  it logs, saves or hands the text to an agent, as it does a sign-in wall's code. Telegram also deletes the
  message from the chat; WhatsApp can't, so its history keeps six digits that have already been spent.
- **A code counts once and guessing is metered**: totp.check's own rules (a used step refused, TOTP_TRIES
  per account from anywhere, a `login.code_failed` alert).
- **A password is never asked in a chat.** Only the six digits or a backup code: chat history keeps
  whatever was typed, and a spent code is worth nothing to whoever reads it later.
- **The clock is quiet time**: every message from an unlocked chat moves it (`seen`), kept per chat in a
  0600 file in the account's home.

Stdlib only, no HTTP or asyncio.
"""
from __future__ import annotations

import contextlib
import json
import time
from pathlib import Path

FILE = "phone-unlock.json"
LOCKED = ("This chat has been quiet for a while, so Bento wants your two-step code before it does anything. "
          "Send the six digits your authenticator app shows for Bento.")


def _path(uid: str) -> Path:
    from . import config as cfgmod
    from . import users as usersmod
    return (Path(usersmod.home_for(uid)) if uid else Path(cfgmod.AGENTOS_HOME)) / FILE


def _load(uid: str) -> dict:
    with contextlib.suppress(OSError, ValueError):
        d = json.loads(_path(uid).read_text())
        if isinstance(d, dict):
            return d
    return {}


def _save(uid: str, d: dict) -> None:
    from . import config as cfgmod
    with contextlib.suppress(OSError):
        _path(uid).parent.mkdir(parents=True, exist_ok=True)
        cfgmod.write_private(_path(uid), json.dumps(d))


def hours(uid: str) -> int:
    from . import config as cfgmod
    from . import users as usersmod
    try:
        cfg = usersmod.cfg_for(uid) if uid else cfgmod.load_config()
        return max(0, int(((cfg or {}).get("phone_lock") or {}).get("hours") or 0))
    except Exception:  # noqa: BLE001
        return 0


def needed(uid: str, chat: str, now: float | None = None) -> bool:
    """Must this chat send its code before anything runs?"""
    h = hours(uid)
    if not h:
        return False
    from . import totp
    if not totp.on(uid):
        return False
    last = float(_load(uid).get(chat) or 0)
    return (now or time.time()) - last > h * 3600


def seen(uid: str, chat: str, now: float | None = None) -> None:
    """A message from an unlocked chat: its quiet clock starts again. Written at most once a minute."""
    now = now or time.time()
    d = _load(uid)
    if now - float(d.get(chat) or 0) < 60:
        return
    d[chat] = now
    _save(uid, d)


def answer(uid: str, chat: str, text: str) -> tuple[bool, str]:
    """(unlocked, what to say). A code or a backup code is checked; anything else is told to send one."""
    from . import totp
    raw = (text or "").strip()
    flat = raw.replace(" ", "")
    looks = (flat.isdigit() and len(flat) == totp.DIGITS) or (len(raw) <= 12 and "-" in raw and " " not in raw)
    if not looks:
        return False, LOCKED
    ok, why = totp.check(uid, raw, "a phone chat")
    if not ok:
        return False, why
    d = _load(uid)
    d[chat] = time.time()
    _save(uid, d)
    h = hours(uid)
    return True, (f"Unlocked. This chat asks again after {h} quiet hour{'s' if h != 1 else ''}. "
                  "Send your message again.")
