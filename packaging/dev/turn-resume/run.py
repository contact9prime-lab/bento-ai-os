"""A chat turn the server stops under carries on at the next start, on a real server.

    .venv/bin/python packaging/dev/turn-resume/run.py [OUT]

A real `bento serve` on a throwaway home with a stand-in model that stalls on the question.
A chat is sent over the socket; once the turn is running the server is stopped, once with
SIGTERM (a restart, an update) and once with SIGKILL (a crash, the power), and started again.
Each time the chat must end with the answer, carried on with Bento's restart note, without
the question being sent twice. Prints FINDINGS; an empty list is the pass.
"""
import asyncio
import json
import os
import signal
import subprocess
import sys
import tempfile
import time
import urllib.request
from pathlib import Path

import websockets

ROOT = Path(__file__).resolve().parents[3]
PY = sys.executable
PORT, BRAIN = 8791, 8792
BASE = f"http://127.0.0.1:{PORT}"


def env_for(home):
    env = {k: v for k, v in os.environ.items() if "PROXY" not in k.upper() and not k.startswith("AGENTOS_")}
    env.update(AGENTOS_HOME=str(home), AGENTOS_VAULT_KEYRING="0", NO_PROXY="127.0.0.1,localhost")
    return env


def get(path, base=BASE):
    return json.loads(urllib.request.urlopen(base + path, timeout=10).read())


def wait_up(url, t=90):
    end = time.time() + t
    while time.time() < end:
        try:
            urllib.request.urlopen(url, timeout=2).read()
            return time.time()
        except Exception:                                       # noqa: BLE001
            time.sleep(0.3)
    raise SystemExit(f"{url} never answered")


def serve(home, log):
    return subprocess.Popen([PY, "-m", "agentos", "serve", "--port", str(PORT), "--no-browser",
                             "--if-running", "fail"], env=env_for(home), cwd=ROOT,
                            stdout=open(log, "a"), stderr=subprocess.STDOUT)


async def ask(text):
    async with websockets.connect(f"ws://127.0.0.1:{PORT}/ws") as ws:
        await ws.send(json.dumps({"type": "chat", "text": text}))
        cid, started = "", False
        end = time.time() + 30
        while time.time() < end and not (cid and started):
            ev = json.loads(await asyncio.wait_for(ws.recv(), 30))
            if ev.get("type") == "conversation":
                cid = ev["id"]
            if ev.get("type") == "turn_start":
                started = True
        return cid


def messages(cid):
    return get(f"/api/conversations/{cid}")["messages"]


async def photograph(cid, out, how):
    """The chat after the restart, as the person sees it: on a desktop and on a phone."""
    from playwright.async_api import async_playwright
    async with async_playwright() as pw:
        b = await pw.chromium.launch()
        for name, opts in (("desk", dict(viewport={"width": 1440, "height": 900}, device_scale_factor=2)),
                           ("phone", dict(viewport={"width": 390, "height": 844}, device_scale_factor=2,
                                          is_mobile=True, has_touch=True))):
            p = await b.new_page(**opts)
            await p.goto(BASE + "/")
            await p.wait_for_function("typeof openApp === 'function'", timeout=30000)
            await p.wait_for_timeout(2000)
            await p.evaluate("()=>{try{obClose()}catch(e){}}")
            await p.evaluate("()=>openApp('chat')")
            await p.wait_for_timeout(800)
            await p.evaluate(f"()=>openConv({json.dumps(cid)})")
            await p.wait_for_timeout(1500)
            await p.evaluate("()=>document.querySelectorAll('#toasts .toast').forEach(t=>t.remove())")
            await p.screenshot(path=str(out / f"turn-resume-{how}-{name}.png"))
            await p.close()
        await b.close()


async def one(home, how, findings, shots=None):
    log = home / "server.log"
    srv = serve(home, log)
    wait_up(BASE + "/api/platform")
    cid = await ask(f"Name the three biggest cities ({how})")
    await asyncio.sleep(2)
    marker = json.loads((home / ".open-turns.json").read_text()) if (home / ".open-turns.json").exists() else {}
    if cid not in marker:
        findings.append(f"{how}: no line for the running turn in .open-turns.json")
    srv.send_signal(signal.SIGTERM if how == "restart" else signal.SIGKILL)
    srv.wait(30)
    before = len(get("/seen", f"http://127.0.0.1:{BRAIN}"))
    srv = serve(home, log)
    up = wait_up(BASE + "/api/platform")
    answered = None
    end = time.time() + 60
    while time.time() < end:
        msgs = messages(cid)
        if msgs and msgs[-1]["role"] == "assistant":
            answered = time.time()
            break
        await asyncio.sleep(0.5)
    msgs = messages(cid)
    asked = [m for m in msgs if m["role"] == "user"]
    seen = get("/seen", f"http://127.0.0.1:{BRAIN}")[before:]
    print(f"{how}: answered {answered - up:.1f} s after the server was up" if answered else f"{how}: no answer")
    print("   chat:", [(m["role"], m["content"][:70]) for m in msgs])
    if not answered:
        findings.append(f"{how}: the chat has no answer after the restart")
    elif "Carrying on after a restart" not in msgs[-1]["content"]:
        findings.append(f"{how}: the answer was not given with the restart note")
    if len(asked) != 1:
        findings.append(f"{how}: the question is in the chat {len(asked)} times")
    if not any(s["resumed"] for s in seen):
        findings.append(f"{how}: the model never heard it was a restart")
    if (home / ".open-turns.json").exists() and cid in json.loads((home / ".open-turns.json").read_text()):
        findings.append(f"{how}: the line stayed after the answer")
    logs = [l["message"] for l in get("/api/logs?kind=turn")["logs"]]
    if "carried on after the restart" not in logs:
        findings.append(f"{how}: no Logs line says it was carried on")
    if shots:
        await photograph(cid, shots, how)
    srv.terminate()
    srv.wait(30)


async def main():
    out = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(tempfile.mkdtemp())
    home = out / "home"
    home.mkdir(parents=True, exist_ok=True)
    (home / "work").mkdir(exist_ok=True)
    (home / "config.json").write_text(json.dumps({
        "agent_name": "Bento", "setup_complete": True, "permissions_migrated": True,
        "default_model": "custom/fake-1", "workspace": str(home / "work"),
        "pricing": {"custom/fake-1": {"in": 0, "out": 0}}, "pricing_skip": ["custom/fake-1"],
        "providers": {"custom": {"enabled": True, "base_url": f"http://127.0.0.1:{BRAIN}/v1",
                                 "api_key": "", "models": ["fake-1"]}}}))
    brain = subprocess.Popen([PY, str(Path(__file__).parent / "brain.py"), str(BRAIN)], env=env_for(home),
                             stdout=open(home / "brain.log", "w"), stderr=subprocess.STDOUT)
    wait_up(f"http://127.0.0.1:{BRAIN}/v1/models")
    findings = []
    try:
        for how in ("restart", "crash"):
            await one(home, how, findings, out if how == "crash" else None)
    finally:
        brain.terminate()
    print("FINDINGS", findings)


asyncio.run(main())
