"""A money mission, pressed end to end: on paper, real, allowed inside limits, over them, and the stop.

    BENTO_PY=.venv/bin/python <python with playwright> packaging/dev/missions-alone/limits.py OUT_DIR [TREE]

A real `bento serve` on a throwaway home, the scripted model (brain.py) and the stand-in broker (broker_mcp.py:
simulated prices, a record of each order that reached it). Every control is pressed on a page and read back
from the server and from the broker's own record. About a minute and a half."""
import asyncio
import json
import os
import shutil
import subprocess
import time

import run as R
from run import BASE, HERE, MEASURE, OUT, PORT, PY, TREE, call, check, page

SEED = ("from agentos import config as c\nfrom agentos.memory import Store\ns=Store()\n"
        "s.save_subagent({'name':'trader','soul':'Reads prices and places orders.','tools':['recall','save_report'],'builtin':0,'model':''})\n")


async def main():
    from playwright.async_api import async_playwright
    home, book = OUT / "home", OUT / "broker.json"
    shutil.rmtree(home, ignore_errors=True)
    book.unlink(missing_ok=True)
    (home / "work").mkdir(parents=True)
    env = {k: v for k, v in os.environ.items() if not k.startswith("AGENTOS_") and "PROXY" not in k.upper()}
    env.update(AGENTOS_HOME=str(home), HOME=str(home), AGENTOS_VAULT_KEYRING="0", AGENTOS_NO_ACCOUNT_STEP="1", PYTHONPATH=str(TREE), NO_PROXY="127.0.0.1,localhost")
    (home / "config.json").write_text(json.dumps({
        "port": PORT, "setup_complete": True, "permissions_migrated": True, "agent_name": "Bento", "workspace": str(home / "work"), "default_model": "custom/fake-1",
        "netwatch": {"mode": "off"}, "browser": {"auto": False}, "pool": {"on": False}, "autonomy": "balanced", "sandbox": {"root": str(home / "work")},
        "memory": {"inject_facts": 0, "auto_learn": False}, "pricing": {"custom/fake-1": {"in": 0, "out": 0}}, "pricing_skip": ["custom/fake-1"],
        "mcp_servers": {"broker": {"transport": "stdio", "command": PY, "args": f"{HERE / 'broker_mcp.py'} {book} 100", "enabled": True}},
        "providers": {"custom": {"enabled": True, "base_url": f"http://127.0.0.1:{PORT + 1}/v1", "api_key": "", "models": ["fake-1"]}}}))
    subprocess.run([PY, "-c", SEED], cwd=TREE, env=env, check=True)
    brain = subprocess.Popen([PY, str(HERE / "brain.py"), str(PORT + 1)], env=env, stdout=(OUT / "brain.log").open("w"), stderr=subprocess.STDOUT)
    srv = subprocess.Popen([PY, "-m", "agentos", "serve", "--port", str(PORT), "--host", "127.0.0.1", "--no-browser"], cwd=TREE, env=env, stdout=(OUT / "server.log").open("w"), stderr=subprocess.STDOUT)
    try:
        for _ in range(240):
            try:
                if any(s.get("status") == "connected" for s in call("GET", "/api/mcp", t=3).get("servers") or []):
                    break
            except Exception:                                         # noqa: BLE001
                pass
            time.sleep(.25)
        async with async_playwright() as pw:
            await walk(await pw.chromium.launch(), book, env)
    finally:
        srv.terminate()
        brain.terminate()
        srv.wait(20)
    print("\nFINDINGS", json.dumps(R.FINDINGS, indent=1))


async def walk(b, book, env):
    desk, phone = await page(b, "desk"), await page(b, "phone")
    orders = lambda: json.loads(book.read_text())["orders"] if book.exists() else []          # noqa: E731
    one = lambda: call("GET", "/api/pursuits/" + call("GET", "/api/pursuits")["pursuits"][0]["id"])          # noqa: E731

    async def until(what, fn, secs=40):
        ok = None
        for _ in range(int(secs * 4)):
            ok = fn()
            if ok:
                break
            await desk.wait_for_timeout(250)
        check(bool(ok), what)
        return ok or {}

    async def shot(name, root="none", sizes=("desk", "phone")):
        for size, p in (("desk", desk), ("phone", phone)):
            if size not in sizes:
                continue
            await p.wait_for_timeout(900)
            await p.screenshot(path=str(OUT / f"{name}-{size}.png"))
            m = await p.evaluate(MEASURE, [root, 43.5])
            check(not m["wide"] and not m["hit"] and (size == "desk" or not m["small"]), f"{size} {name}: fits, nothing on another, a fingertip tall {'' if not (m['wide'] or m['hit'] or m['small']) else m}")

    async def both(js, wait=1600):
        for p in (desk, phone):
            await p.evaluate("()=>{document.querySelectorAll('#toasts .toast,.k-scrim').forEach(t=>t.remove());" + js + "}")
            await p.wait_for_timeout(wait)

    async def settled(n=60):
        return await until("it settles", lambda: one()["doing"]["title"] == "Sleeping", n)
    money = lambda: next((a for a in sorted(one()["waiting"], key=lambda a: -a.get("at", 0)) if a.get("risk") == "money"), None)          # noqa: E731

    d = call("POST", "/api/pursuits/draft", {"text": "Turn my 100 dollars into 500 by trading shares, by yourself"})
    check(d["services"] == ["broker"] and "money" in d["risks"], "the draft names the broker and says money")
    await both(f"pursuitNew('');winRoom(goalWin(),1240);PURSUIT.draft={json.dumps(d)};goalPaint()")
    await both(f"PURSUIT.draft={json.dumps(d)};refreshApp('jobs')")
    await shot("setup")
    k = desk.locator(".win .k").first
    check(await k.get_by_label("Practise first", exact=False).is_checked() and await k.get_by_label("broker.", exact=False).is_checked(), "practise first and the broker are ticked, and can be unticked")
    await k.locator("[data-pursuit=start]").click()
    await until("Start makes it", lambda: call("GET", "/api/pursuits")["pursuits"])
    pid = one()["id"]
    await until("its first order is on paper", lambda: "1 order" in (one()["paper_words"] or ""), 60)
    await settled()
    check(not orders() and not money(), "nothing reached the broker, and nothing was asked")
    await both(f"pursuitOpen('{pid}')", 2200)
    await shot("paper")
    await phone.get_by_role("button", name="Use real money", exact=True).click()
    await phone.wait_for_timeout(600)
    await phone.screenshot(path=str(OUT / "real-phone.png"))
    await phone.locator(".dlg, .osdlg, [role=dialog]").get_by_role("button", name="Use real money", exact=True).last.click()
    await until("a person's press makes it real", lambda: not one()["paper"])
    call("POST", f"/api/pursuits/{pid}/do", {"action": "wake"})
    a = await until("a real order is kept for a yes", money, 60)
    check(not orders(), "and not one has gone")
    await settled()
    await both(f"pursuitOpen('{pid}')", 2200)
    await shot("asked")
    for p in (desk, phone):
        await p.get_by_role("button", name="Read it", exact=True).first.click()
        await p.get_by_role("button", name="Allow this kind…", exact=True).first.click()
    for p in (desk, phone):
        sh = p.locator(".k-sheet")
        await sh.locator(".k-row", has_text="symbol").locator("select").select_option("change")      # which share may differ
        await sh.get_by_label("One, at most").fill("25")
        await sh.get_by_label("A day, at most").fill("45")
        await sh.get_by_label("Times a day").fill("5")
        await sh.get_by_label("In", exact=True).fill("$")
    await shot("allow", ".k-sheet")
    await desk.locator(".k-sheet").get_by_role("button", name="Cancel").click()
    await phone.locator("[data-ask=allow]").click()
    await until("a yes on the phone does the one that waited", lambda: len(orders()) == 1)
    v = one()
    check(len(v["allows"]) == 1 and "$25 each" in v["allows"][0]["words"], f"and allows ones like it: {v['allows'] and v['allows'][0]['words']}")
    await both("pursuitTab('plan')")
    await desk.get_by_label("Falls to").fill("80")
    await desk.get_by_role("button", name="Set the stop", exact=True).click()
    await until("a stop on the balance it read", lambda: one()["floor"].get("low") == 80)
    call("POST", f"/api/pursuits/{pid}/do", {"action": "wake"})
    await until("the next order goes without asking", lambda: len(orders()) == 2, 60)
    check(not money(), "and nothing waits")
    await settled()
    check(any("below 90" in x for x in one()["wakes"]), f"it says what would wake it early: {one()['wakes']}")
    await both("pursuitTab('plan');setTimeout(()=>[...document.querySelectorAll('.k-card')].find(c=>c.textContent.startsWith('What it may do'))?.scrollIntoView(),900)", 2200)
    await shot("may")
    await both("pursuitTab('ran')")
    await shot("done")
    if not money():
        call("POST", f"/api/pursuits/{pid}/do", {"action": "wake"})
    a = await until("over the day's limit it asks", money, 60)
    check("45 a day" in a.get("sub", "") and len(orders()) == 2, "and says which limit: " + a.get("sub", "")[:120].replace("\n", " "))
    await settled()
    await both(f"pursuitOpen('{pid}');goalRoot().scrollTop=0", 2200)
    check("45 a day" in await p.locator(".win .k").first.inner_text(), "the row says which limit it would pass")
    await shot("over")
    call("POST", f"/api/pursuits/asks/{a['id']}", {"yes": True, "allow": {**a["allow"], "change": ["symbol"], "each": 25, "day": 500, "times": 9, "unit": "$"}})
    await until("a wider yes does it", lambda: len(orders()) == 3)
    bk = json.loads(book.read_text())
    bk["cash"] -= 30                                                  # the account loses money while nobody looks
    book.write_text(json.dumps(bk))
    from_db = "from agentos.memory import Store;s=Store();s.db.execute('UPDATE pursuit_reads SET at=at-3600');s.db.commit()"
    subprocess.run([PY, "-c", from_db], cwd=TREE, env=env, check=True)          # an hour passes since it was read
    call("POST", f"/api/pursuits/{pid}/do", {"action": "wake"})
    a = await until("at the stop it asks instead", lambda: next((x for x in one()["waiting"] if "your stop" in x.get("sub", "")), None), 60)
    check("at your stop of 80" in a.get("sub", "") and "quity" in a.get("sub", "") and not one()["allows"] and len(orders()) == 3, "and every money yes is taken back: " + a.get("sub", "")[:140].replace("\n", " "))
    await settled()
    await both(f"pursuitOpen('{pid}')", 2200)
    await shot("stopped")
    t = subprocess.run([PY, "-m", "agentos", "mission", "show", one()["flow"], "--lines", "12"], cwd=TREE, env=env, capture_output=True, text=True)
    (OUT / "terminal.txt").write_text(t.stdout + t.stderr)
    t = subprocess.run([PY, "-m", "agentos", "mission", "allow", a["id"], "--each", "25", "--per-day", "60", "--change", "symbol", "--unit", "$", "--yes"], cwd=TREE, env=env, capture_output=True, text=True, input="y\n")
    (OUT / "terminal.txt").open("a").write("\n$ bento mission allow\n" + t.stdout + t.stderr)
    check(len(one()["allows"]) == 1, "a terminal allows a kind too")
    check(not (desk.errs or phone.errs), f"no errors on the page {(desk.errs + phone.errs)[:2] or ''}")
    await b.close()


if __name__ == "__main__":
    asyncio.run(main())
