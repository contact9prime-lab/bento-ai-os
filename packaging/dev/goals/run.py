"""Goals, live: today's step on every screen, one tap that records it, and the app at both sizes.

    python packaging/dev/goals/run.py OUT_DIR [TREE]

A real `bento serve` on a throwaway home with three goals: a run in training (a step due today, a
question open, a checkpoint ahead, a step Bento does), a counted one a company works on, and one
that was reached. First every screen that should show today's step is read for it, then the taps
are pressed and read back from the server, then every page of the app is photographed and measured
(nothing wider than the screen, no control on another, 44px on a phone, one primary button). TREE
is the code to run (run it from a frozen copy)."""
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
OUT = Path(ARGS[0] if ARGS else "/tmp/goals")
TREE = Path(ARGS[1]).resolve() if len(ARGS) > 1 else ROOT
OUT.mkdir(parents=True, exist_ok=True)
PORT = int(os.environ.get("KIT_PORT", "18951"))
BASE = f"http://127.0.0.1:{PORT}"
FINDINGS: list[str] = []

SEED = r'''
import datetime as dt, json
from agentos import company, config as cfgmod, goals
from agentos.memory import Store
cfg, store = cfgmod.load_config(), Store()
day = lambda n: (dt.date.today() + dt.timedelta(days=n)).isoformat()
company.create(cfg, store, "Paper & Co", "Notebooks made by hand")
cfgmod.save_config(cfg)
run = goals.create(cfg, store, "Run a half marathon", target="21.1 km without walking", due=day(80), start="5 km, three times a week",
  why="I said I would", company="none", plan=[
  {"title": "Run 3 km, easy", "due": day(-2), "detail": "The first one. Slow is right."},
  {"title": "Run 4 km, easy", "due": day(0), "detail": "Slow enough to talk in full sentences."},
  {"title": "Run 6 km", "due": day(3), "detail": "Your longest yet."},
  {"title": "Find three races on or near the date", "by": "agent:researcher", "due": day(2)},
  {"kind": "checkpoint", "title": "11 km comfortably", "due": day(40), "detail": "If not, the plan gets more walking."},
  {"title": "Run 14 km", "due": day(60)},
  {"kind": "question", "title": "Any injury or condition to plan around?", "detail": "It changes how fast the long runs grow.", "options": ["No", "Yes, a knee"]}])["goal"]
goals.set_step(store, goals.steps(store, run["id"])[0]["id"], "done")
cust = goals.create(cfg, store, "Ten paying customers", target="Ten people paying for a notebook each month", due=day(98), unit="customers", from_n=0, to_n=10,
  company="Paper & Co", plan=[{"title": "Write to twenty people who asked", "due": day(1)}, {"title": "A page that takes orders", "by": "lead", "due": day(4)},
  {"kind": "checkpoint", "title": "Three customers", "due": day(30)}])["goal"]
goals.set_progress(store, cust["id"], 2)
old = goals.create(cfg, store, "Learn to swim", target="Four lengths", company="none", plan=[])["goal"]
goals.edit(cfg, store, old["id"], {"state": "reached"})
for g in (run, cust): goals.hello(store, g["id"])
goals.file_due(store)
print(json.dumps({"run": run["id"], "cust": cust["id"]}))
'''


def call(method, path, body=None, t=60):
    r = urllib.request.Request(BASE + path, method=method, data=None if body is None else json.dumps(body).encode(),
                               headers={"Content-Type": "application/json", "Origin": BASE})
    return json.loads(urllib.request.urlopen(r, timeout=t).read() or b"{}")


def check(ok, words):
    print(("  ok   " if ok else "  FAIL ") + words, flush=True)
    if not ok:
        FINDINGS.append(words)


MEASURE = """([root,floor]) => {
  root=typeof root==='string'?document.querySelector(root):(WM.wins.get('goals')||winsOf('goals')[0]).el.querySelector('.wbody');
  const vis=e=>{if(e.closest('details:not([open])')&&!e.closest('summary'))return false;const r=e.getBoundingClientRect();return r.width>0&&r.height>0&&getComputedStyle(e).visibility!=='hidden'};
  const ctl=[...root.querySelectorAll('button,select,input:not([type=checkbox]),textarea')].filter(vis).filter(e=>!e.closest('.task-chat'));
  const small=ctl.filter(e=>e.getBoundingClientRect().height<floor).map(e=>(e.textContent||e.placeholder||e.tagName).trim().slice(0,30)+' '+Math.round(e.getBoundingClientRect().height));
  const wide=[...root.querySelectorAll('.k *')].filter(vis).filter(e=>!e.closest('.k-tabs')).filter(e=>e.getBoundingClientRect().right>innerWidth+1).map(e=>e.className+' '+Math.round(e.getBoundingClientRect().right)).slice(0,5);
  const hit=[];for(let i=0;i<ctl.length;i++)for(let j=i+1;j<ctl.length;j++){if(ctl[i].contains(ctl[j])||ctl[j].contains(ctl[i])||!!ctl[i].closest('.stay')!==!!ctl[j].closest('.stay'))continue;      // a bar that stays has the page pass under it
    const a=ctl[i].getBoundingClientRect(),b=ctl[j].getBoundingClientRect();
    if(Math.min(a.right,b.right)-Math.max(a.left,b.left)>2&&Math.min(a.bottom,b.bottom)-Math.max(a.top,b.top)>2)hit.push(ctl[i].textContent.slice(0,20)+' x '+ctl[j].textContent.slice(0,20))}
  return {small,wide,hit};
}"""
CLOSE = "()=>{document.querySelectorAll('#toasts .toast,.k-scrim').forEach(t=>t.remove());[...WM.wins.values()].forEach(w=>closeWin(w))}"
DRAFT = {"title": "First draft of my book", "target": "60,000 words, start to finish", "due": "", "company": "none", "company_name": "", "dropped": [], "plan": [
    {"kind": "step", "title": "Write 500 words", "detail": "Any chapter. Bad is fine.", "when": "tomorrow", "options": [], "due": ""},
    {"kind": "work", "title": "Turn your notes into a chapter list", "detail": "", "when": "Thursday", "owner": "lead", "owner_words": "Bento", "due": ""},
    {"kind": "checkpoint", "title": "A third of the way, 20,000 words", "detail": "If not, the date moves or the book gets shorter.", "when": "28 February", "options": [], "due": ""},
    {"kind": "question", "title": "Which days can you write?", "detail": "", "options": [], "due": ""}]}


async def page(b, size):
    kw = ({"viewport": {"width": 390, "height": 844}, "is_mobile": True, "has_touch": True, "device_scale_factor": 3}
          if size == "phone" else {"viewport": {"width": 1440, "height": 900}, "device_scale_factor": 2})
    p = await (await b.new_context(reduced_motion="reduce", **kw)).new_page()
    p.errs = []
    p.on("pageerror", lambda e: p.errs.append(str(e) + " " + (e.stack or "")[:900]))
    p.on("response", lambda x: x.status >= 400 and "/api/wallpaper" not in x.url and p.errs.append(f"{x.status} {x.url}"))
    await p.goto(BASE + "/")
    await p.wait_for_function("()=>typeof openApp==='function'&&typeof GOALS==='object'", timeout=30000)
    await p.evaluate("()=>{try{obClose()}catch(e){};const w=document.getElementById('ob-wiz');if(w)w.remove()}")
    await p.wait_for_timeout(2500)
    p.set_default_timeout(8000)
    return p


async def shoot(pw, size, ids):
    b = await pw.chromium.launch()
    p = await page(b, size)
    home = "#ph-home" if size == "phone" else "#home .hm-goal"

    async def shot(name, js="", root=None, wait=1300):
        if js:
            await p.evaluate(js)
        await p.wait_for_timeout(wait)
        await p.screenshot(path=str(OUT / f"{name}-{size}.png"))
        if root is not False:
            m = await p.evaluate(MEASURE, [root, 39.5 if root == '#welcome' else 43.5])
            check(not m["wide"], f"{size} {name}: nothing wider than the screen {m['wide'] or ''}")
            check(not m["hit"], f"{size} {name}: no control on another {m['hit'][:3] or ''}")
            if size == "phone":
                check(not m["small"], f"{size} {name}: every control is a fingertip tall {m['small'][:4] or ''}")

    # today's step is where somebody looks
    await shot("home", root=home if size == "phone" else home)
    check("Run 4 km" in await p.inner_text(home), f"{size}: Home says today's step")
    if size == "desk":
        await shot("home-aurora", "()=>{setImmersiveScene('aurora')}", home, 2500)
        await p.evaluate("()=>setImmersiveScene('island')")
    await shot("chat", CLOSE[:-1] + ";openApp('chat');newChat&&newChat()}", "#welcome", 1800)
    check("Run 4 km" in await p.inner_text("#welcome"), f"{size}: an empty chat says today's step")
    await shot("brief", CLOSE[:-1] + ";openApp('brief')}", False)
    check("Run 4 km" in await p.inner_text("[data-brief]"), f"{size}: the Brief says today's step")
    await shot("list", CLOSE[:-1] + ";GOALS.view='list';openApp('goals')}")
    await shot("one", f"()=>goalOpen('{ids['run']}')", wait=2200)
    if size == "phone":
        await p.evaluate("()=>goalRoot().scrollTop=700")
        await shot("one-road")
    await shot("counted", f"()=>goalOpen('{ids['cust']}')", wait=2200)
    await shot("step", f"()=>{{goalOpen('{ids['run']}');setTimeout(()=>goalStepSheet(GOALS.one,GOALS.one.steps[2]),1200)}}", ".k-sheet", 2200)
    await shot("new", "()=>{document.querySelectorAll('.k-scrim').forEach(t=>t.remove());goalStartNew('Finish a first draft of my book by summer')}")
    await shot("draft", "()=>{GOALS.draft=" + json.dumps(DRAFT) + ";goalPaint()}")
    check(not p.errs, f"{size}: no errors on the page {p.errs[:2] or ''}")
    await b.close()


async def use(pw, ids):
    """Every tap that changes something, pressed on the screen where it stands, read back from the server."""
    b = await pw.chromium.launch()
    p = await page(b, "desk")
    one = lambda gid=ids["run"]: call("GET", f"/api/goals/{gid}")          # noqa: E731

    async def until(what, fn, secs=8):
        ok = False
        for _ in range(int(secs * 5)):
            ok = bool(fn())
            if ok:
                break
            await p.wait_for_timeout(200)
        check(ok, "use: " + what)

    ph = await page(b, "phone")
    await ph.locator("#ph-home").get_by_role("button", name="I did it").first.click()
    await until("I did it on the phone's Home records it", lambda: [s for s in one()["steps"] if s["title"].startswith("Run 4")][0]["state"] == "done")
    await ph.locator("#ph-home").get_by_role("button", name="Yes, a knee").click()
    await until("a question answered on the phone's Home", lambda: any("knee" in s["note"] for s in one()["steps"]))
    await ph.wait_for_timeout(900)
    await ph.screenshot(path=str(OUT / "home-done-phone.png"))
    check("Run 4 km" not in await ph.inner_text("#ph-home .ph-goal") if await ph.locator("#ph-home .ph-goal").count() else True, "use: and it leaves Home")
    brief = call("GET", "/api/brief")
    check(not [i for i in brief["items"] if i["title"].startswith("Run 4") and i["state"] == "open"], "use: and it leaves the Brief")
    await p.wait_for_timeout(1500)
    check(await p.locator("#home .hm-goal").get_by_text("Run 4 km").count() == 0, "use: and the desktop that was open")

    k = p.locator(".win .k").first
    await p.evaluate(f"()=>goalOpen('{ids['run']}')")
    await k.get_by_placeholder("Add a step").fill("Buy running socks")
    await k.get_by_role("button", name="Add it").click()
    await until("a step added", lambda: any(s["title"] == "Buy running socks" for s in one()["steps"]))
    await k.get_by_role("button", name="Change Buy running socks").click()
    await p.locator(".k-sheet").get_by_label("Step").fill("Buy two pairs of socks")
    await p.locator(".k-sheet").get_by_role("button", name="Save").click()
    await until("a step changed", lambda: any(s["title"] == "Buy two pairs of socks" for s in one()["steps"]))
    await p.evaluate(f"()=>goalOpen('{ids['cust']}')")
    await k.locator(".k-tab", has_text="going").click()
    await k.get_by_label("Where it stands now").fill("4")
    await k.get_by_role("button", name="Record it").click()
    await until("a number recorded", lambda: one(ids["cust"])["now_n"] == 4)
    await k.get_by_role("button", name="Change the goal").first.click()
    await p.locator(".k-sheet").get_by_role("button", name="Pause it").click()
    await until("a goal paused", lambda: one(ids["cust"])["state"] == "paused")
    await k.get_by_role("button", name="Carry on").click()
    await until("and carried on", lambda: one(ids["cust"])["state"] == "active")
    await p.evaluate("()=>{goalStartNew('x');GOALS.draft=" + json.dumps(DRAFT) + ";}")
    await p.wait_for_timeout(700)
    await k.locator("summary", has_text="The whole plan").click()
    await k.get_by_role("button", name="Leave out Write 500 words").click()
    await k.get_by_role("button", name="Keep this goal").click()
    await until("a plan kept, without the step left out", lambda: any(
        g["title"] == "First draft of my book" for g in call("GET", "/api/goals")["goals"]))
    new = next(g for g in call("GET", "/api/goals")["goals"] if g["title"].startswith("First draft"))
    check(not any(s["title"].startswith("Write 500") for s in one(new["id"])["steps"]), "use: the step left out isn't kept")
    check(not (p.errs or ph.errs), f"use: no errors on the page {(p.errs + ph.errs)[:2] or ''}")
    await b.close()


async def main():
    from playwright.async_api import async_playwright
    home = OUT / "home"
    shutil.rmtree(home, ignore_errors=True)
    home.mkdir(parents=True)
    env = {k: v for k, v in os.environ.items() if not k.startswith("AGENTOS_")}
    env.update(AGENTOS_HOME=str(home), HOME=str(home), AGENTOS_VAULT_KEYRING="0", AGENTOS_NO_ACCOUNT_STEP="1", PYTHONPATH=str(TREE))
    (home / "config.json").write_text(json.dumps({"port": PORT, "setup_complete": True, "agent_name": "Bento", "workspace": str(home / "work"),
                                                  "netwatch": {"mode": "off"}, "browser": {"auto": False}, "pool": {"on": False}}))
    py = os.environ.get("GOALS_PYTHON", sys.executable)
    got = subprocess.run([py, "-c", SEED], cwd=TREE, env=env, capture_output=True, text=True)
    if got.returncode:
        raise SystemExit(got.stderr[-3000:])
    ids = json.loads(got.stdout.strip().splitlines()[-1])
    log = (OUT / "server.log").open("w")
    srv = subprocess.Popen([py, "-m", "agentos", "serve", "--port", str(PORT), "--host", "127.0.0.1"], cwd=TREE, env=env, stdout=log, stderr=log)
    try:
        for _ in range(200):
            try:
                call("GET", "/api/goals", t=2)
                break
            except Exception:                                         # noqa: BLE001
                time.sleep(0.25)
        async with async_playwright() as pw:
            if "--use" not in sys.argv:
                await asyncio.gather(shoot(pw, "desk", ids), shoot(pw, "phone", ids))
            if "--photos" not in sys.argv:
                await use(pw, ids)
    finally:
        srv.terminate()
        try:
            srv.wait(15)
        except Exception:                                             # noqa: BLE001
            srv.kill()
    print("\nFINDINGS", json.dumps(FINDINGS, indent=1))


if __name__ == "__main__":
    asyncio.run(main())
