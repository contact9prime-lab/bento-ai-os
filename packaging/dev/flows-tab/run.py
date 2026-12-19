"""Flows in a tab of their own, and a mission's names as doors, live.

    .venv/bin/python packaging/dev/flows-tab/run.py OUT_DIR [TREE]

A real `bento serve` on a throwaway home with an app (Stock Picks), a flow (Check prices), an
agent (analyst) and a mission that uses all three, switched off. The Missions tab must not end on
Flows; the Flows tab must list the flow with "Played by" the mission, and that name opens the
mission. In the Mission Studio the app's name opens the app's window, the agent's name opens the
agent editor and the flow's name opens the Flows tab. Run now on the switched-off mission asks to
turn it on first, and the gate's refusal for its app says it is switched off. Pictures at
1440x900 and on a 390px phone. TREE is the code to run (run it from a frozen copy)."""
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
OUT = Path(sys.argv[1] if len(sys.argv) > 1 else "/tmp/flows-tab")
OUT.mkdir(parents=True, exist_ok=True)
PY = sys.executable
PORT = 18961
BASE = f"http://127.0.0.1:{PORT}"
FINDINGS: list[str] = []

SEED = r'''
import os
from pathlib import Path
from agentos import flows, recordings
from agentos.memory import Store
from agentos.policy import PDP, Principal
from agentos import config as cfgmod
store = Store()
store.save_subagent({"name": "analyst", "soul": "You read prices and say what moved.", "tools": ["recall"]})
store.save_app("Stock Picks", "📈", "The day's picks", "<!doctype html><title>Stock Picks</title><h1>Stock Picks</h1><p>Today: three picks.</p>")
rec, _, why = recordings.save(Path(os.environ["AGENTOS_HOME"]), {"name": "Check prices", "steps": [
    {"kind": "open", "url": "https://example.com/prices"}, {"kind": "key", "key": "Tab"}]})
assert rec, why
flows.save(store, {"name": "morning-picks", "description": "Morning picks",
                   "mission": "Every morning, check the prices, ask Stock Picks for the day's plan and send it.",
                   "roster": [{"subagent": "analyst"}],
                   "permissions": {"apps": ["Stock Picks"], "recordings": [{"name": "Check prices"}]},
                   "sinks": [], "enabled": 0})
d = PDP(cfgmod.load_config(), store).decide_tool(Principal("flow", "morning-picks"), "ask_app", {"app": "Stock Picks"},
                                                "risky", autonomy="balanced", surface="task", flow="morning-picks", audit=False)
print(d.rule + "|" + d.reason)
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


def tab(pg, name):
    pg.evaluate("t => {JOBS.view='list';JOBS.tab=t;openApp('jobs');refreshApp('jobs')}", name)
    pg.wait_for_timeout(1200)


def main():
    home = OUT / "home"
    shutil.rmtree(home, ignore_errors=True)
    (home / "work").mkdir(parents=True)
    (home / "config.json").write_text(json.dumps({
        "agent_name": "Bento", "setup_complete": True, "permissions_migrated": True, "port": PORT,
        "autonomy": "balanced", "workspace": str(home / "work"),
        "memory": {"inject_facts": 0, "auto_learn": False}, "browser": {"auto": False}}))
    env = {k: v for k, v in os.environ.items() if "PROXY" not in k.upper() and not k.startswith("AGENTOS_")}
    env.update(AGENTOS_HOME=str(home), AGENTOS_VAULT_KEYRING="0", PYTHONPATH=str(TREE),
               NO_PROXY="127.0.0.1,localhost", AGENTOS_NO_ACCOUNT_STEP="1")
    seeded = subprocess.run([PY, "-c", SEED], env=env, cwd=TREE, capture_output=True, text=True, check=True
                            ).stdout.strip().splitlines()[-1]
    rule, _, reason = seeded.partition("|")
    check(rule == "flow-off" and "switched off" in reason, f"the gate says the mission is switched off: {reason[:90]!r}")
    srv = subprocess.Popen([PY, "-m", "agentos", "serve", "--port", str(PORT), "--no-browser"], env=env, cwd=TREE,
                           stdout=open(OUT / "server.log", "w"), stderr=subprocess.STDOUT)
    try:
        assert wait(lambda: call("GET", "/api/platform"), 90), "the server did not come up"
        recs = call("GET", "/api/recordings")["recordings"]
        check(recs and recs[0].get("missions") == ["morning-picks"], f"the flow knows who plays it: {recs and recs[0].get('missions')}")
        from playwright.sync_api import sync_playwright
        with sync_playwright() as p:
            b = p.chromium.launch()
            for size in ("desk", "phone"):
                ctx, pg, errs = open_page(b, size)
                tab(pg, "run")
                pg.wait_for_selector(".job-row", timeout=20000)
                check(pg.locator(".job-flows").count() == 0, f"{size}: the Missions tab no longer ends on Flows")
                tabs = pg.locator(".job-tabs button").all_inner_texts()
                check([t.strip() for t in tabs][:2] == ["Missions", "Flows"], f"{size}: the tabs: {tabs}")
                pg.screenshot(path=str(OUT / f"missions-{size}.png"))
                tab(pg, "flows")
                pg.wait_for_selector(".job-flows .rcd-row", timeout=20000)
                row = pg.locator(".job-flows .rcd-row", has_text="Check prices")
                check("Played by morning-picks" in " ".join(row.inner_text().split()), f"{size}: the flow says who plays it")
                pg.screenshot(path=str(OUT / f"flows-{size}.png"))
                if size == "phone":
                    small = pg.evaluate("""()=>[...document.querySelectorAll('.job-flows button,.job-flows input')]
                      .filter(e=>e.offsetParent).map(e=>[e.textContent.trim().slice(0,20),Math.round(e.getBoundingClientRect().height)])
                      .filter(x=>x[1]<40)""")
                    check(not small, f"phone: the Flows tab's controls are fingertip size: {small[:5]}")
                    wide = pg.evaluate("()=>document.documentElement.scrollWidth")
                    check(wide <= 390, f"phone: no sideways scroll ({wide}px)")
                row.locator(".rcd-by button", has_text="morning-picks").click()
                pg.wait_for_selector(".ms .ms-flow", timeout=15000)
                check("morning-picks" in pg.inner_text(".ms-main"), f"{size}: Played by opens the mission")
                pg.locator(".ms-tab", has_text="Executor").click()
                pg.wait_for_timeout(700)
                links = pg.locator(".ms-exec .ms-link").all_inner_texts()
                check({"Stock Picks", "@analyst", "Check prices", "analyst"} <= set(links), f"{size}: names are doors: {sorted(set(links))}")
                pg.screenshot(path=str(OUT / f"executor-links-{size}.png"))
                if size == "desk":
                    pg.locator(".ms-exec .ms-link", has_text="Stock Picks").first.click()
                    ok = wait(lambda: pg.evaluate("()=>[...document.querySelectorAll('.win')].some(w=>/Stock Picks/.test(w.textContent||''))"), 10)
                    check(bool(ok), "the app's name opens the app")
                    pg.screenshot(path=str(OUT / "app-opened-desk.png"))
                    tab(pg, "run")
                    pg.evaluate("()=>{MSTUDIO.tab='flow';jobStudio('morning-picks')}")
                    pg.wait_for_selector(".ms .ms-flow", timeout=15000)
                    pg.locator(".ms-tab", has_text="Executor").click()
                    pg.wait_for_timeout(700)
                    pg.locator(".ms-exec .ms-gh .ms-link", has_text="analyst").first.click()
                    check(bool(wait(lambda: pg.locator("#saw-ov").count(), 10)), "the agent's name opens its editor")
                    pg.wait_for_timeout(800)
                    pg.screenshot(path=str(OUT / "agent-opened-desk.png"))
                    pg.evaluate("()=>{try{sawClose()}catch(e){}}")
                    pg.wait_for_timeout(400)
                    pg.locator(".ms-exec .ms-link", has_text="Check prices").first.click()
                    pg.wait_for_selector(".job-flows .rcd-row", timeout=10000)
                    opened = pg.evaluate("()=>{const m=document.querySelector('.job-flows .rcd-more');return !!(m&&!m.hidden)}")
                    check(opened, "the flow's name opens the Flows tab with its steps")
                    pg.evaluate("()=>{MSTUDIO.tab='flow';jobStudio('morning-picks')}")
                    pg.wait_for_selector(".ms .ms-flow", timeout=15000)
                    pg.locator(".ms-acts button", has_text="Run now").click()
                    pg.wait_for_selector(".dlg", timeout=5000)
                    dlg = " ".join(pg.inner_text(".dlg").split())
                    check("is switched off" in dlg and "Turn it on and run" in dlg, f"Run now asks to turn it on: {dlg[:100]!r}")
                    pg.screenshot(path=str(OUT / "run-off-desk.png"))
                    pg.locator(".dlg .dlg-cancel").click()
                check(not errs, f"{size}: no page errors: {errs[:2]}")
                ctx.close()
            b.close()
    finally:
        srv.terminate()
        srv.wait(20)
    print("FINDINGS", FINDINGS)


if __name__ == "__main__":
    main()
