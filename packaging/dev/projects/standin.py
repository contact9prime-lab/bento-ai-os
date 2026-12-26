"""A stand-in GitHub on one port, for the tests and the screenshots.

Paths keep the real services' shapes under a prefix per service:

    /gh/...          GitHub's REST API          AGENTOS_GITHUB_API=http://127.0.0.1:PORT/gh
    /ghweb/login/... GitHub's device sign-in    AGENTOS_GITHUB_WEB=http://127.0.0.1:PORT/ghweb

Repositories are bare git repositories under GIT_ROOT (AGENTOS_GITHUB_GIT=file://GIT_ROOT), so a
push from Bento is a real git push. It has GitHub's app pages too, as plain pages with one button each: make an app
from a manifest, authorize it, choose its repositories. An app's token lasts `TOKEN_S` and is renewed once per refresh token. Tokens: any token starting "ok-" is accepted, as user "ada".
`/_test/...` lets a test open a pull request, publish a release or approve a device code.

Standard library only. `python standin.py PORT GIT_ROOT` runs it alone.
"""

from __future__ import annotations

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
TOKEN_S = 8 * 3600


class State:
    def __init__(self, git_root: Path):
        self.git_root = Path(git_root)
        self.git_root.mkdir(parents=True, exist_ok=True)
        self.repos: dict = {}           # full -> {private, description}
        self.pulls: dict = {}           # full -> [pr]
        self.releases: dict = {}        # full -> [release]
        self.comments: list = []
        self.devices: dict = {}         # device_code -> {user_code, approved}
        self.log: list = []
        self.apps: dict = {}            # client_id -> {slug, secret, back, setup, permissions}
        self.codes: dict = {}           # one-use code -> ("app"|"user", client_id)
        self.refresh: dict = {}         # refresh token -> client_id, used once
        self.live: set = set()          # app tokens that still work
        self.installs: dict = {}        # slug -> "all" or [repositories]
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
            t = a.removeprefix("Bearer ")
            return t in st.live if t.startswith("ghu_") else a.startswith("Bearer ok-")

        def _app(self) -> str:
            """The app this call's token is for ('' for a token or an OAuth sign-in)."""
            t = (self.headers.get("Authorization") or "").removeprefix("Bearer ")
            return t.split("_")[1] if t.startswith("ghu_") else ""

        def _reach(self, full) -> bool:
            a = self._app()
            got = st.installs.get(a)
            return not a or got == "all" or full in (got or [])

        def _tokens(self, cid) -> dict:
            slug = st.apps[cid]["slug"]
            t, f = f"ghu_{slug}_{secrets.token_hex(6)}", f"ghr_{secrets.token_hex(12)}"
            st.live.add(t)
            st.refresh[f] = cid
            return {"access_token": t, "refresh_token": f, "expires_in": TOKEN_S, "refresh_token_expires_in": 15897600, "token_type": "bearer", "scope": ""}

        def _page(self, title, words, button, action, fields="", method="get"):
            body = f"""<!doctype html><meta charset=utf-8><title>{title}</title><body style="font:16px/1.5 system-ui;background:#f6f8fa;color:#1f2328;margin:0">
<div style="background:#24292f;color:#fff;padding:14px 24px;font-weight:600">GitHub (stand-in)</div><form method={method} action="{action}" style="max-width:520px;margin:48px auto;background:#fff;border:1px solid #d0d7de;
border-radius:10px;padding:28px"><h1 style="font-size:22px;margin:0 0 8px">{title}</h1><p>{words}</p>{fields}<button id=go style="background:#1f883d;color:#fff;border:0;border-radius:8px;padding:10px 18px;font:600 15px system-ui">{button}</button></form>""".encode()
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def _to(self, url):
            self.send_response(302)
            self.send_header("Location", url)
            self.send_header("Content-Length", "0")
            self.end_headers()

        def _apps(self, method, path, q, body) -> bool:
            """GitHub's own pages for an app. True when this was one of them."""
            one = lambda k: (q.get(k) or [""])[0]                                    # noqa: E731
            if path == "/ghweb/settings/apps/new" and method == "POST":
                m = json.loads(parse_qs(body.decode())["manifest"][0])
                assert m["url"] and m["redirect_url"] and m["default_permissions"]["contents"] == "write"
                slug = re.sub(r"[^a-z0-9]+", "-", m["name"].lower()).strip("-")
                cid = "Iv23" + secrets.token_hex(8)
                st.apps[cid] = {"slug": slug, "secret": "made-" + secrets.token_hex(8), "back": m["callback_urls"], "setup": m["setup_url"], "name": m["name"], "public": m["public"]}
                code = secrets.token_hex(12)
                st.codes[code] = ("app", cid)
                self._page("Create GitHub App", f"<b>{m['name']}</b> may read and change the repositories you choose.", "Create GitHub App", st.base + "/ghweb/made",
                           f'<input type=hidden name=to value="{m["redirect_url"]}"><input type=hidden name=code value="{code}"><input type=hidden name=state value="{one("state")}">')
            elif path == "/ghweb/made":
                self._to(f"{one('to')}?code={one('code')}&state={one('state')}")
            elif path == "/ghweb/login/oauth/authorize":
                a = st.apps.get(one("client_id"))
                if not a or one("redirect_uri") not in a["back"]:
                    self._json(400, {"message": "The redirect_uri is not associated with this application."})
                    return True
                code = secrets.token_hex(12)
                st.codes[code] = ("user", one("client_id"))
                self._page("Authorize", f"<b>{a['name']}</b> would like to know who you are.", "Authorize", st.base + "/ghweb/made",
                           f'<input type=hidden name=to value="{one("redirect_uri")}"><input type=hidden name=code value="{code}"><input type=hidden name=state value="{one("state")}">')
            elif re.fullmatch(r"/ghweb/apps/[a-z0-9-]+/installations/new", path):
                slug = path.split("/")[3]
                rows = "".join(f'<label style="display:block"><input type=checkbox name=repo value="{f}"> {f}</label>' for f in st.repos)
                self._page("Install", "Choose what it may use.", "Install", st.base + "/ghweb/installed", f'<input type=hidden name=slug value="{slug}">'
                           f'<label style="display:block"><input type=radio name=all value=1 checked> All repositories</label><label style="display:block"><input type=radio name=all value=0> Only select repositories</label>{rows}<br>')
            elif path == "/ghweb/installed":
                st.installs[one("slug")] = "all" if one("all") == "1" else q.get("repo") or []
                a = next(x for x in st.apps.values() if x["slug"] == one("slug"))
                self._to(f"{a['setup']}?installation_id=7&setup_action=install")
            elif m2 := re.fullmatch(r"/gh/app-manifests/(\w+)/conversions", path):
                kind, cid = st.codes.pop(m2.group(1), ("", ""))
                if kind != "app":
                    self._json(404, {"message": "Not Found"})
                    return True
                a = st.apps[cid]
                self._json(201, {"id": 1, "slug": a["slug"], "name": a["name"], "client_id": cid, "client_secret": a["secret"], "pem": "not kept", "html_url": f"{st.base}/ghweb/apps/{a['slug']}"})
            else:
                return False
            return True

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
                if self._apps(method, path, q, body):
                    return None
                if path.startswith("/_test/"):
                    return self._test(path, body)
                if path.startswith("/ghweb/"):
                    return self._device(path, body)
                if path.startswith("/gh/"):
                    if not self._authed():
                        return self._json(401, {"message": "Bad credentials"})
                    return self._github(method, path[3:], q, body)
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
            if path == "/ghweb/login/oauth/access_token" and (f.get("refresh_token") or f.get("code")):
                one = lambda k: (f.get(k) or [""])[0]                                # noqa: E731
                cid = one("client_id")
                if cid in st.apps and one("client_secret") != st.apps[cid]["secret"] and not st.apps[cid].get("code_only"):
                    return self._json(200, {"error": "incorrect_client_credentials", "error_description": "The client_id and/or client_secret passed are incorrect."})
                if one("refresh_token"):
                    if st.refresh.pop(one("refresh_token"), "") != cid:
                        return self._json(200, {"error": "bad_refresh_token", "error_description": "The refresh token passed is incorrect or expired."})
                    st.live.clear()                      # renewing ends the token before it
                    return self._json(200, self._tokens(cid))
                if st.codes.pop(one("code"), None) != ("user", cid):
                    return self._json(200, {"error": "bad_verification_code", "error_description": "The code passed is incorrect or expired."})
                return self._json(200, self._tokens(cid))
            if path == "/ghweb/login/oauth/access_token":
                d = st.devices.get((f.get("device_code") or [""])[0])
                if not d:
                    return self._json(200, {"error": "expired_token"})
                if not d["approved"]:
                    return self._json(200, {"error": "authorization_pending"})
                if (cid := (f.get("client_id") or [""])[0]) in st.apps:
                    return self._json(200, self._tokens(cid))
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
            if path == "/user/installations":
                a, got = self._app(), st.installs.get(self._app())
                return self._json(200, {"total_count": int(got is not None), "installations": [] if got is None else [
                    {"id": 7, "account": {"login": LOGIN}, "app_slug": a, "repository_selection": "all" if got == "all" else "selected",
                     "html_url": f"{st.base}/ghweb/settings/installations/7", "suspended_at": None}]})
            if path == "/user/installations/7/repositories":
                return self._json(200, {"repositories": [self._repo(f) for f in st.repos if self._reach(f)]})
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
            if not self._reach(full):
                return self._json(403, {"message": "Resource not accessible by integration"})
            if rest == "/contents/":
                return self._json(404, {"message": "This repository is empty."})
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
                                        "pulls": {k: len(v) for k, v in st.pulls.items()}})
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
            "AGENTOS_GITHUB_GIT": f"file://{Path(git_root)}", "AGENTOS_GITHUB_CLIENT_ID": "Ov23standin00"}


if __name__ == "__main__":
    srv, _ = serve(int(sys.argv[1]), sys.argv[2])
    print(f"stand-in on {srv.server_address[1]}", flush=True)
    while True:
        time.sleep(3600)
