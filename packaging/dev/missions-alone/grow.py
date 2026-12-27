"""The same live server and scripted AI as run.py, for a mission that shows its plan and grows: the plan in stages and what
it found out, Rethink it, and one that got there offering what could come next, taken with one tap on a phone.

    .venv/bin/python packaging/dev/missions-alone/grow.py OUT_DIR [TREE] [--photos | --use]"""
import asyncio
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import brain  # noqa: E402
import run  # noqa: E402

run.SEED = run.SEED.replace('print(json.dumps({"class"', "ROAD = json.loads(r'''" + json.dumps(brain.ROAD) + "''')\nONWARD = json.loads(r'''" + json.dumps(brain.ONWARD) + "''')\n" + r'''from agentos import pursuitgrow as grow
now = real()
grow.keep(store, p["id"], {"road": grow.read_road(ROAD["road"]), "learned": grow.read_learned(ROAD["learned"])})
pm.note(store, p["id"], "plan", "It works a better way now: Only try-out evenings, no ads. Because: The ad brought nobody and four in eleven visitors joined.", now - 3 * 86400, data={"grew": True})
for a in pm.asks(store, p["id"]): pm.answer(store, a["id"], False, now=now)
pm._set(store, p["id"], next_look=now + 2 * 86400, look_why="Most answers come within two days")
w = pm.create(cfg, store, {"title": "Fill the Tuesday evening class", "target": "40 students on the list", "measure": "Names on the class list", "unit": "students", "from_n": 19, "to_n": 40, "due": due, "company": "Clay Room"}, now=now - 63 * 86400)
pm.measured(store, w, 40, "class list", now - 3600)
grow.keep(store, w["id"], {"road": [{**s, "state": "done"} for s in grow.read_road(ROAD["road"])], "learned": grow.read_learned(ROAD["learned"])})
pm.set_state(store, w["id"], "reached", "40 students.", now - 1800)
grow.offer(store, pm.get(store, w["id"]), grow.read_onward(json.dumps(ONWARD), pm.get(store, w["id"]), now), now - 1700)
print(json.dumps({"won": w["id"], "class"''')

OUT, call, check = run.OUT, run.call, run.check
ROOT = "goalRoot()"


async def shoot(pw, size, ids):
    b = await pw.chromium.launch()
    p = await run.page(b, size)

    async def shot(name, js, wait=1500):
        await p.evaluate("()=>{" + run.CLEAR + js + "}")
        await p.wait_for_timeout(wait)
        await p.screenshot(path=str(OUT / f"{name}-{size}.png"))
        m = await p.evaluate(run.MEASURE, ["none", 43.5])
        check(not m["wide"], f"{size} {name}: nothing wider than its window {m['wide'] or ''}")
        check(not m["hit"], f"{size} {name}: no control on another {m['hit'][:3] or ''}")
        if size == "phone":
            check(not m["small"], f"{size} {name}: every control is a fingertip tall {m['small'][:4] or ''}")
    await p.evaluate("()=>{winRoom(openApp('goals'),1240)}")
    await shot("plan", f"pursuitOpen('{ids['class']}')", 2600)
    text = await p.evaluate("()=>goalRoot().innerText")
    check("The way there" in text and "Fill the try-out evenings" in text, f"{size}: the way there is on the page")
    await shot("found", "goalMind('research')", 2000)
    check("30 and 40 in 100" in await p.evaluate("()=>goalRoot().innerText"), f"{size}: what it found out is one press away")
    if size == "phone":
        await shot("plan-2", ROOT + ".scrollTop=640")
    await shot("next", f"pursuitOpen('{ids['won']}')", 2600)
    text = await p.evaluate("()=>goalRoot().innerText")
    check("What next, after" not in text and "What next?" in text and "Open a second evening" in text and "came with a friend" in text, f"{size}: one that got there offers what could come next")
    if size == "phone":
        await shot("next-2", ROOT + ".scrollTop=640")
    check(not p.errs, f"{size}: no errors on the page {p.errs[:2] or ''}")
    await b.close()


async def use(pw, home, start, stop):
    b = await pw.chromium.launch()
    p = await run.page(b, "phone")
    k = p.locator(".win .k").first

    async def until(what, fn, secs=30):
        ok = None
        for _ in range(int(secs * 4)):
            ok = fn()
            if ok:
                break
            await p.wait_for_timeout(250)
        check(bool(ok), "use: " + what)
    one = lambda i: call("GET", "/api/pursuits/" + run.IDS[i])                                      # noqa: E731
    waiting = lambda: [i for i in call("GET", "/api/brief")["items"] if "What next" in i["title"]]   # noqa: E731
    check(waiting(), "use: the question is in the Brief as well")
    await p.evaluate(f"()=>pursuitOpen('{run.IDS['won']}')")
    await k.get_by_role("button", name="Go on to this", exact=True).first.click()
    await until("one tap and the same mission goes on, in round 2", lambda: one("won")["state"] == "active" and one("won")["grow"]["round"] == 2)
    check(one("won")["now_n"] is None or one("won")["now_n"] < 40, "use: the second class isn't full because the first one is")
    await until("it studies again first and has a new plan", lambda: one("won")["grow"]["road"])
    check(not [i for i in waiting() if i["state"] == "open"], "use: and the question is gone from the Brief")
    await p.wait_for_timeout(1500)
    await p.screenshot(path=str(OUT / "use-round-2-phone.png"))
    await p.evaluate(f"()=>pursuitOpen('{run.IDS['class']}')")
    await k.get_by_text("Fill the Thursday").first.wait_for()
    await p.wait_for_timeout(900)
    await k.get_by_role("button", name="Rethink it", exact=True).click()
    await until("Rethink it steps back and takes the better way, with why", lambda: "bring a friend" in one("class")["approach"], 40)
    await p.wait_for_timeout(1500)
    await p.screenshot(path=str(OUT / "use-rethought-phone.png"))
    check(not p.errs, f"use: no errors on the page {p.errs[:2] or ''}")
    await b.close()


run.shoot, run.use, run.TERMINAL = shoot, use, "Fill the try-out evenings"
if __name__ == "__main__":
    asyncio.run(run.main())
