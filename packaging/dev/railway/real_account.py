"""What the first run on a real Railway account showed, replayed on real servers.

    .venv/bin/python packaging/dev/railway/real_account.py OUT

The stand-in is set up the way that account was: no GitHub link (so a repository build is
refused, "User does not have access to the repo") and a token capped at member (so a delete
is "Not Authorized"). A real `bento serve` on a throwaway home drives it, and a second real
Bento is "the cloud machine" once the build is allowed (run.py's machinery). It photographs
each state at 1440x900 and on a 390px phone and prints FINDINGS; an empty list is the pass.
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

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import run as R  # noqa: E402
from playwright.async_api import async_playwright  # noqa: E402

FINDINGS = R.FINDINGS


async def wait_stage(base, want, secs=240):
    t0 = time.time()
    while time.time() - t0 < secs:
        s = R.call(base, "/api/cloud/railway")
        if not s["busy"] and (s["deploy"] or {}).get("stage") in want:
            return s
        await asyncio.sleep(0.7)
    return R.call(base, "/api/cloud/railway")


async def toast_text(p):
    return await p.evaluate("()=>[...document.querySelectorAll('#toasts .toast')].map(t=>t.textContent).join(' | ')")


def bento(env, args, stdin=""):
    r = subprocess.run([R.PY, "-m", "agentos", *args], cwd=R.ROOT, env={**env, "COLUMNS": "100"},
                       input=stdin, capture_output=True, text=True, timeout=120)
    shown = r.stdout.replace(": ", ": \u23ce\n", 1) if stdin and "Enter to only sign out" in r.stdout else r.stdout
    return "$ bento " + " ".join(args) + "\n" + shown + r.stderr + "\n"


async def main(out: Path):
    out.mkdir(parents=True, exist_ok=True)
    tmp = Path(tempfile.mkdtemp(prefix="bento-railway-real-"))
    procs = []
    fake = R.fake_railway(on_start=R.cloud_machine(tmp / "cloud", procs), build_polls=3,
                          repo_access=False, role="member")
    base = f"http://127.0.0.1:{R.PORT}"
    here, env = R.start_here(tmp / "home", fake.base)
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
                await R.card(p)

            # a browser on another device over plain http: the paste box is there before signing in.
            # Drawn by the card's own code with `here` false: this harness's browser is on the machine.
            await phone.evaluate("()=>{const b=document.getElementById('cd-rw');b.innerHTML=cloudRailwayHTML({...CLOUDDEP.rw,here:false})}")
            await R.shot(phone, out / "real-0-another-device-phone.png")
            if not await phone.locator("#cd-rw-paste").count():
                FINDINGS.append("a browser on another device saw no paste box before signing in")
            await R.measure(phone, "phone, another device")
            await R.card(phone)

            # sign in: Railway sends the browser back, the page says what is next and links back
            url = R.call(base, "/api/cloud/railway/start", {})["url"]
            tab = await desk.context.new_page()
            await tab.goto(url)
            await tab.wait_for_timeout(600)
            text = await tab.content()
            if "Set it up on Railway" not in text or "Back to Bento" not in text:
                FINDINGS.append("the page Railway returns to does not say what is next")
            await tab.screenshot(path=str(out / "real-1-came-back.png"))
            await tab.click("text=Back to Bento")
            seen = ""
            for _ in range(40):                    # a toast lasts a few seconds: watch for it
                seen += await toast_text(tab)
                if "Signed in to Railway" in seen:
                    break
                await tab.wait_for_timeout(150)
            try:
                await tab.locator("#cd-rw-pw").wait_for(timeout=12000)
            except Exception:
                FINDINGS.append("back in Bento, the card was not opened at the next step")
            await tab.wait_for_timeout(600)
            if "Signed in to Railway" not in seen:
                FINDINGS.append("back in Bento, no toast said the sign-in worked")
            await tab.screenshot(path=str(out / "real-2-back-in-bento-desk.png"))
            await tab.close()

            # deploy: refused at the build, as on the real account, and said with the fix
            await R.card(desk)
            await desk.fill("#cd-rw-pw", R.PW)
            await desk.locator("#cd-rw .cd-go").click()
            s = await wait_stage(base, ("failed", "up"))
            dep = s["deploy"]
            if dep.get("stage") != "failed" or "connect GitHub" not in (dep.get("error") or ""):
                FINDINGS.append(f"no GitHub link: expected the fix in words, got {dep.get('error') or dep.get('stage')}")
            if not s.get("retry"):
                FINDINGS.append("a refused build offered no Try again")
            for name, p in (("desk", desk), ("phone", phone)):
                await p.wait_for_timeout(1200)
                await R.card(p)
                await R.shot(p, out / f"real-3-no-github-{name}.png")
            await R.measure(phone, "phone, no GitHub")
            term = bento(env, ["cloud", "railway"])

            # Remove with a member's sign-in: said how, and nothing is pretended
            await desk.locator("#cd-rw button", has_text="Remove what it made").click()
            await desk.locator(".dlg-in").fill("remove")
            await desk.locator(".dlg-ok").click()
            await desk.wait_for_timeout(1200)
            said = await toast_text(desk)
            if "Delete project" not in said:
                FINDINGS.append(f"Remove refused said: {said[:160]}")
            await desk.screenshot(path=str(out / "real-4-remove-refused-desk.png"))

            # GitHub linked now: Try again uses the same project and comes up paired
            fake.repo_access = True
            await R.card(desk)
            await desk.locator("#cd-rw button", has_text="Try again").click()
            s = await wait_stage(base, ("up", "failed"))
            if s["deploy"].get("stage") != "up":
                FINDINGS.append(f"Try again did not come up: {s['deploy'].get('error')}")
            if sum(1 for e in fake.log if e[0] == "GQL" and e[1] == "projectCreate") != 1:
                FINDINGS.append("Try again made a second project")
            if not s["deploy"].get("paired"):
                FINDINGS.append(f"after Try again it was not paired: {s['deploy'].get('pair_note')}")
            for name, p in (("desk", desk), ("phone", phone)):
                await p.wait_for_timeout(1500)
                await R.card(p)
                await R.shot(p, out / f"real-5-up-after-try-again-{name}.png")

            # sign out with a Bento running there: asked
            await desk.locator("#cd-rw a", has_text="Sign out").click()
            await desk.wait_for_timeout(500)
            if not await desk.locator(".dlg-alt").count():
                FINDINGS.append("signing out with a Bento running there asked nothing")
            await desk.screenshot(path=str(out / "real-6-sign-out-asks-desk.png"))
            await desk.locator(".dlg-cancel").click()
            # the terminal asks the same; Enter is "sign out only"
            term += bento(env, ["cloud", "railway", "logout"], stdin="\n")
            if "keeps running after you sign out" not in term:
                FINDINGS.append("`bento cloud railway logout` asked nothing with a Bento running there")
            await desk.reload()
            await desk.wait_for_timeout(1500)
            await R.card(desk)
            if not await desk.locator("#cd-rw button", has_text="Continue with Railway").count():
                FINDINGS.append("signed out with a Bento there: the card offered no sign-in")
            await R.shot(desk, out / "real-7-signed-out-desk.png")
            await R.card(phone)
            await R.shot(phone, out / "real-7-signed-out-phone.png")
            await R.measure(phone, "phone, signed out")
            FINDINGS.extend(errs)
            (out / "real-terminal.txt").write_text(term)
            (out / "real-terminal.html").write_text(
                "<html><body style='margin:0;background:#0d1117'><pre style=\"margin:0;padding:22px 26px;"
                "font:13px/1.5 'DejaVu Sans Mono',monospace;color:#e6edf3;white-space:pre-wrap;width:960px\">"
                + html.escape(term) + "</pre></body></html>")
            t = await (await b.new_context(viewport={"width": 1012, "height": 400}, device_scale_factor=2)).new_page()
            await t.goto((out / "real-terminal.html").as_uri())
            await t.screenshot(path=str(out / "real-terminal.png"), full_page=True)
            if "connect GitHub" not in term:
                FINDINGS.append("`bento cloud railway` did not say why it stopped")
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
    asyncio.run(main(Path(sys.argv[1] if len(sys.argv) > 1 else "railway-real-shots")))
