"""A seat at a new Bento, for somebody (a person or an agent) who only has eyes and hands.

    python seat.py open DIR --port N [--brain claude|none|fake] [--phone] [--size 1440x900] [--home DIR]   (stays running)
    python seat.py DIR look [NAME]            a picture of the screen, and the words on it
    python seat.py DIR tap "Words"            press what reads that (or X,Y; or "Words#2" for the second one)
    python seat.py DIR type "words"           into the box that has the caret; `type "Box" "words"` presses the box first
    python seat.py DIR key Enter              any key or combination
    python seat.py DIR scroll 400 [X,Y]       the wheel, down or up (negative)
    python seat.py DIR wait 20                seconds, with a picture at the end
    python seat.py DIR go /path               type an address
    python seat.py DIR second                 a second person's browser, signed out; the verbs then act in it (first: back)
    python seat.py DIR restart | close

An empty home, an empty computer account and a real server, driven only by what is on the screen: no selectors, so a
button nobody can find is a button this can't press either. Every picture is kept in DIR, and trouble.txt has what
the page or the server complained about. `--brain claude` is the real Claude Code, run outside Bento's jail as in
packaging/dev/chat-does (a cloud session's sign-in is a file the jail hides); `none` is a computer with no AI at all;
`fake` is one where an API key can be checked against packaging/dev/brain-setup/fake_ai.py. Run it from a frozen copy."""
import asyncio
import json
import os
import pathlib
import re
import subprocess
import sys
import time
import urllib.error
import urllib.request

ROOT = pathlib.Path(os.getcwd())

# what a person can read and press, in the order it stands on the screen
READ = r"""()=>{const out=[],seen=new Set();const vis=e=>{if(!e.checkVisibility||!e.checkVisibility({checkOpacity:true,checkVisibilityCSS:true}))return 0;
const r=e.getBoundingClientRect();if(r.width<2||r.height<2||r.bottom<1||r.right<1||r.top>innerHeight-1||r.left>innerWidth-1)return 0;
const x=Math.min(innerWidth-2,Math.max(1,r.left+r.width/2)),y=Math.min(innerHeight-2,Math.max(1,r.top+Math.min(r.height/2,40)));const t=document.elementFromPoint(x,y);const w=e.closest('.win');return t&&(e.contains(t)||(t.contains(e)&&(!w||w.contains(t))))?r:0};
for(const e of document.querySelectorAll('button,a,input,textarea,select,[role=button],[role=tab],[onclick],summary,label,h1,h2,h3,h4,p,li,td,span,div,b,strong,em,small')){
const act=e.matches('button,a,input,textarea,select,[role=button],[role=tab],[onclick],summary');
let t=act?(e.matches('input,textarea')?`[box] ${e.getAttribute('aria-label')||e.placeholder||e.name||''}${e.value&&e.type!=='password'?' = '+e.value.slice(0,60):''}`:e.matches('select')?`[choice] ${e.selectedOptions[0]?e.selectedOptions[0].text:''}`:(e.innerText||e.getAttribute('aria-label')||e.title||'').trim()):[...e.childNodes].filter(n=>n.nodeType===3).map(n=>n.data).join(' ').trim();
if(!t)continue;if(!act&&e.closest('button,a,[role=button],[role=tab]'))continue;const r=vis(e);if(!r)continue;t=t.replace(/\s+/g,' ').slice(0,260);
const k=t+Math.round(r.top/6);if(seen.has(k))continue;seen.add(k);out.push([Math.round(r.top),Math.round(r.left),(act?'▸ ':'  ')+t+(act?`  (${Math.round(r.left+r.width/2)},${Math.round(r.top+r.height/2)})`:'')])}
return out.sort((a,b)=>Math.abs(a[0]-b[0])>8?a[0]-b[0]:a[1]-b[1]).map(x=>x[2])}"""


class Seat:
    def __init__(self, d, port, brain, phone, size, home):
        self.d, self.port, self.brain, self.phone, self.size = d, port, brain, phone, size
        self.home, self.n, self.t0, self.people, self.who = home or d / "home", 0, time.time(), {}, "first"
        self.base = f"http://127.0.0.1:{port}"

    def trouble(self, what):
        with open(self.d / "trouble.txt", "a") as f:
            f.write(f"{round(time.time() - self.t0):>5} s  {what[:400]}\n")

    def up(self):
        user = self.d / "computer"                       # this person's own computer account: nothing in it is mine
        for x in (self.home, user / "Downloads", user / "Documents"):
            x.mkdir(parents=True, exist_ok=True)
        cfg = self.home / "config.json"
        if not cfg.exists():
            cfg.write_text(json.dumps({"port": self.port, "workspace": str(user / "Bento"), "agent_name": "Bento", "permissions_migrated": True,
                                       "browser": {"auto": False}}))
        env = {**os.environ, "AGENTOS_HOME": str(self.home), "AGENTOS_VAULT_KEYRING": "0", "PYTHONPATH": str(ROOT)}
        for k in [k for k in env if k.startswith(("ANTHROPIC", "OPENAI", "GEMINI")) or k == "AGENTOS_NO_ACCOUNT_STEP"]:
            if self.brain != "claude":
                env.pop(k)
        if self.brain != "claude":
            env = {k: v for k, v in env.items() if not k.startswith("CLAUDE")}
            env.update(HOME=str(user), PATH="/usr/local/bin:/usr/bin:/bin")
        if self.brain == "fake":
            env["AGENTOS_KEYCHECK_BASE"] = f"http://127.0.0.1:{self.port + 1}"
            subprocess.Popen([sys.executable, str(ROOT / "packaging/dev/brain-setup/fake_ai.py"), str(self.port + 1)], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        boot = ("import sys\nfrom agentos import executors\n" + ("executors.JAIL_ENFORCED = False\n" if self.brain == "claude" else "")
                + f"sys.argv = ['bento', 'serve', '--port', '{self.port}', '--no-browser', '--if-running', 'fail']\nfrom agentos.__main__ import main\nmain()\n")
        self.srv = subprocess.Popen([sys.executable, "-c", boot], env=env, cwd=ROOT, stdout=open(self.d / "server.log", "a"), stderr=subprocess.STDOUT)
        for _ in range(160):
            try:
                urllib.request.urlopen(self.base + "/api/platform", timeout=2)
                return
            except urllib.error.HTTPError:                                # once somebody has an account it answers "sign in"
                return
            except Exception:                                             # noqa: BLE001
                time.sleep(.5)
        raise SystemExit("the server did not start")

    async def sit(self, name):
        w, h = self.size
        o = dict(self.pw.devices["iPhone 13"]) if self.phone else {"viewport": {"width": w, "height": h}}
        o.pop("default_browser_type", None)
        if self.phone:
            o.update(viewport={"width": 390, "height": 844}, device_scale_factor=2)
        c = await self.br.new_context(**o, reduced_motion="reduce", accept_downloads=True)
        p = await c.new_page()
        p.on("pageerror", lambda e: self.trouble("page: " + str(e)))
        p.on("console", lambda m: m.type == "error" and self.trouble("console: " + m.text))
        p.on("response", lambda r: r.status >= 500 and self.trouble(f"{r.status} {r.url}"))
        c.on("page", lambda q: self.trouble("opened a tab: " + q.url) if q is not p else None)
        p.on("download", lambda x: self.trouble("downloaded: " + x.suggested_filename))
        self.people[name], self.who = p, name
        await p.goto(self.base + "/")
        await p.wait_for_timeout(2500)

    async def find(self, words):
        """Where on the screen it reads that: exactly, then beginning so, then holding it. Only what can be seen."""
        p = self.people[self.who]
        m = re.fullmatch(r"(\d+)\s*,\s*(\d+)", words.strip())
        if m:
            return int(m[1]), int(m[2])
        nth = 1
        if re.search(r"#\d+$", words):
            words, n = words.rsplit("#", 1)
            nth = int(n)
        for f in p.frames:
            rows = await f.evaluate(r"""w=>{const lo=s=>(s||'').replace(/\s+/g,' ').trim().toLowerCase(),W=lo(w),hits=[];
for(const e of document.querySelectorAll('button,a,input,textarea,select,[role=button],[role=tab],[onclick],summary,label,li,span,div,h1,h2,h3,p,td,b,strong,em,small')){
if(!e.checkVisibility||!e.checkVisibility({checkOpacity:true,checkVisibilityCSS:true}))continue;const r=e.getBoundingClientRect();if(r.width<2||r.height<2)continue;
const x=r.left+r.width/2,y=r.top+r.height/2;if(x<0||y<0||x>innerWidth||y>innerHeight)continue;const t=document.elementFromPoint(x,y);if(!t||!(e.contains(t)||t.contains(e)))continue;
const n=[e.innerText,e.getAttribute('aria-label'),e.placeholder,e.title].map(lo).filter(Boolean);let s=n.includes(W)?0:n.some(v=>v.startsWith(W))?1:n.some(v=>v.includes(W)&&v.length<W.length+90)?2:9;if(s>8)continue;
if(!e.matches('button,a,input,textarea,select,[role=button],[role=tab],[onclick],summary,label'))s+=.5;hits.push([s,r.width*r.height,x,y])}
hits.sort((a,b)=>a[0]-b[0]||a[1]-b[1]);const out=[];for(const h of hits)if(!out.some(o=>Math.abs(o[2]-h[2])<14&&Math.abs(o[3]-h[3])<14))out.push(h);return out}""", words)
            if len(rows) >= nth:
                x, y = rows[nth - 1][2:]
                if f != p.main_frame:
                    b = await (await f.frame_element()).bounding_box()
                    x, y = x + b["x"], y + b["y"]
                return x, y
        return None

    async def look(self, name=""):
        p = self.people[self.who]
        self.n += 1
        path = self.d / f"{self.n:03d}{'-' + re.sub(r'[^a-z0-9]+', '-', name.lower())[:40] if name else ''}.png"
        await p.screenshot(path=str(path), scale="css")
        words = []
        for f in p.frames:
            try:
                if f == p.main_frame or await (await f.frame_element()).is_visible():
                    got = await f.evaluate(READ)
                    words += (["--- inside an app ---"] if f != p.main_frame and got else []) + got
            except Exception:                                             # noqa: BLE001
                pass
        return f"picture: {path}\n{round(time.time() - self.t0)} s since the seat opened\n" + "\n".join(words)[:7000]

    async def do(self, verb, *a):
        p = self.people[self.who]
        tap = p.touchscreen.tap if self.phone else p.mouse.click
        if verb == "look":
            return await self.look(*a[:1])
        if verb == "tap":
            at = await self.find(a[0])
            if not at:
                return f'nothing on the screen reads "{a[0]}"\n' + await self.look()
            await tap(*at)
            await p.wait_for_timeout(900)
            return await self.look("tap " + a[0])
        if verb == "type":
            if len(a) > 1:
                at = await self.find(a[0])
                if not at:
                    return f'no box reads "{a[0]}"\n' + await self.look()
                await tap(*at)
            await p.keyboard.type(a[-1], delay=12)
            await p.wait_for_timeout(500)
            return await self.look("type")
        if verb == "key":
            await p.keyboard.press(a[0])
            await p.wait_for_timeout(700)
            return await self.look("key " + a[0])
        if verb == "scroll":
            at = await self.find(a[1]) if len(a) > 1 else (p.viewport_size["width"] // 2, p.viewport_size["height"] // 2)
            await p.mouse.move(*at)
            await p.mouse.wheel(0, int(a[0]))
            await p.wait_for_timeout(500)
            return await self.look("scroll")
        if verb == "wait":
            await p.wait_for_timeout(min(float(a[0]), 90) * 1000)
            return await self.look("wait")
        if verb == "go":
            await p.goto(self.base + a[0])
            await p.wait_for_timeout(2500)
            return await self.look("go")
        if verb == "second":
            await (self.sit("second") if "second" not in self.people else asyncio.sleep(0))
            self.who = "second"
            return await self.look("second person")
        if verb == "first":
            self.who = "first"
            return await self.look("first person")
        if verb == "restart":
            self.srv.terminate()
            self.srv.wait(40)
            await asyncio.to_thread(self.up)
            await p.wait_for_timeout(6000)
            return await self.look("restarted")
        return "look, tap, type, key, scroll, wait, go, second, first, restart or close"

    async def serve(self):
        from playwright.async_api import async_playwright
        await asyncio.to_thread(self.up)
        async with async_playwright() as self.pw:
            self.br, done, one = await self.pw.chromium.launch(), asyncio.Event(), asyncio.Lock()
            await self.sit("first")

            async def hear(r, w):
                a = json.loads(await r.readline())
                try:
                    if a[0] == "close":
                        done.set()
                        out = "closed"
                    else:
                        async with one:
                            out = await self.do(*a)
                except Exception as e:                                    # noqa: BLE001
                    out = f"that did not work: {type(e).__name__}: {str(e)[:300]}"
                w.write(out.encode())
                await w.drain()
                w.close()
            s = await asyncio.start_unix_server(hear, str(self.d / "seat"))
            print("ready", flush=True)
            await done.wait()
            s.close()
            await self.br.close()
        self.srv.terminate()


async def ask(d, a):
    r, w = await asyncio.open_unix_connection(str(d / "seat"))
    w.write((json.dumps(a) + "\n").encode())
    await w.drain()
    print((await r.read()).decode())


if __name__ == "__main__":
    v = sys.argv[1:]
    if v[0] == "open":
        opt = {v[i][2:]: v[i + 1] if i + 1 < len(v) else "" for i in range(2, len(v)) if v[i].startswith("--")}
        D = pathlib.Path(v[1]).resolve()
        D.mkdir(parents=True, exist_ok=True)
        (D / "seat").unlink(missing_ok=True)
        asyncio.run(Seat(D, int(opt["port"]), opt.get("brain", "claude"), "--phone" in v, tuple(map(int, opt.get("size", "1440x900").split("x"))),
                         pathlib.Path(opt["home"]).resolve() if opt.get("home") else None).serve())
    else:
        asyncio.run(ask(pathlib.Path(v[0]).resolve(), v[1:]))
