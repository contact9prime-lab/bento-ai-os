"""From filmed frames to the finished video: words that arrive as they are said, glow, camera punches, music, hits
and the narrator. Redoing any of it never films again: `cut` reads the frames and the lines in voice.py."""
import base64
import json
import subprocess
import wave
from pathlib import Path

import numpy as np
from PIL import Image, ImageChops, ImageFilter
from voice import LINES

ROOT = Path(__file__).resolve().parents[4]
FPS, RATE, SIZE = 30, 48000, (1080, 1920)

STYLE = """*{margin:0}body{width:1080px;height:1920px;background:transparent;font-family:Inter;text-align:center;overflow:hidden;color:#fff}
#c{position:absolute;left:30px;right:30px;font-weight:900;font-size:98px;line-height:1.06;letter-spacing:-.045em}
#c span{display:inline-block;-webkit-text-stroke:20px #1b0f33;paint-order:stroke fill;filter:drop-shadow(0 8px 0 #1b0f33)}
#c .k{color:#ffd83d}#c .off{visibility:hidden}#c.big{font-size:190px}
#e{position:absolute;inset:0}#e img{position:absolute;left:465px;top:104px;width:150px}
#e b{position:absolute;left:0;right:0;bottom:120px}#e b i{font:800 54px Inter;letter-spacing:-.02em;background:#fff;color:#4326c9;padding:26px 54px;border-radius:99px;display:inline-block;box-shadow:0 10px 0 #1b0f3355}"""


def seconds(path):
    with wave.open(str(path)) as w:
        return w.getnframes() / w.getframerate()


def say(film, line, at):
    shot, off = LINES[film][line][:2]
    return at[shot] + off


def words(out, film, at, look):
    """Each state of each line as a picture: [(from, to, file, first)]. A word lights up when it is said."""
    from playwright.sync_api import sync_playwright
    d = out / "words"
    d.mkdir(exist_ok=True)
    mark = base64.b64encode((ROOT / "docs/brand/bento-mark.svg").read_bytes()).decode()
    states, order = [], list(LINES[film])
    with sync_playwright() as p:
        b = p.chromium.launch()
        g = b.new_page(viewport={"width": 1080, "height": 1920})
        css = STYLE + look.get("style", "")
        g.set_content(f"<style>{css}</style><div id=c>x</div>")
        g.evaluate("()=>document.fonts.ready")
        for li, name in enumerate(order):
            shot, off, said, shown, how = LINES[film][name]
            t0, dur = at[shot] + off, seconds(out / "voice" / f"{name}.wav")
            t1 = min(t0 + dur + .5, say(film, order[li + 1], at) if li + 1 < len(order) else 1e9)
            key, toks = False, []
            for r, row in enumerate(shown.split("|")):
                for w in row.split():
                    key = key or w.startswith("*")
                    toks.append((r, w.replace("*", ""), key))
                    if w.rstrip(".,?!").endswith("*") or w.endswith("*"):
                        key = False
            # how long each word takes to say, near enough: its letters, and a breath after a stop
            size = [len(w) + 1.5 + (5 if w[-1] in ".?" else 2 if w[-1] in ",:" else 0) for _, w, _ in toks]
            size[-1] -= 5 if toks[-1][1][-1] in ".?" else 0
            begin = [t0 + dur * sum(size[:i]) / sum(size) for i in range(len(toks))]
            top = look.get("tops", {"end": 300, "ask": 640}).get(shot, 150)
            for i in range(len(toks)):
                html, last = "", 0
                for j, (r, w, k) in enumerate(toks):
                    if how == "one" and j != i:
                        continue
                    html += "<br>" if r != last and how != "one" else ""
                    last = r
                    now = k if how in ("whole", "one", "one-line") else (j == i or k)
                    html += f"<span class='{'k' if now else ''} {'off' if how == 'words' and j > i else ''}'>{w}</span> "
                f = d / f"{name}-{i}.png"
                g.evaluate("([h,t,b])=>{const c=document.getElementById('c');c.innerHTML=h;c.style.top=t+'px';c.className=b?'big':''}", [html, top + (40 if how.startswith("one") else 0), how.startswith("one")])
                g.screenshot(path=str(f), omit_background=True)
                a = 0 if how == "whole" else begin[i]
                states.append((a, begin[i + 1] if i + 1 < len(toks) and how not in ("whole", "one-line") else t1, f, i == 0 or how == "one"))
                if how in ("whole", "one-line"):
                    break
        g.set_content(f"<style>{css}</style><div id=e><img src='data:image/svg+xml;base64,{mark}'><b><i>bentoboxos.com</i></b></div>")
        g.wait_for_timeout(200)
        g.screenshot(path=str(d / "end.png"), omit_background=True)
        b.close()
    return states


def zoomed(im, k):
    if k <= 1.001:
        return im
    w, h = SIZE
    dx, dy = w * (1 - 1 / k) / 2, h * (1 - 1 / k) / 2
    return im.resize(SIZE, Image.BILINEAR, box=(dx, dy, w - dx, h - dy))


def picture(out, film, shots, stills, look):
    """Yields the finished frames."""
    at, t = {}, 0.0
    for n, s in shots:
        at[n], t = t, t + s
    ev = [(at[s] + x, e) for s, x, e in json.loads((out / "events.json").read_text()) if s != "who"]
    hits = [(x, {"reveal": .13, "yes": .12, "land": .07}[e]) for x, e in ev if e in ("reveal", "yes", "land")]
    states = words(out, film, at, look)
    said = [(x, .035) for x, _, _, first in states if first and x > .1]
    pics, end = {}, Image.open(out / "words/end.png")
    yy, xx = np.mgrid[0:240, 0:135]
    v = np.clip(1.04 - .34 * (((xx - 67) / 67) ** 2 * .5 + ((yy - 120) / 120) ** 2 * .6) ** 1.5, 0, 1)
    shade = Image.fromarray((v * 255).astype("u1")).resize(SIZE).convert("RGB")

    lamp = np.exp(-(((xx - 67) / 75) ** 2 + ((yy - 95) / 80) ** 2))[..., None] * np.array([92, 58, 190])
    lamp = Image.fromarray(lamp.astype("u1")).resize(SIZE, Image.BICUBIC)

    def frame(name, i):
        d = out / name
        f = d / f"{i:05d}.jpg"
        while not f.exists() and i > 0:                          # a look filmed one frame in N
            i -= 1
            f = d / f"{i:05d}.jpg"
        im = Image.open(f).convert("RGB")
        im = im if im.size == SIZE else im.resize(SIZE)
        if name in ("ask", "built") and not look:                                # a plain page gets some light behind it
            return ImageChops.screen(im, lamp)
        small = im.resize((270, 480), Image.BOX).point(lambda x: max(0, x - 150) * 2)
        im = ImageChops.screen(im, small.filter(ImageFilter.GaussianBlur(11)).point(lambda x: int(x * .42)).resize(SIZE, Image.BILINEAR))
        return ImageChops.multiply(im, shade)

    names = [n for n, _ in shots]
    for k in ([round(x * FPS) for x in stills] if stills else range(round(t * FPS))):
        now = k / FPS
        n = [n for n in names if at[n] <= now + 1e-6][-1]
        i = round((now - at[n]) * FPS)
        im = frame(n, i)
        z = 1 + sum(a * np.exp(-(now - x) * 6) for x, a in hits + said if 0 <= now - x < 1.2)
        if "dress" in look:
            im = look["dress"](im, n, i, now)
        if i < 7 and n != names[0] and n not in look.get("joins", ()):                                # shots meet in a push, not a cut
            q = (1 - i / 7) ** 2
            z += .5 * q
            im = zoomed(im, z)
            for s in (.03, .06, .1):                                # streaks towards the middle
                im = Image.blend(im, zoomed(im, 1 + s * 3 * q), .4)
            im = Image.blend(im, Image.new("RGB", SIZE, look.get("push", "#ffe9c4")), .55 * q)
        else:
            im = zoomed(im, z)
        if n == "end":
            o = min(1, i / 9)
            im.paste(end, (0, int(40 * (1 - o) ** 2)), end.getchannel("A").point(lambda x: int(x * o)))
        for a, b, f, first in states:
            if a <= now + 1e-6 < b:
                p = pics.setdefault(f, Image.open(f).copy())
                e = now - a
                box = p.getbbox()
                cut = p.crop(box)
                s = 1 + (.22 * np.exp(-e * 16) * np.cos(e * 30) if (first and a > 0) else .05 * np.exp(-e * 18))
                if s > 1.004 or s < .996:
                    cut = cut.resize((int(cut.width * s), int(cut.height * s)), Image.BICUBIC)
                im.paste(cut, (box[0] - (cut.width - (box[2] - box[0])) // 2, box[1] - (cut.height - (box[3] - box[1])) // 2), cut)
                break
        yield im


# sound: everything but the narrator is made from sums, so there is nothing to license
T = lambda s: np.arange(int(s * RATE)) / RATE
hz = lambda m: 440 * 2 ** ((m - 69) / 12)


def smooth(x, hzcut):
    """A gentle low-pass, by FFT: these are whole tracks, not a live filter."""
    f = np.fft.rfft(x)
    q = np.fft.rfftfreq(len(x), 1 / RATE)
    return np.fft.irfft(f / (1 + (q / hzcut) ** 4) ** .5, len(x))


class Track:
    def __init__(self, secs):
        self.x = np.zeros((int(secs * RATE) + RATE * 3, 2))

    def put(self, at, x, vol=1.0, pan=0.0):
        i = int(at * RATE)
        if i < 0:
            x, i = x[-i:], 0
        x = x[:max(0, len(self.x) - i)] * vol
        self.x[i:i + len(x), 0] += x * min(1, 1 - pan)
        self.x[i:i + len(x), 1] += x * min(1, 1 + pan)


def tune(secs, level):
    """124 beats a minute, four chords. level(t): 0 a held breath, 1 light, 2 everything."""
    rnd, step = np.random.default_rng(4), 60 / 124 / 4
    pad, pluck, bass, drum = (Track(secs) for _ in range(4))
    chords = [(45, (57, 60, 64, 69)), (41, (57, 60, 65, 69)), (48, (55, 60, 64, 67)), (43, (55, 59, 62, 67))]
    saw = lambda f, s, ph=0: 2 * ((f * T(s) + ph) % 1) - 1
    kicks = []
    for k in range(int(secs / step)):
        t, (root, ch) = k * step, chords[(k // 16) % 4]
        lv = level(t)
        if lv == 0:
            if k % 8 in (0, 2):
                x = T(.35)
                drum.put(t, np.sin(2 * np.pi * (42 * x + 1.4 * (1 - np.exp(-x * 30)))) * np.exp(-x * 11), .85 if k % 8 == 0 else .55)
            if k % 16 == 0:
                x = T(2.2)
                pad.put(t, (saw(hz(33), 2.2) + saw(hz(33.12), 2.2)) * np.sin(np.pi * x / 2.2), .2)
            continue
        if k % 16 == 0 or level(t - step) == 0:
            s = (16 - k % 16) * step
            env = np.minimum(1, T(s) * 9) * np.minimum(1, (s - T(s)) * 9)
            for m in ch:
                for q, dt in enumerate((-.09, 0, .1)):
                    pad.put(t, saw(hz(m + dt), s, rnd.random()) * env, .045 if lv == 2 else .035, (q - 1) * .7)
        if lv == 2 or k % 2 == 0:
            m = ch[(0, 2, 1, 3, 2, 1, 3, 2)[k % 8]] + 12
            x = T(.26)
            n = (saw(hz(m), .26) + .5 * np.sign(np.sin(2 * np.pi * hz(m) * x))) * np.exp(-x * 15)
            for d, v in ((0, 1), (3 * step, .38), (6 * step, .16)):
                pluck.put(t + d, n, .085 * v, .35 if (k + int(d > 0)) % 2 else -.35)
        if k % 2 == 1 or lv == 2:
            x = T(step * 1.1)
            bass.put(t, (saw(hz(root - 12), step * 1.1) * .6 + np.sin(2 * np.pi * hz(root - 12) * x)) * np.exp(-x * 7) * np.minimum(1, (x[-1] - x) * 200), .2 if k % 4 else .1)
        if lv == 2:
            if k % 4 == 0:
                x = T(.32)
                kicks.append(t)
                drum.put(t, np.sin(2 * np.pi * (47 * x + 4.2 * (1 - np.exp(-x * 32)))) * np.exp(-x * 11) + .3 * np.exp(-x * 400), .8)
            if k % 8 == 4:
                x = T(.22)
                n = rnd.standard_normal(len(x))
                drum.put(t, (n - np.convolve(n, np.ones(14) / 14, "same")) * (np.exp(-x * 24) + .5 * np.exp(-np.abs(x - .012) * 300)), .17)
            x = T(.05)
            drum.put(t, np.diff(rnd.standard_normal(len(x) + 1)) * np.exp(-x * (45 if k % 4 == 2 else 120)), .055 if k % 4 == 2 else .025, .25)
    n = len(pad.x)
    pump = np.ones(n)
    for t in kicks:
        i, x = int(t * RATE), T(4 * step)
        pump[i:i + len(x)] = 1 - .62 * np.exp(-x[:max(0, n - i)] * 9)
    out = np.zeros((n, 2))
    for c in (0, 1):
        out[:, c] = (smooth(pad.x[:, c], 1900) + smooth(bass.x[:, c], 900)) * pump + smooth(pluck.x[:, c], 5200) * (.5 + .5 * pump) + drum.x[:, c]
    return out


def noise(s, lo, dec, seed=1, hi=0):
    x = smooth(np.random.default_rng(seed).standard_normal(int(s * RATE)), lo)
    x = x - smooth(x, hi) if hi else x
    return x / (np.abs(x).max() + 1e-9) * np.exp(-T(s) * dec)


def effects(out, film, shots, at, secs, look):
    fx, ev = Track(secs), [(at[s] + x, e) for s, x, e in json.loads((out / "events.json").read_text()) if s != "who"]
    sine = lambda a, b, s, d: np.sin(2 * np.pi * np.cumsum(np.linspace(a, b, int(s * RATE))) / RATE) * np.exp(-T(s) * d)
    crash = lambda i: noise(.6, 2600, 8, i) * .8 + sine(120, 45, .6, 9)
    glass = lambda i: noise(.35, 9000, 14, i + 50, 2500)
    for i, (t, e) in enumerate(ev):
        if e == "shot":
            fx.put(t, sine(1500, 420, .08, 40), .045, .3 if i % 2 else -.3)
        elif e.startswith("hit"):
            fx.put(t, crash(i), .5), fx.put(t, glass(i), .22), fx.put(t, sine(700 + 160 * (i % 4), 1500, .12, 18), .1)
        elif e == "no":
            fx.put(t, np.tanh(3 * sine(190, 85, .3, 7)), .3), fx.put(t, noise(.5, 900, 5, i), .25)
        elif e == "ouch" and i % 3 == 0:
            fx.put(t, sine(900, 300, .06, 40), .08)
        elif e in ("land", "reveal", "yes"):
            fx.put(t, sine(85, 28, 1.6, 2.6), 1.0), fx.put(t, noise(1.8, 1500, 2.6, i), .8), fx.put(t, glass(i), .3)
        elif e in ("thunder", "warn"):
            fx.put(t, noise(1.6, 420, 2.4, i), .75), fx.put(t, noise(.3, 4000, 16, i), .25)
        if e in ("yes", "win"):
            for j, m in enumerate((69, 72, 76, 81, 84) if e == "yes" else (81, 76)):
                x = T(1.2)
                fx.put(t + j * .06, (np.sin(2 * np.pi * hz(m) * x) + .3 * np.sin(4 * np.pi * hz(m) * x)) * np.exp(-x * 4), .16, (j - 2) * .3)
        if e in ("reveal", "yes"):                                    # the air goes in before it lands
            x = T(.7)
            fx.put(t - .7, noise(.7, 5000, 0, i, 600) * (x / .7) ** 3, .35)
    for n in [n for n, _ in shots[1:] if n not in look.get("joins", ())]:                                             # each shot arrives on a whoosh
        x = T(.45)
        fx.put(at[n] - .25, noise(.45, 3500, 0, 9, 300) * np.sin(np.pi * x / .45) ** 2, .32)
    fx.put(0, sine(70, 30, 1.5, 2.4), .9), fx.put(0, noise(2, 700, 2, 3), .7)
    return fx


def sound(out, film, shots, at, secs, level, keys, tap, look):
    music, fx = look.get("tune", tune)(secs, level), effects(out, film, shots, at, secs, look)
    rnd = np.random.default_rng(3)
    for t in keys:
        fx.put(t, noise(.03, 7000, 160, int(t * 1000), 900), .16, rnd.uniform(-.3, .3))
    x = T(.12)
    fx.put(tap, np.sin(2 * np.pi * (500 * x + 1800 * x * x)) * np.exp(-x * 30), .35)
    voice = Track(secs)
    for name in LINES[film]:
        with wave.open(str(out / "voice" / f"{name}.wav")) as w:
            x, r = np.frombuffer(w.readframes(w.getnframes()), "<i2") / 32768, w.getframerate()
        x = np.interp(np.arange(int(len(x) * RATE / r)) / RATE, np.arange(len(x)) / r, x)
        x = x - smooth(x, 85)
        x = np.tanh(x / np.sqrt(np.mean(x[np.abs(x) > .02] ** 2)) * .24 * 1.25) / 1.05     # every line as loud as the next
        room = np.concatenate([x, np.zeros(RATE // 5)])
        for d, v in ((.021, .1), (.037, .07), (.061, .045)):
            room[int(d * RATE):int(d * RATE) + len(x)] += x * v
        voice.put(say(film, name, at), room, 1.5)
    v = np.abs(voice.x[:, 0])
    hold = smooth(np.convolve(v, np.ones(RATE // 8) / (RATE // 8), "same"), 6)
    duck = 1 - .62 * np.clip(hold / .06, 0, 1)
    n = int(secs * RATE)
    mix = (music * .62 * duck[:, None] + fx.x * .52 * (.45 + .55 * duck)[:, None] + voice.x)[:n]
    mix *= np.minimum(1, (n - np.arange(n)) / (.8 * RATE))[:, None]
    mix = np.tanh(mix * .95)
    with wave.open(str(out / "sound.wav"), "wb") as w:
        w.setnchannels(2), w.setsampwidth(2), w.setframerate(RATE)
        w.writeframes((mix * 31000).astype("<i2").tobytes())


def cut(out, film, shots, name, stills=(), level=None, keys=(), tap=0, look=None):
    look = look or {}                                             # a film's own words, tune and dressing; without it, the house style
    at, secs = {}, 0.0
    for n, s in shots:
        at[n], secs = secs, secs + s
    if stills:
        ims = [im.resize((432, 768)) for im in picture(out, film, shots, stills, look)]
        per = min(8, len(ims))
        sheet = Image.new("RGB", (432 * per, 768 * -(-len(ims) // per)))
        for i, im in enumerate(ims):
            sheet.paste(im, (432 * (i % per), 768 * (i // per)))
        sheet.save(out / "sheet.jpg", quality=88)
        return out / "sheet.jpg"
    sound(out, film, shots, at, secs, level or (lambda t: 2), keys, tap, look)
    mp4 = out / f"{name}.mp4"
    p = subprocess.Popen(["ffmpeg", "-y", "-hide_banner", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", "1080x1920", "-r", str(FPS), "-i", "-",
                          "-i", str(out / "sound.wav"), "-filter_complex", "[0:v]scale=out_color_matrix=bt709:out_range=tv,format=yuv420p[v];[1:a]loudnorm=I=-14:TP=-1.2:LRA=9,aresample=48000[a]",
                          "-map", "[v]", "-map", "[a]", "-t", f"{secs:.3f}", "-c:v", "libx264", "-preset", "medium", "-crf", "18", "-profile:v", "high",
                          "-color_primaries", "bt709", "-color_trc", "bt709", "-colorspace", "bt709", "-c:a", "aac", "-b:a", "192k", "-movflags", "+faststart", str(mp4)], stdin=subprocess.PIPE)
    for im in picture(out, film, shots, (), look):
        p.stdin.write(im.tobytes())
    p.stdin.close()
    assert p.wait() == 0
    return mp4
