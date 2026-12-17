"""Several other selves with backups, live.

    .venv/bin/python packaging/dev/twin-many/run.py OUT_DIR [TREE]

A real `bento serve` on a throwaway home with the agent CLIs this machine has. Settings → Agents
→ Other selves: the first self on Codex with Claude Code as its backup, then
"Add another self" puts a second one on Claude Code. Read back from /api/twin and the address
list. Pictures at 1440x900 and on a 390px phone."""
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
OUT = Path(sys.argv[1] if len(sys.argv) > 1 else "/tmp/twin-many")
OUT.mkdir(parents=True, exist_ok=True)
PY = sys.executable
PORT = 18902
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
        "memory": {"inject_facts": 0, "auto_learn": False}, "browser": {"auto": False}}))
    env = {k: v for k, v in os.environ.items() if "PROXY" not in k.upper() and not k.startswith("AGENTOS_")}
    env.update(AGENTOS_HOME=str(home), AGENTOS_VAULT_KEYRING="0", PYTHONPATH=str(TREE),
               NO_PROXY="127.0.0.1,localhost")
    srv = subprocess.Popen([PY, "-m", "agentos", "serve", "--port", str(PORT)], env=env, cwd=TREE,
                           stdout=open(OUT / "server.log", "w"), stderr=subprocess.STDOUT)
    try:
        assert wait(lambda: call("GET", "/api/platform"), 90), "the server did not come up"
        d = call("GET", "/api/twin")
        free = [c["id"] for c in d["choices"] if not c["why"]]
        print("  CLIs that can be a self here:", free)
        if len(free) < 2:
            print("  needs two agent CLIs installed; stopping")
            return
        r = call("PUT", "/api/twin", {"engine": free[0], "backups": [f"{free[1]}/default"]})
        check(r["selves"][0]["backups"] == [f"{free[1]}/default"], "the first self has a backup")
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
                pg.evaluate("() => placeSettings('agent')()")
                errs = []
                pg.on("pageerror", lambda e: errs.append(str(e)))
                try:
                    pg.wait_for_selector("#s-twin .twin-bk", state="attached", timeout=20000)
                except Exception:
                    print("  s-twin:", pg.evaluate("() => (document.getElementById('s-twin')||{}).innerHTML||'none'")[:600])
                    print("  errors:", errs[:3])
                    raise
                pg.evaluate("() => { const b=document.getElementById('s-twin'); if(typeof setSubReveal==='function') setSubReveal(b) }")
                pg.wait_for_timeout(500)
                if name == "desk":
                    pg.locator("#s-twin .twin-add").click()
                    got = wait(lambda: len(call("GET", "/api/twin")["selves"]) == 2, 10)
                    check(bool(got), "Add another self makes a second self")
                    pg.wait_for_selector("#s-twin .twin-more", timeout=10000)
                pg.locator("#s-twin").scroll_into_view_if_needed()
                pg.wait_for_timeout(700)
                pg.screenshot(path=str(OUT / f"twin-many-{name}.png"))
                ctx.close()
            b.close()
        d = call("GET", "/api/twin")
        names = [s["name"] for s in d["selves"]]
        print("  selves:", names, "|", d["words"])
        addr = [a["name"] for a in call("GET", "/api/chat/addresses").get("agents", [])]
        check(all(n in addr for n in names), "every self can be addressed with @ in chat")
    finally:
        srv.terminate()
        srv.wait(20)
    print("FINDINGS", FINDINGS)


if __name__ == "__main__":
    main()
