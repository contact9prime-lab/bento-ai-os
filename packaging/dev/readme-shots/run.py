"""The README's own pictures, taken again from a running Bento.

    PYTHONPATH=… .venv/bin/python packaging/dev/readme-shots/run.py OUT_DIR [TREE] [--only home,team,office,terminal]

A real `bento serve` on a throwaway home. Three things stand in, and nothing else: a small local server answers as the AI
(the huddle's words), and two one-line programs called `codex` and `agy` answer `--version`, so the pickers list those apps
on a computer that doesn't have them. Every screen is Bento's own. About a minute and a half."""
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
ARGS = [a for a in sys.argv[1:] if not a.startswith("--")]
ONLY = next((a.split("=", 1)[1].split(",") for a in sys.argv if a.startswith("--only=")), ["home", "team", "office", "terminal"])
OUT = Path(ARGS[0] if ARGS else "/tmp/readme-shots").resolve()
TREE = Path(ARGS[1]).resolve() if len(ARGS) > 1 else ROOT
OUT.mkdir(parents=True, exist_ok=True)
PY, PORT, AI = sys.executable, 18931, 18932
BASE = f"http://127.0.0.1:{PORT}"
SAID = {"researcher": "Monthly is the safer start. People leave a list when it feels like noise, and one good letter a month is easy to keep up. Ask readers in the second issue what they want more of.",
        "validator": "I agree with monthly, with one condition: fix the day, so people expect it. Weekly can come once three issues went out on time."}

SPOKE: set = set()


class Brain(http.server.BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def do_GET(self):
        self._json({"data": [{"id": "small-model"}]})

    def _json(self, d):
        b = json.dumps(d).encode()
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(b)))
        self.end_headers()
        self.wfile.write(b)

    def do_POST(self):
        q = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        text = json.dumps(q["messages"])
        who = next((n for n in SAID if f"You are {n}" in text or f"@{n}, it is your turn" in text or f"you are {n}" in text.lower()), "researcher")
        if "@researcher" in str(q["messages"][-1]) and "monthly" in str(q["messages"][-1]).lower() and "safer start" in text:
            who = "validator"
        words = SAID[who] if who not in SPOKE else "PASS"              # one turn each, then they have nothing to add
        SPOKE.add(who)
        time.sleep(9)
        if not q.get("stream"):
            return self._json({"choices": [{"message": {"role": "assistant", "content": words}, "finish_reason": "stop"}]})
        self.send_response(200)
        self.send_header("Content-Type", "text/event-stream")
        self.end_headers()
        for w in words.split(" "):
            self.wfile.write(("data: " + json.dumps({"choices": [{"delta": {"content": w + " "}}]}) + "\n\n").encode())
        self.wfile.write(b'data: {"choices":[{"delta":{},"finish_reason":"stop"}]}\n\ndata: [DONE]\n\n')


SEED = r'''
import json, time
from agentos import brief, config
from agentos.memory import Store
cfg = config.load_config(); st = Store()
from agentos import jobs
jobs.ensure_roster(cfg, st)
for n, m in (("researcher", "antigravity-cli/default"), ("validator", "claude-code/sonnet"), ("writer", "codex/default")):
    d = st.get_subagent(n); d["model"] = m; st.save_subagent(d)
def add(kind, title, body, **kw): brief.add(st, kw.pop("by", "inbox-triage"), "", kind, title, body=body, key=title[:20], **kw)
add("needs_you", "Reply to Dana about the spring order", "Dana asked for the signed copy by Thursday. A reply is ready.", who="Dana, Paper & Co", due="Thu", draft="Hi Dana, here is the signed order. Happy to start Monday.")
add("decide", "Raise the workshop to $29?", "Two studios nearby moved to $29 this month. Most of last month's people said they would stay.", due="Fri", options=["Raise to $29", "Keep $24", "Try it for new people"], by="price-watch")
add("fyi", "A studio nearby changed its price page", "It lists private groups now. Nothing else moved.", by="price-watch")
add("done", "The monthly letter went out", "Sent to 12 people at 07:40.", by="monthly-letter")
'''
UNPIN = '''
from agentos.memory import Store
st = Store()
for n in ("researcher", "validator", "writer"):
    d = st.get_subagent(n); d["model"] = ""; st.save_subagent(d)
'''


def call(path, body=None, method=""):
    r = urllib.request.Request(BASE + path, method=method or ("POST" if body is not None else "GET"), data=None if body is None else json.dumps(body).encode(),
                               headers={"Content-Type": "application/json", "Origin": BASE})
    with urllib.request.build_opener(urllib.request.ProxyHandler({})).open(r, timeout=60) as f:
        return json.loads(f.read())


def up():
    for _ in range(300):
        try:
            return call("/api/platform")
        except Exception:                                                # noqa: BLE001
            time.sleep(0.3)
    raise SystemExit("the server did not come up: " + (OUT / "server.log").read_text()[-800:])


def terminal(env, pg):
    import html
    out = []
    for c in ("team", "brief"):
        r = subprocess.run([PY, "-m", "agentos", c], env=env, cwd=TREE, capture_output=True, text=True, timeout=60)
        out.append(f'<b>$</b> bento {c}\n{html.escape(r.stdout.rstrip())}\n')
    pg.set_content("<style>body{margin:0;background:#17181d;color:#d9dbe3;font:15px/20px 'DejaVu Sans Mono',monospace}pre{margin:0;padding:22px 26px;width:max-content}"
                   "b{color:#8b8cff}</style><pre>" + "\n".join(out) + "</pre>")
    pg.locator("pre").screenshot(path=str(OUT / "readme-terminal.png"))


def main():
    home, bins = OUT / "home", OUT / "bin"
    for d in (home, bins):
        shutil.rmtree(d, ignore_errors=True)
    (home / "work").mkdir(parents=True)
    bins.mkdir()
    for n, v in (("codex", "codex-cli 0.178.0"), ("agy", "1.5.21")):
        (bins / n).write_text(f"#!/bin/sh\necho '{v}'\n")
        (bins / n).chmod(0o755)
    (home / "config.json").write_text(json.dumps({
        "agent_name": "Bento", "setup_complete": True, "permissions_migrated": True, "port": PORT, "autonomy": "balanced", "workspace": str(home / "work"),
        "engine": "aria", "default_model": "custom/small-model", "pricing_skip": ["custom/small-model"], "browser": {"auto": False}, "memory": {"inject_facts": 0, "auto_learn": False},
        "providers": {"custom": {"enabled": True, "base_url": f"http://127.0.0.1:{AI}/v1", "api_key": "", "models": ["small-model"]}},
        "team": {"talk": "matrix"}, "selfcheck": {"on": False}, "suggest": {"on": False}, "next": {"think": False}, "office": {"look": "flat"}}))
    env = {k: v for k, v in os.environ.items() if "PROXY" not in k.upper() and not k.startswith("AGENTOS_") and k != "PYTHONPATH"}
    env.update(AGENTOS_HOME=str(home), AGENTOS_VAULT_KEYRING="0", PYTHONPATH=str(TREE), NO_PROXY="127.0.0.1,localhost", AGENTOS_NO_ACCOUNT_STEP="1",
               PATH=f"{bins}:{os.environ['PATH']}", COLUMNS="100")
    subprocess.run([PY, "-c", SEED], env=env, cwd=TREE, check=True, timeout=60)
    ai = http.server.ThreadingHTTPServer(("127.0.0.1", AI), Brain)
    threading.Thread(target=ai.serve_forever, daemon=True).start()
    srv = subprocess.Popen([PY, "-m", "agentos", "serve", "--port", str(PORT), "--no-browser"], env=env, cwd=TREE, stdout=open(OUT / "server.log", "w"), stderr=subprocess.STDOUT)
    try:
        up()
        from playwright.sync_api import sync_playwright
        with sync_playwright() as p:
            b = p.chromium.launch()
            ctx = b.new_context(viewport={"width": 1440, "height": 900}, reduced_motion="reduce")
            ctx.add_init_script("try{localStorage.setItem('immersive.town','1');localStorage.setItem('avatars.seen','1')}catch(e){}")
            pg = ctx.new_page()

            def fresh(scene):
                nonlocal pg
                pg.goto(BASE + "/")
                pg.wait_for_function("() => typeof openApp === 'function' && typeof setImmersiveScene === 'function'", timeout=40000)
                pg.wait_for_timeout(1500)
                pg.evaluate("()=>{try{obClose()}catch(e){};const w=document.getElementById('ob-wiz');if(w)w.remove()}")
                if scene:
                    pg.evaluate("s=>setImmersiveScene(s)", scene)
                pg.evaluate("()=>document.querySelectorAll('#toasts .toast').forEach(t=>t.remove())")
            if "home" in ONLY:
                fresh("aurora")
                pg.wait_for_timeout(5000)
                pg.screenshot(path=str(OUT / "readme-home.png"))
            if "team" in ONLY:
                fresh("aurora")
                pg.evaluate("() => placeSettings('agent','Models')()")
                pg.wait_for_timeout(6000)
                pg.evaluate("""() => { const w=[...WM.wins.values()].pop(); (w.el||w).style.cssText+=';left:170px;top:44px;width:1100px;height:770px'; }""")
                pg.wait_for_timeout(600)
                pg.evaluate("""() => { const s=[...document.querySelectorAll('select')].find(x=>/Antigravity/.test((x.selectedOptions[0]||{}).textContent||'')); if(s)s.scrollIntoView({block:'center'}) }""")
                pg.wait_for_timeout(700)
                pg.screenshot(path=str(OUT / "readme-team.png"))
            if "terminal" in ONLY:
                terminal(env, pg)
            if "office" in ONLY:
                subprocess.run([PY, "-c", UNPIN], env=env, cwd=TREE, check=True, timeout=60)      # the huddle answers on the stand-in, never on a real AI app
                pg = b.new_context(viewport={"width": 1440, "height": 1200}).new_page()          # tall enough for the whole floor, with motion: walking to the table is the picture
                fresh("aurora")
                pg.evaluate("() => { [...WM.wins.values()].forEach(w => closeWin(w)); openApp('office') }")
                pg.wait_for_timeout(2500)
                pg.evaluate("""() => { const w=[...WM.wins.values()].pop(); (w.el||w).style.cssText+=';left:20px;top:40px;width:1400px;height:1070px'; }""")
                pg.wait_for_timeout(800)
                box = pg.locator(".of-chat textarea").last
                box.click()
                box.fill("@researcher @validator should our newsletter be weekly or monthly?")
                box.press("Enter")
                for i, at in enumerate((6, 7, 6, 7)):
                    pg.wait_for_timeout(at * 1000)
                    pg.evaluate("""() => { let e=document.querySelector('.win canvas'); while(e&&e.scrollHeight<=e.clientHeight+20)e=e.parentElement; if(e)e.scrollTop=9999;
                      document.querySelectorAll('#aibubble').forEach(x=>x.style.visibility='hidden') }""")
                    pg.wait_for_timeout(500)
                    pg.screenshot(path=str(OUT / f"office-{i}.png"))
            b.close()
    finally:
        srv.terminate()
        srv.wait(25)
        ai.shutdown()
    print("done", sorted(x.name for x in OUT.glob("*.png")))


if __name__ == "__main__":
    main()
