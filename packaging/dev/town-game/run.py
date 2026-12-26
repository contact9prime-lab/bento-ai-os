"""The Town's game, its editor and its off-duty agents, driven in a real browser on a real server.

    python packaging/dev/town-game/run.py --out DIR [--part play|edit|rest]     (from a frozen copy)

A throwaway home gets a small company through company.apply. Then: a town is played from a camp by
pagebot.js with the page's own rules, left, and read back from the server; pieces are placed, moved,
turned and undone with the mouse; a department is dragged somewhere else; agents with nothing to do
come out and one is called in to work. Every state is a picture. BAD lines are failures.

`world.quality=high` asks for the full look, which a machine without a graphics card draws at about
one frame a second: --part splits the run so each takes about a minute."""
import argparse
import json
import os
import subprocess
import sys
import time
import urllib.request
from pathlib import Path

ap = argparse.ArgumentParser()
ap.add_argument("--out", required=True)
ap.add_argument("--port", type=int, default=8741)
ap.add_argument("--part", default="play", choices=["play", "edit", "rest"])
ap.add_argument("--quality", default="high")
ap.add_argument("--serve", action="store_true", help=argparse.SUPPRESS)
a = ap.parse_args()
OUT = Path(a.out).resolve()
B = f"http://127.0.0.1:{a.port}"
BAD = []
BOT = (Path(__file__).parent / "pagebot.js").read_text()

if a.serve:
    from agentos import company, config, fabric
    from agentos.memory import Store
    cfg, st = config.load_config(), Store(config.DB_PATH)
    fabric.seed_builtins(cfg, st)
    who = lambda n, t: {"name": n, "title": t, "soul": t, "tools": []}      # noqa: E731
    plan = company.normalize({"name": "Harbour Studio", "about": "A small design studio", "departments": [
        {"name": "Design", "color": "violet", "people": [who("iris", "Lead designer"), who("otto", "Illustrator")]},
        {"name": "Sales", "color": "amber", "people": [who("bo", "Head of sales"), who("nora", "Accounts")]},
        {"name": "Research", "color": "sky", "people": [who("dana", "Researcher"), who("finn", "Analyst")]},
        {"name": "Support", "color": "rose", "people": [who("mila", "Support lead")]}]})[0]
    company.apply(cfg, st, plan)
    config.save_config(cfg)
    sys.argv = ["bento", "serve", "--port", str(a.port), "--no-browser", "--if-running", "fail"]
    from agentos.__main__ import main as serve
    serve()
    sys.exit()

OUT.mkdir(parents=True, exist_ok=True)


def check(ok, what):
    print(("ok   " if ok else "BAD  ") + what, flush=True)
    if not ok:
        BAD.append(what)


def town():
    return json.load(urllib.request.urlopen(B + "/api/office", timeout=30))["town"]


def main():
    from playwright.sync_api import sync_playwright
    for _ in range(90):
        try:
            town()
            break
        except Exception:
            time.sleep(.5)
    with sync_playwright() as pw:
        b = pw.chromium.launch(args=["--use-gl=angle", "--use-angle=swiftshader", "--enable-unsafe-swiftshader",
                                     "--ignore-gpu-blocklist"])

        def page(phone=False, **ls):
            c = b.new_context(**(dict(viewport={"width": 390, "height": 844}, device_scale_factor=2, is_mobile=True,
                                      has_touch=True) if phone else dict(viewport={"width": 1440, "height": 900})))
            keep = {"immersive": "1", "immersive.scene": "island", "immersive.town": "1", "theme.chosen": "1",
                    "town.sound": "0", "island.hour": "10", "world.quality": a.quality, "phone.shell": "0", **ls}
            c.add_init_script("(()=>{const o=%s;for(const k in o)localStorage.setItem(k,o[k])})()" % json.dumps(keep))
            p = c.new_page()
            p.on("pageerror", lambda e: check(False, f"page error: {e}"))
            p.goto(B + "/", timeout=30000)
            p.wait_for_function("()=>window.OF3&&OF3.scene&&ISL.water", timeout=45000)
            p.wait_for_timeout(600)
            return p

        def shot(p, name):
            p.evaluate("()=>document.querySelectorAll('#pops .toast,#toasts .toast').forEach(t=>t.remove())")
            p.screenshot(path=str(OUT / f"{name}.png"))
        small = ("()=>[...document.querySelectorAll('.tg button,.tg select,.tg input')].filter(e=>e.offsetParent).map(e=>{"
                 "const r=e.getBoundingClientRect();return [r.width,r.height,r.right,(e.getAttribute('aria-label')||e.textContent)]})"
                 ".filter(r=>r[0]<43.5||r[1]<43.5)")

        if a.part == "play":
            p = page()
            p.click(".tg-go[data-tg=play]")
            p.wait_for_function("()=>TG.on&&TGU.el")
            p.wait_for_timeout(1200)
            check(p.evaluate("()=>TG.G.units.length===4&&TG.G.items[0].t==='hall'&&TG.G.age===0"), "a camp: a tent and four people")
            check(p.evaluate("()=>getComputedStyle(document.querySelector('#omnibar')).visibility==='hidden'"), "the prompt bar steps aside")
            shot(p, "1-camp")
            # held for a second while the stores change: the press must still count
            p.evaluate("()=>{TG.hold2=setInterval(()=>{TG.G.stock.food+=4},60)}")
            p.mouse.move(*p.evaluate("()=>{const r=document.querySelector('.tg-job:nth-child(3) .tg-b:last-child').getBoundingClientRect();return [r.x+r.width/2,r.y+r.height/2]}"))
            p.mouse.down()
            p.wait_for_timeout(1000)
            p.mouse.up()
            p.evaluate("()=>clearInterval(TG.hold2)")
            p.wait_for_timeout(300)
            check(p.evaluate("()=>tgJobs(TG.G).wood===1"), "＋ beside Wood sends somebody")
            r = p.evaluate(BOT, {"min": 5, "until": "G.raid&&G.units.filter(u=>u.k==='r').some(u=>u.st==='fight')"})
            p.evaluate("()=>{const h=tgHall(TG.G);tgLook(h.x,h.z,4.8);TG.paused=true}")
            p.wait_for_timeout(900)
            p.evaluate("()=>{TG.paused=false;tgHudPaint(true)}")
            shot(p, "2-raid")
            check(r["age"] >= 1 and r["people"] > 8, f"it grew: {r}")
            r = p.evaluate(BOT, {"min": 9, "until": "G.age>=3&&G.items.length>27"})
            check(r["age"] == 3, f"a city: {r}")
            p.evaluate("()=>{const h=tgHall(TG.G);tgLook(h.x,h.z,6);TG.G.clock=9}")
            p.wait_for_timeout(1500)
            shot(p, "3-city")
            cost = p.evaluate("()=>{let t=performance.now();for(let i=0;i<60;i++)tgFrame(t+=16);return (performance.now()-TGU.last+960)/60}")
            n = p.evaluate("()=>TG.G.items.length")
            p.click(".tg-done")
            p.wait_for_function("()=>!TG.on&&OFFICE.view.town.rev>0")
            p.wait_for_timeout(1800)
            t = town()
            check(len(t["items"]) == n and t["game"]["age"] == 3, f"what was left is kept: {len(t['items'])} pieces, {t['game']['age']}")
            check(p.evaluate("()=>!document.querySelector('.tg')&&!document.body.classList.contains('tg-on')"), "and the desktop is back")
            shot(p, "4-left")
            print("     script time per frame while playing, ms:", round(cost, 2))
        elif a.part == "edit":
            # driven in the light look: without a graphics card each click waits for a slow frame
            p = page(**{"world.quality": "low"})
            p.click(".tg-go[data-tg=edit]")
            p.wait_for_function("()=>TG.on&&TGU.el")
            p.wait_for_timeout(900)
            at = lambda x, z: p.evaluate("([x,z])=>{const s=tgScreen(TG.o[0]+x,ISL.top,TG.o[1]+z);return [s.x,s.y]}", [x, z])  # noqa: E731
            p.wait_for_function("()=>!OF3.anim")
            free = lambda t: p.evaluate("""t=>{for(let i=0;i<900;i++){const a=i*2.4,r=i*.012,x=TG.o[0]+Math.cos(a)*r,z=TG.o[1]+Math.sin(a)*r,s=tgScreen(x,ISL.top,z);
                if(s.y<640&&s.y>150&&s.x>200&&s.x<1200&&[[0,0],[.1,0],[-.1,0],[0,.1],[0,-.1]].every(o=>!tgFits(TG.G,TG.W,t,x+o[0],z+o[1],Math.PI/4)))return [s.x,s.y]}}""", t)      # noqa: E731

            def put(tab, t):
                if not p.locator(f"[data-piece={t}]").count():
                    p.locator(".tg-tabs .tab", has_text=tab).click()
                p.click(f"[data-piece={t}]")
                xy = free(t)
                p.mouse.move(*xy)
                p.mouse.click(*xy)
                p.wait_for_timeout(120)
                p.keyboard.press("Escape")
            for tab, t in (("Homes", "house"), ("Homes", "inn"), ("Work", "mill"), ("Pretty", "fountain"), ("Homes", "house")):
                put(tab, t)
            got = p.evaluate("()=>TG.G.items.map(i=>i.t).join()")
            check(got == "house,inn,mill,fountain,house", f"five pieces placed with the mouse: {got}")
            i = p.evaluate("()=>{const i=TG.G.items[2],s=tgScreen(i.x,ISL.top,i.z);return [s.x,s.y,i.x,i.z,i.r]}")
            p.mouse.click(i[0], i[1])
            p.keyboard.press("r")
            check(p.evaluate("()=>TG.G.items[2].r") != i[4], "R turns the chosen piece")
            dest = free("mill")
            p.mouse.move(i[0], i[1])
            p.mouse.down()
            for k in range(1, 9):
                p.mouse.move(i[0] + (dest[0] - i[0]) * k / 8, i[1] + (dest[1] - i[1]) * k / 8)
            p.mouse.up()
            check(p.evaluate("()=>TG.G.items[2].x") != i[2], "dragging moves it")
            p.keyboard.press("Control+z")
            p.wait_for_timeout(500)
            check(abs(p.evaluate("()=>TG.G.items.find(i=>i.t==='mill').x") - i[2]) < .02, "Ctrl+Z puts it back")
            p.locator(".tg-tabs .tab", has_text="Shape").click()
            for tool, (x0, z0), (x1, z1) in (("water", (2.6, -1.2), (3.6, -2.6)), ("path", (-1, 1.5), (1.5, -1))):
                p.click(f"[data-tool={tool}]")
                s, e = at(x0, z0), at(x1, z1)
                p.mouse.move(*s)
                p.mouse.down()
                for k in range(1, 9):
                    p.mouse.move(s[0] + (e[0] - s[0]) * k / 8, s[1] + (e[1] - s[1]) * k / 8)
                p.mouse.up()
                p.wait_for_timeout(700)
            p.keyboard.press("Escape")
            check(p.evaluate("()=>TG.town.land.length>0&&TG.town.paths.length>0"), "a pond is dug and a path is laid")
            p.wait_for_timeout(700)
            # a whole district, dragged away from the ring
            r = p.evaluate("()=>{const r=OFFICE.L.rooms.find(r=>r.name==='Support');tgLook(r.cx/OF3_U,r.cy/OF3_U,9);const s=tgScreen(r.cx/OF3_U,ISL.top,r.cy/OF3_U);return [s.x,s.y,r.cx,r.cy]}")
            p.mouse.click(r[0], r[1])
            to = p.evaluate("""()=>{const r=OFFICE.L.rooms.find(r=>r.name==='Support');for(let k=60;k<240;k+=20)for(const s of [-1,1]){const x=r.cx+s*k,z=r.cy-s*k*.3;
                if(!tgRoomWhy(r,x/OF3_U,z/OF3_U)){const q=tgScreen(x/OF3_U,ISL.top,z/OF3_U);return [q.x,q.y]}}}""")
            p.mouse.move(r[0], r[1])
            p.mouse.down()
            for k in range(1, 9):
                p.mouse.move(r[0] + (to[0] - r[0]) * k / 8, r[1] + (to[1] - r[1]) * k / 8)
            p.mouse.up()
            p.wait_for_timeout(900)
            check(p.evaluate("()=>OFFICE.L.rooms.find(r=>r.name==='Support').cx") != r[2], "a department moves with its houses")
            p.click(".tg-done")
            p.wait_for_function("()=>!TG.on")
            p.wait_for_timeout(1500)
            t = town()
            check(len(t["items"]) == 5 and "dept:Support" in t["rooms"], "the edited town is kept")
            # the same town a second time, and put back
            p.click(".tg-go[data-tg=edit]")
            p.wait_for_function("()=>TG.on&&TGU.el")
            p.wait_for_timeout(500)
            p.evaluate("()=>{TG.G.items.slice().forEach(i=>{tgRaze(TG.G,i);tgItemOff(i)})}")
            p.click(".tg-more")
            p.locator(".tg-menu .tg-b", has_text="Put it back").click()
            p.click(".dlg-ok")
            p.wait_for_function("()=>!TG.on")
            p.wait_for_timeout(600)
            check(len(town()["items"]) == 5, "Put it back leaves the town as it was")
            p.context.close()
            p = page()
            p.evaluate("()=>{officeKick()}")
            p.wait_for_timeout(1500)
            shot(p, "7-edited")
            p.evaluate("()=>tgEnter('edit')")
            p.wait_for_timeout(2500)
            p.evaluate("()=>tgSelect({item:TG.G.items.find(i=>i.t==='mill')})")
            p.wait_for_timeout(1200)
            shot(p, "5-edit")
            p.evaluate("()=>{TGU.bar='tools';const r=OFFICE.L.rooms.find(r=>r.name==='Support');tgSelect({room:r});tgBarPaint();tgLook(r.cx/OF3_U+.6,r.cy/OF3_U+.6,9)}")
            p.wait_for_timeout(1800)
            shot(p, "6-district")
        else:
            p = page()
            p.wait_for_timeout(9500)
            out = p.evaluate("()=>Object.values(OFFICE.people).filter(p=>p.off).map(p=>p.key)")
            check(len(out) >= 8, f"agents with nothing to do are out: {out}")
            check(p.evaluate("()=>!ISL.shells.some(s=>s.t>.5)"), "and no building opened for it")
            shot(p, "8-off-duty")
            p.evaluate("()=>{const q=OFFICE.people.iris.off;of3Frame({x:q.x,z:q.z,h:2.6});OF3.userMoved=true}")
            p.wait_for_timeout(2500)
            shot(p, "9-off-duty-close")
            p.evaluate("()=>{officeWork(OFFICE.people.iris,true);officeKick()}")
            p.wait_for_timeout(2600)
            check(p.evaluate("()=>!OFFICE.people.iris.off&&Object.values(OFFICE.people).filter(p=>p.off).length>5"), "work comes: iris is at the desk, the others stay out")
            p.wait_for_timeout(1500)
            shot(p, "10-called-in")
            p.context.close()
            m = page(phone=True, **{"world.quality": "low"})
            m.click(".tq-more")
            m.click(".tg-go[data-tg=play]")
            m.wait_for_function("()=>TG.on&&TGU.el")
            m.wait_for_timeout(1200)
            shot(m, "11-phone-play")
            tiny = m.evaluate(small)
            m.click(".tg-tabs .fold:nth-child(1)")
            m.wait_for_timeout(900)
            shot(m, "12-phone-build")
            tiny += m.evaluate(small)
            m.click(".tg-tabs .fold:nth-child(2)")
            shot(m, "13-phone-people")
            tiny += m.evaluate(small)
            check(not tiny, f"every control on the phone is 44px: {tiny}")
        b.close()


HOME = OUT / f"home-{a.part}-{int(time.time())}"
HOME.mkdir(parents=True)
(HOME / "config.json").write_text(json.dumps({"agent_name": "Bento", "port": a.port, "setup_complete": True,
                                              "default_model": "ollama/x", "selfcheck": {"on": False},
                                              "office": {"departments": []}}))
SRV = subprocess.Popen([os.environ.get("BENTO_PY", sys.executable), __file__, "--serve", "--out", str(OUT), "--port", str(a.port)],
                       cwd=Path(__file__).resolve().parents[3], stdout=open(OUT / f"server-{a.part}.log", "w"), stderr=subprocess.STDOUT,
                       env={**os.environ, "AGENTOS_HOME": str(HOME), "HOME": str(HOME), "AGENTOS_VAULT_KEYRING": "0",
                            "AGENTOS_NO_ACCOUNT_STEP": "1", "PYTHONPATH": str(Path(__file__).resolve().parents[3])})
try:
    main()
finally:
    SRV.terminate()
    SRV.wait(20)
print("FINDINGS", BAD)
sys.exit(1 if BAD else 0)
