"""AI-drafted flow steps, live: the AI proposes, the person adds, and the agent does the web part
in the shared browser, handing the sign-in to the person, then adds its steps on a card.

    .venv/bin/python packaging/dev/flow-ai-steps/run.py OUT_DIR [TREE]

A real server on a throwaway home, the recordings run's stand-in site (a sign-in page) and a
scripted model (brain.py). Pictures at 1440x900 and on a 390px phone. TREE is the code to run
(run it from a frozen copy)."""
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
TREE = Path(sys.argv[2]).resolve() if len(sys.argv) > 2 else ROOT
OUT = Path(sys.argv[1] if len(sys.argv) > 1 else "/tmp/flow-ai-steps")
OUT.mkdir(parents=True, exist_ok=True)
PY = sys.executable
PORT, BRAIN, SITEP = 18901, 18902, 18903
BASE, SITE = f"http://127.0.0.1:{PORT}", f"http://127.0.0.1:{SITEP}"
FINDINGS: list[str] = []


def call(method, path, body=None, t=60, base=BASE):
    r = urllib.request.Request(base + path, method=method,
                               data=None if body is None else json.dumps(body).encode(),
                               headers={"Content-Type": "application/json", "Origin": BASE})
    return json.loads(urllib.request.urlopen(r, timeout=t).read())


def wait(fn, t=40.0, every=0.3):
    end = time.time() + t
    while time.time() < end:
        try:
            got = fn()
            if got:
                return got
        except Exception:  # noqa: BLE001
            pass
        time.sleep(every)
    return None


def check(ok, words):
    print(("  ok   " if ok else "  FAIL ") + words, flush=True)
    if not ok:
        FINDINGS.append(words)


def flow():
    return next((r for r in call("GET", "/api/recordings")["recordings"] if r["name"] == "Statement digest"), None)


async def press(p, x, y):
    box = await p.evaluate("""()=>{const c=document.querySelector('.bw-view .sv-cv');const r=c.getBoundingClientRect();
        return {l:r.left,t:r.top,w:r.width,h:r.height,W:c.width,H:c.height}}""")
    await p.mouse.click(box["l"] + x * box["w"] / box["W"], box["t"] + y * box["h"] / box["H"])
    await p.wait_for_timeout(350)


async def tidy(p):
    await p.evaluate("()=>document.querySelectorAll('#toasts .toast').forEach(t=>t.remove())")


async def open_missions(p):
    await p.evaluate("()=>{try{obClose()}catch(e){};const w=document.getElementById('ob-wiz');if(w)w.remove();JOBS.tab='flows';openApp('jobs');refreshApp('jobs')}")
    await p.evaluate("id=>flowOpen(id)", next(r["id"] for r in call("GET", "/api/recordings")["recordings"] if r["name"] == "Statement digest"))
    plan = p.locator(".win .k-sec", has=p.locator("h2", has_text="Or let the AI draft them")).last
    await plan.wait_for(timeout=20000)
    return plan


async def main():
    home = OUT / "home"
    shutil.rmtree(home, ignore_errors=True)
    (home / "work").mkdir(parents=True)
    (home / "config.json").write_text(json.dumps({
        "agent_name": "Bento", "setup_complete": True, "permissions_migrated": True, "autonomy": "full",
        "default_model": "custom/fake-1", "workspace": str(home / "work"), "port": PORT,
        "pricing": {"custom/fake-1": {"in": 0, "out": 0}}, "pricing_skip": ["custom/fake-1"],
        "memory": {"inject_facts": 0, "auto_learn": False}, "browser": {"auto": False},
        "providers": {"custom": {"enabled": True, "base_url": f"http://127.0.0.1:{BRAIN}/v1",
                                 "api_key": "", "models": ["fake-1"]}}}))
    env = {k: v for k, v in os.environ.items() if "PROXY" not in k.upper() and not k.startswith("AGENTOS_")}
    env.update(AGENTOS_HOME=str(home), AGENTOS_VAULT_KEYRING="0", NO_PROXY="127.0.0.1,localhost",
               PYTHONPATH=str(TREE), AGENTOS_FETCH_ALLOW=f"127.0.0.1:{SITEP}",
               AGENTOS_CHROMIUM="/opt/pw-browsers/chromium-1243/chrome-linux64/chrome")
    here = Path(__file__).parent
    procs = [subprocess.Popen([PY, str(ROOT / "packaging/dev/recordings/site.py"), str(SITEP), "0.1"], env=env),
             subprocess.Popen([PY, str(here / "brain.py"), str(BRAIN), SITE], env=env,
                              stdout=open(OUT / "brain.log", "w"), stderr=subprocess.STDOUT),
             subprocess.Popen([PY, "-m", "agentos", "serve", "--port", str(PORT), "--no-browser",
                               "--if-running", "fail"], env=env, cwd=TREE,
                              stdout=open(OUT / "server.log", "w"), stderr=subprocess.STDOUT)]
    try:
        assert wait(lambda: call("GET", "/api/platform", t=3), 90), "the server did not start"
        rid = call("POST", "/api/recordings/new", {"name": "Statement digest"})["recording"]["id"]
        from playwright.async_api import async_playwright
        async with async_playwright() as pw:
            b = await pw.chromium.launch()
            ctx = await b.new_context(viewport={"width": 1440, "height": 900}, device_scale_factor=2,
                                      reduced_motion="reduce")
            p = await ctx.new_page()
            await p.goto(BASE + "/")
            await p.wait_for_function("() => typeof openApp === 'function' && typeof flowPlan === 'function'", timeout=30000)
            await p.wait_for_timeout(2000)
            print("\n1. The AI drafts the steps", flush=True)
            row = await open_missions(p)
            await row.locator("textarea").fill(
                "Every Monday, get my statement from the Ledger, have it summed up in two lines, and tell me")
            await row.get_by_role("button", name="Draft the steps").click()
            await row.locator(".k-row").first.wait_for(timeout=30000)
            items = await row.locator(".k-row-t").all_text_contents()
            print("     proposed:", items, flush=True)
            check(len(items) == 3 and items[0].startswith("In the browser:"), "three steps proposed, the web part in words")
            left = await row.inner_text()
            check("made up" in left, "the click the AI made up is left out, and said")
            check(flow()["count"] == 0, "a draft adds nothing by itself")
            await row.scroll_into_view_if_needed()
            await tidy(p)
            await p.screenshot(path=str(OUT / "flow-ai-draft-desk.png"))
            print("\n2. The person adds the agent's and the message step", flush=True)
            for i in (1, 2):
                await row.locator(".k-row").nth(i).locator("button").click()
                await p.wait_for_timeout(900)
            check(bool(wait(lambda: flow()["count"] == 2, 10)), "the two added steps are in the flow")
            print("\n3. The agent does the web part and hands the sign-in over", flush=True)
            row = await open_missions(p)
            await row.locator(".k-row").first.locator("button").click()
            # the chat says the agent waits for the person in the browser; they open it from there
            await p.wait_for_selector(".tool-need", timeout=60000)
            need = await p.inner_text(".tool-need")
            check("Sign in to the Ledger" in need and ".." not in need, f"the chat says what it waits for ({' '.join(need.split())[:90]!r})")
            await tidy(p)
            await p.screenshot(path=str(OUT / "flow-ai-waiting-desk.png"))
            # the Web window comes to the front by itself; if it hasn't, the chat's button brings it
            if not await p.locator(".win.active .bw-ask:not([hidden])").count():
                await p.locator(".tool-need button").first.click()
            await p.wait_for_selector(".bw-ask:not([hidden])", timeout=30000)
            await p.wait_for_function("()=>{const c=document.querySelector('.bw-view .sv-cv');return c&&c.width>300}", timeout=30000)
            await p.wait_for_timeout(1200)
            asks = await p.inner_text(".bw-ask")
            check("Sign in" in asks, f"the Web window asks the person to sign in ({' '.join(asks.split())[:80]!r})")
            await tidy(p)
            await p.screenshot(path=str(OUT / "flow-ai-signin-desk.png"))
            await press(p, 190, 138)
            await p.keyboard.type("ada@example.com", delay=15)
            await press(p, 190, 198)
            await p.keyboard.type("correct horse battery", delay=15)
            await p.keyboard.press("Enter")
            await p.wait_for_timeout(1500)
            if await p.locator(".bw-ask:not([hidden]) .bw-done").count():
                await p.click(".bw-ask .bw-done")
            await p.wait_for_selector(".approval .btns .allow", timeout=60000)
            card = await p.locator(".ap-float").first.inner_text()
            check(rid not in card and "Statement digest" in card, "the card names the flow, never its id")
            check("Download statement" in card and "sign-in isn't kept" in card,
                  "the card lists the browser steps and says the sign-in isn't kept")
            check("correct horse" not in card, "the password is on no card")
            await tidy(p)
            await p.screenshot(path=str(OUT / "flow-ai-card-desk.png"))
            await p.locator(".ap-float .btns .allow").first.click()
            got = wait(lambda: flow()["count"] >= 4, 40)
            fl = flow()
            print("     steps:", fl["steps"], flush=True)
            check(bool(got) and fl["steps"][0].startswith("Open") and "Download statement" in fl["steps"][1],
                  "the agent's two browser steps went in first, where the proposal put them")
            files = list((home / "recordings").glob("*.json"))
            check(files and not any("correct horse" in f.read_text() for f in files), "the password is in no flow file")
            row = await open_missions(p)
            await row.scroll_into_view_if_needed()
            await tidy(p)
            await p.screenshot(path=str(OUT / "flow-ai-done-desk.png"))
            await ctx.close()
            ctx = await b.new_context(viewport={"width": 390, "height": 844}, is_mobile=True, has_touch=True,
                                      device_scale_factor=3, reduced_motion="reduce")
            p = await ctx.new_page()
            await p.goto(BASE + "/")
            await p.wait_for_function("() => typeof flowPlan === 'function'", timeout=30000)
            await p.wait_for_timeout(2000)
            row = await open_missions(p)
            await row.locator("textarea").fill("Get my statement and tell me")
            await row.get_by_role("button", name="Draft the steps").click()
            await row.locator(".k-row").first.wait_for(timeout=30000)
            await row.scroll_into_view_if_needed()
            await tidy(p)
            await p.screenshot(path=str(OUT / "flow-ai-draft-phone.png"))
            sizes = await row.locator(".k-row button").evaluate_all("els=>els.map(e=>Math.round(e.getBoundingClientRect().height))")
            check(all(s >= 40 for s in sizes), f"every button is finger-sized on a phone ({sizes})")
            wide = await p.evaluate("()=>document.documentElement.scrollWidth")
            check(wide <= 390, f"nothing runs off a 390px phone ({wide})")
            await ctx.close()
            await b.close()
    finally:
        for pr in procs:
            pr.terminate()
        for pr in procs:
            try:
                pr.wait(20)
            except subprocess.TimeoutExpired:
                pr.kill()
    print("FINDINGS", FINDINGS)


if __name__ == "__main__":
    asyncio.run(main())
