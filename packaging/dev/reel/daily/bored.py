"""Daily video: bored, so Bento builds a game. It opens on the question (who is the final boss?), holds it
through the ask, the build and the first level, and closes it when the boss turns out to be you.

    BENTO_PY=.venv/bin/python python packaging/dev/reel/daily/bored.py OUT          # the whole film
    ... bored.py OUT --stills 1.0,9.5,18                                              # only these moments

The chat, the saved app and the game being played are real, on a phone-sized page with its clock held.
The model is stage.py's scripted one and the game is games/get-to-yes.html, written beforehand."""
import argparse
import base64
import json
import sys
import wave
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).parent))
sys.path.insert(0, str(Path(__file__).resolve().parents[4]))
from cut import CAPTION, RATE, assemble
from stage import FPS, PORT, H, Stage, W

SHOTS = [("who", 3.0), ("ask", 2.6), ("built", 2.6), ("play", 4.8), ("boss", 10.0), ("end", 3.6)]
ASK = "I'm bored. Build me a game."
NAME = "Get to Yes"
NEXT = "Next: I give them a goal,<br>then I go to sleep."
KEYS = 16                                                        # letters a second
TAP = 1.9                                                       # in "built": the finger opens the game
HERO = {"skin": 3, "style": "curly", "hair": 4, "pants": 4, "glasses": True, "outfit": "blazer", "hue": 172}
YOU = {"skin": 2, "style": "spiky", "hair": 0, "pants": 1, "glasses": False, "outfit": "hoodie", "hue": 12}

CSS = CAPTION + """
#filmcap{top:74px;font-size:37px}
#toasts,#aibubble,#pops,.appver,.pstrip,#feed .mbar,#topbar{display:none!important}
#feed .whomdl,#feed .tstat{display:none!important}
#chat{margin-top:104px}
#filmcap.ink{color:#1b1a26;text-shadow:none}#filmcap.ink em{color:#5135d9}
#filmtap{position:fixed;width:52px;height:52px;margin:-26px;border-radius:50%;background:rgba(255,255,255,.42);border:3px solid #fff;
 box-shadow:0 2px 14px rgba(0,0,0,.4);z-index:2000001;pointer-events:none;opacity:0}
*,*:before,*:after{animation:none!important;transition:none!important}"""
JS = """()=>{for(const id of ['filmcap','filmtap']){const d=document.createElement('div');d.id=id;document.body.appendChild(d)}
const c=document.getElementById('filmcap'),f=document.getElementById('filmtap');
window.filmCap=(h,q,ink)=>{c.className=ink?'ink':'';if(c._h!==h){c.innerHTML=h;c._h=h}c.style.opacity=q;c.style.transform='translateY('+(1-q)*14+'px) scale('+(.94+.06*q)+')'};
window.filmFinger=(x,y,on)=>{f.style.left=x+'px';f.style.top=y+'px';f.style.opacity=on}}"""
# The game's own frames, moved on one film frame at a time.
FRAME_CLOCK = """(()=>{if(window===window.top)return;let seed=77;Math.random=()=>{seed=seed*16807%2147483647;return seed/2147483647};
let q=[],now=0;window.requestAnimationFrame=f=>q.push(f);window.filmStep=ms=>{now+=ms;const r=q;q=[];r.forEach(f=>f(now))}})()"""
# How the film plays: keep under the nearest thing to clear, and out from under a NO.
BOT = """()=>{const y=heroY();let best=G.x,score=-1e9;for(let x=34;x<=W-34;x+=9){let s=-Math.abs(x-G.x)*.05;
for(const n of G.nos){const t=(y-n.y)/n.vy;if(t>-.15&&t<1.3){const d=Math.abs(n.x+n.vx*Math.max(0,t)-x);if(d<58)s-=(58-d)*(1.5-t)*4}}
for(const f of G.foes){const d=Math.abs(f.x-x);if(f.y>0&&f.y<y-60)s+=Math.max(0,60-d)*.09*(f.y/H+.4);if(f.y>y-140&&f.y<y+40&&d<62)s-=(62-d)*4}
if(G.boss)s-=Math.max(0,Math.abs(G.boss.x-x)-30)*.3;if(s>score){score=s;best=x}}return best}"""


def game():
    """The game as create_app takes it, with Bento's own people drawn in."""
    from agentos import avatars
    html = (Path(__file__).parent / "games/get-to-yes.html").read_text()
    for name, rec in (("HERO", HERO), ("BOSS", YOU)):
        html = html.replace("{{%s}}" % name, "data:image/png;base64," + base64.b64encode(avatars.png_of(avatars.clean(rec), scale=8)).decode())
    return {"name": NAME, "icon": "👾", "description": "Clear the work, then beat the boss.", "html": html}


class Phone(Stage):
    config = {"autonomy": "full"}

    def open(self, sync_playwright):
        self.pw = sync_playwright().start()
        self.b = self.pw.chromium.launch()
        c = self.b.new_context(viewport={"width": W, "height": H}, device_scale_factor=2.5, is_mobile=True, has_touch=True, reduced_motion="reduce")
        c.add_init_script("try{localStorage.setItem('theme.chosen','1')}catch(e){}")
        c.add_init_script(FRAME_CLOCK)
        self.p = p = c.new_page()
        self.cdp = c.new_cdp_session(p)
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

    def shot(self, path):
        r = self.cdp.send("Page.captureScreenshot", {"format": "jpeg", "quality": 93})
        Path(path).write_bytes(base64.b64decode(r["data"]))


class Film:
    def __init__(self, s, out, stills):
        self.s, self.p, self.out, self.stills, self.f, self.x = s, s.p, out, stills, None, W / 2
        self.events, self.reveal, self.yes = [], None, None

    def say(self, t, *lines, ink=False):
        """lines: (from, to, words)."""
        for a, b, words in lines:
            if a <= t < b:
                return self.p.evaluate("([h,q,i])=>filmCap(h,q,i)", [words, 1 if a < 0 else min(1, (t - a) * 6 + .15), ink])
        self.p.evaluate("()=>filmCap('',0)")

    def shoot(self, name, at):
        frames, start = self.out / name, sum(n for k, n in SHOTS[:[k for k, _ in SHOTS].index(name)])
        frames.mkdir(parents=True, exist_ok=True)
        for i in range(round(dict(SHOTS)[name] * FPS)):
            t = i / FPS
            at(t)
            if self.stills is None or any(abs(start + t - x) < .5 / FPS for x in self.stills):
                self.s.shot(frames / f"{i:05d}.jpg")
        print(name, "filmed", flush=True)

    # the game
    def find(self):
        for _ in range(100):
            for f in self.p.frames[1:]:
                if "/page" in f.url and f.evaluate("()=>typeof G!=='undefined'"):
                    self.f = f
                    self.box = self.p.evaluate("()=>{const r=[...document.querySelectorAll('iframe')].find(f=>/page/.test(f.src)).getBoundingClientRect();return [r.x,r.y,r.width,r.height]}")
                    return
            self.p.wait_for_timeout(100)
        raise SystemExit("the game never opened")

    def play(self, ms=1000 / FPS, shown=True, shot=None, t=0):
        want = self.f.evaluate(BOT)
        self.x += max(-15, min(15, want - self.x)) * min(1, ms / 33)
        y = self.box[1] + self.box[3] - 62
        self.p.mouse.move(self.box[0] + self.x, y)
        n = self.f.evaluate("ms=>{const n=G.ev.length;filmStep(ms);return G.ev.slice(n).map(e=>e[0])}", ms)
        if shown:
            self.events += [(shot, round(t, 3), e) for e in n]
            self.p.evaluate("([x,y])=>filmFinger(x,y,.85)", [self.box[0] + self.x, y])
        return n

    def until(self, js, most=4000):
        for _ in range(most):
            if self.f.evaluate(js):
                return
            self.play(1000 / FPS, shown=False)
        raise SystemExit(f"the game never got to {js}: " + str(self.f.evaluate("()=>[G.mode,G.t-G.at,G.lives,G.boss&&G.boss.hp]")))


def film(out, stills):
    with Phone(out / "stage", CSS) as s:
        f, p = Film(s, out, stills), s.p
        p.evaluate("()=>openApp('chat')")
        p.wait_for_timeout(1500)

        def ask(t):
            p.evaluate("v=>{const i=document.getElementById('input');i.value=v;i.dispatchEvent(new Event('input',{bubbles:true}))}", ASK[:int(max(0, t - .3) * KEYS)])
            f.say(t, (0, 9, "All I said<br>was <em>this</em>"), ink=True)
        f.shoot("ask", ask)
        p.evaluate("()=>send()")
        p.wait_for_selector("#feed .made-row .made-open", timeout=60000)
        p.wait_for_timeout(1500)
        p.evaluate("()=>{const c=document.getElementById('chat');c.scrollTop=c.scrollHeight}")
        p.wait_for_timeout(300)
        r = p.evaluate("()=>{const r=[...document.querySelectorAll('#feed .made-row .made-open')].pop().getBoundingClientRect();return [r.x+r.width/2,r.y+r.height/2]}")

        def built(t):
            f.say(t, (0, 9, "It built<br>a <em>real game</em>"), ink=True)
            q = max(0, min(1, (t - TAP + .5) * 3))
            p.evaluate("([x,y,o])=>filmFinger(x,y,o)", [r[0] + 60 * (1 - q), r[1] + 90 * (1 - q), q * (.6 if TAP <= t < TAP + .2 else .95)])
        f.shoot("built", built)
        p.evaluate("()=>[...document.querySelectorAll('#feed .made-row .made-open')].pop().click()")
        p.wait_for_timeout(1500)
        f.find()
        f.f.evaluate("()=>{for(let i=0;i<20;i++)filmStep(33)}")
        box = f.box

        def level(t):
            f.say(t, (0, 2.1, "I play <em>the AI</em>"), (2.1, 9, "It clears my work.<br>Then <em>the boss</em> comes"))
            if t < .75:
                f.f.evaluate("ms=>filmStep(ms)", 1000 / FPS)
                q = min(1, t * 3)
                p.evaluate("([x,y,o])=>filmFinger(x,y,o)", [box[0] + W / 2, box[1] + box[3] * .61 + 108, q * .9])
                return
            if not f.f.evaluate("()=>G.mode==='play'"):
                p.mouse.click(box[0] + W / 2, box[1] + box[3] * .61 + 108)
                f.until("()=>G.foes.length>4&&G.foes[0].y>H*.42")
            f.play(shot="play", t=t)
        f.shoot("play", level)

        f.until("()=>!!G.boss")
        f.until("()=>G.boss.t>1.3")

        def who(t):                                             # the same moment, slowed down: nobody is named yet
            f.say(t, (-1, 9, "My AI built me a game.<br>Who's the <em>final boss</em>?"))
            f.play(1000 / FPS * .15, shot="who", t=t)
        f.shoot("who", who)

        def boss(t):
            f.play(1000 / FPS * (.3 if not f.reveal else 1), shot="boss", t=t)
            f.reveal = f.reveal or (t if f.f.evaluate("()=>G.boss.t>=2.3") else None)
            f.yes = f.yes or (t if f.f.evaluate("()=>G.boss.out>=.75") else None)
            a, z = f.reveal or 99, f.yes or 99
            f.say(t, (0, a, "And the final boss is…"), (a, min(z, a + 2), "<em>Me</em>"), (a + 2, z, "My only attack<br>is saying <em>no</em>"),
                  (z, 99, "It won when<br>I said <em>yes</em>"))
        f.shoot("boss", boss)
        print("revealed at", f.reveal, "yes at", f.yes)
        (out / "events.json").write_text(json.dumps({"events": f.events, "reveal": f.reveal, "yes": f.yes}))


def music(path, secs, start):
    """A chip tune and the game's own hits, all made from sums. It stops for a heartbeat while the boss comes down."""
    d = json.loads((path.parent / "events.json").read_text())
    n = int(secs * RATE)
    out, rnd = np.zeros(n), np.random.default_rng(5)
    T = lambda s: np.arange(int(s * RATE)) / RATE
    hz = lambda m: 440 * 2 ** ((m - 69) / 12)

    def put(at, x, vol):
        i = int(at * RATE)
        if 0 <= i < n:
            out[i:i + len(x)] += x[:n - i] * vol

    def chip(m, s, duty=.5, dec=6):
        t = T(s)
        x = sum(np.sin(2 * np.pi * hz(m) * k * t) * np.sin(np.pi * k * duty) / k for k in range(1, 12))
        return x * np.exp(-t * dec) * np.minimum(1, t * 600) * np.minimum(1, (s - t) * 200)

    def thump(f=48, s=.3):
        t = T(s)
        return np.sin(2 * np.pi * (f * t + 3 * (1 - np.exp(-t * 30)))) * np.exp(-t * 11)
    B, eighth = start["boss"], 60 / 138 / 2
    reveal, yes = B + d["reveal"], B + d["yes"]
    quiet = lambda t: t < start["ask"] or B <= t < reveal or yes - .75 <= t < yes
    chords = [(45, [69, 72, 76]), (41, [69, 72, 77]), (48, [67, 72, 76]), (43, [67, 71, 74])]
    line = [0, 1, 2, 1, 0, 2, 1, 2]
    k = 0
    while k * eighth < secs - .6:
        at = k * eighth
        root, ch = chords[(k // 8) % 4]
        if quiet(at):
            if k % 6 in (0, 1):
                put(at, thump(44), .75 if k % 6 == 0 else .5)
            if k % 12 == 0:
                t = T(2.4)
                put(at, np.sin(2 * np.pi * hz(45) * t + 2 * np.sin(2 * np.pi * 5 * t)) * np.sin(np.pi * t / 2.4) ** 2, .1)
        else:
            full = start["play"] <= at < start["end"]
            put(at, chip(ch[line[k % 8]] + (12 if k % 16 > 11 else 0), .2, .25, 12), .085 if full else .06)
            if k % 2 == 0:
                put(at, chip(root, .22, .5, 8), .13 if full else .08)
            if full and k % 4 == 0:
                put(at, thump(), .5)
            if full and k % 4 == 2:
                t = T(.12)
                put(at, rnd.standard_normal(len(t)) * np.exp(-t * 38), .1)
        k += 1

    def sweep(a, b, s):
        t = T(s)
        return np.sign(np.sin(2 * np.pi * (a * t + (b - a) * t * t / 2 / s))) * np.exp(-t * 5 / s) * .6
    fx = {"shot": (sweep(1300, 500, .06), .035), "hit": (sweep(500, 1500, .11), .14), "ouch": (sweep(300, 180, .05), .09),
          "no": (sweep(210, 90, .22), .28), "hurt": (sweep(260, 60, .3), .25), "win": (sweep(900, 80, .7), .2)}
    for shot, t, e in d["events"]:
        if e in fx and shot != "who":
            put(start[shot] + t, *fx[e])
    t = T(.6)
    for at in (reveal, yes):
        put(at, rnd.standard_normal(len(t)) * np.exp(-t * 9) * .5 + thump(40, .6), .75)
    for j, m in enumerate((72, 76, 79, 84, 88)):
        put(yes + .06 + j * .08, chip(m, .7, .25, 5), .17)
    t = T(.12)
    for at in (start["ask"], start["built"], start["play"], start["play"] + 2.1):
        put(at, np.sin(2 * np.pi * (420 * t + 1500 * t * t)) * np.exp(-t * 34), .24)
    for i in range(len(ASK)):
        t = T(.03)
        put(start["ask"] + .3 + i / KEYS, rnd.standard_normal(len(t)) * np.exp(-t * 260), .11)
    for at in (start["built"] + TAP, start["play"] + .7):
        put(at, chip(84, .12, .25, 20), .16)
    out *= np.minimum(1, np.minimum(np.arange(n) / (.01 * RATE), (n - np.arange(n)) / (.9 * RATE)))
    x = np.repeat((np.tanh(out * 1.2) * 30000).astype("<i2")[:, None], 2, 1)
    with wave.open(str(path), "wb") as w:
        w.setnchannels(2), w.setsampwidth(2), w.setframerate(RATE)
        w.writeframes(x.tobytes())


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("out", type=Path)
    ap.add_argument("--stills")
    ap.add_argument("--cut", action="store_true", help="only put the filmed frames together")
    a = ap.parse_args()
    out = a.out.resolve()
    out.mkdir(parents=True, exist_ok=True)
    if not a.cut:
        (out / "app.json").write_text(json.dumps(game()))
        Phone.env = {"FILM_APP": str(out / "app.json"), "FILM_WORK_S": "0"}
        film(out, [float(x) for x in a.stills.split(",")] if a.stills else None)
    if not a.stills:
        print(assemble(out, SHOTS, "bento-game", line="Bored?<br>Ask it for a game.", next_line=NEXT, music=music))


if __name__ == "__main__":
    main()
