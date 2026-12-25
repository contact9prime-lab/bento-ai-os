"""The Ledger in words, live.

    .venv/bin/python packaging/dev/ledger-words/run.py OUT_DIR [TREE]

A throwaway home is given an app, a chat with a question, a remembered yes for that chat and a
connection the watcher ended, written through the Store as Bento writes them. Then a real
`bento serve` draws Permissions → Ledger. Pictures at 1440x900 and on a 390px phone."""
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
OUT = Path(sys.argv[1] if len(sys.argv) > 1 else "/tmp/ledger-words")
OUT.mkdir(parents=True, exist_ok=True)
PY = sys.executable
PORT = 18901
BASE = f"http://127.0.0.1:{PORT}"
FINDINGS: list[str] = []

SEED = r'''
import sys, time
from agentos.memory import Store
from agentos import config as cfgmod
st = Store(cfgmod.AGENTOS_HOME / "agentos.db")
aid = st.save_app("Tea prices", "", "", "<html><title>Tea prices</title></html>")
cid = st.create_conversation("Tea prices this week")
st.add_message(cid, "user", "Check this week's tea prices and keep them in the app")
st.audit_add(principal_kind="user", principal_id="", surface="gui", action="model.use", resource="model:default",
             effect="allow", rule="default", conversation_id=cid, outcome="ok")
st.add_grant("app", aid, "tool.use", "tool:fetch_url", source="card", note="allowed from an approval card",
             source_ref="conv:" + cid)
st.audit_add(principal_kind="app", principal_id=aid, surface="api", action="tool.use", resource="tool:fetch_url",
             effect="allow", rule="grant", conversation_id=cid, outcome="ok", reason="fetch the tea price page")
st.audit_add(principal_kind="subagent", principal_id="researcher", surface="netwatch", action="net.connect",
             resource="conn:203.0.113.9:443", effect="deny", rule="person", risk="risky",
             reason="not allowed, so the program was ended", conversation_id=cid, outcome="stopped",
             detail="203.0.113.9 tcp pid 4242 (python3)")
print(aid, cid)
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
    print(subprocess.run([PY, "-c", SEED], env=env, cwd=TREE, capture_output=True, text=True, check=True).stdout)
    srv = subprocess.Popen([PY, "-m", "agentos", "serve", "--port", str(PORT)], env=env, cwd=TREE,
                           stdout=open(OUT / "server.log", "w"), stderr=subprocess.STDOUT)
    try:
        assert wait(lambda: call("GET", "/api/platform"), 90), "the server did not come up"
        rows = call("GET", "/api/audit?limit=50")["entries"]
        said = [r.get("said") or {} for r in rows]
        check(any(s.get("who") == "Tea prices (app)" for s in said), "the app is named, not its id")
        check(any((s.get("chat") or {}).get("asked", "").startswith("Check this week") for s in said),
              "a row knows its chat and the question")
        check(any(s.get("for") == "one chat only" for s in said), "a remembered yes says how far it reaches")
        check(any(r.get("action") == "net.connect" and r.get("effect") == "deny" for r in rows),
              "the ended connection is in the ledger")
        check(not any(s.get("where") in ("", None) for s in said), "every row says where it came from")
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
                pg.evaluate("() => openApp('audit')")
                pg.wait_for_selector(".k-log details", timeout=20000)
                pg.wait_for_timeout(800)
                if name == "desk":
                    check("via unknown" not in pg.content(), "no row says via unknown")
                # a line opens on where it came from, with the door to the chat it happened in
                line = pg.locator('.k-log details:has(button:has-text("Open the chat"))').first
                line.locator("summary").click()
                line.locator("button").first.scroll_into_view_if_needed()
                pg.screenshot(path=str(OUT / f"ledger-{name}.png"))
                ctx.close()
            b.close()
    finally:
        srv.terminate()
        srv.wait(20)
    print("FINDINGS", FINDINGS)


if __name__ == "__main__":
    main()
