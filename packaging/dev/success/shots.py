"""Pictures of two of the jobs in run.py, asked in the real page with a real Claude Code: the card and what comes of it.

    python packaging/dev/success/shots.py --out NEW_DIR

Needs Playwright beside Bento's own packages. Run it from a frozen copy of the tree, as run.py. It makes ~/Downloads for
the tidy job and refuses to start when there is one, then moves it into NEW_DIR."""
import importlib.util
import pathlib
import sys
import time

from playwright.sync_api import sync_playwright

HERE = pathlib.Path(__file__).resolve().parent


def load(name, path):
    """Both harnesses are called run.py, so each is loaded by its file."""
    spec = importlib.util.spec_from_file_location(name, path)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


does = load("does", HERE.parent / "chat-does" / "run.py")             # the server on a throwaway home
jobs = load("jobs", HERE / "run.py")
OUT = does.OUT


def ask(p, words, name, limit=400):
    """Type it, answer each card with Allow after a picture of it, and stop when the turn has ended."""
    p.evaluate("() => { openApp('chat'); newChat() }")
    p.wait_for_timeout(1500)
    p.fill("#input", words)
    p.keyboard.press("Enter")
    t0, n = time.time(), 0
    p.wait_for_function("() => RUNNING.size > 0", timeout=60000)
    while time.time() - t0 < limit:
        b = p.query_selector(".approval .allow:visible")
        if b:
            n += 1
            p.wait_for_timeout(900)
            b.scroll_into_view_if_needed()
            p.screenshot(path=str(OUT / f"{name}-card{n}.png"))
            b.click()
            p.wait_for_timeout(1200)
        elif not p.evaluate("() => RUNNING.size"):
            break
        p.wait_for_timeout(400)
    p.wait_for_timeout(5000)
    print(name, round(time.time() - t0, 1), "s,", n, "cards", flush=True)
    p.screenshot(path=str(OUT / f"{name}.png"))


def main():
    down = pathlib.Path.home() / "Downloads"
    if down.exists():
        raise SystemExit(f"{down} exists: this run needs to make it")
    srv = does.up()
    jobs.messy(down)
    try:
        with sync_playwright() as pw:
            b = pw.chromium.launch()
            p = b.new_context(viewport={"width": 1440, "height": 900}, reduced_motion="reduce").new_page()
            p.goto(does.BASE)
            p.wait_for_timeout(5000)
            for name in ("invoice", "tidy"):
                ask(p, dict(jobs.JOBS)[name][0], name)
            m = b.new_context(viewport={"width": 390, "height": 844}, has_touch=True, is_mobile=True, device_scale_factor=2).new_page()
            m.goto(does.BASE)
            m.wait_for_timeout(5000)
            m.evaluate("async () => { const c = (await (await fetch('/api/conversations')).json()); openApp('chat'); await openConv((c.conversations || c)[0].id) }")
            m.wait_for_timeout(3000)
            m.screenshot(path=str(OUT / "tidy-phone.png"))
            b.close()
    finally:
        srv.terminate()
        down.rename(OUT / "Downloads-after")


if __name__ == "__main__":
    main()
