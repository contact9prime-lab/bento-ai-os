"""Bento on Railway, walked through on real servers, with the pictures the docs use.

    .venv/bin/python packaging/dev/railway/run.py OUT

Three processes: a real `bento serve` on a throwaway home (this machine), the stand-in Railway
(fake_railway.py), and, when the stand-in "starts the machine", a SECOND real Bento on its own
home that does what the container's entrypoint does with the settings it was handed (remote
access on with the password, wait for the pairing code, serve). So the sign-in, the deploy
calls, the handed-over code and the standby pairing all really happen; only Railway itself is
a stand-in.

It drives the Settings card in Chromium at 1440x900 and on a 390px phone, takes a picture of
each state, runs `bento cloud railway` for the terminal's face, and prints FINDINGS: what did
not hold. An empty list is the pass.
"""
import asyncio
import html
import importlib.util
import json
import os
import subprocess
import sys
import tempfile
import time
import urllib.request
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(HERE.parent / "industries"))
import shots as S  # noqa: E402
from playwright.async_api import async_playwright  # noqa: E402

PY = S.PY
PORT, CLOUD = 8781, 8783
PW = "amber-fjord-quartz-willow-31"
FINDINGS = []


def fake_railway(**kw):
    spec = importlib.util.spec_from_file_location("fake_railway", HERE / "fake_railway.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod.FakeRailway(0, **kw).start()


def call(base, path, body=None, method=None):
    req = urllib.request.Request(base + path, data=json.dumps(body).encode() if body is not None else None,
                                 method=method or ("POST" if body is not None else "GET"),
                                 headers={"Content-Type": "application/json", "Origin": base})
    return json.loads(urllib.request.urlopen(req, timeout=60).read())


def start_here(home: Path, fake_base: str):
    (home / "work").mkdir(parents=True)
    (home / "config.json").write_text(json.dumps({
        "agent_name": "Bento", "setup_complete": True, "permissions_migrated": True, "port": PORT,
        "workspace": str(home / "work")}))
    env = {**S.env_for(home), "AGENTOS_RAILWAY_BASE": fake_base,
           "AGENTOS_RAILWAY_URL": f"http://127.0.0.1:{CLOUD}", "AGENTOS_PORT": str(PORT)}
    (home / "logs").mkdir()
    p = subprocess.Popen([PY, "-m", "agentos", "serve", "--port", str(PORT), "--no-browser", "--if-running", "fail"],
                         env=env, cwd=ROOT, stdout=open(home / "logs/server.log", "w"), stderr=subprocess.STDOUT)
    S.wait_up(f"http://127.0.0.1:{PORT}/api/platform")
    return p, env


def cloud_machine(home: Path, procs: list):
    """What Railway does with the service, and the entrypoint with its settings."""
    def start(variables):
        home.mkdir(parents=True, exist_ok=True)
        (home / "config.json").write_text(json.dumps({"agent_name": "Bento", "setup_complete": True,
                                                      "permissions_migrated": True, "port": CLOUD}))
        env = {**S.env_for(home), **{k: str(v) for k, v in variables.items()}, "AGENTOS_PORT": str(CLOUD)}
        run = lambda *a: subprocess.run([PY, "-m", "agentos", *a], env=env, cwd=ROOT, capture_output=True,  # noqa: E731
                                        text=True, timeout=180)
        r = run("remote", "--on", "--passphrase", variables["AGENTOS_PASSPHRASE"])
        if r.returncode:
            FINDINGS.append(f"the cloud machine could not lock its door: {r.stderr[-200:]}")
        if variables.get("BENTO_STANDBY_CODE"):
            r = run("standby", "wait", "--given")
            if variables["BENTO_STANDBY_CODE"] in (r.stdout + r.stderr):
                FINDINGS.append("the entrypoint's step printed the pairing code")
        (home / "logs").mkdir(exist_ok=True)
        procs.append(subprocess.Popen([PY, "-m", "agentos", "serve", "--host", "127.0.0.1", "--port", str(CLOUD),
                                       "--no-browser", "--if-running", "fail"], env=env, cwd=ROOT,
                                      stdout=open(home / "logs/server.log", "w"), stderr=subprocess.STDOUT))
    return start


async def card(p):
    await p.evaluate("()=>placeSettings('system','Backup & cloud')()")
    await p.locator("#cd-rw").wait_for(timeout=20000)
    await p.wait_for_timeout(600)


async def shot(p, path):
    await p.evaluate("()=>document.querySelectorAll('#toasts .toast').forEach(t=>t.remove())")
    await p.locator("#cd-rw").evaluate("""e=>{const g=e.closest('.pgroup')||e;g.scrollIntoView({block:'start'});
        for(let a=g.parentElement;a;a=a.parentElement){if(a.scrollHeight>a.clientHeight+4&&
          getComputedStyle(a).overflowY!=='visible'){a.scrollTop-=96;break}}}""")
    await p.wait_for_timeout(350)
    await p.screenshot(path=str(path))


async def measure(p, label):
    """On the phone: every control of the Railway box is at least Settings' own tap size, and a tap at its centre hits it."""
    bad = await p.evaluate("""()=>{const out=[];const box=document.getElementById('cd-rw');
      // Settings' own floor on this screen (--tap), the size every other control in the pane has
      const tap=parseFloat(getComputedStyle(document.body).getPropertyValue('--tap'))||40;
      for(const el of box.querySelectorAll('button,input:not([type=checkbox]),label,summary')){
        if(!el.checkVisibility())continue;const b=el.getBoundingClientRect();
        if(b.bottom<0||b.top>innerHeight)continue;
        // what has scrolled under the phone's tabs is not on offer until it is scrolled up
        const tabs=document.getElementById('ptabs');
        if(tabs&&tabs.checkVisibility()&&b.bottom>tabs.getBoundingClientRect().top)continue;
        const hit=document.elementFromPoint(b.left+b.width/2,b.top+b.height/2);
        const ok=hit&&(el===hit||el.contains(hit));
        if(b.height<tap-.5||b.width<tap-.5||!ok||b.right>innerWidth+.5)
          out.push((el.textContent||el.id||el.tagName).trim().slice(0,28)+' '+Math.round(b.width)+'x'+Math.round(b.height)+(ok?'':' covered'))}
      if(document.documentElement.scrollWidth>innerWidth)out.push('the page is wider than the screen');
      return out}""")
    FINDINGS.extend(f"{label}: {b}" for b in bad)


async def main(out: Path):
    out.mkdir(parents=True, exist_ok=True)
    tmp = Path(tempfile.mkdtemp(prefix="bento-railway-"))
    procs = []
    fake = fake_railway(on_start=cloud_machine(tmp / "cloud", procs), build_polls=3)
    base = f"http://127.0.0.1:{PORT}"
    here, env = start_here(tmp / "home", fake.base)
    procs.append(here)
    try:
        async with async_playwright() as pw:
            b = await pw.chromium.launch()
            desk = await (await b.new_context(viewport={"width": 1440, "height": 900}, device_scale_factor=2)).new_page()
            phone = await (await b.new_context(viewport={"width": 390, "height": 844}, device_scale_factor=2,
                                               is_mobile=True, has_touch=True)).new_page()
            errs = []
            for name, p in (("desk", desk), ("phone", phone)):
                p.on("pageerror", lambda e, n=name: errs.append(f"{n}: {e}"))
                await S.boot(p, base)
                if name == "phone":       # the desktop layout's Settings, as a phone shows it
                    await p.evaluate("()=>{try{openApp('settings')}catch(e){}}")
                    await p.wait_for_timeout(600)
                await card(p)
                await shot(p, out / f"railway-1-sign-in-{name}.png")
            await measure(phone, "phone, not signed in")
            # the other ways, folded under Railway: Render's button and its bucket, Fly.io, your own server
            await desk.evaluate("()=>{const d=[...document.querySelectorAll('#cd-box>details.cd-more')].pop();d.open=true;d.scrollIntoView({block:'start'});"
                                "for(let a=d.parentElement;a;a=a.parentElement){if(a.scrollHeight>a.clientHeight+4&&getComputedStyle(a).overflowY!=='visible'){a.scrollTop-=96;break}}}")
            await desk.wait_for_timeout(400)
            await desk.screenshot(path=str(out / "railway-other-ways-desk.png"))
            await desk.evaluate("()=>{[...document.querySelectorAll('#cd-box>details.cd-more')].pop().open=false}")

            # sign in: Railway's page sends the browser back to this machine
            url = call(base, "/api/cloud/railway/start", {})["url"]
            tab = await desk.context.new_page()
            await tab.goto(url)
            await tab.wait_for_timeout(600)
            if "Signed in to Railway" not in await tab.content():
                FINDINGS.append("the browser did not come back signed in")
            await tab.screenshot(path=str(out / "railway-2-came-back.png"))
            await tab.close()
            for name, p in (("desk", desk), ("phone", phone)):
                await p.wait_for_timeout(900)
                if not await p.locator("#cd-rw-pw").count():
                    FINDINGS.append(f"{name}: the card did not move on by itself after the sign-in")
                    await card(p)
                await p.fill("#cd-rw-pw", PW)
                await shot(p, out / f"railway-3-ready-{name}.png")
            await measure(phone, "phone, ready")

            # deploy, from the desk; the phone is a second screen and hears the same steps
            await desk.locator("#cd-rw .cd-go").click()
            await desk.locator("#cd-rw-words").wait_for(timeout=15000)
            await desk.wait_for_timeout(900)
            words = await desk.locator("#cd-rw-words").text_content()
            for name, p in (("desk", desk), ("phone", phone)):
                await shot(p, out / f"railway-4-working-{name}.png")
            if not await phone.locator("#cd-rw-words").count():
                FINDINGS.append("a second screen did not show the deploy as working")
            t0 = time.time()
            while time.time() - t0 < 240:
                s = call(base, "/api/cloud/railway")
                if not s["busy"]:
                    break
                await asyncio.sleep(1)
            dep = s["deploy"]
            if dep.get("stage") != "up":
                FINDINGS.append(f"the deploy did not come up: {dep.get('error') or dep}")
            if not dep.get("paired"):
                FINDINGS.append(f"it was not paired: {dep.get('pair_note')}")
            print(f"deploy took {time.time() - t0:.1f}s; first words on screen: {words!r}; ended: {dep.get('words')}")
            for name, p in (("desk", desk), ("phone", phone)):
                await p.wait_for_timeout(1500)
                await shot(p, out / f"railway-5-up-{name}.png")
            await measure(phone, "phone, up")

            # what really happened, on both machines
            sb_here = call(base, "/api/standby")
            cloud_state = json.loads((tmp / "cloud/.standby/state.json").read_text())
            if sb_here.get("role") != "primary" or cloud_state.get("role") != "standby":
                FINDINGS.append(f"roles: here {sb_here.get('role')}, cloud {cloud_state.get('role')}")
            t0 = time.time()
            while time.time() - t0 < 90 and not (tmp / "cloud/.standby/latest.bento").exists():
                await asyncio.sleep(1)
            if not (tmp / "cloud/.standby/latest.bento").exists():
                FINDINGS.append("the standby never received a copy of this machine")
            svc = next(iter(next(iter(fake.projects.values()))["services"].values()))
            if "BENTO_STANDBY_CODE" in svc["variables"]:
                FINDINGS.append("the pairing code was left on the cloud machine's settings")
            state_text = "".join(f.read_text() for f in (tmp / "home/.cloud").glob("*"))
            if PW in state_text or PW in (tmp / "home/logs/server.log").read_text():
                FINDINGS.append("the password was written on this machine")
            ledger = [r["action"] for r in call(base, "/api/audit?limit=60").get("entries", [])]
            for want in ("cloud.signin", "cloud.deploy", "cloud.deployed"):
                if want not in ledger:
                    FINDINGS.append(f"no {want} row in the ledger")
            await desk.evaluate("()=>{const e=document.getElementById('sb-box');if(e){setSubReveal(e);e.scrollIntoView({block:'center'})}}")
            await desk.wait_for_timeout(1200)
            await desk.screenshot(path=str(out / "railway-6-standby-desk.png"))
            FINDINGS.extend(errs)
            await b.close()

        # the terminal's face, with the server up
        text = ""
        for args in (["cloud", "railway"], ["standby"]):
            r = subprocess.run([PY, "-m", "agentos", *args], cwd=ROOT, env={**env, "COLUMNS": "100"},
                               capture_output=True, text=True, timeout=120)
            text += "$ bento " + " ".join(args) + "\n" + r.stdout + r.stderr + "\n"
        (out / "railway-terminal.txt").write_text(text)
        (out / "railway-terminal.html").write_text(
            "<html><body style='margin:0;background:#0d1117'><pre style=\"margin:0;padding:22px 26px;"
            "font:13px/1.5 'DejaVu Sans Mono',monospace;color:#e6edf3;white-space:pre-wrap;width:960px\">"
            + html.escape(text) + "</pre></body></html>")
        async with async_playwright() as pw:
            b = await pw.chromium.launch()
            p = await (await b.new_context(viewport={"width": 1012, "height": 600}, device_scale_factor=2)).new_page()
            await p.goto((out / "railway-terminal.html").as_uri())
            await p.screenshot(path=str(out / "railway-terminal.png"), full_page=True)
            await b.close()
        if "Up at" not in text:
            FINDINGS.append("`bento cloud railway` did not say it is up")
    finally:
        for p in procs:
            p.terminate()
        for p in procs:
            try:
                p.wait(10)
            except subprocess.TimeoutExpired:
                p.kill()
        fake.stop()
    print("FINDINGS:", json.dumps(FINDINGS, indent=1))
    print("home:", tmp)


if __name__ == "__main__":
    os.environ["NO_PROXY"] = "127.0.0.1,localhost"
    asyncio.run(main(Path(sys.argv[1] if len(sys.argv) > 1 else "railway-shots")))
