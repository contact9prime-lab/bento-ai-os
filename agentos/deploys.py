"""Where a project's code goes: Netlify for the web, Supabase for the backend.

Each service is the account's own: a personal access token the person makes on that
service's page and pastes once, kept in their vault (`netlify.token`, `supabase.token`),
checked against the service before it is kept. Nothing here returns a token.

Netlify
  A site is made once per project. A deploy is Netlify's file-digest deploy: we send the
  sha1 of every file in the built folder, Netlify answers which ones it lacks, we upload
  only those. A `draft` deploy is a preview with its own address and never touches the
  site's live address; a production deploy does.

Supabase
  A project is made (or an existing one linked) through the Management API, which hands
  back the project's address and its anon key: the only key that ever goes into an app.
  The service-role key is never fetched. Migrations are the repository's own
  `supabase/migrations/*.sql`, run in name order through the Management API's query
  endpoint, each inside one transaction with a row in `bento_migrations`, so a migration
  runs once and a failed one leaves nothing half applied.

`AGENTOS_NETLIFY_API` and `AGENTOS_SUPABASE_API` point both at a stand-in for tests.
No asyncio here: `bento project deploy` runs with the server down.
"""

from __future__ import annotations

import hashlib
import os
import re
import secrets
import time
from pathlib import Path

NETLIFY_VAULT = "netlify.token"
SUPABASE_VAULT = "supabase.token"
UA = "bento-box-ai"
MAX_FILES = 5000
MAX_BYTES = 200 * 1024 * 1024
MIGRATION_RE = re.compile(r"[A-Za-z0-9._-]{1,120}\.sql")
REGIONS = ("us-east-1", "us-west-1", "eu-west-1", "eu-central-1", "ap-south-1", "ap-southeast-1",
           "ap-northeast-1", "sa-east-1")
SKIP_DIRS = {".git", "node_modules", ".netlify", ".cache"}


class DeployError(Exception):
    """A sentence for the person."""


def netlify_base() -> str:
    return (os.environ.get("AGENTOS_NETLIFY_API") or "https://api.netlify.com/api/v1").rstrip("/")


def supabase_base() -> str:
    return (os.environ.get("AGENTOS_SUPABASE_API") or "https://api.supabase.com").rstrip("/")


def _client(timeout: float = 60.0):
    import httpx
    return httpx.Client(timeout=timeout, headers={"User-Agent": UA}, follow_redirects=False)


def _why(r, who: str) -> str:
    try:
        d = r.json()
    except ValueError:
        d = {}
    msg = (d.get("message") or d.get("error") or d.get("msg") or "") if isinstance(d, dict) else ""
    msg = "".join(c for c in str(msg) if c.isprintable())[:240]
    return msg or f"{who} answered {r.status_code}"


def _tok(name: str) -> str:
    from . import vault
    try:
        return vault.get(name, actor="deploy") or ""
    except Exception:
        return ""


def _call(service: str, method: str, path: str, *, body=None, data=None, tok: str = "",
          headers=None, ok=(200, 201, 202, 204)):
    name, base, who = ((NETLIFY_VAULT, netlify_base(), "Netlify") if service == "netlify"
                       else (SUPABASE_VAULT, supabase_base(), "Supabase"))
    t = tok or _tok(name)
    if not t:
        raise DeployError(f"this account has no {who} token yet: Projects → Connections → {who}")
    h = {"Authorization": f"Bearer {t}", **(headers or {})}
    try:
        with _client() as c:
            r = c.request(method, base + path, json=body, content=data, headers=h)
    except Exception as e:
        raise DeployError(f"couldn't reach {who} ({type(e).__name__})") from None
    if r.status_code == 401:
        raise DeployError(f"{who} refused the token: it was revoked or has expired. Paste a new one.")
    if r.status_code not in ok:
        raise DeployError(_why(r, who))
    if not r.content:
        return {}
    try:
        return r.json()
    except ValueError:
        return {}


# ---- the tokens ----------------------------------------------------------------------------

def connect(service: str, tok: str) -> dict:
    tok = str(tok or "").strip()
    if not tok or any(c.isspace() for c in tok) or len(tok) > 400:
        raise DeployError("paste the token itself: one word")
    if service == "netlify":
        who = _call("netlify", "GET", "/user", tok=tok)
        name = str(who.get("email") or who.get("full_name") or who.get("slug") or "")
        vault_name = NETLIFY_VAULT
    elif service == "supabase":
        orgs = _call("supabase", "GET", "/v1/organizations", tok=tok)
        name = ", ".join(str(o.get("name") or "") for o in (orgs if isinstance(orgs, list) else [])[:3])
        vault_name = SUPABASE_VAULT
    else:
        raise DeployError("a connection is netlify or supabase")
    from . import vault
    vault.put(vault_name, tok)
    import contextlib
    with contextlib.suppress(Exception):
        vault.note(vault_name, f"{service.title()}, for your projects")
    return {"service": service, "as": "".join(c for c in name if c.isprintable())[:120]}


def connected(service: str) -> bool:
    return bool(_tok(NETLIFY_VAULT if service == "netlify" else SUPABASE_VAULT))


def disconnect(service: str) -> None:
    from . import vault
    import contextlib
    with contextlib.suppress(Exception):
        vault.forget(NETLIFY_VAULT if service == "netlify" else SUPABASE_VAULT)


TOKEN_PAGES = {"netlify": "https://app.netlify.com/user/applications#personal-access-tokens",
               "supabase": "https://supabase.com/dashboard/account/tokens"}


# ---- Netlify -------------------------------------------------------------------------------

def create_site(name: str) -> dict:
    slug = re.sub(r"[^a-z0-9-]+", "-", str(name or "").lower()).strip("-")[:50] or "bento-app"
    try:
        r = _call("netlify", "POST", "/sites", body={"name": slug})
    except DeployError:
        r = _call("netlify", "POST", "/sites", body={"name": f"{slug}-{secrets.token_hex(3)}"})
    return {"id": str(r.get("id") or r.get("site_id") or ""), "name": str(r.get("name") or slug),
            "url": str(r.get("ssl_url") or r.get("url") or ""), "admin": str(r.get("admin_url") or "")}


def _files(folder: Path) -> dict:
    root = folder.resolve()
    out, total = {}, 0
    for dirpath, dirnames, filenames in os.walk(root, followlinks=False):
        dirnames[:] = [d for d in dirnames if d not in SKIP_DIRS]
        for f in filenames:
            p = Path(dirpath) / f
            if p.is_symlink() or not p.is_file():
                continue
            rel = "/" + p.relative_to(root).as_posix()
            data = p.read_bytes()
            total += len(data)
            if len(out) >= MAX_FILES or total > MAX_BYTES:
                raise DeployError(f"the folder is too big to deploy here ({MAX_FILES} files, "
                                  f"{MAX_BYTES // (1024 * 1024)} MB at most)")
            out[rel] = (hashlib.sha1(data).hexdigest(), p)
    if not out:
        raise DeployError(f"there is nothing to deploy in {folder} (was the app built?)")
    return out


def deploy_folder(site_id: str, folder, *, production: bool, title: str = "",
                  wait_s: float = 120.0, sleep=time.sleep) -> dict:
    """Send a built folder. A preview (production=False) is a draft with its own address."""
    if not re.fullmatch(r"[A-Za-z0-9-]{4,64}", str(site_id or "")):
        raise DeployError("this project has no Netlify site yet")
    files = _files(Path(folder))
    dep = _call("netlify", "POST", f"/sites/{site_id}/deploys",
                body={"files": {k: v[0] for k, v in files.items()}, "draft": not production,
                      "title": str(title or "")[:120]})
    did = str(dep.get("id") or "")
    need = set(dep.get("required") or [])
    for rel, (sha, p) in files.items():
        if sha in need:
            _call("netlify", "PUT", f"/deploys/{did}/files{rel}", data=p.read_bytes(),
                  headers={"Content-Type": "application/octet-stream"})
            need.discard(sha)
    until = time.time() + wait_s
    while True:
        d = _call("netlify", "GET", f"/deploys/{did}")
        st = str(d.get("state") or "")
        if st in ("ready", "current"):
            url = d.get("deploy_ssl_url") if not production else (d.get("ssl_url") or d.get("url"))
            return {"id": did, "state": "ready", "url": str(url or d.get("deploy_ssl_url") or ""),
                    "files": len(files), "uploaded": len(set(dep.get("required") or []))}
        if st in ("error", "rejected"):
            raise DeployError(f"Netlify stopped the deploy: {str(d.get('error_message') or st)[:200]}")
        if time.time() > until:
            return {"id": did, "state": st or "processing", "url": str(d.get("deploy_ssl_url") or ""),
                    "files": len(files)}
        sleep(2)


# ---- Supabase ------------------------------------------------------------------------------

def organizations() -> list[dict]:
    r = _call("supabase", "GET", "/v1/organizations")
    return [{"id": str(o.get("id") or o.get("slug") or ""), "name": str(o.get("name") or "")}
            for o in (r if isinstance(r, list) else []) if isinstance(o, dict)]


def sb_projects() -> list[dict]:
    r = _call("supabase", "GET", "/v1/projects")
    return [{"ref": str(p.get("id") or p.get("ref") or ""), "name": str(p.get("name") or ""),
             "region": str(p.get("region") or ""), "status": str(p.get("status") or "")}
            for p in (r if isinstance(r, list) else []) if isinstance(p, dict)]


def create_sb_project(name: str, org: str, region: str = "us-east-1") -> dict:
    if region not in REGIONS:
        raise DeployError(f"a region is one of {', '.join(REGIONS)}")
    pw = secrets.token_urlsafe(24)
    r = _call("supabase", "POST", "/v1/projects",
              body={"name": str(name or "")[:60], "organization_id": str(org), "region": region, "db_pass": pw})
    ref = str(r.get("id") or r.get("ref") or "")
    if not re.fullmatch(r"[a-z0-9]{8,40}", ref):
        raise DeployError("Supabase didn't say what the new project is called")
    from . import vault
    import contextlib
    with contextlib.suppress(Exception):
        vault.put(f"supabase.db.{ref}", pw)
        vault.note(f"supabase.db.{ref}", f"database password of Supabase project {name}")
    return {"ref": ref, "name": str(r.get("name") or name), "status": str(r.get("status") or "")}


def sb_ready(ref: str, wait_s: float = 300.0, sleep=time.sleep) -> str:
    until = time.time() + wait_s
    while True:
        r = _call("supabase", "GET", f"/v1/projects/{_ref(ref)}")
        st = str(r.get("status") or "")
        if st == "ACTIVE_HEALTHY" or time.time() > until:
            return st
        sleep(5)


def _ref(ref: str) -> str:
    if not re.fullmatch(r"[a-z0-9]{8,40}", str(ref or "")):
        raise DeployError("this project has no Supabase project yet")
    return ref


def sb_keys(ref: str) -> dict:
    """The project's address and its anon (publishable) key. The service-role key is never kept."""
    r = _call("supabase", "GET", f"/v1/projects/{_ref(ref)}/api-keys")
    anon = ""
    for k in r if isinstance(r, list) else []:
        if isinstance(k, dict) and str(k.get("name") or "") in ("anon", "publishable"):
            anon = str(k.get("api_key") or "")
            break
    host = os.environ.get("AGENTOS_SUPABASE_PROJECT_URL") or f"https://{ref}.supabase.co"
    return {"url": host.replace("{ref}", ref), "anon": anon}


def sb_query(ref: str, sql: str):
    return _call("supabase", "POST", f"/v1/projects/{_ref(ref)}/database/query", body={"query": sql})


TRACK = ("create table if not exists public.bento_migrations "
         "(name text primary key, applied_at timestamptz not null default now());")


def migrations_in(folder) -> list[str]:
    d = Path(folder) / "supabase" / "migrations"
    if not d.is_dir():
        return []
    return sorted(p.name for p in d.iterdir() if p.is_file() and not p.is_symlink() and MIGRATION_RE.fullmatch(p.name))


def pending_migrations(ref: str, folder) -> list[str]:
    names = migrations_in(folder)
    if not names:
        return []
    sb_query(ref, TRACK)
    done = sb_query(ref, "select name from public.bento_migrations;")
    have = {str(r.get("name")) for r in (done if isinstance(done, list) else []) if isinstance(r, dict)}
    return [n for n in names if n not in have]


def migrate(ref: str, folder) -> dict:
    todo = pending_migrations(ref, folder)
    ran = []
    for n in todo:
        sql = (Path(folder) / "supabase" / "migrations" / n).read_text(errors="replace")
        lit = n.replace("'", "''")
        try:
            sb_query(ref, f"begin;\n{sql}\n;insert into public.bento_migrations(name) values ('{lit}');\ncommit;")
        except DeployError as e:
            return {"ran": ran, "failed": n, "why": str(e), "left": todo[len(ran):]}
        ran.append(n)
    return {"ran": ran, "failed": "", "left": []}


FUNC_RE = re.compile(r"[a-z0-9][a-z0-9_-]{0,60}")


def functions_in(folder) -> list[str]:
    d = Path(folder) / "supabase" / "functions"
    if not d.is_dir():
        return []
    return sorted(p.name for p in d.iterdir() if p.is_dir() and not p.is_symlink() and FUNC_RE.fullmatch(p.name)
                  and (p / "index.ts").is_file())


def deploy_functions(ref: str, folder) -> dict:
    """Each `supabase/functions/<name>/index.ts`, sent through the Management API's deploy."""
    import json as _json
    done, failed = [], {}
    for slug in functions_in(folder):
        src = (Path(folder) / "supabase" / "functions" / slug / "index.ts").read_bytes()
        meta = _json.dumps({"entrypoint_path": "index.ts", "name": slug}).encode()
        boundary = "bento" + secrets.token_hex(8)
        body = (f"--{boundary}\r\nContent-Disposition: form-data; name=\"metadata\"\r\n"
                f"Content-Type: application/json\r\n\r\n").encode() + meta + \
               (f"\r\n--{boundary}\r\nContent-Disposition: form-data; name=\"file\"; filename=\"index.ts\"\r\n"
                f"Content-Type: application/typescript\r\n\r\n").encode() + src + f"\r\n--{boundary}--\r\n".encode()
        try:
            _call("supabase", "POST", f"/v1/projects/{_ref(ref)}/functions/deploy?slug={slug}", data=body,
                  headers={"Content-Type": f"multipart/form-data; boundary={boundary}"})
            done.append(slug)
        except DeployError as e:
            failed[slug] = str(e)
    return {"deployed": done, "failed": failed}
