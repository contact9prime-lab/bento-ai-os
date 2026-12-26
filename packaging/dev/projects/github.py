"""GitHub in one press, live: Connect GitHub, GitHub's own three pages (make the app, authorize, choose repositories) in a
second tab, back in Bento with everything connected; a project made there, changed, its versions read and gone back to; files
and memory kept in a private repository and brought back; then the phone.

    .venv/bin/python packaging/dev/projects/github.py OUT_DIR [TREE]

The GitHub is standin.py: its pages are plain, its repositories are real git repositories.
"""
import asyncio
import sys
import time
from pathlib import Path

import run
from run import BASE, HOME, OUT, SBASE, call, check, down, up, wait

_env = run.environ


def environ():
    e = _env()
    e.pop("AGENTOS_GITHUB_CLIENT_ID", None)          # no app yet: what a new person has
    return e


run.environ = environ
REPO = HOME / "git" / "ada"
WORDS = "() => (document.querySelector('.win.active .wbody') || document.body).innerText"
SMALL = """() => [...document.querySelectorAll('.win.active .k button, .win.active .k a.k-btn')].filter(b => b.checkVisibility() && b.getBoundingClientRect().height < 43.5)
  .map(b => b.innerText || b.ariaLabel)"""
WIDE = "() => { const r = document.querySelector('.win.active .k'); return r ? r.scrollWidth - r.clientWidth : 0 }"


async def walk():
    from playwright.async_api import async_playwright
    async with async_playwright() as pw:
        b = await pw.chromium.launch(args=["--no-sandbox"])
        ctx = await b.new_context(viewport={"width": 1440, "height": 900}, device_scale_factor=2, reduced_motion="reduce")
        pg = await ctx.new_page()
        errs = []
        pg.on("pageerror", lambda e: errs.append(str(e)))
        await pg.goto(BASE)
        await pg.wait_for_function("() => typeof projOpen === 'function' && typeof APPS !== 'undefined'")
        await pg.wait_for_timeout(1500)

        async def shot(name, page=pg):
            await page.wait_for_timeout(700)
            await page.screenshot(path=str(OUT / f"{name}.png"))

        async def has(text, t=15000, page=pg):
            await page.wait_for_function(f"t => ({WORDS})().includes(t)", arg=text, timeout=t)
        await pg.evaluate("() => { openApp('projects'); PROJ.gh = {} }")
        await pg.wait_for_selector('[data-pj="github"]')
        await pg.evaluate("() => document.querySelector('[data-pj=github]').scrollIntoView({block: 'center'})")
        await shot("1-connect")
        t0 = time.time()
        async with ctx.expect_page() as p2:
            await pg.click('[data-pj="github"]')
        gh = await p2.value
        await gh.wait_for_selector("#go")
        await shot("2-github-makes-the-app", gh)
        await shot("3-bento-waits")
        for name in ("4-github-authorize", "5-github-choose"):
            await gh.click("#go")
            await gh.wait_for_selector("#go")
            await shot(name, gh)
        await gh.click("#go")
        await gh.wait_for_function("() => document.body.innerText.includes('GitHub is connected')")
        await shot("6-done-tab", gh)
        await has("Connected as ada")
        check(True, f"connected with four presses and nothing typed ({time.time() - t0:.0f} s here)")
        await gh.close()
        await pg.wait_for_timeout(5000)                 # the toast goes
        await pg.evaluate("() => document.querySelector('[data-pj=keep]').scrollIntoView({block: 'end'})")
        await shot("7-connected")

        # files and memory
        ws = HOME / "home" / "work"
        (ws / "notes").mkdir(parents=True, exist_ok=True)
        (ws / "notes" / "winter menu.md").write_text("# Winter menu\n\nRye, cardamom buns, soup on Fridays.\n")
        call(BASE, "POST", "/api/memories", {"content": "The bakery opens at seven, Tuesday to Saturday."})
        await pg.click('[data-pj="keep"]')
        await has("are kept")
        kept = wait(lambda: call(BASE, "GET", "/api/projects")["keep"].get("at"), 30)
        check(bool(kept) and (REPO / "my-bento.git").is_dir(), "files and memory are in a private repository")
        await pg.evaluate("() => projLoad()")
        await shot("8-files-and-memory")
        print("   ", *run.subprocess.run(["git", "--git-dir", str(REPO / "my-bento.git"), "ls-tree", "-r", "--name-only", "main"], capture_output=True, text=True).stdout.split("\n"), sep="\n      ")

        # a project there, and its versions
        call(BASE, "POST", "/api/projects", {"name": "bakery", "title": "Bakery", "kind": "landing", "brief": {"goal": "People know what is baked today"}}, t=90)
        ok = wait(lambda: next((p for p in call(BASE, "GET", "/api/projects")["projects"] if p["name"] == "bakery" and p["repo"] and p["people"]), None), 60)
        check(bool(ok), "the project has a repository on GitHub")
        page = ws / "projects" / "bakery" / "site" / "index.html"
        page.write_text(page.read_text().replace("<body>", "<body><!-- warm -->", 1))
        r = call(BASE, "POST", "/api/projects/bakery/versions", {"do": "keep"})
        check(bool(r.get("sent")), "a change is a version, here and on GitHub")
        page.write_text(page.read_text().replace("warm", "warmer"))
        await pg.evaluate("() => projOpen('bakery', 'code')")
        await has("Every version")
        await shot("9-versions")
        n = await pg.evaluate("() => PROJ.vers.versions.length")
        await pg.get_by_role("button", name="Go back").first.click()
        await pg.wait_for_timeout(500)
        await pg.locator(".dlg button, .osd button").filter(has_text="Go back").last.click()
        await pg.wait_for_function("n => PROJ.vers && PROJ.vers.versions.length > n", arg=n)
        check("<!--" not in page.read_text(), "going back put the page as it was")
        check(await pg.evaluate("() => PROJ.vers.versions[1].title") == "Before going back", "and kept what was there")
        await pg.get_by_role("button", name="See", exact=True).nth(1).click()
        await pg.wait_for_function("() => document.querySelector('.k-sheet') && !document.querySelector('.k-sheet').innerText.includes('loading')")
        await shot("10-one-version")
        await pg.keyboard.press("Escape")
        await ctx.close()

        ph = await b.new_context(**{k: v for k, v in pw.devices["iPhone 13"].items() if k != "default_browser_type"}, reduced_motion="reduce")
        p = await ph.new_page()
        p.on("pageerror", lambda e: errs.append(str(e)))
        await p.goto(BASE)
        await p.wait_for_function("() => typeof projOpen === 'function' && typeof APPS !== 'undefined'")
        await p.wait_for_timeout(1200)
        await p.evaluate("() => openApp('projects')")
        await has("Connected as ada", page=p)
        await p.evaluate("() => [...document.querySelectorAll('.k-sec-t')].find(e => e.textContent === 'GitHub').scrollIntoView()")
        await shot("11-phone-github", p)
        check(not await p.evaluate(SMALL), f"every button is a finger wide: {await p.evaluate(SMALL)}")
        check(await p.evaluate(WIDE) <= 0, "nothing runs off the phone")
        await p.evaluate("() => projOpen('bakery', 'code')")
        await has("Every version", page=p)
        await shot("12-phone-versions", p)
        check(await p.evaluate(WIDE) <= 0, "nothing runs off the phone in Versions")
        check(not errs, f"no script error: {errs[:2]}")
        await b.close()


if __name__ == "__main__":
    procs, env = up()
    try:
        asyncio.run(walk())
        r = run.subprocess.run([sys.executable, "-m", "agentos", "project", "github"], env=env, cwd=run.TREE, capture_output=True, text=True)
        print(r.stdout, r.stderr[-300:])
        r = run.subprocess.run([sys.executable, "-m", "agentos", "project", "versions", "bakery"], env=env, cwd=run.TREE, capture_output=True, text=True)
        print(r.stdout, r.stderr[-300:])
    finally:
        down(procs)
    print("ALL GOOD" if not run.FINDINGS else "FINDINGS:\n  " + "\n  ".join(run.FINDINGS))
