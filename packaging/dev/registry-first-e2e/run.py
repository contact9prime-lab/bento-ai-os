"""A chat asked for a new app looks in the Bento Registry first, on the real Claude Code.

    .venv/bin/python packaging/dev/registry-first-e2e/run.py WORKDIR

A real `bento serve` on a throwaway home in a jail, Claude Code as the brain, a stand-in Bento
Registry (../registry-tools-e2e/standin.py, which lists a "Water Log" app by bob) and a stand-in
Telegram. Two messages from the phone:

  1. build me an app that tracks how much water I drink: Claude Code searches the registry, offers
     Water Log as free to get, and builds nothing yet (no app is saved)
  2. no thanks, build my own: now it builds, and the app is saved in App Studio

Real model calls: about two Claude Code turns.
"""
import json
import os
import shutil
import subprocess
import sys
import threading
import time
import urllib.request
from pathlib import Path

import uvicorn
from fastapi import FastAPI, Request

ROOT = Path(__file__).resolve().parents[3]
PY = sys.executable
PORT, TG, HUB, CHAT = 8701, 9502, 9503, 779

tg = FastAPI()
UPD: list = []
LOG: list = []
NEXT = [100]


@tg.api_route("/bot{token}/{method}", methods=["GET", "POST"])
async def api(token: str, method: str, req: Request):
    import asyncio
    try:
        b = await req.json()
    except Exception:
        b = dict(req.query_params)
    if method == "getMe":
        return {"ok": True, "result": {"id": 1, "is_bot": True, "username": "bento_bot", "first_name": "Bento"}}
    if method == "getUpdates":
        off = int(b.get("offset") or 0)
        if off:
            UPD[:] = [u for u in UPD if u["update_id"] >= off]
        t0 = time.time()
        while time.time() - t0 < min(float(b.get("timeout") or 0), 2) and not UPD:
            await asyncio.sleep(0.2)
        return {"ok": True, "result": [u for u in UPD if u["update_id"] >= off]}
    if method in ("sendMessage", "editMessageText"):
        NEXT[0] += 1
        LOG.append({"at": time.time(), "method": method, "text": str(b.get("text") or "")})
        return {"ok": True, "result": {"message_id": NEXT[0], "chat": {"id": CHAT}, "date": int(time.time())}}
    return {"ok": True, "result": True}


def say(text):
    NEXT[0] += 1
    UPD.append({"update_id": NEXT[0], "message": {
        "message_id": NEXT[0], "date": int(time.time()), "text": text,
        "from": {"id": CHAT, "is_bot": False, "first_name": "Piyush"},
        "chat": {"id": CHAT, "type": "private", "first_name": "Piyush"}}})


def jail(home: Path, argv: list) -> list:
    return ["bwrap", "--dev-bind", "/", "/", "--tmpfs", "/run",
            "--ro-bind", "/run/systemd/resolve", "/run/systemd/resolve",
            "--ro-bind", str(Path.home() / ".agentos"), str(Path.home() / ".agentos"),
            "--bind", str(home), str(home), "--unsetenv", "DBUS_SESSION_BUS_ADDRESS",
            "--setenv", "DBUS_SYSTEM_BUS_ADDRESS", "unix:path=/nonexistent", *argv]


def db(home: Path, code: str, env: dict) -> str:
    return subprocess.run(jail(home, [PY, "-c", code]), env=env, cwd=ROOT, capture_output=True, text=True).stdout


def wait_for(pred, limit):
    t0 = time.time()
    while time.time() - t0 < limit:
        got = pred()
        if got:
            return got
        time.sleep(1)
    return None


def main():
    work = Path(sys.argv[1] if len(sys.argv) > 1 else "/tmp/registry-first-e2e").resolve()
    home = work / "home"
    shutil.rmtree(home, ignore_errors=True)
    (home / "work").mkdir(parents=True)
    (home / "config.json").write_text(json.dumps({
        "agent_name": "Aria", "setup_complete": True, "permissions_migrated": True, "engine": "claude-code",
        "workspace": str(home / "work"), "autonomy": "balanced",
        "providers": {"ollama": {"enabled": False}}, "memory": {"auto_extract": False},
        "executors": {"claude_code": {"workspace": str(home / "work"), "budget_usd": 3.0,
                                      "tools": ["Read", "Glob", "Grep", "WebSearch", "WebFetch", "Write", "Edit"]}},
        "telegram": {"enabled": True, "bot_token": "1:T", "owner_chat_id": CHAT, "status_messages": False}}))
    threading.Thread(target=lambda: uvicorn.run(tg, host="127.0.0.1", port=TG, log_level="warning"),
                     daemon=True).start()
    env = {k: v for k, v in os.environ.items() if "PROXY" not in k.upper() and not k.startswith("AGENTOS_")}
    env.update(AGENTOS_HOME=str(home), AGENTOS_VAULT_KEYRING="0", NO_PROXY="127.0.0.1,localhost",
               AGENTOS_TELEGRAM_API=f"http://127.0.0.1:{TG}", PYTHONPATH=str(ROOT))
    hub = subprocess.Popen([PY, str(ROOT / "packaging/dev/registry-tools-e2e/standin.py"), str(HUB)], env=env,
                           cwd=ROOT, stdout=open(work / "standin.log", "w"), stderr=subprocess.STDOUT,
                           start_new_session=True)
    time.sleep(1.5)
    db(home, f"from agentos.memory import Store; s=Store(); s.tg_upsert_chat({CHAT}, 'Piyush', '', 'private');"
             f" s.tg_set_allowed({CHAT}, 1, by='the run')", env)
    (work / "serve.py").write_text(f"from agentos import registryhub as hub; hub.HUB_URL = 'http://127.0.0.1:{HUB}'\n"
                                   "import runpy, sys\nsys.argv = ['agentos', 'serve', '--port', "
                                   f"'{PORT}', '--no-browser', '--if-running', 'fail']\n"
                                   "runpy.run_module('agentos', run_name='__main__')\n")
    srv = subprocess.Popen(jail(home, [PY, str(work / "serve.py")]),
                           env=env, cwd=ROOT, stdout=open(work / "server.log", "w"), stderr=subprocess.STDOUT,
                           start_new_session=True)
    bad = []
    apps_q = ("import json; from agentos.memory import Store; s=Store(); "
              "print(json.dumps([a['name'] for a in s.list_apps()]))")

    def answer(after):
        return next((e for e in LOG[after:] if e["method"] == "sendMessage"
                     and not e["text"].startswith(("⚙", "✓ Steps", "↪"))), None)
    try:
        if not wait_for(lambda: _up(), 120):
            bad.append("the server never answered")
            return 1
        time.sleep(4)
        n0 = len(LOG)
        say("Can you build me an app that tracks how much water I drink each day, with reminders?")
        first = wait_for(lambda: answer(n0), 600)
        apps = json.loads(db(home, apps_q, env) or "[]")
        print("after 1:", apps)
        steps = " ".join(e["text"] for e in LOG[n0:])
        if "registry_search" not in steps:
            bad.append("it never looked in the registry")
        if not first or "Water Log" not in first["text"]:
            bad.append("the registry's Water Log was not offered")
        if apps:
            bad.append(f"it built before asking: {apps}")
        time.sleep(3)
        n1 = len(LOG)
        say("No thanks, build my own.")
        second = wait_for(lambda: next((e for e in LOG[n1:] if e["method"] == "sendMessage"
                                        and "App Studio" in e["text"]), None), 600)
        apps = json.loads(db(home, apps_q, env) or "[]")
        print("after 2:", apps)
        if not second or len(apps) != 1:
            bad.append("asked to build its own, it did not build one app")
        for e in LOG:
            if e["method"] == "sendMessage":
                print("PHONE:", e["text"][:500].replace("\n", " | "))
        (work / "telegram-log.json").write_text(json.dumps(LOG, indent=1, ensure_ascii=False))
    finally:
        for p in (srv, hub):
            try:
                os.killpg(p.pid, 15)
            except OSError:
                p.terminate()
    print("FINDINGS:", json.dumps(bad))
    return 1 if bad else 0


def _up():
    try:
        urllib.request.urlopen(f"http://127.0.0.1:{PORT}/api/platform", timeout=2)
        return True
    except Exception:
        return False


if __name__ == "__main__":
    sys.exit(main())
