"""The Missions tab as one list, live.

    .venv/bin/python packaging/dev/missions-list/run.py OUT_DIR [TREE]

A real `bento serve` on a throwaway home with a company (Acme, its Sales desk), a mission from
the catalogue and one written by hand. The Missions tab lists all three, grouped by company,
and Edit on the desk opens the editor with that mission. Pictures at 1440x900 and on a 390px
phone. TREE is the code to run (run it from a frozen copy)."""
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
OUT = Path(sys.argv[1] if len(sys.argv) > 1 else "/tmp/missions-list")
OUT.mkdir(parents=True, exist_ok=True)
PY = sys.executable
PORT = 18897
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


def main():
    home = OUT / "home"
    shutil.rmtree(home, ignore_errors=True)
    (home / "work").mkdir(parents=True)
    (home / "config.json").write_text(json.dumps({
        "agent_name": "Bento", "setup_complete": True, "permissions_migrated": True, "port": PORT,
        "autonomy": "balanced", "workspace": str(home / "work"),
        "memory": {"inject_facts": 0, "auto_learn": False}, "browser": {"auto": False},
        "company": {"id": "c1", "name": "Acme", "about": "We sell tea."},
        "office": {"departments": [{"name": "Sales", "desk": "sales-desk", "members": ["researcher"],
                                    "lead": "researcher"}]}}))
    env = {k: v for k, v in os.environ.items() if "PROXY" not in k.upper() and not k.startswith("AGENTOS_")}
    env.update(AGENTOS_HOME=str(home), AGENTOS_VAULT_KEYRING="0", PYTHONPATH=str(TREE),
               NO_PROXY="127.0.0.1,localhost")
    srv = subprocess.Popen([PY, "-m", "agentos", "serve", "--port", str(PORT)], env=env, cwd=TREE,
                           stdout=open(OUT / "server.log", "w"), stderr=subprocess.STDOUT)
    try:
        assert wait(lambda: call("GET", "/api/platform"), 90), "the server did not come up"
        call("POST", "/api/flows", {"name": "sales-desk", "description": "Sales desk",
                                    "mission": "Work the Sales department's tasks.",
                                    "roster": ["researcher"], "permissions": {}, "enabled": 0})
        call("POST", "/api/flows", {"name": "weekly-tidy", "description": "Tidy the shared folder",
                                    "mission": "Every Friday list what is new in the shared folder.",
                                    "roster": ["researcher"], "permissions": {}, "enabled": 0})
        call("POST", "/api/jobs", {"recipe": "morning-brief", "answers": {"topics": "tea prices"}})
        rows = call("GET", "/api/jobs")["installed"]
        kinds = {r["name"]: (r.get("kind"), r.get("company")) for r in rows}
        print("  rows:", kinds)
        check(kinds.get("sales-desk") == ("desk", "Acme"), "the desk is listed as Acme's desk")
        check(kinds.get("weekly-tidy", ("", ""))[0] == "flow", "a flow made by hand is listed")
        check(any(k == "mission" for k, _ in kinds.values()), "the catalogue's mission is listed")
        from playwright.sync_api import sync_playwright
        with sync_playwright() as p:
            b = p.chromium.launch()
            for size, name in (({"width": 1440, "height": 900}, "desk"), ({"width": 390, "height": 844}, "phone")):
                kw = dict(viewport=size, reduced_motion="reduce")
                kw.update({"is_mobile": True, "has_touch": True, "device_scale_factor": 3} if name == "phone"
                          else {"device_scale_factor": 2})
                ctx = b.new_context(**kw)
                pg = ctx.new_page()
                pg.goto(BASE + "/")
                pg.wait_for_function("() => typeof openApp === 'function'", timeout=30000)
                pg.wait_for_timeout(1500)
                pg.evaluate("()=>{try{obClose()}catch(e){};const w=document.getElementById('ob-wiz');if(w)w.remove()}")
                pg.evaluate("() => openApp('jobs')")
                pg.wait_for_selector(".job-co h4", timeout=20000)
                heads = pg.locator(".job-co h4").all_inner_texts()
                print("  groups:", heads)
                check(len(heads) == 2 and heads[0].startswith("Acme"), "grouped by company, the open one first")
                pg.wait_for_timeout(500)
                pg.screenshot(path=str(OUT / f"missions-list-{name}.png"))
                pg.screenshot(path=str(OUT / f"missions-list-full-{name}.png"), full_page=True)
                # two views: the list holds nothing for making a new one (reported as "scattered,
                # things in the bottom"), and ＋ New mission opens the way to make one
                check(pg.locator(".job-catalogue, #job-ai-in").count() == 0,
                      f"{name}: Your missions has no catalogue or draft box under it")
                if pg.locator("#job-new").count() == 0:
                    FINDINGS.append(f"{name}: no ＋ New mission button")
                    ctx.close()
                    continue
                pg.click("#job-new")
                pg.wait_for_selector(".job-new #job-ai-in", timeout=10000)
                check(pg.locator(".job-row").count() == 0, f"{name}: New mission shows no list")
                check(pg.locator(".job-catalogue .job-card").count() > 0, f"{name}: New mission has the catalogue")
                pg.wait_for_timeout(400)
                pg.screenshot(path=str(OUT / f"missions-new-{name}.png"))
                pg.click("#job-back")
                pg.wait_for_selector("#job-new", timeout=10000)
                check(pg.locator(".job-row").count() >= 3, f"{name}: ← Your missions comes back to the list")
                if name == "desk":
                    pg.locator(".job-row", has_text="morning").first.locator("button", has_text="Open").click()
                    pg.wait_for_selector(".ms .ms-flow", timeout=15000)
                    pg.wait_for_timeout(500)
                    pg.screenshot(path=str(OUT / "missions-details-desk.png"))
                    pg.click(".ms-back")
                    pg.wait_for_selector("#job-new", timeout=10000)
                    row = pg.locator(".job-row", has_text="sales-desk")
                    row.locator("button", has_text="Edit").click()
                    got = wait(lambda: pg.evaluate("() => (typeof FLW!=='undefined'&&FLW&&FLW.d&&FLW.d.name)||''"), 10)
                    check(got == "sales-desk", "Edit opens the editor on that mission")
                    pg.wait_for_timeout(800)
                    pg.screenshot(path=str(OUT / "missions-edit-desk.png"))
                ctx.close()
            b.close()
    finally:
        srv.terminate()
        srv.wait(20)
    print("FINDINGS", FINDINGS)


if __name__ == "__main__":
    main()
