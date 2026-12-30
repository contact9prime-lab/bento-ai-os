"""The reels studio, live: a style from words, the band's tracks, a song and a clip of their own, music and a moving picture made by
a connected service after a yes on its price, other first lines, the facts, a series, and a short film with all of it in.

    python packaging/dev/reels/studio.py OUT_DIR [TREE] [--phone]

A real `bento serve`, a real MCP server (maker_mcp.py) and the real gate; only the model is scripted. TREE is the code to run."""
import asyncio
import importlib.util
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

HERE = Path(__file__).resolve().parent
_spec = importlib.util.spec_from_file_location("reels_run", HERE / "run.py")          # its own neighbour is called run too
reels = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(reels)
OUT, PORT, SIZE, TREE, call, check, found, page = reels.OUT, reels.PORT, reels.SIZE, reels.TREE, reels.call, reels.check, reels.found, reels.page

PY = os.environ.get("BENTO_PY", sys.executable)
STYLE = {"name": "Harbour Postcard", "line": "Sunny and a little faded, with a white border.", "base": "scrap", "accent": "#0f8f86", "ground": "#fbeed3", "faces": {"key": "hand"},
         "cuts": ["up", "iris", "whip"], "mark": "burst", "grade": "fade", "frame": "white", "motion": "calm", "track": "acoustic", "sign": "Paper & Co", "glitter": True}
SEED = r'''
import json, sys
from agentos import config as cfgmod, reel
from agentos.memory import Store
store = Store(); cfgmod.load_config()
raw = json.loads(sys.argv[1])
x, said = reel.clean({**raw, "openings": ["What if the answer is a nap?", "Three famous ideas came in a dream."], "caption": "Sleep on it.", "hashtags": ["#ideas"]})
assert not said, said
facts = [{"say": "Fifteen seconds of light sleep tripled the chance of finding a hidden rule, 83% against 30%.", "from": "Lacaux et al., Science Advances, 2021", "url": "https://pmc.ncbi.nlm.nih.gov/articles/PMC8654287"},
         {"say": "Mary Shelley said Frankenstein came to her in a waking dream in 1816.", "from": "Her own introduction, 1831", "url": "https://example.org/shelley"}]
ids = []
for i, t in enumerate(("Why your best ideas come late", "What a nap does", "How to sleep on it"), 1):
    r = reel.new(store, {**x, "title": t}, basis="words", directed=True, facts=facts, seconds=30, series={"id": "s", "title": "Better ideas", "part": i, "of": 3}, material="83% 30% 1816 1921 1965", **{"from": t})
    ids.append(r["id"])
print(json.dumps(ids))
'''


class Brain(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"

    def log_message(self, *a):
        pass

    def do_GET(self):
        self._send(json.dumps({"data": [{"id": "fake-1"}]}), "application/json")

    def _send(self, body, kind):
        b = body.encode()
        self.send_response(200)
        self.send_header("Content-Type", kind)
        self.send_header("Content-Length", str(len(b)))
        self.end_headers()
        self.wfile.write(b)

    def do_POST(self):
        body = json.loads(self.rfile.read(int(self.headers["Content-Length"])).decode())
        said, got = json.dumps(body.get("messages")), [m for m in body["messages"] if m.get("role") == "tool"]
        names = [(t.get("function") or t)["name"] for t in body.get("tools") or []]
        text, tool = "ok", None
        if "You design the look" in said:
            text = json.dumps(STYLE)
        elif "You make ONE thing" in said:
            video, reads = "One moving picture" in said, "One narrator reads" in said
            if len(got) == 0:
                tool = (next(n for n in names if n.endswith("estimate_cost")), {"what": "video" if video else "music"})
            elif len(got) == 1:
                text = f"I'm about to make one {'moving picture' if video else 'recording of the lines' if reads else 'song'} for this reel. It costs 12 credits, about $0.60."
                tool = (next(n for n in names if n.endswith("generate_video" if video else "text_to_speech" if reads else "generate_music")), {"text": "the lines"} if reads else {"prompt": "for the reel"})
            else:
                text = "It is ready."
            reels_tools.append(names)
        ch = lambda d, f=None: "data: " + json.dumps({"id": "x", "object": "chat.completion.chunk", "model": "fake-1", "choices": [{"index": 0, "delta": d, "finish_reason": f}]}) + "\n\n"  # noqa: E731
        call_ = {"tool_calls": [{"index": 0, "id": f"c{time.time_ns()}", "type": "function", "function": {"name": tool[0], "arguments": json.dumps(tool[1])}}]} if tool else {}
        if body.get("stream"):
            self._send(ch({"role": "assistant", "content": text if text != "ok" or not tool else ""}) + (ch(call_) if tool else "") + ch({}, "tool_calls" if tool else "stop") + "data: [DONE]\n\n", "text/event-stream")
        else:
            self._send(json.dumps({"id": "x", "model": "fake-1", "choices": [{"index": 0, "finish_reason": "stop", "message": {"role": "assistant", "content": text}}], "usage": {"total_tokens": 9}}), "application/json")


reels_tools: list = []


async def main():
    from playwright.async_api import async_playwright
    home = OUT / "home"
    shutil.rmtree(home, ignore_errors=True)
    (home / "work").mkdir(parents=True)
    log, clip, mine = OUT / "maker.log", OUT / "clip.mp4", OUT / "mine.wav"
    log.write_text("")
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-f", "lavfi", "-i", "testsrc2=size=360x640:rate=24:duration=4", "-pix_fmt", "yuv420p", str(clip)], check=True)
    subprocess.run([PY, "-c", f"import sys;sys.argv=['x','/dev/null','x'];sys.path.insert(0,{str(HERE)!r});import maker_mcp;open({str(mine)!r},'wb').write(maker_mcp.song(100,20))"], check=True)
    env = {k: v for k, v in os.environ.items() if not k.startswith("AGENTOS_") and "PROXY" not in k.upper()}
    env.update(AGENTOS_HOME=str(home), HOME=str(home), AGENTOS_VAULT_KEYRING="0", AGENTOS_NO_ACCOUNT_STEP="1", PYTHONPATH=str(TREE), NO_PROXY="127.0.0.1,localhost")
    threading.Thread(target=ThreadingHTTPServer(("127.0.0.1", PORT + 1), Brain).serve_forever, daemon=True).start()
    (home / "config.json").write_text(json.dumps({
        "port": PORT, "setup_complete": True, "permissions_migrated": True, "agent_name": "Bento", "workspace": str(home / "work"), "profile": "full", "netwatch": {"mode": "off"}, "browser": {"auto": False},
        "pool": {"on": False}, "autonomy": "balanced", "sandbox": {"root": str(home / "work")}, "memory": {"inject_facts": 0, "auto_learn": False}, "default_model": "custom/fake-1",
        "pricing": {"custom/fake-1": {"in": 0, "out": 0}}, "pricing_skip": ["custom/fake-1"], "providers": {"custom": {"enabled": True, "base_url": f"http://127.0.0.1:{PORT + 1}/v1", "api_key": "", "models": ["fake-1"]}},
        "mcp_servers": {"tuneroom": {"transport": "stdio", "command": PY, "args": f"{HERE / 'maker_mcp.py'} {log} {clip}", "enabled": True}}}))
    seed = subprocess.run([PY, "-c", SEED, (HERE / "night.json").read_text(encoding="utf-8")], cwd=TREE, env=env, capture_output=True, text=True)
    if seed.returncode:
        raise SystemExit(seed.stderr[-3000:])
    rid = json.loads(seed.stdout.strip().splitlines()[-1])[0]
    srv = subprocess.Popen([PY, "-m", "agentos", "serve", "--port", str(PORT), "--host", "127.0.0.1", "--no-browser"], cwd=TREE, env=env, stdout=(OUT / "server.log").open("w"), stderr=subprocess.STDOUT)
    one = lambda: call("GET", f"/api/reels/{rid}")["reel"]             # noqa: E731

    async def quiet(n=60):
        for _ in range(n * 4):
            r = one()
            if not r["busy"]:
                return r
            await asyncio.sleep(.25)
        return one()
    try:
        for _ in range(200):
            try:
                if call("GET", "/api/reels/kit", t=3)["makers"]:
                    break
            except Exception:                                         # noqa: BLE001
                pass
            time.sleep(.25)
        kit = call("GET", "/api/reels/kit")
        check([m["name"] for m in kit["makers"]] == ["tuneroom"] and set(kit["makers"][0]["makes"]) == {"music", "clip"} and kit["makers"][0]["prices"], f"what a connected service makes is read from its own tools: {kit['makers']}")
        check(len(kit["tracks"]) == 8 and kit["lengths"] == [15, 30, 60, 90], "eight kinds of music, four lengths")
        async with async_playwright() as pw:
            b = await pw.chromium.launch()
            p = await page(b, SIZE)

            async def snap(name, wait=700, top=None):
                if top is not None:
                    await p.evaluate("s=>{const m=document.querySelector('.rl-main');if(!m)return;if(typeof s==='number')m.scrollTop=s;else{const e=document.querySelector(s);if(e)m.scrollTop+=e.getBoundingClientRect().top-m.getBoundingClientRect().top-20}}", top)
                await p.wait_for_timeout(wait)
                await p.screenshot(path=str(OUT / f"studio-{name}-{SIZE}.png"))
                m = await p.evaluate(reels.MEASURE, 43.5 if SIZE == "phone" else 0)
                check(not any(m.values()), f"{SIZE} {name}: fits, nothing on another control, nothing cut { {k: v for k, v in m.items() if v} or ''}")
            await p.evaluate("id=>{localStorage.setItem('reel.sound','0');reelOpen(id);setTimeout(()=>{const w=WM.wins.get('stage');if(innerWidth>800&&w){w.el.style.width='1180px';w.el.style.height='726px';w.el.style.left='130px';w.el.style.top='50px'}},300)}", rid)
            await p.wait_for_selector(".rl-mus .rl-tr", timeout=25000)
            await p.wait_for_function("()=>REELS.wall.length===9&&REELS.wall.every(w=>w.R)", timeout=60000)
            check(await p.locator(".rl-series .rl-tr").count() == 3, "the three parts of its series are one tap away")
            await snap("room", 1000, 0)
            # the band
            t0 = time.time()
            await p.locator(".rl-mus .rl-tr", has_text="Jazz").click()
            await p.wait_for_function("()=>REELS.P&&REELS.P.src&&REELS.P.R.track==='jazz'", timeout=30000)
            check(one()["reel"]["music"]["track"] == "jazz", f"Jazz is chosen, kept and playing {time.time() - t0:.1f}s after the tap")
            await p.get_by_role("button", name="Another tune").click()
            await p.wait_for_timeout(1500)
            check(one()["reel"]["music"] == {"track": "jazz", "seed": 1}, "another tune of the same kind")
            # their own song
            await p.set_input_files(".rl-mus input[type=file]", str(mine))
            await p.wait_for_function("()=>{const m=(reelCur().reel.music||{});return m.song&&m.bpm}", timeout=30000)
            m = one()["reel"]["music"]
            check(m["song_name"] == "mine" and abs(m["bpm"] - 100) < 1.5, f"their own song, its beat found: {m['bpm']} a minute (it is 100)")
            await p.evaluate("()=>REELS.P.pause()")
            await snap("music", 500, ".rl-mus")
            # made by a service: the price, the card, the yes
            await p.get_by_role("button", name="Have one made").click()
            await p.fill(".rl-make-f input", "slow and warm")
            await snap("make", 300)
            await p.get_by_role("button", name="Ask tuneroom").click()
            await p.wait_for_selector(".ap-float, [id^='ap-']", timeout=30000)
            check(log.read_text().split() == ["estimate", "music"], f"the price was asked and nothing was made: {log.read_text().split()}")
            await p.wait_for_timeout(700)
            card = await p.evaluate("()=>[...document.querySelectorAll('[id^=\"ap-\"]')].map(e=>e.innerText).join('\\n')")
            check("12 credits" in card, "the card carries the price in the service's own words")
            await p.screenshot(path=str(OUT / f"studio-price-{SIZE}.png"))
            check("Your yes is needed" in await p.locator(".rl-mk").inner_text(), "the reel says it is waiting for a yes")
            await p.locator("[id^='ap-'] button", has_text=re.compile("^(Yes|Allow|Do it|Go ahead)")).first.click()
            r = await quiet()
            check("generate_music" in log.read_text() and r["reel"]["music"].get("song", "").startswith("song-") and "Tuneroom" in r["reel"]["music"]["song_name"].title(), f"made after the yes, and under the reel: {r['reel'].get('music')}")
            check(all(set(n.split("_", 2)[-1] for n in t) <= {"estimate_cost", "generate_music", "generate_video"} for t in reels_tools) and reels_tools, "whoever made it had that service's tools and nothing else")
            # a clip of their own, and one made
            await p.wait_for_timeout(1500)
            await p.locator(".rl-pic").nth(0).click()
            await p.set_input_files(".rl-drawer input[accept^='video']", str(clip))
            await p.wait_for_function("()=>document.querySelectorAll('.rl-pic video').length===1", timeout=15000)
            check(one()["reel"]["shots"][0]["clip"].startswith("clip-"), "their own clip is in a line")
            await p.locator(".rl-pic").nth(3).click()
            await p.get_by_role("button", name="Have a moving picture made").click()
            await snap("line", 500, ".rl-drawer")
            await p.locator(".rl-drawer").get_by_role("button", name="Ask tuneroom").click()
            await p.locator(".ap-float button:visible", has_text=re.compile("^(No|Deny|Don)")).first.click(timeout=30000)
            r = await quiet()
            await p.wait_for_timeout(700)
            check("generate_video" not in log.read_text() and "clip" not in r["reel"]["shots"][3], "a no makes nothing")
            check("wasn’t approved" in await p.locator(".rl-mk").inner_text() or "wasn't approved" in await p.locator(".rl-mk").inner_text(), "and the page says so")
            # the openings and the facts
            was = one()["reel"]["shots"][0]["say"]
            await p.locator(".rl-open-b").first.click()
            await p.wait_for_timeout(1800)
            x = one()["reel"]
            check(x["shots"][0]["say"] == "What if the answer is a nap?" and was in x["openings"], "another first line, and the old one kept as a choice")
            await p.locator(".rl-facts summary").click()
            check(await p.locator(".rl-facts a").count() == 2, "each fact says where it came from")
            await snap("lines", 500, ".rl-openings")
            # a style from words
            await p.locator(".rl-lk-new button").click()
            await p.fill(".rl-sty input", "Like a faded harbour postcard, teal, calm, guitar, signed Paper & Co")
            await p.get_by_role("button", name="Make the style").click()
            await p.wait_for_function("()=>REELS.P&&REELS.P.R&&REELS.P.look.startsWith('my')", timeout=40000)
            st = call("GET", "/api/reels/kit")["styles"]
            check(len(st) == 1 and st[0]["name"] == "Harbour Postcard" and st[0]["sign"] == "Paper & Co", f"a style of their own: {st and st[0]['words'][0]}")
            await p.wait_for_function("()=>REELS.wall.length===10&&REELS.wall.every(w=>w.R)", timeout=60000)
            await p.evaluate("()=>{const P=REELS.P;P.pause();P.t=P.R.still(1);P.draw()}")
            await snap("style", 900, 0)
            await snap("style-bar", 400, ".rl-sty")
            # a short film with their song, their clip and their style
            call("PUT", f"/api/reels/{rid}", {"shots": one()["reel"]["shots"][:3], "openings": []})
            t0 = time.time()
            call("POST", f"/api/reels/{rid}/film", {"looks": [st[0]["id"]]})
            r = await quiet(170)
            check(len(r["films"]) == 1 and r["films"][0]["look_name"] == "Harbour Postcard" and not r["films"][0]["old"], f"filmed in their style in {time.time() - t0:.0f}s: {r['films']} {r.get('said')}")
            f = next(iter(sorted((home / "work/stage").glob("*harbour-postcard*.mp4"))), None)
            check(bool(f), f"named for it: {f and f.name}")
            if f:
                subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(f), "-vf", "fps=1,scale=180:-1,tile=9x1", "-frames:v", "1", str(OUT / f"studio-film-{SIZE}.png")])
            check(not p.errs, f"nothing went wrong in the page {p.errs[:3] or ''}")
            await b.close()
        t = subprocess.run([PY, "-m", "agentos", "stage", "reel", "styles"], cwd=TREE, env=env, capture_output=True, text=True)
        check("Harbour Postcard" in t.stdout, "terminal: bento stage reel styles")
        (OUT / "terminal-styles.txt").write_text(t.stdout + t.stderr)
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
