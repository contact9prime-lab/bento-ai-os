"""What goals and missions tell a person on Telegram and WhatsApp, and muting it, on a real server.

    python packaging/dev/goal-news/run.py OUT_DIR [TREE] [--pages]      (TREE: a frozen copy of the code to run)

Asked for as "anything to do with the mission goals are also triggered via the channels. So that should be done by default,
and the user should get a setting to kind of mute that". A real `bento serve` on a throwaway home with real Claude Code as
the brain, and a stand-in Telegram and a stand-in for Meta's WhatsApp service here that keep every message. A goal has a
step today, a mission has a question, and another mission is started from outside with nobody waiting for it. It answers
with a button, with a number and in words, mutes from the phone and from the page, and photographs the pages at 1440x900
and on a 390px phone, and what the two phones showed."""
import asyncio
import base64
import datetime as dt
import hashlib
import hmac
import html
import json
import os
import re
import shutil
import subprocess
import sys
import threading
import time
import urllib.error
import urllib.request
from pathlib import Path

HERE = Path(__file__).resolve().parent
OUT = Path(sys.argv[1]).resolve()
TREE = Path(sys.argv[2]).resolve() if len(sys.argv) > 2 else HERE.parents[2]
PAGES = "--pages" in sys.argv                  # only the pages and the muting, on the home an earlier run left
PORT, STAND = 8861, 8862
CHAT, WA = 777, "15550001"
SENT, UPD, NEXT = [], [], [100]
BAD = []


def check(ok, what):
    print(("  ok   " if ok else "  BAD  ") + what, flush=True)
    if not ok:
        BAD.append(what)


def call(method, path, body=None, headers=None, raw=None):
    data = raw if raw is not None else json.dumps(body).encode() if body is not None else None
    r = urllib.request.Request(f"http://127.0.0.1:{PORT}{path}", data=data, method=method, headers={"Content-Type": "application/json", **(headers or {})})
    with urllib.request.build_opener(urllib.request.ProxyHandler({})).open(r, timeout=30) as f:
        return json.loads(f.read() or b"{}")


def stand_ins():
    import uvicorn
    from fastapi import FastAPI, Request
    app = FastAPI()

    @app.api_route("/bot{token}/{method}", methods=["GET", "POST"])
    async def tg(token: str, method: str, req: Request):
        if method == "sendPhoto":                                     # a picture with its words and its buttons under it
            f = await req.form()
            NEXT[0] += 1
            SENT.append({"on": "tg", "at": time.time(), "id": NEXT[0], "chat": int(f.get("chat_id") or 0), "text": str(f.get("caption") or ""), "pic": await f["photo"].read(),
                         "rows": json.loads(f.get("reply_markup") or "{}").get("inline_keyboard") or []})
            return {"ok": True, "result": {"message_id": NEXT[0], "chat": {"id": CHAT}, "date": int(time.time())}}
        try:
            b = await req.json()
        except Exception:                                             # noqa: BLE001
            b = dict(req.query_params)
        if method == "getMe":
            return {"ok": True, "result": {"id": 1, "is_bot": True, "username": "bento_bot", "first_name": "Bento"}}
        if method == "getUpdates":
            off, t0 = int(b.get("offset") or 0), time.time()
            UPD[:] = [u for u in UPD if u["update_id"] >= off]
            while time.time() - t0 < min(float(b.get("timeout") or 0), 2) and not UPD:
                await asyncio.sleep(0.2)
            return {"ok": True, "result": list(UPD)}
        if method == "sendMessage":
            NEXT[0] += 1
            SENT.append({"on": "tg", "at": time.time(), "id": NEXT[0], "chat": int(b.get("chat_id") or 0), "text": str(b.get("text") or ""), "rich": b.get("parse_mode") == "HTML",
                         "rows": (b.get("reply_markup") or {}).get("inline_keyboard") or []})
            return {"ok": True, "result": {"message_id": NEXT[0], "chat": {"id": CHAT}, "date": int(time.time())}}
        if method in ("editMessageText", "editMessageCaption"):
            for m in SENT:
                if m["on"] == "tg" and m["id"] == int(b.get("message_id") or 0):
                    m.update(text=str(b.get("text") or b.get("caption") or ""), rows=(b.get("reply_markup") or {}).get("inline_keyboard") or [])
        return {"ok": True, "result": {"message_id": int(b.get("message_id") or 0)} if method == "editMessageText" else True}

    media = {}

    @app.post("/graph/{num}/media")
    async def up(num: str, req: Request):
        f = await req.form()
        k = f"p{len(media)}"
        media[k] = await f["file"].read()
        return {"id": k}

    @app.post("/graph/{num}/messages")
    async def wa(num: str, req: Request):
        b = await req.json()
        if b.get("type") == "image":
            SENT.append({"on": "wa", "at": time.time(), "id": 0, "text": b["image"].get("caption") or "", "pic": media.get(b["image"]["id"]), "rows": []})
            return {"messages": [{"id": f"m{time.time_ns()}"}]}
        SENT.append({"on": "wa", "at": time.time(), "id": 0, "text": (b.get("text") or {}).get("body") or json.dumps(b)[:200], "rows": []})
        return {"messages": [{"id": f"m{time.time_ns()}"}]}
    uvicorn.run(app, host="127.0.0.1", port=STAND, log_level="warning")


def tap(m, data, who=None, group=None):
    """A tap on a button. `who` is somebody else's id; `group` is {id, title} when the message sits in a group."""
    NEXT[0] += 1
    chat = {"id": group["id"], "type": "supergroup", "title": group["title"]} if group else {"id": CHAT, "type": "private"}
    UPD.append({"update_id": NEXT[0], "callback_query": {"id": str(NEXT[0]), "data": data, "from": {"id": who or CHAT, "is_bot": False, "first_name": "Bo" if who else "Ada"},
                                                         "message": {"message_id": m["id"], "text": m["text"], "chat": chat, "date": int(time.time())}}})


def say(on, text, who=None, group=None):
    NEXT[0] += 1
    SENT.append({"on": on, "at": time.time(), "id": NEXT[0], "text": text, "rows": [], "me": True, **({"chat": group["id"], "by": "Bo" if who else "Ada"} if group else {"chat": CHAT} if on == "tg" else {})})
    if on == "tg":
        chat = {"id": group["id"], "type": "supergroup", "title": group["title"]} if group else {"id": CHAT, "type": "private", "first_name": "Ada"}
        UPD.append({"update_id": NEXT[0], "message": {"message_id": NEXT[0], "date": int(time.time()), "text": text, "from": {"id": who or CHAT, "is_bot": False, "first_name": "Bo" if who else "Ada"},
                                                      "chat": chat}})
        return
    raw = json.dumps({"entry": [{"changes": [{"value": {"contacts": [{"wa_id": WA, "profile": {"name": "Ada"}}],
                                                        "messages": [{"from": WA, "id": f"in{NEXT[0]}", "type": "text", "text": {"body": text}}]}}]}]}).encode()
    call("POST", "/api/whatsapp/webhook", raw=raw, headers={"X-Hub-Signature-256": "sha256=" + hmac.new(b"standin", raw, hashlib.sha256).hexdigest()})


SEED = f'''
import datetime as dt, json, time
from agentos import config as c, flows, goals, pursuit as pm
from agentos.memory import Store
cfg, store = c.load_config(), Store()
now = time.time()
day = lambda n: (dt.date.today() + dt.timedelta(days=n)).isoformat()
store.save_subagent({{"name": "analyst", "soul": "Reads files and says what is in them, briefly.", "tools": ["list_dir", "read_file"], "builtin": 0, "model": ""}})
goals.create(cfg, store, "Run a 5k race", target="Finish it without walking", due=day(60), look="off", plan=[
    {{"title": "Run 3 km, easy", "due": day(0), "detail": "Slow enough to talk the whole way."}}, {{"title": "Run 4 km", "due": day(3)}}, {{"title": "Rest and stretch", "due": day(1)}}])
p = pm.create(cfg, store, {{"title": "Fill the Thursday class", "target": "All 40 places taken", "unit": "places", "from_n": 19, "to_n": 40, "company": "none"}}, now)
pm._set(store, p["id"], prepared_at=now, cleared_at=now, brief_at=now, next_look=now + 86400 * 3, look_why="Answers take two days")
flows.save(store, {{"name": "class-list-check", "description": "Class list check", "mission": "Have analyst read classes.csv in the workspace, then finish with two plain sentences: how many names are on the list, and which evening has the fewest.",
    "roster": [{{"subagent": "analyst"}}], "enabled": True, "triggers": [{{"kind": "webhook"}}]}})
store.tg_upsert_chat({CHAT}, "Ada", "", "private"); store.tg_set_allowed({CHAT}, 1, by="the run")
store.wa_upsert_chat("{WA}", "Ada"); store.wa_set_allowed("{WA}", 1, "the run")
'''
ASK = '''
import json
from agentos import pursuit as pm
from agentos.memory import Store
store = Store()
p = pm.listing(store, "active")[0]
pm.add_ask(store, p["id"], "question", "Can we open a second class?", "31 people want Thursday and there are 40 places. A second evening needs the room again.", args=json.dumps({"choices": ["Yes, on Mondays", "Not yet"]}))
'''
CHAT_CSS = """body{margin:0;background:#dfe5ea;font:15px/1.42 system-ui,sans-serif;color:#17212b}h1{font-size:15px;margin:0;padding:14px 16px;background:#fff;border-bottom:1px solid #ccd3da}
main{padding:14px 12px;display:flex;flex-direction:column;gap:9px}.m{max-width:84%;background:#fff;border-radius:14px 14px 14px 4px;padding:9px 12px;white-space:pre-wrap;box-shadow:0 1px 1px #0001}
.p{width:84%;border-radius:14px;display:block}.me{align-self:flex-end;background:#d5f0c8;border-radius:14px 14px 4px 14px}.r{display:flex;gap:6px;max-width:84%}.b{flex:1;text-align:center;background:#ffffffcc;border-radius:10px;padding:9px 6px;color:#1f6fb5;font-weight:600;font-size:14px}"""


def bold(t):
    return re.sub(r"[*]([^*\n]+)[*]", r"<b>\1</b>", t)


def bubbles(ms):
    out = []
    for m in ms:
        if m.get("pic"):
            out.append(f'<img class="p" src="data:image/jpeg;base64,{base64.b64encode(m["pic"]).decode()}">')
        out.append(f'<div class="m{" me" if m.get("me") else ""}">{m["text"] if m.get("rich") else bold(html.escape(m["text"]))}</div>')
        out += ['<div class="r">' + "".join(f'<div class="b">{html.escape(b["text"])}</div>' for b in r) + "</div>" for r in m["rows"]]
    return "".join(out)


def transcript(on, title):
    return f"<!doctype html><meta charset=utf-8><style>{CHAT_CSS}</style><h1>{title}</h1><main>{bubbles([m for m in SENT if m['on'] == on])}</main>"


def board():
    """The docs' picture: a step and its answer, a result and a question on Telegram, the same question on WhatsApp."""
    tg_, wa_ = ([m for m in SENT if m["on"] == on] for on in ("tg", "wa"))
    q = lambda ms: next(k for k, m in enumerate(ms) if "second class" in m["text"])                   # noqa: E731
    cols = [("Telegram, in the morning", tg_[:3]), ("Telegram, later", tg_[3:q(tg_) + 1]), ("WhatsApp", wa_[q(wa_) - 1:q(wa_) + 3])]
    cell = lambda title, ms: f'<section><h1>{title}</h1><main>{bubbles(ms)}</main></section>'         # noqa: E731
    return (f"<!doctype html><meta charset=utf-8><style>{CHAT_CSS}body{{display:flex;gap:26px;padding:34px;background:#eceae4;align-items:stretch;height:760px;box-sizing:border-box}}"
            "section{flex:1;background:#dfe5ea;border-radius:26px;overflow:hidden;box-shadow:0 12px 34px #0002}</style>" + "".join(cell(*c) for c in cols))


async def main():
    from playwright.async_api import async_playwright
    home = OUT / "home"
    if not PAGES:
        shutil.rmtree(home, ignore_errors=True)
    work = home / "work"
    work.mkdir(parents=True, exist_ok=True)
    (work / "classes.csv").write_text("name,evening\n" + "".join(f"Student {n},{'Thursday' if n < 31 else 'Monday'}\n" for n in range(37)))
    env = {**os.environ, "AGENTOS_HOME": str(home), "AGENTOS_VAULT_KEYRING": "0", "AGENTOS_NO_ACCOUNT_STEP": "1", "PYTHONPATH": str(TREE), "AGENTOS_TELEGRAM_API": f"http://127.0.0.1:{STAND}"}
    env["NO_PROXY"] = env["no_proxy"] = ",".join(x for x in (env.get("NO_PROXY", ""), "127.0.0.1,localhost") if x)
    conf = (json.dumps({
        "port": PORT, "setup_complete": True, "permissions_migrated": True, "agent_name": "Bento", "workspace": str(work), "engine": "claude-code", "netwatch": {"mode": "off"}, "browser": {"auto": False},
        "pool": {"on": False}, "autonomy": "full", "sandbox": {"root": str(work)}, "memory": {"auto_learn": False}, "next": {"think": False}, "selfcheck": {"on": False}, "brief": {"on": False},
        "telegram": {"enabled": True, "bot_token": "1:T", "owner_chat_id": CHAT, "status_messages": False, "live_steps": False},
        "whatsapp": {"enabled": True, "mode": "cloud", "phone_number_id": "1", "access_token": "x", "verify_token": "x", "app_secret": "standin", "owner_wa_id": WA, "live_steps": False}}))
    if not PAGES:
        (home / "config.json").write_text(conf)
    py = lambda code: subprocess.run([sys.executable, "-c", code], cwd=TREE, env=env, capture_output=True, text=True)      # noqa: E731
    got = None if PAGES else py(SEED)
    if got and got.returncode:
        raise SystemExit(got.stderr[-2500:])
    threading.Thread(target=stand_ins, daemon=True).start()
    boot = (f"import sys\nfrom agentos import executors, whatsapp\nexecutors.JAIL_ENFORCED = False\nwhatsapp.GRAPH = 'http://127.0.0.1:{STAND}/graph'\n"
            f"sys.argv = ['bento','serve','--port','{PORT}','--no-browser','--if-running','fail']\nfrom agentos.__main__ import main\nmain()\n")
    srv = subprocess.Popen([sys.executable, "-c", boot], cwd=TREE, env=env, stdout=(OUT / "server.log").open("w"), stderr=subprocess.STDOUT)
    cli = lambda *a: subprocess.run([sys.executable, "-m", "agentos", "channels", "news", *a], cwd=TREE, env=env, capture_output=True, text=True).stdout      # noqa: E731

    async def until(what, fn, secs=80):
        t0, got = time.time(), None
        while time.time() - t0 < secs and not got:
            with __import__("contextlib").suppress(Exception):
                got = fn()
            await asyncio.sleep(.3)
        check(bool(got), f"{what} ({time.time() - t0:.0f} s)")
        return got or {"text": "", "rows": [], "id": 0, "at": 0}
    from_bento = lambda on, *w, since=0: next((m for m in SENT if m["on"] == on and not m.get("me") and m["at"] >= since and all(x in m["text"] for x in w)), None)      # noqa: E731
    try:
        await until("the server is up, and both phones are connected", lambda: all(c["connected"] for c in call("GET", "/api/channels/news")["channels"]), 60)
        await asyncio.sleep(1)
        if not PAGES:
            t = await until("today's step comes to Telegram by itself, with nothing switched on", lambda: from_bento("tg", "Run 3 km, easy"), 150)
            await until("and to WhatsApp, with numbers", lambda: from_bento("wa", "Run 3 km, easy", "1. I did it"), 10)
            check(not from_bento("tg", "Fill the Thursday"), "nothing old is told: the phones were first seen a moment ago")
            t0 = time.time()
            say("tg", "did it this morning, 24 minutes and it felt easy")
            await until("said in words on Telegram, the agent knows which step it was and marks it done", lambda: any(s["title"] == "Run 3 km, easy" and s["state"] == "done" for s in call("GET", "/api/goals/" + call("GET", "/api/goals")["goals"][0]["id"])["steps"]), 120)
            r = await until("and answers", lambda: next((m for m in SENT if m["on"] == "tg" and not m.get("me") and m["at"] > t0), None), 60)
            print("       it said:", r["text"][:220].replace("\n", " "))
            got = py(ASK)
            check(not got.returncode, "a mission asks something " + got.stderr[-300:])
            hook = call("GET", "/api/missions/class-list-check/detail")["hook"]
            url = (hook.get("url") if isinstance(hook, dict) else hook)
            path = "/api/hooks/" + url.split("/api/hooks/", 1)[1]
            call("POST", path, {})
            q = await until("its question comes to Telegram with its answers", lambda: from_bento("tg", "second class"), 90)
            await until("and to WhatsApp", lambda: from_bento("wa", "second class", "1. Yes, on Mondays"), 10)
            say("wa", "1")
            await until("answered with a 1 on WhatsApp", lambda: from_bento("wa", "→ Yes, on Mondays"), 20)
            asks = lambda: call("GET", "/api/pursuits/" + call("GET", "/api/pursuits")["pursuits"][0]["id"]).get("waiting")       # noqa: E731
            check(not asks(), "the mission has the answer")
            done = await until("a mission started from outside tells its result on both", lambda: from_bento("tg", "Class list check") and from_bento("wa", "Class list check"), 240)
            print("       it said:", done["text"][:260].replace("\n", " "))
            m = from_bento("tg", "Class list check")
            tap(m, m["rows"][-1][-1]["callback_data"])
            menu = await until("its Mute button asks what to mute", lambda: from_bento("tg", "What should stop messaging you"), 20)
            tap(menu, menu["rows"][0][0]["callback_data"])
            await until("that one is muted", lambda: call("GET", "/api/channels/news")["muted"], 20)
            n = len(SENT)

            def again():                                                  # one address starts it at most once a minute: until then it answers 429
                try:
                    return call("POST", path, {}) is not None
                except urllib.error.HTTPError:
                    time.sleep(3)
            await until("started once more", again, 90)
            await until("it runs again", lambda: call("GET", "/api/missions/history?mission=class-list-check")["runs"][0]["status"] != "running" and len(call("GET", "/api/missions/history?mission=class-list-check")["runs"]) > 1, 200)
            await asyncio.sleep(65)
            check(not [x for x in SENT[n:] if "Class list check" in x["text"] and not x.get("me") and "Muted" not in x["text"] and "won’t" not in x["text"]], "and says nothing on either phone")
        print(cli())
        call("POST", "/api/pursuits/" + call("GET", "/api/pursuits")["pursuits"][0]["id"] + "/do", {"action": "pause"})      # its cards would cover the pictures
        await asyncio.sleep(2)
        async with async_playwright() as pw:
            b = await pw.chromium.launch()
            for size, kw in (("desk", {"viewport": {"width": 1440, "height": 900}, "device_scale_factor": 2}), ("phone", {"viewport": {"width": 390, "height": 844}, "is_mobile": True, "has_touch": True, "device_scale_factor": 3})):
                p = await (await b.new_context(reduced_motion="reduce", **kw)).new_page()
                errs = []
                p.on("pageerror", lambda e, errs=errs: errs.append(str(e)))
                await p.goto(f"http://127.0.0.1:{PORT}/")
                await p.wait_for_function("()=>typeof openApp==='function'", timeout=30000)
                await p.wait_for_timeout(2500)
                clear = "()=>document.querySelectorAll('#toasts .toast,.k-scrim').forEach(t=>t.remove())"
                await p.evaluate("()=>placeSettings('channels','Goals and missions')()")
                await p.wait_for_selector("#nw-on", timeout=15000)
                await p.wait_for_timeout(1500)
                await p.evaluate(clear)
                await p.screenshot(path=str(OUT / f"settings-{size}.png"))
                if size == "desk":
                    await p.evaluate("()=>document.getElementById('nw-k-done').click()")
                    await p.wait_for_timeout(1200)
                    check("done" in call("GET", "/api/channels/news")["quiet"], "a kind is switched off in Settings")
                    await p.evaluate("()=>document.getElementById('nw-k-done').click()")
                    await p.wait_for_timeout(1200)
                    check(not call("GET", "/api/channels/news")["quiet"], "and on again")
                gid = call("GET", "/api/goals")["goals"][0]["id"]
                pid = call("GET", "/api/pursuits")["pursuits"][0]["id"]
                for name, js in (("goal", f"goalOpen('{gid}')"), ("mission", f"pursuitOpen('{pid}')"), ("scheduled", "jobStudio('class-list-check')")):
                    try:
                        await p.evaluate("()=>{" + js + "}")
                        await p.wait_for_timeout(2600)
                        await p.evaluate(clear)
                        btn = p.locator(".win.active [data-news]:visible").last
                        check(await btn.count() == 1, f"{size}: the {name} page has its mute button: " + str(await btn.get_attribute("aria-label")))
                        await p.screenshot(path=str(OUT / f"{name}-{size}.png"))
                    except Exception as e:                            # noqa: BLE001
                        check(False, f"{size} {name}: {e}"[:300])
                if size == "phone":
                    await p.evaluate(f"()=>goalOpen('{gid}')")
                    await p.wait_for_timeout(2000)
                    await p.locator(".win.active [data-news]:visible").last.tap()
                    await p.wait_for_timeout(1200)
                    check(any(x["ref"] == "goal:" + gid for x in call("GET", "/api/channels/news")["muted"]), "muted from the goal's page with a fingertip")
                    await p.screenshot(path=str(OUT / "goal-muted-phone.png"))
                check(not errs, f"{size}: no errors on the page {errs[:2] or ''}")
            say("tg", "/news")
            await until("/news says what is muted", lambda: from_bento("tg", "Muted:"), 20)
            say("tg", "/mute")
            await until("/mute stops all of it", lambda: from_bento("tg", "Muted. Goals and missions"), 20)
            say("wa", "/unmute")
            await until("and /unmute on WhatsApp brings it back", lambda: call("GET", "/api/channels/news")["on"], 20)
            for on, title in (("tg", "Bento on Telegram"), ("wa", "Bento on WhatsApp")):
                pg = await (await b.new_context(viewport={"width": 390, "height": 844}, device_scale_factor=2)).new_page()
                await pg.set_content(transcript(on, title))
                await pg.screenshot(path=str(OUT / f"{on}.png"), full_page=True)
            pg = await (await b.new_context(viewport={"width": 1440, "height": 760}, device_scale_factor=1)).new_page()
            if not PAGES:
                await pg.set_content(board())
                await pg.screenshot(path=str(OUT / "phones.png"))
            await b.close()
        (OUT / "sent.json").write_text(json.dumps(SENT, indent=1, ensure_ascii=False, default=len))
        led = py("from agentos.memory import Store\nfor r in Store().db.execute(\"SELECT surface, reason FROM audit WHERE action='phone_news.write'\"): print('  ledger:', r[0], r[1])")
        print(led.stdout)
        check(led.stdout.count("ledger:") >= 6, "each change is a row in the ledger")
    finally:
        srv.terminate()
        srv.wait(30)
    print("\n" + ("ALL GOOD" if not BAD else f"{len(BAD)} BAD: " + "; ".join(BAD)))


if __name__ == "__main__":
    OUT.mkdir(parents=True, exist_ok=True)
    asyncio.run(main())
