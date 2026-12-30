"""The Goals scene follows the open company, live: two companies with goals of their own, one goal of nobody's, and a switch.

    python packaging/dev/goals-scene/company.py OUT_DIR [TREE]      (about 30 s; the box is drawn plain, the words are the same)"""
import asyncio
import json
import os
import shutil
import subprocess
import sys
import time
import urllib.request
from pathlib import Path

OUT, TREE = Path(sys.argv[1]).resolve(), Path(sys.argv[2] if len(sys.argv) > 2 else Path(__file__).resolve().parents[3]).resolve()
PORT, PY = int(os.environ.get("KIT_PORT") or 20300), os.environ.get("BENTO_PY", sys.executable)
found: list = []
SEED = r'''
import datetime as dt, json
from agentos import company, config, goals
from agentos.memory import Store
st, cfg = Store(), config.load_config()
day = lambda n: (dt.date.today() + dt.timedelta(days=n)).isoformat()
ids = {n: company.create(cfg, st, n)["id"] for n in ("Clay Room", "Open Air")}
for title, n, of, unit, co in (("Fill the pottery class", 12, 40, "places", "Clay Room"), ("Find two shops for the bowls", 1, 2, "shops", "Clay Room"), ("Sell fifty kites", 20, 50, "kites", "Open Air"), ("Read twelve books", 5, 12, "books", "")):
    g = goals.create(cfg, st, title, due=day(60), unit=unit, from_n=0, to_n=of, plan=[], company="none")["goal"]
    goals.set_progress(st, g["id"], n)
    st.db.execute("UPDATE goals SET company=? WHERE id=?", (ids.get(co, ""), g["id"]))
st.db.commit()
config.save_config(cfg)
'''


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
        raise SystemExit(r.stderr[-2000:])
    srv = subprocess.Popen([PY, "-m", "agentos", "serve", "--port", str(PORT), "--no-browser"], cwd=TREE, env=env, stdout=(OUT / "server.log").open("w"), stderr=subprocess.STDOUT, start_new_session=True)
    try:
        for _ in range(160):
            try:
                urllib.request.build_opener(urllib.request.ProxyHandler({})).open(f"http://127.0.0.1:{PORT}/api/box", timeout=3)
                break
            except Exception:                                         # noqa: BLE001
                time.sleep(.25)
        async with async_playwright() as pw:
            b = await pw.chromium.launch()
            p = await (await b.new_context(viewport={"width": 1440, "height": 900}, device_scale_factor=2, reduced_motion="reduce")).new_page()
            await p.add_init_script("localStorage.setItem('immersive.scene','goals');localStorage.setItem('goals.live','0')")
            await p.goto(f"http://127.0.0.1:{PORT}")
            await p.wait_for_function("()=>typeof setImmersiveScene==='function'&&COLOOK&&COLOOK.many", timeout=30000)
            await p.evaluate("()=>{try{obClose()}catch(e){};setImmersiveScene('goals')}")
            await p.wait_for_function("()=>GB.on&&GB.d", timeout=20000)
            names = "()=>GB.d.cells.filter(c=>c.kind==='goal').map(c=>c.name)"
            check(await p.evaluate(names) == ["Sell fifty kites", "Read twelve books"], f"Open Air is open: {await p.evaluate(names)}")
            await p.wait_for_timeout(2500)
            await p.screenshot(path=str(OUT / "box-open-air.png"))
            t0 = time.time()
            await p.locator(".gb-foot button", has_text="2 in Clay Room").click()
            await p.wait_for_function("()=>COLOOK.name==='Clay Room'", timeout=20000)
            # a scene picked while a company is open is that company's: Clay Room gets it too
            await p.evaluate("()=>{if(!GB.on)setImmersiveScene('goals')}")
            await p.wait_for_function("()=>GB.d.cells.some(c=>c.name==='Fill the pottery class')", timeout=20000)
            got = await p.evaluate(names)
            check("Sell fifty kites" not in got and got[-1] == "Read twelve books" and len(got) == 3, f"one press and the box is Clay Room's, {time.time() - t0:.1f}s later: {got}")
            await p.wait_for_function("()=>!document.querySelector('.co-lid:not([hidden])')", timeout=15000)
            await p.wait_for_timeout(2500)
            await p.screenshot(path=str(OUT / "box-clay-room.png"))
            await b.close()
        t = subprocess.run([PY, "-m", "agentos", "goals", "box"], cwd=TREE, env=env, capture_output=True, text=True)
        check("In your other companies: 1 in Open Air" in t.stdout, "terminal: bento goals box names the rest")
    finally:
        srv.terminate()
        try:
            srv.wait(20)
        except Exception:                                             # noqa: BLE001
            srv.kill()
    print(json.dumps({"findings": found}, ensure_ascii=False))


if __name__ == "__main__":
    asyncio.run(main())
