"""A recording as a mission, its password kept in the vault, and the vault managed, live.

    .venv/bin/python packaging/dev/recordings/mission.py OUT_DIR [TREE]

The same throwaway server, stand-in site and scripted model as run.py. A sign-in is recorded
by hand in the Web window (an email, a password and an access token in a plain text box),
its two secrets are kept in the vault from the recording's Steps, and then it is replayed:
by the person, with one secret revoked, and by a mission set up from its Schedule button.
Every place the run can read (the home's files, the server's log, the ledger, what the model
was sent) is searched for the two secrets afterwards."""
import asyncio
import importlib.util
import json
import os
import subprocess
import sys
import time
from pathlib import Path

HERE = Path(__file__).parent
_spec = importlib.util.spec_from_file_location("rcd_run", HERE / "run.py")
R = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(R)
OUT, BASE, SITE, PORT, TREE, PY = R.OUT, R.BASE, R.SITE, R.PORT, R.TREE, R.PY
call, check, wait, press, tidy, open_web, replay_end = R.call, R.check, R.wait, R.press, R.tidy, R.open_web, R.replay_end
PW, TOKEN = "wren-tulip-harbour-41", "tok-plover-cedar-88"
NAME = "Get my statement"
NUM: dict = {}


def took():
    return call("GET", "/took", base=SITE)


async def page_for(pw, phone=False):
    b = await pw.chromium.launch()
    kw = ({"viewport": {"width": 390, "height": 844}, "is_mobile": True, "has_touch": True} if phone
          else {"viewport": {"width": 1440, "height": 900}})
    ctx = await b.new_context(device_scale_factor=2, reduced_motion="reduce", **kw)
    p = await ctx.new_page()
    await p.goto(BASE + "/")
    await p.wait_for_function("typeof openApp === 'function' && typeof rcdEvent === 'function'", timeout=30000)
    await p.wait_for_timeout(2500)
    await p.evaluate(R.HOOK)
    await p.evaluate("()=>{try{obClose()}catch(e){};const w=document.getElementById('ob-wiz');if(w)w.remove()}")
    return b, ctx, p


async def steps_open(p):
    row = p.locator(".rcd-row", has_text=NAME)
    if await row.locator(".rcd-more").get_attribute("hidden") is not None:
        await row.locator(".rcd-steps").click()
    await p.wait_for_selector(".rcd-sec", timeout=10000)
    return row


async def secrets_card(p):
    await p.evaluate("()=>placeSettings('accounts','Your secrets')()")
    await p.wait_for_selector("#seal-card .seal-item", timeout=20000)
    await p.wait_for_timeout(600)
    await p.evaluate("()=>document.querySelector('#seal-card').scrollIntoView({block:'start'})")
    await p.wait_for_timeout(300)


async def by_hand(pw):
    b, ctx, p = await page_for(pw)
    print("\n1. Record a sign-in by hand: an email, a password, an access token", flush=True)
    await open_web(p, SITE + "/portal")
    await p.click(".bw-rec")
    await p.wait_for_selector(".bw-recbar:not([hidden])", timeout=10000)
    await press(p, 190, 138)
    await p.keyboard.type("ada@example.com", delay=15)
    await press(p, 190, 198)
    await p.keyboard.type(PW, delay=15)
    await press(p, 190, 258)
    await p.keyboard.type(TOKEN, delay=15)
    await press(p, 70, 320)                         # Log in
    await p.wait_for_timeout(1500)
    await press(p, 190, 135)                        # Download statement
    await p.wait_for_timeout(800)
    await p.click(".rcd-keep")
    await p.wait_for_selector(".rcd-items li", timeout=10000)
    items = await p.eval_on_selector_all(".rcd-items li", "els=>els.map(e=>e.querySelector('label').textContent.trim())")
    print("     steps:", items, flush=True)
    check(sum("You type into" in i for i in items) == 2, "the password and the token are both steps you type")
    await p.fill(".rcd-name", NAME)
    await p.click(".rcd-save")
    await p.wait_for_selector(".rcd-row", timeout=10000)
    check(took()[-1] == {"email": "ada@example.com", "pw": PW, "token": TOKEN}, "the site got all three when it was done by hand")
    rid = next(r["id"] for r in call("GET", "/api/recordings")["recordings"] if r["name"] == NAME)

    print("\n2. Keep both in the vault, from the recording's Steps", flush=True)
    row = await steps_open(p)
    said = await row.locator(".rcd-sec").all_inner_texts()
    check(len(said) == 2 and all("stops here for you to type it" in s for s in said), "each says a replay stops there for you")
    kinds = await row.locator(".rcd-secacts input").evaluate_all("els=>els.map(e=>e.type)")
    check(kinds == ["text", "text"], f"the boxes are text drawn as dots, never password fields ({kinds})")
    await row.locator(".rcd-secacts input").nth(0).fill(PW)
    await tidy(p)
    await p.screenshot(path=str(OUT / "recordings-vault-ask-desk.png"))
    await row.locator(".rcd-secacts .pact").nth(0).click()
    await p.wait_for_function("()=>[...document.querySelectorAll('.rcd-sec')].filter(e=>/Your vault keeps it/.test(e.textContent)).length===1", timeout=10000)
    row = await steps_open(p)
    await row.locator(".rcd-secacts input").nth(0).fill(TOKEN)
    await row.locator(".rcd-secacts input").nth(0).press("Enter")
    await p.wait_for_function("()=>[...document.querySelectorAll('.rcd-sec')].filter(e=>/Your vault keeps it/.test(e.textContent)).length===2", timeout=10000)
    await tidy(p)
    await p.screenshot(path=str(OUT / "recordings-vault-kept-desk.png"))
    steps = await p.locator(".rcd-row", has_text=NAME).locator(".rcd-more ol li").all_inner_texts()
    check(sum("your vault keeps" in s for s in steps) == 2, f"the steps say the vault types them ({steps[2]!r})")

    print("\n3. Replay it: nothing to type", flush=True)
    n0 = len(took())
    times = []
    for _ in range(3):
        r = call("POST", f"/api/recordings/{rid}/run", {"confirm": True, "wait": True}, t=120)
        times.append(r["result"]["ms"])
        if not r["ok"]:
            break
    NUM["replay_ms"] = times
    check(r["ok"] and len(took()) == n0 + 3 and took()[-1] == {"email": "ada@example.com", "pw": PW, "token": TOKEN},
          f"replayed three times with both typed from the vault: {times} ms ({r['words']})")
    await p.wait_for_timeout(600)
    await tidy(p)
    await p.screenshot(path=str(OUT / "recordings-vault-replayed-desk.png"))

    print("\n4. Your secrets: what the vault keeps, revoke and reinstate", flush=True)
    await secrets_card(p)
    rows = await p.locator("#seal-card .seal-item").all_inner_texts()
    print("     rows:", [" ".join(r.split()) for r in rows], flush=True)
    check(len(rows) == 2 and all(NAME in r for r in rows) and "Access token" in " ".join(rows), "both are listed by what they are for")
    check(PW not in " ".join(rows) and TOKEN not in " ".join(rows), "and neither value is on the page")
    await tidy(p)
    await p.screenshot(path=str(OUT / "vault-list-desk.png"))
    await p.locator("#seal-card .seal-item", has_text="Password").locator(".seal-sw").click()
    await p.wait_for_selector(".dlg", timeout=10000)
    await p.screenshot(path=str(OUT / "vault-revoke-ask-desk.png"))
    await p.click(".dlg-ok")
    await p.wait_for_selector("#seal-card .seal-item.off", timeout=10000)
    await p.wait_for_timeout(300)
    await tidy(p)
    await p.screenshot(path=str(OUT / "vault-revoked-desk.png"))
    off = await p.locator("#seal-card .seal-item.off").inner_text()
    check("Revoked" in off and "Reinstate" in off, f"the row says revoked and offers Reinstate ({' '.join(off.split())[:80]!r})")
    # a replay now stops at the password, as if it had never been kept
    await p.evaluate("()=>{window.__rcdEnd=null;openApp('browser')}")
    await p.wait_for_selector(".bw-view .sv-cv", timeout=20000)
    await p.wait_for_timeout(1200)
    n0 = len(took())
    call("POST", f"/api/recordings/{rid}/run", {"confirm": True})
    await p.wait_for_selector(".bw-ask:not([hidden])", timeout=30000)
    asks = await p.inner_text(".bw-ask")
    check("Password" in asks and len(took()) == n0, f"revoked: the replay stops and asks you ({' '.join(asks.split())[:80]!r})")
    await tidy(p)
    await p.screenshot(path=str(OUT / "vault-revoked-replay-desk.png"))
    call("POST", "/api/recordings/stop")
    await replay_end(p, 30000)
    await secrets_card(p)
    await p.locator("#seal-card .seal-item.off .seal-sw").click()
    await p.wait_for_function("()=>!document.querySelector('#seal-card .seal-item.off')", timeout=10000)
    r = call("POST", f"/api/recordings/{rid}/run", {"confirm": True, "wait": True}, t=120)
    check(r["ok"] and took()[-1]["pw"] == PW, f"reinstated: it types it again ({r['words']})")

    print("\n5. Schedule…: the recording as a mission", flush=True)
    await p.evaluate("()=>openApp('browser')")
    await p.wait_for_selector(".bw-recs", timeout=20000)
    await p.wait_for_timeout(600)
    if not await p.locator(".rcd-row").count():
        await p.click(".bw-recs")
    await p.wait_for_selector(".rcd-row", timeout=10000)
    await p.locator(".rcd-row", has_text=NAME).locator(".rcd-sched").click()
    await p.wait_for_selector("#jf-recording", timeout=20000)
    await p.wait_for_timeout(1800)                  # Missions paints twice as it opens; the form is kept through both
    await p.wait_for_selector("#jf-recording", timeout=5000)
    picked = await p.eval_on_selector("#jf-recording", "e=>e.options[e.selectedIndex].textContent")
    check(NAME in picked, f"Missions opens on the recipe with this recording chosen ({picked!r})")
    await p.fill("#jf-then", "Tell me which month the statement is for.")
    await p.dispatch_event("#jf-then", "change")
    await p.wait_for_function("()=>/Get my statement/.test((document.getElementById('jf-consent')||{}).textContent||'')", timeout=15000)
    consent = " ".join((await p.inner_text("#jf-consent")).split())
    print("     consent:", consent[:400], flush=True)
    check("127.0.0.1" in consent and "6 steps" in consent, "the consent names the recording, its steps and the site it works on")
    check("types 2 passwords or codes your vault keeps for it, with nobody there" in consent,
          "and says it types two things from your vault with nobody there")
    await p.evaluate("()=>document.getElementById('jf-consent').scrollIntoView({block:'center'})")
    await p.wait_for_timeout(400)
    await tidy(p)
    await p.screenshot(path=str(OUT / "recordings-mission-desk.png"))
    await p.click("#jf-save")
    flow = wait(lambda: next((j for j in call("GET", "/api/jobs").get("installed", []) if j.get("recipe") == "replay-recording"), None), 20)
    check(bool(flow), f"saved as a mission ({(flow or {}).get('name')})")
    await ctx.close()
    await b.close()
    return rid, (flow or {}).get("name")


def run_mission(name, t=120):
    """Start the mission now and wait for its run to end. Returns the run row."""
    r = call("POST", f"/api/flows/{name}/run", {"task": ""})
    rid = r.get("run_id")
    def done():
        row = next((x for x in call("GET", "/api/fabric/runs?limit=40").get("runs", []) if x.get("id") == rid), None)
        return row if row and row.get("status") not in ("running", "queued", None) else None
    return wait(done, t, .5) or {"status": "never ended", "id": rid}


def as_a_mission(rid, name, home):
    print("\n6. The mission runs it, with nobody typing", flush=True)
    n0 = len(took())
    t0 = time.time()
    row = run_mission(name)
    NUM["mission_s"] = round(time.time() - t0, 1)
    out = " ".join(str(row.get("output") or "").split())
    print("     run:", row.get("status"), "|", out[:260], flush=True)
    check(row.get("status") == "ok" and len(took()) == n0 + 1 and took()[-1]["pw"] == PW,
          f"the mission replayed it in {NUM['mission_s']} s and the site got the password from the vault")
    check("Replayed “Get my statement”" in out and "Statement" in out, "its answer says the replay ran and where it ended")
    rows = call("GET", "/api/audit?limit=200").get("entries") or []
    mine = [r for r in rows if r.get("action") == "recording.replay" and "runner" in str(r.get("principal_id") or r.get("principal") or "")]
    check(bool(mine), "the ledger has the replay under the mission's own agent")
    typed = [r for r in rows if r.get("action") in ("browser.act", "browser.commit") and "runner" in json.dumps(r)]
    check(len(typed) >= 5, f"and each of its steps as the gate decided it ({len(typed)} rows)")

    print("\n7. The recording is changed afterwards: the mission refuses it", flush=True)
    f = next((home / "recordings").glob(f"{rid}*.json"))
    rec = json.loads(f.read_text())
    keep = json.dumps(rec)
    rec["steps"][-1]["target"]["name"] = "Close my account"
    f.write_text(json.dumps(rec))
    n0 = len(took())
    row = run_mission(name)
    out = " ".join(str(row.get("output") or "").split())
    print("     run:", row.get("status"), "|", out[:240], flush=True)
    check(len(took()) == n0 and "changed after this mission was set up" in out,
          "nothing ran on the site, and the answer says to save the mission again")
    f.write_text(keep)

    print("\n8. Nowhere but the vault and the site", flush=True)
    blob = b""
    for path in home.rglob("*"):
        if path.is_file() and "browser" not in path.parts and path.stat().st_size < 30_000_000:
            try:
                blob += path.read_bytes()
            except OSError:
                pass
    check(PW.encode() not in blob and TOKEN.encode() not in blob,
          f"neither secret is in any file of the home outside the browser's own profile ({len(blob) // 1024} kB read)")
    sent = json.dumps(call("GET", "/seen", base=f"http://127.0.0.1:{R.BRAIN}"))
    check(PW not in sent and TOKEN not in sent, f"and the model was never sent either ({len(sent) // 1024} kB of requests read)")
    audit = json.dumps(call("GET", "/api/audit?limit=400"))
    logs = json.dumps(call("GET", "/api/logs?limit=400"))
    check(PW not in audit + logs and TOKEN not in audit + logs, "nor is it in the ledger or the diary")


async def phone(pw):
    print("\n9. On a 390px phone", flush=True)
    b, ctx, p = await page_for(pw, phone=True)
    await p.evaluate("()=>placeSettings('accounts','Your secrets')()")
    await p.wait_for_selector("#seal-card .seal-item", timeout=20000)
    await p.wait_for_timeout(800)
    await p.evaluate("()=>document.querySelector('#seal-card').scrollIntoView({block:'start'})")
    await p.wait_for_timeout(400)
    sizes = await p.eval_on_selector_all("#seal-card button", "els=>els.filter(e=>e.offsetParent).map(e=>{const r=e.getBoundingClientRect();return [e.textContent.trim().slice(0,12),Math.round(r.width),Math.round(r.height)]})")
    small = [s for s in sizes if s[2] < 44 and s[0] != "i"]
    check(not small, f"Revoke and Reinstate are a fingertip tall ({small or sizes})")
    check(await p.evaluate("()=>document.documentElement.scrollWidth<=window.innerWidth"), "nothing runs off the side")
    await tidy(p)
    await p.screenshot(path=str(OUT / "vault-list-phone.png"))
    await p.evaluate("()=>openApp('browser')")
    await p.wait_for_selector(".bw-recs", timeout=20000)
    await p.wait_for_timeout(1500)
    await p.tap(".bw-recs")
    await p.wait_for_selector(".rcd-row", timeout=10000)
    await p.locator(".rcd-row", has_text=NAME).locator(".rcd-steps").tap()
    await p.wait_for_selector(".rcd-sec", timeout=10000)
    await p.evaluate("()=>document.querySelector('.rcd-sec').scrollIntoView({block:'center'})")
    await p.wait_for_timeout(400)
    sizes = await p.eval_on_selector_all(".rcd-sec button, .rcd-acts button", "els=>els.filter(e=>e.offsetParent).map(e=>{const r=e.getBoundingClientRect();return [e.textContent.trim().slice(0,12),Math.round(r.width),Math.round(r.height)]})")
    small = [s for s in sizes if s[2] < 44]
    check(not small, f"the recording's own buttons too ({small or sizes})")
    await tidy(p)
    await p.screenshot(path=str(OUT / "recordings-vault-phone.png"))
    await ctx.close()
    await b.close()


def terminal(env, rid):
    print("\n10. From a terminal", flush=True)
    def run(*a):
        return subprocess.run([PY, "-m", "agentos", *a], env={**env, "AGENTOS_PORT": str(PORT)}, cwd=TREE,
                              capture_output=True, text=True, timeout=120)
    text = ""
    ls = run("vault", "list")
    text += "$ bento vault list\n" + ls.stdout
    check(NAME in ls.stdout and PW not in ls.stdout and TOKEN not in ls.stdout, "bento vault list names what each is for, and no value")
    name = f"rec.{rid}.2"
    off = run("vault", "revoke", name)
    text += f"\n$ bento vault revoke {name}\n" + off.stdout + off.stderr
    ls2 = run("vault", "list")
    text += "\n$ bento vault list\n" + ls2.stdout
    check("revoked" in off.stdout and "REVOKED" in ls2.stdout, f"revoke says what it did ({off.stdout.strip()[:70]!r})")
    on = run("vault", "reinstate", name)
    text += f"\n$ bento vault reinstate {name}\n" + on.stdout + on.stderr
    check("reinstated" in on.stdout, f"and reinstate puts it back ({on.stdout.strip()[:50]!r})")
    add = run("job", "add", "replay-recording", "--recording", NAME, "--then", "Tell me which month the statement is for.", "--at", "07:30")
    text += f"\n$ bento job add replay-recording --recording \"{NAME}\" --then \"Tell me which month the statement is for.\" --at 07:30\n" + add.stdout + add.stderr
    check(add.returncode == 0 and NAME in add.stdout, f"bento job add sets the same mission up ({' '.join(add.stdout.split())[:110]!r})")
    (OUT / "mission-terminal.txt").write_text(text)


async def main():
    from playwright.async_api import async_playwright
    home = OUT / "home"
    os.environ["RCD_HOME"] = str(home)
    procs, env = R.up(home, "full")
    try:
        async with async_playwright() as pw:
            rid, name = await by_hand(pw)
            if name:
                as_a_mission(rid, name, home)
            await phone(pw)
        terminal(env, rid)
    finally:
        R.down(procs)
    print("\nNUMBERS", json.dumps(NUM, indent=1))
    print("FINDINGS", R.FINDINGS)
    (OUT / "mission-result.json").write_text(json.dumps({"numbers": NUM, "findings": R.FINDINGS}, indent=1))


if __name__ == "__main__":
    asyncio.run(main())
