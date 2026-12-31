"""Go all in, and an incognito chat, on a real server.

    python packaging/dev/goal-allin/run.py OUT_DIR [TREE]      (about a minute)

One goal is seeded the way it was reported: today's limit reached, a permission on hold, a question open, and a script that would ask. No AI
is needed. The run opens its page, goes all in from it, reads back that all four are gone and that what leaves the computer still waits, sees
what it went on without, and turns it off again. Then it opens Chat, presses Incognito and reads back what the server made of it."""
import asyncio
import json
import os
import shutil
import subprocess
import sys
import time
import urllib.request
from pathlib import Path

HERE = Path(__file__).resolve().parent
OUT = Path(sys.argv[1]).resolve()
TREE = Path(sys.argv[2]).resolve() if len(sys.argv) > 2 else HERE.parents[2]
PORT, PY, BAD = int(os.environ.get("KIT_PORT") or 8893), sys.executable, []
SEED = '''
import datetime as dt, json, time
from agentos import config as c, pursuit as pm, policy
from agentos.memory import Store
cfg, store = c.load_config(), Store()
now = time.time(); day = lambda n: (dt.date.today() + dt.timedelta(days=n)).isoformat()
for n in ("ivy", "omar"):
    store.save_subagent({"name": n, "soul": "Fills classes and keeps the numbers.", "tools": ["recall", "run_python"], "builtin": 0, "model": ""})
p = pm.create(cfg, store, {"title": "Fill the Thursday pottery class", "target": "All 40 places taken", "unit": "places", "from_n": 12, "to_n": 40, "due": day(62), "company": "none", "people": ["ivy", "omar"], "free": False}, now)
pm._set(store, p["id"], prepared_at=now, cleared_at=now, brief_at=now, next_look=now + 9e4, look_why="Tomorrow", now_n=19)
for _ in range(p["limits"]["looks_day"]):
    pm.note(store, p["id"], "look", "It read what came back.", now - 600)
pm.ask_more(store, pm.get(store, p["id"]), now, looks=True)
pm.add_ask(store, p["id"], "question", "Which evening suits the open class?", "It sets the date on the card.", args=json.dumps({"choices": ["Saturday", "Tuesday"]}), now=now)
pdp = policy.PDP(cfg, store)
for _ in range(11):
    pdp.decide(policy.Principal("subagent", "omar"), "tool.use", "tool:run_python", {"tool": "run_python", "args": {"code": "import shutil; shutil.rmtree('old')"}, "risk": "risky", "flow": p["flow"]})
print(json.dumps({"pid": p["id"], "flow": p["flow"], "goal": pm.get(store, p["id"])["goal_id"]}))
'''
#: a step of its own agents that would need a yes, taken as the run would take it, and one that would send a message
STEP = '''
import json, sys, time
from agentos import pursuit as pm, pursuitallin as al
from agentos.memory import Store
s = Store(); p = pm.get(s, sys.argv[1])
rid = s.fabric_run_start("flow", p["flow"], "x", flow=p["flow"])
down = al.turned_down(s, rid, "run_command", {"command": "rm -r old-lists"}, "it deletes files")
said = pm.held(s, p["flow"], "telegram_send", {"text": "Places left on Thursday", "chat_id": "55"}, "risky", ("subagent", "ivy"), rid)
print(json.dumps({"down": down, "said": said[:80]}))
'''


def check(ok, what):
    print(("  ok   " if ok else "  BAD  ") + what, flush=True)
    if not ok:
        BAD.append(what)


def call(method, path, body=None, t=60):
    r = urllib.request.Request(f"http://127.0.0.1:{PORT}{path}", method=method, data=json.dumps(body).encode() if body is not None else None, headers={"Content-Type": "application/json"})
    with urllib.request.build_opener(urllib.request.ProxyHandler({})).open(r, timeout=t) as f:
        return json.loads(f.read() or b"{}")


SMALL = "(root)=>[...document.querySelectorAll(root)].flatMap(r=>[...r.querySelectorAll('button,select,.k-check')]).filter(e=>e.offsetParent&&e.getBoundingClientRect().height<43.5).map(e=>e.textContent.slice(0,30)+' '+Math.round(e.getBoundingClientRect().height))"


async def use(ids, step):
    from playwright.async_api import async_playwright
    full = lambda: call("GET", f"/api/goals/{ids['goal']}")["mission"]                                            # noqa: E731
    async with async_playwright() as pw:
        br = await pw.chromium.launch()

        async def page(w, h):
            ctx = await br.new_context(viewport={"width": w, "height": h}, device_scale_factor=2, reduced_motion="reduce", **({"has_touch": True, "is_mobile": True} if w < 500 else {}))
            pg = await ctx.new_page()
            pg.errs = []
            pg.on("pageerror", lambda e: pg.errs.append(str(e)))
            await pg.goto(f"http://127.0.0.1:{PORT}/", wait_until="domcontentloaded")
            await pg.wait_for_timeout(3000)
            return pg

        async def goal(pg):
            await pg.evaluate(f"()=>{{const w=openApp('goals');if(innerWidth>900&&typeof winRoom==='function'&&w)winRoom(w,1300);goalOpen('{ids['goal']}')}}")
            await pg.locator("[data-pulse]").first.wait_for(timeout=20000)
            await pg.wait_for_timeout(1500)
        d, m = await page(1440, 900), await page(390, 844)
        await goal(d)
        before = full()
        check({"more", "question"} <= {a["kind"] for a in before["waiting"]} and before["holds"], f"it is held up: {[a['title'] for a in before['waiting']]}, on hold: {[h['words'] for h in before['holds']]}")
        await d.screenshot(path=str(OUT / "1-held-up-desk.png"))
        await d.locator("[data-limit=open]").first.click()
        await d.locator("[data-allincard=off]").first.wait_for(timeout=8000)
        await d.wait_for_timeout(500)
        t = await d.locator(".k-sheet").first.inner_text()
        check("Go all in" in t and "On hold" in t and "Let it go" in t, "Limits has all of it: all in, what is on hold, the day's AI")
        await d.screenshot(path=str(OUT / "2-limits-desk.png"))
        await d.locator("[data-allin=on]").first.click()
        for _ in range(40):
            if full()["allin"]["on"]:
                break
            await d.wait_for_timeout(250)
        await d.wait_for_timeout(1800)
        a = full()
        check(a["allin"]["on"] and a["limits"]["tokens_day"] == a["limits"]["looks_day"] == 0 and not a["holds"] and not a["waiting"],
              f"one press: no daily limit, nothing on hold and nothing waiting ({[x['kind'] for x in a['waiting']]})")
        got = step()
        check(got["down"] and got["said"], f"a step that needs a yes is turned down with nobody asked, and a message is still kept for the person: {got['said']}")
        a = full()
        check([x["words"] for x in a["allin"]["without"]] and any(x["kind"] == "action" for x in a["waiting"]), f"the page lists what it went on without: {[x['words'] for x in a['allin']['without']]}")
        cards = await d.locator(".ap-float,.approval").count()
        check(cards == 0, f"no approval card anywhere ({cards})")
        await goal(d)
        await d.screenshot(path=str(OUT / "3-all-in-desk.png"))
        await goal(m)
        await m.screenshot(path=str(OUT / "3-all-in-phone.png"))
        await m.locator("[data-allin=open]").first.scroll_into_view_if_needed()
        await m.locator("[data-allin=open]").first.click()
        await m.locator("[data-allincard=on]").first.wait_for(timeout=8000)
        await m.wait_for_timeout(500)
        await m.screenshot(path=str(OUT / "4-all-in-sheet-phone.png"))
        small = await m.evaluate(SMALL, ".k-sheet")
        check(not small, f"every control in it is big enough for a finger {small}")
        await m.locator("[data-allin=off]").first.click()
        for _ in range(40):
            if not full()["allin"]["on"]:
                break
            await m.wait_for_timeout(250)
        a = full()
        check(not a["allin"]["on"] and a["limits"] == before["limits"], "turned off on the phone: its limits are what they were")

        # ---- an incognito chat
        for pg, tag in ((d, "desk"), (m, "phone")):
            await pg.evaluate("()=>{openApp('chat');newChat()}")
            await pg.wait_for_timeout(1200)
            if tag == "phone":
                await pg.locator("#tb-more").click()
                await pg.wait_for_timeout(400)
                h = await pg.evaluate("()=>document.getElementById('incogbtn').getBoundingClientRect().height")
                check(h >= 43.5, f"phone: Incognito is under ⋯ and {h:.0f}px high")
                await pg.screenshot(path=str(OUT / "5-incognito-menu-phone.png"))
            await pg.locator("#incogbtn").click()
            await pg.wait_for_timeout(500)
            if tag == "phone":
                await pg.keyboard.press("Escape")
                await pg.mouse.click(200, 420)
                await pg.wait_for_timeout(300)
            await pg.screenshot(path=str(OUT / f"6-incognito-{tag}.png"))
            on = await pg.evaluate("()=>({w:document.querySelector('.chatwrap').classList.contains('incog'),t:document.querySelector('#welcome p').textContent,p:document.getElementById('incogbtn').getAttribute('aria-pressed')})")
            check(on["w"] and on["p"] == "true" and "nothing about you" in on["t"], f"{tag}: the empty chat says it: {on['t']}")
        await d.locator("#input").fill("Should I open a second studio?")
        await d.locator("#send").click()
        cid = None
        for _ in range(40):
            await d.wait_for_timeout(250)
            cid = next((c["id"] for c in call("GET", "/api/conversations?limit=50")["conversations"] if c.get("incognito")), None)
            if cid:
                break
        check(bool(cid) and call("GET", f"/api/conversations/{cid}")["incognito"], "the chat it made is incognito on the server")
        await d.wait_for_timeout(1500)
        await d.screenshot(path=str(OUT / "7-incognito-chat-desk.png"))
        check(await d.locator(".conv .incogt").count() >= 1, "and the list of chats says which one it is")
        for _ in range(40):
            if call("GET", f"/api/conversations/{cid}")["messages"]:
                break
            await d.wait_for_timeout(250)
        try:
            call("PUT", f"/api/conversations/{cid}/incognito", {"on": False})
            check(False, "a chat that has begun can't be switched")
        except urllib.error.HTTPError as e:
            check(e.code == 409, "a chat that has begun can't be switched: " + json.loads(e.read())["error"])
        for pg, tag in ((d, "desk"), (m, "phone")):
            check(not pg.errs, f"{tag}: no errors on the page {pg.errs[:2]}")
        await br.close()


def main():
    home = OUT / "home"
    shutil.rmtree(home, ignore_errors=True)
    (home / "work").mkdir(parents=True)
    (home / "config.json").write_text(json.dumps({
        "port": PORT, "setup_complete": True, "permissions_migrated": True, "agent_name": "Bento", "workspace": str(home / "work"), "netwatch": {"mode": "off"}, "browser": {"auto": False},
        "pool": {"on": False}, "memory": {"auto_learn": False}, "next": {"think": False}, "selfcheck": {"on": False}, "brief": {"on": False}, "default_model": "custom/none",
        "providers": {"custom": {"enabled": True, "base_url": "http://127.0.0.1:9/v1", "api_key": "", "models": ["none"]}}}))
    env = {k: v for k, v in os.environ.items() if "PROXY" not in k.upper() and not k.startswith("AGENTOS_")}
    env.update(AGENTOS_HOME=str(home), HOME=str(home), AGENTOS_VAULT_KEYRING="0", AGENTOS_NO_ACCOUNT_STEP="1", NO_PROXY="127.0.0.1,localhost", PYTHONPATH=str(TREE) + os.pathsep + os.environ.get("PYTHONPATH", ""))
    py = lambda code, *a: subprocess.run([PY, "-c", code, *a], cwd=TREE, env=env, capture_output=True, text=True)       # noqa: E731
    got = py(SEED)
    if got.returncode:
        raise SystemExit(got.stderr[-2500:])
    ids = json.loads(got.stdout.strip().splitlines()[-1])
    srv = subprocess.Popen([PY, "-m", "agentos", "serve", "--port", str(PORT), "--no-browser", "--if-running", "fail"], env=env, cwd=TREE, stdout=open(OUT / "server.log", "w"), stderr=subprocess.STDOUT)
    try:
        for _ in range(200):
            try:
                call("GET", "/api/platform", t=3)
                break
            except Exception:                                             # noqa: BLE001
                time.sleep(.25)
        asyncio.run(use(ids, lambda: json.loads(py(STEP, ids["pid"]).stdout.strip().splitlines()[-1])))
        out = subprocess.run([PY, "-m", "agentos", "goals", "all-in", "Fill the Thursday", "--yes"], cwd=TREE, env=env, capture_output=True, text=True)
        check("All in." in out.stdout, "the terminal has it: " + " ".join(out.stdout.split())[-90:] + out.stderr[-200:])
    finally:
        srv.terminate()
        srv.wait(30)
    print("\n" + ("ALL GOOD" if not BAD else f"{len(BAD)} BAD: " + "; ".join(BAD)))


if __name__ == "__main__":
    OUT.mkdir(parents=True, exist_ok=True)
    main()
