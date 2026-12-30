"""The right side of a chat, live: what the chat is about and its controls, on the home of missions-alone/run.py.

    .venv/bin/python packaging/dev/chat-side/run.py OUT_DIR [TREE] [--desk | --phone]      (about a minute)

Every press is read back from the server. The one that matters most: another goal is open in the Goals window while a goal is
paused from the chat's side, and only the right one stops. Only the AI is scripted."""
import asyncio
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "missions-alone"))
import run                                                            # noqa: E402
from run import MEASURE, OUT, call, check, page                        # noqa: E402

SIZE = "phone" if "--phone" in sys.argv else "desk"
TOP = MEASURE.replace("(WM.wins.get('jobs')||winsOf('jobs')[0])", "([...WM.wins.values()].filter(w=>w.el.checkVisibility()).sort((a,b)=>b.el.style.zIndex-a.el.style.zIndex)[0])")


async def shot(p, name):
    await p.evaluate("()=>document.querySelectorAll('#toasts .toast').forEach(x=>x.remove())")
    await p.wait_for_timeout(700)
    await p.screenshot(path=str(OUT / f"side-{name}-{SIZE}.png"))
    m = await p.evaluate(TOP, [".cright" if SIZE == "phone" else "none", 43.5])
    check(not m["wide"], f"{SIZE} {name}: nothing too wide {m['wide'] or ''}")
    if SIZE == "phone":
        check(not m["small"], f"{SIZE} {name}: every control is a fingertip tall {m['small'][:4] or ''}")


async def shoot(pw, size, ids):
    if size != SIZE:
        return
    b = await pw.chromium.launch()
    p = await page(b, SIZE)
    pid, phone = ids["class"], SIZE == "phone"
    one = lambda i=pid: call("GET", f"/api/pursuits/{i}")             # noqa: E731
    gid = one()["goal_id"]
    cid = call("GET", f"/api/goals/{gid}")["conversation_id"]
    side = p.locator(".cright")

    async def show():
        if phone and not await side.is_visible():
            await p.locator("#cr-toggle").click()
        await side.wait_for()
    # ---- no chat open: everything, one press from its chat ----
    await p.evaluate("()=>{openApp('chat');const w=winsOf('chat')[0]||WM.wins.get('chat');if(w&&!document.body.classList.contains('phone'))toggleMax(w)}")
    await p.wait_for_timeout(1200)
    await show()
    await p.locator(f".cright [data-goal='{gid}']").wait_for(timeout=15000)
    await shot(p, "home")
    await p.locator(f".cright [data-goal='{gid}']").first.click()
    await p.wait_for_function(f"()=>currentConv==='{cid}'", timeout=8000)
    check(True, f"{SIZE}: a goal on the side opens its chat in the middle")
    # ---- the goal's own chat ----
    await show()
    try:
        await p.locator(".cright [data-side=goal]").wait_for(timeout=8000)
    except Exception:                                                 # noqa: BLE001
        check(False, f"{SIZE}: the goal's side is drawn. errors {p.errs[:3]} text {(await side.inner_text())[:200]!r} {await p.evaluate('()=>{try{csdPaint();return String(CSIDE.cid)+JSON.stringify(CSIDE.d||0).slice(0,300)}catch(e){return e.stack.slice(0,600)}}')}")
        return
    said = await side.inner_text()
    check("Fill" in said and "Missions" in said.title() and "The way there" in said.title().replace("There", "there").replace("Way", "way"), f"{SIZE}: beside it, the goal, its missions and the way there: {' / '.join(said.split(chr(10)))[:200]}")
    await shot(p, "goal")
    # another goal is on screen in the Goals window, and what is pressed here acts on THIS one
    other = next((g for g in call("GET", "/api/goals")["goals"] if g["id"] != gid and g.get("working")), None)
    if other and not phone:
        await p.evaluate(f"()=>goalOpen('{other['id']}')")
        await p.wait_for_timeout(1500)
        await p.evaluate("()=>{const w=winsOf('chat')[0]||WM.wins.get('chat');focusWin(w)}")
    st = one()["state"]
    await side.get_by_role("button", name="Pause" if st == "active" else "Carry on").first.click()
    await p.wait_for_timeout(1500)
    now = one()["state"]
    check(st != now, f"{SIZE}: pressed on the side, the goal goes from {st} to {now}")
    if other and not phone:
        oid = (other.get("working") or {}).get("id")
        check(not oid or one(oid)["state"] == ((other.get("working") or {}).get("state") or "active"), "and the goal open in the other window didn't move")
    await p.wait_for_function("(n)=>[...document.querySelectorAll('.cright button')].some(x=>x.textContent.trim()===n)", arg="Carry on" if now == "paused" else "Pause", timeout=8000)
    await side.get_by_role("button", name="Carry on" if now == "paused" else "Pause").first.click()
    await p.wait_for_timeout(1200)
    check(one()["state"] == st, f"{SIZE}: and back again")
    await side.get_by_role("button", name="Open the goal").click()
    await p.wait_for_function(f"()=>GOALS.id==='{gid}'&&!!goalRoot()", timeout=8000)
    check(True, f"{SIZE}: Open the goal opens its own window")
    # ---- the goal's own page: its chat in the middle, everything else beside it, and back ----
    await p.wait_for_timeout(1500)
    if not phone:
        await p.evaluate("()=>{const w=goalWin();if(!w.maxed)toggleMax(w)}")
        await p.wait_for_timeout(900)
        two = "()=>{const a=goalRoot().querySelector('.k-aside'),c=a.querySelector('.k-chat').getBoundingClientRect(),q=a.querySelector('.k-beside').getBoundingClientRect();return [Math.round(c.left),Math.round(c.width),Math.round(c.height),Math.round(q.left),Math.round(q.width)]}"
        m = await p.evaluate(two)
        check(m[0] < m[3] and m[1] > m[4] and m[2] > 600, f"the chat is in the middle and the goal beside it {m}")
        await shot(p, "page-chat")
        await p.locator("[data-lay=chat]").click()
        await p.wait_for_timeout(900)
        m = await p.evaluate(two)
        check(m[0] > m[3] and m[1] < m[4], f"one press puts the page back in the middle {m}")
        await shot(p, "page-page")
        await p.locator("[data-lay=page]").click()
        mid = (one().get("missions") or one().get("sent") or [{}])[0].get("id")
        if mid:
            await p.evaluate(f"()=>missionOpen('{mid}',true)")
            await p.wait_for_timeout(2500)
            await shot(p, "mission-chat")
    # ---- a project's chat, and the project's own page ----
    call("POST", "/api/projects", {"name": "clay-room-site", "title": "Clay Room site", "kind": "landing", "brief": {"goal": "Fill the evening classes"}, "company": {"mode": "none"}})
    pr = {}
    for _ in range(40):
        await p.wait_for_timeout(300)
        pr = next((x for x in call("GET", "/api/projects")["projects"] if x["name"] == "clay-room-site"), {})
        if pr:
            break
    pc = call("POST", "/api/projects/clay-room-site/chat", {}).get("conversation_id")
    check(bool(pr and pc), "a project with a chat of its own")
    await p.evaluate(f"()=>{{openApp('chat');openConv('{pc}')}}")
    await p.wait_for_timeout(900)
    await show()
    await p.locator(".cright [data-side=project]").wait_for(timeout=12000)
    await shot(p, "project")
    said = await side.inner_text()
    check("Clay Room site" in said and "The team" in said and "Versions" in said, f"{SIZE}: beside a project's chat, the project: {' / '.join(said.split(chr(10)))[:160]}")
    row = side.locator("[data-flow]").first
    if await row.count():
        check("Off. Open it to turn it on" in await row.inner_text(), "a mission that is off says so, and opens where it's read before it's turned on")
    await side.get_by_role("button", name="Open the project").click()
    await p.wait_for_function("()=>PROJ.one&&PROJ.one.name==='clay-room-site'&&!!projBody()", timeout=12000)
    if not phone:
        await p.evaluate("()=>{const w=projWin();if(!w.maxed)toggleMax(w)}")
    await p.wait_for_timeout(1200)
    await shot(p, "project-page")
    # ---- the panel of an app: the app beside its chat ----
    app = call("POST", "/api/apps", {"name": "Evening list", "html": "<!doctype html><title>Evening list</title><h1>Evening list</h1>"})
    aid = app.get("id") or (app.get("app") or {}).get("id")
    ac = call("POST", "/api/conversations", {"title": "Evening list", "origin": "copilot:ua_" + str(aid)}).get("id")
    check(call("GET", f"/api/chat/side/{ac}")["about"] == {"kind": "app", "id": aid, "title": "Evening list"}, "an app's chat is about the app")
    await p.wait_for_timeout(1200)
    await p.evaluate(f"()=>{{openApp('chat');openConv('{ac}')}}")
    await p.wait_for_timeout(900)
    await show()
    await p.locator(".cright [data-side=app]").wait_for(timeout=10000)
    await shot(p, "app")
    await side.get_by_role("button", name="In App Studio").click()
    await p.wait_for_function(f"()=>STUDIO.sel==='{aid}'", timeout=8000)
    check(True, f"{SIZE}: and App Studio opens on it")
    # ---- an ordinary chat ----
    new = call("POST", "/api/conversations", {"title": "Names for the evening classes"})
    await p.evaluate(f"()=>{{openApp('chat');openConv('{new['id']}')}}")
    await p.wait_for_timeout(900)
    await show()
    await p.locator(".cright [data-side=further]").wait_for(timeout=10000)
    await shot(p, "plain")
    if not phone:
        await p.locator("#cr-toggle").click()
        check(not await side.is_visible(), "one press puts the side away")
        await p.locator("#cr-toggle").click()
        check(await side.is_visible(), "and one brings it back")
    check(not p.errs, f"{SIZE}: no errors on the pages {p.errs[:3] or ''}")
    await b.close()


async def use(pw, home, start, stop):
    return


if __name__ == "__main__":
    run.shoot, run.use, run.LAY = shoot, use, "chat"
    asyncio.run(run.main())
    print(json.dumps({"findings": len(run.FINDINGS)}))
