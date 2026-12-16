"""Live run: an app's window follows its versions, publishes, rolls back, and pulls a registry
update merged with the person's changes (appmerge.py, 05d-appver.js).

    .venv/bin/python packaging/dev/app-merge/run.py [OUT_DIR]

A real Bento server on a throwaway home, the stand-in registry (registry-reel/hub.py) serving
Habit Tracker 1.0.0, a scripted brain that edits apps with create_app the way the built-in
loop does, and Chromium. Steps:

1. install Habit Tracker 1.0.0 through the registry's checked door, open it;
2. ask its side panel to change the subtitle: the window loads version 2 and says so;
3. the registry gets 1.1.0 (other lines changed): the window offers Pull and merge; the
   consent screen, then a clean merge keeping both;
4. the registry gets 1.2.0 changing the line the person changed: the merge waits, the side
   panel is asked, the brain resolves it, the window loads the merged version;
5. roll back from the version menu; the phone's view at 390px.

Prints FINDINGS (empty when everything held) and writes screenshots to OUT_DIR.
"""
from __future__ import annotations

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
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT))
OUT = Path(sys.argv[1] if len(sys.argv) > 1 else "/tmp/app-merge-shots")
OUT.mkdir(parents=True, exist_ok=True)
for f in OUT.glob("*.png"):
    f.unlink()
PORT, HUB, BRAIN = 8655, 9475, 9476
HOME = Path("/tmp/app-merge-home")
shutil.rmtree(HOME, ignore_errors=True)
HOME.mkdir(parents=True)

# ---------------------------------------------------------------- the stand-in registry

sys.argv = [sys.argv[0], str(HUB)]
spec = importlib.util.spec_from_file_location("hubstand", ROOT / "packaging/dev/registry-reel/hub.py")
hubmod = importlib.util.module_from_spec(spec)
spec.loader.exec_module(hubmod)
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey  # noqa: E402
KEY = Ed25519PrivateKey.generate()
hubmod.Ed25519PrivateKey = type("K", (), {"generate": staticmethod(lambda: KEY)})
hubmod.seed()
from http.server import ThreadingHTTPServer  # noqa: E402
threading.Thread(target=ThreadingHTTPServer(("127.0.0.1", HUB), hubmod.H).serve_forever, daemon=True).start()

import base64  # noqa: E402
import hashlib  # noqa: E402
from agentos import registryhub as hub  # noqa: E402
LS = hubmod.LISTINGS[("app", "habit-tracker")]
V1 = json.loads(urllib.request.urlopen(LS["versions"][0]["url"]).read())


def publish(version: str, html: str, notes: str):
    """A new version of Habit Tracker on the stand-in registry, signed with the same key."""
    from agentos import appregistry
    pkg = json.loads(json.dumps(V1))
    pkg["html"] = html
    pkg["manifest"]["version"] = version
    pkg["checksum"] = appregistry.package_checksum(pkg["manifest"], html)
    data = hub.text_of(pkg).encode()
    sig = base64.b64encode(KEY.sign(("sha256:" + hashlib.sha256(data).hexdigest()).encode())).decode()
    v0 = LS["versions"][0]
    hubmod._store("app", "habit-tracker", version, data, key_id=v0["key_id"], signature=sig,
                  publisher=hub.OFFICIAL, name="Habit Tracker", summary=LS["summary"], notes=notes,
                  report={"verdict": "pass", "warnings": 0, "checked_by": "bento"})


# ---------------------------------------------------------------- the scripted brain

from fastapi import FastAPI, Request  # noqa: E402
from fastapi.responses import StreamingResponse  # noqa: E402
import uvicorn  # noqa: E402

brain = FastAPI()
SAID = []


def _txt(c):
    return " ".join(p.get("text", "") for p in c if isinstance(p, dict)) if isinstance(c, list) else str(c or "")


def _resolve(marked: str) -> str:
    """Keep the person's side of every conflict, as a careful merge of a wording change would."""
    return re.sub(r"^<{7} [^\n]*\n(.*?)^={7}\n.*?^>{7} [^\n]*\n", r"\1", marked, flags=re.S | re.M)


def _reply(body):
    msgs = body.get("messages", [])
    system = " ".join(_txt(m.get("content")) for m in msgs if m.get("role") == "system")
    user = next((_txt(m.get("content")) for m in reversed(msgs) if m.get("role") == "user"), "")
    if msgs and msgs[-1].get("role") == "tool":
        return ("Merged. I kept your subtitle and brought in 1.2.0's new placeholder and button."
                if "<merge>" in system else "Done: the subtitle now says every single day."), None
    name = (re.search(r'name exactly "([^"]+)"', system) or [None, "Habit Tracker"])[1]
    if "<merge>" in system and "merge" in user.lower():
        marked = system.split("<merge>\n", 1)[1].rsplit("\n</merge>", 1)[0]
        return "", ("create_app", {"name": name, "html": _resolve(marked)})
    if "subtitle" in user.lower() and "```html\n" in system:
        src = system.split("```html\n", 1)[1].rsplit("\n```", 1)[0]
        return "", ("create_app", {"name": name, "html": src.replace("Small things, every day.",
                                                                       "Small things, every single day.")})
    return "Hello.", None


def _chunk(delta, finish=None):
    return "data: " + json.dumps({"id": "x", "object": "chat.completion.chunk", "created": int(time.time()),
                                  "model": "fake-1", "choices": [{"index": 0, "delta": delta, "finish_reason": finish}]}) + "\n\n"


@brain.get("/v1/models")
async def _models():
    return {"data": [{"id": "fake-1", "object": "model"}]}


@brain.post("/v1/chat/completions")
async def _chat(req: Request):
    body = await req.json()
    text, call = _reply(body)
    SAID.append((call[0] if call else text[:40], [m.get("role") for m in body.get("messages", [])][-3:],
                 "```html" in " ".join(_txt(m.get("content")) for m in body.get("messages", []) if m.get("role") == "system")))

    async def gen():
        if call:
            yield _chunk({"role": "assistant", "tool_calls": [{"index": 0, "id": f"c{time.time_ns()}", "type": "function",
                                                               "function": {"name": call[0], "arguments": json.dumps(call[1])}}]})
            yield _chunk({}, "tool_calls")
        else:
            yield _chunk({"role": "assistant", "content": text})
            yield _chunk({}, "stop")
        yield "data: " + json.dumps({"id": "x", "choices": [], "usage": {"prompt_tokens": 5, "completion_tokens": 5,
                                                                          "total_tokens": 10}}) + "\n\n"
        yield "data: [DONE]\n\n"
    return StreamingResponse(gen(), media_type="text/event-stream")


threading.Thread(target=lambda: uvicorn.run(brain, host="127.0.0.1", port=BRAIN, log_level="warning"), daemon=True).start()

# ---------------------------------------------------------------- Bento

(HOME / "config.json").write_text(json.dumps({
    "agent_name": "Aria", "setup_complete": True, "permissions_migrated": True, "autonomy": "full",
    "default_model": "custom/fake-1", "workspace": str(HOME / "work"), "pricing_skip": ["custom/fake-1"],
    "providers": {"custom": {"enabled": True, "base_url": f"http://127.0.0.1:{BRAIN}/v1", "api_key": "",
                             "models": ["fake-1"]}}}))
env = {k: v for k, v in os.environ.items() if "PROXY" not in k.upper()}
env.update(AGENTOS_HOME=str(HOME), AGENTOS_VAULT_KEYRING="0", NO_PROXY="127.0.0.1,localhost",
           AGENTOS_REGISTRY_BASE=f"http://127.0.0.1:{HUB}")
srv = subprocess.Popen([str(ROOT / ".venv/bin/python"), "-m", "agentos", "serve", "--port", str(PORT),
                        "--no-browser", "--if-running", "fail"], env=env, cwd=ROOT,
                       stdout=open(OUT / "server.log", "w"), stderr=subprocess.STDOUT)
BASE = f"http://127.0.0.1:{PORT}"
for _ in range(120):
    try:
        urllib.request.urlopen(BASE + "/api/platform", timeout=2)
        break
    except Exception:                                             # noqa: BLE001
        time.sleep(0.5)

FIND: list[str] = []


def finding(s):
    FIND.append(s)
    print("FINDING:", s, flush=True)


def ok(s):
    print("ok:", s, flush=True)


async def main():
    from playwright.async_api import async_playwright
    async with async_playwright() as pw:
        b = await pw.chromium.launch(args=["--disable-features=LocalNetworkAccessChecks"])
        ctx = await b.new_context(viewport={"width": 1440, "height": 900}, device_scale_factor=2)
        p = await ctx.new_page()
        errs = []
        p.on("pageerror", lambda e: errs.append(str(e)))
        await p.goto(BASE + "/?immersive=1")
        await p.wait_for_function("typeof openApp==='function' && typeof ws!=='undefined' && ws && ws.readyState===1", timeout=60000)
        await p.evaluate("localStorage.setItem('reduceMotion','1')")
        await p.wait_for_timeout(2500)
        await p.evaluate("()=>{try{obClose()}catch(e){}}")

        async def until(js, timeout=20000):
            t0 = time.time()
            while time.time() - t0 < timeout / 1000:
                try:
                    if await p.evaluate(js):
                        return True
                except Exception:                                 # noqa: BLE001
                    pass
                await p.wait_for_timeout(250)
            raise TimeoutError(js[:80])

        def bar_has(t):
            return f"() => ((document.querySelector({json.dumps(win + ' .ua-bar')})||{{}}).textContent||'').includes({json.dumps(t)})"

        async def api(path, body=None):
            r = await p.request.post(BASE + path, data=body) if body is not None else await p.request.get(BASE + path)
            try:
                return await r.json()
            except Exception:                                     # noqa: BLE001
                return {"status": r.status}

        # 1. install 1.0.0 through the registry's checked door
        got = await api("/api/store/registry/get", {"ref": "app/habit-tracker", "version": "1.0.0"})
        st = await api("/api/apps/import", {"package": got["package"]})
        done = await api(f"/api/apps/import/{st['install_id']}/confirm", {"granted": None})
        aid = done["id"]
        win = f".win:has(iframe[src*='/api/apps/{aid}/page'])"
        await api("/api/store/registry/pin", {"sha256": got["sha256"], "app_id": aid})
        ok(f"installed Habit Tracker 1.0.0 as {aid}")
        await p.evaluate("loadUserApps()")
        await p.wait_for_timeout(800)
        await p.evaluate(f"openApp('ua_{aid}')")
        await p.wait_for_timeout(2500)
        await p.evaluate(f"(()=>{{const w=winsOf('ua_{aid}')[0];w.el.style.left='120px';w.el.style.top='60px';"
                         f"w.el.style.width='1180px';w.el.style.height='760px'}})()")
        ver = await p.text_content(win + " .ver-btn")
        (ok if ver == "v1" else finding)(f"the title bar says {ver!r} for the installed app")

        # 2. the side panel changes the app; the window loads the new version and says so
        await p.click(win + " .cp-btn")
        await p.wait_for_selector(win + " .cp-in", timeout=10000)
        # the panel takes keys once it has loaded its thread (initCopilot awaits it first)
        await until(f"() => {{const c=document.querySelector({json.dumps(win + ' .copanel')});return c&&c.dataset.thread!==undefined}}", 15000)
        await p.fill(win + " .cp-in", "Change the subtitle to say every single day")
        await p.press(win + " .cp-in", "Enter")
        try:
            await until(bar_has('Now version 2'), 40000)
            ok("the panel's edit reached the window: 'Now version 2'")
        except Exception:                                         # noqa: BLE001
            finding("the window never said Now version 2 after the panel's edit")
            print("windows:", await p.evaluate("() => [...document.querySelectorAll('.win')].map(w=>(w.querySelector('.tname')||{}).textContent+' | '+((w.querySelector('.wbody')||{}).innerHTML||'').slice(0,160))"), flush=True)
            print("appver:", await p.evaluate(f"() => JSON.stringify({{v:APPVER.v, msg:APPVER.msg||null}})"), flush=True)
        await p.wait_for_timeout(1500)
        frame = p.frame_locator(win + " iframe")
        sub = await frame.locator("h1 + .muted").first.text_content()
        (ok if "every single day" in (sub or "") else finding)(f"the open app shows the new subtitle: {sub!r}")
        await p.screenshot(path=str(OUT / "1-panel-edit-reaches-window.png"))

        # 3. the registry has 1.1.0 changing other lines: Pull and merge keeps both
        html1 = V1["html"]
        publish("1.1.0", html1.replace("e.g. Read 10 pages", "e.g. Walk for 20 minutes")
                .replace("Add the habit</button>", "Add this habit</button>"),
                "A friendlier example and button.")
        await api("/api/store/registry/updates/check", {})
        await p.evaluate("REGUPD.loaded=false; regUpdLoad()")
        await p.evaluate(f"appVerLoad('{aid}')")
        await until(bar_has('1.1.0 is on the registry'), 15000)
        ok("the window offers 1.1.0 with Pull and merge")
        await p.screenshot(path=str(OUT / "2-update-offered.png"))
        await p.click(win + " .ver-btn")
        await p.wait_for_selector("#appver-pop.show")
        await p.wait_for_timeout(400)
        await p.screenshot(path=str(OUT / "3-version-menu.png"))
        await p.keyboard.press("Escape")
        await p.click(win + " .ua-bar >> text=Pull and merge")
        await p.wait_for_selector(".c-ok", timeout=20000)
        await p.wait_for_timeout(600)
        await p.screenshot(path=str(OUT / "4-consent-for-the-update.png"))
        await p.click(".c-ok")
        for _ in range(int(os.environ.get("PROBE", "0"))):
            print("probe", await p.evaluate(f"() => [APPVER.v['{aid}'], ((APPVER.msg||{{}})['{aid}']||{{}}).kind, "
                                            f"winsOf('ua_{aid}').map(w=>w.el.querySelector('.wbody').innerHTML.slice(0,220))]"), flush=True)
            await p.wait_for_timeout(700)
        try:
            await until(bar_has('merged with your changes'), 20000)
            ok("a clean merge was saved and the window loaded it")
        except Exception:                                         # noqa: BLE001
            finding("the clean merge never reached the window")
        await p.wait_for_timeout(1500)
        app = (await api(f"/api/apps/{aid}/source"))
        h = app.get("html") or ""
        both = "every single day" in h and "Walk for 20 minutes" in h and "Add this habit" in h
        (ok if both else finding)("the merged app keeps the person's subtitle and brings in 1.1.0's changes")
        await p.screenshot(path=str(OUT / "5-clean-merge.png"))

        # 4. 1.2.0 changes the very line the person changed: the side panel finishes the merge
        publish("1.2.0", html1.replace("e.g. Read 10 pages", "e.g. Walk for 20 minutes")
                .replace("Add the habit</button>", "Add this habit</button>")
                .replace("Small things, every day.", "Little habits, done daily.")
                .replace("Try it with an example", "Show me an example"),
                "New wording for the subtitle and the example button.")
        await api("/api/store/registry/updates/check", {})
        await p.evaluate("REGUPD.loaded=false; regUpdLoad()")
        await p.evaluate(f"appVerLoad('{aid}')")
        await until(bar_has('1.2.0 is on the registry'), 15000)
        await p.click(win + " .ua-bar >> text=Pull and merge")
        await p.wait_for_selector(".c-ok", timeout=20000)
        await p.click(".c-ok")
        try:
            await until(f"() => [...document.querySelectorAll({json.dumps(win + ' .mf-user')})].some(e=>e.textContent.includes('1.2.0 from the registry'))", 20000)
            ok("the clash went to the side panel as the person's request")
        except Exception:                                         # noqa: BLE001
            finding("the side panel was not asked to finish the merge")
        try:
            await until(f"() => ((document.querySelector({json.dumps(win + ' .cp-feed')})||{{}}).textContent||'').includes('Merged. I kept')", 40000)
            await until(bar_has('Now version'), 20000)
            ok("the brain resolved the clash and the window loaded the merged version")
        except Exception:                                         # noqa: BLE001
            finding("the merge in the panel never finished")
        await p.wait_for_timeout(1500)
        h = (await api(f"/api/apps/{aid}/source")).get("html") or ""
        merged = "every single day" in h and "Show me an example" in h and "<<<<<<<" not in h
        (ok if merged else finding)("the merged app keeps the person's subtitle, takes 1.2.0's example button, no markers")
        rel = await api(f"/api/apps/{aid}/release")
        (ok if not rel.get("merge") else finding)("nothing waits once the merge is saved")
        await p.screenshot(path=str(OUT / "6-merge-in-side-panel.png"))

        # 5. roll back from the menu
        vs = rel["versions"]
        target = next(v["version"] for v in vs if "merged with your changes" in (v.get("note") or "") and "1.1.0" in v["note"])
        await p.click(win + " .ver-btn")
        await p.wait_for_selector("#appver-pop.show")
        await p.click(f"#appver-pop .appver-i:has-text('Version {target}')")
        await p.wait_for_selector(".dlg .dlg-ok", timeout=5000)
        await p.wait_for_timeout(400)
        await p.screenshot(path=str(OUT / "7-roll-back-asks.png"))
        await p.click(".dlg .dlg-ok")
        await p.wait_for_timeout(2500)
        h = (await api(f"/api/apps/{aid}/source")).get("html") or ""
        (ok if "Try it with an example" in h and "every single day" in h else finding)(f"rolled back to version {target}")

        # an app that needs an MCP server that isn't here: Waiting on, in its window and App Studio
        trade = ("<!doctype html><html><head><title>Trade</title></head><body><h1>Trade</h1>"
                 "<p id=s>Connect INDmoney to see quotes.</p><script>"
                 "const CFG={quotes:'mcp_IndMoney_get_indian_stocks_ohlc'};"
                 "(async()=>{try{await appTool(CFG.quotes,{})}catch(e){}})();</script></body></html>")
        r = await p.request.post(BASE + "/api/apps/new", data={"name": "Trade In Indian Stocks"})
        tid = (await r.json())["id"]
        src = await api(f"/api/apps/{tid}/source")
        await p.request.put(BASE + f"/api/apps/{tid}/source", data={"html": trade, "base": src["version"]})
        await p.evaluate("loadUserApps()")
        await p.wait_for_timeout(800)
        await p.evaluate("document.querySelectorAll('.win').forEach(w=>{try{closeWin([...WM.wins.values()].find(x=>x.el===w))}catch(e){}})")
        await p.evaluate(f"openApp('ua_{tid}')")
        await p.wait_for_timeout(2500)
        tw = f".win:has(iframe[src*='/api/apps/{tid}/page'])"
        await p.evaluate(f"(()=>{{const w=winsOf('ua_{tid}')[0];w.el.style.left='120px';w.el.style.top='60px';"
                         f"w.el.style.width='1180px';w.el.style.height='560px'}})()")
        try:
            await until(f"() => ((document.querySelector({json.dumps(tw + ' .ua-bar')})||{{}}).textContent||'').includes('Waiting on IndMoney')", 15000)
            ok("the app's window says it is waiting on IndMoney")
        except Exception:                                         # noqa: BLE001
            finding("the app's window never said what it waits on")
        await p.screenshot(path=str(OUT / "9-waiting-on-a-server.png"))
        await p.evaluate(f"STUDIO.sel='{tid}';STUDIO.tab='perms';openApp('studio');refreshApp('studio')")
        await p.wait_for_timeout(3000)
        try:
            await until("() => !!document.querySelector('.st-deps') && document.querySelector('.st-deps').textContent.includes('IndMoney')", 15000)
            ok("App Studio's Permissions starts with Waiting on IndMoney")
        except Exception:                                         # noqa: BLE001
            finding("App Studio didn't show what the app waits on")
        await p.screenshot(path=str(OUT / "10-studio-waiting-on.png"))
        rel = await api(f"/api/apps/{tid}/release")
        (ok if rel["pending"] and rel["pending"][0]["state"] == "missing" else finding)(f"pending: {rel['pending'][:1]}")

        # the phone
        ph = await b.new_context(viewport={"width": 390, "height": 844}, device_scale_factor=2, is_mobile=True, has_touch=True)
        q = await ph.new_page()
        await q.goto(BASE + "/")
        await q.wait_for_function("typeof openApp==='function'", timeout=60000)
        await q.wait_for_timeout(2500)
        await q.evaluate("()=>{try{obClose()}catch(e){}}")
        publish("1.3.0", h.replace("Habit Tracker</h1>", "Habit Tracker</h1>"), "Small fixes.")
        await api("/api/store/registry/updates/check", {})
        await q.wait_for_timeout(1500)
        await q.evaluate(f"loadUserApps().then(()=>{{REGUPD.loaded=false;regUpdLoad();openApp('ua_{aid}')}})")
        await q.wait_for_timeout(3500)
        await q.screenshot(path=str(OUT / "8-phone.png"))
        if errs:
            finding("page errors: " + "; ".join(errs[:3]))
        await b.close()


try:
    asyncio.run(main())
finally:
    print("brain said:", SAID, flush=True)
    srv.terminate()
    try:
        srv.wait(20)
    except Exception:                                             # noqa: BLE001
        srv.kill()
print("brain said:", SAID)
print("FINDINGS:", FIND)
