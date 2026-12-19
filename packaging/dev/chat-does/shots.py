"""Pictures of the one on-screen change: a weekdays schedule in Missions → Schedule.

    python packaging/dev/chat-does/shots.py OUT_DIR

A real server on a throwaway home (no brain needed), one schedule made through the same route
the Schedule form uses, then Missions opened at 1440x900 and on a 390px phone.
"""
import json
import os
import pathlib
import shutil
import subprocess
import sys
import time
import urllib.request

ROOT = pathlib.Path(os.getcwd())
OUT = pathlib.Path(sys.argv[1] if len(sys.argv) > 1 else "/tmp/chat-does-shots")
OUT.mkdir(parents=True, exist_ok=True)
PORT = 8679
HOME = OUT / "home"
BASE = f"http://127.0.0.1:{PORT}"


def post(path, body):
    req = urllib.request.Request(BASE + path, data=json.dumps(body).encode(),
                                 headers={"content-type": "application/json"}, method="POST")
    return json.loads(urllib.request.urlopen(req, timeout=30).read() or b"{}")


shutil.rmtree(HOME, ignore_errors=True)
(HOME / "work").mkdir(parents=True)
(HOME / "config.json").write_text(json.dumps({
    "agent_name": "Bento", "setup_complete": True, "permissions_migrated": True, "port": PORT,
    "workspace": str(HOME / "work"), "browser": {"auto": False},
    "selfcheck": {"on": False}, "suggest": {"on": False}}))
env = dict(os.environ, AGENTOS_HOME=str(HOME), AGENTOS_VAULT_KEYRING="0", AGENTOS_NO_ACCOUNT_STEP="1")
srv = subprocess.Popen([sys.executable, "-m", "agentos", "serve", "--port", str(PORT), "--no-browser",
                        "--if-running", "fail"], env=env, cwd=ROOT,
                       stdout=open(OUT / "server.log", "w"), stderr=subprocess.STDOUT)
try:
    for _ in range(120):
        try:
            urllib.request.urlopen(BASE + "/api/platform", timeout=2)
            break
        except Exception:                                             # noqa: BLE001
            time.sleep(0.5)
    print(post("/api/tasks", {"prompt": "Remind me to check the backups", "schedule_type": "weekdays",
                              "at_time": "09:00"}).get("message") or "made")
    post("/api/tasks", {"prompt": "Summarise yesterday's sales", "schedule_type": "daily", "at_time": "08:30"})

    from playwright.sync_api import sync_playwright
    with sync_playwright() as p:
        b = p.chromium.launch()
        for name, opts in (("desktop", {"viewport": {"width": 1440, "height": 900}, "device_scale_factor": 2}),
                           ("phone", {**p.devices["iPhone 13"], "viewport": {"width": 390, "height": 844}})):
            pg = b.new_page(**opts, reduced_motion="reduce")
            pg.goto(BASE + "/")
            pg.wait_for_function("() => typeof openApp === 'function'")
            pg.wait_for_timeout(1500)
            pg.evaluate("() => { try { obClose(); } catch (e) {} try { obCloseApp(); } catch (e) {} }")
            pg.wait_for_timeout(600)
            pg.evaluate("() => { openApp('tasks'); }")
            pg.wait_for_timeout(2500)
            if name == "desktop":
                pg.evaluate("() => { try { toggleMax(WM.wins.get('jobs') || [...WM.wins.values()].pop()); } catch (e) {} }")
                pg.wait_for_timeout(800)
            # the schedule rows are below the missions: bring the weekdays one into view
            pg.evaluate("() => { const e = [...document.querySelectorAll('.sub')].find(x => /weekday/.test(x.textContent));"
                        " if (e) e.closest('.item, .row, div').scrollIntoView({block: 'center'}); }")
            pg.wait_for_timeout(600)
            words = pg.evaluate("() => [...document.querySelectorAll('.sub')].map(e => e.textContent)"
                                ".filter(t => /weekday|daily/.test(t))")
            print(name, words)
            pg.screenshot(path=str(OUT / f"schedule-weekdays-{name}.png"))
            pg.close()
        b.close()
finally:
    srv.terminate()
    srv.wait(15)
