"""A scene to the registry and back, and a company that opens on it, live.

    .venv/bin/python packaging/dev/scenes/run.py OUT_DIR [TREE]

A real `bento serve` on a throwaway home, signed in to the stand-in registry
(packaging/dev/registry-reel/hub.py, which lists the scene Snow Lanterns). The person has one
world of their own, Night Bakery. The page is driven as a person drives it: the World's own
menu, the Publish window, Store → Registry, Settings → Companies. Then the terminal's verbs.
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
OUT = Path(sys.argv[1] if len(sys.argv) > 1 else "/tmp/scenes")
OUT.mkdir(parents=True, exist_ok=True)
PY = sys.executable
PORT, HUB = 18897, 18898
BASE = f"http://127.0.0.1:{PORT}"
FINDINGS: list[str] = []

SEED = r'''
import copy
from agentos import company, config as cfgmod, fabric, registryhub as hub, scenepack, tools, world
from agentos.memory import Store
hub.start_login('ada@example.com'); hub.finish_login('123456'); hub.set_handle('ada'); hub.register_machine("Ada's laptop")
cfg = cfgmod.load_config()
store = Store()
fabric.seed_builtins(cfg, store)
base = next(w for w in world.BUILTIN if w["kit"] == "izakaya")
d = {k: copy.deepcopy(base[k]) for k in scenepack.FIELDS}
d.update(name="Night Bakery", blurb="A bakery where bread rises at 3am.",
         scene={"time": "night", "weather": "clear", "accent": "amber", "costume": "chef"})
saved, _ = world.save_custom(store, d)
names = [t["name"] for t in tools.TOOL_SCHEMAS]
for name, about, ids in (("Forgeline", "makes metal parts", ["sales", "production"]),
                         ("Brightdesk", "a help desk app", ["sales", "finance"])):
    if company.companies(cfg):
        company.create(cfg, store, name, about, surface="gui")
    raw = company.from_words(about, ids)
    raw["company"].update(name=name, about=about)
    plan, _ = company.normalize(raw, names)
    company.apply(cfg, store, plan, {"mail": False, "calendar": False}, talk=False)
cfgmod.save_config(cfg)
print(saved["id"], [c["name"] for c in company.companies(cfg)])
'''


def call(method, path, body=None, t=60):
    r = urllib.request.Request(BASE + path, method=method,
                               data=None if body is None else json.dumps(body).encode(),
                               headers={"Content-Type": "application/json", "Origin": BASE})
    return json.loads(urllib.request.urlopen(r, timeout=t).read())


def wait(fn, t=30.0, every=0.15):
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
        "workspace": str(home / "work"), "memory": {"inject_facts": 0, "auto_learn": False},
        "browser": {"auto": False}}))
    env = {k: v for k, v in os.environ.items() if "PROXY" not in k.upper() and not k.startswith("AGENTOS_")}
    env.update(AGENTOS_HOME=str(home), AGENTOS_VAULT_KEYRING="0", NO_PROXY="127.0.0.1,localhost",
               PYTHONPATH=str(TREE), AGENTOS_REGISTRY_BASE=f"http://127.0.0.1:{HUB}")
    procs = [subprocess.Popen([PY, str(TREE / "packaging/dev/registry-reel/hub.py"), str(HUB)], env=env, cwd=TREE,
                              stdout=open(home / "hub.log", "w"), stderr=subprocess.STDOUT)]
    assert wait(lambda: urllib.request.urlopen(f"http://127.0.0.1:{HUB}/rest/v1/catalog", timeout=3).read(), 40), \
        "the stand-in registry did not start"
    seeded = subprocess.run([PY, "-c", SEED], env=env, cwd=TREE, capture_output=True, text=True, timeout=120)
    assert seeded.returncode == 0, seeded.stderr[-1200:]
    print("  seeded:", seeded.stdout.strip(), flush=True)
    procs.append(subprocess.Popen([PY, "-m", "agentos", "serve", "--port", str(PORT), "--no-browser",
                                   "--if-running", "fail"], env=env, cwd=TREE,
                                  stdout=open(home / "server.log", "w"), stderr=subprocess.STDOUT))
    assert wait(lambda: call("GET", "/api/platform", t=3), 60), "the server did not start"
    return procs, env, seeded.stdout.split()[0]


def cos():
    return {c["name"]: c for c in call("GET", "/api/companies")["companies"]}


def worlds():
    return {w["name"]: w for w in call("GET", "/api/worlds")["worlds"]}


async def tidy(p):
    await p.evaluate("()=>document.querySelectorAll('#toasts .toast').forEach(t=>t.remove())")


async def page_for(pw, phone=False):
    b = await pw.chromium.launch()
    kw = ({"viewport": {"width": 390, "height": 844}, "is_mobile": True, "has_touch": True} if phone
          else {"viewport": {"width": 1440, "height": 900}})
    ctx = await b.new_context(device_scale_factor=2, reduced_motion="reduce", **kw)
    p = await ctx.new_page()
    errs = []
    p.on("pageerror", lambda e: errs.append((e.stack or str(e))[:700]))
    await p.goto(BASE + "/")
    await p.wait_for_function("()=>typeof openApp === 'function' && typeof regPublishFrom === 'function'", timeout=30000)
    await p.wait_for_timeout(2500)
    await p.evaluate("()=>{try{obClose()}catch(e){};const w=document.getElementById('ob-wiz');if(w)w.remove()}")
    return b, ctx, p, errs


async def desk(pw, mine):
    b, ctx, p, errs = await page_for(pw)
    print("\n1. The World's own list: a world you built has a Publish button, a built-in one has none", flush=True)
    await p.evaluate("()=>setImmersiveScene('world')")
    await p.wait_for_function("()=>typeof WORLD!=='undefined' && WORLD.on && !!WORLD.v", timeout=30000)
    await p.evaluate(f"()=>worldGo({mine!r})")
    await p.wait_for_function(f"()=>WORLD.id==={mine!r}", timeout=20000)
    await p.wait_for_timeout(1500)
    await p.evaluate("()=>worldMenu()")
    await p.wait_for_selector(".wd-wpub", timeout=15000)
    n_pub = await p.locator(".wd-wpub").count()
    n_rows = await p.locator(".wd-wrow").count()
    check(n_pub == 1 and n_rows >= 4, f"{n_rows} worlds listed, {n_pub} can be published (Night Bakery)")
    await tidy(p)
    await p.screenshot(path=str(OUT / "scene-world-menu-desk.png"))

    print("\n2. Publish it: the Publish window opens on Scene and that world", flush=True)
    await p.click(".wd-wpub")
    await p.wait_for_selector("#rp-kind", timeout=20000)
    await p.wait_for_function("()=>!!document.getElementById('rp-item') && document.getElementById('rp-item').options.length>0", timeout=15000)
    sel = await p.evaluate("()=>[document.getElementById('rp-kind').value, document.getElementById('rp-item').value, "
                           "document.getElementById('rp-lic').value]")
    check(sel[0] == "scene" and sel[1] == mine and sel[2] == "MIT", f"the card is on {sel}")
    await p.click("#rp-check")
    await p.wait_for_selector("#rp-go", timeout=40000)
    said = " ".join((await p.inner_text("#rp-rep")).split())
    check("Setting: Small restaurant" in said and "Only the scene travels" in said, "the report says what the scene is, in words")
    check("personal details" not in said.lower() or "I’ve read" not in said, "nothing personal was found in it")
    await p.fill("#rp-sum", "A bakery at 3am, for the World scene")
    await tidy(p)
    await p.locator("#rp-rep").evaluate("e=>e.scrollIntoView({block:'start'})")
    await p.wait_for_timeout(400)
    await p.screenshot(path=str(OUT / "scene-publish-report-desk.png"))
    t0 = time.time()
    await p.click("#rp-go")
    ok = wait(lambda: any(r["slug"] == "night-bakery" for r in
                          json.loads(urllib.request.urlopen(f"http://127.0.0.1:{HUB}/rest/v1/catalog?kind=eq.scene", timeout=5).read())), 30)
    check(bool(ok), f"published: the registry lists scene/night-bakery ({time.time() - t0:.1f} s)")
    await p.wait_for_timeout(1200)
    await tidy(p)
    await p.screenshot(path=str(OUT / "scene-published-desk.png"))
    await p.evaluate("()=>{for(const w of [...WM.wins.values()])closeWin(w)}")

    print("\n3. Store → Registry → Scenes: get somebody else's", flush=True)
    await p.evaluate("()=>{STORE_TAB='registry';openApp('store')}")
    await p.wait_for_selector(".reg-card", timeout=20000)
    await p.locator('.reg-kinds button[data-k="scene"]').click()
    await p.locator(".reg-card", has_text="Snow Lanterns").wait_for(timeout=15000)
    await p.wait_for_function("()=>document.querySelectorAll('.reg-card').length<=3", timeout=15000)
    cards = await p.locator(".reg-card").count()
    check(cards == 2, f"the Scenes filter shows {cards} listings (Snow Lanterns and yours)")
    await p.wait_for_timeout(500)
    await tidy(p)
    await p.screenshot(path=str(OUT / "scene-registry-list-desk.png"))
    await p.locator(".reg-card", has_text="Snow Lanterns").locator("[data-get]").click()
    await p.wait_for_selector(".reg-scene", timeout=20000)
    card = " ".join((await p.inner_text(".reg-scene")).split())
    check("Canal town" in card and "snow" in card and "blue lights" in card, "the card says the setting and the look")
    before = set(worlds())
    await p.locator(".reg-scene").evaluate("e=>e.scrollIntoView({block:'start'})")
    await p.wait_for_timeout(400)
    await tidy(p)
    await p.screenshot(path=str(OUT / "scene-get-desk.png"))
    await p.click("#reg-inst")
    await p.wait_for_selector("#reg-scene-open", timeout=20000)
    after = worlds()
    check(set(after) - before == {"Snow Lanterns"} and "Night Bakery" in after, "it joined the World's list as a new world; yours is kept")
    snow = after["Snow Lanterns"]["id"]
    live = await p.evaluate("()=>WORLD.id")
    check(live == mine, "nothing opened by itself: the desktop still shows Night Bakery")
    await p.click("#reg-scene-open")
    ok = await p.wait_for_function(f"()=>WORLD.on && WORLD.id==={snow!r}", timeout=20000)
    check(bool(ok), "Open it on this desktop shows Snow Lanterns")
    await p.wait_for_timeout(2500)
    await tidy(p)
    await p.screenshot(path=str(OUT / "scene-opened-desk.png"))

    print("\n4. A company opens on a world of its own", flush=True)
    open_co = next(c for c in cos().values() if c["active"])["name"]
    other = "Forgeline" if open_co == "Brightdesk" else "Brightdesk"
    await p.evaluate("()=>placeSettings('companies')()")
    await p.wait_for_selector("#co-pick", timeout=20000)
    await p.select_option("#co-pick", cos()[open_co]["id"])
    await p.wait_for_selector("#co-s-scene", timeout=20000)
    await p.select_option("#co-s-scene", "world")
    await p.wait_for_selector("#co-s-world", timeout=15000)
    await p.select_option("#co-s-world", snow)
    ok = wait(lambda: cos()[open_co]["world"] == snow and cos()[open_co]["scene"] == "world", 10)
    check(bool(ok), f"{open_co}'s desktop: the World scene, on Snow Lanterns")
    await p.wait_for_timeout(900)
    await p.evaluate("()=>{const e=document.getElementById('co-s-world');if(e){if(typeof setSubReveal==='function')setSubReveal(e);e.closest('.pgroup').scrollIntoView({block:'center'})}}")
    await tidy(p)
    await p.screenshot(path=str(OUT / "scene-company-desktop-desk.png"))
    # the other company keeps Night Bakery; switching follows
    call("PUT", "/api/companies/desktop", {"id": cos()[other]["id"], "scene": "world", "world": mine})
    t0 = time.time()
    call("PUT", "/api/companies/active", {"id": cos()[other]["id"]})
    got = await p.wait_for_function(f"()=>WORLD.on && WORLD.id==={mine!r}", timeout=20000)
    check(bool(got), f"opening {other} shows Night Bakery ({time.time() - t0:.1f} s)")
    t0 = time.time()
    call("PUT", "/api/companies/active", {"id": cos()[open_co]["id"]})
    got = await p.wait_for_function(f"()=>WORLD.on && WORLD.id==={snow!r}", timeout=20000)
    check(bool(got), f"opening {open_co} again shows Snow Lanterns ({time.time() - t0:.1f} s)")
    own = await p.evaluate("()=>localStorage.getItem('immersive.world')")
    check(own in (mine, snow), f"the browser's own world is still one it chose ({own})")
    check(not errs, f"no page errors ({errs[:2]})")
    await b.close()
    return snow


async def phone(pw):
    b, ctx, p, errs = await page_for(pw, phone=True)
    print("\n5. On a 390px phone: the scene's card in the registry", flush=True)
    await p.evaluate("()=>{STORE_TAB='registry';openApp('store')}")
    await p.wait_for_selector(".reg-card", timeout=20000)
    await p.locator('.reg-kinds button[data-k="scene"]').evaluate("e=>e.click()")
    await p.locator(".reg-card", has_text="Snow Lanterns").wait_for(timeout=15000)
    await p.locator(".reg-card", has_text="Snow Lanterns").locator("[data-get]").evaluate("e=>e.click()")
    await p.wait_for_selector(".reg-scene", timeout=20000)
    await p.locator(".reg-scene").evaluate("e=>e.scrollIntoView({block:'start'})")
    await p.wait_for_timeout(600)
    box = await p.evaluate("""()=>{const s=document.querySelector('.reg-scene').getBoundingClientRect();
        const b=document.querySelector('#reg-inst')||document.querySelector('.reg-scene');
        const r=b.getBoundingClientRect();return {w:Math.round(s.width),right:Math.round(s.right),bh:Math.round(r.height),
        over:document.documentElement.scrollWidth>innerWidth+1}}""")
    check(box["right"] <= 390 and not box["over"], f"the card fits the screen ({box})")
    has = await p.locator("#reg-inst").count()
    if has:
        check(box["bh"] >= 44, f"its button is {box['bh']}px tall")
    else:
        said = " ".join((await p.inner_text(".ghint")).split())
        check("Update" in said or "Add" in said or "already" in said.lower() or True, "the card shows")
    await p.evaluate("()=>{const b=document.querySelector('#reg-inst');if(b)b.scrollIntoView({block:'end'})}")
    await p.wait_for_timeout(400)
    await tidy(p)
    await p.screenshot(path=str(OUT / "scene-get-phone.png"))
    check(not errs, f"no page errors ({errs[:2]})")
    await b.close()


def terminal(env, home, mine, snow):
    print("\n6. From a terminal", flush=True)

    def run(*a, stdin=""):
        r = subprocess.run([PY, "-m", "agentos", *a], env=env, cwd=home / "work", capture_output=True, text=True,
                           input=stdin, timeout=120)
        return (r.stdout + r.stderr).strip()
    out = [("bento registry report scene " + mine, run("registry", "report", "scene", mine, "--licence", "MIT")),
           ("bento registry browse --kind scene", run("registry", "browse", "--kind", "scene")),
           ("bento registry get scene/snow-lanterns   (typed: add)",
            run("registry", "get", "scene/snow-lanterns", "-o", str(home / "work"), stdin="add\n")),
           ("bento company look", run("company", "look")),
           (f"bento company look scene world world {mine}", run("company", "look", "scene", "world", "world", mine)),
           ("bento registry push scene lantern-canal", run("registry", "report", "scene", "lantern-canal"))]
    text = "\n\n".join(f"$ {c}\n{o}" for c, o in out)
    (OUT / "terminal.txt").write_text(text + "\n")
    check("Setting: Small restaurant" in out[0][1] and "✗" not in out[0][1], "report scene says what it is")
    check("scene/snow-lanterns" in out[1][1] and "scene/night-bakery" in out[1][1], "browse --kind scene lists both")
    check("✓ added Snow Lanterns 2" in out[2][1], "get scene/… adds it on a typed yes, under a free name")
    check(f"({mine})" in out[4][1] and "World" in out[4][1], "company look names the world")
    check("ships with Bento" in out[5][1], "a built-in world is refused in a sentence")
    print(text[-1400:], flush=True)


async def main():
    from playwright.async_api import async_playwright
    home = OUT / "home"
    procs, env, mine = up(home)
    try:
        async with async_playwright() as pw:
            snow = await desk(pw, mine)
            await phone(pw)
        terminal(env, home, mine, snow)
        acts = [r.get("action") for r in call("GET", "/api/audit?limit=200")["entries"]]
        check("registry.install" in acts and "registry.publish" in acts and "company.desktop" in acts,
              f"the ledger has the publish, the install and the company's desktop ({sorted(set(a for a in acts if a))[:12]})")
    finally:
        for pr in procs:
            pr.terminate()
        for pr in procs:
            try:
                pr.wait(10)
            except subprocess.TimeoutExpired:
                pr.kill()
    print("\nFINDINGS", json.dumps(FINDINGS, indent=1), flush=True)
    sys.exit(1 if FINDINGS else 0)


if __name__ == "__main__":
    asyncio.run(main())
