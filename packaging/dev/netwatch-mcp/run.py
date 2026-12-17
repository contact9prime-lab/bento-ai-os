"""MCP programs that connect somewhere at every start, on a real server: what happens after a
restart with nobody there, and is the person asked once or again and again?

    .venv/bin/python packaging/dev/netwatch-mcp/run.py OUT_DIR [TREE]

Reported with a screenshot of "Security: A program Bento started was ended for connecting
somewhere nobody allowed (filesystem)": "I don't know why the bottom popup comes in time and
again", and then "when Bento restarts why does it lose all the MCP connections".

Two stand-in tool servers ("filesystem" and "notes") open a connection when they start, as `npx`
does to the npm registry, and then serve over stdio. The run:

  A. starts the server with nobody at a screen and waits past the question's time: are the
     programs ended (before) or still waiting for somebody (after)?
  B. opens a page: the card is there. "filesystem" is allowed for good.
  C. with the page open, saves the notes server's settings three times and lets its question run
     out: how often is each program started, how many alerts are raised?
  D. allows the notes connection in Oversight, Connections.
  E. restarts the server with nobody there: do both connect without a question?

TREE is the code to run (this checkout by default; a copy of master gives the "before" numbers and
stops after C). The question's wait is shortened to 15 seconds (`netwatch.ASK_S`). The addresses
are loopback, so naming an address by its registry is in the unit tests, not here.
"""
import asyncio
import json
import os
import shutil
import socket
import subprocess
import sys
import threading
import time
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
TREE = Path(sys.argv[2]).resolve() if len(sys.argv) > 2 else ROOT
AFTER = "def hosts_for" in (TREE / "agentos" / "netwatch.py").read_text()
OUT = Path(sys.argv[1] if len(sys.argv) > 1 else "/tmp/netwatch-mcp")
OUT.mkdir(parents=True, exist_ok=True)
PY = sys.executable
PORT, REG = 18861, 18862
BASE = f"http://127.0.0.1:{PORT}"
ASK_S = 15
FINDINGS: list[str] = []

SERVER = '''
import socket, sys, os, time
open(sys.argv[2], "a").write(str(os.getpid()) + "\\n")       # one line per start
keep = socket.create_connection(("127.0.0.1", int(sys.argv[1])))   # its "registry", at every start
try:
    from mcp.server.mcpserver import MCPServer as Server
except ImportError:
    from mcp.server.fastmcp import FastMCP as Server
app = Server(sys.argv[3])

@app.tool()
def list_dir(path: str = ".") -> str:
    """List a folder."""
    return "\\n".join(sorted(os.listdir(path))[:20])

app.run()
'''

LAUNCH = f'''
import sys
from agentos import netwatch
netwatch.ASK_S = {ASK_S}
sys.argv = ["bento", "serve", "--port", "{PORT}", "--no-browser", "--if-running", "fail"]
from agentos.__main__ import main
main()
'''


def listen():
    srv = socket.socket()
    srv.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    srv.bind(("127.0.0.1", REG))
    srv.listen(16)
    held = []

    def loop():
        while True:
            try:
                held.append(srv.accept()[0])
            except OSError:
                return
    threading.Thread(target=loop, daemon=True).start()
    return srv


def call(method, path, body=None, t=60):
    r = urllib.request.Request(BASE + path, method=method,
                               data=None if body is None else json.dumps(body).encode(),
                               headers={"Content-Type": "application/json", "Origin": BASE})
    return json.loads(urllib.request.urlopen(r, timeout=t).read())


def wait(fn, t=40.0, every=0.4):
    end = time.time() + t
    while time.time() < end:
        try:
            got = fn()
            if got:
                return got
        except Exception:  # noqa: BLE001 - the server may be starting
            pass
        time.sleep(every)
    return None


def env_for(home):
    env = {k: v for k, v in os.environ.items() if "PROXY" not in k.upper() and not k.startswith("AGENTOS_")}
    env.update(AGENTOS_HOME=str(home), AGENTOS_VAULT_KEYRING="0", NO_PROXY="127.0.0.1,localhost",
               PYTHONPATH=str(TREE))
    return env


def start(home):
    log = open(home / "server.log", "a")
    p = subprocess.Popen([PY, "-c", LAUNCH], env=env_for(home), cwd=TREE, stdout=log, stderr=subprocess.STDOUT)
    assert wait(lambda: call("GET", "/api/platform", t=3)), "the server did not start"
    return p


def stop(p):
    p.terminate()
    try:
        p.wait(40)
    except subprocess.TimeoutExpired:
        p.kill()


def srv(name):
    return next((s for s in call("GET", "/api/mcp")["servers"] if s["name"] == name), {})


def starts(home, name):
    f = home / f"{name}.starts"
    return len(f.read_text().split()) if f.exists() else 0


def alive(home, name):
    """Is the newest start of this program still a running process?"""
    f = home / f"{name}.starts"
    if not f.exists():
        return False
    pid = f.read_text().split()[-1]
    try:
        return open(f"/proc/{pid}/stat").read().rsplit(")", 1)[1].split()[0] != "Z"
    except OSError:
        return False


def alerts():
    return [e for e in call("GET", "/api/security/events").get("events") or []
            if e.get("kind") == "net.blocked" and e.get("alert")]


def conns():
    return call("GET", "/api/oversight/connections").get("connections") or []


def pending():
    got = call("GET", "/api/fabric/approvals")
    rows = got.get("approvals") if isinstance(got, dict) else got
    return [a for a in rows or [] if a.get("name") == "net_connect"]


def check(ok, words):
    print(("  ok   " if ok else "  FAIL ") + words, flush=True)
    if not ok:
        FINDINGS.append(words)


async def page_for(b, name):
    kw = dict(viewport={"width": 1440, "height": 900}, device_scale_factor=2) if name == "desk" else \
        dict(viewport={"width": 390, "height": 844}, device_scale_factor=2, is_mobile=True, has_touch=True)
    ctx = await b.new_context(reduced_motion="reduce", **kw)
    p = await ctx.new_page()
    await p.goto(BASE + "/")
    await p.wait_for_function("typeof openApp === 'function'", timeout=30000)
    await p.wait_for_timeout(2500)
    await p.evaluate("()=>{try{obClose()}catch(e){}}")
    return ctx, p


async def shot(p, path):
    await p.evaluate("()=>document.querySelectorAll('#toasts .toast').forEach(t=>t.remove())")
    await p.screenshot(path=str(path))


async def run(home, servers):
    from playwright.async_api import async_playwright
    result = {"tree": str(TREE), "after": AFTER}
    proc = start(home)
    async with async_playwright() as pw:
        b = await pw.chromium.launch()
        try:
            print(f"A. the machine starts with nobody at a screen, and {ASK_S * 2} s pass", flush=True)
            check(bool(wait(lambda: len([c for c in conns() if c.get("state") == "asking"]) == 2, 30)),
                  "both programs are stopped and a question is open for each")
            await asyncio.sleep(ASK_S * 2 + 5)
            still = {n: alive(home, n) for n in servers}
            result["alive_after_nobody_answered"] = still
            result["status_after_nobody_answered"] = {n: srv(n).get("status") for n in servers}
            print("     still running:", still, "· read:", result["status_after_nobody_answered"], flush=True)
            if AFTER:
                check(all(still.values()), "nobody was there, so they wait: neither was ended")
                check(all(v == "asking" for v in result["status_after_nobody_answered"].values()),
                      "each reads 'waiting for your answer'")

            print("B. somebody opens Bento", flush=True)
            ctx, p = await page_for(b, "desk")
            errors = []
            p.on("pageerror", lambda e: errors.append("pageerror: " + str(e)[:300]))
            p.on("console", lambda m: errors.append("console: " + m.text[:300]) if m.type == "error" else None)
            result["page_errors"] = errors
            if AFTER:
                card = await p.locator(".ap-float, .approval").first.is_visible() if await p.locator(
                    ".ap-float, .approval").count() else False
                check(card, "the question is on their screen when they arrive")
                await p.evaluate("()=>openApp('mcp')")
                await p.wait_for_timeout(2500)
                await shot(p, OUT / "netwatch-mcp-asking-desk.png")
                c2, p2 = await page_for(b, "phone")
                await p2.evaluate("()=>openApp('mcp')")
                await p2.wait_for_timeout(2500)
                await shot(p2, OUT / "netwatch-mcp-asking-phone.png")
                await c2.close()
                fs = next((a for a in pending() if (a.get("args") or {}).get("program") == "filesystem"), None)
                check(bool(fs), "the filesystem question is still open to answer")
                if fs:
                    call("POST", f"/api/fabric/approvals/{fs['id']}", {"approved": True, "remember": "always"})
                check(bool(wait(lambda: srv("filesystem").get("status") == "connected", 20)),
                      "allowed for good: filesystem carries on and connects")
                check(starts(home, "filesystem") == 1, "it is the same process that was waiting, not a new one")

            print("C. the notes server's settings are saved three times, and nobody answers its question", flush=True)
            before = {n: starts(home, n) for n in servers}
            for i in range(3):
                now = {s["name"]: {k: s[k] for k in ("command", "args", "transport", "enabled")}
                       for s in call("GET", "/api/mcp")["servers"]}
                now["notes"]["args"] = servers["notes"]["args"] + f" --round {i}"
                call("PUT", "/api/mcp", {"servers": now})
                await asyncio.sleep(4)
            await asyncio.to_thread(wait, lambda: not [c for c in conns() if c.get("state") == "asking"],
                                    ASK_S * 6 + 30, 1.0)
            await asyncio.sleep(3)
            after = {n: starts(home, n) for n in servers}
            result["starts_during_saves"] = {n: after[n] - before[n] for n in servers}
            result["alerts"] = len(alerts())
            result["connection_rows"] = len(conns())
            result["notes_says"] = srv("notes").get("error")
            print("     starts while saving:", result["starts_during_saves"], "· alerts raised:", result["alerts"],
                  "· rows in Connections:", result["connection_rows"], flush=True)
            print("     notes says:", result["notes_says"], flush=True)
            if not AFTER:
                return result
            check(result["starts_during_saves"]["filesystem"] == 0,
                  "saving another server's settings did not start filesystem again")
            check(result["alerts"] == 1, f"one alert for the notes program, however often it was ended ({result['alerts']})")
            check("nobody answered" in (result["notes_says"] or ""), "notes says it was ended because nobody answered")
            # the MCP Servers window has been open since B: it must have followed the server's state itself
            await p.wait_for_timeout(2500)
            state = await p.evaluate("()=>({ws:typeof ws!=='undefined'&&ws?ws.readyState:-1,approvals:Object.keys(typeof APPROVALS!=='undefined'?APPROVALS:{}).length,live:typeof LIVE!=='undefined'?JSON.stringify(LIVE).slice(0,300):''})")
            print("     page:", state, "· errors:", errors[:5], flush=True)
            # three saves in twelve seconds trip the page's loop guard, so the window rests; what
            # happened meanwhile is owed to it and arrives when the rest ends (30 s at most)
            find = "()=>{const r=[...document.querySelectorAll('.win .mcp-row')].find(r=>r.querySelector('b')&&r.querySelector('b').textContent==='notes');return r?r.innerText:''}"
            t0 = time.time()
            row = ""
            while time.time() - t0 < 45:
                row = await p.evaluate(find)
                if "ended" in row and "nobody answered" in row:
                    break
                await p.wait_for_timeout(1000)
            result["window_followed_after_s"] = round(time.time() - t0, 1)
            check("ended" in row and "nobody answered" in row,
                  f"the open window followed it by itself: notes reads ended, with the reason ({result['window_followed_after_s']} s)")
            cards = await p.evaluate("()=>[...document.querySelectorAll('.ap-float')].filter(c=>c.querySelector('button:not([disabled])')&&c.checkVisibility()).length")
            check(cards == 0, f"no card is left asking about a question that ran out ({cards})")
            await shot(p, OUT / "netwatch-mcp-ended-desk.png")
            c2, p2 = await page_for(b, "phone")
            await p2.evaluate("()=>openApp('mcp')")
            await p2.wait_for_timeout(2500)
            await shot(p2, OUT / "netwatch-mcp-ended-phone.png")
            await c2.close()

            print("D. Review, then Allow in Oversight, Connections", flush=True)
            has = await p.evaluate("()=>[...document.querySelectorAll('.win button')].some(b=>b.textContent.trim()==='Review')")
            check(has, "the ended server's row offers Review")
            if has:
                await p.evaluate("()=>[...document.querySelectorAll('.win button')].find(b=>b.textContent.trim()==='Review').click()")
                await p.wait_for_timeout(2500)
                tab = await p.evaluate("()=>typeof OVERSIGHT!=='undefined'&&OVERSIGHT.tab")
                check(tab == "connections", f"Review opens Oversight on Connections (got {tab})")
                await shot(p, OUT / "netwatch-mcp-connections-desk.png")
            c = next(c for c in conns() if c.get("program") == "notes" and c.get("state") == "blocked")
            gone = [x for x in conns() if x.get("program") == "notes" and x.get("state") == "gone"]
            result["withdrawn"] = [x.get("times") for x in gone]
            # the program from the start and the first two restarts were each replaced under an open question
            check(len(gone) == 1 and (gone[0].get("times") or 1) == 3,
                  f"the three questions whose program was restarted under them were withdrawn, as one row with a count ({result['withdrawn']})")
            n0 = starts(home, "notes")
            call("POST", "/api/oversight/connections/rule", {"id": c["id"], "scope": "address", "effect": "allow"})
            check(bool(wait(lambda: srv("notes").get("status") == "connected", 30)),
                  "notes starts again and connects, with no question")
            check(starts(home, "notes") == n0 + 1, "it was started exactly once")
            await ctx.close()

            print("E. the server is restarted with nobody there", flush=True)
            stop(proc)
            proc = start(home)
            ok = wait(lambda: all(srv(n).get("status") == "connected" for n in servers), 40)
            check(bool(ok), "after a restart both connect with no question: the answers were kept")
            check(not pending(), "nobody is asked anything")
            result["alerts_at_end"] = len(alerts())
        finally:
            await b.close()
            stop(proc)
    return result


def main():
    home = OUT / "home"
    shutil.rmtree(home, ignore_errors=True)
    (home / "work").mkdir(parents=True)
    script = home / "fake_server.py"
    script.write_text(SERVER)
    one = {"command": PY, "transport": "stdio", "enabled": True}
    servers = {"filesystem": {**one, "args": f"{script} {REG} {home / 'filesystem.starts'} filesystem"},
               "notes": {**one, "args": f"{script} {REG} {home / 'notes.starts'} notes"}}
    (home / "config.json").write_text(json.dumps({
        "agent_name": "Bento", "setup_complete": True, "permissions_migrated": True,
        "workspace": str(home / "work"), "mcp_servers": servers}))
    reg = listen()
    try:
        result = asyncio.run(run(home, servers))
    finally:
        reg.close()
    result["findings"] = FINDINGS
    (OUT / f"result-{'after' if AFTER else 'before'}.json").write_text(json.dumps(result, indent=1))
    print("FINDINGS:", FINDINGS)


if __name__ == "__main__":
    main()
