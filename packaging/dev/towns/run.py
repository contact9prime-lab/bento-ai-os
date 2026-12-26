"""The Towns sheet (24th-towns.js, townkit.py), driven in a real browser on a real server.

    python packaging/dev/towns/run.py --out DIR [--part shelf|look|phone]     (from a frozen copy)

A throwaway home gets the same small company as town-game. shelf: every ready-made town is opened
and drawn, the way back is exact, one is kept, saved as a file and added again. look: a part and a
colour are changed and seen, then the place's own look comes back; Play starts in an opened town.
phone: the sheet by touch. Every state is a picture. BAD lines are failures."""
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
ap.add_argument("--part", default="shelf", choices=["shelf", "look", "phone"])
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
                    p.wait_for_function("()=>ISL.SET.roof===OFFICE.view.office.island.look.roof&&TG.build&&TG.build.items.length===OFFICE.view.town.items.length"
                                        "&&!!OF3.sig&&OF3.sig.includes('rev'+OFFICE.view.town.rev)", timeout=20000)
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
        b.close()


HOME = OUT / f"home-{a.part}-{int(time.time())}"
HOME.mkdir(parents=True)
(HOME / "config.json").write_text(json.dumps({"agent_name": "Bento", "port": a.port, "setup_complete": True, "default_model": "ollama/x",
                                              "selfcheck": {"on": False}, "office": {"departments": []}}))
ROOT = Path(__file__).resolve().parents[3]
SRV = subprocess.Popen([os.environ.get("BENTO_PY", sys.executable), str(SEED), "--serve", "--out", str(OUT), "--port", str(a.port)],
                       cwd=ROOT, stdout=open(OUT / f"server-{a.part}.log", "w"), stderr=subprocess.STDOUT,
                       env={**os.environ, "AGENTOS_HOME": str(HOME), "HOME": str(HOME), "AGENTOS_VAULT_KEYRING": "0",
                            "AGENTOS_NO_ACCOUNT_STEP": "1", "PYTHONPATH": str(ROOT)})
try:
    main()
finally:
    SRV.terminate()
    SRV.wait(20)
print("FINDINGS", BAD)
sys.exit(1 if BAD else 0)
