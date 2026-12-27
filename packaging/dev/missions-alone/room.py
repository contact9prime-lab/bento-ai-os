"""The same live server and scripted AI as run.py: the room a mission is worked in, on the whole screen from its first
minute, and /goals, /missions and /projects in Chat.

    .venv/bin/python packaging/dev/missions-alone/room.py OUT_DIR [TREE] [--photos | --use]"""
import asyncio
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import brain  # noqa: E402
import run  # noqa: E402

run.SEED = run.SEED.replace('print(json.dumps({"class"', "ROAD = json.loads(r'''" + json.dumps(brain.ROAD) + "''')\n" + r'''from agentos import pursuitgrow as grow
now = real()
grow.keep(store, p["id"], {"road": grow.read_road(ROAD["road"]), "learned": grow.read_learned(ROAD["learned"])})
import os
folder = os.path.join(cfg["workspace"], "missions", p["flow"]); os.makedirs(folder, exist_ok=True)
open(os.path.join(folder, "09-invitation.md"), "w").write("# An evening to try it\n\nCome and make one bowl. No experience, no kit to bring.\n\nTuesday at seven, two hours, clay and firing included.\n\nBring a friend and you both pay half.\n")
for s in pm.steps(store, p["id"], 9):
    if s["state"] == "judged":
        store.db.execute("UPDATE pursuit_steps SET file=? WHERE id=?", ("missions/" + p["flow"] + "/09-invitation.md", s["id"])); store.db.commit(); break
print(json.dumps({"class"''')

OUT, call, check = run.OUT, run.call, run.check
LEFT = "()=>{const v=[...document.querySelectorAll('#workroom button')].filter(e=>e.checkVisibility()),r=v.map(e=>e.getBoundingClientRect()),hit=[];for(let i=0;i<r.length;i++)for(let j=i+1;j<r.length;j++)if(Math.min(r[i].right,r[j].right)-Math.max(r[i].left,r[j].left)>2&&Math.min(r[i].bottom,r[j].bottom)-Math.max(r[i].top,r[j].top)>2)hit.push(v[i].textContent+' x '+v[j].textContent);return {small:v.filter(e=>e.getBoundingClientRect().height<43.5).map(e=>e.textContent),hit}}"


async def shoot(pw, size, ids):
    b = await pw.chromium.launch()
    p = await run.page(b, size, room=True)
    await p.evaluate("()=>{" + run.CLEAR + f"lookOpen({{kind:'mission',id:'{ids['class']}'}})}}")
    await p.wait_for_selector("#workroom .wr-h", timeout=15000)
    await p.wait_for_timeout(700)
    await p.screenshot(path=str(OUT / f"room-0-{size}.png"))              # the words are there before the picture is
    shots = await p.evaluate("()=>WR.d.chapters.map(c=>c.shot)")
    check(shots[0] == "room" and {"found", "plan"} <= set(shots), f"{size}: it is told in chapters {shots}")
    for i, s in enumerate(shots):
        await p.evaluate(f"()=>wrGo({i},true)")
        for _ in range(240):
            if await p.evaluate("()=>{const i=document.querySelector('.wr-pic.in');return !!i&&i.src.endsWith('/'+WR.d.chapters[WR.at].shot)&&document.querySelectorAll('.wr-pic').length===1}"):
                break
            await p.wait_for_timeout(250)
        else:
            check(False, f"{size}: the picture of {s} never came")
        await p.wait_for_timeout(700)
        await p.screenshot(path=str(OUT / f"room-{s}-{size}.png"))
        m = await p.evaluate(LEFT)
        check(not m["hit"], f"{size} {s}: no control on another {m['hit'][:3] or ''}")
        if size == "phone":
            check(not m["small"], f"{size} {s}: every control is a fingertip tall {m['small'][:3] or ''}")
    await p.keyboard.press("Escape")
    check(not await p.evaluate("()=>WR.on"), f"{size}: Escape closes it")
    await p.evaluate("()=>openApp('chat')")
    await p.wait_for_timeout(1200)
    for i, cmd in enumerate(("/goals", "/missions", "/missions 1")):
        await p.fill("#input", cmd)
        await p.keyboard.press("Escape")
        await p.evaluate("()=>send()")
        await p.wait_for_timeout(2200)
        await p.screenshot(path=str(OUT / f"slash-{i}-{size}.png"))
    text = await p.inner_text("#feed")
    check("Your goals" in text and "Your missions" in text and "The way there" in text, f"{size}: /goals and /missions answer in Chat")
    check(not p.errs, f"{size}: no errors on the page {p.errs[:2] or ''}")
    await b.close()


async def use(pw, home, start, stop):
    b = await pw.chromium.launch()
    p = await run.page(b, "desktop", room=True)
    made = call("POST", "/api/pursuits", {"title": "Ten regulars for the Sunday workshop", "target": "10 people who come every week", "measure": "Names on the list", "unit": "regulars", "from_n": 0, "to_n": 10, "company": "Clay Room"})
    await p.bring_to_front()
    try:
        await p.wait_for_selector("#workroom.in .wr-h", timeout=8000)
        check("Sunday workshop" in await p.inner_text("#workroom .wr-h"), "use: a mission that starts opens its room by itself")
    except Exception:
        check(False, "use: a mission that starts opens its room by itself")
    await p.screenshot(path=str(OUT / "use-first-second.png"))
    over = await p.evaluate("""()=>{const top=e=>{const r=e.getBoundingClientRect(),x=document.elementFromPoint(r.x+r.width/2,r.y+r.height/2);return !!x&&(e.contains(x)||x.contains(e)&&x!==document.body&&!x.closest('#workroom'))};
      toast('A card that needs you');const t=[...document.querySelectorAll('#toasts .toast')].pop();
      const c=document.createElement('div');c.className='approval ap-float';c.textContent='May I send this?';document.body.append(c);const got=[top(t),top(c)];c.remove();return got}""")
    check(all(over), f"use: an approval and a notice come over the room {over}")
    for i in range(3):
        await p.wait_for_timeout(9000)
        await p.screenshot(path=str(OUT / f"use-start-{i}.png"))
    print("  the room after half a minute:", await p.evaluate("()=>WR.d&&WR.d.chapters.map(c=>c.eye+': '+c.say)"))
    check(bool(made), "use: it was kept")
    check(not p.errs, f"use: no errors on the page {p.errs[:2] or ''}")
    await b.close()


run.shoot, run.use, run.TERMINAL = shoot, use, "Fill the try-out evenings"
if __name__ == "__main__":
    asyncio.run(run.main())
