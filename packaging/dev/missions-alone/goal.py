"""The same live server and scripted AI as run.py, for a goal and its mission being one thing: Bento started
from the goal's own page, its plan ticked, its question answered there, a step of yours heard, and one finish.

    .venv/bin/python packaging/dev/missions-alone/goal.py OUT_DIR [TREE] [--photos | --use]"""
import asyncio
import json
import re
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import run  # noqa: E402

run.SEED = run.SEED.replace('print(json.dumps({"class"', r'''from agentos import goals as gm, goalwork as gw
day = lambda n: (dt.date.today() + dt.timedelta(days=n)).isoformat()
g = gm.create(cfg, store, "Fill the Thursday class", target="40 students on the class list", due=due, company="Clay Room", unit="students", from_n=12, to_n=40, plan=[
    {"title": "Count who is on the class list", "by": "bento"}, {"title": "Hold a try-out evening", "by": "you", "due": day(-9)}, {"title": "Write to people who came once", "by": "bento"},
    {"title": "Invite last month's visitors back", "by": "bento"}, {"title": "Ask the three regulars to bring a friend", "by": "you", "due": day(0), "detail": "They know the most people"},
    {"title": "25 on the list?", "kind": "checkpoint", "due": day(20)}, {"title": "Pick the dates for February", "by": "bento", "due": day(24)}])["goal"]
rows = {s["title"]: s for s in gm.steps(store, g["id"])}
for i, found in (("Count who is on the class list", "19 on the list. 12 heard of it from a friend."), ("Hold a try-out evening", ""), ("Write to people who came once", "Nine wrote back and two joined.")):
    gm.set_step(store, rows[i]["id"], "done", result=found, who="Bento" if found else "you")
gw.tie(cfg, store, p["id"], g["id"])
pm._set(store, p["id"], next_look=end + 2 * 86400 - 5000, look_why="Most answers come within two days")
store.db.execute("UPDATE goal_steps SET state='doing' WHERE id=?", (rows["Invite last month's visitors back"]["id"],))
sat = gm.create(cfg, store, "Open the studio on Saturdays", target="40 people in Saturday classes", due=day(80), company="Clay Room", unit="people", from_n=3, to_n=40, plan=[
    {"title": "Work out what a Saturday costs to run", "by": "bento"}, {"title": "Find out which weekend classes nearby sell out", "by": "bento"},
    {"title": "Ask Dana whether she can teach on Saturdays", "by": "you", "due": day(0), "detail": "She has said she'd like more hours"},
    {"title": "Write the page for the website", "by": "bento"}, {"title": "Invite the evening students", "by": "bento"}])["goal"]
room = gm.create(cfg, store, "Rent a second room for the Monday class", target="A signed lease", due=day(60), company="Clay Room", plan=[{"title": "List rooms with a kiln", "by": "bento"}, {"title": "Visit two", "by": "you"}])["goal"]             # said another way: the one Bento works on already has a goal of its own
draft = gm.preview(cfg, store, {"title": "Launch a spring course", "target": "Twelve people have paid", "due": day(75), "start": "", "why": "", "unit": "people", "from_n": 0, "to_n": 12, "company": "Clay Room", "plan": [
    {"title": "See which past courses filled, and at what price", "by": "bento"}, {"title": "Decide the six evenings", "by": "you", "due": day(2)}, {"title": "Write the course page", "by": "bento", "due": day(4)},
    {"title": "Invite everybody who came last year", "by": "bento", "due": day(6)}, {"title": "How many can you teach at once?", "kind": "question"}]})
extra = {"tied": g["id"], "sat": sat["id"], "roomgoal": room["id"], "draft": draft}
print(json.dumps({**extra, "class"''')

CLEAR, OUT, call, check = run.CLEAR, run.OUT, run.call, run.check
SAT = "Open the studio on Saturdays"
GOALS = "document.querySelectorAll('.k-scrim').forEach(t=>t.remove());"


async def shoot(pw, size, ids):
    b = await pw.chromium.launch()
    p = await run.page(b, size)
    root = "goalRoot()"

    async def shot(name, js, wait=1500):
        await p.evaluate("()=>{" + CLEAR + js + "}")
        await p.wait_for_timeout(wait)
        await p.evaluate("()=>{const r=goalRoot();if(r)r.id='gr'}")
        await p.screenshot(path=str(OUT / f"{name}-{size}.png"))
        m = await p.evaluate(run.MEASURE, ["#gr", 43.5])
        check(not m["wide"], f"{size} {name}: nothing wider than its window {m['wide'] or ''}")
        check(not m["hit"], f"{size} {name}: no control on another {m['hit'][:3] or ''}")
        if size == "phone":
            check(not m["small"], f"{size} {name}: every control is a fingertip tall {m['small'][:4] or ''}")
    await shot("goal-list", "openApp('goals');GOALS.view='list';winRoom(goalWin().el?goalWin():openApp('goals'),1240);goalLoad()", 2500)
    await shot("goal-working", f"goalOpen('{ids['tied']}')", 2500)
    text = await p.inner_text("#gr")
    check("The way there" in text and "Paused" not in text, f"{size}: the goal's page has its thinking and its missions, and the goal is on")
    see = p.locator("[data-pulse] [data-held=see]")                   # the card says it waits for a yes, and one button goes to it
    check(await see.count() == 1, f"{size}: a yes that waits beside its mission is one press from the top of the page")
    if await see.count():
        await see.click()
        row = None
        for _ in range(12):                                           # marked for under two seconds, and a repaint may take the mark sooner
            await p.wait_for_timeout(150)
            row = await p.evaluate("()=>{const e=document.querySelector('[data-atwork] [data-mission].k-seek');if(!e)return null;const r=e.getBoundingClientRect();return {y:r.top,b:r.bottom,tall:innerHeight}}") or row
        check(bool(row) and row["y"] >= 0 and row["b"] <= row["tall"], f"{size}: and it brings that mission on screen, marked for a moment {row or ''}")
        await p.evaluate(f"()=>{{{root}.scrollTop=0}}")
    if size == "phone":
        await shot("goal-way", f"goalTab('way');{root}.querySelector('[data-way]').scrollIntoView();{root}.scrollTop-=14")
    await shot("goal-offer", f"goalOpen('{ids['sat']}')", 2300)
    if size == "phone":
        await shot("goal-offer-2", f"[...{root}.querySelectorAll('button')].find(x=>['What it may do','Start one'].includes(x.textContent)).click();setTimeout(()=>{{{root}.querySelector('[data-goal=start]').scrollIntoView({{block:'end'}});{root}.scrollTop+=70}},900)", 2000)
    await shot("goal-untied", f"goalOpen('{ids['roomgoal']}')", 2300)
    await shot("goal-plan", f"goalStartNew('');GOALS.draft={json.dumps(ids['draft'])};goalPaint();setTimeout(()=>{{{root}.scrollTop=99999}},500)", 1500)
    check(not p.errs, f"{size}: no errors on the page {p.errs[:2] or ''}")
    await b.close()


async def use(pw, home, start, stop):
    """Pressed on a phone and read back from the server."""
    b = await pw.chromium.launch()
    p = await run.page(b, "phone")
    gid = run.IDS["sat"]
    goal = lambda: call("GET", f"/api/goals/{gid}")                     # noqa: E731
    step = lambda t: next(s for s in goal()["steps"] if s["title"].startswith(t))  # noqa: E731
    sent = lambda: (home / "sent.jsonl").read_text().splitlines() if (home / "sent.jsonl").exists() else []  # noqa: E731

    async def until(what, fn, secs=40):
        ok = None
        for _ in range(int(secs * 4)):
            ok = fn()
            if ok:
                break
            await p.wait_for_timeout(250)
        check(bool(ok), "use: " + what)
        return ok
    t0 = time.time()
    await p.evaluate(f"()=>goalOpen('{gid}')")
    k = p.locator(".win .k").first
    await k.get_by_role("button", name=re.compile("What it may do|Start one")).first.click()
    await k.locator("[data-goal=start]").click()
    await until("Start on the goal's page puts Bento to work", lambda: goal()["mission"])
    print(f"       {time.time() - t0:.1f} s from opening the goal to a mission on it")
    check(goal()["state"] == "active" and goal()["mission"]["to_n"] == 40, "use: the goal is still on, with the same finish")
    await k.locator("[data-pulse]").first.wait_for()
    await p.evaluate("()=>{if(typeof WR==='object'&&WR.on)wrClose()}")
    await until("it studied and took the first step of the goal's own plan", lambda: step("Work out what a Saturday costs")["state"] == "doing" or step("Work out")["state"] == "done")
    await until("what it learned added a step to the plan", lambda: any(s["title"].startswith("Compare who came") for s in goal()["steps"]))
    await until("a step that would go out waits on the goal's page", lambda: any(a["kind"] == "action" for a in goal()["mission"]["waiting"]))
    print(f"       {time.time() - t0:.1f} s to the first thing waiting there")
    check(step("Work out")["state"] == "doing" and not sent(), "use: the step isn't ticked while it waits, and nothing went out")
    await p.wait_for_timeout(3600)
    await p.screenshot(path=str(OUT / "use-waiting-phone.png"))
    await k.locator("[data-ask=yes]").first.click()
    await until("Yes there does that exact step, once", lambda: len(sent()) == 1)
    await until("and the plan's step is ticked", lambda: step("Work out")["state"] == "done")
    await p.evaluate("()=>{GOALS.tab='plan';goalPaint()}")                    # your own steps are on the plan
    if not await k.get_by_role("button", name="I did it", exact=True).count():        # something else waits first: open the step itself
        await k.get_by_text("Ask Dana whether").last.click()
        await p.wait_for_timeout(700)
        await p.screenshot(path=str(OUT / "use-step-phone.png"))
    await p.get_by_role("button", name="I did it", exact=True).last.click()
    await until("your own step, done on the goal, is heard by the mission", lambda: any("Ask Dana" in x["text"] for x in call("GET", "/api/pursuits/" + goal()["mission"]["id"])["log"] if x["kind"] == "you"))
    call("PUT", f"/api/goals/{gid}", {"to_n": 45})
    check(goal()["mission"]["to_n"] == 45, "use: a finish changed on the goal is the mission's too")
    await p.wait_for_timeout(1500)
    await k.get_by_role("button", name="Pause", exact=True).click()
    await until("Pause there pauses it, and the goal stays", lambda: goal()["mission"]["state"] == "paused" and goal()["state"] == "active")
    await p.wait_for_timeout(1200)
    await p.screenshot(path=str(OUT / "use-after-phone.png"))
    rid = run.IDS["roomgoal"]
    await p.evaluate(f"()=>goalOpen('{rid}')")
    await p.get_by_role("button", name="Make them one").click()
    await until("one that was already working is tied to its goal", lambda: (call("GET", f"/api/goals/{rid}")["mission"] or {}).get("id") == run.IDS["room"])
    check(not p.errs, f"use: no errors on the page {p.errs[:2] or ''}")
    await b.close()


run.shoot, run.use = shoot, use
if __name__ == "__main__":
    asyncio.run(run.main())
