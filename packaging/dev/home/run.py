"""Home and the work window with something in them, photographed on a real server.

    python packaging/dev/home/run.py --out DIR            (from a frozen copy of the tree)

A throwaway home gets a goal, a project and an app through the real routes; the pieces of work are
the same events a real turn sends (works.observe hears them through the server's own broadcast), and
the plan for what's next is written the way nextup.think writes it. Then every state is a picture at
1440x900 and on a 390px phone, and the buttons are pressed and read back.

Needs Playwright's Python in the interpreter that runs it, and the repo's own packages."""
import argparse
import asyncio
import json
import os
import subprocess
import sys
import threading
import time
import urllib.request
from pathlib import Path

ap = argparse.ArgumentParser()
ap.add_argument("--out", required=True)
ap.add_argument("--port", type=int, default=8731)
ap.add_argument("--town", action="store_true", help="also each state over the Town (slow without a GPU)")
ap.add_argument("--serve", action="store_true", help=argparse.SUPPRESS)
a = ap.parse_args()
OUT = Path(a.out).resolve()
B = f"http://127.0.0.1:{a.port}"
BAD = []


def serve():
    """The server, in a process of its own (it refuses a browser it started itself, and should). Lines
    on stdin are what a turn would do: {"events": [...]}, {"plan": [cid, plan]}, {"back": [cid, seconds]},
    {"think": [cid, plan]}, {"ask": [tool, args]}; each is answered with one line."""
    import uvicorn
    from agentos import nextup, server, works
    srv = uvicorn.Server(uvicorn.Config(server.app, host="127.0.0.1", port=a.port, log_level="warning"))
    threading.Thread(target=srv.run, daemon=True).start()
    send = lambda ev: server.state["broadcast_user"](ev, "")                 # noqa: E731

    def on_loop(co, wait=True):
        f = asyncio.run_coroutine_threadsafe(co, server.state["loop"])
        return f.result(20) if wait else None
    for line in sys.stdin:
        d, out = json.loads(line), True
        for ev in d.get("events") or []:
            on_loop(send(ev))
        if d.get("plan"):
            on_loop(send(works.set_plan("", *d["plan"])["event"]))
        if d.get("back"):
            works._LIVE[("", d["back"][0])].started -= d["back"][1]
        if d.get("ask"):
            on_loop(server.request_approval(*d["ask"], "asks first", evsend=send), wait=False)
        if d.get("answer"):
            for e in list(server.state["pending_approvals"].values()):
                server.state["loop"].call_soon_threadsafe(e["fut"].set_result, False)
        if d.get("think"):
            cid, plan = d["think"]
            home = Path(server.state["store"].path).parent
            k = nextup.work_key(next(r for r in works.finished("") if r["id"] == cid))
            kept = nextup.load(home)
            kept["plans"][k] = {**plan, "at": time.time()}
            nextup._save(home, kept)
            on_loop(send({"type": "next", "key": k}))
        if d.get("make"):
            st = server.state["store"]
            app = st.save_app("Money", "", "What I spend", APP)
            chat = st.create_conversation("Build me the bakery's website")
            st.add_message(chat, "user", "Build me a website for my bakery with a menu and an order form.")
            out = {"app": app["id"] if isinstance(app, dict) else app, "chat": chat}
        print(json.dumps(out), flush=True)
    srv.should_exit = True
    time.sleep(1)
    os._exit(0)


def api(p):
    return json.load(urllib.request.urlopen(B + p, timeout=60))


def tell(**what):
    SRV.stdin.write(json.dumps(what) + "\n")
    SRV.stdin.flush()
    return json.loads(SRV.stdout.readline())


def check(ok, what):
    print(("ok   " if ok else "BAD  ") + what)
    if not ok:
        BAD.append(what)


APP = """<!doctype html><html><head><title>Money</title><style>body{font:16px system-ui;margin:0;padding:28px;background:#f7f5ff;color:#1c1733}
.b{background:#fff;border-radius:18px;padding:22px;margin-bottom:14px;box-shadow:0 6px 24px #0001}h1{margin:0 0 4px;font-size:30px}</style></head><body>
<div class=b>Left this month<h1>412</h1>of 1,500</div><div class=b>Groceries 214 · Rent 720 · Getting about 63 · Coffee 41</div></body></html>"""
PLAN = {"title": "The bakery's website", "parts": [
    {"name": "Home page", "does": "The shop, today's bread and where to find it", "state": "done", "file": "site/index.html"},
    {"name": "Menu", "does": "Everything baked, with prices", "state": "done", "file": "site/menu.html"},
    {"name": "Order form", "does": "Pick a loaf and a time to collect it", "state": "doing", "who": "web-builder"},
    {"name": "Our story", "does": "Who bakes it, and since when", "state": "todo"},
    {"name": "Phone layout", "does": "Everything readable in one hand", "state": "todo"}]}


async def main():
    from playwright.async_api import async_playwright
    for _ in range(120):
        try:
            api("/api/platform")
            break
        except Exception:
            await asyncio.sleep(.5)
    made = tell(make=True)
    app, chat = made["app"], made["chat"]
    async with async_playwright() as pw:
        b = await pw.chromium.launch(args=["--use-gl=angle", "--use-angle=swiftshader", "--enable-unsafe-swiftshader"])

        async def page(kind, scene):
            kw = dict(viewport={"width": 1440, "height": 900}, device_scale_factor=2) if kind == "desk" else dict(
                viewport={"width": 390, "height": 844}, device_scale_factor=3, is_mobile=True, has_touch=True)
            c = await b.new_context(**kw)
            p = await c.new_page()
            p.on("pageerror", lambda e: check(False, f"page error: {e}"))
            await p.add_init_script(f"try{{localStorage.setItem('immersive.scene','{scene}')}}catch(e){{}}")
            await p.goto(B + "/")
            await p.wait_for_function("()=>typeof openApp==='function'")
            await p.wait_for_timeout(6000 if scene == "aurora" else 9000)
            return p

        async def shot(p, name):
            await p.evaluate("()=>document.querySelectorAll('#toasts .toast').forEach(t=>t.remove())")
            await p.screenshot(path=str(OUT / f"{name}.png"))

        pages = {(k, s): await page(k, s) for k, s in (("desk", "aurora"), ("phone", "aurora"))}

        async def town(name):
            """The same state over the Town, in a page of its own: two of them starve the others."""
            if a.town:
                t = await page("desk", "island")
                await t.evaluate("()=>document.querySelectorAll('.ap-float').forEach(x=>x.style.display='none')")
                await shot(t, name)
                await t.context.close()
        for (k, s), p in pages.items():
            await shot(p, f"1-quiet-{s}-{k}")
        await town("1-quiet-town-desk")

        # something is being made, and something else wants a yes
        tell(events=[{"type": "turn_start", "conversation_id": chat, "model": "claude-code"}])
        tell(back=[chat, 312], plan=[chat, PLAN])
        tell(events=[{"type": "tool_start", "conversation_id": chat, "id": "1", "name": "Write", "detail": "order.html", "args": {}}],
             ask=["fetch_url", {"url": "https://example.com/bread"}])
        await asyncio.sleep(2.5)
        for (k, s), p in pages.items():
            await p.evaluate("()=>document.querySelectorAll('.ap-float').forEach(x=>x.style.display='none')")
            await shot(p, f"2-working-{s}-{k}")
        await town("2-working-town-desk")
        p = pages[("desk", "aurora")]
        txt = await p.inner_text("#home")
        check("The bakery's website" in txt and "2 of 5 parts done" in txt, "Home shows the work and how far it is")
        check("Waiting for you" in txt, "Home shows what waits for a yes")
        await p.click("#home [data-work]")
        await p.wait_for_timeout(1500)
        await shot(p, "3-work-window-desk")
        check(await p.locator(".win .k-part.doing").count() == 1, "one part is lit as being made now")
        ph = pages[("phone", "aurora")]
        if await ph.locator("#ph-home [data-work]").count():
            await ph.click("#ph-home [data-work]")
            await ph.wait_for_timeout(1500)
            await shot(ph, "3-work-window-phone")
        else:
            check(False, "the phone's Home shows the work")

        # it ends, with the next thing thought about already
        tell(answer=True)
        tell(plan=[chat, {**PLAN, "parts": [{**x, "state": "done"} for x in PLAN["parts"]]}])
        tell(events=[{"type": "turn_end", "conversation_id": chat}, {"type": "build_start", "conversation_id": "b1"},
                     {"type": "build_done", "conversation_id": "b1", "app_id": app, "name": "Money"}])
        tell(think=[chat, {"title": "Take the first orders online", "why": "The form is ready, and nobody can reach it yet.",
                           "steps": [{"what": "Put the site online", "who": "bento"}, {"what": "Send yourself a test order", "who": "you"},
                                     {"what": "Tell the regulars, with a note to print", "who": "bento"}],
                           "ask": "Put the bakery's site online and test the order form.", "strong": True}])
        await asyncio.sleep(2.5)
        await shot(p, "4-work-done-desk")
        await p.evaluate("()=>WM.wins.forEach(w=>closeWin(w))")
        await p.wait_for_timeout(2500)
        for (k, s), q in pages.items():
            if k == "phone":
                await q.evaluate("()=>{WM.wins.forEach(w=>closeWin(w));phoneTab('home')}")
                await q.wait_for_timeout(1500)
            await shot(q, f"5-ready-{s}-{k}")
        await town("5-ready-town-desk")
        txt = await p.inner_text("#home")
        check("Ready: The bakery's website" in txt, "Home says it's ready")
        check("Take the first orders online" in txt, "Home shows the next thing")
        await p.locator("#home [data-next=later]").first.click()
        await p.wait_for_timeout(1500)
        check("Take the first orders online" not in await p.inner_text("#home"), "Not now puts it away")
        kept = json.loads((HOME / "next.json").read_text())["away"]
        check(any(v > time.time() for v in kept.values()), "and it is kept as put away")
        await b.close()


if a.serve:
    serve()
OUT.mkdir(parents=True, exist_ok=True)
HOME = OUT / f"home-{int(time.time())}"
HOME.mkdir()
(HOME / "config.json").write_text(json.dumps({
    "agent_name": "Bento", "setup_complete": True, "permissions_migrated": True, "engine": "aria", "port": a.port,
    "default_model": "ollama/none", "workspace": str(HOME / "work"), "browser": {"auto": False}, "memory": {"auto_learn": False}}))
TREE = Path(__file__).resolve().parents[3]
SRV = subprocess.Popen([os.environ.get("BENTO_PY", sys.executable), __file__, "--serve", "--out", str(OUT), "--port", str(a.port)],
                       stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=open(OUT / "server.log", "w"), text=True, cwd=TREE,
                       env={**os.environ, "AGENTOS_HOME": str(HOME), "AGENTOS_VAULT_KEYRING": "0", "AGENTOS_NO_ACCOUNT_STEP": "1",
                            "PYTHONPATH": str(TREE)})
try:
    asyncio.run(main())
finally:
    SRV.stdin.close()
    SRV.wait(20)
print("FINDINGS:", BAD or "none")
sys.exit(1 if BAD else 0)
