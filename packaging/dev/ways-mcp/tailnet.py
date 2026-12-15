"""The Railway card seen from a Tailscale address on plain http, on a throwaway home.

    .venv/bin/python packaging/dev/ways-mcp/tailnet.py OUT_DIR

The browser maps box.tail1234.ts.net to this machine, so the page is reached the way a laptop
on the tailnet reaches it (http, a .ts.net name, not loopback): remote access on with a
passphrase, signed in, and the card offers the tailnet's https address before the paste box."""
import asyncio
import json
import subprocess
import sys
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "packaging/dev/industries"))
import shots as S  # noqa: E402

S.PORT, S.BRAIN = 18851, 18852
OUT = Path(sys.argv[1] if len(sys.argv) > 1 else "/tmp/tailnet")
OUT.mkdir(parents=True, exist_ok=True)
PASS = "tailnet-shots-passphrase-1"
HOST = "box.tail1234.ts.net"
ADDR = sys.argv[2] if len(sys.argv) > 2 else "127.0.0.1"   # a non-loopback address of this machine


async def run(base):
    from playwright.async_api import async_playwright
    async with async_playwright() as pw:
        b = await pw.chromium.launch(args=[f"--host-resolver-rules=MAP {HOST} {ADDR}"])
        for name, kw in S.SIZES:
            ctx = await b.new_context(**kw)
            p = await ctx.new_page()
            far = f"http://{HOST}:{S.PORT}"
            await p.goto(far + "/login")
            await p.wait_for_timeout(1200)
            await p.locator("input[type=password]").first.fill(PASS)
            await p.keyboard.press("Enter")
            # the page's CSP has no unsafe-eval, which wait_for_function needs
            for _ in range(60):
                if await p.evaluate("() => typeof openApp === 'function'"):
                    break
                await p.wait_for_timeout(500)
            await p.wait_for_timeout(2500)
            await p.evaluate("()=>{try{obClose()}catch(e){}}")
            await p.evaluate("()=>cloudRailwayCard()")
            await p.locator(".cd-tail").first.wait_for(timeout=20000)
            await p.wait_for_timeout(900)
            await S.shot(p, OUT / f"railway-tailnet-{name}.png", ".cd-tail")
            await ctx.close()
        await b.close()


procs, base = S.up(OUT / "home")
try:
    S.down(procs[1:])
    env = S.env_for(OUT / "home")
    subprocess.run([S.PY, "-m", "agentos", "remote", "--on", "--passphrase", PASS], env=env, cwd=ROOT,
                   check=True, capture_output=True)
    procs[1] = subprocess.Popen([S.PY, "-m", "agentos", "serve", "--port", str(S.PORT), "--no-browser",
                                 "--if-running", "fail"], env=env, cwd=ROOT,
                                stdout=open(OUT / "home/logs/server.log", "a"), stderr=subprocess.STDOUT)
    S.wait_up(base + "/login")
    asyncio.run(run(base))
finally:
    S.down(procs)
