"""A goal's chat in Chat, and a goal that offers an app, on screen.

Asked for as "goals chats are not shown in the chat window, are not connected" and "the goal may decide to make an app too as
well if it works out well". On run.py's home with four weeks behind it: the goal's own chat is found under Goals in Chat, says
whose it is and leads back; the goal steps back, offers an app, builds nothing before the yes, and after it the app is the goal's.

    .venv/bin/python packaging/dev/missions-alone/thread.py OUT_DIR [TREE] [--desk | --phone]

Every press is read back from the server. Only the AI is scripted (brain.py)."""
import asyncio
import json
import sys
import time

import run
from run import MEASURE, OUT, call, check, page

SIZE = "phone" if "--phone" in sys.argv else "desk"
TOP = MEASURE.replace("(WM.wins.get('jobs')||winsOf('jobs')[0])", "([...WM.wins.values()].filter(w=>w.el.checkVisibility()).sort((a,b)=>b.el.style.zIndex-a.el.style.zIndex)[0])")


async def shot(p, name, root="none", near=""):
    await p.evaluate("(near)=>{document.querySelectorAll('#toasts .toast').forEach(x=>x.remove());if(near){const e=document.querySelector(near);if(e)e.scrollIntoView({block:'start'})}}", near)
    await p.wait_for_timeout(500)
    await p.screenshot(path=str(OUT / f"thread-{name}-{SIZE}.png"))
    m = await p.evaluate(TOP, [root, 43.5])
    check(not m["wide"] and not m["hit"], f"{SIZE} {name}: nothing too wide, nothing on another control {m['wide'] or ''} {m['hit'][:3] or ''}")
    if SIZE == "phone":
        check(not m["small"], f"{SIZE} {name}: every control is a fingertip tall {m['small'][:4] or ''}")


async def until(what, fn, s=90):
    end = time.time() + s
    while time.time() < end:
        v = fn()
        if v:
            check(True, f"{SIZE}: {what}")
            return v
        await asyncio.sleep(1.5)
    check(False, f"{SIZE}: {what}")
    return None


async def shoot(pw, size, ids):
    if size != SIZE:
        return
    b = await pw.chromium.launch()
    p = await page(b, SIZE)
    pid = ids["class"]
    one = lambda: call("GET", f"/api/pursuits/{pid}")                 # noqa: E731
    gid = one()["goal_id"]
    goal = lambda: call("GET", f"/api/goals/{gid}")                   # noqa: E731
    cid = goal()["conversation_id"]
    apps = lambda: (lambda d: d.get("apps") if isinstance(d, dict) else d)(call("GET", "/api/apps")) or []      # noqa: E731
    check(bool(cid), "the goal has a chat of its own")
    # ---- its chat, in Chat ----
    rows = call("GET", "/api/conversations")
    mine = next((c for c in rows["conversations"] if c["id"] == cid), None)
    check(bool(mine) and mine["tab"] == "goals" and mine["goal"]["id"] == gid and rows["counts"]["goals"] >= 1, f"the server files it under Goals, with its goal {mine and mine.get('tab')}")
    await p.evaluate("()=>openApp('chat')")
    if SIZE == "phone":                                               # on a phone the list of chats is a drawer
        await p.locator("#cs-toggle").click()
    await p.locator("#ctabs [data-tab=goals]").wait_for()
    await p.locator("#ctabs [data-tab=goals]").click()
    await p.locator(f"[data-goal-chat='{gid}']").wait_for()
    await p.wait_for_timeout(600)
    await shot(p, "chat-tab", root=".cside" if SIZE == "phone" else "none")     # on a phone the drawer lies over the chat, as a drawer does
    await p.locator(f"[data-goal-chat='{gid}'] + .conv").click()                  # the row itself, as a finger would: on a phone that shuts the drawer
    await p.locator(f"[data-goal-banner='{gid}']").wait_for()
    await p.wait_for_timeout(900)
    said = await p.locator(f"[data-goal-banner='{gid}']").inner_text()
    check("The chat of your goal" in said and "19 of 40" in said, f"{SIZE}: open in Chat, it says whose chat it is and how far the goal is: {said[:90]!r}")
    await shot(p, "chat-open")
    await p.locator(f"[data-goal-banner='{gid}'] button").click()
    await p.wait_for_timeout(2500)
    check(await p.evaluate(f"()=>GOALS.view==='one'&&GOALS.id==='{gid}'&&!!goalRoot()"), f"{SIZE}: and leads back to the goal")
    # ---- the goal steps back and offers an app ----
    check(not [x for x in apps() if x["name"] == "Evening tracker"], "no app before anybody said yes")
    await p.evaluate("()=>{GOALS.stop='';goalTab('way')}")
    await p.locator("[data-pursuit=rethink]").click()
    ask = await until("stepping back, it offers an app and builds nothing", lambda: next((a for a in one()["waiting"] if a["kind"] == "app"), None), 120)
    if not ask:
        await b.close()
        return
    check("Evening tracker" in ask["title"] and not [x for x in apps() if x["name"] == "Evening tracker"], f"it is asked, by name: {ask['title']!r}")
    await p.evaluate(f"()=>goalOpen('{gid}')")
    card = p.locator(f"[data-ask='{ask['id']}']").first
    await card.wait_for()
    await p.wait_for_timeout(900)
    await shot(p, "app-offer", near=f"[data-ask='{ask['id']}']")
    await card.get_by_role("button", name="Yes, build it").click()
    app = await until("a yes builds it, once", lambda: next((x for x in apps() if x["name"] == "Evening tracker"), None), 240)
    await until("and the goal's record says it is made", lambda: any("Evening tracker" in (x.get("text") or "") and "is made" in (x.get("text") or "") for x in one().get("lines") or one().get("log") or []) or
                next((a for a in call("GET", f"/api/pursuits/{pid}").get("waiting") or [] if a["kind"] == "app"), None) is None, 60)
    if app:
        has = goal().get("has") or {}
        check((has.get("counts") or {}).get("built", 0) >= 1, f"the app is the goal's: it is under Built {has.get('counts')}")
        convs = call("GET", f"/api/apps/{app['id']}/conversations")
        check(any((c.get("id") if isinstance(c, dict) else c) == cid for c in (convs.get("conversations") if isinstance(convs, dict) else convs) or []), f"because it was built in the goal's own chat {str(convs)[:120]}")
        check(len([x for x in apps() if x["name"].startswith("Evening tracker")]) == 1, "one app, however many times the minute came round")
    await p.evaluate(f"()=>goalOpen('{gid}')")
    await p.wait_for_timeout(2500)
    await shot(p, "app-built")
    check(not p.errs, f"{SIZE}: no errors on the pages {p.errs[:3] or ''}")
    await b.close()


async def use(pw, home, start, stop):
    return


if __name__ == "__main__":
    run.shoot, run.use = shoot, use
    asyncio.run(run.main())
    print(json.dumps({"findings": len(run.FINDINGS)}))
