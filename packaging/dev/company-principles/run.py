"""A company's principles, the choice when nobody fits, and the mission form's new boxes, live.

    .venv/bin/python packaging/dev/company-principles/run.py OUT_DIR [TREE]

A real `bento serve` on a throwaway home with one company (Tunebox: Sales and Support) and a
kept recording ("Make a Suno song"), a scripted stand-in model (fake_brain.py) that calls the
real tools, and Chromium. The page is driven as a person drives it: Settings → Companies,
Chat and its approval card, Missions → Edit. Ends by printing FINDINGS (empty when it works).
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
HERE = Path(__file__).resolve().parent
TREE = Path(sys.argv[2]).resolve() if len(sys.argv) > 2 else ROOT
OUT = Path(sys.argv[1] if len(sys.argv) > 1 else "/tmp/company-principles")
OUT.mkdir(parents=True, exist_ok=True)
PY = sys.executable
PORT, BRAIN = 18893, 9431
BASE = f"http://127.0.0.1:{PORT}"
FINDINGS: list[str] = []
PRINCIPLES = "Original songs only, never copy a real artist\nSay where every number came from\nShort and warm, never pushy"

SEED = r'''
import sys
from agentos import company, config as cfgmod, fabric, recordings, tools
from agentos.memory import Store
cfg = cfgmod.load_config()
store = Store()
fabric.seed_builtins(cfg, store)
names = [t["name"] for t in tools.TOOL_SCHEMAS]
raw = company.from_words("a small music label", ["sales", "support"])
raw["company"].update(name="Tunebox", about="a small label for short songs")
plan, _ = company.normalize(raw, names)
company.apply(cfg, store, plan, {"mail": False, "calendar": False}, talk=False)
cfgmod.save_config(cfg)
rec, dropped, why = recordings.save(sys.argv[1], {"name": "Make a Suno song", "steps": [
    {"kind": "open", "url": "https://suno.com/create", "mine": True},
    {"kind": "type", "target": {"tag": "textarea", "name": "Lyrics"}, "value": "la la", "var": "lyrics"},
    {"kind": "click", "target": {"tag": "button", "name": "Create"}}]})
print([c["name"] for c in company.companies(cfg)], rec and rec["name"], why)
'''


def call(method, path, body=None, t=60):
    r = urllib.request.Request(BASE + path, method=method,
                               data=None if body is None else json.dumps(body).encode(),
                               headers={"Content-Type": "application/json", "Origin": BASE})
    return json.loads(urllib.request.urlopen(r, timeout=t).read())


def brain_log():
    return json.loads(urllib.request.urlopen(f"http://127.0.0.1:{BRAIN}/log", timeout=5).read())


def wait(fn, t=30.0, every=0.2):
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


def up(home):
    shutil.rmtree(home, ignore_errors=True)
    (home / "work").mkdir(parents=True)
    (home / "config.json").write_text(json.dumps({
        "agent_name": "Bento", "setup_complete": True, "permissions_migrated": True, "port": PORT,
        "autonomy": "balanced", "workspace": str(home / "work"),
        "memory": {"inject_facts": 0, "auto_learn": False}, "browser": {"auto": False},
        "default_model": "custom/fake-1",
        "providers": {"custom": {"enabled": True, "base_url": f"http://127.0.0.1:{BRAIN}/v1",
                                 "api_key": "", "models": ["fake-1"]}}}))
    env = {k: v for k, v in os.environ.items() if "PROXY" not in k.upper() and not k.startswith("AGENTOS_")}
    env.update(AGENTOS_HOME=str(home), AGENTOS_VAULT_KEYRING="0", NO_PROXY="127.0.0.1,localhost",
               PYTHONPATH=str(TREE), AGENTOS_NO_ACCOUNT_STEP="1")
    seeded = subprocess.run([PY, "-c", SEED, str(home)], env=env, cwd=TREE, capture_output=True, text=True, timeout=120)
    assert seeded.returncode == 0, seeded.stderr[-800:]
    print("  seeded:", seeded.stdout.strip(), flush=True)
    brain = subprocess.Popen([PY, str(HERE / "fake_brain.py"), str(BRAIN)], env=env,
                             stdout=open(home / "brain.log", "w"), stderr=subprocess.STDOUT)
    proc = subprocess.Popen([PY, "-m", "agentos", "serve", "--port", str(PORT), "--no-browser", "--if-running", "fail"],
                            env=env, cwd=TREE, stdout=open(home / "server.log", "w"), stderr=subprocess.STDOUT)
    assert wait(lambda: call("GET", "/api/platform", t=3), 60), "the server did not start"
    call("PUT", "/api/pricing", {"model": "custom/fake-1", "in": 0, "out": 0})
    return proc, brain, env


async def tidy(p):
    await p.evaluate("()=>document.querySelectorAll('#toasts .toast').forEach(t=>t.remove())")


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


async def settings_principles(p, phone=False, tag="desk"):
    await p.evaluate("()=>placeSettings('companies')()")
    await p.wait_for_selector("#co-s-principles", timeout=20000)
    await p.wait_for_timeout(1500)            # the pane paints twice as its lists arrive
    await p.evaluate("()=>{const e=document.getElementById('co-s-principles');if(!e)return;if(typeof setSubReveal==='function')setSubReveal(e);e.scrollIntoView({block:'center'})}")
    await p.wait_for_timeout(500)
    if not phone:
        await p.fill("#co-s-principles", PRINCIPLES)
        await p.evaluate("()=>document.getElementById('co-s-principles').dispatchEvent(new Event('change'))")
        got = wait(lambda: call("GET", "/api/companies/one")["principles"], 10)
        check(got == PRINCIPLES.split("\n"), f"Settings → Companies saved the three principles ({got})")
        await p.wait_for_timeout(600)
    await tidy(p)
    await p.screenshot(path=str(OUT / f"company-principles-{tag}.png"))


async def chat(p, text, card_tag=""):
    await p.evaluate("()=>openApp('chat')")
    await p.wait_for_timeout(600)
    await p.fill("#input", text)
    await p.keyboard.press("Enter")
    t0, seen = time.time(), None
    while time.time() - t0 < 30:
        await p.wait_for_timeout(400)
        if card_tag and seen is None:
            idx = await p.evaluate("""()=>{const all=[...document.querySelectorAll('.approval')];
              return all.findIndex(b=>{const a=b.querySelector('button.allow');return a&&!a.disabled&&approvalShown(b)})}""")
            if idx >= 0:
                box = p.locator(".approval").nth(idx)
                seen = await box.inner_text()
                await box.scroll_into_view_if_needed()
                await tidy(p)
                await p.screenshot(path=str(OUT / f"{card_tag}.png"))
                await box.locator("button.allow").click()
        if await p.evaluate("()=>RUNNING.size") == 0 and time.time() - t0 > 2:
            break
    await p.wait_for_timeout(800)
    return seen


async def mission_form(p, phone=False, tag="desk"):
    await p.evaluate("()=>openApp('missions')")
    await p.wait_for_timeout(800)
    await p.evaluate("()=>openFLW('', {name:'song-maker', mission:'Make one original song a day on Suno and tell me its link.', roster:[{subagent:'suno-producer'}]})")
    await p.wait_for_selector("#flw-sites", timeout=20000)
    if not phone:
        await p.fill("#flw-sites", "suno.com")
        await p.fill("#flw-recs", "Make a Suno song")
        await p.fill("#flw-own", "notify")
        await p.fill("#flw-runs", "2")
        await p.evaluate("()=>flwPreview&&flwPreview()")
    await p.wait_for_timeout(800)
    await p.evaluate("()=>{const e=document.getElementById('flw-sites');if(e)e.scrollIntoView({block:'center'})}")
    await p.wait_for_timeout(800)
    await tidy(p)
    await p.screenshot(path=str(OUT / f"mission-edit-boxes-{tag}.png"))
    if not phone:
        await p.evaluate("()=>flwSave()")
        flow = wait(lambda: next((f for f in call("GET", "/api/flows")["flows"] if f["name"] == "song-maker"), None), 15)
        perms = (flow or {}).get("permissions") or {}
        check(perms.get("sites") == [{"site": "suno.com", "act": True, "publish": "ask"}], f"the mission keeps its site ({perms.get('sites')})")
        recs = perms.get("recordings") or []
        check(len(recs) == 1 and recs[0].get("name") == "Make a Suno song" and recs[0].get("pin"),
              f"the mission names the recording, pinned to its steps ({[r.get('name') for r in recs]})")
        check(perms.get("own") == {"tools": ["notify"], "runs_per_day": 2}, f"its own tools and run limit ({perms.get('own')})")


async def main():
    from playwright.async_api import async_playwright
    home = Path(os.environ.get("TMPDIR", "/tmp")) / "bento-company-principles"
    proc, brain, env = up(home)
    try:
        async with async_playwright() as pw:
            b, ctx, p = await page_for(pw)
            print("\n1. Principles are written in Settings → Companies", flush=True)
            await settings_principles(p)

            print("\n2. The lead hears them with its soul, and nobody fitting is the person's choice", flush=True)
            await chat(p, "Make me an original song on Suno every day")
            log = brain_log()
            lead = [x for x in log if "suno" in x["user"].lower()]
            check(bool(lead) and lead[-1]["principles"], "the lead's prompt carried Tunebox's principles")
            check(bool(lead) and lead[-1]["choice_rule"], "and the rule to lay out the choices, never build on its own")
            check(bool(lead) and "add_to_company" in lead[-1]["tools"], "with add_to_company offered")
            feed = await p.inner_text("#feed")
            check("Which would you like?" in feed, "the answer laid out the choices")
            await tidy(p)
            await p.screenshot(path=str(OUT / "company-nobody-fits-desk.png"))

            print("\n3. The person picks one: the card asks, and a yes seats the new person", flush=True)
            card = await chat(p, "Add a Suno producer to Tunebox in a new Studio department", card_tag="company-add-person-card-desk")
            check(bool(card) and "suno-producer" in (card or "") and "joins Studio" in (card or ""),
                  f"the card names who and where ({(card or '')[:120]!r})")
            check(bool(card) and "Left out" in (card or "") and "run_command" in (card or ""),
                  "and names the tool a company person can't have")
            det = wait(lambda: next((d for d in call("GET", "/api/companies/one")["departments"] if d["name"] == "Studio"), None), 15)
            check(bool(det) and "suno-producer" in (det or {}).get("members", []), f"suno-producer sits in Studio ({det})")
            subs = {s["name"]: s for s in call("GET", "/api/subagents")["subagents"]}
            check("run_command" not in (subs.get("suno-producer") or {}).get("tools", []), "and holds no shell")
            await p.wait_for_timeout(800)
            await tidy(p)
            await p.screenshot(path=str(OUT / "company-person-added-desk.png"))

            print("\n4. The mission form: sites, recordings, its own tools and a run limit", flush=True)
            await p.evaluate("()=>{const ws=[];WM.wins.forEach(w=>ws.push(w));ws.forEach(w=>closeWin(w))}")
            await p.wait_for_timeout(500)
            await mission_form(p)
            await b.close()

            print("\n5. On a phone", flush=True)
            b, ctx, p = await page_for(pw, phone=True)
            await p.evaluate("()=>{try{phoneShell&&phoneShell(false)}catch(e){}}")
            await settings_principles(p, phone=True, tag="phone")
            await p.evaluate("()=>{const ws=[];WM.wins.forEach(w=>ws.push(w));ws.forEach(w=>closeWin(w))}")
            await mission_form(p, phone=True, tag="phone")
            await b.close()

        print("\n6. The terminal: bento company edit --principles", flush=True)
        out = subprocess.run([PY, "-m", "agentos", "company", "edit", "Tunebox", "--principles",
                              "Original songs only; Say where every number came from"],
                             env=env, cwd=TREE, capture_output=True, text=True, timeout=60)
        text = "$ bento company edit Tunebox --principles \"Original songs only; Say where every number came from\"\n" + out.stdout + out.stderr
        (OUT / "company-principles-terminal.txt").write_text(text)
        check(out.returncode == 0 and "its principles:" in out.stdout, f"the terminal saved them ({out.stdout.strip()[:140]!r})")
        rows = [r for r in call("GET", "/api/audit?limit=100").get("entries", []) if r.get("action") == "company.principles"]
        check(len(rows) >= 2, f"each change is a company.principles ledger row ({len(rows)})")
    finally:
        proc.terminate()
        brain.terminate()
    print("\nFINDINGS", json.dumps(FINDINGS, indent=1))


asyncio.run(main())
