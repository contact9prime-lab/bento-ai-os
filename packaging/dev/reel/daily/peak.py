"""Daily video: the new hill town (Highstair) on New Year's Eve. It looks like a photo and it is a desktop: it grows with every
team, its halls open when somebody works, and it never goes dark.

    BENTO_PY=.venv/bin/python python packaging/dev/reel/daily/peak.py OUT --take NAME [--every 15]    film one take
    ... peak.py OUT --stills 1,5      a sheet of those seconds · --thumb · (nothing) put it together, sound and all

The town, its halls, what each team brings and the light are Bento's own, drawn by a real server. Added for the film: the
camera, the words, the window it stands in and the fireworks."""
import argparse
import json
import os
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
TEAMS = [("Design", "violet", [("iris", "Designer"), ("otto", "Illustrator")]), ("Sales", "amber", [("bo", "Sales"), ("nora", "Copywriter")]),
         ("Research", "sky", [("dana", "Researcher"), ("finn", "Analyst")]), ("Engineering", "teal", [("kai", "Lead engineer"), ("mila", "Engineer")]),
         ("Marketing", "pink", [("omar", "Marketing"), ("maya", "Editor")]), ("Finance", "lime", [("asha", "Finance")]), ("Operations", "orange", [("ada", "Operations"), ("lena", "Planner")]),
         ("Support", "rose", [("sam", "Support")]), ("People", "blue", [("tom", "People")])]
# The camera in the town's own directions: right, towards you, up. [seconds, eye, looked at, lens]
EYE = """([p,l,fov])=>{const c=OF3.cam,a=trXZ(p[0],p[1]),b=trXZ(l[0],l[1]);OF3.anim=null;OF3.userMoved=true;of3Frame({x:0,z:0,h:20});c.clearViewOffset();c.fov=fov;c.near=1;c.far=900;
OF3.cam.clearViewOffset();OF3.cam.fov=fov;OF3.cam.near=1;OF3.cam.far=900;OF3.cam.aspect=OF3.cw/OF3.ch;OF3.cam.position.set(a[0],p[2],a[1]);OF3.cam.lookAt(b[0],l[2],b[1]);OF3.cam.updateProjectionMatrix();OF3.cam.updateMatrixWorld()}"""


def probe(out, teams, views, hour=17.62):
    """A few pictures from given places, to choose a camera by."""
    from cut import CSS, JS
    s = town(out, teams, hour)
    with s:
        s.p.evaluate(JS)
        ready(s, hour)
        for k, v in enumerate(views):
            t = time.time()
            draw(s, v, out / f"p{k}.jpg")
            print(k, round(time.time() - t, 1), "s", flush=True)


def town(out, teams, hour):
    os.environ["FILM_PEOPLE"] = json.dumps(TEAMS[:teams])
    import stage
    from cut import CSS
    return stage.Stage(out / f"stage-{teams}-{stage.PORT}", CSS + ".of3-ui,.tq-more,#filmcap{display:none!important}", hour=hour)


def ready(s, hour):
    """The town is opened as a person does it, and its clock stands still."""
    import urllib.request

    import stage
    r = urllib.request.Request(f"http://127.0.0.1:{stage.PORT}/api/office/towns/highstair/open", data=b"{}", headers={"Content-Type": "application/json"})
    urllib.request.urlopen(r, timeout=60).read()
    s.p.evaluate("()=>{filmStep(16)}")
    s.p.evaluate("()=>officeLoad&&officeLoad()") if s.p.evaluate("()=>typeof officeLoad==='function'") else None
    for _ in range(60):
        s.step(draw=False)
        if s.p.evaluate("()=>trOn()&&!!TR.u&&!!OFFICE.L"):
            break
        s.p.wait_for_timeout(500)
    s.p.evaluate("h=>{localStorage.setItem('island.hour',h);islLight()}", str(hour))
    s.skip(3)


def draw(s, v, path):
    s.p.evaluate("e=>{(%s)(e);OF3.r.shadowMap.needsUpdate=true;of3DrawNow()}" % EYE, v)
    s.shot(path)


FPS = 30
# take: (seconds, teams, the hour from and to, the camera's keys: [second, eye, looked at, lens])
TAKES = {
    "photo": (2.4, 6, (17.62, 17.62), [(0, (3, 122, 23), (0, -6, 10.6), 19), (2.4, (0, 104, 21), (0, -6, 10.2), 19)]),
    "halls": (2.4, 6, (17.62, 17.62), [(0, (-5, 47, 13), (0, -6, 6.6), 34), (2.4, (2.2, 17, 4.8), (-.4, -8, 4), 48)]),
    "grow2": (.8, 2, (17.62, 17.62), None), "grow4": (.8, 4, (17.62, 17.62), None), "grow6": (.8, 6, (17.62, 17.62), None), "grow9": (1.4, 9, (17.62, 17.62), None),
    "market": (2.2, 6, (17.62, 17.62), "market"), "dome": (2.4, 6, (17.62, 17.62), "dome"),
    "sun": (3.1, 6, (16.35, 20.6), [(0, (-9, 74, 19), (0, -6, 8.6), 25), (3.1, (4, 68, 16), (0, -6, 8.8), 25)]),
    "night": (10.8, 6, (22, 22), [(0, (3, 58, 11), (0, -6, 11), 34), (3, (1.5, 48, 9), (0, -8, 13.5), 40), (10.8, (-1.8, 42, 8), (0, -8, 14.5), 42)])}
GROW = [(0, (-15, 60, 31), (0, 1, .5), 28), (2.4, (3, 82, 39), (0, 1, .5), 29), (3.8, (9, 90, 41), (0, 1, .5), 29.5)]
GROW_AT = {"grow2": 0, "grow4": .8, "grow6": 1.6, "grow9": 2.4}


def take(out, name, every=1, lane=(0, 1)):
    """One take, a picture a frame. The page's clock moves; the camera goes where it is told."""
    from cut import JS
    from winter import along
    secs, teams, (h0, h1), keys = TAKES[name]
    to = out / name
    to.mkdir(parents=True, exist_ok=True)
    with town(out, teams, h0) as s:
        s.p.evaluate(JS)
        # what each team brought, and where it stands
        s.p.evaluate("()=>{window.STOOD=[];const f=window.tgPaint;window.tgPaint=function(b,u,o){if(window.STOOD.length<400)STOOD.push([o.t,...trUF(o.x,o.z)]);return f.apply(this,arguments)}}")
        ready(s, h0)
        if isinstance(keys, str):
            at = [p for p in s.p.evaluate("()=>STOOD") if p[0] == keys]
            print(keys, at[:4], flush=True)
            _, u, f = max(at, key=lambda p: p[2])
            side = {"market": ((4.4, 7.6, 3.4), (2.0, 6.0, 2.6)), "dome": ((-5.6, 3.6, 3.2), (-4.0, 4.4, 2.4))}[keys[0][0] if isinstance(keys, list) else name]
            keys = [(0, (u + side[0][0], f + side[0][1], side[0][2]), (u, f, .9), 34), (secs, (u + side[1][0], f + side[1][1], side[1][2]), (u, f, 1.0), 34)]
        elif keys is None:
            keys = [(t - GROW_AT[name], *k) for t, *k in GROW]
        n = round(secs * FPS)
        for i in range(n):
            t = i / FPS
            if h1 != h0 and i % every == 0 and i % lane[1] == lane[0]:
                s.p.evaluate("h=>{localStorage.setItem('island.hour',h);islLight()}", str(round(h0 + (h1 - h0) * t / secs, 3)))
            s.step(draw=False)
            if i % every == 0 and i % lane[1] == lane[0] and not (to / f"{i:05d}.jpg").exists():
                draw(s, list(along(keys, t)), to / f"{i:05d}.jpg")
        print(name, n, flush=True)


def desk(out):
    """The desktop itself with the town on it, 1440x900, photographed large."""
    import stage
    keep = {"immersive": "1", "immersive.scene": "island", "immersive.town": "1", "theme.chosen": "1", "town.sound": "0", "world.quality": "high", "phone.shell": "0"}
    with town(out, 6, 17.62) as s:
        ready(s, 17.62)
        c = s.b.new_context(viewport={"width": 1440, "height": 900}, device_scale_factor=2)
        c.add_init_script("(()=>{const o=%s;for(const k in o)localStorage.setItem(k,o[k])})()" % json.dumps(keep))
        p = c.new_page()
        p.set_default_timeout(120000)
        p.goto(f"http://127.0.0.1:{stage.PORT}/")
        p.evaluate("""()=>{const q=setInterval(()=>{if(typeof OF3==='object'&&OF3.r&&!OF3._held){OF3._held=1;OF3._draw=of3DrawNow;of3DrawNow=()=>{OF3.at=performance.now();OF3.dirty=false};window.tuPace=()=>{}}},5)}""")
        p.wait_for_function("()=>window.OF3&&OF3.scene&&OF3._held&&ISL.water&&OFFICE.L&&trOn()")
        p.wait_for_timeout(2500)
        png = p.evaluate("""()=>{localStorage.setItem('island.hour','17.62');islLight();OF3.r.setPixelRatio(2);OF3.r.setSize(OF3.cw,OF3.ch,false);of3Fit();OF3.r.shadowMap.needsUpdate=true;OF3._draw();document.querySelectorAll('#pops .toast,#toasts .toast').forEach(x=>x.remove());[...document.querySelectorAll('#menubar *')].filter(x=>/fake-1/.test(x.textContent)&&x.closest('#menubar')!==x&&x.getBoundingClientRect().width<400).forEach(x=>x.style.visibility='hidden');return OF3.cv.toDataURL('image/png')}""")
        p.evaluate("""u=>{const i=new Image();i.src=u;i.style.cssText='position:absolute;left:0;top:0;width:'+OF3.cv.clientWidth+'px;height:'+OF3.cv.clientHeight+'px';OF3.cv.after(i);return i.decode()}""", png)
        p.screenshot(path=str(out / "desk.jpg"), type="jpeg", quality=94)
        print("desk", flush=True)


# ---- put together ----
SPEED = 1.06                                                     # the narrator, a little quicker than they were bought
# line: (where it is in the bought file, when it is said in the film, what is shown with *the key words*, shown until)
SAID = {"photo": ((0, 1.60), .30, "This is *not a photo*", 2.3), "desk": ((1.93, 3.13), 2.45, "It's *my desktop*", 3.85), "halls": ((3.34, 6.66), 3.95, "Every hall down there is a team of *AI agents*", 7.2),
        "mine": ((6.98, 8.10), 7.30, "And they *work for me*", 9.0), "grow": ((8.32, 10.90), 9.15, "Hire a team and *the town grows*", 12.0), "market": ((11.08, 12.74), 12.12, "Sales builds *a market*", 13.95),
        "dome": ((13.15, 15.14), 14.05, "Research *an observatory*", 16.2), "sun": ((18.09, 20.93), 16.35, "The sun goes down *They keep going*", 19.3), "off": ((21.20, 23.80), 19.55, "But tonight? They get *the night off*", 22.3),
        "year": ((24.0, 26.28), 23.75, "*Happy New Year* from Bento", 26.45), "hire": ((26.49, 29.15), 26.75, "So who would you *hire first?*", 99)}
SHOTS = {"photo": (0, 2.3), "desk": (2.3, 4.85), "halls": (7.15, 1.9), "grow2": (9.05, .65), "grow4": (9.7, .65), "grow6": (10.35, .65), "grow9": (11.0, 1.05), "market": (12.05, 1.9), "dome": (13.95, 2.25), "sun": (16.2, 3.1), "night": (19.3, 10.8)}
OPEN = 22.5                                                      # the first firework
FIRE = [(0, 560, 470, 1.25, "#ffa62e", "#ffe08a"), (.75, 250, 640, .8, "#ff3b63", "#ff9db2"), (1.2, 850, 560, .95, "#3d9bff", "#a9d6ff"), (1.95, 420, 380, 1.1, "#a46bff", "#ffd36b"), (2.5, 800, 700, .75, "#3dffa0", "#c4ffdf"),
        (3.1, 230, 520, 1.0, "#ffcf5a", "#ff8a4a"), (3.7, 700, 420, 1.3, "#ff6a5a", "#ffe0b0"), (4.5, 380, 660, .8, "#6fd8ff", "#ffffff"), (5.0, 870, 500, 1.0, "#ffd86a", "#fff6d8"), (5.6, 540, 400, 1.35, "#ff8ac2", "#ffe9a8"), (6.3, 240, 560, .9, "#9fa8ff", "#ffffff")]
SECS = 30.1
MUSIC_OPENS = 24.0                                               # where the bought music lets go


def plan(out):
    caps = []
    for k, ((a, b), at, text, to) in SAID.items():
        caps.append({"say": text.replace("*", ""), "key": text.split("*")[1], "dur": (b - a) / SPEED, "at": at, "from": max(0, at - .02), "to": min(to, SECS + 9), "low": {"halls": 1390, "off": 1130, "year": 1130, "hire": 1130}.get(k, 0)})
    order = list(SHOTS)
    films = {n: len(list((out / n).glob("*.jpg"))) for n in order if (out / n).is_dir()}
    (out / "film.json").write_text(json.dumps({"caps": caps, "shots": {**SHOTS, "_order": order}, "films": films, "hours": TAKES["sun"][2], "urlAt": 23.75 - SHOTS["night"][0], "fire": [[OPEN - SHOTS["night"][0] + t, *r] for t, *r in FIRE]}))


def sound(out, audio):
    """The bought narrator, music and fireworks (OUT/audio: voice.wav, music.mp3, fire.wav), with whooshes made from sums."""
    import subprocess
    import wave

    import numpy as np
    import polish as po
    R = po.RATE

    def load(f, *flt):
        r = subprocess.run(["ffmpeg", "-v", "error", "-i", str(audio / f), *flt, "-ac", "2", "-ar", str(R), "-f", "f32le", "-"], capture_output=True, check=True)
        return np.frombuffer(r.stdout, "<f4").reshape(-1, 2).astype(float)
    n = int(SECS * R)
    voice, fx = np.zeros((n + 5 * R, 2)), po.Track(SECS + 2)
    for (a, b), at, *_ in SAID.values():
        x = load("voice.wav", "-af", f"atrim={a}:{b},asetpts=PTS-STARTPTS,highpass=f=75,atempo={SPEED},afade=t=in:d=0.015,areverse,afade=t=in:d=0.04,areverse")
        voice[int(at * R):int(at * R) + len(x)] += x
    v = np.abs(voice[:, 0])
    voice *= .16 / np.sqrt(np.mean(v[v > .02] ** 2))
    music = load("music.mp3")
    lead = int((OPEN - MUSIC_OPENS) * R)                          # its release falls on the first firework
    music = np.vstack([np.zeros((max(0, lead), 2)), music[max(0, -lead):], np.zeros((n, 2))])[:n]
    # quiet music is brought up, and it holds its breath before the first firework
    t = np.arange(n) / R
    music *= po.smooth(np.interp(t, [0, 14, 15, 21.3, 21.7, OPEN - .06, OPEN, SECS], [2.3, 2.3, 1.5, 1.5, .4, .4, 1.7, 1.7]), 9)[:, None]
    hold = po.smooth(np.convolve(np.abs(voice[:n, 0]), np.ones(R // 8) / (R // 8), "same"), 5)
    duck = 1 - .55 * np.clip(hold / .035, 0, 1)
    boom = load("fire.wav")
    q = np.zeros((n + 12 * R, 2))
    one = [boom[int(.92 * R):int(3.6 * R)], boom[int(4.2 * R):int(7.4 * R)]]
    for i, (t, _x, _y, size, *_c) in enumerate(FIRE):
        b, at = one[i % 2] * (.75 + .5 * size) * np.array([1.25 - _x / 1080 * .5, .75 + _x / 1080 * .5]), int((OPEN + t + .05) * R)
        q[at:at + len(b)] += b
    for i, name in enumerate(list(SHOTS)[1:]):
        t = SHOTS[name][0]
        x = po.T(.5)
        fx.put(t - .28, po.noise(.5, 2600, 0, i + 2, 250) * np.sin(np.pi * x / .5) ** 2, .30 if not name.startswith("grow") else .12)
        if name.startswith("grow"):                              # it lands
            x = po.T(.3)
            fx.put(t, np.sin(2 * np.pi * (55 * x + 3 * (1 - np.exp(-x * 30)))) * np.exp(-x * 12), .5)
    mix = voice[:n] * 1.0 + music * .62 * duck[:, None] + q[:n] * .8 * (.6 + .4 * duck)[:, None] + fx.x[:n] * .5
    mix *= np.minimum(1, (n - np.arange(n)) / (.9 * R))[:, None]
    mix = np.tanh(mix * 1.1)
    with wave.open(str(out / "sound.wav"), "wb") as w:
        w.setnchannels(2), w.setsampwidth(2), w.setframerate(R)
        w.writeframes((mix * 30000).astype("<i2").tobytes())


def together(out, stills, thumb):
    """Every frame from the filmed pictures, the words and the fireworks, by the page peak.html."""
    import concurrent.futures as cf
    import functools
    import http.server
    import shutil
    import subprocess
    import threading

    import maker
    ui = maker.ROOT / "agentos/ui/assets"

    class H(http.server.SimpleHTTPRequestHandler):
        def log_message(self, *a):
            pass

        def translate_path(self, path):
            path = path.split("?")[0]
            for a, b in (("/reel/", ui / "reel"), ("/f/", out)):
                if path.startswith(a):
                    return str(b / path[len(a):])
            return str({"/": HERE / "peak.html", "/film.json": out / "film.json", "/inter.woff2": ui / "InterVariable.woff2", "/mark.svg": maker.ROOT / "docs/brand/bento-mark.svg"}.get(path, out / "none"))
    plan(out)
    srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), functools.partial(H))
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    port = srv.server_address[1]
    if thumb:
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
        return subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(to / "%05d.jpg"), "-vf", f"scale=300:-1,tile=8x{-(-len(stills) // 8)}", "-frames:v", "1", str(out / "sheet.jpg")], check=True)
    sound(out, out / "audio")
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-framerate", str(FPS), "-i", str(to / "%05d.jpg"), "-i", str(out / "sound.wav"), "-filter_complex",
                    "[0:v]scale=in_range=pc:out_range=tv:out_color_matrix=bt709,format=yuv420p[v];[1:a]loudnorm=I=-14:TP=-1.2:LRA=11,aresample=48000[a]", "-map", "[v]", "-map", "[a]", "-t", f"{SECS:.3f}",
                    "-c:v", "libx264", "-preset", "medium", "-crf", "18", "-profile:v", "high", "-color_primaries", "bt709", "-color_trc", "bt709", "-colorspace", "bt709",
                    "-c:a", "aac", "-b:a", "192k", "-movflags", "+faststart", str(out / "bento-highstair.mp4")], check=True)


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("out", type=Path)
    ap.add_argument("--take", default="")
    ap.add_argument("--every", type=int, default=1)
    ap.add_argument("--probe", nargs=2, metavar=("TEAMS", "VIEWS"))
    ap.add_argument("--lane", default="0/1", help="one of N films every Nth frame, each with its own FILM_PORT")
    ap.add_argument("--stills", default="")
    ap.add_argument("--thumb", action="store_true")
    a = ap.parse_args()
    if a.probe:
        probe(a.out.resolve(), int(a.probe[0]), json.loads(a.probe[1]))
    for t in filter(None, a.take.split(",")):
        desk(a.out.resolve()) if t == "desk" else take(a.out.resolve(), t, a.every, tuple(int(x) for x in a.lane.split("/")))
    if not (a.probe or a.take):
        together(a.out.resolve(), [float(x) for x in a.stills.split(",") if x], a.thumb)
