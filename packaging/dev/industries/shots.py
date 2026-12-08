"""Screenshots of the industry packs: the gallery, an open pack, what Add makes, the Office's
Company panel and setup's company step, at 1440x900 and on a 390px phone, plus the terminal.

    .venv/bin/python packaging/dev/industries/shots.py OUT_DIR

A real `bento serve` on a throwaway home with the stand-in brain (sample-apps-e2e/brain.py), set up
and with no company yet. Nothing here touches this machine's own Bento.
"""
import asyncio
import html
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
import urllib.request
from pathlib import Path

from playwright.async_api import async_playwright

ROOT = Path(__file__).resolve().parents[3]
PY = sys.executable
PORT, BRAIN = 8771, 8772
SIZES = (("desk", dict(viewport={"width": 1440, "height": 900}, device_scale_factor=2)),
         ("phone", dict(viewport={"width": 390, "height": 844}, device_scale_factor=2, is_mobile=True,
                        has_touch=True)))


def wait_up(url, t=60):
    end = time.time() + t
    while time.time() < end:
        try:
            urllib.request.urlopen(url, timeout=2).read()
            return
        except Exception:                                            # noqa: BLE001
            time.sleep(0.4)
    raise SystemExit(f"{url} never answered")


def post(base, path, body):
    req = urllib.request.Request(base + path, data=json.dumps(body).encode(), method="POST",
                                 headers={"Content-Type": "application/json", "Origin": base})
    return json.loads(urllib.request.urlopen(req, timeout=60).read())


def env_for(home: Path) -> dict:
    env = {k: v for k, v in os.environ.items() if "PROXY" not in k.upper() and not k.startswith("AGENTOS_")}
    env.update(AGENTOS_HOME=str(home), AGENTOS_VAULT_KEYRING="0", NO_PROXY="127.0.0.1,localhost")
    return env


def up(home: Path):
    shutil.rmtree(home, ignore_errors=True)
    (home / "work").mkdir(parents=True)
    (home / "config.json").write_text(json.dumps({
        "agent_name": "Bento", "setup_complete": True, "permissions_migrated": True,
        "default_model": "custom/fake-1", "workspace": str(home / "work"),
        "pricing": {"custom/fake-1": {"in": 0, "out": 0}}, "pricing_skip": ["custom/fake-1"],
        "providers": {"custom": {"enabled": True, "base_url": f"http://127.0.0.1:{BRAIN}/v1",
                                 "api_key": "", "models": ["fake-1"]}}}))
    env = env_for(home)
    logs = home / "logs"
    logs.mkdir()
    procs = [subprocess.Popen([PY, str(ROOT / "packaging/dev/sample-apps-e2e/brain.py"), str(BRAIN)], env=env,
                              stdout=open(logs / "brain.log", "w"), stderr=subprocess.STDOUT),
             subprocess.Popen([PY, "-m", "agentos", "serve", "--port", str(PORT), "--no-browser",
                               "--if-running", "fail"], env=env, cwd=ROOT,
                              stdout=open(logs / "server.log", "w"), stderr=subprocess.STDOUT)]
    wait_up(f"http://127.0.0.1:{PORT}/api/platform")
    return procs, f"http://127.0.0.1:{PORT}"


def down(procs):
    for p in procs:
        p.terminate()
    for p in procs:
        try:
            p.wait(10)
        except subprocess.TimeoutExpired:
            p.kill()


async def boot(p, base):
    await p.goto(base + "/")
    await p.wait_for_function("typeof openApp === 'function'", timeout=30000)
    await p.wait_for_timeout(2500)
    # the setup wizard opens over a machine with steps left; these shots are of the desktop
    await p.evaluate("()=>{try{obClose()}catch(e){}}")
    await p.wait_for_timeout(400)


async def shot(p, path, el=None):
    await p.evaluate("()=>document.querySelectorAll('#toasts .toast').forEach(t=>t.remove())")
    if el:
        # to its top, then a little back, so a sticky row of tabs doesn't cover its heading
        await p.locator(el).first.evaluate("""e=>{e.scrollIntoView({block:'start'});
            for(let a=e.parentElement;a;a=a.parentElement){if(a.scrollHeight>a.clientHeight+4&&
              getComputedStyle(a).overflowY!=='visible'){a.scrollTop-=110;break}}}""")
        await p.wait_for_timeout(350)
    await p.screenshot(path=str(path))


async def settings(p, base, out, name):
    await p.evaluate("()=>placeSettings('companies','New company')()")
    await p.locator('[data-ind-host="set"] .ind-card').first.wait_for(timeout=20000)
    await p.wait_for_timeout(700)
    await shot(p, out / f"industries-gallery-{name}.png", '[data-ind-host="set"]')
    await p.locator('[data-ind-host="set"] .ind-card[data-ind="d2c"]').click()
    await p.locator('[data-ind-host="set"] .ind-add').wait_for(timeout=20000)
    await p.wait_for_timeout(700)
    await shot(p, out / f"industries-pack-{name}.png", '[data-ind-host="set"] .ind-sheet')
    await shot(p, out / f"industries-people-{name}.png", '[data-ind-host="set"] .ind-deps-full')
    await p.locator('[data-ind-host="set"] .ind-add').click()
    await p.locator('[data-ind-host="set"] .ind-done').wait_for(timeout=30000)
    await p.wait_for_timeout(900)
    await shot(p, out / f"industries-added-{name}.png", '[data-ind-host="set"] .ind-done')


async def office(p, out, name):
    await p.evaluate("()=>{document.querySelectorAll('.win').forEach(w=>{try{closeWin(w.id)}catch(e){}});openApp('office')}")
    await p.wait_for_timeout(3500)
    await p.screenshot(path=str(out / f"industries-office-{name}.png"))
    await p.evaluate("()=>{officeCompany(true);COMPANY.newco=true;companyPaint()}")
    await p.locator('[data-ind-host="office"] .ind-card').first.wait_for(timeout=20000)
    await p.wait_for_timeout(600)
    await shot(p, out / f"industries-office-panel-{name}.png", '[data-ind-host="office"]')


async def setup(p, base, out, name):
    post(base, "/api/onboarding/shape", {"shape": "company", "use": "founder"})
    # the Setup app, the same steps in a window (the overlay is the first-run takeover)
    await p.evaluate("()=>{try{obClose()}catch(e){};OB.open='company';openApp('setup')}")
    await p.locator('[data-ind-host="ob"] .ind-card').first.wait_for(timeout=20000)
    await p.wait_for_timeout(800)
    await p.screenshot(path=str(out / f"industries-setup-{name}.png"))


def terminal(home: Path, out: Path):
    """`bento company industries` and `industry healthcare`, run for real and drawn as a terminal."""
    env = {**env_for(home / "cli"), "AGENTOS_PORT": "8779", "COLUMNS": "110"}
    (home / "cli").mkdir(parents=True, exist_ok=True)
    text = ""
    for args in (["industries"], ["industry", "healthcare", "Maple Street Clinic", "--yes"]):
        r = subprocess.run([PY, "-m", "agentos", "company", *args], cwd=ROOT, env=env,
                           capture_output=True, text=True, timeout=120)
        text += "$ bento company " + " ".join(f'"{a}"' if " " in a else a for a in args) + "\n" + r.stdout + "\n"
    (out / "industries-terminal.txt").write_text(text)
    page = ("<html><body style='margin:0;background:#0d1117'><pre style=\"margin:0;padding:22px 26px;"
            "font:13px/1.5 'DejaVu Sans Mono',monospace;color:#e6edf3;white-space:pre-wrap;width:1040px\">"
            + html.escape(text) + "</pre></body></html>")
    (out / "industries-terminal.html").write_text(page)
    return out / "industries-terminal.html"


async def main(out: Path):
    out.mkdir(parents=True, exist_ok=True)
    tmp = Path(tempfile.mkdtemp(prefix="bento-industries-"))
    term = terminal(tmp, out)
    errs = []
    for name, kw in SIZES:
        procs, base = up(tmp / "home")
        try:
            async with async_playwright() as pw:
                b = await pw.chromium.launch()
                c = await b.new_context(**kw)
                p = await c.new_page()
                p.on("pageerror", lambda e: errs.append(f"{name}: {e}"))
                await boot(p, base)
                await setup(p, base, out, name)       # first: once a company is made, the step reads done
                await p.evaluate("()=>{try{obClose()}catch(e){};document.querySelectorAll('.win').forEach(w=>{try{closeWin(w.id)}catch(e){}})}")
                await p.wait_for_timeout(800)
                await settings(p, base, out, name)
                await office(p, out, name)
                if name == "desk":
                    t = await b.new_page(viewport={"width": 1092, "height": 800}, device_scale_factor=2)
                    await t.goto(term.as_uri())
                    await t.screenshot(path=str(out / "industries-terminal.png"), full_page=True)
                await b.close()
        finally:
            down(procs)
    print("page errors:", errs or "none")
    print("wrote", sorted(x.name for x in out.glob("industries-*.png")))


if __name__ == "__main__":
    asyncio.run(main(Path(sys.argv[1] if len(sys.argv) > 1 else "industries-shots")))
