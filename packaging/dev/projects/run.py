"""Projects, live: connect GitHub, Netlify and Supabase, make a project from a template, preview it,
have the agent change it from the chat, ship it.

    .venv/bin/python packaging/dev/projects/run.py OUT_DIR [TREE]

A real `bento serve` on a throwaway home, a stand-in GitHub / Netlify / Supabase (standin.py: real
bare git repositories, a Netlify that serves what was deployed, a Supabase that records every
query) and a scripted model (brain.py) that calls the real project tools. Pictures at 1440x900 and
on a 390px phone, and the terminal's face as a rendered transcript. TREE is the code to run (run
it from a frozen copy).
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
    (home / "config.json").write_text(json.dumps({
        "agent_name": "Bento", "setup_complete": True, "permissions_migrated": True, "autonomy": "balanced",
        "default_model": "custom/fake-1", "workspace": str(home / "work"), "port": PORT,
        "sandbox": {"root": str(home / "work")},
        "pricing": {"custom/fake-1": {"in": 0, "out": 0}}, "pricing_skip": ["custom/fake-1"],
        "memory": {"inject_facts": 0, "auto_learn": False}, "browser": {"auto": False},
        "providers": {"custom": {"enabled": True, "base_url": f"http://127.0.0.1:{BRAIN}/v1",
                                 "api_key": "", "models": ["fake-1"]}}}))
    env = environ()
    here = Path(__file__).parent
    procs = [subprocess.Popen([PY, str(here / "standin.py"), str(STANDIN), str(HOME / "git")], env=env,
                              stdout=open(HOME / "standin.log", "w"), stderr=subprocess.STDOUT),
             subprocess.Popen([PY, str(here / "brain.py"), str(BRAIN)], env=env,
                              stdout=open(HOME / "brain.log", "w"), stderr=subprocess.STDOUT),
             subprocess.Popen([PY, "-m", "agentos", "serve", "--port", str(PORT), "--no-browser",
                               "--if-running", "fail"], env=env, cwd=TREE,
                              stdout=open(HOME / "server.log", "w"), stderr=subprocess.STDOUT)]
    assert wait(lambda: call(BASE, "GET", "/api/platform", t=3), 60), "the server did not start"
    assert wait(lambda: call(SBASE, "POST", "/_test/state", {}, t=3), 20), "the stand-in did not start"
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
    await p.wait_for_selector(".pj .pj-conn", timeout=20000)
    if maxed:
        await p.evaluate("()=>{const w=WM.wins.get('projects');if(w&&!w.max&&typeof toggleMax==='function')toggleMax(w)}")
    await p.wait_for_timeout(600)


async def text(p, sel):
    return await p.evaluate(f"()=>[...document.querySelectorAll({json.dumps(sel)})].map(e=>e.textContent).join(' | ')")


async def allow_cards(p, t=8.0):
    """Click Allow on any approval card that shows up (a write_file at balanced, say)."""
    end = time.time() + t
    n = 0
    while time.time() < end:
        got = await p.evaluate("()=>{const b=[...document.querySelectorAll('button.allow')].find(x=>x.offsetParent||x.getClientRects().length);if(b){b.click();return 1}return 0}")
        n += got
        await p.wait_for_timeout(400)
    return n


async def desk(pw):
    b, ctx, p, errs = await page_for(pw)
    await open_projects(p)
    print("\n1. Nothing connected: three connections, and New project waits for GitHub", flush=True)
    dis = await p.evaluate("()=>document.querySelector('.pj-top .pact').disabled")
    check(dis, "New project is greyed until GitHub is connected")
    await tidy(p)
    await p.screenshot(path=str(OUT / "projects-empty-desk.png"))

    print("\n2. Sign in with GitHub: the device code", flush=True)
    await p.get_by_role("button", name="Sign in with GitHub").click()
    await p.wait_for_selector(".pj-code", timeout=10000)
    code = await text(p, ".pj-code")
    check(len(code) >= 8, f"a code to type on GitHub: {code}")
    await tidy(p)
    await p.screenshot(path=str(OUT / "projects-github-code-desk.png"))
    call(SBASE, "POST", "/_test/approve", {})
    ok = await p.wait_for_function("()=>/Connected as ada/.test(document.querySelector('.pj-conn').textContent)",
                                   timeout=30000)
    check(bool(ok), "after the yes on GitHub the card says Connected as ada")

    print("\n3. Netlify and Supabase: a pasted token each", flush=True)
    for name, tok in (("Netlify", "ok-netlify-x"), ("Supabase", "ok-supabase-x")):
        card = p.locator(".pj-cc", has_text=name)
        await card.get_by_role("button", name="Paste a token").click()
        await card.locator(".pj-tok input").fill(tok)
        await card.get_by_role("button", name="Save").click()
        await p.wait_for_function(f"()=>[...document.querySelectorAll('.pj-cc')].some(c=>c.textContent.startsWith({json.dumps(name)})&&/Connected/.test(c.textContent))", timeout=15000)
    vault_has = "ok-netlify-x" not in (HOME / "home" / "config.json").read_text()
    check(vault_has, "the tokens are not in config.json")
    await tidy(p)
    await p.screenshot(path=str(OUT / "projects-connected-desk.png"))

    print("\n4. A new project from the Landing site template", flush=True)
    await p.get_by_role("button", name="＋ New project").click()
    await p.locator(".pj-tpl", has_text="Landing site").click()
    await p.locator(".pj-fld", has_text="Name").locator("input").fill("launch")
    await p.locator(".pj-fld", has_text="Title on screen").locator("input").fill("Launch")
    await p.wait_for_function("()=>document.querySelectorAll('.pj-plan li').length>=4", timeout=10000)
    steps = await text(p, ".pj-plan li")
    check("ada/launch" in steps and "Netlify site" in steps and "Supabase project" in steps,
          f"the plan names the repository, the site and the database: {steps[:200]}")
    await tidy(p)
    await p.screenshot(path=str(OUT / "projects-new-desk.png"))
    await p.get_by_role("button", name="Make it").click()
    await p.wait_for_selector(".pj-links", timeout=60000)
    await p.wait_for_timeout(800)
    links = await text(p, ".pj-links a")
    check("Repository" in links and "Supabase" in links, f"the project page links its places: {links}")
    st = call(SBASE, "POST", "/_test/state", {})
    check("ada/launch" in st["repos"] and st["sites"], "GitHub has the repository and Netlify the site")
    sb = next(iter(st["sb"].values()), {})
    check(sb.get("applied") == ["0001_waitlist.sql"], f"the waitlist migration ran once: {sb.get('applied')}")
    await tidy(p)
    await p.screenshot(path=str(OUT / "projects-one-desk.png"))

    print("\n5. Deploy a preview from the page", flush=True)
    await p.get_by_role("button", name="Deploy a preview").click()
    await p.wait_for_function("()=>/Preview of main is up at/.test(document.querySelector('.pj').textContent)",
                              timeout=60000)
    said = await text(p, ".pj-ok")
    url = said.split(" at ")[-1].split(" ")[0]
    pg = await ctx.new_page()
    await pg.goto(url)
    h1 = await pg.text_content("h1")
    check(h1 == "Launch", f"the preview address serves the page: {h1}")
    await pg.set_viewport_size({"width": 1440, "height": 900})
    await pg.screenshot(path=str(OUT / "projects-preview-page.png"))
    await pg.close()
    await tidy(p)
    await p.screenshot(path=str(OUT / "projects-previewed-desk.png"))

    print("\n6. Ask the agent in chat to change the headline and preview it", flush=True)
    await p.evaluate("()=>openApp('chat')")
    await p.wait_for_selector("#input", timeout=20000)
    await p.evaluate("()=>{const w=WM.wins.get('chat');if(w&&!w.max&&typeof toggleMax==='function')toggleMax(w)}")
    await p.fill("#input", "Change the launch page headline to Plan your week in a minute and give me a preview")
    await p.press("#input", "Enter")
    await p.wait_for_selector("button.allow", timeout=30000)
    await p.wait_for_timeout(400)
    await tidy(p)
    await p.screenshot(path=str(OUT / "projects-chat-ask-desk.png"))
    asked = await allow_cards(p, 6)
    print(f"       (allowed {asked} card(s) on the way)", flush=True)
    await p.wait_for_function("()=>/Try it at/.test(document.querySelector('#feed').textContent)", timeout=90000)
    await p.wait_for_timeout(800)
    reply = await text(p, "#feed .msg.agent:last-of-type, #feed .msg:last-child")
    import re
    addr = re.findall(r"http://127\.0\.0\.1:\d+/site/[0-9a-f]+/", reply)
    check(bool(addr), f"the answer gives the preview address: {reply[-160:]}")
    if addr:
        pg = await ctx.new_page()
        await pg.goto(addr[-1])
        h1 = await pg.text_content("h1")
        check(h1 == "Plan your week in a minute", f"the branch's preview has the new headline: {h1}")
        await pg.close()
    st = call(SBASE, "POST", "/_test/state", {})
    bare = HOME / "git" / "ada" / "launch.git"
    main_page = subprocess.run(["git", "--git-dir", str(bare), "show", "main:site/index.html"],
                               capture_output=True, text=True).stdout
    check("Plan your week" not in main_page, "main is untouched: the change is on its branch")
    await tidy(p)
    await p.screenshot(path=str(OUT / "projects-chat-desk.png"))

    print("\n7. Back in the project: the pull request is listed, then ship to production", flush=True)
    await open_projects(p)
    await p.locator(".pj-card", has_text="Launch").click()
    await p.wait_for_selector(".pj-pr", timeout=20000)
    prs = await text(p, ".pj-pr")
    check("A clearer headline" in prs, f"the pull request is on the page: {prs[:160]}")
    await p.get_by_role("button", name="Ship to production").click()
    await p.locator(".dlg-ok").click()
    await p.wait_for_function("()=>/shipped from main/.test(document.querySelector('.pj').textContent)", timeout=60000)
    st = call(SBASE, "POST", "/_test/state", {})
    live = [d for d in st["deploys"].values() if not d["draft"]]
    check(len(live) == 1, f"one production deploy: {len(live)}")
    led = call(BASE, "GET", "/api/audit?limit=300")
    acts = {r.get("action") for r in led.get("entries") or []}
    check({"project.preview", "project.ship", "project.create"} <= acts,
          f"the ledger has the project's actions: {sorted(a for a in acts if a and a.startswith('project'))}")
    await tidy(p)
    await p.screenshot(path=str(OUT / "projects-shipped-desk.png"))
    check(not errs, f"no page errors: {errs[:3]}")
    await b.close()


async def phone(pw):
    b, ctx, p, errs = await page_for(pw, phone=True)
    print("\n8. On a phone", flush=True)
    await open_projects(p, maxed=False)
    await p.wait_for_selector(".pj-card", timeout=20000)
    await tidy(p)
    await p.screenshot(path=str(OUT / "projects-list-phone.png"))
    small = await p.evaluate("""()=>[...document.querySelectorAll('.pj button')].filter(b=>b.getClientRects().length)
        .map(b=>[b.textContent.trim().slice(0,24),Math.round(b.getBoundingClientRect().height)]).filter(x=>x[1]<44)""")
    check(not small, f"every button on the list is 44px or more: {small}")
    wide = await p.evaluate("()=>document.querySelector('.pj').scrollWidth<=document.querySelector('.pj').clientWidth+1")
    check(wide, "nothing runs past the right edge")
    await p.locator(".pj-card", has_text="Launch").click()
    await p.wait_for_selector(".pj-links", timeout=20000)
    await p.wait_for_timeout(500)
    await tidy(p)
    await p.screenshot(path=str(OUT / "projects-one-phone.png"))
    small = await p.evaluate("""()=>[...document.querySelectorAll('.pj button,.pj .pj-link')].filter(b=>b.getClientRects().length)
        .map(b=>[b.textContent.trim().slice(0,24),Math.round(b.getBoundingClientRect().height)]).filter(x=>x[1]<44)""")
    check(not small, f"every control on the project is 44px or more: {small}")
    await p.locator(".pj-top .pj-quiet").click()
    await p.get_by_role("button", name="＋ New project").click()
    await p.wait_for_selector(".pj-tpl", timeout=10000)
    await tidy(p)
    await p.screenshot(path=str(OUT / "projects-new-phone.png"))
    check(not errs, f"no page errors on the phone: {errs[:3]}")
    await b.close()


def terminal(env):
    print("\n9. The terminal's face", flush=True)
    out = []
    for args in (["project"], ["project", "templates"], ["project", "show", "launch"]):
        r = subprocess.run([PY, "-m", "agentos", *args], env=env, cwd=TREE, capture_output=True, text=True, timeout=60)
        out.append("$ bento " + " ".join(args) + "\n" + (r.stdout or r.stderr))
        check(r.returncode == 0, f"bento {' '.join(args)} answers")
    txt = "\n".join(out)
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
