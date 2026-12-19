"""A flow built in Bento, with browser steps recorded into it, live.

    .venv/bin/python packaging/dev/flow-builder/run.py OUT_DIR [TREE]

A real `bento serve` on a throwaway home. On the Missions tab: name a new flow, add a code step,
then "Record browser steps here" opens the Web window, an address typed there is recorded, and
"Stop and keep" puts it into the flow at the place chosen. Then the flow's X-ray. Pictures at
1440x900 and on a 390px phone. TREE is the code to run (run it from a frozen copy)."""
import http.server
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
OUT = Path(sys.argv[1] if len(sys.argv) > 1 else "/tmp/flow-builder")
OUT.mkdir(parents=True, exist_ok=True)
PY = sys.executable
PORT = 18896
BASE = f"http://127.0.0.1:{PORT}"
FINDINGS: list[str] = []


class Site(http.server.BaseHTTPRequestHandler):
    def do_GET(self):
        self.send_response(200)
        self.send_header("Content-Type", "text/html")
        self.end_headers()
        self.wfile.write(b"<!doctype html><title>Orders</title><h1>Today's orders</h1><p>12 open</p>")

    def log_message(self, *a):
        pass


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


def main():
    site = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Site)
    threading.Thread(target=site.serve_forever, daemon=True).start()
    site_url = f"http://127.0.0.1:{site.server_address[1]}/orders"
    home = OUT / "home"
    shutil.rmtree(home, ignore_errors=True)
    (home / "work").mkdir(parents=True)
    (home / "config.json").write_text(json.dumps({
        "agent_name": "Bento", "setup_complete": True, "permissions_migrated": True, "port": PORT,
        "autonomy": "balanced", "workspace": str(home / "work"),
        "memory": {"inject_facts": 0, "auto_learn": False}, "browser": {"auto": False}}))
    env = {k: v for k, v in os.environ.items() if "PROXY" not in k.upper() and not k.startswith("AGENTOS_")}
    env.update(AGENTOS_HOME=str(home), AGENTOS_VAULT_KEYRING="0", PYTHONPATH=str(TREE),
               NO_PROXY="127.0.0.1,localhost",
               AGENTOS_CHROMIUM="/opt/pw-browsers/chromium-1243/chrome-linux64/chrome")
    srv = subprocess.Popen([PY, "-m", "agentos", "serve", "--port", str(PORT)], env=env, cwd=TREE,
                           stdout=open(OUT / "server.log", "w"), stderr=subprocess.STDOUT)
    try:
        assert wait(lambda: call("GET", "/api/platform"), 90), "the server did not come up"
        from playwright.sync_api import sync_playwright
        with sync_playwright() as p:
            b = p.chromium.launch()
            ctx = b.new_context(viewport={"width": 1440, "height": 900}, device_scale_factor=2,
                                reduced_motion="reduce")
            pg = ctx.new_page()
            pg.goto(BASE + "/")
            pg.wait_for_function("() => typeof openApp === 'function'", timeout=30000)
            pg.wait_for_timeout(1500)
            pg.evaluate("()=>{try{obClose()}catch(e){};const w=document.getElementById('ob-wiz');if(w)w.remove()}")
            pg.evaluate("() => {JOBS.tab='flows';openApp('jobs');refreshApp('jobs')}")
            pg.wait_for_selector(".job-flows .job-flow-name", timeout=20000)
            pg.locator(".job-flows").scroll_into_view_if_needed()
            pg.screenshot(path=str(OUT / "flows-empty-desk.png"))
            pg.fill(".job-flows .job-flow-name", "Morning orders")
            pg.click(".job-flows .job-flow-go")
            got = wait(lambda: next((r for r in call("GET", "/api/recordings")["recordings"]
                                     if r["name"] == "Morning orders"), None), 15)
            check(bool(got) and got["count"] == 0, "a flow is made in Bento with no steps")
            row = pg.locator(".job-flows .rcd-row", has_text="Morning orders")
            row.wait_for(timeout=10000)
            if row.locator(".rcd-add").count() == 0:
                row.locator(".rcd-steps").click()
            row.locator(".rcd-add select").first.select_option("code")
            row.locator(".rcd-addf textarea").fill("print(12)")
            row.locator(".rcd-add button.pact").click()
            check(bool(wait(lambda: next(r for r in call("GET", "/api/recordings")["recordings"]
                                         if r["name"] == "Morning orders")["count"] == 1, 10)),
                  "a code step is its first step")
            pg.wait_for_timeout(800)
            row = pg.locator(".job-flows .rcd-row", has_text="Morning orders")
            if row.locator(".rcd-add").count() == 0:
                row.locator(".rcd-steps").click()
            row.locator(".rcd-add select").nth(1).select_option("0")       # before step 1
            row.scroll_into_view_if_needed()
            pg.screenshot(path=str(OUT / "flow-steps-desk.png"))
            row.locator(".rcd-here").click()
            pg.wait_for_selector(".bw-recbar:not([hidden])", timeout=30000)
            bar = pg.inner_text(".bw-recbar")
            check("Recording into “Morning orders”" in bar, "the Web window says where the steps go")
            addr = pg.locator(".win .bw-url, .win input.bw-addr, .win .bw-bar input").first
            addr.fill(site_url)
            addr.press("Enter")
            pg.wait_for_timeout(3000)
            pg.screenshot(path=str(OUT / "recording-into-desk.png"))
            pg.click(".bw-recbar .rcd-keep")
            ok = wait(lambda: next(r for r in call("GET", "/api/recordings")["recordings"]
                                   if r["name"] == "Morning orders")["count"] >= 2, 15)
            fl = next(r for r in call("GET", "/api/recordings")["recordings"] if r["name"] == "Morning orders")
            print("  steps:", fl["steps"])
            check(bool(ok) and fl["steps"][0].startswith("Open") and "Run code" in fl["steps"][-1],
                  "the browser step went in before the code step")
            xr = call("GET", f"/api/stage/xray?recording={fl['id']}")
            words = json.dumps(xr)
            check("127.0.0.1" in words and "Run code" in words, "the X-ray draws both kinds of step")
            pg.evaluate("id => stageXray({recording:id}, 'X-ray · Morning orders')", fl["id"])
            pg.wait_for_timeout(4000)
            pg.screenshot(path=str(OUT / "flow-xray-desk.png"))
            ctx.close()
            ctx = b.new_context(viewport={"width": 390, "height": 844}, is_mobile=True, has_touch=True,
                                device_scale_factor=3, reduced_motion="reduce")
            pg = ctx.new_page()
            pg.goto(BASE + "/")
            pg.wait_for_function("() => typeof openApp === 'function'", timeout=30000)
            pg.wait_for_timeout(1500)
            pg.evaluate("()=>{try{obClose()}catch(e){};const w=document.getElementById('ob-wiz');if(w)w.remove()}")
            pg.evaluate("() => {JOBS.tab='flows';openApp('jobs');refreshApp('jobs')}")
            pg.wait_for_selector(".job-flows .rcd-row", timeout=20000)
            pg.locator(".job-flows").scroll_into_view_if_needed()
            pg.wait_for_timeout(600)
            pg.screenshot(path=str(OUT / "flows-phone.png"))
            ctx.close()
            b.close()
    finally:
        srv.terminate()
        srv.wait(20)
        site.shutdown()
    print("FINDINGS", FINDINGS)


if __name__ == "__main__":
    main()
