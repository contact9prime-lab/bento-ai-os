"""The Towns sheet (24th-towns.js, townkit.py), driven in a real browser on a real server.

    python packaging/dev/towns/run.py --out DIR [--part shelf|look|phone]     (from a frozen copy)

A throwaway home gets the same small company as town-game. shelf: every ready-made town is opened
and drawn, the way back is exact, one is kept, saved as a file and added again. look: a part and a
colour are changed and seen, then the place's own look comes back; Play starts in an opened town.
phone: the sheet and the tour by touch.
tour: every stop, with two pieces of work put in the database. skins: a look keeps what is built, is
kept, checked for publishing, and one is got from the stand-in registry (registry-reel/hub.py). Every state is a picture. BAD lines are failures."""
import argparse
import json
import os
import subprocess
import sys
import tempfile
import time
import urllib.request
from pathlib import Path

ap = argparse.ArgumentParser()
ap.add_argument("--out", required=True)
ap.add_argument("--port", type=int, default=8751)
ap.add_argument("--part", default="shelf", choices=["shelf", "look", "phone", "tour", "skins"])
ap.add_argument("--quality", default="high")
ap.add_argument("--only", default="", help="shelf: these towns, comma separated")
a = ap.parse_args()
OUT = Path(a.out).resolve()
OUT.mkdir(parents=True, exist_ok=True)
B = f"http://127.0.0.1:{a.port}"
SEED = Path(__file__).resolve().parents[1] / "town-game" / "run.py"
BAD = []


def check(ok, what):
    print(("ok   " if ok else "BAD  ") + what, flush=True)
    if not ok:
        BAD.append(what)


def get(path):
    return json.load(urllib.request.urlopen(B + path, timeout=30))


def work(plain):
    """Two pieces of work as the fabric writes them: one running, one asking the person."""
    rooms = [r for r in plain["rooms"] if r["kind"] == "dept" and r["members"]]
    rows = [(f"tour{i}", "delegate", r["members"][0], t, st, time.time() - 40) for i, (r, st, t) in
            enumerate([(rooms[0], "running", "Draw the launch poster in two sizes"), (rooms[1], "parked", "Send the offer to the bakery")])]
    # the database is encrypted on disk, so it is Bento's own store that writes them
    subprocess.run([os.environ.get("BENTO_PY", sys.executable), "-c", "import json,sys\nfrom agentos import config\nfrom agentos.memory import Store\n"
                    "db=Store(config.DB_PATH).db\ndb.executemany('INSERT INTO fabric_runs (id,kind,ref,input,status,started_at) VALUES (?,?,?,?,?,?)',"
                    "json.loads(sys.argv[1]))\ndb.commit()", json.dumps(rows)], cwd=ROOT, check=True,
                   env={**os.environ, "AGENTOS_HOME": str(HOME), "HOME": str(HOME), "AGENTOS_VAULT_KEYRING": "0", "PYTHONPATH": str(ROOT)})


def main():
    from playwright.sync_api import sync_playwright
    for _ in range(90):
        try:
            get("/api/office")
            break
        except Exception:
            time.sleep(.5)
    with sync_playwright() as pw:
        b = pw.chromium.launch(executable_path=os.environ.get("BENTO_CHROME") or None, args=["--use-gl=angle", "--use-angle=swiftshader", "--enable-unsafe-swiftshader",
                                     "--ignore-gpu-blocklist"])

        def page(phone=False):
            c = b.new_context(accept_downloads=True, **(
                dict(viewport={"width": 390, "height": 844}, device_scale_factor=2, is_mobile=True, has_touch=True)
                if phone else dict(viewport={"width": 1440, "height": 900})))
            keep = {"immersive": "1", "immersive.scene": "island", "immersive.town": "1", "theme.chosen": "1", "town.sound": "0",
                    "island.hour": "10", "island.weather": "clear", "world.quality": a.quality, "phone.shell": "0"}
            c.add_init_script("(()=>{const o=%s;for(const k in o)localStorage.setItem(k,o[k])})()" % json.dumps(keep))
            p = c.new_page()
            p.on("pageerror", lambda e: check(False, f"page error: {e}"))
            p.goto(B + "/", timeout=30000)
            p.wait_for_function("()=>window.OF3&&OF3.scene&&ISL.water&&document.querySelector('.tg-go[data-tg=towns]')", timeout=45000)
            p.wait_for_timeout(600)
            return p

        def shot(p, name):
            p.evaluate("()=>document.querySelectorAll('#pops .toast,#toasts .toast').forEach(t=>t.remove())")
            p.screenshot(path=str(OUT / f"{name}.png"))

        def settled(p, name=None):
            p.wait_for_function("(n)=>TW.el&&!TW.busy&&(!n||TW.said.includes(n))", arg=name, timeout=30000)
            p.wait_for_timeout(1500)
        p = page(a.part == "phone")
        plain = get("/api/office")
        if a.part == "phone":           # a small screen: one button for all of them, no names over the halls
            check(p.evaluate("()=>![...document.querySelectorAll('.of3-card,.tg-go')].some(e=>e.offsetParent)&&document.querySelector('.tq-more').offsetWidth>=44"), "a phone shows the town, not its labels")
            shot(p, "7-phone-quiet")
            p.tap(".tq-more")
        p.click(".tg-go[data-tg=towns]")
        p.wait_for_selector(".tw-card")
        if a.part == "shelf":
            shot(p, "1-sheet")
            rows = [t for t in get("/api/office/towns")["towns"] if not a.only or t["id"] in a.only.split(",")]
            for t in rows:
                p.click(f".tw-card[data-town={t['id']}] .pri")
                settled(p, t["name"])
                v = get("/api/office")
                check(v["office"]["island"]["look"] == t["place"]["look"] and len(v["town"]["items"]) == t["pieces"], f"{t['name']} stands")
                try:            # the rebuild waits for the window to settle, and this machine draws slowly
                    p.wait_for_function("()=>ISL.SET.roof===OFFICE.view.office.island.look.roof&&ISL.set===OFFICE.view.office.island.setting&&(TG.build?TG.build.items.length:0)===OFFICE.view.town.items.length"
                                        "&&!!OF3.sig&&(!OFFICE.view.town.items.length||OF3.sig.includes('rev'+OFFICE.view.town.rev))", timeout=20000)
                    p.wait_for_timeout(1200)
                    check(True, "and is what is drawn")
                except Exception:
                    check(False, "and is what is drawn")
                check(v["office"]["departments"] == plain["office"]["departments"], "the departments are as they were")
                shot(p, "2-" + t["id"])
            p.fill(".tw-name", "Our <b>bay</b>")
            p.click("text=Keep this one")
            settled(p, "is kept")
            check(p.evaluate("()=>!document.querySelector('.tw-card b b')&&TW.shelf.towns.some(t=>t.from==='mine')"), "kept, its name as plain text")
            with p.expect_download() as d:
                p.click("h3:text('Yours') + ul a")
            f = Path(tempfile.mkdtemp()) / "t.json"
            d.value.save_as(f)
            check("Design" not in f.read_text() and '"rooms"' not in f.read_text(), "no department's name in the file")
            p.set_input_files(".tw input[type=file]", str(f))
            settled(p, "is here")
            check(sum(t["from"] == "file" for t in get("/api/office/towns")["towns"]) == 1, "a town from a file is on the shelf")
            shot(p, "3-yours")
            p.click("text=Put back the one before")
            settled(p, "is back")
            v = get("/api/office")
            check(v["office"]["island"] == plain["office"]["island"] and v["town"]["items"] == plain["town"]["items"], "the way back is exact")
            shot(p, "4-back")
        if a.part == "look":
            p.click(".tw-tab:text('How it looks')")
            p.select_option("#tw-landmark", "windmill")
            settled(p)
            p.evaluate("()=>{const i=document.getElementById('tw-c-roof');i.value='#2f6f9f';i.dispatchEvent(new Event('change'))}")
            settled(p)
            check(get("/api/office")["office"]["island"]["look"] == {"mark": "windmill", "roof": "#2f6f9f"}, "a part and a colour are kept")
            shot(p, "5-look")
            p.fill(".tw-name", "a snowed-in winter village")
            p.click("text=Design it")
            settled(p, "matched")
            shot(p, "6-described")
            p.click(".tw-keep >> text=Undo")
            settled(p)
            check(get("/api/office")["office"]["island"]["look"] == {"mark": "windmill", "roof": "#2f6f9f"}, "Undo puts the look back")
            p.click("text=All back to")
            settled(p)
            check("look" not in get("/api/office")["office"]["island"], "the place's own look is back")
            p.click(".tw-tab:text('Towns')")
            p.click(".tw-card[data-town=frostlight] .pri")
            settled(p, "Frostlight")
            p.keyboard.press("Escape")
            check(p.evaluate("()=>!TW.el"), "Escape closes it")
            p.click(".tg-go[data-tg=play]")
            p.wait_for_function("()=>TG.on&&TGU.el")
            p.wait_for_timeout(2500)
            r = p.evaluate("()=>({age:TG.G.age,units:TG.G.units.length,items:TG.G.items.length})")
            check(r["age"] == 2 and r["units"] > 3, f"it is a game too: {r}")
            shot(p, "7-play")
        if a.part == "phone":
            shot(p, "8-phone")
            small = p.evaluate("()=>[...document.querySelectorAll('.tw button,.tw a,.tw select,.tw input')].filter(e=>e.offsetParent).map(e=>{const r=e.getBoundingClientRect();"
                               "return [r.width,r.height,r.right,e.textContent||e.id]}).filter(r=>r[0]<43.5||r[1]<43.5||r[2]>390.5)")
            check(not small, f"every control is 44px and on the screen: {small[:4]}")
            p.tap(".tw-card[data-town=blossom-vale] .pri")
            settled(p, "Blossom Vale")
            shot(p, "9-phone-open")
            p.tap(".tw-tab:text('How it looks')")
            p.wait_for_timeout(400)
            check(p.evaluate("()=>getComputedStyle(document.querySelector('.tw-row label')).color==='rgb(238, 240, 255)'"), "its labels can be read")
            check(p.evaluate("()=>document.documentElement.scrollWidth<=390"), "nothing runs off the side")
            shot(p, "10-phone-look")
            p.tap(".tw [aria-label=Close]")
            p.tap(".tq-more")
            p.tap(".tg-go[data-tg=tour]")
            p.wait_for_selector(".tt-say p")
            p.tap(".tt [data-k=next]")
            p.wait_for_timeout(1800)
            small = p.evaluate("()=>[...document.querySelectorAll('.tt button')].map(e=>{const r=e.getBoundingClientRect();return [r.width,r.height,r.right,e.textContent]}).filter(r=>r[0]<43.5||r[1]<43.5||r[2]>390.5)")
            check(not small, f"the tour's buttons are 44px and on the screen: {small[:4]}")
            shot(p, "11-phone-tour")
        if a.part == "tour":
            work(plain)
            p.click(".tg-go[data-tg=tour]")
            p.wait_for_selector(".tt-say p")
            p.click(".tt [data-k=play]")
            n = p.evaluate("()=>TT.stops.length")
            said, views = [], []
            for i in range(n):
                p.wait_for_function("(i)=>TT.i===i&&!OF3.anim", arg=i, timeout=20000)
                p.wait_for_timeout(700)
                said.append(p.inner_text(".tt-say"))
                views.append(p.evaluate("()=>[OF3.view.x,OF3.view.z,OF3.view.h].map(v=>+v.toFixed(2)).join()"))
                if i < 4:
                    shot(p, f"12-tour-{i}")
                    r = p.evaluate("()=>{const s=TT.stops[TT.i],c=document.querySelector('.tt').getBoundingClientRect();if(!s.room)return true;"
                                   "const m=OFFICE.L.rooms.find(q=>q.name===s.room),q=of3Project(of3W(m.cx,m.cy,OF3_SLAB)),b=OF3.cv.getBoundingClientRect();return q.y*b.height/OF3.ch+b.top<c.top&&q.x>0&&q.x<OF3.cw}")
                    check(r, f"stop {i + 1}: the room is in the picture, over the card")
                if i < n - 1:
                    p.click(".tt [data-k=next]")
            check(any("is working on: Draw the launch" in s for s in said[2:4]), "work that is running is said, and comes first")
            check(any("Waiting for you: Send the" in s for s in said), "work that waits for the person is said")
            check(any("Nothing is running here" in s for s in said), "a quiet room is said to be quiet")
            check(len(set(views)) == n, "the camera goes to every room")
            p.click(".tt [data-k=next]")
            check(p.evaluate("()=>!TT.on&&!document.querySelector('.tt')&&!OF3.userMoved"), "Finish ends it and the whole town is back")
            p.click(".tg-go[data-tg=tour]")
            p.wait_for_selector(".tt-say p")
            p.wait_for_function("()=>TT.i===1", timeout=25000)
            check(True, "it moves on by itself")
            p.keyboard.press("Escape")
            check(p.evaluate("()=>!TT.on"), "Escape ends it")
        if a.part == "skins":
            p.click(".tw-card[data-town=rosewall] .pri")
            settled(p, "Rosewall")
            built = get("/api/office")["town"]["items"]
            p.click("[aria-label='Just the look of Frostlight']")
            settled(p, "looks like Frostlight")
            v = get("/api/office")
            check(v["town"]["items"] == built and v["office"]["island"]["setting"] == "forest", "only the look changed")
            p.wait_for_timeout(2500)
            shot(p, "13-look-kept-buildings")
            p.fill(".tw-name", "Our winter")
            p.click("text=Keep only its look")
            settled(p, "is kept")
            t = next(t for t in get("/api/office/towns")["towns"] if t["from"] == "mine")
            check(t["skin"] and not t["pieces"], "kept as a look")
            shot(p, "14-yours")
            p.click("text=Find more in the registry")
            p.wait_for_selector(".reg-kinds button[data-k=town].on", timeout=15000)
            p.wait_for_selector("text=Mint Harbour", timeout=15000)
            shot(p, "15-registry")
            p.evaluate("()=>{const c=[...document.querySelectorAll('.reg-card,.reg-row,[data-ref],.reg *')].filter(e=>/Mint Harbour/.test(e.textContent)&&e.querySelector('button')).pop();c.querySelector('button').click()}")
            p.wait_for_selector("#reg-inst", timeout=25000)
            p.locator("#reg-inst").scroll_into_view_if_needed()
            p.wait_for_timeout(500)
            shot(p, "16-get")
            p.click("#reg-inst")
            p.wait_for_selector("#reg-town-open", timeout=15000)
            check(get("/api/office")["office"]["island"]["setting"] == "forest", "getting one opens nothing")
            p.click("#reg-town-open")
            p.wait_for_function("()=>TW.el&&TW.said.includes('Mint Harbour')", timeout=30000)
            p.wait_for_timeout(5000)
            v = get("/api/office")
            check(v["town"]["items"] == built and v["office"]["island"]["look"]["roof"] == "#4fb79a", "worn: its roofs, our buildings")
            shot(p, "17-worn")
        b.close()


HOME = OUT / f"home-{a.part}-{int(time.time())}"
HOME.mkdir(parents=True)
(HOME / "config.json").write_text(json.dumps({"agent_name": "Bento", "port": a.port, "setup_complete": True, "default_model": "ollama/x",
                                              "selfcheck": {"on": False}, "office": {"departments": []}}))
ROOT = Path(__file__).resolve().parents[3]
SRV = subprocess.Popen([os.environ.get("BENTO_PY", sys.executable), str(SEED), "--serve", "--out", str(OUT), "--port", str(a.port)],
                       cwd=ROOT, stdout=open(OUT / f"server-{a.part}.log", "w"), stderr=subprocess.STDOUT,
                       env={**os.environ, "AGENTOS_HOME": str(HOME), "HOME": str(HOME), "AGENTOS_VAULT_KEYRING": "0",
                            "AGENTOS_NO_ACCOUNT_STEP": "1", "PYTHONPATH": str(ROOT),
                            **({"AGENTOS_REGISTRY_BASE": f"http://127.0.0.1:{a.port + 100}"} if a.part == "skins" else {})})
HUB = subprocess.Popen([os.environ.get("BENTO_PY", sys.executable), str(ROOT / "packaging/dev/registry-reel/hub.py"), str(a.port + 100)],
                       cwd=ROOT, stdout=open(OUT / "hub.log", "w"), stderr=subprocess.STDOUT, env={**os.environ, "PYTHONPATH": str(ROOT)}) if a.part == "skins" else None
try:
    main()
finally:
    SRV.terminate()
    if HUB:
        HUB.terminate()
    SRV.wait(20)
print("FINDINGS", BAD)
sys.exit(1 if BAD else 0)
