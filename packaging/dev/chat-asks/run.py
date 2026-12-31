"""A chat about a goal: it becomes that goal's, it ends with what waits as buttons, and the buttons work.

    python packaging/dev/chat-asks/run.py OUT_DIR [TREE] [--phone]      (about a minute)

Reported with a trace: somebody asked an ordinary chat how a goal was doing, then where the holdup was, and was sent to a settings
page with two request numbers. This has the same shape with made-up things: a goal whose code is on hold after ten asks nobody
answered, and a limit question beside it. A real server on a throwaway home; only the AI is scripted (brain.py)."""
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
PORT, PY = int(os.environ.get("KIT_PORT") or 20600) + (10 if SIZE == "phone" else 0), os.environ.get("BENTO_PY", sys.executable)
BASE, found = f"http://127.0.0.1:{PORT}", []
SEED = r'''
import json
from agentos import config, goals, pursuit as pm, pursuitfree, tools
from agentos.memory import Store
from agentos.policy import PDP, Principal
st, cfg = Store(), config.load_config()
for n, soul in (("ivy", "Counts names and works out numbers."), ("sam", "Writes the messages.")):
    st.save_subagent({"name": n, "soul": soul, "tools": ["web_search", "run_python"], "builtin": 0, "model": ""})
p = pm.create(cfg, st, {"title": "Fill the pottery classes", "target": "40 students on the class list", "unit": "students", "from_n": 12, "to_n": 40, "due": "2027-02-28", "people": ["ivy", "sam"]})
pid = p["id"]
pm._set(st, pid, prepared_at=1, cleared_at=1, brief_at=1, state="active", next_look=4102444800, approach="Let people try a class first.")
goals.set_progress(st, p["goal_id"], 14)
goals.create(cfg, st, "Open a second studio", target="keys in hand", due="2027-06-30")
pursuitfree.off(st, p["flow"])
pdp = PDP(cfg, st)
for who in ("ivy", "sam"):
    for _ in range(10):
        pdp.decide(Principal("subagent", who), "tool.use", "tool:run_python", {"tool": "run_python", "args": {"code": "print(1)"}, "risk": "risky", "base_risk": "risky", "flow": p["flow"], "taint": [{"tool": "fetch_url", "source": "https://news.example"}]})
pm.add_ask(st, pid, "more", "Carry on now, or wait until tomorrow?", "It has used what you gave it for today: 6 looks. A yes gives it the same again, once.")
st.db.commit(); config.save_config(cfg)
print(json.dumps({"goal": p["goal_id"], "flow": p["flow"], "held": len(st.quarantine_list())}))
'''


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
                                                  "default_model": "custom/fake-1", "pricing_skip": ["custom/fake-1"], "browser": {"auto": False},
                                                  "providers": {"custom": {"enabled": True, "base_url": f"http://127.0.0.1:{PORT + 1}/v1", "api_key": "", "models": ["fake-1"]}}}))
    r = subprocess.run([PY, "-c", SEED], cwd=TREE, env=env, capture_output=True, text=True)
    if r.returncode:
        raise SystemExit(r.stderr[-2500:])
    ids = json.loads(r.stdout.strip().splitlines()[-1])
    check(ids["held"] == 2, "two agents' code is on hold before anything starts")
    procs = [subprocess.Popen([PY, str(Path(__file__).with_name("brain.py")), str(PORT + 1), str(heard)], env=env),
             subprocess.Popen([PY, "-m", "agentos", "serve", "--port", str(PORT), "--no-browser"], cwd=TREE, env=env, stdout=(OUT / f"server-{SIZE}.log").open("w"), stderr=subprocess.STDOUT)]
    try:
        for _ in range(160):
            try:
                call("GET", "/api/goals")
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
                await p.screenshot(path=str(OUT / f"ca-{name}-{SIZE}.png"))

            async def say(text):
                n = await p.locator("#feed .msg.assistant").count()
                await p.fill("#input", text)
                await p.locator("#input").press("Enter")
                await p.wait_for_function(f"()=>document.querySelectorAll('#feed .msg.assistant').length>{n}&&!running", timeout=20000)
                await p.wait_for_timeout(700)
            await p.evaluate("()=>newChat()")
            await say("how is the pottery classes goal going?")
            card = p.locator(f"#feed [data-chat-goal='{ids['goal']}']")
            await card.wait_for()
            said = await card.inner_text()
            check("Let this goal run code?" in said and "Carry on now, or wait until tomorrow?" in said, "the answer ends with both things that wait")
            check(await card.get_by_role("button", name="Yes, let it").count() == 1 and await card.get_by_role("button", name="Carry on now").count() == 1, "each with its button")
            ban = await p.locator("#feed [data-goal-banner]").inner_text()
            check("This chat is about your goal" in ban and "2 things wait for you" in ban, f"the chat says which goal it is about: {ban!r}")
            await shot("asked")
            await say("where is the holdup in this case?")
            told = [json.loads(x) for x in heard.read_text().splitlines()]
            check(told[-1]["plan"] and told[-1]["waits"], "whoever answers has the goal's plan and knows what waits, with nothing named")
            check(await p.locator(f"#feed [data-chat-goal='{ids['goal']}']").count() == 1, "one card about a goal, under the newest answer")
            await card.scroll_into_view_if_needed()
            await shot("holdup")
            small = await card.evaluate("e=>[...e.querySelectorAll('button')].filter(b=>{const r=b.getBoundingClientRect();return r.height<43.5||b.scrollWidth>b.clientWidth+1}).map(b=>b.textContent)")
            check(SIZE != "phone" or not small, f"every button is a fingertip tall: {small}")
            await card.get_by_role("button", name="Yes, let it").click()
            await p.wait_for_function(f"()=>!/run code/.test((document.querySelector(\"#feed [data-chat-goal='{ids['goal']}']\")||{{}}).innerText||'run code')")
            check(not call("GET", "/api/quarantine")["held"], "the yes let both go")
            check(call("GET", f"/api/goals/{ids['goal']}")["mission"]["free"]["on"], "and this goal may run its code from now on")
            await card.get_by_role("button", name="Carry on now").click()
            await p.wait_for_function(f"()=>!/Carry on now/.test((document.querySelector(\"#feed [data-chat-goal='{ids['goal']}']\")||{{}}).innerText||'Carry on now')")
            await p.wait_for_timeout(800)
            await shot("answered")
            check("wait" not in (await p.locator("#feed [data-goal-banner]").inner_text()).split("Whoever")[0], "and nothing says it waits any more")
            cid = await p.evaluate("()=>currentConv")
            await p.evaluate("c=>openConv(c)", cid)
            await card.wait_for()
            check(await card.locator("[data-ask]").count() == 0, "a reopened chat asks nothing that was answered")
            # ---- the X-ray stands beside the chat, or in the Stage on a phone ----
            await p.locator("#feed .xray-btn").last.scroll_into_view_if_needed()
            await p.locator("#feed .xray-btn").last.click()
            if SIZE == "phone":
                await p.wait_for_function("()=>WM.wins.get('stage')")
                await p.wait_for_timeout(1500)
                check(await p.locator(".cprev").count() == 0, "on a phone the X-ray opens in the Stage")
                await shot("xray")
                await p.evaluate("()=>{closeWin(WM.wins.get('stage'));openApp('chat')}")
            else:
                await p.locator(".cprev.stage .bp-art").first.wait_for()
                check(await p.evaluate("()=>!WM.wins.get('stage')") and await p.locator("#feed .msg.assistant").count() > 1, "the X-ray stands beside the answer, with no other window over it")
                await shot("xray")
                await p.locator(".cprev.stage").get_by_role("button", name="Open in the Stage").click()
                await p.wait_for_function("()=>WM.wins.get('stage')&&!document.querySelector('.cprev')&&WM.wins.get('stage').el.querySelector('.bp-art')")
                check(True, "and opens in its own window with one press, showing the same")
                await p.wait_for_timeout(700)
                await shot("xray-own")
                await p.evaluate("()=>focusWin(WM.wins.get('chat'))")
                await p.locator("#feed .xray-btn").last.click()
                await p.locator(".cprev.stage .bp-art").first.wait_for()
                check("beside your chat" in await p.evaluate("()=>WM.wins.get('stage').el.innerText"), "one Stage: its window says where it went")
                await p.locator(".cprev.stage").get_by_role("button", name="Close").click()
                check(await p.locator(".chatwrap.previewing").count() == 0, "and it closes")
            await p.wait_for_timeout(400)
            # ---- a wish that is already a goal ----
            await p.evaluate("()=>newChat()")
            await say("I want to get 40 students into my pottery classes by the end of February")
            tw = p.locator("#feed [data-twin]")
            await tw.wait_for()
            check("You already have this goal" in await tw.inner_text() and json.loads(heard.read_text().splitlines()[-1])["twin"], "it says there is one already, and so does whoever answers")
            await shot("twin")
            await tw.get_by_role("button", name="Carry on with this one").click()
            await p.wait_for_function("()=>document.querySelectorAll('#feed .msg.assistant').length>1&&!running")
            await p.wait_for_timeout(900)
            check("This chat is about your goal" in await p.locator("#feed [data-goal-banner]").inner_text() and len(call("GET", "/api/goals")["goals"]) == 2, "carrying on makes this chat that goal's, and no second goal")
            await shot("carried")
            await p.locator("#feed [data-goal-banner] .cm-g-off" if SIZE == "phone" else ".cright [data-side=off]").click()
            await p.wait_for_function("()=>!document.querySelector('#feed [data-goal-banner]')")
            check(True, "and the person can take the chat off it")
            check(not errs, f"no errors on the page: {errs[:3]}")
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
