# ruff: noqa  -- a test stand-in
"""A stand-in for Railway, stdlib only: its sign-in and the part of its API a deploy uses.

Written from Railway's own docs and its published schema (December 2026), with the real
paths, so agentos/railway.py is pointed at it by AGENTOS_RAILWAY_BASE and nothing else
changes. What it holds a caller to, because Railway does:

  * a client is registered first (`POST /oauth/register`), public, with its redirect address
  * `/oauth/auth` wants that exact redirect and a PKCE challenge; it "signs in" at once and
    sends the browser back with a code (`?deny=1` on the stand-in refuses instead)
  * a code works once, and only with the verifier that matches the challenge
  * a refresh token is rotated, and presenting an old one revokes the sign-in
  * the API wants the bearer token; a free workspace holds ONE project
  * a service deploys when it is connected to its source, and moves through Railway's own
    words: BUILDING, DEPLOYING, SUCCESS (or FAILED when the stand-in is told to)

    python fake_railway.py PORT            # serve on loopback

Imported by tests/test_railway_deploy.py and packaging/dev/railway/run.py, which pass
`on_start(variables)` to start a real Bento as "the cloud machine".
"""
import base64
import hashlib
import json
import re
import secrets
import sys
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlencode, urlsplit

WHO = {"sub": "user_standin", "email": "ada@example.com", "name": "Ada"}
WORKSPACE = {"id": "ws_standin", "name": "Ada's workspace"}


class FakeRailway:
    def __init__(self, port=0, *, on_start=None, build_polls=2, fail=False, domain="", access_ttl=3600,
                 repo_access=True, role="admin", templates=None, template_refuses=False):
        self.on_start, self.build_polls, self.fail = on_start, build_polls, fail
        self.domain, self.access_ttl = domain, access_ttl
        # measured on a real account (2026-12-11): a sign-in with no GitHub link may not build a
        # repository, even a public one, and a workspace member may not delete a project
        self.repo_access, self.scopes, self.caller = repo_access, {}, ""
        # Railway caps a token at the person's role in the workspace, whatever was asked for
        self.role = role
        # published templates by code, in Railway's serialized shape: {code: (id, config)}
        self.templates, self.template_refuses = dict(templates or {}), template_refuses
        self.clients, self.codes, self.access, self.refresh = {}, {}, {}, {}
        self.revoked = False
        self.projects, self.log, self.deny = {}, [], False
        self.lock = threading.Lock()
        me = self

        class H(BaseHTTPRequestHandler):
            def log_message(self, *a):
                pass

            def _send(self, status, body=b"", ctype="application/json", headers=None):
                if isinstance(body, (dict, list)):
                    body = json.dumps(body).encode()
                self.send_response(status)
                self.send_header("Content-Type", ctype)
                self.send_header("Content-Length", str(len(body)))
                for k, v in (headers or {}).items():
                    self.send_header(k, v)
                self.end_headers()
                self.wfile.write(body)

            def _body(self):
                n = int(self.headers.get("Content-Length") or 0)
                return self.rfile.read(n) if n else b""

            def do_GET(self):
                u = urlsplit(self.path)
                q = {k: v[0] for k, v in parse_qs(u.query).items()}
                me.log.append(("GET", u.path, q))
                if u.path == "/oauth/auth":
                    return self._send(*me.auth(q))
                if u.path == "/oauth/me":
                    if not me.bearer(self.headers):
                        return self._send(401, {"error": "invalid_token"})
                    return self._send(200, WHO)
                if u.path == "/_state":
                    return self._send(200, {"projects": me.projects, "clients": list(me.clients)})
                self._send(404, {"error": "not_found"})

            def do_DELETE(self):
                u = urlsplit(self.path)
                me.log.append(("DELETE", u.path, {}))
                m = re.match(r"/oauth/register/(.+)$", u.path)
                if m and m.group(1) in me.clients:
                    cl = me.clients[m.group(1)]
                    if self.headers.get("Authorization") == f"Bearer {cl['reg']}":
                        del me.clients[m.group(1)]
                        return self._send(204)
                    return self._send(401, {"error": "invalid_token"})
                self._send(404, {"error": "not_found"})

            def do_POST(self):
                u = urlsplit(self.path)
                raw = self._body()
                if u.path == "/oauth/register":
                    body = json.loads(raw or b"{}")
                    me.log.append(("POST", u.path, body))
                    return self._send(*me.register(body, self.headers.get("Host", "")))
                if u.path == "/oauth/token":
                    form = {k: v[0] for k, v in parse_qs(raw.decode()).items()}
                    me.log.append(("POST", u.path, {k: v for k, v in form.items()
                                                    if k in ("grant_type", "client_id", "redirect_uri")}))
                    return self._send(*me.token(form, self.headers))
                if u.path == "/graphql/v2":
                    body = json.loads(raw or b"{}")
                    if not me.bearer(self.headers):
                        me.log.append(("POST", u.path, {"refused": "no token"}))
                        return self._send(200, {"errors": [{"message": "Not Authorized"}]})
                    me.caller = (self.headers.get("Authorization") or "").removeprefix("Bearer ").strip()
                    return self._send(200, me.graphql(body.get("query") or "", body.get("variables") or {}))
                self._send(404, {"error": "not_found"})

        self.httpd = ThreadingHTTPServer(("127.0.0.1", port), H)
        self.port = self.httpd.server_address[1]
        self.base = f"http://127.0.0.1:{self.port}"

    def start(self):
        threading.Thread(target=self.httpd.serve_forever, daemon=True).start()
        return self

    def stop(self):
        self.httpd.shutdown()
        self.httpd.server_close()

    # ---- sign-in ----------------------------------------------------------------------

    def register(self, body, host):
        if body.get("token_endpoint_auth_method") != "none" or not body.get("redirect_uris"):
            return 400, {"error": "invalid_client_metadata"}
        for uri in body["redirect_uris"]:
            u = urlsplit(uri)
            if u.scheme == "http" and u.hostname not in ("127.0.0.1", "localhost", "::1"):
                # Railway's own words, measured
                return 400, {"error": "invalid_redirect_uri",
                             "error_description": "redirect_uris for native clients using http can only use loopback addresses"}
        if "urn:ietf:params:oauth:grant-type:device_code" in (body.get("grant_types") or []):
            # measured on the real one: a registered client may not use the device grant
            pass
        cid = "rlwy_oaci_" + secrets.token_hex(8)
        reg = secrets.token_urlsafe(16)
        self.clients[cid] = {"redirects": list(body["redirect_uris"]), "reg": reg,
                             "name": body.get("client_name") or ""}
        return 201, {"client_id": cid, "client_name": body.get("client_name"),
                     "redirect_uris": body["redirect_uris"], "token_endpoint_auth_method": "none",
                     "registration_access_token": reg,
                     "registration_client_uri": f"{self.base}/oauth/register/{cid}"}

    def auth(self, q):
        cl = self.clients.get(q.get("client_id") or "")
        if not cl:
            return 400, {"error": "invalid_client"}
        if q.get("redirect_uri") not in cl["redirects"]:
            return 400, {"error": "invalid_redirect_uri"}
        if q.get("response_type") != "code" or q.get("code_challenge_method") != "S256" \
                or not q.get("code_challenge"):
            return 400, {"error": "invalid_request", "error_description": "PKCE is required"}
        back = {"state": q.get("state") or "", "iss": self.base}
        if self.deny or q.get("deny"):
            back["error"] = "access_denied"
        else:
            code = secrets.token_urlsafe(16)
            self.codes[code] = {"client": q["client_id"], "redirect": q["redirect_uri"],
                                "challenge": q["code_challenge"], "scope": q.get("scope") or "",
                                "offline": "offline_access" in (q.get("scope") or "")
                                           and q.get("prompt") == "consent"}
            back["code"] = code
        return 302, b"", "text/plain", {"Location": q["redirect_uri"] + "?" + urlencode(back)}

    def _issue(self, client, scope, offline):
        if self.role != "admin":
            scope = scope.replace("workspace:admin", "workspace:" + self.role)
        a = secrets.token_urlsafe(24)
        self.access[a] = time.time() + self.access_ttl
        self.scopes[a] = scope
        out = {"access_token": a, "expires_in": self.access_ttl, "token_type": "Bearer", "scope": scope,
               "id_token": "x.y.z"}
        if offline:
            r = secrets.token_urlsafe(24)
            self.refresh[r] = {"client": client, "scope": scope, "live": True}
            out["refresh_token"] = r
        return out

    def token(self, form, headers):
        if headers.get("Authorization") or form.get("client_secret"):
            return 401, {"error": "invalid_client", "error_description": "a public client sends no secret"}
        if form.get("grant_type") == "authorization_code":
            c = self.codes.pop(form.get("code") or "", None)
            if not c:
                return 400, {"error": "invalid_grant", "error_description": "code already used or expired"}
            want = base64.urlsafe_b64encode(hashlib.sha256((form.get("code_verifier") or "").encode())
                                            .digest()).rstrip(b"=").decode()
            if want != c["challenge"] or form.get("client_id") != c["client"] \
                    or form.get("redirect_uri") != c["redirect"]:
                return 400, {"error": "invalid_grant", "error_description": "PKCE verification failed"}
            self.revoked = False
            return 200, self._issue(c["client"], c["scope"], c["offline"])
        if form.get("grant_type") == "refresh_token":
            r = self.refresh.get(form.get("refresh_token") or "")
            if not r or self.revoked:
                return 400, {"error": "invalid_grant"}
            if not r["live"]:                    # an old, rotated one: the whole sign-in goes
                self.revoked = True
                self.access.clear()
                return 400, {"error": "invalid_grant", "error_description": "refresh token reuse"}
            r["live"] = False
            return 200, self._issue(r["client"], r["scope"], True)
        return 400, {"error": "unsupported_grant_type"}

    def bearer(self, headers):
        t = (headers.get("Authorization") or "").removeprefix("Bearer ").strip()
        return bool(t) and not self.revoked and self.access.get(t, 0) > time.time()

    # ---- the API ----------------------------------------------------------------------

    def graphql(self, query, v):
        m = re.search(r"\{\s*([A-Za-z0-9_]+)", query)
        op = m.group(1) if m else ""
        self.log.append(("GQL", op, json.loads(json.dumps(v))))
        fn = getattr(self, "q_" + op, None)
        if not fn:
            return {"errors": [{"message": f"Cannot query field \"{op}\""}]}
        with self.lock:
            try:
                return {"data": {op: fn(v)}}
            except ValueError as e:
                return {"errors": [{"message": str(e)}]}

    def q_me(self, v):
        return {"workspaces": [WORKSPACE]}

    def q_projectCreate(self, v):
        i = v["input"]
        if i.get("workspaceId") != WORKSPACE["id"]:
            raise ValueError("Not Authorized")
        if any(not p.get("deleted") for p in self.projects.values()):
            raise ValueError("Free plan workspaces are limited to 1 project")
        pid = "proj_" + secrets.token_hex(4)
        env = "env_" + secrets.token_hex(4)
        self.projects[pid] = {"id": pid, "name": i.get("name"), "env": env, "services": {}, "volumes": []}
        return {"id": pid, "name": i.get("name"), "baseEnvironmentId": env,
                "environments": {"edges": [{"node": {"id": env, "name": "production"}}]}}

    def _project(self, pid):
        p = self.projects.get(pid)
        if not p or p.get("deleted"):
            raise ValueError("Project not found")
        return p

    def _service(self, sid):
        for p in self.projects.values():
            if sid in p["services"] and not p.get("deleted"):
                return p, p["services"][sid]
        raise ValueError("Service not found")

    def q_serviceCreate(self, v):
        i = v["input"]
        p = self._project(i["projectId"])
        if len(p["services"]) >= 3:
            raise ValueError("Free plan projects are limited to 3 services")
        sid = "svc_" + secrets.token_hex(4)
        p["services"][sid] = {"id": sid, "name": i.get("name"), "variables": dict(i.get("variables") or {}),
                              "source": i.get("source") or {}, "deployments": [], "instance": {},
                              "domain": ""}
        return {"id": sid, "name": i.get("name")}

    def q_volumeCreate(self, v):
        i = v["input"]
        p = self._project(i["projectId"])
        if p["volumes"]:
            raise ValueError("Free plan projects are limited to 1 volume")
        p["volumes"].append({"service": i.get("serviceId"), "mount": i["mountPath"]})
        return {"id": "vol_" + secrets.token_hex(4), "name": "bento-volume"}

    def q_serviceInstanceUpdate(self, v):
        _, s = self._service(v["serviceId"])
        s["instance"].update(v.get("input") or {})
        return True

    def q_serviceDomainCreate(self, v):
        i = v["input"]
        _, s = self._service(i["serviceId"])
        s["domain"] = self.domain or f"bento-production-{secrets.token_hex(2)}.up.railway.app"
        return {"id": "dom_" + secrets.token_hex(4), "domain": s["domain"]}

    def q_serviceConnect(self, v):
        _, s = self._service(v["id"])
        if (v.get("input") or {}).get("repo") and not self.repo_access:
            raise ValueError("User does not have access to the repo")
        s["source"] = dict(v.get("input") or {})
        self._deploy(s)
        return {"id": s["id"]}

    def q_serviceInstanceDeployV2(self, v):
        _, s = self._service(v["serviceId"])
        return self._deploy(s)

    def _deploy(self, s):
        did = "dep_" + secrets.token_hex(4)
        s["deployments"].insert(0, {"id": did, "polls": 0, "status": "BUILDING", "started": False})
        return did

    def q_deployments(self, v):
        i = v["input"]
        _, s = self._service(i["serviceId"])
        if not s["deployments"]:
            return {"edges": []}
        d = s["deployments"][0]
        d["polls"] += 1
        if d["polls"] > self.build_polls and d["status"] in ("BUILDING", "DEPLOYING"):
            if self.fail:
                d["status"] = "FAILED"
            elif d["status"] == "BUILDING":
                d["status"] = "DEPLOYING"
            else:
                d["status"] = "SUCCESS"
        if d["status"] == "DEPLOYING" and not d["started"]:
            d["started"] = True
            if self.on_start:                      # "the cloud machine" starts with what it was given
                self.on_start(dict(s["variables"]))
        return {"edges": [{"node": {"id": d["id"], "status": d["status"], "createdAt": "2026-12-09T00:00:00Z"}}]}

    def q_variableDelete(self, v):
        i = v["input"]
        _, s = self._service(i["serviceId"])
        s["variables"].pop(i["name"], None)
        return True

    def q_project(self, v):
        p = self._project(v["id"])               # "Project not found" once deleted
        return {"id": p["id"], "name": p.get("name"),
                "services": {"edges": [{"node": {"id": s["id"], "name": s["name"]}} for s in p["services"].values()]}}

    def q_template(self, v):
        t = self.templates.get(v.get("code") or "")
        if not t:
            raise ValueError("Template not found")
        return {"id": t[0], "code": v["code"], "serializedConfig": t[1]}

    def q_templateDeployV2(self, v):
        i = v["input"]
        if self.template_refuses:
            raise ValueError("Problem processing request")
        if not any(t[0] == i.get("templateId") for t in self.templates.values()):
            raise ValueError("Template not found")
        p = self._project(i["projectId"])
        for key, svc in (i["serializedConfig"].get("services") or {}).items():
            sid = "svc_" + secrets.token_hex(4)
            variables = {k: var["value"] for k, var in (svc.get("variables") or {}).items() if "value" in var}
            p["services"][sid] = {"id": sid, "name": svc.get("name"), "variables": variables,
                                  "source": dict(svc.get("source") or {}), "deployments": [],
                                  "instance": dict(svc.get("deploy") or {}), "domain": ""}
            for m in (svc.get("volumeMounts") or {}).values():
                p["volumes"].append({"service": sid, "mount": m["mountPath"]})
            if (svc.get("networking") or {}).get("serviceDomains"):
                p["services"][sid]["domain"] = self.domain or f"bento-production-{secrets.token_hex(2)}.up.railway.app"
            self._deploy(p["services"][sid])
        return {"projectId": p["id"], "workflowId": "wf_" + secrets.token_hex(4)}

    def q_domains(self, v):
        _, s = self._service(v["serviceId"])
        return {"serviceDomains": [{"domain": s["domain"]}] if s["domain"] else [], "customDomains": []}

    def q_variableUpsert(self, v):
        i = v["input"]
        _, s = self._service(i["serviceId"])
        s["variables"][i["name"]] = i["value"]
        return True

    def q_projectDelete(self, v):
        if "workspace:admin" not in (self.scopes.get(self.caller, "") or "").split():
            raise ValueError("Not Authorized")
        self._project(v["id"])["deleted"] = True
        return True


if __name__ == "__main__":
    f = FakeRailway(int(sys.argv[1]) if len(sys.argv) > 1 else 8431).start()
    print(f"stand-in Railway on {f.base}", flush=True)
    try:
        while True:
            time.sleep(3600)
    except KeyboardInterrupt:
        pass
