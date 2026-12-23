"""Do Goals, Projects, Missions, Apps and Chat work as one thing? One person, one piece of work, all five.

    python packaging/dev/together/walk.py --out DIR

A real server on a throwaway home whose brain is Claude Code (chat-does' harness). Somebody who sells
a notebook box says what they want to reach, asks for a website, works in the project's chat, asks for
an app and for a morning check there, and then asks in a fresh chat how it all stands. After each step
the records are read, never the reply: which goal, project, app and mission exist, and which of them
knows about which. Then every screen is opened and asked whether the other things are on it.

Run it from a frozen copy of the tree."""
import asyncio
import json
import os
import pathlib
import sys
import time

ROOT = pathlib.Path(os.getcwd())
sys.path[:0] = [str(ROOT / "packaging" / "dev" / "chat-does"), str(ROOT)]
os.environ.setdefault("DOES_PORT", "8693")
if "--out" not in sys.argv:
    sys.argv += ["--out", "/tmp/together"]
import run as does  # noqa: E402

OUT = does.OUT
R: list[dict] = []


def rows(q, *a):
    from agentos import dbcrypt
    db = dbcrypt.connect(str(does.HOME / "agentos.db"))
    try:
        return [tuple(r) for r in db.execute(q, a).fetchall()]
    finally:
        db.close()


def world() -> dict:
    goals = [does.api("/api/goals/" + g["id"]) for g in does.api("/api/goals")["goals"]]
    projects = [does.api("/api/projects/" + p["name"]) for p in does.api("/api/projects")["projects"]]
    convs = {r[0]: {"title": r[1], "space": r[2]} for r in rows("SELECT id,title,space_id FROM conversations")}
    return {
        "goals": [{"title": g["title"], "space": g.get("space_id"), "company": g.get("company_name"), "chat": g.get("conversation_id"),
                   "made": g.get("made"), "steps": [[s["kind"], s["due"], s["title"], s.get("owner_words")] for s in g["steps"]]} for g in goals],
        "projects": [{k: p.get(k) for k in ("name", "title", "kind", "space_id", "chat", "missions", "brief", "knowledge")}
                     | {"team": [t["name"] for t in p.get("team") or []], "company": (p.get("company") or {}).get("name")} for p in projects],
        "apps": rows("SELECT a.id,a.name,(SELECT conversation_id FROM app_versions v WHERE v.app_id=a.id ORDER BY version DESC LIMIT 1) FROM user_apps a"),
        "flows": rows("SELECT name,enabled,space_id FROM flows"),
        "tasks": rows("SELECT id,prompt,space_id FROM tasks"),
        "convs": convs}


async def say(ws, tag, cid, text, limit=900):
    print(f"\n### {tag}: {text}", flush=True)
    r = await does.turn(ws, cid, text, limit=limit)
    w = world()
    R.append({"tag": tag, "cid": cid, **r, "world": w})
    print(f"  {r['seconds']} s, tools {r['tools']}, cards {[(c['name'], c['answered']) for c in r['cards']]}, errors {r['errors']}")
    print("  > " + r["said"][-900:].replace("\n", "\n  > "), flush=True)
    for k in ("goals", "projects", "apps", "flows", "tasks"):
        print(f"  {k}: {json.dumps(w[k])[:700]}", flush=True)
    (OUT / "report.json").write_text(json.dumps(R, indent=1))
    return w


async def screens(pw, w):
    b = await pw.chromium.launch()
    for size, kw in (("desk", {"viewport": {"width": 1440, "height": 900}, "device_scale_factor": 2}),
                     ("phone", {"viewport": {"width": 390, "height": 844}, "is_mobile": True, "has_touch": True, "device_scale_factor": 3})):
        ctx = await b.new_context(reduced_motion="reduce", **kw)
        p = await ctx.new_page()
        await p.goto(does.BASE + "/")
        await p.wait_for_function("()=>typeof openApp==='function'", timeout=30000)
        await p.wait_for_timeout(2500)
        await p.evaluate("()=>{try{obClose()}catch(e){};const x=document.getElementById('ob-wiz');if(x)x.remove()}")
        todo = [("home", ""), ("goals", "()=>openApp('goals')"), ("projects", "()=>openApp('projects')"),
                ("missions", "()=>{JOBS.tab='run';JOBS.view='';openApp('jobs')}"), ("apps", "()=>openApp('studio')"),
                ("brief", "()=>openApp('brief')"), ("chat", "()=>openApp('chat')")]
        for i, g in enumerate(does.api("/api/goals")["goals"]):
            todo.append((f"goal-{i}", f"()=>goalOpen({json.dumps(g['id'])})"))
        for pr in w["projects"]:
            for tab in ("overview", "missions"):
                todo.append((f"project-{tab}", f"()=>{{openApp('projects');PROJ.tab='{tab}';projOpen({json.dumps(pr['name'])});PROJ.tab='{tab}'}}"))
        if w["flows"]:
            todo.append(("mission", f"()=>{{openApp('jobs');jobStudio({json.dumps(next((f[0] for f in w['flows'] if f[2] and not f[0].endswith('-desk')), w['flows'][0][0]))})}}"))
        todo.append(("ai-apps", "()=>{localStorage.setItem('setsub.permissions','Other AI apps');openApp('settings');settingsGo('permissions')}"))
        for name, js in todo:
            if js:
                await p.evaluate("()=>{try{[...WM.wins.values()].forEach(x=>closeWin(x))}catch(e){}}")
                await p.wait_for_timeout(350)
                await p.evaluate(js)
            await p.wait_for_timeout(2200)
            text = await p.evaluate("()=>{const x=document.querySelector('.win.active');return (x||document.body).innerText}")
            await p.screenshot(path=str(OUT / f"{name}-{size}.png"))
            (OUT / f"{name}-{size}.txt").write_text(text)
            low = text.lower()
            has = {"goal": any(g["title"].lower() in low for g in w["goals"]),
                   "project": any((x["title"] or x["name"]).lower() in low for x in w["projects"]),
                   "app": any(a[1].lower() in low for a in w["apps"]),
                   "mission": any((f[0].lower() in low) or (f[0].replace("-", " ").lower() in low) for f in w["flows"])
                   or any((t[1] or "")[:24].lower() in low for t in w["tasks"])}
            R.append({"screen": name, "size": size, "shows": has})
            print(f"  {size:<5} {name:<18} {has}", flush=True)
        await ctx.close()
    await b.close()


async def outside(ws):
    """Claude Code in somebody's own terminal, connected with a key: it reads, and asks before it changes."""
    got = does.api("/api/mcp/clients", {"name": "My terminal", "parts": ["goals", "projects", "missions"]})
    d = OUT / "outside"
    d.mkdir(exist_ok=True)
    (d / "mcp.json").write_text(json.dumps({"mcpServers": {"bento": {"type": "http", "url": does.BASE + "/api/mcp/bento",
                                                                       "headers": {"Authorization": "Bearer " + got["key"]}}}}))
    ask = "Using bento: how is my notebook goal going and which project works on it? Then add a step to the goal: ask the third customer for a photo, on 5 January. One short answer."
    print(f"\n### 8 an AI app outside Bento: {ask}", flush=True)
    t0 = time.time()
    p = await asyncio.create_subprocess_exec("claude", "-p", ask, "--mcp-config", str(d / "mcp.json"), "--strict-mcp-config",
                                             "--allowedTools", "mcp__bento", cwd=d, stdin=asyncio.subprocess.DEVNULL,
                                             stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.STDOUT)
    done, cards = asyncio.create_task(p.communicate()), []
    while not done.done() and time.time() - t0 < 300:
        try:
            ev = json.loads(await asyncio.wait_for(ws.recv(), 1))
        except asyncio.TimeoutError:
            continue
        if ev.get("type") == "approval_request":
            cards.append([ev["name"], ev.get("reason")])
            await ws.send(json.dumps({"type": "approval", "id": ev["id"], "approved": True}))
    said = (await done)[0].decode(errors="replace")
    w = world()
    R.append({"tag": "8 outside", "seconds": round(time.time() - t0, 1), "cards": cards, "said": said, "world": w})
    print(f"  {time.time() - t0:.1f} s, cards {cards}\n  > " + said[-900:].replace("\n", "\n  > "))
    print("  steps:", [s for g in w["goals"] for s in g["steps"] if "photo" in s[2].lower()], flush=True)
    (OUT / "report.json").write_text(json.dumps(R, indent=1))


async def main():
    import websockets
    from playwright.async_api import async_playwright
    srv = does.up()
    try:
        async with websockets.connect(f"ws://127.0.0.1:{does.PORT}/ws", max_size=None) as ws:
            new = lambda: does.api("/api/conversations", {"title": "New chat"})["id"]  # noqa: E731
            a = new()
            await say(ws, "1 goal", a, "I make notebooks by hand and sell a monthly box. I have two paying customers and want ten by 31 March. Get me there.")
            await say(ws, "2 site in the goal's chat", a, "For that I need a website where people can order the box. Set it up as a project with a team and build it.")
            w = world()
            if not w["projects"]:
                print("\n(no project came of that, so the person makes one with the wizard)", flush=True)
                does.api("/api/projects", {"name": "paper-box", "title": "Paper Box", "kind": "landing",
                                           "brief": {"goal": "Get ten paying customers for the notebook box by 31 March", "audience": "People who write by hand"},
                                           "team": {"mode": "new"}, "github": "none"})
                for _ in range(120):
                    try:
                        if does.api("/api/projects/paper-box").get("missions"):
                            break
                    except Exception:                                 # noqa: BLE001
                        pass
                    await asyncio.sleep(1)
            name = world()["projects"][0]["name"]
            pc = does.api(f"/api/projects/{name}/chat", {})
            pc = pc.get("conversation_id") or pc.get("cid")
            await say(ws, "3 work in the project's chat", pc, "No photos yet, go ahead without. The box is 900 rupees a month, one handmade notebook each month. "
                      "Change the page's headline to say that, then push it on a branch.")
            await say(ws, "4 app in the project's chat", pc, "Make me a small app that lists the orders for this project: name, date, paid or not.")
            await say(ws, "5 repeat in the project's chat", pc, "Every morning at 9, check this project and tell me what changed and what I should do next.")
            await say(ws, "6 what did, in the project's chat", pc, "I signed up my third customer today.")
            await say(ws, "7 fresh chat", new(), "How is my notebook business going? What do I have set up for it here, and what's next?")
            await outside(ws)
            w = world()
        async with async_playwright() as pw:
            await screens(pw, w)
    finally:
        (OUT / "report.json").write_text(json.dumps(R, indent=1))
        srv.terminate()
        try:
            srv.wait(15)
        except Exception:                                             # noqa: BLE001
            srv.kill()


t = time.time()
asyncio.run(main())
print("took", round(time.time() - t), "s")
