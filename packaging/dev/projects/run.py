"""Projects, live: sign in to GitHub, make a project with a company of its own, see its page, add to
what it knows, chat about it (the brief reaches the model), have its site-builder change it and use
the Supabase extension (the gate asks), then a second project inside a company you already have.

    .venv/bin/python packaging/dev/projects/run.py OUT_DIR [TREE]

A real `bento serve` on a throwaway home, a stand-in GitHub (standin.py: real bare git
repositories), a stand-in Supabase MCP server (supabase_mcp.py, set up as the person's "supabase"
server) and a scripted model (brain.py) that calls the real tools. Pictures at 1440x900 and on a
390px phone, and the terminal's face as a rendered transcript. TREE is the code to run (run it
from a frozen copy).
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
OUT = Path(sys.argv[1] if len(sys.argv) > 1 else "/tmp/projects-run")
OUT.mkdir(parents=True, exist_ok=True)
PY = sys.executable
PORT, STANDIN, BRAIN = 18971, 18972, 18973
BASE = f"http://127.0.0.1:{PORT}"
SBASE = f"http://127.0.0.1:{STANDIN}"
FINDINGS: list[str] = []
HOME = Path(os.environ.get("TMPDIR") or "/tmp") / "bento-projects-run"


def call(base, method, path, body=None, t=30):
    r = urllib.request.Request(base + path, method=method,
                               data=None if body is None else json.dumps(body).encode(),
                               headers={"Content-Type": "application/json", "Origin": base})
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
    sys.path.insert(0, str(Path(__file__).parent))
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
    here = Path(__file__).parent
    (home / "config.json").write_text(json.dumps({
        "agent_name": "Bento", "setup_complete": True, "permissions_migrated": True, "autonomy": "balanced",
        "default_model": "custom/fake-1", "workspace": str(home / "work"), "port": PORT,
        "sandbox": {"root": str(home / "work")},
        "pricing": {"custom/fake-1": {"in": 0, "out": 0}}, "pricing_skip": ["custom/fake-1"],
        "memory": {"inject_facts": 0, "auto_learn": False}, "browser": {"auto": False},
        "mcp_servers": {"supabase": {"transport": "stdio", "command": PY,
                                     "args": f'{TREE / "packaging/dev/projects/supabase_mcp.py"} '
                                             f'{HOME / "supabase-calls.jsonl"}', "enabled": True}},
        "providers": {"custom": {"enabled": True, "base_url": f"http://127.0.0.1:{BRAIN}/v1",
                                 "api_key": "", "models": ["fake-1"]}}}))
    env = environ()
    procs = [subprocess.Popen([PY, str(here / "standin.py"), str(STANDIN), str(HOME / "git")], env=env,
                              stdout=open(HOME / "standin.log", "w"), stderr=subprocess.STDOUT),
             subprocess.Popen([PY, str(here / "brain.py"), str(BRAIN)], env=env,
                              stdout=open(HOME / "brain.log", "w"), stderr=subprocess.STDOUT),
             subprocess.Popen([PY, "-m", "agentos", "serve", "--port", str(PORT), "--no-browser",
                               "--if-running", "fail"], env=env, cwd=TREE,
                              stdout=open(HOME / "server.log", "w"), stderr=subprocess.STDOUT)]
    assert wait(lambda: call(BASE, "GET", "/api/platform", t=3), 60), "the server did not start"
    assert wait(lambda: call(SBASE, "POST", "/_test/state", {}, t=3), 20), "the stand-in did not start"
    ok = wait(lambda: any(x.get("status") == "connected" for x in call(BASE, "GET", "/api/mcp", t=3)["servers"]), 40)
    check(bool(ok), "the Supabase extension is connected")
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
    await p.wait_for_function("()=>typeof openApp === 'function' && typeof renderProjects === 'function'",
                              timeout=30000)
    await p.wait_for_timeout(2000)
    await p.evaluate("()=>{try{obClose()}catch(e){};const w=document.getElementById('ob-wiz');if(w)w.remove()}")
    return b, ctx, p, errs


async def tidy(p):
    await p.evaluate("()=>document.querySelectorAll('#toasts .toast').forEach(t=>t.remove())")
    await p.wait_for_timeout(150)


async def open_projects(p, maxed=True):
    await p.evaluate("()=>{try{PROJ.view='list';PROJ.name=''}catch(e){}openApp('projects');try{projLoad()}catch(e){}}")
    await p.wait_for_selector(".k .k-head", timeout=20000)
    if maxed:
        await p.evaluate("()=>{const w=WM.wins.get('projects');if(w&&!w.max&&typeof toggleMax==='function')toggleMax(w)}")
    await p.wait_for_timeout(600)


async def text(p, sel):
    return await p.evaluate(f"()=>[...document.querySelectorAll({json.dumps(sel)})].map(e=>e.textContent).join(' | ')")


async def allow_cards(p, t=8.0):
    """Click Allow on any approval card that shows up."""
    end = time.time() + t
    n = 0
    while time.time() < end:
        got = await p.evaluate("()=>{const b=[...document.querySelectorAll('button.allow')].find(x=>x.offsetParent||x.getClientRects().length);if(b){b.click();return 1}return 0}")
        n += got
        await p.wait_for_timeout(400)
    return n


async def tab(p, name):
    await p.locator(".k-tab", has_text=name).click()
    await p.wait_for_timeout(500)


async def desk(pw):
    b, ctx, p, errs = await page_for(pw)
    await open_projects(p)
    print("\n0. The design kit: every component, light and dark", flush=True)
    await p.evaluate("()=>{const b=WM.wins.get('projects').el.querySelector('.wbody');b.replaceChildren(kGallery())}")
    await p.wait_for_timeout(500)
    await tidy(p)
    await p.screenshot(path=str(OUT / "kit-gallery-desk.png"))
    await p.evaluate("()=>{document.querySelector('.wbody > .k').scrollTop=820}")
    await p.wait_for_timeout(300)
    await p.screenshot(path=str(OUT / "kit-gallery-more-desk.png"))
    await p.evaluate("()=>{document.querySelector('.wbody > .k').scrollTop=0;applyTheme('nova')}")
    await p.wait_for_timeout(900)
    await tidy(p)
    await p.screenshot(path=str(OUT / "kit-gallery-dark-desk.png"))
    dark = await p.evaluate("()=>getComputedStyle(document.querySelector('.win .k .k-card')).backgroundColor")
    await p.evaluate("()=>applyTheme('porcelain')")
    await p.wait_for_timeout(900)
    light = await p.evaluate("()=>getComputedStyle(document.querySelector('.win .k .k-card')).backgroundColor")
    check(dark != light, f"a card follows the theme: {light} light, {dark} dark")
    await open_projects(p)
    print("\n1. No project yet: what you can make", flush=True)
    kinds = await text(p, "button.k-card .k-card-t")
    check(all(k in kinds for k in ("SaaS web app", "Landing page", "Mobile app", "Influencer and social",
                                    "Ad campaign", "Your own idea")), f"seven kinds to start from: {kinds}")
    await tidy(p)
    await p.screenshot(path=str(OUT / "projects-empty-desk.png"))

    print("\n2. A kind card starts the wizard; GitHub is connected inside it", flush=True)
    await p.locator("button.k-card", has_text="Landing page").click()
    await p.wait_for_selector(".k-stepper", timeout=10000)
    now = await text(p, ".k-stp.now")
    check("Name and goal" in now, f"picking a kind moves to the next step: {now}")
    await p.locator(".k-field:has(> .k-label:text-is('Name'))").locator("input").fill("Launch")
    await p.locator(".k-field:has(> .k-label:text-is('Goal'))").locator("textarea").fill("Get 500 people on the waitlist before we open")
    await p.locator(".k-field:has(> .k-label:text-is(\"Who it's for\"))").locator("input").fill("Small bakeries")
    await tidy(p)
    await p.screenshot(path=str(OUT / "projects-wizard-name-desk.png"))
    await p.get_by_role("button", name="Next").click()
    await p.wait_for_timeout(300)
    await tidy(p)
    await p.screenshot(path=str(OUT / "projects-wizard-team-desk.png"))
    await p.get_by_role("button", name="Next").click()
    await p.wait_for_timeout(300)
    files = await text(p, ".k-seg")
    check("GitHub" not in files and "This computer" in files, f"without GitHub the files step offers this computer: {files}")
    await tidy(p)
    await p.screenshot(path=str(OUT / "projects-wizard-github-desk.png"))
    await p.get_by_role("button", name="Sign in with GitHub").click()
    await p.wait_for_selector(".k-big-code", timeout=10000)
    call(SBASE, "POST", "/_test/approve", {})
    await p.wait_for_function("()=>/A new GitHub repository/.test((document.querySelector('.k-seg')||{}).textContent||'')", timeout=30000)
    picked = await text(p, ".k-seg button.on")
    check("A new GitHub repository" in picked, f"connected in the wizard, a new repository is picked: {picked}")
    await tidy(p)
    await p.screenshot(path=str(OUT / "projects-wizard-files-desk.png"))
    await p.get_by_role("button", name="Next").click()

    print("\n3. The last step: the plan, then Make it opens the chat", flush=True)
    await p.wait_for_function("()=>document.querySelectorAll('[data-pj=plan] li').length>=5", timeout=10000)
    steps = await text(p, "[data-pj=plan] li")
    check("ada/launch" in steps and "company for it" in steps and "Netlify" in steps,
          f"the plan names the repository, the company and the extensions: {steps[:240]}")
    await tidy(p)
    await p.screenshot(path=str(OUT / "projects-new-desk.png"))
    await p.get_by_role("button", name="Make it and open the chat").click()
    await p.wait_for_function("()=>{const f=document.getElementById('feed');return f&&/Before we build Launch/.test(f.textContent)}", timeout=90000)
    await p.wait_for_timeout(1200)
    await p.evaluate("()=>{const w=WM.wins.get('chat');if(w&&!w.max&&typeof toggleMax==='function')toggleMax(w)}")
    await p.wait_for_timeout(600)
    tabon = await text(p, "#ctabs .ctab.on")
    grp = await text(p, "#convs .convgrp.proj")
    check(tabon.startswith("Projects") and "Launch" in grp, f"made, it opens in Chat's Projects tab under Launch: {tabon} / {grp}")
    feed = await text(p, "#feed")
    check("Attach them here" in feed and "Higgsfield or Canva" in feed and "go ahead" in feed,
          "the team opens the chat by asking what it needs first, pictures included")
    await tidy(p)
    await p.screenshot(path=str(OUT / "projects-chat-tab-desk.png"))
    await open_projects(p)
    await p.locator("button.k-card", has_text="Launch").click()
    await p.wait_for_selector(".k-head.tinted", timeout=60000)
    await p.wait_for_selector(".k-frame iframe", timeout=20000)
    await p.wait_for_timeout(1800)
    one = call(BASE, "GET", "/api/projects/launch")
    check(one.get("company", {}).get("made") and one["company"]["name"] == "Launch",
          f"a company of its own: {one.get('company')}")
    check(set(one.get("people") or []) == {"site-builder", "copywriter"}, f"its people: {one.get('people')}")
    src = await p.evaluate("()=>document.querySelector('.k-frame iframe').getAttribute('src')")
    check(src.startswith("/api/site/"), f"the page is shown through its ticket, so its files load with no cookie: {src[:24]}")
    frame = p.frame_locator(".k-frame iframe")
    big = await frame.locator("h1").evaluate("e=>parseFloat(getComputedStyle(e).fontSize)")
    check(big > 30, f"its stylesheet loaded (the headline is {big}px)")
    h1 = await frame.locator("h1").text_content()
    check("get it done" in (h1 or ""), f"the page it built is shown here: {h1}")
    await tidy(p)
    await p.screenshot(path=str(OUT / "projects-overview-desk.png"))

    print("\n4. Team, extensions and knowledge", flush=True)
    await tab(p, "Team")
    people = await text(p, ".k-row .k-row-t")
    check("@site-builder" in people and "@copywriter" in people, f"the team: {people}")
    await tidy(p)
    await p.screenshot(path=str(OUT / "projects-team-desk.png"))
    await tab(p, "Extensions")
    ext = await text(p, ".k-row")
    check("Supabase" in ext and "Set up" in ext and "Connected · 2 tools" in ext,
          f"Supabase is connected with its two tools, Netlify isn't set up: {ext}")
    await tidy(p)
    await p.screenshot(path=str(OUT / "projects-extensions-desk.png"))
    await tab(p, "Knowledge")
    await p.locator(".k-field:has(> .k-label:text-is('Add something')) textarea").fill("We open on a Tuesday, never a Monday")
    await p.get_by_role("button", name="Add it").click()
    await p.wait_for_function("()=>/never a Monday/.test(document.querySelector('.win.active .k').textContent)", timeout=10000)
    check(True, "a note is in what it knows")
    await tidy(p)
    await p.screenshot(path=str(OUT / "projects-knowledge-desk.png"))

    print("\n5. Chat about it: the brief reaches the model, the work goes to its people", flush=True)
    await tab(p, "Overview")
    first = call(BASE, "POST", "/api/projects/launch/chat", {})["conversation_id"]
    await p.evaluate("(c)=>{openApp('chat');openConv(c)}", first)    # the page has the same chat beside it
    await p.wait_for_selector("#input", timeout=20000)
    await p.wait_for_timeout(1200)
    same = await p.evaluate("()=>currentConv")
    check(same == first, f"Chat about it opens the project's own chat, the one the wizard opened: {same == first}")
    await p.evaluate("()=>{const w=WM.wins.get('chat');if(w&&!w.max&&typeof toggleMax==='function')toggleMax(w)}")
    await p.fill("#input", "What is this project's goal?")
    await p.press("#input", "Enter")
    await p.wait_for_function("()=>/500 people/.test(document.querySelector('#feed').textContent)", timeout=60000)
    check(True, "asked in the project's chat, the answer quotes its goal")
    await p.fill("#input", "Change the headline to Plan your week in a minute and open a pull request")
    await p.press("#input", "Enter")
    asked = 0
    end = time.time() + 120
    saw_ext = False
    while time.time() < end:
        card = await p.evaluate("()=>{const b=[...document.querySelectorAll('button.allow')].find(x=>x.getClientRects().length);"
                                "if(!b)return '';const c=b.closest('.ap-card,.approval,.apcard,.ap-float')||b.parentElement.parentElement;return c?c.textContent:''}")
        if card and "migration" in card.lower() and not saw_ext:
            saw_ext = True
            await tidy(p)
            await p.screenshot(path=str(OUT / "projects-extension-asks-desk.png"))
        if card:
            await p.evaluate("()=>{const b=[...document.querySelectorAll('button.allow')].find(x=>x.getClientRects().length);if(b)b.click()}")
            asked += 1
        done = await p.evaluate("()=>/added the signups table|Sure, happy to help/.test(document.querySelector('#feed').textContent)")
        if done:
            break
        await p.wait_for_timeout(500)
    print(f"       (allowed {asked} card(s) on the way)", flush=True)
    check(saw_ext, "the Supabase extension's change was asked of the person")
    calls = [json.loads(x) for x in (HOME / "supabase-calls.jsonl").read_text().splitlines()] \
        if (HOME / "supabase-calls.jsonl").exists() else []
    check([c["tool"] for c in calls][-1:] == ["apply_migration"], f"the migration reached Supabase: {calls[-1:]}")
    bare = HOME / "git" / "ada" / "launch.git"
    br = subprocess.run(["git", "--git-dir", str(bare), "show", "new-headline:site/index.html"],
                        capture_output=True, text=True).stdout
    check("Plan your week in a minute" in br, "the branch has the new headline")
    main_page = subprocess.run(["git", "--git-dir", str(bare), "show", "main:site/index.html"],
                               capture_output=True, text=True).stdout
    check("Plan your week" not in main_page, "main is untouched: the change is on its branch")
    await p.wait_for_timeout(800)
    await tidy(p)
    await p.screenshot(path=str(OUT / "projects-chat-desk.png"))
    led = call(BASE, "GET", "/api/audit?limit=400")
    acts = {r.get("action") for r in led.get("entries") or []}
    check({"project.preview", "project.create", "mcp.use"} <= acts,
          f"the ledger has the project's steps and the extension's: {sorted(a for a in acts if a and (a.startswith('project') or a.startswith('mcp')))}")

    print("\n6. The pull request on the project's Code tab", flush=True)
    await open_projects(p)
    await p.locator("button.k-card", has_text="Launch").click()
    await p.wait_for_selector(".k-head.tinted", timeout=20000)
    await tab(p, "Code")
    await p.wait_for_selector(".k-row:has-text('#')", timeout=20000)
    prs = await text(p, ".k-row")
    check("A clearer headline" in prs, f"the pull request is on the page: {prs[:160]}")
    await tidy(p)
    await p.screenshot(path=str(OUT / "projects-code-desk.png"))

    print("\n7. A second project inside the company you already have", flush=True)
    await open_projects(p)
    await p.get_by_role("button", name="New project").click()
    await p.locator("button.k-card", has_text="Influencer and social").click()
    await p.locator(".k-field:has(> .k-label:text-is('Name'))").locator("input").fill("Buzz")
    await p.get_by_role("button", name="Next").click()
    await p.get_by_role("radio", name="A company I have").click()
    await p.wait_for_timeout(300)
    await tidy(p)
    await p.screenshot(path=str(OUT / "projects-existing-company-desk.png"))
    await p.get_by_role("button", name="Next").click()
    await p.get_by_role("radio", name="This computer", exact=True).click()
    await p.get_by_role("button", name="Next").click()
    await p.wait_for_function("()=>/Work in your company/.test(document.querySelector('[data-pj=plan]').textContent)", timeout=10000)
    await p.get_by_role("button", name="Make it and open the chat").click()
    await p.wait_for_function("()=>{const f=document.getElementById('feed');return f&&/Before we build Buzz/.test(f.textContent)}", timeout=90000)
    grp = await text(p, "#convs .convgrp.proj")
    check("Launch" in grp and "Buzz" in grp, f"Chat's Projects tab lists both projects: {grp}")
    two = call(BASE, "GET", "/api/projects/buzz")
    check(two.get("company", {}).get("name") == "Launch" and not two["company"].get("made"),
          f"Buzz works in the company it was given: {two.get('company')}")
    check(two.get("space_id") and two["space_id"] != one.get("space_id"), "with a space of its own")
    await open_projects(p)
    await p.wait_for_selector("button.k-card >> nth=1", timeout=10000)
    await tidy(p)
    await p.screenshot(path=str(OUT / "projects-list-desk.png"))
    check(not errs, f"no page errors: {errs[:3]}")
    await b.close()


async def phone(pw):
    b, ctx, p, errs = await page_for(pw, phone=True)
    print("\n8. On a phone", flush=True)
    await open_projects(p, maxed=False)
    await p.wait_for_selector("button.k-card", timeout=20000)
    await tidy(p)
    await p.screenshot(path=str(OUT / "projects-list-phone.png"))
    small = await p.evaluate("""()=>[...document.querySelectorAll('.k button')].filter(b=>b.getClientRects().length)
        .map(b=>[b.textContent.trim().slice(0,24),Math.round(b.getBoundingClientRect().height)]).filter(x=>x[1]<44)""")
    check(not small, f"every button on the list is 44px or more: {small}")
    wide = await p.evaluate("()=>document.querySelector('.wbody > .k').scrollWidth<=document.querySelector('.wbody > .k').clientWidth+1")
    check(wide, "nothing runs past the right edge")
    await p.locator("button.k-card", has_text="Landing page").click()
    await p.wait_for_selector(".k-head.tinted", timeout=20000)
    await p.wait_for_timeout(1500)
    await tidy(p)
    await p.screenshot(path=str(OUT / "projects-one-phone.png"))
    small = await p.evaluate("""()=>[...document.querySelectorAll('.k button,.k a')].filter(b=>b.getClientRects().length)
        .map(b=>[b.textContent.trim().slice(0,24),Math.round(b.getBoundingClientRect().height)]).filter(x=>x[1]<44)""")
    check(not small, f"every control on the project is 44px or more: {small}")
    wide = await p.evaluate("()=>document.querySelector('.wbody > .k').scrollWidth<=document.querySelector('.wbody > .k').clientWidth+1")
    check(wide, "the project page fits the phone")
    overlap = await p.evaluate("""()=>{const r=[...document.querySelectorAll('.k-tab,.k-head .k-chip,.k-head .k-btn')].map(e=>[e.textContent.trim(),e.getBoundingClientRect()]);
      const bad=[];for(let i=0;i<r.length;i++)for(let j=i+1;j<r.length;j++){const a=r[i][1],b=r[j][1];
        if(a.left<b.right-1&&b.left<a.right-1&&a.top<b.bottom-1&&b.top<a.bottom-1)bad.push(r[i][0]+' / '+r[j][0])}return bad}""")
    check(not overlap, f"no tab, chip or button sits on another: {overlap}")
    await p.locator(".k-head .k-back").click()
    await p.get_by_role("button", name="New project").click()
    await p.wait_for_selector("button.k-card", timeout=10000)
    await tidy(p)
    await p.screenshot(path=str(OUT / "projects-new-phone.png"))
    check(not errs, f"no page errors on the phone: {errs[:3]}")
    await b.close()


def terminal(env):
    print("\n9. The terminal's face", flush=True)
    out = []
    for args in (["project"], ["project", "kinds"], ["project", "show", "launch"]):
        r = subprocess.run([PY, "-m", "agentos", *args], env=env, cwd=TREE, capture_output=True, text=True, timeout=60)
        out.append("$ bento " + " ".join(args) + "\n" + (r.stdout or r.stderr))
        check(r.returncode == 0, f"bento {' '.join(args)} answers")
    txt = "\n".join(out)
    check("We open on a Tuesday" not in txt and "Knowledge   1 memories" in txt, "show counts what it knows")
    (OUT / "projects-terminal.txt").write_text(txt)
    page = ("<html><body style='margin:0;background:#1c1b22;color:#e8e6f0;font:14px/1.5 ui-monospace,Menlo,monospace'>"
            f"<pre style='padding:28px;margin:0;white-space:pre-wrap'>{html.escape(txt)}</pre></body></html>")
    (OUT / "projects-terminal.html").write_text(page)
    return OUT / "projects-terminal.html"


async def shoot_terminal(pw, page_file):
    b = await pw.chromium.launch()
    p = await b.new_page(viewport={"width": 1100, "height": 900}, device_scale_factor=2)
    await p.goto(page_file.as_uri())
    await p.screenshot(path=str(OUT / "projects-terminal.png"), full_page=True)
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
