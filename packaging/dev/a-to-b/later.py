"""The morning of the first run: what does Bento do about the goal nobody mentioned since?

    python packaging/dev/a-to-b/later.py --home HOME --out DIR [--day 2026-12-24] [--ask]

HOME is what walk.py left behind. The server is started with its clock moved forward to 08:05 on
the day (24 December unless --day says; give it the plan's first step) and left alone for 40 seconds, with the loops that
notice things running. Then every screen is photographed with the browser's clock moved the same
way, and the records are read for anything that happened on its own. --ask starts it on today's
clock and asks the plainest question in a new chat instead."""
import asyncio
import json
import os
import pathlib
import re
import shutil
import subprocess
import sys
import time

ROOT = pathlib.Path(os.getcwd())
sys.path.insert(0, str(ROOT / "packaging" / "dev" / "chat-does"))
ASK = "--ask" in sys.argv
os.environ.setdefault("DOES_PORT", "8693" if ASK else "8692")
import run as does  # noqa: E402

SRC = pathlib.Path(sys.argv[sys.argv.index("--home") + 1])
OUT = does.OUT
DAY = sys.argv[sys.argv.index("--day") + 1] if "--day" in sys.argv else "2026-12-24"
WHEN = time.mktime((*map(int, DAY.split("-")), 8, 5, 0, 0, 0, 0))
OFF = 0 if ASK else WHEN - time.time()
SHIFT = f'''
import time as _t, datetime as _d
_off = {OFF!r}
_time = _t.time
_t.time = lambda: _time() + _off
class _DT(_d.datetime):
    @classmethod
    def now(cls, tz=None): return cls.fromtimestamp(_t.time(), tz)
    @classmethod
    def utcnow(cls): return cls.fromtimestamp(_t.time(), _d.timezone.utc).replace(tzinfo=None)
    @classmethod
    def today(cls): return cls.fromtimestamp(_t.time())
class _D(_d.date):
    @classmethod
    def today(cls): return cls.fromtimestamp(_t.time())
_d.datetime, _d.date = _DT, _D
'''


def up():
    shutil.rmtree(does.HOME, ignore_errors=True)
    shutil.copytree(SRC, does.HOME)
    p = does.HOME / "config.json"
    cfg = json.loads(p.read_text())
    cfg.update(port=does.PORT, workspace=str(does.WORK), selfcheck={"on": True}, suggest={"on": True})
    cfg.setdefault("executors", {}).setdefault("claude_code", {})["workspace"] = str(does.WORK)
    p.write_text(json.dumps(cfg))
    env = dict(os.environ)
    env.update(AGENTOS_HOME=str(does.HOME), AGENTOS_VAULT_KEYRING="0", AGENTOS_NO_ACCOUNT_STEP="1", TZ="UTC")
    boot = ((SHIFT if OFF else "") + "import sys\nfrom agentos import executors\nexecutors.JAIL_ENFORCED = False\n"
            f"sys.argv = ['bento', 'serve', '--port', '{does.PORT}', '--no-browser', '--if-running', 'fail']\n"
            "from agentos.__main__ import main\nmain()\n")
    srv = subprocess.Popen([does.PY, "-c", boot], env=env, cwd=ROOT, stdout=open(OUT / "server.log", "w"), stderr=subprocess.STDOUT)
    for _ in range(160):
        try:
            does.api("/api/platform")
            return srv
        except Exception:                                             # noqa: BLE001
            time.sleep(0.4)
    srv.terminate()
    raise SystemExit("no server: " + (OUT / "server.log").read_text()[-600:])


async def look(pw, size):
    b = await pw.chromium.launch()
    kw = ({"viewport": {"width": 390, "height": 844}, "is_mobile": True, "has_touch": True, "device_scale_factor": 3}
          if size == "phone" else {"viewport": {"width": 1440, "height": 900}, "device_scale_factor": 2})
    ctx = await b.new_context(reduced_motion="reduce", timezone_id="UTC", **kw)
    if OFF:
        await ctx.add_init_script(f"(()=>{{const o={OFF * 1000:.0f},D=Date;const N=class extends D{{constructor(...a){{a.length?super(...a):super(D.now()+o)}}static now(){{return D.now()+o}}}};window.Date=N}})()")
    p = await ctx.new_page()
    await p.goto(does.BASE + "/")
    await p.wait_for_function("()=>typeof openApp==='function'", timeout=30000)
    await p.wait_for_timeout(2500)
    await p.evaluate("()=>{try{obClose()}catch(e){};const w=document.getElementById('ob-wiz');if(w)w.remove()}")
    out = []
    for name, js in (("home", ""), ("brief", "()=>{BRIEF.tab='today';openApp('brief')}"),
                     ("goal", "()=>{const g=(GOALS.d&&GOALS.d.goals||[])[0];if(g)goalOpen(g.id)}")):
        await p.evaluate("()=>document.querySelectorAll('#toasts .toast').forEach(t=>t.remove())")
        if js:
            await p.evaluate(js)
        await p.wait_for_timeout(1500)
        await p.screenshot(path=str(OUT / f"later-{name}-{size}.png"))
        text = await p.evaluate("()=>document.body.innerText")
        out.append((name, bool(re.search("marathon|4 km|first run|customers", text, re.I))))
    print(f"  {size}: goal, or today's run, on screen: {out}", flush=True)
    await b.close()


async def main():
    from playwright.async_api import async_playwright
    srv = up()
    try:
        if ASK:
            import websockets
            async with websockets.connect(f"ws://127.0.0.1:{does.PORT}/ws", max_size=None) as ws:
                c = does.api("/api/conversations", {"title": "Where am I"})["id"]
                r = await does.turn(ws, c, "How am I doing on my goal, and what's next?", limit=200)
                (OUT / "ask.json").write_text(json.dumps(r, indent=1))
                print("  asked:", r["seconds"], "s", r["tools"], "\n" + r["said"], flush=True)
            return
        # left alone: what happens with nobody asking. Work Bento owes that day is waited for.
        t0, seen = time.time(), None
        while time.time() - t0 < 480:
            time.sleep(5)
            gs = [does.api("/api/goals/" + g["id"]) for g in does.api("/api/goals")["goals"]]
            busy = [g["busy"] for g in gs if g["busy"]]
            if busy and busy != seen:
                seen = busy
                print(f"   {time.time() - t0:.0f} s: on its own, Bento is working on: {busy}", flush=True)
            if time.time() - t0 > 75 and not busy:
                break
        for g in gs:
            print("  goal:", g["title"], "|", g["standing"]["words"], "| still asking:", [q["title"] for q in g["questions"]], flush=True)
            for x in g["log"][:8]:
                print("     log:", x["who"], "-", x["text"][:200], flush=True)
            for s in g["steps"]:
                if s["kind"] == "work" and s["state"] != "todo":
                    print("     work:", s["title"], s["state"], "|", s["result"][:700].replace("\n", " "), flush=True)
            for s in [s for s in g["steps"] if s["state"] in ("todo", "doing")][:6]:
                print("     next:", s["due"], s["title"], flush=True)
            msgs = does.api("/api/conversations/" + g["conversation_id"]) if g["conversation_id"] else []
            msgs = msgs.get("messages", msgs) if isinstance(msgs, dict) else msgs
            print("     said in its chat:", (msgs[-1]["content"][:900] if msgs else ""), flush=True)
        for path in ("/api/suggestions", "/api/brief"):
            try:
                print("  ", path, json.dumps(does.api(path))[:420], flush=True)
            except Exception as e:                                    # noqa: BLE001
                print("  ", path, e)
        async with async_playwright() as pw:
            await asyncio.gather(look(pw, "desk"), look(pw, "phone"))
    finally:
        srv.terminate()
        try:
            srv.wait(15)
        except Exception:                                             # noqa: BLE001
            srv.kill()


asyncio.run(main())
