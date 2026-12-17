"""Bento's own browser, live: a machine with no browser is offered one, downloads it, and the
Web window opens a page with it.

    .venv/bin/python packaging/dev/own-browser/run.py OUT_DIR [TREE]

A real server on a throwaway home. The place Bento downloads from is a stand-in on this
machine (standin.py), whose archive holds a script that starts the browser this machine
already has, so the run ends in a Web window that really works. The server is told this
machine has no browser (AGENTOS_NO_SYSTEM_BROWSER=1). Nothing is fetched from Google here, so
this checks everything but Google's own archive. TREE is the code to run (this checkout by
default; use a frozen copy, because editing the tree a throwaway server runs from trips the
integrity hold)."""
import asyncio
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
OUT = Path(sys.argv[1] if len(sys.argv) > 1 else "/tmp/own-browser")
OUT.mkdir(parents=True, exist_ok=True)
PY = sys.executable
PORT, STAND, SITEP = 18891, 18892, 18893
BASE = f"http://127.0.0.1:{PORT}"
FINDINGS: list[str] = []
NUM: dict = {}


def call(method, path, body=None, t=60):
    r = urllib.request.Request(BASE + path, method=method,
                               data=None if body is None else json.dumps(body).encode(),
                               headers={"Content-Type": "application/json", "Origin": BASE})
    return json.loads(urllib.request.urlopen(r, timeout=t).read())


def wait(fn, t=40.0, every=0.2):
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


def real_browser():
    for n in ("chromium", "chromium-browser", "google-chrome", "google-chrome-stable"):
        p = shutil.which(n)
        if p:
            return p
    return ""


def up(home, what, auto=False):
    shutil.rmtree(home, ignore_errors=True)
    (home / "work").mkdir(parents=True)
    # auto off for the pictures of the offer: with it on (the default) the server fetches the
    # browser by itself 25 s after it starts, which the last part of this run checks
    (home / "config.json").write_text(json.dumps({
        "agent_name": "Bento", "setup_complete": True, "permissions_migrated": True, "browser": {"auto": auto},
        "workspace": str(home / "work"), "memory": {"inject_facts": 0, "auto_learn": False}}))
    env = {k: v for k, v in os.environ.items() if "PROXY" not in k.upper() and not k.startswith("AGENTOS_")}
    env.update(AGENTOS_HOME=str(home), AGENTOS_VAULT_KEYRING="0", NO_PROXY="127.0.0.1,localhost",
               PYTHONPATH=str(TREE), AGENTOS_NO_SYSTEM_BROWSER="1",
               AGENTOS_BROWSER_DIR=str(home / "bento-browser"),
               AGENTOS_BROWSER_INDEX=f"http://127.0.0.1:{STAND}/last-known-good-versions-with-downloads.json",
               AGENTOS_BROWSER_HOSTS="127.0.0.1", AGENTOS_FETCH_ALLOW=f"127.0.0.1:{SITEP}")
    here = Path(__file__).parent
    (home / "site").mkdir()
    (home / "site" / "index.html").write_text(
        "<!doctype html><title>Morning numbers</title><body style='font:20px system-ui;margin:48px'>"
        "<h1>Morning numbers</h1><p>Orders today: 42</p><p>This page was opened by Bento's own browser.</p>")
    procs = [subprocess.Popen([PY, str(here / "standin.py"), str(STAND), what], env=env),
             subprocess.Popen([PY, "-m", "http.server", str(SITEP), "--bind", "127.0.0.1", "-d", str(home / "site")],
                              env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL),
             subprocess.Popen([PY, "-m", "agentos", "serve", "--port", str(PORT), "--no-browser",
                               "--if-running", "fail"], env=env, cwd=TREE,
                              stdout=open(home / "server.log", "w"), stderr=subprocess.STDOUT)]
    assert wait(lambda: call("GET", "/api/platform", t=3), 60), "the server did not start"
    return procs, env


def down(procs):
    for p in procs:
        p.terminate()
    for p in procs:
        try:
            p.wait(30)
        except subprocess.TimeoutExpired:
            p.kill()


def cli(env, *args):
    r = subprocess.run([PY, "-m", "agentos", *args], env=env, cwd=TREE, capture_output=True, text=True, timeout=120)
    return (r.stdout + r.stderr).strip(), r.returncode


async def tidy(p):
    # this home has no AI set up, so the setup wizard keeps offering itself: not what is shown here
    await p.evaluate("""()=>{document.querySelectorAll('#toasts .toast').forEach(t=>t.remove());
        try{obClose()}catch(e){}; const w=document.getElementById('ob-wiz'); if(w)w.remove()}""")


async def sizes(p, sel):
    return await p.evaluate("""(sel)=>[...document.querySelectorAll(sel)].filter(b=>b.checkVisibility()).map(b=>{
        const r=b.getBoundingClientRect();return {t:b.textContent.trim().slice(0,30),w:Math.round(r.width),h:Math.round(r.height),
        right:Math.round(r.right)}})""", sel)


async def desk(b, env):
    ctx = await b.new_context(viewport={"width": 1440, "height": 900}, device_scale_factor=2, reduced_motion="reduce")
    p = await ctx.new_page()
    await p.goto(BASE + "/")
    await p.wait_for_function("typeof openApp === 'function' && typeof ownbPaint === 'function'", timeout=30000)

    st = call("GET", "/api/browser/own")
    check(not st.get("own") and st.get("can_install"), f"with no browser the machine offers one: {st.get('line')!r}")
    out, _ = cli(env, "browser", "status")
    print("    $ bento browser status\n      " + out.replace("\n", "\n      "))
    check("bento browser install" in out, "the terminal says how to get one")
    (OUT / "own-browser-status-before.txt").write_text("$ bento browser status\n" + out + "\n")

    # 1. the Web window with no browser: the card, never a dead window
    await p.evaluate("()=>{try{obClose()}catch(e){};openApp('browser')}")
    await p.wait_for_selector(".ownb-web .pact", timeout=20000)
    await p.wait_for_timeout(600)
    await tidy(p)
    await p.screenshot(path=str(OUT / "own-browser-offer-desk.png"))
    words = await p.inner_text(".ownb-web")
    check("Download" in words and "MB" in words, "the Web window offers the download with its size")

    # 2. the download, as it goes
    t0 = time.time()
    await tidy(p)
    await p.click(".ownb-web .pact")
    await p.wait_for_function("""()=>{const i=document.querySelector('.ownb-web .ownb-bar i');
        return i&&parseInt(i.style.width)>=25}""", timeout=30000)
    await tidy(p)
    await p.screenshot(path=str(OUT / "own-browser-downloading-desk.png"))
    got = wait(lambda: (call("GET", "/api/browser/own").get("own") or {}).get("path"), 90)
    NUM["download_to_ready_s"] = round(time.time() - t0, 1)
    check(bool(got), f"it arrived and is the browser Bento uses: {got}")
    check(str(got or "").startswith(env["AGENTOS_BROWSER_DIR"]), "it is in Bento's own folder, nowhere else")

    # 3. the Web window opens a page with it
    await p.wait_for_selector(".bw-url", timeout=30000)
    await p.fill(".bw-url", f"http://127.0.0.1:{SITEP}/")
    await p.press(".bw-url", "Enter")
    await p.wait_for_function("()=>{const c=document.querySelector('.bw-view .sv-cv');return c&&c.width>300}", timeout=40000)
    await p.wait_for_timeout(2000)
    await tidy(p)
    await p.screenshot(path=str(OUT / "own-browser-web-desk.png"))
    stt = wait(lambda: (lambda s: s if "Morning numbers" in json.dumps(s) else None)(call("GET", "/api/browser")), 8)
    now = (call("GET", "/api/browser").get("state") or {})
    check(now.get("url", "").startswith(f"http://127.0.0.1:{SITEP}"), f"the Web window is on the page: {now.get('url')}")
    print(f"    tab title: {now.get('title')!r}" + ("" if stt else "  (the page's own title never arrived)"))
    await p.evaluate("()=>{document.querySelectorAll('.win').forEach(w=>{try{closeWin(w)}catch(e){}})}")
    await p.wait_for_timeout(900)

    # 4. Settings → System: which browser, update, remove
    await p.evaluate("()=>{openApp('settings');}")
    await p.wait_for_timeout(700)
    await p.evaluate("()=>placeSettings('system','Browser')()")
    await p.wait_for_selector(".ownb-box .ownb-line", timeout=20000)
    await p.wait_for_timeout(700)
    await p.evaluate("()=>{const b=document.querySelector('.win .ownb-box');if(b){setSubReveal&&setSubReveal(b);b.scrollIntoView({block:'center'})}}")
    await p.wait_for_timeout(400)
    await tidy(p)
    await p.screenshot(path=str(OUT / "own-browser-settings-desk.png"))
    line = await p.inner_text(".win .ownb-box")
    check("Update it" in line and "Remove" in line, "Settings says which browser and offers Update and Remove")
    check("Get it by itself" in line, "and has the switch for fetching it at a start")
    await ctx.close()

    out, _ = cli(env, "browser", "status")
    print("    $ bento browser status\n      " + out.replace("\n", "\n      "))
    check("it runs" in out, "the terminal says it runs")
    (OUT / "own-browser-status-after.txt").write_text("$ bento browser status\n" + out + "\n")
    out, _ = cli(env, "doctor")
    doc = [ln for ln in out.splitlines() if "browser" in ln.lower()]
    print("    $ bento doctor | grep browser\n      " + "\n      ".join(doc))
    check(bool(doc), "bento doctor has its line")


async def phone(b, env):
    # start again with none, so the phone sees the offer
    call("DELETE", "/api/browser/own")
    ctx = await b.new_context(viewport={"width": 390, "height": 844}, device_scale_factor=2, is_mobile=True,
                              has_touch=True, reduced_motion="reduce")
    p = await ctx.new_page()
    await p.goto(BASE + "/")
    await p.wait_for_function("typeof openApp === 'function' && typeof ownbPaint === 'function'", timeout=30000)
    await p.evaluate("()=>{try{obClose()}catch(e){};openApp('browser')}")
    await p.wait_for_selector(".ownb-web .pact", timeout=20000)
    await p.wait_for_timeout(700)
    await tidy(p)
    await p.screenshot(path=str(OUT / "own-browser-offer-phone.png"))
    bs = await sizes(p, ".ownb-web button")
    check(bs and all(x["h"] >= 44 and x["right"] <= 390 for x in bs), f"on a phone the button is a fingertip and on screen: {bs}")
    await tidy(p)
    await p.tap(".ownb-web .pact")
    await p.wait_for_function("()=>!!document.querySelector('.ownb-web .ownb-bar')", timeout=20000)
    await p.wait_for_timeout(900)
    await tidy(p)
    await p.screenshot(path=str(OUT / "own-browser-downloading-phone.png"))
    wait(lambda: (call("GET", "/api/browser/own").get("own") or {}).get("path"), 90)
    await p.wait_for_selector(".bw-url", timeout=30000)
    await p.wait_for_timeout(800)
    await tidy(p)
    await p.screenshot(path=str(OUT / "own-browser-ready-phone.png"))
    await ctx.close()


async def broken(b, env):
    """A build that will not start is never made the browser, and the page says why."""
    ctx = await b.new_context(viewport={"width": 1440, "height": 900}, device_scale_factor=2, reduced_motion="reduce")
    p = await ctx.new_page()
    await p.goto(BASE + "/")
    await p.wait_for_function("typeof openApp === 'function' && typeof ownbPaint === 'function'", timeout=30000)
    await p.evaluate("()=>{try{obClose()}catch(e){};openApp('browser')}")
    await p.wait_for_selector(".ownb-web .pact", timeout=20000)
    await tidy(p)
    await p.click(".ownb-web .pact")
    await p.wait_for_selector(".ownb-web .ownb-err", timeout=40000)
    await p.wait_for_timeout(500)
    await tidy(p)
    await p.screenshot(path=str(OUT / "own-browser-refused-desk.png"))
    said = await p.inner_text(".ownb-web .ownb-err")
    check("would not start" in said, f"a build that won't start is said, in words: {said!r}")
    check(not call("GET", "/api/browser/own").get("own"), "and it is not kept")
    await ctx.close()


async def main():
    from playwright.async_api import async_playwright
    real = real_browser()
    assert real, "this run wraps a browser already on the machine, and there is none"
    home = OUT / "home"
    async with async_playwright() as pw:
        b = await pw.chromium.launch()
        procs, env = up(home, "wrap:" + real)
        try:
            await desk(b, env)
            await phone(b, env)
        finally:
            down(procs)
        procs, env = up(home, "broken")
        try:
            await broken(b, env)
        finally:
            down(procs)
        await b.close()
    # Chromium ships with Bento: a machine with none gets it at a start, with nobody asking
    procs, env = up(home, "wrap:" + real, auto=True)
    try:
        t0 = time.time()
        got = wait(lambda: (call("GET", "/api/browser/own").get("own") or {}).get("path"), 90, 1.0)
        NUM["fetched_by_itself_after_s"] = round(time.time() - t0, 1)
        check(bool(got), f"a machine with no browser fetched its own at the start, unasked ({NUM['fetched_by_itself_after_s']} s)")
        out, _ = cli(env, "browser", "auto")
        check(": on" in out, "the terminal says the switch is on: " + out.strip())
    finally:
        down(procs)
    led = subprocess.run([PY, "-m", "agentos", "audit", "--limit", "40"], env=env, cwd=TREE, capture_output=True, text=True)
    print("NUMBERS", json.dumps(NUM))
    print("FINDINGS", json.dumps(FINDINGS, indent=1))
    shutil.rmtree(home, ignore_errors=True)
    sys.exit(1 if FINDINGS else 0)


if __name__ == "__main__":
    asyncio.run(main())
