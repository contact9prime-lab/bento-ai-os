"""App Studio's start page and its change box, live.

    .venv/bin/python packaging/dev/studio-start/run.py OUT_DIR [TREE] [TAG]

A real `bento serve` on a throwaway home with three apps. Pictures of App Studio with no app
picked (the start page) and with one open (the editor and its change box), at 1440x900 and on a
390px phone. TAG goes into the file names (before/after). TREE is the code to run."""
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
OUT = Path(sys.argv[1] if len(sys.argv) > 1 else "/tmp/studio-start")
TAG = sys.argv[3] if len(sys.argv) > 3 else "after"
OUT.mkdir(parents=True, exist_ok=True)
PY = sys.executable
PORT = 18898
BASE = f"http://127.0.0.1:{PORT}"
FINDINGS: list[str] = []

APP = """<!doctype html><html><head><meta charset="utf-8"><title>{n}</title>
<style>body{{font-family:system-ui;margin:0;padding:24px;background:{bg};color:#1b1b1f}}
h1{{font-size:22px;margin:0 0 12px}}.card{{background:#fff;border-radius:12px;padding:16px;margin:8px 0;box-shadow:0 1px 3px #0002}}</style>
</head><body><h1>{n}</h1><div class="card">{line}</div><div class="card">Last updated today</div></body></html>"""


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
    home = OUT / f"home-{TAG}"
    shutil.rmtree(home, ignore_errors=True)
    (home / "work").mkdir(parents=True)
    (home / "config.json").write_text(json.dumps({
        "agent_name": "Bento", "setup_complete": True, "permissions_migrated": True, "port": PORT,
        "autonomy": "balanced", "workspace": str(home / "work"),
        "memory": {"inject_facts": 0, "auto_learn": False}, "browser": {"auto": False}}))
    env = {k: v for k, v in os.environ.items() if "PROXY" not in k.upper() and not k.startswith("AGENTOS_")}
    env.update(AGENTOS_HOME=str(home), AGENTOS_VAULT_KEYRING="0", PYTHONPATH=str(TREE),
               NO_PROXY="127.0.0.1,localhost")
    srv = subprocess.Popen([PY, "-m", "agentos", "serve", "--port", str(PORT)], env=env, cwd=TREE,
                           stdout=open(OUT / f"server-{TAG}.log", "w"), stderr=subprocess.STDOUT)
    try:
        assert wait(lambda: call("GET", "/api/platform"), 90), "the server did not come up"
        ids = []
        for n, bg, line in (("Pomodoro", "#fde8e4", "25:00 focus"), ("Tea prices", "#e7f3ea", "Assam 4.2 a kilo"),
                            ("Reading list", "#e8eefc", "3 books this month")):
            a = call("POST", "/api/apps/new", {"name": n})
            src = call("GET", f"/api/apps/{a['id']}/source")
            call("PUT", f"/api/apps/{a['id']}/source", {"html": APP.format(n=n, bg=bg, line=line),
                                                        "base": src.get("version")})
            ids.append(a["id"])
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
                pg.evaluate("() => { STUDIO.sel=''; openApp('studio') }")
                pg.wait_for_timeout(2500)
                if name == "desk":
                    pg.evaluate("() => { const w=[...WM.wins.values?WM.wins.values():WM.wins].find(x=>x.app==='studio'); if(w&&!w.max) toggleMax(w) }")
                    pg.wait_for_timeout(800)
                pg.screenshot(path=str(OUT / f"studio-start-{name}-{TAG}.png"))
                start = pg.locator("[data-apps] .k-card")
                if TAG == "after":
                    check(start.count() == 3, f"the start page shows every app ({name})")
                    start.first.get_by_role('button', name='Edit').click()
                else:
                    pg.evaluate("id => studioSelect(id)", ids[0])
                pg.wait_for_timeout(2500)
                pg.screenshot(path=str(OUT / f"studio-app-{name}-{TAG}.png"))
                got = pg.evaluate("() => { const s=document.querySelector('#st-model'), i=document.querySelector('#st-prompt');"
                                  " const c=getComputedStyle(s); return [s.offsetWidth, i.offsetWidth, c.maxWidth, c.flex,"
                                  " document.querySelector('.stide-wrap').offsetWidth] }")
                print("  change box (model, text, max, flex, studio):", got)
                if name == "desk" and TAG == "after":
                    check(got[0] <= 200 and got[1] > got[0], "the change box is wider than the model picker")
                ctx.close()
            b.close()
    finally:
        srv.terminate()
        srv.wait(20)
    print("FINDINGS", FINDINGS)


if __name__ == "__main__":
    main()
