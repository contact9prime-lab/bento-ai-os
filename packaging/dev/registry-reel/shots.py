"""Screenshots of the Registry tab and an app's consent screen, at 1440x900 and on a 390px phone.

    .venv/bin/python packaging/dev/registry-reel/shots.py OUT_DIR

The same world as film.py (a throwaway home, the stand-in registry and brain, a real `bento serve`).
"""
import asyncio
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import film  # noqa: E402
from playwright.async_api import async_playwright  # noqa: E402

SIZES = (("desk", dict(viewport={"width": 1440, "height": 900}, device_scale_factor=2)),
         ("phone", dict(viewport={"width": 390, "height": 844}, device_scale_factor=2, is_mobile=True,
                        has_touch=True)))


async def main(out: Path):
    out.mkdir(parents=True, exist_ok=True)
    procs, base = film.up()
    try:
        async with async_playwright() as pw:
            b = await pw.chromium.launch()
            for name, kw in SIZES:
                c = await b.new_context(**kw)
                p = await c.new_page()
                await p.goto(base + "/")
                await p.wait_for_function("typeof openApp === 'function'", timeout=30000)
                await p.wait_for_timeout(3000)
                await p.evaluate("()=>{STORE_TAB='registry';openApp('store')}")
                await p.wait_for_selector(".reg-card", timeout=20000)
                await p.wait_for_timeout(1200)
                await p.locator(".reg-card").first.evaluate("e=>e.scrollIntoView({block:'center'})")
                await p.wait_for_timeout(500)
                await p.screenshot(path=str(out / f"registry-bentoboxos-{name}.png"))
                await p.locator(".reg-card", has_text="Kanban Board").locator("[data-get]").click()
                await p.locator(".c-ok").wait_for(timeout=15000)
                await p.wait_for_timeout(700)
                await p.screenshot(path=str(out / f"registry-consent-{name}.png"))
                await c.close()
            await b.close()
    finally:
        film.down(procs)


if __name__ == "__main__":
    asyncio.run(main(Path(sys.argv[1])))
