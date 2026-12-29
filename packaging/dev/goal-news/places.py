"""A goal with a chat of its own: two goals in two Telegram groups, a third in the person's own chat, on a real server.

    python packaging/dev/goal-news/places.py OUT_DIR [TREE]

Asked for as "for different goals we should be able to assign different groups on the channels to avoid flooding the
place". The stand-in Telegram is run.py's; no AI is needed. It says /here in one group as the owner, picks the other
group from the goal's page, lets each goal ask a question, has somebody else in the group tap the answer (nothing may
happen) and then the owner, takes a group away, and photographs the three chats and the page at both sizes."""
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
from run import CHAT, CHAT_CSS, OUT, PORT, SENT, STAND, TREE, bubbles, call, check, say, tap  # noqa: E402

POTTERY, ROOM, BO = {"id": -1002003001, "title": "Pottery class"}, {"id": -1002003002, "title": "Second room"}, 4242
SEED = f'''
import datetime as dt, time
from agentos import config as c, goals, pursuit as pm
from agentos.memory import Store
cfg, store = c.load_config(), Store()
now = time.time(); day = lambda n: (dt.date.today() + dt.timedelta(days=n)).isoformat()
store.save_subagent({{"name": "ivy", "soul": "Fills classes and writes to people.", "tools": ["recall"], "builtin": 0, "model": ""}})
goals.create(cfg, store, "Run a 5k race", target="Finish it without walking", due=day(60), look="off", plan=[{{"title": "Run 3 km, easy", "due": day(0)}}])
for title, target in (("Fill the Thursday pottery class", "All 40 places taken"), ("Find a second room for Mondays", "A room within ten minutes' walk")):
    p = pm.create(cfg, store, {{"title": title, "target": target, "unit": "places", "from_n": 12, "to_n": 40, "due": day(62), "company": "none", "people": ["ivy"]}}, now)
    pm._set(store, p["id"], prepared_at=now, cleared_at=now, brief_at=now, next_look=now + 86400 * 3, look_why="Answers take two days")
store.tg_upsert_chat({CHAT}, "Ada", "", "private"); store.tg_set_allowed({CHAT}, 1, by="the run")
for cid, title in (({POTTERY["id"]}, "{POTTERY["title"]}"), ({ROOM["id"]}, "{ROOM["title"]}")):
    store.tg_upsert_chat(cid, title, "", "supergroup"); store.tg_set_allowed(cid, 1, by="the run")
'''
ASK = '''
import json, sys
from agentos import pursuit as pm
from agentos.memory import Store
store = Store(); p = next(x for x in pm.listing(store, "active") if sys.argv[1] in x["title"])
pm.add_ask(store, p["id"], "question", sys.argv[2], sys.argv[3], args=json.dumps({"choices": sys.argv[4].split("|")}))
'''
GONE = f'''
from agentos.memory import Store
Store().tg_set_allowed({ROOM["id"]}, 0, by="the run")
'''


def chat(cid, title, sub=""):
    ms = [m for m in SENT if m["on"] == "tg" and m.get("chat") == cid]
    return f'<section><h1>{title}<small>{sub}</small></h1><main>{bubbles(ms)}</main></section>'


def board():
    return (f"<!doctype html><meta charset=utf-8><style>{CHAT_CSS}body{{display:flex;gap:26px;padding:34px;background:#eceae4;align-items:stretch;height:832px;box-sizing:border-box}}"
            "section{flex:1;background:#dfe5ea;border-radius:26px;overflow:hidden;box-shadow:0 12px 34px #0002}h1 small{display:block;font-weight:400;color:#64748b;font-size:12px;margin-top:2px}</style>"
            + chat(CHAT, "Bento", "your own chat") + chat(POTTERY["id"], POTTERY["title"], "a group, 6 members") + chat(ROOM["id"], ROOM["title"], "a group, 3 members"))


async def main():
    home = OUT / "home"
    shutil.rmtree(home, ignore_errors=True)
    (home / "work").mkdir(parents=True)
    env = {**{k: v for k, v in os.environ.items() if not k.startswith("AGENTOS_")}, "AGENTOS_HOME": str(home), "HOME": str(home), "AGENTOS_VAULT_KEYRING": "0", "AGENTOS_NO_ACCOUNT_STEP": "1",
           "PYTHONPATH": str(TREE), "AGENTOS_TELEGRAM_API": f"http://127.0.0.1:{STAND}", "NO_PROXY": "127.0.0.1,localhost", "no_proxy": "127.0.0.1,localhost"}
    (home / "config.json").write_text(json.dumps({
        "port": PORT, "setup_complete": True, "permissions_migrated": True, "agent_name": "Bento", "workspace": str(home / "work"), "netwatch": {"mode": "off"}, "browser": {"auto": False},
        "pool": {"on": False}, "sandbox": {"root": str(home / "work")}, "memory": {"auto_learn": False}, "next": {"think": False}, "selfcheck": {"on": False}, "brief": {"on": False},
        "phone_news": {"pics": False, "no": ["trouble:telegram"]}, "telegram": {"enabled": True, "bot_token": "1:T", "owner_chat_id": CHAT, "status_messages": False, "live_steps": False, "groups": True}}))
    py = lambda code, *a: subprocess.run([sys.executable, "-c", code, *a], cwd=TREE, env=env, capture_output=True, text=True)      # noqa: E731
    got = py(SEED)
    if got.returncode:
        raise SystemExit(got.stderr[-2500:])
    threading.Thread(target=run.stand_ins, daemon=True).start()
    boot = f"import sys\nsys.argv = ['bento','serve','--port','{PORT}','--no-browser','--if-running','fail']\nfrom agentos.__main__ import main\nmain()\n"
    srv = subprocess.Popen([sys.executable, "-c", boot], cwd=TREE, env=env, stdout=(OUT / "server.log").open("w"), stderr=subprocess.STDOUT)

    async def until(what, fn, secs=25):
        t0, got = time.time(), None
        while time.time() - t0 < secs and not got:
            with __import__("contextlib").suppress(Exception):
                got = fn()
            await asyncio.sleep(.25)
        check(bool(got), f"{what} ({time.time() - t0:.0f} s)")
        return got or {"text": "", "rows": [], "id": 0, "at": 0, "chat": 0}
    last = lambda cid, *w, since=0: next((m for m in reversed(SENT) if m["on"] == "tg" and m.get("chat") == cid and not m.get("me") and m["at"] >= since and all(x in m["text"] for x in w)), None)      # noqa: E731
    press = lambda m, label: next((b["callback_data"] for r in m["rows"] for b in r if label in b["text"]), "")      # noqa: E731
    places = lambda: call("GET", "/api/channels/news")["places"]                                                        # noqa: E731
    try:
        await until("Telegram is connected", lambda: next(c for c in call("GET", "/api/channels/news")["channels"] if c["id"] == "telegram")["connected"], 60)
        await asyncio.sleep(1)
        gs = {g["title"]: g for g in call("GET", "/api/goals")["goals"]}
        pottery, room = gs["Fill the Thursday pottery class"], gs["Find a second room for Mondays"]
        # 1. said in the group it is about, by the owner; and by somebody else, who may not
        say("tg", "/here fill the thursday", who=BO, group=POTTERY)
        await until("somebody else in the group can't move a goal's news", lambda: last(POTTERY["id"], "owner of this machine only"))
        check(not places(), "and nothing was changed")
        say("tg", "/here fill the thursday", group=POTTERY)
        await until("/here from the owner, in the group, moves the goal there", lambda: last(POTTERY["id"], "tells its news here from now on", "Only the person whose goal"))
        # 2. from the goal's page: a chat that isn't theirs is refused, their own group is taken and said in that group
        try:
            call("PUT", "/api/channels/news", {"ref": "goal:" + room["id"], "title": room["title"], "channel": "telegram", "chat": "-100999"})
            check(False, "a chat that isn't one of theirs is refused")
        except Exception as e:                                         # noqa: BLE001
            check("400" in str(e), "a chat that isn't one of theirs is refused")
        got = call("PUT", "/api/channels/news", {"ref": "goal:" + room["id"], "title": room["title"], "channel": "telegram", "chat": str(ROOM["id"]), "name": "typed by the page"})
        check(got["ok"] and "“Second room”" in got["said"], "the page gives the other goal its group, named from the chat itself: " + got.get("said", "")[:90])
        await until("and it says so in that group first", lambda: last(ROOM["id"], "tells its news here from now on", "Only the person whose goal"))
        check(sorted(p["name"] for p in places()) == ["Pottery class", "Second room"] and all(p["ok"] for p in places()), "both are listed in Settings, and both can be written to")
        # 3. each goal asks in its own group, the third in the person's own chat
        t0 = time.time()
        py(ASK, "pottery", "Can we open a second class?", "31 people want Thursday and there are 40 places.", "Yes, open it|Not yet")
        py(ASK, "second room", "Is 220 a month too much?", "The hall on Mill Lane asks 220.", "It's fine|Too much")
        py("import time\nfrom agentos import goals\nfrom agentos.memory import Store\ngoals.file_due(Store(), time.time())")
        a = await until("the pottery goal asks in its group", lambda: last(POTTERY["id"], "second class", since=t0), 100)
        b = await until("the room goal asks in its group", lambda: last(ROOM["id"], "220 a month", since=t0), 40)
        c = await until("today's step for the third goal comes to the person's own chat", lambda: last(CHAT, "Run 3 km", since=t0), 40)
        check(not last(CHAT, "second class", since=t0) and not last(CHAT, "220 a month", since=t0), "and neither question is in the person's own chat")
        check("Only the person whose goal this is can answer" in a["text"] and press(a, "Yes, open it"), "the group's message says who can answer, with the owner's buttons under it")
        check("Only the person" not in c["text"], "their own chat reads as it always did")
        # 4. somebody else taps: nothing. The owner taps: answered
        tap(a, press(a, "Yes, open it"), who=BO, group=POTTERY)
        await asyncio.sleep(3)
        waiting = lambda: [x for x in call("GET", "/api/brief").get("items", []) if "second class" in (x.get("title") or "") and x.get("state") == "open"]      # noqa: E731
        check(bool(waiting()), "somebody else's tap answers nothing")
        tap(a, press(a, "Yes, open it"), group=POTTERY)
        await until("the owner's tap in the group answers it", lambda: not waiting() or "Yes, open it" in next(x for x in SENT if x["id"] == a["id"])["text"], 25)
        # 5. a group that is gone: the goal's news comes to the person's own chat, and Settings says so
        py(GONE)
        t1 = time.time()
        py(ASK, "second room", "Shall I book a viewing?", "Thursday at six is free.", "Book it|Not yet")
        await until("with its group gone, that goal asks in the person's own chat", lambda: last(CHAT, "book a viewing", since=t1), 100)
        check(not last(ROOM["id"], "book a viewing", since=t1), "and nothing more is sent to the group")
        gone = next(p for p in places() if p["name"] == "Second room")
        check(not gone["ok"] and "own chat" in gone["why"], "Settings says that chat isn't theirs any more: " + gone["why"][:70])
        from playwright.async_api import async_playwright
        async with async_playwright() as pw:
            br = await pw.chromium.launch()
            pg = await (await br.new_context(viewport={"width": 1440, "height": 900}, device_scale_factor=2)).new_page()
            await pg.set_content(board())
            await pg.wait_for_timeout(500)
            await pg.screenshot(path=str(OUT / "chats.png"))
            for w, h, tag in ((1440, 900, "desk"), (390, 844, "phone")):
                ctx = await br.new_context(viewport={"width": w, "height": h}, device_scale_factor=2, reduced_motion="reduce", **({"has_touch": True, "is_mobile": True} if w < 500 else {}))
                pg = await ctx.new_page()
                await pg.goto(f"http://127.0.0.1:{PORT}/", wait_until="domcontentloaded")
                await pg.wait_for_timeout(3500)
                await pg.evaluate(f"()=>{{openApp('goals');goalOpen('{pottery['id']}')}}")
                bell = pg.locator("[data-news]").first
                await bell.wait_for(timeout=15000)
                await pg.wait_for_timeout(1500)
                check((await bell.get_attribute("data-news")) == "placed" and "Pottery class" in await bell.inner_text(), f"{tag}: the bell on the goal's page says where it talks")
                await pg.screenshot(path=str(OUT / f"goal-{tag}.png"))
                await bell.click()
                sel = pg.locator(".k-sheet select[data-news=telegram]")
                await sel.wait_for(timeout=8000)
                opts = await sel.locator("option").all_inner_texts()
                check(any("Pottery class" in o for o in opts) and not any("Second room" in o for o in opts) and opts[0].startswith("Your own"), f"{tag}: the sheet offers their own chats only, and not the group that is gone: {opts}")
                box = await pg.locator(".k-sheet").bounding_box()
                check(box["x"] >= 0 and box["x"] + box["width"] <= w + 1 and box["y"] + box["height"] <= h + 1, f"{tag}: the sheet fits the screen")
                if tag == "phone":
                    small = await pg.evaluate("()=>[...document.querySelectorAll('.k-sheet select,.k-sheet button,.k-sheet .k-check')].filter(e=>e.getBoundingClientRect().height<43.5).map(e=>e.className+' '+Math.round(e.getBoundingClientRect().height))")
                    check(not small, f"phone: every control in the sheet is a fingertip tall {small}")
                await pg.screenshot(path=str(OUT / f"sheet-{tag}.png"))
                if tag == "desk":
                    await pg.locator(".k-sheet button[aria-label=Close]").click()
                    await pg.evaluate("()=>placeSettings('channels')()")
                    row = pg.locator("#chan-news button", has_text="Back to my chat").first
                    await row.wait_for(state="attached", timeout=15000)
                    await pg.evaluate("()=>{const b=document.querySelector('#nw-p-0');if(typeof setSubReveal==='function')setSubReveal(b)}")     # a long tab shows one section at a time
                    await row.wait_for(timeout=8000)
                    await row.scroll_into_view_if_needed()
                    await pg.wait_for_timeout(600)
                    await pg.screenshot(path=str(OUT / "settings-desk.png"))
                    await pg.locator("#chan-news button", has_text="Back to my chat").nth(1).click()
                    await until("Back to my chat in Settings brings a goal home", lambda: len(places()) == 1, 15)
                await ctx.close()
            await br.close()
        out = subprocess.run([sys.executable, "-m", "agentos", "channels", "news"], cwd=TREE, env=env, capture_output=True, text=True).stdout
        check("→ Fill the Thursday pottery class: in “Pottery class” on Telegram" in out, "the terminal lists it")
        (OUT / "terminal.txt").write_text(out)
        (OUT / "sent.json").write_text(json.dumps(SENT, indent=1, ensure_ascii=False, default=len))
    finally:
        srv.terminate()
        srv.wait(30)
    print("\n" + ("ALL GOOD" if not run.BAD else f"{len(run.BAD)} BAD: " + "; ".join(run.BAD)))


if __name__ == "__main__":
    OUT.mkdir(parents=True, exist_ok=True)
    asyncio.run(main())
