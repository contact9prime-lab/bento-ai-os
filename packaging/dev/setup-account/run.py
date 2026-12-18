"""Setup always ends with an account, live.

    .venv/bin/python packaging/dev/setup-account/run.py OUT_DIR [TREE]

A real `bento serve` on a throwaway home with no accounts. One agent is chosen; leaving setup
before the account doesn't finish it (409, and the wizard comes back); the account step can't be
skipped; making the account signs the browser in and setup can finish. Pictures at 1440x900 and on
a 390px phone. TREE is the code to run (a frozen copy)."""
import json
import os
import shutil
import subprocess
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
TREE = Path(sys.argv[2]).resolve() if len(sys.argv) > 2 else ROOT
OUT = Path(sys.argv[1] if len(sys.argv) > 1 else "/tmp/setup-account")
OUT.mkdir(parents=True, exist_ok=True)
PY = sys.executable
PORT = 18911
BASE = f"http://127.0.0.1:{PORT}"
FINDINGS: list[str] = []


def call(method, path, body=None, t=30):
    r = urllib.request.Request(BASE + path, method=method,
                               data=None if body is None else json.dumps(body).encode(),
                               headers={"Content-Type": "application/json", "Origin": BASE})
    try:
        with urllib.request.urlopen(r, timeout=t) as resp:
            return resp.status, json.loads(resp.read() or b"{}")
    except urllib.error.HTTPError as e:
        return e.code, json.loads(e.read() or b"{}")


def wait(fn, t=60.0):
    end = time.time() + t
    while time.time() < end:
        try:
            if fn():
                return True
        except Exception:  # noqa: BLE001
            pass
        time.sleep(0.3)
    return False


def check(ok, words):
    print(("  ok   " if ok else "  FAIL ") + words, flush=True)
    if not ok:
        FINDINGS.append(words)


def main():
    home = OUT / "home"
    shutil.rmtree(home, ignore_errors=True)
    (home / "work").mkdir(parents=True)
    (home / "config.json").write_text(json.dumps({
        "agent_name": "Bento", "setup_complete": False, "permissions_migrated": True, "port": PORT,
        "default_model": "ollama/none", "workspace": str(home / "work"),
        "memory": {"inject_facts": 0, "auto_learn": False}, "browser": {"auto": False}}))
    env = {k: v for k, v in os.environ.items() if "PROXY" not in k.upper() and not k.startswith("AGENTOS_")}
    env.update(AGENTOS_HOME=str(home), AGENTOS_VAULT_KEYRING="0", PYTHONPATH=str(TREE),
               NO_PROXY="127.0.0.1,localhost")
    srv = subprocess.Popen([PY, "-m", "agentos", "serve", "--port", str(PORT), "--no-browser"], env=env, cwd=TREE,
                           stdout=open(OUT / "server.log", "w"), stderr=subprocess.STDOUT)
    try:
        assert wait(lambda: call("GET", "/api/platform")[0] == 200, 90), "the server did not come up"
        code, _ = call("POST", "/api/onboarding/shape", {"shape": "one", "use": "everyone"})
        check(code == 200, "one agent chosen")
        code, d = call("POST", "/api/setup", {})
        check(code == 409 and d.get("needs_account"), f"leaving setup before the account doesn't finish it ({code})")
        code, d = call("POST", "/api/onboarding/skip", {"step": "account"})
        check(code >= 400, f"the account step can't be skipped ({code})")
        from playwright.sync_api import sync_playwright
        with sync_playwright() as p:
            b = p.chromium.launch()
            for name, ctx_args in (("desk", dict(viewport={"width": 1440, "height": 900}, device_scale_factor=2)),
                                   ("phone", dict(viewport={"width": 390, "height": 844}, is_mobile=True,
                                                  has_touch=True, device_scale_factor=3))):
                ctx = b.new_context(reduced_motion="reduce", **ctx_args)
                pg = ctx.new_page()
                pg.goto(BASE + "/")
                pg.wait_for_function("() => typeof obShow === 'function'", timeout=30000)
                pg.wait_for_timeout(2000)
                pg.evaluate("() => obShow({step:'account'})")
                pg.wait_for_selector("#ob-acct-form", timeout=20000)
                pg.wait_for_timeout(800)
                pane = pg.inner_text("#ob-pane, .ob-pane, body")
                check("Make your account" in pane, f"{name}: the step is called Make your account")
                check(pg.locator("#ob-skip").count() == 0, f"{name}: no Skip button on it")
                pg.screenshot(path=str(OUT / f"setup-account-{name}.png"))
                ctx.close()
            ctx = b.new_context(viewport={"width": 1440, "height": 900}, device_scale_factor=2, reduced_motion="reduce")
            pg = ctx.new_page()
            pg.goto(BASE + "/")
            pg.wait_for_function("() => typeof obShow === 'function'", timeout=30000)
            pg.wait_for_timeout(2000)
            pg.evaluate("() => obShow({step:'account'})")
            pg.wait_for_selector("#ob-acct-form", timeout=20000)
            pg.fill("#ob-u-name", "ada")
            pg.fill("#ob-u-disp", "Ada")
            pg.fill("#ob-u-pass", "correct horse battery")
            pg.click("#ob-u-go")
            pg.wait_for_selector(".dlg .dlg-ok", timeout=10000)
            pg.click(".dlg .dlg-ok")
            # the recovery code, shown once
            try:
                pg.wait_for_selector(".seal-dlg .seal-tick input", timeout=8000)
                pg.check(".seal-dlg .seal-tick input")
                pg.click(".seal-dlg .dlg-ok")
            except Exception as e:  # noqa: BLE001
                print("     no recovery code dialog:", e, flush=True)
            # the rail reads the step as done once the wizard refreshes
            try:
                pg.wait_for_function("() => /take me in|Done/i.test((document.querySelector('#ob-leave')||{}).textContent||'')", timeout=8000)
            except Exception:  # noqa: BLE001
                pass
            pg.wait_for_timeout(800)
            users = pg.evaluate("async () => (await (await fetch('/api/users')).json())")
            check(any(u.get("name") == "ada" for u in users.get("users", [])), "the account was made")
            leave = pg.locator("#ob-leave")
            txt = leave.inner_text() if leave.count() else ""
            print("     leave button:", repr(txt), flush=True)
            pg.screenshot(path=str(OUT / "setup-account-done-desk.png"))
            code = pg.evaluate("async () => (await fetch('/api/setup',{method:'POST',headers:{'Content-Type':'application/json'},body:'{}'})).status")
            check(code == 200, f"with the account made, setup finishes ({code})")
            ctx.close()
            b.close()
    finally:
        srv.terminate()
        srv.wait(20)
    print("FINDINGS", FINDINGS)


if __name__ == "__main__":
    main()
