"""Screenshots for MCP sign-in and "How you want things done", from a real server on a throwaway home.

    .venv/bin/python packaging/dev/ways-mcp/shots.py OUT_DIR

The MCP shots talk to the real Higgsfield server (mcp.higgsfield.ai must be reachable): it
answers 401 with a sign-in, the card shows Sign in, a sign-in the page did not start arrives as a
toast, and a browser that can't come back is asked for the address it landed on.
"""
import asyncio
import json
import os
import subprocess
import sys
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "packaging/dev/industries"))
import shots as S  # noqa: E402

S.PORT, S.BRAIN = 18841, 18842
OUT = Path(sys.argv[1] if len(sys.argv) > 1 else "/tmp/ways-mcp")
OUT.mkdir(parents=True, exist_ok=True)

_env = S.env_for


def env_for(home):
    e = _env(home)
    # the real Higgsfield is reached through this machine's proxy, when it has one
    for k in ("HTTPS_PROXY", "HTTP_PROXY", "https_proxy", "http_proxy", "SSL_CERT_FILE", "REQUESTS_CA_BUNDLE"):
        if k in os.environ:
            e[k] = os.environ[k]
    return e


S.env_for = env_for
SERVERS = {"higgsfield": {"transport": "http", "url": "https://mcp.higgsfield.ai/mcp", "auth": "oauth",
                          "enabled": True}}


def up(home):
    procs, base = S.up(home)
    S.down(procs[1:])
    cfgp = home / "config.json"
    cfg = json.loads(cfgp.read_text())
    cfg["mcp_servers"] = SERVERS
    cfgp.write_text(json.dumps(cfg))
    procs[1] = subprocess.Popen([S.PY, "-m", "agentos", "serve", "--port", str(S.PORT), "--no-browser",
                                 "--if-running", "fail"], env=S.env_for(home), cwd=S.ROOT,
                                stdout=open(home / "logs" / "server.log", "a"), stderr=subprocess.STDOUT)
    S.wait_up(base + "/api/platform")
    return procs, base


def call(base, method, path, body=None):
    r = urllib.request.Request(base + path, method=method,
                               data=None if body is None else json.dumps(body).encode(),
                               headers={"Content-Type": "application/json", "Origin": base})
    return json.loads(urllib.request.urlopen(r, timeout=90).read())


async def run(base):
    from playwright.async_api import async_playwright
    call(base, "POST", "/api/companies", {"name": "Northwind", "about": "a small shoe brand"})
    for topic, choice, every in (("product videos", "mcp:higgsfield", False), ("pitch decks", "self", True),
                                 ("social posts", "self", False)):
        call(base, "POST", "/api/ways", {"topic": topic, "choice": choice, "everywhere": every})
    async with async_playwright() as pw:
        b = await pw.chromium.launch()
        for name, kw in S.SIZES:
            ctx = await b.new_context(**kw)
            p = await ctx.new_page()
            await S.boot(p, base)
            await p.evaluate("()=>placeSettings('companies','Your ways')()")
            await p.locator("#co-ways .co-ways-list").wait_for(timeout=20000)
            await p.wait_for_timeout(700)
            await S.shot(p, OUT / f"ways-settings-{name}.png", ".pgroup:has(#co-ways)")
            await p.evaluate("()=>{document.querySelectorAll('.win').forEach(w=>{try{closeWin(w.id)}catch(e){}});openApp('mcp')}")
            await p.wait_for_timeout(4000)
            await S.shot(p, OUT / f"mcp-signin-card-{name}.png")
            # a sign-in this page did not start (the agent's install, another screen): a toast with Sign in
            await p.evaluate("()=>mcpOAuthEvent({type:'mcp_oauth',server:'higgsfield',name:'higgsfield'})")
            await p.wait_for_timeout(600)
            await p.screenshot(path=str(OUT / f"mcp-signin-toast-{name}.png"))
            # a browser that can't come back here pastes where it landed
            await p.evaluate("()=>{mcpSignInPaste('higgsfield')}")
            await p.wait_for_timeout(700)
            await p.screenshot(path=str(OUT / f"mcp-signin-paste-{name}.png"))
            await ctx.close()
        await b.close()


procs, base = up(OUT / "home")
try:
    print("connect:", call(base, "POST", "/api/mcp/oauth/higgsfield/connect"))
    asyncio.run(run(base))
finally:
    S.down(procs)
