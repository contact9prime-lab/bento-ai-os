"""Daily video: New Year goals in Bento's Goals box (1 January). Next Friday is Quitter's Day; the box shows one stone at a time.

    BENTO_PY=.venv/bin/python python packaging/dev/reel/daily/box.py OUT --seed         a real Bento, its box and its phone (OUT/view.json, OUT/phone-*.png)
    ... box.py OUT --stills 1,5 | --film --lane k/4 | --thumb | (nothing) words, sound and the mp4

The box is Bento's own drawing (assets/stage/box.js, things.js) of a real server's goals. Added for the film: the camera, and
things that are put down one after another, where the real box shows the finished count."""
import argparse
import base64
import json
import os
import subprocess
import sys
import time
import urllib.request
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
PY = os.environ.get("BENTO_PY", sys.executable)
PORT = int(os.environ.get("FILM_PORT", "8851"))
FPS = 30
SEED = r'''
import datetime as dt
from agentos import config, fabric, goalbox, goals
from agentos.memory import Store
cfg, st = config.load_config(), Store()
fabric.seed_builtins(cfg, st)
day = lambda n: (dt.date.today() + dt.timedelta(days=n)).isoformat()
def goal(title, target, due, unit, to, now, plan):
    g = goals.create(cfg, st, title, target=target, due=day(due), unit=unit, from_n=0, to_n=to, company="none", plan=plan)["goal"]
    goals.set_progress(st, g["id"], now)
    return g["id"]
run = goals.create(cfg, st, "Run a half marathon", target="21 km without walking", due=day(150), company="none",
    plan=[{"title": t, "due": day(n)} for n, t in [(0, "Run 1 km"), (0, "Run 2 km"), (0, "Run 3 km"), (0, "Run 4 km"), (0, "Run 5 km, easy")] + [(7 * k, f"Run {k + 5} km") for k in range(1, 17)]])["goal"]
for x in goals.steps(st, run["id"])[:4]:
    goals.set_step(st, x["id"], "done")
trip = goal("A trip to Japan", "3,000 dollars saved", 240, "dollars", 3000, 700, [{"title": "Put 100 dollars aside", "due": day(6)}])
goal("Learn Spanish", "Twelve lesson books", 300, "books", 12, 2, [{"title": "Finish book three", "due": day(9)}])
goal("Cook for friends", "Ten dinners", 330, "dinners", 10, 1, [{"title": "Pick a date", "due": day(8)}])
goal("Ten paying customers", "Ten people paying", 200, "customers", 10, 3, [{"title": "Write to five people", "due": day(4)}])
goals.file_due(st)
goalbox.pick(st, "goal:" + trip, "coins")
'''
PAGE = r'''
import json, sys
from agentos import bigscene, goalbox
v = json.load(open(sys.argv[1]))
real = bigscene._parts
def parts():
    p = real(); p["engine"] = p["engine"].replace("window.BIG = { report,", "window.BIG = { B, S, paint, shots_: shots, view_: v => { view = v }, frameOf, report,", 1); assert "view_:" in p["engine"]; return p
bigscene._parts = parts
t = (bigscene._ENGINE / "things.js").read_text(); x = (bigscene._ENGINE / "box.js").read_text()
def swap(s, a, b):
    assert s.count(a) == 1, a[:50]; return s.replace(a, b)
# both states of every thing are built, each in its own group, so the film can put them down one by one
t = swap(t, "for (let i = 0; i < c.of; i++) { const [x, z] = L.at(i); f(i, x, z, L.s, i < c.marks) }",
  "const mine = F_[c.thing] = F_[c.thing] || []; for (let i = 0; i < c.of; i++) { const [x, z] = L.at(i), g = [true, false].map(y => { const n = B.scene.children.length; f(i, x, z, L.s, y); const o = new T.Group; B.scene.children.slice(n).forEach(m => o.add(m)); B.scene.add(o); return o }); mine.push({ x, z, s: L.s, yes: g[0], no: g[1], was: i < c.marks }) }")
t = swap(t, "const DRAW = {", "const F_ = B.film = {};\nconst DRAW = {")
t = swap(t, "if (done.length) B.many(pebble, B.surface('plastic', { color: RED, rough: .25 }), done);\n    if (ahead.length) B.many(pebble, 'stone', ahead, { color: '#77726a', color2: '#55514b', scale: 5 });",
  "const red = B.surface('plastic', { color: RED, rough: .25 }), grey = B.surface('stone', { color: '#77726a', color2: '#55514b', scale: 5 }), mine = F_.stones = []; for (let k = 0; k < n; k++) { const p = k < c.marks ? done[k] : ahead[k - c.marks]; const pair = [red, grey].map(m => { const g = new T.Group; g.add(B.mesh(pebble, m, p)); B.scene.add(g); return g }); mine.push({ x: p.at[0], z: p.at[2], s, yes: pair[0], no: pair[1], was: k < c.marks }) } F_.road = [road, q];")
i = t.index("  coins(c, q, seed) {"); j = t.index("  plants(c, q, seed) {")
t = t[:i] + """  coins(c, q, seed) { liner(q, 'cloth', '#2b3040'); const brass = B.surface('gold', { color: '#c8a052', rough: .38 });
    each(c, q, 1, .95, (i, x, z, s, yes) => { const a = s * .36, h = s * .11; if (!yes) return ring(x, z, a * .92, '#8d835f'); const k = r(i + seed) * 1.5, turn = [0, k, 0];
      B.mesh(new T.CylinderGeometry(a, a, h, 48), brass, { at: [x, .19 + h / 2, z], turn }); const e = new T.TorusGeometry(a * .84, a * .045, 8, 40); e.rotateX(Math.PI / 2); B.mesh(e, brass, { at: [x, .19 + h, z] }); B.box(a * .56, .012, a * .56, brass, { at: [x, .192 + h, z], turn }); B.box(a * .4, .016, a * .4, 'plain', { color: '#20242f', at: [x, .194 + h, z], turn }) }) },
""" + t[j:]
x = x.replace("cells.forEach((c, i) => {\n  const q = rects[i],", "cells.forEach((c, i) => {\n  const q = rects[i]; (B.rooms = B.rooms || {})[c.thing] = q; const", 1); assert "B.rooms" in x
goalbox._drawing = lambda: t + "\n" + x
open(sys.argv[2], "w").write(goalbox.page(v, False, [70, 14, 70, 14], "still", "full", 2.5))
'''
HOLD = "()=>{try{obClose()}catch(e){};const w=document.getElementById('ob-wiz');if(w)w.remove()}"


def seed(out):
    import shutil

    from playwright.sync_api import sync_playwright
    home = out / "home"
    shutil.rmtree(home, ignore_errors=True)
    home.mkdir(parents=True)
    (home / "config.json").write_text(json.dumps({"setup_complete": True, "browser": {"auto": False}, "profile": "full"}))
    env = {k: v for k, v in os.environ.items() if not k.startswith("AGENTOS_")}
    env.update(AGENTOS_HOME=str(home), HOME=str(home), AGENTOS_VAULT_KEYRING="0", AGENTOS_NO_ACCOUNT_STEP="1", PYTHONPATH=str(ROOT))
    subprocess.run([PY, "-c", SEED], cwd=ROOT, env=env, check=True)
    srv = subprocess.Popen([PY, "-m", "agentos", "serve", "--port", str(PORT), "--host", "127.0.0.1"], cwd=ROOT, env=env, stdout=(out / "server.log").open("w"), stderr=subprocess.STDOUT)
    base = f"http://127.0.0.1:{PORT}"
    get = lambda p: json.loads(urllib.request.urlopen(base + p, timeout=60).read())          # noqa: E731
    try:
        for _ in range(160):
            try:
                v = get("/api/box")
                break
            except Exception:                                         # noqa: BLE001
                time.sleep(.3)
        (out / "view.json").write_text(json.dumps(v))
        subprocess.run([PY, "-c", PAGE, str(out / "view.json"), str(out / "box.html")], cwd=ROOT, env=env, check=True)
        print([(c["thing"], c["marks"], c["of"], c["point"]) for c in v["cells"]], flush=True)
        with sync_playwright() as pw:
            b = pw.chromium.launch()
            c = b.new_context(viewport={"width": 390, "height": 844}, is_mobile=True, has_touch=True, device_scale_factor=3, reduced_motion="reduce")
            c.add_init_script("(()=>{const D=Date,g=D.prototype.getHours;D.prototype.getHours=function(){return Math.abs(this-D.now())<6e4?8:g.call(this)}})();for(const [k,v] of Object.entries({'immersive.scene':'goals','theme':'porcelain','theme.chosen':'1','immersive.town':'1','immersive.goals.said':'1','goals.invite':'0'}))localStorage.setItem(k,v)")
            p = c.new_page()
            p.goto(base + "/")
            p.wait_for_function("()=>typeof openApp==='function'&&typeof GB==='object'", timeout=60000)
            p.evaluate(HOLD)
            p.wait_for_function("()=>document.querySelector('.gb-ph img.now')", timeout=240000)
            p.wait_for_timeout(1500)
            p.screenshot(path=str(out / "phone-0.png"))
            p.evaluate("()=>{const e=document.querySelector('.gb-ph');let s=e;while(s&&!(s.scrollHeight>s.clientHeight+4&&/auto|scroll/.test(getComputedStyle(s).overflowY)))s=s.parentElement;if(s)s.scrollTop+=e.getBoundingClientRect().top-64}")
            p.wait_for_timeout(600)
            p.screenshot(path=str(out / "phone-1.png"))
            p.locator('.gb-ph [data-go^="goal:"]').first.tap()
            q = p.locator(".win").get_by_role("button", name="I did it").first
            q.wait_for()
            p.wait_for_timeout(2500)
            p.screenshot(path=str(out / "phone-2.png"))
            (out / "phone.json").write_text(json.dumps(q.bounding_box()))
            q.tap()
            p.wait_for_timeout(2500)
            p.screenshot(path=str(out / "phone-3.png"))
            (out / "view-after.json").write_text(json.dumps(get("/api/box")))
            b.close()
    finally:
        srv.terminate()
        srv.wait(30)


# ---- the film ----
W, H, SHARP, SAMPLES = 432, 768, 1.8, 4
SHOTS = {"fall": (0, 5.3), "road": (5.3, 3.6), "box": (8.9, 2.3), "stones": (11.2, 2.7), "coins": (13.9, 2.1), "books": (16.0, 2.0), "phone": (18.0, 4.9), "one": (22.9, 2.9), "end": (25.8, 4.3)}
SECS = 29.3
# where the camera is: [second in the shot, eye, looked at, lens], x right, y up, z towards you; and the exposure
CAM = {
    "fall": ([(0, (-3.75, 1.35, 1.05), (-2.55, .1, -1.0), 46), (5.3, (-3.2, 2.0, 1.25), (-1.95, .1, -1.7), 52)], 1.25),
    "road": ([(0, (-3.5, .62, .62), (-1.3, .18, -2.6), 54), (3.6, (-3.15, .78, .42), (-1.1, .15, -2.8), 50)], 1.0),
    "box": ([(0, (-1.9, 1.6, 1.2), (-1.7, .1, -1.6), 50), (.9, (-.7, 12, 4.2), (-.5, 0, -.3), 42), (2.3, (0, 35, 7), (0, 0, -.5), 31)], 1.33),
    "stones": ([(0, (-3.9, 3.0, 2.0), (-1.9, .1, -1.6), 50), (2.7, (-2.6, 4.2, 1.9), (-1.8, .1, -1.9), 52)], 1.3),
    "coins": ([(0, (1.9, 2.5, 1.9), (2.75, .1, -.75), 56), (2.1, (3.0, 3.5, 1.7), (2.8, .1, -.7), 58)], 1.5),
    "books": ([(0, (-3.4, 3.6, 9.0), (-2.4, .2, 4.9), 52), (2.0, (-2.2, 5.0, 8.7), (-2.36, .2, 5.0), 52)], 1.5),
    "one": ([(0, (-2.75, 1.25, .85), (-1.72, .2, -.95), 42), (2.9, (-2.35, .95, .35), (-1.68, .2, -1.0), 42)], 1.25),
    "end": ([(0, (0, 35, 7), (0, 0, -.7), 33), (4.3, (0, 34.5, 6), (0, 0, -.7), 32)], 1.33)}
# what lies in the box at a moment of a shot: how many of each are there, and when each is put down
PUT = """(n,u)=>{const F=BIG.B.film,A={};
const set=(k,i,yes,y=0,sq=0)=>{const q=F[k][i];q.yes.visible=yes;q.no.visible=!yes||k==='parcels';if(k==='stones')q.no.visible=!yes;q.yes.position.y=y;q.yes.scale.y=1-sq};
for(const k in F)if(k!=='road')F[k].forEach((q,i)=>set(k,i,q.was));
const drop=(k,i,t0)=>{const t=u-t0,f=.20;if(t<0)return set(k,i,false);if(t<f)return set(k,i,true,(1-Math.pow(t/f,2))*1.5);set(k,i,true,Math.max(0,Math.sin((t-f)*38)*.05*Math.exp(-(t-f)*16)))};
const all=(k,t0,gap)=>F[k].forEach((q,i)=>drop(k,i,t0+i*gap));
if(n==='fall')F.stones.forEach((q,i)=>{const t=u-3.05-i*.085;set('stones',i,t<0);q.no.position.y=t<0?0:-.0});
if(n==='road')F.stones.forEach((q,i)=>set('stones',i,false));
if(n==='stones')F.stones.forEach((q,i)=>{const t=u-.12-i*.088;if(t<0){q.yes.visible=q.no.visible=false}else{set('stones',i,i<4);const o=i<4?q.yes:q.no;o.visible=true;const f=.2;o.position.y=t<f?(1-Math.pow(t/f,2))*1.5:Math.max(0,Math.sin((t-f)*38)*.04*Math.exp(-(t-f)*16))}});else F.stones.forEach(q=>{q.no.position.y=0});
if(n==='coins')all('coins',.1,.052);if(n==='books')all('books',.05,.125);
if(n==='one'){const t=u-.28;if(t<0){set('stones',4,false)}else{set('stones',4,true,0);const b=Math.sin(t*26)*.09*Math.exp(-t*8);F.stones[4].yes.position.y=Math.max(0,b)*1.2}}
if(n==='end'){F.stones.forEach((q,i)=>set('stones',i,i<5||u>.5+i*.09));for(const [k,a,g] of [['parcels',.7,.17],['coins',.5,.06],['books',.6,.15],['bowls',.8,.17]])F[k].forEach((q,i)=>{if(!q.was)drop(k,i,a+i*g)})}
}"""
AIM = """([n,u,p,l,fov,ex,N])=>{const s=BIG.shots_[0],V=(a)=>s.pos.clone().set(...a);(%s)(n,u);BIG.view_({pos:V(p),look:V(l),fov,ox:0,oy:0,ap:0,focus:5});BIG.S.reset();for(let i=0;i<N;i++)BIG.paint(false);BIG.S.look.ex.value=ex;BIG.S.show()}""" % PUT


def draw(out, want, to, samples=SAMPLES, sharp=SHARP):
    """want: [(file name, shot, second in it)]"""
    from playwright.sync_api import sync_playwright
    sys.path.insert(0, str(HERE))
    from winter import along
    with sync_playwright() as pw:
        b = pw.chromium.launch(args=["--use-angle=swiftshader", "--enable-unsafe-swiftshader", "--ignore-gpu-blocklist"])
        p = b.new_context(viewport={"width": W, "height": H}, device_scale_factor=1).new_page()
        p.on("pageerror", lambda e: print("page:", e, flush=True))
        p.set_content((out / "box.html").read_text().replace('"dpr": 2.5', f'"dpr": {sharp}'))
        p.wait_for_function("()=>window.BIG_READY", timeout=200000)
        p.evaluate("()=>{BIG.B.scene.traverse(o=>{if(o.isDirectionalLight)o.shadow.mapSize.set(2048,2048)});return BIG.take('box',1).then(()=>1)}")
        for name, shot, u in want:
            f = to / name
            if f.exists():
                continue
            keys, ex = CAM[shot]
            eye, look, lens = along(keys, u)
            p.evaluate(AIM, [shot, u, list(eye), list(look), lens, ex, samples])
            d = p.evaluate("()=>document.getElementById('c').toDataURL('image/jpeg',.95)")
            tmp = f.with_suffix(".part")
            tmp.write_bytes(base64.b64decode(d.split(",")[1]))
            tmp.rename(f)
        b.close()


# ---- put together ----
SPEED = 1.06                                                     # the narrator, a little quicker than they were bought
# line: (where it is in the bought file, when it is said, what is shown with *the key words*, shown until)
SAID = {"name": ((0, 1.95), .25, "Next Friday *has a name*", 2.02), "quit": ((2.85, 3.9), 2.05, "*Quitter’s Day*", 3.08), "drop": ((4.43, 6.85), 3.12, "It’s when New Year’s goals *get dropped*", 5.42),
        "why": ((7.62, 9.12), 5.5, "I think *I know why*", 6.85), "road": ((9.7, 11.8), 6.95, "We stare at *the whole road*", 8.95), "box": ((12.28, 14.55), 9.05, "So I put my goals *in a box*", 11.2),
        "stones": ((15.05, 17.88), 11.25, "A half marathon is *21 stones*", 13.9), "coins": ((18.4, 20.55), 13.95, "A trip is *30 coins*", 16.0), "books": ((21.0, 22.98), 16.05, "Spanish? *12 books*", 18.0),
        "one": ((23.45, 26.3), 18.1, "And every morning Bento shows me *one*", 20.8), "next": ((26.75, 27.92), 20.9, "Just *the next one*", 22.28), "done": ((28.38, 28.95), 22.36, "*Done*", 23.45),
        "nobody": ((29.38, 31.72), 23.55, "Because nobody quits *one stone*", 25.8), "so": ((32.18, 34.34), 26.15, "So, what goes *in your box?*", 99)}
URL_AT = 27.6
MUSIC = (15.0, 9.9)                                              # where the bought music lets go, and when that is heard


def plan(out):
    caps = [{"say": t.replace("*", ""), "key": t.split("*")[1], "dur": (b - a) / SPEED, "at": at, "from": max(0, at - .02), "to": to, "big": n in ("quit", "done")} for n, ((a, b), at, t, to) in SAID.items()]
    (out / "film.json").write_text(json.dumps({"caps": caps, "shots": SHOTS, "url": URL_AT, "button": json.loads((out / "phone.json").read_text())}))


def sound(out):
    """The bought narrator and music (OUT/audio: voice.mp3, music.mp3). Stones, coins, books and taps are made from sums."""
    import wave

    import numpy as np
    sys.path.insert(0, str(HERE))
    import polish as po
    R = po.RATE

    def load(f, *flt):
        r = subprocess.run(["ffmpeg", "-v", "error", "-i", str(out / "audio" / f), *flt, "-ac", "2", "-ar", str(R), "-f", "f32le", "-"], capture_output=True, check=True)
        return np.frombuffer(r.stdout, "<f4").reshape(-1, 2).astype(float)
    n = int(SECS * R)
    voice, fx, rng = np.zeros((n + 5 * R, 2)), po.Track(SECS + 2), np.random.default_rng(1)
    for (a, b), at, *_ in SAID.values():
        x = load("voice.mp3", "-af", f"atrim={a}:{b},asetpts=PTS-STARTPTS,highpass=f=75,atempo={SPEED},afade=t=in:d=0.015,areverse,afade=t=in:d=0.04,areverse")
        voice[int(at * R):int(at * R) + len(x)] += x
    v = np.abs(voice[:, 0])
    voice *= .16 / np.sqrt(np.mean(v[v > .02] ** 2))
    music = load("music.mp3")[int((MUSIC[0] - MUSIC[1]) * R):]
    # it is two and a half seconds short: one bar is played twice, joined where the two sound most alike
    cut, mono, w = int(19.8 * R), music.mean(1), int(.25 * R)
    near = [(float(np.corrcoef(mono[cut - w:cut + w], mono[cut - g - w:cut - g + w])[0, 1]), g) for g in range(int(2.2 * R), int(2.9 * R), 8)]
    like, g = max(near)
    print("the repeated bar:", round(g / R, 3), "s, alike", round(like, 2), flush=True)
    f, m = np.linspace(0, 1, 1200)[:, None], cut - g
    music = np.vstack([music[:cut - 600], music[cut - 600:cut + 600] * (1 - f) + music[m - 600:m + 600] * f, music[m + 600:], np.zeros((n, 2))])[:n]
    t = np.arange(n) / R
    music *= po.smooth(np.interp(t, [0, 8.2, 8.7, MUSIC[1] - .05, MUSIC[1], 22.0, 22.2, 23.1, 23.3, SECS], [1.5, 1.5, .6, .6, 1.15, 1.15, .45, .45, 1.2, 1.2]), 9)[:, None]
    hold = po.smooth(np.convolve(np.abs(voice[:n, 0]), np.ones(R // 8) / (R // 8), "same"), 5)
    duck = 1 - .55 * np.clip(hold / .035, 0, 1)

    def stone(at, k=1.0, deep=1.0):
        x, f = po.T(.16), rng.uniform(.92, 1.1) / deep
        fx.put(at, (np.sin(2 * np.pi * 420 * f * x) * np.exp(-x * 60) + .6 * np.sin(2 * np.pi * 1130 * f * x) * np.exp(-x * 95) + .5 * po.noise(.16, 2400, 0, int(rng.integers(99)), 500) * np.exp(-x * 120)), .30 * k)

    def coin(at, k=1.0):
        x, f = po.T(.5), rng.uniform(.94, 1.07)
        fx.put(at, sum(a * np.sin(2 * np.pi * h * f * x) * np.exp(-x * d) for h, a, d in ((3150, .5, 16), (4720, .4, 20), (6890, .3, 26), (8300, .2, 34))), .13 * k)

    def book(at, k=1.0):
        x = po.T(.22)
        fx.put(at, np.sin(2 * np.pi * (95 * x + 1.4 * (1 - np.exp(-x * 40)))) * np.exp(-x * 26) + .5 * po.noise(.22, 900, 0, int(rng.integers(99)), 120) * np.exp(-x * 40), .5 * k)

    def tap(at):
        x = po.T(.06)
        fx.put(at, np.sin(2 * np.pi * 900 * x) * np.exp(-x * 110), .35)
    for i, name in enumerate(list(SHOTS)[1:]):                    # a breath of air on a cut
        x = po.T(.5)
        fx.put(SHOTS[name][0] - .28, po.noise(.5, 2600, 0, i + 2, 250) * np.sin(np.pi * x / .5) ** 2, .22)
    for i in range(21):
        stone(SHOTS["fall"][0] + 3.05 + i * .085, .32, 1.5 + i * .03)
        stone(SHOTS["stones"][0] + .32 + i * .088)
        stone(SHOTS["end"][0] + .5 + i * .09, .28)
    for i in range(30):
        coin(SHOTS["coins"][0] + .3 + i * .052)
        if i > 6:
            coin(SHOTS["end"][0] + .7 + i * .06, .3)
    for i in range(12):
        book(SHOTS["books"][0] + .25 + i * .125)
        if i > 1:
            book(SHOTS["end"][0] + .8 + i * .15, .35)
    tap(SHOTS["phone"][0] + 1.86), tap(SHOTS["phone"][0] + 4.2)
    hit = SHOTS["one"][0] + .28
    stone(hit, 1.6)
    for k, h in enumerate((659.3, 830.6, 987.8, 1318.5)):         # the stone turns red
        x = po.T(1.2)
        fx.put(hit + .05 * k, (np.sin(2 * np.pi * h * x) + .3 * np.sin(4 * np.pi * h * x)) * np.exp(-x * 5), .12)
    x = po.T(.6)
    fx.put(2.08, np.sin(2 * np.pi * (48 * x + 3 * (1 - np.exp(-x * 24)))) * np.exp(-x * 7), .7)          # the name lands
    mix = voice[:n] + music * .62 * duck[:, None] + fx.x[:n] * .5 * (.55 + .45 * duck)[:, None]
    mix *= np.minimum(1, (n - np.arange(n)) / (.5 * R))[:, None]
    with wave.open(str(out / "sound.wav"), "wb") as w:
        w.setnchannels(2), w.setsampwidth(2), w.setframerate(R)
        w.writeframes((np.tanh(mix * 1.1) * 30000).astype("<i2").tobytes())


def together(out, stills, thumb):
    import concurrent.futures as cf
    import functools
    import http.server
    import shutil
    import threading
    sys.path.insert(0, str(HERE))
    import maker
    ui = ROOT / "agentos/ui/assets"

    class Site(http.server.SimpleHTTPRequestHandler):
        def log_message(self, *a):
            pass

        def translate_path(self, path):
            path = path.split("?")[0]
            for a, b in (("/reel/", ui / "reel"), ("/f/", out)):
                if path.startswith(a):
                    return str(b / path[len(a):])
            return str({"/": HERE / "box.html", "/film.json": out / "film.json", "/inter.woff2": ui / "InterVariable.woff2", "/mark.svg": ROOT / "docs/brand/bento-mark.svg"}.get(path, out / "none"))
    plan(out)
    srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), functools.partial(Site))
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    port = srv.server_address[1]
    if thumb:
        draw(out, [("cover.jpg", "fall", 0)], out, 16, 3)
        maker.pictures(out, port, [-1], out)
        return (out / "00000.png").rename(out / "thumbnail.png")
    to = out / ("sheet" if stills else "frames")
    shutil.rmtree(to, ignore_errors=True)
    to.mkdir()
    times = stills or [k / FPS for k in range(round(SECS * FPS))]
    lanes = 4 if len(times) > 40 else 1
    with cf.ThreadPoolExecutor(lanes) as ex:
        list(ex.map(lambda i: maker.pictures(out, port, times, to, i, lanes), range(lanes)))
    if stills:
        return subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(to / "%05d.jpg"), "-vf", f"scale=300:-1,tile=6x{-(-len(stills) // 6)}", "-frames:v", "1", str(out / "sheet.jpg")], check=True)
    sound(out)
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-framerate", str(FPS), "-i", str(to / "%05d.jpg"), "-i", str(out / "sound.wav"), "-filter_complex",
                    "[0:v]scale=in_range=pc:out_range=tv:out_color_matrix=bt709,format=yuv420p[v];[1:a]loudnorm=I=-14:TP=-1.2:LRA=11,aresample=48000[a]", "-map", "[v]", "-map", "[a]", "-t", f"{SECS:.3f}",
                    "-c:v", "libx264", "-preset", "medium", "-crf", "18", "-profile:v", "high", "-color_primaries", "bt709", "-color_trc", "bt709", "-colorspace", "bt709",
                    "-c:a", "aac", "-b:a", "192k", "-movflags", "+faststart", str(out / "bento-quitters-day.mp4")], check=True)


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("out", type=Path)
    ap.add_argument("--seed", action="store_true")
    ap.add_argument("--probe", default="", help="shot:second,... drawn into OUT/probe")
    ap.add_argument("--film", action="store_true")
    ap.add_argument("--lane", default="0/1")
    ap.add_argument("--stills", default="")
    ap.add_argument("--thumb", action="store_true")
    a = ap.parse_args()
    o = a.out.resolve()
    if a.seed:
        seed(o)
    if a.probe:
        (o / "probe").mkdir(exist_ok=True)
        draw(o, [(f"{i:02d}.jpg", x.split(":")[0], float(x.split(":")[1])) for i, x in enumerate(a.probe.split(","))], o / "probe")
    if a.film:
        (o / "box").mkdir(exist_ok=True)
        k, n = (int(x) for x in a.lane.split("/"))
        jobs = [(f"{s}-{i:04d}.jpg", s, i / FPS) for s, (_, d) in SHOTS.items() if s in CAM for i in range(round(d * FPS))]
        draw(o, jobs[k::n], o / "box")
    if not (a.seed or a.probe or a.film):
        together(o, [float(x) for x in a.stills.split(",") if x], a.thumb)
