"""Oversight → Exposure's "This computer only", live.

    .venv/bin/python packaging/dev/exposure-doors/run.py OUT_DIR [TREE]

A real `bento serve` on a throwaway home with the linked-teams listener on (every network). The
Exposure tab offers "This computer only" on that row; pressing it (and saying yes) moves the
listener to 127.0.0.1, read back from the server's own sockets. Then "Let the network reach it"
puts it back. Pictures at 1440x900 and on a 390px phone."""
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
OUT = Path(sys.argv[1] if len(sys.argv) > 1 else "/tmp/exposure-doors")
OUT.mkdir(parents=True, exist_ok=True)
PY = sys.executable
PORT = 18899
TEAM = 18900
BASE = f"http://127.0.0.1:{PORT}"
FINDINGS: list[str] = []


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


def team_row():
    ports = call("GET", "/api/oversight")["exposure"]["ports"]["ports"]
    return next((p for p in ports if p["port"] == TEAM), None)


# the linked-teams port in Exposure, and the button that moves it to this computer only
ROW = f'.k-row:has-text("{TEAM}") button'


def main():
    home = OUT / "home"
    shutil.rmtree(home, ignore_errors=True)
    (home / "work").mkdir(parents=True)
    (home / "config.json").write_text(json.dumps({
        "agent_name": "Bento", "setup_complete": True, "permissions_migrated": True, "port": PORT,
        "autonomy": "balanced", "workspace": str(home / "work"), "team": {"listen": True, "link_port": TEAM},
        "memory": {"inject_facts": 0, "auto_learn": False}, "browser": {"auto": False}}))
    env = {k: v for k, v in os.environ.items() if "PROXY" not in k.upper() and not k.startswith("AGENTOS_")}
    env.update(AGENTOS_HOME=str(home), AGENTOS_VAULT_KEYRING="0", PYTHONPATH=str(TREE),
               NO_PROXY="127.0.0.1,localhost")
    srv = subprocess.Popen([PY, "-m", "agentos", "serve", "--port", str(PORT)], env=env, cwd=TREE,
                           stdout=open(OUT / "server.log", "w"), stderr=subprocess.STDOUT)
    try:
        assert wait(lambda: call("GET", "/api/platform"), 90), "the server did not come up"
        r = wait(team_row, 30)
        print("  team row:", r)
        check(bool(r) and r["scope"] == "network" and (r.get("fix") or {}).get("to") == "local",
              "the linked-teams port is on every network and offers This computer only")
        from playwright.sync_api import sync_playwright
        with sync_playwright() as p:
            b = p.chromium.launch()
            ctx = b.new_context(viewport={"width": 1440, "height": 900}, device_scale_factor=2, reduced_motion="reduce")
            pg = ctx.new_page()
            pg.goto(BASE + "/")
            pg.wait_for_function("() => typeof openApp === 'function'", timeout=30000)
            pg.wait_for_timeout(1500)
            pg.evaluate("()=>{try{obClose()}catch(e){};const w=document.getElementById('ob-wiz');if(w)w.remove()}")
            pg.evaluate("() => { OVERSIGHT.tab='exposure'; openApp('oversight') }")
            pg.wait_for_selector(ROW, timeout=20000)
            pg.wait_for_timeout(600)
            pg.screenshot(path=str(OUT / "exposure-before-desk.png"))
            pg.locator(ROW).last.click()
            pg.wait_for_timeout(500)
            pg.screenshot(path=str(OUT / "exposure-confirm-desk.png"))
            pg.locator(".dlg-ok").last.click()
            got = wait(lambda: (team_row() or {}).get("scope") == "this computer", 15)
            check(bool(got), "after the yes, the port is on this computer only (read from the sockets)")
            pg.wait_for_timeout(1500)
            pg.screenshot(path=str(OUT / "exposure-after-desk.png"))
            r = team_row()
            check((r.get("fix") or {}).get("to") == "network", "and the way back is offered")
            led = call("GET", "/api/audit?limit=20")
            rows = led.get("entries") or led.get("rows") or []
            check(any(x.get("action") == "exposure.write" for x in rows), "the change is a ledger row")
            ctx.close()
            ctx = b.new_context(viewport={"width": 390, "height": 844}, is_mobile=True, has_touch=True,
                                device_scale_factor=3, reduced_motion="reduce")
            pg = ctx.new_page()
            pg.goto(BASE + "/")
            pg.wait_for_function("() => typeof openApp === 'function'", timeout=30000)
            pg.wait_for_timeout(1500)
            pg.evaluate("()=>{try{obClose()}catch(e){};const w=document.getElementById('ob-wiz');if(w)w.remove()}")
            pg.evaluate("() => { OVERSIGHT.tab='exposure'; openApp('oversight') }")
            pg.wait_for_selector(f'.k-row:has-text("{TEAM}")', timeout=20000)
            pg.wait_for_timeout(600)
            pg.screenshot(path=str(OUT / "exposure-phone.png"))
            ctx.close()
            b.close()
        call("PUT", "/api/oversight/exposure", {"kind": "team", "to": "network"})
        check(bool(wait(lambda: (team_row() or {}).get("scope") == "network", 15)), "back on the network")
    finally:
        srv.terminate()
        srv.wait(20)
    print("FINDINGS", FINDINGS)


if __name__ == "__main__":
    main()
