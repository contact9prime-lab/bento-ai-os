"""Reels, live: an answer plays as a reel on the Stage, one is written from a few words, edited, and filmed.

    python packaging/dev/reels/run.py OUT_DIR [TREE] [--phone] [--real]

A real `bento serve` on a throwaway home with three answers on the Stage. Every control is pressed and read back from the
server, the video is opened with ffprobe, and each screen is photographed and measured. `--real` has Claude Code write the
script instead of the stand-in here. TREE is the code to run (run it from a frozen copy)."""
import asyncio
import json
import os
import re
import shutil
import subprocess
import sys
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "goals"))
import run as base  # noqa: E402
from run import BASE, OUT, PORT, TREE, call, page  # noqa: E402

REAL, SIZE = "--real" in sys.argv, "phone" if "--phone" in sys.argv else "desk"
PY = os.environ.get("BENTO_PY", sys.executable)
found: list[str] = []

SEED = r'''
import json, time
from agentos import config as cfgmod, stage
from agentos.memory import Store
cfg, store = cfgmod.load_config(), Store()
def story(q, answer, scenes):
    cid = store.create_conversation(q[:60], origin="user")
    store.add_message(cid, "user", q)
    for s in scenes:
        stage.add(store, cid, stage.clean(s)[0])
    store.add_message(cid, "assistant", answer)
    time.sleep(1.1)
    return cid
story("Why do good ideas come at night?", "Your brain keeps working on a problem while you rest.", [
  {"kind": "chart", "chart_type": "bar", "title": "People who found the trick", "caption": "In one study, people who slept on it solved it far more often.", "say": "People who slept on it found the trick far more often.", "unit": "%", "source": "A sleep study, made up for this picture", "series": [{"name": "found it", "points": [["Slept on it", 59], ["Stayed awake", 23]]}]},
  {"kind": "steps", "title": "What to do tonight", "say": "So do three small things tonight.", "ordered": True, "items": [{"title": "Write the problem down"}, {"title": "Leave it alone"}, {"title": "Sleep eight hours"}]}])
story("How did coffee reach Europe?", "By ship, through Venice, and then everywhere.", [
  {"kind": "timeline", "title": "How coffee reached Europe", "source": "An encyclopedia", "events": [{"when": "1500s", "label": "Coffee houses open in Istanbul"}, {"when": "1615", "label": "Merchants bring coffee to Venice by ship"}, {"when": "1652", "label": "London gets its first coffee house"}]},
  {"kind": "numbers", "title": "Today", "say": "Now the world drinks two billion cups a day.", "source": "A trade body", "items": [{"label": "cups a day", "value": "2 billion", "note": "The world drinks two billion cups a day."}]}])
print("ok")
'''
SCRIPT = {"title": "Why octopuses have three hearts", "tag": "Oceans", "look": "studio", "source": "A field guide", "shots": [
    {"say": "This animal needs three hearts to stay alive.", "key": "three hearts", "thing": "whale"},
    {"say": "Two of them only push blood through its gills.", "key": "Two", "thing": "watering"},
    {"say": "The third feeds everything else.", "key": "everything else", "thing": "generator"},
    {"say": "And here is the strange part.", "key": "strange part", "thing": "glass"},
    {"say": "When it swims, that heart stops.", "key": "stops", "thing": "clock"},
    {"say": "So it would rather walk than run.", "key": "walk", "thing": "boots"},
    {"say": "It costs 99999 dollars.", "key": "99999", "thing": "till"}],
    "caption": "It has three hearts and still gets tired.\n\nSave this for the next time somebody says you're slow.", "hashtags": ["#octopus", "#ocean", "#didyouknow"]}


def check(ok, words):
    print(("  ok   " if ok else "  FAIL ") + words, flush=True)
    if not ok:
        found.append(words)


class Brain(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"

    def log_message(self, *a):
        pass

    def _send(self, body, kind):
        b = body.encode()
        self.send_response(200)
        self.send_header("Content-Type", kind)
        self.send_header("Content-Length", str(len(b)))
        self.end_headers()
        self.wfile.write(b)

    def do_GET(self):
        self._send(json.dumps({"data": [{"id": "fake-1", "object": "model"}]}), "application/json")

    def do_POST(self):
        said = self.rfile.read(int(self.headers["Content-Length"])).decode()
        time.sleep(2.5)
        s = json.loads(json.dumps(SCRIPT))
        if "CHANGE IT LIKE THIS" in said:
            s["shots"][0] = {"say": "It has three hearts, and one keeps stopping.", "key": "three hearts", "thing": "whale"}
        text = json.dumps(s)
        chunk = lambda d, f=None, u=None: "data: " + json.dumps({"id": "x", "object": "chat.completion.chunk", "model": "fake-1", "choices": [] if u else [{"index": 0, "delta": d, "finish_reason": f}], **({"usage": u} if u else {})}) + "\n\n"  # noqa: E731
        if json.loads(said).get("stream"):
            self._send(chunk({"role": "assistant", "content": text}) + chunk({}, "stop") + chunk({}, u={"prompt_tokens": 500, "completion_tokens": 90, "total_tokens": 590}) + "data: [DONE]\n\n", "text/event-stream")
        else:
            self._send(json.dumps({"id": "x", "model": "fake-1", "choices": [{"index": 0, "finish_reason": "stop", "message": {"role": "assistant", "content": text}}], "usage": {"total_tokens": 590}}), "application/json")


MEASURE = """floor=>{const root=WM.wins.get('stage').el.querySelector('.wbody'),vis=e=>{const r=e.getBoundingClientRect(),s=getComputedStyle(e);return r.width>0&&r.height>0&&s.visibility!=='hidden'&&!e.closest('.st-chat')};
 const box=e=>{const r=e.getBoundingClientRect(),m=e.closest('.rl-main'),b=m&&m.getBoundingClientRect();return{left:r.left,right:r.right,top:b?Math.max(r.top,b.top):r.top,bottom:b?Math.min(r.bottom,b.bottom):r.bottom}};
 const seen=e=>{const r=e.getBoundingClientRect(),x=Math.max(1,Math.min(innerWidth-2,(r.left+r.right)/2)),h=document.elementFromPoint(x,(r.top+r.bottom)/2);return !!h&&(e.contains(h)||h.contains(e)&&h.closest('.rl-lk'))};
 const inside=e=>{for(let p=e.parentElement;p&&p!==root;p=p.parentElement){const o=getComputedStyle(p).overflowX;if(o==='auto'||o==='scroll'||o==='hidden')return false}return true};
 const all=[...root.querySelectorAll('button,textarea,input:not([type=checkbox]),a')].filter(vis).filter(seen).filter(e=>!e.closest('.rl-words')&&!e.closest('.stg-bar > .rl-looks'));
 const small=floor?all.filter(e=>!e.classList.contains('rl-seg')&&e.getBoundingClientRect().height<floor).map(e=>(e.textContent||e.placeholder||e.getAttribute('aria-label')||e.tagName).trim().slice(0,24)+' '+Math.round(e.getBoundingClientRect().height)):[];
 const wide=[...root.querySelectorAll('.rl *,.rl-now *')].filter(vis).filter(inside).filter(e=>{const r=e.getBoundingClientRect();return r.right>innerWidth+1||r.left<-1}).map(e=>e.className+' '+Math.round(e.getBoundingClientRect().right)).slice(0,5);
 const hit=[];for(let i=0;i<all.length;i++)for(let j=i+1;j<all.length;j++){const x=all[i],y=all[j];if(x.contains(y)||y.contains(x))continue;const a=box(x),b=box(y);if(Math.min(a.right,b.right)-Math.max(a.left,b.left)>2&&Math.min(a.bottom,b.bottom)-Math.max(a.top,b.top)>2)hit.push((x.textContent||x.className).slice(0,18)+' x '+(y.textContent||y.className).slice(0,18))}
 const cut=all.filter(e=>e.tagName!=='TEXTAREA'&&e.tagName!=='INPUT'&&e.scrollWidth>e.clientWidth+2).map(e=>e.textContent.slice(0,24));return {small:small.slice(0,6),wide,hit:hit.slice(0,4),cut:cut.slice(0,4)}}"""


async def main():
    from playwright.async_api import async_playwright
    home = OUT / "home"
    shutil.rmtree(home, ignore_errors=True)
    (home / "work").mkdir(parents=True)
    env = {k: v for k, v in os.environ.items() if not k.startswith("AGENTOS_") and (REAL or "PROXY" not in k.upper())}
    env.update(AGENTOS_HOME=str(home), AGENTOS_VAULT_KEYRING="0", AGENTOS_NO_ACCOUNT_STEP="1", PYTHONPATH=str(TREE), NO_PROXY="127.0.0.1,localhost")
    if not REAL:
        env["HOME"] = str(home)
        threading.Thread(target=ThreadingHTTPServer(("127.0.0.1", PORT + 1), Brain).serve_forever, daemon=True).start()
    (home / "config.json").write_text(json.dumps({
        "port": PORT, "setup_complete": True, "permissions_migrated": True, "agent_name": "Bento", "workspace": str(home / "work"), "profile": "full",
        "netwatch": {"mode": "off"}, "browser": {"auto": False}, "pool": {"on": False}, "autonomy": "balanced", "sandbox": {"root": str(home / "work")},
        "memory": {"inject_facts": 0, "auto_learn": False}, **({"engine": "claude-code"} if REAL else {
            "default_model": "custom/fake-1", "pricing": {"custom/fake-1": {"in": 0, "out": 0}}, "pricing_skip": ["custom/fake-1"],
            "providers": {"custom": {"enabled": True, "base_url": f"http://127.0.0.1:{PORT + 1}/v1", "api_key": "", "models": ["fake-1"]}}})}))
    got = subprocess.run([PY, "-c", SEED], cwd=TREE, env=env, capture_output=True, text=True)
    if got.returncode:
        raise SystemExit(got.stderr[-3000:])
    srv = subprocess.Popen([PY, "-m", "agentos", "serve", "--port", str(PORT), "--host", "127.0.0.1", "--no-browser"], cwd=TREE, env=env, stdout=(OUT / "server.log").open("w"), stderr=subprocess.STDOUT)
    reels = lambda: call("GET", "/api/reels")["reels"]                 # noqa: E731
    try:
        for _ in range(160):
            try:
                call("GET", "/api/reels", t=3)
                break
            except Exception:                                         # noqa: BLE001
                time.sleep(.25)
        async with async_playwright() as pw:
            b = await pw.chromium.launch()
            p = await page(b, SIZE)

            async def snap(name, wait=900, top=None):
                if top is not None:
                    await p.evaluate("y=>{const m=document.querySelector('.rl-main');if(m)m.scrollTop=y}", top)
                await p.wait_for_timeout(wait)
                await p.screenshot(path=str(OUT / f"reels-{name}-{SIZE}.png"))
                m = await p.evaluate(MEASURE, 43.5 if SIZE == "phone" else 0)
                check(not any(m.values()), f"{SIZE} {name}: fits, nothing on another control, nothing cut{', a fingertip tall' if SIZE == 'phone' else ''} { {k: v for k, v in m.items() if v} or ''}")
            t0 = time.time()
            await p.evaluate("()=>{localStorage.setItem('reel.sound','0');openApp('stage');const w=WM.wins.get('stage');if(innerWidth>800&&w){w.el.style.width='1180px';w.el.style.height='726px';w.el.style.left='130px';w.el.style.top='50px'}}")
            try:
                await p.wait_for_selector(".rl-stage.on", timeout=25000)
            except Exception:                                         # noqa: BLE001
                await p.screenshot(path=str(OUT / "stuck.png"))
                raise SystemExit(f"it never played: {p.errs} {await p.evaluate('()=>JSON.stringify({now:REELS.now,cur:STAGE.cur,n:STAGE.scenes.length,skip:REEL_SKIP,tab:STAGE.tab})')}")
            print(f"  the answer was playing as a reel {time.time() - t0:.1f}s after the Stage was opened")
            check(await p.evaluate("()=>REELS.P&&REELS.P.R.shots.length") >= 3, "an answer opens as a reel, cut from its own scenes")
            await p.evaluate("()=>{const P=REELS.P;P.pause();P.t=P.R.still(1);P.draw()}")
            await snap("now")
            await p.locator(".rl-look", has_text="Poster").click()
            await p.wait_for_function("()=>REELS.P&&REELS.P.look==='poster'&&REELS.P.R", timeout=15000)
            await p.evaluate("()=>{const P=REELS.P;P.pause();P.t=P.R.still(0);P.draw()}")
            await snap("now-poster")
            check(reels()[0]["basis"] == "story" and not reels()[0]["directed"], "a first cut, made with no AI")
            await p.get_by_role("button", name="Pictures").click()
            await p.wait_for_selector(".stg:not(.rl-now) .rl-go", timeout=9000)
            check(True, "Pictures shows what it was cut from, with a way back")
            await p.locator(".rl-go").click()
            await p.wait_for_selector(".rl-stage.on", timeout=15000)
            # the room
            await p.evaluate("()=>{REELS.cur=null;REELS.list=null;STAGE.tab='reels';reelStop();stagePaint()}")
            await p.wait_for_selector(".rl-ask textarea", timeout=15000)
            await p.wait_for_timeout(2600)
            await snap("home")
            ask = "Why octopuses have three hearts. Two push blood through the gills, one feeds the body, and that one stops when it swims, so an octopus would rather walk." if REAL else "Why octopuses have three hearts"
            await p.fill(".rl-ask textarea", ask)
            t0 = time.time()
            await p.get_by_role("button", name="Write it").click()
            await p.wait_for_selector(".rl-writing", timeout=9000)
            await snap("writing", 500)
            await p.wait_for_selector(".rl-grid", timeout=200000)
            print(f"  written in {time.time() - t0:.1f}s")
            r = next(x for x in reels() if x["basis"] == "words")
            (OUT / "script.json").write_text(json.dumps(r["reel"], indent=1, ensure_ascii=False))
            check(r["directed"] and len(r["reel"]["shots"]) >= 5, f"written: {len(r['reel']['shots'])} lines")
            if not REAL:
                check(not any("99999" in s["say"] for s in r["reel"]["shots"]) and any("99999" in s for s in r["said"]), "a number nobody gave was left out, and it says so")
            await p.wait_for_function("()=>REELS.wall.length===9&&REELS.wall.every(w=>w.R)", timeout=60000)
            await snap("one", 1200)
            if SIZE == "phone":
                await snap("one-looks", 600, 560)
                await snap("one-lines", 600, 1100)
            # change it in words, then by hand
            await p.fill(".rl-chg input", "Make the first line stronger")
            await p.get_by_role("button", name="Change it", exact=True).click()
            was = r["reel"]["shots"][0]["say"]
            await p.wait_for_selector(".rl-writing,.rl-grid[data-busy],.rl-note", timeout=9000)
            await asyncio.sleep(1)
            for _ in range(200):
                r = call("GET", f"/api/reels/{r['id']}")["reel"]
                if not r["busy"]:
                    break
                await asyncio.sleep(1)
            check(r["reel"]["shots"][0]["say"] != was, f"changed in words: “{r['reel']['shots'][0]['say']}”")
            await p.wait_for_timeout(2500)
            first = p.locator(".rl-line textarea").first
            await first.fill("One of its three hearts keeps stopping.")
            await first.blur()
            await p.wait_for_timeout(1500)
            check(call("GET", f"/api/reels/{r['id']}")["reel"]["reel"]["shots"][0]["say"].startswith("One of its three"), "a line edited by hand is kept")
            await p.locator(".rl-pic").first.click()
            await p.fill(".rl-drawer input[type=search]", "med")
            await snap("objects", 700, 900 if SIZE == "phone" else 420)
            await p.locator(".rl-obj[title=medical]").click()
            await p.wait_for_timeout(1500)
            check(call("GET", f"/api/reels/{r['id']}")["reel"]["reel"]["shots"][0].get("thing") == "medical", "another object is picked by name")
            await p.locator(".rl-pic").nth(1).click()
            await p.set_input_files(".rl-drawer input[accept='image/*']", str(TREE / "agentos/ui/assets/reel/props/clock.webp"))
            await p.wait_for_function("()=>document.querySelectorAll('.rl-pic img.ph').length>0", timeout=15000)
            check(str(call("GET", f"/api/reels/{r['id']}")["reel"]["reel"]["shots"][1].get("pic")).endswith(".jpg"), "their own picture is in a line")
            # two looks, filmed
            want = r["reel"]["look"]
            other, both = "loud" if want != "loud" else "cutout", 2 if SIZE == "desk" else 1
            if both == 2:
                await p.evaluate("o=>{document.querySelector('.rl-main').scrollTop=0;const i=REELS.looks.findIndex(l=>l.id===o);document.querySelectorAll('.rl-tick input')[i].click()}", other)
            await p.get_by_role("button", name="Make 2 videos" if both == 2 else "Make the video").click()
            t0 = time.time()
            await snap("filming", 5000, 0 if SIZE == "desk" else 620)
            for _ in range(240):
                r = call("GET", f"/api/reels/{r['id']}")["reel"]
                if not r["busy"]:
                    break
                await asyncio.sleep(1)
            check(len(r["films"]) == both and not any(f["old"] for f in r["films"]), f"{both} made in {time.time() - t0:.0f}s: {[(f['look'], f['mb']) for f in r['films']]}")
            files = sorted((home / "work" / "stage").glob("*.mp4"))
            for f in files:
                o = json.loads(subprocess.run(["ffprobe", "-v", "error", "-show_entries", "stream=codec_name,width,height,avg_frame_rate:format=duration", "-of", "json", str(f)], capture_output=True, text=True).stdout)
                v = o["streams"][0]
                check([v["codec_name"], v["width"], v["height"], v["avg_frame_rate"]] == ["h264", 1080, 1920, "30/1"] and o["streams"][1]["codec_name"] == "aac", f"{f.name}: 1080x1920, 30 a second, H.264 and AAC, {float(o['format']['duration']):.1f}s")
            check(len(files) == both, "they are in the workspace's stage folder")
            await p.wait_for_timeout(1500)
            await snap("videos", 900, 0 if SIZE == "desk" else 1000)
            await p.locator(".rl-tabs button", has_text="Post").click()
            await snap("post", 500, 420 if SIZE == "desk" else 1000)
            await p.get_by_role("button", name="All reels").click()
            await snap("shelf", 2600, 0 if SIZE == "desk" else 500)
            check(not p.errs, f"nothing went wrong in the page {p.errs[:3] or ''}")
            await b.close()
        t = subprocess.run([PY, "-m", "agentos", "stage", "reel"], cwd=TREE, env=env, capture_output=True, text=True)
        (OUT / "terminal.txt").write_text(t.stdout + t.stderr)
        check("shots" in t.stdout and t.returncode == 0, "terminal: bento stage reel lists them")
    finally:
        srv.terminate()
        try:
            srv.wait(20)
        except Exception:                                             # noqa: BLE001
            srv.kill()
    err = re.findall(r"Traceback.*", (OUT / "server.log").read_text())
    check(not err, f"no error in the server's log {err[:1] or ''}")
    print(json.dumps({"findings": found}, ensure_ascii=False))


if __name__ == "__main__":
    asyncio.run(main())
