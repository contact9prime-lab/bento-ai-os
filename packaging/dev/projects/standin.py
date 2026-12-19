"""A stand-in GitHub, Netlify and Supabase on one port, for the tests and the screenshots.

Paths keep the real services' shapes under a prefix per service:

    /gh/...          GitHub's REST API          AGENTOS_GITHUB_API=http://127.0.0.1:PORT/gh
    /ghweb/login/... GitHub's device sign-in    AGENTOS_GITHUB_WEB=http://127.0.0.1:PORT/ghweb
    /netlify/api/v1  Netlify's API              AGENTOS_NETLIFY_API=http://127.0.0.1:PORT/netlify/api/v1
    /supabase/v1     Supabase's Management API  AGENTOS_SUPABASE_API=http://127.0.0.1:PORT/supabase
    /site/<deploy>/  what a deploy serves (its preview address)

Repositories are bare git repositories under GIT_ROOT (AGENTOS_GITHUB_GIT=file://GIT_ROOT), so a
push from Bento is a real git push. Tokens: any token starting "ok-" is accepted, as user "ada".
`/_test/...` lets a test open a pull request, publish a release or approve a device code.

Standard library only. `python standin.py PORT GIT_ROOT` runs it alone.
"""

from __future__ import annotations

import hashlib
import json
import re
import secrets
import subprocess
import sys
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse

LOGIN = "ada"


class State:
    def __init__(self, git_root: Path):
        self.git_root = Path(git_root)
        self.git_root.mkdir(parents=True, exist_ok=True)
        self.repos: dict = {}           # full -> {private, description}
        self.pulls: dict = {}           # full -> [pr]
        self.releases: dict = {}        # full -> [release]
        self.comments: list = []
        self.devices: dict = {}         # device_code -> {user_code, approved}
        self.sites: dict = {}           # id -> {name, url}
        self.deploys: dict = {}         # id -> {site, files{path:sha}, blobs{sha:bytes}, state, draft}
        self.sb: dict = {}              # ref -> {name, applied:[...], queries:[...], functions:[...]}
        self.log: list = []
        self.base = ""


def make_handler(st: State):
    class H(BaseHTTPRequestHandler):
        def log_message(self, *a):
            pass

        def _body(self) -> bytes:
            n = int(self.headers.get("Content-Length") or 0)
            return self.rfile.read(n) if n else b""

        def _json(self, code, obj):
            data = json.dumps(obj).encode()
            self.send_response(code)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)

        def _authed(self) -> bool:
            a = self.headers.get("Authorization") or ""
            return a.startswith("Bearer ok-")

        def do_GET(self):
            self._route("GET")

        def do_POST(self):
            self._route("POST")

        def do_PUT(self):
            self._route("PUT")

        def _route(self, method):
            u = urlparse(self.path)
            path, q = u.path, parse_qs(u.query)
            body = self._body() if method in ("POST", "PUT") else b""
            st.log.append((method, path))
            try:
                if path.startswith("/site/"):
                    return self._site(path)
                if path.startswith("/_test/"):
                    return self._test(path, body)
                if path.startswith("/ghweb/"):
                    return self._device(path, body)
                if path.startswith("/gh/"):
                    if not self._authed():
                        return self._json(401, {"message": "Bad credentials"})
                    return self._github(method, path[3:], q, body)
                if path.startswith("/netlify/api/v1/"):
                    if not self._authed():
                        return self._json(401, {"message": "Access Denied"})
                    return self._netlify(method, path[len("/netlify/api/v1"):], body)
                if path.startswith("/supabase/"):
                    if not self._authed():
                        return self._json(401, {"message": "Unauthorized"})
                    return self._supabase(method, path[len("/supabase"):], q, body)
                return self._json(404, {"message": "Not Found"})
            except Exception as e:     # a stand-in says what broke rather than hanging up
                return self._json(500, {"message": f"stand-in: {type(e).__name__}: {e}"})

        # ---- GitHub ---------------------------------------------------------------------
        def _device(self, path, body):
            f = parse_qs(body.decode())
            if path == "/ghweb/login/device/code":
                dc = secrets.token_hex(10)
                uc = f"{secrets.token_hex(2).upper()}-{secrets.token_hex(2).upper()}"
                st.devices[dc] = {"user_code": uc, "approved": False}
                return self._json(200, {"device_code": dc, "user_code": uc, "interval": 1, "expires_in": 600,
                                        "verification_uri": st.base + "/ghweb/login/device"})
            if path == "/ghweb/login/oauth/access_token":
                d = st.devices.get((f.get("device_code") or [""])[0])
                if not d:
                    return self._json(200, {"error": "expired_token"})
                if not d["approved"]:
                    return self._json(200, {"error": "authorization_pending"})
                return self._json(200, {"access_token": "ok-device-" + secrets.token_hex(6), "token_type": "bearer",
                                        "scope": "repo,workflow"})
            return self._json(404, {})

        def _bare(self, full):
            return st.git_root / f"{full}.git"

        def _git(self, full, *args):
            r = subprocess.run(["git", "--git-dir", str(self._bare(full)), *args], capture_output=True, text=True)
            return r.stdout.strip() if r.returncode == 0 else ""

        def _repo(self, full):
            info = st.repos[full]
            return {"full_name": full, "private": info["private"], "default_branch": "main",
                    "html_url": f"{st.base}/ghweb/{full}", "clone_url": f"file://{self._bare(full)}",
                    "pushed_at": "2026-12-19T10:00:00Z" if self._git(full, "rev-parse", "main") else None,
                    "updated_at": "2026-12-19T10:00:00Z"}

        def _github(self, method, path, q, body):
            b = json.loads(body or b"{}") if body else {}
            if path == "/user":
                return self._json(200, {"login": LOGIN, "name": "Ada"})
            if path == "/user/repos" and method == "GET":
                return self._json(200, [self._repo(f) for f in st.repos])
            if path == "/user/repos" and method == "POST":
                full = f"{LOGIN}/{b['name']}"
                if full in st.repos:
                    return self._json(422, {"message": "Repository creation failed.",
                                            "errors": [{"message": "name already exists on this account"}]})
                st.repos[full] = {"private": bool(b.get("private", True)), "description": b.get("description", "")}
                bare = self._bare(full)
                bare.parent.mkdir(parents=True, exist_ok=True)
                subprocess.run(["git", "init", "-q", "--bare", "-b", "main", str(bare)], check=True)
                return self._json(201, self._repo(full))
            m = re.fullmatch(r"/repos/([^/]+/[^/]+)(/.*)?", path)
            if not m or m.group(1) not in st.repos:
                return self._json(404, {"message": "Not Found"})
            full, rest = m.group(1), m.group(2) or ""
            if rest == "":
                return self._json(200, self._repo(full))
            mc = re.fullmatch(r"/commits/(.+)", rest)
            if mc:
                sha = self._git(full, "rev-parse", mc.group(1))
                if not sha:
                    return self._json(404, {"message": "No commit found"})
                msg = self._git(full, "log", "-1", "--format=%s", sha)
                return self._json(200, {"sha": sha, "commit": {"message": msg, "author": {"name": "Ada",
                                        "date": "2026-12-19T10:00:00Z"}}, "author": {"login": LOGIN}})
            if rest == "/pulls" and method == "GET":
                return self._json(200, [p for p in st.pulls.get(full, []) if p["state"] == "open"])
            if rest == "/pulls" and method == "POST":
                return self._json(201, self._new_pr(full, b["head"], b.get("title", "")))
            mi = re.fullmatch(r"/issues/(\d+)/comments", rest)
            if mi and method == "POST":
                st.comments.append({"repo": full, "number": int(mi.group(1)), "body": b.get("body", "")})
                return self._json(201, {"html_url": f"{st.base}/ghweb/{full}/pull/{mi.group(1)}#c{len(st.comments)}"})
            if rest == "/releases":
                return self._json(200, st.releases.get(full, []))
            return self._json(404, {"message": "Not Found"})

        def _new_pr(self, full, head, title):
            prs = st.pulls.setdefault(full, [])
            n = len(prs) + 1
            sha = self._git(full, "rev-parse", head)
            pr = {"number": n, "title": title, "state": "open", "html_url": f"{st.base}/ghweb/{full}/pull/{n}",
                  "head": {"ref": head, "sha": sha}, "user": {"login": LOGIN}}
            prs.append(pr)
            return pr

        # ---- Netlify --------------------------------------------------------------------
        def _netlify(self, method, path, body):
            b = json.loads(body or b"{}") if body and method != "PUT" else {}
            if path == "/user":
                return self._json(200, {"email": "ada@example.com", "full_name": "Ada", "slug": "ada"})
            if path == "/sites" and method == "POST":
                name = b.get("name") or "site"
                if any(s["name"] == name for s in st.sites.values()):
                    return self._json(422, {"message": "subdomain must be unique"})
                sid = secrets.token_hex(8)
                st.sites[sid] = {"name": name, "url": f"{st.base}/site/live-{sid}/", "live": None}
                return self._json(201, {"id": sid, "name": name, "ssl_url": st.sites[sid]["url"],
                                        "admin_url": f"{st.base}/netlify-admin/{name}"})
            ms = re.fullmatch(r"/sites/([0-9a-f]+)/deploys", path)
            if ms and method == "POST":
                sid = ms.group(1)
                if sid not in st.sites:
                    return self._json(404, {"message": "Not Found"})
                did = secrets.token_hex(8)
                files = dict(b.get("files") or {})
                blobs = {}
                for d in st.deploys.values():
                    blobs.update(d["blobs"])
                need = sorted({sha for sha in files.values() if sha not in blobs})
                st.deploys[did] = {"site": sid, "files": files, "blobs": {s: blobs[s] for s in files.values() if s in blobs},
                                   "state": "uploading" if need else "ready", "draft": bool(b.get("draft"))}
                if not need:
                    self._finish(did)
                return self._json(200, {"id": did, "required": need, "state": st.deploys[did]["state"]})
            mf = re.fullmatch(r"/deploys/([0-9a-f]+)/files(/.+)", path)
            if mf and method == "PUT":
                d = st.deploys[mf.group(1)]
                d["blobs"][hashlib.sha1(body).hexdigest()] = body
                if all(sha in d["blobs"] for sha in d["files"].values()):
                    self._finish(mf.group(1))
                return self._json(200, {"path": mf.group(2)})
            md = re.fullmatch(r"/deploys/([0-9a-f]+)", path)
            if md and method == "GET":
                did = md.group(1)
                d = st.deploys[did]
                site = st.sites[d["site"]]
                return self._json(200, {"id": did, "state": d["state"], "deploy_ssl_url": f"{st.base}/site/{did}/",
                                        "ssl_url": site["url"]})
            return self._json(404, {"message": "Not Found"})

        def _finish(self, did):
            d = st.deploys[did]
            d["state"] = "ready"
            if not d["draft"]:
                st.sites[d["site"]]["live"] = did

        def _site(self, path):
            m = re.fullmatch(r"/site/(live-)?([0-9a-f]+)/(.*)", path)
            if not m:
                return self._json(404, {})
            did = st.sites.get(m.group(2), {}).get("live") if m.group(1) else m.group(2)
            d = st.deploys.get(did or "")
            if not d:
                return self._json(404, {"message": "nothing deployed here yet"})
            rel = "/" + (m.group(3) or "index.html")
            sha = d["files"].get(rel) or d["files"].get(rel.rstrip("/") + "/index.html")
            if not sha:
                return self._json(404, {"message": "Not Found"})
            data = d["blobs"][sha]
            ctype = {"html": "text/html", "css": "text/css", "js": "application/javascript"}.get(
                rel.rsplit(".", 1)[-1], "application/octet-stream")
            self.send_response(200)
            self.send_header("Content-Type", ctype + "; charset=utf-8")
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)

        # ---- Supabase -------------------------------------------------------------------
        def _supabase(self, method, path, q, body):
            if path == "/v1/organizations":
                return self._json(200, [{"id": "org-ada", "name": "Ada's org"}])
            if path == "/v1/projects" and method == "GET":
                return self._json(200, [{"id": r, "name": p["name"], "region": "us-east-1", "status": "ACTIVE_HEALTHY"}
                                        for r, p in st.sb.items()])
            if path == "/v1/projects" and method == "POST":
                b = json.loads(body)
                ref = "".join(secrets.choice("abcdefghijklmnopqrst") for _ in range(20))
                st.sb[ref] = {"name": b["name"], "applied": [], "queries": [], "functions": [], "made": time.time()}
                return self._json(201, {"id": ref, "name": b["name"], "status": "COMING_UP"})
            m = re.fullmatch(r"/v1/projects/([a-z0-9]+)(/.*)?", path)
            if not m or m.group(1) not in st.sb:
                return self._json(404, {"message": "Not Found"})
            ref, rest = m.group(1), m.group(2) or ""
            p = st.sb[ref]
            if rest == "":
                return self._json(200, {"id": ref, "name": p["name"], "status": "ACTIVE_HEALTHY"})
            if rest == "/api-keys":
                return self._json(200, [{"name": "anon", "api_key": "anon-" + ref},
                                        {"name": "service_role", "api_key": "never-fetched"}])
            if rest == "/database/query":
                sql = json.loads(body)["query"]
                p["queries"].append(sql)
                if "select name from public.bento_migrations" in sql:
                    return self._json(200, [{"name": n} for n in p["applied"]])
                if "FAIL_HERE" in sql:
                    return self._json(400, {"message": "syntax error at or near \"FAIL_HERE\""})
                for n in re.findall(r"insert into public\.bento_migrations\(name\) values \('([^']+)'\)", sql):
                    p["applied"].append(n)
                return self._json(201, [])
            if rest.startswith("/functions/deploy"):
                p["functions"].append((q.get("slug") or [""])[0])
                return self._json(201, {"slug": (q.get("slug") or [""])[0], "status": "ACTIVE"})
            return self._json(404, {"message": "Not Found"})

        # ---- test hooks -----------------------------------------------------------------
        def _test(self, path, body):
            b = json.loads(body or b"{}") if body else {}
            if path == "/_test/approve":
                for d in st.devices.values():
                    d["approved"] = True
                return self._json(200, {"ok": True})
            if path == "/_test/pr":
                return self._json(200, self._new_pr(b["repo"], b["head"], b.get("title", "A change")))
            if path == "/_test/release":
                rels = st.releases.setdefault(b["repo"], [])
                rid = len(rels) + 100
                rels.insert(0, {"id": rid, "tag_name": b.get("tag", "v0.1.0"), "name": b.get("name", ""),
                                "draft": False, "html_url": f"{st.base}/ghweb/{b['repo']}/releases/{rid}"})
                return self._json(200, {"id": rid})
            if path == "/_test/state":
                return self._json(200, {"repos": list(st.repos), "comments": st.comments,
                                        "sites": st.sites, "sb": {r: {k: v for k, v in p.items() if k != "made"}
                                                                  for r, p in st.sb.items()},
                                        "deploys": {k: {"site": v["site"], "draft": v["draft"], "state": v["state"],
                                                        "files": sorted(v["files"])} for k, v in st.deploys.items()}})
            return self._json(404, {})
    return H


def serve(port: int, git_root) -> tuple[ThreadingHTTPServer, State]:
    st = State(Path(git_root))
    srv = ThreadingHTTPServer(("127.0.0.1", port), make_handler(st))
    st.base = f"http://127.0.0.1:{srv.server_address[1]}"
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    return srv, st


def env(port: int, git_root) -> dict:
    base = f"http://127.0.0.1:{port}"
    return {"AGENTOS_GITHUB_API": base + "/gh", "AGENTOS_GITHUB_WEB": base + "/ghweb",
            "AGENTOS_GITHUB_GIT": f"file://{Path(git_root)}", "AGENTOS_NETLIFY_API": base + "/netlify/api/v1",
            "AGENTOS_SUPABASE_API": base + "/supabase", "AGENTOS_SUPABASE_PROJECT_URL": base + "/sbproj/{ref}",
            "AGENTOS_GITHUB_CLIENT_ID": "Ov23standin00"}


if __name__ == "__main__":
    srv, _ = serve(int(sys.argv[1]), sys.argv[2])
    print(f"stand-in on {srv.server_address[1]}", flush=True)
    while True:
        time.sleep(3600)
