"""A real Bento on a throwaway home, and a page whose clock only moves when a frame is taken.

The daily videos film the 3D Town, which a machine without a graphics card draws at about a frame a
second. So nothing is recorded live: the page's own clock is held, moved one film frame on, drawn
once at full quality and photographed. Nothing is mocked. The people, the approval and the steps are
what the server did; the model behind the agents is the scripted one below, so a take needs no key
and says the same thing every time.

    from stage import Stage
    with Stage(out) as s: s.step(); s.shot(path)

Needs Playwright for Python and ffmpeg. BENTO_PY is the Python that has Bento's packages."""
import json
import os
import shutil
import subprocess
import sys
import time
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[4]
PORT = int(os.environ.get("FILM_PORT", "8751"))              # shots film side by side, each on its own
BRAIN = PORT + 700
W, H, SCALE, FPS = 432, 768, 2.5, 30

PEOPLE = [("Product", "violet", [("iris", "Lead designer"), ("otto", "Illustrator")]),
          ("Marketing", "amber", [("bo", "Head of marketing"), ("nora", "Copywriter")]),
          ("Research", "sky", [("dana", "Researcher"), ("finn", "Analyst")]),
          ("Engineering", "rose", [("kai", "Lead engineer"), ("mila", "Engineer")])]
if os.environ.get("FILM_PEOPLE"):                             # a film with a town of its own size
    PEOPLE = json.loads(os.environ["FILM_PEOPLE"])
ASK = "Launch is Friday. Get us ready."
TASKS = {"iris": "Check the launch page and list anything that looks off.",
         "otto": "Draw the picture for the launch post.",
         "bo": "Pick who hears about it first.",
         "nora": "Write the launch post in three short lines.",
         "dana": "Pull together what people asked for most this month.",
         "finn": "Set up the numbers we watch on Friday.",
         "mila": "Run the tests on the launch branch.",
         "kai": "Push the launch branch live."}
PUSH = "git push origin launch:main"

# The page's clock: held at a number this file moves. Everything the Town draws reads it.
CLOCK = """(()=>{let seed=20261225;Math.random=()=>{seed=seed*16807%2147483647;return seed/2147483647};       // every shot has the same walks
let now=null;const real=performance.now.bind(performance);
performance.now=()=>now===null?real():now;
window.filmHold=()=>{now=real();window.filmFrame=window.officeFrame;window.officeFrame=()=>{};OFFICE.raf=-1;clearTimeout(OFFICE.wait);return now};
window.filmStep=(ms)=>{now+=ms;OFFICE.last=now;officeStep(Math.min(.1,ms/1000));of3DrawNow();return now};
})()"""


def serve(port):
    """Runs under BENTO_PY: seed a small company, then the ordinary `bento serve`."""
    from agentos import company, config, fabric
    from agentos.memory import Store
    cfg, st = config.load_config(), Store(config.DB_PATH)
    fabric.seed_builtins(cfg, st)
    plan = company.normalize({"name": "Harbour Studio", "about": "A small product studio", "departments": [
        {"name": d, "color": c, "people": [{"name": n, "title": t, "soul": f"You are {n}, {t}.", "tools": []} for n, t in who]}
        for d, c, who in PEOPLE]})[0]
    company.apply(cfg, st, plan)
    for x in st.list_subagents():                                   # filming is slow: nobody runs out of time
        st.save_subagent({**x, "max_seconds": 3600, **({"tools": [*x["tools"], "run_command"]} if x["name"] == "kai" else {})})
    # the hand-overs were agreed once already; what an agent wants to run is still asked
    st.add_grant("user", "", "agent.invoke", "agent:*", source="user", note="hand-overs agreed")
    config.save_config(cfg)
    sys.argv = ["bento", "serve", "--port", str(port), "--no-browser", "--if-running", "fail"]
    from agentos.__main__ import main
    main()


def brain(port):
    """The scripted model: the lead hands four jobs out at once, kai asks to push, the rest answer."""
    import asyncio

    import uvicorn
    from fastapi import FastAPI, Request
    from fastapi.responses import StreamingResponse
    app = FastAPI()

    def reply(body):
        tools = {(t.get("function") or t).get("name") for t in body.get("tools") or []}
        msgs = body.get("messages", [])
        last = max((i for i, m in enumerate(msgs) if m.get("role") == "user"), default=0)
        called = any(m.get("tool_calls") for m in msgs[last:])
        said = str(msgs[last].get("content"))
        if not tools:
            return "ok", []
        if os.environ.get("FILM_APP") and "game" in said:            # the app was written beforehand; the save is real
            if called:
                return "Done. Drag to move. The boss is the hard part.", []
            app = json.loads(Path(os.environ["FILM_APP"]).read_text())
            return "On it.", [("create_app", app)]
        if "delegate" in tools and "Launch is Friday" in said:
            if called:
                return "Everything is ready for Friday.", []
            return "I'll split this across the team.", [("delegate", {"subagent": n, "task": t}) for n, t in TASKS.items()]
        if "run_command" in tools and TASKS["kai"] in said and not called:
            return "The branch is tested. Pushing it live needs your yes.", [("run_command", {"command": PUSH})]
        return "Done.", []

    @app.get("/v1/models")
    async def models():
        return {"data": [{"id": "fake-1", "object": "model"}]}

    @app.post("/v1/chat/completions")
    async def chat(req: Request):
        body = await req.json()
        text, calls = reply(body)
        if not calls and body.get("tools") and text == "Done.":
            await asyncio.sleep(float(os.environ.get("FILM_WORK_S", "3400")))       # still at it while the film runs

        def chunk(delta, fin=None):
            return "data: " + json.dumps({"id": "x", "object": "chat.completion.chunk", "created": 1, "model": "fake-1",
                                          "choices": [{"index": 0, "delta": delta, "finish_reason": fin}]}) + "\n\n"

        async def gen():
            yield chunk({"role": "assistant", "content": text})
            if calls:
                yield chunk({"tool_calls": [{"index": i, "id": f"call_{time.time_ns()}_{i}", "type": "function",
                                             "function": {"name": n, "arguments": json.dumps(x)}} for i, (n, x) in enumerate(calls)]})
            yield chunk({}, "tool_calls" if calls else "stop")
            yield "data: [DONE]\n\n"
        if body.get("stream"):
            return StreamingResponse(gen(), media_type="text/event-stream")
        return {"id": "x", "object": "chat.completion", "created": 1, "model": "fake-1",
                "choices": [{"index": 0, "message": {"role": "assistant", "content": text}, "finish_reason": "stop"}]}
    uvicorn.run(app, host="127.0.0.1", port=port, log_level="warning")


class Stage:
    config, env = {}, {}                                        # what a film adds to the throwaway Bento

    def __init__(self, out, css="", hour=10, **ls):
        self.out, self.css, self.n = Path(out), css, 0
        self.ls = {"immersive": "1", "immersive.scene": "island", "immersive.town": "1", "theme.chosen": "1",
                   "town.sound": "0", "island.hour": str(hour), "world.quality": "high", "phone.shell": "0", **ls}

    def __enter__(self):
        from playwright.sync_api import sync_playwright
        home = self.out / "home"
        shutil.rmtree(home, ignore_errors=True)
        home.mkdir(parents=True)
        (home / "config.json").write_text(json.dumps({
            "agent_name": "Bento", "port": PORT, "setup_complete": True, "default_model": "custom/fake-1",
            "providers": {"custom": {"enabled": True, "base_url": f"http://127.0.0.1:{BRAIN}/v1", "api_key": "x", "models": ["fake-1"]}},
            "pricing": {"custom/fake-1": {"in": 0, "out": 0}},
            "first_token_timeout": 3600, "fabric": {"approval_timeout": 3500}, "browser": {"auto": False}, "selfcheck": {"on": False}, "suggest": {"on": False}, "office": {"departments": []}, **self.config}))
        env = {**os.environ, "AGENTOS_HOME": str(home), "HOME": str(home), "AGENTOS_VAULT_KEYRING": "0",
               "AGENTOS_NO_ACCOUNT_STEP": "1", "PYTHONPATH": str(ROOT), **self.env}
        py = os.environ.get("BENTO_PY", sys.executable)
        self.procs = [subprocess.Popen([py, __file__, w, str(p)], cwd=ROOT, env=env, stderr=subprocess.STDOUT,
                                       stdout=open(self.out / f"{w}.log", "w")) for w, p in (("brain", BRAIN), ("serve", PORT))]
        try:
            for _ in range(180):
                try:
                    json.load(urllib.request.urlopen(f"http://127.0.0.1:{PORT}/api/office", timeout=20))
                    break
                except Exception:
                    time.sleep(.5)
            self.open(sync_playwright)
        except BaseException:
            self.__exit__()
            raise
        return self

    def open(self, sync_playwright):
        self.pw = sync_playwright().start()
        self.b = self.pw.chromium.launch(executable_path=os.environ.get("AGENTOS_CHROMIUM") or None,
                                         args=["--use-gl=angle", "--use-angle=swiftshader", "--enable-unsafe-swiftshader",
                                               "--ignore-gpu-blocklist"])
        c = self.b.new_context(viewport={"width": W, "height": H}, device_scale_factor=SCALE)
        c.add_init_script("(()=>{const o=%s;for(const k in o)localStorage.setItem(k,o[k])})()" % json.dumps(self.ls))
        c.add_init_script(CLOCK)
        self.p = p = c.new_page()
        self.cdp = c.new_cdp_session(p)
        p.set_default_timeout(120000)
        p.on("pageerror", lambda e: print("page error:", e, flush=True))
        p.goto(f"http://127.0.0.1:{PORT}/")
        p.wait_for_function("()=>window.OF3&&OF3.scene&&ISL.water")
        p.wait_for_timeout(1500)
        p.evaluate("()=>filmHold()")
        # drawn at the film's own size: the page caps it lower for a live screen
        p.evaluate("(k)=>{OF3.r.setPixelRatio(k);OF3.r.setSize(OF3.cw,OF3.ch,false);const f=OF3.r.setPixelRatio.bind(OF3.r);OF3.r.setPixelRatio=()=>f(k)}", SCALE)
        p.add_style_tag(content=self.css or "/**/")

    def step(self, ms=1000 / FPS, draw=True):
        self.p.evaluate("([ms,draw])=>{const r=OF3.r.render;if(!draw)OF3.r.render=()=>{};filmStep(ms);OF3.r.render=r}", [ms, draw])

    def skip(self, secs, ms=50):
        """Let time pass without drawing it."""
        self.p.evaluate("([n,ms])=>{const r=OF3.r.render;OF3.r.render=()=>{};for(let i=0;i<n;i++)filmStep(ms);OF3.r.render=r}",
                        [int(secs * 1000 / ms), ms])

    def shot(self, path):
        import base64
        r = self.cdp.send("Page.captureScreenshot", {"format": "jpeg", "quality": 92,
                                                         "clip": {"x": 0, "y": 0, "width": W, "height": H, "scale": SCALE}})
        Path(path).write_bytes(base64.b64decode(r["data"]))

    def __exit__(self, *_):
        for f in ("b.close", "pw.stop"):
            try:
                o, m = f.split(".")
                getattr(getattr(self, o), m)()
            except Exception:
                pass
        for q in self.procs:
            q.terminate()
        for q in self.procs:
            try:
                q.wait(20)
            except subprocess.TimeoutExpired:
                q.kill()


if __name__ == "__main__":
    {"serve": serve, "brain": brain}[sys.argv[1]](int(sys.argv[2]))
