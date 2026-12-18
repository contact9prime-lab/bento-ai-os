"""Sign in in a normal window, live.

    .venv/bin/python packaging/dev/plain-signin/run.py OUT_DIR [TREE]

A real `bento serve` on a throwaway home, given a screen (Xvfb on :78) so a window can open.
Settings → Accounts → Websites is driven as a person drives it: type the site, press Open a
window. A real Chromium opens on the Xvfb screen with the shared browser's profile; the row says
it is open; the window is closed and the row comes back. The Web window's Google banner is drawn
over the address Google sends a refused sign-in to. Ends by printing FINDINGS (empty when it works).
TREE is the code to run (this checkout by default; run it from a frozen copy)."""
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
OUT = Path(sys.argv[1] if len(sys.argv) > 1 else "/tmp/plain-signin")
OUT.mkdir(parents=True, exist_ok=True)
PY = sys.executable
PORT, DISPLAY = 18894, ":78"
BASE = f"http://127.0.0.1:{PORT}"
FINDINGS: list[str] = []
REJECTED = "https://accounts.google.com/v3/signin/rejected?app_domain=https%3A%2F%2Fauth.suno.com&flowName=GeneralOAuthFlow"


def call(method, path, body=None, t=30):
    r = urllib.request.Request(BASE + path, method=method,
                               data=None if body is None else json.dumps(body).encode(),
                               headers={"Content-Type": "application/json", "Origin": BASE})
    return json.loads(urllib.request.urlopen(r, timeout=t).read())


def wait(fn, t=30.0, every=0.3):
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


def window_pids(home):
    out = subprocess.run(["pgrep", "-f", f"user-data-dir={home}/browser/profile"], capture_output=True, text=True)
    return [int(x) for x in out.stdout.split()]


def up(home):
    shutil.rmtree(home, ignore_errors=True)
    (home / "work").mkdir(parents=True)
    (home / "config.json").write_text(json.dumps({
        "agent_name": "Bento", "setup_complete": True, "permissions_migrated": True, "port": PORT,
        "workspace": str(home / "work"), "browser": {"auto": False},
        "memory": {"inject_facts": 0, "auto_learn": False}}))
    env = {k: v for k, v in os.environ.items() if "PROXY" not in k.upper() and not k.startswith("AGENTOS_")}
    env.update(AGENTOS_HOME=str(home), AGENTOS_VAULT_KEYRING="0", NO_PROXY="127.0.0.1,localhost",
               PYTHONPATH=str(TREE), AGENTOS_NO_ACCOUNT_STEP="1", DISPLAY=DISPLAY)
    env.pop("WAYLAND_DISPLAY", None)
    proc = subprocess.Popen([PY, "-m", "agentos", "serve", "--port", str(PORT), "--no-browser", "--if-running", "fail"],
                            env=env, cwd=TREE, stdout=open(home / "server.log", "w"), stderr=subprocess.STDOUT)
    assert wait(lambda: call("GET", "/api/platform", t=3), 60), "the server did not start"
    return proc


async def page_for(pw, phone=False):
    b = await pw.chromium.launch()
    kw = ({"viewport": {"width": 390, "height": 844}, "is_mobile": True, "has_touch": True} if phone
          else {"viewport": {"width": 1440, "height": 900}})
    ctx = await b.new_context(device_scale_factor=2, reduced_motion="reduce", **kw)
    p = await ctx.new_page()
    await p.goto(BASE + "/")
    await p.wait_for_function("()=>typeof openApp === 'function' && typeof placeSettings === 'function'", timeout=30000)
    await p.wait_for_timeout(2500)
    await p.evaluate("()=>{try{obClose()}catch(e){};const w=document.getElementById('ob-wiz');if(w)w.remove()}")
    return b, ctx, p


async def tidy(p):
    await p.evaluate("()=>document.querySelectorAll('#toasts .toast').forEach(t=>t.remove())")


async def websites(p):
    await p.evaluate("()=>placeSettings('accounts','Websites')()")
    await p.wait_for_selector("#sites-win", timeout=20000)
    await p.wait_for_timeout(1200)
    await p.evaluate("()=>document.getElementById('sites-win').scrollIntoView({block:'center'})")
    await p.wait_for_timeout(400)


async def main(home):
    from playwright.async_api import async_playwright
    async with async_playwright() as pw:
        b, ctx, p = await page_for(pw)
        await websites(p)
        check(not await p.locator("#sites-win").is_disabled(), "Open a window is offered at this computer, with a screen")
        await tidy(p)
        await p.screenshot(path=str(OUT / "sites-normal-window-desk.png"))
        await p.fill("#sites-new", "suno.com")
        await p.click("#sites-win")
        pids = wait(lambda: window_pids(home), 20)
        check(bool(pids), f"a Chromium window opened on the screen with the shared profile ({pids})")
        argv = open(f"/proc/{pids[0]}/cmdline").read().split("\0") if pids else []
        check(pids and not any("remote-debugging" in a or "headless" in a for a in argv),
              "that window has no debugging pipe and is not headless")
        await p.wait_for_function("()=>/is open on this computer/.test(document.body.innerText)", timeout=10000)
        await p.wait_for_timeout(500)
        await p.evaluate("()=>document.getElementById('sites-win').scrollIntoView({block:'center'})")
        check(await p.locator("#sites-win").is_disabled(), "the button waits while the window is open")
        await p.screenshot(path=str(OUT / "sites-normal-window-open-desk.png"))
        w = call("GET", "/api/sites")["window"]
        check((w.get("open") or {}).get("site") == "suno.com", f"/api/sites says the window is open ({w})")
        rows = [r for r in call("GET", "/api/audit?limit=50").get("entries", []) if r.get("action") == "browser.signin"]
        check(bool(rows), "opening it is a browser.signin ledger row")
        os.kill(min(pids), 15)                # the window's main process; its helpers go with it
        await p.wait_for_function("()=>!/is open on this computer/.test(document.body.innerText)", timeout=40000)
        check(not call("GET", "/api/sites")["window"].get("open"), "closing the window gives the profile back")
        # the Web window, at the address Google sends a refused sign-in to
        await p.evaluate("()=>openApp('browser')")
        await p.wait_for_selector(".bw-ask", state="attached", timeout=20000)
        await p.wait_for_timeout(3000)           # the real browser starts
        # the real browser is sent to the address Google sends a refused sign-in to (no network
        # here, so the page is an error page; the address is what the banner reads)
        await p.evaluate(f"""()=>WM.wins.get('browser').sv.send({{type:'navigate',url:{json.dumps(REJECTED)}}})""")
        await p.wait_for_function("()=>{const g=document.querySelector('.bw-gate');return g&&!g.hidden}", timeout=20000)
        await p.wait_for_timeout(1500)
        gate = await p.locator(".bw-gate").inner_text()
        check("suno.com" in gate and "normal window" in gate, f"the Web window offers the normal window ({gate[:80]})")
        await tidy(p)
        await p.screenshot(path=str(OUT / "browser-google-refused-desk.png"))
        await b.close()
        b, ctx, p = await page_for(pw, phone=True)
        await websites(p)
        await tidy(p)
        await p.screenshot(path=str(OUT / "sites-normal-window-phone.png"))
        await b.close()


if __name__ == "__main__":
    home = Path(os.environ.get("PLAIN_HOME") or "/tmp/plain-signin-home")
    xvfb = subprocess.Popen(["Xvfb", DISPLAY, "-screen", "0", "1280x800x24"], stderr=subprocess.DEVNULL)
    time.sleep(1)
    proc = up(home)
    try:
        asyncio.run(main(home))
    finally:
        for pid in window_pids(home):
            try:
                os.kill(pid, 9)
            except ProcessLookupError:
                pass
        proc.terminate()
        xvfb.terminate()
    print("FINDINGS", FINDINGS)
