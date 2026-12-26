"""A company's own scene and theme, and adding people to a company, live.

    .venv/bin/python packaging/dev/company-look/run.py OUT_DIR [TREE]

A real `bento serve` on a throwaway home with two companies (Forgeline with Sales and
Production, Brightdesk with Sales and Finance) and one agent in neither. The page is driven
as a person drives it: the desktop's own menu, Settings → Companies, the Companies app.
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
OUT = Path(sys.argv[1] if len(sys.argv) > 1 else "/tmp/company-look")
OUT.mkdir(parents=True, exist_ok=True)
PY = sys.executable
PORT = 18891
BASE = f"http://127.0.0.1:{PORT}"
FINDINGS: list[str] = []
NUM: dict = {}

SEED = r'''
import os, sys
from agentos import company, config as cfgmod, fabric, tools
from agentos.memory import Store
cfg = cfgmod.load_config()
store = Store()
fabric.seed_builtins(cfg, store)
names = [t["name"] for t in tools.TOOL_SCHEMAS]
def setup(ids, name, about):
    raw = company.from_words(about, ids)
    raw["company"].update(name=name, about=about)
    plan, _ = company.normalize(raw, names)
    company.apply(cfg, store, plan, {"mail": False, "calendar": False}, talk=False)
setup(["sales", "production"], "Forgeline", "makes metal parts")
company.create(cfg, store, "Brightdesk", "a help desk app", surface="gui")
setup(["sales", "finance"], "Brightdesk", "a help desk app")
for c in company.companies(cfg):                    # as companies were before each kept a look of its own
    company.set_desktop(cfg, c["id"], {"scene": "desktop", "theme": "desktop"})
store.save_subagent({"name": "nia", "soul": "You write clear reports.", "tools": ["recall", "save_report"]})
cfgmod.save_config(cfg)
print([c["name"] for c in company.companies(cfg)])
'''


def call(method, path, body=None, t=60):
    r = urllib.request.Request(BASE + path, method=method,
                               data=None if body is None else json.dumps(body).encode(),
                               headers={"Content-Type": "application/json", "Origin": BASE})
    return json.loads(urllib.request.urlopen(r, timeout=t).read())


def wait(fn, t=30.0, every=0.1):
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
        "agent_name": "Bento", "setup_complete": True, "permissions_migrated": True,
        "port": PORT,       # the terminal's verbs find the running server by the configured port
        "workspace": str(home / "work"), "memory": {"inject_facts": 0, "auto_learn": False},
        "browser": {"auto": False}, "engine": "aria", "default_model": "custom/fake-1", "pricing_skip": ["custom/fake-1"],      # named, never called
        "providers": {"custom": {"enabled": True, "base_url": "http://127.0.0.1:9/v1", "api_key": "", "models": ["fake-1"]}}}))
    env = {k: v for k, v in os.environ.items() if "PROXY" not in k.upper() and not k.startswith("AGENTOS_")}
    env.update(AGENTOS_HOME=str(home), AGENTOS_VAULT_KEYRING="0", AGENTOS_NO_ACCOUNT_STEP="1", NO_PROXY="127.0.0.1,localhost", PYTHONPATH=str(TREE))
    seeded = subprocess.run([PY, "-c", SEED], env=env, cwd=TREE, capture_output=True, text=True, timeout=120)
    assert seeded.returncode == 0, seeded.stderr[-800:]
    print("  seeded:", seeded.stdout.strip(), flush=True)
    proc = subprocess.Popen([PY, "-m", "agentos", "serve", "--port", str(PORT), "--no-browser", "--if-running", "fail"],
                            env=env, cwd=TREE, stdout=open(home / "server.log", "w"), stderr=subprocess.STDOUT)
    assert wait(lambda: call("GET", "/api/platform", t=3), 60), "the server did not start"
    return proc, env


def cos():
    return {c["name"]: c for c in call("GET", "/api/companies")["companies"]}


async def tidy(p):
    await p.evaluate("()=>document.querySelectorAll('#toasts .toast').forEach(t=>t.remove())")


async def page_for(pw, phone=False):
    b = await pw.chromium.launch()
    kw = ({"viewport": {"width": 390, "height": 844}, "is_mobile": True, "has_touch": True} if phone
          else {"viewport": {"width": 1440, "height": 900}})
    ctx = await b.new_context(device_scale_factor=2, reduced_motion="reduce", **kw)
    p = await ctx.new_page()
    await p.goto(BASE + "/")
    await p.wait_for_function("typeof openApp === 'function' && typeof companyLookSet === 'function'", timeout=30000)
    await p.wait_for_timeout(2500)
    await p.evaluate("()=>{try{obClose()}catch(e){};const w=document.getElementById('ob-wiz');if(w)w.remove()}")
    return b, ctx, p


async def scene(p):
    return await p.evaluate("()=>[immersiveSceneNow(),CURRENT_THEME]")


async def desk(pw):
    b, ctx, p = await page_for(pw)
    print("\n1. No company has a scene of its own yet", flush=True)
    s0 = await scene(p)
    check(s0 == ["island", "porcelain"] and not cos()["Brightdesk"]["scene"], f"the desktop shows its own scene and theme {s0}")

    print("\n2. On the desktop itself: pick a scene and keep it for the open company", flush=True)
    await p.click("#deskbtn")
    await p.wait_for_selector("#deskmenu .dkm-own", timeout=10000)
    await p.locator("#deskmenu .dkm-s", has_text="Mind").click()
    await p.wait_for_timeout(500)
    await p.locator("#deskmenu .dkm-own input").check()
    ok = wait(lambda: cos()["Brightdesk"]["scene"] == "mind", 8)
    check(bool(ok), "ticking Keep this scene for Brightdesk makes Mind the company's scene")
    await p.wait_for_timeout(700)
    note = " ".join((await p.inner_text("#deskmenu")).split())
    check("Brightdesk opens on Mind" in note, f"the menu says so ({note[-90:]!r})")
    await tidy(p)
    await p.screenshot(path=str(OUT / "company-scene-menu-desk.png"))
    await p.keyboard.press("Escape")

    print("\n3. In Settings → Companies: the other company opens on the Office, in Nova", flush=True)
    forge = cos()["Forgeline"]["id"]
    await p.evaluate("()=>placeSettings('companies','Desktop')()")
    await p.wait_for_selector("#co-pick", timeout=20000)
    await p.select_option("#co-pick", forge)
    await p.wait_for_selector("#co-s-scene", timeout=10000)
    await p.select_option("#co-s-scene", "office")
    wait(lambda: cos()["Forgeline"]["scene"] == "office", 8)
    await p.wait_for_selector("#co-s-theme", timeout=10000)
    await p.wait_for_timeout(500)
    await p.select_option("#co-s-theme", "nova")
    ok = wait(lambda: cos()["Forgeline"]["theme"] == "nova", 8)
    check(bool(ok) and cos()["Forgeline"]["scene"] == "office", "Forgeline keeps Office and Nova, though it is not the open company")
    check(await scene(p) == ["mind", "porcelain"], "and the desktop still shows the open company's Mind")
    await p.wait_for_timeout(600)
    await p.evaluate("()=>{const e=document.getElementById('co-s-scene');if(e){if(typeof setSubReveal==='function')setSubReveal(e);e.scrollIntoView({block:'center'})}}")
    await p.wait_for_timeout(400)
    await tidy(p)
    await p.screenshot(path=str(OUT / "company-desktop-settings-desk.png"))
    await p.evaluate("()=>{const ws=[];WM.wins.forEach(w=>ws.push(w));ws.forEach(w=>closeWin(w))}")
    await p.wait_for_timeout(600)

    print("\n4. Open the other company: the scene and the theme follow", flush=True)
    await tidy(p)
    await p.screenshot(path=str(OUT / "company-brightdesk-desk.png"))
    t0 = time.time()
    call("PUT", "/api/companies/active", {"name": "Forgeline"})
    await p.wait_for_function("()=>immersiveSceneNow()==='office'&&CURRENT_THEME==='nova'", timeout=15000)
    NUM["switch_ms"] = int((time.time() - t0) * 1000)
    check(True, f"Forgeline is open: Office, in Nova, {NUM['switch_ms']} ms after the switch")
    await p.wait_for_timeout(2500)
    await tidy(p)
    await p.screenshot(path=str(OUT / "company-forgeline-desk.png"))
    stored = await p.evaluate("()=>[localStorage.getItem('theme'),localStorage.getItem('immersive.scene'),localStorage.getItem('theme.chosen')]")
    check(stored[0] in (None, "porcelain") and stored[2] is None, f"the browser's own theme and scene were not overwritten ({stored})")
    await p.reload()
    await p.wait_for_function("typeof immersiveSceneNow === 'function'", timeout=30000)
    first = await scene(p)
    check(first == ["office", "nova"], f"a reload opens straight on the company's scene and theme {first}")
    await p.wait_for_timeout(2500)
    call("PUT", "/api/companies/active", {"name": "Brightdesk"})
    await p.wait_for_function("()=>immersiveSceneNow()==='mind'&&CURRENT_THEME==='porcelain'", timeout=15000)
    check(True, "back to Brightdesk: Mind, and the browser's own theme again")

    print("\n5. A scene picked while the company has one is the company's", flush=True)
    await p.evaluate("()=>setImmersiveScene('island')")
    ok = wait(lambda: cos()["Brightdesk"]["scene"] == "island", 8)
    stored = await p.evaluate("()=>localStorage.getItem('immersive.scene')")
    check(bool(ok) and stored != "mind", f"picking the Town made it Brightdesk's scene; the browser's own is still {stored!r}")
    await p.click("#deskbtn")
    await p.wait_for_selector("#deskmenu .dkm-own", timeout=10000)
    await p.locator("#deskmenu .dkm-own input").uncheck()
    ok = wait(lambda: cos()["Brightdesk"]["scene"] == "", 8)
    check(bool(ok), "unticking hands the scene back to the desktop")
    await p.keyboard.press("Escape")
    call("PUT", "/api/companies/desktop", {"id": cos()["Brightdesk"]["id"], "scene": "mind"})

    print("\n6. Add somebody to a department, and move one from the other company", flush=True)
    await p.evaluate("()=>openApp('spaces')")
    await p.wait_for_function("()=>(SPCO.data||{}).companies", timeout=20000)
    await p.evaluate("cid=>spcoPeople(cid,'Sales')", cos()["Brightdesk"]["id"])
    await p.wait_for_selector(".spco-dlg .spco-row", timeout=10000)
    await p.wait_for_timeout(400)
    await tidy(p)
    await p.screenshot(path=str(OUT / "company-people-desk.png"))
    tall = await p.eval_on_selector(".spco-dlg select", "e=>Math.round(e.getBoundingClientRect().height)")
    check(tall <= 48, f"the department picker is one line tall ({tall}px)")
    rows = await p.locator(".spco-dlg .spco-row").all_inner_texts()
    said = [" ".join(r.split()) for r in rows]
    check(any("nia" in r and "Add" in r for r in said) and any("Works in Forgeline" in r and "Move here" in r for r in said),
          "the dialog lists who is in no company (Add) and who works in the other one (Move here)")
    await p.locator(".spco-dlg .spco-row", has_text="nia").locator("button").click()
    ok = wait(lambda: "nia" in [x["subagent"] for x in next(f for f in call("GET", "/api/flows")["flows"] if f["name"] == "brightdesk-sales-desk")["roster"]], 8)
    people = call("GET", "/api/companies/people")
    bright = next(c for c in people["companies"] if c["name"] == "Brightdesk")
    in_sales = [x["name"] for d in bright["departments_list"] if d["name"] == "Sales" for x in d["people"]]
    check(bool(ok) and "nia" in in_sales, f"nia is in Brightdesk's Sales and on its desk's roster ({in_sales})")
    await p.wait_for_selector(".spco-dlg .spco-row", timeout=10000)
    mover = p.locator(".spco-dlg .spco-row", has_text="Works in Forgeline").first
    who = (await mover.locator("b").inner_text()).strip()
    await mover.locator("button").click()
    await p.wait_for_selector(".dlg:not(.spco-dlg)", timeout=10000)
    ask = " ".join((await p.locator(".dlg:not(.spco-dlg)").inner_text()).split())
    check("works in Forgeline and leaves it" in ask, f"moving asks first, naming the company they leave ({ask[:80]!r})")
    await p.screenshot(path=str(OUT / "company-move-ask-desk.png"))
    await p.locator(".dlg:not(.spco-dlg) .dlg-ok").click()
    ok = wait(lambda: any(x["name"] == who for c in call("GET", "/api/companies/people")["companies"] if c["name"] == "Brightdesk"
                          for d in c["departments_list"] for x in d["people"]), 8)
    forge_people = [x["name"] for c in call("GET", "/api/companies/people")["companies"] if c["name"] == "Forgeline"
                    for d in c["departments_list"] for x in d["people"]]
    check(bool(ok) and who not in forge_people, f"{who} moved to Brightdesk and left Forgeline")
    await ctx.close()
    await b.close()


async def phone(pw):
    print("\n7. On a 390px phone", flush=True)
    b, ctx, p = await page_for(pw, phone=True)
    await p.evaluate("()=>openApp('spaces')")
    await p.wait_for_function("()=>(SPCO.data||{}).companies", timeout=20000)
    await p.evaluate("cid=>spcoPeople(cid,'')", cos()["Brightdesk"]["id"])
    await p.wait_for_selector(".spco-dlg .spco-row", timeout=10000)
    await p.wait_for_timeout(400)
    sizes = await p.eval_on_selector_all(".spco-dlg button, .spco-dlg select", "els=>els.filter(e=>e.offsetParent).map(e=>{const r=e.getBoundingClientRect();return [e.textContent.trim().slice(0,12),Math.round(r.width),Math.round(r.height)]})")
    small = [s for s in sizes if s[2] < 44]
    check(not small, f"every control in the people dialog is a fingertip tall ({small or len(sizes)})")
    check(await p.evaluate("()=>document.documentElement.scrollWidth<=window.innerWidth"), "nothing runs off the side")
    await tidy(p)
    await p.screenshot(path=str(OUT / "company-people-phone.png"))
    await ctx.close()
    await b.close()


def terminal(env):
    print("\n8. From a terminal", flush=True)
    def run(*a):
        return subprocess.run([PY, "-m", "agentos", *a], env={**env, "AGENTOS_PORT": str(PORT)}, cwd=TREE,
                              capture_output=True, text=True, timeout=120)
    text = ""
    for args in (("company", "look"),
                 ("company", "look", "scene", "Town", "--company", "Forgeline"),
                 ("company", "leave", "nia", "--company", "Brightdesk"),
                 ("company", "add", "nia", "Finance", "--company", "Brightdesk", "--title", "Writes the monthly report"),
                 ("company", "look", "scene", "volcano")):
        r = run(*args)
        text += "$ bento " + " ".join(f'"{a}"' if " " in a else a for a in args) + "\n" + r.stdout + r.stderr + "\n"
    (OUT / "terminal.txt").write_text(text)
    check("Forgeline opens on Town" in text and cos()["Forgeline"]["scene"] == "island", "bento company look sets a company's scene")
    check("nia is in Finance at Brightdesk, and on its desk" in text, "bento company add seats somebody and says the desk took them")
    check("there is no scene called that" in text, "a scene that doesn't exist is refused with the list")


async def main():
    from playwright.async_api import async_playwright
    home = OUT / "home"
    proc, env = up(home)
    try:
        async with async_playwright() as pw:
            await desk(pw)
            await phone(pw)
        terminal(env)
    finally:
        proc.terminate()
        try:
            proc.wait(30)
        except subprocess.TimeoutExpired:
            proc.kill()
    print("\nNUMBERS", json.dumps(NUM))
    print("FINDINGS", FINDINGS)
    (OUT / "result.json").write_text(json.dumps({"numbers": NUM, "findings": FINDINGS}, indent=1))


if __name__ == "__main__":
    asyncio.run(main())
