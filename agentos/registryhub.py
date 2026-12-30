"""The Bento Registry at bentoboxos.com: browse freely, publish signed in.

The registry is a Supabase project; its server (migrations, the publish and
download functions) lives in the website repo, bento-box-os-com, under
supabase/. This module is only the client. Reading is open:
the catalogue and the files are public, and a Bento that never signs in can
still find and install things. Publishing needs three things, each checked by
the registry's own `publish` function and never only here:

- **a person**, signed in with a code sent to their email (Supabase Auth, OTP);
- **this machine**, registered to that person with an Ed25519 key whose private
  half never leaves this home (`<home>/registry/machine.key`, 0600);
- **a signature** over the exact bytes being published.

Before anything is sent, `report()` reads the package for credentials (which
refuse, with no override: agentbundle's tripwire) and for things that are
merely personal (emails, phone numbers, home folders, private addresses), which
are shown to the person. `publish()` takes an `ack`: the hash of the bytes the
person was shown the report for, so what was read is what goes.

An installing Bento checks the file's hash and the publisher's signature itself,
pins the publisher's key on first install (appregistry's SSH model), and then
hands the package to the same import doors a file from anywhere goes through.

Stdlib and `cryptography` only, no HTTP framework and no asyncio, so `bento
registry` does all of it with the server down. The refresh token is in the vault.
"""

from __future__ import annotations

import base64
import hashlib
import json
import os
import re
import socket
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

#: The registry. Both values are public: the key is Supabase's publishable key,
#: which can only do what row-level security lets an anonymous caller do.
#: AGENTOS_REGISTRY_BASE stands a local registry in for it (a test or a demo, like
#: AGENTOS_SIGNIN_BASE); the real address is used whenever it is unset.
HUB_URL = (os.environ.get("AGENTOS_REGISTRY_BASE") or "").rstrip("/") or "https://oaculfexvasryxvopbgw.supabase.co"
HUB_KEY = "sb_publishable_AtJAikkezFxL1lZQKZUUBQ_WJ-WXn5R"
SITE = "https://bentoboxos.com/registry/"

FORMAT_TOWN = "bento-town/1"
KINDS = {
    "app": "agentos-app/1",
    "agent": "agentos-agent/1",
    "skill": "bento-skill/1",
    "soul": "bento-soul/1",
    "tool": "bento-tool/1",
    "dataset": "bento-dataset/1",       # datapublish.py: rows, tags and the publisher's claims
    "company": "bento-company/1",       # companypack.py: departments, people, their looks and licences
    "scene": "bento-scene/1",           # scenepack.py: one World (setting, look, feelings), closed sets only
    "town": FORMAT_TOWN,                # townkit.py: a town, or only its look (a skin), closed sets only
    "reel": "bento-reel/1",             # reelstyle.py: a look for reels, with the lines of one to start from, closed sets only
}
KIND_WORDS = {"app": "App", "agent": "Agent", "skill": "Skill", "soul": "Soul", "tool": "Tool", "dataset": "Dataset",
              "company": "Company", "scene": "Scene", "town": "Town", "reel": "Reel style"}
MAX_BYTES = 2 * 1024 * 1024
SLUG = re.compile(r"^[a-z0-9][a-z0-9-]{0,62}[a-z0-9]$")
HANDLE = re.compile(r"^[a-z0-9][a-z0-9-]{1,30}[a-z0-9]$")
VERSION = re.compile(r"^[0-9]{1,6}(\.[0-9]{1,6}){0,2}$")
VAULT_NAME = "registry.session"
PINS_KEY = "hub"
TIMEOUT = 25

_ACCESS: dict[str, tuple[str, float]] = {}      # account -> (access token, expiry); memory only


class HubError(RuntimeError):
    """A refusal in words, from here or from the registry."""

    def __init__(self, msg: str, status: int = 0, extra: dict | None = None):
        super().__init__(msg)
        self.status = status
        self.extra = extra or {}


# ---------------------------------------------------------------------------
# Where things are kept
# ---------------------------------------------------------------------------

def _uid() -> str:
    from . import users as usersmod
    return (usersmod.current() or "") if usersmod.enabled() else ""


def home() -> Path:
    from . import users as usersmod
    return usersmod.home_for(_uid())


def _dir(create: bool = True) -> Path:
    d = home() / "registry"
    if create and not d.exists():
        d.mkdir(parents=True, exist_ok=True)
        os.chmod(d, 0o700)
    return d


def _state_path(create: bool = True) -> Path:
    return _dir(create) / "hub.json"


def _read_state() -> dict:
    try:
        return json.loads(_state_path(create=False).read_text())
    except (OSError, ValueError):
        return {}


def _write_state(st: dict) -> None:
    p = _state_path()
    tmp = p.with_suffix(".tmp")
    tmp.write_text(json.dumps(st, indent=1))
    os.chmod(tmp, 0o600)
    os.replace(tmp, p)


def _key_path() -> Path:
    return _dir() / "machine.key"


# ---------------------------------------------------------------------------
# HTTP: one small client, the registry's address only
# ---------------------------------------------------------------------------

def _call(method: str, path: str, body=None, token: str = "", headers: dict | None = None,
          raw: bool = False):
    url = HUB_URL + path
    h = {"apikey": HUB_KEY, "Accept": "application/json", "User-Agent": "bento-registry/1"}
    if token:
        h["Authorization"] = "Bearer " + token
    data = None
    if body is not None:
        data = json.dumps(body).encode()
        h["Content-Type"] = "application/json"
    h.update(headers or {})
    req = urllib.request.Request(url, data=data, method=method, headers=h)
    try:
        with urllib.request.urlopen(req, timeout=TIMEOUT) as r:
            out = r.read()
    except urllib.error.HTTPError as e:
        text = e.read().decode(errors="replace")
        try:
            j = json.loads(text)
        except ValueError:
            j = {}
        msg = (j.get("error") if isinstance(j.get("error"), str) else "") or j.get("msg") \
            or j.get("message") or j.get("error_description") or text[:200] or f"HTTP {e.code}"
        raise HubError(str(msg), e.code, j if isinstance(j, dict) else {}) from None
    except (urllib.error.URLError, socket.timeout, OSError) as e:
        raise HubError(f"couldn't reach the Bento registry ({getattr(e, 'reason', e)})") from None
    if raw:
        return out
    return json.loads(out or b"null")


def _fetch_bytes(url: str) -> bytes:
    """A package file. Only from the registry's own storage, never an address a row names."""
    if not url.startswith(HUB_URL + "/storage/v1/object/public/packages/"):
        raise HubError("the registry gave a file address outside its own storage")
    req = urllib.request.Request(url, headers={"User-Agent": "bento-registry/1"})
    try:
        with urllib.request.urlopen(req, timeout=TIMEOUT) as r:
            data = r.read(MAX_BYTES + 1)
    except (urllib.error.URLError, socket.timeout, OSError) as e:
        raise HubError(f"couldn't download the package ({getattr(e, 'reason', e)})") from None
    if len(data) > MAX_BYTES:
        raise HubError("the package is over 2 MB")
    return data


# ---------------------------------------------------------------------------
# Signing in: a code by email
# ---------------------------------------------------------------------------

def _clean_email(email: str) -> str:
    email = (email or "").strip().lower()
    if not re.fullmatch(r"[^@\s]{1,64}@[^@\s]{1,190}\.[a-z]{2,24}", email):
        raise HubError("that doesn't look like an email address")
    return email


def masked(email: str) -> str:
    if "@" not in (email or ""):
        return ""
    user, dom = email.split("@", 1)
    return (user[:2] + "…" if len(user) > 2 else user[:1] + "…") + "@" + dom


#: What the registry's sign-in says when it can't send or take a code, in words a person can act on.
#: The registry's own message is kept after it, because that is what the person running it needs.
_SEND_FAILED = ("the registry couldn't send the email: its mail sender refused it. "
                "Try again in a few minutes. If it keeps failing, the registry's email setup needs fixing")
_TOO_MANY = "too many sign-in codes were asked for. Wait a while, then try again"
_BAD_CODE = "that code is wrong or has expired. Ask for a new one"


def _login_words(e: "HubError", sending: bool) -> "HubError":
    """A sign-in refusal as a sentence, with what the registry said in brackets."""
    raw = str(e)
    low = raw.lower()
    if sending and ("sending" in low or "smtp" in low or ("mail" in low and e.status >= 500)):
        words = _SEND_FAILED
    elif "seconds" in low and "after" in low:
        words = "a code was just sent. Wait a minute before asking for another"
    elif e.status == 429 or "rate limit" in low:
        words = _TOO_MANY
    elif not sending and ("expired" in low or "invalid" in low or "otp" in low):
        words = _BAD_CODE
    elif e.status >= 500:
        words = "the registry's sign-in had a problem. Try again in a few minutes"
    else:
        return e
    return HubError(f"{words} (the registry said: {raw})", e.status, e.extra)


def start_login(email: str) -> dict:
    """Send a sign-in code to this address. A new address becomes an account."""
    email = _clean_email(email)
    try:
        _call("POST", "/auth/v1/otp", {"email": email, "create_user": True})
    except HubError as e:
        raise _login_words(e, sending=True) from None
    st = _read_state()
    st["pending_email"] = email
    _write_state(st)
    return {"sent": True, "to": masked(email)}


def finish_login(code: str, email: str = "") -> dict:
    """Trade the emailed code for a session. The refresh token goes in the vault."""
    st = _read_state()
    email = _clean_email(email or st.get("pending_email") or "")
    code = re.sub(r"\s+", "", code or "")
    if not re.fullmatch(r"[0-9]{6,10}", code):
        raise HubError("the code is the 6 to 10 digits in the email")
    try:
        tok = _call("POST", "/auth/v1/verify", {"type": "email", "email": email, "token": code})
    except HubError as e:
        raise _login_words(e, sending=False) from None
    _keep_session(tok)
    st = _read_state()
    st.pop("pending_email", None)
    st.update(email=email, user_id=((tok.get("user") or {}).get("id") or ""), signed_in_at=time.time())
    _write_state(st)
    prof = _profile(tok["access_token"], st["user_id"])
    if prof:
        st["handle"] = prof.get("handle") or ""
        _write_state(st)
    return status()


def _keep_session(tok: dict) -> None:
    from . import vault
    if not tok.get("access_token") or not tok.get("refresh_token"):
        raise HubError("the registry didn't return a session")
    vault.put(VAULT_NAME, tok["refresh_token"])
    _ACCESS[_uid()] = (tok["access_token"], time.time() + int(tok.get("expires_in") or 3600) - 60)


def _token() -> str:
    """A live access token, refreshed from the vault when it has run out."""
    from . import vault
    hit = _ACCESS.get(_uid())
    if hit and hit[1] > time.time():
        return hit[0]
    refresh = vault.get(VAULT_NAME, actor="registry")
    if not refresh:
        raise HubError("sign in to the Bento registry first", 401)
    try:
        tok = _call("POST", "/auth/v1/token?grant_type=refresh_token", {"refresh_token": refresh})
    except HubError as e:
        if e.status in (400, 401, 403):
            raise HubError("your registry session has ended; sign in again", 401) from None
        raise
    _keep_session(tok)
    return tok["access_token"]


def logout() -> dict:
    from . import vault
    try:
        _call("POST", "/auth/v1/logout", {}, token=_token())
    except HubError:
        pass
    _ACCESS.pop(_uid(), None)
    try:
        vault.forget(VAULT_NAME)
    except Exception:                                             # noqa: BLE001
        pass
    st = _read_state()
    for k in ("email", "user_id", "handle", "signed_in_at", "pending_email"):
        st.pop(k, None)
    _write_state(st)
    return status()


def _profile(token: str, user_id: str) -> dict | None:
    rows = _call("GET", "/rest/v1/profiles?select=handle&id=eq." + urllib.parse.quote(user_id),
                 token=token)
    return rows[0] if rows else None


# Names that read as Bento itself, kept for the registry's admins by the project's
# migration 003 (the same list; a test compares them). A listing under one of these
# is Bento's own, which is what the Store's mark says. Bento publishes as "bentoboxos",
# the name of its site (bentoboxos.com), so a listing maps to where it is described.
RESERVED = ("bentoboxos", "bento", "bentobox", "bento-ai", "bentoai", "bento-os",
            "bento-team", "official", "registry", "admin", "support")
OFFICIAL = "bentoboxos"


def set_handle(handle: str) -> dict:
    """The publisher name shown on every listing. The email is never shown."""
    handle = (handle or "").strip().lower()
    if not HANDLE.fullmatch(handle):
        raise HubError("a publisher name is 3 to 32 lower case letters, digits and dashes")
    # a reserved name is tried anyway: the registry decides, and lets its admins have it
    st = _read_state()
    tok = _token()
    try:
        if _profile(tok, st.get("user_id", "")):
            _call("PATCH", "/rest/v1/profiles?id=eq." + st["user_id"], {"handle": handle}, token=tok)
        else:
            _call("POST", "/rest/v1/profiles", {"id": st["user_id"], "handle": handle}, token=tok)
    except HubError as e:
        if "duplicate" in str(e) or e.status == 409:
            raise HubError(f"'{handle}' is taken; try another") from None
        if "kept for Bento" in str(e):
            raise HubError(f"'{handle}' is kept for Bento's own listings; choose another name") from None
        raise
    st["handle"] = handle
    _write_state(st)
    return status()


# ---------------------------------------------------------------------------
# This machine's key
# ---------------------------------------------------------------------------

def _ensure_key() -> tuple[str, str]:
    """(key_id, public_b64). Made once; the private half stays in this home."""
    from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
    from cryptography.hazmat.primitives.serialization import (Encoding, NoEncryption,
                                                              PrivateFormat, PublicFormat)
    p = _key_path()
    if p.exists():
        priv = Ed25519PrivateKey.from_private_bytes(base64.b64decode(p.read_bytes()))
    else:
        priv = Ed25519PrivateKey.generate()
        raw = priv.private_bytes(Encoding.Raw, PrivateFormat.Raw, NoEncryption())
        tmp = p.with_suffix(".tmp")
        fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
        with os.fdopen(fd, "wb") as f:
            f.write(base64.b64encode(raw))
        os.replace(tmp, p)
    pub = priv.public_key().public_bytes(Encoding.Raw, PublicFormat.Raw)
    return key_id_of(pub), base64.b64encode(pub).decode()


def key_id_of(raw_pub: bytes) -> str:
    return "bm-" + hashlib.sha256(raw_pub).hexdigest()[:16]


def _sign(data: bytes) -> str:
    from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
    priv = Ed25519PrivateKey.from_private_bytes(base64.b64decode(_key_path().read_bytes()))
    return base64.b64encode(priv.sign(("sha256:" + hashlib.sha256(data).hexdigest()).encode())).decode()


def register_machine(name: str = "") -> dict:
    """Tie this Bento to the signed-in person, so it may publish for them."""
    from . import config as cfgmod
    st = _read_state()
    tok = _token()
    key_id, pub = _ensure_key()
    name = re.sub(r"[\x00-\x1f\x7f]", "", (name or socket.gethostname() or "bento").strip())[:60] or "bento"
    rows = _call("GET", "/rest/v1/machines?select=key_id,revoked_at&key_id=eq." + key_id, token=tok)
    if rows and not rows[0].get("revoked_at"):
        st.update(key_id=key_id, machine=name)
        _write_state(st)
        return status()
    if rows:
        raise HubError("this machine's key was revoked; `bento registry register --new-key` makes a new one")
    _call("POST", "/rest/v1/machines",
          {"owner": st.get("user_id"), "name": name, "key_id": key_id, "public_key": pub,
           "version": _version(cfgmod)}, token=tok, headers={"Prefer": "return=minimal"})
    st.update(key_id=key_id, machine=name, registered_at=time.time())
    _write_state(st)
    return status()


def new_key() -> None:
    """Throw this machine's key away (after a revoke) so the next register makes another."""
    p = _key_path()
    if p.exists():
        p.rename(p.with_suffix(f".retired-{int(time.time())}"))
    st = _read_state()
    st.pop("key_id", None)
    _write_state(st)


def revoke_machine() -> dict:
    """Stop this machine publishing. What it already published stays signed by it."""
    st = _read_state()
    if not st.get("key_id"):
        raise HubError("this machine isn't registered")
    _call("PATCH", "/rest/v1/machines?key_id=eq." + st["key_id"],
          {"revoked_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())}, token=_token(),
          headers={"Prefer": "return=minimal"})
    st.pop("key_id", None)
    st["revoked"] = True
    _write_state(st)
    return status()


def _version(cfgmod=None) -> str:
    try:
        return (Path(__file__).parent / "VERSION").read_text().strip()[:40]
    except OSError:
        return ""


def status() -> dict:
    """What this face shows: signed in or not, as whom, and whether this machine may publish."""
    from . import vault
    st = _read_state()
    have = bool(st.get("user_id")) and bool(_has_session(vault))
    return {
        "hub": HUB_URL, "site": SITE,
        "signed_in": have,
        "email": masked(st.get("email", "")) if have else "",
        "handle": st.get("handle", "") if have else "",
        "registered": have and bool(st.get("key_id")),
        "key_id": st.get("key_id", "") if have else "",
        "machine": st.get("machine", "") if have else "",
        "pending": masked(st.get("pending_email", "")),
        "can_publish": have and bool(st.get("key_id")) and bool(st.get("handle")),
        "next": _next_step(have, st),
    }


def _has_session(vault) -> bool:
    try:
        return vault.has(VAULT_NAME)
    except Exception:                                             # noqa: BLE001
        return False


def _next_step(have: bool, st: dict) -> str:
    if not have:
        return "sign in with your email to publish; browsing needs no account"
    if not st.get("handle"):
        return "choose the publisher name shown on your listings"
    if not st.get("key_id"):
        return "register this machine so it can sign what you publish"
    return ""


# ---------------------------------------------------------------------------
# What gets published
# ---------------------------------------------------------------------------

def package(kind: str, store, cfg: dict, name: str = "", **kw) -> dict:
    """Build the package for an agent, a skill, a soul, a tool, a company or a scene. An app
    comes from the server's export, which owns its manifest."""
    from . import agentbundle
    if kind == "scene":
        from . import scenepack
        try:
            return scenepack.export(store, name or "")
        except ValueError as e:
            raise HubError(str(e)) from None
    if kind == "town":
        from . import townkit
        try:
            return townkit.package(cfg, store, name or "")
        except ValueError as e:
            raise HubError(str(e)) from None
    if kind == "reel":
        from . import reelstyle
        try:
            row = reelstyle.find(store, name or "")
            return reelstyle.export(store, name or "", reelstyle.example_for(store, row["id"]) if row and kw.get("example", True) else "")
        except ValueError as e:
            raise HubError(str(e)) from None
    if kind == "company":
        from . import companypack
        try:
            return companypack.export(cfg, store, cid=name or "")
        except ValueError as e:
            raise HubError(str(e)) from None
    if kind == "agent":
        try:
            bundle, _report = agentbundle.export(store, cfg, name=name or "", description=kw.get("description", ""),
                                                 apps=kw.get("apps", "none"), with_soul=bool(kw.get("with_soul")),
                                                 mcp=kw.get("mcp", "used"))
        except agentbundle.LeakRefusal as e:
            raise HubError(str(e), extra={"leaks": e.findings}) from None
        return bundle
    if kind == "skill":
        s = store.get_skill(name)
        if not s:
            raise HubError(f"there is no skill called '{name}' here")
        return {"format": KINDS["skill"], "name": s["name"], "description": s.get("description") or "",
                "content": s.get("content") or ""}
    if kind == "soul":
        from . import config as cfgmod
        text = cfgmod.load_soul()
        if not text.strip():
            raise HubError("this agent's soul is empty")
        return {"format": KINDS["soul"], "name": name or "soul", "content": text}
    if kind == "tool":
        conf = (cfg.get("mcp_servers") or {}).get(name)
        if not conf:
            raise HubError(f"there is no MCP server called '{name}' here")
        return {"format": KINDS["tool"], "name": name, "mcp": agentbundle.sanitize_mcp_conf(name, conf)}
    raise HubError(f"kind must be one of {', '.join(KINDS)}")


def with_licence(pkg: dict, lid: str, people: dict | None = None) -> dict:
    """The package with the licence its publisher chose, inside the bytes that are signed. A
    company also carries one for each person in it (`people`: name → licence id; anybody not
    named takes the company's)."""
    from . import licences
    try:
        if pkg.get("format") == KINDS["company"]:
            from . import companypack
            return companypack.with_licences(pkg, lid, people)
        return {**pkg, "licence": licences.stamp(lid)}
    except ValueError as e:
        raise HubError(str(e)) from None


def licence_for(kind: str, item: str) -> str:
    """The licence this account last published this thing under, so the next version starts there."""
    return str(((_read_state().get("licences") or {}).get(f"{kind}/{item}")) or "")


def remember_licence(kind: str, item: str, lid: str) -> None:
    st = _read_state()
    st.setdefault("licences", {})[f"{kind}/{item}"[:200]] = str(lid)[:40]
    _write_state(st)


def text_of(pkg: dict) -> str:
    """The exact bytes that are reported on, signed and stored."""
    return json.dumps(pkg, indent=1, ensure_ascii=False, sort_keys=True)


# Personal, not secret: shown to the person, never a refusal on its own.
_PERSONAL = (
    ("an email address", re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}")),
    ("a phone number", re.compile(r"(?<![\w.])\+?\d[\d ()-]{8,}\d(?![\w.])")),
    ("a home folder", re.compile(r"(/home/[A-Za-z0-9._-]+|/Users/[A-Za-z0-9._-]+|[A-Za-z]:\\\\?Users\\\\?[A-Za-z0-9._-]+)")),
    ("a private network address", re.compile(
        r"\b(10\.\d{1,3}|192\.168|172\.(1[6-9]|2\d|3[01])|100\.(6[4-9]|[7-9]\d|1[01]\d|12[0-7]))\.\d{1,3}\.\d{1,3}\b")),
    ("a local machine name", re.compile(r"\b[A-Za-z0-9-]{2,}\.(local|lan|internal|home\.arpa)\b")),
    ("a web address carrying a key", re.compile(r"https?://[^\s\"']*[?&](key|token|sig|signature|secret|auth|code)=[^\s\"'&]{6,}", re.I)),
)
# What the phone rule matches that is not a phone number: a bare run of digits (every app
# package's scan time is ten of them, and so is any timestamp) and a date written
# 2026-12-04. A number someone would ring has a + or a space, dash, dot or bracket in it.
_NOT_A_PHONE = re.compile(r"\d+|\d{4}-\d{2}-\d{2}")
_HARMLESS_EMAIL = re.compile(r"@(example\.(com|org|net)|users\.noreply\.github\.com|anthropic\.com)$|^(noreply|no-reply)@", re.I)


def _mask(s: str) -> str:
    s = s.strip()
    return s[:4] + "…" + s[-2:] if len(s) > 8 else s[:2] + "…"


def report(kind: str, text: str, pkg: dict | None = None) -> dict:
    """What this package carries that someone should look at before it is public.

    ``blocking`` (credentials, and an app this machine can't read as clean) stops
    the publish with no override. ``warnings`` (personal details) are the person's
    call. ``ack`` is the hash of these bytes; publish wants it back.
    """
    from . import agentbundle, appregistry
    pkg = pkg if pkg is not None else json.loads(text)
    blocking = [{"what": f["looks_like"], "line": f["line"], "excerpt": f["excerpt"]}
                for f in agentbundle.leak_scan(text)]
    warnings: list[dict] = []
    mine = _own_words()
    lines = text.split("\n")
    for label, rx in _PERSONAL:
        for i, ln in enumerate(lines, 1):
            for m in rx.finditer(ln):
                hit = m.group(0)
                if label == "an email address" and _HARMLESS_EMAIL.search(hit):
                    continue
                if label == "a phone number" and _NOT_A_PHONE.fullmatch(hit.strip()):
                    continue
                warnings.append({"what": label, "line": i, "excerpt": _mask(hit)})
                break
            if len([w for w in warnings if w["what"] == label]) >= 5:
                break
    for word, label in mine:
        for i, ln in enumerate(lines, 1):
            if word in ln.lower():
                warnings.append({"what": label, "line": i, "excerpt": _mask(word)})
                break
    security: dict = {}
    perms: list[str] = []
    needs: dict = {}
    if kind == "app":
        html = pkg.get("html") or ""
        man = pkg.get("manifest") or {}
        # the static scan is run again here; the AI's review is what the manifest carries
        security = appregistry.scan_block(html)
        ai = (man.get("security") or {}).get("ai")
        if isinstance(ai, dict):
            from . import apppublish
            security = {**security, "ai": ai, "verdict": apppublish.overall(security["verdict"], ai)}
        needs = man.get("needs") if isinstance(man.get("needs"), dict) else {}
        perms = sorted({f"{p.get('action')} {p.get('resource')}".strip()
                        for p in (man.get("permissions") or []) if isinstance(p, dict)})
        if pkg.get("checksum") != appregistry.package_checksum(man, html):
            blocking.append({"what": "the app's checksum doesn't match its contents", "line": 0, "excerpt": ""})
        prob = appregistry.author_problem(man)
        if prob:
            warnings.append({"what": prob, "line": 0, "excerpt": ""})
    elif kind == "agent":
        perms = sorted({f"{p.get('action')} {p.get('resource')}".strip()
                        for p in (pkg.get("permissions") or []) if isinstance(p, dict)})[:60]
    elif kind == "company":
        from . import companypack
        people = companypack.people_of(pkg)
        if not people:
            blocking.append({"what": "the company has nobody in it", "line": 0, "excerpt": ""})
        unlicensed = [p["name"] for p in people if not p["licence"]["id"]]
        if unlicensed:
            blocking.append({"what": "choose a licence for " + ", ".join(unlicensed[:6]), "line": 0, "excerpt": ""})
        perms = sorted({f"tool.use tool:{t}" for d in pkg.get("departments") or [] for p in d.get("people") or []
                        for t in p.get("tools") or []})[:60]
    elif kind == "dataset":
        from . import datapublish
        rows, why_not = datapublish.read_package(pkg)
        if why_not:
            blocking.append({"what": why_not, "line": 0, "excerpt": ""})
        claims = datapublish.clean_claims(pkg.get("claims") or {})
        for p in datapublish.problems(claims, rows):
            blocking.append({"what": "the claims aren't complete: " + p, "line": 0, "excerpt": ""})
    elif kind == "scene":
        # read by the reader that will read it on the other machine; what it would drop is said
        from . import scenepack
        try:
            _world, left = scenepack.read(pkg)
            for w in left[:8]:
                blocking.append({"what": "a scene can't carry " + w, "line": 0, "excerpt": ""})
        except ValueError as e:
            blocking.append({"what": str(e), "line": 0, "excerpt": ""})
    elif kind == "town":
        from . import townkit
        try:
            for w in townkit.read(pkg)[1][:8]:
                blocking.append({"what": "a town can't carry " + w, "line": 0, "excerpt": ""})
        except ValueError as e:
            blocking.append({"what": str(e), "line": 0, "excerpt": ""})
    elif kind == "reel":
        from . import reelstyle
        try:
            for w in reelstyle.read(pkg)[2][:8]:
                blocking.append({"what": "it wouldn't arrive whole: " + w, "line": 0, "excerpt": ""})
        except ValueError as e:
            blocking.append({"what": str(e), "line": 0, "excerpt": ""})
    elif kind == "tool":
        mcp = pkg.get("mcp") or {}
        if mcp.get("command"):
            warnings.append({"what": "this tool starts a program on the machine that installs it",
                             "line": 0, "excerpt": str(mcp.get("command"))[:40]})
    from . import apppublish as _ap
    mine_terms = ((pkg.get("manifest") or {}).get("disclaimer") if kind == "app" else pkg.get("disclaimer")) or ""
    if _ap.takes_bento_out(str(mine_terms)):
        blocking.append({"what": "the disclaimer says Bento is liable for it or warrants it; Bento's own terms "
                                 "go with every listing and can't be changed", "line": 0, "excerpt": ""})
    verdict = "blocked" if blocking else (security.get("verdict") or "pass")
    if verdict == "pass" and warnings:
        verdict = "review"
    return {"kind": kind, "bytes": len(text.encode()), "ack": hashlib.sha256(text.encode()).hexdigest(),
            "blocking": blocking, "warnings": warnings, "verdict": verdict,
            "security": {k: security[k] for k in ("verdict", "scanner", "findings", "ai") if k in security},
            "permissions": perms, "needs": needs, "needs_words": _needs_words(needs) if kind == "app" else [],
            "media": (pkg.get("manifest") or {}).get("media") or [] if kind == "app" else [],
            "readme": ((pkg.get("manifest") or {}).get("readme") or "") if kind == "app" else "",
            "dependencies": ((pkg.get("manifest") or {}).get("dependencies") or []) if kind == "app" else [],
            "requirements": ((pkg.get("manifest") or {}).get("requirements") or "") if kind == "app" else "",
            "disclaimer": ((pkg.get("manifest") or {}).get("disclaimer") or "") if kind == "app" else "",
            # a dataset's claims, as signed and as sentences (datapublish.py)
            **(_dataset_fields(pkg) if kind == "dataset" else {}),
            # a company's people, each with the licence they carry, and how those sit together
            **(_company_fields(pkg) if kind == "company" else {}),
            # a scene, in sentences: the setting, the look, the feelings it names
            **(_scene_fields(pkg) if kind == "scene" else {}),
            **(_town_fields(pkg) if kind == "town" else {}),
            **(_reel_fields(pkg) if kind == "reel" else {}),
            # Bento's own clause, beside the publisher's words on every kind, never inside them
            "bento_terms": _ap.BENTO_CLAUSE,
            "ok": not blocking}


def _reel_fields(pkg: dict) -> dict:
    from . import reelstyle
    try:
        s, ex, _left = reelstyle.read(pkg)
        return {"reel_words": reelstyle.words(s) + ([f"Comes with a reel to start from: {ex['title']}."] if ex else [])}
    except ValueError:
        return {"reel_words": []}


def _town_fields(pkg: dict) -> dict:
    from . import townkit
    try:
        return {"town_words": townkit.words(townkit.read(pkg)[0])}
    except ValueError:
        return {"town_words": []}


def _scene_fields(pkg: dict) -> dict:
    from . import scenepack
    try:
        d, _left = scenepack.read(pkg)
    except ValueError:
        return {"scene_words": []}
    return {"scene_words": scenepack.words(d), "scene_kit": d["kit"]}


def _dataset_fields(pkg: dict) -> dict:
    from . import datapublish
    claims = datapublish.clean_claims(pkg.get("claims") or {})
    return {"claims": claims, "claims_words": datapublish.words(claims), "tags": list(pkg.get("tags") or [])[:8],
            "licence": claims.get("licence") or "", "rows": int(pkg.get("count") or 0),
            "readme": pkg.get("readme") or "", "disclaimer": pkg.get("disclaimer") or ""}


def _company_fields(pkg: dict) -> dict:
    from . import companypack
    mix = companypack.licence_mix(pkg)
    return {"people": companypack.people_of(pkg), "licence_mix": mix["words"],
            "people_licences": {p["name"]: p["licence"]["id"] for p in mix["people"]},
            "departments": [str(d.get("name") or "") for d in pkg.get("departments") or [] if isinstance(d, dict)][:12],
            "look": {k: (pkg.get("look") or {}).get(k) for k in ("style", "look", "pet")}}


def _needs_words(n: dict) -> list[str]:
    from . import apppublish
    return apppublish.needs_words(n)


def _own_words() -> list[tuple[str, str]]:
    """This person's and this machine's own names, which shouldn't travel by accident."""
    out: list[tuple[str, str]] = []
    st = _read_state()
    em = (st.get("email") or "").lower()
    if em:
        out.append((em, "your registry email"))
    try:
        host = socket.gethostname().lower()
        if len(host) >= 4 and host not in ("localhost", "bento", "raspberrypi", "ubuntu"):
            out.append((host, "this machine's name"))
    except OSError:
        pass
    try:
        user = os.environ.get("USER", "").lower()
        if len(user) >= 4 and user not in ("root", "user", "admin", "pi"):
            out.append((user, "your login name"))
    except Exception:                                             # noqa: BLE001
        pass
    return out


def publish(kind: str, slug: str, version: str, text: str, *, ack: str, name: str = "",
            summary: str = "", icon: str = "", notes: str = "", app_id: str = "",
            media_from: Path | None = None) -> dict:
    """Send a package. Refuses before the network when the report blocks, when the
    person hasn't seen the report for these bytes, or when this machine can't sign."""
    if kind not in KINDS:
        raise HubError(f"kind must be one of {', '.join(KINDS)}")
    slug = (slug or "").strip().lower()
    if not SLUG.fullmatch(slug):
        raise HubError("the address name is lower case letters, digits and dashes, 2 to 64 long")
    if not VERSION.fullmatch(version or ""):
        raise HubError("a version is numbers with dots, like 1.2.0")
    data = text.encode()
    if not data or len(data) > MAX_BYTES:
        raise HubError("the package is empty or over 2 MB")
    rep = report(kind, text)
    if not rep["ok"]:
        raise HubError("this won't be published: " + "; ".join(
            f"{b['what']}" + (f" on line {b['line']}" if b["line"] else "") for b in rep["blocking"]),
            extra={"report": rep})
    if ack != rep["ack"]:
        raise HubError("look at the report for this exact package first", extra={"report": rep})
    st = status()
    if not st["signed_in"]:
        raise HubError("sign in to the Bento registry first", 401)
    if not st["handle"]:
        raise HubError("choose a publisher name first")
    if not st["registered"]:
        raise HubError("register this machine first")
    media = rep.get("media") or []
    files: list[dict] = []
    if media:
        from . import apppublish
        if not app_id and not media_from:
            raise HubError("the pictures belong to an app on this machine; check it again from the Store")
        try:
            # a package file carries its pictures in a `media` folder beside it (registry/apps/<name>/media)
            files = (apppublish.files_in(media_from, media) if media_from
                     else apppublish.files_for(home(), app_id, media))
        except ValueError as e:
            raise HubError(str(e)) from None
    from . import licences
    if kind == "dataset":
        # a dataset's licence is a data licence, chosen with its claims (datapublish.LICENCES),
        # because it has to fit the data's source; report() already blocks one with none
        lic_id = str(rep.get("licence") or "")
    else:
        lic_id = licences.of(json.loads(text))["id"]
    if not lic_id:
        raise HubError("choose the licence it's shared under, then check it again")
    ai = (rep.get("security") or {}).get("ai") or {}
    body = {
        "kind": kind, "slug": slug, "version": version, "package": text, "media": files,
        "key_id": st["key_id"], "signature": _sign(data),
        "name": name, "summary": summary, "icon": icon, "notes": notes,
        "permissions": rep["permissions"],
        "report": {"verdict": rep["verdict"], "warnings": len(rep["warnings"]),
                   "warned": sorted({w["what"] for w in rep["warnings"]}),
                   "security": rep["security"].get("verdict", ""),
                   "checked_by": "bento " + _version(),
                   # who reviewed it, with what and when: inside the signed manifest too
                   "ai": {k: ai[k] for k in ("model", "at", "verdict", "findings", "why", "format") if k in ai},
                   "needs": rep.get("needs") or {}, "needs_words": rep.get("needs_words") or [],
                   "dependencies": rep.get("dependencies") or [], "requirements": rep.get("requirements") or "",
                   "bento_terms": rep.get("bento_terms") or "",
                   # also inside the package (a dataset's is in its claims); here so the registry's pages show it
                   "licence": lic_id,
                   **({k: rep.get(k) for k in ("claims", "claims_words", "tags", "rows")}
                      if kind == "dataset" else {}),
                   # a company: each person's licence and its departments, for the registry's pages
                   **({k: rep.get(k) for k in ("people_licences", "departments", "look")}
                      if kind == "company" else {}),
                   **({k: rep.get(k) for k in ("scene_words", "scene_kit")} if kind == "scene" else {}),
                   **({"town_words": rep.get("town_words")} if kind == "town" else {}),
                   **({"reel_words": rep.get("reel_words")} if kind == "reel" else {})},
    }
    out = _call("POST", "/functions/v1/publish", body, token=_token())
    if isinstance(out, dict) and files and not out.get("media"):
        out["media_note"] = ("the registry kept the app but not its pictures: it needs its update "
                             "for pictures first")
    return out


# ---------------------------------------------------------------------------
# Reading the registry: open to everyone
# ---------------------------------------------------------------------------

def search(q: str = "", kind: str = "", limit: int = 50) -> list[dict]:
    params = {"select": "kind,slug,name,summary,icon,icon_url,downloads,publisher,latest,verdict,version_count,updated_at",
              "order": "downloads.desc,updated_at.desc", "limit": str(max(1, min(int(limit), 200)))}
    if kind:
        if kind not in KINDS:
            raise HubError(f"kind must be one of {', '.join(KINDS)}")
        params["kind"] = "eq." + kind
    q = re.sub(r"[^\w\s-]", " ", (q or "")).strip()[:60]
    if q:
        params["or"] = f"(name.ilike.*{q}*,summary.ilike.*{q}*,slug.ilike.*{q}*)"
    try:
        return _call("GET", "/rest/v1/catalog?" + urllib.parse.urlencode(params))
    except HubError as e:
        if e.status != 400:
            raise
        # a registry that hasn't had its pictures update has no icon_url yet
        params["select"] = params["select"].replace("icon_url,", "")
        return _call("GET", "/rest/v1/catalog?" + urllib.parse.urlencode(params))


#: Said to whoever is asked for a NEW app in a chat (create_app's description, executors.new_app_note):
#: what somebody already shared is a tap away and free, so it is offered before anything is built.
REGISTRY_FIRST = ("Before you build a NEW app, look in the Bento Registry once: registry_search with kind "
                  "app and the words of what was asked. If a listing does what was asked, don't build yet: "
                  "name it, say it's free to get from the registry, and ask whether to get it (registry_check, "
                  "then registry_install when they say yes) or build their own. Build straight away when "
                  "nothing fits, when the registry can't be reached, or when they said to build their own.")

#: Words a request to build something is made of that say nothing about WHAT: "build me an app that…"
_ASKING = frozenset("""a an the and or of for to in on at by with from into my me i we our your you it its
this that these those some any can could would should will please make build create write give want need
new small simple little app apps application tool page widget something thing shows show lets let which
where when what how who has have had be is are was were do does just also like using use every each
them they their there then than about over more most very really good nice one two all can't don't""".split())


def keywords(text: str, most: int = 6) -> list[str]:
    """The words of a request that name what it is about, longest first, at most `most`."""
    seen: list[str] = []
    for w in re.findall(r"[a-z0-9][a-z0-9-]{2,}", (text or "").lower()):
        w = w.strip("-")
        if len(w) > 4 and w.endswith("s") and not w.endswith(("ss", "is", "us")):
            w = w[:-1]                                   # "reminders" finds a "reminder" app too
        if len(w) >= 3 and w not in _ASKING and w not in seen:
            seen.append(w)
    return sorted(seen, key=len, reverse=True)[:most]


def similar(text: str, kind: str = "app", limit: int = 4) -> list[dict]:
    """What the registry already has for a request in words, before somebody builds it.

    One query for any of the request's words, then ranked here by how many of them each
    listing names (name counts twice). A listing must name at least one; with two or more
    words asked about, at least two, or "a stock tracker" offers every app saying "stock"."""
    words = keywords(text)
    if not words:
        return []
    params = {"select": "kind,slug,name,summary,icon,icon_url,downloads,publisher,latest,verdict,version_count",
              "order": "downloads.desc", "limit": "60",
              "or": "(" + ",".join(f"{c}.ilike.*{w}*" for w in words for c in ("name", "summary", "slug")) + ")"}
    if kind:
        if kind not in KINDS:
            raise HubError(f"kind must be one of {', '.join(KINDS)}")
        params["kind"] = "eq." + kind
    try:
        rows = _call("GET", "/rest/v1/catalog?" + urllib.parse.urlencode(params))
    except HubError as e:
        if e.status != 400:
            raise
        params["select"] = params["select"].replace("icon_url,", "")
        rows = _call("GET", "/rest/v1/catalog?" + urllib.parse.urlencode(params))
    need = 1 if len(words) < 2 else 2
    out = []
    for r in rows or []:
        name = f"{r.get('name') or ''} {r.get('slug') or ''}".lower()
        about = str(r.get("summary") or "").lower()
        hit = [w for w in words if w in name or w in about]
        if len(hit) < need:
            continue
        out.append({**r, "matched": hit,
                    "_score": sum(2 if w in name else 1 for w in hit) + min(int(r.get("downloads") or 0), 999) / 1e4})
    out.sort(key=lambda r: r["_score"], reverse=True)
    for r in out:
        r.pop("_score", None)
    return out[:max(1, int(limit))]


def review_words(out: dict) -> str:
    """The registry's own review of a push, in one or two sentences: held and why, or its verdict.
    The registry reviews every push itself, an update by what it changes (bento-box-os-com:
    supabase/functions/publish/review.ts); a serious finding holds the version for a person."""
    rv = (out or {}).get("review") or {}
    model = f" ({rv['model']})" if rv.get("model") else ""
    if out.get("held"):
        return (f"The registry is holding this version for review{model}: {out.get('held_why') or rv.get('summary') or 'it asked for a person to look'}. "
                "It isn't listed or downloadable until the registry's admins release it; its page keeps showing the version before.")
    verdict = rv.get("verdict") or ""
    if verdict == "unchecked":
        return f"The registry couldn't review it this time ({rv.get('why') or 'no reason given'}), so it is listed as not reviewed."
    if verdict == "concerns":
        notes = "; ".join(f.get("note", "") for f in (rv.get("findings") or [])[:3] if f.get("note"))
        return f"The registry's review{model} has notes, shown on its page: {notes or rv.get('summary', '')}"
    if verdict == "pass":
        d = rv.get("delta") or {}
        what = (f"the changes since {d['against']}" if d.get("against") else "it")
        return f"The registry's review{model} checked {what} and found nothing to hold."
    return ""


def versions(kind: str, slug: str) -> list[dict]:
    rows = _call("GET", "/rest/v1/listings?select=id&kind=eq.{}&slug=eq.{}".format(
        urllib.parse.quote(kind), urllib.parse.quote(slug)))
    if not rows:
        return []
    return _call("GET", "/rest/v1/versions?select=version,notes,downloads,created_at,yanked,permissions,report"
                 "&order=created_at.desc&listing_id=eq." + rows[0]["id"])


def owner_of(kind: str, slug: str) -> str:
    """The publisher name on a listing, or '' when nobody has that address yet."""
    rows = _call("GET", "/rest/v1/catalog?select=publisher&kind=eq.{}&slug=in.({})".format(
        urllib.parse.quote(kind), urllib.parse.quote(slug)))
    return str((rows or [{}])[0].get("publisher") or "") if isinstance(rows, list) else ""


def own_address(kind: str, slug: str, handle: str) -> tuple[str, str]:
    """An address this publisher can publish to: the one asked for, or, when another publisher
    holds it, the same with this publisher's name on it. Returns (slug, whose it was).
    The registry refuses a push to somebody else's listing ("belongs to another publisher"),
    and the report used to offer that address for a new app with a common name."""
    if not slug or not handle:
        return slug, ""
    try:
        whose = owner_of(kind, slug)
    except Exception:                                             # noqa: BLE001
        return slug, ""
    if not whose or whose == handle:
        return slug, ""
    mine = f"{slug}-{handle}"[:64].strip("-")
    return mine, whose


def parse_ref(ref: str) -> tuple[str, str, str]:
    """`kind/slug[@version]` → (kind, slug, version)."""
    ref = (ref or "").strip()
    m = re.fullmatch(r"(app|agent|skill|soul|tool|dataset|company|scene|town|reel)/([a-z0-9][a-z0-9-]{0,62}[a-z0-9])(?:@([0-9.]+))?", ref)
    if not m:
        raise HubError("name it as kind/name, like app/hello-notes or skill/pdf-tables@1.2")
    return m.group(1), m.group(2), m.group(3) or ""


def fetch(kind: str, slug: str, version: str = "", cfg: dict | None = None) -> dict:
    """Download one version and check it here: the hash, the publisher's signature,
    a revoked key, and whether this publisher is the one seen last time."""
    from cryptography.exceptions import InvalidSignature
    from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey

    from . import appregistry
    q = {"kind": kind, "slug": slug}
    if version:
        q["version"] = version
    meta = _call("GET", "/functions/v1/download?" + urllib.parse.urlencode(q))
    data = _fetch_bytes(meta.get("url") or "")
    digest = hashlib.sha256(data).hexdigest()
    if digest != meta.get("sha256"):
        raise HubError("the downloaded file doesn't match the registry's record of it; it wasn't installed")
    pub = meta.get("publisher_key") or ""
    if not pub or key_id_of(base64.b64decode(pub)) != meta.get("key_id"):
        raise HubError("the publisher's key doesn't match the one that signed this")
    try:
        Ed25519PublicKey.from_public_bytes(base64.b64decode(pub)).verify(
            base64.b64decode(meta.get("signature") or ""), ("sha256:" + digest).encode())
    except (InvalidSignature, ValueError):
        raise HubError("the publisher's signature doesn't match the file; it wasn't installed") from None
    text = data.decode()
    pkg = json.loads(text)
    if pkg.get("format") != KINDS.get(kind):
        raise HubError(f"the file isn't a {kind} package")
    pins = (((cfg or {}).get("registry") or {}).get(PINS_KEY)) or {}
    pin_status, pin_note = appregistry.tofu_check(pins, f"{kind}/{slug}", "bento-registry", meta["key_id"])
    from . import licences
    return {"kind": kind, "slug": slug, "version": meta.get("version"), "name": meta.get("name"),
            # a dataset shows its data licence with its claims instead
            "licence": None if kind == "dataset" else licences.of(pkg),
            "publisher": meta.get("publisher"), "revoked": bool(meta.get("revoked")),
            "key_id": meta["key_id"], "sha256": digest, "notes": meta.get("notes") or "",
            "report": meta.get("report") or {}, "permissions": meta.get("permissions") or [],
            "pin_status": pin_status, "pin_note": pin_note, "package": pkg, "text": text,
            "local": report(kind, text, pkg)}


def pin(cfg: dict, got: dict, app_id: str = "", local: str = "") -> dict:
    """Record the publisher's key for this listing after the person installed it, with the
    version and, for an app, which app here it became: what appupdates checks against."""
    from . import appregistry
    reg = cfg.setdefault("registry", {})
    pins = reg.setdefault(PINS_KEY, {})
    ref = f"{got['kind']}/{got['slug']}"
    src = got.get("source") or ""
    pins = appregistry.tofu_record(pins, ref, ("src:" + src) if src else "bento-registry",
                                   got["key_id"], "sha256:" + got["sha256"])
    pins[ref]["version"] = str(got.get("version") or "")[:20]
    if src:
        pins[ref]["from"] = str(src)[:20]           # a registry the person added (regsources.py)
    pins[ref]["name"] = str(got.get("name") or "")[:80]
    if got.get("publisher"):
        pins[ref]["publisher"] = str(got["publisher"])[:40]   # whose listing it is: only they update it
    if app_id:
        pins[ref]["app_id"] = str(app_id)[:40]
    if local:
        pins[ref]["local"] = str(local)[:80]       # the skill or tool it became here
    reg[PINS_KEY] = pins
    return cfg


def install_checked(got: dict, store, cfg: dict, update: bool = False, souls: Path | None = None) -> dict:
    """Install a checked skill, soul, tool or scene (a `fetch()` result). A skill never replaces one by
    the same name, a soul is saved beside the agent's and never adopted, and a tool lands
    switched off with its keys to fill in. The caller saves `cfg`.

    `update` is a newer version of something installed from the same listing (appupdates.py):
    it replaces only the skill or tool that listing's pin names, so it can never be a way to
    overwrite one of your own. An updated tool keeps the keys you filled in and is switched off
    again, because what it runs may have changed. Apps and agents have their own screens."""
    p, kind, ref = got["package"], got["kind"], f"{got['kind']}/{got['slug']}@{got['version']}"
    pinned = (((cfg.get("registry") or {}).get(PINS_KEY)) or {}).get(f"{kind}/{got['slug']}") or {}
    mine = str(pinned.get("local") or pinned.get("name") or "")
    if update and not pinned:
        raise HubError("this wasn't installed from the registry here, so there's nothing to update", 409)
    if kind == "skill":
        nm = (p.get("name") or got["slug"]).strip()[:80]
        have = store.get_skill(nm)
        if update and not have and mine and store.get_skill(mine):
            nm, have = mine, store.get_skill(mine)
        if have and not update:
            raise HubError(f"you already have a skill called '{nm}'; it was left as it is", 409)
        if have and not str(have.get("source") or "").startswith(f"bento-registry:skill/{got['slug']}@"):
            raise HubError(f"the skill '{nm}' here isn't the one from this listing; it was left as it is", 409)
        update = bool(have)
        store.save_skill(nm, str(p.get("description") or "")[:300], str(p.get("content") or ""),
                         source="bento-registry:" + ref)
        where = f"skill '{nm}'"
    elif kind == "soul":
        d = souls or (_dir() / "souls")
        d.mkdir(parents=True, exist_ok=True)
        f = d / f"{got['slug']}-{got['version']}.md"
        f.write_text(str(p.get("content") or ""))
        nm, where = f.name, str(f)
    elif kind == "tool":
        mcp = p.get("mcp") or {}
        nm = re.sub(r"[^A-Za-z0-9_-]", "-", str(p.get("name") or got["slug"]))[:40]
        servers = cfg.setdefault("mcp_servers", {})
        if update and mine in servers:
            nm = mine
        elif update and nm in servers:
            raise HubError(f"the tool '{nm}' here isn't the one from this listing; it was left as it is", 409)
        elif nm in servers:
            raise HubError(f"you already have a tool called '{nm}'; it was left as it is", 409)
        update = nm in servers
        old = servers.get(nm) or {}
        conf = {k: mcp[k] for k in ("transport", "command", "args", "url") if mcp.get(k)}
        for part, tpl in (("env", "env_template"), ("headers", "headers_template")):
            if mcp.get(tpl):
                kept = old.get(part) or {}
                conf[part] = {k: kept.get(k, "") for k in mcp[tpl]}
        conf["enabled"] = False
        servers[nm] = conf
        where = f"tool '{nm}', switched off" + (" with your keys kept" if update else "")
    elif kind == "scene":
        # a World (scenepack.py): a new one beside yours, never opened for you; an update
        # replaces only the world this listing made here and keeps what happened in it
        from . import scenepack
        try:
            if update:
                made = scenepack.update(store, mine, p)
            else:
                made = scenepack.install(store, p)
        except ValueError as e:
            raise HubError(str(e), 409) from None
        nm = made["world"]["id"]
        where = f"scene '{made['world']['name']}', in the World's list"
        pin(cfg, got, local=nm)
        return {"ok": True, "installed": where, "updated": bool(update), "world": made["world"],
                "dropped": made["dropped"]}
    elif kind == "town":
        # a town or a look (townkit.py): on the shelf beside yours, never opened by itself
        from . import townkit
        try:
            row, left = townkit.update(store, mine, p) if update else townkit.install(store, p)
        except ValueError as e:
            raise HubError(str(e), 409) from None
        pin(cfg, got, local=row["id"])
        return {"ok": True, "installed": f"'{row['pkg']['name']}', on the Towns list", "updated": bool(update),
                "town": townkit.card(row), "dropped": left}
    elif kind == "reel":
        # a style for reels (reelstyle.py): in the list of looks beside yours; an update keeps your name for it
        from . import reelstyle
        try:
            made = reelstyle.install(store, {**p, "slug": got["slug"]}, mine if update else "")
        except ValueError as e:
            raise HubError(str(e), 409) from None
        pin(cfg, got, local=made["style"]["id"])
        return {"ok": True, "installed": f"'{made['style']['name']}', in the reel looks", "updated": bool(update),
                "style": made["style"], "reel": (made.get("reel") or {}).get("id") or "", "dropped": made["dropped"]}
    else:
        raise HubError("apps, agents and companies install through their own screens", 400)
    pin(cfg, got, local=nm)
    return {"ok": True, "installed": where, "updated": bool(update)}


def slug_of(name: str) -> str:
    s = re.sub(r"[^a-z0-9]+", "-", (name or "").lower()).strip("-")[:64].strip("-")
    return s if len(s) >= 2 else (s + "-x" if s else "")

# ---- What a chat's tools reach (tools.registry_*) --------------------------------------
#: The Store's own routes, filled by the server when it loads (report, publish, get, install,
#: search, updates), so a chat and the Store run one set of checks. Empty without a server.
DOORS: dict = {}

#: What registry_prepare / registry_check found, per person, kept for the approval card and
#: the step after it (CARD_TTL, as the Store keeps a report or a checked download).
_CARDS: dict = {}
CARD_TTL = 1800


def _card_key(what: str, key: str) -> tuple:
    from . import users as _users
    return (_users.current() or "", what, str(key or ""))


def remember_card(what: str, key: str, data: dict) -> None:
    now = time.time()
    for k in [k for k, v in _CARDS.items() if v["at"] < now - CARD_TTL]:
        _CARDS.pop(k, None)
    _CARDS[_card_key(what, key)] = {**data, "at": now}


def card(what: str, key: str) -> dict | None:
    got = _CARDS.get(_card_key(what, key))
    return got if got and got["at"] >= time.time() - CARD_TTL else None


def forget_card(what: str, key: str) -> None:
    _CARDS.pop(_card_key(what, key), None)


def card_text(what: str, key: str) -> str:
    """The approval card's body for registry_publish / registry_install: the check the agent
    read, word for word, so the person agrees to what was found and nothing else."""
    got = card(what, key)
    if not got:
        return ("Nothing was checked for this in the last half hour, so it will be refused: "
                + ("prepare it again" if what == "publish" else "check it again") + " first.")
    head = (f"Publish {got['kind']} '{got.get('name')}' to the Bento Registry as {got['kind']}/{got.get('slug')} "
            f"{got.get('version')}. Anyone will be able to download it.\n\n" if what == "publish"
            else f"Install {got['kind']} '{got.get('name')}' from the registry.\n\n")
    return head + str(got.get("text") or "")
