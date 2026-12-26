"""Changing company, watched: the bento box that closes over the desktop and opens on the other company's look.

    .venv/bin/python packaging/dev/company-look/box.py OUT_DIR [TREE]

A real `bento serve` on a throwaway home with two companies made before each kept a look. Motion is on. It changes
company from the page, from the chat (typed, with the approval card pressed) and from "a phone", on a desktop and a
phone, and photographs the box as it closes, waits and opens."""
import asyncio
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
import run  # noqa: E402  the same server, seed and helpers

run.PORT, run.BASE = 18931, "http://127.0.0.1:18931"
run.SEED = run.SEED.replace("Forgeline", "Clay Room").replace("makes metal parts", "a pottery studio with evening classes") \
    .replace("Brightdesk", "Paper & Co").replace("a help desk app", "makes notebooks people keep") \
    .replace('company.set_desktop(cfg, c["id"], {"scene": "desktop", "theme": "desktop"})', "pass") \
    .replace('cfgmod.save_config(cfg)', 'cfg["company"].pop("desktop", None)\nfor c in cfg["companies"].values(): c["company"].pop("desktop", None)\ncfgmod.save_config(cfg)', 1)
OUT, call, wait, check, cos = run.OUT, run.call, run.wait, run.check, run.cos
SAID = "()=>{const b=document.querySelector('.cbox .cb-say');return b?b.textContent:''}"


async def page_for(pw, phone=False):
    b = await pw.chromium.launch()
    kw = ({"viewport": {"width": 390, "height": 844}, "is_mobile": True, "has_touch": True} if phone else {"viewport": {"width": 1440, "height": 900}})
    ctx = await b.new_context(device_scale_factor=2, **kw)
    p = await ctx.new_page()
    p.errs = []
    p.on("pageerror", lambda e: p.errs.append(str(e)))
    await p.goto(run.BASE + "/")
    await p.wait_for_function("typeof openApp === 'function' && typeof companyArrives === 'function'", timeout=30000)
    await p.wait_for_timeout(2500)
    await p.evaluate("()=>{try{obClose()}catch(e){};const w=document.getElementById('ob-wiz');if(w)w.remove()}")
    # a slow machine takes a second over one photograph: the box waits for it here
    await p.evaluate("()=>{window._ready=cbSceneReady;window._hold=false;cbSceneReady=t=>!window._hold&&window._ready(t);CB_MAX=60000}")
    return b, p


STOP = """(ms)=>{window._an=document.getAnimations().filter(a=>a.effect&&a.effect.target&&a.effect.target.closest('.cbox'));
  _an.forEach(a=>{a.pause();a.currentTime=Math.min(ms,(a.effect.getComputedTiming().endTime||ms))});return _an.length}"""
GO = "()=>(window._an||[]).forEach(a=>a.play())"


async def watch(p, name, start, words):
    """Press, then photograph the desktop shrinking, the box, and the next desktop growing out of it."""
    await p.evaluate("""()=>{window._hold=true;window._seen={};CB_IN=5000;CB_HOLD=100;const o=new MutationObserver(()=>{const b=document.querySelector('.cbox');if(!b)return;
      const st=(k,ms)=>{if(_seen[k])return;_seen[k]=1;requestAnimationFrame(()=>{(%s)(ms);_seen[k]=2})};
      if(b.classList.contains('out'))st('out',330);else if(b.classList.contains('in'))st('in',230)});
      o.observe(document.body,{subtree:true,childList:true,attributes:true,attributeFilter:['class']})}""" % STOP)
    await start()
    await p.wait_for_function("()=>_seen.in===2", timeout=20000)
    said = await p.evaluate(SAID)
    await p.screenshot(path=str(OUT / f"box-{name}-1.png"))
    await p.evaluate(GO)
    await p.wait_for_timeout(5600)
    await p.evaluate("()=>{CB_HOLD=1e6;window._hold=false}")               # drawn, and kept shut for its photograph
    await p.wait_for_timeout(2500)
    await p.screenshot(path=str(OUT / f"box-{name}-2.png"))
    await p.evaluate("()=>{CB_HOLD=1100}")
    await p.wait_for_function("()=>_seen.out===2", timeout=30000)
    await p.screenshot(path=str(OUT / f"box-{name}-3.png"))
    await p.evaluate(GO)
    await p.wait_for_selector(".cbox", state="detached", timeout=30000)
    await p.wait_for_timeout(1800)
    await p.screenshot(path=str(OUT / f"box-{name}-4.png"))
    check(said == words, f"{name}: it says {said!r}")


async def desk(pw):
    b, p = await page_for(pw)
    look = lambda: p.evaluate("()=>[immersiveSceneNow(),CURRENT_THEME]")           # noqa: E731
    mine = await look()
    await p.screenshot(path=str(OUT / "before-desk.png"))
    ids = {n: c["id"] for n, c in cos().items()}
    print("\n1. Opened from the page, for the first time", flush=True)

    async def press():
        await p.evaluate(f"()=>spcoOpen('{ids['Clay Room']}','Clay Room')")
    await watch(p, "you", press, "Opening Clay Room")
    given = await look()
    check(given != mine and given[0] != mine[0] and given[1] != mine[1], f"the desktop changed: {mine} to {given}")
    toast = await p.inner_text("#toasts")
    check("look of its own" in toast and "Keep the one I had" in toast, "and says it is Clay Room's now, with a way back")

    print("\n2. What is picked now is Clay Room's", flush=True)
    await p.evaluate("()=>{setImmersiveScene('mind');applyTheme('field')}")
    ok = wait(lambda: cos()["Clay Room"]["theme"] == "field" and cos()["Clay Room"]["scenes"].get("1") == "mind", 8)
    check(bool(ok) and not cos()["Paper & Co"]["theme"], "the Mind and Field are kept for Clay Room, and Paper & Co is as it was")

    print("\n3. The chat opens the other one", flush=True)
    await run.tidy(p)
    await p.evaluate("()=>{winRoom(openApp('chat'),1000)}")
    await p.wait_for_selector("#input", timeout=20000)

    async def ask():
        await p.fill("#input", "@Paper & Co")
        await p.keyboard.press("Escape")                       # the list of names
        await p.click("#send")
        btn = p.locator(".approval .allow").first
        try:
            await btn.wait_for(timeout=20000)
        except Exception:
            await p.screenshot(path=str(OUT / "stuck.png"))
            raise
        await p.screenshot(path=str(OUT / "box-chat-asks.png"))
        await btn.click()
    await watch(p, "chat", ask, "Loading Paper & Co…")
    check(await look() == mine, f"Paper & Co is as it was left: {await look()}")
    check("Paper & Co" in await p.inner_text("#feed"), "and the chat says it is open")

    print("\n4. Back again: Clay Room as it was left, timed with nothing held", flush=True)
    await p.evaluate("()=>{WM.wins.forEach(w=>closeWin(w));CB_MAX=3200;CB_IN=520;CB_HOLD=1100;_seen={in:1,out:1}}")
    await p.wait_for_timeout(700)
    t0 = time.time()
    await p.evaluate("()=>{const s=cbShot;cbShot=()=>{const a=performance.now(),x=s();window._tm=(window._tm||'')+' picture '+Math.round(performance.now()-a)+' ms';return x}}")
    call("PUT", "/api/companies/active", {"name": "Clay Room"})
    print(f"       the switch itself took {int((time.time() - t0) * 1000)} ms", flush=True)
    await p.wait_for_selector(".cbox", timeout=10000)
    t1 = time.time()
    print("       in the page:", await p.evaluate("()=>window._tm"), flush=True)
    await p.wait_for_selector(".cbox", state="detached", timeout=30000)
    t2 = time.time()
    check(await look() == ["mind", "field"], f"the Mind, in Field: {await look()}")
    print(f"       the box shows {int((t1 - t0) * 1000)} ms after the press and is gone after {t2 - t0:.1f} s", flush=True)
    check(t2 - t0 < 6, "it is never in the way for long")

    print("\n5. Esc opens it at once, and what is typed goes on", flush=True)
    await p.evaluate("()=>{window._hold=true;CB_MAX=60000}")
    call("PUT", "/api/companies/active", {"name": "Paper & Co"})
    await p.wait_for_selector(".cbox.in", timeout=10000)
    await p.wait_for_timeout(900)
    await p.keyboard.press("Escape")
    await p.wait_for_selector(".cbox", state="detached", timeout=5000)
    check(await look() == mine, "it opened on the right look")
    print("\n5a. The windows follow the company", flush=True)
    paper, clay = cos()["Paper & Co"]["id"], cos()["Clay Room"]["id"]
    for t, c in (("Sell 500 notebooks", paper), ("Fill the evening class", clay)):
        call("POST", "/api/goals", {"title": t, "target": t, "due": "2027-06-01", "company": c, "plan": [{"title": "Ask three people", "due": "2027-01-05"}]})
    await p.evaluate("()=>{window._hold=false;CB_MAX=3200;CB_IN=520;CB_HOLD=1100}")
    goal = next(g for g in call("GET", "/api/goals")["goals"] if g["title"].startswith("Sell"))
    flow = next(f["name"] for f in call("GET", "/api/flows")["flows"] if f["name"].startswith(("finance", "paper")) or "finance" in f["name"])
    await p.evaluate("n=>jobStudio(n)", flow)
    await p.wait_for_timeout(1500)
    await p.evaluate("id=>goalOpen(id)", goal["id"])
    await p.wait_for_timeout(1500)
    call("PUT", "/api/companies/active", {"name": "Clay Room"})
    await p.wait_for_selector(".cbox", timeout=10000)
    await p.wait_for_selector(".cbox", state="detached", timeout=30000)
    await p.wait_for_timeout(1500)
    text = await p.evaluate("()=>goalRoot().textContent")
    check("Fill the evening class" in text and "Sell 500 notebooks" not in text and "All companies" in text, "Goals went back to its list and shows Clay Room's")
    await p.screenshot(path=str(OUT / "company-goals-follow-desk.png"))
    await p.evaluate("()=>openApp('jobs')")
    await p.wait_for_timeout(1500)
    view = await p.evaluate("()=>[JOBS.view,winsOf('jobs')[0].el.textContent]")
    check(view[0] == "list" and "Production" in view[1] and "Finance" not in view[1], f"Missions went back to its list and shows Clay Room's ({view[0]})")
    await p.screenshot(path=str(OUT / "company-missions-follow-desk.png"))
    await p.evaluate("()=>{COSEE.jobs='all';refreshApp('jobs')}")
    await p.wait_for_timeout(1500)
    check("Finance" in await p.evaluate("()=>winsOf('jobs')[0].el.textContent"), "All companies shows the others' too")
    await p.evaluate("()=>WM.wins.forEach(w=>closeWin(w))")
    await p.wait_for_timeout(600)

    print("\n5b. A goal's chat keeps its place while its page redraws", flush=True)
    made = call("POST", "/api/goals", {"title": "Run a half marathon", "target": "21 km in one go", "due": "2027-06-01",
                                       "plan": [{"title": "Buy shoes", "due": "2026-12-27"}]})
    gid = (made.get("goal") or made).get("id")
    await p.evaluate("id=>goalOpen(id)", gid)
    await p.wait_for_selector(".k-chat .cp-feed", timeout=20000)
    await p.wait_for_timeout(1500)
    at = await p.evaluate("""async()=>{const f=document.querySelector('.k-chat .cp-feed');
      for(let i=0;i<60;i++){const d=document.createElement('p');d.textContent='line '+i;f.append(d)}
      const wait=ms=>new Promise(r=>setTimeout(r,ms)),out=[];
      f.scrollTop=300;await wait(120);goalPaint();await wait(200);out.push(document.querySelector('.k-chat .cp-feed').scrollTop);
      f.scrollTop=1e6;await wait(120);const end=f.scrollTop;goalPaint();await wait(200);out.push(end-f.scrollTop);
      const d=document.createElement('p');d.textContent='a new message';f.append(d);stickDown(f);await wait(60);out.push(f.scrollHeight-f.clientHeight-f.scrollTop);return out}""")
    check(at[0] == 300 and abs(at[1]) < 2 and at[2] < 4, f"where I scrolled to, the end, and following: {at}")
    check(not p.errs, f"no errors on the page {p.errs[:2]}")
    await b.close()


async def phone(pw):
    call("PUT", "/api/companies/active", {"name": "Paper & Co"})
    b, p = await page_for(pw, phone=True)
    print("\n6. On a phone", flush=True)

    async def far():
        call("PUT", "/api/companies/active", {"name": "Clay Room"})
    await watch(p, "phone", far, "Opening Clay Room")
    wide = await p.evaluate("()=>document.documentElement.scrollWidth")
    check(wide <= 391, f"nothing is wider than the phone ({wide})")
    check(not p.errs, f"no errors on the page {p.errs[:2]}")
    await b.close()


async def main():
    from playwright.async_api import async_playwright
    proc, _ = run.up(OUT / "home")
    try:
        async with async_playwright() as pw:
            await desk(pw)
            await phone(pw)
    finally:
        proc.terminate()
        proc.wait(20)
    print("\nFINDINGS", run.FINDINGS)


if __name__ == "__main__":
    asyncio.run(main())
