"""The films where Bento makes a reel: words are typed, the real Reels room writes it, plays it in nine looks and films it.

    python maker.py OUT FILM --ui          the real Bento at phone size, one picture a state (OUT/ui)
    python maker.py OUT FILM --stills 1,5  a sheet of those seconds
    python maker.py OUT FILM --thumb       the picture that stands for it (OUT/thumbnail.png)
    python maker.py OUT FILM               the film

FILM is "maker" (why September is month nine) or "berry" (a friend says a banana isn't a berry).

Every reel in it is drawn by Bento's own engine (agentos/ui/assets/reel), in the page that puts the film together
(maker.html, berry.html). The room is filmed from a real server on a throwaway home. The model behind it is a stand-in that hands
back SCRIPT, the answer to Bento's own prompt, so a take needs no key. The narrator is OUT/voice (voice.py), and
the whole film is timed from it: another voice only needs another run."""
import argparse
import base64
import http.server
import json
import os
import shutil
import subprocess
import sys
import threading
import time
import urllib.request
import wave
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
PORT = int(os.environ.get("FILM_PORT", "8791"))
BASE = f"http://127.0.0.1:{PORT}"
FPS = 30
SCRIPTS = {"maker": {"title": "Why September is month nine", "tag": "Calendars", "look": "loud", "source": "", "shots": [
    {"say": "September means seven.", "key": "seven", "thing": "clock"},
    {"say": "So why is it month nine?", "key": "month nine", "thing": "glass"},
    {"say": "Rome's first calendar began in March.", "key": "March", "thing": "bust"},
    {"say": "Count from there, and September is seven.", "key": "seven", "thing": "watch"},
    {"say": "Then January moved to the front.", "key": "January", "thing": "horse"},
    {"say": "The names never did.", "key": "never did", "thing": "elephant"},
    {"say": "Oh, and October means eight.", "key": "eight", "thing": "lantern"}],
    "caption": "September means seven. It's month nine.\n\nRome's first calendar began in March, and the names stayed when January went first.\n\nSave this for the next pub quiz.",
    "hashtags": ["#history", "#calendar", "#didyouknow", "#rome", "#newyear"]},
    "berry": {"title": "A banana is a berry", "tag": "Food", "look": "popup", "source": "", "shots": [
    {"say": "A banana is a berry.", "key": "berry", "thing": "bananas"},
    {"say": "A strawberry is not.", "key": "is not", "thing": "cake"},
    {"say": "A real berry grows its seeds inside.", "key": "inside", "thing": "glass"},
    {"say": "A strawberry wears them outside.", "key": "outside", "thing": "hat"},
    {"say": "An avocado is a berry too.", "key": "avocado", "thing": "avocado"},
    {"say": "And so is a lemon.", "key": "lemon", "thing": "lemon"},
    {"say": "Oh, and a raspberry? Not a berry.", "key": "Not a berry", "thing": "warning"}],
    "caption": "A banana is a berry. A strawberry is not.\n\nBotanists look at how the fruit grows, not at its name.\n\nSend this to somebody who's wrong.",
    "hashtags": ["#food", "#fruit", "#didyouknow", "#science", "#banana"]}}
ASKS = {"maker": "September means seven. So why is it month nine?", "berry": "Prove to my friend that a banana is a berry."}
FILM = next((x for x in sys.argv[2:] if x in SCRIPTS), "maker")
ASK, SCRIPT = ASKS[FILM], SCRIPTS[FILM]


class Brain(http.server.BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def _send(self, body, kind="application/json"):
        self.send_response(200)
        self.send_header("Content-Type", kind)
        self.send_header("Content-Length", str(len(body.encode())))
        self.end_headers()
        self.wfile.write(body.encode())

    def do_GET(self):
        self._send(json.dumps({"data": [{"id": "fake-1", "object": "model"}]}))

    def do_POST(self):
        b = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        time.sleep(4)
        text, base = json.dumps(SCRIPT), {"id": "x", "created": 1, "model": "fake-1"}
        if not b.get("stream"):
            return self._send(json.dumps({**base, "object": "chat.completion", "choices": [{"index": 0, "finish_reason": "stop", "message": {"role": "assistant", "content": text}}]}))
        part = lambda d, f=None: "data: " + json.dumps({**base, "object": "chat.completion.chunk", "choices": [{"index": 0, "delta": d, "finish_reason": f}]}) + "\n\n"  # noqa: E731
        self._send(part({"role": "assistant", "content": text}) + part({}, "stop") + "data: [DONE]\n\n", "text/event-stream")


def ui(out):
    """The room, at phone size: typed into, written, looks tapped, filmed. Each state is a picture, and the film moves through them."""
    from playwright.sync_api import sync_playwright
    home, at = out / "home", out / "ui"
    for d in (home, at):
        shutil.rmtree(d, ignore_errors=True)
        d.mkdir(parents=True)
    threading.Thread(target=http.server.ThreadingHTTPServer(("127.0.0.1", PORT + 1), Brain).serve_forever, daemon=True).start()
    (home / "config.json").write_text(json.dumps({
        "port": PORT, "setup_complete": True, "agent_name": "Bento", "default_model": "custom/fake-1", "pricing": {"custom/fake-1": {"in": 0, "out": 0}},
        "netwatch": {"mode": "off"}, "browser": {"auto": False}, "selfcheck": {"on": False}, "suggest": {"on": False}, "memory": {"auto_learn": False},
        "providers": {"custom": {"enabled": True, "base_url": f"http://127.0.0.1:{PORT + 1}/v1", "api_key": "", "models": ["fake-1"]}}}))
    env = {k: v for k, v in os.environ.items() if not k.startswith("AGENTOS_") and "PROXY" not in k.upper()}
    env.update(AGENTOS_HOME=str(home), HOME=str(home), AGENTOS_VAULT_KEYRING="0", AGENTOS_NO_ACCOUNT_STEP="1", PYTHONPATH=str(ROOT),
               PLAYWRIGHT_BROWSERS_PATH=os.environ.get("PLAYWRIGHT_BROWSERS_PATH", "/opt/pw-browsers"))
    srv = subprocess.Popen([os.environ.get("BENTO_PY", sys.executable), "-m", "agentos", "serve", "--port", str(PORT), "--host", "127.0.0.1", "--no-browser"],
                           cwd=ROOT, env=env, stdout=(out / "serve.log").open("w"), stderr=subprocess.STDOUT)
    seen = []
    try:
        for _ in range(160):
            try:
                urllib.request.urlopen(BASE + "/api/reels", timeout=3)
                break
            except OSError:
                time.sleep(.5)
        with sync_playwright() as pw:
            b = pw.chromium.launch()
            p = b.new_context(viewport={"width": 390, "height": 844}, is_mobile=True, has_touch=True, device_scale_factor=3, reduced_motion="reduce").new_page()
            p.set_default_timeout(60000)
            p.on("pageerror", lambda e: print("page error:", e))

            def shot(name):
                p.screenshot(path=str(at / f"{name}.jpg"), type="jpeg", quality=93)
                seen.append(name)

            def box(sel):
                r = p.locator(sel).first.bounding_box()
                return [r["x"] + r["width"] / 2, r["y"] + r["height"] / 2]

            def whole(sel):
                r = p.locator(sel).first.bounding_box()
                return [r["x"], r["y"], r["width"], r["height"]]
            p.goto(BASE + "/")
            p.wait_for_function("()=>typeof openApp==='function'")
            p.evaluate("()=>{localStorage.setItem('reel.sound','1');try{obClose()}catch(e){};document.getElementById('ob-wiz')?.remove()}")
            p.wait_for_timeout(2500)
            p.evaluate("()=>{openApp('stage');STAGE.tab='reels';stagePaint()}")
            p.wait_for_selector(".rl-ask textarea")
            p.wait_for_timeout(5000)
            p.evaluate("()=>document.querySelectorAll('#toasts .toast').forEach(t=>t.remove())")
            p.locator(".rl-ask textarea").tap()
            for i in range(len(ASK) + 1):
                if i:
                    p.keyboard.type(ASK[i - 1])
                shot(f"type{i:02d}")
            spots = {"write": box(".rl-ask button")}
            p.locator(".rl-ask button").tap()
            p.wait_for_selector(".rl-writing")
            p.wait_for_timeout(300)
            shot("writing")
            p.wait_for_selector(".rl-frame.on")
            p.wait_for_function("()=>REELS.wall.length===9&&REELS.wall.every(w=>w.R)")
            p.wait_for_timeout(1200)
            spots["player"] = whole(".rl-frame")
            shot("made")
            p.evaluate("()=>document.querySelector('.rl-lines').scrollIntoView({block:'start'})")
            p.wait_for_timeout(500)
            spots["rows"] = p.evaluate("()=>[...document.querySelectorAll('.rl-line')].map(e=>{const r=e.getBoundingClientRect();return [r.x,r.y,r.width,r.height]})")
            spots["pics"] = p.evaluate("()=>[...document.querySelectorAll('.rl-line .rl-pic')].map(e=>{const r=e.getBoundingClientRect();return [r.x,r.y,r.width,r.height]})")
            shot("lines")
            p.evaluate("()=>document.querySelector('.rl-wallh').scrollIntoView({block:'start'})")
            p.wait_for_timeout(500)
            spots["make"] = box(".rl-mk .rl-main-b")
            shot("look")
            p.locator(".rl-mk .rl-main-b").tap()
            last, t0 = -1, time.time()
            while time.time() - t0 < 500:
                w = p.evaluate("()=>{const i=document.querySelector('.rl-prog i');return document.querySelector('.rl-mk.busy')&&i?parseFloat(i.style.width)||0:REELS.tab==='videos'||reelCur().films.length?-2:0}")
                if w == -2:
                    break
                if w >= last + 6:
                    shot(f"film{int(w):03d}")
                    last = w
                time.sleep(.2)
            p.evaluate("()=>{REELS.tab='videos';reelPaint()}")
            p.wait_for_timeout(2500)
            p.evaluate("()=>document.querySelector('.rl-tabs').scrollIntoView({block:'start'})")
            p.wait_for_timeout(1500)
            spots["video"] = whole(".rl-films video, .rl-vids video, .rl-main video")
            shot("videos")
            film = next((home / "reels").glob("*/reel-films/*.mp4"))
            shutil.copy(film, out / "bento-made-this.mp4")
            shutil.copy(next((home / "reels").glob("*/reel.json")), out / "reel.json")
            b.close()
        (at / "ui.json").write_text(json.dumps({"seen": seen, "spots": spots}))
        print(len(seen), "pictures", spots)
    finally:
        srv.terminate()
        srv.wait(30)


BEAT = 60 / 124
#: each part of the film: (name, the line said in it, seconds before the line, seconds after it, beats at least)
PARTS = {"maker": (("seven", "seven", .05, .35, 4), ("nine", "nine", .07, .3, 3), ("ask", "asked", .2, .45, 7), ("wrote", "wrote", .1, .2, 3), ("props", "props", .08, .2, 3),
         ("beat", "beat", .06, .2, 3), ("looks", "looks", .1, .1, 6), ("rapid", "", 0, 0, 4.5), ("film", "tap", .12, .45, 4.5), ("right", "right", .05, .3, 3),
         ("march", "march", .06, .35, 4), ("count", "count", .06, .3, 4), ("january", "january", .06, .25, 4), ("never", "never", .06, .3, 3),
         ("bento", "bento", .12, .4, 6), ("eight", "eight", .06, .75, 4)),
    "berry": (("berry", "berry", .05, .35, 4), ("friend", "friend", .35, .35, 6), ("argue", "argue", .2, .55, 8), ("made", "made", .1, .3, 8), ("send", "send", .1, .35, 4),
              ("straw", "straw", .06, .3, 4), ("inside", "inside", .06, .3, 4), ("outside", "outside", .06, .3, 4), ("avocado", "avocado", .06, .3, 4), ("lemon", "lemon", .06, .3, 3),
              ("win", "win", .15, .5, 6), ("bento", "bento", .1, .45, 6), ("rasp", "rasp", .06, .8, 5))}[FILM]
WIN = 1.4                                                         # when the friend gives in, seconds into that part
READS = {"maker": ("seven", "nine", "march", "count", "january", "never", "eight"), "berry": ("berry", "straw", "inside", "outside", "avocado", "lemon", "rasp")}[FILM]          # the lines that are the reel's own, on its pictures already


def plan(out):
    """When everything happens, worked out from how long each line takes to say. Every part starts on the beat."""
    import math

    from voice import LINES
    dur = {}
    for name in LINES[FILM]:
        with wave.open(str(out / "voice" / f"{name}.wav")) as w:
            dur[name] = w.getnframes() / w.getframerate()
    at, said, b = {}, {}, 0.
    for name, line, before, after, least in PARTS:
        at[name], said[line] = b * BEAT, b * BEAT + before
        b += max(least, math.ceil((before + dur.get(line, 0) + after) / BEAT - .1)) if line else least
        if name == "film":                                       # the beat was left half way through by the nine
            b = math.ceil(b)
    said.pop("", None)
    secs, caps, names = b * BEAT, [], [n for n in LINES[FILM] if n not in READS]
    for n in names:
        text = LINES[FILM][n][3]
        part = next(p[0] for p in PARTS if p[1] == n)
        end = next((at[p[0]] for p in PARTS if at[p[0]] > at[part]), secs)
        key = text.split("*")[1].strip(" .")
        caps.append({"say": " ".join(text.replace("|", " ").replace("*", "").split()), "key": key, "dur": dur[n], "at": said[n], "from": at[part] + (.36 if n == "asked" else 0), "to": end - {"right": .42, "friend": .3}.get(n, 0)})
    return at, said, secs, dur, caps


def serve(out, film):
    ui_, reel = ROOT / "agentos/ui/assets", ROOT / "agentos/ui/assets/reel"

    class H(http.server.SimpleHTTPRequestHandler):
        def log_message(self, *a):
            pass

        def translate_path(self, path):
            path = path.split("?")[0]
            for a, b in (("/reel/", reel), ("/ui/", out / "ui")):
                if path.startswith(a):
                    return str(b / path[len(a):])
            return str({"/": HERE / f"{FILM}.html", "/film.json": film, "/inter.woff2": ui_ / "InterVariable.woff2", "/mark.svg": ROOT / "docs/brand/bento-mark.svg"}.get(path, out / "none"))
    s = http.server.ThreadingHTTPServer(("127.0.0.1", 0), H)
    threading.Thread(target=s.serve_forever, daemon=True).start()
    return s.server_address[1]


def pictures(out, port, times, to, lane=0, lanes=1):
    """One frame a time, drawn and photographed. Lanes share the work between browsers."""
    from playwright.sync_api import sync_playwright
    with sync_playwright() as pw:
        b = pw.chromium.launch()
        c = b.new_context(viewport={"width": 1080, "height": 1920})
        p = c.new_page()
        p.on("pageerror", lambda e: print("page error:", e, flush=True))
        p.on("console", lambda m: m.type == "error" and print("page:", m.text, flush=True))
        p.goto(f"http://127.0.0.1:{port}/")
        p.wait_for_function("()=>window.READY", timeout=240000)
        cdp = c.new_cdp_session(p)
        for k in range(lane, len(times), lanes):
            p.evaluate("t=>frame(t)", times[k])
            if times[k] < 0:                                     # the picture that stands for the film
                return p.screenshot(path=str(to / "00000.png")) and b.close()
            r = cdp.send("Page.captureScreenshot", {"format": "jpeg", "quality": 95})
            (to / f"{k:05d}.jpg").write_bytes(base64.b64decode(r["data"]))
        b.close()


def sound(out, at, said, secs):
    """The narrator over the house tune, with a hit on every cut. Everything but the voice is made from sums."""
    import numpy as np
    import polish as po
    from voice import LINES
    LINES[FILM] = {n: ("all", said[n], *v[2:]) for n, v in LINES[FILM].items()}
    end = {**at, "": secs + 9}
    big, shots, cuts, still, soft, past, keys, tap = {
        "maker": lambda: (["march", "eight"], ("nine", "count", "january", "never"), [at["rapid"] + i * BEAT / 2 for i in range(9)] + [at["beat"] + i * BEAT / 2 for i in range(6)],
                          [("right", "march"), ("eight", "")], [("seven", "wrote"), ("film", "right")], ("ask", "wrote", "props", "looks", "film", "bento"),
                          (at["ask"] + .55, at["wrote"] - 1.15), at["film"] + .72),
        "berry": lambda: (["straw", "rasp"], ("inside", "outside", "avocado", "lemon"), [at["made"] + (3.5 + i / 2) * BEAT for i in range(9)],
                          [("friend", "argue"), ("rasp", "")], [("berry", "friend"), ("argue", "made"), ("send", "straw"), ("win", "bento")], ("argue", "made", "send", "straw", "win", "bento"),
                          (at["argue"] + .5, at["made"] - 1.05), at["made"] - .85)}[FILM]()
    ev = [["all", at[n], "reveal" if i == 0 else "land"] for i, n in enumerate(big)] + [["all", at[n], "shot"] for n in shots] + [["all", t, "cut"] for t in cuts]
    ev += {"maker": [], "berry": [["all", at["friend"] + .25, "ping"], ["all", said["friend"] + .7 if "friend" in said else 0, "ping"], ["all", at["send"] + .85, "ping"], ["all", at["win"] + WIN, "yes"]]}[FILM]
    (out / "events.json").write_text(json.dumps(ev))

    def level(t):
        among = lambda parts: any(end[a] - .01 <= t < end[b] - .01 for a, b in parts)          # noqa: E731
        return 0 if among(still) else 1 if among(soft) else 2

    def tune(s, lv):
        x = po.tune(s, lv)
        fx, sine = po.Track(s), lambda a, b, d, k: np.sin(2 * np.pi * np.cumsum(np.linspace(a, b, int(d * po.RATE))) / po.RATE) * np.exp(-po.T(d) * k)
        for i, (_, t, e) in enumerate(ev):
            if e == "cut":                                       # a shutter
                fx.put(t, po.noise(.09, 6500, 60, i, 1200), .5, .25 if i % 2 else -.25)
                fx.put(t, sine(180, 60, .12, 26), .5)
            if e == "ping":                                      # a message
                for j, m in enumerate((76, 83)):
                    fx.put(t + j * .09, sine(po.hz(m), po.hz(m), .5, 9), .3)
        for n in past:                                           # something large going past
            q = po.T(.5)
            fx.put(at[n] - .2, po.noise(.5, 3200, 0, int(at[n] * 9), 300) * np.sin(np.pi * q / .5) ** 2, .5)
        q = np.arange(len(x)) / po.RATE                          # louder where nobody is talking, loudest through the nine
        gain = np.where(q < 3.8, 2.6, 1.5)
        gain = np.where((q >= cuts[0] - .02) & (q < cuts[0] + 4.5 * BEAT), 3.4, gain)
        return x * po.smooth(gain, 8)[:, None] + fx.x[:len(x)] * 1.3
    a0, a1 = keys
    po.sound(out, FILM, [("all", secs)], {"all": 0}, secs, level, [a0 + i * (a1 - a0) / 47 for i in range(0, 47, 2)], tap, {"tune": tune})


def main(out, stills, cut, thumb=False):
    import concurrent.futures as cf
    sys.path.insert(0, str(HERE))
    at, said, secs, dur, caps = plan(out)
    names = {"poster": "Poster", "cutout": "Cut-out", "studio": "Studio", "popup": "Pop-up", "gallery": "Gallery", "podium": "Podium", "scrap": "Scrapbook", "screen": "Screen", "loud": "Loud"}
    film = out / "film.json"
    film.write_text(json.dumps({"beat": BEAT, "at": at, "voice": dur, "said": READS, "caps": caps, "secs": secs, "names": names, "typed": len(ASK), "win": WIN, "ui": json.loads((out / "ui/ui.json").read_text()),
                                "script": json.loads((out / "reel.json").read_text())["reel"], "things": list(json.loads((ROOT / "agentos/ui/assets/reel/props/props.json").read_text()))}))
    print(round(secs, 2), "s", {k: round(v, 2) for k, v in at.items()})
    port, to = serve(out, film), out / ("sheet" if stills else "frames")
    if thumb:
        pictures(out, port, [-1], out)
        return (out / "00000.png").rename(out / "thumbnail.png")
    if not cut:
        shutil.rmtree(to, ignore_errors=True)
        to.mkdir()
        times = stills or [k / FPS for k in range(round(secs * FPS))]
        lanes = 1 if len(times) < 12 else 4
        with cf.ThreadPoolExecutor(lanes) as ex:
            list(ex.map(lambda i: pictures(out, port, times, to, i, lanes), range(lanes)))
    if stills:
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(to / "%05d.jpg"), "-vf", f"scale=360:-1,tile=8x{-(-len(stills) // 8)}", "-frames:v", "1", str(out / "sheet.jpg")], check=True)
        return
    sound(out, at, said, secs)
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-framerate", str(FPS), "-i", str(to / "%05d.jpg"), "-i", str(out / "sound.wav"), "-filter_complex",
                    "[0:v]scale=in_range=pc:out_range=tv:out_color_matrix=bt709,format=yuv420p[v];[1:a]loudnorm=I=-14:TP=-1.2:LRA=9,aresample=48000[a]", "-map", "[v]", "-map", "[a]", "-t", f"{secs:.3f}",
                    "-c:v", "libx264", "-preset", "medium", "-crf", "17", "-profile:v", "high", "-color_primaries", "bt709", "-color_trc", "bt709", "-colorspace", "bt709",
                    "-c:a", "aac", "-b:a", "192k", "-movflags", "+faststart", str(out / {"maker": "bento-makes-a-reel.mp4", "berry": "bento-wins-an-argument.mp4"}[FILM])], check=True)


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("out", type=Path)
    ap.add_argument("film", nargs="?", default="maker", choices=list(SCRIPTS))
    ap.add_argument("--thumb", action="store_true")
    ap.add_argument("--ui", action="store_true", help="film the room first")
    ap.add_argument("--stills", default="", help="seconds, or every:0.5")
    ap.add_argument("--cut", action="store_true", help="the frames are drawn: only the sound and the file")
    a = ap.parse_args()
    if a.ui:
        ui(a.out)
    else:
        e = a.stills
        main(a.out, [i * float(e[6:]) for i in range(int(40 / float(e[6:])))] if e.startswith("every:") else [float(x) for x in e.split(",") if x], a.cut, a.thumb)
