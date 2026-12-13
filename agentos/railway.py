"""Put Bento on Railway by signing in: no form, no bucket, no card.

Asked for as "deploy it on a cloud and make it easy like simply sso … something that works
well and seamless … deployed for free for free use, so it can offload to that or fully use
that as a separate setup". The Render road (clouddeploy.py) made the person create a storage
bucket and type five values into Render's form. Railway is the host that removes all of it,
and each claim below was read from Railway's own docs or measured against its API:

  * It has a real sign-in for other programs ("Login with Railway", OAuth 2.0 + PKCE), and a
    program may register its own client (`/oauth/register`). So nobody registers an app
    first, and no client secret is shared between installs: each Bento registers one public
    client for its own loopback address. Measured: the registration answers 201 with no
    account, and `/oauth/auth` accepts that client with an http://127.0.0.1 redirect.
  * Its Free plan needs no card: $5 of usage a month, one project, a 0.5 GB disk that
    survives restarts. So the home lives on the machine's own disk and keep.py's bucket is
    not needed.
  * Its API has every call a deploy needs (projectCreate, serviceCreate, volumeCreate,
    variableCollectionUpsert, serviceDomainCreate, serviceConnect, deployments).

What it does NOT have: the device-code grant for a registered client (measured: "not allowed
for this client"), and its API answers only railway.com in a browser (CORS), so a web page
on another site cannot make these calls. That is why this runs on the person's own Bento and
not on bentoboxos.com: the tokens to somebody's Railway account stay on their machine, in
its vault, and never pass through a server of ours.

Five rules:

  * **The plan is the deploy.** `plan()` says what will be made; `deploy()` re-derives it.
    Variable NAMES are shown, never their values.
  * **The password is the person's and is not kept here.** It goes to Railway as the new
    machine's variable and nowhere else.
  * **A deploy that stops keeps what it made, and says so.** Nothing is deleted on a failure:
    the project is in the person's account, and Remove is their act.
  * **The new machine pairs itself.** This machine mints a one-time standby code, hands it to
    the new machine as a variable, pairs when it answers, and takes the variable away again.
  * **A refresh token is used once.** Railway rotates them and revokes the whole sign-in when
    an old one is presented, so a refresh happens under a lock and is saved before it is used.

Kept free of asyncio and of the server, like standby.py: `bento cloud railway` runs the same
functions with the server down. `AGENTOS_RAILWAY_BASE` points every endpoint at one host with
the real paths, so a whole deploy can be walked through against a stand-in
(`packaging/dev/railway/fake_railway.py`), the `AGENTOS_SIGNIN_BASE` idea.
"""
from __future__ import annotations

import base64
import contextlib
import hashlib
import json
import os
import secrets
import threading
import time
from pathlib import Path
from urllib.parse import parse_qs, urlencode, urlsplit

from . import clouddeploy, constcmp

REAL = "https://backboard.railway.com"
# workspace:admin, never member: measured on a real account, a member may make a project and
# may not delete it ("Not Authorized"), so Remove could never take back what Deploy made.
# Railway's own CLI asks for admin. The person's own role still caps it.
SCOPES = "openid email profile offline_access workspace:admin"
CLIENT_NAME = "Bento Box AI"
DIR = ".cloud"                     # a PRIVATE prefix of backup.py: this machine's own tie, never carried
STATE = "railway.json"
PENDING = "railway-pending.json"
VAULT = "cloud.railway"            # the sign-in's tokens, in the machine's vault
CALLBACK = "/api/cloud/railway/callback"
AUTH_TIMEOUT = 900.0               # a person may have to make a Railway account first
SERVICE = "bento"
MOUNT = "/data"                    # AGENTOS_HOME in the image
DISK_GB = 0.5                      # what the Free plan gives
BUILD_WAIT = 20 * 60.0             # the first build of the image
ANSWER_WAIT = 4 * 60.0             # from "deployed" to answering /login
POLL_S = 6.0
STANDBY_ENV = "BENTO_STANDBY_CODE"
#: A deployment that will not get better by waiting.
DEAD = ("FAILED", "CRASHED", "REMOVED", "SKIPPED", "NEEDS_APPROVAL")
WORDS = {"QUEUED": "waiting for a builder", "INITIALIZING": "starting the build", "WAITING": "waiting",
         "BUILDING": "building Bento", "DEPLOYING": "starting it", "SUCCESS": "running",
         "SLEEPING": "asleep until somebody visits", "FAILED": "the build failed",
         "CRASHED": "it started and then stopped", "REMOVED": "removed",
         "NEEDS_APPROVAL": "Railway wants this deploy approved on its site", "SKIPPED": "skipped"}
FREE_WORDS = "Free on Railway: $5 of usage a month and no card. Bento should use about $1.50 of it."
LIMIT_WORDS = ("The machine has half a gigabyte of memory and of disk, which suits a standby, your phone, "
               "Telegram and schedules. No agent app such as Claude Code is signed in there. A new Railway "
               "account starts on a 30-day trial; after it, choose the Free plan on Railway's Plans page.")

_LOCK = threading.Lock()


class RailwayError(Exception):
    """Something to say to the person, in a sentence."""


# ---- where things are ---------------------------------------------------------------

def base() -> str:
    return (os.environ.get("AGENTOS_RAILWAY_BASE") or "").rstrip("/") or REAL


def standin() -> bool:
    return base() != REAL


def _home(home=None) -> Path:
    if home:
        return Path(home)
    from . import config as cfgmod
    return Path(cfgmod.AGENTOS_HOME)


def _dir(home=None) -> Path:
    d = _home(home) / DIR
    d.mkdir(mode=0o700, parents=True, exist_ok=True)
    return d


def _read(p: Path) -> dict:
    try:
        d = json.loads(p.read_text())
        return d if isinstance(d, dict) else {}
    except (OSError, ValueError):
        return {}


def _write(p: Path, data: dict) -> None:
    tmp = p.with_suffix(".tmp")
    tmp.write_text(json.dumps(data, indent=1))
    with contextlib.suppress(OSError):
        tmp.chmod(0o600)
    tmp.replace(p)


def load(home=None) -> dict:
    return _read(_home(home) / DIR / STATE)


def _update(home=None, **kw) -> dict:
    st = load(home)
    for k, v in kw.items():
        if v is None:
            st.pop(k, None)
        else:
            st[k] = v
    _write(_dir(home) / STATE, st)
    return st


# ---- the vault: the machine's, because the cloud machine is the machine's ------------

def _secrets() -> dict:
    from . import users, vault
    with users.as_user(""):
        raw = vault.get(VAULT, actor="railway")
    try:
        d = json.loads(raw) if raw else {}
        return d if isinstance(d, dict) else {}
    except ValueError:
        return {}


def _keep_secrets(d: dict) -> None:
    from . import users, vault
    with users.as_user(""):
        vault.put(VAULT, json.dumps(d))


def _forget_secrets() -> None:
    from . import users, vault
    with users.as_user(""), contextlib.suppress(Exception):
        vault.forget(VAULT)


# ---- HTTP ---------------------------------------------------------------------------

def _client(timeout: float = 30.0):
    import httpx
    return httpx.Client(timeout=timeout, headers={"User-Agent": "bento-box-ai"})


def _why(r) -> str:
    """What Railway said, held to one plain line."""
    try:
        d = r.json()
    except ValueError:
        d = {}
    msg = ""
    if isinstance(d, dict):
        msg = d.get("error_description") or d.get("error") or d.get("message") or ""
        if not msg and d.get("errors"):
            msg = "; ".join(str((e or {}).get("message") or "") for e in d["errors"][:2])
    msg = "".join(c for c in str(msg) if c.isprintable())[:240]
    return msg or f"it answered {r.status_code}"


# ---- the client: registered by this machine, for this machine's own address ------------

def https_origin(origin: str) -> str:
    """`https://host[:port]` and nothing else, or ''. Measured on Railway: a plain-http return
    address is refused unless it is loopback ("redirect_uris for native clients using http can
    only use loopback addresses"), and an https one on any host is registered."""
    try:
        u = urlsplit((origin or "").strip())
        host, port = (u.hostname or "").lower(), u.port
    except ValueError:
        return ""
    if u.scheme != "https" or not host or u.username or u.password or u.query or u.fragment \
            or u.path not in ("", "/") or not all(c.isalnum() or c in ".-" for c in host):
        return ""
    return f"https://{host}" + (f":{port}" if port and port != 443 else "")


def redirect_uri(port: int, origin: str = "") -> str:
    """Back to the address the person's browser came from when that is https (a Tailscale or
    other https name the server checked), else loopback: Railway takes plain http only there,
    and from another device that address is pasted (finish_pasted)."""
    o = https_origin(origin)
    return (o + CALLBACK) if o else f"http://127.0.0.1:{int(port)}{CALLBACK}"


MAX_CLIENTS = 6                    # one per address this machine is reached at


def client_id(port: int, home=None, origin: str = "") -> str:
    """This machine's Railway client, registered once per address. Public: no secret exists."""
    import httpx
    uri = redirect_uri(port, origin)
    st = load(home)
    clients = dict(st.get("clients") or {})
    old = st.get("client") or {}
    if old.get("redirect") and old["redirect"] not in clients:
        clients[old["redirect"]] = old
    cl = clients.get(uri) or {}
    if cl.get("id") and cl.get("base") == base():
        return cl["id"]
    body = {"client_name": CLIENT_NAME, "application_type": "native",
            "grant_types": ["authorization_code", "refresh_token"], "response_types": ["code"],
            "token_endpoint_auth_method": "none", "redirect_uris": [uri], "scope": SCOPES}
    try:
        with _client() as c:
            r = c.post(base() + "/oauth/register", json=body)
    except httpx.HTTPError as e:
        raise RailwayError(f"Could not reach Railway ({type(e).__name__}). Check this machine's internet.")
    if r.status_code not in (200, 201):
        raise RailwayError(f"Railway would not register this machine: {_why(r)}.")
    d = r.json()
    if not d.get("client_id"):
        raise RailwayError("Railway registered nothing for this machine.")
    sec = _secrets()
    regs = dict(sec.get("registrations") or {})
    regs[uri] = {"token": d.get("registration_access_token") or "", "uri": d.get("registration_client_uri") or ""}
    sec["registrations"] = regs
    with contextlib.suppress(Exception):
        _keep_secrets(sec)
    clients[uri] = {"id": d["client_id"], "redirect": uri, "base": base(), "at": time.time()}
    clients = dict(sorted(clients.items(), key=lambda kv: kv[1].get("at") or 0)[-MAX_CLIENTS:])
    _update(home, clients=clients, client=clients[uri])
    return d["client_id"]


# ---- signing in ----------------------------------------------------------------------

def _pkce() -> tuple[str, str]:
    verifier = base64.urlsafe_b64encode(secrets.token_bytes(48)).rstrip(b"=").decode()
    challenge = base64.urlsafe_b64encode(hashlib.sha256(verifier.encode()).digest()).rstrip(b"=").decode()
    return verifier, challenge


def start(port: int, home=None, origin: str = "") -> dict:
    """The address to sign in at. What is waiting is written down (0600, in a 0700 folder) so
    the server or the terminal can finish it, whichever the browser comes back to. `origin` is
    the https address the server checked the browser came from; anything else is loopback."""
    cid = client_id(port, home, origin)
    back = redirect_uri(port, origin)
    verifier, challenge = _pkce()
    state = secrets.token_urlsafe(24)
    q = {"response_type": "code", "client_id": cid, "redirect_uri": back,
         "scope": SCOPES, "state": state, "code_challenge": challenge,
         "code_challenge_method": "S256", "prompt": "consent"}
    url = base() + "/oauth/auth?" + urlencode(q)
    _write(_dir(home) / PENDING, {"state": state, "verifier": verifier, "port": int(port),
                                  "started": time.time(), "client": cid, "redirect": back})
    return {"url": url, "state": state, "redirect": back, "returns": not back.startswith("http://127.0.0.1")}


def pending(home=None) -> dict:
    p = _read(_home(home) / DIR / PENDING)
    if p and time.time() - float(p.get("started") or 0) > AUTH_TIMEOUT:
        with contextlib.suppress(OSError):
            (_home(home) / DIR / PENDING).unlink()
        return {}
    return p


def finish(state: str, code: str, error: str = "", home=None) -> dict:
    """The browser came back: exchange the code, keep the tokens, learn who it is."""
    import httpx
    pend = pending(home)
    with contextlib.suppress(OSError):
        (_home(home) / DIR / PENDING).unlink()
    if not pend or not constcmp.same(str(pend.get("state") or ""), str(state or "")):
        raise RailwayError("Nothing was waiting for this sign-in. It may have timed out; start again.")
    if error:
        raise RailwayError(f"Railway did not sign you in: {''.join(c for c in error if c.isprintable())[:120]}.")
    if not code:
        raise RailwayError("Railway sent no code back. Start again.")
    data = {"grant_type": "authorization_code", "code": code, "redirect_uri": pend.get("redirect") or redirect_uri(pend["port"]),
            "client_id": pend["client"], "code_verifier": pend["verifier"]}
    try:
        with _client() as c:
            r = c.post(base() + "/oauth/token", data=data, headers={"Accept": "application/json"})
            if r.status_code != 200:
                raise RailwayError(f"Railway would not finish the sign-in: {_why(r)}.")
            tok = r.json()
            access = tok.get("access_token") or ""
            if not access:
                raise RailwayError("Railway answered without a token.")
            who = {}
            with contextlib.suppress(Exception):
                m = c.get(base() + "/oauth/me", headers={"Authorization": f"Bearer {access}"})
                who = m.json() if m.status_code == 200 else {}
    except httpx.HTTPError as e:
        raise RailwayError(f"Could not reach Railway ({type(e).__name__}).")
    sec = _secrets()
    sec["tokens"] = {"access": access, "refresh": tok.get("refresh_token") or "",
                     "expires_at": time.time() + float(tok.get("expires_in") or 3600),
                     "scope": tok.get("scope") or ""}
    _keep_secrets(sec)
    clean = lambda s, n: "".join(ch for ch in str(s or "") if ch.isprintable())[:n]   # noqa: E731
    me = {"email": clean(who.get("email"), 120), "name": clean(who.get("name"), 80), "at": time.time(),
          "may_remove": may_remove_scope(tok.get("scope") or "")}
    _update(home, who=me)
    return me


def finish_pasted(pasted: str, home=None) -> dict:
    """For a browser on another computer: the address it ended on is pasted here. It did
    not load there, and it carries the code this machine is waiting for."""
    q = parse_qs(urlsplit((pasted or "").strip()).query)
    one = lambda k: (q.get(k) or [""])[0]                                              # noqa: E731
    if not (one("code") or one("error")):
        raise RailwayError("That is not the address Railway sent you to. Copy the whole address "
                           "from the browser's bar, the one that starts http://127.0.0.1.")
    return finish(one("state"), one("code"), one("error"), home)


def may_remove_scope(scope: str) -> bool | None:
    """Whether a sign-in may delete what it made. None when Railway did not say."""
    words = set((scope or "").split())
    if not words:
        return None
    return bool(words & {"workspace:admin", "project:admin"})


def signed_in(home=None) -> dict:
    """Who is signed in, as recorded. The token itself is in the vault."""
    who = dict(load(home).get("who") or {})
    if who and not (_secrets().get("tokens") or {}).get("access"):
        who["problem"] = "The sign-in is gone from the vault. Sign in to Railway again."
    return who


def token(home=None) -> str:
    """A token that works now. Refreshed under a lock and saved before it is handed out."""
    import httpx
    with _LOCK:
        sec = _secrets()
        t = sec.get("tokens") or {}
        if not t.get("access"):
            raise RailwayError("Not signed in to Railway.")
        if time.time() < float(t.get("expires_at") or 0) - 90:
            return t["access"]
        if not t.get("refresh"):
            raise RailwayError("The Railway sign-in has run out. Sign in again.")
        cid = (load(home).get("client") or {}).get("id") or ""
        try:
            with _client() as c:
                r = c.post(base() + "/oauth/token", headers={"Accept": "application/json"},
                           data={"grant_type": "refresh_token", "refresh_token": t["refresh"],
                                 "client_id": cid})
        except httpx.HTTPError as e:
            raise RailwayError(f"Could not reach Railway ({type(e).__name__}).")
        if r.status_code != 200:
            raise RailwayError(f"Railway would not renew the sign-in ({_why(r)}). Sign in again.")
        tok = r.json()
        t = {"access": tok.get("access_token") or "", "refresh": tok.get("refresh_token") or t["refresh"],
             "expires_at": time.time() + float(tok.get("expires_in") or 3600),
             "scope": tok.get("scope") or t.get("scope") or ""}
        sec["tokens"] = t
        _keep_secrets(sec)
        return t["access"]


def sign_out(home=None) -> None:
    """Forget the tokens and take this machine's client off Railway. What was deployed stays."""
    sec = _secrets()
    # one client per address this machine was reached at, and the single one older Bentos kept
    regs = list((sec.get("registrations") or {}).values()) + [sec.get("registration") or {}]
    for reg in regs:
        if reg.get("uri") and reg.get("token") and str(reg["uri"]).startswith(base()):
            with contextlib.suppress(Exception), _client(15) as c:
                c.delete(reg["uri"], headers={"Authorization": f"Bearer {reg['token']}"})
    _forget_secrets()
    with contextlib.suppress(OSError):
        (_home(home) / DIR / PENDING).unlink()
    _update(home, who=None, client=None, clients=None)


# ---- the API -------------------------------------------------------------------------

def gql(query: str, variables: dict | None = None, home=None, timeout: float = 40.0) -> dict:
    import httpx
    try:
        with _client(timeout) as c:
            r = c.post(base() + "/graphql/v2", json={"query": query, "variables": variables or {}},
                       headers={"Authorization": f"Bearer {token(home)}"})
    except httpx.HTTPError as e:
        raise RailwayError(f"Could not reach Railway ({type(e).__name__}).")
    try:
        d = r.json()
    except ValueError:
        d = {}
    if r.status_code != 200 or d.get("errors") or "data" not in d:
        raise RailwayError(f"Railway said: {_why(r)}.")
    return d["data"] or {}


def workspaces(home=None) -> list[dict]:
    """The workspaces the person chose to share on Railway's own screen."""
    d = gql("query { me { workspaces { id name } } }", home=home)
    out = []
    for w in ((d.get("me") or {}).get("workspaces") or []):
        if w.get("id"):
            out.append({"id": str(w["id"]), "name": "".join(c for c in str(w.get("name") or "") if c.isprintable())[:80]})
    return out


# ---- what will be made ---------------------------------------------------------------

def source(cfg: dict | None = None) -> dict:
    """Where the new machine's code comes from: a ready image when one is named, else the
    repository this machine updates from (so a fork deploys itself) and its branch."""
    image = (os.environ.get("BENTO_CLOUD_IMAGE") or ((cfg or {}).get("cloud") or {}).get("image") or "").strip()
    if image:
        return {"image": image}
    branch = "master"
    with contextlib.suppress(Exception):
        from . import updates
        branch = updates.conf(cfg or {}).get("branch") or updates.DEFAULT_BRANCH
    repo = clouddeploy.repo(cfg)
    # A public image needs no GitHub link on the person's Railway account, and starts in a
    # minute where a build takes five. Used only when anybody can pull it right now; the
    # repository is the road otherwise (a fork, a branch, a registry that says no).
    if branch == "master" and not standin() and (img := public_image(repo)):
        return {"image": img, "repo": repo}
    return {"repo": repo, "branch": branch}


IMAGE_HOST = "ghcr.io"             # .github/workflows/image.yml publishes there
_IMAGE_SEEN: dict = {}             # repo -> (when asked, the image or '')
_IMAGE_TRANSPORT = None            # tests hand the registry a stand-in here
IMAGE_TTL = 600.0


def public_image(repo: str) -> str:
    """`ghcr.io/<owner>/<repo>:latest` when it can be pulled with no sign-in, else ''. Asked of
    the registry the way any puller asks (an anonymous token, then the manifest), kept ten
    minutes, and never more than a few seconds: the card reads it on every paint."""
    import httpx
    name = (repo or "").strip().lower()
    if not name or name.count("/") != 1 or not all(c.isalnum() or c in "-_./" for c in name):
        return ""
    seen = _IMAGE_SEEN.get(name)
    if seen and time.time() - seen[0] < IMAGE_TTL:
        return seen[1]
    found = ""
    try:
        with httpx.Client(timeout=4.0, follow_redirects=False, transport=_IMAGE_TRANSPORT) as c:
            t = c.get(f"https://{IMAGE_HOST}/token", params={"scope": f"repository:{name}:pull",
                                                             "service": IMAGE_HOST})
            tok = (t.json() or {}).get("token") if t.status_code == 200 else ""
            if tok:
                m = c.head(f"https://{IMAGE_HOST}/v2/{name}/manifests/latest", headers={
                    "Authorization": f"Bearer {tok}",
                    "Accept": "application/vnd.oci.image.index.v1+json, "
                              "application/vnd.docker.distribution.manifest.list.v2+json, "
                              "application/vnd.oci.image.manifest.v1+json, "
                              "application/vnd.docker.distribution.manifest.v2+json"})
                if m.status_code == 200:
                    found = f"{IMAGE_HOST}/{name}:latest"
    except (httpx.HTTPError, ValueError):
        found = ""
    _IMAGE_SEEN[name] = (time.time(), found)
    return found


def passphrase_problem(passphrase: str) -> str:
    from . import remote
    return remote.passphrase_problem(passphrase or "")


def plan(cfg: dict | None = None, *, workspace: str = "", standby: bool = True, home=None) -> dict:
    """What pressing Deploy makes, in words. `deploy()` reads this same answer."""
    st = load(home)
    src = source(cfg)
    made = st.get("deploy") or {}
    names = [clouddeploy.PASSPHRASE_ENV] + ([STANDBY_ENV] if standby else [])
    problems = []
    if made.get("project_id") and made.get("stage") != "removed":
        problems.append("A Bento from this machine is already on Railway. Remove it first to make another.")
    sb = {}
    if standby:
        with contextlib.suppress(Exception):
            from . import standby as sbmod
            sb = sbmod.load(home)
        if sb.get("role"):
            problems.append("This machine is already paired with a standby. Unpair it first, or untick "
                            "the standby and pair later.")
    tpl = template_for(src, home)
    return {"host": "Railway", "workspace": workspace,
            "template": tpl.get("code") or "", "template_why": tpl.get("why") or "",
            "project": "Bento", "service": SERVICE, "source": src,
            "source_words": (f"the ready image {src['image']}" if src.get("image")
                             else f"built from {src['repo']} ({src['branch']}), about five minutes the first time"),
            "disk": {"mount": MOUNT, "gb": DISK_GB},
            "address": "an https address ending .up.railway.app",
            "variables": names, "standby": bool(standby), "health": clouddeploy.HEALTH_PATH,
            "costs": FREE_WORDS, "limits": LIMIT_WORDS, "problems": problems,
            "steps": ["Make a project called Bento in your Railway workspace."]
                     + (["Deploy Bento's Railway template into it: the service, a 0.5 GB disk for its "
                         "memory, its password and an address, in one go."] if tpl.get("id") else
                        ["Add the Bento service and a 0.5 GB disk for its memory.",
                         "Set its password, and give it an address."])
                     + [f"Build and start it ({'a minute' if src.get('image') else 'about five minutes'})."]
                     + (["Pair it with this machine as its standby."] if standby else [])}


# ---- the template ---------------------------------------------------------------------
#
# A Railway template is one saved description of the whole machine: the image, its variables,
# its disk, its address and its health check. Published once from the owner's Railway account,
# it is a "Deploy on Railway" button for somebody with no Bento yet, and it is what this
# machine deploys in one call (`templateDeployV2`, measured in the schema and used the same way
# by Railway's own CLI) instead of making each part itself. Both roads read `template_config`,
# so they can't come apart.

#: The published template's code. Empty until the owner publishes it: a code names somebody's
#: template, and a guessed one would deploy a stranger's. AGENTOS_RAILWAY_TEMPLATE is a fork's own.
TEMPLATE_CODE = ""
TEMPLATE_ENV = "AGENTOS_RAILWAY_TEMPLATE"
TEMPLATE_VARS = {
    clouddeploy.PASSPHRASE_ENV: {
        "isOptional": False,
        "description": "The password for your Bento. At least 12 characters; you sign in with it."},
    STANDBY_ENV: {
        "isOptional": True,
        "description": "Leave empty. A Bento that sets this machine up fills it in to pair the two."},
}
_TEMPLATE_SEEN: dict = {}           # code -> (when asked, the template or None, why)


def template_code() -> str:
    code = (os.environ.get(TEMPLATE_ENV) or TEMPLATE_CODE or "").strip()
    return code if code and len(code) <= 64 and all(c.isalnum() or c in "-_" for c in code) else ""


def template_config(image: str) -> dict:
    """What the template holds, in Railway's own serialized shape (read from a published one)."""
    sid = "bento"
    return {"services": {sid: {
        "name": SERVICE, "icon": None,
        "source": {"image": image},
        "variables": {k: dict(v) for k, v in TEMPLATE_VARS.items()},
        "deploy": {"healthcheckPath": clouddeploy.HEALTH_PATH, "startCommand": None},
        "networking": {"serviceDomains": {"<hasDomain>": {}}},
        "volumeMounts": {sid: {"mountPath": MOUNT}},
    }}}


def template_problem(config: dict, image: str) -> str:
    """Why a template found under the code is not the one Bento would deploy, or ''. It is
    deployed with this machine's password, so it is checked before anything is sent."""
    services = (config or {}).get("services") or {}
    if len(services) != 1:
        return "it has more than one service"
    (key, svc), = services.items()
    if ((svc.get("source") or {}).get("image") or "") != image:
        return "it doesn't start Bento's published image"
    names = set(svc.get("variables") or {})
    if clouddeploy.PASSPHRASE_ENV not in names:
        return "it has no password variable"
    if extra := sorted(names - set(TEMPLATE_VARS)):
        return "it sets " + ", ".join(extra[:4]) + ", which Bento doesn't know"
    if not any((m or {}).get("mountPath") == MOUNT for m in (svc.get("volumeMounts") or {}).values()):
        return f"its disk isn't at {MOUNT}"
    if not ((svc.get("networking") or {}).get("serviceDomains")):
        return "it gives the machine no address"
    return ""


def template_for(src: dict, home=None) -> dict:
    """The published template this machine would deploy, checked: {"id", "config"} or
    {"why": ...}. Only for the ready image; a build from the repository has no template."""
    code = template_code()
    if not code:
        return {"why": "no template is published yet"}
    if not src.get("image"):
        return {"why": "the template starts the ready image, and this deploy builds from the repository"}
    seen = _TEMPLATE_SEEN.get(code)
    if seen and time.time() - seen[0] < IMAGE_TTL:
        tpl = seen[1]
    else:
        tpl = {}
        try:
            d = gql("query t($code: String!) { template(code: $code) { id code serializedConfig } }",
                    {"code": code}, home=home)
            tpl = d.get("template") or {}
            _TEMPLATE_SEEN[code] = (time.time(), tpl)
        except RailwayError as e:
            tpl = {"error": str(e)[:200]}                # not kept: signing in is often what fixes it
    if tpl.get("error") or not tpl.get("id"):
        return {"why": "Railway didn't find the template " + code}
    config = tpl.get("serializedConfig") or {}
    if isinstance(config, str):
        with contextlib.suppress(ValueError):
            config = json.loads(config)
    if (why := template_problem(config if isinstance(config, dict) else {}, src["image"])):
        return {"why": f"the template {code} isn't Bento's: {why}"}
    return {"id": tpl["id"], "code": code, "config": config}


BUTTON = ("[![Deploy on Railway](https://railway.com/button.svg)]"
          "(https://railway.com/new/template/{code}?utm_medium=integration&utm_source=button&utm_campaign=bento)")


def template_text(cfg: dict | None = None) -> str:
    """How to publish Bento's template from a Railway account, and the button once it is. Railway
    has no call that makes a template from a description, so it is made once in its composer;
    the values here are `template_config`'s, which is what Bento checks a found template against."""
    image = public_image(clouddeploy.repo(cfg)) or f"{IMAGE_HOST}/{(clouddeploy.repo(cfg) or 'OWNER/REPO').lower()}:latest"
    code = template_code()
    pw = TEMPLATE_VARS[clouddeploy.PASSPHRASE_ENV]["description"]
    out = ["Bento's Railway template", ""]
    if code:
        out += [f"Published as {code}. The button for a README or a page:", "", "  " + BUTTON.format(code=code), "",
                "This machine deploys it in one call (bento cloud railway deploy).", ""]
    else:
        out += ["Not published yet. Make it once from your Railway account:", ""]
    out += ["  1. Open railway.com/workspace/templates and press New Template.",
            f"  2. Add a service from a Docker image: {image}",
            f"     Name it {SERVICE}.",
            f"  3. Variables: {clouddeploy.PASSPHRASE_ENV}, required, no value. Description: {pw}",
            f"     {STANDBY_ENV}, optional, no value.",
            f"  4. Settings: healthcheck path {clouddeploy.HEALTH_PATH}; public networking, HTTP.",
            f"  5. Attach a volume at {MOUNT}.",
            "  6. Create the template, then Publish it. Railway gives it a code.",
            "",
            "Then tell Bento the code: set it in agentos/railway.py (TEMPLATE_CODE) for everybody,",
            f"or {TEMPLATE_ENV}=CODE for this machine. Bento checks the template before it deploys it",
            "and uses the step-by-step for anything that doesn't match.",
            "",
            "Put no value in the password variable: a template is public, and every deploy asks for its own."]
    return "\n".join(out)


def _filled(config: dict, values: dict) -> dict:
    """The template with this deploy's values, as Railway's CLI fills one: a value given here,
    else the template's default, else nothing."""
    out = json.loads(json.dumps(config))
    for svc in (out.get("services") or {}).values():
        for name, var in (svc.get("variables") or {}).items():
            if name in values:
                var["value"] = values[name]
            elif var.get("defaultValue") is not None:
                var["value"] = str(var["defaultValue"])
    return out


class _TemplateRefused(RailwayError):
    """Railway refused the template before making anything from it."""


TEMPLATE_WAIT = 90.0                # Railway's workflow makes the service, its disk and its address


def _from_template(home, on_step, sleep, tpl, pid, env, variables) -> tuple[str, str]:
    """Deploy the template into the project, then find what it made: (service id, domain)."""
    _stage(home, on_step, "service", "Deploying Bento's template", template=tpl["code"])
    try:
        gql("mutation t($input: TemplateDeployV2Input!) { templateDeployV2(input: $input) "
            "{ projectId workflowId } }",
            {"input": {"projectId": pid, "environmentId": env, "templateId": tpl["id"],
                       "serializedConfig": _filled(tpl["config"], variables)}}, home=home)
    except RailwayError as e:
        raise _TemplateRefused(str(e)) from None          # nothing was made: the steps still can
    began, sid, domain = time.time(), "", ""
    while time.time() - began < TEMPLATE_WAIT:
        if not sid:
            d = gql("query p($id: String!) { project(id: $id) { services { edges { node { id name } } } } }",
                    {"id": pid}, home=home)
            for e in ((((d.get("project") or {}).get("services") or {}).get("edges")) or []):
                node = (e or {}).get("node") or {}
                if node.get("id"):
                    sid = node["id"]
                    break
        if sid:
            d = gql("query d($projectId: String!, $environmentId: String!, $serviceId: String!) "
                    "{ domains(projectId: $projectId, environmentId: $environmentId, serviceId: $serviceId) "
                    "{ serviceDomains { domain } } }",
                    {"projectId": pid, "environmentId": env, "serviceId": sid}, home=home)
            for dom in (((d.get("domains") or {}).get("serviceDomains")) or []):
                domain = "".join(c for c in str((dom or {}).get("domain") or "") if c.isalnum() or c in ".-").lower()
                if domain:
                    return sid, domain
        _beat(home)
        sleep(POLL_S / 2)
    if sid:
        _stage(home, on_step, "service", "Railway made Bento", service_id=sid)
    raise RailwayError("Railway made the project from Bento's template but hasn't given it an address yet. "
                       "Open it on Railway to see why, or Remove what it made and start again.")


# ---- deploying -----------------------------------------------------------------------

def _stage(home, on_step, stage: str, words: str, **more) -> None:
    st = load(home)
    dep = dict(st.get("deploy") or {})
    dep.update(stage=stage, words=words, at=time.time(), **more)
    _update(home, deploy=dep)
    if on_step:
        with contextlib.suppress(Exception):
            on_step(stage, words)


def _beat(home) -> None:
    """Still working: a deploy with no beat for a while has nobody running it (`stale`)."""
    st = load(home)
    dep = dict(st.get("deploy") or {})
    dep["at"] = time.time()
    _update(home, deploy=dep)


def _env_of(project: dict) -> str:
    env = project.get("baseEnvironmentId") or ""
    if not env:
        for e in (((project.get("environments") or {}).get("edges")) or []):
            env = ((e or {}).get("node") or {}).get("id") or ""
            if env:
                break
    return env


def latest(home=None) -> dict:
    """The newest deployment of the service: its id and Railway's word for its state."""
    dep = load(home).get("deploy") or {}
    if not (dep.get("project_id") and dep.get("service_id") and dep.get("environment_id")):
        return {}
    d = gql("query d($input: DeploymentListInput!) { deployments(input: $input, first: 1) "
            "{ edges { node { id status createdAt } } } }",
            {"input": {"projectId": dep["project_id"], "serviceId": dep["service_id"],
                       "environmentId": dep["environment_id"]}}, home=home)
    edges = ((d.get("deployments") or {}).get("edges")) or []
    node = (edges[0] or {}).get("node") if edges else {}
    return {"id": (node or {}).get("id") or "", "status": str((node or {}).get("status") or "")}


def _answers(url: str) -> bool:
    import httpx
    try:
        with httpx.Client(timeout=15.0, follow_redirects=False) as c:
            return c.get(url.rstrip("/") + clouddeploy.HEALTH_PATH).status_code == 200
    except httpx.HTTPError:
        return False


def mark_starting(standby: bool = True, home=None) -> None:
    """Written before the work begins, by whoever starts it: a page that asks straight after
    pressing Deploy must read "working", never the form it just left."""
    _update(home, deploy={"stage": "starting", "words": "Starting", "at": time.time(),
                          "started": time.time(), "standby": bool(standby)})


def can_retry(home=None) -> bool:
    """A deploy that stopped after its service and address were made: Try again connects the
    code to that service again instead of making a second project."""
    dep = load(home).get("deploy") or {}
    return bool(dep.get("stage") == "failed" and dep.get("project_id") and dep.get("environment_id")
                and dep.get("service_id") and dep.get("url"))


def mark_retrying(home=None) -> None:
    """Written by the route before it answers, as `mark_starting` is: what was made stays."""
    dep = dict(load(home).get("deploy") or {})
    if dep.get("stage") == "failed":
        dep.update(stage="build", words="Trying again", at=time.time(), retrying=True)
        _update(home, deploy=dep)


def retry(cfg: dict | None, *, home=None, on_step=None, sleep=time.sleep) -> dict:
    """Try again on what the last deploy made. A new pairing code goes onto the service when
    it was to be this machine's standby, because the last one is not kept anywhere."""
    dep = dict(load(home).get("deploy") or {})
    if not (dep.get("stage") == "failed" or dep.get("retrying")) or not (
            dep.get("project_id") and dep.get("environment_id") and dep.get("service_id") and dep.get("url")):
        raise RailwayError("There is nothing to try again: Remove what it made and start again.")
    src = source(cfg)
    standby = bool(dep.get("standby"))
    pid, env, sid, url = dep["project_id"], dep["environment_id"], dep["service_id"], dep["url"]
    try:
        code = ""
        if standby:
            from . import standby as sbmod
            if sbmod.load(home).get("role"):
                standby = False                       # paired since: the new machine stands alone
            else:
                code = sbmod.given_code()
                gql("mutation v($input: VariableUpsertInput!) { variableUpsert(input: $input) }",
                    {"input": {"projectId": pid, "environmentId": env, "serviceId": sid,
                               "name": STANDBY_ENV, "value": code, "skipDeploys": True}}, home=home)
        _stage(home, on_step, "build", "Starting Bento" if src.get("image") else "Building Bento",
               error=None, source=src, standby=standby, retried=time.time(), retrying=False)
        return _bring_up(home, on_step, sleep, src, pid, env, sid, url, code, standby)
    except RailwayError as e:
        _stage(home, on_step, "failed", str(e), error=str(e))
        raise
    except Exception as e:                                # a bug here must still end on a sentence
        msg = f"Trying again stopped ({type(e).__name__}: {str(e)[:160]})."
        _stage(home, on_step, "failed", msg, error=msg)
        raise RailwayError(msg)


def deploy(cfg: dict | None, passphrase: str, *, workspace: str = "", standby: bool = True,
           home=None, on_step=None, sleep=time.sleep) -> dict:
    """Make the machine. Every step is written down as it happens, so a deploy that stops
    says where, and what it left in the person's Railway account."""
    if (why := passphrase_problem(passphrase)):
        raise RailwayError(why)
    p = plan(cfg, workspace=workspace, standby=standby, home=home)
    if p["problems"]:
        raise RailwayError(p["problems"][0])
    if not workspace:
        ws = workspaces(home)
        if not ws:
            raise RailwayError("Railway shared no workspace with Bento. Sign in again and tick your workspace.")
        workspace = ws[0]["id"]
    _update(home, deploy={"stage": "starting", "words": "Starting", "at": time.time(),
                          "started": time.time(), "workspace": workspace, "standby": bool(standby),
                          "source": p["source"]})
    try:
        return _deploy(cfg, passphrase, workspace, standby, p, home, on_step, sleep)
    except RailwayError as e:
        _stage(home, on_step, "failed", str(e), error=str(e))
        raise
    except Exception as e:                                # a bug here must still end on a sentence
        msg = f"The deploy stopped ({type(e).__name__}: {str(e)[:160]})."
        _stage(home, on_step, "failed", msg, error=msg)
        raise RailwayError(msg)


def _deploy(cfg, passphrase, workspace, standby, p, home, on_step, sleep) -> dict:
    src = p["source"]
    _stage(home, on_step, "project", "Making the project")
    d = gql("mutation c($input: ProjectCreateInput!) { projectCreate(input: $input) "
            "{ id name baseEnvironmentId environments { edges { node { id name } } } } }",
            {"input": {"name": p["project"], "workspaceId": workspace,
                       "description": "Bento Box AI, set up from your own Bento."}}, home=home)
    project = d.get("projectCreate") or {}
    pid, env = project.get("id") or "", _env_of(project)
    if not (pid and env):
        raise RailwayError("Railway made no project.")
    _stage(home, on_step, "service", "Adding Bento and its disk", project_id=pid, environment_id=env)

    code = ""
    variables = {clouddeploy.PASSPHRASE_ENV: passphrase}
    if standby:
        from . import standby as sbmod
        code = sbmod.given_code()
        variables[STANDBY_ENV] = code

    # One call when Bento's template is published and is what it should be; the steps otherwise,
    # and when Railway refuses the template before making anything from it.
    tpl = template_for(src, home)
    if tpl.get("id"):
        try:
            sid, domain = _from_template(home, on_step, sleep, tpl, pid, env, variables)
        except _TemplateRefused as e:
            _stage(home, on_step, "service", "Adding Bento and its disk", template_note=str(e)[:200])
        else:
            url = _url_of(domain)
            _stage(home, on_step, "build", "Starting Bento", service_id=sid, domain=domain, url=url,
                   by_template=tpl["code"])
            return _bring_up(home, on_step, sleep, src, pid, env, sid, url, code, standby, connect=False)
    else:
        _stage(home, on_step, "service", "Adding Bento and its disk", template_note=tpl.get("why", ""))

    d = gql("mutation s($input: ServiceCreateInput!) { serviceCreate(input: $input) { id name } }",
            {"input": {"projectId": pid, "environmentId": env, "name": p["service"],
                       "variables": variables}}, home=home)
    sid = (d.get("serviceCreate") or {}).get("id") or ""
    if not sid:
        raise RailwayError("Railway made no service.")
    _stage(home, on_step, "disk", "Adding its disk", service_id=sid)
    gql("mutation v($input: VolumeCreateInput!) { volumeCreate(input: $input) { id name } }",
        {"input": {"projectId": pid, "environmentId": env, "serviceId": sid, "mountPath": MOUNT}},
        home=home)
    gql("mutation u($serviceId: String!, $environmentId: String!, $input: ServiceInstanceUpdateInput!) "
        "{ serviceInstanceUpdate(serviceId: $serviceId, environmentId: $environmentId, input: $input) }",
        {"serviceId": sid, "environmentId": env,
         "input": {"healthcheckPath": clouddeploy.HEALTH_PATH, "healthcheckTimeout": 300}}, home=home)

    _stage(home, on_step, "address", "Giving it an address")
    d = gql("mutation a($input: ServiceDomainCreateInput!) { serviceDomainCreate(input: $input) "
            "{ id domain } }", {"input": {"serviceId": sid, "environmentId": env}}, home=home)
    domain = "".join(c for c in str((d.get("serviceDomainCreate") or {}).get("domain") or "")
                     if c.isalnum() or c in ".-").lower()
    if not domain:
        raise RailwayError("Railway gave it no address.")
    url = _url_of(domain)
    _stage(home, on_step, "build", "Starting Bento" if src.get("image") else "Building Bento",
           domain=domain, url=url)
    return _bring_up(home, on_step, sleep, src, pid, env, sid, url, code, standby)


def _url_of(domain: str) -> str:
    url = ("http://" if standin() and domain.startswith("127.") else "https://") + domain
    if standin() and os.environ.get("AGENTOS_RAILWAY_URL"):
        url = os.environ["AGENTOS_RAILWAY_URL"].rstrip("/")     # the stand-in's machine, on loopback
    return url


REPO_WORDS = ("Railway builds from GitHub only when your Railway account is linked to a GitHub account "
              "that can see {repo}. In Railway, open your account settings and connect GitHub, then "
              "press Try again here. What was made so far is kept and used again.")


def _connect(home, sid: str, src: dict) -> None:
    connect = {"image": src["image"]} if src.get("image") else {"repo": src["repo"], "branch": src["branch"]}
    try:
        gql("mutation c($id: String!, $input: ServiceConnectInput!) { serviceConnect(id: $id, input: $input) { id } }",
            {"id": sid, "input": connect}, home=home)
    except RailwayError as e:
        # measured on a real account: a sign-in with no GitHub link gets "User does not have
        # access to the repo", even for a public one. Said with the fix, and Try again keeps
        # the project: a free workspace holds one, so starting over would be refused.
        if "access to the repo" in str(e).lower() and src.get("repo"):
            raise RailwayError(REPO_WORDS.format(repo=src["repo"])) from None
        raise


def _bring_up(home, on_step, sleep, src, pid, env, sid, url, code, standby, connect=True) -> dict:
    """From connecting the code to a machine that answers (and is paired): the half of a
    deploy that Try again runs once more on what the first half made. A template's service
    already has its image and is already deploying."""
    if connect:
        _connect(home, sid, src)

    # connecting starts a deploy; where it did not, ask for one
    began, asked = time.time(), False
    last = ""
    while True:
        cur = latest(home)
        status = cur.get("status") or ""
        if not status and not asked and time.time() - began > 3 * POLL_S:
            gql("mutation d($serviceId: String!, $environmentId: String!) "
                "{ serviceInstanceDeployV2(serviceId: $serviceId, environmentId: $environmentId) }",
                {"serviceId": sid, "environmentId": env}, home=home)
            asked = True
        if status and status != last:
            last = status
            said = WORDS.get(status, status.lower())
            _stage(home, on_step, "build", said[:1].upper() + said[1:],
                   deployment=status, deployment_id=cur.get("id") or "")
        if status in ("SUCCESS", "SLEEPING"):
            break
        if status in DEAD:
            raise RailwayError(f"Railway could not start it: {WORDS.get(status, status.lower())}. "
                               "The project is still in your Railway account; open it there to read "
                               "the build's log, or Remove it here.")
        if time.time() - began > BUILD_WAIT:
            raise RailwayError("It is still building after twenty minutes. It may yet finish: "
                               "check again in a while, or open the project on Railway.")
        _beat(home)
        sleep(POLL_S)

    _stage(home, on_step, "waking", "Waiting for it to answer")
    began = time.time()
    while not _answers(url):
        if time.time() - began > ANSWER_WAIT:
            raise RailwayError(f"It is deployed and not answering at {url} yet. Try the address in a minute.")
        _beat(home)
        sleep(POLL_S)

    paired, pair_note = False, ""
    if standby:
        _stage(home, on_step, "pairing", "Pairing it with this machine")
        from . import standby as sbmod
        try:
            sbmod.pair(url, code, home=home, plain_ok=standin())
            paired = True
        except sbmod.StandbyError as e:
            pair_note = f"It is up, and the pairing did not finish: {e}"
        # the code has done its work, or will not: either way it comes off the machine.
        # skipDeploys, or taking a variable away would restart what was just started.
        with contextlib.suppress(RailwayError):
            gql("mutation x($input: VariableDeleteInput!) { variableDelete(input: $input) }",
                {"input": {"projectId": pid, "environmentId": env, "serviceId": sid,
                           "name": STANDBY_ENV}}, home=home)
    words = f"Your Bento is up at {url}" + (", paired as this machine's standby." if paired else ".")
    _stage(home, on_step, "up", words, paired=paired, pair_note=pair_note, error=None,
           finished=time.time())
    return status_of(home, live=False)


# ---- afterwards ----------------------------------------------------------------------

def status_of(home=None, live: bool = True) -> dict:
    """One answer for the card and the terminal: who is signed in, what is waiting, what was
    made and how it is. `live` asks Railway how the machine is now, when signed in."""
    st = load(home)
    dep = dict(st.get("deploy") or {})
    if dep.get("stage") == "failed" and "access to the repo" in (dep.get("error") or "").lower():
        # a deploy that stopped before these words existed kept Railway's own sentence
        dep["error"] = dep["words"] = REPO_WORDS.format(repo=clouddeploy.repo(None) or "Bento's repository")
    who = signed_in(home)
    out = {"host": "Railway", "signed_in": bool(who and not who.get("problem")), "who": who,
           "waiting": bool(pending(home)), "deploy": dep, "standin": standin(),
           "busy": dep.get("stage") not in (None, "", "up", "failed", "removed"),
           "retry": can_retry(home), "may_remove": (who or {}).get("may_remove"),
           "costs": FREE_WORDS, "limits": LIMIT_WORDS,
           "dashboard": (f"https://railway.com/project/{dep['project_id']}" if dep.get("project_id") else "")}
    if live and out["signed_in"] and dep.get("service_id") and dep.get("stage") in ("up", "failed"):
        try:
            cur = latest(home)
            out["now"] = {"status": cur.get("status") or "", "words": WORDS.get(cur.get("status") or "", "")}
        except RailwayError as e:
            out["now"] = {"status": "", "words": "", "error": str(e)}
    return out


STALE_S = 120.0                    # a running deploy writes a beat every few seconds


def stale(home=None, after: float = STALE_S) -> bool:
    """A deploy that reads as running with nobody running it (the server stopped mid-deploy)."""
    dep = load(home).get("deploy") or {}
    return bool(dep.get("stage") not in (None, "", "up", "failed", "removed")
                and time.time() - float(dep.get("at") or 0) > after)


def mark_stopped(home=None) -> None:
    dep = dict(load(home).get("deploy") or {})
    if dep and dep.get("stage") not in ("up", "failed", "removed"):
        msg = ("The deploy was interrupted when Bento stopped. What it made is in your Railway "
               "account; Remove it here and start again.")
        dep.update(stage="failed", words=msg, error=msg, at=time.time())
        _update(home, deploy=dep)


REMOVE_WORDS = ("Railway didn't let Bento delete it. This sign-in can make projects but can't delete "
                "them. Delete it on Railway (Open on Railway, then the project's Settings, then "
                "Delete project) and press Remove again here, or sign out and sign in again so Bento "
                "can remove what it makes.")


def _project_gone(pid: str, home=None) -> bool:
    """Asked when a delete is refused: a project already deleted on Railway's own page leaves
    only this machine's record of it, and a sign-in that may read but not delete can tell."""
    try:
        d = gql("query p($id: String!) { project(id: $id) { id } }", {"id": pid}, home=home)
    except RailwayError as e:
        return "not found" in str(e).lower()
    return not (d.get("project") or {}).get("id")


def remove(home=None) -> dict:
    """Delete the project on Railway: the machine, its disk and everything on it."""
    dep = dict(load(home).get("deploy") or {})
    pid = dep.get("project_id") or ""
    if not pid:
        raise RailwayError("Nothing from this machine is on Railway.")
    try:
        gql("mutation r($id: String!) { projectDelete(id: $id) }", {"id": pid}, home=home)
    except RailwayError as e:
        low = str(e).lower()
        if "not found" in low or _project_gone(pid, home):
            pass                              # deleted on Railway already: only the record is left
        elif "not authorized" in low:
            raise RailwayError(REMOVE_WORDS) from None
        else:
            raise
    gone = {"stage": "removed", "words": "Removed from Railway.", "at": time.time(),
            "was": dep.get("url") or ""}
    _update(home, deploy=gone)
    return gone


def text(home=None) -> str:
    """`bento cloud railway`: the same answer in a terminal."""
    s = status_of(home, live=True)
    out = ["Bento on Railway", ""]
    who = s["who"]
    if who.get("problem"):
        out.append(f"  ! {who['problem']}")
    elif s["signed_in"]:
        out.append(f"  Signed in as {who.get('email') or who.get('name') or 'your Railway account'}.")
    else:
        out.append("  Not signed in.   bento cloud railway login")
    dep = s["deploy"]
    if dep.get("stage") == "up":
        out.append(f"  Up at {dep.get('url')}" + ("  (paired as this machine's standby)" if dep.get("paired") else ""))
        if dep.get("pair_note"):
            out.append(f"  ! {dep['pair_note']}")
        now = s.get("now") or {}
        if now.get("words"):
            out.append(f"  Railway says it is {now['words']}.")
    elif dep.get("stage") == "failed":
        out.append(f"  ✗ {dep.get('error') or dep.get('words')}")
        if s.get("retry"):
            out.append("  Try again: bento cloud railway retry     Remove it: bento cloud railway remove")
    elif dep.get("stage") == "removed":
        out.append("  Removed.")
    elif dep.get("stage"):
        out.append(f"  Working: {dep.get('words')}")
    else:
        out.append("  Nothing deployed.   bento cloud railway deploy")
    out += ["", f"  {FREE_WORDS}", f"  {LIMIT_WORDS}"]
    if s["standin"]:
        out.append(f"  (Talking to a stand-in at {base()}, not to Railway.)")
    return "\n".join(out)
