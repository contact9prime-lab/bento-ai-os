"""Daily video: a letter from a castle where nobody human lives. The Town wearing Emberwick on a snowy night, the room a
mission is worked in, its sealed letter, and the yes it waits for.

    BENTO_PY=.venv/bin/python python packaging/dev/reel/daily/winter.py OUT            # the whole film
    ... winter.py OUT --every 15 --stills 1,5.5,12     a look before filming · --only fly · --cut    only finish it

The castle, the halls, the room and the card are Bento's own, drawn by a real server and a real mission record on a
throwaway home. Added for the film: the letters that fly at the end, the gold dust, the camera and the words. Narration
first: voice.py OUT/voice winter --model FOLDER --voice bf_emma --lang en-gb --speed 1."""
import argparse
import base64
import json
import os
import subprocess
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
FPS = 30
SHOTS = [("lake", 5.4), ("halls", 3.7), ("wish", 3.7), ("plan", 4.8), ("letter", 3.9), ("ask", 4.7), ("fly", 3.0), ("end", 5.4)]
LEN = dict(SHOTS)
TAP = 4.25                                                      # in "ask": the finger comes down
TITLE = "Sell out every gift box by New Year"
smooth = lambda q: (lambda q: q * q * (3 - 2 * q))(max(0.0, min(1.0, q)))


def seed(out):
    """Runs under BENTO_PY on a throwaway home: the mission, what it found, its plan and the step it may not take by itself."""
    import datetime as dt

    from agentos import company, config, pursuit as pm, pursuitgrow as grow, workroom
    from agentos.memory import Store
    cfg, store = config.load_config(), Store()
    company.create(cfg, store, "The Gift Box", "Hand-packed gift boxes", TITLE)
    store.save_subagent({"name": "nora", "soul": "Writes the letters.", "tools": ["recall", "save_report"], "builtin": 0, "model": ""})
    company.add_person(cfg, store, cfg["company"]["id"], "nora", "Letters")
    p = pm.create(cfg, store, {"title": TITLE, "target": "40 boxes sold", "unit": "boxes", "from_n": 0, "to_n": 40, "risks": ["message"],
                               "due": (dt.date.today() + dt.timedelta(days=5)).isoformat(), "company": "The Gift Box"})
    grow.keep(store, p["id"], {
        "road": grow.read_road([{"title": "Find who bought last year", "done_when": "A list of names", "state": "done"}, {"title": "Write to each of them", "done_when": "Every letter is written", "state": "done"},
                                {"title": "Send the letters", "done_when": "All 86 are gone", "state": "now"}, {"title": "Pack the last box", "done_when": "40 sold", "state": "todo"}]),
        "learned": grow.read_learned([{"text": "86 people bought a box last Christmas.", "from": "orders.csv"}, {"text": "Most of them ordered in the last nine days.", "from": "orders.csv"},
                                      {"text": "A handwritten note brought back one in three.", "from": "last year's letters"}, {"text": "Nine boxes are still on the shelf.", "from": "stock.csv"}])})
    pm.measured(store, p, 31, "orders.csv", time.time())
    config.save_config(cfg)
    rid = store.fabric_run_start("flow", p["flow"], "Send the letters", flow=p["flow"])
    pm.held(store, p["flow"], "mcp_mailroom_send_letters", {"to": "the 86 people who bought last year", "words": "Dear Dana,\n\nNine boxes are left, and one of them has your name on it. "
            "Shall I keep it for you until Thursday? The ribbon is red this year.\n\nWarmly,\nThe Gift Box"}, "risky", ("subagent", "nora"), rid)
    d = workroom.read(store, cfg, "mission", p["id"])
    drawing, times = workroom._drawing, json.loads((out / "eyes.json").read_text())
    workroom._drawing = lambda: drawing() + "\nB.look({exposure:1.15});" + json.dumps(times) + ".forEach((e,i)=>B.shot('f'+i,{pos:e[0],look:e[1],fov:e[2],blur:e[3],frame:[]}));"
    (out / "room.html").write_text(workroom.page(d, True, [0, 0, 0, 0], "still", "full", 2.5))
    (out / "mission.json").write_text(json.dumps({"id": p["id"], "read": d}, default=str))


# ---- the room: one walk from the wall down to the letter ----
WALK = [(0, (-1.7, 8.6, 5.0), (-.95, 8.5, -2.6), 64), (3.2, (-.9, 8.0, 5.2), (-.85, 7.9, -2.6), 65), (4.9, (-.8, 5.6, 4.6), (-.8, 5.2, -2.6), 64), (6.6, (-.75, 3.0, 4.0), (-.75, 2.4, -2.6), 64),
        (8.4, (-.75, 2.3, 2.5), (-.8, .8, -1.6), 60), (9.6, (.1, 3.2, 3.6), (.4, .4, .5), 58), (10.7, (1.1, 4.6, 4.7), (1.1, .15, 1.85), 52), (12.4, (1.12, 4.2, 4.4), (1.1, .15, 1.85), 50),
        (17.1, (1.1, 3.8, 4.2), (1.1, .15, 1.75), 47)]


def along(keys, t):
    """Through every key at its time, without stopping at any of them."""
    import math
    k = max(0, min(len(keys) - 2, sum(1 for x in keys if x[0] <= t) - 1))
    flat = [[x for part in q[1:] for x in (part if isinstance(part, tuple) else (part,))] for q in keys]
    t0, t1 = keys[k][0], keys[k + 1][0]
    q, h = max(0.0, min(1.0, (t - t0) / (t1 - t0))), t1 - t0
    slope = lambda i, j: 0 if i in (0, len(keys) - 1) else (flat[i + 1][j] - flat[i - 1][j]) / (keys[i + 1][0] - keys[i - 1][0])
    out = []
    for j in range(len(flat[0])):
        a, b, m, n = flat[k][j], flat[k + 1][j], slope(k, j) * h, slope(k + 1, j) * h
        out.append((2 * q ** 3 - 3 * q * q + 1) * a + (q ** 3 - 2 * q * q + q) * m + (3 * q * q - 2 * q ** 3) * b + (q ** 3 - q * q) * n)
    return out[:3], out[3:6], out[6] if len(out) > 6 else 50


def eyes():
    import math
    n = round(sum(LEN[s] for s in ("wish", "plan", "letter", "ask")) * FPS)
    out = []
    for i in range(n):
        p, l, f = along(WALK, i / FPS)
        p[0] += .05 * math.sin(i / 41)
        p[1] += .04 * math.sin(i / 53 + 1)
        out.append([[round(x, 4) for x in p], [round(x, 4) for x in l], round(2 * math.degrees(math.atan(math.tan(math.radians(f / 2)) / 1.45)), 3), .012])      # a tall room is drawn wider than asked
    return out


def browser(pw):
    return pw.chromium.launch(executable_path=os.environ.get("AGENTOS_CHROMIUM") or None, args=["--use-gl=angle", "--use-angle=swiftshader", "--enable-unsafe-swiftshader", "--ignore-gpu-blocklist"])


def room(out, want):
    from playwright.sync_api import sync_playwright
    with sync_playwright() as pw:
        b = browser(pw)
        p = b.new_page(viewport={"width": 432, "height": 768}, device_scale_factor=2.5)
        p.set_default_timeout(300000)
        p.goto((out / "room.html").as_uri())
        p.wait_for_function("window.BIG_READY===true")
        c, at = p.context.new_cdp_session(p), 0
        for s in ("wish", "plan", "letter", "ask"):
            (out / s).mkdir(exist_ok=True)
            for i in range(round(LEN[s] * FPS)):
                f = out / s / f"{i:05d}.jpg"
                if want(s, i):
                    r = p.evaluate("n=>BIG.take(n,4,true).then(r=>r.errors)", f"f{at + i}")
                    assert not r, r
                    f.write_bytes(base64.b64decode(c.send("Page.captureScreenshot", {"format": "jpeg", "quality": 93})["data"]))
                    if i % 30 == 0:
                        print(s, i, flush=True)
            at += round(LEN[s] * FPS)
        b.close()


def card(out, env):
    """The approval as Bento shows it, photographed from the mission's own page."""
    from playwright.sync_api import sync_playwright
    port = int(os.environ.get("FILM_PORT", "8790"))
    sv = subprocess.Popen([os.environ.get("BENTO_PY", sys.executable), "-m", "agentos", "serve", "--port", str(port), "--host", "127.0.0.1"], cwd=ROOT, env=env, stdout=open(out / "card.log", "w"), stderr=subprocess.STDOUT)
    try:
        with sync_playwright() as pw:
            b = pw.chromium.launch(executable_path=os.environ.get("AGENTOS_CHROMIUM") or None)
            p = b.new_context(viewport={"width": 432, "height": 900}, device_scale_factor=2.5, reduced_motion="reduce", is_mobile=True, has_touch=True).new_page()
            for _ in range(90):
                try:
                    p.goto(f"http://127.0.0.1:{port}/")
                    break
                except Exception:
                    time.sleep(1)
            p.wait_for_function("()=>typeof pursuitOpen==='function'&&typeof PURSUIT==='object'")
            p.wait_for_timeout(2500)
            p.evaluate("id=>{const w=document.getElementById('ob-wiz');if(w)w.remove();pursuitOpen(id)}", json.loads((out / "mission.json").read_text())["id"])
            p.wait_for_selector(".k-ask .k-btn.primary")
            p.wait_for_timeout(1500)
            p.evaluate("()=>document.querySelectorAll('#toasts,#pops').forEach(e=>e.remove())")
            a = p.evaluate("()=>{const q=e=>{const r=e.getBoundingClientRect();return [r.x,r.y,r.width,r.height]},c=document.querySelector('.k-ask');return [q(c),q(c.querySelector('.k-btn.primary'))]}")
            x, y, w, h = a[0]
            p.screenshot(path=str(out / "card.png"), clip={"x": x, "y": y, "width": w, "height": h})
            (out / "card.json").write_text(json.dumps([(a[1][0] - x + a[1][2] / 2) * 2.5, (a[1][1] - y + a[1][3] / 2) * 2.5]))
            b.close()
    finally:
        sv.terminate()
        sv.wait(40)


# ---- the castle, with a camera that flies ----
EYE = """([p,l,fov])=>{const T=OF3.T;OF3.anim=null;OF3.userMoved=true;of3Frame({x:0,z:0,h:20});const c=OF3.cam;c.clearViewOffset();c.fov=fov;c.near=.05;c.far=900;
c.position.set(...p);c.lookAt(...l);c.updateProjectionMatrix();c.updateMatrixWorld();if(GR.sky)GR.sky.position.copy(c.position);
if(GR.pts)GR.pts.uS.value=OF3.ch*OF3.r.getPixelRatio()/(2*Math.tan(fov*Math.PI/360));OF3.scene.fog.density=.0085;if(GR.fog)GR.fog.uFogD.value=.0085}"""
# eighty-six letters and their sparks: from every hall, round the fountain, and away over your head
LETTERS = """()=>{const T=OF3.T,N=86,c=document.createElement('canvas');c.width=192;c.height=128;const g=c.getContext('2d');
g.fillStyle='#fbf1da';g.fillRect(0,0,192,128);g.strokeStyle='#b99c70';g.lineWidth=4;g.strokeRect(2,2,188,124);g.beginPath();g.moveTo(2,2);g.lineTo(96,74);g.lineTo(190,2);g.stroke();
g.fillStyle='#b3161c';g.beginPath();g.arc(96,72,17,0,7);g.fill();g.fillStyle='#d8484a';g.beginPath();g.arc(92,68,8,0,7);g.fill();
const t=new T.CanvasTexture(c);t.colorSpace=T.SRGBColorSpace;t.anisotropy=4;
const m=new T.InstancedMesh(new T.PlaneGeometry(.78,.52),new T.MeshBasicMaterial({map:t,side:T.DoubleSide,fog:false,toneMapped:false}),N);m.frustumCulled=false;
const S=12,pg=new T.BufferGeometry(),pos=new Float32Array(N*S*3),al=new Float32Array(N*S);pg.setAttribute('position',new T.BufferAttribute(pos,3));pg.setAttribute('a',new T.BufferAttribute(al,1));
const pm=new T.ShaderMaterial({transparent:true,depthWrite:false,blending:T.AdditiveBlending,toneMapped:false,uniforms:{k:{value:1}},
vertexShader:'attribute float a;varying float v;uniform float k;void main(){v=a;vec4 q=modelViewMatrix*vec4(position,1.);gl_Position=projectionMatrix*q;gl_PointSize=min(90.,k*(.1+.16*a)/max(.4,-q.z));}',
fragmentShader:'varying float v;void main(){float d=length(gl_PointCoord-.5)*2.;gl_FragColor=vec4(vec3(1.,.72,.3)*v*(exp(-d*d*5.)+.9*exp(-d*d*40.))*step(d,1.),1.);}'});
const pt=new T.Points(pg,pm);pt.frustumCulled=false;OF3.scene.add(m,pt);
const H=OFFICE.L.rooms.map(r=>[r.cx/OF3_U,r.cy/OF3_U]),R=i=>{const x=Math.sin(i*127.1+311.7)*43758.5453;return x-Math.floor(x)};
const at=(i,t)=>{const h=H[i%H.length],d=(i%8)*.07+Math.floor(i/8)*.12,s=t-d;if(s<=0)return null;const q=Math.min(1,s/1.5),e=q*q*(3-2*q),a0=Math.atan2(h[1],h[0]),r0=Math.hypot(h[0],h[1]),
 up=1.6+s*2.6+s*s*.55+R(i)*1.5,a=a0+e*2.4+s*(.55+.3*R(i+9)),r=(r0*(1-e)+(3.2+4.6*R(i+3)+s*.7)*e),away=Math.max(0,s-1.6),k=1/Math.SQRT2;
 return [Math.cos(a)*r+k*away*away*.7*(.5+R(i+5)),up+Math.sin(s*3+i)*.25,Math.sin(a)*r+k*away*away*.7*(.5+R(i+5))]};
const one=(t,c,l)=>{const q=Math.max(0,Math.min(1,t/2.45)),e=q*q*(.35+.65*q),f=l.clone().sub(c).normalize(),z=c.clone().addScaledVector(f,.98),a=new T.Vector3(-16.3,9.5,-16.3);a.lerp(z,e);
 const w=(1-e)*5*Math.min(1,q*4);a.x+=Math.sin(q*7)*w*.7;a.z-=Math.sin(q*7)*w*.7;a.y+=Math.sin(q*9+1)*w*.35+q*(1-q)*3-Math.max(0,t-2.45)*.2;return a};
/* the one in the first seconds: from the high tower to the end of your nose, then past you */
window.filmOne=(t,c,l)=>{c=new T.Vector3(...c);l=new T.Vector3(...l);const gone=t>3,p=one(t,c,l),b=t>2.45?(t-2.45)*(t-2.45)*9:0;m.count=1;o.position.copy(p);o.position.y+=b;o.scale.setScalar(gone?0:1+2.4*(1-Math.min(1,t/2.3)));
 o.lookAt(c);o.rotateZ(Math.sin(t*3.2)*.35+.12);o.rotateX(Math.sin(t*5)*.4*(1-Math.min(1,t/2.4)));o.rotateY(Math.sin(t*4.1)*.55*(1-Math.min(1,t/2.4)));o.updateMatrix();m.setMatrixAt(0,o.matrix);m.instanceMatrix.needsUpdate=true;
 for(let k=0;k<N*S;k++){const s=t-k*.0028,w=k*3;if(s>0&&!gone&&k<600){const v=one(s,c,l),x=.05+k*.0009;pos[w]=v.x+(R(k)-.5)*x*3;pos[w+1]=v.y+b-k*.0016+(R(k+7)-.5)*x*3;pos[w+2]=v.z+(R(k+13)-.5)*x*3;al[k]=(1-k/600)*(.3+.6*R(k+Math.floor(t*22)))}else{pos[w+1]=-99;al[k]=0}}
 pg.attributes.position.needsUpdate=true;pg.attributes.a.needsUpdate=true;pm.uniforms.k.value=OF3.ch*OF3.r.getPixelRatio()};
const o=new T.Object3D();window.filmLetters=t=>{for(let i=0;i<N;i++){const p=at(i,t);if(!p){o.scale.setScalar(0);o.position.set(0,-50,0)}else{const n=at(i,t+.05)||p,s=Math.min(1,t*2);o.scale.setScalar(1.05);o.position.set(...p);
 o.rotation.set(Math.sin(t*4.2+i*1.7)*.55,Math.PI/4+Math.sin(t*2.6+i)*.7,Math.sin(t*3.4+i*2.3)*.5)}o.updateMatrix();m.setMatrixAt(i,o.matrix);
 for(let j=0;j<S;j++){const q=at(i,t-.05-j*.055),w=(i*S+j)*3;if(q){pos[w]=q[0]+(R(w)-.5)*.35;pos[w+1]=q[1]-j*.035+(R(w+1)-.5)*.35;pos[w+2]=q[2]+(R(w+2)-.5)*.35}else pos[w+1]=-99;al[i*S+j]=q?(1-j/S)*(.45+.55*R(w+j+Math.floor(t*20))):0}}
 m.instanceMatrix.needsUpdate=true;pg.attributes.position.needsUpdate=true;pg.attributes.a.needsUpdate=true;pm.uniforms.k.value=OF3.ch*OF3.r.getPixelRatio()}}"""
D = lambda u, w, y: ((u + w) / 2 ** .5, y, (w - u) / 2 ** .5)          # across the picture, towards you, up
FLY = {"lake": [(0, D(-9, 41, 9.5), D(0, -8, 8.2), 42), (2.3, D(-3, 35, 7.6), D(0, -10, 8.4), 44), (3.4, D(0, 27, 7.2), D(0, -12, 7.6), 50), (4.4, D(0, 18, 7.6), D(0, -16, 6.4), 58), (5.4, D(0, 8.5, 3.4), D(0, -20, 7.5), 60)],
       "fly": [(0, D(0, 11, 1.7), D(0, -20, 8), 56), (1.0, D(0, 11.6, 1.9), D(0, -18, 9), 58), (3.2, D(0, 19, 7.5), D(0, -14, 8.5), 58), (6.0, D(0, 33, 12), D(0, -8, 8), 50), (9.2, D(0, 40, 14), D(0, -6, 9.5), 48)]}
SETTING = {"office": {"departments": [], "look": "island", "island": {"setting": "citadel"}}}


def castle(name, out, want):
    sys.path.insert(0, str(HERE))
    from cut import CSS, JS
    from stage import ASK, Stage
    Stage.config = SETTING
    parts = ("fly", "end") if name == "fly" else (name,)
    with Stage(out / f"stage-{name}", CSS + ".of3-ui,.tq-more,#filmcap{display:none!important}", hour=20.5) as s:
        s.p.evaluate("()=>localStorage.removeItem('island.hour')")
        s.p.evaluate(JS)
        s.skip(8)
        keys = FLY.get(name)
        if name != "halls":
            s.p.evaluate(LETTERS)
        if name == "halls":
            s.p.evaluate("()=>document.body.classList.add('film-bar')")
            s.p.fill("#omni-in", ASK)
            s.p.press("#omni-in", "Enter")
            s.p.evaluate("()=>document.body.classList.remove('film-bar')")
            s.p.wait_for_function("()=>Object.values(OFFICE.people).filter(p=>p.busy).length>=8", timeout=60000)
            s.p.wait_for_timeout(1500)
            s.skip(8)
            x, z = s.p.evaluate("()=>{const r=OFFICE.L.rooms.find(r=>r.name==='Product');return [r.cx/OF3_U,r.cy/OF3_U]}")
            keys = [(0, (x + 2.7, 2.7, z + 2.5), (x - 2.3, 1.9, z - 2.4), 58), (3.7, (x + 3.0, 1.95, z + .1), (x - 2.4, 1.75, z - 1.7), 56)]
        at = 0
        for part in parts:
            (out / part).mkdir(exist_ok=True)
            for i in range(round(LEN[part] * FPS)):
                t, go = at + i / FPS, want(part, i)
                e = along(keys, t)
                s.p.evaluate(EYE, list(e))
                if name == "fly":
                    s.p.evaluate("t=>filmLetters(t)", t)
                if name == "lake":
                    s.p.evaluate("([t,c,l])=>filmOne(t,c,l)", [t, e[0], e[1]])
                s.step(draw=False)
                if go:
                    s.p.evaluate("e=>{(%s)(e);of3DrawNow()}" % EYE, list(e))
                    s.shot(out / part / f"{i:05d}.jpg")
                    if i % 30 == 0:
                        print(part, i, flush=True)
            at += LEN[part]


# ---- how this one looks and sounds ----
def look(out):
    import numpy as np
    from PIL import Image, ImageDraw, ImageFilter
    from polish import SIZE
    font = base64.b64encode((ROOT / "agentos/ui/assets/stage/fonts/fraunces-latin-wght-normal.woff2").read_bytes()).decode()
    style = f"@font-face{{font-family:Fr;font-weight:100 900;src:url(data:font/woff2;base64,{font})}}" + """
#c{font-family:Fr;font-weight:760;font-size:94px;line-height:1.06;white-space:nowrap;letter-spacing:-.03em}#c.big{font-size:230px}
#c span{color:#fff6e2;-webkit-text-stroke:16px #160b2c;filter:drop-shadow(0 6px 10px #0009)}#c .k{color:#ffc94d}
#e b i{font-family:Fr;font-weight:700;font-size:58px;background:#fff3d6;color:#4a1420;box-shadow:0 0 60px #ffb84a99}#e img{top:140px}"""
    rnd = np.random.default_rng(12)

    def dot(r, c):
        y, x = np.mgrid[-1:1:complex(0, r * 2), -1:1:complex(0, r * 2)]
        d = np.exp(-(x * x + y * y) * 6) + .8 * np.exp(-(x * x + y * y) * 60)
        return Image.fromarray(np.clip(d[..., None] * np.array(c), 0, 255).astype("u1"))
    gold = [dot(r, (255, 170, 70)) for r in (8, 13, 20, 34)]
    motes = [(rnd.random(), rnd.random(), rnd.random(), rnd.random(), int(rnd.integers(0, 4)) if rnd.random() < .25 else int(rnd.integers(0, 2))) for _ in range(46)]
    y = np.linspace(0, 1, 480)[:, None, None]
    dusk = Image.fromarray(np.broadcast_to((255 * (.16 + .84 * np.clip((y - .17) / .2, 0, 1) ** 1.3)), (480, 270, 3)).astype("u1")).resize(SIZE, Image.BICUBIC)
    panel, tap = None, None
    if (out / "card.png").exists():
        c = Image.open(out / "card.png").convert("RGBA")
        k = 930 / c.width
        tap = [v * k for v in json.loads((out / "card.json").read_text())]
        c = c.resize((930, round(c.height * k)), Image.LANCZOS)
        m = Image.new("L", c.size, 0)
        ImageDraw.Draw(m).rounded_rectangle((0, 0, c.width - 1, c.height - 1), 52, fill=255)
        panel = Image.new("RGBA", (c.width + 160, c.height + 160), (0, 0, 0, 0))
        glow = Image.new("L", panel.size, 0)
        glow.paste(m, (80, 80))
        panel.paste((255, 190, 90, 255), (0, 0), glow.filter(ImageFilter.GaussianBlur(30)).point(lambda v: v // 2))
        panel.paste(c, (80, 80), m)

    def dress(im, name, i, now):
        from PIL import ImageChops
        dust = Image.new("RGB", SIZE)
        for x, y, v, p, r in motes[:46 if name in ("wish", "plan", "letter", "ask") else 16]:
            q = gold[r]
            px, py = (x + .03 * np.sin(now * (.4 + v) + p * 6)) % 1, (y - now * (.012 + .03 * v)) % 1
            w = .35 + .65 * (.5 + .5 * np.sin(now * (1.5 + 2 * v) + p * 40))
            dust.paste(q.point(lambda a, w=w: int(a * w)), (int(px * 1160) - 40, int(py * 2000) - 40))
        if name in ("wish", "plan", "letter", "ask"):
            im = ImageChops.multiply(im, dusk)
        im = ImageChops.screen(im, dust)
        if name == "ask" and panel:
            t = i / FPS - .1
            if t > 0:
                press = 1 - .03 * np.exp(-((i / FPS - TAP) * 14) ** 2)
                s = (1 - np.exp(-t * 9) * np.cos(t * 13) * .35) * press
                a = min(1, t * 7)
                q = panel.resize((int(panel.width * s), int(panel.height * s)), Image.BICUBIC)
                q.putalpha(q.getchannel("A").point(lambda v: int(v * a)))
                x, y = 540 - q.width // 2, 1250 - q.height // 2
                im.paste(q, (x, y), q)
                if i / FPS > TAP - .5:
                    e = smooth((i / FPS - TAP + .5) / .45)
                    cx, cy = x + (tap[0] + 80) * s, y + (tap[1] + 80) * s + 260 * (1 - e)
                    d = Image.new("RGBA", (180, 180), (0, 0, 0, 0))
                    ImageDraw.Draw(d).ellipse((12, 12, 168, 168), fill=(255, 255, 255, 120), outline=(255, 255, 255, 255), width=7)
                    im.paste(d, (int(cx) - 90, int(cy) - 90), d)
        return im
    return {"style": style, "dress": dress, "joins": {"plan", "letter", "ask", "end"}, "tops": {"end": 330, "fly": 330}, "tune": tune, "push": "#fff0cf", "voice": 1.35}


def tune(secs, level):
    """A music box waltz with strings under it, in A minor with a raised sixth. level(t): 0 held, 1 the box, 2 everything."""
    import numpy as np
    from polish import T, Track, hz, noise, smooth as soft
    beat, box, air, low = 60 / 156, Track(secs + 2), Track(secs + 2), Track(secs + 2)
    bars = [(45, (57, 60, 64)), (50, (57, 62, 66)), (45, (57, 60, 64)), (43, (55, 59, 62)), (41, (57, 60, 65)), (48, (55, 60, 64)), (50, (57, 62, 65)), (40, (56, 59, 64))]
    line = [((0, 76), (2, 72)), ((0, 74), (1, 78), (2, 81)), ((0, 79), (1, 76), (2, 72)), ((0, 74), (2, 71)), ((0, 72), (1, 77), (2, 81)), ((0, 79), (2, 76)), ((0, 77), (1, 76), (2, 74)), ((0, 71), (1, 74), (2, 80))]

    def bell(m, d=1.6):
        x, f = T(d), hz(m)
        return (np.sin(2 * np.pi * f * x) * np.exp(-x * 3.2) + .45 * np.sin(2 * np.pi * f * 3.01 * x) * np.exp(-x * 8) + .22 * np.sin(2 * np.pi * f * 5.4 * x) * np.exp(-x * 20)) * np.minimum(1, x * 1200)
    rnd = np.random.default_rng(5)
    for b in range(int(secs / beat / 3) + 1):
        t, (root, ch) = b * beat * 3, bars[b % 8]
        lv = level(t)
        for q, m in line[b % 8]:
            for d, v in ((0, 1), (.31, .22), (.62, .1)):
                box.put(t + q * beat + d, bell(m + (12 if lv == 2 and b % 16 > 7 else 0)), (.17 if lv else .08) * v, .3 if d else -.12)
        s = beat * 3 + .5
        x = T(s)
        env = np.minimum(1, x * 3.2) * np.minimum(1, (s - x) * 2.2)
        for j, m in enumerate(ch + ((ch[0] + 12, ch[1] + 12) if lv == 2 else ())):
            for pan, dt in ((-.7, -.07), (.7, .06), (0, .01)):
                f = hz(m + dt) * (1 + .0025 * np.sin(2 * np.pi * 5.2 * x + j))
                ph = np.cumsum(f) / 48000 + rnd.random()
                air.put(t, (2 * (ph % 1) - 1) * env, (.012, .022, .042)[lv], pan)
        x = T(1.1)
        low.put(t, np.sin(2 * np.pi * hz(root - 12) * x) * np.exp(-x * (2.4 if lv == 2 else 3)) * np.minimum(1, x * 200), (.1, .22, .36)[lv])
        if lv:
            for q in (1, 2):
                for m in ch:
                    x = T(.5)
                    low.put(t + q * beat, np.sin(2 * np.pi * hz(m) * x + .8 * np.sin(2 * np.pi * hz(m) * 2 * x) * np.exp(-x * 14)) * np.exp(-x * 9), .035 * lv, .25)
        if lv == 2:
            x = T(.7)
            low.put(t, np.sin(2 * np.pi * (52 * x + 1.1 * (1 - np.exp(-x * 20)))) * np.exp(-x * 5), .5)
            for q in range(6):
                box.put(t + q * beat / 2, noise(.12, 12000, 34, b * 7 + q, 5000), .05 if q % 2 else .085, .4 if q % 2 else -.4)
    up = sum(q for _, q in SHOTS[:-2])                             # the letters leave: bells run up under them, twice
    for r in (0, 1.15):
        for k, m in enumerate((69, 71, 72, 76, 78, 81, 83, 84, 88, 90, 93, 95, 96)):
            box.put(up + .12 + r + k * .07, bell(m, 1.4), .1, -.6 + k * .1)
    n = min(len(box.x), int((secs + 3) * 48000))
    out = np.stack([box.x[:n, c] + soft(air.x[:n, c], 2600) + soft(low.x[:n, c], 1500) for c in (0, 1)], 1)
    gain = soft(np.array([(.95, 1.2, 2.0)[level(k / 100)] for k in range(int(n / 480) + 1)]).repeat(480)[:n], 3)
    return out * gain[:, None] * 1.5


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("out", type=Path)
    ap.add_argument("--only")
    ap.add_argument("--every", type=int, default=1, help="film one frame in N, for a look")
    ap.add_argument("--stills", default="", help="a sheet of the finished film at these seconds")
    ap.add_argument("--cut", action="store_true")
    ap.add_argument("--seed", action="store_true", help=argparse.SUPPRESS)
    a = ap.parse_args()
    out = a.out.resolve()
    if a.seed:
        return seed(out)
    out.mkdir(parents=True, exist_ok=True)
    want = lambda s, i: i % a.every == 0
    if not a.cut:
        home = out / "home"
        env = {**os.environ, "AGENTOS_HOME": str(home), "HOME": str(home), "AGENTOS_VAULT_KEYRING": "0", "AGENTOS_NO_ACCOUNT_STEP": "1", "PYTHONPATH": str(ROOT)}
        if a.only in (None, "room"):
            import shutil
            shutil.rmtree(home, ignore_errors=True)
            home.mkdir()
            (home / "config.json").write_text(json.dumps({"setup_complete": True, "agent_name": "Bento", "browser": {"auto": False}}))
            (out / "eyes.json").write_text(json.dumps(eyes()))
            subprocess.run([os.environ.get("BENTO_PY", sys.executable), __file__, str(out), "--seed"], env=env, cwd=ROOT, check=True)
            card(out, env)
            room(out, want)
        for n in ("lake", "halls", "fly"):
            if a.only in (None, n):
                castle(n, out, want)
    from polish import cut
    (out / "events.json").write_text(json.dumps([["lake", 3.4, "whoosh"], ["letter", 1.5, "soft"], ["fly", .02, "yes"]]))
    at, t = {}, 0
    for n, s in SHOTS:
        at[n], t = t, t + s
    level = lambda x: 1 if x < at["lake"] + 3.4 else 2 if x < at["wish"] else 1 if x < at["letter"] else 0 if x < at["fly"] - .2 else 2
    print(cut(out, "winter", SHOTS, "bento-castle", stills=[float(x) for x in a.stills.split(",")] if a.stills else (), level=level, tap=at["ask"] + TAP, look=look(out)))


if __name__ == "__main__":
    sys.path.insert(0, str(HERE))
    main()
