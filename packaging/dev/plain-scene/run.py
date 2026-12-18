"""The Plain scene, live: nothing but the wallpaper, the search bar and your widgets.

    .venv/bin/python packaging/dev/plain-scene/run.py OUT_DIR TREE

A real `bento serve` on a throwaway home with two of Bento's sample apps as your apps. Plain shows no
greeting, an empty desktop offers Add a widget, the picker and right-click pin both apps in a row
under the search bar. Prints FINDINGS (empty when it works)."""
import json, os, shutil, subprocess, sys, time, urllib.request
from pathlib import Path
OUT = Path(sys.argv[1]); TREE = Path(sys.argv[2]); OUT.mkdir(parents=True, exist_ok=True)
PORT = 18941; BASE = f"http://127.0.0.1:{PORT}"
home = OUT / "home"; shutil.rmtree(home, ignore_errors=True); (home / "work").mkdir(parents=True)
(home / "config.json").write_text(json.dumps({"agent_name": "Bento", "setup_complete": True, "permissions_migrated": True,
    "port": PORT, "default_model": "ollama/none", "workspace": str(home / "work"),
    "memory": {"inject_facts": 0, "auto_learn": False}, "browser": {"auto": False}}))
env = {k: v for k, v in os.environ.items() if "PROXY" not in k.upper() and not k.startswith("AGENTOS_")}
env.update(AGENTOS_HOME=str(home), AGENTOS_VAULT_KEYRING="0", PYTHONPATH=str(TREE), NO_PROXY="127.0.0.1,localhost",
           AGENTOS_NO_ACCOUNT_STEP="1")
# two of Bento's own sample apps, put in as this person's apps
subprocess.run([sys.executable, "-c", f"""
import sys; sys.path.insert(0,{str(TREE)!r})
from agentos.memory import Store
s=Store({str(home / 'agentos.db')!r})
for n,f in (('Focus sessions','focus-sessions'),('Habit tracker','habit-tracker')):
    s.save_app(n,'◷','',open({str(TREE / 'agentos/sampleapps')!r}+'/'+f+'.html').read())
"""], env=env, check=True)
srv = subprocess.Popen([sys.executable, "-m", "agentos", "serve", "--port", str(PORT), "--no-browser"], env=env, cwd=TREE,
                       stdout=open(OUT / "server.log", "w"), stderr=subprocess.STDOUT)
F = []
def check(ok, what):
    print(("  ok   " if ok else "  FAIL ") + what)
    if not ok: F.append(what)
try:
    for _ in range(300):
        try: urllib.request.urlopen(BASE + "/api/platform", timeout=2); break
        except Exception: time.sleep(0.3)
    from playwright.sync_api import sync_playwright
    with sync_playwright() as p:
        b = p.chromium.launch()
        ctx = b.new_context(viewport={"width": 1440, "height": 900}, device_scale_factor=2, reduced_motion="reduce")
        pg = ctx.new_page(); pg.goto(BASE + "/")
        pg.wait_for_function("() => typeof setImmersiveScene === 'function'", timeout=30000); pg.wait_for_timeout(2500)
        pg.evaluate("() => { const o=document.getElementById('ob-wiz'); if(o) o.remove() }")
        pg.evaluate("() => setImmersiveScene('plain')"); pg.wait_for_timeout(1500)
        check(pg.evaluate("() => document.body.classList.contains('imm-plain')"), "the Plain scene is on")
        check(pg.evaluate("() => getComputedStyle(document.getElementById('home')).display") == "none", "no greeting or chips")
        check(pg.locator("#widgets .plain-hint").count() == 1, "an empty desktop says how to add a widget")
        pg.screenshot(path=str(OUT / "plain-empty-desk.png"))
        pg.click("#widgets .plain-hint button"); pg.wait_for_timeout(500)
        names = pg.locator("#ctxmenu button").all_inner_texts()
        check("Focus sessions" in names and "Habit tracker" in names, f"the picker lists your apps ({names})")
        pg.screenshot(path=str(OUT / "plain-picker-desk.png"))
        pg.locator("#ctxmenu button", has_text="Focus sessions").click(); pg.wait_for_timeout(800)
        # the second one from the desktop's own right-click menu
        pg.mouse.click(1380, 760, button="right"); pg.wait_for_timeout(500)
        check(pg.locator("#ctxmenu button", has_text="Add a widget").count() == 1, "right-click has Add a widget")
        pg.locator("#ctxmenu button", has_text="Add a widget").click(); pg.wait_for_timeout(400)
        pg.locator("#ctxmenu button", has_text="Habit tracker").click(); pg.wait_for_timeout(4000)
        check(pg.locator("#widgets .widget").count() == 2, "two widgets on the desktop")
        check(pg.locator("#widgets .plain-hint").count() == 0, "and the hint has gone")
        pg.screenshot(path=str(OUT / "plain-widgets-desk.png"))
        ctx.close()
        ctx = b.new_context(viewport={"width": 390, "height": 844}, device_scale_factor=3, is_mobile=True, has_touch=True, reduced_motion="reduce")
        pg = ctx.new_page(); pg.goto(BASE + "/")
        pg.wait_for_function("() => typeof setImmersiveScene === 'function'", timeout=30000); pg.wait_for_timeout(2500)
        pg.evaluate("() => { const o=document.getElementById('ob-wiz'); if(o) o.remove() }")
        pg.screenshot(path=str(OUT / "plain-phone.png"))
        ctx.close(); b.close()
finally:
    srv.terminate(); srv.wait(20)
print("FINDINGS", F)
