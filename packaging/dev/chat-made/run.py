"""What a chat made, live: the row under the answer, approving an app and turning a mission on
from the chat.

    .venv/bin/python packaging/dev/chat-made/run.py OUT_DIR [TREE]

A real `bento serve` on a throwaway home with a scripted model (brain.py) that calls the real
create_app, create_flow and write_file. One chat turn makes an app, a mission and a file; the
answer ends with a card for each. Allow and open opens the app's consent screen and the
yes writes its grants; Review and turn on lists what the mission would be allowed and switches
it on; Open opens each. A reload keeps the row, with nothing left waiting. Pictures at
1440x900 and on a 390px phone. TREE is the code to run (run it from a frozen copy)."""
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
OUT = Path(sys.argv[1] if len(sys.argv) > 1 else "/tmp/chat-made")
OUT.mkdir(parents=True, exist_ok=True)
PY = sys.executable
PORT, BRAIN = 18941, 18942
BASE = f"http://127.0.0.1:{PORT}"
FINDINGS: list[str] = []
ASK = "Make me a tip calculator, a morning notes mission and a notes file"


def call(method, path, body=None, t=30):
    r = urllib.request.Request(BASE + path, method=method,
                               data=None if body is None else json.dumps(body).encode(),
                               headers={"Content-Type": "application/json", "Origin": BASE})
    return json.loads(urllib.request.urlopen(r, timeout=t).read())


def wait(fn, t=60.0, every=0.3):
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


def up(home):
    shutil.rmtree(home, ignore_errors=True)
    (home / "work").mkdir(parents=True)
    (home / "config.json").write_text(json.dumps({
        "agent_name": "Bento", "setup_complete": True, "permissions_migrated": True, "autonomy": "full",
        "default_model": "custom/fake-1", "workspace": str(home / "work"), "port": PORT,
        "sandbox": {"root": str(home / "work")},
        "pricing": {"custom/fake-1": {"in": 0, "out": 0}}, "pricing_skip": ["custom/fake-1"],
        "memory": {"inject_facts": 0, "auto_learn": False}, "browser": {"auto": False},
        "providers": {"custom": {"enabled": True, "base_url": f"http://127.0.0.1:{BRAIN}/v1",
                                 "api_key": "", "models": ["fake-1"]}}}))
    env = {k: v for k, v in os.environ.items() if "PROXY" not in k.upper() and not k.startswith("AGENTOS_")}
    env.update(AGENTOS_HOME=str(home), AGENTOS_VAULT_KEYRING="0", NO_PROXY="127.0.0.1,localhost",
               PYTHONPATH=str(TREE), AGENTOS_NO_ACCOUNT_STEP="1")
    procs = [subprocess.Popen([PY, str(Path(__file__).with_name("brain.py")), str(BRAIN)], env=env,
                              stdout=open(home / "brain.log", "w"), stderr=subprocess.STDOUT),
             subprocess.Popen([PY, "-m", "agentos", "serve", "--port", str(PORT), "--no-browser",
                               "--if-running", "fail"], env=env, cwd=TREE,
                              stdout=open(home / "server.log", "w"), stderr=subprocess.STDOUT)]
    assert wait(lambda: call("GET", "/api/platform", t=3), 60), "the server did not start"
    return procs


def down(procs):
    for p in procs:
        p.terminate()
    for p in procs:
        try:
            p.wait(10)
        except Exception:  # noqa: BLE001
            p.kill()


async def page_for(pw, phone=False):
    b = await pw.chromium.launch()
    kw = ({"viewport": {"width": 390, "height": 844}, "is_mobile": True, "has_touch": True, "device_scale_factor": 3}
          if phone else {"viewport": {"width": 1440, "height": 900}, "device_scale_factor": 2})
    ctx = await b.new_context(reduced_motion="reduce", **kw)
    p = await ctx.new_page()
    errs = []
    p.on("pageerror", lambda e: errs.append(str(e)))
    await p.goto(BASE + "/")
    await p.wait_for_function("()=>typeof openApp === 'function' && typeof madePut === 'function'", timeout=30000)
    await p.wait_for_timeout(2000)
    await p.evaluate("()=>{try{obClose()}catch(e){};const w=document.getElementById('ob-wiz');if(w)w.remove()}")
    await p.evaluate("()=>openApp('chat')")
    await p.wait_for_selector("#input", timeout=20000)
    await p.wait_for_timeout(800)
    return b, ctx, p, errs


async def tidy(p):
    await p.evaluate("()=>document.querySelectorAll('#toasts .toast').forEach(t=>t.remove())")


async def show_row(p):
    await p.evaluate("()=>{const r=[...document.querySelectorAll('#feed .made-row')].pop();if(r)r.scrollIntoView({block:'end'})}")
    await p.wait_for_timeout(300)


async def desk(pw):
    b, ctx, p, errs = await page_for(pw)
    await p.evaluate("()=>{const w=WM.wins.get('chat');if(w&&!w.max&&typeof toggleMax==='function')toggleMax(w)}")
    print("\n1. One turn makes an app, a mission and a file", flush=True)
    await p.fill("#input", ASK)
    await p.press("#input", "Enter")
    await p.wait_for_selector("#feed .made-row .made-card", timeout=60000)
    await p.wait_for_timeout(1500)
    kinds = await p.evaluate("()=>[...document.querySelectorAll('#feed .made-row .made-card')].map(c=>c.className)")
    check(len(kinds) == 3 and "made-app" in kinds[0] and "made-mission" in kinds[1] and "made-file" in kinds[2],
          f"the answer ends with the app, the mission and the file: {kinds}")
    waits = await p.evaluate("()=>[...document.querySelectorAll('#feed .made-row .made-go')].map(b=>b.textContent)")
    check(waits == ["Allow and open", "Review and turn on"], f"the two that wait say so: {waits}")
    await tidy(p)
    await show_row(p)
    await p.screenshot(path=str(OUT / "made-row-desk.png"))

    print("\n2. Approve what the app uses, from the chat", flush=True)
    await p.locator("#feed .made-app .made-go").click()
    await p.wait_for_timeout(800)
    await p.screenshot(path=str(OUT / "made-approve-desk.png"))
    await p.locator("button.c-ok").click()
    await p.wait_for_timeout(1500)
    apps = call("GET", "/api/apps")
    aid = next(a["id"] for a in (apps.get("apps") or apps) if a["name"] == "Tip calculator")
    man = call("GET", f"/api/apps/{aid}/manifest")
    check(man["status"] == "approved" and man["grants"], f"the app's permissions are approved ({man['status']}, {len(man['grants'])} grant)")
    left = await p.evaluate("()=>[...document.querySelectorAll('#feed .made-app .made-go')].filter(b=>b.textContent!=='Open').length")
    check(left == 0, "the app's card no longer asks")

    check(await p.evaluate(f"()=>!!WM.wins.get('ua_{aid}')"), "and it opened by itself")
    await p.evaluate(f"()=>closeWin(WM.wins.get('ua_{aid}'))")

    print("\n3. Review and turn the mission on, from the chat", flush=True)
    await p.locator("#feed .made-mission .made-go").click()
    await p.wait_for_selector("#feed .made-rev .made-gl", timeout=10000)
    lines = await p.evaluate("()=>[...document.querySelectorAll('#feed .made-rev .made-gl li')].map(l=>l.textContent)")
    check(len(lines) >= 1, f"it lists what turning it on allows: {lines[:3]}")
    await tidy(p)
    await show_row(p)
    await p.screenshot(path=str(OUT / "made-review-desk.png"))
    await p.locator("#feed .made-rev .made-go").click()
    ok = wait(lambda: call("GET", "/api/missions/morning-notes/detail").get("enabled"), 10)
    check(bool(ok), "the mission is switched on")
    await p.wait_for_timeout(1200)
    said = await p.evaluate("()=>(document.querySelector('#feed .made-mission .made-s')||{}).textContent||''")
    check(said == "switched on", f"its card says so: {said!r}")
    await tidy(p)
    await show_row(p)
    await p.screenshot(path=str(OUT / "made-done-desk.png"))

    print("\n4. Open each", flush=True)
    await p.locator("#feed .made-app .made-go").click()
    opened = wait(lambda: None, 0) or await p.evaluate(f"()=>new Promise(r=>setTimeout(()=>r(!!WM.wins.get('ua_{aid}')),1500))")
    check(opened, "Open on the app opens its window")
    await p.screenshot(path=str(OUT / "made-app-open-desk.png"))
    await p.evaluate(f"()=>closeWin(WM.wins.get('ua_{aid}'))")
    await p.locator("#feed .made-mission .made-open").click()
    await p.wait_for_timeout(1500)
    sel = await p.evaluate("()=>typeof MSTUDIO!=='undefined'?MSTUDIO.sel:''")
    check(sel == "morning-notes", f"Open on the mission opens it in Missions ({sel!r})")
    await p.screenshot(path=str(OUT / "made-mission-open-desk.png"))

    print("\n5. A reload keeps the row, with nothing waiting", flush=True)
    await p.reload()
    await p.wait_for_function("()=>typeof openApp === 'function' && typeof madePut === 'function'", timeout=30000)
    await p.wait_for_timeout(1500)
    await p.evaluate("()=>{try{obClose()}catch(e){};openApp('chat')}")
    convs = call("GET", "/api/conversations")
    convs = convs.get("conversations", convs) if isinstance(convs, dict) else convs
    cid = convs[0]["id"]
    await p.wait_for_timeout(800)
    await p.evaluate(f"()=>openConv('{cid}')")
    await p.wait_for_selector("#feed .made-row .made-card", timeout=15000)
    await p.wait_for_timeout(1200)
    waits = await p.evaluate("()=>[...document.querySelectorAll('#feed .made-go')].filter(b=>b.textContent!=='Open').length")
    cards = await p.evaluate("()=>document.querySelectorAll('#feed .made-card').length")
    check(cards == 3 and waits == 0, f"after a reload: {cards} cards, {waits} waiting")
    check(not errs, f"no page errors: {errs[:2]}")
    await b.close()


async def phone(pw):
    print("\n6. On a phone", flush=True)
    b, ctx, p, errs = await page_for(pw, phone=True)
    await p.fill("#input", ASK.replace("tip calculator", "tip calculator again"))
    await p.press("#input", "Enter")
    await p.wait_for_selector("#feed .made-row .made-card", timeout=60000)
    await p.wait_for_timeout(1500)
    cards = await p.evaluate("()=>[...document.querySelectorAll('#feed .made-row .made-card')].map(c=>c.className)")
    check(len(cards) == 3 and "made-app" in cards[0],
          f"asked again, the same app is still in the row (no new version, the call named it): {cards}")
    small = await p.evaluate("""()=>[...document.querySelectorAll('#feed .made-row button')]
      .filter(e=>e.offsetParent).map(e=>[e.textContent.trim(),Math.round(e.getBoundingClientRect().height)])
      .filter(x=>x[1]<44)""")
    check(not small, f"every button is at least 44px: {small[:4]}")
    wide = await p.evaluate("()=>document.documentElement.scrollWidth")
    check(wide <= 390, f"no sideways scroll ({wide}px)")
    await tidy(p)
    await show_row(p)
    await p.screenshot(path=str(OUT / "made-row-phone.png"))
    check(not errs, f"no page errors on the phone: {errs[:2]}")
    await b.close()


async def main():
    from playwright.async_api import async_playwright
    procs = up(OUT / "home")
    try:
        async with async_playwright() as pw:
            await desk(pw)
            await phone(pw)
    finally:
        down(procs)
    print("FINDINGS", FINDINGS)


if __name__ == "__main__":
    asyncio.run(main())
