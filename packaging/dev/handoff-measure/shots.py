"""Screenshots of Settings → Companies → Handing work over, after real turns, at 1440x900 and 390px.

    .venv/bin/python packaging/dev/handoff-measure/shots.py OUT_DIR

The same world as run.py with the stand-in lead (lazy_brain.py) in firm mode: a real `bento serve`
on a throwaway home, the twelve requests sent through the chat socket, then the page opened on the
card that reads Bento's record of them.
"""
import asyncio
import sys
import tempfile
from pathlib import Path

from playwright.async_api import async_playwright

sys.path.insert(0, str(Path(__file__).resolve().parent))
import run  # noqa: E402

SIZES = (("desk", dict(viewport={"width": 1440, "height": 900}, device_scale_factor=2)),
         ("phone", dict(viewport={"width": 390, "height": 844}, device_scale_factor=2, is_mobile=True,
                        has_touch=True)))


async def main(out: Path):
    out.mkdir(parents=True, exist_ok=True)
    home = Path(tempfile.mkdtemp(prefix="bento-handoff-shots-")) / "home"
    procs = run.up(home, "lazy", "firm")
    base = f"http://127.0.0.1:{run.PORT}"
    errs = []
    try:
        turns = out / "turns"
        turns.mkdir(exist_ok=True)
        for i, (text, expect) in enumerate(run.REQUESTS):
            await run.one(i, text, expect, turns, 120)
        async with async_playwright() as pw:
            b = await pw.chromium.launch()
            for name, kw in SIZES:
                c = await b.new_context(**kw)
                p = await c.new_page()
                p.on("pageerror", lambda e: errs.append(f"{name}: {e}"))
                await p.goto(base + "/")
                await p.wait_for_function("typeof openApp === 'function'", timeout=30000)
                await p.wait_for_timeout(2500)
                await p.evaluate("()=>{try{obClose()}catch(e){}}")
                await p.evaluate("()=>placeSettings('companies','Working together')()")
                await p.locator("#co-hand .co-hand-list").wait_for(timeout=20000)
                await p.locator("#co-hand-q").fill("Every Monday send me the competitors' prices")
                await p.locator("#co-hand-go").click()
                await p.locator("#co-hand .co-hand-ans").wait_for(timeout=10000)
                await p.wait_for_timeout(500)
                await p.evaluate("()=>document.querySelectorAll('#toasts .toast').forEach(t=>t.remove())")
                await p.locator(".pgroup[data-f^='handing work over']").evaluate("""e=>{e.scrollIntoView({block:'start'});
                    for(let a=e.parentElement;a;a=a.parentElement){if(a.scrollHeight>a.clientHeight+4&&
                      getComputedStyle(a).overflowY!=='visible'){a.scrollTop-=110;break}}}""")
                await p.wait_for_timeout(400)
                await p.screenshot(path=str(out / f"handoff-settings-{name}.png"))
                await p.locator("#co-hand .co-hand-routes").evaluate("e=>e.scrollIntoView({block:'center'})")
                await p.wait_for_timeout(300)
                await p.screenshot(path=str(out / f"handoff-learned-{name}.png"))
            await b.close()
    finally:
        for pr in procs:
            pr.terminate()
    print("page errors:", errs or "none")


if __name__ == "__main__":
    asyncio.run(main(Path(sys.argv[1] if len(sys.argv) > 1 else "handoff-shots")))
