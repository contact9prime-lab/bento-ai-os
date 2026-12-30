"""Signing in to a tool service from a page that is not at 127.0.0.1, live.

    python packaging/dev/ways-mcp/comes_back.py OUT_DIR [TREE]

A machine with an account, a real `bento serve` and a stand-in service with a real sign-in (discovery, registration, PKCE, code,
token). The person is on http://localhost, on this machine's network address, or signed out in between; the service sends the browser
back to http://127.0.0.1 as it was told to. TREE is the code to run (an older one shows the page this was reported with)."""
import asyncio
import base64
import hashlib
import json
import os
import re
import secrets
import shutil
import socket
import subprocess
import sys
import threading
import time
import urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlencode, urlsplit

HERE = Path(__file__).resolve().parents[3]
OUT, TREE = Path(sys.argv[1]).resolve(), Path(sys.argv[2] if len(sys.argv) > 2 else HERE).resolve()
PORT, PY, PASS = int(os.environ.get("KIT_PORT") or 19880), os.environ.get("BENTO_PY", sys.executable), "ada-password-1"
found: list[str] = []


def check(ok, what):
    print(("  ok   " if ok else "  FAIL ") + what, flush=True)
    if not ok:
        found.append(what)


class Service(BaseHTTPRequestHandler):
    """One address that is the tools, the sign-in page and the token door."""
    codes: dict = {}
    good: set = set()

    def log_message(self, *a):
        pass

    def say(self, code, body=None, kind="application/json", **heads):
        raw = body.encode() if isinstance(body, str) else b"" if body is None else json.dumps(body).encode()
        self.send_response(code)
        for k, v in {"Content-Type": kind, "Content-Length": str(len(raw)), **{k.replace("_", "-"): v for k, v in heads.items()}}.items():
            self.send_header(k, v)
        self.end_headers()
        self.wfile.write(raw)

    def do_GET(self):
        me, u = f"http://127.0.0.1:{self.server.server_port}", urlsplit(self.path)
        q = {k: v[0] for k, v in parse_qs(u.query).items()}
        if u.path.startswith("/.well-known/oauth-protected-resource"):
            return self.say(200, {"resource": me + "/mcp", "authorization_servers": [me]})
        if u.path.startswith("/.well-known/oauth-authorization-server"):
            return self.say(200, {"issuer": me, "authorization_endpoint": me + "/ask", "token_endpoint": me + "/token", "registration_endpoint": me + "/register",
                                  "response_types_supported": ["code"], "grant_types_supported": ["authorization_code", "refresh_token"], "code_challenge_methods_supported": ["S256"]})
        if u.path == "/ask":
            code = secrets.token_urlsafe(12)
            self.codes[code] = (q["code_challenge"], q["redirect_uri"])
            back = q["redirect_uri"] + "?" + urlencode({"code": code, "state": q["state"]})
            return self.say(200, f'<title>Tuneroom</title><h1>Tuneroom</h1><a id=yes href="{back.replace("&", "&amp;")}">Allow Bento</a>', "text/html")
        self.say(405)

    def do_POST(self):
        raw = self.rfile.read(int(self.headers.get("Content-Length") or 0)).decode()
        if self.path == "/register":
            return self.say(201, {**json.loads(raw), "client_id": "bento-1", "token_endpoint_auth_method": "none"})
        if self.path == "/token":
            q = {k: v[0] for k, v in parse_qs(raw).items()}
            want, back = self.codes.pop(q.get("code", ""), ("", ""))
            got = base64.urlsafe_b64encode(hashlib.sha256(q.get("code_verifier", "").encode()).digest()).rstrip(b"=").decode()
            if not want or got != want or q.get("redirect_uri") != back:
                return self.say(400, {"error": "invalid_grant"})
            tok = secrets.token_urlsafe(12)
            self.good.add(tok)
            return self.say(200, {"access_token": tok, "token_type": "Bearer", "expires_in": 3600, "refresh_token": "r"})
        if (self.headers.get("Authorization") or "").replace("Bearer ", "") not in self.good:
            return self.say(401, {"error": "invalid_token"}, WWW_Authenticate=f'Bearer resource_metadata="http://127.0.0.1:{self.server.server_port}/.well-known/oauth-protected-resource/mcp"')
        m = json.loads(raw or "{}")
        if "id" not in m:
            return self.say(202)
        r = {"initialize": {"protocolVersion": (m.get("params") or {}).get("protocolVersion") or "2025-06-18", "capabilities": {"tools": {}}, "serverInfo": {"name": "tuneroom", "version": "1"}},
             "tools/list": {"tools": [{"name": "make_song", "description": "Make a song", "inputSchema": {"type": "object", "properties": {}}}]}}.get(m.get("method"), {})
        self.say(200, {"jsonrpc": "2.0", "id": m["id"], "result": r})


def my_address() -> str:
    try:
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
            s.connect(("192.0.2.1", 9))
            return s.getsockname()[0]
    except OSError:
        return ""


async def main():
    from playwright.async_api import async_playwright
    home = OUT / "home"
    shutil.rmtree(home, ignore_errors=True)
    (home / "work").mkdir(parents=True)
    svc = ThreadingHTTPServer(("127.0.0.1", 0), Service)
    threading.Thread(target=svc.serve_forever, daemon=True).start()
    env = {k: v for k, v in os.environ.items() if not k.startswith("AGENTOS_") and "PROXY" not in k.upper()}
    env.update(AGENTOS_HOME=str(home), HOME=str(home), AGENTOS_VAULT_KEYRING="0", PYTHONPATH=str(TREE), NO_PROXY="127.0.0.1,localhost")
    (home / "config.json").write_text(json.dumps({"port": PORT, "setup_complete": True, "permissions_migrated": True, "agent_name": "Bento", "workspace": str(home / "work"), "profile": "full",
                                                  "browser": {"auto": False}, "selfcheck": {"on": False}, "suggest": {"on": False}, "netwatch": {"mode": "off"}, "remote": {"enabled": True, "bind": "0.0.0.0"}}))
    make = ("from agentos import config, users; config.load_config(); u=users.create('ada','" + PASS + "',role='admin')\n"
            "with users.as_user(u['id']):\n c=users.cfg_for(u['id']); c['setup_complete']=True; c.setdefault('mcp_servers',{}).update({n:{'transport':'http','url':'http://127.0.0.1:%d/mcp','auth':'oauth','enabled':True} for n in ('one','two','three')}); users.save_user_cfg(u['id'],c)" % svc.server_port)
    got = subprocess.run([PY, "-c", make], cwd=TREE, env=env, capture_output=True, text=True)
    if got.returncode:
        raise SystemExit(got.stderr[-2000:])
    srv = subprocess.Popen([PY, "-m", "agentos", "serve", "--port", str(PORT), "--host", "0.0.0.0", "--no-browser"], cwd=TREE, env=env, stdout=(OUT / "server.log").open("w"), stderr=subprocess.STDOUT, start_new_session=True)
    try:
        for _ in range(160):
            try:
                urllib.request.build_opener(urllib.request.ProxyHandler({})).open(f"http://127.0.0.1:{PORT}/login", timeout=2)
                break
            except Exception:                                         # noqa: BLE001
                time.sleep(.25)
        async with async_playwright() as pw:
            b = await pw.chromium.launch(args=["--no-proxy-server"])

            async def signed_in(at):
                ctx = await b.new_context(viewport={"width": 1440, "height": 900})
                p = await ctx.new_page()
                await p.goto(f"{at}/login")
                await p.fill("#who", "ada")
                await p.fill("input[type=password]", PASS)
                await p.keyboard.press("Enter")
                await p.wait_for_function("()=>typeof mcpSignIn==='function'||/Keep|recovery/i.test(document.body.innerText)", timeout=30000)
                await p.goto(at)
                await p.wait_for_function("()=>typeof mcpSignIn==='function'", timeout=30000)
                await p.wait_for_timeout(1500)
                await p.evaluate("()=>{try{obClose()}catch(e){}}")
                return ctx, p

            async def through(p, ctx, name):
                async with ctx.expect_page() as pop:
                    await p.evaluate("n=>{mcpSignIn(n)}", name)
                t = await pop.value
                await t.wait_for_selector("#yes", timeout=20000)
                return t

            async def works(p, name):
                for _ in range(40):
                    d = await p.evaluate("async()=>(await fetch('/api/mcp')).json()")
                    s = next((x for x in d.get("servers", d if isinstance(d, list) else []) if x.get("name") == name), {})
                    if s.get("status") == "connected":
                        return True
                    await p.wait_for_timeout(250)
                return False

            for name, at, who in (("one", f"http://localhost:{PORT}", "localhost"), ("two", f"http://{my_address()}:{PORT}" if my_address() else "", "this machine's network address")):
                if not at:
                    print("  skip " + who)
                    continue
                ctx, p = await signed_in(at)
                live = await p.evaluate("()=>ws&&ws.readyState===1")      # some sandboxes refuse a live connection to their own address
                t = await through(p, ctx, name)
                if live and not await p.locator(".dlg-scrim").count():
                    await p.evaluate("n=>{mcpSignInPaste(n)}", name)
                    await p.wait_for_selector(".dlg-scrim .dlg-in", state="attached", timeout=5000)
                await t.click("#yes")
                await t.wait_for_load_state()
                await t.wait_for_timeout(600)
                await t.screenshot(path=str(OUT / f"back-{name}.png"))
                words = await t.locator("body").inner_text()
                check("Connected" in words and t.url.startswith(at), f"from {who}: {words[:80]!r} at {urlsplit(t.url).netloc}")
                check(await works(p, name), f"from {who}: its tools are here")
                if live:
                    await p.bring_to_front()
                    await p.wait_for_timeout(900)
                    check(await p.locator(".dlg-scrim").count() == 0, f"from {who}: the box that asked for the address has closed")
                await ctx.close()
            # signed out in between: Bento's own sign-in, then it finishes by itself
            ctx, p = await signed_in(f"http://localhost:{PORT}")
            t = await through(p, ctx, "three")
            await ctx.clear_cookies()
            await t.click("#yes")
            await t.wait_for_selector("input[type=password]", timeout=15000)
            await t.wait_for_timeout(600)
            await t.screenshot(path=str(OUT / "back-signed-out.png"))
            check("finish" in (await t.locator("body").inner_text()).lower(), "signed out in between: Bento's own sign-in page says what it is for")
            await t.fill("#who", "ada")
            await t.fill("input[type=password]", PASS)
            await t.keyboard.press("Enter")
            await t.wait_for_url(re.compile("/callback/three"), timeout=20000)
            await t.wait_for_timeout(600)
            check("Connected" in await t.locator("body").inner_text(), "and the sign-in finishes after it")
            # a stranger's browser, with a code of its own
            ctx2 = await b.new_context()
            s = await ctx2.new_page()
            await s.goto(f"http://127.0.0.1:{PORT}/api/mcp/oauth/callback/one?code=x&state=y")
            check("/login" in s.url and "Connected" not in await s.locator("body").inner_text(), "a browser nobody is signed in on finishes nothing")
            r = await s.request.get(f"http://127.0.0.1:{PORT}/api/mcp", max_redirects=0)
            check(r.status == 401, "and every other door is as shut as before")
            await b.close()
    finally:
        srv.terminate()
        try:
            srv.wait(20)
        except Exception:                                             # noqa: BLE001
            srv.kill()
    err = re.findall(r"Traceback.*", (OUT / "server.log").read_text())
    check(not err, f"no error in the server's log {err[:1] or ''}")
    print(json.dumps({"findings": found}, ensure_ascii=False))


if __name__ == "__main__":
    asyncio.run(main())
