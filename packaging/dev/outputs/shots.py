"""Pictures of what run.py made, in Chat: the pages under each answer, all of them open, and a phone.

    python packaging/dev/outputs/shots.py HOME OUT        # HOME is run.py's DIR/home; it is copied, never written

A real server on a copy of that home, no brain asked. Also presses what is there: Open, Esc, Ask for a
change, and checks that nothing on the page runs wider than the screen. Prints FINDINGS ([] when fine)."""
import json
import os
import pathlib
import shutil
import subprocess
import sys
import time
import urllib.request

from playwright.sync_api import sync_playwright

SRC, OUT = pathlib.Path(sys.argv[1]).resolve(), pathlib.Path(sys.argv[2]).resolve()
PORT = int(os.environ.get("SHOTS_PORT", "8731"))
BASE = f"http://127.0.0.1:{PORT}"
FIND = []


def check(name, ok, more=""):
    print(("  ok   " if ok else "  FAIL ") + name + (f": {more}" if more and not ok else ""))
    if not ok:
        FIND.append(name)


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    home = OUT / "home"
    shutil.rmtree(home, ignore_errors=True)
    shutil.copytree(SRC, home, symlinks=True)
    cfg = json.loads((home / "config.json").read_text())
    cfg.update(port=PORT, setup_complete=True)                                     # the files stay where the run made them, and are only read
    (home / "config.json").write_text(json.dumps(cfg))
    env = {**os.environ, "AGENTOS_HOME": str(home), "AGENTOS_VAULT_KEYRING": "0", "AGENTOS_NO_ACCOUNT_STEP": "1"}
    srv = subprocess.Popen([sys.executable, "-m", "agentos", "serve", "--port", str(PORT), "--no-browser", "--if-running", "fail"],
                           env=env, stdout=open(OUT / "server.log", "w"), stderr=subprocess.STDOUT)
    try:
        for _ in range(120):
            try:
                urllib.request.urlopen(BASE + "/api/platform", timeout=2)
                break
            except Exception:                                 # noqa: BLE001
                time.sleep(.4)
        convs = json.loads(urllib.request.urlopen(BASE + "/api/conversations").read())
        convs = {c["title"]: c["id"] for c in (convs if isinstance(convs, list) else convs["conversations"])}
        with sync_playwright() as pw:
            b = pw.chromium.launch()
            for size, phone in (("desk", False), ("phone", True)):
                ctx = b.new_context(viewport={"width": 390, "height": 844} if phone else {"width": 1440, "height": 900}, device_scale_factor=2,
                                    has_touch=phone, is_mobile=phone, reduced_motion="reduce")
                p = ctx.new_page()
                p.set_default_timeout(5000)
                errs = []
                p.on("pageerror", lambda e: errs.append(str(e)))
                p.goto(BASE)
                p.wait_for_timeout(2500)
                p.evaluate("() => { try { obClose() } catch (e) {} window.showOnboarding = window.obOpen = () => {}; const w = document.getElementById('ob-wiz'); if (w) w.remove() }")
                p.evaluate("() => { openApp('chat'); const w = [...WM.wins.values()].pop(); if (w && !w.max && !document.body.classList.contains('phone')) toggleMax(w) }")
                p.wait_for_timeout(900)
                for name in [n for n in ("deck", "proposal", "budget", "invoice", "report", "flyer", "menu") if n in convs]:
                    p.evaluate("id => openConv(id)", convs[name])
                    p.wait_for_timeout(2200)
                    peek = p.query_selector(".mpv-peek")
                    if not peek:
                        if name != "report":
                            check(f"{size}: {name} shows its pages", False)
                        continue
                    peek.scroll_into_view_if_needed()
                    p.wait_for_timeout(1200)
                    p.screenshot(path=str(OUT / f"{name}-{size}.png"))
                    box = peek.bounding_box()
                    check(f"{size}: {name}'s peek is on the screen", box and box["width"] > 200 and box["x"] >= 0 and box["x"] + box["width"] <= (390 if phone else 1440), str(box))
                    fr = next((f for f in p.frames if "/api/files/pages" in f.url and "strip=1" in f.url), None)
                    check(f"{size}: {name}'s peek has words", bool(fr and len(fr.locator("body").inner_text()) > 20))
                    peek.click()
                    p.wait_for_timeout(1500)
                    check(f"{size}: {name} opens", bool(p.query_selector("#madeview iframe")))
                    p.screenshot(path=str(OUT / f"{name}-open-{size}.png"))
                    wide = p.evaluate("() => document.documentElement.scrollWidth - innerWidth")
                    check(f"{size}: nothing runs off the side", wide <= 0, str(wide))
                    if name == "deck":
                        small = p.evaluate("() => [...document.querySelectorAll('#madeview .mpv-top button')].map(b => Math.round(b.getBoundingClientRect().height))")
                        check(f"{size}: the buttons fit a finger", not phone or min(small) >= 44, str(small))
                        p.evaluate("() => [...document.querySelectorAll('#madeview .mpv-top button')].find(b => b.textContent === 'Ask for a change').click()")
                        p.wait_for_timeout(400)
                        check(f"{size}: asking for a change starts the message", "Notebook" in (p.evaluate("() => input.value") or "") or "change" in p.evaluate("() => input.value"), p.evaluate("() => input.value"))
                        p.evaluate("() => { input.value = ''; input.dispatchEvent(new Event('input')) }")
                    else:
                        p.keyboard.press("Escape")
                        p.wait_for_timeout(200)
                    check(f"{size}: it closes", not p.query_selector("#madeview"))
                check(f"{size}: no errors on the page", not errs, "; ".join(errs[:3]))
                ctx.close()
            b.close()
    finally:
        srv.terminate()
        srv.wait(20)
    print("FINDINGS", FIND)


main()
