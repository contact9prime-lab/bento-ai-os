"""A blanket goal, narrowed down first: "turn 200 dollars into 1,000".

    BENTO_PY=.venv/bin/python <python with playwright> packaging/dev/missions-alone/narrow.py OUT_DIR [TREE]

A real `bento serve` on a throwaway home, the scripted model (brain.py) and the stand-in broker. Asked in chat, it asks
back; the answers are tapped on a phone; it studies, two of its people argue, and one brief waits for a yes. Nothing the
brief names may exist before that yes. About a minute."""
import asyncio
import json
import os
import shutil
import subprocess
import time

import run as R
from run import BASE, HERE, MEASURE, OUT, PORT, PY, TREE, call, check, page

SEED = ("from agentos import config as c, company\nfrom agentos.memory import Store\ncfg,s=c.load_config(),Store()\ncompany.create(cfg,s,'Small Bets','A small account, traded with care','')\ncfg['company']['desktop']={'theme':'porcelain','scenes':{'1':'aurora'},'kept':True}\n"
        "for n,w in (('trader','Reads prices and places orders.'),('sceptic','Sceptic. Finds what is wrong with an idea.')):\n"
        " s.save_subagent({'name':n,'soul':w,'tools':['recall','save_report'],'builtin':0,'model':''})\n company.add_person(cfg,s,cfg['company']['id'],n,'Trading')\n"
        "cfg['company']['principles']=['Never borrow to invest']\nc.save_config(cfg)\n")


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
        "mcp_servers": {"broker": {"transport": "stdio", "command": PY, "args": f"{HERE / 'broker_mcp.py'} {book} 200", "enabled": True}},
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
    rows = lambda: call("GET", "/api/pursuits")["pursuits"]          # noqa: E731
    one = lambda: call("GET", "/api/pursuits/" + rows()[0]["id"])          # noqa: E731
    people = lambda: [a["name"] for a in call("GET", "/api/subagents")["subagents"]]          # noqa: E731

    async def until(what, fn, secs=40):
        ok = None
        for _ in range(int(secs * 4)):
            ok = fn()
            if ok:
                break
            await desk.wait_for_timeout(250)
        check(bool(ok), what)
        return ok or {}

    async def shot(name, sizes=("desk", "phone"), full=True):
        for size, p in (("desk", desk), ("phone", phone)):
            if size not in sizes:
                continue
            await p.wait_for_timeout(900)
            await p.evaluate("()=>document.querySelectorAll('#toasts .toast').forEach(x=>x.remove())")
            await p.screenshot(path=str(OUT / f"{name}-{size}.png"))
            m = await p.evaluate(MEASURE, ["none", 43.5])
            check(not m["wide"] and not m["hit"] and (size == "desk" or not m["small"]), f"{size} {name}: fits, nothing on another, a fingertip tall {'' if not (m['wide'] or m['hit'] or m['small']) else m}")

    async def both(js, wait=1800):
        for p in (desk, phone):
            await p.evaluate("()=>{document.querySelectorAll('#toasts .toast,.k-scrim').forEach(t=>t.remove());" + js + "}")
            await p.wait_for_timeout(wait)

    await desk.evaluate("()=>openApp('chat')")
    await desk.wait_for_timeout(1200)
    await desk.locator("#chat-input, .win textarea").first.fill("Turn my 200 dollars into 1,000 by trading, by yourself")
    t = time.time()
    await desk.keyboard.press("Enter")
    for _ in range(120):
        if rows():
            break
        yes = desk.get_by_role("button", name="Allow", exact=False).first
        if await yes.count() and await yes.is_visible():
            await yes.click()
        await desk.wait_for_timeout(250)
    await until("chat asks back before anything starts", lambda: len(one()["waiting"]) >= 3, 30)
    pid = one()["id"]
    await desk.wait_for_timeout(2500)
    check("afford to lose" in await desk.locator(".win").first.inner_text(), f"the questions are in the answer, {time.time() - t:.0f} s after asking")
    await desk.screenshot(path=str(OUT / "chat-desk.png"))
    await phone.evaluate("(c)=>{openApp('chat');setTimeout(()=>openConv(c),500)}", call("GET", "/api/conversations")["conversations"][0]["id"])
    await phone.wait_for_timeout(3000)
    await phone.screenshot(path=str(OUT / "chat-phone.png"))
    v = one()
    check((v.get("study") or {}).get("questions") and not v["did"] and "before it starts" in v["say"], "it looked into it first, and nobody works on it yet: " + v["say"])
    check(any(x["from"] == "from the company" for x in v["clear"]["settled"]), "what the company already says isn't asked")
    await both(f"winRoom(openApp('goals'),1240);pursuitOpen('{pid}')", 2600)
    await shot("asks")
    had = people()
    for p in (desk, phone):                                           # its room opened by itself, as it should; now the page
        await p.evaluate("()=>{if(typeof WR==='object'&&WR.on)wrClose()}")
    await phone.wait_for_timeout(700)
    f = phone.locator("[data-first]").first
    for c in ("50 dollars", "No hurry"):
        await f.locator(f"[data-choice='{c}']").click()
    check(await f.locator("[data-choice='50 dollars']").get_attribute("aria-pressed") == "true", "a tap picks an answer")
    await shot("answered", ("phone",))
    await f.get_by_label("In your own words: Small orders often, or a few shares held for months?").fill("Whatever does best on last year's prices")
    await phone.locator("[data-first=send]").click()
    await phone.wait_for_timeout(1200)
    print("       toasts:", await phone.evaluate("()=>[...document.querySelectorAll('#toasts .toast')].map(t=>t.textContent)"), "busy:", await phone.evaluate("()=>PURSUIT.busy"))
    await until("it gets ready once they are answered", lambda: "answer" not in one()["say"], 20)
    a = await until("one brief waits for a yes", lambda: next((x for x in one()["waiting"] if x["kind"] == "brief"), None), 60)
    br = one()["clear"]["brief"]
    check(any(x.startswith("Add backtester") for x in br["needs"]) and people() == had and not one()["did"], "and nothing it names exists yet")
    await both(f"pursuitOpen('{pid}');goalRoot().scrollTop=0", 2400)
    await shot("brief")
    await both("[...document.querySelectorAll('.k-fold')].forEach(d=>d.open=true);[...document.querySelectorAll('.k-sec,.k-card')].filter(c=>/What it keeps/.test(c.textContent)).pop().scrollIntoView()", 900)
    await shot("brief-more")
    t = subprocess.run([PY, "-m", "agentos", "mission", "show", one()["flow"], "--lines", "14"], cwd=TREE, env=env, capture_output=True, text=True)
    (OUT / "terminal.txt").write_text(t.stdout + t.stderr)
    check("HOW IT WOULD BE DONE" in t.stdout and "Keeps: trades" in t.stdout, "the terminal shows the same brief")
    await desk.locator("[data-brief] [data-ask=yes]").first.click()
    await until("a yes makes it", lambda: "backtester" in people() and one()["clear"]["brief"]["agreed"], 30)
    await phone.wait_for_timeout(2500)
    check(await phone.evaluate("()=>document.querySelector('#ptabs button[data-t=\"brief\"] .pt-badge').hidden"), "answered on the desktop, the phone's count goes too")
    check(one()["services"] == ["broker"], "with the broker, and nothing it hasn't got")
    await until("and the first step goes out", lambda: one()["did"] or one()["doing"]["title"] != "Sleeping", 60)
    await until("it settles", lambda: one()["doing"]["title"] == "Sleeping", 60)
    await both(f"pursuitOpen('{pid}');setTimeout(()=>pursuitTab('plan'),900)", 2600)
    await both("[...document.querySelectorAll('.k-card')].find(c=>c.textContent.startsWith('How it\\u2019s done'))?.scrollIntoView()", 900)
    await shot("agreed")
    if a:
        t = subprocess.run([PY, "-m", "agentos", "mission", "show", one()["flow"], "--lines", "14"], cwd=TREE, env=env, capture_output=True, text=True)
        (OUT / "terminal.txt").open("a").write("\n\n$ after the yes\n" + t.stdout + t.stderr)
    check(not (desk.errs or phone.errs), f"no errors on the page {(desk.errs + phone.errs)[:2] or ''}")
    await b.close()


if __name__ == "__main__":
    asyncio.run(main())
