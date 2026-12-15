"""Bento's Railway template, deployed by a real Bento against the stand-in.

    .venv/bin/python packaging/dev/railway/template_run.py OUT

The stand-in has Bento's template published under a code. A real `bento serve` on a throwaway
home signs in, shows the plan on its card, deploys, and a second real Bento started with the
values the template was filled with comes up and pairs (run.py's machinery). It checks the
deploy went through the template in one call and made nothing one part at a time, photographs
the card at 1440x900 and on a 390px phone before and after, renders the terminal face, and
prints FINDINGS; an empty list is the pass.
"""
import asyncio
import html
import json
import os
import subprocess
import sys
import tempfile
import time
from pathlib import Path

import httpx

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parent.parent.parent))
import run as R  # noqa: E402
from agentos import railway as rw  # noqa: E402
from playwright.async_api import async_playwright  # noqa: E402

FINDINGS = R.FINDINGS
IMAGE = "ghcr.io/example/bento:latest"
CODE = "bento1"


def start_here(home: Path, fake_base: str):
    (home / "work").mkdir(parents=True)
    (home / "config.json").write_text(json.dumps({
        "agent_name": "Bento", "setup_complete": True, "permissions_migrated": True, "port": R.PORT,
        "workspace": str(home / "work")}))
    env = {**R.S.env_for(home), "AGENTOS_RAILWAY_BASE": fake_base,
           "AGENTOS_RAILWAY_URL": f"http://127.0.0.1:{R.CLOUD}", "AGENTOS_PORT": str(R.PORT),
           "BENTO_CLOUD_IMAGE": IMAGE, rw.TEMPLATE_ENV: CODE}
    (home / "logs").mkdir()
    p = subprocess.Popen([R.PY, "-m", "agentos", "serve", "--port", str(R.PORT), "--no-browser",
                          "--if-running", "fail"], env=env, cwd=R.ROOT,
                         stdout=open(home / "logs/server.log", "w"), stderr=subprocess.STDOUT)
    R.S.wait_up(f"http://127.0.0.1:{R.PORT}/api/platform")
    return p, env


def bento(env, args):
    r = subprocess.run([R.PY, "-m", "agentos", *args], cwd=R.ROOT, env={**env, "COLUMNS": "100"},
                       capture_output=True, text=True, timeout=120)
    return "$ bento " + " ".join(args) + "\n" + r.stdout + r.stderr + "\n"


async def main(out: Path):
    out.mkdir(parents=True, exist_ok=True)
    tmp = Path(tempfile.mkdtemp(prefix="bento-railway-template-"))
    procs = []
    fake = R.fake_railway(on_start=R.cloud_machine(tmp / "cloud", procs), build_polls=3,
                          templates={CODE: ("tpl_bento", rw.template_config(IMAGE))})
    base = f"http://127.0.0.1:{R.PORT}"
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
                await R.S.boot(p, base)
                if name == "phone":
                    await p.evaluate("()=>{try{openApp('settings')}catch(e){}}")
                    await p.wait_for_timeout(600)

            # sign in the way a browser does: Railway sends it back to this Bento
            url = R.call(base, "/api/cloud/railway/start", {})["url"]
            r = httpx.get(url, follow_redirects=True, timeout=30)
            if r.status_code != 200:
                FINDINGS.append(f"signing in ended on {r.status_code}")

            plan = R.call(base, "/api/cloud/railway")
            steps = " ".join(((plan.get("plan") or {}).get("steps")) or [])
            if "in one go" not in steps:
                FINDINGS.append(f"the plan does not say the template is used: {steps[:200]}")
            for name, p in (("desk", desk), ("phone", phone)):
                await p.reload()
                await p.wait_for_timeout(1200)
                if name == "phone":
                    await p.evaluate("()=>{try{openApp('settings')}catch(e){}}")
                    await p.wait_for_timeout(600)
                await R.card(p)
                await p.evaluate("()=>document.querySelectorAll('#cd-rw details').forEach(d=>d.open=true)")
                await R.shot(p, out / f"template-1-plan-{name}.png")
            await R.measure(phone, "phone, the plan")

            t0 = time.time()
            await desk.fill("#cd-rw-pw", R.PW)
            await desk.locator("#cd-rw .cd-go").click()
            s = {}
            while time.time() - t0 < 240:
                s = R.call(base, "/api/cloud/railway")
                if not s["busy"] and (s["deploy"] or {}).get("stage") in ("up", "failed"):
                    break
                await asyncio.sleep(0.7)
            took = round(time.time() - t0, 1)
            dep = s.get("deploy") or {}
            ops = [e[1] for e in fake.log if e[0] == "GQL"]
            if dep.get("stage") != "up" or not dep.get("paired"):
                FINDINGS.append(f"the deploy ended {dep.get('stage')}: {dep.get('error') or dep.get('words')}")
            if dep.get("by_template") != CODE or "templateDeployV2" not in ops:
                FINDINGS.append("the deploy did not go through the template")
            for one in ("serviceCreate", "volumeCreate", "serviceDomainCreate", "serviceConnect"):
                if one in ops:
                    FINDINGS.append(f"made {one} one part at a time beside the template")
            print(f"deploy through the template: {took} s against the stand-in; calls: {ops}")
            for name, p in (("desk", desk), ("phone", phone)):
                await p.wait_for_timeout(1500)
                await R.card(p)
                await R.shot(p, out / f"template-2-up-{name}.png")
            await R.measure(phone, "phone, up")

            term = bento(env, ["cloud", "railway"]) + bento({**env, rw.TEMPLATE_ENV: ""}, ["cloud", "railway", "template"])
            term += bento(env, ["cloud", "railway", "template"]).split("\n\n  1.")[0] + "\n"
            if "railway.com/new/template/" + CODE not in term or "New Template" not in term:
                FINDINGS.append("`bento cloud railway template` did not give the steps and the button")
            FINDINGS.extend(errs)
            (out / "template-terminal.txt").write_text(term)
            (out / "template-terminal.html").write_text(
                "<html><body style='margin:0;background:#0d1117'><pre style=\"margin:0;padding:22px 26px;"
                "font:13px/1.5 'DejaVu Sans Mono',monospace;color:#e6edf3;white-space:pre-wrap;width:960px\">"
                + html.escape(term) + "</pre></body></html>")
            t = await (await b.new_context(viewport={"width": 1012, "height": 400}, device_scale_factor=2)).new_page()
            await t.goto((out / "template-terminal.html").as_uri())
            await t.screenshot(path=str(out / "template-terminal.png"), full_page=True)
            await b.close()
    finally:
        for p in procs:
            p.terminate()
        for p in procs:
            try:
                p.wait(10)
            except Exception:
                p.kill()
        fake.stop()
    print("FINDINGS:", json.dumps(FINDINGS, indent=1))
    print("home:", tmp)


if __name__ == "__main__":
    os.environ["NO_PROXY"] = "127.0.0.1,localhost"
    asyncio.run(main(Path(sys.argv[1] if len(sys.argv) > 1 else "railway-template-shots")))
