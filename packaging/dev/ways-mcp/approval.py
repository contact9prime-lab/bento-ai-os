"""The approval card for a command that runs a script and hands it a job in base64, from a real
server on a throwaway home: the desktop's own call through /api/tool, at the default autonomy.

    .venv/bin/python packaging/dev/ways-mcp/approval.py OUT_DIR
"""
import asyncio
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "packaging/dev/industries"))
import shots as S  # noqa: E402

S.PORT, S.BRAIN = 18861, 18862
OUT = Path(sys.argv[1] if len(sys.argv) > 1 else "/tmp/approval")
OUT.mkdir(parents=True, exist_ok=True)
ENGINE = '''"""Backtest engine for Trade In Indian Stocks: replays NSE prices day by day and trades the setups."""
import base64
import json
import sys

job = json.loads(base64.urlsafe_b64decode(sys.argv[1] + "=="))
with open(f"jobs/{job['id']}.json") as f:
    state = json.load(f)
print(json.dumps({"step": job["cmd"], "done": state.get("done", 0)}))
'''
CMD = "python3 trade-engine/engine.py eyJpZCI6IjFhMjc5MzNmODJiOWExYTBiIiwiY21kIjoiYnRfc3RlcCJ9"


async def run(base):
    from playwright.async_api import async_playwright
    async with async_playwright() as pw:
        b = await pw.chromium.launch()
        for name, kw in S.SIZES:
            ctx = await b.new_context(**kw)
            p = await ctx.new_page()
            await S.boot(p, base)
            await p.evaluate("""cmd=>{fetch('/api/tool',{method:'POST',headers:{'Content-Type':'application/json'},
                body:JSON.stringify({name:'run_command',args:{command:cmd}})})}""", CMD)
            await p.locator(".ameans").first.wait_for(timeout=20000)
            await p.wait_for_timeout(900)
            await p.screenshot(path=str(OUT / f"approval-script-{name}.png"))
            await ctx.close()
        await b.close()


procs, base = S.up(OUT / "home")
try:
    (OUT / "home/work/trade-engine").mkdir(parents=True, exist_ok=True)
    (OUT / "home/work/trade-engine/engine.py").write_text(ENGINE)
    asyncio.run(run(base))
finally:
    S.down(procs)
