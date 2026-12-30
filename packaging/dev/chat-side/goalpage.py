"""A goal's page, live: the chat beside it scrolls by itself while the page is redrawn, and every part of its round opens.

    .venv/bin/python packaging/dev/chat-side/goalpage.py OUT_DIR [TREE] [--desk | --phone]      (about a minute)

Reported with a picture as "the chat on the right doesn't allow me to scroll", "I am not able to click on study and see what has
happened" and "there is too much happening here". The home is missions-alone/run.py's, with a long chat; only the AI is scripted.
The wheel is a real one, turned in small steps while the page is drawn again under it, as a goal at work does by itself."""
import asyncio
import json
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "missions-alone"))
import run                                                            # noqa: E402
from run import MEASURE, OUT, PY, TREE, call, check, page             # noqa: E402

SIZE = "phone" if "--phone" in sys.argv else "desk"
LONG = """import sys
from agentos.memory import Store
s = Store()
SAID = [('How did the try-out evening go?', 'Fourteen people came and nine stayed to the end. Two of them asked about the Thursday class before they left, so I wrote their names down.'),
        ('Did anybody say why they came?', 'Six came with a friend who is on the list already. Three walked past the window. Nobody mentioned the ad, so I would not pay for it again.'),
        ('What about the price?', 'Two said it was high for a single evening and fine for a month. I would keep the monthly price and stop selling single evenings.'),
        ('Can we do another one before the holidays?', 'The room is free on the 21st. I can have the invitation ready today, and it waits for your yes before it goes to anybody.'),
        ('Who should we invite?', 'The people who came once and never came back. There are 31 of them in the visitors list, and half of those came in the last two months.')]
for i in range(30):
    s.add_message(sys.argv[1], 'user' if i % 2 == 0 else 'assistant', SAID[(i // 2) % len(SAID)][i % 2])
"""
TOP = MEASURE.replace("(WM.wins.get('jobs')||winsOf('jobs')[0])", "goalWin()")
WORDS = "()=>{const b=goalWin().el.querySelector('.wbody').getBoundingClientRect(),c=goalRoot().querySelector('.k-chat');let n=0;const w=document.createTreeWalker(goalRoot(),4);while(w.nextNode()){const e=w.currentNode.parentElement;if(c&&c.contains(e)||!e.checkVisibility())continue;const r=e.getBoundingClientRect();if(r.bottom>b.top&&r.top<b.bottom&&r.width)n+=w.currentNode.textContent.trim().split(/\\s+/).filter(Boolean).length}return n}"


async def shot(p, name):
    await p.evaluate("()=>document.querySelectorAll('#toasts .toast').forEach(x=>x.remove())")
    await p.wait_for_timeout(500)
    await p.screenshot(path=str(OUT / f"gp-{name}-{SIZE}.png"))
    m = await p.evaluate(TOP, ["none", 43.5])
    check(not m["wide"], f"{SIZE} {name}: nothing too wide {m['wide'] or ''}")
    if SIZE == "phone":
        check(not m["small"], f"{SIZE} {name}: every control is a fingertip tall {m['small'][:4] or ''}")


async def shoot(pw, size, ids):
    if size != SIZE:
        return
    pid = ids["class"]
    gid = call("GET", f"/api/pursuits/{pid}")["goal_id"]
    cid = call("GET", f"/api/goals/{gid}")["conversation_id"]
    env = {"PYTHONPATH": str(TREE), "AGENTOS_HOME": str(OUT / "home"), "HOME": str(OUT / "home"), "AGENTOS_VAULT_KEYRING": "0", "PATH": "/usr/bin:/bin"}
    r = subprocess.run([PY, "-c", LONG, cid], cwd=TREE, env=env, capture_output=True, text=True)
    check(r.returncode == 0, "a long chat " + r.stderr[-300:])
    b = await pw.chromium.launch()
    p = await page(b, SIZE)
    if SIZE == "desk":
        await p.evaluate("()=>localStorage.setItem('page.lay','page')")
    await p.evaluate(f"()=>goalOpen('{gid}')")
    await p.wait_for_function("()=>goalRoot()&&goalRoot().querySelector('.k-chat .cp-feed')&&GOALS.one", timeout=15000)
    if SIZE == "desk":
        await p.evaluate("()=>{const w=goalWin();if(!w.maxed)toggleMax(w)}")
    await p.wait_for_timeout(2500)
    await shot(p, "now")
    print("  words of the page in view:", await p.evaluate(WORDS))
    feed = "goalRoot().querySelector('.k-chat .cp-feed')"
    # ---- the chat scrolls, with the page redrawn under the wheel ----
    if SIZE == "desk":
        await p.set_viewport_size({"width": 1300, "height": 800})     # the window it was reported from
        await p.wait_for_timeout(900)
        box = await p.evaluate(f"()=>{{const r={feed}.getBoundingClientRect();return [r.left+r.width/2,r.top+Math.min(r.height,innerHeight-r.top)/2,{feed}.scrollTop,{feed}.scrollHeight,{feed}.clientHeight,r.top,r.bottom,innerHeight]}}")
        check(box[3] - box[2] - box[4] < 4, "it opens at the newest message")
        check(box[3] > box[4] + 300, f"there is a long chat to scroll {box}")
        check(box[6] <= box[7] + 1, f"the whole chat is on the screen: it ends at {round(box[6])} of {box[7]}")
        await p.mouse.move(box[0], box[1])
        start = await p.evaluate(f"()=>{feed}.scrollTop")
        await p.evaluate("()=>{window._re=setInterval(()=>goalPaint(),150)}")
        for _ in range(20):
            await p.mouse.wheel(0, -60)
            await p.wait_for_timeout(50)
        await p.evaluate("()=>clearInterval(window._re)")
        await p.wait_for_timeout(200)
        up = await p.evaluate(f"()=>{feed}.scrollTop")
        seen = await p.evaluate(f"()=>{feed}.querySelectorAll('.mf-user,.mf-body').length")
        check(seen > 12, f"1,200 px of wheel up goes back past the last twelve messages ({seen} there now) while its page is redrawn every 150 ms")
        await p.wait_for_timeout(1200)
        check(abs(await p.evaluate(f"()=>{feed}.scrollTop") - up) < 3, "and it stays where it was left")
        for _ in range(40):
            await p.mouse.wheel(0, -200)
            await p.wait_for_timeout(15)
        await p.wait_for_timeout(300)
        first = await p.evaluate(f"()=>[{feed}.querySelectorAll('.mf-user,.mf-body').length,{feed}.scrollTop,!!{feed}.querySelector('.mf-earlier')]")
        check(first[0] >= 30 and first[1] < 4 and not first[2], f"and all the way to the first one {first}")
        for _ in range(60):
            await p.mouse.wheel(0, 200)
            await p.wait_for_timeout(10)
        await p.wait_for_timeout(300)
        check(await p.evaluate(f"()=>{feed}.scrollHeight-{feed}.scrollTop-{feed}.clientHeight") < 4, "and it goes back down to the newest")
        # half-typed words and the cursor stay through a redraw
        i = p.locator(".k-chat .cp-in").first
        await i.click()
        await i.type("how many came", delay=5)
        await p.evaluate("()=>{GOALS.chatEl._typed=0;goalPaint()}")
        await i.type(" back", delay=5)
        check(await i.input_value() == "how many came back", "typing goes on through a redraw")
        await i.fill("")
        await p.set_viewport_size({"width": 1440, "height": 900})
        await p.wait_for_timeout(900)
    # ---- every part of the round opens ----
    tabs = await p.evaluate("()=>[...goalRoot().querySelectorAll('.k-tabs [data-tab]')].map(x=>x.dataset.tab)")
    print("  tabs:", tabs)
    if "study" not in tabs:
        check(False, "its round can't be opened")
        return
    want = {"study": "What it found", "think": "", "way": "The way there", "came": "brought back", "files": "", "more": "Who is on it"}
    for t, says in want.items():
        if t not in tabs:
            print("  (no", t, "yet)")
            continue
        await p.locator(f".k-tabs [data-tab={t}]").click()
        await p.wait_for_timeout(1500)
        said = await p.evaluate("()=>goalRoot().querySelector('[data-part]').innerText")
        check(len(said) > 40 and says.lower() in said.lower(), f"{t} opens: {' / '.join(said.split(chr(10)))[:110]}")
        await shot(p, t)
        print("  words of the page in view:", await p.evaluate(WORDS))
        await p.evaluate("()=>goalLoad()")
        await p.wait_for_timeout(500)
        check(await p.evaluate("()=>goalRoot().querySelector('[data-part]').dataset.part") == t, f"{t} stays open through news")
    if SIZE == "desk":
        await p.locator(".k-tabs [data-tab=now]").click()
        await p.locator("[data-lay=page]").click()
        await p.wait_for_timeout(900)
        await shot(p, "chat-middle")
        cut = await p.evaluate("()=>{const t=goalRoot().querySelector('.k-tabs');return t.scrollWidth-t.clientWidth}")
        check(cut <= 2, f"with the chat in the middle every part is still in view ({cut} px over)")
    check(not p.errs, f"{SIZE}: no errors on the page {p.errs[:3] or ''}")
    await b.close()


async def use(pw, home, start, stop):
    return


if __name__ == "__main__":
    run.shoot, run.use, run.LAY = shoot, use, "page"
    asyncio.run(run.main())
    print(json.dumps({"findings": len(run.FINDINGS)}))
