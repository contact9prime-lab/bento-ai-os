"""The same live server and scripted AI as goal.py, for one question: after somebody asks for something in a goal's
own chat, does its page say so at once, and at every step until something comes of it? It types it, leaves the cursor
in the chat as a person does, and reads the page every quarter of a second. The AI is made to take its time.

    .venv/bin/python packaging/dev/missions-alone/asked.py OUT_DIR [TREE]"""
import asyncio
import os
import sys
import time
from pathlib import Path

os.environ.setdefault("BRAIN_THINK", "5")
sys.path.insert(0, str(Path(__file__).resolve().parent))
import goal  # noqa: E402,F401  (seeds the goal with a mission on it)
import run  # noqa: E402

OUT, call, check = run.OUT, run.call, run.check
SAY = "Stop the open evenings, sell whole evenings to companies nearby"
READ = """()=>{const r=goalRoot();if(!r)return null;const c=r.querySelector('[data-asked]'),n=r.querySelector('[data-goalnow]'),t=r.querySelector('.k-chat .k-title');
 return {asked:c&&c.dataset.asked,title:c&&c.querySelector('.k-title').textContent,line:c&&(c.querySelector('.k-now-l')||{}).textContent,now:n&&n.dataset.goalnow,turn:[...r.querySelectorAll('.k-card[data-ask]')].some(x=>/You check/.test((x.querySelector('.k-track .now')||{}).textContent)),
  round:[...(c||r).querySelectorAll('.k-track .now')].map(x=>x.textContent).join(),text:r.innerText.slice(0,900),spin:!!r.querySelector('.k-now.busy'),stage:!!r.querySelector('.k-road .busy')}}"""


async def use(pw, home, start, stop):
    b = await pw.chromium.launch()
    for size in [x for x in ("desk", "phone") if "--" + x in sys.argv] or ("desk", "phone"):
        p = await run.page(b, size)
        gid = run.IDS["tied"]
        pid = call("GET", f"/api/goals/{gid}")["mission"]["id"]
        if not call("GET", f"/api/goals/{gid}").get("conversation_id"):
            call("POST", f"/api/goals/{gid}/chat", {})
        await p.evaluate("()=>applyTheme('porcelain')")
        await p.evaluate(f"()=>{{const w=openApp('goals');if(typeof winRoom==='function'&&w)winRoom(w,1400);goalOpen('{gid}')}}")
        await p.wait_for_timeout(2500)
        await p.evaluate("()=>{goalRoot().id='gr'}")
        await p.screenshot(path=str(OUT / f"asked-0-before-{size}.png"))
        i = p.locator("#gr .k-chat .cp-in")
        await i.scroll_into_view_if_needed()
        await i.fill(SAY)
        await i.press("Enter")                                       # and the cursor stays where it was
        await p.evaluate("()=>{goalRoot().scrollTop=0}")
        t0, seen, shots, yes = time.time(), [], set(), 0

        async def watch(until, secs):
            while time.time() - t0 < secs:
                s = await p.evaluate(READ)
                key = (s["asked"] or ("check" if s["turn"] else "nothing"), s["title"])
                if not seen or seen[-1][1] != key:
                    seen.append((round(time.time() - t0, 1), key, s["round"], s["spin"], s["line"], s["stage"]))
                if key[0] not in shots and key[0] != "nothing":
                    shots.add(key[0])
                    await p.wait_for_timeout(700)
                    await p.screenshot(path=str(OUT / f"asked-{len(shots)}-{key[0]}-{size}.png"))
                    m = await p.evaluate(run.MEASURE, ["#gr", 43.5])
                    check(not m["wide"] and not m["hit"] and (size != "phone" or not m["small"]), f"{size} {key[0]}: nothing wide, covered or too small {m if m['wide'] or m['hit'] or size == 'phone' and m['small'] else ''}")
                if key[0] == until:
                    return True
                await p.wait_for_timeout(250)
            return False
        check(await watch("check", 60), f"{size}: it comes back with what it understood")
        await p.locator("#gr [data-ask=yes]").first.click()
        yes = time.time() - t0
        check(await watch("working", yes + 60), f"{size}: after the yes, the step it does for them is named")
        await p.wait_for_timeout(3000)
        await p.screenshot(path=str(OUT / f"asked-working-later-{size}.png"))
        for x in seen:
            print("      ", x)
        kinds = [x[1][0] for x in seen]
        check(seen and (seen[0][1][0] == "chat" or kinds[:2] == ["nothing", "chat"] and seen[1][0] < 1.0), f"{size}: the page says it heard within a second ({seen[0][0] if seen[0][1][0] == 'chat' else seen[1][0]} s)")
        check("reading" in kinds, f"{size}: it says it is reading it {kinds}")
        after = [x for x in seen if x[0] > yes]
        check(not [x for x in seen[1:] if x[1][0] == "nothing" and x[0] < yes] and after and after[0][0] - yes < 2.5, f"{size}: and there is no moment when it says nothing ({round(after[0][0] - yes, 1) if after else '-'} s after the yes)")
        check(all(x[3] for x in seen if x[1][0] in ("chat", "reading", "starting", "working")), f"{size}: something turns all the while")
        check(not p.errs, f"{size}: no errors on the page {p.errs[:2] or ''}")
        call("POST", f"/api/pursuits/{pid}/do", {"action": "skip"})
        await p.wait_for_timeout(1500)
        await p.close()
    await b.close()


async def shoot(pw, size, ids):
    return None

run.shoot, run.use = shoot, use
if __name__ == "__main__":
    if "--use" not in sys.argv:
        sys.argv.append("--use")
    asyncio.run(run.main())
