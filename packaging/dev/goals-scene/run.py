"""The Goals scene, live: the box on a desktop and a phone, every way it can be drawn, and going inside.

    python packaging/dev/goals-scene/run.py OUT_DIR [TREE] [--only desk,inside,live,press,phone,plain,empty,night]

A real `bento serve` on a throwaway home with four goals, a mission that is paused, and two things in the Brief.
Each part opens its own browser and they run side by side. The finished pictures are taken by the server's own
photographer; `live` draws in the page itself (in software here, so it is slow and only looked at). Every button
that changes something is pressed and read back from the server. TREE is the code to run: a frozen copy."""
import asyncio
import json
import os
import shutil
import subprocess
import sys
import time
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
ARGS = [a for a in sys.argv[1:] if not a.startswith("--")]
ONLY = sys.argv[sys.argv.index("--only") + 1].split(",") if "--only" in sys.argv else []
ARGS = [a for a in ARGS if a != ",".join(ONLY)]
OUT = Path(ARGS[0] if ARGS else "/tmp/goals-scene")
TREE = Path(ARGS[1]).resolve() if len(ARGS) > 1 else ROOT
OUT.mkdir(parents=True, exist_ok=True)
FINDINGS: list[str] = []

SEED = r'''
import datetime as dt, json, sys
from agentos import config as cfgmod, fabric, goals, pursuit
from agentos.memory import Store
cfg, store = cfgmod.load_config(), Store()
fabric.seed_builtins(cfg, store)
if len(sys.argv) > 1 and sys.argv[1] == "empty":
    print("{}"); raise SystemExit
day = lambda n: (dt.date.today() + dt.timedelta(days=n)).isoformat()
run = goals.create(cfg, store, "Run a half marathon", target="21.1 km without walking", due=day(80), start="I can run 3 km", unit="km", from_n=0, to_n=21.1,
  company="none", plan=[
  {"title": "Run 3 km, easy", "due": day(-2)},
  {"title": "Run 4 km, easy", "due": day(0), "detail": "Slow enough to talk in full sentences."},
  {"title": "Long run, 7 km", "due": day(3), "detail": "Walk if you need to."},
  {"title": "Find three races on or near the date", "by": "lead", "due": day(5)},
  {"kind": "checkpoint", "title": "11 km comfortably", "due": day(40), "detail": "If not, the plan gets more walking."},
  {"kind": "question", "title": "Any injury to plan around?", "detail": "It changes how fast the long runs grow.", "options": ["No", "Yes, a knee"]}])["goal"]
goals.set_step(store, goals.steps(store, run["id"])[0]["id"], "done"); goals.set_progress(store, run["id"], 5)
cust = goals.create(cfg, store, "Ten paying customers", target="Ten people paying each month", due=day(98), unit="customers", from_n=0, to_n=10, company="none",
  plan=[{"title": "Write to twenty people who asked", "due": day(2)}])["goal"]
goals.set_progress(store, cust["id"], 2)
save = goals.create(cfg, store, "Save for a new kiln", target="A kiln of our own", due=day(200), unit="euros", from_n=0, to_n=3000, company="none", plan=[])["goal"]
goals.set_progress(store, save["id"], 1150)
goals.create(cfg, store, "Learn to swim", target="Four lengths", company="none", plan=[{"title": "Book a first lesson", "due": day(4)}, {"title": "Put your head under", "due": day(9)}, {"title": "One length", "due": day(30)}])
m = pursuit.create(cfg, store, {"title": "Fill the pottery class", "target": "40 people booked", "unit": "places", "from_n": 0, "to_n": 40, "due": day(37), "company": "none"})
pursuit.set_state(store, m["id"], "paused")
store.db.execute("UPDATE pursuits SET now_n=19 WHERE id=?", (m["id"],)); store.db.commit()
goals.file_due(store)
today = dt.date.today().isoformat()
store.brief_upsert(today, "inbox-triage", "dana", {"kind": "needs_you", "title": "Can 40 boxes go out by Friday?", "who": "Dana", "due": "today", "body": "Yes, they can. The stock sheet says 52.",
  "draft": "Hi Dana, yes, 40 boxes can go out on Friday. I'll send the tracking number that morning."})
store.brief_upsert(today, "price-watch", "price", {"kind": "decide", "title": "Raise the monthly box from 900 to 990?", "body": "Paper went up 6 percent.", "options": ["Raise it", "Keep 900"]})
print(json.dumps({"run": run["id"], "cust": cust["id"], "save": save["id"], "mission": m["id"]}))
'''


class Bento:
    def __init__(self, port, empty=False):
        self.port, self.base, self.home = port, f"http://127.0.0.1:{port}", OUT / f"home-{port}"
        shutil.rmtree(self.home, ignore_errors=True)
        self.home.mkdir(parents=True)
        (self.home / "config.json").write_text(json.dumps({"setup_complete": True, "browser": {"auto": False}, "profile": "full"}))
        env = {k: v for k, v in os.environ.items() if not k.startswith("AGENTOS_") or k in ("AGENTOS_CHROMIUM", "AGENTOS_BIG_GL")}
        env.update(AGENTOS_HOME=str(self.home), HOME=str(self.home), AGENTOS_VAULT_KEYRING="0", AGENTOS_NO_ACCOUNT_STEP="1", PYTHONPATH=str(TREE))
        got = subprocess.run([sys.executable, "-c", SEED, "empty" if empty else "full"], cwd=TREE, env=env, capture_output=True, text=True)
        assert got.returncode == 0, got.stderr[-3000:]
        self.ids = json.loads(got.stdout.strip().splitlines()[-1])
        self.srv = subprocess.Popen([sys.executable, "-m", "agentos", "serve", "--port", str(port), "--host", "127.0.0.1"], cwd=TREE, env=env,
                                    stdout=(OUT / f"server-{port}.log").open("w"), stderr=subprocess.STDOUT)
        for _ in range(160):
            try:
                self.call("GET", "/api/box")
                return
            except Exception:                                        # noqa: BLE001
                time.sleep(.25)
        raise RuntimeError("the server didn't start")

    def call(self, method, path, body=None, t=60):
        r = urllib.request.Request(self.base + path, method=method, data=None if body is None else json.dumps(body).encode(),
                                   headers={"Content-Type": "application/json", "Origin": self.base})
        return json.loads(urllib.request.urlopen(r, timeout=t).read() or b"{}")

    def stop(self):
        self.srv.terminate()
        try:
            self.srv.wait(20)
        except subprocess.TimeoutExpired:
            self.srv.kill()


def check(ok, words):
    print(("  ok   " if ok else "  FAIL ") + words, flush=True)
    if not ok:
        FINDINGS.append(words)


# every word that can be seen in a compartment stays in it, and no two controls lie on each other
MEASURE = """(root) => {
  root=document.querySelector(root);const vis=e=>{const r=e.getBoundingClientRect();return r.width>2&&r.height>2&&getComputedStyle(e).visibility!=='hidden'&&!e.closest('[hidden]')};
  const out=[];root.querySelectorAll('.gb-c').forEach(c=>{const q=c.getBoundingClientRect();c.querySelectorAll('.gb-n,.gb-p,.gb-s,.gb-b,input').forEach(e=>{if(!vis(e))return;const r=e.getBoundingClientRect();if(r.right>q.right+1||r.bottom>q.bottom+1)out.push((e.textContent||e.placeholder).slice(0,30)+' leaves its compartment')})});
  const ctl=[...root.querySelectorAll('.gb-b,select,input')].filter(vis),hit=[];for(let i=0;i<ctl.length;i++)for(let j=i+1;j<ctl.length;j++){const a=ctl[i].getBoundingClientRect(),b=ctl[j].getBoundingClientRect();if(Math.min(a.right,b.right)-Math.max(a.left,b.left)>2&&Math.min(a.bottom,b.bottom)-Math.max(a.top,b.top)>2)hit.push(ctl[i].textContent.slice(0,20)+' x '+ctl[j].textContent.slice(0,20))}
  // plain dots stay under their words and inside their own compartment
  const words=[...root.querySelectorAll('.gb-c .gb-p,.gb-c .gb-n,.gb-c .gb-s,.gb-c .gb-b')].filter(vis).map(e=>e.getBoundingClientRect());
  root.querySelectorAll('.gb-plain:not([hidden]) .gb-pc').forEach(c=>{const q=c.getBoundingClientRect();c.querySelectorAll('i').forEach((i,k)=>{const r=i.getBoundingClientRect();if(r.top<q.top||r.bottom>q.bottom+1||words.some(w=>r.left<w.right&&r.right>w.left&&r.top<w.bottom-2&&r.bottom>w.top+2))hit.push('dot '+k+' of '+c.className)})});
  return out.concat(hit)}"""


async def page(b, s, size="desk", scene="goals", theme="porcelain", level="light", at=(1440, 900), hour=10):
    kw = {"viewport": {"width": 390, "height": 844}, "is_mobile": True, "has_touch": True, "device_scale_factor": 2} if size == "phone" else {"viewport": {"width": at[0], "height": at[1]}, "device_scale_factor": 1}
    c = await b.new_context(reduced_motion="reduce", **kw)
    await c.add_init_script("(()=>{const D=Date,g=D.prototype.getHours;D.prototype.getHours=function(){return Math.abs(this-D.now())<6e4?%d:g.call(this)}})();try{localStorage.setItem('immersive.scene','%s');localStorage.setItem('theme','%s');localStorage.setItem('theme.chosen','1');"
                            "localStorage.setItem('immersive.town','1');localStorage.setItem('immersive.goals.said','1');localStorage.setItem('goals.invite','0');localStorage.setItem('stage.device',JSON.stringify({id:'harness1x',level:'%s',t:{}}))}catch(e){}" % (hour, scene, theme, level))
    p = await c.new_page()
    p.errs = []
    p.on("pageerror", lambda e: p.errs.append(str(e)))
    await p.goto(s.base + "/")
    await p.wait_for_function("()=>typeof openApp==='function'&&typeof GOALS==='object'&&typeof GB==='object'", timeout=30000)
    await p.evaluate("()=>{try{obClose()}catch(e){};const w=document.getElementById('ob-wiz');if(w)w.remove()}")
    p.set_default_timeout(10000)
    return p


async def drawn(p, secs=60):
    await p.wait_for_function("()=>document.querySelector('#goalscene.drawn')&&!document.querySelector('.gb-plain:not([hidden])')", timeout=secs * 1000)
    await p.wait_for_timeout(700)


async def desk(b, s):
    p = await page(b, s)
    await p.wait_for_selector("#goalscene .gb-c")
    await p.wait_for_timeout(600)
    await p.screenshot(path=str(OUT / "desk-0-before-the-picture.png"))
    check(not await p.evaluate(MEASURE, "#goalscene"), "desk: plain compartments hold their words")
    t = time.time()
    await drawn(p)
    print(f"  the first finished picture took {time.time() - t:.0f} s here, drawn in software")
    await p.screenshot(path=str(OUT / "desk-1-box.png"))
    bad = await p.evaluate(MEASURE, "#goalscene")
    check(not bad, f"desk: every word stays in its compartment {bad[:3] or ''}")
    words = await p.inner_text("#goalscene")
    for w in ("Run 4 km, easy", "5 of 21.1 km", "Two of ten customers", "1,150 of 3,000 euros", "19 of 40 places", "Two need you", "Each is 100 euros"):
        check(w in words, f"desk: it says “{w}”")
    await p.set_viewport_size({"width": 1920, "height": 1080})
    await p.wait_for_timeout(1200)
    await p.screenshot(path=str(OUT / "desk-2-large.png"))
    await p.set_viewport_size({"width": 1180, "height": 720})
    await p.wait_for_timeout(1200)
    await p.screenshot(path=str(OUT / "desk-3-small.png"))
    bad = await p.evaluate(MEASURE, "#goalscene")
    check(not bad, f"desk: and on a small laptop {bad[:3] or ''}")
    check(not p.errs, f"desk: no errors {p.errs[:2] or ''}")


async def inside(b, s):
    """From inside each compartment, once the server has photographed them all."""
    p = await page(b, s)
    await drawn(p)
    for _ in range(220):                       # the pictures from inside come after
        if len(s.call("GET", "/api/box")["picture"]["shots"]) >= 6:
            break
        await p.wait_for_timeout(500)
    await p.evaluate("()=>gbLoad()")
    for i, (ref, name) in enumerate((("goal:" + s.ids["run"], "goal"), ("goal:" + s.ids["cust"], "customers"), ("mission:" + s.ids["mission"], "mission"), ("mail", "letters"))):
        await p.locator(f'[data-go="{ref}"]').click()
        await p.wait_for_timeout(1500)
        await p.screenshot(path=str(OUT / f"inside-{i + 1}-{name}.png"))
        check(not await p.evaluate(MEASURE, "#goalscene"), f"inside: inside {name}, nothing lies on anything")
        await p.keyboard.press("Escape")
        await p.wait_for_timeout(500)
        check(not await p.evaluate("()=>GB.at"), f"inside: Esc comes back out of {name}")
    check(not p.errs, f"inside: no errors {p.errs[:2] or ''}")


async def night(b, s):
    p = await page(b, s, theme="nova", hour=21)
    await drawn(p)
    await p.screenshot(path=str(OUT / "night-box.png"))
    await p.locator(f'[data-go="goal:{s.ids["run"]}"]').click()
    await p.wait_for_timeout(1500)
    await p.screenshot(path=str(OUT / "night-inside.png"))
    check(not p.errs, f"night: no errors {p.errs[:2] or ''}")


async def live(b, s):
    p = await page(b, s, level="full", at=(960, 600))
    await p.wait_for_function("()=>GB.live&&Object.keys(GB.spots).length>=4", timeout=110000)
    await p.wait_for_timeout(1500)
    await p.screenshot(path=str(OUT / "live-box.png"))
    check(not await p.evaluate("()=>!!GB.failed"), "live: the frame drew it")
    f = await p.evaluate("()=>{const f=document.querySelector('.gb-frame');return [f.getAttribute('sandbox'),getComputedStyle(f).pointerEvents]}")
    check(f == ["allow-scripts", "none"], "live: in the locked frame, and it takes no tap")
    check(not p.errs, f"live: no errors {p.errs[:2] or ''}")


async def press(b, s):
    """What changes something, pressed here and read back from the server."""
    p, run = await page(b, s), s.ids["run"]
    await p.wait_for_selector("#goalscene .gb-c")

    async def until(what, fn, secs=10):
        for _ in range(secs * 5):
            if fn():
                return check(True, "press: " + what)
            await p.wait_for_timeout(200)
        check(False, "press: " + what)
    one = lambda: s.call("GET", f"/api/goals/{run}")          # noqa: E731
    await p.locator(f'[data-cell="goal:{run}"]').get_by_role("button", name="I did it").click()
    await until("I did it, on the box", lambda: next(x for x in one()["steps"] if x["title"].startswith("Run 4"))["state"] == "done")
    await p.wait_for_function("()=>!document.querySelector('#goalscene .gb-bar')", timeout=8000)
    check("Five of" in await p.inner_text("#goalscene") or "5 of 21.1" in await p.inner_text("#goalscene"), "press: and the compartment goes back to its count")
    await p.locator(f'[data-go="goal:{run}"]').click()
    await p.locator(".gb-in").get_by_role("button", name="Yes, a knee").click()
    await until("a question answered inside", lambda: any("knee" in (x["note"] or "") for x in one()["steps"]))
    await p.locator(".gb-in select").select_option("plants")
    await until("what stands for it", lambda: next(c for c in s.call("GET", "/api/box")["cells"] if c["id"] == run)["thing"] == "plants")
    await p.locator(".gb-in").get_by_role("button", name="Open the whole plan").click()
    await p.wait_for_selector(".win .k")
    check(await p.evaluate("()=>GOALS.id") == run, "press: the whole plan opens in Goals")
    await p.evaluate("()=>[...WM.wins.values()].forEach(w=>closeWin(w))")
    await p.wait_for_timeout(400)
    await p.keyboard.press("Escape")
    await p.locator('[data-go="mail"]').click()
    await p.locator(".gb-in .gb-letter").get_by_role("button", name="Done").click()
    await until("a letter answered", lambda: not [i for i in s.call("GET", "/api/brief")["items"] if i["title"].startswith("Can 40") and i["state"] == "open"])
    await p.wait_for_function("()=>/One needs you/.test(document.querySelector('#goalscene').innerText)", timeout=10000)
    check(True, "press: and the box says one less")
    await p.keyboard.press("Escape")                        # words under an open page are hidden, so come out first
    s.call("POST", f"/api/goals/{s.ids['cust']}/progress", {"now": 3})
    await p.wait_for_function("()=>/Three of ten customers/.test(document.querySelector('#goalscene').innerText)", timeout=10000)
    check(True, "press: a number changed elsewhere reaches the box by itself")
    check(not p.errs, f"press: no errors {p.errs[:2] or ''}")


async def phone(b, s):
    p = await page(b, s, "phone")
    await p.wait_for_selector(".gb-ph .gb-c")
    await p.wait_for_timeout(500)
    await p.screenshot(path=str(OUT / "phone-0-before-the-picture.png"))
    bad = await p.evaluate(MEASURE, ".gb-ph")
    check(not bad, f"phone: plain compartments hold their words and their dots {bad[:3] or ''}")
    await p.wait_for_function("()=>document.querySelector('.gb-ph img.now')", timeout=60000)
    await p.wait_for_timeout(900)
    await p.screenshot(path=str(OUT / "phone-1-home.png"))
    bad = await p.evaluate(MEASURE, ".gb-ph")
    check(not bad, f"phone: every word stays in its compartment {bad[:3] or ''}")
    check(await p.evaluate("()=>document.documentElement.scrollWidth<=innerWidth"), "phone: nothing wider than the screen")
    await p.locator(f'.gb-ph [data-go="goal:{s.ids["run"]}"]').tap()
    await p.wait_for_timeout(1500)
    check(await p.evaluate("()=>GOALS.view+GOALS.id") == "one" + s.ids["run"], "phone: a compartment opens its goal")
    check(not p.errs, f"phone: no errors {p.errs[:2] or ''}")


async def pages(b, s):
    """The pages of the same things: they open with the point and that picture."""
    # before any picture is there: the same count in plain marks, seen, inside its place and in the middle of it
    seen = """()=>{const out=[];document.querySelectorAll('.win .gb-pic:not([hidden])').forEach(e=>{const q=e.getBoundingClientRect(),m=[...e.querySelectorAll('.gb-pm i')];if(!m.length)return out.push('nothing drawn for '+e.dataset.ref);
      const r=m.map(x=>x.getBoundingClientRect()),l=Math.min(...r.map(x=>x.left))-q.left,g=q.right-Math.max(...r.map(x=>x.right));if(l<4||g<4||r.some(x=>x.top<q.top||x.bottom>q.bottom))out.push('marks leave '+e.dataset.ref);if(m.length<4&&Math.abs(l-g)>12)out.push('marks sit to one side in '+e.dataset.ref);
      m.filter(x=>x.classList.contains('on')).forEach(x=>{const c=getComputedStyle(x);if(c.backgroundColor==='rgba(0, 0, 0, 0)'&&!out.includes('a done mark cannot be seen in '+e.dataset.ref))out.push('a done mark cannot be seen in '+e.dataset.ref)})});return out}"""
    for size in ("desk", "phone"):
        p = await page(b, s, size)
        await p.route("**/api/box/still/**", lambda r: r.abort())
        for name, js in (("goals", "openApp('goals');goalBack()"), ("brief", "openApp('brief')")):
            await p.evaluate("()=>{[...WM.wins.values()].forEach(w=>closeWin(w));" + js + "}")
            await p.wait_for_selector(".win .gb-pic .gb-pm i")
            await p.wait_for_timeout(700)
            await p.screenshot(path=str(OUT / f"page-{name}-{size}-0-before.png"))
            bad = await p.evaluate(seen)
            check(not bad, f"pages: {name} before its picture, on a {size} {bad[:3] or ''}")
        await p.context.close()
        p = await page(b, s, size)
        for _ in range(200):
            if len(s.call("GET", "/api/box")["picture"]["shots"]) >= 6:
                break
            s.call("POST", "/api/box/draw", {"shape": "wide", "night": False})
            await p.wait_for_timeout(500)
        for name, js in (("goal", f"goalOpen('{s.ids['run']}')"), ("goals", "openApp('goals');goalBack()"), ("mission", f"pursuitOpen('{s.ids['mission']}')"), ("brief", "openApp('brief')")):
            await p.evaluate("()=>{[...WM.wins.values()].forEach(w=>closeWin(w));" + js + "}")
            await p.wait_for_function("()=>document.querySelector('.win .gb-pic img')", timeout=20000)
            await p.wait_for_timeout(1300)
            await p.screenshot(path=str(OUT / f"page-{name}-{size}.png"))
            over = await p.evaluate("()=>{const k=document.querySelector('.win .k');return k.scrollWidth-k.clientWidth}")
            if name == "brief":
                check("Two things need you." in await p.inner_text(".win .k"), f"pages: the Brief counts as the box does on a {size}")
            check(over <= 1, f"pages: {name} fits a {size} ({over}px over)")
        check(not p.errs, f"pages: no errors on a {size} {p.errs[:2] or ''}")


async def second(b, s):
    """Somebody who never chose a scene: the Town in front, their goals on the second desktop, said once."""
    p = await page(b, s)
    await p.evaluate("()=>{for(const k of ['immersive.scene','immersive.goals.said','screen.goals'])localStorage.removeItem(k)}")
    c = await b.new_context(viewport={"width": 1440, "height": 900}, reduced_motion="reduce")
    p = await c.new_page()
    await p.goto(s.base + "/")
    await p.wait_for_function("()=>typeof GB==='object'&&typeof immersiveSceneNow==='function'", timeout=30000)
    await p.wait_for_function("()=>localStorage.getItem('screen.goals')==='1'", timeout=30000)
    check(await p.evaluate("()=>[immersiveSceneNow(),GB.on]") == ["island", False], "second: the Town stays in front")
    check("shows your goals" in await p.inner_text("body"), "second: it's said once")
    await p.evaluate("()=>switchDesk(2)")
    await p.wait_for_selector("#goalscene .gb-c", timeout=20000)
    check(await p.evaluate("()=>[immersiveSceneNow(),GB.on]") == ["goals", True], "second: the next desktop is the box")
    await p.evaluate("()=>setImmersiveScene('aurora')")
    await p.wait_for_timeout(500)
    check(await p.evaluate("()=>[immersiveSceneNow(),GB.on,document.getElementById('goalscene').hidden]") == ["aurora", False, True], "second: another scene chosen there wins")


async def empty(b, s):
    p = await page(b, s)
    await drawn(p)
    await p.screenshot(path=str(OUT / "empty.png"))
    await p.get_by_label("What you want to reach").fill("Run 10 km by June")
    check(await p.get_by_role("button", name="Plan it").is_visible(), "empty: it asks for the first goal")
    check(not p.errs, f"empty: no errors {p.errs[:2] or ''}")


async def main():
    from playwright.async_api import async_playwright
    jobs = [("desk", desk, 0), ("inside", inside, 0), ("night", night, 3)          # a theme is the account's, so the dark one has a machine of its own
            , ("phone", phone, 0), ("live", live, 0), ("pages", pages, 0), ("press", press, 1), ("second", second, 1), ("empty", empty, 2)]
    jobs = [j for j in jobs if not ONLY or j[0] in ONLY]
    boxes = {n: await asyncio.to_thread(Bento, int(os.environ.get("GS_PORT", "18961")) + n, n == 2) for n in sorted({j[2] for j in jobs})}
    try:
        async with async_playwright() as pw:
            async def go(name, fn, n):
                b = await pw.chromium.launch()
                try:
                    await fn(b, boxes[n])
                except Exception as e:                               # noqa: BLE001
                    check(False, f"{name}: {type(e).__name__}: {str(e)[:300]}")
                await b.close()
            await asyncio.gather(*(go(*j) for j in jobs))
    finally:
        for s in boxes.values():
            s.stop()
    print("FINDINGS:", FINDINGS or "none")
    return 1 if FINDINGS else 0


if __name__ == "__main__":
    sys.exit(asyncio.run(main()))
