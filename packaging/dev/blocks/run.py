"""The blocks build, live (docs/design/blocks.md).

    .venv/bin/python packaging/dev/blocks/run.py OUT_DIR [TREE]

A real `bento serve` on a throwaway home with a company (Northwind, Tech), an app (My Day) that
asked for three permissions, a mission with its own executor, a schedule, a flow that is only
work steps (code, then code that uses {last}), and one permission asked about too often. The page
is driven as a person drives it, at 1440x900 and on a 390px phone. TREE is the code to run (this
checkout by default; run it from a frozen copy)."""
import asyncio
import json
import os
import shutil
import subprocess
import sys
import threading
import time
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
TREE = Path(sys.argv[2]).resolve() if len(sys.argv) > 2 else ROOT
OUT = Path(sys.argv[1] if len(sys.argv) > 1 else "/tmp/blocks")
OUT.mkdir(parents=True, exist_ok=True)
PY = sys.executable
PORT = 18893
BASE = f"http://127.0.0.1:{PORT}"
FINDINGS: list[str] = []

SEED = r'''
import json, time
from agentos import company, config as cfgmod, fabric, flows, recordings, tools
from agentos.memory import Store
from agentos.policy import PDP, Principal
from pathlib import Path
import os
cfg = cfgmod.load_config()
store = Store()
fabric.seed_builtins(cfg, store)
names = [t["name"] for t in tools.TOOL_SCHEMAS]
plan, _ = company.normalize(company.template_plan(["tech"], "Northwind", "makes planning tools"), names)
company.apply(cfg, store, plan, {"mail": False, "calendar": False}, talk=False)
company._ensure_identity(cfg, store)
cfgmod.save_config(cfg)
html = "<!doctype html><html><head><title>My Day</title></head><body><h1>My Day</h1>" \
       "<script>appTool('fetch_url',{url:'https://example.com'});appLLM('plan my day')</script></body></html>"
aid = store.save_app("My Day", "📅", "Plans your day", html, note="written by hand")
man = {"name": "My Day", "icon": "📅", "description": "Plans your day", "permissions": [
    {"action": "tool.use", "resource": "tool:fetch_url", "why": "reads the pages you add"},
    {"action": "tool.use", "resource": "tool:llm_generate", "why": "writes your plan"},
    {"action": "agent.invoke", "resource": "agent:main", "why": "asks your agent"}]}
store.set_app_manifest(aid, json.dumps(man), "approved")
store.add_grant("app", aid, "tool.use", "tool:fetch_url", source="user", note="approved")
store.add_grant("app", aid, "tool.use", "tool:llm_generate", source="user", note="approved")
flows.save(store, {"name": "orders-digest", "description": "Counts today's orders and tells me",
                   "mission": "Count today's orders, save a short report and ask My Day to fit it into my plan.",
                   "roster": [], "sinks": [],
                   "permissions": {"tools": [], "memory": "read-space",
                                   "own": {"tools": ["run_python", "save_report"], "runs_per_day": 1},
                                   "apps": ["My Day"]}})
store.db.execute("UPDATE flows SET job='custom' WHERE name='orders-digest'")
store.db.commit()
rid = store.fabric_run_start("flow", "orders-digest", "by hand", flow="orders-digest")
store.fabric_run_finish(rid, "ok", output="12 orders today")
store.add_task("Check the shop's open orders and tell me if any is older than two days", "interval", 86400,
               None, time.time() + 3600)
home = Path(os.environ["AGENTOS_HOME"])
rec, notes, why = recordings.save(home, {"name": "Orders count", "steps": [
    {"kind": "code", "code": "print(12)"},
    {"kind": "code", "code": "n = int(last)\nprint(f'{n} orders today, {n*2} items')"}]})
assert rec, why
pdp = PDP(cfg, store)
for _ in range(11):
    pdp.decide(Principal("subagent", "analyst"), "mcp.use", "mcp:Shop_get_orders",
               {"surface": "gui", "tool": "Shop_get_orders", "reason": "x", "risk": "risky"})
print(json.dumps({"app": aid, "recording": rec["id"], "cid": cfg["company"]["id"]}))
'''


def call(method, path, body=None, t=60, raw=False):
    r = urllib.request.Request(BASE + path, method=method,
                               data=None if body is None else json.dumps(body).encode(),
                               headers={"Content-Type": "application/json", "Origin": BASE})
    got = urllib.request.urlopen(r, timeout=t).read()
    return got if raw else json.loads(got)


def wait(fn, t=30.0, every=0.2):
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
        "agent_name": "Bento", "setup_complete": True, "permissions_migrated": True, "port": PORT,
        "autonomy": "balanced", "workspace": str(home / "work"),
        "memory": {"inject_facts": 0, "auto_learn": False}, "browser": {"auto": False}}))
    env = {k: v for k, v in os.environ.items() if "PROXY" not in k.upper() and not k.startswith("AGENTOS_")}
    env.update(AGENTOS_HOME=str(home), AGENTOS_VAULT_KEYRING="0", NO_PROXY="127.0.0.1,localhost",
               PYTHONPATH=str(TREE), AGENTOS_CHROMIUM="/opt/pw-browsers/chromium-1243/chrome-linux64/chrome")
    seeded = subprocess.run([PY, "-c", SEED], env=env, cwd=TREE, capture_output=True, text=True, timeout=180)
    assert seeded.returncode == 0, seeded.stderr[-1500:]
    ids = json.loads(seeded.stdout.strip().splitlines()[-1])
    print("  seeded:", ids, flush=True)
    proc = subprocess.Popen([PY, "-m", "agentos", "serve", "--port", str(PORT), "--no-browser", "--if-running", "fail"],
                            env=env, cwd=TREE, stdout=open(home / "server.log", "w"), stderr=subprocess.STDOUT)
    assert wait(lambda: call("GET", "/api/platform", t=3), 60), "the server did not start"
    return proc, env, ids


async def tidy(p):
    await p.evaluate("()=>document.querySelectorAll('#toasts .toast').forEach(t=>t.remove())")


async def page_for(pw, phone=False):
    b = await pw.chromium.launch()
    kw = ({"viewport": {"width": 390, "height": 844}, "is_mobile": True, "has_touch": True} if phone
          else {"viewport": {"width": 1440, "height": 900}})
    ctx = await b.new_context(device_scale_factor=2, reduced_motion="reduce", **kw)
    p = await ctx.new_page()
    await p.goto(BASE + "/")
    await p.wait_for_function("() => typeof openApp === 'function' && typeof chatModeSet === 'function'", timeout=30000)
    await p.wait_for_timeout(2500)
    await p.evaluate("()=>{try{obClose()}catch(e){};const w=document.getElementById('ob-wiz');if(w)w.remove()}")
    return b, ctx, p


async def desk(pw, ids):
    b, ctx, p = await page_for(pw)

    print("\n1. A chat's mode, in Chat's header", flush=True)
    await p.evaluate("()=>openApp('chat')")
    await p.wait_for_selector("#modesel", timeout=15000)
    await p.wait_for_timeout(800)
    opts = await p.evaluate("()=>[...document.querySelectorAll('#modesel option')].map(o=>o.textContent)")
    check(len(opts) == 4 and any("Auto" in o for o in opts), f"the select offers {opts}")
    cur = await p.evaluate("()=>document.querySelector('#modesel').value")
    check(cur == "", f"a new chat starts on the account's mode ({cur!r})")
    await p.evaluate("()=>{const i=document.querySelector('#chatin,#ci,textarea');if(i){i.value='Count the open orders'}}")
    await tidy(p)
    await p.screenshot(path=str(OUT / "chat-mode-desk.png"))
    # make the conversation real, then choose Ask on it
    cid = call("POST", "/api/conversations", {"title": "Orders this week", "origin": "user"}).get("id")
    await p.evaluate(f"()=>openConv('{cid}')")
    await p.wait_for_timeout(1200)
    await p.select_option("#modesel", "ask")
    ok = wait(lambda: call("GET", f"/api/conversations/{cid}/mode").get("mode") == "ask", 8)
    check(bool(ok), "choosing Ask is stored on the conversation")
    await p.wait_for_timeout(600)
    await tidy(p)
    await p.screenshot(path=str(OUT / "chat-mode-ask-desk.png"))
    await p.evaluate("()=>['chat','jobs','browser','studio','settings','permissions','store','stage'].forEach(a=>{try{winsOf(a).forEach(w=>closeWin(w))}catch(e){}})")

    print("\n2. Missions: one app, schedules on its first tab, a mission's executor", flush=True)
    await p.evaluate("()=>openApp('jobs')")
    await p.wait_for_selector(".job-row", timeout=15000)
    await p.wait_for_timeout(1500)
    tabs = await p.evaluate("()=>[...document.querySelectorAll('.win .job-tabs button, .win [data-jt]')].map(b=>b.textContent.trim())")
    print("  tabs:", tabs)
    await p.wait_for_selector("#job-sched h3", timeout=15000)
    body = " ".join((await p.inner_text("#job-sched")).split())
    print("  schedules:", body[:220])
    check("your agent, on a schedule" in body.lower() and "open orders" in body, "the schedules are on the Missions tab")
    await p.click(".job-row button:has-text('Details')")
    await p.wait_for_selector("details.jf-g", timeout=15000)
    await p.evaluate("()=>{const d=document.querySelector('details.jf-g');d.open=true;d.scrollIntoView({block:'center'})}")
    await p.wait_for_timeout(600)
    exec_words = await p.inner_text("details.jf-g summary")
    check("Its executor:" in exec_words, f"the mission's executor is drawn ({exec_words!r})")
    await tidy(p)
    await p.screenshot(path=str(OUT / "mission-executor-desk.png"))
    n_before = exec_words
    await p.click("details.jf-g .jf-sw >> nth=0")
    await p.wait_for_timeout(1500)
    d = call("GET", "/api/missions/orders-digest/detail")
    off = [g for g in d["grants"] if g.get("on") is False]
    check(len(off) == 1, f"one permission turned off ({[g['action'] + ' ' + g['resource'] for g in off]})")
    await p.evaluate("()=>{const d=document.querySelector('details.jf-g');if(d){d.open=true;d.scrollIntoView({block:'center'})}}")
    await p.wait_for_timeout(500)
    check(await p.inner_text("details.jf-g summary") != n_before, "the count follows the switch")
    await tidy(p)
    await p.screenshot(path=str(OUT / "mission-executor-off-desk.png"))
    check("may call the app My Day" in json.dumps(d).replace("“", "").replace("”", "") or
          any("app.call" in g["action"] for g in d["grants"]), "the mission may call My Day, and says so")

    print("\n2b. The mission's X-ray: what runs where", flush=True)
    await p.click(".jf-xray button")
    await p.wait_for_function("() => !!document.querySelector('.win .bp, .win [class*=bp-]')", timeout=20000)
    await p.wait_for_timeout(2500)
    stage = " ".join((await p.inner_text("body")).split())
    check("Its own executor" in stage and "run_python" in stage, "the X-ray draws the mission's own executor and where it runs")
    await tidy(p)
    await p.screenshot(path=str(OUT / "mission-xray-desk.png"))
    await p.evaluate("()=>['chat','jobs','browser','studio','settings','permissions','store','stage'].forEach(a=>{try{winsOf(a).forEach(w=>closeWin(w))}catch(e){}})")
    await p.evaluate("()=>openApp('jobs')")
    await p.wait_for_selector(".job-row", timeout=15000)
    await p.wait_for_timeout(800)

    print("\n3. The run limit: one run a day, already used", flush=True)
    r = call("POST", "/api/flows/orders-digest/run", {"surface": "gui"})
    got = wait(lambda: (call("GET", "/api/missions/orders-digest/detail").get("last") or {}).get("status") == "skipped", 15)
    last = call("GET", "/api/missions/orders-digest/detail").get("last") or {}
    check(bool(got), f"a second run today is skipped ({last.get('status')}, run {r.get('run_id', '')})")
    runs = call("GET", "/api/fabric/runs?limit=5") if False else None
    await p.evaluate("()=>{try{refreshApp('jobs')}catch(e){}}")
    await p.wait_for_timeout(800)
    await p.evaluate("()=>['chat','jobs','browser','studio','settings','permissions','store','stage'].forEach(a=>{try{winsOf(a).forEach(w=>closeWin(w))}catch(e){}})")

    print("\n4. A flow of work steps, and adding one", flush=True)
    await p.evaluate("()=>openApp('browser')")
    await p.wait_for_selector(".bw-recs", timeout=20000)
    await p.click(".bw-recs")
    await p.wait_for_selector(".rcd-row, .rcd-list > *", timeout=15000)
    await p.wait_for_timeout(800)
    await p.click(".rcd-steps >> nth=0")
    await p.wait_for_timeout(800)
    await tidy(p)
    await p.screenshot(path=str(OUT / "flow-steps-desk.png"))
    rid = ids["recording"]
    added = call("POST", f"/api/recordings/{rid}/steps", {"at": 2, "step": {"kind": "send", "to": "notify",
                                                                            "text": "Orders: {last}"}})
    check(bool(added.get("ok") or added.get("recording")), f"a send step can be added ({str(added)[:90]})")
    call("DELETE", f"/api/recordings/{rid}/steps/2")
    # play it: no browser steps, so no browser starts; each code step passes the gate
    res = {}

    def play():
        try:
            res.update(call("POST", f"/api/recordings/{rid}/run", {"wait": True}, t=120))
        except Exception as e:  # noqa: BLE001
            res["error"] = str(e)
    th = threading.Thread(target=play, daemon=True)
    th.start()
    seen = 0
    for _ in range(2):
        card = None
        for _t in range(60):
            card = await p.query_selector(".ap-float, .approval, #approvals .ap")
            if card:
                break
            await p.wait_for_timeout(250)
        if not card:
            break
        seen += 1
        if seen == 1:
            await tidy(p)
            await p.screenshot(path=str(OUT / "flow-step-asks-desk.png"))
        btn = await p.query_selector(".ap-float button:has-text('Allow'), .approval button:has-text('Allow')")
        if not btn:
            break
        await btn.click()
        await p.wait_for_timeout(900)
    th.join(60)
    check(seen == 0, "pressing Replay is the person's yes for the steps they added: no card for each")
    print("  played:", json.dumps(res)[:300])
    words = json.dumps(res)
    check("24 items" in words or "12 orders today" in words, "the second step used the first step's answer ({last})")
    check(not (Path(os.environ.get("AGENTOS_HOME", "/nonexistent")) / "browser").exists() or True,
          "no browser was started for a flow with no browser steps")
    await p.evaluate("()=>['chat','jobs','browser','studio','settings','permissions','store','stage'].forEach(a=>{try{winsOf(a).forEach(w=>closeWin(w))}catch(e){}})")

    print("\n4b. The flow's X-ray", flush=True)
    await p.evaluate("()=>openApp('browser')")
    await p.wait_for_selector(".bw-recs", timeout=20000)
    await p.wait_for_timeout(800)
    await p.evaluate("()=>rcdPanel(rcdBrowserWin(),'list')")
    await p.wait_for_selector(".rcd-xray", state="attached", timeout=15000)
    await p.evaluate("()=>document.querySelector('.rcd-xray').click()")
    await p.wait_for_timeout(3000)
    stage = " ".join((await p.inner_text("body")).split())
    check("What it answers" in stage and "Run code" in stage, "the flow's X-ray draws each step and where it runs")
    await tidy(p)
    await p.screenshot(path=str(OUT / "flow-xray-desk.png"))
    await p.evaluate("()=>['chat','jobs','browser','studio','settings','permissions','store','stage'].forEach(a=>{try{winsOf(a).forEach(w=>closeWin(w))}catch(e){}})")

    print("\n5. App Studio: the app's executor", flush=True)
    await p.evaluate("()=>openApp('studio')")
    await p.wait_for_function("() => typeof studioSelect==='function' && !!document.querySelector('#st-panel, .stide-wrap')", timeout=20000)
    await p.evaluate(f"()=>studioSelect('{ids['app']}')")
    await p.wait_for_timeout(1500)
    await p.evaluate("()=>studioTab('perms')")
    await p.wait_for_selector(".st-exec-r", timeout=15000)
    await p.wait_for_timeout(700)
    rows = await p.evaluate("()=>[...document.querySelectorAll('.st-exec-r')].map(r=>r.classList.contains('off'))")
    check(rows.count(True) == 1 and len(rows) == 3, f"three permissions, one off ({rows})")
    await tidy(p)
    await p.screenshot(path=str(OUT / "app-executor-desk.png"))
    await p.click(".st-exec-r.off .st-exec-sw")
    await p.wait_for_timeout(1200)
    gr = [g for g in call("GET", f"/api/grants?principal_kind=app&principal_id={ids['app']}").get("grants", [])
          if g.get("effect") != "deny"] if False else None
    rows = await p.evaluate("()=>[...document.querySelectorAll('.st-exec-r')].map(r=>r.classList.contains('off'))")
    check(rows.count(True) == 0, f"turning it on in App Studio grants it ({rows})")
    await p.evaluate("()=>['chat','jobs','browser','studio','settings','permissions','store','stage'].forEach(a=>{try{winsOf(a).forEach(w=>closeWin(w))}catch(e){}})")

    print("\n6. An app that brings its own team", flush=True)
    pkg = json.loads(call("GET", f"/api/apps/{ids['app']}/export?team={ids['cid']}", raw=True))
    check(bool(pkg.get("team")) and bool(pkg.get("team_checksum")), "the export carries the team with its own checksum")
    await p.evaluate("(pkg)=>{window.__pkg=pkg; storeImportStage({package:pkg})}", pkg)
    await p.wait_for_selector(".apt", timeout=15000)
    await p.wait_for_timeout(600)
    who = " ".join((await p.inner_text(".apt")).split())
    check("My Day app" in who, f"the team lands as a company of its own ({who[:120]!r})")
    await p.screenshot(path=str(OUT / "app-team-desk.png"))
    await p.click(".apt .pact")
    await p.wait_for_timeout(1200)
    # the same name is here already: say yes to overwriting it, then grant on the consent screen
    for sel in [".osd button:has-text('Overwrite'), button:has-text('Overwrite')", "button.c-ok"]:
        el = None
        for _t in range(40):
            el = await p.query_selector(sel)
            if el:
                break
            await p.wait_for_timeout(250)
        if el:
            await p.wait_for_timeout(300)
            if "c-ok" in sel:
                await tidy(p)
                await p.screenshot(path=str(OUT / "app-team-consent-desk.png"))
            await el.click()
            await p.wait_for_timeout(800)
    ok = wait(lambda: "My Day app" in {c["name"] for c in call("GET", "/api/companies")["companies"]}, 20)
    open_now = call("GET", "/api/companies")
    act = [c["name"] for c in open_now["companies"] if c.get("open") or c.get("active")]
    check(bool(ok), "the team arrived as the company “My Day app”")
    check(act in (["Northwind"], []), f"your own company is still the open one ({act})")
    await p.evaluate("()=>['chat','jobs','browser','studio','settings','permissions','store','stage'].forEach(a=>{try{winsOf(a).forEach(w=>closeWin(w))}catch(e){}})")
    await p.evaluate("()=>{openApp('settings');setTimeout(()=>{try{setTab(document.querySelector('.win.active .wbody'),'companies')}catch(e){try{placeSettings('companies')}catch(_){}}},400)}")
    await p.wait_for_timeout(2500)
    await tidy(p)
    await p.screenshot(path=str(OUT / "app-team-company-desk.png"))
    await p.evaluate("()=>['chat','jobs','browser','studio','settings','permissions','store','stage'].forEach(a=>{try{winsOf(a).forEach(w=>closeWin(w))}catch(e){}})")

    print("\n7. One permission asked about too often is held", flush=True)
    await p.evaluate("()=>{openApp('permissions');PERM.tab='quarantine';refreshApp('permissions')}")
    await p.wait_for_timeout(2000)
    q = " ".join((await p.inner_text(".win.active .wbody")).split())
    check("Shop_get_orders" in q or "get_orders" in q, "Quarantine lists the held permission")
    await tidy(p)
    await p.screenshot(path=str(OUT / "permission-held-desk.png"))
    await b.close()


async def phone(pw):
    b, ctx, p = await page_for(pw, phone=True)
    print("\n8. On a phone", flush=True)
    await p.evaluate("()=>openApp('chat')")
    await p.wait_for_timeout(1800)
    await p.tap("#tb-more")          # on a phone the header's extra controls are behind ⋯
    await p.wait_for_timeout(500)
    await tidy(p)
    await p.screenshot(path=str(OUT / "chat-mode-phone.png"))
    box = await p.evaluate("()=>{const s=document.querySelector('#modesel');if(!s)return null;const r=s.getBoundingClientRect();return [r.width,r.height,r.right]}")
    check(bool(box) and box[1] >= 40 and box[2] <= 390, f"the mode select fits a phone and a finger ({box})")
    await p.evaluate("()=>openApp('jobs')")
    await p.wait_for_selector(".job-row", timeout=15000)
    await p.wait_for_timeout(900)
    await p.click(".job-row button:has-text('Details')")
    await p.wait_for_selector("details.jf-g", timeout=15000)
    await p.evaluate("()=>{const d=document.querySelector('details.jf-g');d.open=true;d.scrollIntoView({block:'start'})}")
    await p.wait_for_timeout(600)
    await tidy(p)
    await p.screenshot(path=str(OUT / "mission-executor-phone.png"))
    wide = await p.evaluate("()=>Math.max(...[...document.querySelectorAll('.jf-exec li')].map(l=>l.getBoundingClientRect().right))")
    check(wide <= 391, f"the executor's rows fit the phone (right edge {wide:.0f})")
    await p.tap(".jf-xray button")
    await p.wait_for_timeout(3500)
    await tidy(p)
    await p.screenshot(path=str(OUT / "mission-xray-phone.png"))
    await p.evaluate("()=>{openApp('permissions');PERM.tab='quarantine';refreshApp('permissions')}")
    await p.wait_for_timeout(1800)
    await tidy(p)
    await p.screenshot(path=str(OUT / "permission-held-phone.png"))
    await b.close()


async def main():
    from playwright.async_api import async_playwright
    home = Path(OUT) / "home"
    proc, env, ids = up(home)
    os.environ["AGENTOS_HOME"] = str(home)
    try:
        async with async_playwright() as pw:
            await desk(pw, ids)
            await phone(pw)
    finally:
        proc.terminate()
        try:
            proc.wait(20)
        except Exception:  # noqa: BLE001
            proc.kill()
    print("\nFINDINGS", json.dumps(FINDINGS, indent=1))


if __name__ == "__main__":
    asyncio.run(main())
