"""Auto in the sealed sandbox, live: a real server on a throwaway home with the sandbox on and a
stand-in model that reads a web page and then runs Python every turn. The first turn's code step
is shown to the person with "Auto in the sandbox"; pressing it lets that step run, and the next
turn's code runs sealed without a card, with no network.

    .venv/bin/python packaging/dev/sealed-auto/run.py OUT_DIR
"""
import asyncio
import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "packaging/dev/industries"))
import shots as S  # noqa: E402

S.PORT, S.BRAIN = 18881, 18882
OUT = Path(sys.argv[1] if len(sys.argv) > 1 else "/tmp/sealed-auto")
OUT.mkdir(parents=True, exist_ok=True)


def up(home: Path):
    import shutil
    shutil.rmtree(home, ignore_errors=True)
    (home / "work").mkdir(parents=True)
    (home / "config.json").write_text(json.dumps({
        "agent_name": "Bento", "setup_complete": True, "permissions_migrated": True,
        "default_model": "custom/fake-1", "workspace": str(home / "work"), "autonomy": "balanced",
        "sandbox": {"enabled": True, "root": str(home / "work"), "folders": []},
        "pricing": {"custom/fake-1": {"in": 0, "out": 0}}, "pricing_skip": ["custom/fake-1"],
        "providers": {"custom": {"enabled": True, "base_url": f"http://127.0.0.1:{S.BRAIN}/v1",
                                 "api_key": "", "models": ["fake-1"]}}}))
    env = S.env_for(home)
    (home / "logs").mkdir()
    procs = [subprocess.Popen([S.PY, str(Path(__file__).parent / "brain.py"), str(S.BRAIN)], env=env,
                              stdout=open(home / "logs/brain.log", "w"), stderr=subprocess.STDOUT),
             subprocess.Popen([S.PY, "-m", "agentos", "serve", "--port", str(S.PORT), "--no-browser",
                               "--if-running", "fail"], env=env, cwd=ROOT,
                              stdout=open(home / "logs/server.log", "w"), stderr=subprocess.STDOUT)]
    S.wait_up(f"http://127.0.0.1:{S.PORT}/api/platform")
    return procs, f"http://127.0.0.1:{S.PORT}"


async def say(p, text):
    await p.evaluate("t=>{input.value=t;send()}", text)


async def run(base):
    from playwright.async_api import async_playwright
    seen = {}
    async with async_playwright() as pw:
        b = await pw.chromium.launch()
        for name, kw in S.SIZES:
            ctx = await b.new_context(**kw)
            p = await ctx.new_page()
            await S.boot(p, base)
            await p.evaluate("()=>{openApp('chat');setTimeout(()=>{try{newChat()}catch(e){}},500)}")
            await p.wait_for_timeout(1800)
            await say(p, "Check today's market news, then run the next backtest step.")
            card = p.locator('.approval button.always[data-rem="always"]').first
            try:
                await card.wait_for(timeout=30000)
            except Exception:
                await p.screenshot(path=str(OUT / f"debug-{name}.png"))
                seen["debug"] = await p.evaluate("()=>({conv:typeof currentConv!=='undefined'?currentConv:null, ws:ws&&ws.readyState, input:!!document.querySelector('#input'), feed:(document.querySelector('#feed')||{}).innerText})")
                print(json.dumps(seen), file=sys.stderr)
                raise
            await p.wait_for_timeout(700)
            seen[name + "_button"] = await card.text_content()
            await S.shot(p, OUT / f"sealed-card-{name}.png")
            if name == "phone":
                await ctx.close()
                continue
            await card.click()
            await p.wait_for_timeout(3500)
            await say(p, "Run the next backtest step.")
            await p.wait_for_timeout(6000)
            seen["second_turn_cards"] = await p.locator(".approval .allow").count()
            seen["feed"] = (await p.locator("#feed").inner_text())[-900:]
            await S.shot(p, OUT / f"sealed-second-turn-{name}.png")
            await p.evaluate("()=>{openApp('permissions')}")
            await p.wait_for_timeout(2500)
            await S.shot(p, OUT / f"sealed-permissions-{name}.png")
            await ctx.close()
        await b.close()
    return seen


procs, base = up(OUT / "home")
try:
    res = asyncio.run(run(base))
    db = OUT / "home" / "agentos.db"
    out = subprocess.run([S.PY, "-c", f"""
import sys; sys.path.insert(0, {str(ROOT)!r})
from agentos.memory import Store
s = Store({str(db)!r})
print([ (r['action'], r['resource'], r['effect'], r['rule']) for r in s.db.execute("SELECT * FROM audit WHERE action IN ('tool.use','code.sealed') OR rule='sealed' ORDER BY ts").fetchall()][-8:])
"""], env=S.env_for(OUT / "home"), capture_output=True, text=True)
    res["ledger"] = out.stdout.strip() or out.stderr[-400:]
    print(json.dumps(res, indent=1))
finally:
    S.down(procs)
