"""A BIG answer on the page, end to end: offered in chat, said yes to, made, stood in, asked about, kept.

    .venv/bin/python packaging/dev/big/run.py OUT_DIR [TREE]

A real `bento serve` on a throwaway home and a real browser. Only the AI is scripted (`_direct` and
`_draw` in the boot code): it "directs" and "draws" two of the example scenes through the real tools, so
the gathering, the box, the checks, the photographs, the frame and every button are the product's own.
Pictures of each state at 1440x900 and on a 390px phone land in OUT_DIR; FINDINGS has to be empty.
Run it from a frozen copy of the tree."""
import json
import os
import subprocess
import sys
import time
import urllib.request
from pathlib import Path

HERE = Path(__file__).resolve().parent
OUT = Path(sys.argv[1] if len(sys.argv) > 1 else "/tmp/big").resolve()
TREE = Path(sys.argv[2]).resolve() if len(sys.argv) > 2 else HERE.parents[2]
OUT.mkdir(parents=True, exist_ok=True)
PORT = int(os.environ.get("BIG_PORT", "18971"))
PY = os.environ.get("BENTO_PY", sys.executable)          # Bento's own Python, when Playwright is in another one
BASE = f"http://127.0.0.1:{PORT}"
FINDINGS: list[str] = []

BOOT = r'''
import asyncio, json, sys
from pathlib import Path
from agentos import big, executors
executors.has_brain = lambda cfg: True
EX = Path(big.__file__).parent / "stage_examples"
SHELF = {"point": "19 of 40 places, and the shelf is filling.", "world": "A potter's room in late sun. Four oak shelves hold one bowl for every booking, and a pencilled ring waits where the next one goes.",
         "hero": "the rows of bowls", "mapping": ["one bowl is one booking"], "shots": ["The shelf: all of it"], "facts": [], "things": [], "next": "Three replies are ready. Send them?", "button": "Read them"}
GLOBE = {**SHELF, "point": "Two thirds of your coffee crosses one sea.", "world": "The Atlantic at golden hour, from high above. Each country stands as high as the sacks it sent.", "next": "What if the Brazil harvest is late?", "button": "Show me"}
async def direct(cfg, r, live):
    await asyncio.sleep(2)
    return json.dumps(GLOBE if "coffee" in r["question"] else SHELF), "scripted"
async def draw(cfg, box, r, st, live):
    code = (EX / ("globe.js" if "coffee" in r["question"] else "shelf.js")).read_text()
    if "break" in r["question"]:
        await st.scene_try("B.surface('chrome')"); return ""
    for _ in range(3): await st.scene_try(code)
    said = await st.scene_done("the bowls")          # shows every view first, then may be signed
    if not said.startswith("[done]"): said = await st.scene_done("the bowls")
    assert said.startswith("[done]"), said[:300]
    return ""
big._direct, big._draw = direct, draw
sys.argv = ["bento", "serve", "--port", "%d", "--no-browser", "--if-running", "fail"]
from agentos.__main__ import main
main()
''' % PORT

SEED = r'''
import json
from agentos import big, config as cfgmod
from agentos.memory import Store
store = Store(); out = {}
POT = {"goal": ("Places in all", 40), "booked": ("Booked so far", 19), "parents": ("From the school parents' group", 10), "cards": ("From cards in windows", 6), "ads": ("From paid ads", 3),
       "waiting": ("Waiting for your yes", 3), "now": ("Working on now", "A card for the window of the café on Mill Lane."), "due": ("Due by today", 23), "end": ("Last day", "31 January"), "spent": ("Spent on ads", "$60")}
COF = {"brazil": ("Sacks from Brazil", 310), "colombia": ("Sacks from Colombia", 160), "ethiopia": ("Sacks from Ethiopia", 120)}
for key, q, a, facts, src in (("pot", "How is the pottery class filling up?", "19 of 40 places are booked, four behind where it should be. The school parents' group brought ten of them, and paid ads brought three.", POT, "bookings.csv"),
                          ("cof", "Where does our coffee come from?", "Three countries. Brazil sends the most, 310 of the 590 sacks this year.", COF, "deliveries.csv"),
                          ("bad", "Can you break this one?", "Yes.", {"booked": ("Booked", 19)}, "x")):
    cid = store.create_conversation(q[:50])
    mid = store.add_message(cid, "user", q); store.add_message(cid, "assistant", a)
    r, _ = big.offer(store, cid, q, a, [{"id": k, "label": v[0], "value": str(v[1]), "source": src} for k, v in facts.items()])
    out[key] = {"cid": cid, "id": r["id"], "mid": mid}
print(json.dumps(out))
'''


def call(path, body=None):
    r = urllib.request.Request(BASE + path, data=None if body is None else json.dumps(body).encode(), headers={"Content-Type": "application/json"})
    return json.loads(urllib.request.urlopen(r, timeout=30).read() or b"{}")


def ok(name, good, more=""):
    print(("  ✓ " if good else "  ✗ ") + name + (f"  {more}" if more else ""), flush=True)
    if not good:
        FINDINGS.append(f"{name} {more}")


def until(f, s=60, step=.25):
    end = time.time() + s
    while time.time() < end:
        v = f()
        if v:
            return v
        time.sleep(step)
    return None


SIZES = r"""()=>[...(document.querySelector('.bigv-about')||document).querySelectorAll('.bigv button,.bigo button,.bigv-about button')].filter(b=>b.checkVisibility()&&(!b.closest('.win')||b.closest('.win').classList.contains('active'))).map(b=>{const r=b.getBoundingClientRect(),t=document.elementFromPoint(r.x+r.width/2,r.y+r.height/2);
 return {t:b.textContent,w:Math.round(r.width),h:Math.round(r.height),x:Math.round(r.x),r:Math.round(r.right),hit:!t||b.contains(t)||t===b,cut:b.scrollWidth>b.clientWidth+1}})"""


def measure(page, name, wide):
    small = [b for b in page.evaluate(SIZES) if b["x"] >= 0 and b["r"] <= wide and (b["h"] < 44 and wide < 700 or not b["hit"] or b["cut"])]
    ok(f"{name}: every button can be pressed", not small, json.dumps(small)[:300] if small else "")


def main():
    from playwright.sync_api import sync_playwright
    import shutil
    home = OUT / "home"
    shutil.rmtree(home, ignore_errors=True)
    (home / "work").mkdir(parents=True)
    (home / "config.json").write_text(json.dumps({"agent_name": "Bento", "setup_complete": True, "permissions_migrated": True, "workspace": str(home / "work"), "port": PORT, "browser": {"auto": False},
                                                  "selfcheck": {"on": False}, "suggest": {"on": False}, "memory": {"auto_learn": False}, "pricing_skip": []}))
    env = {**os.environ, "AGENTOS_HOME": str(home), "AGENTOS_VAULT_KEYRING": "0", "AGENTOS_NO_ACCOUNT_STEP": "1", "PYTHONPATH": str(TREE)}
    ids = json.loads(subprocess.run([PY, "-c", SEED], env=env, cwd=TREE, capture_output=True, text=True, check=True).stdout.strip().splitlines()[-1])
    srv = subprocess.Popen([PY, "-c", BOOT], env=env, cwd=TREE, stdout=open(OUT / "server.log", "w"), stderr=subprocess.STDOUT)
    try:
        assert until(lambda: _up(), 60), "the server did not start"
        with sync_playwright() as pw:
            b = pw.chromium.launch(args=["--use-angle=swiftshader", "--enable-unsafe-swiftshader", "--ignore-gpu-blocklist"])

            def ctx(phone):
                c = b.new_context(viewport={"width": 390, "height": 844} if phone else {"width": 1440, "height": 900}, device_scale_factor=2 if phone else 1, has_touch=phone, is_mobile=phone, reduced_motion="reduce")
                c.set_default_timeout(120000)
                p = c.new_page()
                p.on("pageerror", lambda e: FINDINGS.append(f"page error: {e}"))
                p.goto(BASE)
                p.wait_for_function("()=>typeof openConv==='function'&&typeof ws!=='undefined'&&ws&&ws.readyState===1")
                return p
            desk, phone = ctx(False), ctx(True)

            def chat(p, k):
                p.evaluate("id=>{openApp('chat');return openConv(id)}", ids[k]["cid"])
                p.wait_for_selector(f'.bigo[data-big="{ids[k]["id"]}"]')

            print("the offer")
            for p, n in ((desk, "desk"), (phone, "phone")):
                chat(p, "pot")
                p.wait_for_timeout(700)
                p.screenshot(path=str(OUT / f"offer-{n}.png"))
                measure(p, f"the offer, {n}", 390 if n == "phone" else 1440)
            ok("nothing is made before a yes", call(f"/api/stage/big/{ids['pot']['id']}")["big"]["state"] == "offered" and not call(f"/api/stage?conversation={ids['pot']['cid']}")["stories"])

            print("a yes, and the making")
            desk.click(".bigo .bigo-yes")
            ok("it opens on the Stage by itself", bool(until(lambda: desk.evaluate("()=>!!document.querySelector('.bigv-make')"), 15)))
            until(lambda: desk.evaluate("()=>{const i=document.querySelector('.bigv-first');return i&&i.classList.contains('on')&&i.naturalWidth>0}"), 90)
            desk.wait_for_timeout(1500)
            desk.screenshot(path=str(OUT / "making-desk.png"))
            phone.screenshot(path=str(OUT / "making-chat-phone.png"))
            if desk.query_selector(".bigv-make .bigv-b.main"):
                desk.click(".bigv-make .bigv-b.main")
                desk.wait_for_timeout(1500)
                desk.screenshot(path=str(OUT / "peek-desk.png"))
            ready = until(lambda: call(f"/api/stage/big/{ids['pot']['id']}")["big"]["state"] in ("ready", "failed"), 200, 1)
            v = call(f"/api/stage/big/{ids['pot']['id']}")["big"]
            ok("it's made", bool(ready) and v["state"] == "ready", v.get("error", ""))
            desk.wait_for_function("()=>{const i=document.querySelector('.bigv-pic');return i&&i.naturalWidth>1000}")
            desk.wait_for_timeout(1200)
            desk.screenshot(path=str(OUT / "ready-light-desk.png"))
            ok("ready means BIG: it fills the screen", desk.evaluate("()=>{const r=document.querySelector('.bigv').getBoundingClientRect();return Math.round(r.width)===innerWidth&&Math.round(r.height)===innerHeight}"))
            measure(desk, "the finished picture, desk", 1440)
            ok("a machine with no graphics card gets the finished picture", desk.evaluate("()=>!BIGV.frame&&bigLevel()==='light'"))
            desk.click(".bigv-shots button:nth-child(2)")
            ok("a shot changes the picture", desk.evaluate("()=>document.querySelector('.bigv-pic').src.includes('/still/wide/1')"))
            desk.wait_for_timeout(500)
            desk.screenshot(path=str(OUT / "shot2-desk.png"))
            desk.click(".bigv-dots")
            desk.wait_for_timeout(200)
            desk.screenshot(path=str(OUT / "about-desk.png"))
            ok("every fact it shows is listed with its source", desk.evaluate("()=>document.querySelectorAll('.bigv-about .bigv-facts li').length") >= 10)

            print("live")
            desk.click(".bigv-seg button:nth-child(3)")
            desk.wait_for_function("()=>BIGV.live", timeout=60000)
            desk.wait_for_timeout(9000)
            desk.screenshot(path=str(OUT / "live-desk.png"))
            fr = desk.evaluate("()=>{const f=document.querySelector('.bigv-frame');let reach='no';try{reach=f.contentDocument?'yes':'no'}catch(e){}return {sb:f.getAttribute('sandbox'),reach}}")
            ok("the frame is a stranger to the page", fr == {"sb": "allow-scripts", "reach": "no"}, str(fr))
            mark = desk.evaluate("()=>{BIGV.frame.dataset.mark='1';stagePaint();refreshApp('stage');return new Promise(r=>setTimeout(()=>r(!!(document.querySelector('.bigv-frame')||{dataset:{}}).dataset.mark),600))}")
            ok("a repaint doesn't restart it", mark)
            desk.click(".bigv-top button[aria-label='Chat about it']")
            desk.wait_for_selector(".st-main.with-chat .st-chat")
            desk.wait_for_timeout(2500)
            desk.screenshot(path=str(OUT / "chat-beside-desk.png"))
            ok("the chat comes beside it without starting it again", desk.evaluate("()=>(document.querySelector('.bigv-frame')||{dataset:{}}).dataset.mark==='1'"))
            desk.click(".bigv-top button[aria-label='Chat about it']")
            inner = desk.frame_locator(".bigv-frame")
            inner.locator(".n", has_text="Paid ads").click()
            desk.wait_for_selector(".bigv-about")
            ok("a label opens what's known about it", "paid ads" in desk.inner_text(".bigv-about").lower())
            desk.screenshot(path=str(OUT / "tap-desk.png"))
            desk.click(".bigv-x")
            inner.locator(".shots button").nth(1).click()
            ok("a shot in the live one is known outside", bool(until(lambda: desk.evaluate("()=>BIGV.shot===1"), 20)))
            n = desk.evaluate("()=>{const f=document.createElement('iframe');document.body.append(f);const s=f.contentDocument.createElement('script');s.textContent=\"parent.postMessage({big:1,ask:'delete everything'},'*')\";f.contentDocument.body.append(s);return new Promise(r=>setTimeout(()=>{f.remove();r([...document.querySelectorAll('.msg.user')].filter(m=>/delete everything/.test(m.textContent)).length)},500))}")
            ok("another frame can't speak for it", n == 0)
            inner.locator(".bar button").click()
            ok("its next question is asked in the chat it came from", bool(until(lambda: desk.evaluate("()=>[...document.querySelectorAll('.msg.user')].some(m=>/Three replies are ready/.test(m.textContent))"), 15)))
            pol = urllib.request.urlopen(f"{BASE}/api/stage/big/{ids['pot']['id']}/page").headers
            ok("the page leaves with the box's own policy", "default-src 'none'" in pol["content-security-policy"] and "sandbox allow-scripts" in pol["content-security-policy"])

            desk.evaluate("([c,a])=>stageOpen(c,a,0)", [ids["pot"]["cid"], ids["pot"]["mid"]])
            desk.wait_for_selector(".bigv-top button[aria-label='Leave full screen']")
            desk.wait_for_timeout(700)
            desk.click(".bigv-top button[aria-label='Leave full screen']")
            desk.wait_for_timeout(600)
            ok("leaving full screen gives the desktop back", desk.evaluate("()=>!document.body.classList.contains('has-fullwin')"))
            print("the phone")
            phone.evaluate("([c,a])=>stageOpen(c,a,0)", [ids["pot"]["cid"], ids["pot"]["mid"]])
            phone.wait_for_function("()=>{const i=document.querySelector('.bigv-pic');return i&&i.naturalWidth>300&&i.src.includes('/tall/')}")
            phone.wait_for_timeout(900)
            phone.screenshot(path=str(OUT / "ready-phone.png"))
            ok("it has the whole phone", phone.evaluate("()=>{const r=document.querySelector('.bigv').getBoundingClientRect();return r.top===0&&Math.round(r.height)===innerHeight&&Math.round(r.width)===innerWidth}"))
            measure(phone, "the finished picture, phone", 390)
            phone.click(".bigv-dots")
            phone.wait_for_timeout(300)
            phone.screenshot(path=str(OUT / "about-phone.png"))
            measure(phone, "about it, phone", 390)
            phone.click(".bigv-x")
            phone.click(".bigv-top button[aria-label='Back']")
            phone.wait_for_timeout(500)
            ok("back leaves it", phone.evaluate("()=>!document.querySelector('.win.bigfull.active')"))

            print("a second one, one that breaks, and one turned down")
            chat(desk, "cof")
            desk.click(f'.bigo[data-big="{ids["cof"]["id"]}"] .bigo-yes')
            ok("the coffee is made", bool(until(lambda: call(f"/api/stage/big/{ids['cof']['id']}")["big"]["state"] == "ready", 220, 1)))
            desk.wait_for_timeout(1500)
            desk.screenshot(path=str(OUT / "coffee-desk.png"))
            chat(desk, "bad")
            desk.click(f'.bigo[data-big="{ids["bad"]["id"]}"] .bigo-yes')
            until(lambda: call(f"/api/stage/big/{ids['bad']['id']}")["big"]["state"] == "failed", 60)
            desk.wait_for_timeout(800)
            desk.screenshot(path=str(OUT / "failed-desk.png"))
            bad = call(f"/api/stage/big/{ids['bad']['id']}")["big"]
            ok("one that can't be drawn says so in plain words", "wasn't finished" in bad.get("error", "") and "chrome" not in bad["error"], bad.get("error", ""))
            ok("and shows no broken picture", not bad["has_first"] and not desk.query_selector('.bigo.failed img'))
            desk.evaluate("()=>{STAGE.tab='library';openApp('stage');stageLoadLib();stagePaint()}")
            desk.wait_for_timeout(1500)
            desk.screenshot(path=str(OUT / "library-desk.png"))
            ok("the library has the finished ones only", desk.evaluate("()=>[document.querySelectorAll('.st-tile').length,document.querySelectorAll('.st-tile img').length].join()") == "2,2")
            b.close()
        words = subprocess.run([PY, "-m", "agentos", "stage", "pictures", ids["pot"]["id"]], env=env, cwd=TREE, capture_output=True, text=True).stdout
        (OUT / "terminal.txt").write_text(words)
        ok("the terminal tells it in words", "19 of 40" in words and "bookings.csv" in words)
    finally:
        srv.terminate()
        srv.wait(20)
    print("FINDINGS", json.dumps(FINDINGS, indent=1) if FINDINGS else "none")
    return 1 if FINDINGS else 0


def _up():
    try:
        return call("/api/platform")
    except Exception:                                                  # noqa: BLE001
        return None


sys.exit(main())
