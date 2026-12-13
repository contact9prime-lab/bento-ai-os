"""Film three 30-second clips of what is new in Bento, for X and Instagram: a real `bento serve`
on a throwaway home, at phone size (432x768 at 2.5x = 1080x1920), in one take each.

    .venv/bin/python packaging/dev/reel/xclips/film.py CLIP OUT_DIR      # CLIP: company | phone | free | all

company  an industry pack: pick a trade, see what it makes, Add, and the company's Office
phone    Bento on a phone is an app: Home, the app space and its sandbox, Chat, a yes, install
free     no AI yet: setup gets a free one, checks the key, and adds a free backup

What is on screen is the product. The brain is a stand-in (sample-apps-e2e/brain.py) and the
key checks go to a stand-in on Google's and Groq's real paths (brain-setup/fake_ai.py), so the
same thing happens every take. Captions, tap marks and the two cards are laid over the page;
nothing in the app is changed. The music is made here, so there is nothing to license.

Stdlib + Playwright + ffmpeg. Homes are under /tmp/bento-xclip-*, removed first.
"""
import asyncio
import base64
import json
import math
import os
import random
import shutil
import struct
import subprocess
import sys
import time
import urllib.request
import wave
from pathlib import Path

from playwright.async_api import async_playwright

ROOT = Path(__file__).resolve().parents[4]
PY = str(ROOT / ".venv" / "bin" / "python")
W, H, SCALE = 432, 768, 2.5
PORT, BRAIN, KEYS = 8851, 8852, 8853
END = 30.0

OVERLAY_CSS = """
#reel-cap{position:fixed;left:12px;right:12px;bottom:92px;z-index:2147483646;pointer-events:none;
  display:flex;align-items:center;justify-content:center;text-align:center;padding:14px 18px;border-radius:18px;
  background:rgba(14,12,32,.9);box-shadow:0 10px 30px rgba(10,8,30,.35);
  font:800 23px/1.18 Geist,Inter,system-ui,sans-serif;color:#fff;white-space:pre-line;letter-spacing:-.01em;
  transition:opacity .22s,transform .22s}
#reel-cap.off{opacity:0;transform:translateY(8px)}
#reel-cap em{font-style:normal;color:#b6a8ff}
#reel-card{position:fixed;inset:0;z-index:2147483647;display:flex;flex-direction:column;align-items:center;
  justify-content:center;gap:20px;padding:40px 34px;text-align:center;pointer-events:none;
  background:radial-gradient(120% 80% at 50% 18%,#6a4cf0 0%,#3b25b8 42%,#140d3d 100%);
  color:#fff;font-family:Geist,Inter,system-ui,sans-serif;transition:opacity .45s}
#reel-card.off{opacity:0}
#reel-card svg.m{width:92px;height:92px;filter:drop-shadow(0 12px 28px rgba(0,0,0,.35))}
#reel-card .k{font:700 13px/1 Geist,Inter,system-ui;letter-spacing:.22em;text-transform:uppercase;color:#d7ceff}
#reel-card .h{font:800 41px/1.06 Geist,Inter,system-ui;letter-spacing:-.025em}
#reel-card .s{font:500 19px/1.4 Geist,Inter,system-ui;color:#e6e1ff}
#reel-card .pill{margin-top:6px;padding:12px 20px;border-radius:999px;background:#fff;color:#3b25b8;
  font:800 17px/1 Geist,Inter,system-ui}
.reel-tap{position:fixed;width:46px;height:46px;margin:-23px 0 0 -23px;border-radius:50%;z-index:2147483645;
  pointer-events:none;background:rgba(81,53,217,.28);border:2px solid rgba(81,53,217,.9);
  animation:reeltap .55s ease-out forwards}
@keyframes reeltap{from{transform:scale(.4);opacity:1}to{transform:scale(1.3);opacity:0}}
"""


def mark() -> str:
    sys.path.insert(0, str(ROOT))
    from agentos import brand
    return brand.icon(92).replace("<svg ", '<svg class="m" ', 1)


def card_html(kicker, head, sub, pill=None):
    return (mark() + f'<div class="k">{kicker}</div><div class="h">{head}</div><div class="s">{sub}</div>'
            + (f'<div class="pill">{pill}</div>' if pill else ""))


OUTRO = lambda sub: card_html("Bento Box AI", "AI agents you can leave alone.", sub,  # noqa: E731
                              "bentoboxos.com · free & open source")


# ---------------------------------------------------------------- the machine

def wait_up(url, t=90):
    end = time.time() + t
    while time.time() < end:
        try:
            urllib.request.urlopen(url, timeout=2).read()
            return
        except Exception:                                            # noqa: BLE001
            time.sleep(0.4)
    raise SystemExit(f"{url} never answered")


def call(base, path, body=None, method=None):
    req = urllib.request.Request(base + path, data=json.dumps(body).encode() if body is not None else None,
                                 method=method or ("POST" if body is not None else "GET"),
                                 headers={"Content-Type": "application/json", "Origin": base})
    return json.loads(urllib.request.urlopen(req, timeout=60).read())


def up(home: Path, cfg: dict, keys=False):
    shutil.rmtree(home, ignore_errors=True)
    (home / "work").mkdir(parents=True)
    base_cfg = {"agent_name": "Bento", "permissions_migrated": True, "workspace": str(home / "work"),
                "pricing_skip": ["custom/fake-1"], "pricing": {"custom/fake-1": {"in": 0, "out": 0}},
                "providers": {"custom": {"enabled": True, "base_url": f"http://127.0.0.1:{BRAIN}/v1",
                                         "api_key": "", "models": ["fake-1"]}}}
    base_cfg.update(cfg)
    (home / "config.json").write_text(json.dumps(base_cfg))
    env = {k: v for k, v in os.environ.items() if "PROXY" not in k.upper() and not k.startswith("AGENTOS_")}
    env.update(AGENTOS_HOME=str(home), AGENTOS_VAULT_KEYRING="0", NO_PROXY="127.0.0.1,localhost")
    if keys:
        env["AGENTOS_KEYCHECK_BASE"] = f"http://127.0.0.1:{KEYS}"
        # somebody with no AI yet: no agent app on the PATH either
        env["PATH"] = os.pathsep.join(d for d in env.get("PATH", "").split(os.pathsep)
                                      if not any((Path(d) / x).exists() for x in ("claude", "agy", "gemini", "codex")))
    logs = home / "logs"
    logs.mkdir()
    procs = [subprocess.Popen([PY, str(ROOT / "packaging/dev/sample-apps-e2e/brain.py"), str(BRAIN)], env=env,
                              stdout=open(logs / "brain.log", "w"), stderr=subprocess.STDOUT)]
    if keys:
        procs.append(subprocess.Popen([PY, str(ROOT / "packaging/dev/brain-setup/fake_ai.py"), str(KEYS)], env=env,
                                      stdout=open(logs / "keys.log", "w"), stderr=subprocess.STDOUT))
    procs.append(subprocess.Popen([PY, "-m", "agentos", "serve", "--port", str(PORT), "--no-browser",
                                   "--if-running", "fail"], env=env, cwd=ROOT,
                                  stdout=open(logs / "server.log", "w"), stderr=subprocess.STDOUT))
    base = f"http://127.0.0.1:{PORT}"
    wait_up(base + "/api/platform")
    return procs, base


def down(procs):
    for p in procs:
        p.terminate()
    for p in procs:
        try:
            p.wait(10)
        except subprocess.TimeoutExpired:
            p.kill()


def seed_apps(base):
    ids = {}
    for slug, icon in (("habit-tracker", "✅"), ("kanban-board", "🗂️")):
        pkg = json.load(open(ROOT / f"registry/apps/{slug}/{slug}.agentapp.json"))
        made = call(base, "/api/apps/new", {"name": pkg["manifest"].get("name") or slug, "icon": icon})
        src = call(base, f"/api/apps/{made['id']}/source")
        call(base, f"/api/apps/{made['id']}/source",
             {"html": pkg["html"], "base": src.get("version") or src.get("base")}, "PUT")
        ids[slug] = made["id"]
    a = ids["habit-tracker"]
    for action, res in (("tool.use", "tool:llm_generate*"), ("app.data.write", "app:" + a)):
        call(base, "/api/grants", {"principal_kind": "app", "principal_id": a, "action": action, "resource": res})
    call(base, "/api/grants", {"principal_kind": "app", "principal_id": a, "action": "fs.read",
                               "resource": "fs:*", "effect": "deny"})
    return ids


# ---------------------------------------------------------------- the take

class Take:
    def __init__(self, page, ctx, frames):
        self.p, self.c, self.frames, self.shots = page, ctx, frames, []
        self.start = None

    async def begin(self, intro):
        p = self.p
        await p.add_style_tag(content=OVERLAY_CSS)
        await p.evaluate("""(intro)=>{const c=document.createElement('div');c.id='reel-cap';c.className='off';
            document.body.appendChild(c);const k=document.createElement('div');k.id='reel-card';k.innerHTML=intro;
            document.body.appendChild(k)}""", intro)
        await p.wait_for_timeout(600)
        self.cdp = await self.c.new_cdp_session(p)

        def on_frame(ev):
            fn = self.frames / f"{len(self.shots):05d}.jpg"
            fn.write_bytes(base64.b64decode(ev["data"]))
            self.shots.append((time.time(), fn))
            asyncio.ensure_future(self.cdp.send("Page.screencastFrameAck", {"sessionId": ev["sessionId"]}))

        self.cdp.on("Page.screencastFrame", on_frame)
        await self.cdp.send("Page.startScreencast", {"format": "jpeg", "quality": 92, "maxWidth": int(W * SCALE),
                                                      "maxHeight": int(H * SCALE), "everyNthFrame": 1})
        self.start = time.time()

    async def at(self, sec):
        d = self.start + sec - time.time()
        if d > 0:
            await asyncio.sleep(d)

    async def cap(self, text):
        await self.p.evaluate("""(t)=>{const c=document.getElementById('reel-cap');c.classList.add('off');
            setTimeout(()=>{c.innerHTML=t?'<span>'+t+'</span>':'';c.classList.toggle('off',!t)},200)}""", text)

    async def card(self, html):
        await self.p.evaluate("""(h)=>{const k=document.getElementById('reel-card');
            if(h){k.innerHTML=h;k.classList.remove('off')}else k.classList.add('off')}""", html)

    async def mark_tap(self, loc):
        box = await loc.bounding_box()
        x, y = box["x"] + box["width"] / 2, box["y"] + box["height"] / 2
        await self.p.evaluate("""([x,y])=>{const d=document.createElement('div');d.className='reel-tap';
            d.style.left=x+'px';d.style.top=y+'px';document.body.appendChild(d);setTimeout(()=>d.remove(),700)}""", [x, y])
        await self.p.wait_for_timeout(170)

    async def tap(self, loc):
        await loc.scroll_into_view_if_needed()
        await self.mark_tap(loc)
        await loc.click()

    async def glide(self, sel, dy, ms):
        """Scroll the nearest scrolling box around `sel` by dy pixels over ms, smoothly, as a thumb does."""
        await self.p.evaluate("""([sel,dy,ms])=>new Promise(r=>{const e=document.querySelector(sel);if(!e)return r();
            let a=e;for(;a;a=a.parentElement){if(a.scrollHeight>a.clientHeight+4&&getComputedStyle(a).overflowY!=='visible')break}
            if(!a)a=document.scrollingElement;const y0=a.scrollTop,t0=performance.now();
            (function f(t){const k=Math.min(1,(t-t0)/ms),q=k<.5?2*k*k:1-Math.pow(-2*k+2,2)/2;a.scrollTop=y0+dy*q;
              k<1?requestAnimationFrame(f):r()})(t0)})""", [sel, dy, ms])

    async def stop(self):
        await self.cdp.send("Page.stopScreencast")


# ---------------------------------------------------------------- the three clips

async def company(t: Take, base):
    p = t.p
    await t.begin(card_html("New in Bento", "Start an AI company<br>in one tap.",
                            "Eight trades, ready to work."))
    await p.evaluate("()=>placeSettings('companies','New company')()")
    await p.locator('[data-ind-host="set"] .ind-card').first.wait_for(timeout=20000)
    await p.locator('[data-ind-host="set"]').first.evaluate("e=>e.scrollIntoView({block:'start'})")
    await t.at(2.6)
    await t.card("")
    await t.cap("Pick your trade")
    await t.at(3.4)
    await t.glide('[data-ind-host="set"] .ind-card', 520, 2600)
    await t.cap("Clinic, SaaS, shop, restaurant,<br>agency, factory…")
    await t.at(7.2)
    d2c = p.locator('[data-ind-host="set"] .ind-card[data-ind="d2c"]')
    await t.tap(d2c)
    await p.locator('[data-ind-host="set"] .ind-add').wait_for(timeout=20000)
    await p.locator('[data-ind-host="set"] .ind-sheet').first.evaluate("e=>e.scrollIntoView({block:'start'})")
    await t.cap("It shows exactly<br>what it will make")
    await t.at(8.8)
    await t.glide('[data-ind-host="set"] .ind-sheet', 700, 4200)
    await t.cap("Departments, people,<br>and the work they run")
    await t.at(14.2)
    name = p.locator('[data-ind-host="set"] .ind-sheet input').first
    await name.scroll_into_view_if_needed()
    await t.mark_tap(name)
    await name.fill("")
    await name.type("Northwind Goods", delay=55)
    await name.press("Enter")
    await name.evaluate("e=>e.blur()")          # the card repaints on change; Add is drawn again after it
    await t.cap("Name it")
    add = p.locator('[data-ind-host="set"] .ind-add', has_text="Northwind")
    await add.wait_for(timeout=30000)
    await t.at(16.6)
    await t.tap(add)
    await p.locator('[data-ind-host="set"] .ind-done').wait_for(timeout=60000)
    await p.locator('[data-ind-host="set"] .ind-done').evaluate("""e=>{e.scrollIntoView({block:'start'});
        for(let a=e.parentElement;a;a=a.parentElement){if(a.scrollHeight>a.clientHeight+4&&
          getComputedStyle(a).overflowY!=='visible'){a.scrollTop-=70;break}}}""")
    await t.cap("Everything starts <em>switched off</em><br>until you say so")
    await t.at(20.4)
    await t.cap("Then ask a department<br>in plain words")
    await t.at(23.0)
    office = p.locator('[data-ind-host="set"] .ind-office')
    await t.tap(office)
    await t.cap("Your company,<br>at work in its own town")
    await t.at(27.4)
    await t.cap("")
    await t.card(OUTRO("A team of AI agents on your own computer.<br>Every step asks first."))


async def phone(t: Take, base):
    p = t.p
    ids = seed_apps(base)
    await p.evaluate("localStorage.setItem('phone.install','no');phoneHomePaint()")
    await t.begin(card_html("New in Bento", "Your AI team,<br>in your pocket.",
                            "Bento on a phone is now an app."))
    await t.at(2.6)
    await t.card("")
    await t.cap("Your agent, what's waiting,<br>your apps")
    await t.at(5.6)
    await t.tap(p.locator('#ptabs button[data-t="apps"]'))
    await t.cap("Every app runs<br>in its <em>own sandbox</em>")
    await t.at(8.4)
    first = p.locator('#phone .ph-pane:not([hidden]) [data-app]').first
    try:
        await t.mark_tap(first)
    except Exception:                                                # noqa: BLE001
        pass
    await p.evaluate("(id)=>phoneAppSheet(id)", "ua_" + ids["habit-tracker"])
    await t.cap("See what it can reach,<br>and what it can't")
    await t.at(12.4)
    await p.evaluate("phoneSheetClose()")
    await t.tap(p.locator('#ptabs button[data-t="chat"]'))
    await p.wait_for_timeout(700)
    await t.cap("Ask from anywhere")
    inp = p.locator('#input')
    await t.mark_tap(inp)
    await inp.type("What should I do first today?", delay=48)
    await t.at(15.6)
    await p.keyboard.press("Enter")
    await t.at(19.0)
    await p.go_back()
    await p.wait_for_timeout(300)
    await t.tap(p.locator('#ptabs button[data-t="home"]'))
    await p.evaluate("""()=>handle({type:'approval_request',id:'xc1',name:'run_command',args:{command:'npm test -- --watch=false'},
      card:{goal:'Run the tests before I change the parser',said:true,body:'npm test -- --watch=false',lines:1,chars:26,cut:0,
            who:'Bento',means:['It runs this command in your workspace.'],choices:[]}})""")
    await t.cap("Anything risky<br>waits for <em>your yes</em>")
    await t.at(22.4)
    allow = p.locator('[id="ap-xc1"] .btns button').first
    try:
        await t.mark_tap(allow)
    except Exception:                                                # noqa: BLE001
        pass
    await p.evaluate("handle({type:'approval_resolved',id:'xc1',approved:true,how:'answered'})")
    await t.at(24.2)
    await p.evaluate("localStorage.removeItem('phone.install')")
    await t.tap(p.locator('#ptabs button[data-t="more"]'))
    await t.cap("Put it on your home screen.<br>Android and iPhone.")
    await t.at(27.4)
    await t.cap("")
    await t.card(OUTRO("Runs on your own computer.<br>Your phone is the remote."))


async def free(t: Take, base):
    p = t.p
    await t.begin(card_html("New in Bento", "No AI yet?<br>Get one free.",
                            "No card. Two minutes."))
    await p.evaluate("()=>{obShow({step:'model'})}")
    await p.locator('.obb-ways .job-card[data-way="free"]').wait_for(timeout=20000)
    await t.at(2.6)
    await t.card("")
    await t.cap("Setup asks how your agent<br>should think")
    await t.at(5.2)
    await t.tap(p.locator('.obb-ways .job-card[data-way="free"]'))
    await t.cap("Free: Gemini, Groq<br>or OpenRouter")
    await t.at(7.6)
    await t.tap(p.locator('.obb-prov[data-prov="google"]'))
    await p.locator('.obb-steps').first.evaluate("e=>e.scrollIntoView({block:'center'})")
    await t.cap("It opens the right page<br>and says each step")
    await t.at(11.4)
    key = p.locator('#obb-key')
    await key.scroll_into_view_if_needed()
    await t.mark_tap(key)
    await key.type("AIzaSy-good-demo-key-7f3k2", delay=40)
    await t.cap("Paste the key")
    await t.at(14.0)
    await t.tap(p.locator('#obb-check'))
    await t.cap("Checked before it's saved,<br><em>without spending a thing</em>")
    await p.locator('#obb-backup').wait_for(timeout=20000)
    await p.wait_for_timeout(900)                      # the step repaints once more after the key is saved
    await p.locator('#obb-detail .obb-res.ok').evaluate("e=>e.scrollIntoView({block:'center'})")
    await t.at(18.0)
    await p.locator('#obb-detail .obb-res.ok').evaluate("e=>e.scrollIntoView({block:'center'})")
    await t.cap("Started on the model with<br>the most free room")
    await t.at(20.6)
    await t.tap(p.locator('#obb-backup'))
    await t.cap("Free allowances run out.<br>Add a <em>backup</em> key.")
    await p.wait_for_timeout(600)
    key = p.locator('#obb-key')
    await key.scroll_into_view_if_needed()
    await key.type("gsk_good_demo_key_9c1x", delay=34)
    await t.tap(p.locator('#obb-check'))
    await p.locator('#obb-detail .obb-res.ok').wait_for(timeout=20000)
    await t.at(24.6)
    await p.locator('#obb-detail .obb-res.ok').evaluate("e=>e.scrollIntoView({block:'center',behavior:'smooth'})")
    await t.cap("When one runs dry,<br>the other answers")
    await t.at(27.4)
    await t.cap("")
    await t.card(OUTRO("Free and open source.<br>Your computer, your AI."))


CLIPS = {
    "company": (company, {"setup_complete": True, "default_model": "custom/fake-1"}, False, "bento-industry-packs"),
    "phone": (phone, {"setup_complete": True, "default_model": "custom/fake-1"}, False, "bento-phone-app"),
    "free": (free, {"setup_complete": False, "onboarding": {"shape": "one", "use": "founder"}, "providers": {},
                    "default_model": ""}, True,
             "bento-free-ai"),
}


# ---------------------------------------------------------------- sound and file

def music(path: Path, secs: float, seed: int, rate=44100):
    """A bright pad, a plucked arpeggio and a soft pulse at 104 bpm, made here so nothing needs a licence."""
    rnd = random.Random(seed)
    prog = [(261.63, 329.63, 392.00), (220.00, 261.63, 329.63), (174.61, 220.00, 261.63), (196.00, 246.94, 293.66)]
    rnd.shuffle(prog[1:])
    beat = 60 / 104
    bar = beat * 4
    n = int(secs * rate)
    buf = bytearray()
    for i in range(n):
        t = i / rate
        ch = prog[int(t / (bar * 2)) % len(prog)]
        fade = min(1.0, t / 1.5, (secs - t) / 2.0)
        pad = sum(math.sin(2 * math.pi * f * t) + .25 * math.sin(2 * math.pi * f * 2.004 * t) for f in ch) * .045
        step = beat / 2
        k = int(t / step)
        lt = t - k * step
        note = ch[k % 3] * (2 if (k // 3) % 2 else 1)
        pluck = math.sin(2 * math.pi * note * t) * math.exp(-lt * 9) * .11
        bt = t % beat
        pulse = math.sin(2 * math.pi * (55 + 60 * math.exp(-bt * 30)) * bt) * math.exp(-bt * 14) * .22 if t > 2.6 else 0
        v = (pad + pluck + pulse) * fade
        buf += struct.pack("<h", max(-32767, min(32767, int(v * 32767))))
    w = wave.open(str(path), "w")
    w.setnchannels(1), w.setsampwidth(2), w.setframerate(rate)
    w.writeframes(bytes(buf))
    w.close()


def assemble(shots, start, out: Path, name: str, seed: int):
    lst = out / f"{name}.txt"
    times = [max(0.0, ts - start) for ts, _ in shots]
    lines = []
    for i, (_, fn) in enumerate(shots):
        nxt = times[i + 1] if i + 1 < len(shots) else END
        lines += [f"file '{fn}'", f"duration {max(0.001, nxt - (0 if i == 0 else times[i])):.4f}"]
    lines.append(f"file '{shots[-1][1]}'")
    lst.write_text("\n".join(lines) + "\n")
    music(out / f"{name}.wav", END, seed)
    mp4 = out / f"{name}.mp4"
    subprocess.run(["ffmpeg", "-y", "-hide_banner", "-loglevel", "error",
                    "-f", "concat", "-safe", "0", "-i", str(lst), "-i", str(out / f"{name}.wav"),
                    "-filter_complex", "[0:v]scale=1080:1920:flags=lanczos,fps=30,format=yuv420p[v];"
                                       "[1:a]loudnorm=I=-16:TP=-1.5:LRA=9[a]",
                    "-map", "[v]", "-map", "[a]", "-t", f"{END:.2f}",
                    "-c:v", "libx264", "-preset", "slow", "-crf", "18", "-profile:v", "high", "-r", "30",
                    "-c:a", "aac", "-b:a", "192k", "-ar", "48000", "-movflags", "+faststart", str(mp4)], check=True)
    return mp4


async def film(clip: str, out: Path):
    fn, cfg, keys, name = CLIPS[clip]
    frames = out / f"frames-{clip}"
    shutil.rmtree(frames, ignore_errors=True)
    frames.mkdir(parents=True)
    procs, base = up(Path(f"/tmp/bento-xclip-{clip}"), cfg, keys)
    try:
        async with async_playwright() as pw:
            b = await pw.chromium.launch(executable_path=os.environ.get("AGENTOS_CHROMIUM") or None, args=["--use-gl=swiftshader", "--enable-unsafe-swiftshader",
                                               "--ignore-gpu-blocklist"])
            c = await b.new_context(viewport={"width": W, "height": H}, device_scale_factor=SCALE,
                                    is_mobile=True, has_touch=True)
            p = await c.new_page()
            errs = []
            p.on("pageerror", lambda e: errs.append(str(e)))
            await p.goto(base + "/")
            await p.wait_for_function("typeof openApp === 'function'", timeout=30000)
            await p.wait_for_timeout(3000)
            if clip != "free":
                await p.evaluate("()=>{try{obClose()}catch(e){}}")
            await p.evaluate("()=>document.querySelectorAll('#toasts .toast').forEach(t=>t.remove())")
            t = Take(p, c, frames)
            await fn(t, base)
            await t.at(END)
            await t.stop()
            await p.wait_for_timeout(200)
            if errs:
                print(clip, "page errors:", errs[:5])
            await b.close()
    finally:
        down(procs)
    print(f"{clip}: {len(t.shots)} frames")
    return assemble(t.shots, t.start, out, name, seed=len(clip))


def main():
    clip, out = sys.argv[1], Path(sys.argv[2])
    out.mkdir(parents=True, exist_ok=True)
    for c in (CLIPS if clip == "all" else [clip]):
        print(asyncio.run(film(c, out)))


if __name__ == "__main__":
    main()
