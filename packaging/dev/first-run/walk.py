"""How long is it from opening Bento for the first time to a first finished thing?

    python packaging/dev/first-run/walk.py --out DIR [--ask "something that tracks what I spend"]

A real server on an empty home, a real Claude Code as the brain, and one person who does the
least each screen asks for: fills what must be filled, presses the button that goes on. It counts
the screens they see, the presses and the boxes they fill, and the seconds, up to the app they
asked for being open in front of them. A picture is taken of every screen. The same script runs
on any version, so a change to setup is compared with what it replaced.

As in packaging/dev/chat-does, the agent CLI runs outside Bento's jail here and only here: in a
cloud session its sign-in is a file the jail hides. Run it from a frozen copy of the tree."""
import asyncio
import json
import os
import pathlib
import shutil
import subprocess
import sys
import time
import urllib.request

ROOT = pathlib.Path(os.getcwd())
ARGS = sys.argv
OUT = pathlib.Path(ARGS[ARGS.index("--out") + 1] if "--out" in ARGS else "/tmp/first-run")
ASK = ARGS[ARGS.index("--ask") + 1] if "--ask" in ARGS else "something that tracks what I spend"
PORT = int(os.environ.get("DOES_PORT", "8721"))
BASE = f"http://127.0.0.1:{PORT}"
HOME = OUT / "home"
LIMIT = 1300


def up():
    shutil.rmtree(HOME, ignore_errors=True)
    (HOME / "work").mkdir(parents=True)
    (HOME / "config.json").write_text(json.dumps({"agent_name": "Bento", "port": PORT, "workspace": str(HOME / "work"),
                                                  "permissions_migrated": True, "browser": {"auto": False}}))
    env = {**os.environ, "AGENTOS_HOME": str(HOME), "AGENTOS_VAULT_KEYRING": "0"}
    env.pop("AGENTOS_NO_ACCOUNT_STEP", None)
    boot = ("import sys\nfrom agentos import executors\nexecutors.JAIL_ENFORCED = False\n"
            f"sys.argv = ['bento', 'serve', '--port', '{PORT}', '--no-browser', '--if-running', 'fail']\n"
            "from agentos.__main__ import main\nmain()\n")
    srv = subprocess.Popen([sys.executable, "-c", boot], env=env, cwd=ROOT, stdout=open(OUT / "server.log", "w"),
                           stderr=subprocess.STDOUT)
    for _ in range(160):
        try:
            urllib.request.urlopen(BASE + "/api/platform", timeout=2)
            return srv
        except Exception:                                             # noqa: BLE001
            time.sleep(0.5)
    srv.terminate()
    raise SystemExit("the server did not start; see " + str(OUT / "server.log"))


class Person:
    def __init__(self, page):
        self.p, self.presses, self.fills, self.screens, self.n = page, 0, 0, [], 0
        self.t0 = time.time()

    async def press(self, sel, wait=400, optional=False):
        el = self.p.locator(sel).first
        if optional and not await el.is_visible():
            return False
        await el.click(timeout=15000)
        self.presses += 1
        await self.p.wait_for_timeout(wait)
        return True

    async def fill(self, sel, words):
        await self.p.fill(sel, words)
        self.fills += 1

    async def look(self, name):
        self.n += 1
        self.screens.append({"screen": name, "at_s": round(time.time() - self.t0)})
        print(f"  {self.screens[-1]['at_s']:>4} s  {name}", flush=True)
        await self.p.screenshot(path=str(OUT / f"{self.n:02d}-{name}.png"))


async def at(p):
    """The setup step on screen, or '' once setup has let go."""
    return await p.evaluate("()=>{const w=document.getElementById('ob-wiz');if(!w)return '';"
                            "const s=w.querySelector('.ob-step');return s?s.dataset.step:'?'}")


async def step(me, sid):
    p = me.p
    if sid == "account":
        if await p.locator("#ob-u-disp").first.is_visible():        # three questions: a name, and the username follows
            await me.fill("#ob-u-disp", "Ada")
        else:
            await p.wait_for_selector("#ob-acct-form")
            await me.fill("#ob-u-name", "ada")
        await me.fill("#ob-u-pass", "river stone lamp 9")
        await me.press("#ob-u-go", 700)
        await me.press(".dlg button:has-text('Create the account')", 1500, optional=True)
        for _ in range(8):                      # the recovery code: read, ticked, put away
            if not await p.locator(".dlg-scrim").first.is_visible():
                break
            box = p.locator(".dlg-scrim input[type=checkbox]").first
            if await box.is_visible() and not await box.is_checked():
                await box.check()
                me.presses += 1
            btn = p.locator(".dlg-scrim button").last
            await btn.click()
            me.presses += 1
            await p.wait_for_timeout(900)
    elif sid == "shape":
        await me.press("[data-shape=one]")
        await me.press("#ob-shape-go", 900)
    elif sid == "name":
        await me.press("#ob-name-go", 1200)
    elif sid == "model":
        await p.wait_for_selector("#obb-detail", timeout=30000)
        if await p.locator("[data-way=app]").first.is_visible():
            await me.press("[data-way=app]")
        await me.press("#obb-app-use", 3500)
    elif sid == "hello":
        await me.press("#ob-hello-go")
        await p.wait_for_function("()=>{const s=document.querySelector('.ob-step');"
                                  "return !s||s.dataset.step!=='hello'||(document.getElementById('ob-reply')||{textContent:''}).textContent.length>40}",
                                  timeout=120000)
        await p.wait_for_timeout(1500)
        await me.look("hello-answered")
        if await at(p) == "hello":
            await me.press("#ob-hello-next, .ob-body .wiz-next:has-text('Continue'), .ob-item[data-step=outcome]", 700)
    elif sid == "outcome":
        await p.wait_for_selector("#ob-outcome textarea")
        await me.fill("#ob-outcome textarea", ASK)
        await p.wait_for_timeout(1200)
        await me.look("outcome-said")
        await me.press("#ob-outcome .k-btn.primary", 1200)
    elif sid == "app":
        await me.press("#ob-app-go", 1500)
    else:
        await me.press("#ob-skip", 900)


async def main():
    from playwright.async_api import async_playwright
    OUT.mkdir(parents=True, exist_ok=True)
    srv = up()
    rep = {"asked": ASK}
    try:
        async with async_playwright() as pw:
            b = await pw.chromium.launch()
            p = await (await b.new_context(viewport={"width": 1440, "height": 900}, device_scale_factor=2,
                                           reduced_motion="reduce")).new_page()
            errs = []
            p.on("pageerror", lambda e: errs.append(str(e)))
            await p.goto(BASE + "/")
            await p.wait_for_selector("#ob-wiz .ob-step", timeout=60000)
            await p.wait_for_timeout(900)
            me, seen = Person(p), []
            while time.time() - me.t0 < LIMIT:
                sid = await at(p)
                if not sid:
                    break
                if seen.count(sid) > 1:
                    raise SystemExit(f"stuck on the {sid} step")
                seen.append(sid)
                await me.look("step-" + sid)
                if await p.locator(f".ob-item.on.done[data-step={sid}]").count():
                    # done, and still standing here: the person has to find the next one themselves
                    await me.press(".ob-item.todo", 900)
                    continue
                await step(me, sid)
            rep["setup"] = {"steps": seen, "screens": me.n, "presses": me.presses, "boxes": me.fills,
                            "seconds": round(time.time() - me.t0)}
            await p.wait_for_timeout(1500)
            await me.look("after-setup")
            # App Studio opens with the sentence in the box on the version this replaces
            box = p.locator(".win textarea[placeholder*='pomodoro']").first
            if await box.is_visible():
                if not await box.input_value():
                    await box.fill(ASK)         # said once already: this version lost it on the way
                    me.fills += 1
                    rep["typed_twice"] = True
                go = p.locator(".win button:has-text('Build it')").first
            else:
                go = p.locator("#st-build, #st-go").first
            if await go.is_visible():
                await go.click()
                me.presses += 1
                await p.wait_for_timeout(9000)
                await me.look("building")
                own = p.locator("button:has-text('Build my own'), button:has-text('Build it anyway')").first
                if await own.is_visible():
                    await own.click()
                    me.presses += 1
            made = None
            mid = 0
            showed = False
            while time.time() - me.t0 < LIMIT:
                d = await p.evaluate("()=>fetch('/api/apps').then(r=>r.json())")
                if d.get("apps"):
                    made = d["apps"][0]
                    rep["first_version_s"] = round(time.time() - me.t0)
                    break
                if not showed and time.time() - me.t0 > 60 and await p.locator("#home [data-work]").first.is_visible():
                    showed = True                     # look in on it, the way somebody waiting would
                    await me.look("home-while-it-works")
                    await me.press("#home [data-work]", 2500)
                    await me.look("the-plan-of-it")
                    await p.evaluate("()=>WM.wins.forEach(w=>closeWin(w))")
                mid += 1
                if mid == 6:
                    await me.look("while-it-works")
                await p.wait_for_timeout(3000)
            rep["app"] = made and made["name"]
            await p.wait_for_timeout(2500)
            await me.look("made")
            if made and not await p.locator(f".win:has(iframe[src*='{made['id']}'])").first.is_visible():
                await p.evaluate("(id)=>loadUserApps().then(()=>openApp('ua_'+id))", made["id"])
                me.presses += 1
                await p.wait_for_timeout(3500)
            await me.look("open")
            allow = p.locator(".consent-box .c-ok").first      # what it asks for, answered where it's asked
            if made and await allow.is_visible():
                await allow.click()
                me.presses += 1
                await p.wait_for_timeout(3500)
                rep["usable_s"] = round(time.time() - me.t0)
                await me.look("usable")
            if made:                                     # and once it's finished, what Bento thinks is next
                for _ in range(90):
                    if time.time() - me.t0 > LIMIT or not await p.evaluate("()=>fetch('/api/home').then(r=>r.json()).then(h=>(h.working||[]).length,()=>0)"):
                        break
                    await p.wait_for_timeout(5000)
                rep["finished_s"] = round(time.time() - me.t0)
                await p.wait_for_timeout(25000)
                await p.evaluate("()=>{WM.wins.forEach(w=>closeWin(w));if(typeof homeLoad==='function')homeLoad(true)}")
                await p.wait_for_timeout(2500)
                await me.look("home-after")
            rep["total"] = {"screens": me.n, "presses": me.presses, "boxes": me.fills,
                            "seconds": round(time.time() - me.t0)}
            rep["screens"], rep["page_errors"] = me.screens, errs[:5]
            await b.close()
    finally:
        (OUT / "report.json").write_text(json.dumps(rep, indent=1))
        print(json.dumps({k: rep.get(k) for k in ("setup", "app", "first_version_s", "usable_s", "finished_s", "total", "page_errors")}, indent=1))
        srv.terminate()
        try:
            srv.wait(20)
        except Exception:                                             # noqa: BLE001
            srv.kill()


asyncio.run(main())
