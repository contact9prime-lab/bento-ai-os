"""Missions, every tab, live: a full app photographed at 1440x900 and on a 390px phone.

    python packaging/dev/missions-kit/run.py OUT_DIR [TREE] [--before]

A real `bento serve` on a throwaway home with a company, a catalogue mission that has run (with
its steps and its ledger rows), one that failed, one switched off, a prompt on a schedule, a flow
with steps and a shortcut. Each screen is reached the way the page reaches it (JOBS.tab and
JOBS.view), so the same script photographs the app before and after a change to how it is drawn.
Without --before it also checks what the kit promises: nothing overlaps, no control under 44px on
a phone, nothing wider than the screen, and the main presses do what they say.
TREE is the code to run (run it from a frozen copy).
"""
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
OUT = Path(ARGS[0] if ARGS else "/tmp/missions-kit")
TREE = Path(ARGS[1]).resolve() if len(ARGS) > 1 else ROOT
BEFORE = "--before" in sys.argv
OUT.mkdir(parents=True, exist_ok=True)
PY = sys.executable
PORT = int(os.environ.get("KIT_PORT", "18941"))
BASE = f"http://127.0.0.1:{PORT}"
FINDINGS: list[str] = []

SEED = r'''
import time, json
from agentos import jobs, company, config as cfgmod, recordings
from agentos.memory import Store
from pathlib import Path
cfg = cfgmod.load_config()
store = Store()
now = time.time()
def run(name, who, task, out, status="ok", ago=3600, tool=("fetch_url", "example.com/pricing"), secs=42):
    rid = store.fabric_run_start("flow", name, "go", flow=name)
    store.fabric_event(rid, "node_add", {"node_id": "d1", "agent": who, "task": task})
    child = store.fabric_run_start("delegate", who, task, parent_run=rid, flow=name)
    store.fabric_event(child, "step", {"tool": tool[0], "status": "start", "detail": tool[1]})
    store.fabric_event(child, "step", {"tool": "recall", "status": "start", "detail": "last time"})
    store.fabric_event(rid, "artifact", {"agent": who, "status": status, "bytes": 412, "preview": out})
    store.fabric_event(rid, "flow_end", {"status": status, "preview": out, "delivered": ["report"]})
    store.fabric_run_finish(rid, status, output=out)
    store.fabric_run_finish(child, status, output=out)
    for r in (rid, child):
        store.db.execute("UPDATE fabric_runs SET started_at=?, finished_at=?, tokens_in=?, tokens_out=? WHERE id=?",
                         (now - ago, now - ago + secs, 5200, 940, r))
    store.db.commit()
    return rid, child
a = jobs.install(cfg, store, "page-watch", {"url": "https://example.com/pricing", "deliver": "report"})["flow"]["name"]
b = jobs.install(cfg, store, "morning-brief", {"topics": "tea prices"})["flow"]["name"]
rid, child = run(a, "watcher", "Fetch the pricing page and compare it with last time",
                 "The Team plan went from $12 to $15 a seat. Nothing else changed.")
run(a, "watcher", "Fetch the pricing page", "No change since yesterday.", ago=90000)
run(b, "researcher", "Find what moved tea prices", "The search page did not answer.", status="error", ago=30000)
for act, res, eff, who, r in (("agent.invoke", "agent:subagent/watcher", "allow", ("flow", a), rid),
                              ("net.fetch", "net:https://example.com/pricing", "allow", ("subagent", "watcher"), child),
                              ("memory.read", "memory:*", "allow", ("subagent", "watcher"), child),
                              ("net.fetch", "net:https://tracker.example.net/pixel", "deny", ("subagent", "watcher"), child)):
    aid = store.audit_add(who[0], who[1], "task", act, res, eff, "definition" if eff == "allow" else "default", run_id=r)
    store.audit_finish(aid, outcome="ok" if eff == "allow" else "denied")
home = Path(cfgmod.HOME if hasattr(cfgmod, "HOME") else __import__("os").environ["AGENTOS_HOME"])
r, _, why = recordings.save(home, {"name": "Morning orders", "steps": [
    {"kind": "code", "code": "print(sum([12, 30, 7]))"},
    {"kind": "send", "to": "notify", "text": "Orders so far: {last}"}]})
print(json.dumps({"watch": a, "brief": b, "flow": (r or {}).get("id", ""), "why": why}))
'''


def call(method, path, body=None, t=60):
    r = urllib.request.Request(BASE + path, method=method, data=None if body is None else json.dumps(body).encode(),
                               headers={"Content-Type": "application/json", "Origin": BASE})
    return json.loads(urllib.request.urlopen(r, timeout=t).read() or b"{}")


def wait(fn, t=60.0):
    end = time.time() + t
    while time.time() < end:
        try:
            got = fn()
            if got:
                return got
        except Exception:  # noqa: BLE001
            pass
        time.sleep(0.25)
    return None


def check(ok, words):
    print(("  ok   " if ok else "  FAIL ") + words, flush=True)
    if not ok:
        FINDINGS.append(words)


GO = "(s)=>{Object.assign(JOBS,{pick:'',aiDraft:null,want:null,hist:null},s.jobs||{});if(s.ms)Object.assign(MSTUDIO,{pick:'',runs:null},s.ms);" \
     "if(s.flow)RCD.steps=((RCD.list||[])[0]||{}).id||'';else RCD.steps='';" \
     "if(s.edit)autoEdit(AUTOMATIONS[0]&&AUTOMATIONS[0].id);else if(typeof AUTO_DRAFT!=='undefined')AUTO_DRAFT=null;" \
     "const w=openApp('jobs');if(s.ms&&typeof winRoom==='function')winRoom(w,1300);refreshApp('jobs')}"

MEASURE = """() => {
  const root=(WM.wins.get('jobs')||winsOf('jobs')[0]).el.querySelector('.wbody');
  const vis=e=>{const r=e.getBoundingClientRect();return r.width>0&&r.height>0&&getComputedStyle(e).visibility!=='hidden'};
  const ctl=[...root.querySelectorAll('button,select,input:not([type=checkbox]):not([type=radio]):not([type=range]),textarea,a.k-btn')].filter(vis);
  const small=ctl.filter(e=>e.getBoundingClientRect().height<43.5).map(e=>(e.textContent||e.placeholder||e.tagName).trim().slice(0,30)+' '+Math.round(e.getBoundingClientRect().height));
  const W=innerWidth;const scrolls=e=>{for(let p=e.parentElement;p&&p!==root;p=p.parentElement){const o=getComputedStyle(p).overflowX;if(o==='auto'||o==='scroll')return true}return false};
  const wide=[...root.querySelectorAll('.k *')].filter(vis).filter(e=>e.getBoundingClientRect().right>W+1&&!scrolls(e)).map(e=>e.className+' '+Math.round(e.getBoundingClientRect().right)).slice(0,5);
  const hit=[];for(let i=0;i<ctl.length;i++)for(let j=i+1;j<ctl.length;j++){if(ctl[i].contains(ctl[j])||ctl[j].contains(ctl[i]))continue;
    const a=ctl[i].getBoundingClientRect(),b=ctl[j].getBoundingClientRect();
    if(Math.min(a.right,b.right)-Math.max(a.left,b.left)>2&&Math.min(a.bottom,b.bottom)-Math.max(a.top,b.top)>2)hit.push(ctl[i].textContent.slice(0,20)+' x '+ctl[j].textContent.slice(0,20))}
  const prim=[...root.querySelectorAll('.k-btn.primary')].filter(vis).length;
  return {small,wide,hit,prim};
}"""


async def shoot(pw, size, ids):
    b = await pw.chromium.launch()
    kw = ({"viewport": {"width": 390, "height": 844}, "is_mobile": True, "has_touch": True, "device_scale_factor": 3}
          if size == "phone" else {"viewport": {"width": 1440, "height": 900}, "device_scale_factor": 2})
    ctx = await b.new_context(reduced_motion="reduce", **kw)
    p = await ctx.new_page()
    errs = []
    p.on("pageerror", lambda e: errs.append(str(e)))
    await p.goto(BASE + "/")
    await p.wait_for_function("()=>typeof openApp==='function'&&typeof JOBS==='object'", timeout=30000)
    await p.wait_for_timeout(1500)
    await p.evaluate("()=>{try{obClose()}catch(e){};const w=document.getElementById('ob-wiz');if(w)w.remove()}")
    screens = [("list", {"jobs": {"tab": "run", "view": "list"}}),
               ("new", {"jobs": {"tab": "run", "view": "new"}}),
               ("set-up", {"jobs": {"tab": "run", "view": "new", "pick": "page-watch"}}),
               ("mission", {"jobs": {"tab": "run", "view": "studio"}, "ms": {"sel": ids["watch"], "tab": "flow"}}),
               ("mission-part", {"jobs": {"tab": "run", "view": "studio"}, "ms": {"sel": ids["watch"], "tab": "flow", "pick": "agent:watcher"}}),
               ("permissions", {"jobs": {"tab": "run", "view": "studio"}, "ms": {"sel": ids["watch"], "tab": "exec"}}),
               ("runs", {"jobs": {"tab": "run", "view": "studio"}, "ms": {"sel": ids["watch"], "tab": "runs"}}),
               ("flows", {"jobs": {"tab": "flows"}}),
               ("flow", {"jobs": {"tab": "flows"}, "flow": True}),
               ("history", {"jobs": {"tab": "history"}}),
               ("shortcuts", {"jobs": {"tab": "routines"}}),
               ("shortcut-edit", {"jobs": {"tab": "routines"}, "edit": True})]
    if BEFORE:
        screens.append(("edit", {"jobs": {"tab": "build"}}))
    for name, st in screens:
        await p.evaluate("()=>document.querySelectorAll('#toasts .toast,.k-scrim').forEach(t=>t.remove())")
        await p.evaluate(GO, st)
        if name == "set-up" and BEFORE:
            await p.wait_for_timeout(900)
            await p.evaluate("()=>{const b=document.querySelector('.job-card[data-job=\"page-watch\"]');if(b)b.click()}")
        await p.wait_for_timeout(1300)
        await p.screenshot(path=str(OUT / f"{name}-{size}.png"))
        if not BEFORE:
            m = await p.evaluate(MEASURE)
            check(not m["wide"], f"{size} {name}: nothing wider than the screen {m['wide'] or ''}")
            check(not m["hit"], f"{size} {name}: no control on top of another {m['hit'][:3] or ''}")
            check(m["prim"] <= 1, f"{size} {name}: at most one primary button ({m['prim']})")
            if size == "phone":
                check(not m["small"], f"{size} {name}: every control is 44px {m['small'][:4] or ''}")
    check(not errs, f"{size}: no errors on the page {errs[:2] or ''}")
    await b.close()


async def use(pw, ids):
    """Every control that changes something, pressed, and the change read back from the server."""
    b = await pw.chromium.launch()
    p = await (await b.new_context(viewport={"width": 1440, "height": 900})).new_page()
    errs = []
    p.on("pageerror", lambda e: errs.append(str(e)))
    await p.goto(BASE + "/")
    await p.wait_for_function("()=>typeof openApp==='function'&&typeof JOBS==='object'", timeout=30000)
    await p.wait_for_timeout(1200)
    await p.evaluate("()=>{try{obClose()}catch(e){};const w=document.getElementById('ob-wiz');if(w)w.remove()}")
    p.set_default_timeout(8000)
    w = p.locator(".win .k").first
    name = ids["watch"]
    detail = lambda: call("GET", f"/api/missions/{name}/detail") or {}          # noqa: E731

    async def until(what, fn, secs=8):
        ok = False
        for _ in range(int(secs * 5)):
            ok = bool(fn())
            if ok:
                break
            await p.wait_for_timeout(200)
        check(ok, "use: " + what)

    # the list: a mission's card opens its page; the schedule opens in a sheet
    await p.evaluate(GO, {"jobs": {"tab": "run", "view": "list"}})
    await w.get_by_role("button", name="Tell me when a page changes").first.click()
    await w.get_by_role("tab", name="Executor").or_(w.locator(".k-tab", has_text="Executor")).first.click()
    row = w.locator(".k-row", has_text="Use recall").first
    await row.locator("input[type=checkbox]").uncheck()
    await until("a permission turned off is off", lambda: any(g.get("on") is False and "recall" in g["resource"] for g in detail().get("grants", [])))
    await w.locator(".k-row", has_text="Use recall").first.locator("input[type=checkbox]").check()
    await until("and back on", lambda: not any(g.get("on") is False for g in detail().get("grants", [])))
    # what it uses itself; a redraw while somebody is typing keeps what they typed and where
    await w.get_by_placeholder("run_python").fill("run_py")
    await p.evaluate("()=>refreshApp('jobs')")
    await p.wait_for_timeout(900)
    check(await w.get_by_placeholder("run_python").input_value() == "run_py"
          and await p.evaluate("()=>document.activeElement.placeholder") == "run_python", "use: a redraw keeps a half-typed word and the caret")
    await w.get_by_placeholder("run_python").fill("")
    await w.get_by_placeholder("example.com", exact=True).fill("shop.example")
    await w.get_by_role("button", name="Add the site").click()
    await until("a site is added", lambda: [x["site"] for x in detail()["parts"]["sites"]] == ["shop.example"])
    await p.wait_for_timeout(500)
    await w.get_by_placeholder("run_python").fill("run_python")
    await w.get_by_role("button", name="Add the tool").click()
    await until("a tool of its own is added", lambda: detail()["parts"]["tools"] == ["run_python"])
    await p.wait_for_timeout(500)
    sel = w.locator("select", has=p.locator("option", has_text="Morning orders"))
    await sel.select_option("Morning orders")
    await until("a flow it may play is added", lambda: detail()["parts"]["recordings"] == ["Morning orders"])
    await p.wait_for_timeout(500)
    await w.locator(".k-row", has_text="shop.example").last.get_by_role("button", name="Take out").click()
    await until("a site is taken out", lambda: not detail()["parts"]["sites"])
    await p.wait_for_timeout(500)
    await w.get_by_role("button", name="Turn off", exact=True).click()
    await until("the mission is turned off", lambda: not detail()["enabled"])
    await w.get_by_role("button", name="Turn on", exact=True).click()
    await until("and on again", lambda: detail()["enabled"])
    # the part you tap is explained beside it
    await w.locator(".k-tab", has_text="What it does").click()
    await p.wait_for_timeout(500)
    await w.locator(".k-flow button.k-card", has_text="Starts").click()
    await p.wait_for_timeout(500)
    check("When it starts" in await w.inner_text(), "use: tapping a part says what it is")

    # a flow: a step added and taken out
    await p.evaluate(GO, {"jobs": {"tab": "flows"}})
    await w.get_by_role("button", name="Open Morning orders").click()
    await w.get_by_placeholder("print(2 + 2)").fill("print('one more')")
    await w.get_by_role("button", name="Add the step").click()
    flow = lambda: next(r for r in (call("GET", "/api/recordings") or {}).get("recordings", []) if r["name"] == "Morning orders")   # noqa: E731
    await until("a step is added to the flow", lambda: flow()["count"] == 3)
    await p.wait_for_timeout(600)
    await w.get_by_role("button", name="Take out").last.click()
    await until("and taken out", lambda: flow()["count"] == 2)

    # a shortcut: a step added, saved; a hot corner chosen
    await p.evaluate(GO, {"jobs": {"tab": "routines"}})
    await w.get_by_role("button", name="Edit", exact=True).click()
    await w.get_by_role("button", name="Add the step").click()
    await p.wait_for_timeout(300)
    await w.get_by_role("button", name="Save shortcut").click()
    await until("a shortcut keeps its new step", lambda: len((call("GET", "/api/automations") or {})["automations"][0]["steps"]) == 4)
    t0 = time.time()                                                  # up to five seconds, and how long it took is said: a slow machine isn't a page that stays
    while not await w.get_by_text("Hot corners").count() and time.time() - t0 < 5:
        await p.wait_for_timeout(100)
    check(await w.get_by_text("Hot corners").count() == 1, f"use: saving goes back to the shortcuts ({time.time() - t0:.1f} s)")

    # set one up from the catalogue, then delete it
    await p.evaluate(GO, {"jobs": {"tab": "run", "view": "new", "pick": "page-watch"}})
    await w.get_by_placeholder("https://example.com/pricing").fill("https://news.example/offers")
    await p.wait_for_timeout(900)
    check("May fetch https://news.example/offers and nothing else" in await w.inner_text(), "use: what you agree to follows what you type")
    await p.evaluate("()=>refreshApp('jobs')")
    await p.wait_for_timeout(700)
    check(await w.get_by_placeholder("https://example.com/pricing").input_value() == "https://news.example/offers", "use: a redraw keeps the answers")
    await w.locator(".k-btn.primary").last.click()
    has = lambda: [f["name"] for f in (call("GET", "/api/flows") or {}).get("flows", []) if "news" in f["name"]]   # noqa: E731
    await until("a mission is set up from the catalogue", has)
    await p.wait_for_timeout(1500)
    await p.screenshot(path=str(OUT / "made-desk.png"))
    await p.evaluate("n=>jobStudio(n)", has()[0])
    await w.get_by_role("button", name="Delete this mission").click()
    await p.locator(".dlg-scrim button", has_text="Delete").last.click()
    await until("and deleted", lambda: not has())
    t0 = time.time()
    while not await w.get_by_text("On their own").count() and time.time() - t0 < 5:
        await p.wait_for_timeout(100)
    check(await w.get_by_text("On their own").count() >= 1, f"use: deleting goes back to the list ({time.time() - t0:.1f} s)")
    # describing one with no brain says so in words, and what you typed stays
    await p.evaluate(GO, {"jobs": {"tab": "run", "view": "new"}})
    await w.locator("textarea").first.fill("Tell me when it rains")
    await w.get_by_role("button", name="Draft it").click()
    await p.wait_for_timeout(2500)
    check(await w.locator("textarea").first.input_value() == "Tell me when it rains" and await w.locator(".k-note.err").count() == 1,
          "use: a draft that can't be made says why and keeps your words")
    check(not errs, f"use: no errors on the page {errs[:2] or ''}")
    await b.close()


async def main():
    from playwright.async_api import async_playwright
    home = OUT / "home"
    shutil.rmtree(home, ignore_errors=True)
    (home / "work").mkdir(parents=True)
    (home / "config.json").write_text(json.dumps({
        "agent_name": "Bento", "setup_complete": True, "permissions_migrated": True, "port": PORT, "autonomy": "balanced",
        "workspace": str(home / "work"), "memory": {"inject_facts": 0, "auto_learn": False}, "browser": {"auto": False}}))
    env = {k: v for k, v in os.environ.items() if "PROXY" not in k.upper() and not k.startswith("AGENTOS_")}
    env.update(AGENTOS_HOME=str(home), AGENTOS_VAULT_KEYRING="0", PYTHONPATH=str(TREE), NO_PROXY="127.0.0.1,localhost",
               AGENTOS_NO_ACCOUNT_STEP="1")
    seeded = subprocess.run([PY, "-c", SEED], env=env, cwd=TREE, capture_output=True, text=True)
    assert seeded.returncode == 0, seeded.stderr[-1500:]
    ids = json.loads(seeded.stdout.strip().splitlines()[-1])
    srv = subprocess.Popen([PY, "-m", "agentos", "serve", "--port", str(PORT), "--no-browser"], env=env, cwd=TREE,
                           stdout=open(OUT / "server.log", "w"), stderr=subprocess.STDOUT)
    try:
        assert wait(lambda: call("GET", "/api/platform"), 90), "the server did not come up"
        call("POST", f"/api/flows/{ids['watch']}/enable", {"enabled": True})
        call("POST", "/api/tasks", {"prompt": "Check the backups and tell me if one is missing", "schedule_type": "daily", "at_time": "07:30"})
        call("POST", "/api/automations", {"name": "Start work", "icon": "☀", "steps": [
            {"kind": "app", "app": "chat"}, {"kind": "app", "app": "brief"}, {"kind": "action", "action": "notifications"}]})
        async with async_playwright() as pw:
            if "--use" not in sys.argv:          # --use alone: only the walk that presses things
                await asyncio.gather(shoot(pw, "desk", ids), shoot(pw, "phone", ids))
            if not BEFORE:
                await use(pw, ids)
    finally:
        srv.terminate()
        try:
            srv.wait(15)
        except Exception:  # noqa: BLE001
            srv.kill()
    print("FINDINGS", len(FINDINGS), FINDINGS)


asyncio.run(main())
