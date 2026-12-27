"""The same live server and scripted AI as goal.py, for the rooms' worlds: the room small at the head of a goal's page,
opened with a tap, put in another world and back to Bento's own choice, on a desktop and a phone.

    .venv/bin/python packaging/dev/missions-alone/worlds.py OUT_DIR [TREE] [--desk | --phone]"""
import asyncio
import os
import sys
from pathlib import Path

os.environ.setdefault("BRAIN_THINK", "1")                         # or the scripted AI offers a mission in the middle of the pictures
sys.path.insert(0, str(Path(__file__).resolve().parent))
import goal  # noqa: E402,F401  (seeds the goal with a mission on it)
import run  # noqa: E402

OUT, call, check = run.OUT, run.call, run.check
HERE = "k=>{const i=document.querySelector('.wr-pic.in');return !!i&&WR.d.wall.look===k&&i.src.endsWith('/room')&&i.src.includes(WR.d.sig)&&document.querySelectorAll('.wr-pic').length===1}"
SMALL = "()=>[...document.querySelectorAll('#workroom button')].filter(e=>e.checkVisibility()&&e.getBoundingClientRect().height<43.5).map(e=>e.textContent)"
WORLDS = {"desk": [("Bright studio", "studio"), ("Light in the dark", "night")], "phone": [("Open water", "sea")]}


async def look(p, js, arg, secs, say):
    for _ in range(secs * 2):
        if await p.evaluate(js, arg):
            await p.wait_for_timeout(1000)
            return check(True, say)
        await p.wait_for_timeout(500)
    check(False, say)


async def use(pw, home, start, stop):
    b = await pw.chromium.launch()
    for size in [x for x in WORLDS if "--" + x in sys.argv] or WORLDS:
        p, gid = await run.page(b, size, room=True), run.IDS["tied"]
        await p.evaluate("()=>applyTheme('porcelain')")
        await p.evaluate(f"()=>{{const w=openApp('goals');if(typeof winRoom==='function'&&w)winRoom(w,1400);goalOpen('{gid}')}}")
        await look(p, "()=>!!document.querySelector('.rm-pic img')", None, 50, f"{size}: the room is on the goal's page, small")
        await p.screenshot(path=str(OUT / f"worlds-page-{size}.png"))
        await p.click(".rm-open")
        await p.wait_for_selector("#workroom.in .wr-h")
        first = await p.evaluate("()=>WR.d.wall.look")
        for name, k in WORLDS[size]:
            await p.click("#workroom >> text=Change the scene")
            await p.wait_for_timeout(400)
            await p.screenshot(path=str(OUT / f"worlds-pick-{size}.png"))
            if size == "phone":
                check(not (s := await p.evaluate(SMALL)), f"{size}: every choice is a fingertip tall {s or ''}")
            await p.click(f"#workroom >> text={name}")
            await p.wait_for_timeout(900)
            await p.screenshot(path=str(OUT / f"worlds-plain-{k}-{size}.png"))      # what stands there until the picture does
            await look(p, HERE, k, 60, f"{size}: it stands in {name}")
            await p.screenshot(path=str(OUT / f"worlds-{k}-{size}.png"))
        await p.click("#workroom >> text=Change the scene")
        await p.click("#workroom >> text=Let Bento choose")
        await look(p, "k=>WR.d.wall.look===k&&!WR.d.chosen", first, 8, f"{size}: and back to Bento's own choice, {first}")
        check(not p.errs, f"{size}: no errors on the page {p.errs[:2] or ''}")
        await p.close()
    await b.close()


async def shoot(pw, size, ids):
    return None

run.shoot, run.use = shoot, use
if __name__ == "__main__":
    sys.argv.append("--use")
    asyncio.run(run.main())
