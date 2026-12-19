"""A mission that starts a department, live.

    .venv/bin/python packaging/dev/mission-calls/run.py OUT_DIR [TREE]

A real `bento serve` on a throwaway home with a scripted model (brain.py). Two flows: the Sales
department's desk and a 'weekly-plan' mission. In the Mission Studio the person adds the Sales
department under Executor → Add to it → Missions and departments it may start; the summary, the
flow and the permission list must say so. Then the mission runs: its orchestrator starts the
desk with run_flow, the desk answers, and the mission finishes with that answer. History must
show the desk's run as started by the mission, and the ledger must show the start allowed.
Pictures at 1440x900 and on a 390px phone, and `bento job show` as text. TREE is the code to
run (run it from a frozen copy)."""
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
OUT = Path(sys.argv[1] if len(sys.argv) > 1 else "/tmp/mission-calls")
OUT.mkdir(parents=True, exist_ok=True)
PY = sys.executable
PORT, BRAIN = 18951, 18952
BASE = f"http://127.0.0.1:{PORT}"
FINDINGS: list[str] = []

SEED = r'''
from agentos import flows
from agentos.memory import Store
store = Store()
store.save_subagent({"name": "closer", "soul": "You find people who might buy.", "tools": ["recall"]})
flows.save(store, {"name": "sales-desk", "description": "Sales: finds and follows up leads",
                   "mission": "Find leads and follow them up.", "roster": [{"subagent": "closer"}],
                   "permissions": {}, "sinks": []})
flows.save(store, {"name": "weekly-plan", "description": "Plan my week",
                   "mission": "Every Monday, plan the week: ask Sales for this week's leads and turn them into a plan.",
                   "roster": [], "permissions": {"own": {"tools": ["save_report"]}}, "sinks": []})
'''


def call(method, path, body=None, t=60):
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


def open_page(b, name):
    kw = dict(viewport={"width": 1440, "height": 900} if name == "desk" else {"width": 390, "height": 844},
              reduced_motion="reduce")
    kw.update({"is_mobile": True, "has_touch": True, "device_scale_factor": 3} if name == "phone"
              else {"device_scale_factor": 2})
    ctx = b.new_context(**kw)
    pg = ctx.new_page()
    errs: list[str] = []
    pg.on("pageerror", lambda e: errs.append(str(e)))
    pg.goto(BASE + "/")
    pg.wait_for_function("() => typeof openApp === 'function'", timeout=30000)
    pg.wait_for_timeout(1500)
    pg.evaluate("()=>{try{obClose()}catch(e){};const w=document.getElementById('ob-wiz');if(w)w.remove()}")
    return ctx, pg, errs


def studio(pg, name, tab=""):
    pg.evaluate("n => {JOBS.tab='run';JOBS.view='list';if(typeof MSTUDIO==='object')MSTUDIO.tab='flow';"
                "openApp('jobs');setTimeout(()=>jobStudio(n),300)}", name)
    pg.wait_for_selector(".ms .ms-flow", timeout=20000)
    pg.wait_for_timeout(600)
    if tab:
        pg.locator(".ms-tab", has_text=tab).click()
        pg.wait_for_timeout(600)


def main():
    home = OUT / "home"
    shutil.rmtree(home, ignore_errors=True)
    (home / "work").mkdir(parents=True)
    (home / "config.json").write_text(json.dumps({
        "agent_name": "Bento", "setup_complete": True, "permissions_migrated": True, "port": PORT,
        "autonomy": "balanced", "workspace": str(home / "work"), "default_model": "custom/fake-1",
        "pricing": {"custom/fake-1": {"in": 0, "out": 0}}, "pricing_skip": ["custom/fake-1"],
        "memory": {"inject_facts": 0, "auto_learn": False}, "browser": {"auto": False},
        "providers": {"custom": {"enabled": True, "base_url": f"http://127.0.0.1:{BRAIN}/v1",
                                 "api_key": "", "models": ["fake-1"]}}}))
    env = {k: v for k, v in os.environ.items() if "PROXY" not in k.upper() and not k.startswith("AGENTOS_")}
    env.update(AGENTOS_HOME=str(home), AGENTOS_VAULT_KEYRING="0", PYTHONPATH=str(TREE),
               NO_PROXY="127.0.0.1,localhost", AGENTOS_NO_ACCOUNT_STEP="1")
    subprocess.run([PY, "-c", SEED], env=env, cwd=TREE, check=True)
    procs = [subprocess.Popen([PY, str(Path(__file__).with_name("brain.py")), str(BRAIN)], env=env,
                              stdout=open(OUT / "brain.log", "w"), stderr=subprocess.STDOUT),
             subprocess.Popen([PY, "-m", "agentos", "serve", "--port", str(PORT), "--no-browser"], env=env,
                              cwd=TREE, stdout=open(OUT / "server.log", "w"), stderr=subprocess.STDOUT)]
    try:
        assert wait(lambda: call("GET", "/api/platform"), 90), "the server did not come up"
        for n in ("sales-desk", "weekly-plan"):
            call("POST", f"/api/flows/{n}/enable", {"enabled": True})
        from playwright.sync_api import sync_playwright
        with sync_playwright() as p:
            b = p.chromium.launch()
            ctx, pg, errs = open_page(b, "desk")
            studio(pg, "weekly-plan", "Executor")
            pg.screenshot(path=str(OUT / "before-executor-desk.png"))
            pg.locator(".ms-exec .ms-add > summary").click()
            pg.wait_for_timeout(800)
            row = pg.locator(".ms-exec .ms-addrow", has_text="Missions and departments it may start")
            check(row.count() == 1, "the Add box has a row for missions and departments")
            opts = row.locator("select option").all_inner_texts()
            check("the Sales department" in opts, f"the picker names the desk as a department: {opts}")
            row.locator("select").select_option("sales-desk")
            row.locator("button", has_text="Add").click()
            pg.wait_for_timeout(1500)
            row = pg.locator(".ms-exec .ms-addrow", has_text="Missions and departments it may start")
            chips = row.locator(".ms-chip").all_inner_texts()
            check(any("the Sales department" in c for c in chips), f"the department stays on the list: {chips}")
            check("It may start the Sales department" in pg.inner_text(".ms-sum"), "the summary says what it may start")
            perms = " ".join(pg.locator(".ms-exec .ms-g").all_inner_texts())
            check("start the Sales department" in perms, "the permission is in words in the list")
            row.evaluate("e=>e.scrollIntoView({block:'center'})")
            pg.wait_for_timeout(300)
            pg.screenshot(path=str(OUT / "calls-add-desk.png"))
            pg.locator(".ms-exec").evaluate("e=>e.scrollIntoView({block:'start'})")
            pg.wait_for_timeout(300)
            pg.screenshot(path=str(OUT / "calls-executor-desk.png"))
            d = call("GET", "/api/missions/weekly-plan/detail")
            check(d["parts"].get("calls") == ["sales-desk"], f"it is saved: {d['parts'].get('calls')}")
            # run it: the orchestrator starts the desk, the desk answers
            call("POST", "/api/flows/weekly-plan/run", {"input": ""})
            done = wait(lambda: [r for r in call("GET", "/api/missions/history?mission=weekly-plan&limit=5")
                                 .get("runs") or [] if r.get("status") in ("ok", "failed", "stopped", "error")], 90)
            check(bool(done) and done[0]["status"] == "ok", f"the mission finished: {done and done[0].get('status')}")
            check(bool(done) and "Ada Bakery" in (done[0].get("said") or ""),
                  f"the desk's answer came back: {done and done[0].get('said')!r}")
            desk = call("GET", "/api/missions/history?mission=sales-desk&limit=5").get("runs") or []
            check(bool(desk) and desk[0]["status"] == "ok", f"the desk ran: {[r.get('status') for r in desk]}")
            check(bool(desk) and "weekly-plan" in json.dumps(desk[0]), f"History says the mission started it: "
                  f"{desk and desk[0].get('started_by')!r}")
            studio(pg, "weekly-plan")
            pg.screenshot(path=str(OUT / "calls-flow-desk.png"))
            insp = " ".join(pg.inner_text(".ms-insp").split())
            check("starts the Sales department" in insp and "Ada Bakery" in insp, f"the last run shows the start and the answer: {insp[:160]!r}")
            studio(pg, "sales-desk", "Runs")
            pg.screenshot(path=str(OUT / "calls-desk-runs-desk.png"))
            check(not errs, f"desk: no page errors: {errs[:2]}")
            ctx.close()
            ctx, pg, errs = open_page(b, "phone")
            studio(pg, "weekly-plan", "Executor")
            pg.locator(".ms-exec .ms-add > summary").click()
            pg.wait_for_timeout(800)
            row = pg.locator(".ms-exec .ms-addrow", has_text="Missions and departments it may start")
            row.evaluate("e=>e.scrollIntoView({block:'center'})")
            pg.wait_for_timeout(300)
            pg.screenshot(path=str(OUT / "calls-add-phone.png"))
            small = pg.evaluate("""()=>[...document.querySelectorAll('.ms-exec .ms-addrow button,.ms-exec .ms-addrow select,.ms-exec .ms-addrow input')]
              .filter(e=>e.offsetParent).map(e=>[e.textContent.trim().slice(0,20),Math.round(e.getBoundingClientRect().height)])
              .filter(x=>x[1]<44)""")
            check(not small, f"phone: every control in the Add box is at least 44px tall: {small[:5]}")
            wide = pg.evaluate("()=>document.documentElement.scrollWidth")
            check(wide <= 390, f"phone: no sideways scroll ({wide}px)")
            check(not errs, f"phone: no page errors: {errs[:2]}")
            ctx.close()
            b.close()
        rows = subprocess.run([PY, "-m", "agentos", "job", "show", "weekly-plan"], env=env, cwd=TREE,
                              capture_output=True, text=True).stdout
        (OUT / "job-show.txt").write_text(rows)
        check("May start the Sales department" in rows, "`bento job show` says what it may start")
    finally:
        for pr in procs:
            pr.terminate()
            pr.wait(20)
    print("FINDINGS", FINDINGS)


if __name__ == "__main__":
    main()
