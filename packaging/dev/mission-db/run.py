"""A mission's own database, live.

    .venv/bin/python packaging/dev/mission-db/run.py OUT_DIR [TREE]

The throwaway server and scripted model of the recordings run (packaging/dev/recordings). A
mission is made, its tables are typed into the mission editor, it is switched on and run
three times. Each run's specialist reads how many entries earlier runs left, adds its own and
says which run this is: the third run has to say three."""
import asyncio
import importlib.util
import json
import os
import subprocess
import sys
import time
from pathlib import Path

HERE = Path(__file__).parent
_spec = importlib.util.spec_from_file_location("rcd_run", HERE.parent / "recordings" / "run.py")
R = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(R)
OUT, BASE, PORT, TREE, PY = R.OUT, R.BASE, R.PORT, R.TREE, R.PY
call, check, wait, tidy = R.call, R.check, R.wait, R.tidy
NUM: dict = {}
NAME = "daily-log"


def run_mission(t=120):
    r = call("POST", f"/api/flows/{NAME}/run", {"task": ""})
    rid = r.get("run_id")

    def done():
        row = next((x for x in call("GET", "/api/fabric/runs?limit=40").get("runs", []) if x.get("id") == rid), None)
        return row if row and row.get("status") not in ("running", "queued", None) else None
    return wait(done, t, .4) or {"status": "never ended"}


async def editor(pw, phone=False):
    b = await pw.chromium.launch()
    kw = ({"viewport": {"width": 390, "height": 844}, "is_mobile": True, "has_touch": True} if phone
          else {"viewport": {"width": 1440, "height": 900}})
    ctx = await b.new_context(device_scale_factor=2, reduced_motion="reduce", **kw)
    p = await ctx.new_page()
    await p.goto(BASE + "/")
    await p.wait_for_function("typeof openApp === 'function' && typeof openFLW === 'function'", timeout=30000)
    await p.wait_for_timeout(2500)
    await p.evaluate("()=>{try{obClose()}catch(e){};const w=document.getElementById('ob-wiz');if(w)w.remove()}")
    await p.evaluate("(n)=>{JOBS.tab='build';openApp('jobs');openFLW(n)}", NAME)
    await p.wait_for_selector("#flw-db", timeout=20000)
    await p.evaluate("()=>document.getElementById('flw-db').scrollIntoView({block:'center'})")
    await p.wait_for_timeout(400)
    return b, ctx, p


async def main():
    from playwright.async_api import async_playwright
    home = OUT / "home"
    procs, env = R.up(home, "full")
    try:
        r = call("POST", "/api/flows", {"name": NAME, "mission": "Add today's entry to the mission's database and say which run this is.",
                                        "roster": ["writer"], "permissions": {"tools": [], "memory": "read-space"},
                                        "sinks": [{"kind": "report"}], "enabled": 0})
        assert not r.get("error"), r
        async with async_playwright() as pw:
            print("\n1. Type the tables into the mission editor", flush=True)
            b, ctx, p = await editor(pw)
            await p.fill("#flw-db", "Entries!: x blob")
            await p.dispatch_event("#flw-db", "change")
            await p.wait_for_function("()=>/lower-case word/.test((document.getElementById('flw-preview')||{}).textContent||'')", timeout=8000)
            check(True, "a wrong table is refused in a sentence before anything is saved")
            await p.fill("#flw-db", "entries: day date, note text, n integer")
            await p.dispatch_event("#flw-db", "change")
            await p.wait_for_function("()=>/mission_db/.test((document.getElementById('flw-preview')||{}).textContent||'')||/permissions/.test((document.getElementById('flw-preview')||{}).textContent||'')", timeout=8000)
            await tidy(p)
            await p.screenshot(path=str(OUT / "mission-db-editor-desk.png"))
            await p.evaluate("()=>flwSave()")
            got = wait(lambda: ((next(f for f in call("GET", "/api/flows")["flows"] if f["name"] == NAME)
                                 .get("permissions") or {}).get("db") or {}).get("tables"), 10)
            check(got == {"entries": {"day": "date", "note": "text", "n": "integer"}}, f"saved as the mission's tables ({got})")
            await ctx.close()
            await b.close()

            print("\n2. Switch it on and run it three times", flush=True)
            call("POST", f"/api/flows/{NAME}/enable", {"enabled": True})
            grants = [g for g in call("GET", "/api/grants").get("grants", []) if "mission_db" in str(g.get("resource"))]
            check(len(grants) == 2, f"switching it on granted its agents the two database tools ({len(grants)})")
            outs, times = [], []
            for _ in range(3):
                t0 = time.time()
                row = run_mission()
                times.append(round(time.time() - t0, 1))
                outs.append(" ".join(str(row.get("output") or "").split()))
            NUM["run_s"] = times
            for i, o in enumerate(outs, 1):
                print(f"     run {i}:", o[:150], flush=True)
            check(all(f"run number {i}" in o for i, o in enumerate(outs, 1)),
                  f"each run read what the ones before left: runs 1, 2 and 3 ({times} s)")
            info = call("GET", f"/api/flows/{NAME}/db")
            check(info.get("rows") == {"entries": 3} and info.get("exists"), f"its own file holds three rows ({info.get('rows')}, {info.get('bytes')} bytes)")
            rows = call("GET", "/api/audit?limit=200").get("entries") or []
            mine = [x for x in rows if "mission_db" in str(x.get("resource"))]
            check(len(mine) >= 6 and all(x.get("effect") == "allow" for x in mine), f"every read and write is in the ledger ({len(mine)} rows)")
            files = [str(f.relative_to(home)) for f in (home / "appdb").rglob("*") if f.is_file()]
            check(any(f.startswith("appdb/mission-daily-log/") for f in files), f"the file is the mission's own ({files[:2]})")
            head = (home / "appdb" / "mission-daily-log" / "app.db").read_bytes()[:16]
            check(head != b"SQLite format 3\x00", "and it is encrypted like Bento's other databases")

            print("\n3. On a 390px phone", flush=True)
            b, ctx, p = await editor(pw, phone=True)
            box = await p.eval_on_selector("#flw-db", "e=>{const r=e.getBoundingClientRect();return [Math.round(r.left),Math.round(r.right),Math.round(r.height)]}")
            check(box[0] >= 0 and box[1] <= 390 and box[2] >= 44, f"the tables box fits the screen and is a fingertip tall ({box})")
            await tidy(p)
            await p.screenshot(path=str(OUT / "mission-db-editor-phone.png"))
            await ctx.close()
            await b.close()

        print("\n4. From a terminal", flush=True)
        r = subprocess.run([PY, "-m", "agentos", "flow", "db", NAME], env={**env, "AGENTOS_PORT": str(PORT)}, cwd=TREE,
                           capture_output=True, text=True, timeout=120)
        (OUT / "terminal.txt").write_text(f"$ bento flow db {NAME}\n" + r.stdout + r.stderr)
        check("3 rows" in r.stdout and "entries" in r.stdout, f"bento flow db says what it keeps ({' '.join(r.stdout.split())[:110]!r})")
    finally:
        R.down(procs)
    print("\nNUMBERS", json.dumps(NUM))
    print("FINDINGS", R.FINDINGS)
    (OUT / "result.json").write_text(json.dumps({"numbers": NUM, "findings": R.FINDINGS}, indent=1))


if __name__ == "__main__":
    asyncio.run(main())
