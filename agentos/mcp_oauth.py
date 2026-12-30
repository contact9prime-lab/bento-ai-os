"""OAuth for remote MCP servers — the reason the popular ones could not be added.

Before this, `MCPServer._run` opened an HTTP transport with static `headers` and
nothing else. That is enough for a server that takes an API key and no more, which
is why the http servers already configured on this machine work. Every *first-party*
remote server — Canva, Higgsfield, Notion, Linear, Figma, Replicate, fal — answers
an unauthenticated `initialize` with:

    HTTP/2 401
    www-authenticate: Bearer resource_metadata="https://…/.well-known/oauth-protected-resource/mcp"

so adding one by URL alone produced a server stuck in `error` forever. A catalogue
entry without this module would have been a dead control, which the honesty rules
forbid, so the two shipped together.

The protocol work is entirely the SDK's: `mcp.client.auth.OAuthClientProvider` does
RFC 9728 resource discovery, RFC 8414 server metadata, RFC 7591 dynamic client
registration and PKCE, then refreshes the token when it expires. This module supplies
the three things the SDK cannot know:

- **where tokens live** (`_Storage`),
- **how a human is shown the consent page** (`_redirect`),
- **how the answer gets back** (`_callback`, resolved by the callback route).

## Why the redirect URI carries the server name

Every pending authorisation needs to be told apart, and the obvious discriminator —
the OAuth `state` parameter — is generated inside the SDK where we cannot see it.
So each server gets its own redirect path, `/api/mcp/oauth/callback/<name>`, which
is registered with the provider at DCR time. Correlation is then structural rather
than something this module has to track and could get wrong when two servers are
authorising at once.

## Three faces

- **GUI** — Store shows Connect; the browser opens on this machine.
- **SUI** — identical, because the browser *is* on this machine.
- **TUI / headless / a phone** — there is no browser to open here, so the URL is
  stated (`bento mcp connect <name>` prints it, the TUI shows it) and can be opened
  anywhere. The callback is an ordinary HTTP route, so finishing the flow from a
  laptop against a headless box works — the one requirement is that the machine is
  reachable at `oauth_redirect_base`, which is why that is a setting and not a
  hardcoded `localhost`.
"""

from __future__ import annotations

import asyncio
import contextlib
import glob
import hashlib
import json
import os
import time
from pathlib import Path

from . import config as cfgmod
from . import users as usersmod

try:
    from mcp.client.auth import OAuthClientProvider, TokenStorage
    from mcp.shared.auth import (OAuthClientInformationFull, OAuthClientMetadata,
                                 OAuthToken)
    HAVE_OAUTH = True
    try:
        # mcp 2.x: the callback hands back a result object, with the issuer the redirect named
        from mcp.shared.auth import AuthorizationCodeResult
    except ImportError:
        AuthorizationCodeResult = None   # type: ignore[assignment,misc]   # mcp 1.x: a (code, state) tuple
except Exception:  # pragma: no cover - very old SDK
    OAuthClientProvider = None  # type: ignore
    TokenStorage = object       # type: ignore
    HAVE_OAUTH = False

# A token belongs to one account and one address. It lived here by server name alone, machine
# wide, so anyone who named a server `notion` and pointed it at their own URL was handed the
# admin's Notion token, and pointing it at the real URL gave them the admin's Notion.
# `_token_dir` is where it lives now; old files by name are moved on first use (`_read`).

#: How long a human has to finish the consent page before the attempt is abandoned.
#: Matches the SDK's own default; a shorter window punishes anyone who has to log in
#: and pick a workspace first.
AUTH_TIMEOUT = 300.0


# ---- pending authorisations -----------------------------------------------------
#
# One entry per server currently waiting for a human. The UI polls this (it is part
# of /api/mcp status) so a server mid-authorisation reads as "waiting for you" rather
# than as a connection that is simply slow.

class Pending:
    def __init__(self, name: str, url: str, uid: str = "", redirect: str = ""):
        self.name = name
        self.url = url
        self.uid = uid
        self.redirect = redirect          # where the service sends the browser back
        self.started = time.time()
        self.event = asyncio.Event()
        self.code = ""
        self.state: str | None = None
        self.iss: str | None = None       # RFC 9207: the issuer the redirect named, checked by mcp 2.x
        self.error = ""


_pending: dict[tuple[str, str], Pending] = {}     # (account, server name)
_notify = None    # async fn(dict) -> None — the websocket broadcast
_ui_probe = None  # fn() -> bool — is a UI actually watching right now?


def set_notifier(fn, ui_probe=None):
    """Wire in the websocket broadcast so the UI learns without polling.

    `ui_probe` answers "is anyone looking at a UI right now?", which decides who
    opens the consent tab. If a UI is connected it opens the page itself — it knows
    which machine the human is sitting at, and a phone driving a headless box must
    not have its consent page opened in another room. With nothing watching, this
    process is the only candidate and opens it here.
    """
    global _notify, _ui_probe
    _notify = fn
    _ui_probe = ui_probe


def _me() -> str:
    return usersmod.current() or ""


def pending_status() -> list[dict]:
    """What is waiting for this account right now. The URL carries the flow's `state`."""
    me = _me()
    return [{"name": p.name, "url": p.url, "waiting_for": int(time.time() - p.started),
             "returns_to": p.redirect}
            for (uid, _n), p in _pending.items() if uid == me]


def pending_url(name: str) -> str:
    p = _pending.get((_me(), name))
    return p.url if p else ""


def resolve(name: str, code: str, state: str | None, error: str = "", iss: str | None = None) -> bool:
    """Called by the callback route, as whoever the browser is signed in as. True if a flow
    of THEIRS was waiting: another account's browser finishes nothing."""
    p = _pending.get((_me(), name))
    if not p:
        return False
    p.code, p.state, p.error, p.iss = code, state, error, (str(iss)[:500] if iss else None)
    p.event.set()
    return True


def finish_pasted(name: str, address: str) -> str:
    """For a browser that can't come back here on its own (another computer, a phone, Bento on
    Railway): it ends on an address that doesn't load, and that address carries the code this
    machine is waiting for. Pasted here, it finishes the sign-in. '' on success, else a sentence.
    Only this server's own return path is taken, and only by the account that started it."""
    from urllib.parse import parse_qs, urlsplit
    try:
        u = urlsplit((address or "").strip())
    except ValueError:
        u = None
    if not u or not u.path.rstrip("/").endswith(f"/api/mcp/oauth/callback/{name}"):
        return ("That isn't the address the sign-in sent you to. Copy the whole address from the "
                f"browser's bar: it ends in /api/mcp/oauth/callback/{name}?code=…")
    q = parse_qs(u.query)
    one = lambda k: (q.get(k) or [""])[0]                                              # noqa: E731
    if not (one("code") or one("error")):
        return "That address has no sign-in code in it. Sign in again and copy the address you land on."
    if not resolve(name, one("code"), one("state") or None, error=one("error"), iss=one("iss") or None):
        return f"Bento isn't waiting for a sign-in to '{name}' now. Press Sign in again."
    return ""


def cancel(name: str) -> bool:
    """Abandon a pending authorisation (the user closed the tab, or changed their mind)."""
    p = _pending.get((_me(), name))
    if not p:
        return False
    p.error = "cancelled"
    p.event.set()
    return True


# ---- token storage --------------------------------------------------------------

def _safe(name: str) -> str:
    return "".join(c for c in name if c.isalnum() or c in "-_.")[:64] or "server"


def _token_dir(uid: str) -> Path:
    # read at call time: tests and a restore move the home
    return usersmod.home_for(uid) / "oauth"


def _legacy_path(name: str) -> Path:
    return cfgmod.AGENTOS_HOME / "oauth" / f"{_safe(name)}.json"


def _token_path(name: str, url: str, uid: str | None = None) -> Path:
    who = _me() if uid is None else uid
    tag = hashlib.sha256(url.strip().encode()).hexdigest()[:16]
    return _token_dir(who) / f"{_safe(name)}-{tag}.json"


def _heir(uid: str) -> bool:
    """Who a token saved by name alone belongs to: the machine's owner. Without accounts that
    is the machine; with them, the first admin, who is the person the machine was adopted by."""
    if not usersmod.enabled():
        return not uid
    admins = [u["id"] for u in usersmod._read()["users"] if u.get("role") == "admin"]
    return bool(admins) and uid == admins[0]


class Locked(RuntimeError):
    """The sign-in is in the vault and can't be opened right now. Never the same as not having one."""


LOCKED_WORDS = ("Its sign-in is kept for while you're signed in. It connects by itself once you are, or choose "
                "Always for it under Settings, Your secrets")


def _read(name: str, url: str, uid: str | None = None) -> dict:
    who = _me() if uid is None else uid
    p = _token_path(name, url, who)
    old = _legacy_path(name)
    # An old file records no address, so it goes to the owner's server of this name once, and
    # to nobody else's. The first read under its new name is what keeps the connection.
    if not p.exists() and old.exists() and _heir(who):
        p.parent.mkdir(parents=True, exist_ok=True)
        with contextlib.suppress(OSError):
            p.parent.chmod(0o700)
        with contextlib.suppress(OSError):
            os.replace(old, p)
    try:
        raw = json.loads(p.read_text())
    except Exception:
        return {}
    ref = raw.get("vault") if isinstance(raw, dict) else None
    if not ref:
        if raw.get("tokens") or raw.get("client"):
            # a file from before the vault held these: moved in now, the file keeps a marker
            with contextlib.suppress(Exception):
                _write(name, url, raw, who)
        return raw
    from . import vault
    got = ""
    with contextlib.suppress(Exception), usersmod.as_user(who):
        got = vault.get(ref, f"MCP server {name}")
    if not got and vault.has(ref):
        # held, and not to be opened right now. Read as "no sign-in" it started a new one, whose first
        # step (registering again) was written over the tokens that were there all along.
        raise Locked(LOCKED_WORDS)
    try:
        return json.loads(got or "{}")
    except ValueError:
        return {}


def check_open(name: str, url: str) -> None:
    """Raises Locked when this server's sign-in is kept and can't be opened right now."""
    _read(name, url)


def _vault_name(p: Path) -> str:
    return "mcp.oauth." + p.stem


def _write(name: str, url: str, data: dict, uid: str | None = None):
    """The sign-in (tokens and the registered client) goes into the account's vault; the file
    keeps only a reference and whether there are tokens, so a listing never opens the vault."""
    who = _me() if uid is None else uid
    p = _token_path(name, url, who)
    p.parent.mkdir(parents=True, exist_ok=True)
    from . import vault
    with usersmod.as_user(who):
        ref = vault.put(_vault_name(p), json.dumps(data))
    marker = {"vault": ref, "has_tokens": bool(data.get("tokens")),
              "updated_at": data.get("updated_at") or time.time()}
    tmp = p.with_suffix(".tmp")
    fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(fd, "w") as f:
        json.dump(marker, f)
    os.replace(tmp, p)
    try:
        p.parent.chmod(0o700)
    except OSError:
        pass


def has_tokens(name: str, url: str) -> bool:
    try:
        raw = json.loads(_token_path(name, url).read_text())
    except Exception:
        raw = None
    if isinstance(raw, dict) and raw.get("vault"):
        return bool(raw.get("has_tokens"))
    with contextlib.suppress(Locked):
        return bool(_read(name, url).get("tokens"))
    return True


def signed_at(name: str, url: str) -> float:
    """When this sign-in was last renewed or made, or 0. The marker says it; the vault isn't opened."""
    try:
        raw = json.loads(_token_path(name, url).read_text())
        return float(raw.get("updated_at") or 0) if raw.get("has_tokens") else 0
    except Exception:                                                 # noqa: BLE001
        return 0


async def revoke(name: str, url: str) -> bool:
    """Tell the service to end this sign-in (RFC 7009), before it is forgotten here. True when the service said it did;
    many have no such door, and then its own settings page is where Bento is taken off."""
    try:
        raw = await asyncio.to_thread(_read, name, url)
    except Locked:
        return False
    tok, cl = raw.get("tokens") or {}, raw.get("client") or {}
    if not (tok.get("access_token") or tok.get("refresh_token")):
        return False
    try:
        asm = ((raw.get("documents") or {}).get("server") or (await _find_documents(url)).get("server") or {})
        door = str(asm.get("revocation_endpoint") or "")
        if not door:
            return False
        from . import mcp_client, netguard
        done = False
        async with netguard.client(timeout=8.0, local_ok=mcp_client._local_ok()) as c:
            for kind in ("refresh_token", "access_token"):
                if tok.get(kind):
                    form = {"token": tok[kind], "token_type_hint": kind, "client_id": str(cl.get("client_id") or "")}
                    if cl.get("client_secret"):
                        form["client_secret"] = cl["client_secret"]
                    done = (await c.post(door, data=form)).status_code == 200 or done
        return done
    except Exception:                                                 # noqa: BLE001
        return False


def forget(name: str) -> bool:
    """Disconnect: drop tokens AND the registered client.

    Both, deliberately. Keeping the DCR client registration would silently re-use an
    authorisation the user just asked to end — "Disconnect" has to mean the next
    connect asks again.
    """
    who = _me()
    gone = list(_token_dir(who).glob(f"{glob.escape(_safe(name))}-*.json"))
    # this name's old file is the owner's to forget, and nobody else's
    if _heir(who) and _legacy_path(name).exists():
        gone.append(_legacy_path(name))
    from . import vault
    for p in gone:
        with contextlib.suppress(Exception):
            with usersmod.as_user(who):
                vault.forget(_vault_name(p))
        with contextlib.suppress(OSError):
            p.unlink()
    return bool(gone)


class _Storage(TokenStorage):  # type: ignore[misc]
    """Token + client-registration storage, one JSON file per (account, server, address).
    The account is fixed when the connection starts, because the SDK calls back later."""

    def __init__(self, name: str, url: str, uid: str, redirect: str = ""):
        self.name, self.url, self.uid, self.redirect = name, url, uid, redirect
        self.found = None                     # fn() -> the service's own sign-in documents (_Provider)

    async def get_tokens(self):
        raw = _read(self.name, self.url, self.uid).get("tokens")
        return OAuthToken.model_validate(raw) if raw else None

    async def set_tokens(self, tokens) -> None:
        data = _read(self.name, self.url, self.uid)
        data["tokens"] = json.loads(tokens.model_dump_json(exclude_none=True))
        data["updated_at"] = time.time()
        if self.found and (docs := self.found()):
            data["found"] = docs              # where this sign-in is renewed, for the next start
        _write(self.name, self.url, data, self.uid)

    async def get_client_info(self):
        raw = _read(self.name, self.url, self.uid).get("client")
        # registered for another return address (a sign-in started from another browser): the
        # service would refuse this one, so Bento registers again for the address in use now
        if raw and self.redirect and self.redirect not in (raw.get("redirect_uris") or [self.redirect]):
            return None
        return OAuthClientInformationFull.model_validate(raw) if raw else None

    async def set_client_info(self, client_info) -> None:
        data = _read(self.name, self.url, self.uid)
        data["client"] = json.loads(client_info.model_dump_json(exclude_none=True))
        _write(self.name, self.url, data, self.uid)


# ---- the provider ---------------------------------------------------------------

#: A sign-in that never said how long it lasts is renewed once it is this old, before it is used.
STALE_S = 3000.0


def expiry(raw: dict) -> float | None:
    """When a kept access token runs out, from when it was written down. None when it never said."""
    t = raw.get("tokens") or {}
    try:
        return float(raw.get("updated_at") or 0) + float(t["expires_in"]) if t.get("expires_in") else None
    except (TypeError, ValueError):
        return None


async def _as_documents(c, issuer: str) -> dict:
    """An authorisation server's own description of itself (RFC 8414), or {}."""
    from urllib.parse import urlsplit
    u = urlsplit(issuer)
    path = u.path.strip("/")
    tries = ([f"{u.scheme}://{u.netloc}/.well-known/oauth-authorization-server/{path}",
              f"{issuer}/.well-known/oauth-authorization-server",
              f"{u.scheme}://{u.netloc}/.well-known/openid-configuration/{path}"] if path else
             [f"{issuer}/.well-known/oauth-authorization-server",
              f"{issuer}/.well-known/openid-configuration"])
    for t in tries:
        with contextlib.suppress(Exception):
            g = await c.get(t)
            if g.status_code == 200 and isinstance(g.json(), dict):
                return g.json()
    return {}


async def _find_documents(url: str) -> dict:
    """Where this server's sign-ins are renewed, asked of the server itself: for a sign-in kept
    before Bento wrote that down with it."""
    from . import mcp_client, netguard
    body = {"jsonrpc": "2.0", "id": 1, "method": "initialize",
            "params": {"protocolVersion": "2025-06-18", "capabilities": {}, "clientInfo": {"name": "bento", "version": "1"}}}
    with contextlib.suppress(Exception):
        async with netguard.client(timeout=10.0, local_ok=mcp_client._local_ok()) as c:
            r = await c.post(url, json=body, headers={"Accept": "application/json, text/event-stream"})
            www = r.headers.get("www-authenticate", "")
            if r.status_code != 401 or "resource_metadata" not in www:
                return {}
            res = (await c.get(www.split('resource_metadata="', 1)[-1].split('"', 1)[0])).json()
            issuer = str((res.get("authorization_servers") or [""])[0]).rstrip("/")
            asm = await _as_documents(c, issuer) if issuer else {}
            if asm:
                return {"resource": res, "server": asm, "issuer": issuer}
    return {}


class _Provider(OAuthClientProvider if HAVE_OAUTH else object):  # type: ignore[misc]
    """The SDK's provider, able to carry a sign-in over a restart.

    Reported as "every time I restart the service, why does INDmoney need to be signed in again".
    The SDK loads the kept tokens and nothing else. It didn't know the access token had run out, so
    it sent it, was answered 401, and a 401 starts a new sign-in: the refresh token that would have
    renewed it silently was never tried. And had it tried, it no longer knew WHERE, and would have
    asked `/token` on the tool server instead of the service's sign-in server. Both are kept with
    the tokens now, and a token that has run out is renewed before the first request."""

    _guessed = False                          # the age of this token is a guess, so a failed renewal isn't the end of it

    def documents(self) -> dict:
        x, out = self.context, {}
        for key, doc in (("resource", x.protected_resource_metadata), ("server", x.oauth_metadata)):
            if doc is not None:
                out[key] = json.loads(doc.model_dump_json(exclude_none=True))
        return {**out, "issuer": str(x.auth_server_url or "")} if out.get("server") else {}

    async def _initialize(self) -> None:
        await super()._initialize()
        x, s = self.context, self.context.storage
        if not x.current_tokens or not x.client_info:
            return
        raw = _read(s.name, s.url, s.uid)
        end = expiry(raw)
        old = time.time() - float(raw.get("updated_at") or 0) > STALE_S
        self._guessed = end is None and old
        x.token_expiry_time = end if end is not None else 1.0 if old and x.can_refresh_token() else None
        docs = raw.get("found") or {}
        if not docs and x.can_refresh_token() and not x.is_token_valid():
            docs = await _find_documents(s.url)
        from mcp.shared.auth import OAuthMetadata, ProtectedResourceMetadata
        with contextlib.suppress(Exception):
            if docs.get("server"):
                x.oauth_metadata = OAuthMetadata.model_validate(docs["server"])
                x.auth_server_url = docs.get("issuer") or None
            if docs.get("resource"):
                x.protected_resource_metadata = ProtectedResourceMetadata.model_validate(docs["resource"])

    async def _handle_refresh_response(self, response) -> bool:
        kept = self.context.current_tokens
        ok = await super()._handle_refresh_response(response)
        if not ok and self._guessed:
            self.context.current_tokens, self._guessed = kept, False      # it never said it had run out: the service decides
        return ok


def redirect_base() -> str:
    """Where the authorisation server sends the browser back to.

    Configurable because the default is only right when the browser and the server
    are on the same machine. On a headless box you finish the flow from a laptop, and
    the address that box is reachable at is something only the operator knows.
    """
    cfg = cfgmod.load_config()
    base = str((cfg.get("mcp_oauth") or {}).get("redirect_base") or "").strip()
    if base:
        return base.rstrip("/")
    return f"http://127.0.0.1:{port()}"


#: (account, server) -> the https address a sign-in was started from (`use_origin`). Reported as
#: "connecting Higgsfield is not working": the service was told to send the browser back to
#: http://127.0.0.1:8321, which from a Mac, a phone or Bento on Railway is no address at all, so
#: the sign-in never finished. A page on an https name the machine answers to comes back there;
#: anything else comes back to loopback and, from another device, pastes the address it reached.
_RETURN: dict[tuple[str, str], str] = {}


def port() -> int:
    """The port this server is listening on (`serve` sets AGENTOS_BOUND_PORT), not the default."""
    try:
        return int(os.environ.get("AGENTOS_BOUND_PORT") or cfgmod.load_config().get("port") or 8321)
    except (TypeError, ValueError):
        return 8321


def use_origin(name: str, origin: str = "") -> None:
    """The return address for the sign-in about to start: `origin` (an https address already
    checked to be this machine's) or loopback when ''."""
    key = (_me(), name)
    if origin:
        _RETURN[key] = origin.rstrip("/")
    else:
        _RETURN.pop(key, None)


def _registered(name: str, url: str, uid: str) -> str:
    """The return address this server's client was registered with, if any."""
    try:
        raw = _read(name, url, uid)
    except Locked:
        return ""
    if not raw.get("tokens"):
        return ""
    uris = (raw.get("client") or {}).get("redirect_uris") or []
    return str(uris[0]) if uris else ""


def redirect_uri(name: str, url: str = "", uid: str | None = None) -> str:
    """Where the service sends the browser back. A sign-in started from a page uses that page's
    address; a server already signed in keeps the address it was registered with, so a restart
    never asks again; otherwise loopback on the port this server is really on."""
    who = _me() if uid is None else uid
    cfg = cfgmod.load_config()
    base = str((cfg.get("mcp_oauth") or {}).get("redirect_base") or "").strip().rstrip("/")
    chosen = _RETURN.get((who, name))
    if not base and not chosen and url:
        kept = _registered(name, url, who)
        if kept:
            return kept
    return f"{chosen or base or f'http://127.0.0.1:{port()}'}/api/mcp/oauth/callback/{name}"


def comes_back(redirect: str, at_machine: bool) -> bool:
    """Whether a browser can follow this return address by itself: https (an address the
    machine answers to), or loopback when the browser is on this machine."""
    from urllib.parse import urlsplit
    try:
        u = urlsplit(redirect)
    except ValueError:
        return False
    if u.scheme == "https":
        return True
    return at_machine and (u.hostname or "") in ("127.0.0.1", "localhost", "::1")


def _open_browser(url: str) -> bool:
    """Open the consent page here, if there is a here to open it on.

    Never fatal: a machine with no browser is the normal headless case, and the URL
    has already been recorded for the TUI and the API to state.
    """
    if not os.environ.get("DISPLAY") and not os.environ.get("WAYLAND_DISPLAY"):
        return False
    try:
        import webbrowser
        return webbrowser.open(url)
    except Exception:
        return False


async def asks_sign_in(url: str) -> bool:
    """Does this address answer like a sign-in server (401 + `resource_metadata`)?

    A server added by URL alone (the MCP app's form, `add_mcp_server` from a README) was saved
    without `auth`, so one that wants OAuth sat in `error` with "ExceptionGroup" forever. Found
    with Zerodha's hosted Kite server. One unauthenticated `initialize`, through the guarded
    client, the same request the connection makes first. Unsure is False: nothing changes."""
    from . import netguard
    body = {"jsonrpc": "2.0", "id": 1, "method": "initialize",
            "params": {"protocolVersion": "2025-06-18", "capabilities": {},
                       "clientInfo": {"name": "bento", "version": "1"}}}
    try:
        async with netguard.client(timeout=8.0) as c:
            r = await c.post(url, json=body, headers={"Accept": "application/json, text/event-stream"})
    except Exception:
        return False
    www = r.headers.get("www-authenticate", "")
    return r.status_code == 401 and "resource_metadata" in www


async def diagnose(url: str) -> dict:
    """Why a remote MCP server didn't connect, found by asking it, step by step.

    Reported as "connecting Higgsfield is not working, and it isn't going online to find out
    why": a failed connection read "ExceptionGroup: unhandled errors in a TaskGroup". This makes
    the requests the connection makes (an `initialize`, the sign-in documents of RFC 9728 and
    RFC 8414), through the guarded client, and says which one failed. `step` is one of
    unreachable, not_mcp, refused, needs_key, needs_signin, no_registration, answers;
    `signin` is True when an `auth: oauth` connection would work."""
    from urllib.parse import urlsplit
    from . import netguard
    body = {"jsonrpc": "2.0", "id": 1, "method": "initialize",
            "params": {"protocolVersion": "2025-06-18", "capabilities": {},
                       "clientInfo": {"name": "bento", "version": "1"}}}
    host = urlsplit(url).hostname or url
    out = {"step": "", "words": "", "signin": False, "auth_server": ""}
    try:
        async with netguard.client(timeout=10.0, follow_redirects=True) as c:
            try:
                r = await c.post(url, json=body, headers={"Accept": "application/json, text/event-stream"})
            except Exception as e:                                            # noqa: BLE001
                out.update(step="unreachable", words=f"{host} didn't answer ({_leaf(e)}).")
                return out
            www = r.headers.get("www-authenticate", "")
            if r.status_code in (404, 405):
                out.update(step="not_mcp", words=f"There's no MCP server at that address on {host} "
                                                 f"(it answered {r.status_code}). Check the address.")
                return out
            if r.status_code == 403:
                text = (r.text or "")[:200].replace("\n", " ")
                why = "it asks for a challenge only a browser can complete" if "challenge" in text.lower() \
                    else "it refused this machine"
                out.update(step="refused", words=f"{host} answered 403: {why}. This isn't something Bento "
                                                 "can sign in past; the service may need a key or a different address.")
                return out
            if r.status_code == 401 and "resource_metadata" not in www:
                out.update(step="needs_key", words=f"{host} wants a key. Add it as a bearer token "
                                                   "(Authorization header) in the Store, under Connectors.")
                return out
            if r.status_code != 401:
                out.update(step="answers", words=f"{host} answers (HTTP {r.status_code}).")
                return out
            meta_url = www.split('resource_metadata="', 1)[-1].split('"', 1)[0]
            try:
                res = (await c.get(meta_url)).json()
                issuer = str((res.get("authorization_servers") or [""])[0]).rstrip("/")
            except Exception:                                                 # noqa: BLE001
                out.update(step="needs_signin", words=f"{host} asks for a sign-in, but its sign-in "
                                                     "details couldn't be read.")
                return out
            out["auth_server"] = issuer
            u = urlsplit(issuer)
            asm = await _as_documents(c, issuer)
            if asm.get("registration_endpoint"):
                out.update(step="needs_signin", signin=True,
                           words=f"{host} asks you to sign in, and lets Bento register itself. Press Sign in.")
            elif asm:
                out.update(step="no_registration",
                           words=f"{host} asks for a sign-in, but {u.netloc} doesn't let apps register "
                                 "themselves. It needs an app made by hand on the service's developer page, "
                                 "and its key added in the Store, under Connectors.")
            else:
                out.update(step="needs_signin", words=f"{host} asks for a sign-in at {u.netloc}, "
                                                     "which didn't answer with its details.")
    except Exception as e:                                                    # noqa: BLE001
        out.update(step="unreachable", words=f"{host} couldn't be checked ({_leaf(e)}).")
    return out


def _leaf(e: BaseException) -> str:
    """The first real error inside an ExceptionGroup, in a line."""
    while hasattr(e, "exceptions") and getattr(e, "exceptions"):
        e = e.exceptions[0]
    msg = str(e).strip().splitlines()[0][:200] if str(e).strip() else ""
    return f"{type(e).__name__}: {msg}" if msg else type(e).__name__


def needs_probe(conf: dict) -> bool:
    """An http server with no way in of its own: no `auth`, no Authorization header."""
    if not isinstance(conf, dict) or conf.get("transport") != "http" or conf.get("auth"):
        return False
    heads = {str(k).lower() for k in (conf.get("headers") or {})}
    url = str(conf.get("url") or "")
    return "authorization" not in heads and url.startswith("https://")


def provider_for(name: str, url: str, scope: str = ""):
    """An `httpx.Auth` that authorises this server, or None if unsupported."""
    if not HAVE_OAUTH:
        return None
    uid = _me()
    slot = (uid, name)
    back = redirect_uri(name, url, uid)

    async def _redirect(auth_url: str) -> None:
        p = Pending(name, auth_url, uid, back)
        _pending[slot] = p
        watching = False
        try:
            watching = bool(_ui_probe and _ui_probe())
        except Exception:
            watching = False
        opened = False if watching else _open_browser(auth_url)
        if _notify:
            try:
                await _notify({"type": "mcp_oauth", "name": name, "url": auth_url,
                               "opened": opened, "returns_to": back})
            except Exception:
                pass

    async def _callback() -> tuple[str, str | None]:
        p = _pending.get(slot)
        if p is None:  # _redirect always runs first; be defensive rather than hang
            raise RuntimeError("no pending authorisation")
        try:
            await asyncio.wait_for(p.event.wait(), timeout=AUTH_TIMEOUT)
        except asyncio.TimeoutError:
            raise RuntimeError(
                f"nobody finished signing in to '{name}' within "
                f"{int(AUTH_TIMEOUT)}s — press Connect to try again")
        finally:
            _pending.pop(slot, None)
            if _notify:
                try:
                    await _notify({"type": "mcp_oauth_done", "name": name})
                except Exception:
                    pass
        if p.error:
            raise RuntimeError(f"authorisation failed: {p.error}")
        if AuthorizationCodeResult is not None:
            return AuthorizationCodeResult(code=p.code, state=p.state, iss=p.iss)
        return p.code, p.state

    meta = OAuthClientMetadata(
        redirect_uris=[back],
        client_name="Bento Box AI",
        grant_types=["authorization_code", "refresh_token"],
        response_types=["code"],
        token_endpoint_auth_method="none",   # a desktop app keeps no client secret
        scope=scope or None,
    )
    kw = {} if AuthorizationCodeResult is not None else {"timeout": AUTH_TIMEOUT}   # 2.x dropped it
    kept = _Storage(name, url, uid, back)
    p = _Provider(
        server_url=url,
        client_metadata=meta,
        storage=kept,
        redirect_handler=_redirect,
        callback_handler=_callback,
        **kw,
    )
    kept.found = p.documents
    return p
