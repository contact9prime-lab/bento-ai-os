"""The Store's Connectors, live: their own icons, one you can connect, signing in, its page, what it was used for, signing out.

    python packaging/dev/connectors/run.py OUT_DIR [TREE] [--phone]

A real `bento serve` and stand-in services with a real sign-in (ways-mcp/comes_back.py's), one of which ends a sign-in when told to.
The catalogue's addresses are pointed at them. ICONS is a folder of <site>.png|ico|svg, served as each site's own icon; a site with none
shows its lettered tile, as it would for a person."""
import asyncio
import importlib.util
import json
import os
import re
import shutil
import subprocess
import sys
import threading
import time
from http.server import ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlsplit

HERE = Path(__file__).resolve().parents[1]
PHONE = "--phone" in sys.argv
SIZE, argv = "phone" if PHONE else "desk", [a for a in sys.argv if a != "--phone"]
OUT, TREE = Path(argv[1]).resolve(), Path(argv[2] if len(argv) > 2 else HERE.parents[1]).resolve()
sys.argv = [sys.argv[0], str(OUT), str(TREE)]
_spec = importlib.util.spec_from_file_location("comes_back", HERE / "ways-mcp/comes_back.py")
cb = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(cb)
PORT, PY, check, found, ICONS = cb.PORT, cb.PY, cb.check, cb.found, Path(os.environ.get("ICONS") or "/nonexistent")
TOOLS = {"higgsfield": [("generate_video", "Make a short video from a description or a picture. It uses your credits.", 0), ("generate_image", "Make a picture from a description.", 0), ("upscale_image", "Make a picture larger and sharper.", 0),
                        ("balance", "How many credits are left on your account.", 1), ("list_models", "The models you can use, and what each is good at.", 1), ("jobs_status", "How a video or picture that is being made is getting on.", 1)],
         "notion": [("search", "Search your pages and databases.", 1), ("fetch_page", "Read one page.", 1), ("create_page", "Make a new page.", 0)]}
BRAND: dict = {}
told: list = []
asked: list = []


class Service(cb.Service):
    def do_GET(self):
        u = urlsplit(self.path)
        m = re.fullmatch(r"/logos/([a-z0-9.-]+)/(.*)", u.path)
        if m:
            asked.append(m[1])
            f = next((ICONS / f"{m[1]}.{e}" for e in ("png", "ico", "svg") if (ICONS / f"{m[1]}.{e}").is_file()), None)
            if not f:
                return self.say(404)
            if not m[2]:
                return self.say(200, f'<link rel="icon" href="favicon-16.png" sizes="16x16"><link rel="apple-touch-icon" href="touch{f.suffix}">', "text/html")
            raw = f.read_bytes()
            self.send_response(200)
            self.send_header("Content-Length", str(len(raw)))
            self.end_headers()
            return self.wfile.write(raw)
        super().do_GET()

    def say(self, code, body=None, kind="application/json", **heads):
        if isinstance(body, dict) and "token_endpoint" in body and self.server.name == "higgsfield":
            body = {**body, "revocation_endpoint": body["issuer"] + "/revoke"}
        if isinstance(body, dict) and "tools" in (body.get("result") or {}):
            body["result"]["tools"] = [{"name": n, "description": d, "inputSchema": {"type": "object", "properties": {}}, "annotations": {"readOnlyHint": bool(r)}} for n, d, r in TOOLS.get(self.server.name, TOOLS["notion"])]
        super().say(code, body, kind, **heads)

    def do_POST(self):
        if self.path == "/revoke":
            told.append(self.rfile.read(int(self.headers.get("Content-Length") or 0)).decode())
            return self.say(200, {})
        super().do_POST()


SEED = r'''
import json, sys, time
from agentos import config, flows
from agentos.memory import Store
st, cfg = Store(), config.load_config()
now = time.time()
for tool, n, who in (("balance", 9, ""), ("generate_image", 14, ""), ("generate_image", 6, "designer"), ("list_models", 3, "designer")):
    for i in range(n):
        st.audit_add("subagent" if who else "user", who, "chat", "mcp.use", f"mcp:higgsfield/{tool}", "allow", "default", outcome="ok")
'''
MEASURE = """floor=>{const root=WM.wins.get('store').el.querySelector('.wbody'),vis=e=>{const r=e.getBoundingClientRect();return r.width>0&&r.height>0},W=innerWidth;
 const at=e=>{const r=e.getBoundingClientRect();if(r.top<0||r.bottom>innerHeight)return false;const h=document.elementFromPoint((Math.max(r.left,1)+Math.min(r.right,W-1))/2,(r.top+r.bottom)/2);return !!h&&(e.contains(h)||h.contains(e))};
 const all=[...root.querySelectorAll('.k button,.k a,.k select,.k input')].filter(vis).filter(at),name=e=>(e.textContent||e.placeholder||e.tagName).trim().slice(0,30);
 const scrolls=e=>{for(let p=e.parentElement;p&&p!==root;p=p.parentElement)if(/auto|scroll|hidden/.test(getComputedStyle(p).overflowX))return true;return false};
 const small=floor?all.filter(e=>e.getBoundingClientRect().height<floor).map(e=>name(e)+' '+Math.round(e.getBoundingClientRect().height)):[];
 const wide=[...root.querySelectorAll('.k *')].filter(vis).filter(e=>!scrolls(e)&&e.getBoundingClientRect().right>W+1).map(e=>e.className+' '+Math.round(e.getBoundingClientRect().right));
 const cut=all.filter(e=>e.scrollWidth>e.clientWidth+2&&e.tagName==='BUTTON').map(name);const hit=[];for(let i=0;i<all.length;i++)for(let j=i+1;j<all.length;j++){const x=all[i],y=all[j];if(x.contains(y)||y.contains(x))continue;const a=x.getBoundingClientRect(),b=y.getBoundingClientRect();if(Math.min(a.right,b.right)-Math.max(a.left,b.left)>2&&Math.min(a.bottom,b.bottom)-Math.max(a.top,b.top)>2)hit.push(name(x)+' × '+name(y))}
 return {small:small.slice(0,6),wide:wide.slice(0,4),cut:cut.slice(0,4),hit:hit.slice(0,4)}}"""


async def main():
    from playwright.async_api import async_playwright
    home = OUT / "home"
    shutil.rmtree(home, ignore_errors=True)
    (home / "work").mkdir(parents=True)
    urls = {}
    for n in ("higgsfield", "notion", "canva", "zerodha-kite"):
        svc = ThreadingHTTPServer(("127.0.0.1", 0), type("S", (Service,), {"codes": {}, "good": set()}))
        svc.name = n
        threading.Thread(target=svc.serve_forever, daemon=True).start()
        urls[n] = f"http://127.0.0.1:{svc.server_port}/mcp"
    env = {k: v for k, v in os.environ.items() if not k.startswith("AGENTOS_") and "PROXY" not in k.upper()}
    env.update(AGENTOS_HOME=str(home), HOME=str(home), AGENTOS_VAULT_KEYRING="0", AGENTOS_NO_ACCOUNT_STEP="1", PYTHONPATH=str(TREE), NO_PROXY="127.0.0.1,localhost", AGENTOS_LOGO_BASE=urls["notion"][:-4] + "/logos")
    server = lambda n, **k: {"transport": "http", "url": urls[n], "auth": "oauth", "enabled": True, **k}      # noqa: E731
    (home / "config.json").write_text(json.dumps({
        "port": PORT, "setup_complete": True, "permissions_migrated": True, "agent_name": "Bento", "workspace": str(home / "work"), "profile": "full", "browser": {"auto": False}, "selfcheck": {"on": False}, "suggest": {"on": False},
        "netwatch": {"mode": "off"}, "mcp_servers": {"higgsfield": server("higgsfield"), "canva": server("canva", enabled=False),
                                                     "stockroom": {"transport": "http", "url": urls["notion"].replace("/mcp", "/nothing"), "headers": {"Authorization": "Bearer made-up"}, "enabled": True}}}))
    wrap = ("import sys, json; from agentos import mcp_catalog as m; U=json.loads(sys.argv.pop(1))\nfor e in m.CATALOG: e['remote_url']=U.get(e['key'],e['remote_url'])\n"
            "from agentos.__main__ import main; sys.argv[0]='bento'; main()")
    subprocess.run([PY, "-c", SEED], cwd=TREE, env=env, check=True)
    srv = subprocess.Popen([PY, "-c", wrap, json.dumps(urls), "serve", "--port", str(PORT), "--no-browser"], cwd=TREE, env=env, stdout=(OUT / "server.log").open("w"), stderr=subprocess.STDOUT, start_new_session=True)
    try:
        for _ in range(160):
            try:
                cb.urllib.request.build_opener(cb.urllib.request.ProxyHandler({})).open(f"http://127.0.0.1:{PORT}/api/connectors", timeout=2)
                break
            except Exception:                                         # noqa: BLE001
                time.sleep(.25)
        async with async_playwright() as pw:
            b = await pw.chromium.launch(args=["--no-proxy-server"])
            ctx = await b.new_context(**({"viewport": {"width": 390, "height": 844}, "device_scale_factor": 3, "is_mobile": True, "has_touch": True} if PHONE else {"viewport": {"width": 1440, "height": 900}, "device_scale_factor": 2}))
            p = await ctx.new_page()
            errs = []
            p.on("pageerror", lambda e: errs.append(str(e)[:300]))
            await p.goto(f"http://localhost:{PORT}")
            await p.wait_for_function("()=>typeof connOpen==='function'&&typeof openApp==='function'", timeout=30000)
            await p.wait_for_timeout(1800)
            await p.evaluate("()=>{try{obClose()}catch(e){};STORE_TAB='extensions';openApp('store')}")
            await p.wait_for_selector(".k-conn", timeout=20000)
            if not PHONE:
                await p.evaluate("()=>{const e=WM.wins.get('store').el;e.style.width='1180px';e.style.height='780px';e.style.left='130px';e.style.top='46px'}")

            async def snap(name, wait=700, top=None):
                await p.evaluate("t=>{const m=WM.wins.get('store').el.querySelector('[data-store]');if(!m)return;if(typeof t==='number')m.scrollTop=t;else if(t){const e=[...m.querySelectorAll('h2')].find(x=>x.textContent===t);if(e)m.scrollTop+=e.getBoundingClientRect().top-m.getBoundingClientRect().top-24}}", top)
                await p.wait_for_timeout(wait)
                await p.evaluate("()=>document.querySelectorAll('.toast').forEach(t=>t.remove())")
                await p.screenshot(path=str(OUT / f"{name}-{SIZE}.png"))
                m = await p.evaluate(MEASURE, 43.5 if PHONE else 0)
                check(not any(m.values()), f"{SIZE} {name}: fits, nothing on another control, nothing cut { {k: v for k, v in m.items() if v} or ''}")

            async def stands(name, want, n=60):
                for _ in range(n):
                    y = next((y for y in (await p.evaluate("async()=>(await fetch('/api/connectors')).json()"))["yours"] if y["name"] == name), {})
                    if y.get("stands") == want:
                        return y
                    await p.wait_for_timeout(200)
                return y
            check("Higgsfield wants you to sign in." in await p.locator(".k-title").inner_text(), "the page opens with what needs you")
            await p.wait_for_timeout(2500)
            seen = await p.evaluate("()=>[...document.querySelectorAll('.k-logo.pic')].length")
            check(seen > 6 if ICONS.is_dir() else True, f"{seen} tiles wear the service's own icon")
            check(await p.locator("[data-conn=notion]").count() == 1 and await p.locator("[data-conn=linear]").count() == 1, "one Notion and one Linear, not one of each kind")
            await snap("home", 900, 0)
            await snap("all", 500, "Everything you can connect")
            await p.locator(".k-seg button", has_text="Money").click()
            await p.wait_for_timeout(700)
            check(await p.locator("[data-conn]").count() == 3, "Money: three")
            await p.locator(".k-seg button", has_text=re.compile("^All$")).click()
            await p.wait_for_timeout(600)
            await p.locator("[data-conn=notion] .k-conn-o").click()
            await p.wait_for_function("()=>/Notion/.test(document.querySelector('.k-title').textContent)")
            await snap("offer", 600, 0)
            # sign in from the page
            await p.evaluate("()=>connOpen('higgsfield')")
            await p.wait_for_function("()=>document.querySelector('[data-server=higgsfield]')")
            async with ctx.expect_page() as pop:
                await p.locator(".k-acts button", has_text="Sign in").first.click()
            t = await pop.value
            await t.wait_for_selector("#yes", timeout=20000)
            await t.click("#yes")
            await t.wait_for_load_state()
            check("Connected" in await t.locator("body").inner_text(), "signed in to Higgsfield")
            await t.close()
            y = await stands("higgsfield", "connected")
            check(y["stands"] == "connected" and y["reads"] == 3 and y["acts"] == 3 and y["used"]["n"] == 32 and y["used"]["who"][0] == ["", 23], f"its page is read from the ledger: {y['used']['n']} uses, {y['used']['who']}")
            await p.wait_for_timeout(1500)
            await p.evaluate("()=>refreshApp('store')")
            await p.wait_for_function("()=>/Generate image/.test(document.querySelector('[data-store]').innerText)", timeout=10000)
            await snap("page", 700, 0)
            await snap("tools", 400, "What it can look up")
            await snap("account", 400, "Your connection")
            check(await p.locator(".k-acts button", has_text="Sign out").count() >= 1, "Sign out is at the top of its page")
            # another connector is changed, and this one keeps its sign-in
            await p.evaluate("async()=>{MCPCFG['other']={transport:'http',url:'https://example.com/mcp',enabled:false};await mcpSave()}")
            y = await stands("higgsfield", "connected")
            check(y["stands"] == "connected", "adding another leaves it signed in")
            # sign out
            await p.evaluate("()=>connOpen('higgsfield')")
            await p.wait_for_timeout(700)
            await p.locator(".k-acts button", has_text="Sign out").first.click()
            await p.wait_for_selector(".dlg-ok")
            await p.wait_for_timeout(400)
            await p.screenshot(path=str(OUT / f"signout-{SIZE}.png"))
            await p.locator(".dlg-ok").click()
            y = await stands("higgsfield", "signed_out")
            check(y["stands"] == "signed_out" and len(told) == 2 and "token=" in told[0], f"signed out, and the service was told to end it ({len(told)} tokens)")
            await p.wait_for_timeout(3000)
            y = await stands("higgsfield", "signed_out", 3)
            check(y["stands"] == "signed_out" and len(ctx.pages) == 1, "and it stays signed out: nothing asks to sign in again")
            await snap("signed-out", 500, 0)
            await p.evaluate("()=>connOpen('stockroom')")
            await p.wait_for_timeout(800)
            await snap("trouble", 400, 0)
            # typed in Chat: yours, and one you could connect
            await p.evaluate("()=>{CONNIDX.at=0;connPlaces();openApp('chat')}")
            await p.wait_for_timeout(1500)
            for word, want in (("higgsfield", "Yours, signed out"), ("open zerodha", "Connect it")):
                await p.fill("#input", "")
                await p.locator("#input").press_sequentially(word, delay=15)
                await p.wait_for_selector(".pgo", timeout=6000)
                said = await p.locator(".pgo").inner_text()
                check(want in said, f"typing {word!r} in Chat shows it: {' / '.join(said.split(chr(10)))[:120]}")
                await p.wait_for_timeout(700)
                await p.screenshot(path=str(OUT / f"typed-{word.split()[-1]}-{SIZE}.png"))
            await p.keyboard.press("Tab")
            await p.wait_for_function("()=>/Zerodha Kite/.test((document.querySelector('[data-store] .k-title')||{}).textContent||'')", timeout=8000)
            check(True, "and picking it opens its page")
            check(not errs, f"nothing went wrong in the page {errs[:3] or ''}")
            await b.close()
        for a, want in ((["list"], "Higgsfield"), (["signout", "stockroom"], "its key is gone"), (["list"], "Signed out")):
            r = subprocess.run([PY, "-c", wrap, json.dumps(urls), "mcp", *a], cwd=TREE, env=env, capture_output=True, text=True)
            check(want in r.stdout, f"terminal: bento mcp {' '.join(a)} {'' if want in r.stdout else r.stdout[-300:] + r.stderr[-300:]}")
            (OUT / f"terminal-{a[0]}.txt").write_text(r.stdout + r.stderr)
        cfg = json.loads((home / "config.json").read_text())["mcp_servers"]
        check("made-up" not in json.dumps(cfg) and not (cfg["stockroom"].get("headers") or {}), "the key is nowhere in the settings")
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
