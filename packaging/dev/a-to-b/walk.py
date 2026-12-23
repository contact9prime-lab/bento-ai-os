"""One person, one goal with a finish line: what does Bento do about it, and where can they see it?

    python packaging/dev/a-to-b/walk.py --out DIR [--second]

A real server on a throwaway home whose brain is Claude Code. Somebody says what they want to
reach and looks around. For every screen they would look at it takes
a picture (1440x900 and a 390px phone) and records whether the goal is on it, in words. Then it
counts what exists because of it, from the records, never from the reply. later.py carries on from
this home: the morning of the first thing the plan asks for, and a fresh chat asking how it's going.

As in packaging/dev/chat-does, the agent CLI runs outside Bento's jail here and only here: in a
cloud session its sign-in is a file the jail hides. Run it from a frozen copy of the tree."""
import asyncio
import json
import os
import pathlib
import re
import sys
import time

ROOT = pathlib.Path(os.getcwd())
sys.path[:0] = [str(ROOT / "packaging" / "dev" / "chat-does"), str(ROOT)]
os.environ.setdefault("DOES_PORT", "8691")
if "--out" not in sys.argv:
    sys.argv += ["--out", "/tmp/a-to-b"]
import run as does  # noqa: E402  (the chat-does harness: server, turn, api)

OUT = does.OUT
GOAL = ("I want to run a half marathon on 14 March. I can run 5 km today, three times a week is realistic. "
        "Get me there.")
WORD = re.compile(r"marathon", re.I)
# --second: a goal of another kind, counted, on a machine that has a company to work on it
SECOND = "--second" in sys.argv
if SECOND:
    GOAL = ("I make notebooks by hand and sell a monthly box. I have two paying customers and want ten by 31 March. "
            "Get me there.")
    WORD = re.compile(r"customers|notebook", re.I)
REPORT: list[dict] = []


async def shoot(pw, stage, size, screens):
    b = await pw.chromium.launch()
    kw = ({"viewport": {"width": 390, "height": 844}, "is_mobile": True, "has_touch": True, "device_scale_factor": 3}
          if size == "phone" else {"viewport": {"width": 1440, "height": 900}, "device_scale_factor": 2})
    ctx = await b.new_context(reduced_motion="reduce", **kw)
    p = await ctx.new_page()
    await p.goto(does.BASE + "/")
    await p.wait_for_function("()=>typeof openApp==='function'", timeout=30000)
    await p.wait_for_timeout(2500)
    # setup is measured on its own; here the person has finished it
    await p.evaluate("()=>{try{obClose()}catch(e){};const w=document.getElementById('ob-wiz');if(w)w.remove()}")
    for name, js in screens:
        await p.evaluate("()=>{try{document.querySelectorAll('#toasts .toast').forEach(t=>t.remove())}catch(e){}}")
        if js:
            await p.evaluate("()=>{try{[...WM.wins.values()].forEach(w=>closeWin(w))}catch(e){}}")
            await p.wait_for_timeout(350)
            await p.evaluate(js)
        await p.wait_for_timeout(1600)
        shot = f"{stage}-{name}-{size}.png"
        await p.screenshot(path=str(OUT / shot))
        # only the window in front, or the home screen: a window left open behind is not what they see
        text = await p.evaluate("()=>{const w=document.querySelector('.win.active');return (w||document.body).innerText}")
        here = bool(WORD.search(text))
        line = next((ln.strip() for ln in text.splitlines() if WORD.search(ln)), "")
        REPORT.append({"stage": stage, "screen": name, "size": size, "goal_on_it": here, "line": line[:160], "shot": shot})
        print(f"  {stage:<9} {size:<5} {name:<12} goal on it: {here}  {line[:80]!r}", flush=True)
    await b.close()


def rows(q, *a):
    from agentos import dbcrypt
    db = dbcrypt.connect(str(does.HOME / "agentos.db"))
    try:
        return [tuple(r) for r in db.execute(q, a).fetchall()]
    finally:
        db.close()


SCREENS = [("home", ""), ("chat", "()=>{openApp('chat')}"), ("brief", "()=>{openApp('brief')}"),
           ("missions", "()=>{JOBS.tab='run';JOBS.view='';openApp('jobs')}"),
           ("projects", "()=>{openApp('projects')}"),
           ("goals", "()=>{const g=(GOALS.d&&GOALS.d.goals||[])[0];if(g)goalOpen(g.id);else openApp('goals')}")]


async def main():
    import websockets
    from playwright.async_api import async_playwright
    srv = does.up()
    try:
        async with async_playwright() as pw:
            await asyncio.gather(shoot(pw, "0-before", "desk", SCREENS[:1]), shoot(pw, "0-before", "phone", SCREENS[:1]))
            async with websockets.connect(f"ws://127.0.0.1:{does.PORT}/ws", max_size=None) as ws:
                if SECOND:
                    does.api("/api/companies/industries/d2c", {"name": "Paper & Co"})
                cid = does.api("/api/conversations", {"title": "New chat"})["id"]
                t0 = time.time()
                r = await does.turn(ws, cid, GOAL, limit=420)
                REPORT.append({"stage": "1-said", "reply": r["said"], "tools": r["tools"], "cards": r["cards"],
                               "seconds": r["seconds"], "offer": r["ends_on_offer"]})
                print("  said in", r["seconds"], "s; tools", r["tools"], "cards", r["cards"], "\n---\n" + r["said"][-900:] + "\n---", flush=True)
                await asyncio.gather(shoot(pw, "1-said", "desk", SCREENS), shoot(pw, "1-said", "phone", SCREENS))
                # what exists now, from the records
                goals = does.api("/api/goals")["goals"]
                for g in goals:
                    g = does.api("/api/goals/" + g["id"])
                    print("  goal:", g["title"], "|", g["target"], "|", g["due"], "|", g["company_name"] or "no company", "| asks:",
                          [q["title"] for q in g["questions"]], flush=True)
                    for s in g["steps"]:
                        print("    ", s["due"] or "-" * 10, s["kind"], s["title"], "->", s["owner_words"], flush=True)
                made = {"goals": [g["title"] for g in goals], "schedules": [x[0] for x in rows("SELECT prompt FROM tasks")],
                        "missions": [f["name"] for f in does.api("/api/flows").get("flows", [])],
                        "memories": [x[0] for x in rows("SELECT content FROM memories")],
                        "files": [str(p.relative_to(does.WORK)) for p in does.WORK.rglob("*") if p.is_file()],
                        "projects": len(does.api("/api/projects").get("projects", []))}
                REPORT.append({"stage": "made", **made})
                print("  made:", json.dumps(made)[:900], flush=True)
                print("  took", round(time.time() - t0), "s", flush=True)
    finally:
        srv.terminate()
        try:
            srv.wait(15)
        except Exception:                                             # noqa: BLE001
            srv.kill()
        (OUT / "report.json").write_text(json.dumps(REPORT, indent=1))


asyncio.run(main())
