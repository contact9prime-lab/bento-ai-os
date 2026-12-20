"""Project teams, edit and delete, GitHub as a wizard, a project's own chat, and the knowledge graph, live.

    .venv/bin/python packaging/dev/kg-team/run.py OUT_DIR [TREE]

A real `bento serve` on a throwaway home, the stand-in GitHub of packaging/dev/projects (real bare
git repositories) and a scripted model (brain.py) that fills the graph the way a model would.
Pictures at 1440x900 and on a 390px phone, and the terminal's face as a rendered transcript. TREE
is the code to run (run it from a frozen copy).
"""
import asyncio
import html
import json
import os
import shutil
import subprocess
import sys
import time
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
TREE = Path(sys.argv[2]).resolve() if len(sys.argv) > 2 else ROOT
OUT = Path(sys.argv[1] if len(sys.argv) > 1 else "/tmp/kg-team-run")
OUT.mkdir(parents=True, exist_ok=True)
PY = sys.executable
PORT, STANDIN, BRAIN = 18981, 18982, 18983
BASE = f"http://127.0.0.1:{PORT}"
FINDINGS: list[str] = []
HOME = Path(os.environ.get("TMPDIR") or "/tmp") / "bento-kg-team-run"


def call(method, path, body=None, t=30):
    r = urllib.request.Request(BASE + path, method=method, data=None if body is None else json.dumps(body).encode(),
                               headers={"Content-Type": "application/json", "Origin": BASE})
    return json.loads(urllib.request.urlopen(r, timeout=t).read() or b"{}")


def wait(fn, t=60.0, every=0.3):
    end = time.time() + t
    while time.time() < end:
        try:
            got = fn()
            if got:
                return got
        except Exception:  # noqa: BLE001
            pass
        time.sleep(every)
    return None


def check(ok, words):
    print(("  ok   " if ok else "  FAIL ") + words, flush=True)
    if not ok:
        FINDINGS.append(words)


def environ():
    sys.path.insert(0, str(TREE / "packaging/dev/projects"))
    import standin
    env = {k: v for k, v in os.environ.items() if "PROXY" not in k.upper() and not k.startswith("AGENTOS_")}
    env.update(standin.env(STANDIN, HOME / "git"))
    env.update(AGENTOS_HOME=str(HOME / "home"), AGENTOS_VAULT_KEYRING="0", NO_PROXY="127.0.0.1,localhost",
               PYTHONPATH=str(TREE), AGENTOS_NO_ACCOUNT_STEP="1")
    return env


def up():
    shutil.rmtree(HOME, ignore_errors=True)
    home = HOME / "home"
    (home / "work").mkdir(parents=True)
    (home / "config.json").write_text(json.dumps({
        "agent_name": "Bento", "setup_complete": True, "permissions_migrated": True, "autonomy": "balanced",
        "default_model": "custom/fake-1", "workspace": str(home / "work"), "port": PORT,
        "sandbox": {"root": str(home / "work")},
        "pricing": {"custom/fake-1": {"in": 0, "out": 0}}, "pricing_skip": ["custom/fake-1"],
        "memory": {"inject_facts": 8, "auto_extract": True}, "browser": {"auto": False},
        "providers": {"custom": {"enabled": True, "base_url": f"http://127.0.0.1:{BRAIN}/v1",
                                 "api_key": "", "models": ["fake-1"]}}}))
    env = environ()
    procs = [subprocess.Popen([PY, str(TREE / "packaging/dev/projects/standin.py"), str(STANDIN), str(HOME / "git")],
                              env=env, stdout=open(HOME / "standin.log", "w"), stderr=subprocess.STDOUT),
             subprocess.Popen([PY, str(Path(__file__).parent / "brain.py"), str(BRAIN)], env=env,
                              stdout=open(HOME / "brain.log", "w"), stderr=subprocess.STDOUT),
             subprocess.Popen([PY, "-m", "agentos", "serve", "--port", str(PORT), "--no-browser",
                               "--if-running", "fail"], env=env, cwd=TREE,
                              stdout=open(HOME / "server.log", "w"), stderr=subprocess.STDOUT)]
    assert wait(lambda: call("GET", "/api/platform", t=3), 60), "the server did not start"
    return procs, env


def down(procs):
    for p in procs:
        p.terminate()
    for p in procs:
        try:
            p.wait(10)
        except Exception:  # noqa: BLE001
            p.kill()


async def page_for(pw, phone=False):
    b = await pw.chromium.launch()
    kw = ({"viewport": {"width": 390, "height": 844}, "is_mobile": True, "has_touch": True, "device_scale_factor": 3}
          if phone else {"viewport": {"width": 1440, "height": 900}, "device_scale_factor": 2})
    ctx = await b.new_context(reduced_motion="reduce", **kw)
    p = await ctx.new_page()
    errs = []
    p.on("pageerror", lambda e: errs.append(str(e)))
    await p.goto(BASE + "/")
    await p.wait_for_function("()=>typeof openApp === 'function' && typeof renderProjects === 'function'", timeout=30000)
    await p.wait_for_timeout(2000)
    await p.evaluate("()=>{try{obClose()}catch(e){};const w=document.getElementById('ob-wiz');if(w)w.remove()}")
    return b, ctx, p, errs


async def tidy(p):
    await p.evaluate("()=>document.querySelectorAll('#toasts .toast').forEach(t=>t.remove())")
    await p.wait_for_timeout(150)


async def maxed(p, app):
    await p.evaluate(f"()=>{{const w=WM.wins.get('{app}');if(w&&!w.max&&typeof toggleMax==='function')toggleMax(w)}}")
    await p.wait_for_timeout(500)


async def text(p, sel):
    return await p.evaluate(f"()=>[...document.querySelectorAll({json.dumps(sel)})].map(e=>e.textContent).join(' | ')")


async def field(p, label):
    return p.locator(f".k-field:has(> .k-label:text-is({json.dumps(label)}))").locator("input,textarea,select").first


async def desk(pw):
    b, ctx, p, errs = await page_for(pw)
    await p.evaluate("()=>{PROJ.view='list';openApp('projects')}")
    await p.wait_for_selector(".k .k-head", timeout=20000)
    await maxed(p, "projects")

    print("\n1. The wizard: leave someone out, add a role, one you describe and an agent you have", flush=True)
    call("POST", "/api/subagents", {"name": "nora", "soul": "You edit videos.", "tools": ["read_file"]})
    await p.evaluate("()=>projLoad()")
    await p.wait_for_timeout(800)
    await p.locator("button.k-card", has_text="Influencer and social").click()
    await p.wait_for_selector(".k-stepper", timeout=10000)
    await (await field(p, "Name")).fill("Buzz")
    await (await field(p, "Goal")).fill("Grow the kids' channel to 50,000 subscribers")
    await p.get_by_role("button", name="Next").click()
    await p.wait_for_timeout(500)
    await p.locator(".k-row", has_text="Audience analyst").get_by_role("button", name="Leave out").click()
    await p.wait_for_timeout(300)
    await (await field(p, "Role")).select_option("app-builder")
    await p.get_by_role("button", name="Add to the team").click()
    await p.wait_for_timeout(300)
    await p.get_by_role("radio", name="Describe one").click()
    await (await field(p, "What they are")).fill("Copywriter")
    await (await field(p, "What they do")).fill("You write every title and description, short and warm.")
    await p.get_by_role("button", name="Add to the team").click()
    await p.wait_for_timeout(300)
    await p.get_by_role("radio", name="One of your agents").click()
    await (await field(p, "Agent")).select_option("nora")
    await p.get_by_role("button", name="Add to the team").click()
    await p.wait_for_timeout(400)
    rows = await text(p, ".k-row .k-row-t")
    check("@nora" in rows and "Copywriter" in rows and "Front-end builder" in rows, f"three added: {rows[:200]}")
    check("Left out" in await text(p, ".k-row .k-row-s"), "one left out")
    await tidy(p)
    await p.evaluate("()=>{const r=document.querySelector('.wbody > .k');r.scrollTop=0}")
    await p.screenshot(path=str(OUT / "projects-team-step-desk.png"))
    await p.evaluate("()=>{const r=document.querySelector('.wbody > .k');r.scrollTop=r.scrollHeight}")
    await p.wait_for_timeout(200)
    await p.screenshot(path=str(OUT / "projects-team-add-desk.png"))
    await p.get_by_role("button", name="Next").click()
    await p.wait_for_timeout(500)

    print("\n2. Connecting GitHub is a wizard on the files step", flush=True)
    check(await p.locator(".k-card .k-stepper").count() > 0, "GitHub has its own steps")
    await tidy(p)
    await p.screenshot(path=str(OUT / "projects-github-choose-desk.png"))
    await p.locator("button.k-card", has_text="Paste a token").click()
    await p.wait_for_timeout(400)
    steps = await text(p, ".k-step")
    check("Repository permissions" in steps and "Generate token" in steps, "the token steps are written out")
    await tidy(p)
    await p.screenshot(path=str(OUT / "projects-github-token-desk.png"))
    await (await field(p, "Token")).fill("ok-pasted-token")
    await p.get_by_role("button", name="Check and save").click()
    await p.wait_for_timeout(1500)
    check("new GitHub repository" in await text(p, ".k-seg button"), "connected: the GitHub choices appear")
    await p.locator("button.k-card", has_text="Sign in with GitHub").count()
    await p.get_by_role("button", name="Next").click()
    await p.wait_for_timeout(1200)
    await p.get_by_role("button", name="Make it and open the chat").click()
    ok = wait(lambda: any(x["name"] == "buzz" and x.get("space_id") for x in call("GET", "/api/projects")["projects"]), 90)
    check(bool(ok), "the project was made")
    proj = next(x for x in call("GET", "/api/projects")["projects"] if x["name"] == "buzz")
    names = [t["name"] for t in proj["team"]]
    check("audience-analyst" not in names and {"nora", "copywriter", "app-builder"} <= set(names), f"its team: {names}")
    await p.wait_for_timeout(2500)

    print("\n3. The project page: its chat beside every tab, Team, Edit", flush=True)
    await p.evaluate("()=>{openApp('projects');projOpen('buzz')}")
    await p.wait_for_selector(".k .k-head", timeout=20000)
    await maxed(p, "projects")
    await p.evaluate("()=>projPaint()")
    await p.wait_for_selector(".k .k-chat .cp-feed", timeout=10000)
    await p.wait_for_timeout(1500)
    feed = await text(p, ".k .k-chat .cp-feed")
    check("Before we build" in feed or "a few questions" in feed, "its chat is here, with the team's questions")
    inp = p.locator(".k .k-chat .cp-in")
    await inp.fill("Ada works at Northwind. Northwind sells kids' books.")
    await p.locator(".k .k-chat .cp-send").click()
    ok = wait(lambda: any("Noted" in (m.get("content") or "") for m in
                          call("GET", f"/api/conversations/{proj['chat']}")["messages"]), 40)
    check(bool(ok), "a message sent here is answered in the project's own conversation")
    await p.wait_for_timeout(1500)
    await tidy(p)
    await p.screenshot(path=str(OUT / "projects-chat-beside-desk.png"))
    await p.locator(".k-tab", has_text="Team").click()
    await p.wait_for_timeout(500)
    await (await field(p, "Role")).select_option("db-keeper")
    await p.get_by_role("button", name="Add to the team").click()
    await p.wait_for_timeout(1500)
    team = await text(p, ".k-row .k-row-t")
    check("@db-keeper" in team, f"added after it was made: {team[:160]}")
    await tidy(p)
    await p.screenshot(path=str(OUT / "projects-team-tab-desk.png"))
    await p.locator(".k .k-head").get_by_role("button", name="Edit", exact=True).click()
    await p.wait_for_selector(".k-sheet", timeout=5000)
    await (await field(p, "Name")).fill("Buzz Kids")
    await tidy(p)
    await p.screenshot(path=str(OUT / "projects-edit-desk.png"))
    await p.locator(".k-sheet").get_by_role("button", name="Save").click()
    await p.wait_for_timeout(1200)
    check(any(x["title"] == "Buzz Kids" for x in call("GET", "/api/projects")["projects"]), "edited: its name on screen")

    print("\n4. The knowledge graph fills from memory, and is searched", flush=True)
    for m in ("Ada works at Northwind", "Ada uses Figma", "Bo works at Northwind", "Northwind is based in Lisbon",
              "Bo uses Canva", "Ada lives in Porto", "Northwind sells kids' books", "Cy works at Brightside",
              "Brightside is based in Leeds", "Cy uses Figma"):
        call("POST", "/api/memories", {"content": m})
    call("POST", "/api/projects/buzz/knowledge", {"text": "Buzz posts on Tuesdays"})
    await p.evaluate("()=>{openApp('profile');profileSetTab(2)}")
    await p.wait_for_selector(".k .k-head", timeout=20000)
    await maxed(p, "profile")
    await p.wait_for_timeout(800)
    before = call("GET", "/api/kg/view")
    check(before["unmined"] >= 11, f"memories not in the graph yet: {before['unmined']}")
    await tidy(p)
    await p.screenshot(path=str(OUT / "kg-before-fill-desk.png"))
    await p.get_by_role("button", name="Fill from memory (11)").click()
    ok = wait(lambda: call("GET", "/api/kg/view")["counts"]["facts"] >= 10, 40)
    check(bool(ok), f"filled from memory: {call('GET', '/api/kg/view')['counts']}")
    await p.wait_for_timeout(1500)
    await tidy(p)
    await p.screenshot(path=str(OUT / "kg-graph-desk.png"))
    await p.locator(".k-search input").fill("ada")
    await p.wait_for_timeout(1200)
    v = call("GET", "/api/kg/view?q=ada")
    check({"Ada", "Northwind", "Lisbon"} <= {n["name"] for n in v["nodes"]}, "a search keeps what it joins")
    await tidy(p)
    await p.screenshot(path=str(OUT / "kg-search-desk.png"))
    # tap Ada in the drawing
    pt = await p.evaluate("""()=>{const st=KG,cv=st.cv,r=cv.getBoundingClientRect(),q=st.pos['ada'];
        return {x:r.left+q.x*st.cam.k+st.cam.x,y:r.top+q.y*st.cam.k+st.cam.y}}""")
    await p.mouse.click(pt["x"], pt["y"])
    await p.wait_for_timeout(600)
    side = await text(p, ".k-split .k-sec-t")
    check("Ada" in side, f"a tapped thing opens beside the graph: {side}")
    await tidy(p)
    await p.screenshot(path=str(OUT / "kg-selected-desk.png"))
    await p.locator(".k-search input").fill("")
    await p.wait_for_timeout(600)
    await p.get_by_label("Show your setup").check()
    await p.wait_for_timeout(1200)
    await tidy(p)
    await p.screenshot(path=str(OUT / "kg-setup-desk.png"))
    await p.get_by_label("Show your setup").uncheck()
    await p.get_by_role("radio", name="List").click()
    await p.wait_for_timeout(600)
    await tidy(p)
    await p.screenshot(path=str(OUT / "kg-list-desk.png"))
    await p.evaluate("()=>applyTheme('nova')")
    await p.get_by_role("radio", name="Graph").click()
    await p.wait_for_timeout(1200)
    await tidy(p)
    await p.screenshot(path=str(OUT / "kg-graph-dark-desk.png"))
    await p.evaluate("()=>applyTheme('porcelain')")
    await p.wait_for_timeout(600)
    # the lead hears the facts about the question
    cid = call("POST", "/api/conversations", {"title": "t"})["id"]
    call("POST", "/api/chat", {"text": "What does Northwind sell?", "conversation_id": cid}, t=60)
    msgs = call("GET", f"/api/conversations/{cid}")["messages"]
    said = msgs[-1]["content"] if msgs else ""
    check("Northwind —sells→" in said, f"the lead heard the fact about its question: {said[:160]}")

    print("\n5. A project's own graph, in its Knowledge tab", flush=True)
    call("POST", "/api/kg/fill")
    await p.evaluate("()=>{openApp('projects');projOpen('buzz','knowledge')}")
    await p.wait_for_selector(".k .k-head", timeout=20000)
    await maxed(p, "projects")
    await p.wait_for_timeout(1800)
    pv = call("GET", "/api/kg/view?project=buzz")
    check(any("Tuesdays" in f["o"] for f in pv["facts"]) and not any(f["s"] == "Cy" for f in pv["facts"]),
          "the project's graph is its own facts")
    await tidy(p)
    await p.screenshot(path=str(OUT / "projects-knowledge-graph-desk.png"))

    print("\n6. GitHub's own tools with the same sign-in", flush=True)
    await p.evaluate("()=>{PROJ.view='list';projPaint();projLoad()}")
    await p.wait_for_timeout(1000)
    await p.get_by_role("button", name="Add them").click()
    await p.wait_for_timeout(1500)
    cfg = json.loads((HOME / "home" / "config.json").read_text())
    gh = (cfg.get("mcp_servers") or {}).get("github") or {}
    check(gh.get("url") == "https://api.githubcopilot.com/mcp/", "GitHub's MCP server is set up")
    check("ok-pasted-token" not in json.dumps(cfg), "its key is in the vault, not in config")
    await tidy(p)
    await p.screenshot(path=str(OUT / "projects-github-connected-desk.png"))

    print("\n7. Delete: choose what goes with it", flush=True)
    await p.evaluate("()=>projOpen('buzz')")
    await p.wait_for_timeout(1200)
    await p.locator(".k .k-head").get_by_role("button", name="Delete", exact=True).click()
    await p.wait_for_selector(".k-sheet", timeout=5000)
    await tidy(p)
    await p.screenshot(path=str(OUT / "projects-delete-desk.png"))
    await p.get_by_label("Also delete its folder on this computer").check()
    await p.locator(".k-sheet .k-check").first.locator("input").check()
    await p.locator(".k-sheet").get_by_role("button", name="Delete Buzz Kids").click()
    await p.wait_for_timeout(2000)
    check(not any(x["name"] == "buzz" for x in call("GET", "/api/projects")["projects"]), "deleted")
    check(not (HOME / "home" / "work" / "projects" / "buzz").exists(), "its folder went")
    agents = [a["name"] for a in call("GET", "/api/subagents")["subagents"]]
    check("nora" in agents and "copywriter" not in agents, f"yours stay, the ones made for it went: {sorted(agents)[:12]}")
    check(not errs, f"no page errors: {errs[:3]}")
    await b.close()


async def phone(pw):
    print("\n8. On a phone", flush=True)
    b, ctx, p, errs = await page_for(pw, phone=True)
    call("POST", "/api/projects", {"name": "launch", "kind": "landing", "github": "none"})
    wait(lambda: any(x["name"] == "launch" and x.get("space_id") for x in call("GET", "/api/projects")["projects"]), 60)
    call("POST", "/api/projects/launch/chat", {})
    await p.evaluate("()=>{openApp('profile');profileSetTab(2)}")
    await p.wait_for_selector(".k .k-head", timeout=20000)
    await p.wait_for_timeout(1500)
    await tidy(p)
    await p.screenshot(path=str(OUT / "kg-graph-phone.png"))
    await p.evaluate("()=>{openApp('projects');projOpen('launch','chat')}")
    await p.wait_for_timeout(2000)
    check(await p.locator(".k-tab", has_text="Chat").count() > 0, "on a phone its chat is a tab")
    await tidy(p)
    await p.screenshot(path=str(OUT / "projects-chat-phone.png"))
    await p.evaluate("()=>{PROJ.tab='team';projPaint()}")
    await p.wait_for_timeout(800)
    await tidy(p)
    await p.screenshot(path=str(OUT / "projects-team-phone.png"))
    over = await p.evaluate("""()=>{const out=[];document.querySelectorAll('.k .k-btn,.k .k-tab').forEach(e=>{if(e.closest('.k-tabs'))return;const r=e.getBoundingClientRect();
        if(r.width&&(r.right>window.innerWidth+1||r.height<43))out.push((e.textContent||'').trim().slice(0,20)+':'+Math.round(r.height))});return out.slice(0,6)}""")
    check(not over, f"every control fits and is a finger tall: {over}")
    check(not errs, f"no page errors: {errs[:3]}")
    await b.close()


def terminal(env):
    print("\n9. The terminal's face", flush=True)
    out = []
    for args in (["kg"], ["kg", "search", "northwind"], ["project", "team", "launch"],
                 ["project", "team", "launch", "add", "--title", "Photographer", "--department", "Studio"]):
        r = subprocess.run([PY, "-m", "agentos", *args], env=env, cwd=TREE, capture_output=True, text=True, timeout=60)
        out.append("$ bento " + " ".join(args) + "\n" + (r.stdout or r.stderr))
        check(r.returncode == 0, f"bento {' '.join(args)} answers")
    txt = "\n".join(out)
    (OUT / "kg-team-terminal.txt").write_text(txt)
    page = ("<html><body style='margin:0;background:#1c1b22;color:#e8e6f0;font:14px/1.5 ui-monospace,Menlo,monospace'>"
            f"<pre style='padding:28px;margin:0;white-space:pre-wrap'>{html.escape(txt)}</pre></body></html>")
    (OUT / "kg-team-terminal.html").write_text(page)
    return OUT / "kg-team-terminal.html"


async def shoot_terminal(pw, page_file):
    b = await pw.chromium.launch()
    p = await b.new_page(viewport={"width": 1100, "height": 900}, device_scale_factor=2)
    await p.goto(page_file.as_uri())
    await p.screenshot(path=str(OUT / "kg-team-terminal.png"), full_page=True)
    await b.close()


async def main():
    from playwright.async_api import async_playwright
    procs, env = up()
    try:
        async with async_playwright() as pw:
            await desk(pw)
            await phone(pw)
            await shoot_terminal(pw, terminal(env))
    finally:
        down(procs)
    print("\nFINDINGS:", json.dumps(FINDINGS, indent=1))
    return 1 if FINDINGS else 0


if __name__ == "__main__":
    sys.exit(asyncio.run(main()))
