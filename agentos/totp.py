"""Two-step sign-in: a code from an authenticator app, after the password.

Asked for as "TOTP should be encouraged at setup, or prompt the user to do so time and again", and
"can Telegram and WhatsApp also ask for the TOTP when the session times out?". RFC 6238, six digits,
thirty seconds, SHA-1 (what every authenticator app speaks).

Six rules:

- **The secret lives in the machine's vault** (`totp.<uid>`, or `totp.machine` for a machine with no
  accounts), locked with the service key. It can't live in the account's sealed vault: a phone chat
  asking for the code has no password to open that with. Root on this machine can read it, and the
  docs say so. Nothing returns it after the setup screen showed it once.
- **A code counts once.** The last step used is kept per account (in `users.json`, so a restart
  doesn't forget it), and a code from that step or an earlier one is refused.
- **Guessing is metered per account, from anywhere**: `TRIES` wrong codes in `WINDOW_S` and it waits
  `LOCK_S`. Six digits is a million; five tries a quarter hour is not a way through.
- **Backup codes are hashed and spent.** Ten, shown once at setup, each works once.
- **Turning it off needs the password and a code** (or a backup code). An admin may remove it from
  somebody who lost their phone; that is a ledger row and a security alert.
- **Setup is two steps**: `start` keeps a pending secret, `confirm` proves the app has it before it
  is switched on, so a mistyped scan never locks anybody out.

Stdlib only and free of HTTP and asyncio, so `bento user totp` works with the server down.
"""
from __future__ import annotations

import base64
import contextlib
import hashlib
import hmac
import os
import secrets
import struct
import threading
import time
import urllib.parse

from . import constcmp

DIGITS = 6
STEP_S = 30
TRIES = 5
WINDOW_S = 900
LOCK_S = 900
BACKUP_N = 10
NUDGE_DAYS = 7                # how long "Later" quiets the reminder

_lock = threading.Lock()
_misses: dict[str, list[float]] = {}


def _name(uid: str) -> str:
    return f"totp.{uid}" if uid else "totp.machine"


def _pending_name(uid: str) -> str:
    return _name(uid) + ".pending"


def _vault():
    from . import users as usersmod
    from . import vault
    return usersmod, vault


def _put(name: str, value: str) -> None:
    usersmod, vault = _vault()
    with usersmod.as_user(""):
        vault.put(name, value)


def _get(name: str) -> str:
    usersmod, vault = _vault()
    with usersmod.as_user(""):
        if not vault.has(name):
            return ""
        return vault.get(name, actor="two-step sign-in") or ""


def _drop(name: str) -> None:
    usersmod, vault = _vault()
    with usersmod.as_user(""), contextlib.suppress(Exception):
        vault.forget(name)


# ---------------------------------------------------------------------------- the code

def hotp(secret: str, counter: int) -> str:
    key = base64.b32decode(secret + "=" * (-len(secret) % 8), casefold=True)
    mac = hmac.new(key, struct.pack(">Q", counter), hashlib.sha1).digest()
    o = mac[-1] & 0x0F
    n = (struct.unpack(">I", mac[o:o + 4])[0] & 0x7FFFFFFF) % (10 ** DIGITS)
    return str(n).zfill(DIGITS)


def now_code(secret: str, at: float | None = None) -> str:
    return hotp(secret, int((at or time.time()) // STEP_S))


def digits(text: str) -> str:
    return "".join(ch for ch in str(text or "") if ch.isdigit())


# ---------------------------------------------------------------------------- the record

def _rec(uid: str) -> dict:
    """What users.json (or the machine's config) says about this account's two-step sign-in."""
    if uid:
        from . import users as usersmod
        u = usersmod.get(uid) or {}
        return dict(u.get("totp") or {})
    return dict(((_machine().get("remote") or {}).get("totp")) or {})


def _machine() -> dict:
    """The server's live machine config when there is one (users.bind_machine), else the file: a
    record written into a fresh load would be overwritten by the server's next save of its own copy."""
    from . import config as cfgmod
    from . import users as usersmod
    return usersmod._machine[0] if usersmod._machine[0] is not None else cfgmod.load_config()


def _save_rec(uid: str, rec: dict | None) -> None:
    if uid:
        from . import users as usersmod
        d = usersmod._read()
        for x in d["users"]:
            if x["id"] == uid:
                if rec:
                    x["totp"] = rec
                else:
                    x.pop("totp", None)
        usersmod._write(d)
        return
    from . import config as cfgmod
    from . import users as usersmod
    with usersmod.as_user(""):
        cfg = _machine()
        r = cfg.setdefault("remote", {})
        if rec:
            r["totp"] = rec
        else:
            r.pop("totp", None)
        cfgmod.save_config(cfg)


def on(uid: str) -> bool:
    return bool(_rec(uid).get("on")) and bool(_get(_name(uid)))


def state(uid: str) -> dict:
    rec = _rec(uid)
    return {"on": on(uid), "since": rec.get("since") or 0,
            "backup_left": len(rec.get("backup") or []), "waits": waits(uid)}


# ---------------------------------------------------------------------------- setup

def start(uid: str, label: str) -> dict:
    """A new secret, kept pending until `confirm` proves the app has it. Shown once."""
    secret = base64.b32encode(os.urandom(20)).decode().rstrip("=")
    _put(_pending_name(uid), secret)
    name = urllib.parse.quote(f"Bento ({label})" if label else "Bento")
    uri = f"otpauth://totp/{name}?secret={secret}&issuer=Bento&digits={DIGITS}&period={STEP_S}"
    from . import qr
    return {"secret": secret, "uri": uri, "qr": qr.path(uri)}


def _hash(code: str) -> str:
    return hashlib.sha256(("bento-backup:" + code).encode()).hexdigest()


def confirm(uid: str, code: str) -> list[str] | None:
    """The app's code for the pending secret switches two-step sign-in on. Returns the backup codes,
    shown once, or None when the code was wrong."""
    secret = _get(_pending_name(uid))
    code = digits(code)
    if not secret or len(code) != DIGITS:
        return None
    t = int(time.time() // STEP_S)
    hit = next((c for c in (t - 1, t, t + 1) if constcmp.same(hotp(secret, c), code)), None)
    if hit is None:
        return None
    backup = ["-".join(secrets.token_hex(2) for _ in range(2)) for _ in range(BACKUP_N)]
    _put(_name(uid), secret)
    _drop(_pending_name(uid))
    _save_rec(uid, {"on": True, "since": time.time(), "last": hit, "backup": [_hash(b) for b in backup]})
    return backup


def remove(uid: str) -> None:
    _drop(_name(uid))
    _drop(_pending_name(uid))
    _save_rec(uid, None)


# ---------------------------------------------------------------------------- checking

def waits(uid: str) -> int:
    """Seconds this account must wait before another code is tried, 0 when it may try now."""
    now = time.time()
    with _lock:
        got = [t for t in _misses.get(uid, []) if now - t < WINDOW_S]
        _misses[uid] = got
        if len(got) >= TRIES:
            return int(LOCK_S - (now - got[-TRIES]))
    return 0


def _miss(uid: str, where: str) -> None:
    with _lock:
        _misses.setdefault(uid, []).append(time.time())
    from . import secevents
    secevents.flag("login.code_failed", where, source=uid or "machine", uid=uid)


def check(uid: str, code: str, where: str = "sign-in") -> tuple[bool, str]:
    """(ok, why). A code from the app, never one already used, or a backup code, spent. A wrong one is
    counted against the account. `why` is a sentence for the person."""
    if waits(uid):
        return False, f"Too many wrong codes. Try again in {max(1, waits(uid) // 60)} minutes."
    secret = _get(_name(uid))
    rec = _rec(uid)
    if not secret or not rec.get("on"):
        return False, "Two-step sign-in isn't set up for this account."
    raw = str(code or "").strip().lower()
    code = digits(raw)
    # An app's code is digits only (spaces allowed). A backup code is hex with a dash, and one can hold
    # exactly six digits among its letters, so a code is never read out of a backup code's digits.
    if len(code) == DIGITS and raw.replace(" ", "").isdigit():
        t = int(time.time() // STEP_S)
        for c in (t - 1, t, t + 1):
            if constcmp.same(hotp(secret, c), code):
                if c <= int(rec.get("last") or 0):
                    _miss(uid, where + " (a code used before)")
                    return False, "That code was used already. Wait for the next one."
                rec["last"] = c
                _save_rec(uid, rec)
                return True, ""
    elif raw:
        h = _hash(raw)
        left = [b for b in rec.get("backup") or []]
        if h in left:
            left.remove(h)
            rec["backup"] = left
            _save_rec(uid, rec)
            return True, ""
    _miss(uid, where)
    return False, "That code isn't right. Use the six digits your authenticator app shows now."
