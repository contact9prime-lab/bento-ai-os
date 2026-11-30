"""An app asked for from Telegram lands in App Studio with its chat, on the real Claude Code.

    .venv/bin/python packaging/dev/phone-app-e2e/run.py WORKDIR

A real `bento serve` on a throwaway home, inside a jail with /run blank (a throwaway home still
drives this computer otherwise), with the machine's Claude Code as the brain and a stand-in
Telegram here (AGENTOS_TELEGRAM_API). Two messages from the phone:

  1. "Can you build a small app …": an app is saved, named from its <title>, recording this chat,
     and the phone is told it is in App Studio. No helper agent is made to save it.
  2. a change to it: the same app gets version 2, and no second app appears.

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
PORT, TG, CHAT = 8671, 9472, 778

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
    work = Path(sys.argv[1] if len(sys.argv) > 1 else "/tmp/phone-app-e2e").resolve()
    home = work / "home"
    shutil.rmtree(home, ignore_errors=True)
    (home / "work").mkdir(parents=True)
    (home / "config.json").write_text(json.dumps({
        "agent_name": "Aria", "setup_complete": True, "permissions_migrated": True, "engine": "claude-code",
        "workspace": str(home / "work"), "autonomy": "balanced",
        # a throwaway home still uses the machine's Ollama: keep its memory job off it
        "providers": {"ollama": {"enabled": False}}, "memory": {"auto_extract": False},
        # the owner's own Settings → Executors tools: Claude Code may write files
        "executors": {"claude_code": {"workspace": str(home / "work"), "budget_usd": 3.0,
                                      "tools": ["Read", "Glob", "Grep", "WebSearch", "WebFetch",
                                                "Write", "Edit", "Bash"]}},
        "telegram": {"enabled": True, "bot_token": "1:T", "owner_chat_id": CHAT, "status_messages": False}}))
    threading.Thread(target=lambda: uvicorn.run(tg, host="127.0.0.1", port=TG, log_level="warning"),
                     daemon=True).start()
    env = {k: v for k, v in os.environ.items() if "PROXY" not in k.upper() and not k.startswith("AGENTOS_")}
    env.update(AGENTOS_HOME=str(home), AGENTOS_VAULT_KEYRING="0", NO_PROXY="127.0.0.1,localhost",
               AGENTOS_TELEGRAM_API=f"http://127.0.0.1:{TG}", PYTHONPATH=str(ROOT))
    db(home, f"from agentos.memory import Store; s=Store(); s.tg_upsert_chat({CHAT}, 'Piyush', '', 'private');"
             f" s.tg_set_allowed({CHAT}, 1, by='the run')", env)
    srv = subprocess.Popen(jail(home, [PY, "-m", "agentos", "serve", "--port", str(PORT), "--no-browser",
                                       "--if-running", "fail"]),
                           env=env, cwd=ROOT, stdout=open(work / "server.log", "w"), stderr=subprocess.STDOUT,
                           start_new_session=True)
    bad = []
    apps_q = ("import json; from agentos.memory import Store; s=Store(); "
              "print(json.dumps([dict(id=a['id'], name=a['name'], v=[(v['version'], v['conversation_id']) "
              "for v in s.app_versions(a['id'])]) for a in s.list_apps()] + "
              "[dict(agents=[a['name'] for a in s.list_subagents()])]))")
    try:
        if not wait_for(lambda: _up(), 120):
            bad.append("the server never answered")
            return 1
        time.sleep(4)
        n0 = len(LOG)
        say("Can you build a small app that shows a big clock with today's date, "
            "and a button to switch between 12 and 24 hour time?")
        first = wait_for(lambda: next((e for e in LOG[n0:] if e["method"] == "sendMessage"
                                       and "App Studio" in e["text"]), None), 600)
        rows = json.loads(db(home, apps_q, env) or "[]")
        print("after 1:", json.dumps(rows))
        apps = [r for r in rows if "name" in r]
        if not first:
            bad.append("the phone was never told the app is in App Studio")
        if len(apps) != 1:
            bad.append(f"{len(apps)} apps after the first message")
        elif not apps[0]["v"] or not apps[0]["v"][0][1]:
            bad.append("the app's version records no chat")
        if any("install" in a for a in rows[-1]["agents"]):
            bad.append(f"a helper agent was made: {rows[-1]['agents']}")
        n1 = len(LOG)
        # a change it cannot have made already (a seconds toggle was there unasked on one run)
        say("Nice. Add a stopwatch tab next to the clock, with start, stop and reset.")
        second = wait_for(lambda: next((e for e in LOG[n1:] if e["method"] == "sendMessage"
                                        and "App Studio" in e["text"]), None), 600)
        rows = json.loads(db(home, apps_q, env) or "[]")
        print("after 2:", json.dumps(rows))
        apps = [r for r in rows if "name" in r]
        if not second:
            bad.append("the change was not reported as saved")
        if len(apps) != 1 or [v for v, _ in apps[0]["v"]] != [2, 1]:
            bad.append("the change did not land as version 2 of the same app")
        for e in LOG:
            if e["method"] == "sendMessage":
                print("PHONE:", e["text"][:400].replace("\n", " | "))
        (work / "telegram-log.json").write_text(json.dumps(LOG, indent=1, ensure_ascii=False))
    finally:
        # the server runs inside the jail: stop the whole group, or it keeps the port for the next run
        try:
            os.killpg(srv.pid, 15)
        except OSError:
            srv.terminate()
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
