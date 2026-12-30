"""The goal thinks and its missions do, on screen: a goal somebody keeps is given to Bento, it sets smaller goals and sends two
missions out at once; one hands back while the other waits for a yes; the finish is changed on the page, and what happens to each
mission is asked first; a mission of the person's own joins the goal and leaves it.

    .venv/bin/python packaging/dev/missions-alone/split.py OUT_DIR [TREE] [--desk | --phone]

Every press is read back from the server. Uses run.py's home, stand-in service and model (BRAIN_THINK=4 to see them work)."""
import asyncio
import json
import sys

import run
from run import MEASURE, OUT, call, check, page

SIZE = "phone" if "--phone" in sys.argv else "desk"
STANDING = {"name": "class-log", "description": "Counts who came each evening", "roster": ["analyst"], "mission": "Count who came and write it down.", "enabled": True,
            "triggers": [{"kind": "cron", "config": {"type": "daily", "at": "21:30"}}]}


async def shot(p, name, top=0, root="none", near=""):
    await p.evaluate("([t,near])=>{document.querySelectorAll('#toasts .toast').forEach(x=>x.remove());const k=[...document.querySelectorAll('.win')].filter(w=>w.checkVisibility()).sort((a,b)=>b.style.zIndex-a.style.zIndex)[0]?.querySelector('.k');"
                     "if(!k)return;if(near){const e=document.querySelector(near);if(e)e.scrollIntoView({block:'start'})}else k.scrollTop=t}", [top, near])
    await p.wait_for_timeout(500)
    await p.screenshot(path=str(OUT / f"split-{name}-{SIZE}.png"))
    m = await p.evaluate(MEASURE.replace("(WM.wins.get('jobs')||winsOf('jobs')[0])", "([...WM.wins.values()].filter(w=>w.el.checkVisibility()).sort((a,b)=>b.el.style.zIndex-a.el.style.zIndex)[0])"), [root, 43.5])
    check(not m["wide"] and not m["hit"], f"{SIZE} {name}: nothing too wide, nothing on another control {m['wide'] or ''} {m['hit'][:3] or ''}")
    if SIZE == "phone":
        check(not m["small"], f"{SIZE} {name}: every control is a fingertip tall {m['small'][:4] or ''}")


async def photos(pw, ids):
    """What four weeks behind it look like: the goal's page, all of its thinking, one mission, the list."""
    b = await pw.chromium.launch()
    p = await page(b, SIZE)
    gid = call("GET", f"/api/pursuits/{ids['class']}")["goal_id"]
    await p.evaluate(f"()=>goalOpenAt('{gid}')")
    await p.locator("[data-atwork]").wait_for()
    await p.wait_for_timeout(1200)
    text = await p.inner_text(".win .k")
    for w in ("What it is trying to do now", "Fill two try-out evenings", "The way there", "Thinking", "Change the goal"):
        check(w in text, f"{SIZE}: the goal's page says “{w}”")
    await shot(p, "weeks")
    await p.evaluate("()=>goalTab('way')")
    await shot(p, "weeks-way", near="[data-way]")
    # a smaller goal that was reached still says what was sent for it
    done = p.locator("[data-way] .k-road li.done button").first
    if await done.count():
        await done.click()
        await p.wait_for_timeout(500)
        check(await p.locator("[data-stop=done]").count() == 1, f"{SIZE}: a reached smaller goal opens with what was sent for it")
        await shot(p, "weeks-reached", near="[data-way]")
    await p.evaluate("()=>{GOALS.stop='';goalTab('way')}")
    await shot(p, "weeks-end", top=99999)
    await p.evaluate("()=>goalTab('think')")
    await p.locator("[data-mind=open]").first.click()
    await p.locator(".win .k-tab", has_text="What it thinks").wait_for()
    await p.wait_for_timeout(700)
    await shot(p, "mind")
    for part in ("research", "data", "knows", "ran", "plan"):
        await p.evaluate(f"()=>pursuitTab('{part}')")
        await p.wait_for_timeout(1200)
        await shot(p, "mind-" + part)
    # a mission opens from its goal in the goal's own window, says where it sits, and leads back
    sid = next(m["id"] for m in call("GET", f"/api/pursuits/{ids['class']}")["missions"])
    await p.evaluate("()=>{goalMindBack();goalTab('way')}")
    await p.locator(f"[data-atwork] [data-mission='{sid}'] .k-row, [data-atwork] .k-row[data-mission='{sid}']").first.click()
    await p.locator("[data-thread]").wait_for()
    await p.wait_for_timeout(1500)
    here = await p.evaluate("()=>({inGoal:!!document.querySelector('[data-in-goal]'),jobs:winsOf('jobs').length,parts:[...document.querySelectorAll('[data-thread] li')].map(l=>l.innerText.replace(/\\s+/g,' ').trim()),"
                            "doors:document.querySelectorAll('[data-thread] button').length,chat:!!document.querySelector('[data-in-goal]').closest('.k-duo').querySelector('.cp-feed,.k-chat')})")
    check(here["inGoal"] and not here["jobs"], f"{SIZE}: a mission opened from its goal stays in the goal's window {here}")
    check(len(here["parts"]) == 3 and here["parts"][0].startswith("Goal") and "Smaller goal" in here["parts"][1] and here["parts"][2].startswith("This mission") and here["doors"] == 2, f"{SIZE}: it says where it sits, top down, and two parts are doors {here['parts']}")
    check(here["chat"], f"{SIZE}: the goal's chat is beside it")
    await shot(p, "weeks-mission")
    await p.locator("[data-thread] button").nth(1).click()
    await p.locator("[data-way]").wait_for()
    check(await p.evaluate("()=>GOALS.view==='one'&&!!document.querySelector('[data-way] .k-road li.picked')"), f"{SIZE}: its smaller goal leads back to the way there, on that smaller goal")
    await p.evaluate("()=>{openApp('jobs');jobGo('list')}")
    await p.locator("[data-goal-group]").first.wait_for()
    await p.wait_for_timeout(1500)
    grp = await p.evaluate("()=>[...document.querySelectorAll('[data-goal-group]')].map(g=>({head:!!g.querySelector('[data-goal-head]'),under:g.querySelectorAll('.k-nest-u [data-mission]').length}))")
    check(grp and all(g["head"] for g in grp) and sum(g["under"] for g in grp) >= 1, f"{SIZE}: in Missions each goal is a heading with its missions under it {grp}")
    await shot(p, "weeks-list")
    # from Missions it opens there, with the same way back to its goal
    await p.locator(f"[data-goal-group] [data-mission='{sid}'] .k-row, [data-goal-group] .k-row[data-mission='{sid}']").first.click()
    await p.locator("[data-thread]").wait_for()
    await p.wait_for_timeout(1200)
    await shot(p, "weeks-mission-list")
    await p.locator("[data-thread] button").first.click()
    await p.wait_for_timeout(1200)
    check(await p.evaluate("()=>GOALS.view==='one'&&!!goalRoot()&&goalRoot().checkVisibility()"), f"{SIZE}: from Missions, its goal is one tap away")
    check(not p.errs, f"{SIZE}: no errors on the pages {p.errs[:3] or ''}")
    await b.close()


async def life(pw):
    b = await pw.chromium.launch()
    p = await page(b, SIZE)

    async def until(what, fn, secs=40):
        ok = None
        for _ in range(int(secs * 4)):
            ok = fn()
            if ok:
                break
            await p.wait_for_timeout(250)
        check(bool(ok), f"{SIZE}: {what}")
        return ok or {}

    async def see(sel, text=None, secs=15):
        try:
            await p.locator(sel, has_text=text).first.wait_for(timeout=secs * 1000)
            ok = True
        except Exception:                                             # noqa: BLE001
            ok = False
        check(ok, f"{SIZE}: on screen: {sel} {text or ''}")
        return ok
    r = call("POST", "/api/flows", STANDING)
    check("error" not in r, f"a mission of their own is kept {r.get('error') or ''}")
    g = call("POST", "/api/goals", {"title": "Fill the Monday pottery class", "target": "40 students on the Monday list", "unit": "students", "from_n": 19, "to_n": 40, "steps": []})
    gid = (g.get("goal") or g)["id"]
    one = lambda: call("GET", f"/api/goals/{gid}")                    # noqa: E731
    await p.evaluate(f"()=>goalOpen('{gid}')")
    await p.get_by_role("button", name="Start", exact=False).first.wait_for()
    await shot(p, "before")
    await p.locator("[data-goal=start]").first.click()
    await until("one press and Bento is on it", lambda: one()["mission"])
    await see("[data-pulse]", "")
    await until("it sets smaller goals on the way", lambda: len(one()["aims"]) == 4)
    await until("two missions are out at once", lambda: len([m for m in one()["mission"]["missions"] if m["standing"]["state"] in ("working", "yes")]) == 2, 60)
    await p.evaluate("()=>{if(typeof WR==='object'&&WR.on)wrClose()}")          # its room opened on the Stage by itself, as it should; now the page
    await p.wait_for_timeout(900)
    await see("[data-onnow] [data-mission]", "")
    # as many doors as missions the page knows are out (the stand-in AI is quick: one may be back already)
    d = await p.evaluate("()=>({doors:document.querySelectorAll('[data-onnow] [data-mission]').length,out:Math.min(4,(GOALS.one.mission.missions||[]).filter(x=>['working','yes','next'].includes(x.standing.state)).length)})")
    check(1 <= d["doors"] <= d["out"] <= d["doors"] + 1, f"{SIZE}: what is out is listed under the card, but the one whose yes is on the card {d}")
    await shot(p, "working")
    ms = lambda: one()["mission"]["missions"]                          # noqa: E731
    cmp_ = next(m for m in ms() if m["title"].startswith("Compare"))
    inv = next(m for m in ms() if m["title"].startswith("Invite"))
    await p.evaluate("()=>goalTab('way')")                              # it may be back by now, and then it isn't on Now any more
    await p.locator(f"[data-mission='{cmp_['id']}'] .k-row, .k-row[data-mission='{cmp_['id']}']").first.click()
    await see(".k-head", "Compare who came")
    await p.wait_for_timeout(1200)
    await shot(p, "mission")
    await until("one hands back while the other waits for a yes", lambda: any(m["id"] == inv["id"] and m["standing"]["state"] == "yes" for m in ms()) and any(m["id"] == cmp_["id"] and m["standing"]["state"] in ("back", "done") for m in ms()), 60)
    await see(".k-sec", "What it handed back", 20)
    await until("the goal weighed it", lambda: call("GET", f"/api/goals/missions/{cmp_['id']}")["made_of_it"], 40)
    await p.wait_for_timeout(3500)
    await shot(p, "handed-back")
    then = await until("and what the goal sent next is on its page", lambda: call("GET", f"/api/goals/missions/{cmp_['id']}")["then"] or call("GET", f"/api/goals/missions/{cmp_['id']}")["beside"], 30)
    check(bool(then), f"{SIZE}: a mission's page names what else the goal has out")
    await p.evaluate("()=>{openApp('jobs');jobGo('list')}")
    await see("[data-missions=goals]", "Fill the Monday")
    await p.wait_for_timeout(1200)
    await shot(p, "list")
    # a mission of their own joins the goal
    await p.locator("[data-job=class-log]").get_by_role("button", name="Join a goal").click()
    await p.locator(".k-sheet select").select_option(gid)
    await p.wait_for_timeout(400)
    await shot(p, "join", root=".k-sheet")
    await p.locator(".k-sheet").get_by_role("button", name="Join it").click()
    await until("a mission of their own feeds the goal", lambda: any(j["flow"] == "class-log" for j in one()["joined"]))
    # the goal changes: nothing that is out moves before the yes
    await p.evaluate(f"()=>goalOpen('{gid}')")
    await p.locator("[data-pulse]").wait_for()
    await p.wait_for_timeout(1500)
    await shot(p, "yes")
    await p.get_by_role("button", name="Change the goal").click()
    await p.locator(".k-sheet").get_by_label("Number to reach").fill("60")
    await p.locator(".k-sheet").get_by_label("How you'll know").fill("60 students on the Monday list")
    await p.locator(".k-sheet").get_by_role("button", name="Save").click()
    await p.wait_for_timeout(1500)
    await shot(p, "changed")
    t = await until("a changed goal says what happens to each mission", lambda: next((a for a in one()["mission"]["waiting"] if a["kind"] == "turn"), None))
    rows = {r["title"]: r["do"] for r in (t.get("turn") or {}).get("rows") or []}
    check(rows.get("Invite last month's visitors back") == "change" and rows.get("Offer whole evenings to five companies nearby") == "new", f"{SIZE}: each with its own word {rows}")
    await see("[data-moved=goal]", "Yes, go this way")
    await p.wait_for_timeout(800)
    await shot(p, "realign")
    await shot(p, "realign-2", near="[data-moved=goal] .k-road")
    await p.locator("[data-moved=goal] [data-ask=yes]").click()
    await until("a yes moves them", lambda: any(m["title"].startswith("Offer whole") for m in ms()) and next(a for a in one()["aims"] if a["title"].startswith("Sell"))["state"] == "todo")
    await p.wait_for_timeout(1500)
    await shot(p, "after")
    # the person's own smaller goal, and a belief that is wrong
    await p.locator("[data-tab=way]").click()                         # the way there is one tap from the top of the page
    await p.locator("[data-aims=add]").click()
    await p.locator(".k-sheet").get_by_label("What to reach").fill("Tell the school next door")
    await p.locator(".k-sheet").get_by_role("button", name="Add it").click()
    await until("their own smaller goal is on the way there", lambda: any(a["title"] == "Tell the school next door" for a in one()["aims"]))
    await p.wait_for_timeout(900)                                      # the page is drawn again after the smaller goal was added
    await p.locator("[data-tab=think]").click()
    await p.locator("[data-belief]").get_by_role("button", name="That\u2019s wrong").first.click()
    await until("a belief they say is wrong", lambda: any(x["mark"] == "wrong" for x in one()["mission"]["beliefs"]))
    # the yes beside its mission
    await p.evaluate("()=>{GOALS.stop='';goalTab('way')}")
    y = p.locator(f"[data-atwork] [data-mission='{inv['id']}']")
    if await y.get_by_role("button", name="Read it").count():
        await y.get_by_role("button", name="Read it").click()
        await p.wait_for_timeout(500)
        await shot(p, "read", root=".k-sheet")
        await p.keyboard.press("Escape")
    check(not p.errs, f"{SIZE}: no errors on the pages {p.errs[:3] or ''}")
    await b.close()


async def shoot(pw, size, ids):
    if size == SIZE:
        await photos(pw, ids)


async def use(pw, home, start, stop):
    await life(pw)


if __name__ == "__main__":
    run.shoot, run.use = shoot, use
    asyncio.run(run.main())
    print(json.dumps({"findings": len(run.FINDINGS)}))
