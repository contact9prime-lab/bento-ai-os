"""GitHub, per account: who you are there, and the repositories your projects live in.

Two ways in, and an account may use either:

- **Sign in with GitHub** (the device code): the person opens github.com/login/device, types
  the eight characters Bento shows, and the token comes back here. It needs a GitHub OAuth app
  registered once for this machine; its client id is public (the device flow takes no secret),
  is the machine's setting (`github_oauth.client_id`, admin only) and never ships in source,
  for the same reason `signin.BUILTIN_CLIENTS` ships empty.
- **Paste a token**: a fine-grained token the person makes on GitHub, checked against /user
  before it is kept.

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
import threading
import time
from pathlib import Path

VAULT = "github.token"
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
    c = ((cfg or {}).get("github_oauth") or {}).get("client_id") or ""
    try:
        from . import vault
        if vault.is_ref(c):
            # the machine's vault: every account on this machine signs in through this app
            c = vault.machine_value(c, actor="github sign-in")
    except Exception:
        c = ""
    return str(c).strip() if re.fullmatch(r"[A-Za-z0-9._-]{8,64}", str(c).strip()) else ""


CLIENT_ITEM = "github.oauth.client_id"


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
    cfg["github_oauth"] = {"client_id": (vault.REF + CLIENT_ITEM) if cid else ""}


def clean_client_id(value: str) -> str:
    v = str(value or "").strip()
    if v and not re.fullmatch(r"[A-Za-z0-9._-]{8,64}", v):
        raise GitError("that doesn't look like a GitHub OAuth app's client id (it starts Ov23 or Iv1, "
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


def token() -> str:
    from . import vault
    try:
        return vault.get(VAULT, actor="github") or ""
    except Exception:
        return ""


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

def _keep(tok: str, how: str) -> dict:
    who = api("GET", "/user", tok=tok)
    login = str(who.get("login") or "")
    if not login:
        raise GitError("GitHub didn't say who that token belongs to")
    from . import vault
    vault.put(VAULT, tok)
    with __import__("contextlib").suppress(Exception):
        vault.note(VAULT, "GitHub, for your projects")
    meta = {"login": login, "name": str(who.get("name") or "")[:80], "how": how, "at": time.time()}
    _write_meta(meta)
    return meta


def paste(tok: str) -> dict:
    tok = str(tok or "").strip()
    if not tok or any(c.isspace() for c in tok) or len(tok) > 400:
        raise GitError("paste the token itself: one word, from github.com/settings/personal-access-tokens")
    return _keep(tok, "token")


def start(cfg: dict | None = None) -> dict:
    """Ask GitHub for a device code. Returns what the person types and where."""
    cid = client_id(cfg)
    if not cid:
        raise GitError("Sign in with GitHub needs this machine's GitHub OAuth app. An admin adds its client "
                       "id in Settings → Accounts → GitHub, or paste a token instead.")
    from . import users
    try:
        with _client() as c:
            r = c.post(web_base() + "/login/device/code", data={"client_id": cid, "scope": SCOPES},
                       headers={"Accept": "application/json"})
    except Exception as e:
        raise GitError(f"couldn't reach GitHub ({type(e).__name__})") from None
    d = r.json() if r.headers.get("content-type", "").startswith("application/json") else {}
    if r.status_code != 200 or not d.get("device_code"):
        raise GitError(_why(r))
    with _LOCK:
        _PENDING[users.current()] = {"device_code": d["device_code"], "client_id": cid,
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
    meta = _keep(str(d["access_token"]), "signin")
    return {"state": "done", "login": meta["login"]}


def status(cfg: dict | None = None) -> dict:
    meta = _read_meta()
    connected = bool(meta.get("login")) and bool(token())
    return {"connected": connected, "login": meta.get("login", "") if connected else "",
            "how": meta.get("how", "") if connected else "", "at": meta.get("at", 0) if connected else 0,
            "can_sign_in": bool(client_id(cfg)),
            "token_page": web_base() + "/settings/personal-access-tokens/new"}


def disconnect() -> None:
    from . import vault
    with __import__("contextlib").suppress(Exception):
        vault.forget(VAULT)
    with __import__("contextlib").suppress(OSError):
        _meta_path().unlink()


# ---- repositories ---------------------------------------------------------------------------

def clean_repo(full: str) -> str:
    full = str(full or "").strip().removeprefix(web_base() + "/").removesuffix(".git").strip("/")
    if not REPO_RE.fullmatch(full):
        raise GitError("a repository is owner/name, like ada/notes-app")
    return full


def repos(limit: int = 100) -> list[dict]:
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
    r = api("POST", "/user/repos", {"name": name, "private": bool(private),
                                    "description": str(description or "")[:200], "auto_init": False})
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
