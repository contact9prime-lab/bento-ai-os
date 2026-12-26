"""The other notices, live, and who decides what goes where (agentos/notices.py, the grid in Settings → Channels).

    python packaging/dev/goal-news/notices.py OUT_DIR [TREE]

A real `bento serve` with two accounts and real Claude Code, the same stand-in Telegram and WhatsApp as run.py. Ada
has both phones and looks after the computer, Bo has none yet. A schedule of Ada's runs and its answer comes to both
phones; a note sent with `notify` comes too; Ada switches notes off on WhatsApp in the grid and the next one comes to
Telegram only; then she sets Bo's, and Bo's page shows it. Desktop and phone, pressed, and read back from the server."""
import asyncio
import contextlib
import json
import os
import shutil
import subprocess
import sys
import threading
import time
import urllib.error
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import run as R                                                       # noqa: E402

PW = "correct horse 1"
SEED = f'''
import time
from agentos import config as c, users
ada = users.create("ada", "{PW}", role="admin", display="Ada")["id"]
bo = users.create("bo", "{PW}", display="Bo")["id"]
with users.as_user(bo):
    cb = users.cfg_for(bo); cb["setup_complete"] = True; c.save_config(cb)
with users.as_user(ada):
    s = users.store_for(ada)
    s.add_task("Say in one short sentence how many days a leap year has, and why.", "daily", 86400, "08:00", time.time() + 25)
    s.tg_upsert_chat({R.CHAT}, "Ada", "", "private"); s.tg_set_allowed({R.CHAT}, 1, by="the run")
    s.wa_upsert_chat("{R.WA}", "Ada"); s.wa_set_allowed("{R.WA}", 1, "the run")
'''


async def main():
    from playwright.async_api import async_playwright
    out, tree, home = R.OUT, R.TREE, R.OUT / "home"
    shutil.rmtree(home, ignore_errors=True)
    (home / "work").mkdir(parents=True)
    env = {**os.environ, "AGENTOS_HOME": str(home), "AGENTOS_VAULT_KEYRING": "0", "AGENTOS_NO_ACCOUNT_STEP": "1", "PYTHONPATH": str(tree), "AGENTOS_TELEGRAM_API": f"http://127.0.0.1:{R.STAND}"}
    env["NO_PROXY"] = env["no_proxy"] = ",".join(x for x in (env.get("NO_PROXY", ""), "127.0.0.1,localhost") if x)
    (home / "config.json").write_text(json.dumps({
        "port": R.PORT, "setup_complete": True, "permissions_migrated": True, "agent_name": "Bento", "workspace": str(home / "work"), "engine": "claude-code", "netwatch": {"mode": "off"},
        "browser": {"auto": False}, "pool": {"on": False}, "sandbox": {"root": str(home / "work")}, "memory": {"auto_learn": False}, "next": {"think": False}, "selfcheck": {"on": False}, "brief": {"on": False},
        "suggest": {"on": False}, "telegram": {"enabled": True, "bot_token": "1:T", "owner_chat_id": R.CHAT, "status_messages": False, "live_steps": False},
        "whatsapp": {"enabled": True, "mode": "cloud", "phone_number_id": "1", "access_token": "x", "verify_token": "x", "app_secret": "standin", "owner_wa_id": R.WA, "live_steps": False}}))
    py = lambda code: subprocess.run([sys.executable, "-c", code], cwd=tree, env=env, capture_output=True, text=True)      # noqa: E731
    got = py(SEED)
    if got.returncode:
        raise SystemExit(got.stderr[-2500:])
    threading.Thread(target=R.stand_ins, daemon=True).start()
    boot = (f"import sys\nfrom agentos import executors, whatsapp\nexecutors.JAIL_ENFORCED = False\nwhatsapp.GRAPH = 'http://127.0.0.1:{R.STAND}/graph'\n"
            f"sys.argv = ['bento','serve','--port','{R.PORT}','--no-browser','--if-running','fail']\nfrom agentos.__main__ import main\nmain()\n")
    srv = subprocess.Popen([sys.executable, "-c", boot], cwd=tree, env=env, stdout=(out / "server.log").open("w"), stderr=subprocess.STDOUT)

    def up():
        with contextlib.suppress(urllib.error.HTTPError):             # refused without a sign-in: it is up
            R.call("GET", "/api/setup")
        return True
    said = lambda on, *w: next((m for m in R.SENT if m["on"] == on and all(x in m["text"] for x in w)), None)              # noqa: E731

    async def until(what, fn, secs=60):
        t0, got_ = time.time(), None
        while time.time() - t0 < secs and not got_:
            try:
                got_ = fn()
                got_ = await got_ if asyncio.iscoroutine(got_) else got_
            except Exception:                                         # noqa: BLE001
                got_ = None
            await asyncio.sleep(.3)
        R.check(bool(got_), f"{what} ({time.time() - t0:.0f} s)")
        return got_
    try:
        async with async_playwright() as p:
            b = await p.chromium.launch(executable_path="/opt/pw-browsers/chromium", args=["--no-sandbox"])
            errs = []

            async def person(name, phone=False):
                c = await b.new_context(viewport={"width": 390, "height": 844} if phone else {"width": 1440, "height": 900}, device_scale_factor=2, has_touch=phone, is_mobile=phone, reduced_motion="reduce")
                r = await c.request.post(f"http://127.0.0.1:{R.PORT}/api/users/login", data={"name": name, "password": PW})
                assert r.ok, await r.text()
                return c

            async def grid(c, shot):
                pg = await c.new_page()
                pg.on("pageerror", lambda e: errs.append(str(e)))
                await pg.goto(f"http://127.0.0.1:{R.PORT}/")
                await pg.wait_for_function("() => typeof placeSettings === 'function' && typeof APPS !== 'undefined'")
                await pg.wait_for_timeout(2500)
                await pg.evaluate("() => placeSettings('channels','What Bento tells you')()")
                await pg.wait_for_selector(".nwg input", timeout=20000)
                await pg.wait_for_timeout(900)
                await pg.screenshot(path=str(out / f"{shot}.png"))
                return pg

            async def news(c, user=""):
                return await (await c.request.get(f"http://127.0.0.1:{R.PORT}/api/channels/news" + (f"?user={user}" if user else ""))).json()
            await until("the server is up", lambda: up(), 60)
            ada = await person("ada")

            async def both():
                return all(x["connected"] for x in (await news(ada))["channels"])
            await until("Ada's two phones are connected", both, 60)
            await until("her schedule's answer comes to Telegram by itself, whole", lambda: said("tg", "⏱", "366"), 150)
            await until("and to WhatsApp", lambda: said("wa", "366"), 15)
            note = lambda t: ada.request.post(f"http://127.0.0.1:{R.PORT}/api/tool", data={"name": "notify", "args": {"title": t, "message": "The kiln has cooled."}})      # noqa: E731
            r = await (await note("You can open the kiln")).json()
            R.check("Telegram" in json.dumps(r) and "WhatsApp" in json.dumps(r), "the note's sender is told where it went: " + json.dumps(r)[:160])
            await until("a note comes to both", lambda: said("tg", "open the kiln") and said("wa", "open the kiln"), 15)

            pg = await grid(ada, "grid-desk")
            await pg.click(".nwg label:has(input[data-k=note][data-c=whatsapp])")
            await pg.wait_for_timeout(900)
            R.check((await news(ada))["no"] == ["note:whatsapp"], "one press switches notes off on WhatsApp only")
            await note("Glaze order is in")
            await until("the next note comes to Telegram", lambda: said("tg", "Glaze order"), 15)
            await asyncio.sleep(3)
            R.check(not said("wa", "Glaze order"), "and not to WhatsApp")
            who = (await news(ada))["accounts"]
            bo = next(a["id"] for a in who if a["name"] == "Bo")
            await pg.select_option("#nw-who", bo)
            await pg.wait_for_function("() => /Message Bo/.test(document.getElementById('chan-news').textContent)")
            await pg.wait_for_timeout(600)
            await pg.screenshot(path=str(out / "grid-bo-desk.png"))
            for k in ("done", "bento"):
                await pg.click(f".nwg label:has(input[data-k={k}][data-c=telegram])")
                await pg.wait_for_timeout(700)
            R.check((await news(ada, bo))["no"] == ["done:telegram", "bento:telegram"], "Ada sets Bo's")
            R.check((await news(ada))["no"] == ["note:whatsapp"], "and her own stay as they were")

            boc = await person("bo", phone=True)
            r = await boc.request.get(f"http://127.0.0.1:{R.PORT}/api/channels/news?user={next(a['id'] for a in who if a['me'])}")
            R.check(r.status == 403, "Bo can't see or set Ada's")
            pb = await grid(boc, "grid-phone")
            R.check(not await pb.query_selector("#nw-who") and not await pb.is_checked(".nwg input[data-k=done][data-c=telegram]"), "Bo's own page shows what Ada set, with nobody else to pick")
            box = await pb.evaluate("()=>[...document.querySelectorAll('.nwg-c')].map(e=>{const r=e.getBoundingClientRect();return [Math.round(r.width),Math.round(r.height),r.right<=innerWidth]})")
            R.check(all(w >= 44 and h >= 44 and fits for w, h, fits in box), f"every switch is a fingertip wide and on the screen: {box[0]}")
            el = await pb.query_selector(".nwg label:has(input[data-k=bento][data-c=telegram])")
            await el.scroll_into_view_if_needed()
            await el.tap()
            await pb.wait_for_timeout(900)
            R.check((await news(boc))["no"] == ["done:telegram"], "and Bo can change it back with a fingertip")
            await pb.screenshot(path=str(out / "grid-phone-2.png"))
            R.check(not errs, "no errors on the pages " + "; ".join(errs)[:300])
            pt = await (await b.new_context(viewport={"width": 430, "height": 300}, device_scale_factor=2)).new_page()
            for on, title in (("tg", "Bento on Telegram"), ("wa", "Bento on WhatsApp")):
                await pt.set_content(R.transcript(on, title))
                await pt.screenshot(path=str(out / f"{on}.png"), full_page=True)
            await b.close()
        print(subprocess.run([sys.executable, "-m", "agentos", "channels", "news"], cwd=tree, env=env, capture_output=True, text=True).stdout)
    finally:
        srv.terminate()
        srv.wait(30)
    print("\n" + ("ALL GOOD" if not R.BAD else f"{len(R.BAD)} BAD: " + "; ".join(R.BAD)))


if __name__ == "__main__":
    R.OUT.mkdir(parents=True, exist_ok=True)
    asyncio.run(main())
