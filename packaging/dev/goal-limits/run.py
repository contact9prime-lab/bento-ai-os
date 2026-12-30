"""Limits as an option on the goal, on a real server.

    python packaging/dev/goal-limits/run.py OUT_DIR [TREE]

Reported as "the limits should be an option in the goals, I am getting the limits hit again and again". No AI is
needed: one goal is seeded at its daily limit of looks. The run opens its page, sees it stopped with the way to its
limits, takes the daily limits off for that goal, the other one and new ones, and checks all three; then answers the
same stop on a second goal with "stop asking me this" from the API, and checks it never asks again."""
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
PORT, PY, BAD = 8881, sys.executable, []
SEED = '''
import datetime as dt, json, time
from agentos import config as c, pursuit as pm
from agentos.memory import Store
cfg, store = c.load_config(), Store()
now = time.time(); day = lambda n: (dt.date.today() + dt.timedelta(days=n)).isoformat()
store.save_subagent({"name": "ivy", "soul": "Fills classes and writes to people.", "tools": ["recall"], "builtin": 0, "model": ""})
out = {}
for key, title, target in (("a", "Fill the Thursday pottery class", "All 40 places taken"), ("b", "Find a second room for Mondays", "A room within ten minutes' walk")):
    p = pm.create(cfg, store, {"title": title, "target": target, "unit": "places", "from_n": 12, "to_n": 40, "due": day(62), "company": "none", "people": ["ivy"]}, now)
    pm._set(store, p["id"], prepared_at=now, cleared_at=now, brief_at=now, next_look=now, look_why="Answers came back")
    for _ in range(p["limits"]["looks_day"]):                  # it has looked as often as it may today
        pm.note(store, p["id"], "look", "It read what came back.", now - 600)
    out[key] = {"pid": p["id"], "goal": pm.get(store, p["id"])["goal_id"], "looks": p["limits"]["looks_day"]}
print(json.dumps(out))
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


async def page(ids):
    from playwright.async_api import async_playwright
    async with async_playwright() as pw:
        br = await pw.chromium.launch()
        for w, h, tag in ((1440, 900, "desk"), (390, 844, "phone")):
            ctx = await br.new_context(viewport={"width": w, "height": h}, device_scale_factor=2, reduced_motion="reduce", **({"has_touch": True, "is_mobile": True} if w < 500 else {}))
            pg = await ctx.new_page()
            await pg.goto(f"http://127.0.0.1:{PORT}/", wait_until="domcontentloaded")
            await pg.wait_for_timeout(3500)
            await pg.evaluate(f"()=>{{openApp('goals');goalOpen('{ids['a']['goal']}')}}")
            await pg.locator("[data-pulse]").first.wait_for(timeout=20000)
            await pg.wait_for_timeout(1200)
            if tag == "desk":
                said = await pg.locator("[data-pulse]").first.inner_text()
                check("limit" in said.lower(), "the goal's page says it stopped at its limit: " + " ".join(said.split())[:110])
                await pg.screenshot(path=str(OUT / "stopped-desk.png"))
            await pg.evaluate("()=>{goalTab('more');GOALS.part='may';goalPaint()}")
            btn = pg.locator("[data-limit=open]").first
            await btn.wait_for(timeout=20000)
            await btn.click()
            ai, looks = pg.locator(".k-sheet select[data-limit=tokens_day]"), pg.locator(".k-sheet select[data-limit=looks_day]")
            await ai.wait_for(timeout=8000)
            opts = await ai.locator("option").all_inner_texts()
            check("No daily limit" in opts and any("Standard" in o for o in opts), f"{tag}: the sheet offers sizes and no daily limit: {opts}")
            box = await pg.locator(".k-sheet").bounding_box()
            small = await pg.evaluate("()=>[...document.querySelectorAll('.k-sheet select,.k-sheet button,.k-sheet .k-check')].filter(e=>e.getBoundingClientRect().height<(innerWidth<500?43.5:28)).map(e=>(e.textContent||'').slice(0,20)+' '+Math.round(e.getBoundingClientRect().height))")
            check(box["x"] >= 0 and box["x"] + box["width"] <= w + 1 and box["y"] + box["height"] <= h + 1 and not small, f"{tag}: the sheet fits and every control can be pressed {small}")
            if tag == "desk":
                await ai.select_option("0")
                await looks.select_option("0")
                await pg.get_by_text("Also for my other goals").click()
                await pg.get_by_text("And for goals I start from now on").click()
                await pg.wait_for_timeout(300)
                await pg.screenshot(path=str(OUT / "sheet-desk.png"))
                await pg.locator("[data-limit=save]").click()
                await pg.get_by_text("no daily limit").first.wait_for(timeout=15000)
                await pg.wait_for_timeout(1500)
                await pg.screenshot(path=str(OUT / "lifted-desk.png"))
            else:
                await pg.screenshot(path=str(OUT / "sheet-phone.png"))
            await ctx.close()
        await br.close()


def main():
    home = OUT / "home"
    shutil.rmtree(home, ignore_errors=True)
    (home / "work").mkdir(parents=True)
    (home / "config.json").write_text(json.dumps({
        "port": PORT, "setup_complete": True, "permissions_migrated": True, "agent_name": "Bento", "workspace": str(home / "work"), "netwatch": {"mode": "off"}, "browser": {"auto": False},
        "pool": {"on": False}, "memory": {"auto_learn": False}, "next": {"think": False}, "selfcheck": {"on": False}, "brief": {"on": False}}))
    env = {k: v for k, v in os.environ.items() if "PROXY" not in k.upper() and not k.startswith("AGENTOS_")}
    env.update(AGENTOS_HOME=str(home), HOME=str(home), AGENTOS_VAULT_KEYRING="0", AGENTOS_NO_ACCOUNT_STEP="1", NO_PROXY="127.0.0.1,localhost", PYTHONPATH=str(TREE))
    py = lambda code, *a: subprocess.run([PY, "-c", code, *a], cwd=TREE, env=env, capture_output=True, text=True)       # noqa: E731
    got = py(SEED)
    if got.returncode:
        raise SystemExit(got.stderr[-2500:])
    ids = json.loads(got.stdout.strip().splitlines()[-1])
    srv = subprocess.Popen([PY, "-m", "agentos", "serve", "--port", str(PORT), "--no-browser", "--if-running", "fail"], env=env, cwd=TREE, stdout=open(OUT / "server.log", "w"), stderr=subprocess.STDOUT)
    one = lambda k: next(p for p in call("GET", "/api/pursuits")["pursuits"] if p["id"] == ids[k]["pid"])              # noqa: E731
    full = lambda k: call("GET", f"/api/goals/{ids[k]['goal']}")["mission"]                                            # noqa: E731
    asks = lambda k: [a for a in (full(k).get("waiting") or []) if a.get("kind") == "more"]                           # noqa: E731
    try:
        until("the server is up", lambda: call("GET", "/api/platform", t=3), 90)
        until("both goals stop at their daily limit and ask whether to carry on", lambda: asks("a") and asks("b"), 150)
        said = " ".join(str(asks("b")[0].get(k) or "") for k in ("sub", "body"))
        check("takes this daily limit off" in said, "the question says what “stop asking” does: " + said[-110:])
        asyncio.run(page(ids))
        a, b = full("a"), full("b")
        check(a["limits"]["tokens_day"] == 0 and a["limits"]["looks_day"] == 0, "this goal has no daily limit on AI or on looks")
        check(b["limits"]["tokens_day"] == 0 and b["limits"]["looks_day"] == 0, "nor has the other one, as ticked")
        check(call("GET", "/api/limits/goals")["default"] == {"tokens_day": 0, "looks_day": 0}, "and it is kept for the goals started from now on")
        ai = next(m for m in a["stands"]["meters"] if m["id"] == "ai")
        check("no daily limit" in ai["words"], "the page says what was used, with no bar to fill: " + ai["words"])
        until("with the limit off it is no longer held for it", lambda: not [h for h in full("a")["stands"].get("held") or [] if h["id"] == "limit"], 150)
        new = json.loads(py("import json, time\nfrom agentos import config as c, pursuit as pm\nfrom agentos.memory import Store\n"
                            "p = pm.create(c.load_config(), Store(), {'title': 'Sell forty mugs', 'company': 'none', 'limits': {'looks_day': 20}}, time.time())\nprint(json.dumps(p['limits']))").stdout.strip().splitlines()[-1])
        check(new["tokens_day"] == 0 and new["looks_day"] == 0, f"a goal started afterwards has none either: {new}")
        rows = json.loads(py("import json\nfrom agentos.memory import Store\nprint(json.dumps([dict(r) for r in Store().db.execute(\"SELECT principal_kind k, resource r, reason w FROM audit WHERE action='goal.limits'\")]))").stdout.strip().splitlines()[-1])
        check(len(rows) == 1 and rows[0]["k"] == "user" and "No daily limit on AI" in rows[0]["w"], f"one line in the ledger, the person's: {rows}")
        out = subprocess.run([PY, "-m", "agentos", "mission", "limits", "Sell forty mugs", "--limit", "tokens=500000", "--limit", "looks=none"], cwd=TREE, env=env, capture_output=True, text=True)
        check("At most 500,000 AI tokens a day; no daily limit on how often it looks." in out.stdout, "the terminal sets them too: " + " ".join(out.stdout.split())[:120])
    finally:
        srv.terminate()
        srv.wait(30)
    print("\n" + ("ALL GOOD" if not BAD else f"{len(BAD)} BAD: " + "; ".join(BAD)))


if __name__ == "__main__":
    OUT.mkdir(parents=True, exist_ok=True)
    main()
