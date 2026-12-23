"""Setup starts with an account, live.

    .venv/bin/python packaging/dev/setup-account/run.py OUT_DIR [TREE]

Two real `bento serve`s on throwaway homes with no accounts. A new machine: the wizard opens by
itself on Make your account, every other step waits on it, there is no Finish later, the step can't
be skipped and setup can't be marked done (409); making the account signs the browser in, an admin,
and Finish later appears. An older machine that finished setup with no account: the page opens setup
on the account step alone and the server's start line says so. Pictures at 1440x900 and on a 390px
phone. TREE is the code to run (a frozen copy)."""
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
PY = os.environ.get("BENTO_PY", sys.executable)      # Bento's own Python; this one has Playwright
PORT = 18911
BASE = f"http://127.0.0.1:{PORT}"
TREE_ENV = {}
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


def serve(home: Path, cfg: dict):
    shutil.rmtree(home, ignore_errors=True)
    (home / "work").mkdir(parents=True)
    (home / "config.json").write_text(json.dumps({
        "agent_name": "Bento", "permissions_migrated": True, "port": PORT,
        "default_model": "ollama/none", "workspace": str(home / "work"),
        "memory": {"inject_facts": 0, "auto_learn": False}, "browser": {"auto": False}, **cfg}))
    env = {k: v for k, v in os.environ.items() if "PROXY" not in k.upper() and not k.startswith("AGENTOS_")}
    env.update(AGENTOS_HOME=str(home), AGENTOS_VAULT_KEYRING="0", PYTHONPATH=str(TREE),
               NO_PROXY="127.0.0.1,localhost")
    log = home.parent / f"{home.name}.log"
    srv = subprocess.Popen([PY, "-m", "agentos", "serve", "--port", str(PORT), "--no-browser"], env=env, cwd=TREE,
                           stdout=open(log, "w"), stderr=subprocess.STDOUT)
    assert wait(lambda: call("GET", "/api/platform")[0] == 200, 90), "the server did not come up"
    return srv, log


def opened(b, ctx_args):
    ctx = b.new_context(reduced_motion="reduce", **ctx_args)
    pg = ctx.new_page()
    pg.goto(BASE + "/")
    # the wizard opens by itself: nobody calls obShow
    pg.wait_for_selector("#ob-u-pass", timeout=20000)
    pg.wait_for_timeout(1200)
    return ctx, pg


DESK = dict(viewport={"width": 1440, "height": 900}, device_scale_factor=2)
PHONE = dict(viewport={"width": 390, "height": 844}, is_mobile=True, has_touch=True, device_scale_factor=3)


def main():
    from playwright.sync_api import sync_playwright
    # ---- a new machine ----
    srv, log = serve(OUT / "home", {"setup_complete": False})
    try:
        code, d = call("GET", "/api/setup")
        check(d.get("first_run") and d.get("needs_account"), "a new machine opens setup and needs an account")
        code, d = call("GET", "/api/onboarding")
        ids = [s["id"] for s in d.get("steps", [])]
        check(ids[:1] == ["account"] and d.get("next") == "account", f"the account is the first step ({ids})")
        code, d = call("GET", "/api/onboarding")
        waiting = [s["id"] for s in d.get("steps", []) if s["id"] != "account" and "account" in s.get("blocked", [])]
        check(len(waiting) == len(d.get("steps", [])) - 1, f"every other step waits on the account ({len(waiting)})")
        code, d = call("POST", "/api/setup", {})
        check(code == 409 and d.get("needs_account"), f"setup can't be marked done before the account ({code})")
        code, d = call("POST", "/api/onboarding/skip", {"step": "account"})
        check(code >= 400, f"the account step can't be skipped ({code})")
        with sync_playwright() as p:
            b = p.chromium.launch()
            for name, args in (("desk", DESK), ("phone", PHONE)):
                ctx, pg = opened(b, args)
                pane = pg.inner_text("body")
                check("Make your account" in pane, f"{name}: setup opened on Make your account")
                check(pg.locator("#ob-skip").count() == 0, f"{name}: no Skip button on it")
                check("Finish later" not in pane, f"{name}: no Finish later before the account")
                check(pg.locator(".ob1-top li").count() == 3, f"{name}: three questions across the top")
                pg.screenshot(path=str(OUT / f"setup-account-{name}.png"))
                ctx.close()
            ctx, pg = opened(b, DESK)
            pg.fill("#ob-u-disp", "Ada")
            pg.fill("#ob-u-pass", "correct horse battery")
            pg.click("#ob-u-go")
            try:                                        # the recovery code, shown once
                pg.wait_for_selector(".seal-dlg .seal-tick input", timeout=8000)
                pg.check(".seal-dlg .seal-tick input")
                pg.click(".seal-dlg .dlg-ok")
            except Exception as e:  # noqa: BLE001
                print("     no recovery code dialog:", e, flush=True)
            ok = wait(lambda: "Finish later" in pg.inner_text("#ob-wiz"), 15)
            check(ok, "Finish later appears once the account exists")
            pg.wait_for_timeout(800)
            users = pg.evaluate("async () => (await (await fetch('/api/users')).json())")
            mine = [u for u in users.get("users", []) if u.get("name") == "ada"]
            check(bool(mine) and mine[0].get("role") == "admin", "the account was made, an admin")
            # the last question, with an answer somebody would type, at both sizes
            for name, args in (("desk", DESK), ("phone", PHONE)):
                pg.set_viewport_size(args["viewport"])
                pg.evaluate("()=>obShow({step:'outcome'}).then(()=>obRender())")
                pg.wait_for_selector("#ob-outcome textarea", timeout=15000)
                pg.fill("#ob-outcome textarea", "something that tracks what I spend")
                pg.wait_for_timeout(1500)
                edge = pg.evaluate("()=>Math.max(...[...document.querySelectorAll('.ob1-bar button')].map(b=>b.getBoundingClientRect().right))")
                check(edge <= args["viewport"]["width"] and pg.evaluate(
                    "()=>{const b=[...document.querySelectorAll('.ob1-bar button')].map(x=>x.getBoundingClientRect());"
                    "return b.every((r,i)=>!i||r.left>=b[i-1].right-1)}"), f"{name}: Finish later is beside the steps and on the screen")
                pg.screenshot(path=str(OUT / f"setup-outcome-{name}.png"))
            pg.set_viewport_size(DESK["viewport"])
            code = pg.evaluate("async () => (await fetch('/api/setup',{method:'POST',headers:{'Content-Type':'application/json'},body:'{}'})).status")
            check(code == 200, f"with the account made, setup can be finished ({code})")
            ctx.close()
            b.close()
    finally:
        srv.terminate()
        srv.wait(20)
    # ---- an older machine that finished setup with no account ----
    srv, log = serve(OUT / "older", {"setup_complete": True, "onboarding": {"shape": "one", "use": "everyone"}})
    try:
        code, d = call("GET", "/api/setup")
        check(d.get("first_run") and d.get("needs_account"), "an older machine with no account opens setup")
        time.sleep(1)
        said = log.read_text()
        check("no account yet" in said, "the server's start line says it has no account")
        (OUT / "older-banner.txt").write_text("\n".join(l for l in said.splitlines() if "▲" in l or "bento setup" in l
                                                         or "address above" in l))
        with sync_playwright() as p:
            b = p.chromium.launch()
            ctx, pg = opened(b, DESK)
            check("password" in pg.inner_text("#ob-wiz").lower(), "it asks for the account and nothing before it")
            ctx.close()
            b.close()
    finally:
        srv.terminate()
        srv.wait(20)
    print("FINDINGS", FINDINGS)


if __name__ == "__main__":
    main()
