"""The Mission Studio, live: a mission opened as App Studio opens an app.

    .venv/bin/python packaging/dev/mission-studio/run.py OUT_DIR [TREE]

A real `bento serve` on a throwaway home with a catalogue mission (page-watch), switched on,
one finished run with its steps, and ledger rows for that run (some allowed, one refused that
no permission covers). Open on the mission's row must open the studio: the side list, the
summary, the flow part by part, the Executor tab grouped by who holds each permission with what
it was used for, the Runs tab, and the inspector for a tapped part. A switch turned off must
come back off. Pictures at 1440x900 and on a 390px phone. TREE is the code to run (run it from
a frozen copy)."""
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
OUT = Path(sys.argv[1] if len(sys.argv) > 1 else "/tmp/mission-studio")
OUT.mkdir(parents=True, exist_ok=True)
PY = sys.executable
PORT = 18931
BASE = f"http://127.0.0.1:{PORT}"
FINDINGS: list[str] = []

SEED = r'''
from agentos import jobs, config as cfgmod
from agentos.memory import Store
import os, time
cfg = cfgmod.load_config()
store = Store()
name = jobs.install(cfg, store, "page-watch", {"url": "https://example.com/pricing", "deliver": "report"})["flow"]["name"]
jobs.install(cfg, store, "morning-brief", {"topics": "tea prices"})
rid = store.fabric_run_start("flow", name, "go", flow=name)
store.fabric_event(rid, "node_add", {"node_id": "d1", "agent": "watcher", "task": "Fetch the pricing page and compare it with last time"})
child = store.fabric_run_start("delegate", "watcher", "Fetch the pricing page", parent_run=rid, flow=name)
store.fabric_event(child, "step", {"tool": "fetch_url", "status": "start", "detail": "example.com/pricing"})
store.fabric_event(child, "step", {"tool": "recall", "status": "start", "detail": "pricing last time"})
store.fabric_event(child, "step", {"tool": "remember", "status": "start", "detail": "pricing today"})
store.fabric_event(rid, "artifact", {"agent": "watcher", "status": "ok", "bytes": 412,
    "preview": "The Team plan went from $12 to $15 a seat. Nothing else changed."})
store.fabric_event(rid, "flow_end", {"status": "ok", "preview": "Team plan up from $12 to $15 a seat", "delivered": ["report"]})
store.fabric_run_finish(rid, "ok", output="Team plan up from $12 to $15 a seat")
# what the ledger says the run did with its executor
for act, res, eff, who, run in (("agent.invoke", "agent:subagent/watcher", "allow", ("flow", name), rid),
                                ("net.fetch", "net:https://example.com/pricing", "allow", ("subagent", "watcher"), child),
                                ("memory.read", "memory:*", "allow", ("subagent", "watcher"), child),
                                ("memory.write", "memory:*", "allow", ("subagent", "watcher"), child),
                                ("net.fetch", "net:https://tracker.example.net/pixel", "deny", ("subagent", "watcher"), child)):
    aid = store.audit_add(who[0], who[1], "task", act, res, eff, "definition" if eff == "allow" else "default",
                          run_id=run)
    store.audit_finish(aid, outcome="ok" if eff == "allow" else "denied")
print(name)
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
    name = subprocess.run([PY, "-c", SEED], env=env, cwd=TREE, capture_output=True, text=True, check=True
                          ).stdout.strip().splitlines()[-1]
    srv = subprocess.Popen([PY, "-m", "agentos", "serve", "--port", str(PORT)], env=env, cwd=TREE,
                           stdout=open(OUT / "server.log", "w"), stderr=subprocess.STDOUT)
    try:
        assert wait(lambda: call("GET", "/api/platform"), 90), "the server did not come up"
        call("POST", f"/api/flows/{name}/enable", {"enabled": True})
        d = call("GET", f"/api/missions/{name}/detail")
        check(bool(d.get("summary")), f"the detail carries a summary: {d.get('summary', '')[:80]!r}")
        held = len(d["master"]["grants"]) + sum(len(m["grants"]) for m in d["roster"])
        check(held == len(d["grants"]), f"every permission is held by one part ({held} of {len(d['grants'])})")
        from playwright.sync_api import sync_playwright
        with sync_playwright() as p:
            b = p.chromium.launch()
            for size in ("desk", "phone"):
                ctx, pg, errs = open_page(b, size)
                pg.evaluate("() => {JOBS.tab='run';JOBS.view='list';openApp('jobs')}")
                pg.wait_for_selector(".job-row", timeout=20000)
                if size == "desk":
                    pg.wait_for_timeout(400)
                    pg.screenshot(path=str(OUT / "list-desk.png"))
                pg.locator(".job-row", has_text=name).first.locator("button", has_text="Open").click()
                pg.wait_for_selector(".ms .ms-flow", timeout=15000)
                pg.wait_for_timeout(600)
                parts = pg.locator(".ms-flow > li").count()
                check(parts >= 5, f"{size}: the flow has {parts} parts")
                check(pg.locator(".ms-side .ms-mi").count() >= 2, f"{size}: the side list shows the missions")
                insp = " ".join(pg.inner_text(".ms-insp").split())
                check("uses fetch_url" in insp, f"{size}: the inspector opens on the last run: {insp[:70]!r}")
                pg.screenshot(path=str(OUT / f"studio-flow-{size}.png"))
                if size == "phone":
                    pg.screenshot(path=str(OUT / "studio-flow-phone-full.png"), full_page=True)
                # tap the agent: the inspector says what it may use on this mission
                pg.locator(".ms-card").first.click()
                pg.wait_for_timeout(700)
                insp = " ".join(pg.inner_text(".ms-insp").split())
                check("What it may use on this mission" in insp and "used" in insp,
                      f"{size}: the agent's permissions and use: {insp[:90]!r}")
                top = pg.evaluate("()=>document.querySelector('.ms-insp').getBoundingClientRect().top")
                check(top < (900 if size == "desk" else 844) - 100, f"{size}: the inspector is in view after a tap ({int(top)}px)")
                pg.screenshot(path=str(OUT / f"studio-agent-{size}.png"))
                # the executor tab, grouped by who holds each permission
                pg.locator(".ms-tab", has_text="Executor").click()
                pg.wait_for_selector(".ms-exec", timeout=10000)
                pg.wait_for_timeout(500)
                heads = pg.locator(".ms-exec .ms-gh b").all_inner_texts()
                check(heads[:1] == ["Orchestrator"] and "watcher" in heads, f"{size}: grouped by holder: {heads}")
                refused = pg.locator(".ms-refused").inner_text() if pg.locator(".ms-refused").count() else ""
                check("tracker.example.net" in refused, f"{size}: the refused step is listed")
                pg.screenshot(path=str(OUT / f"studio-executor-{size}.png"))
                if size == "desk":
                    sw = pg.locator(".ms-exec .ms-grp").nth(1).locator(".ms-sw").first
                    sw.click()
                    pg.wait_for_timeout(1200)
                    off = pg.locator(".ms-exec .ms-g.off").count()
                    check(off >= 1, f"a switch turned off comes back off ({off})")
                    check("1 turned off" in pg.inner_text(".ms-sum"), "the summary counts it as off")
                    pg.screenshot(path=str(OUT / "studio-switched-desk.png"))
                    pg.locator(".ms-exec .ms-g.off .ms-sw").first.click()
                    pg.wait_for_timeout(1000)
                    pg.locator(".ms-exec .ms-add > summary").click()
                    pg.locator(".ms-exec .ms-add input").first.fill("suno.com")
                    pg.locator(".ms-exec .ms-add .ms-form").first.locator("button").click()
                    pg.wait_for_timeout(1200)
                    chip = pg.locator(".ms-exec .ms-add .ms-chip").all_inner_texts()
                    check(any("suno.com" in c for c in chip), f"a site added stays in the open Add box: {chip}")
                    pg.locator(".ms-exec .ms-add").evaluate("e=>e.scrollIntoView({block:'start'})")
                    pg.wait_for_timeout(300)
                    pg.screenshot(path=str(OUT / "studio-add-desk.png"))
                # runs
                pg.locator(".ms-tab", has_text="Runs").click()
                pg.wait_for_selector(".ms-run", timeout=10000)
                pg.locator(".ms-run").first.click()
                pg.wait_for_timeout(600)
                insp = " ".join(pg.inner_text(".ms-insp").split())
                check("$15" in insp, f"{size}: a run opens in the inspector: {insp[:80]!r}")
                pg.screenshot(path=str(OUT / f"studio-runs-{size}.png"))
                # touch sizes on the phone
                if size == "phone":
                    small = pg.evaluate("""()=>[...document.querySelectorAll('.ms button,.ms summary')]
                      .filter(e=>e.offsetParent).map(e=>[e.textContent.trim().slice(0,20),Math.round(e.getBoundingClientRect().height)])
                      .filter(x=>x[1]<44)""")
                    check(not small, f"phone: every control is at least 44px tall: {small[:5]}")
                    wide = pg.evaluate("()=>document.documentElement.scrollWidth")
                    check(wide <= 390, f"phone: no sideways scroll ({wide}px)")
                # back to the list
                pg.click(".ms-back")
                pg.wait_for_selector("#job-new", timeout=10000)
                check(not errs, f"{size}: no page errors: {errs[:2]}")
                ctx.close()
            b.close()
    finally:
        srv.terminate()
        srv.wait(20)
    print("FINDINGS", FINDINGS)


if __name__ == "__main__":
    main()
