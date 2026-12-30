"""One company open, in Chat: who @ reaches, what the right side shows, and a goal's questions once they are answered.

    python packaging/dev/chat-side/company.py OUT_DIR [TREE] [--phone]      (under a minute; no AI is asked anything)

Reported with pictures as "when I am on the company on the top the agents I am not getting of that in the chat" and "the ones
that are already answered are still shown there"."""
import asyncio
import json
import os
import shutil
import subprocess
import sys
import time
import urllib.request
from pathlib import Path

ARGS = [a for a in sys.argv[1:] if not a.startswith("--")]
OUT, TREE = Path(ARGS[0]).resolve(), Path(ARGS[1] if len(ARGS) > 1 else Path(__file__).resolve().parents[3]).resolve()
SIZE = "phone" if "--phone" in sys.argv else "desk"
PORT, PY = int(os.environ.get("KIT_PORT") or 20500), os.environ.get("BENTO_PY", sys.executable)
BASE, found = f"http://127.0.0.1:{PORT}", []
SEED = r'''
import json
from agentos import company, config, goals, office, pursuit as pm
from agentos.memory import Store
st, cfg = Store(), config.load_config()
for n, soul in (("price-watcher", "Watches prices."), ("paper-trader", "Writes orders on paper."), ("news-reader", "Reads the news."), ("site-writer", "Writes pages."), ("alpine-guide", "Knows walks."), ("birthday-planner", "Plans birthdays."), ("cook", "Cooks."), ("dance-teacher", "Teaches."), ("ecology-reader", "Reads."), ("film-critic", "Watches films.")):
    st.save_subagent({"name": n, "soul": soul, "tools": ["web_search"], "builtin": 0, "model": ""})
a = company.create(cfg, st, "Paper & Co")["id"]
office.save(cfg, st, {"departments": [{"name": "Website", "members": ["site-writer"], "lead": "site-writer"}]})
b = company.create(cfg, st, "Tradebook")["id"]
office.save(cfg, st, {"departments": [{"name": "Research", "members": ["price-watcher", "news-reader"], "lead": "price-watcher"}, {"name": "Trading", "members": ["paper-trader"], "lead": "paper-trader"}]})
p = pm.create(cfg, st, {"title": "Practise trading for a month", "target": "Twenty practice days", "unit": "days", "from_n": 0, "to_n": 20, "company": "none", "people": ["price-watcher"]})
pid = p["id"]
pm._set(st, pid, prepared_at=1, cleared_at=1, brief_at=1, state="active", next_look=4102444800)
st.db.execute("UPDATE goals SET company=? WHERE id=?", (b, p["goal_id"])); st.db.execute("UPDATE pursuits SET company=? WHERE id=?", (b, pid))
q = [pm.add_ask(st, pid, "question", t, w, args=json.dumps({"choices": c})) for t, w, c in (
    ("How should it get a year of prices?", "Only daily prices are on this computer.", ["Daily prices only", "I will add them"]),
    ("Which hours suit you?", "The market opens in the evening where you are.", ["Evenings", "Weekends only"]),
    ("What would you rather aim for?", "The number looks out of reach at this pace.", ["Half of it", "Keep it"]))]
pm.answer(st, q[0], True, "Daily prices only")
st.db.commit(); config.save_config(cfg)
print(json.dumps({"goal": p["goal_id"], "chat": goals.chat(st, p["goal_id"]), "asks": q}))
'''


def call(method, path, body=None):
    r = urllib.request.Request(BASE + path, method=method, data=None if body is None else json.dumps(body).encode(), headers={"Content-Type": "application/json", "Origin": BASE})
    return json.loads(urllib.request.build_opener(urllib.request.ProxyHandler({})).open(r, timeout=20).read() or b"{}")


def check(ok, what):
    print(("  ok   " if ok else "  FAIL ") + what, flush=True)
    if not ok:
        found.append(what)


async def main():
    from playwright.async_api import async_playwright
    home = OUT / "home"
    shutil.rmtree(home, ignore_errors=True)
    (home / "work").mkdir(parents=True)
    env = {k: v for k, v in os.environ.items() if not k.startswith("AGENTOS_") and "PROXY" not in k.upper()}
    env.update(AGENTOS_HOME=str(home), HOME=str(home), AGENTOS_VAULT_KEYRING="0", AGENTOS_NO_ACCOUNT_STEP="1", PYTHONPATH=str(TREE), NO_PROXY="127.0.0.1,localhost")
    (home / "config.json").write_text(json.dumps({"port": PORT, "setup_complete": True, "permissions_migrated": True, "agent_name": "Bento", "workspace": str(home / "work"), "profile": "full", "browser": {"auto": False}, "selfcheck": {"on": False}, "suggest": {"on": False}}))
    r = subprocess.run([PY, "-c", SEED], cwd=TREE, env=env, capture_output=True, text=True)
    if r.returncode:
        raise SystemExit(r.stderr[-2500:])
    ids = json.loads(r.stdout.strip().splitlines()[-1])
    srv = subprocess.Popen([PY, "-m", "agentos", "serve", "--port", str(PORT), "--no-browser"], cwd=TREE, env=env, stdout=(OUT / "server.log").open("w"), stderr=subprocess.STDOUT, start_new_session=True)
    try:
        for _ in range(160):
            try:
                call("GET", "/api/goals")
                break
            except Exception:                                         # noqa: BLE001
                time.sleep(.25)
        async with async_playwright() as pw:
            b = await pw.chromium.launch()
            kw = {"viewport": {"width": 390, "height": 844}, "is_mobile": True, "has_touch": True, "device_scale_factor": 3} if SIZE == "phone" else {"viewport": {"width": 1440, "height": 900}, "device_scale_factor": 2}
            p = await (await b.new_context(reduced_motion="reduce", **kw)).new_page()
            errs = []
            p.on("pageerror", lambda e: errs.append(str(e)))
            await p.add_init_script("if(window===top){localStorage.setItem('immersive.scene','aurora');localStorage.setItem('immersive.town','1')}")
            await p.goto(BASE)
            await p.wait_for_function("()=>typeof setImmersiveScene==='function'&&COLOOK&&COLOOK.many", timeout=30000)
            await p.evaluate("()=>{try{obClose()}catch(e){};const x=document.getElementById('ob-wiz');if(x)x.remove();openApp('chat');const w=WM.wins.get('chat');if(w&&!document.body.classList.contains('phone'))toggleMax(w)}")
            p.set_default_timeout(9000)
            await p.wait_for_timeout(1200)

            async def shot(name):
                await p.evaluate("()=>document.querySelectorAll('#toasts .toast').forEach(x=>x.remove())")
                await p.wait_for_timeout(500)
                await p.screenshot(path=str(OUT / f"co-{name}-{SIZE}.png"))
            # ---- @ ----
            await p.locator("#input").press_sequentially("@", delay=20)
            await p.locator(".ats").wait_for()
            rows = await p.evaluate("()=>[...document.querySelectorAll('.ats>*')].map(x=>x.classList.contains('ats-sec')?'# '+x.textContent:x.querySelector('.ats-name').textContent)")
            check(rows[:6] == ["# Tradebook", "Research", "Trading", "@price-watcher", "@news-reader", "@paper-trader"], f"@ starts with the open company: {rows[:9]}")
            check("@site-writer" not in rows and rows[-2:] == ["# Your other companies", "Paper & Co"], f"another company's people aren't offered, and it is by name: {rows[-3:]}")
            await shot("at")
            await p.locator("#input").press("ArrowDown")
            await p.locator("#input").press("Enter")
            check(await p.evaluate("()=>document.getElementById('input').value") == "@Trading ", "picking one writes its address")
            await p.fill("#input", "")
            # ---- the right side ----
            if SIZE == "phone":
                await p.locator("#cr-toggle").click()
            await p.locator(".cright [data-side=team]").wait_for()
            said = await p.locator(".cright").inner_text()
            check("price-watcher" in said and "site-writer" not in said, "the right side has the open company's people")
            await shot("side")
            await p.locator(".cright [data-to=Research]").click()
            check(await p.evaluate("()=>document.getElementById('input').value") == "@Research ", "pressing one starts a message to it")
            await p.fill("#input", "")
            await p.evaluate("()=>coOpenNamed('Paper & Co')")
            await p.wait_for_function("()=>COLOOK.name==='Paper & Co'")
            await p.wait_for_function("()=>/site-writer/.test((document.querySelector('.cright [data-side=team]')||{}).innerText||'')", timeout=15000)
            check("price-watcher" not in await p.locator(".cright [data-side=team]").inner_text(), "and changes with the company")
            await p.evaluate("()=>coOpenNamed('Tradebook')")
            await p.wait_for_function("()=>COLOOK.name==='Tradebook'")
            await p.wait_for_function("()=>!document.querySelector('.co-lid:not([hidden])')", timeout=15000)
            # ---- a goal's questions, in its chat ----
            await p.evaluate(f"()=>{{const w=document.querySelector('.chatwrap');w.classList.remove('rdrawer');openConv('{ids['chat']}')}}")
            card = lambda i: p.locator(f"#feed [data-goal-ask='{ids['asks'][i]}']")            # noqa: E731
            await card(0).wait_for()
            await p.wait_for_timeout(900)
            a0, a1 = await card(0).inner_text(), await card(1).inner_text()
            check("Answered" in a0 and "You said: Daily prices only" in a0 and await card(0).locator("button").count() == 0, f"the one already answered says so and asks nothing: {a0!r}")
            check("Waits for you" in a1 and await card(1).get_by_role("button", name="Evenings").count() == 1, "the one that waits is answered right here")
            await shot("asked")
            await card(1).get_by_role("button", name="Evenings").click()
            await p.wait_for_function(f"()=>/You said: Evenings/.test(document.querySelector(\"#feed [data-goal-ask='{ids['asks'][1]}']\").innerText)", timeout=9000)
            check(True, "a press in the chat answers it, and the card turns")
            call("POST", f"/api/pursuits/asks/{ids['asks'][2]}", {"yes": True, "text": "Half of it"})
            await p.wait_for_function(f"()=>/You said: Half of it/.test(document.querySelector(\"#feed [data-goal-ask='{ids['asks'][2]}']\").innerText)", timeout=9000)
            check(True, "answered somewhere else, it turns here too")
            await shot("answered")
            check(not errs, f"no errors on the page {errs[:2] or ''}")
            await b.close()
    finally:
        srv.terminate()
        try:
            srv.wait(20)
        except Exception:                                             # noqa: BLE001
            srv.kill()
    print(json.dumps({"findings": found}, ensure_ascii=False))


if __name__ == "__main__":
    asyncio.run(main())
