"""The live Stage: one mission with four weeks behind it, drawn at every look, at both sizes, and used.

    .venv/bin/python packaging/dev/live-stage/run.py OUT_DIR [TREE] [--part desk|phone|light|use|before] [--port N]

A real `bento serve` on a throwaway home, with the history missions-alone/run.py lives through the real
engine on a turned clock. Run each part on its own port, side by side: this machine draws 3D in software,
where a frame takes a third of a second or more, so the looks are asked for by name (`stage.hold` stops the
page from stepping down, which is what it would rightly do) and the frame rates printed here mean nothing
about a graphics card. TREE is the code to run (run it from a frozen copy)."""
import asyncio
import json
import os
import re
import shutil
import subprocess
import sys
import time
import urllib.request
from pathlib import Path

HERE = Path(__file__).resolve().parent
ARGV = sys.argv[1:]
PART = ARGV[ARGV.index("--part") + 1] if "--part" in ARGV else ""
PORT = int(ARGV[ARGV.index("--port") + 1]) if "--port" in ARGV else 19061
ARGS = [a for i, a in enumerate(ARGV) if not a.startswith("--") and (not i or ARGV[i - 1] not in ("--part", "--port"))]
OUT = Path(ARGS[0] if ARGS else "/tmp/live-stage").resolve()
TREE = Path(ARGS[1]).resolve() if len(ARGS) > 1 else HERE.parents[2]
OUT.mkdir(parents=True, exist_ok=True)
PY = os.environ.get("BENTO_PY", sys.executable)
BASE = f"http://127.0.0.1:{PORT}"
SEED = re.search(r"SEED = r'''(.*?)'''", (TREE / "packaging/dev/missions-alone/run.py").read_text(), re.S).group(1)
FINDINGS: list[str] = []


def call(method, path, body=None, t=60):
    r = urllib.request.Request(BASE + path, method=method, data=None if body is None else json.dumps(body).encode(), headers={"Content-Type": "application/json", "Origin": BASE})
    return json.loads(urllib.request.urlopen(r, timeout=t).read() or b"{}")


def check(ok, words):
    print(("  ok   " if ok else "  FAIL ") + f"{PART or 'all'}: {words}", flush=True)
    if not ok:
        FINDINGS.append(words)


LOOK = """(floor) => {
  const r=LVS.host,box=r.getBoundingClientRect(),vis=e=>e.checkVisibility({visibilityProperty:true})&&e.getBoundingClientRect().width>0;
  const L=[...r.querySelectorAll('.lvs-l')].filter(vis),P=[...r.querySelectorAll('.lvs-top,.lvs-side,.lvs-bar')].filter(vis),hit=[],off=[];
  const over=(a,b)=>{a=a.getBoundingClientRect();b=b.getBoundingClientRect();return Math.min(a.right,b.right)-Math.max(a.left,b.left)>2&&Math.min(a.bottom,b.bottom)-Math.max(a.top,b.top)>2};
  L.forEach((a,i)=>{[...L.slice(i+1),...P].forEach(b=>{if(over(a,b))hit.push(a.textContent.slice(0,30)+' x '+(b.className+' '+b.textContent).slice(0,40))});const q=a.getBoundingClientRect();if(q.left<box.left-1||q.right>box.right+1||q.top<box.top-1||q.bottom>box.bottom+1)off.push(a.textContent.slice(0,30))});
  const small=[...r.querySelectorAll('button,select')].filter(vis).filter(e=>e.getBoundingClientRect().height<floor).map(e=>e.textContent.trim().slice(0,30)+' '+Math.round(e.getBoundingClientRect().height));
  const names=LVS.scene.parts.map(p=>p.name),said=r.querySelector('.lvs-side').textContent,missing=names.filter(n=>!said.includes(n));
  return {labels:L.length,hit,off,small,missing,level:LVS.level};
}"""


async def page(b, size, level, motion="reduce"):
    kw = ({"viewport": {"width": 390, "height": 844}, "is_mobile": True, "has_touch": True, "device_scale_factor": 2} if size == "phone" else {"viewport": {"width": 1440, "height": 900}, "device_scale_factor": 1})
    c = await b.new_context(reduced_motion=motion, **kw)
    await c.add_init_script(f"try{{localStorage.setItem('stage.hold','1');localStorage.setItem('stage.device',JSON.stringify({{id:'harness1',level:'{level}',asked:true,t:{{}}}}))}}catch(e){{}}")
    p = await c.new_page()
    p.errs = []
    p.on("pageerror", lambda e: p.errs.append(str(e)))
    p.on("console", lambda m: p.errs.append(m.text) if m.type == "error" and "Failed to load resource" not in m.text else None)
    await p.goto(BASE + "/")
    await p.wait_for_function("()=>typeof stageLive==='function'&&typeof PURSUIT==='object'", timeout=40000)
    await p.evaluate("()=>{try{obClose()}catch(e){};const w=document.getElementById('ob-wiz');if(w)w.remove();if(typeof setImmersiveScene==='function')setImmersiveScene('plain')}")
    p.set_default_timeout(60000)
    return p


async def opened(p, mid, size):
    await p.evaluate(f"()=>{{stageLive('mission','{mid}');{'' if size == 'phone' else 'const w=WM.wins.get(%s);if(!w.max&&typeof toggleMax===%s)toggleMax(w)' % (repr('stage'), repr('function'))}}}")
    await p.wait_for_function("()=>LVS.eng&&LVS.labels&&LVS.labels.some(l=>l.keep)&&!LVS.host.classList.contains('arriving')", timeout=60000)
    await p.wait_for_timeout(1500)
    await p.evaluate("()=>document.querySelectorAll('#toasts .toast').forEach(t=>t.remove())")


async def shot(p, name, floor):
    await p.screenshot(path=str(OUT / f"{name}.png"), timeout=90000)
    m = await p.evaluate(LOOK, floor)
    check(not m["hit"], f"{name}: no label on another or on a panel {m['hit'][:3] or ''}")
    check(not m["off"], f"{name}: no label off the edge {m['off'][:3] or ''}")
    check(not m["small"], f"{name}: every control is tall enough {m['small'][:4] or ''}")
    return m


async def looks(pw, size, levels, ids):
    floor = 43.5 if size == "phone" else 27
    b = await pw.chromium.launch(args=["--use-angle=swiftshader", "--enable-unsafe-swiftshader", "--ignore-gpu-blocklist"])
    for level in levels:
        p = await page(b, size, level)
        await opened(p, ids["class"], size)
        m = await shot(p, f"{size}-{level}", floor)
        check(m["level"] == level, f"{size}: {level} is drawn ({m['level']})")
        check(not m["missing"], f"{size} {level}: the list holds every part {m['missing'][:3] or ''}")
        go = "()=>lvsGo(LVS.scene.parts.find(p=>p.group==='%s'&&p.name.includes(%s)).id)"
        if level == levels[0]:
            for name, g, n in (("step", "step", "try-out"), ("ask", "ask", ""), ("belief", "belief", "trying")):
                await p.evaluate(go % (g, json.dumps(n)))
                await p.wait_for_timeout(1500)
                await shot(p, f"{size}-{level}-{name}", floor)
            await p.keyboard.press("Escape")
        check(not p.errs, f"{size} {level}: no errors on the page {p.errs[:2] or ''}")
        await p.close()
    await b.close()


async def use(pw, ids):
    """Pressed and read back: fly in and out, the trail, the keys, the look menu, an answer given on the Stage, and a change arriving by itself."""
    b = await pw.chromium.launch()
    p = await page(b, "desk", "light")
    await opened(p, ids["class"], "desk")
    names = await p.evaluate("()=>LVS.scene.parts.map(p=>p.name)")
    await p.locator("[data-row]", has_text="Hold a try-out evening").first.click()
    side = await p.inner_text(".lvs-side")
    check(all(x in side for x in ("Why it chose this", "What it knew then", "What it dropped", "What it expected", "What happened", "Print posters", "Eleven came")), "a step opens to what it knew, dropped, expected and got")
    check("Hold a try-out evening" in await p.inner_text(".lvs-trail"), "the trail says where you are")
    await p.locator(".lvs-trail button").first.click()
    check(await p.evaluate("()=>LVS.focus===null&&!LVS.open"), "and takes you back")
    await p.keyboard.press("ArrowRight")
    check(await p.evaluate("()=>!!LVS.focus"), "the arrow keys go from part to part")
    await p.keyboard.press("Escape")
    await p.locator("[data-lvs=look]").click()
    await p.locator(".lvs-mi", has_text="Time this device").click()
    await p.wait_for_function("()=>document.querySelector('.lvs-note').textContent.includes('Light')", timeout=30000)
    check(any(d["id"] == "harness1" and d["t"]["soft"] for d in call("GET", "/api/stage/library")["settings"]["devices"]), "timing this device keeps its numbers for the account")
    # a change on another screen arrives here by itself
    call("POST", f"/api/pursuits/{ids['class']}/belief", {"text": "The kiln is booked on Fridays"})
    await p.wait_for_function("()=>LVS.scene.parts.some(p=>p.name.includes('kiln is booked'))", timeout=15000)
    check("kiln is booked" in await p.inner_text(".lvs-side"), "something told to it elsewhere appears here by itself")
    a = next(x for x in call("GET", f"/api/pursuits/{ids['class']}")["waiting"] if x["kind"] == "action")
    await p.locator(f"[data-row='ask:{a['id']}']").click()
    await p.locator(".lvs-ans [data-ask=yes]").click()
    for _ in range(60):
        if not any(x["id"] == a["id"] for x in call("GET", f"/api/pursuits/{ids['class']}")["waiting"]):
            break
        await p.wait_for_timeout(250)
    check(not any(x["id"] == a["id"] for x in call("GET", f"/api/pursuits/{ids['class']}")["waiting"]), "what waits can be answered on the Stage")
    await p.wait_for_function(f"()=>!LVS.scene.parts.some(p=>p.id==='ask:{a['id']}')", timeout=15000)
    check(True, "and the light that asked goes out")
    await p.evaluate(f"()=>stageLive('mission','{ids['room']}')")
    await p.wait_for_function(f"()=>LVS.scene&&LVS.scene.id==='{ids['room']}'&&LVS.eng&&LVS.labels", timeout=30000)
    side = await p.inner_text(".lvs-side")
    check("Not known" in side and "No step yet" in side and "Nobody" not in names, "one that has just started says what isn't known, and invents nothing")
    await p.wait_for_timeout(900)
    await p.screenshot(path=str(OUT / "new-mission-light.png"))
    await p.evaluate("()=>{STAGE.tab='library';stagePaint()}")
    check(await p.evaluate("()=>LVS.eng===null&&LVS.raf===0"), "leaving the tab stops the picture")
    check(not p.errs, f"no errors on the page {p.errs[:2] or ''}")
    await b.close()


async def before(pw, ids):
    """The same mission on today's Stage: its X-ray."""
    b = await pw.chromium.launch()
    for size in ("desk", "phone"):
        p = await page(b, size, "light")
        await p.evaluate(f"()=>stageXray({{mission:PURSUIT_FLOW||''}},'')".replace("PURSUIT_FLOW||''", json.dumps(call("GET", f"/api/pursuits/{ids['class']}")["flow"])))
        await p.wait_for_timeout(1500)
        if size == "desk":
            await p.evaluate("()=>toggleMax(WM.wins.get('stage'))")
        await p.wait_for_timeout(2500)
        await p.screenshot(path=str(OUT / f"before-{size}.png"))
        await p.close()
    await b.close()


async def main():
    from playwright.async_api import async_playwright
    home = OUT / f"home-{PORT}"
    shutil.rmtree(home, ignore_errors=True)
    (home / "work").mkdir(parents=True)
    env = {k: v for k, v in os.environ.items() if not k.startswith("AGENTOS_") and "PROXY" not in k.upper()}
    env.update(AGENTOS_HOME=str(home), HOME=str(home), AGENTOS_VAULT_KEYRING="0", AGENTOS_NO_ACCOUNT_STEP="1", PYTHONPATH=str(TREE), NO_PROXY="127.0.0.1,localhost")
    (home / "config.json").write_text(json.dumps({
        "port": PORT, "setup_complete": True, "permissions_migrated": True, "agent_name": "Bento", "workspace": str(home / "work"), "default_model": "custom/none", "netwatch": {"mode": "off"},
        "browser": {"auto": False}, "pool": {"on": False}, "sandbox": {"root": str(home / "work")}, "memory": {"inject_facts": 0, "auto_learn": False}, "pricing_skip": ["custom/none"],
        "providers": {"custom": {"enabled": True, "base_url": "http://127.0.0.1:9/v1", "api_key": "", "models": ["none"]}}}))
    got = subprocess.run([PY, "-c", SEED], cwd=TREE, env=env, capture_output=True, text=True)
    if got.returncode:
        raise SystemExit(got.stderr[-3000:])
    ids = json.loads(got.stdout.strip().splitlines()[-1])
    srv = subprocess.Popen([PY, "-m", "agentos", "serve", "--port", str(PORT), "--host", "127.0.0.1", "--no-browser"], cwd=TREE, env=env, stdout=(OUT / f"server-{PORT}.log").open("w"), stderr=subprocess.STDOUT)
    try:
        for _ in range(200):
            try:
                call("GET", "/api/stage/live", t=3)
                break
            except Exception:                                         # noqa: BLE001
                time.sleep(0.25)
        async with async_playwright() as pw:
            if PART in ("", "desk"):
                await looks(pw, "desk", ["cinematic", "full"], ids)
            if PART in ("", "phone"):
                await looks(pw, "phone", ["full", "light"], ids)
            if PART in ("", "light"):
                await looks(pw, "desk", ["light"], ids)
            if PART in ("", "before"):
                await before(pw, ids)
            if PART in ("", "use"):
                await use(pw, ids)
                t = subprocess.run([PY, "-m", "agentos", "stage", "live", "pottery"], cwd=TREE, env=env, capture_output=True, text=True)
                (OUT / "terminal.txt").write_text(t.stdout + t.stderr)
                check("What it believes" in t.stdout and "Guess" in t.stdout and "Not known" in t.stdout, "terminal: bento stage live says the same, with how sure each fact is")
    finally:
        srv.terminate()
        srv.wait(30)
    print(f"\nFINDINGS {PART}", json.dumps(FINDINGS, indent=1))


if __name__ == "__main__":
    asyncio.run(main())
