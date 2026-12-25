"""Daily video: bored, so there is a game built in Bento. It opens on the question (who is the final boss?), holds
it through the ask and the first level, and closes it when the boss turns out to be you.

    python packaging/dev/reel/daily/voice.py OUT/voice bored                            # the lines, spoken
    BENTO_PY=.venv/bin/python python packaging/dev/reel/daily/bored.py OUT              # film it, then cut it
    ... bored.py OUT --only end,who      ... bored.py OUT --cut      ... bored.py OUT --cut --stills 1,9.5

The chat, the saved app and the game being played are real, on a phone-sized page with its clock held.
The model is stage.py's scripted one and the game is games/get-to-yes.html, written beforehand."""
import argparse
import base64
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
sys.path.insert(0, str(Path(__file__).resolve().parents[4]))
import polish
from stage import FPS, PORT, ROOT, H, Stage, W

SHOTS = [("who", 2.7), ("ask", 2.8), ("built", 1.1), ("play", 5.5), ("boss", 11.4), ("end", 6.5)]
AT = {n: sum(s for _, s in SHOTS[:i]) for i, (n, _) in enumerate(SHOTS)}
ASK = "I'm bored. Build me a game."
NAME = "Get to Yes"
KEYS = 14                                                        # letters a second
TAP = .62                                                       # in "built": the finger opens the game
HERO = {"skin": 3, "style": "curly", "hair": 4, "pants": 4, "glasses": True, "outfit": "blazer", "hue": 172}
YOU = {"skin": 2, "style": "spiky", "hair": 0, "pants": 1, "glasses": False, "outfit": "hoodie", "hue": 12}

CSS = """
#toasts,#aibubble,#pops,.appver,.pstrip,#feed .mbar,#topbar{display:none!important}
#feed .whomdl,#feed .tstat{display:none!important}
body.film-game *{transform:none!important;filter:none!important;backdrop-filter:none!important;contain:none!important;overflow:visible}
body.film-game #ptabs{display:none!important}
body.film-game iframe[src*="/page"]{position:fixed!important;inset:0!important;width:100vw!important;height:100vh!important;z-index:2147483000!important;border:0!important;border-radius:0!important}
#filmtap{position:fixed;width:44px;height:44px;margin:-22px;border-radius:50%;background:rgba(255,255,255,.4);border:3px solid #fff;
 box-shadow:0 2px 14px rgba(0,0,0,.5);z-index:2000001;pointer-events:none;opacity:0}
*,*:before,*:after{animation:none!important;transition:none!important}"""
JS = """()=>{const f=document.createElement('div');f.id='filmtap';document.body.appendChild(f);
window.filmFinger=(x,y,on)=>{f.style.left=x+'px';f.style.top=y+'px';f.style.opacity=on}}"""
# The game's own frames, moved on one film frame at a time.
FRAME_CLOCK = """(()=>{if(window===window.top)return;let seed=77;Math.random=()=>{seed=seed*16807%2147483647;return seed/2147483647};
let q=[],now=0;window.requestAnimationFrame=f=>q.push(f);window.filmStep=ms=>{now+=ms;const r=q;q=[];r.forEach(f=>f(now))}})()"""
# How the film plays: keep under the nearest thing to clear, and out from under a NO.
BOT = """()=>{let best=G.x,score=-1e9;for(let x=-2.1;x<=2.1;x+=.15){let s=-Math.abs(x-G.x)*.5;
for(const n of G.nos){const p=n.m.position,t=-p.z/n.vz;if(t>-.1&&t<.8){const d=Math.abs(p.x+n.vx*Math.max(0,t)-x);if(d<1.2)s-=(1.2-d)*(1.6-t)*14}}
for(const f of G.foes){const p=f.m.position,d=Math.abs(p.x-x);if(p.z<-3)s+=Math.max(0,1.5-d)*(p.z>-34?3:1)*(1+p.z/90);if(p.z>-6&&p.z<2&&d<1.7)s-=(1.7-d)*20}
if(s>score){score=s;best=x}}return best}"""


def art(rec, views):
    """A person as rows of palette letters: the game gives them depth."""
    from agentos import avatars
    pal, out = [], {}
    line, avatars._outline = avatars._outline, lambda *a: None          # a solid figure needs no drawn edge
    for name, (view, frame) in views.items():
        w, h, px = avatars._soften(bytes(avatars.paint(rec, frame, view=view)), avatars.W, avatars.H)
        row = ""
        for i in range(0, len(px), 4):
            c = list(px[i:i + 3]) if px[i + 3] else None
            if c not in pal:
                pal.append(c)
            row += chr(48 + pal.index(c))
        out[name] = row
    avatars._outline = line
    return {"w": w, "h": h, "pal": pal, **out}


def game():
    """The game as create_app takes it: one file, with three.js and Bento's own people inside."""
    from agentos import avatars
    three = (ROOT / "agentos/ui/assets/three.module.min.js").read_text()
    head, names = three.rsplit("export{", 1)
    names = ",".join(f"{b or a}:{a}" for a, _, b in (n.strip().partition(" as ") for n in names[:names.index("}")].split(",")))
    lib = "const THREE=(()=>{" + head + "return{" + names + "}})();"
    people = {"hero": art(avatars.clean(HERO), {"front": ("front", 0), "back": ("back", 0)}),
              "boss": art(avatars.clean(YOU), {"front": ("front", 0), "smile": ("front", 2), "back": ("back", 0)})}
    html = (Path(__file__).parent / "games/get-to-yes.html").read_text()
    html = html.replace("/*THREE*/", lib.replace("</script", "<\\/script")).replace("/*ART*/null", json.dumps(people).replace("</", "<\\/"))
    return {"name": NAME, "icon": "👾", "description": "Clear the work, then beat the boss.", "html": html}


class Phone(Stage):
    config = {"autonomy": "full"}

    def open(self, sync_playwright):
        self.pw = sync_playwright().start()
        self.b = self.pw.chromium.launch(args=["--use-gl=angle", "--use-angle=swiftshader", "--enable-unsafe-swiftshader", "--ignore-gpu-blocklist"])
        c = self.b.new_context(viewport={"width": W, "height": H}, device_scale_factor=2.5, is_mobile=True, has_touch=True, reduced_motion="reduce")
        c.add_init_script("try{localStorage.setItem('theme','nova');localStorage.setItem('theme.chosen','1')}catch(e){}")
        c.add_init_script(FRAME_CLOCK)
        self.p = p = c.new_page()
        self.cdp = c.new_cdp_session(p)
        p.set_default_timeout(120000)
        p.on("pageerror", lambda e: print("page error:", e, flush=True))
        p.goto(f"http://127.0.0.1:{PORT}/")
        for who, rec in (("@agent", HERO), ("@me", YOU)):
            r = c.request.put(f"http://127.0.0.1:{PORT}/api/avatars/{who}", data=rec, headers={"Origin": f"http://127.0.0.1:{PORT}"})
            assert r.ok, r.text()
        p.reload()
        p.wait_for_selector("#ptabs", state="visible")
        p.wait_for_timeout(2500)
        p.add_style_tag(content=self.css)
        p.evaluate(JS)

    def shot(self, path, x=0, y=0, w=W):
        """A part of the page, drawn at the film's own size."""
        r = self.cdp.send("Page.captureScreenshot", {"format": "jpeg", "quality": 94, "captureBeyondViewport": False,
                                                     "clip": {"x": x, "y": y, "width": w, "height": w * H / W, "scale": W / w}})
        Path(path).write_bytes(base64.b64decode(r["data"]))


ease = lambda k: 1 - (1 - max(0, min(1, k))) ** 3


class Film:
    def __init__(self, s, out, only, every):
        self.s, self.p, self.out, self.only, self.every, self.f = s, s.p, out, only, every, None
        self.events = []

    def shoot(self, name, at):
        """at(t) moves things on and may give the part of the page to take. Shots left out still happen."""
        frames, take = self.out / name, not self.only or name in self.only
        frames.mkdir(parents=True, exist_ok=True)
        if self.f:
            self.f.evaluate("v=>{window.filmSkip=v}", not take)
        for i in range(round(dict(SHOTS)[name] * FPS)):
            draw = take and i % self.every == 0
            if self.f:
                self.f.evaluate("v=>{window.filmSkip=v}", not draw)
            part = at(i / FPS) or ()
            if draw:
                self.s.shot(frames / f"{i:05d}.jpg", *part)
        print(name, "filmed", flush=True)

    def find(self):
        for _ in range(100):
            for f in self.p.frames[1:]:
                if "/page" in f.url and f.evaluate("()=>typeof G!=='undefined'"):
                    self.f = f
                    return
            self.p.wait_for_timeout(100)
        raise SystemExit("the game never opened")

    def play(self, ms=1000 / FPS, shot=None, t=0):
        """One film frame of the game, with the bot's hand on it."""
        n = self.f.evaluate("([ms,bot])=>{const n=G.ev.length;if(G.mode==='play')G.want=eval(bot)();filmStep(ms);return G.ev.slice(n).map(e=>e[0])}", [ms, BOT])
        if shot:
            self.events += [(shot, round(t, 3), e) for e in n]
        return n

    def until(self, js, most=3000):
        self.f.evaluate("()=>{window.filmSkip=true}")
        for _ in range(most):
            if self.f.evaluate(js):
                return
            self.play()
        raise SystemExit(f"the game never got to {js}: " + str(self.f.evaluate("()=>[G.mode,G.t-G.at,G.lives,G.boss&&G.boss.hp]")))


def film(out, only, every):
    with Phone(out / "stage", CSS) as s:
        f, p = Film(s, out, only, every), s.p
        p.evaluate("()=>openApp('chat')")
        p.wait_for_timeout(1500)
        box = p.evaluate("()=>{const r=document.getElementById('input').getBoundingClientRect();return [r.x,r.y,r.width,r.height]}")

        def ask(t):
            p.evaluate("v=>{const i=document.getElementById('input');i.value=v;i.dispatchEvent(new Event('input',{bubbles:true}))}", ASK[:int(max(0, t - .25) * KEYS)])
            w = 340 - 66 * ease(t / 2.6)
            return max(0, box[0] - 50), min(H - w * H / W, box[1] - w * H / W * .62), w
        f.shoot("ask", ask)
        p.evaluate("()=>send()")
        p.wait_for_selector("#feed .made-row .made-open", timeout=60000)
        p.wait_for_timeout(1500)
        p.evaluate("()=>{const c=document.getElementById('chat');c.scrollTop=c.scrollHeight}")
        p.wait_for_timeout(300)
        r = p.evaluate("()=>{const r=[...document.querySelectorAll('#feed .made-row .made-open')].pop().getBoundingClientRect();return [r.x+r.width/2,r.y+r.height/2]}")

        def built(t):
            q = ease(t / (TAP - .1))
            p.evaluate("([x,y,o])=>filmFinger(x,y,o)", [r[0] + 70 * (1 - q), r[1] + 110 * (1 - q), q * (.55 if TAP <= t < TAP + .15 else .95)])
            w = 330 - 90 * ease(t / 1.1) - 60 * max(0, (t - TAP) / .5) ** 2
            return max(0, min(W - w, r[0] - w * .33)), max(0, min(H - w * H / W, r[1] - w * H / W * .58)), w
        f.shoot("built", built)
        p.evaluate("()=>[...document.querySelectorAll('#feed .made-row .made-open')].pop().click()")
        p.wait_for_timeout(2500)
        p.evaluate("()=>{filmFinger(0,0,0);document.body.classList.add('film-game')}")
        f.find()
        f.f.evaluate("()=>{window.filmSkip=true;for(let i=0;i<10;i++)filmStep(33);$('go').click()}")

        f.until("()=>{const h=G.ev.filter(e=>/hit/.test(e[0])).map(e=>e[0]);return h.length>5&&h.at(-1)==='hit2'}")
        f.shoot("play", lambda t: f.play(shot="play", t=t) and None)
        f.f.evaluate("()=>toBoss()")                                    # the rest of the level is the same work again
        f.shoot("boss", lambda t: f.play(shot="boss", t=t) and None)

        f.f.evaluate("()=>{start();toBoss()}")
        f.until("()=>G.boss.t>1.3")
        f.shoot("who", lambda t: f.play(1000 / FPS * .22, shot="who", t=t) and None)            # the same moment, slowed down

        # the last card is the game's own title view, and night falls on it for the next question
        f.f.evaluate("""()=>{start();G.mode='title';G.boss=null;lift=1.75;MOODS.night={top:'#040720',mid:'#14235c',low:'#3f3f8f',sun:'#aebfff',fog:'#1c2458',key:'#a9bcff',keyI:.8,hemi:.5,ground:'#141a3f'};
          for(let i=0;i<40;i++)filmStep(33)}""")

        def end(t):
            if t >= polish.say("bored", "next", AT) - AT["end"] - .1:
                f.f.evaluate("()=>{mood='night'}")
            f.f.evaluate("ms=>filmStep(ms)", 1000 / FPS)
        f.shoot("end", end)
        (out / "events.json").write_text(json.dumps(f.events))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("out", type=Path)
    ap.add_argument("--cut", action="store_true", help="only put the filmed frames together")
    ap.add_argument("--only", default="", help="film these shots, the others happen unseen")
    ap.add_argument("--every", type=int, default=1, help="film one frame in N, for a look")
    ap.add_argument("--stills", default="", help="finished frames at these seconds, as one sheet")
    a = ap.parse_args()
    out = a.out.resolve()
    out.mkdir(parents=True, exist_ok=True)
    if not a.cut:
        (out / "app.json").write_text(json.dumps(game()))
        Phone.env = {"FILM_APP": str(out / "app.json"), "FILM_WORK_S": "0"}
        film(out, [x for x in a.only.split(",") if x], a.every)
    reveal = AT["boss"] + next(t for s, t, e in json.loads((out / "events.json").read_text()) if e == "reveal")
    # the tune is held for the ask, runs for the level, and stops for a heartbeat while the boss is still a shadow
    level = lambda t: 1 if AT["ask"] <= t < AT["play"] else 0 if t < AT["ask"] or AT["boss"] <= t < reveal else 2
    print(polish.cut(out, "bored", SHOTS, "bento-game-2", [float(x) for x in a.stills.split(",") if x], level,
                     [AT["ask"] + .25 + i / KEYS for i in range(len(ASK))], AT["built"] + TAP))


if __name__ == "__main__":
    main()
