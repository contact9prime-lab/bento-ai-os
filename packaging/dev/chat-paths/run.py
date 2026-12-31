"""A chat as a tree: an app is built over three turns, the chat goes back to the first, takes another way, and the two are held side by
side, tried and combined.

    python packaging/dev/chat-paths/run.py OUT_DIR [TREE] [--phone]      (about a minute)

Asked for as "go back up and take another route … like the github branch but in the chat". A real server on a throwaway home; only the
AI is scripted (brain.py). Every press is read back from the server: the messages the chat has, and the app as it is."""
import asyncio
import json
import os
import shutil
import subprocess
import sys
import time
import urllib.request
from pathlib import Path

ARGS = [a for a in sys.argv[1:] if not a.startswith("--")]
OUT, TREE = Path(ARGS[0]).resolve(), Path(ARGS[1] if len(ARGS) > 1 else Path(__file__).resolve().parents[3]).resolve()
SIZE = "phone" if "--phone" in sys.argv else "desk"
PORT, PY = int(os.environ.get("KIT_PORT") or 20700) + (10 if SIZE == "phone" else 0), os.environ.get("BENTO_PY", sys.executable)
BASE, found = f"http://127.0.0.1:{PORT}", []
def call(method, path, body=None):
    r = urllib.request.Request(BASE + path, method=method, data=None if body is None else json.dumps(body).encode(), headers={"Content-Type": "application/json", "Origin": BASE})
    return json.loads(urllib.request.build_opener(urllib.request.ProxyHandler({})).open(r, timeout=20).read() or b"{}")


def check(ok, what):
    print(("  ok   " if ok else "  FAIL ") + what, flush=True)
    if not ok:
        found.append(what)


async def main():
    from playwright.async_api import async_playwright
    home = OUT / ("home-" + SIZE)
    shutil.rmtree(home, ignore_errors=True)
    (home / "work").mkdir(parents=True)
    heard = home / "heard.jsonl"
    env = {k: v for k, v in os.environ.items() if not k.startswith("AGENTOS_") and "PROXY" not in k.upper()}
    env.update(AGENTOS_HOME=str(home), HOME=str(home), AGENTOS_VAULT_KEYRING="0", AGENTOS_NO_ACCOUNT_STEP="1", PYTHONPATH=str(TREE), NO_PROXY="127.0.0.1,localhost")
    (home / "config.json").write_text(json.dumps({"port": PORT, "setup_complete": True, "permissions_migrated": True, "agent_name": "Bento", "workspace": str(home / "work"),
                                                  "default_model": "custom/fake-1", "pricing_skip": ["custom/fake-1"], "autonomy": "full", "browser": {"auto": False},
                                                  "providers": {"custom": {"enabled": True, "base_url": f"http://127.0.0.1:{PORT + 1}/v1", "api_key": "", "models": ["fake-1"]}}}))
    procs = [subprocess.Popen([PY, str(Path(__file__).with_name("brain.py")), str(PORT + 1), str(heard)], env=env),
             subprocess.Popen([PY, "-m", "agentos", "serve", "--port", str(PORT), "--no-browser"], cwd=TREE, env=env, stdout=(OUT / f"server-{SIZE}.log").open("w"), stderr=subprocess.STDOUT)]
    try:
        for _ in range(160):
            try:
                call("GET", "/api/apps")
                break
            except Exception:                                         # noqa: BLE001
                time.sleep(.25)
        async with async_playwright() as pw:
            b = await pw.chromium.launch()
            kw = {"viewport": {"width": 390, "height": 844}, "is_mobile": True, "has_touch": True, "device_scale_factor": 3} if SIZE == "phone" else {"viewport": {"width": 1440, "height": 900}, "device_scale_factor": 2}
            p = await (await b.new_context(reduced_motion="reduce", **kw)).new_page()
            errs = []
            p.on("pageerror", lambda e: errs.append(str(e)))
            await p.add_init_script("if(window===top){localStorage.setItem('immersive.scene','aurora');localStorage.setItem('immersive.town','1')}")
            await p.goto(BASE)
            await p.wait_for_function("()=>typeof setImmersiveScene==='function'&&typeof openApp==='function'", timeout=30000)
            await p.evaluate("()=>{try{obClose()}catch(e){};const x=document.getElementById('ob-wiz');if(x)x.remove();openApp('chat');const w=WM.wins.get('chat');if(w&&!document.body.classList.contains('phone'))toggleMax(w)}")
            p.set_default_timeout(12000)
            await p.wait_for_timeout(1200)

            async def shot(name):
                await p.evaluate("()=>document.querySelectorAll('#toasts .toast,.pops>*').forEach(x=>x.remove())")
                await p.wait_for_timeout(700)
                await p.screenshot(path=str(OUT / f"cp-{name}-{SIZE}.png"))

            async def say(text):
                n = await p.locator("#feed .msg.assistant").count()
                await p.fill("#input", text)
                await p.locator("#input").press("Enter")
                await p.wait_for_function(f"()=>document.querySelectorAll('#feed .msg.assistant').length>{n}&&!running", timeout=20000)
                await p.wait_for_timeout(700)
            text = lambda s: p.evaluate("s=>(document.querySelector(s)||{}).innerText||''", s)             # noqa: E731
            tree = ".cpt" if SIZE == "desk" else ".cpt"
            now = lambda: next(a for a in call("GET", "/api/apps?html=1").get("apps", []) if a["name"] == "Class planner")      # noqa: E731
            html = lambda: (lambda vs: call("GET", f"/api/apps/{aid}/versions/{vs[0]['version']}")["html"])(call("GET", f"/api/apps/{aid}/versions")["versions"])      # noqa: E731

            async def back_to_chat():
                if SIZE == "phone" and await p.evaluate("()=>!!WM.wins.get('stage')&&WM.wins.get('stage').el.classList.contains('active')"):
                    await p.evaluate("()=>openApp('chat')")
                    await p.wait_for_timeout(500)
            await p.evaluate("()=>newChat()")
            await say("Make me a planner for my pottery classes")
            aid = now()["id"]
            await say("Add bars so I see which are filling")
            await say("Say who teaches at the bottom")
            cid = await p.evaluate("()=>currentConv")
            check("Maya and Omar" in html(), "three turns, three versions of the app")
            check(await p.locator("#pathbtn").is_hidden(), "a chat with one way says nothing about ways")
            # ---- one way, seen from an X-ray ----
            await p.evaluate("()=>chatPathsOpen(currentConv,feed)")
            await p.locator(".cpt-row").first.wait_for()
            check("One way so far" in await text(".cpt") and await p.locator(".cpt-row").count() == 3, "the whole chat, a row for every question")
            await p.wait_for_timeout(2500)
            await shot("one")
            await back_to_chat()
            # ---- back to the first answer, from the chat itself ----
            first = p.locator("#feed .msg.assistant").first
            await first.scroll_into_view_if_needed()
            await first.hover()
            await first.get_by_role("button", name="Go from here").click()
            await p.locator("#pathband").wait_for()
            check(await p.locator("#feed .msg.user").count() == 1, "the chat stands at the first answer")
            check("bar" not in html().split("<style>")[1].split("</style>")[0] and "Maya" not in html(), "and the app is as it was there")
            check("starts another way" in await text("#pathband"), "the box says what the next question does")
            await p.wait_for_timeout(500)
            await shot("back")
            await say("Make it a colourful board instead")
            check("17323a" in html() and await p.locator("#pathband").count() == 0, "another way, with its own app")
            told = [json.loads(x) for x in heard.read_text().splitlines()]
            check(told[-1]["before"] == ["Make me a planner for my pottery classes"], f"whoever answers knows only this way: {told[-1]['before']}")
            check("2" in await text("#pathbtn"), "the chat says it has two ways")
            if SIZE == "phone":
                await p.locator("#pathbtn").click()
            elif not await p.locator(".cpt").count():
                await p.locator("#pathbtn").click()
            await p.locator(".cpt-way").nth(1).wait_for()
            t = await text(".cpt")
            check("Two ways through this chat." in t and "You\u2019re on \u201cMake it a colourful board instead\u201d." in t, "the tree names both")
            await p.wait_for_function("()=>[...document.querySelectorAll('.cpt-way .k-apppic')].every(x=>x.classList.contains('on'))", timeout=45000)
            await shot("tree")
            small = await p.evaluate("()=>[...document.querySelectorAll('.cpt button')].filter(b=>{const r=b.getBoundingClientRect();return r.height<43.5||b.scrollWidth>b.clientWidth+1}).map(b=>b.textContent)")
            check(SIZE != "phone" or not small, f"every button is a fingertip tall: {small}")
            wide = await p.evaluate("()=>{const e=document.querySelector('.cpt');return e.scrollWidth-e.clientWidth}")
            check(wide <= 1, f"nothing runs off the side ({wide})")
            # ---- a turn, opened ----
            await p.locator(".cpt-row .cpt-q").nth(1).click()
            await p.locator(".cpt-more").wait_for()
            await p.wait_for_timeout(2500)
            await shot("turn")
            await p.locator(".cpt-row .cpt-q").nth(1).click()
            # ---- side by side ----
            await p.locator(".cpt-way").first.get_by_role("button", name="Compare").click()
            await p.locator(".cpt-two").wait_for()
            t = await text(".cpt")
            check("They parted after" in t.replace("THEY PARTED", "They parted") and "Lines of the app changed" in t, "side by side, from where they parted")
            await p.wait_for_function("()=>[...document.querySelectorAll('.cpt-two .k-apppic')].every(x=>x.classList.contains('on'))", timeout=45000)
            await p.get_by_role("button", name="What sets them apart?").click()
            await p.wait_for_function("()=>/Written by your AI/.test(document.querySelector('.cpt').innerText)", timeout=20000)
            await shot("compare")
            await p.evaluate("()=>{const e=document.querySelector('.cpt');e.scrollTop=e.scrollHeight}")
            await shot("compare-end")
            await p.locator("[data-side=a]").get_by_role("button", name="Try it").click()
            fr = p.frame_locator("[data-side=a] iframe")
            await fr.locator("h1").wait_for()
            check("Maya and Omar" in await fr.locator("footer").inner_text(), "the older version runs right there")
            await p.locator("[data-side=a]").get_by_role("button", name="Close it").click()
            # ---- carry on with the first way, then a third from the start, and both of them in one ----
            await p.locator("[data-side=a]").get_by_role("button", name="Carry on here").click()
            await p.wait_for_function("()=>document.querySelectorAll('#feed .msg.user').length===3", timeout=9000)
            check("Maya and Omar" in html(), "back on the first way, with its app")
            v = call("GET", f"/api/conversations/{cid}/paths")
            check(len(v["turns"]) == 4 and [x["name"] for x in v["paths"]] == ["The first way", "Make it a colourful board instead"], "nothing was lost and nothing changed places")
            call("POST", f"/api/conversations/{cid}/paths", {"do": "go", "turn": v["turns"][0]["id"]})
            await p.wait_for_function("()=>document.querySelectorAll('#feed .msg.user').length===1", timeout=9000)
            check(True, "moved on another screen, this one follows")
            await back_to_chat()
            await say("Put the next open evening at the top")
            await p.evaluate("()=>chatPathsOpen(currentConv,feed)")
            await p.locator(".cpt-way").nth(2).wait_for()
            await p.wait_for_function("()=>[...document.querySelectorAll('.cpt-way .k-apppic')].every(x=>x.classList.contains('on'))", timeout=45000)
            await shot("three")
            await p.locator(".cpt-way").first.get_by_role("button", name="Compare").click()
            await p.get_by_role("button", name="Bring it in").click()
            await p.wait_for_function("()=>/Brought what/.test(document.querySelector('#feed').innerText)", timeout=9000)
            h = html()
            check("Next open evening" in h and "Maya and Omar" in h and "class=\"bar\"" in h, "the app has what both ways added")
            await shot("both")
            # ---- the board and the list disagree everywhere: the agent is given both ----
            await p.evaluate("()=>chatPathsOpen(currentConv,feed)")
            await p.locator(".cpt-way").nth(1).get_by_role("button", name="Compare").click()
            await p.get_by_role("button", name="Bring it in").click()
            await p.wait_for_function("()=>/Bring what the attached version/.test(document.querySelector('#feed').innerText)&&!running", timeout=15000)
            check("Class planner" in await text("#feed"), "a clash goes to Bento in the chat, with the other version attached")
            check("Maya and Omar" in html(), "and changed nothing by itself")
            await p.evaluate("c=>openConv(c)", cid)
            await p.wait_for_timeout(600)
            # ---- from one answer taken apart, up to the whole chat, and in the dark ----
            await p.locator("#feed .xray-btn").last.scroll_into_view_if_needed()
            await p.locator("#feed .xray-btn").last.click()
            await p.locator(".stg-bar").get_by_text("The whole chat" if SIZE == "desk" else "Chat", exact=True).click()
            await p.locator(".cpt-row.open").wait_for()
            check(True, "an X-ray leads up to the whole chat, with that answer open")
            await p.evaluate("()=>{applyTheme('nova');const e=document.querySelector('.cpt');e.scrollTop=0}")
            await p.wait_for_timeout(900)
            await shot("dark")
            check(not errs, f"no error in the page: {errs[:3]}")
            await b.close()
    finally:
        for x in procs:
            x.terminate()
        for x in procs:
            x.wait(20)
    print("FINDINGS:", found or "none")


OUT.mkdir(parents=True, exist_ok=True)
asyncio.run(main())
sys.exit(1 if found else 0)
