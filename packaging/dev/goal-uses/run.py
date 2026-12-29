"""A goal that works through a service, by its own agents, on a real server.

    python packaging/dev/goal-uses/run.py OUT_DIR [TREE]

Reported with a goal on a broker whose next step was a sheet to fill in by hand: "instead of connecting to mcp it
is throwing issues … those things are not getting thrown back at me to check". A stand-in broker (broker_mcp.py,
a real MCP server over stdio) and a scripted model (brain.py); the gate, the ledger and the page are real.

1. The service is set up and switched off: the goal's page says so above everything, the Brief has the line.
2. It is switched on: Bento's part of the step is made again by the goal's own agent, which reads the account
   through the gate, and the card says who read it from where.
3. The service answers with an error: that comes back to the person in its own words, with Try again.
4. A goal that names a service nobody connected here offers to connect it.
"""
import asyncio
import json
import os
import shutil
import subprocess
import sys
import time
import urllib.request
from pathlib import Path

HERE = Path(__file__).resolve().parent
OUT = Path(sys.argv[1]).resolve()
TREE = Path(sys.argv[2]).resolve() if len(sys.argv) > 2 else HERE.parents[2]
PORT, BRAIN = 8871, 8872
PY = sys.executable
BAD = []
SEED = '''
import datetime as dt, json, os, sys
from agentos import config as c, goals
from agentos.memory import Store
cfg, store = c.load_config(), Store()
today = dt.date.today().isoformat()
store.save_subagent({"name": "asha", "soul": "Reads broker accounts: holdings, free cash and prices. Reports figures exactly.", "tools": ["recall"], "builtin": 0, "model": ""})
a = goals.create(cfg, store, "Earn a daily profit trading US shares on Tradebook", "30 dollars net profit a day", company="none",
                 plan=[{"kind": "step", "title": "Write down your US holdings and free cash in Tradebook", "due": today}])
b = goals.create(cfg, store, "Track my Indian portfolio on INDmoney every week", "A weekly note of what moved", company="none",
                 plan=[{"kind": "step", "title": "List what you hold on INDmoney", "due": today}])
print(json.dumps({"a": a["goal"]["id"], "b": b["goal"]["id"]}))
'''


def check(ok, what):
    print(("  ok   " if ok else "  BAD  ") + what, flush=True)
    if not ok:
        BAD.append(what)


def call(method, path, body=None, t=60):
    r = urllib.request.Request(f"http://127.0.0.1:{PORT}{path}", method=method, data=json.dumps(body).encode() if body is not None else None, headers={"Content-Type": "application/json"})
    with urllib.request.build_opener(urllib.request.ProxyHandler({})).open(r, timeout=t) as f:
        return json.loads(f.read() or b"{}")


def until(what, fn, secs=60):
    t0, got = time.time(), None
    while time.time() - t0 < secs and not got:
        try:
            got = fn()
        except Exception:                                             # noqa: BLE001
            got = None
        if not got:
            time.sleep(.5)
    check(bool(got), f"{what} ({time.time() - t0:.0f} s)")
    return got


async def shots(gid, name, expect, press=None):
    from playwright.async_api import async_playwright
    async with async_playwright() as pw:
        br = await pw.chromium.launch()
        for w, h, tag in ((1440, 900, "desk"), (390, 844, "phone")):
            ctx = await br.new_context(viewport={"width": w, "height": h}, device_scale_factor=2, reduced_motion="reduce", **({"has_touch": True, "is_mobile": True} if w < 500 else {}))
            pg = await ctx.new_page()
            await pg.goto(f"http://127.0.0.1:{PORT}/", wait_until="domcontentloaded")
            await pg.wait_for_timeout(3500)
            await pg.evaluate(f"()=>{{openApp('goals');goalOpen('{gid}')}}")
            try:
                await pg.get_by_text(expect).first.wait_for(timeout=20000)
                seen = True
            except Exception:                                         # noqa: BLE001
                seen = False
            check(seen, f"{name}, {tag}: the page says “{expect}”")
            await pg.wait_for_timeout(1200)
            card = pg.locator("[data-uses]")
            if await card.count():
                box = await card.first.bounding_box()
                small = await pg.evaluate("()=>[...document.querySelectorAll('[data-uses] button')].filter(e=>e.getBoundingClientRect().height<(innerWidth<500?43.5:30)).map(e=>e.textContent)")
                check(box["x"] >= 0 and box["x"] + box["width"] <= w + 1 and not small, f"{name}, {tag}: the card fits and its buttons can be pressed {small}")
            await pg.screenshot(path=str(OUT / f"{name}-{tag}.png"))
            await ctx.close()
        if press:                                                     # after both pictures: pressing it changes what they show
            pg = await (await br.new_context(viewport={"width": 1440, "height": 900}, reduced_motion="reduce")).new_page()
            await pg.goto(f"http://127.0.0.1:{PORT}/", wait_until="domcontentloaded")
            await pg.wait_for_timeout(3500)
            await pg.evaluate(f"()=>{{openApp('goals');goalOpen('{gid}')}}")
            b = pg.get_by_role("button", name=press, exact=True).first
            await b.wait_for(timeout=20000)
            await b.click()
            await pg.wait_for_timeout(800)
        await br.close()


def main():
    home = OUT / "home"
    shutil.rmtree(home, ignore_errors=True)
    (home / "work").mkdir(parents=True)
    flag = home / "broker-down"
    broker = {"transport": "stdio", "command": PY, "args": f"{HERE / 'broker_mcp.py'} {flag}", "enabled": False}
    (home / "config.json").write_text(json.dumps({
        "agent_name": "Bento", "setup_complete": True, "permissions_migrated": True, "default_model": "custom/fake-1", "workspace": str(home / "work"), "port": PORT,
        "pricing": {"custom/fake-1": {"in": 0, "out": 0}}, "pricing_skip": ["custom/fake-1"], "memory": {"inject_facts": 0, "auto_learn": False}, "browser": {"auto": False},
        "netwatch": {"mode": "off"}, "next": {"think": False}, "selfcheck": {"on": False}, "brief": {"on": False},
        "mcp_servers": {"Tradebook": broker},
        "providers": {"custom": {"enabled": True, "base_url": f"http://127.0.0.1:{BRAIN}/v1", "api_key": "", "models": ["fake-1"]}}}))
    env = {k: v for k, v in os.environ.items() if "PROXY" not in k.upper() and not k.startswith("AGENTOS_")}
    env.update(AGENTOS_HOME=str(home), HOME=str(home), AGENTOS_VAULT_KEYRING="0", AGENTOS_NO_ACCOUNT_STEP="1", NO_PROXY="127.0.0.1,localhost", PYTHONPATH=str(TREE))
    got = subprocess.run([PY, "-c", SEED], cwd=TREE, env=env, capture_output=True, text=True)
    if got.returncode:
        raise SystemExit(got.stderr[-2500:])
    ids = json.loads(got.stdout.strip().splitlines()[-1])
    procs = [subprocess.Popen([PY, str(HERE / "brain.py"), str(BRAIN)], env=env, stdout=open(OUT / "brain.log", "w"), stderr=subprocess.STDOUT),
             subprocess.Popen([PY, "-m", "agentos", "serve", "--port", str(PORT), "--no-browser", "--if-running", "fail"], env=env, cwd=TREE,
                              stdout=open(OUT / "server.log", "w"), stderr=subprocess.STDOUT)]
    goal = lambda g=ids["a"]: call("GET", f"/api/goals/{g}")                                            # noqa: E731
    use = lambda g=ids["a"]: goal(g)["uses"][0]                                                         # noqa: E731
    helped = lambda: (goal()["now"].get("help") or {})                                                  # noqa: E731
    ledger = lambda: subprocess.run([PY, "-c", "from agentos.memory import Store\nimport json\nprint(json.dumps([dict(r) for r in Store().db.execute(\"SELECT principal_kind k, principal_id p, action a, resource r, effect e, rule, outcome o FROM audit WHERE action='mcp.use' ORDER BY ts\")]))"],   # noqa: E731
                                    cwd=TREE, env=env, capture_output=True, text=True).stdout.strip().splitlines()[-1]
    try:
        until("the server is up", lambda: call("GET", "/api/platform", t=3), 90)
        # 1. set up, and switched off
        u = until("the goal names Tradebook, and says it is switched off here", lambda: use()["state"] == "off" and use())
        check(u["name"] == "Tradebook" and u["act"] == "open" and "switched off" in u["say"], "in words: " + u["say"])
        until("Bento's part is made by a closed question that knows why nothing can be read", lambda: "as soon as that is put right" in helped().get("say", ""), 90)
        check("read" not in helped(), "and nothing claims to have been read")
        until("the Brief has the line, for the person", lambda: [i for i in call("GET", "/api/brief")["items"] if i["title"] == "Switch Tradebook on" and i["kind"] == "needs_you"], 100)
        asyncio.run(shots(ids["a"], "off", "Your agents can’t reach Tradebook"))
        check(ledger() == "[]", "nobody called the service while it was off")
        # 4. a service nobody connected here
        u = use(ids["b"])
        check((u["name"], u["state"], u["act"]) == ("INDmoney", "missing", "connect"), "a goal on INDmoney, not connected here, offers to connect it: " + u["say"])
        asyncio.run(shots(ids["b"], "connect", "Connect INDmoney"))
        # 2. switched on: the goal's own agent reads it
        call("PUT", "/api/mcp", {"servers": {"Tradebook": {**broker, "enabled": True}}})
        until("Tradebook is connected", lambda: use()["state"] == "ready" and use()["tools"] == 2, 60)
        h = until("Bento's part is made again, and this time the account was read", lambda: helped().get("read") and helped(), 120)
        check(h["read"] == ["Tradebook"] and "2,722.10" in h["say"] and "240.00" in h["say"], f"by {h.get('by')}: {h['say']}")
        rows = json.loads(ledger())
        check(len(rows) == 1 and rows[0]["k"] == "subagent" and rows[0]["r"] == "mcp:Tradebook/get_holdings" and rows[0]["e"] == "allow" and rows[0]["o"] == "ok",
              f"one read in the ledger, by the goal's agent, through the gate: {rows}")
        until("the Brief line is taken back", lambda: not [i for i in call("GET", "/api/brief")["items"] if i["title"] == "Switch Tradebook on" and i["state"] == "open"], 100)
        asyncio.run(shots(ids["a"], "read", "read this from Tradebook"))
        # 3. the service has a bad day: it comes back to the person as it was said
        flag.write_text("x")
        step = goal()["now"]["step"]["id"]
        call("POST", f"/api/goals/{ids['a']}/guide", {"step": step, "again": "Check the figures again."})
        u = until("an error from the service is put to the person in its own words", lambda: use().get("trouble") and use(), 120)
        check("got an error from Tradebook" in u["say"] and "502" in u["say"] and u["act"] == "retry", u["say"])
        flag.unlink()
        asyncio.run(shots(ids["a"], "error", "got an error from Tradebook", press="Try again"))
        until("Try again on the page has the agent read it again, and it is clear", lambda: not use().get("trouble") and helped().get("read") == ["Tradebook"], 120)
        rows = json.loads(ledger())
        check([r["o"] for r in rows] == ["ok", "error", "ok"] and not [r for r in rows if "place_order" in r["r"]], f"three reads in the ledger, and no order: {[r['o'] for r in rows]}")
        out = subprocess.run([PY, "-m", "agentos", "goals"], cwd=TREE, env=env, capture_output=True, text=True).stdout
        check("Tradebook is set up here" in out and "INDmoney isn’t connected here yet" in out, "the terminal says how each stands, and never says connected")
        (OUT / "terminal.txt").write_text(out)
    finally:
        for p in procs:
            p.terminate()
        for p in procs:
            p.wait(30)
    print("\n" + ("ALL GOOD" if not BAD else f"{len(BAD)} BAD: " + "; ".join(BAD)))


if __name__ == "__main__":
    OUT.mkdir(parents=True, exist_ok=True)
    main()
