"""GitHub, per account: who you are there, and the repositories your projects live in.

Three ways in, tried in this order, and the first two are one button:

- **Bento's own GitHub App** (`BUILTIN_APP`): the person types the short code GitHub asks for, then
  picks the repositories on GitHub's page. Its client id and name are public and nothing secret
  goes with them. It ships empty until Bento Box OS has registered the app.
- **An app this machine makes for itself**, when there is no built-in one. GitHub makes an app from
  a description (`manifest`), so the first person here presses Create on GitHub's page once and
  everybody after that only signs in. Its secret is in the machine's vault. The browser goes
  create, authorize, choose repositories, and back, in one tab (`next_step`).
- **A token** the person makes on GitHub, checked against /user before it is kept.

An app's token lasts eight hours and is renewed by itself (`token`), and it reaches only the
repositories the person picked. An older OAuth app's client id still signs in with a code.

Either way the token is a vault item in the account's own vault (`github.token`), and nothing
returns it. What we keep beside it is who it signed in as, how, and when (`github.json` in the
account's home). Every call names the account's token; nothing here falls back to another
account's or the machine's.

`AGENTOS_GITHUB_API` and `AGENTOS_GITHUB_WEB` point both halves at one stand-in host for
tests and screenshots (packaging/dev/projects/standin.py), the `AGENTOS_SIGNIN_BASE` idea.
Kept free of asyncio: `bento project` reads and acts the same way with the server down.
"""

from __future__ import annotations

import base64
import contextlib
import json
import os
import re
import secrets
import threading
import time
from pathlib import Path
from urllib.parse import quote, urlencode, urlsplit

#: Bento Box OS's GitHub App: public words, no secret. Empty until it is registered.
BUILTIN_APP = {"client_id": "", "slug": ""}
VAULT = "github.token"
REFRESH = "github.refresh"
APP_SECRET = "github.app.secret"
#: What an app may do in the repositories somebody picks. Administration is only for making new ones.
PERMISSIONS = {"contents": "write", "pull_requests": "write", "issues": "write", "workflows": "write",
               "administration": "write", "metadata": "read"}
BACK = "/api/projects/github/back"          # GitHub sends the browser here after each of its pages
RENEW_BEFORE_S = 20 * 60
META = "github.json"
SCOPES = "repo workflow"
UA = "bento-box-ai"
REPO_RE = re.compile(r"[A-Za-z0-9-]{1,39}/[A-Za-z0-9._-]{1,100}")
NAME_RE = re.compile(r"[A-Za-z0-9._-]{1,100}")

_PENDING: dict = {}          # uid -> the device code we are waiting on (memory only)
_LOCK = threading.Lock()


class GitError(Exception):
    """A sentence for the person."""


def api_base() -> str:
    return (os.environ.get("AGENTOS_GITHUB_API") or "https://api.github.com").rstrip("/")


def web_base() -> str:
    return (os.environ.get("AGENTOS_GITHUB_WEB") or "https://github.com").rstrip("/")


def git_host() -> str:
    """The host a repository's git address is on (for the auth header and the remote)."""
    return (os.environ.get("AGENTOS_GITHUB_GIT") or web_base()).rstrip("/")


def _home() -> Path:
    from . import users
    return users.home_for(users.current())


def _meta_path() -> Path:
    return _home() / "projects" / META


def _read_meta() -> dict:
    try:
        d = json.loads(_meta_path().read_text())
        return d if isinstance(d, dict) else {}
    except (OSError, ValueError):
        return {}


def _write_meta(d: dict) -> None:
    p = _meta_path()
    p.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
    tmp = p.with_suffix(".tmp")
    tmp.write_text(json.dumps(d, indent=1))
    os.chmod(tmp, 0o600)
    tmp.replace(p)


# ---- the machine's OAuth app (public client id) --------------------------------------------

def client_id(cfg: dict | None = None) -> str:
    env = (os.environ.get("AGENTOS_GITHUB_CLIENT_ID") or "").strip()
    if env:
        return env
    c = ((cfg or {}).get("github_oauth") or {}).get("client_id") or BUILTIN_APP["client_id"]
    try:
        from . import vault
        if vault.is_ref(c):
            # the machine's vault: every account on this machine signs in through this app
            c = vault.machine_value(c, actor="github sign-in")
    except Exception:
        c = ""
    return str(c).strip() if re.fullmatch(r"[A-Za-z0-9._-]{8,64}", str(c).strip()) else ""


CLIENT_ITEM = "github.oauth.client_id"


def app_of(cfg: dict | None = None) -> dict:
    """The app this machine signs in through: {client_id, slug, how, origins}. `how` is `web` (the browser goes to GitHub
    and back, for an app this machine made), `code` (a short code), or '' when there is none yet."""
    cid = client_id(cfg)
    if not cid:
        return {"client_id": "", "slug": "", "how": "", "origins": []}
    o = (cfg or {}).get("github_oauth") or {}
    if cid == BUILTIN_APP["client_id"]:
        return {"client_id": cid, "slug": BUILTIN_APP["slug"], "how": "code", "origins": []}
    slug = str(os.environ.get("AGENTOS_GITHUB_APP") or o.get("slug") or "")
    return {"client_id": cid, "slug": slug if re.fullmatch(r"[a-z0-9-]{1,60}", slug) else "",
            "how": "web" if o.get("web") else "code", "origins": [x for x in o.get("origins") or [] if isinstance(x, str)]}


def _app_secret() -> str:
    from . import users, vault
    with users.as_user(""):
        try:
            return vault.get(APP_SECRET, actor="github sign-in") or ""
        except Exception:
            return ""


def set_app(cfg: dict, made: dict, origins: list[str]) -> None:
    """Keep the app GitHub made for this machine: its id and secret in the MACHINE's vault."""
    from . import users, vault
    set_client_id(cfg, clean_client_id(made.get("client_id")))
    with users.as_user(""):
        vault.put(APP_SECRET, str(made.get("client_secret") or ""))
    cfg["github_oauth"].update({"slug": str(made.get("slug") or "")[:60], "web": True, "origins": origins[:9],
                                "name": str(made.get("name") or "")[:60]})


def set_client_id(cfg: dict, cid: str) -> None:
    """Keep the machine's GitHub OAuth app in the MACHINE's vault (it serves every account
    here), and only a reference to it in config. An empty id removes it."""
    from . import users, vault
    with users.as_user(""):
        if cid:
            vault.put(CLIENT_ITEM, cid)
        else:
            with contextlib.suppress(Exception):
                vault.forget(CLIENT_ITEM)
        with contextlib.suppress(Exception):
            vault.forget(APP_SECRET)              # another app's secret says nothing about this one
    cfg["github_oauth"] = {"client_id": (vault.REF + CLIENT_ITEM) if cid else ""}


def clean_client_id(value: str) -> str:
    v = str(value or "").strip()
    if v and not re.fullmatch(r"[A-Za-z0-9._-]{8,64}", v):
        raise GitError("that doesn't look like a GitHub app's client id (it starts Iv or Ov23, "
                       "letters and digits only)")
    return v


# ---- HTTP -----------------------------------------------------------------------------------

def _client(timeout: float = 30.0):
    import httpx
    return httpx.Client(timeout=timeout, headers={"User-Agent": UA}, follow_redirects=False)


def _why(r) -> str:
    try:
        d = r.json()
    except ValueError:
        d = {}
    msg = (d.get("message") or d.get("error_description") or d.get("error") or "") if isinstance(d, dict) else ""
    if isinstance(d, dict) and d.get("errors"):
        more = "; ".join(str((e or {}).get("message") or (e or {}).get("code") or "")
                         for e in d["errors"][:2] if isinstance(e, dict))
        msg = f"{msg}: {more}" if more else msg
    msg = "".join(c for c in str(msg) if c.isprintable())[:240]
    return msg or f"GitHub answered {r.status_code}"


def _vault(name: str) -> str:
    from . import vault
    try:
        return vault.get(name, actor="github") or ""
    except Exception:
        return ""


@contextlib.contextmanager
def _alone():
    """One renewal at a time, the server's and a terminal's alike: a refresh token is used once."""
    p = _meta_path().with_name(".github.lock")
    p.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
    with _LOCK, open(p, "w") as f:
        with contextlib.suppress(ImportError, OSError):
            import fcntl
            fcntl.flock(f, fcntl.LOCK_EX)
        yield


def token(now: float | None = None) -> str:
    """The account's token, renewed first when it is about to run out."""
    m, now = _read_meta(), now or time.time()
    if not m.get("expires") or now < m["expires"] - RENEW_BEFORE_S:
        return _vault(VAULT)
    with _alone():
        m = _read_meta()
        if now < (m.get("expires") or 0) - RENEW_BEFORE_S:         # somebody renewed it while we waited
            return _vault(VAULT)
        old, keep = _vault(REFRESH), _vault(VAULT) if now < (m.get("expires") or 0) else ""
        if not old:
            return keep
        data = {"client_id": m.get("app") or "", "grant_type": "refresh_token", "refresh_token": old}
        if m.get("web"):
            data["client_secret"] = _app_secret()
        try:
            d = _token_call(data)
        except GitError:
            return keep                      # GitHub can't be reached: the old one while it lasts
        if not d.get("access_token"):
            if d.get("error") in ("bad_refresh_token", "unauthorized", "invalid_grant"):
                _write_meta({**m, "stopped": "GitHub ended the sign-in. Connect it again."})
            return keep
        _save_tokens(d)
        _write_meta({**{k: v for k, v in m.items() if k != "stopped"}, **_times(d, now), "renewed": now})
        return str(d["access_token"])


def _token_call(data: dict) -> dict:
    try:
        with _client() as c:
            r = c.post(web_base() + "/login/oauth/access_token", data=data, headers={"Accept": "application/json"})
        d = r.json()
    except Exception as e:
        raise GitError(f"couldn't reach GitHub ({type(e).__name__})") from None
    return d if isinstance(d, dict) else {}


def _save_tokens(d: dict) -> None:
    from . import vault
    vault.put(VAULT, str(d["access_token"]))
    with contextlib.suppress(Exception):
        vault.note(VAULT, "GitHub, for your projects")
    if d.get("refresh_token"):
        vault.put(REFRESH, str(d["refresh_token"]))
        with contextlib.suppress(Exception):
            vault.note(REFRESH, "GitHub, to renew the sign-in")
    else:
        with contextlib.suppress(Exception):
            vault.forget(REFRESH)


def _times(d: dict, now: float) -> dict:
    n = int(d.get("expires_in") or 0)
    return {"expires": now + n if n else 0}


def _need_token() -> str:
    t = token()
    if not t:
        raise GitError("this account isn't connected to GitHub yet: Projects → Connect GitHub, "
                       "or `bento project github`")
    return t


def api(method: str, path: str, body=None, *, tok: str = "", params=None, ok=(200, 201, 202, 204)):
    t = tok or _need_token()
    try:
        with _client() as c:
            r = c.request(method, api_base() + path, json=body, params=params,
                          headers={"Authorization": f"Bearer {t}", "Accept": "application/vnd.github+json",
                                   "X-GitHub-Api-Version": "2022-11-28"})
    except Exception as e:
        raise GitError(f"couldn't reach GitHub ({type(e).__name__})") from None
    if r.status_code == 401:
        raise GitError("GitHub refused the token: it was revoked or has expired. Connect GitHub again.")
    if r.status_code not in ok:
        raise GitError(_why(r))
    if r.status_code == 204 or not r.content:
        return {}
    try:
        return r.json()
    except ValueError:
        return {}


# ---- connecting ------------------------------------------------------------------------------

def _keep(tok: str, how: str, d: dict | None = None, app: dict | None = None) -> dict:
    who = api("GET", "/user", tok=tok)
    login = str(who.get("login") or "")
    if not login:
        raise GitError("GitHub didn't say who that token belongs to")
    app = app or {}
    _save_tokens({**(d or {}), "access_token": tok})
    # an app reaches only the repositories somebody picked for it; an OAuth sign-in or a token has no such page
    picks = how == "app"
    meta = {"login": login, "name": str(who.get("name") or "")[:80], "how": how, "at": time.time(), "picks": picks,
            "app": app.get("client_id") or "", "slug": app.get("slug") or "", "web": app.get("how") == "web", **_times(d or {}, time.time())}
    _write_meta(meta)
    if picks:
        with contextlib.suppress(GitError):
            access(tok)
    return _read_meta()


def paste(tok: str) -> dict:
    tok = str(tok or "").strip()
    if not tok or any(c.isspace() for c in tok) or len(tok) > 400:
        raise GitError("paste the token itself: one word, from github.com/settings/personal-access-tokens")
    return _keep(tok, "token")


def start(cfg: dict | None = None) -> dict:
    """Ask GitHub for a device code. Returns what the person types and where."""
    cid = client_id(cfg)
    if not cid:
        raise GitError("this machine has no GitHub app yet. Connect GitHub in Projects on the desktop: GitHub makes one "
                       "in one press. Or use a token.")
    from . import users
    try:
        with _client() as c:
            r = c.post(web_base() + "/login/device/code", data={"client_id": cid, **({} if is_app(cid) else {"scope": SCOPES})},
                       headers={"Accept": "application/json"})
    except Exception as e:
        raise GitError(f"couldn't reach GitHub ({type(e).__name__})") from None
    d = r.json() if r.headers.get("content-type", "").startswith("application/json") else {}
    if r.status_code != 200 or not d.get("device_code"):
        raise GitError(_why(r))
    with _LOCK:
        _PENDING[users.current()] = {"device_code": d["device_code"], "client_id": cid, "app": app_of(cfg),
                                     "interval": max(1, int(d.get("interval") or 5)),
                                     "until": time.time() + int(d.get("expires_in") or 900), "next": 0.0}
    return {"user_code": str(d.get("user_code") or ""),
            "verification_uri": str(d.get("verification_uri") or (web_base() + "/login/device")),
            "expires_in": int(d.get("expires_in") or 900), "interval": max(1, int(d.get("interval") or 5))}


def poll() -> dict:
    """One look at whether the person has typed the code yet: {state: waiting|done|expired|denied}."""
    from . import users
    uid = users.current()
    with _LOCK:
        p = dict(_PENDING.get(uid) or {})
    if not p:
        return {"state": "none"}
    if time.time() > p["until"]:
        with _LOCK:
            _PENDING.pop(uid, None)
        return {"state": "expired", "words": "The code ran out. Start again."}
    if time.time() < p["next"]:
        return {"state": "waiting"}
    try:
        with _client() as c:
            r = c.post(web_base() + "/login/oauth/access_token",
                       data={"client_id": p["client_id"], "device_code": p["device_code"],
                             "grant_type": "urn:ietf:params:oauth:grant-type:device_code"},
                       headers={"Accept": "application/json"})
        d = r.json()
    except Exception:
        return {"state": "waiting"}
    err = str(d.get("error") or "")
    if err in ("authorization_pending", "slow_down"):
        step = p["interval"] + (5 if err == "slow_down" else 0)
        with _LOCK:
            if uid in _PENDING:
                _PENDING[uid]["interval"] = step
                _PENDING[uid]["next"] = time.time() + step
        return {"state": "waiting"}
    with _LOCK:
        _PENDING.pop(uid, None)
    if err == "access_denied":
        return {"state": "denied", "words": "You said no on GitHub. Nothing was connected."}
    if err == "expired_token":
        return {"state": "expired", "words": "The code ran out. Start again."}
    if not d.get("access_token"):
        return {"state": "error", "words": _why(r)}
    meta = _keep(str(d["access_token"]), "app" if is_app(p["client_id"]) else "signin", d, p.get("app"))
    return {"state": "done", "login": meta["login"], "pick": needs_repos(meta)}


def is_app(cid: str) -> bool:
    """A GitHub App (it reaches the repositories somebody picks), not an older OAuth app (it reaches all of them)."""
    return str(cid or "").startswith("Iv")


# ---- the browser's way: make the app once, authorize, choose repositories, and back ----------

_STATES: dict = {}                   # state -> {uid, what, origin, until}: each is used once


def _state(what: str, origin: str) -> str:
    from . import users
    now, st = time.time(), secrets.token_urlsafe(24)
    with _LOCK:
        for k in [k for k, v in _STATES.items() if v["until"] < now]:
            _STATES.pop(k, None)
        while len(_STATES) > 50:
            _STATES.pop(next(iter(_STATES)))
        _STATES[st] = {"uid": users.current(), "what": what, "origin": origin, "until": now + 3600}
    return st


def clean_origin(o: str) -> str:
    """`http(s)://host[:port]`, or ''."""
    try:
        u = urlsplit(str(o or "").strip())
        port = u.port
    except ValueError:
        return ""
    h = (u.hostname or "").lower()
    if u.scheme not in ("http", "https") or not re.fullmatch(r"[a-z0-9.-]{1,253}", h) or u.username or u.password:
        return ""
    return f"{u.scheme}://{h}" + (f":{port}" if port else "")


def manifest(origins: list[str], name: str = "") -> dict:
    """What GitHub makes the app from. It asks for what a project needs and hears no events."""
    first = origins[0]
    return {"name": (name or f"Bento Box {secrets.token_hex(3)}")[:34], "url": "https://bentoboxos.com",
            "redirect_url": first + BACK, "callback_urls": [o + BACK for o in origins[:10]], "setup_url": first + BACK, "setup_on_update": True,
            "description": "Bento keeps your projects, files and memory in the repositories you pick.",
            "public": True, "default_permissions": dict(PERMISSIONS), "default_events": []}


def next_step(cfg: dict, origin: str, origins: list[str], admin: bool, again: bool = False) -> dict:
    """The next page the person's browser goes to: {post, fields} to make the app, {url}, {done} or {words}."""
    o = clean_origin(origin)
    if not o:
        raise GitError("open Bento by its address first")
    a, m = app_of(cfg), _read_meta()
    signed = bool(m.get("login")) and m.get("how") == "app" and not m.get("stopped") and bool(token())
    if signed:
        have = access()
        if not have["accounts"] or again:
            url = install_url(m.get("slug") or a["slug"])
            return {"url": url} if url else {"done": m["login"]}
        return {"done": m["login"]}
    if a["how"] == "web":
        if o not in a["origins"]:
            to = a["origins"][0] if a["origins"] else ""
            raise GitError(f"this machine's GitHub app sends people back to {to}. Open Bento there and connect from that page.")
        q = {"client_id": a["client_id"], "redirect_uri": o + BACK, "state": _state("sign", o)}
        return {"url": f"{web_base()}/login/oauth/authorize?{urlencode(q)}"}
    if a["how"] == "code":
        return {"code": True}
    if not admin:
        raise GitError("whoever looks after this machine connects GitHub first. That makes its GitHub app, and then you can sign in.")
    every = [o] + [x for x in (clean_origin(y) for y in origins) if x and x != o]
    return {"post": f"{web_base()}/settings/apps/new?state={quote(_state('make', o))}", "fields": {"manifest": json.dumps(manifest(every))}}


def came_back(cfg: dict, code: str, state: str, origins: list[str], port: int = 0) -> dict:
    """GitHub sent the browser back: {uid, what: made|signed}. The state says who started it and is used once."""
    from . import users
    with _LOCK:
        st = _STATES.pop(str(state or ""), None)
    if not st or st["until"] < time.time():
        raise GitError("that sign-in was started too long ago, or already used. Press Connect GitHub again.")
    if not re.fullmatch(r"[A-Za-z0-9_-]{8,200}", str(code or "")):
        raise GitError("GitHub came back without an answer. Press Connect GitHub again.")
    if st["what"] == "make":
        try:
            with _client() as c:
                r = c.post(f"{api_base()}/app-manifests/{code}/conversions", headers={"Accept": "application/vnd.github+json"})
            d = r.json()
        except Exception as e:
            raise GitError(f"couldn't reach GitHub ({type(e).__name__})") from None
        if r.status_code not in (200, 201) or not d.get("client_id") or not d.get("client_secret"):
            raise GitError(_why(r))
        set_app(cfg, d, [st["origin"]] + [x for x in (clean_origin(y) for y in origins) if x and x != st["origin"]])
        return {"uid": st["uid"], "what": "made"}
    a = app_of(cfg)
    d = _token_call({"client_id": a["client_id"], "client_secret": _app_secret(), "code": code, "redirect_uri": st["origin"] + BACK})
    if not d.get("access_token"):
        raise GitError(str(d.get("error_description") or "GitHub didn't finish the sign-in. Press Connect GitHub again.")[:240])
    with users.as_user(st["uid"]):
        _keep(str(d["access_token"]), "app", d, a)
    return {"uid": st["uid"], "what": "signed"}


# ---- which repositories an app may use -----------------------------------------------------

def install_url(slug: str) -> str:
    return f"{web_base()}/apps/{slug}/installations/new" if slug else ""


def access(tok: str = "") -> dict:
    """Where the app is installed and what it may use there, read from GitHub and remembered."""
    d = api("GET", "/user/installations", tok=tok, params={"per_page": 50})
    rows = []
    for x in (d.get("installations") if isinstance(d, dict) else None) or []:
        a = x.get("account") or {}
        if not a.get("login") or x.get("suspended_at"):
            continue
        url = str(x.get("html_url") or "")
        rows.append({"id": int(x.get("id") or 0), "login": str(a["login"])[:60], "all": x.get("repository_selection") == "all",
                     "url": url if url.startswith(web_base() + "/") else f"{web_base()}/settings/installations/{int(x.get('id') or 0)}"})
    m = _read_meta()
    if m.get("login"):
        _write_meta({**m, "accounts": rows})
    return {"accounts": rows}


def needs_repos(m: dict | None = None) -> bool:
    m = m if m is not None else _read_meta()
    return bool(m.get("picks")) and not m.get("accounts")


def status(cfg: dict | None = None) -> dict:
    """What is true here, with no call to GitHub."""
    m, a = _read_meta(), app_of(cfg)
    on = bool(m.get("login")) and not m.get("stopped") and bool(_vault(VAULT) or _vault(REFRESH))
    return {"connected": on, "login": m.get("login", "") if on else "", "how": m.get("how", "") if on else "",
            "at": m.get("at", 0) if on else 0, "can_sign_in": bool(a["client_id"]), "way": a["how"] or "make",
            "stopped": m.get("stopped") or "", "pick": on and needs_repos(m), "accounts": (m.get("accounts") or []) if on else [],
            "add_url": install_url(m.get("slug") or "") if on and m.get("picks") else "",
            "token_page": web_base() + "/settings/personal-access-tokens/new"}


def disconnect() -> None:
    from . import vault
    for k in (VAULT, REFRESH):
        with contextlib.suppress(Exception):
            vault.forget(k)
    with contextlib.suppress(OSError):
        _meta_path().unlink()


# ---- repositories ---------------------------------------------------------------------------

def clean_repo(full: str) -> str:
    full = str(full or "").strip().removeprefix(web_base() + "/").removesuffix(".git").strip("/")
    if not REPO_RE.fullmatch(full):
        raise GitError("a repository is owner/name, like ada/notes-app")
    return full


def repos(limit: int = 100) -> list[dict]:
    m = _read_meta()
    if m.get("picks"):
        rows = []
        for a in access()["accounts"][:10]:
            d = api("GET", f"/user/installations/{a['id']}/repositories", params={"per_page": min(100, limit)})
            rows += [x for x in (d.get("repositories") or []) if isinstance(x, dict)]
        rows.sort(key=lambda x: str(x.get("pushed_at") or ""), reverse=True)
    else:
        rows = api("GET", "/user/repos", params={"per_page": min(100, limit), "sort": "updated",
                                             "affiliation": "owner,collaborator,organization_member"})
    out = []
    for r in rows if isinstance(rows, list) else []:
        if isinstance(r, dict) and r.get("full_name"):
            out.append({"full": r["full_name"], "private": bool(r.get("private")),
                        "branch": r.get("default_branch") or "main", "url": r.get("html_url") or "",
                        "updated": r.get("pushed_at") or r.get("updated_at") or ""})
    return out


def repo(full: str) -> dict:
    r = api("GET", f"/repos/{clean_repo(full)}")
    return {"full": r.get("full_name") or full, "private": bool(r.get("private")),
            "branch": r.get("default_branch") or "main", "url": r.get("html_url") or "",
            "clone": r.get("clone_url") or f"{git_host()}/{full}.git", "empty": not r.get("pushed_at")}


def create_repo(name: str, private: bool = True, description: str = "") -> dict:
    name = str(name or "").strip()
    if not NAME_RE.fullmatch(name):
        raise GitError("a repository name is letters, digits, dots, dashes and underscores")
    m = _read_meta()
    if needs_repos(m):
        raise GitError("choose which repositories Bento may use first: Projects \u2192 GitHub \u2192 Choose repositories")
    r = api("POST", "/user/repos", {"name": name, "private": bool(private),
                                    "description": str(description or "")[:200], "auto_init": False})
    if m.get("picks") and r.get("full_name"):
        try:                                 # made, but outside the repositories somebody picked?
            api("GET", f"/repos/{r['full_name']}/contents/", ok=(200, 404))
        except GitError:
            raise GitError(f"{r['full_name']} is made, but Bento may not use it yet. Add it under Choose repositories, then try "
                           "again with it as an existing repository.") from None
    return {"full": r.get("full_name") or "", "private": bool(r.get("private")),
            "branch": r.get("default_branch") or "main", "url": r.get("html_url") or "",
            "clone": r.get("clone_url") or ""}


def head(full: str, branch: str) -> dict:
    """The newest commit on a branch: {sha, message, author, at} or {} for an empty branch."""
    try:
        r = api("GET", f"/repos/{clean_repo(full)}/commits/{branch}", params={"per_page": 1})
    except GitError:
        return {}
    c = r.get("commit") or {}
    return {"sha": str(r.get("sha") or ""), "message": str(c.get("message") or "").split("\n")[0][:200],
            "author": str(((r.get("author") or {}).get("login")) or (c.get("author") or {}).get("name") or ""),
            "at": str((c.get("author") or {}).get("date") or "")}


def pulls(full: str, state: str = "open") -> list[dict]:
    rows = api("GET", f"/repos/{clean_repo(full)}/pulls", params={"state": state, "per_page": 30})
    return [{"number": int(p.get("number") or 0), "title": str(p.get("title") or "")[:200],
             "head": str((p.get("head") or {}).get("ref") or ""),
             "sha": str((p.get("head") or {}).get("sha") or ""),
             "url": str(p.get("html_url") or ""), "author": str((p.get("user") or {}).get("login") or "")}
            for p in (rows if isinstance(rows, list) else []) if isinstance(p, dict)]


def releases(full: str) -> list[dict]:
    rows = api("GET", f"/repos/{clean_repo(full)}/releases", params={"per_page": 10})
    return [{"id": int(x.get("id") or 0), "tag": str(x.get("tag_name") or ""), "name": str(x.get("name") or "")[:200],
             "draft": bool(x.get("draft")), "url": str(x.get("html_url") or "")}
            for x in (rows if isinstance(rows, list) else []) if isinstance(x, dict)]


def open_pr(full: str, head_branch: str, base: str, title: str, body: str = "") -> dict:
    r = api("POST", f"/repos/{clean_repo(full)}/pulls",
            {"head": head_branch, "base": base, "title": str(title or "")[:200], "body": str(body or "")[:8000]})
    return {"number": int(r.get("number") or 0), "url": str(r.get("html_url") or "")}


def comment(full: str, number: int, body: str) -> dict:
    r = api("POST", f"/repos/{clean_repo(full)}/issues/{int(number)}/comments", {"body": str(body or "")[:8000]})
    return {"url": str(r.get("html_url") or "")}


# ---- git with the account's token ----------------------------------------------------------

def git_env(tok: str = "") -> dict:
    """The environment that lets git reach the account's repositories over HTTPS: an
    Authorization header for GitHub's host only, given in the environment (never in a remote
    address, which git writes into .git/config, and never on a command line)."""
    t = tok or token()
    env = {"GIT_TERMINAL_PROMPT": "0"}
    if not t:
        return env
    basic = base64.b64encode(f"x-access-token:{t}".encode()).decode()
    n = int(os.environ.get("GIT_CONFIG_COUNT") or 0)
    env.update({"GIT_CONFIG_COUNT": str(n + 1),
                f"GIT_CONFIG_KEY_{n}": f"http.{git_host()}/.extraheader",
                f"GIT_CONFIG_VALUE_{n}": f"AUTHORIZATION: basic {basic}"})
    return env


def clone_url(full: str) -> str:
    return f"{git_host()}/{clean_repo(full)}.git"
