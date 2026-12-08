"""Film the registry reel: a real `bento serve` on a throwaway home, at phone size, in one take.

    .venv/bin/python packaging/dev/registry-reel/film.py LINES_DIR OUT_DIR

LINES_DIR holds the narration as 1.wav … 8.wav, one per line in LINES (made with any speech
engine; the published reel used Piper's Cori voice, from public-domain recordings). The take
is timed to them: each line starts GAP after the one before, and what happens on screen
starts with its line.

What is on screen is the product: Store → Registry reads the stand-in registry (hub.py, the
same paths the real one answers), Get downloads and checks the file, the Import door's consent
screen installs the app, the Kanban Board reads a task through the stand-in brain
(packaging/dev/sample-apps-e2e/brain.py), a skill and a tool install, and the person's own app
is reported on and published under their name. Captions, tap marks and the two cards are laid
over the page; nothing in the app is changed.

Stdlib + Playwright + ffmpeg. The home is /tmp/bento-registry-reel and is removed first.
"""
import asyncio
import base64
import json
import math
import os
import shutil
import struct
import subprocess
import sys
import time
import urllib.request
import wave
from pathlib import Path

from playwright.async_api import async_playwright

ROOT = Path(__file__).resolve().parents[3]
PY = str(ROOT / ".venv" / "bin" / "python")
HERE = Path(__file__).resolve().parent
HOME = Path("/tmp/bento-registry-reel")
PORT, HUB, BRAIN = 8641, 9471, 9431
W, H, SCALE = 432, 768, 2.5          # 1080x1920
GAP, LEAD, TAIL = 0.55, 0.4, 1.6
HOLD = {3: 2.8}                      # extra seconds after a line, while the screen catches up

LINES = [
    "Apps and skills for your AI agent, in one registry. And every file is checked before it runs.",
    "This is the Bento Registry, right inside Bento. Bento's own listings are published as bentoboxos.",
    "I get the Kanban Board. Bento checks the publisher's signature, scans the app again on my machine, "
    "and shows me what it asks for.",
    "One tap, and it's on my desktop. I type a task in plain words, and the AI fills in the card.",
    "Skills work the same way. A weekly summary skill, installed in a tap.",
    "Tools arrive switched off, with the keys left for me to fill in.",
    "Built something yourself? Bento reads it for anything secret or personal. Then you publish it under "
    "your own name.",
    "The Bento Registry. Browse it free at bentoboxos.com.",
]

OVERLAY_CSS = """
#reel-cap{position:fixed;left:0;right:0;top:26px;height:96px;z-index:2147483646;pointer-events:none;
  display:flex;align-items:center;justify-content:center;text-align:center;padding:0 18px;
  background:linear-gradient(180deg,rgba(6,8,20,.96),rgba(6,8,20,.9) 80%,rgba(6,8,20,0));
  font:800 23px/1.15 Geist,Inter,system-ui,sans-serif;color:#fff;white-space:pre-line;letter-spacing:-.01em;
  text-shadow:0 2px 12px rgba(0,0,0,.6);transition:opacity .25s}
#reel-cap.off{opacity:0}
#reel-card{position:fixed;inset:0;z-index:2147483647;display:flex;flex-direction:column;align-items:center;
  justify-content:center;gap:20px;padding:40px 34px;text-align:center;pointer-events:none;
  background:radial-gradient(120% 80% at 50% 20%,#2a1f6b 0%,#0b0d1f 55%,#05060f 100%);
  color:#fff;font-family:Geist,Inter,system-ui,sans-serif;transition:opacity .45s}
#reel-card.off{opacity:0}
#reel-card .k{font:700 13px/1 Geist,Inter,system-ui;letter-spacing:.22em;text-transform:uppercase;color:#a99bff}
#reel-card .h{font:800 38px/1.08 Geist,Inter,system-ui;letter-spacing:-.02em}
#reel-card .s{font:500 18px/1.45 Geist,Inter,system-ui;color:#cfd3ff}
#reel-card .mark{font-size:60px;line-height:1}
#reel-card .row{display:flex;gap:8px;flex-wrap:wrap;justify-content:center}
#reel-card .chip{padding:8px 13px;border-radius:999px;background:rgba(255,255,255,.1);font:700 14px/1 Geist,Inter,system-ui}
#reel-card .url{margin-top:6px;padding:12px 20px;border-radius:14px;background:#fff;color:#16123a;
  font:800 22px/1 Geist,Inter,system-ui;letter-spacing:-.01em}
#reel-card .pill{padding:10px 18px;border-radius:999px;background:rgba(255,255,255,.1);font:700 14px/1 Geist,Inter,system-ui}
.reel-tap{position:fixed;width:46px;height:46px;margin:-23px 0 0 -23px;border-radius:50%;z-index:2147483645;
  pointer-events:none;background:rgba(255,255,255,.35);border:2px solid rgba(255,255,255,.9);
  animation:reeltap .55s ease-out forwards}
@keyframes reeltap{from{transform:scale(.4);opacity:1}to{transform:scale(1.3);opacity:0}}
"""

INTRO = ('<div class="mark">◇</div><div class="k">The Bento Registry · a real demo</div>'
         '<div class="h">Apps and skills for your AI agent.</div>'
         '<div class="s">Every file is checked<br>before it runs.</div>'
         '<div class="row"><span class="chip">▦ Apps</span><span class="chip">✎ Skills</span>'
         '<span class="chip">⚙ Tools</span><span class="chip">☼ Souls</span><span class="chip">◈ Agents</span></div>')
OUTRO = ('<div class="mark">◇</div><div class="h">The Bento Registry</div>'
         '<div class="s">Browse free. Publish from your own Bento.<br>Signed, scanned and checked on your machine.</div>'
         '<div class="url">bentoboxos.com/registry</div>'
         '<div class="pill">Open source · link in bio</div>')

READING_LIST = """<!doctype html><html><head><meta charset="utf-8"><title>Reading List</title>
<style>body{font-family:system-ui,sans-serif;margin:0;padding:18px;background:var(--bg,#0f1020);color:var(--tx,#e8eaf6)}
h1{font-size:20px;margin:0 0 12px}.row{display:flex;gap:8px}input{flex:1;padding:9px;border-radius:9px;border:1px solid #333a66;
background:#15183a;color:inherit}button{padding:9px 14px;border-radius:9px;border:0;background:#7c6cff;color:#fff;font-weight:700}
li{padding:8px 0;border-bottom:1px solid #22264a}.empty{opacity:.7;padding:14px 0}</style></head><body>
<div class="desktop-only"><h1>Reading List</h1><div class="row"><input id="t" placeholder="A book to read"><button id="add">Add</button></div>
<ul id="list"></ul><p class="empty" id="none">Nothing on the list yet.</p></div>
<div class="widget-only" id="w"></div>
<script>
let books=[];
function paint(){document.getElementById('list').innerHTML=books.map(b=>'<li>'+b.replace(/</g,'&lt;')+'</li>').join('');
  document.getElementById('none').style.display=books.length?'none':'';document.getElementById('w').textContent=books.length+' to read'}
async function load(){try{books=(await appData.get())?.books||[]}catch(e){books=[]}paint()}
document.getElementById('add').onclick=async()=>{const v=document.getElementById('t').value.trim();if(!v)return;
  books.push(v);document.getElementById('t').value='';paint();try{await appData.set({books})}catch(e){appToast('could not save')}};
load();
</script></body></html>"""


def pad(path: Path, secs: float, rate: int = 44100):
    """A slow, bright chord pad, made here so there is nothing to license."""
    chords = [(261.63, 329.63, 392.0), (220.0, 261.63, 329.63), (174.61, 220.0, 261.63), (196.0, 246.94, 293.66)]
    n = int(secs * rate)
    seg = secs / (len(chords) * 2)
    buf = bytearray()
    for i in range(n):
        t = i / rate
        k = int(t / seg) % len(chords)
        local = (t % seg) / seg
        env = min(1.0, local * 5, (1 - local) * 5)
        fade = min(1.0, t / 1.5, (secs - t) / 2.0)
        v = sum(math.sin(2 * math.pi * f * t) + .25 * math.sin(2 * math.pi * f * 2.004 * t) for f in chords[k])
        v *= 0.05 * env * fade
        buf += struct.pack("<h", max(-32767, min(32767, int(v * 32767))))
    w = wave.open(str(path), "w")
    w.setnchannels(1), w.setsampwidth(2), w.setframerate(rate)
    w.writeframes(bytes(buf))
    w.close()


def secs(path: Path) -> float:
    with wave.open(str(path)) as w:
        return w.getnframes() / w.getframerate()


def wait_up(url, n=120):
    for _ in range(n):
        try:
            urllib.request.urlopen(url, timeout=2)
            return
        except Exception:
            time.sleep(0.5)
    raise SystemExit("did not come up: " + url)


def up():
    shutil.rmtree(HOME, ignore_errors=True)
    (HOME / "work").mkdir(parents=True)
    (HOME / "config.json").write_text(json.dumps({
        "agent_name": "Bento", "setup_complete": True, "permissions_migrated": True,
        "default_model": "custom/fake-1", "workspace": str(HOME / "work"),
        "pricing": {"custom/fake-1": {"in": 0, "out": 0}}, "pricing_skip": ["custom/fake-1"],
        "providers": {"custom": {"enabled": True, "base_url": f"http://127.0.0.1:{BRAIN}/v1",
                                 "api_key": "", "models": ["fake-1"]}}}))
    env = {k: v for k, v in os.environ.items() if "PROXY" not in k.upper() and not k.startswith("AGENTOS_")}
    env.update(AGENTOS_HOME=str(HOME), AGENTOS_VAULT_KEYRING="0", NO_PROXY="127.0.0.1,localhost",
               AGENTOS_REGISTRY_BASE=f"http://127.0.0.1:{HUB}")
    logs = HOME / "logs"
    logs.mkdir()
    procs = [subprocess.Popen([PY, str(HERE / "hub.py"), str(HUB)], env=env, stdout=open(logs / "hub.log", "w"),
                              stderr=subprocess.STDOUT),
             subprocess.Popen([PY, str(ROOT / "packaging/dev/sample-apps-e2e/brain.py"), str(BRAIN)], env=env,
                              stdout=open(logs / "brain.log", "w"), stderr=subprocess.STDOUT)]
    wait_up(f"http://127.0.0.1:{HUB}/rest/v1/catalog")
    # the person: signed in to the registry as "maya", this machine registered, an app of their own
    subprocess.run([PY, "-c", f"""
from agentos import registryhub as hub, memory
hub.start_login('maya@example.com'); hub.finish_login('123456'); hub.set_handle('maya'); hub.register_machine("Maya's laptop")
s = memory.Store(r'{HOME / "agentos.db"}')
s.save_app('Reading List', '📚', 'Books to read, and what I thought of them', {READING_LIST!r}, note='built in App Studio')
"""], env=env, cwd=ROOT, check=True)
    procs.append(subprocess.Popen([PY, "-m", "agentos", "serve", "--port", str(PORT), "--no-browser",
                                   "--if-running", "fail"], env=env, cwd=ROOT,
                                  stdout=open(logs / "server.log", "w"), stderr=subprocess.STDOUT))
    wait_up(f"http://127.0.0.1:{PORT}/api/platform")
    return procs, f"http://127.0.0.1:{PORT}"


def down(procs):
    for p in procs:
        p.terminate()
    for p in procs:
        try:
            p.wait(10)
        except subprocess.TimeoutExpired:
            p.kill()


async def film(lines_dir: Path, out: Path, starts: list[float], end: float):
    frames = out / "frames"
    shutil.rmtree(frames, ignore_errors=True)
    frames.mkdir(parents=True)
    procs, base = up()
    shots, errs = [], []
    try:
        async with async_playwright() as pw:
            b = await pw.chromium.launch()
            c = await b.new_context(viewport={"width": W, "height": H}, device_scale_factor=SCALE,
                                    is_mobile=True, has_touch=True)
            p = await c.new_page()
            p.on("pageerror", lambda e: errs.append(str(e)))
            await p.goto(base + "/")
            await p.wait_for_function("typeof openApp === 'function'", timeout=30000)
            await p.wait_for_timeout(4000)
            await p.evaluate("()=>{STORE_TAB='registry';openApp('store')}")
            await p.wait_for_selector(".reg-card", timeout=20000)
            await p.add_style_tag(content=OVERLAY_CSS)
            await p.evaluate("""(intro)=>{const c=document.createElement('div');c.id='reel-cap';c.className='off';
                document.body.appendChild(c);const k=document.createElement('div');k.id='reel-card';k.innerHTML=intro;
                document.body.appendChild(k)}""", INTRO)
            await p.wait_for_timeout(800)

            cdp = await c.new_cdp_session(p)

            def on_frame(ev):
                fn = frames / f"{len(shots):05d}.jpg"
                fn.write_bytes(base64.b64decode(ev["data"]))
                shots.append((time.time(), fn))
                asyncio.ensure_future(cdp.send("Page.screencastFrameAck", {"sessionId": ev["sessionId"]}))

            cdp.on("Page.screencastFrame", on_frame)
            await cdp.send("Page.startScreencast", {"format": "jpeg", "quality": 92, "maxWidth": int(W * SCALE),
                                                     "maxHeight": int(H * SCALE), "everyNthFrame": 1})
            start = time.time()

            async def at(sec):
                d = start + sec - time.time()
                if d > 0:
                    await asyncio.sleep(d)

            async def line(i, extra=0.0):
                await at(starts[i] + extra)

            async def caption(text):
                await p.evaluate("""(t)=>{const c=document.getElementById('reel-cap');c.classList.add('off');
                    setTimeout(()=>{c.textContent=t;c.classList.toggle('off',!t)},180)}""", text)

            async def card(html):
                await p.evaluate("""(h)=>{const k=document.getElementById('reel-card');
                    if(h){k.innerHTML=h;k.classList.remove('off')}else k.classList.add('off')}""", html)

            async def show(loc):
                await loc.evaluate("e=>e.scrollIntoView({block:'center',behavior:'smooth'})")
                await p.wait_for_timeout(450)

            async def tap(loc, frame=None):
                await show(loc)
                box = await loc.bounding_box()
                x, y = box["x"] + box["width"] / 2, box["y"] + box["height"] / 2
                await p.evaluate("""([x,y])=>{const d=document.createElement('div');d.className='reel-tap';
                    d.style.left=x+'px';d.style.top=y+'px';document.body.appendChild(d);setTimeout(()=>d.remove(),700)}""",
                                 [x, y])
                await p.wait_for_timeout(160)
                await loc.click()

            def get_btn(name):
                return p.locator(".reg-card", has_text=name).locator("[data-get]")

            # 1: the hook card
            await line(1)
            await card("")
            await caption("The Bento Registry,\nright inside Bento")
            await p.wait_for_timeout(1400)
            await p.evaluate("()=>{const l=document.getElementById('reg-list');if(l)l.scrollIntoView({block:'start',behavior:'smooth'})}")
            await line(1, 3.2)
            await caption("Bento's own listings:\n✓ bentoboxos")
            await show(p.locator(".reg-card", has_text="Habit Tracker"))
            # 2: get an app
            await line(2)
            await caption("Get the Kanban Board")
            await tap(p.locator(".reg-kinds button", has_text="Apps"))
            await p.wait_for_timeout(700)
            await tap(get_btn("Kanban Board"))
            await line(2, 1.5)
            await caption("Signature ✓ · scanned again here\n· what it asks for")
            await p.locator(".c-ok").wait_for(timeout=15000)
            await p.wait_for_timeout(600)
            await p.evaluate("""()=>{const m=document.querySelector('.c-ok');const s=m&&m.closest('.modal,.sheet,.consent,[class*=consent]');
                if(s){const sc=[...s.querySelectorAll('*')].find(x=>x.scrollHeight>x.clientHeight+20);if(sc)sc.scrollTo({top:sc.scrollHeight/2,behavior:'smooth'})}}""")
            # 3: install it and use it
            await line(3)
            await caption("One tap, and it's installed")
            await tap(p.locator(".c-ok"))
            await p.wait_for_timeout(1300)
            aid = await p.evaluate("""async()=>{await loadUserApps();const a=(await (await fetch('/api/apps')).json());
                const l=(a.apps||a).find(x=>x.name==='Kanban Board');openApp('ua_'+l.id);return l.id}""")
            await p.wait_for_timeout(1500)
            fr = p.frame_locator(f"iframe[src*='{aid}']").first
            ex = fr.get_by_text("Try it with an example")
            if await ex.count():
                await ex.first.click()
            await line(3, 2.1)
            await caption("A task in plain words…")
            q = fr.locator("#quick")
            await q.click()
            await q.type("Send Sam the invoice by Thursday, it's urgent", delay=26)
            await q.press("Enter")
            made = fr.locator(".kb-card", has_text="Send Sam the invoice").first
            await made.wait_for(timeout=15000)
            await caption("…the AI fills in the card")
            await made.evaluate("e=>e.scrollIntoView({block:'center',behavior:'smooth'})")
            # 4: a skill
            await line(4)
            await p.evaluate("()=>{STORE_TAB='registry';REG.kind='skill';openApp('store');refreshApp('store')}")
            await p.wait_for_timeout(900)
            await caption("Skills, the same way")
            await tap(get_btn("Weekly summary"))
            await p.locator("#reg-inst").wait_for(timeout=10000)
            await line(4, 2.6)
            await tap(p.locator("#reg-inst"))
            await caption("Installed in a tap")
            # 5: a tool
            await line(5)
            await caption("Tools arrive switched off")
            await tap(p.locator(".reg-kinds button", has_text="Tools"))
            await p.wait_for_timeout(700)
            await tap(get_btn("Notion"))
            await p.locator("#reg-inst").wait_for(timeout=10000)
            await show(p.locator("#reg-inst"))
            await line(5, 2.2)
            await tap(p.locator("#reg-inst"))
            # 6: publish your own
            await line(6)
            await caption("Built something yourself?")
            await p.evaluate("()=>{const d=document.getElementById('reg-pub');d.open=true;d.dispatchEvent(new Event('toggle'))}")
            await p.locator("#rp-check").wait_for(timeout=10000)
            await show(p.locator("#rp-check"))
            # the Kanban Board installed a moment ago is in the list too (and is bentoboxos's name)
            await p.locator("#rp-item").select_option(label="Reading List")
            await tap(p.locator("#rp-check"))
            await p.locator("#rp-go").wait_for(timeout=10000)
            await caption("Checked for anything\nsecret or personal")
            await show(p.locator(".reg-rep"))
            await line(6, 3.4)
            await caption("Published under\nyour own name")
            s = p.locator("#rp-sum")
            # the form fills the line in from the app's description: shown, then written over by hand
            await s.click()
            await s.fill("")
            await s.type("Books to read, and what I thought of them", delay=18)
            await tap(p.locator("#rp-go"))
            await p.locator(".reg-done").wait_for(timeout=10000)
            await show(p.locator(".reg-done"))
            # 7: the close
            await line(7)
            await caption("")
            await card(OUTRO)
            await at(end)
            await cdp.send("Page.stopScreencast")
            await p.wait_for_timeout(300)
            await b.close()
    finally:
        down(procs)
    if errs:
        print("page errors:", errs[:5])
    return shots, start


def assemble(shots, t0, lines_dir: Path, starts, end, out: Path):
    lst = out / "frames.txt"
    times = [max(0.0, ts - t0) for ts, _ in shots]
    rows = []
    for i, (_ts, fn) in enumerate(shots):
        nxt = times[i + 1] if i + 1 < len(shots) else end
        rows += [f"file '{fn}'", f"duration {max(0.001, nxt - (0 if i == 0 else times[i])):.4f}"]
    rows.append(f"file '{shots[-1][1]}'")
    lst.write_text("\n".join(rows) + "\n")
    pad(out / "pad.wav", end)
    inputs, mix = [], []
    for i in range(len(LINES)):
        inputs += ["-i", str(lines_dir / f"{i + 1}.wav")]
        ms = int(starts[i] * 1000)
        mix.append(f"[{i + 1}:a]adelay={ms}|{ms},apad[l{i}]")
    n = len(LINES)
    graph = (";".join(mix) + ";" + "".join(f"[l{i}]" for i in range(n)) +
             f"amix=inputs={n}:duration=longest:normalize=0[vo];[{n + 1}:a]volume=0.5[bed];"
             "[vo][bed]amix=inputs=2:duration=longest:normalize=0,loudnorm=I=-15:TP=-1.5:LRA=9[a];"
             "[0:v]scale=1080:1920:flags=lanczos,fps=30,format=yuv420p[v]")
    mp4 = out / "bentoboxos-registry-reel.mp4"
    subprocess.run(["ffmpeg", "-y", "-hide_banner", "-loglevel", "error", "-f", "concat", "-safe", "0", "-i", str(lst),
                    *inputs, "-i", str(out / "pad.wav"), "-filter_complex", graph, "-map", "[v]", "-map", "[a]",
                    "-t", f"{end:.2f}", "-c:v", "libx264", "-preset", "slow", "-crf", "18", "-profile:v", "high",
                    "-r", "30", "-c:a", "aac", "-b:a", "192k", "-ar", "48000", "-movflags", "+faststart", str(mp4)],
                   check=True)
    return mp4


def main():
    lines_dir, out = Path(sys.argv[1]), Path(sys.argv[2])
    out.mkdir(parents=True, exist_ok=True)
    starts, t = [], LEAD
    for i in range(len(LINES)):
        starts.append(t)
        t += secs(lines_dir / f"{i + 1}.wav") + GAP + HOLD.get(i, 0)
    end = t - GAP + TAIL
    shots, t0 = asyncio.run(film(lines_dir, out, starts, end))
    print(f"{len(shots)} frames over {shots[-1][0] - t0:.1f} s; the reel is {end:.1f} s")
    print(assemble(shots, t0, lines_dir, starts, end, out))


if __name__ == "__main__":
    main()
