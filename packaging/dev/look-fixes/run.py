"""Four things the owner reported on screen, photographed on a real server.

    .venv/bin/python packaging/dev/look-fixes/run.py OUT_DIR [TREE]

1. The World over a dark room (The Night Kitchen at night): the greeting, the suggestions,
   the Brief line and the bar read, the lead's question keeps off the bar, names don't overlap.
2. Listening is a panel in the corner, and the full screen is one tap.
3. A toast said while the company people dialog is open is above its backdrop.
4. A step card opens on a tap: what it was asked to do, and a waiting one brings up its card.
A throwaway home, Porcelain (the default theme), twelve specialists so a row of names forms.
TREE is the code to run (this checkout by default; run it from a frozen copy)."""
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
OUT = Path(sys.argv[1] if len(sys.argv) > 1 else "/tmp/look-fixes")
OUT.mkdir(parents=True, exist_ok=True)
PY = sys.executable
PORT = 18911
BASE = f"http://127.0.0.1:{PORT}"
FINDINGS: list[str] = []

# The World stands everybody up to WORLD_CROWD (9): the lead and eight in a row, the owner's
# screenshot, where two names lay on top of each other.
SEED_ROW = r'''
from agentos.memory import Store
store = Store()
for n in ["validator", "ethics-harm-auditor", "human-welfare-advocate", "options-vol-analyst",
          "geopolitics-analyst", "writer", "market-risk-analyst", "stock-signal-analyst"]:
    store.save_subagent({"name": n, "description": n.replace("-", " "), "soul": "You help.",
                         "tools": ["recall"]})
print("ok")
'''

SEED = r'''
from agentos import company, config as cfgmod, fabric, tools
from agentos.memory import Store
cfg = cfgmod.load_config(); store = Store()
fabric.seed_builtins(cfg, store)
for n in ["validator", "ethics-harm-auditor", "human-welfare-advocate", "options-vol-analyst",
          "geopolitics-analyst", "writer", "market-risk-analyst", "stock-signal-analyst"]:
    store.save_subagent({"name": n, "description": n.replace("-", " "), "soul": "You help.",
                         "tools": ["recall"]})
names = [t["name"] for t in tools.TOOL_SCHEMAS]
raw = company.from_words("a trading desk", ["research", "sales"])
raw["company"].update(name="Quant Trading", about="a trading desk")
plan, _ = company.normalize(raw, names)
company.apply(cfg, store, plan, {"mail": False, "calendar": False}, talk=False)
cfgmod.save_config(cfg)
# a mission with one run recorded, for its Details panel
from agentos import jobs
name = jobs.install(cfg, store, "page-watch", {"url": "https://example.com/pricing", "deliver": "report"})["flow"]["name"]
rid = store.fabric_run_start("flow", name, "go", flow=name)
store.fabric_event(rid, "node_add", {"node_id": "d1", "agent": "watcher", "task": "Fetch the pricing page and compare it with last time"})
child = store.fabric_run_start("delegate", "watcher", "Fetch the pricing page", parent_run=rid, flow=name)
store.fabric_event(child, "step", {"tool": "fetch_url", "status": "start", "detail": "example.com/pricing"})
store.fabric_event(child, "step", {"tool": "recall", "status": "start", "detail": "pricing last time"})
store.fabric_event(child, "step", {"tool": "remember", "status": "start", "detail": "pricing today"})
store.fabric_event(rid, "artifact", {"agent": "watcher", "status": "ok", "bytes": 412,
    "preview": "The Team plan went from $12 to $15 a seat. Nothing else changed."})
store.fabric_event(rid, "approval", {"state": "asked", "tool": "save_report", "reason": "writes the report"})
store.fabric_event(rid, "approval", {"state": "allowed", "tool": "save_report"})
store.fabric_event(rid, "flow_end", {"status": "ok", "preview": "Team plan up from $12 to $15 a seat", "delivered": ["report"]})
store.fabric_run_finish(rid, "ok", output="Team plan up from $12 to $15 a seat")
# approvals to review: three remembered yeses (an hour, a chat, for good) and questions asked
from agentos import policy
import os, sys, time
policy.write_remembered(store, {"principal_kind": "user", "principal_id": "", "action": "tool.use",
    "resource": "tool:mcp_Market_get_quote*", "conversation_id": "c-look"}, "chat", via="Telegram")
policy.write_remembered(store, {"principal_kind": "subagent", "principal_id": "watcher", "action": "net.fetch",
    "resource": "net:https://example.com/*"}, "hour")
policy.write_remembered(store, {"principal_kind": "user", "principal_id": "", "action": "tool.use",
    "resource": "tool:save_report*"}, "always")
for res, out, why in (("tool:mcp_Market_place_order", "denied", "Places an order for 10 RELIANCE"),
                      ("tool:mcp_Market_get_quote", "ok", "Reads the last price of RELIANCE"),
                      ("tool:run_command", "ok", "Runs: python3 backtest.py --days 90")):
    aid = store.audit_add("user", "", "gui", "tool.use", res, "ask", "default", reason=why)
    store.audit_finish(aid, outcome=out)
# a stand-in MCP server with one read-only tool and one that acts
cfg["mcp_servers"] = {"Market": {"transport": "stdio", "command": sys.executable,
    "args": os.path.join(os.environ["LOOK_TREE"], "packaging/dev/look-fixes/market_mcp.py"), "enabled": True}}
cfgmod.save_config(cfg)
print("ok")
'''


def call(method, path, body=None, t=60):
    r = urllib.request.Request(BASE + path, method=method,
                               data=None if body is None else json.dumps(body).encode(),
                               headers={"Content-Type": "application/json", "Origin": BASE})
    return json.loads(urllib.request.urlopen(r, timeout=t).read())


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


def up(home, seed=None):
    shutil.rmtree(home, ignore_errors=True)
    (home / "work").mkdir(parents=True)
    (home / "config.json").write_text(json.dumps({
        "agent_name": "Bento", "setup_complete": True, "permissions_migrated": True, "port": PORT,
        "workspace": str(home / "work"), "memory": {"inject_facts": 0, "auto_learn": False},
        "browser": {"auto": False}}))
    env = {k: v for k, v in os.environ.items() if "PROXY" not in k.upper() and not k.startswith("AGENTOS_")}
    env.update(AGENTOS_HOME=str(home), AGENTOS_VAULT_KEYRING="0", NO_PROXY="127.0.0.1,localhost",
               PYTHONPATH=str(TREE), LOOK_TREE=str(TREE))
    seeded = subprocess.run([PY, "-c", seed or SEED], env=env, cwd=TREE, capture_output=True, text=True, timeout=120)
    assert seeded.returncode == 0, seeded.stderr[-1500:]
    proc = subprocess.Popen([PY, "-m", "agentos", "serve", "--port", str(PORT), "--no-browser",
                             "--if-running", "fail"], env=env, cwd=TREE,
                            stdout=open(home / "server.log", "w"), stderr=subprocess.STDOUT)
    assert wait(lambda: call("GET", "/api/platform", t=3), 60), "the server did not start"
    return proc


async def page_for(pw, phone=False, motion=True, size=(1440, 900)):
    b = await pw.chromium.launch()
    kw = ({"viewport": {"width": 390, "height": 844}, "is_mobile": True, "has_touch": True} if phone
          else {"viewport": {"width": size[0], "height": size[1]}})
    ctx = await b.new_context(device_scale_factor=2, reduced_motion="no-preference" if motion else "reduce", **kw)
    p = await ctx.new_page()
    errs = []
    p.on("pageerror", lambda e: errs.append(str(e)))
    await p.goto(BASE + "/")
    await p.wait_for_function("()=>typeof openApp === 'function' && typeof worldGo === 'function'", timeout=30000)
    await p.wait_for_timeout(2500)
    await p.evaluate("()=>{try{obClose()}catch(e){};const w=document.getElementById('ob-wiz');if(w)w.remove();"
                     "document.querySelectorAll('#toasts .toast').forEach(t=>t.remove())}")
    return b, p, errs


def contrast(rgb1, rgb2):
    def lum(c):
        def ch(v):
            v /= 255
            return v / 12.92 if v <= .03928 else ((v + .055) / 1.055) ** 2.4
        r, g, b = (ch(x) for x in c[:3])
        return .2126 * r + .7152 * g + .0722 * b
    a, b = sorted([lum(rgb1), lum(rgb2)], reverse=True)
    return (a + .05) / (b + .05)


async def world(pw, tag, phone=False, size=(1440, 900)):
    b, p, errs = await page_for(pw, phone, size=size)
    await p.evaluate("()=>setImmersiveScene('world')")
    await p.wait_for_function("()=>typeof WORLD!=='undefined' && WORLD.on && !!WORLD.v", timeout=30000)
    await p.evaluate("()=>worldGo('night-kitchen')")
    await p.wait_for_function("()=>WORLD.id==='night-kitchen'", timeout=20000)
    await p.wait_for_timeout(5000)
    shot = OUT / f"world-night-kitchen-{tag}.png"
    await p.screenshot(path=str(shot))
    # the greeting's colour against the darkest the room gets behind it
    # read through a canvas: a mixed colour comes back as color(srgb …), not rgb()
    col = await p.evaluate("()=>{const e=document.querySelector('.hm-hi');if(!e)return null;"
                           "const x=document.createElement('canvas').getContext('2d');x.fillStyle=getComputedStyle(e).color;"
                           "x.fillRect(0,0,1,1);return [...x.getImageData(0,0,1,1).data]}")
    if col and not phone:
        check(contrast(col, (20, 16, 18)) >= 7, f"the greeting is light over a dark room (rgb {col[:3]})")
    over = await p.evaluate("""()=>{const t=[...document.querySelectorAll('.wd-tag:not([hidden]) .wd-name')]
        .map(n=>n.getBoundingClientRect()).filter(r=>r.width);let n=0;
        for(let i=0;i<t.length;i++)for(let j=i+1;j<t.length;j++){const a=t[i],b=t[j];
          if(a.left<b.right&&b.left<a.right&&a.top<b.bottom&&b.top<a.bottom)n++}return [t.length,n]}""")
    if not phone:
        check(over[1] == 0, f"{over[0]} name tags drawn, {over[1]} overlapping")
        clash = await p.evaluate("""()=>{const a=document.getElementById('omnibar').getBoundingClientRect();
          const s=document.querySelector('.wd-side');if(!s)return false;
          return [...s.children].filter(c=>!c.hidden&&c.getBoundingClientRect().width).some(c=>{const b=c.getBoundingClientRect();
            return a.left<b.right&&b.left<a.right&&a.top<b.bottom&&b.top<a.bottom})}""")
        check(not clash, "the lead's question keeps off the prompt bar")
    check(not errs, f"no page errors in the World ({tag}): {errs[:2]}")
    return b, p


async def listening(p, tag):
    await p.evaluate("""()=>{if(!('webkitSpeechRecognition' in window)){window.webkitSpeechRecognition=function(){
        this.start=()=>{};this.stop=()=>{};this.abort=()=>{}}}
      jarvisMode(true);document.getElementById('j-transcript').textContent='What did the night shift finish?'}""")
    await p.wait_for_timeout(700)
    r = await p.evaluate("()=>{const b=document.getElementById('jarvis-ov').getBoundingClientRect();return [b.width,b.height,innerWidth,innerHeight]}")
    check(r[1] < r[3] * .5 and (r[0] < r[2] * .6 or r[2] < 600), f"listening is a panel ({int(r[0])}x{int(r[1])} on {r[2]}x{r[3]})")
    hit = await p.evaluate("()=>{const e=document.elementFromPoint(innerWidth/2,innerHeight/2);return !!e && !e.closest('#jarvis-ov')}")
    check(hit, "the middle of the screen is still the desktop's, not the listening panel's")
    await p.screenshot(path=str(OUT / f"listening-corner-{tag}.png"))
    await p.click("#j-size")
    await p.wait_for_timeout(500)
    full = await p.evaluate("()=>{const b=document.getElementById('jarvis-ov').getBoundingClientRect();return b.width>=innerWidth-2}")
    check(full, "⤢ makes it the full screen")
    await p.screenshot(path=str(OUT / f"listening-full-{tag}.png"))
    await p.click("#j-size")
    await p.click("#j-close")


async def toast_over_dialog(pw):
    b, p, errs = await page_for(pw, motion=False)
    await p.evaluate("()=>openApp('spaces')")
    await p.wait_for_timeout(2500)
    await p.evaluate("""async()=>{SPCO.data=await fetch('/api/companies/people').then(r=>r.json());
      const co=(SPCO.data.companies||[])[0];spcoPeople(co.id||'','Research')}""")
    await p.wait_for_selector(".spco-dlg", timeout=15000)
    btn = p.locator(".spco-dlg .spco-row button", has_text="Add").first
    await btn.click()
    await p.wait_for_selector("#toasts .toast", timeout=15000)
    await p.wait_for_timeout(400)
    top = await p.evaluate("""()=>{const t=document.querySelector('#toasts .toast');const r=t.getBoundingClientRect();
      const e=document.elementFromPoint(r.left+r.width/2,r.top+r.height/2);return [t.textContent, !!(e&&t.contains(e))]}""")
    check(top[1], f"the toast is on top of the dialog: {top[0][:60]!r}")
    await p.screenshot(path=str(OUT / "toast-over-people-dialog-desk.png"))
    await b.close()


async def step_cards(pw):
    b, p, errs = await page_for(pw, motion=False)
    await p.evaluate("()=>openApp('chat')")
    await p.wait_for_timeout(1500)
    await p.evaluate("""async()=>{await newChat();const cid=currentConv||'c-look';currentConv=cid;
      const s=ev=>handle(Object.assign({conversation_id:cid},ev));
      s({type:'turn_start',model:'codex'});
      s({type:'text_delta',text:'Checking what we know first.'});
      s({type:'tool_start',call_id:'mcp-a1-1',name:'recall',args:{query:'INDmoney'},detail:'INDmoney'});
      s({type:'tool_end',call_id:'mcp-a1-1',name:'recall',output:'INDmoney is connected through its MCP server.',ok:true});
      s({type:'tool_start',call_id:'mcp-a1-2',name:'department_task',args:{department:'Research',task:'Validate the stock signals on the last 90 days and say which hold up.'},detail:'Research',pending_approval:true});
      s({type:'approval_request',id:'ap1',call_id:'mcp-a1-2',name:'department_task',conversation_id:cid,
         args:{department:'Research',task:'Validate the stock signals on the last 90 days and say which hold up.'},
         reason:'Hand this to the Research desk',offer:null});
    }""")
    await p.wait_for_timeout(800)
    # open the finished step: its output shows; the waiting one brings up its card
    await p.locator("#feed .tool .head", has_text="recall").click()
    await p.wait_for_timeout(300)
    opened = await p.evaluate("()=>{const c=[...document.querySelectorAll('#feed .tool')].find(c=>c.textContent.includes('recall'));"
                              "return c.classList.contains('open') && c.querySelector('.out').textContent}")
    check(bool(opened) and "connected" in opened, "a tap on a step shows what it did")
    st = await p.evaluate("()=>[...document.querySelectorAll('#feed .tool .tstat')].map(s=>s.textContent)")
    check(any("awaiting approval · tap" in s for s in st), f"the waiting step says tap: {st}")
    await p.locator("#feed .tool .head", has_text="department_task").click()
    await p.wait_for_timeout(600)
    seen = await p.evaluate("()=>approvalVisible('ap1')")
    check(seen, "a tap on the waiting step brings its approval card into view")
    await p.screenshot(path=str(OUT / "step-cards-desk.png"))
    await b.close()


async def mission_detail(pw, phone=False):
    b, p, errs = await page_for(pw, phone=phone, motion=False)
    await p.evaluate("()=>{JOBS.tab='run';openApp('jobs')}")
    await p.wait_for_selector(".job-row", timeout=20000)
    await p.locator(".job-row button", has_text="Details").first.click()
    await p.wait_for_selector(".jf-step", timeout=15000)
    await p.wait_for_timeout(500)
    steps = await p.locator(".jf-step").count()
    run = " ".join((await p.inner_text(".jf-run")).split())
    check(steps == 6 and "hands “Fetch the pricing page" in run and "uses fetch_url" in run,
          f"the mission opens in {steps} steps, with its last run: {run[:90]!r}")
    say = await p.inner_text(".job-tabsay")
    check("Details" in say, f"the tab says what it is: {say!r}")
    await p.locator(".job-flow").evaluate("e=>e.scrollIntoView({block:'start'})")
    await p.wait_for_timeout(300)
    await p.screenshot(path=str(OUT / f"mission-details-{'phone' if phone else 'desk'}.png"))
    if not phone:
        await p.locator(".jf-run").evaluate("e=>e.closest('.jf-step').scrollIntoView({block:'start'})")
        await p.wait_for_timeout(300)
        await p.screenshot(path=str(OUT / "mission-last-run-desk.png"))
        await p.evaluate("()=>jobSetTab(4)")
        await p.wait_for_timeout(1200)
        say = await p.inner_text(".job-tabsay")
        check("Shortcuts on this desktop" in say, "Routines says what it is")
        await p.screenshot(path=str(OUT / "missions-routines-desk.png"))
    check(not errs, f"no page errors in Missions: {errs[:2]}")
    await b.close()


async def approvals_and_reads(pw):
    b, p, errs = await page_for(pw, motion=False)
    # the server's own read-only mark arrives through the real MCP SDK
    tools = wait(lambda: next((s["tools"] for s in call("GET", "/api/mcp")["servers"]
                               if s["name"] == "Market" and s["status"] == "connected"), None), 40) or []
    marks = {t["name"]: (t["hint_reads"], t["reads"]) for t in tools}
    check(marks.get("get_quote") == (True, True) and marks.get("place_order") == (False, False),
          f"the server's marks came through: {marks}")
    await p.evaluate("()=>openApp('mcp')")
    await p.wait_for_selector(".mcp-row", timeout=20000)
    await p.locator(".mtools summary").first.click()
    await p.wait_for_selector(".mreads select", timeout=10000)
    sel = p.locator(".mreads select").last
    await sel.select_option("1")
    await p.wait_for_timeout(800)
    got = call("GET", "/api/mcp")["servers"]
    po = next(t for s in got if s["name"] == "Market" for t in s["tools"] if t["name"] == "place_order")
    check(po["reads"] is True, "marking place_order as only reading is saved")
    still = await p.evaluate("()=>!!document.querySelector('.mtools[open]')")
    check(still, "the tool list stays open after a change")
    if not still:
        await p.locator(".mtools summary").first.click()
    await p.locator(".mreads select").last.select_option("")
    await p.wait_for_timeout(600)
    await p.screenshot(path=str(OUT / "mcp-reads-desk.png"))
    await p.evaluate("()=>{for(const w of [...WM.wins.values()])closeWin(w)}")
    await p.evaluate("()=>{PERM.tab='approvals';openApp('permissions')}")
    await p.wait_for_selector(".pa-row", timeout=20000)
    await p.wait_for_timeout(600)
    n = await p.locator(".pa-row").count()
    a = await p.locator(".pa-ask").count()
    check(n == 3 and a >= 3, f"Approvals lists {n} remembered and {a} asked")
    await p.screenshot(path=str(OUT / "approvals-desk.png"))
    await p.locator(".pa-keep").first.click()
    await p.wait_for_timeout(900)
    kept = sum(1 for g in call("GET", "/api/approvals")["remembered"] if g["kept"])
    check(kept == 2, f"Keep for good makes a remembered yes last ({kept} kept)")
    check(not errs, f"no page errors: {errs[:2]}")
    await b.close()
    b, p, errs = await page_for(pw, phone=True, motion=False)
    await p.evaluate("()=>{PERM.tab='approvals';openApp('permissions')}")
    await p.wait_for_selector(".pa-row", timeout=20000)
    await p.wait_for_timeout(600)
    await p.screenshot(path=str(OUT / "approvals-phone.png"))
    await b.close()


async def private_registry(pw, phone=False):
    """The Store's form for a registry of your own: a sign-in box and the own-network tick."""
    b, p, errs = await page_for(pw, phone=phone)
    await p.evaluate("()=>{STORE_TAB='registry'; openApp('store'); refreshApp('store')}")
    await p.wait_for_selector("#reg-src-add", timeout=20000)
    await p.click("#reg-src-add")
    await p.wait_for_selector("#reg-src-tok", timeout=10000)
    await p.fill("#reg-src-where", "https://registry.office.lan") if await p.query_selector("#reg-src-where") else None
    await p.evaluate("()=>document.getElementById('reg-src-tok').scrollIntoView({block:'center'})")
    await p.wait_for_timeout(600)
    kinds = await p.evaluate("""()=>{const bs=[...document.querySelectorAll('.reg-kinds button')];
        return bs.filter(b=>b.scrollWidth>b.clientWidth+1).map(b=>b.textContent)}""")
    check(not kinds, f"every kind chip holds its word ({kinds})")
    form = await p.evaluate("""()=>({tok: document.getElementById('reg-src-tok')?.type,
        own: !!document.getElementById('reg-src-own')})""")
    check(form["tok"] != "password" and form["own"], f"the form has a sign-in box (type {form['tok']}) and the own-network tick")
    tag = "phone" if phone else "desk"
    await p.screenshot(path=str(OUT / f"registry-private-{tag}.png"))
    check(not errs, f"no page errors ({errs[:1]})")
    await b.close()


async def main():
    home = Path(os.environ.get("LOOK_HOME", "/tmp/look-fixes-home"))
    from playwright.async_api import async_playwright
    proc = up(Path(str(home) + "-row"), SEED_ROW)
    try:
        async with async_playwright() as pw:
            print("\n1. The World over a dark room, nine people in a row", flush=True)
            b, p = await world(pw, "row", size=(1300, 740))      # the owner's screen
            await b.close()
    finally:
        proc.terminate()
        proc.wait(10)
    proc = up(home)
    try:
        async with async_playwright() as pw:
            print("\n1b. The World with a company", flush=True)
            b, p = await world(pw, "desk")
            print("\n2. Listening in the corner", flush=True)
            await listening(p, "desk")
            await b.close()
            # a phone is a phone app (tabs, no World scene): listening over its Home
            b, p, _ = await page_for(pw, phone=True)
            await listening(p, "phone")
            await b.close()
            print("\n3. A toast over the people dialog", flush=True)
            await toast_over_dialog(pw)
            print("\n4. Step cards", flush=True)
            await step_cards(pw)
            print("\n5. A mission taken apart", flush=True)
            await mission_detail(pw)
            await mission_detail(pw, phone=True)
            print("\n6. Approvals, and a tool that only reads", flush=True)
            await approvals_and_reads(pw)
            print("\n7. A private registry", flush=True)
            await private_registry(pw)
            await private_registry(pw, phone=True)
    finally:
        proc.terminate()
        proc.wait(10)
    print("\nFINDINGS", json.dumps(FINDINGS))


asyncio.run(main())
