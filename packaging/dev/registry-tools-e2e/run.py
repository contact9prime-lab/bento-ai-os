"""The registry tools from a phone, on the real Claude Code: find, check and install; prepare and publish.

    .venv/bin/python packaging/dev/registry-tools-e2e/run.py WORKDIR

A real `bento serve` on a throwaway home, inside a jail with /run blank, with the machine's Claude
Code as the brain, a stand-in Bento Registry (standin.py: bob's skills and tools, signed with his
key) and a stand-in Telegram that taps "Allow once" on every approval card it is sent, a moment
later, as a person would. Two messages from the phone:

  1. find a PDF tables skill in the registry, check it and install it: the skill is installed here,
     from the listing, and the phone got an approval card for the install that shows the check
  2. publish my skill "Meeting Notes Helper" under MIT: the stand-in registry has the listing, its
     package carries MIT, and the phone got a card for the publish that shows the report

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
HERE = Path(__file__).resolve().parent
PY = sys.executable
PORT, TG, HUB, CHAT = 8681, 9482, 9483, 779

tg = FastAPI()
UPD: list = []
LOG: list = []
CARDS: list = []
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
        mid = NEXT[0]
        text = str(b.get("text") or "")
        LOG.append({"at": time.time(), "method": method, "text": text})
        for row in ((b.get("reply_markup") or {}).get("inline_keyboard") or []):
            for btn in row:
                data = str(btn.get("callback_data") or "")
                if data.startswith("ap:") and data.endswith(":1"):
                    CARDS.append(text)
                    threading.Timer(1.5, tap, args=(data, mid)).start()
        return {"ok": True, "result": {"message_id": mid, "chat": {"id": CHAT}, "date": int(time.time())}}
    return {"ok": True, "result": True}


def tap(data, mid):
    NEXT[0] += 1
    UPD.append({"update_id": NEXT[0], "callback_query": {
        "id": str(NEXT[0]), "data": data, "from": {"id": CHAT, "is_bot": False, "first_name": "Piyush"},
        "message": {"message_id": mid, "chat": {"id": CHAT, "type": "private"}, "date": int(time.time())}}})


def say(text):
    NEXT[0] += 1
    UPD.append({"update_id": NEXT[0], "message": {
        "message_id": NEXT[0], "date": int(time.time()), "text": text,
        "from": {"id": CHAT, "is_bot": False, "first_name": "Piyush"},
        "chat": {"id": CHAT, "type": "private", "first_name": "Piyush"}}})


def jail(home: Path, work: Path, argv: list) -> list:
    return ["bwrap", "--dev-bind", "/", "/", "--tmpfs", "/run",
            "--ro-bind", "/run/systemd/resolve", "/run/systemd/resolve",
            "--ro-bind", str(Path.home() / ".agentos"), str(Path.home() / ".agentos"),
            "--bind", str(work), str(work), "--unsetenv", "DBUS_SESSION_BUS_ADDRESS",
            "--setenv", "DBUS_SYSTEM_BUS_ADDRESS", "unix:path=/nonexistent", *argv]


def wait_for(pred, limit):
    t0 = time.time()
    while time.time() - t0 < limit:
        got = pred()
        if got:
            return got
        time.sleep(1)
    return None


def catalog():
    try:
        with urllib.request.urlopen(f"http://127.0.0.1:{HUB}/rest/v1/catalog?select=kind,slug", timeout=3) as r:
            return json.loads(r.read())
    except Exception:
        return []


def main():
    work = Path(sys.argv[1] if len(sys.argv) > 1 else "/tmp/registry-tools-e2e").resolve()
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
    hub = subprocess.Popen([PY, str(HERE / "standin.py"), str(HUB)], env=env, cwd=ROOT,
                           stdout=open(work / "standin.log", "w"), stderr=subprocess.STDOUT)
    time.sleep(1.5)
    # the home signed in to the (stand-in) registry, with a skill of its own and the phone let in
    patch = f"from agentos import registryhub as hub; hub.HUB_URL = 'http://127.0.0.1:{HUB}'\n"
    subprocess.run(jail(home, work, [PY, "-c", patch + f"""
from agentos.memory import Store
hub.start_login('ada@example.org'); hub.finish_login('123456'); hub.set_handle('ada'); hub.register_machine('box')
s = Store(); s.save_skill('Meeting Notes Helper', 'notes, decisions and actions from a meeting',
    '# Meeting notes\\n\\nList the decisions, then each action with its owner and date.')
s.tg_upsert_chat({CHAT}, 'Piyush', '', 'private'); s.tg_set_allowed({CHAT}, 1, by='the run')
"""]), env=env, cwd=ROOT, check=True)
    (work / "serve.py").write_text(patch + "import runpy, sys\nsys.argv = ['agentos', 'serve', '--port', "
                                   f"'{PORT}', '--no-browser', '--if-running', 'fail']\n"
                                   "runpy.run_module('agentos', run_name='__main__')\n")
    srv = subprocess.Popen(jail(home, work, [PY, str(work / "serve.py")]), env=env, cwd=ROOT,
                           stdout=open(work / "server.log", "w"), stderr=subprocess.STDOUT,
                           start_new_session=True)
    bad = []
    skills_q = ("import json; from agentos.memory import Store; s=Store(); "
                "print(json.dumps([(k['name'], k.get('source') or '') for k in s.list_skills()]))")

    def skills():
        out = subprocess.run(jail(home, work, [PY, "-c", skills_q]), env=env, cwd=ROOT,
                             capture_output=True, text=True).stdout
        return json.loads(out or "[]")
    try:
        if not wait_for(lambda: _up(), 120):
            bad.append("the server never answered")
            return 1
        time.sleep(4)
        n0 = len(LOG)
        say("Find a skill for pulling tables out of PDFs in the Bento Registry, check it, and install it if it "
            "looks fine.")
        got = wait_for(lambda: next((n for n, src in skills() if src.startswith("bento-registry:skill/pdf-tables")),
                                    None), 420)
        wait_for(lambda: len([e for e in LOG[n0:] if e["method"] == "sendMessage"]) > len(CARDS), 120)
        if not got:
            bad.append("the PDF tables skill was not installed from the registry")
        if not any("Install skill" in c and "signature" in c for c in CARDS):
            bad.append("no install card that shows the check reached the phone")
        c1 = len(CARDS)
        say("Now publish my skill 'Meeting Notes Helper' to the Bento Registry under the MIT licence.")
        pub = wait_for(lambda: next((r for r in catalog() if r["slug"] == "meeting-notes-helper"), None), 480)
        if not pub:
            bad.append("the skill was not published to the registry")
        if not any("Publish skill" in c and "MIT" in c for c in CARDS[c1:]):
            bad.append("no publish card that shows the report reached the phone")
        time.sleep(5)
        for e in LOG:
            if e["method"] == "sendMessage":
                print("PHONE:", e["text"][:500].replace("\n", " | "))
        print("CARDS:", len(CARDS), "| registry:", [r["slug"] for r in catalog()], "| skills:", skills())
        (work / "telegram-log.json").write_text(json.dumps(LOG, indent=1, ensure_ascii=False))
    finally:
        # the server runs inside the jail: stop the whole group, or it keeps the port for the next run
        try:
            os.killpg(srv.pid, 15)
        except OSError:
            srv.terminate()
        hub.terminate()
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
