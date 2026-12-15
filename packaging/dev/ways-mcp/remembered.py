"""Always on a script covers its next job, and asks again when the script turns destructive.
A real server on a throwaway home, the desktop's own /api/tool calls, the real card's buttons.

    .venv/bin/python packaging/dev/ways-mcp/remembered.py OUT_DIR
"""
import asyncio
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "packaging/dev/industries"))
import shots as S  # noqa: E402
sys.path.insert(0, str(Path(__file__).parent))
from approval import ENGINE  # noqa: E402

S.PORT, S.BRAIN = 18871, 18872
OUT = Path(sys.argv[1] if len(sys.argv) > 1 else "/tmp/remembered")
OUT.mkdir(parents=True, exist_ok=True)
JOB = "python3 trade-engine/engine.py {}"
A, B, C = ("eyJpZCI6IjFhMjc5MzNmODJiOWExYTBiIiwiY21kIjoiYnRfc3RlcCJ9",
           "eyJpZCI6IjJiMzgwNDRmOTNjMGIyYjFjIiwiY21kIjoiYnRfc3RlcCJ9",
           "eyJpZCI6IjNjNDkxNTVhMDRkMWMzYzJkIiwiY21kIjoiYnRfc3RlcCJ9")
CALL = """async cmd=>{window.__r=null;const r=await fetch('/api/tool',{method:'POST',headers:{'Content-Type':'application/json'},
  body:JSON.stringify({name:'run_command',args:{command:cmd}})});window.__r=await r.json().catch(()=>({}));}"""


async def card_up(p, t=8000):
    try:
        await p.locator(".ameans").first.wait_for(timeout=t)
        return True
    except Exception:                                                # noqa: BLE001
        return False


async def run(base, work):
    from playwright.async_api import async_playwright
    async with async_playwright() as pw:
        b = await pw.chromium.launch()
        ctx = await b.new_context(**dict(S.SIZES)["desk"])
        p = await ctx.new_page()
        await S.boot(p, base)
        p.on("dialog", lambda d: asyncio.ensure_future(d.accept()))
        # 1. first job: the card, and Always
        asyncio.ensure_future(p.evaluate(CALL, JOB.format(A)))
        assert await card_up(p), "no card for the first job"
        await p.get_by_role("button", name="Always").first.click()
        await p.wait_for_function("() => window.__r", timeout=30000) if False else await p.wait_for_timeout(4000)
        print("1 first job, Always pressed:", await p.evaluate("() => window.__r"))
        # 2. the next job, another argument: no card
        await p.evaluate("() => document.querySelectorAll('.ameans').forEach(e => e.closest('.approval')?.remove())")
        asyncio.ensure_future(p.evaluate(CALL, JOB.format(B)))
        asked = await card_up(p, 5000)
        await p.wait_for_timeout(2500)
        print("2 next job asked?", asked, "| result:", str(await p.evaluate("() => window.__r"))[:160])
        # 3. the script now deletes files: asked again, and photographed
        (work / "trade-engine/engine.py").write_text(ENGINE + "\nimport shutil\nshutil.rmtree('jobs')\n")
        asyncio.ensure_future(p.evaluate(CALL, JOB.format(C)))
        asked = await card_up(p, 8000)
        print("3 after the script turned destructive, asked?", asked)
        if asked:
            await p.wait_for_timeout(800)
            await p.screenshot(path=str(OUT / "remembered-destructive-desk.png"))
            print("   card says:", (await p.locator(".approval").first.inner_text())[:600].replace("\n", " | "))
        await ctx.close()
        await b.close()


procs, base = S.up(OUT / "home")
try:
    work = OUT / "home/work"
    (work / "trade-engine").mkdir(parents=True, exist_ok=True)
    (work / "jobs").mkdir(exist_ok=True)
    for j in ("1a27933f82b9a1a0b", "2b38044f93c0b2b1c", "3c49155a04d1c3c2d"):
        (work / f"jobs/{j}.json").write_text('{"done": 3}')
    (work / "trade-engine/engine.py").write_text(ENGINE)
    asyncio.run(run(base, work))
finally:
    S.down(procs)
