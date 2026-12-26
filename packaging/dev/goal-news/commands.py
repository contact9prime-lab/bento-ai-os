"""/goals, /missions and /projects on Telegram and WhatsApp, and a mission's news with its room, on a real server.

    python packaging/dev/goal-news/commands.py OUT_DIR [TREE]

The stand-in phones are run.py's; no AI is needed. A goal, a mission with a plan and a question, and a project with a page.
It types the commands, presses the buttons, answers with numbers, and photographs what the two phones showed."""
import asyncio
import json
import os
import shutil
import subprocess
import sys
import threading
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import run  # noqa: E402
from run import CHAT, OUT, PORT, SENT, STAND, TREE, WA, call, check, say, tap, transcript  # noqa: E402

SEED = f'''
import datetime as dt, json, os, time
from agentos import config as c, goals, projects, pursuit as pm, pursuitgrow as grow
from agentos.memory import Store
cfg, store = c.load_config(), Store()
now = time.time(); day = lambda n: (dt.date.today() + dt.timedelta(days=n)).isoformat()
store.save_subagent({{"name": "ivy", "soul": "Fills classes and writes to people.", "tools": ["recall"], "builtin": 0, "model": ""}})
goals.create(cfg, store, "Run a 5k race", target="Finish it without walking", due=day(60), look="off", plan=[{{"title": "Run 3 km, easy", "due": day(0)}}, {{"title": "Run 4 km", "due": day(3)}}])
p = pm.create(cfg, store, {{"title": "Fill the Thursday pottery class", "target": "All 40 places taken", "unit": "places", "from_n": 12, "to_n": 40, "due": day(62), "company": "none", "people": ["ivy"]}}, now - 9 * 86400)
pm.measured(store, p, 19, "class list", now - 7200)
grow.keep(store, p["id"], {{"road": [{{**s, "state": "done" if i == 0 else "now" if i == 1 else s["state"]}} for i, s in enumerate(grow.read_road([{{"title": "Find out why people join", "done_when": "Five have said why"}},
    {{"title": "Fill two try-out evenings", "done_when": "Ten people at each"}}, {{"title": "Turn visitors into regulars", "done_when": "Thirty on the list"}}, {{"title": "Keep the class full", "done_when": "Four full weeks"}}]))],
    "learned": grow.read_learned([{{"text": "Between 30 and 40 in 100 people who try one evening join within a month.", "from": "two adult-learning boards"}},
    {{"text": "12 of the 19 on the list heard of it from a friend.", "from": "classes.csv"}}, {{"text": "A try-out evening costs about 40 for ten people.", "from": "costs.csv"}}])}})
pm._set(store, p["id"], prepared_at=now, cleared_at=now, brief_at=now, next_look=now + 86400 * 3, look_why="Answers take two days")
pj = projects.create(cfg, store, {{"name": "clay-room", "title": "Clay Room website", "kind": "landing", "goal": "A page that fills the Thursday class", "team": "none"}})
store.tg_upsert_chat({CHAT}, "Ada", "", "private"); store.tg_set_allowed({CHAT}, 1, by="the run")
store.wa_upsert_chat("{WA}", "Ada"); store.wa_set_allowed("{WA}", 1, "the run")
'''
LATER = '''
import json, time
from agentos import pursuit as pm
from agentos.memory import Store
store = Store(); p = pm.listing(store, "active")[0]
pm.note(store, p["id"], "result", "Eleven people came to the first try-out evening and four joined the list.", time.time())
'''
ASK = '''
import json
from agentos import pursuit as pm
from agentos.memory import Store
store = Store(); p = pm.listing(store, "active")[0]
pm.add_ask(store, p["id"], "question", "Can we open a second class?", "31 people want Thursday and there are 40 places.", args=json.dumps({"choices": ["Yes, open it", "Not yet"]}))
'''


async def main():
    home = OUT / "home"
    shutil.rmtree(home, ignore_errors=True)
    (home / "work").mkdir(parents=True)
    env = {**{k: v for k, v in os.environ.items() if not k.startswith("AGENTOS_")}, "AGENTOS_HOME": str(home), "HOME": str(home), "AGENTOS_VAULT_KEYRING": "0", "AGENTOS_NO_ACCOUNT_STEP": "1",
           "PYTHONPATH": str(TREE), "AGENTOS_TELEGRAM_API": f"http://127.0.0.1:{STAND}", "NO_PROXY": "127.0.0.1,localhost", "no_proxy": "127.0.0.1,localhost"}
    (home / "config.json").write_text(json.dumps({
        "port": PORT, "setup_complete": True, "permissions_migrated": True, "agent_name": "Bento", "workspace": str(home / "work"), "netwatch": {"mode": "off"}, "browser": {"auto": False},
        "pool": {"on": False}, "sandbox": {"root": str(home / "work")}, "memory": {"auto_learn": False}, "next": {"think": False}, "selfcheck": {"on": False}, "brief": {"on": False},
        "telegram": {"enabled": True, "bot_token": "1:T", "owner_chat_id": CHAT, "status_messages": False, "live_steps": False},
        "whatsapp": {"enabled": True, "mode": "cloud", "phone_number_id": "1", "access_token": "x", "verify_token": "x", "app_secret": "standin", "owner_wa_id": WA, "live_steps": False}}))
    py = lambda code: subprocess.run([sys.executable, "-c", code], cwd=TREE, env=env, capture_output=True, text=True)      # noqa: E731
    got = py(SEED)
    if got.returncode:
        raise SystemExit(got.stderr[-2500:])
    threading.Thread(target=run.stand_ins, daemon=True).start()
    boot = (f"import sys\nfrom agentos import executors, whatsapp\nwhatsapp.GRAPH = 'http://127.0.0.1:{STAND}/graph'\n"
            f"sys.argv = ['bento','serve','--port','{PORT}','--no-browser','--if-running','fail']\nfrom agentos.__main__ import main\nmain()\n")
    srv = subprocess.Popen([sys.executable, "-c", boot], cwd=TREE, env=env, stdout=(OUT / "server.log").open("w"), stderr=subprocess.STDOUT)

    async def until(what, fn, secs=25):
        t0, got = time.time(), None
        while time.time() - t0 < secs and not got:
            with __import__("contextlib").suppress(Exception):
                got = fn()
            await asyncio.sleep(.25)
        check(bool(got), f"{what} ({time.time() - t0:.0f} s)")
        return got or {"text": "", "rows": [], "id": 0, "at": 0}
    last = lambda on, *w, since=0: next((m for m in reversed(SENT) if m["on"] == on and not m.get("me") and m["at"] >= since and all(x in m["text"] for x in w)), None)      # noqa: E731
    press = lambda m, label: next((b["callback_data"] for r in m["rows"] for b in r if label in b["text"]), "")      # noqa: E731
    try:
        await until("both phones are connected", lambda: all(c["connected"] for c in call("GET", "/api/channels/news")["channels"]), 60)
        await asyncio.sleep(1)
        say("tg", "/goals")
        m = await until("/goals lists them on Telegram", lambda: last("tg", "Your goals", "Run a 5k race"))
        tap(m, press(m, "Run a 5k"))
        m = await until("a tap opens one", lambda: last("tg", "What's next", "Run 3 km"))
        tap(m, press(m, "I did it"))
        await until("I did it ticks today's step", lambda: last("tg", "Done: Run 3 km", "Run 4 km"))
        say("tg", "/missions")
        m = await until("/missions lists them", lambda: last("tg", "Your missions", "Fill the Thursday"))
        tap(m, press(m, "Fill the"))
        m = await until("one of them, with its plan and what it found", lambda: last("tg", "The plan", "What it found out"))
        tap(m, press(m, "Show me"))
        m = await until("Show me sends the room as a picture", lambda: next((x for x in SENT if x["on"] == "tg" and x.get("pic")), None), 60)
        check(len(m.get("pic") or b"") > 60000, f"a real picture ({len(m.get('pic') or b'') // 1000} kB)")
        say("tg", "/projects")
        m = await until("/projects lists them", lambda: last("tg", "Your projects", "Clay Room"))
        tap(m, press(m, "Clay Room"))
        m = await until("one of them", lambda: last("tg", "Clay Room website", "On this computer") or last("tg", "Clay Room website", "GitHub"))
        if press(m, "See its page"):
            tap(m, press(m, "See its page"))
            await until("its page comes as a picture", lambda: last("tg", "as it stands now"), 40)
        tap(m, press(m, "Work on it here"))
        await until("and this chat carries the project on", lambda: last("tg", "This chat is now Clay Room"))
        say("wa", "/missions")
        await until("/missions on WhatsApp, with numbers", lambda: last("wa", "Your missions", "Reply with a number"))
        say("wa", "1")
        await until("1 opens it", lambda: last("wa", "The plan", "Show me"))
        t0 = time.time()
        py(LATER)
        m = await until("what came of a step arrives with the room, by itself, on Telegram", lambda: next((x for x in SENT if x["on"] == "tg" and x.get("pic") and "Eleven people" in x["text"]), None), 90)
        await until("and on WhatsApp", lambda: next((x for x in SENT if x["on"] == "wa" and x.get("pic") and "Eleven people" in x["text"]), None), 40)
        py(ASK)
        m = await until("a question comes with its letter, and its answers under it", lambda: next((x for x in SENT if x["on"] == "tg" and x["at"] > t0 and "second class" in x["text"]), None), 90)
        check(bool(m.get("pic")), "the letter is drawn")
        tap(m, press(m, "Yes, open it"))
        await until("a tap answers it", lambda: "Yes, open it" in (next(x for x in SENT if x["id"] == m["id"])["text"]), 20)
        from playwright.async_api import async_playwright
        async with async_playwright() as pw:
            b = await pw.chromium.launch()
            for on, title in (("tg", "Bento on Telegram"), ("wa", "Bento on WhatsApp")):
                pg = await (await b.new_context(viewport={"width": 390, "height": 844}, device_scale_factor=1.5)).new_page()
                await pg.set_content(transcript(on, title))
                await pg.wait_for_timeout(500)
                await pg.screenshot(path=str(OUT / f"{on}.png"), full_page=True)
            await b.close()
        for i, m in enumerate(x for x in SENT if x.get("pic")):
            (OUT / f"pic-{m['on']}-{i}.jpg").write_bytes(m["pic"])
        (OUT / "sent.json").write_text(json.dumps(SENT, indent=1, ensure_ascii=False, default=len))
    finally:
        srv.terminate()
        srv.wait(30)
    print("\n" + ("ALL GOOD" if not run.BAD else f"{len(run.BAD)} BAD: " + "; ".join(run.BAD)))


if __name__ == "__main__":
    OUT.mkdir(parents=True, exist_ok=True)
    asyncio.run(main())
