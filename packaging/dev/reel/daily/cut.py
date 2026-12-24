"""What every daily video shares: caption styles, the end card, the sound and the final mp4."""
import base64
import subprocess
import wave
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[4]
FPS, RATE = 30, 48000

CAPTION = """#filmcap{position:fixed;left:0;right:0;top:92px;z-index:2000000;text-align:center;pointer-events:none;
 font:800 35px/1.14 Inter,Geist,sans-serif;letter-spacing:-.028em;color:#fff;
 text-shadow:0 1px 2px rgba(8,16,30,.75),0 3px 16px rgba(8,16,30,.6),0 0 40px rgba(8,16,30,.4)}
#filmcap em{font-style:normal;color:#ffd84d}"""
# The desktop's own controls step aside so the Town fills a phone; the people, their names and the cards are the app's.
CSS = CAPTION + """
*,*:before,*:after{animation:none!important;transition:none!important}
#menubar,#dock,#taskbar,#toasts,#aibubble,.procard,#deskbtn,.of3-brain,.of3-files,.of3-card,.isl-time,.tg-go,.of3-zoom,.of3-zoom *,[title="Show the whole office"]{visibility:hidden!important}
#home,#omnibar,#omni-shot,#omni-mic,#omni-chat,#omnicards,#pops{display:none!important}
body.film-bar #omnibar{display:flex!important;top:300px!important;width:calc(100vw - 24px)!important}
body.film-card #pops{display:block!important;top:212px!important}
.of3-ui .of3-say{max-width:150px}
#filmtap{position:fixed;width:52px;height:52px;margin:-26px;border-radius:50%;background:rgba(255,255,255,.5);border:3px solid #fff;
 box-shadow:0 2px 14px rgba(0,0,0,.4);z-index:2000001;pointer-events:none}"""

JS = """()=>{const c=document.createElement('div');c.id='filmcap';document.body.appendChild(c);
window.filmCap=(h,q,w)=>{if(c._h!==h){c.innerHTML=h;c._h=h}c.style.opacity=q;c.style.transform='translateY('+(1-q)*14+'px) scale('+(.94+.06*q)+')'};
window.filmClear=()=>{const c=$('#filmcap'),b=c.style.opacity>0?c.getBoundingClientRect().bottom+8:0;      // no balloon under the caption
document.querySelectorAll('.of3-say').forEach(e=>{e.style.visibility=e.getBoundingClientRect().top<b||/run_command/.test(e.textContent)?'hidden':'visible'})};
window.filmTap=sel=>{const r=document.querySelector(sel).getBoundingClientRect(),d=document.createElement('div');d.id='filmtap';
d.style.left=r.x+r.width/2+'px';d.style.top=r.y+r.height/2+'px';document.body.appendChild(d)}}"""


def end_card(path, line="They ask<br>before they act.", small="Free and open source. Runs on your computer.", next_line=""):
    from playwright.sync_api import sync_playwright
    mark = base64.b64encode((ROOT / "docs/brand/bento-mark.svg").read_bytes()).decode()
    with sync_playwright() as p:
        b = p.chromium.launch()
        g = b.new_page(viewport={"width": 432, "height": 768}, device_scale_factor=2.5)
        g.set_content(f"""<body style="margin:0;height:768px;background:#f6f3ee;color:#1b1a26;font-family:Inter;text-align:center;display:flex;
          flex-direction:column;align-items:center;justify-content:center"><img width="112" src="data:image/svg+xml;base64,{mark}">
          <div style="font-weight:700;font-size:22px;margin:14px 0 40px">Bento</div>
          <div style="font-weight:800;font-size:43px;line-height:1.1;letter-spacing:-.035em">{line}</div>
          <div style="font-size:17px;margin:26px 0 34px;color:#5c596b">{small}</div>
          <div style="font-weight:700;font-size:21px;color:#fff;background:#5135d9;padding:13px 26px;border-radius:99px">bentoboxos.com</div>
          <div style="font-weight:800;font-size:24px;line-height:1.25;letter-spacing:-.02em;margin-top:64px;color:#5135d9">{next_line}</div></body>""")
        g.wait_for_timeout(200)
        g.screenshot(path=str(path), type="jpeg", quality=96)
        b.close()


def sound(path, secs, pops, taps, keys, lift, hush=(0, 0)):
    """Everything here is made from sums, so nothing needs a licence: a marimba tune, soft bass and
    brushes at 112 bpm, a pop on each caption, key clicks, and a chime on the yes.
    Between the two times in hush the tune stops for a heartbeat: that is the open question being held."""
    n = int(secs * RATE)
    out, rnd = np.zeros((n, 2)), np.random.default_rng(7)
    beat = 60 / 112

    def put(at, x, vol=1.0, pan=0.0):
        i = int(at * RATE)
        if 0 <= i < n:
            x = x[:n - i] * vol
            out[i:i + len(x), 0] += x * (1 - max(0, pan))
            out[i:i + len(x), 1] += x * (1 + min(0, pan))
    T = lambda d: np.arange(int(d * RATE)) / RATE
    hz = lambda m: 440 * 2 ** ((m - 69) / 12)

    def bar(m, d=.5):
        t, f = T(d), hz(m)
        return (np.sin(2 * np.pi * f * t) * np.exp(-t * 9) + .32 * np.sin(2 * np.pi * f * 3.93 * t) * np.exp(-t * 26)) * np.minimum(1, t * 900)
    chords = [(48, [60, 64, 67, 72]), (45, [60, 64, 69, 72]), (41, [60, 65, 69, 72]), (43, [59, 62, 67, 74])]
    tune = [0, None, 2, 3, None, 2, 1, None, 3, None, 2, 1, 2, None, 1, None]
    k = 0
    while k * beat / 2 < secs - 1.2:
        at, (root, ch) = k * beat / 2, chords[(k // 8) % 4]
        if hush[0] <= at < hush[1]:
            if k % 4 in (0, 1):
                t = T(.3)
                put(at, np.sin(2 * np.pi * (44 * t + 1.6 * (1 - np.exp(-t * 30)))) * np.exp(-t * 13), .6 if k % 4 == 0 else .4)
            if k % 8 == 0:
                t = T(2.2)
                put(at, np.sin(2 * np.pi * hz(57) * t) * np.sin(np.pi * t / 2.2) ** 2, .05)
            k += 1
            continue
        note = tune[k % 16]
        if note is not None:
            put(at, bar(ch[note] + 12), .17, .25 if k % 4 else -.25)
        if k % 2 == 0:
            put(at, bar(ch[(k // 2) % 3]), .08, -.3)
        if at >= beat * 4:
            if k % 4 == 0:
                t = T(.34)
                put(at, np.sin(2 * np.pi * (46 * t + 3.2 * (1 - np.exp(-t * 34)))) * np.exp(-t * 11), .42)
            if k % 8 in (0, 3, 6):
                t = T(.42)
                put(at, np.tanh(1.6 * np.sin(2 * np.pi * hz(root - 12) * t)) * np.exp(-t * 5) * np.minimum(1, t * 200), .2)
            t = T(.05)
            put(at, np.diff(rnd.standard_normal(len(t) + 1)) * np.exp(-t * 90), .035 if k % 2 else .018, .2)
        k += 1
    for at in pops:
        t = T(.12)
        put(at, np.sin(2 * np.pi * (420 * t + 1500 * t * t)) * np.exp(-t * 34), .26)
    for i in range(int(keys[1] * 11)) if keys else []:
        t = T(.03)
        put(keys[0] + i / 11 + rnd.uniform(-.012, .012), rnd.standard_normal(len(t)) * np.exp(-t * 260), .09, rnd.uniform(-.2, .2))
    for at in taps:
        for j, m in enumerate((79, 84, 88)):
            put(at + .35 + j * .075, bar(m, .9), .26)
    t = T(1.0)                                                    # a rising breath into the run
    put(max(0, lift - .9), np.convolve(rnd.standard_normal(len(t)), np.ones(24) / 24, "same") * (t / 1.0) ** 2 * (t < .93), .3)
    out *= np.minimum(1, np.minimum(np.arange(n) / (.02 * RATE), (n - np.arange(n)) / (1.1 * RATE)))[:, None]
    x = (np.tanh(out * 1.15) * 30000).astype("<i2")
    with wave.open(str(path), "wb") as w:
        w.setnchannels(2), w.setsampwidth(2), w.setframerate(RATE)
        w.writeframes(x.tobytes())


def assemble(out, shots, name, pops=(), taps=(), keys=None, hush=None, next_line="", line="They ask<br>before they act.", music=None):
    """music(path, seconds, start of each shot) writes the sound instead of the usual tune."""
    start, at = {}, 0.0
    for n, secs in shots:
        start[n] = at
        at += secs
    end_card(out / "end.jpg", line, next_line=next_line)
    lines = []
    for n, secs in shots[:-1]:
        fs = sorted((out / n).glob("*.jpg"))
        assert len(fs) == round(secs * FPS), f"{n}: {len(fs)} frames of {round(secs * FPS)}"
        lines += [f"file '{f}'\nduration {1 / FPS:.6f}" for f in fs]
    last = shots[-1][1]
    lines += [f"file '{out / 'end.jpg'}'\nduration {last}", f"file '{out / 'end.jpg'}'"]
    (out / "frames.txt").write_text("\n".join(lines))
    if music:
        music(out / "sound.wav", at, start)
    else:
        sound(out / "sound.wav", at, [start[n] + t for n, t in pops], [start[n] + t for n, t in taps],
              keys and (start[keys[0]] + keys[1], keys[2]), start.get("run", 0),
              [start[n] + t for n, t in hush] if hush else (0, 0))
    mp4 = out / f"{name}.mp4"
    subprocess.run(["ffmpeg", "-y", "-hide_banner", "-loglevel", "error", "-f", "concat", "-safe", "0", "-i", str(out / "frames.txt"),
                    "-i", str(out / "sound.wav"), "-filter_complex",
                    f"[0:v]fps={FPS},scale=1080:1920:in_range=pc:out_range=tv,format=yuv420p[v];[1:a]volume=4.6dB,alimiter=limit=.66:level=0,volume=-1.2dB[a]",
                    "-map", "[v]", "-map", "[a]", "-t", f"{at:.3f}", "-c:v", "libx264", "-preset", "medium", "-crf", "18", "-profile:v", "high",
                    "-color_primaries", "bt709", "-color_trc", "bt709", "-colorspace", "bt709",
                    "-c:a", "aac", "-b:a", "192k", "-ar", "48000", "-movflags", "+faststart", str(mp4)], check=True)
    return mp4
