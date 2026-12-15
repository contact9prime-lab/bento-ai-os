"""Chat's autocomplete from the place index, the agent opening a place, and the prompt bar in use.

    .venv/bin/python packaging/dev/places-e2e/run.py OUT_DIR

A real `bento serve` on a throwaway home with a stand-in brain that calls open_place (brain.py). It
types into Chat at 1440x900 and on a 390px phone, picks a place with the keys, asks the agent to open
one, and summons the prompt bar with Ctrl twice in the Town. Prints FINDINGS (empty when it works).
"""
import asyncio
import sys
from pathlib import Path

from playwright.async_api import async_playwright

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "packaging/dev/industries"))
import shots as S  # noqa: E402

S.PORT, S.BRAIN = 18811, 18812
OUT = Path(sys.argv[1])
FINDINGS = []


def up(home):
    # shots.up starts sample-apps-e2e's brain; this run needs one that calls open_place
    import subprocess
    procs, base = S.up(home)
    procs[0].terminate()
    procs[0].wait(10)
    procs[0] = subprocess.Popen([S.PY, str(Path(__file__).with_name("brain.py")), str(S.BRAIN)],
                                env=S.env_for(home), stdout=open(home / "logs" / "brain2.log", "w"),
                                stderr=subprocess.STDOUT)
    S.wait_up(f"http://127.0.0.1:{S.BRAIN}/v1/models")
    return procs, base


async def titles(p):
    return await p.evaluate("()=>{const a=[];WM.wins.forEach(w=>a.push(w.app.title));return a}")


async def main():
    procs, base = up(OUT / "home")
    try:
        async with async_playwright() as pw:
            b = await pw.chromium.launch()
            for name, opts in S.SIZES:
                p = await b.new_page(**opts)
                await S.boot(p, base)
                await p.wait_for_function("()=>PLACEIDX.rows.length>0", timeout=30000)
                await p.evaluate("()=>openApp('chat')")
                await p.wait_for_timeout(900)
                inp = p.locator("#input").first
                await inp.click()
                await p.keyboard.type("open the remote access settings", delay=25)
                await p.wait_for_timeout(600)
                rows = await p.evaluate("()=>[...document.querySelectorAll('.pgo .ats-row')].map(r=>r.querySelector('.ats-name').textContent)")
                if not rows or rows[0] != "open the remote access settings":
                    FINDINGS.append(f"{name}: the first row is not what was typed: {rows[:2]}")
                if "Remote access" not in rows:
                    FINDINGS.append(f"{name}: Remote access not offered: {rows}")
                await S.shot(p, OUT / f"autocomplete-{name}.png")
                await p.keyboard.press("ArrowDown")
                await p.keyboard.press("Enter")
                await p.wait_for_timeout(1400)
                sent = await p.evaluate("()=>document.querySelectorAll('.msg.user').length")
                if sent:
                    FINDINGS.append(f"{name}: picking a place sent the line")
                if not any("System Settings" in t or "Remote" in t for t in await titles(p)):
                    FINDINGS.append(f"{name}: picking Remote access opened nothing: {await titles(p)}")
                await S.shot(p, OUT / f"autocomplete-opened-{name}.png")
                await p.close()

            # your own line still sends with Enter, and the agent opens a place when asked
            p = await b.new_page(**S.SIZES[0][1])
            await S.boot(p, base)
            await p.wait_for_function("()=>PLACEIDX.rows.length>0", timeout=30000)
            await p.evaluate("()=>openApp('chat')")
            await p.wait_for_timeout(900)
            await p.locator("#input").first.click()
            await p.keyboard.type("open the folder jail", delay=25)
            await p.wait_for_timeout(600)
            await p.keyboard.press("Enter")
            await p.wait_for_timeout(5000)
            said = await p.evaluate("()=>[...document.querySelectorAll('.msg')].map(m=>m.textContent.trim()).slice(-3)")
            if not any("opened Folder jail" in s for s in said):
                FINDINGS.append(f"the agent's open_place didn't say it opened Folder jail: {said}")
            if not any("Settings" in t for t in await titles(p)):
                FINDINGS.append(f"the agent's open_place opened no Settings window: {await titles(p)}")
            await S.shot(p, OUT / "agent-opened-desk.png")
            await p.close()

            # the prompt bar summoned with Ctrl twice in the Town: a surface you can read
            p = await b.new_page(**S.SIZES[0][1])
            await S.boot(p, base)
            await p.wait_for_timeout(5000)
            await p.keyboard.press("Control")
            await p.wait_for_timeout(120)
            await p.keyboard.press("Control")
            await p.wait_for_timeout(900)
            bg = await p.evaluate("()=>[getComputedStyle(document.querySelector('#omnibar')).backgroundColor,getComputedStyle(document.querySelector('#omnilist')).backgroundColor]")
            print("bar and list", bg)
            for c in bg:
                a = c.split("/")[-1].strip(" )") if "/" in c else "1"
                if float(a) < 0.85:
                    FINDINGS.append(f"the summoned bar is see-through: {c}")
            await S.shot(p, OUT / "bar-ctrlctrl-desk.png")
            await b.close()
    finally:
        S.down(procs)
    print("FINDINGS", FINDINGS)


asyncio.run(main())
