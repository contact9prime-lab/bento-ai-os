"""Web Push: a notice on the lock screen of a phone or a browser that has Bento, when nobody has
the page in front of them.

Asked for because everything that needs a person (one yes, today's step, a finished site) reached
only an open page or a Telegram chat. The browser's own push service carries it: this machine
encrypts a few words for ONE browser (RFC 8291) and signs the request with its own key (RFC 8292),
so Google, Apple, Mozilla or Microsoft pass on bytes they can't read.

What has to stay true:

- **The words are this file's.** A lock screen is read by whoever holds the phone, so a notice says
  who asks and what kind of step, from `approvalcard.GOALS`. Never a command, an argument, the
  agent's own sentence, a Brief title or an error: those can hold a secret or a page's words. What
  it is about is on the page, behind the sign-in, one tap away.
- **An endpoint is somebody else's address.** The browser hands it over, so it must be https on a
  real push service (`HOSTS`), it is fetched through netguard with nothing private allowed, and a
  redirect is an error, never followed.
- **A subscription belongs to one account, in that account's home** (`push.json`, 0600). A browser
  that signs in as somebody else moves with them (`claim`), or one person's notices would show on
  another's screen.
- **The signing key is the machine's** (`push.key`, 0600, in the machine's home). It travels in a
  backup, which is sealed: a browser's subscription is bound to it, so a restored machine keeps its
  phones. Replaced or lost, every phone has to turn notifications on again.
- **Sending never holds anything up.** `send` is bounded, tries once, and a push service that says
  the browser is gone (404, 410) removes the device.
- **A loop can't buzz a phone**: one notice per topic (`tag`) replaces the last, and `HOUR_MAX` in an
  hour per account, the last `RESERVED` of them kept for approvals and security.

Free of FastAPI and the server, so `bento notify` works with the server down.
"""

from __future__ import annotations

import asyncio
import base64
import contextlib
import hashlib
import json
import os
import re
import struct
import threading
import time
from pathlib import Path
from urllib.parse import urlsplit

from cryptography.hazmat.primitives import hashes, hmac, serialization
from cryptography.hazmat.primitives.asymmetric import ec
from cryptography.hazmat.primitives.asymmetric.utils import decode_dss_signature
from cryptography.hazmat.primitives.ciphers.aead import AESGCM

KEY_FILE = "push.key"            # the machine's home
FILE = "push.json"               # each account's home
ENV_HOSTS = "AGENTOS_PUSH_HOSTS"  # host:port, comma separated: a test's stand-in, over http too
CONTACT = "https://bentoboxos.com"   # who runs this software, which the push services ask for; never the person

# The push services browsers really use. A leading dot is "any name under".
HOSTS = ("fcm.googleapis.com", ".push.apple.com", "updates.push.services.mozilla.com", ".notify.windows.com")

SEND_S = 10.0                    # one request
MAX_DEVICES = 20                 # an account's own; the oldest goes
HOUR_MAX = 30
RESERVED = 10                    # of those, only an approval or a security notice may use
SEEN_S = 75.0                    # a page that said "visible" and then went quiet is not in front of anybody
LONG_TURN_S = 60.0               # a chat turn shorter than this has somebody waiting at it
MORNING, NIGHT = 8, 22           # the machine's clock: what can wait for the morning does
BRIEF_WAIT_S = 15.0              # a mission files several items in a row: one notice for them
BRIEF_GAP_S = 600.0
TOLD_MAX = 300
RECORD = 4096
PAD = 256                        # every notice is one of a few sizes, so its length says nothing

KINDS = {                        # the closed set: (what the switch says, on unless they say otherwise)
    "approval": ("Steps that need your yes", True),
    "brief": ("Things in your Brief that need you", True),
    "goal": ("Today's step for a goal", True),
    "reminder": ("Reminders you asked for", True),
    "done": ("Long work that finished", True),
    "security": ("Security", True),
}
TTL = {"approval": 900, "brief": 12 * 3600, "goal": 12 * 3600, "reminder": 3600, "done": 4 * 3600, "security": 24 * 3600}
URGENT = ("approval", "security")
_ID = re.compile(r"[0-9a-f]{16}")
_lock = threading.RLock()


class PushError(ValueError):
    """Why something was refused, in a sentence."""


# ------------------------------------------------------------------------------- encoding

def b64(raw: bytes) -> str:
    return base64.urlsafe_b64encode(raw).rstrip(b"=").decode()


def unb64(text: str) -> bytes:
    t = str(text or "").strip().rstrip("=")
    if not re.fullmatch(r"[A-Za-z0-9_-]*", t):
        raise PushError("that isn't a browser's push key.")
    return base64.urlsafe_b64decode(t + "=" * (-len(t) % 4))


def _raw_public(key) -> bytes:
    return key.public_bytes(serialization.Encoding.X962, serialization.PublicFormat.UncompressedPoint)


def _hmac(key: bytes, data: bytes) -> bytes:
    h = hmac.HMAC(key, hashes.SHA256())
    h.update(data)
    return h.finalize()


def _keys(secret: bytes, auth: bytes, ua_public: bytes, as_public: bytes, salt: bytes) -> tuple[bytes, bytes]:
    """RFC 8291 section 3.4: the content key and nonce both sides work out from the ECDH secret."""
    prk = _hmac(auth, secret)
    ikm = _hmac(prk, b"WebPush: info\x00" + ua_public + as_public + b"\x01")
    prk = _hmac(salt, ikm)
    return (_hmac(prk, b"Content-Encoding: aes128gcm\x00\x01")[:16],
            _hmac(prk, b"Content-Encoding: nonce\x00\x01")[:12])


def encrypt(plain: bytes, p256dh: str, auth: str, *, pad: int = 0, _key=None, _salt: bytes = b"") -> bytes:
    """`plain` for one browser (RFC 8291, one aes128gcm record). A fresh key pair and salt every
    time; `_key` and `_salt` are the RFC's own example, for the test."""
    ua_public = unb64(p256dh)
    secret = unb64(auth)
    if len(ua_public) != 65 or ua_public[:1] != b"\x04" or len(secret) != 16:
        raise PushError("that isn't a browser's push key.")
    try:
        ua = ec.EllipticCurvePublicKey.from_encoded_point(ec.SECP256R1(), ua_public)
    except ValueError as e:
        raise PushError("that isn't a browser's push key.") from e
    key = _key or ec.generate_private_key(ec.SECP256R1())
    as_public = _raw_public(key.public_key())
    salt = _salt or os.urandom(16)
    cek, nonce = _keys(key.exchange(ec.ECDH(), ua), secret, ua_public, as_public, salt)
    body = plain + b"\x02"                                  # the last (only) record's delimiter
    if pad:
        body += b"\x00" * (-len(body) % pad)
    if len(body) + 16 > RECORD:
        raise PushError("that notice is too long.")
    return salt + struct.pack("!IB", RECORD, len(as_public)) + as_public + AESGCM(cek).encrypt(nonce, body, None)


def decrypt(body: bytes, private_key, auth: str) -> bytes:
    """The browser's half, for the tests' stand-in and the live run."""
    salt, idlen = body[:16], body[20]
    as_public = body[21:21 + idlen]
    ua_public = _raw_public(private_key.public_key())
    peer = ec.EllipticCurvePublicKey.from_encoded_point(ec.SECP256R1(), as_public)
    cek, nonce = _keys(private_key.exchange(ec.ECDH(), peer), unb64(auth), ua_public, as_public, salt)
    return AESGCM(cek).decrypt(nonce, body[21 + idlen:], None).rstrip(b"\x00")[:-1]


# ------------------------------------------------------------------------------- the machine's key

def _machine_home() -> Path:
    from . import config as cfgmod
    return Path(cfgmod.AGENTOS_HOME)


def _private():
    """This machine's signing key, made the first time somebody turns notifications on."""
    path = _machine_home() / KEY_FILE
    with _lock:
        if not path.exists():
            path.parent.mkdir(parents=True, exist_ok=True)
            pem = ec.generate_private_key(ec.SECP256R1()).private_bytes(
                serialization.Encoding.PEM, serialization.PrivateFormat.PKCS8, serialization.NoEncryption())
            tmp = path.with_name(f".{KEY_FILE}.{os.getpid()}.tmp")
            fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
            with os.fdopen(fd, "wb") as f:
                f.write(pem)
            try:
                os.link(tmp, path)              # only when nothing is there: two processes agree on one key
            except FileExistsError:
                pass
            finally:
                tmp.unlink(missing_ok=True)
        return serialization.load_pem_private_key(path.read_bytes(), None)


def public_key() -> str:
    """What a browser is given as `applicationServerKey`."""
    return b64(_raw_public(_private().public_key()))


def vapid(endpoint: str, now: float | None = None) -> str:
    """The Authorization header (RFC 8292): this machine's signature over the push service's own
    origin, good for twelve hours."""
    u = urlsplit(endpoint)
    head = b64(json.dumps({"typ": "JWT", "alg": "ES256"}, separators=(",", ":")).encode())
    claims = b64(json.dumps({"aud": f"{u.scheme}://{u.netloc}", "exp": int((now or time.time()) + 12 * 3600),
                             "sub": CONTACT}, separators=(",", ":")).encode())
    key = _private()
    r, s = decode_dss_signature(key.sign(f"{head}.{claims}".encode(), ec.ECDSA(hashes.SHA256())))
    sig = b64(r.to_bytes(32, "big") + s.to_bytes(32, "big"))
    return f"vapid t={head}.{claims}.{sig}, k={b64(_raw_public(key.public_key()))}"


# ------------------------------------------------------------------------------- where it may send

def _stand_in(u) -> bool:
    """A test's own push service, named by whoever started this process."""
    listed = [h.strip() for h in os.environ.get(ENV_HOSTS, "").split(",") if h.strip()]
    return bool(u.hostname and u.port and f"{u.hostname}:{u.port}" in listed)


def endpoint_problem(endpoint: str) -> str:
    """Why this address is not a push service, or ''."""
    if not isinstance(endpoint, str) or not 0 < len(endpoint) <= 1024 or any(c <= " " or c > "~" for c in endpoint):
        return "that isn't a push service's address."
    try:
        u = urlsplit(endpoint)
        host, port = (u.hostname or "").lower(), u.port
    except ValueError:
        return "that isn't a push service's address."
    if _stand_in(u):
        return ""
    if u.scheme != "https" or u.username is not None or u.password is not None or port not in (None, 443):
        return "a push service's address is https, with nothing added."
    if not any(host.endswith(h) and len(host) > len(h) if h.startswith(".") else host == h for h in HOSTS):
        return f"{host or 'that'} isn't a push service Bento knows."
    return ""


# ------------------------------------------------------------------------------- an account's devices

def _read(home) -> dict:
    try:
        d = json.loads((Path(home) / FILE).read_text())
    except (OSError, ValueError):
        d = {}
    d = d if isinstance(d, dict) else {}
    d["devices"] = [x for x in d.get("devices") or [] if isinstance(x, dict) and x.get("id") and x.get("endpoint")]
    d["told"] = d.get("told") if isinstance(d.get("told"), dict) else {}
    return d


def _write(home, d: dict) -> None:
    path = Path(home) / FILE
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(f".{FILE}.{os.getpid()}.{threading.get_ident()}.tmp")
    fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(fd, "w", encoding="utf-8") as f:
        f.write(json.dumps(d, indent=1))
    os.replace(tmp, path)


def _plain(text, n: int) -> str:
    from .teamlink import plain
    t = plain(str(text or ""), 400, newlines=False)
    return t if len(t) <= n else t[:n - 1].rsplit(" ", 1)[0] + "…"


def device_id(endpoint: str) -> str:
    """The page works out the same id from its own subscription, so no route returns an endpoint."""
    return hashlib.sha256(str(endpoint).encode()).hexdigest()[:16]


def clean_kinds(kinds, was: dict | None = None) -> dict:
    """The closed set, each a plain yes or no. What isn't named keeps what it was."""
    k = kinds if isinstance(kinds, dict) else {}
    was = was if isinstance(was, dict) else {}
    return {name: bool(k[name]) if name in k else bool(was.get(name, on)) for name, (_w, on) in KINDS.items()}


def devices(home) -> list[dict]:
    """An account's devices as every face shows them: no endpoint and no key."""
    out = [{"id": d["id"], "name": d.get("name") or "A browser", "added": d.get("added") or 0,
            "last_sent": d.get("last_sent") or 0, "last_error": d.get("last_error") or "",
            "kinds": clean_kinds({}, d.get("kinds"))} for d in _read(home)["devices"]]
    return sorted(out, key=lambda d: -d["added"])


def has_devices(home, kind: str = "") -> bool:
    if not (Path(home) / FILE).exists():
        return False                      # asked on every event: one stat on a machine that never uses it
    return any(not kind or clean_kinds({}, d.get("kinds"))[kind] for d in _read(home)["devices"])


def subscribe(home, subscription: dict, name: str = "") -> dict:
    """Keep this browser for this account. Asked again it is the same row, with fresh keys."""
    s = subscription if isinstance(subscription, dict) else {}
    keys = s.get("keys") if isinstance(s.get("keys"), dict) else {}
    endpoint = s.get("endpoint")
    if (why := endpoint_problem(endpoint)):
        raise PushError(why[:1].upper() + why[1:])
    p256dh, auth = str(keys.get("p256dh") or "")[:200], str(keys.get("auth") or "")[:100]
    encrypt(b"x", p256dh, auth)                              # raises for keys no browser would send
    did = device_id(endpoint)
    with _lock:
        d = _read(home)
        old = next((x for x in d["devices"] if x["id"] == did), {})
        row = {"id": did, "endpoint": endpoint, "p256dh": p256dh, "auth": auth,
               "name": _plain(name, 60) or old.get("name") or "A browser",
               "added": old.get("added") or time.time(), "last_sent": old.get("last_sent") or 0,
               "last_error": "", "kinds": clean_kinds({}, old.get("kinds"))}
        rest = sorted((x for x in d["devices"] if x["id"] != did), key=lambda x: x.get("added") or 0)
        d["devices"] = rest[-(MAX_DEVICES - 1):] + [row]
        _write(home, d)
    return next(x for x in devices(home) if x["id"] == did)


def claim(home, endpoint: str, other_homes) -> int:
    """This browser is this account's now. Signed in as somebody else before, it was theirs, and
    their notices would have gone on showing on a screen they no longer hold."""
    did, n = device_id(endpoint), 0
    for h in other_homes:
        if Path(h) != Path(home) and has_devices(h):
            n += bool(remove(h, did))
    return n


def remove(home, did: str = "") -> list[str]:
    """Take one device off, or every one of them with no id. The names that went."""
    with _lock:
        d = _read(home)
        gone = [x for x in d["devices"] if not did or x["id"] == did]
        if gone:
            d["devices"] = [x for x in d["devices"] if x not in gone]
            _write(home, d)
    return [x.get("name") or "A browser" for x in gone]


def set_kinds(home, did: str, kinds: dict) -> dict | None:
    unknown = [k for k in (kinds or {}) if k not in KINDS]
    if unknown:
        raise PushError(f"{str(unknown[0])[:30]} isn't a kind of notification. They are: {', '.join(KINDS)}.")
    with _lock:
        d = _read(home)
        row = next((x for x in d["devices"] if x["id"] == did), None)
        if not row:
            return None
        row["kinds"] = clean_kinds(kinds, row.get("kinds"))
        _write(home, d)
    return next(x for x in devices(home) if x["id"] == did)


def _mark(home, did: str, error: str = "", gone: bool = False) -> None:
    with _lock:
        d = _read(home)
        row = next((x for x in d["devices"] if x["id"] == did), None)
        if not row:
            return
        if gone:
            d["devices"].remove(row)
        elif error:
            row["last_error"] = error
        else:
            row["last_sent"], row["last_error"] = time.time(), ""
        _write(home, d)


# ------------------------------------------------------------------------------- who is looking

class Presence:
    """Which accounts have the page in front of somebody. A page says so over its socket when it is
    shown or hidden and once every half minute while it is shown, so a laptop whose lid was shut
    stops counting by itself."""

    def __init__(self):
        self.pages: dict = {}                     # socket -> (uid, visible, device id, when)

    def note(self, ws, uid: str, visible, device: str = "") -> None:
        did = str(device or "")
        self.pages[ws] = (uid or "", bool(visible), did if _ID.fullmatch(did) else "", time.monotonic())

    def forget(self, ws) -> None:
        self.pages.pop(ws, None)

    def _now(self, uid: str):
        cut = time.monotonic() - SEEN_S
        return [p for p in list(self.pages.values()) if p[0] == (uid or "") and p[1] and p[3] >= cut]

    def visible(self, uid: str) -> bool:
        return bool(self._now(uid))

    def devices(self, uid: str) -> set:
        """The devices showing the page right now."""
        return {p[2] for p in self._now(uid) if p[2]}


PRESENCE = Presence()


# ------------------------------------------------------------------------------- what it says

def note(kind: str, title: str, body: str, open_: str = "", tag: str = "", quiet: bool = False) -> dict:
    return {"kind": kind, "title": title, "body": body, "open": open_, "tag": tag or kind, "quiet": quiet}


def step_words(name: str) -> str:
    """The kind of step, in Bento's words. A tool a server or a plugin named isn't repeated: that
    name is a stranger's text."""
    from . import approvalcard, brand
    if name in approvalcard.GOALS:
        g = brand.words(approvalcard.GOALS[name])
        return g[:1].lower() + g[1:]
    if str(name).startswith("mcp_"):
        return "use a connected service"
    return "take a step"


def _who(card: dict) -> str:
    return _plain((card or {}).get("who"), 48) or "Your agent"


def approval_note(asks: list[dict]) -> dict:
    """The approvals waiting now, newest last, as ONE notice: a second question replaces the first
    and says how many there are."""
    ev = asks[-1]
    line = f"{_who(ev.get('card'))} wants to {step_words(ev.get('name') or '')}."
    if len(asks) > 1:
        line = f"{len(asks)} steps are waiting for you. The latest: {line[:1].lower() + line[1:]}"
    if ev.get("ethics"):
        line += " You confirm this one by typing."
    return note("approval", "Bento needs your yes" if len(asks) == 1 else f"Bento needs {len(asks)} answers",
                line, f"approval:{ev.get('id', '')}", "approval")


def settled_note(ev: dict) -> dict:
    """What replaces an approval's notice once nothing waits. A push must show something (a phone's
    browser takes the permission away from a site that sends silent ones), so it says how it ended."""
    how = ev.get("how") or ""
    if how == "timeout":
        line = "Nobody answered in time, so that step didn't run."
    elif how in ("answered", "elsewhere"):
        line = "You answered it. Nothing is waiting."
    else:
        line = "It was called off. Nothing is waiting."
    return {**note("approval", "Bento", line, "", "approval", quiet=True), "clears": True}


def _long(seconds: float) -> str:
    m = int(round(seconds / 60))
    return "about a minute" if m <= 1 else f"{m} minutes" if m < 90 else f"about {round(m / 60)} hours"


def done_note(ev: dict, run: dict | None = None) -> dict | None:
    """Work that took a while and ended. `run` is the mission's run, looked up by the caller."""
    t = ev.get("type")
    if t == "turn_end":
        secs = float(ev.get("seconds") or 0)
        if secs < LONG_TURN_S or ev.get("background"):
            return None
        return note("done", "Your agent has finished", f"It worked for {_long(secs)}. The answer is in Chat.",
                    f"chat:{ev.get('conversation_id', '')}", f"done:{ev.get('conversation_id', '')}")
    if t == "build_done":
        return note("done", "Your app is ready", f"{_plain(ev.get('name'), 40) or 'It'} is built and you can open it.",
                    f"app:{ev.get('app_id', '')}", f"done:app:{ev.get('app_id', '')}")
    if t == "build_error":
        if "cancel" in str(ev.get("message") or "").lower():
            return None
        return note("done", "Your app isn't finished", "The build stopped before the end. App Studio says why.",
                    "studio:", "done:build")
    if t == "project_done":
        name = _plain(ev.get("name"), 40) or "Your project"
        return note("done", "Your project is ready" if ev.get("ok") else "Your project isn't finished",
                    f"{name} is set up." if ev.get("ok") else f"{name} couldn't be set up. Its page says why.",
                    f"project:{_plain(ev.get('name'), 80)}", "done:project")
    if t in ("flow_done", "task_finished"):
        status = str(ev.get("status") or (run or {}).get("status") or "")
        name = _plain(ev.get("flow") or (run or {}).get("flow"), 40)
        if not name or status not in ("ok", "partial", "error", "failed", "timeout"):
            return None                       # parked, cancelled: the Brief has it, or they stopped it
        ok = status in ("ok", "partial")
        return note("done", "A mission has finished" if ok else "A mission stopped early",
                    f"{name} is done. What it found is in Bento." if ok else f"{name} didn't finish. Its page says why.",
                    f"mission:{name}", f"done:{ev.get('run_id') or name}")
    if t == "brief":                          # answered: what they decided was carried out
        return note("done", "Your decision is carried out", "Your agent has finished what you chose in the Brief.",
                    f"brief:{ev.get('id', '')}", f"done:brief:{ev.get('id', '')}")
    return None


def security_note(ev: dict) -> dict | None:
    from . import secevents
    if ev.get("type") == "security_hold":
        if ev.get("released"):
            return None
        return note("security", "Your agents are stopped", "A security file changed. Look at it and say if it was you.",
                    "security:", "security:hold")
    kind = str(ev.get("kind") or "")
    # a developer's own edits are for their screen, and a hold has the notice above
    if kind in ("integrity.dev", "integrity.changed") or (kind == "login.new_place" and not ev.get("mine")):
        return None
    if kind == "login.new_place":
        words = "Your account was signed in to from a place it never used before"
    else:
        words = (secevents.KINDS.get(kind) or ("Something needs a look",))[0]
    return note("security", "Bento security", words + ".", "security:", f"security:{kind}")


def brief_note(goals: list[dict], items: list[dict]) -> dict | None:
    """What newly needs the person: today's step first, then what missions filed. Counts only."""
    if goals:
        refs = {str((g.get("source") or {}).get("goal") or "") for g in goals}
        n = len(goals)
        return note("goal", "Today's step", "One of your goals has something for you today." if n == 1
                    else f"Your goals have {n} things for you today.",
                    f"goal:{refs.pop()}" if len(refs) == 1 else "goal:", "goal")
    if items:
        do, pick = sum(i["kind"] == "needs_you" for i in items), sum(i["kind"] == "decide" for i in items)
        parts = [w for w in (f"{do} {'thing needs' if do == 1 else 'things need'} you" if do else "",
                             f"{pick} {'decision waits' if pick == 1 else 'decisions wait'} for you" if pick else "") if w]
        return note("brief", "Your Brief", " and ".join(parts) + ".",
                    f"brief:{items[0]['id']}" if len(items) == 1 else "brief:", "brief")
    return None


# ------------------------------------------------------------------------------- what is new in the Brief

GOAL_MISSION = "your goals"           # goals.MISSION


def fresh(home, rows: list[dict], today: str) -> tuple[list[dict], list[dict]]:
    """(goal items, other items) that wait for the person and no notice was sent about. A Brief item
    is told once; a goal's step once a day, because one that was moved comes back."""
    told = _read(home)["told"]
    goals, items = [], []
    for r in rows:
        if r.get("state") != "open" or r.get("kind") not in ("needs_you", "decide"):
            continue
        if r.get("mission") == GOAL_MISSION:
            if told.get(r["id"]) != today:
                goals.append(r)
        elif r["id"] not in told:
            items.append(r)
    return goals, items


def told(home, rows: list[dict], today: str) -> None:
    with _lock:
        d = _read(home)
        t = {k: v for k, v in d["told"].items() if k not in {r["id"] for r in rows}}
        t.update({r["id"]: today for r in rows})
        d["told"] = dict(list(t.items())[-TOLD_MAX:])
        _write(home, d)


def is_night(now: float | None = None) -> bool:
    h = time.localtime(now).tm_hour
    return h >= NIGHT or h < MORNING


def till_morning(now: float | None = None) -> float:
    """Seconds until something that can wait may be said."""
    now = time.time() if now is None else now
    if not is_night(now):
        return 0.0
    t = time.localtime(now)
    day = t.tm_mday + (1 if t.tm_hour >= NIGHT else 0)
    return max(0.0, time.mktime((t.tm_year, t.tm_mon, day, MORNING, 0, 0, 0, 0, -1)) - now)


# ------------------------------------------------------------------------------- sending

_sent: dict[str, list[float]] = {}         # home -> when each notice went, this hour


def _room(home, kind: str) -> bool:
    """Is there room under the hour's ceiling? In memory: a gate a flood turns into a disk write is
    one more thing for the flood to do."""
    now, k = time.monotonic(), str(home)
    hits = [t for t in _sent.get(k, []) if now - t < 3600]
    ok = len(hits) < (HOUR_MAX if kind in URGENT else HOUR_MAX - RESERVED)
    if ok:
        hits.append(now)
    _sent[k] = hits
    return ok


def _refusal(status: int) -> str:
    if status in (401, 403):
        return "The push service didn't accept this machine's key. Turn notifications off and on again on that device."
    if status == 413:
        return "The push service said the notice was too long."
    if status == 429:
        return "The push service asked Bento to slow down."
    if 300 <= status < 400:
        return "The push service sent Bento somewhere else, so nothing was sent."
    return f"The push service answered {status}."


async def _one(home, row: dict, n: dict) -> bool:
    from . import netguard
    endpoint = row["endpoint"]
    if (why := endpoint_problem(endpoint)):          # checked again: the file may be older than the rule
        _mark(home, row["id"], why)
        return False
    kind = n["kind"]
    body = encrypt(json.dumps(n, ensure_ascii=False, separators=(",", ":")).encode(), row["p256dh"], row["auth"], pad=PAD)
    headers = {"Authorization": vapid(endpoint), "Content-Encoding": "aes128gcm",
               "Content-Type": "application/octet-stream",
               "TTL": str(120 if n.get("clears") else TTL[kind]),
               "Urgency": "high" if kind in URGENT and not n.get("quiet") else "normal",
               "Topic": b64(hashlib.sha256(n["tag"].encode()).digest())[:32]}
    try:
        async with netguard.client(strict=True, local_ok=_stand_in(urlsplit(endpoint)),
                                   timeout=SEND_S, follow_redirects=False) as c:
            r = await asyncio.wait_for(c.post(endpoint, content=body, headers=headers), SEND_S)
        status = r.status_code
    except Exception as e:                                           # noqa: BLE001
        _mark(home, row["id"], f"The push service couldn't be reached ({type(e).__name__}).")
        return False
    if status in (404, 410):
        _mark(home, row["id"], gone=True)
        return False
    _mark(home, row["id"], "" if 200 <= status < 300 else _refusal(status))
    return 200 <= status < 300


async def send(home, n: dict, only=None) -> dict:
    """One notice to this account's devices that want its kind. {sent: [ids], full: bool}. `only` is
    a set of device ids; a test goes to one whatever its switches say (`kind` test)."""
    test = n.get("test")
    rows = [d for d in _read(home)["devices"] if (only is None or d["id"] in only)
            and (test or clean_kinds({}, d.get("kinds"))[n["kind"]])]
    if not rows:
        return {"sent": [], "full": False}
    if not n.get("clears") and not _room(home, n["kind"]):
        return {"sent": [], "full": True}
    got = await asyncio.gather(*(_one(home, d, n) for d in rows), return_exceptions=True)
    return {"sent": [d["id"] for d, ok in zip(rows, got) if ok is True], "full": False}


async def test(home, did: str = "") -> dict:
    """A test notice, to one device or all of them, even with the page open."""
    n = {**note("done", "Bento", "Notifications reach this device.", "", "test"), "test": True}
    return await send(home, n, {did} if did else None)


# ------------------------------------------------------------------------------- the one seam

EVENTS = frozenset({"approval_request", "approval_resolved", "brief", "flow_done", "task_finished", "build_done", "reminder",
                    "build_error", "project_done", "turn_end", "security_alert", "security_hold"})
BRIEF_NEWS = ("filed", "changed", "asked", None)


class Hub:
    """What the server hands every broadcast to. `home(uid)`, `asks(uid)` (the approvals waiting),
    `rows(uid)` (the open Brief items), `run(uid, id)` and `log(uid, words)` are the server's."""

    def __init__(self, home, asks, rows, run, log, today=None):
        self.home, self.asks, self.rows, self.run, self.log = home, asks, rows, run, log
        self.today = today or (lambda: time.strftime("%Y-%m-%d"))
        self.live: dict[str, set] = {}            # uid -> the devices showing an approval's notice
        self.locks: dict[str, asyncio.Lock] = {}
        self.waiting: dict[str, asyncio.Task] = {}  # uid -> the look at the Brief that is coming
        self.brief_at: dict[str, float] = {}
        self.full_at: dict[str, float] = {}
        self.tasks: set = set()

    def seen(self, ev: dict, uid: str) -> None:
        """Called for every event, from the loop. Returns at once: what is worth a notice is sent
        behind it."""
        if ev.get("type") not in EVENTS:
            return
        try:
            if not has_devices(self.home(uid)):
                return
            t = asyncio.get_running_loop().create_task(self._go(dict(ev), uid))
        except Exception:                                            # noqa: BLE001
            return
        self.tasks.add(t)
        t.add_done_callback(self.tasks.discard)

    async def _go(self, ev: dict, uid: str) -> None:
        try:
            await self._decide(ev, uid)
        except Exception as e:                                       # noqa: BLE001
            with contextlib.suppress(Exception):
                self.log(uid, f"a notification couldn't be sent: {type(e).__name__}: {e}"[:300])

    async def _decide(self, ev: dict, uid: str) -> None:
        t = ev["type"]
        if t in ("approval_request", "approval_resolved"):
            # one at a time, so the notice that takes a question back can't overtake the question
            async with self.locks.setdefault(uid, asyncio.Lock()):
                await (self._asked(uid) if t == "approval_request" else self._settled(ev, uid))
        elif t in ("security_alert", "security_hold"):
            n = security_note(ev)
            if n:
                # a sign-in from a new place is told even with a page open: that page may be theirs
                await self.push(uid, n, anyway=ev.get("kind") == "login.new_place")
        elif t == "brief" and ev.get("action") != "answered":
            if ev.get("action") in BRIEF_NEWS and (not ev.get("kind") or ev["kind"] in ("needs_you", "decide")):
                self.look_soon(uid)
        elif t == "reminder":
            from . import reminders
            await self.push(uid, note("reminder", "Reminder", reminders.clean(ev.get("words")), "chat:",
                                      f"remind-{ev.get('task_id') or ''}"))
        else:
            run = self.run(uid, ev["run_id"]) if t == "task_finished" and ev.get("run_id") else None
            if t == "task_finished" and is_night():
                return            # a night's work waits in Bento
            if t == "task_finished" and not run:
                # something they put on the clock has run. One that runs every few minutes only speaks
                # for itself (telegram_send, notify), or a phone would buzz all day.
                if ev.get("every") in ("daily", "weekdays", "weekly", "once") and ev.get("conversation_id") and ev.get("result"):
                    await self.push(uid, note("done", "Something you scheduled has run", "What it found is in Chat.",
                                              f"chat:{ev['conversation_id']}", f"done:{ev.get('task_id') or ''}"))
                return
            n = done_note(ev, run)
            if n:
                await self.push(uid, n)

    async def _asked(self, uid: str) -> None:
        asks = self.asks(uid)
        if asks:                                       # none: answered before this got here
            sent = await self.push(uid, approval_note(asks))
            if sent:
                self.live.setdefault(uid, set()).update(sent)

    async def _settled(self, ev: dict, uid: str) -> None:
        """The notice on the lock screen stops asking for what was answered."""
        shown = self.live.get(uid)
        if not shown:
            return
        asks = [a for a in self.asks(uid) if a.get("id") != ev.get("id")]
        if asks:
            n = {**approval_note(asks), "quiet": True, "clears": True}
        else:
            n = settled_note(ev)
            self.live.pop(uid, None)
        # a device with the page open took its own notice away when it was tapped
        await self.push(uid, n, only=shown - PRESENCE.devices(uid), anyway=True)

    async def push(self, uid: str, n: dict, only=None, anyway: bool = False) -> list[str]:
        if not anyway and PRESENCE.visible(uid):
            return []
        if only is not None and not only:
            return []
        got = await send(self.home(uid), n, only)
        if got["full"] and time.time() - self.full_at.get(uid, 0) > 3600:
            self.full_at[uid] = time.time()
            self.log(uid, f"notifications paused: {HOUR_MAX} in an hour is the most Bento sends. "
                          "What they were about is in Bento.")
        return got["sent"]

    # -- the Brief and goals: looked at a moment later, once, for everything filed together

    def look_soon(self, uid: str, wait: float | None = None) -> None:
        t = self.waiting.get(uid)
        if t and not t.done():
            return
        wait = BRIEF_WAIT_S if wait is None else wait
        wait = max(wait, self.brief_at.get(uid, 0) + BRIEF_GAP_S - time.time())
        self.waiting[uid] = asyncio.get_running_loop().create_task(self._look(uid, wait))

    async def _look(self, uid: str, wait: float) -> None:
        await asyncio.sleep(max(0.0, wait))
        while (left := till_morning()) > 0:            # a step due today is filed at midnight
            await asyncio.sleep(min(left, 600))
        with contextlib.suppress(Exception):
            await self.look(uid)

    async def look(self, uid: str) -> None:
        home, today = self.home(uid), self.today()
        goals, items = fresh(home, self.rows(uid), today)
        if not goals and not items:
            return
        told(home, goals + items, today)
        self.brief_at[uid] = time.time()
        for n in (brief_note(goals, []), brief_note([], items)):
            if n:
                await self.push(uid, n)

    def start(self, uids) -> None:
        """At the server's start: what was waiting for the morning when it stopped is looked at."""
        for uid in uids:
            if has_devices(self.home(uid)):
                self.look_soon(uid, 60.0)
