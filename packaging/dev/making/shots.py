"""What asking for an app and a reel looks like, with the real Claude Code, on a desktop and on a phone.

    python packaging/dev/making/shots.py OUT_DIR [--phone]      (about two minutes; from a frozen copy of the tree)

Types the words into Chat as a person would and photographs the first seconds, the reel on the Stage and the cards under the answers."""
import asyncio
import json
import os
import pathlib
import sys

HERE, PHONE = pathlib.Path(__file__).resolve().parent, "--phone" in sys.argv
os.environ.setdefault("DOES_PORT", "8697" if PHONE else "8696")
OUT = pathlib.Path(sys.argv[1]).resolve()
sys.argv += ["--out", str(OUT)]
sys.path.insert(0, str(HERE.parent / "chat-does"))
import run as does                                                    # noqa: E402

REEL, APP = "Make a short video explaining inflation.", "Build a web app to split a bill between friends. Keep it small."
found: list = []


def check(ok, what):
    print(("  ok   " if ok else "  FAIL ") + what, flush=True)
    if not ok:
        found.append(what)


async def main():
    from playwright.async_api import async_playwright
    srv = does.up()
    try:
        async with async_playwright() as pw:
            b = await pw.chromium.launch()
            kw = {"viewport": {"width": 390, "height": 844}, "device_scale_factor": 2, "is_mobile": True, "has_touch": True} if PHONE else {"viewport": {"width": 1440, "height": 900}, "device_scale_factor": 2}
            p = await (await b.new_context(**kw)).new_page()
            errs: list = []
            p.on("pageerror", lambda e: errs.append(str(e)[:200]))
            await p.goto(does.BASE, wait_until="domcontentloaded")
            await p.wait_for_function("()=>typeof openApp==='function'&&typeof makingLine==='function'&&!!document.querySelector('#desktop')")
            await p.wait_for_timeout(2500)
            shot = lambda n: p.screenshot(path=str(OUT / f"{n}-{'phone' if PHONE else 'desk'}.png"))     # noqa: E731

            async def ask(text, name):
                await p.evaluate("()=>{openApp('chat');newChat()}")
                await p.wait_for_timeout(700)
                await p.fill("#input", text)
                await p.keyboard.press("Enter") if not PHONE else await p.click("#send")
                try:
                    await p.wait_for_selector("#feed .making", timeout=20000)
                    line = await p.inner_text("#feed .making")
                except Exception:                                     # noqa: BLE001
                    line = ""
                await p.wait_for_timeout(400)
                await shot(name + "-1-asked")
                check(("App Studio" if name == "app" else "on the Stage") in line, f"{name}: said where it will be: {line!r}")
            await ask(REEL, "reel")
            try:
                await p.wait_for_selector(".rl-grid", timeout=90000)          # it opened the Stage by itself
                await p.wait_for_timeout(3500)
                check(True, "the Stage opened on the reel by itself")
            except Exception:                                         # noqa: BLE001
                check(False, "the Stage opened on the reel by itself")
            await shot("reel-2-stage")
            await p.wait_for_function("()=>!!document.querySelector('.made-card.made-reel')", timeout=120000)
            await p.evaluate("()=>{const w=WM.wins.get('stage');if(w)closeWin(w);openApp('chat')}")
            await p.wait_for_timeout(2500)
            await shot("reel-3-answer")
            check(await p.evaluate("()=>!!document.querySelector('.made-reelpic canvas')&&!document.querySelector('#feed .making')"), "the card shows the reel's own frame, and the first line gave way to it")
            await p.click(".made-card.made-reel .made-go")
            await p.wait_for_timeout(2500)
            check(await p.evaluate("()=>!!document.querySelector('.rl-grid')"), "Play it opens the reel on the Stage")
            await p.evaluate("()=>{const w=WM.wins.get('stage');if(w)closeWin(w)}")
            await ask(APP, "app")
            await p.wait_for_function("()=>!!document.querySelector('.made-card.made-app')", timeout=240000)
            await p.wait_for_timeout(1500)
            await shot("app-2-answer")
            small = await p.evaluate("()=>[...document.querySelectorAll('.made-card button,.making button')].filter(x=>x.offsetHeight&&x.offsetHeight<44).length")
            check(not PHONE or not small, f"{small} buttons under 44px on the phone")
            await p.click(".made-card.made-app .made-acts button:first-child")
            await p.wait_for_timeout(3000)
            await shot("app-3-open")
            check(not errs, f"nothing broke in the page: {errs[:3]}")
            await b.close()
    finally:
        srv.terminate()
        try:
            srv.wait(25)
        except Exception:                                             # noqa: BLE001
            srv.kill()
    print(json.dumps({"findings": found}))


if __name__ == "__main__":
    asyncio.run(main())
