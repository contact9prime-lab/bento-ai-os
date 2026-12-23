"""Web Push, live: a real `bento serve`, a push service of the script's own, and the card at both sizes.

    python packaging/dev/web-push/run.py OUT_DIR [PORT]

Needs playwright with a chromium (the interpreter that runs this) and Bento's own Python for the
server (BENTO_PY, else this one). It uses PORT, PORT+1 and PORT+2.

What it does: a throwaway home, a browser made by the script subscribes to it, a chat turn with a
scripted model (brain.py) wants to run a command, so the gate raises a real approval, the notice is opened with the
browser's key and read, the approval is answered and the notice taken back, a test push, a page in
front of somebody, and the CLI. Then a real Chromium: its real service worker is handed a push over
the DevTools protocol and shows it, and the card is photographed in each state it can be in. What a
headless Chromium can't do is subscribe with a real push service, so `on` is drawn from a
subscription the page is given; the rest is the page's own."""
import asyncio
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
import urllib.error
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
OUT = Path(sys.argv[1] if len(sys.argv) > 1 else "/tmp/web-push")
PORT = int(sys.argv[2]) if len(sys.argv) > 2 else 8740
BASE = f"http://127.0.0.1:{PORT}"
PY = os.environ.get("BENTO_PY", sys.executable)
MARKER = "sesame-4471"
FINDINGS: list[str] = []
OUT.mkdir(parents=True, exist_ok=True)


def check(ok, words):
    print(("  ok   " if ok else "  FAIL ") + words, flush=True)
    if not ok:
        FINDINGS.append(words)


def call(method, path, body=None, headers=None, t=60):
    r = urllib.request.Request(BASE + path, method=method, data=None if body is None else json.dumps(body).encode(),
                               headers={"Content-Type": "application/json", "Origin": BASE, **(headers or {})})
    try:
        return json.loads(urllib.request.urlopen(r, timeout=t).read() or b"{}")
    except urllib.error.HTTPError as e:
        return {"status": e.code, **json.loads(e.read() or b"{}")}


# the script's push service and browser run in Bento's Python (it has `cryptography`); this process may not
HELPER = r'''
import json, sys
sys.path.insert(0, "packaging/dev/web-push")
from standin import PushService
s = PushService(int(sys.argv[1])); b = {}
print("ready", flush=True)
for line in sys.stdin:
    q = json.loads(line)
    if q["do"] == "browser":
        b[q["name"]] = s.browser(q["name"]); out = {"subscription": b[q["name"]].subscription, "id": b[q["name"]].id}
    elif q["do"] == "wait": out = b[q["name"]].wait(q["n"], q.get("s", 10))
    elif q["do"] == "chat":
        from websockets.sync.client import connect
        ws = connect(f"ws://127.0.0.1:{q['port']}/ws", max_size=None)     # kept open: a page in the background
        ws.send(json.dumps({"type": "seen", "visible": False, "device": ""}))
        ws.send(json.dumps({"type": "chat", "text": q["text"]})); out = {}
    elif q["do"] == "raw": out = [{"bytes": len(r["body"]), "claims": r["claims"], "headers": {k: r["headers"].get(k) for k in ("TTL", "Urgency", "Topic")}, "marker": q["marker"].encode() in r["body"]} for r in s.requests]
    print(json.dumps(out), flush=True)
'''


class Push:
    def __init__(self, port):
        self.p = subprocess.Popen([PY, "-c", HELPER, str(port)], cwd=ROOT, stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True)
        assert self.p.stdout.readline().strip() == "ready"

    def ask(self, **q):
        self.p.stdin.write(json.dumps(q) + "\n")
        self.p.stdin.flush()
        return json.loads(self.p.stdout.readline())


CARD = "[data-push]"
MEASURE = """([sel,floor])=>{const root=[...document.querySelectorAll(sel)].find(e=>e.getBoundingClientRect().width>0);
  const vis=e=>{const r=e.getBoundingClientRect();return r.width>0&&r.height>0};
  const ctl=[...root.querySelectorAll('button,summary,label.k-check')].filter(vis);
  return {small:ctl.filter(e=>e.getBoundingClientRect().height<floor).map(e=>e.textContent.trim().slice(0,30)+' '+Math.round(e.getBoundingClientRect().height)),
    wide:[...root.querySelectorAll('*')].filter(vis).filter(e=>e.getBoundingClientRect().right>innerWidth+1).map(e=>e.className)}}"""
SUB = """async([sub,id])=>{PUSH.me=id;PUSH.st=await apiJSON('/api/push/devices');PUSH.asked=true;
  pushSub=async()=>({endpoint:sub.endpoint,toJSON:()=>sub,unsubscribe:async()=>true});pushPaint()}"""


async def page(b, size, grant=True):
    kw = ({"viewport": {"width": 390, "height": 844}, "is_mobile": True, "has_touch": True, "device_scale_factor": 2}
          if size == "phone" else {"viewport": {"width": 1440, "height": 900}})
    cx = await b.new_context(reduced_motion="reduce", **kw)
    if grant:
        await cx.grant_permissions(["notifications"], origin=BASE)
    p = await cx.new_page()
    p.errs = []
    p.on("pageerror", lambda e: p.errs.append(str(e)))
    await p.goto(BASE + "/")
    await p.wait_for_function("()=>typeof openApp==='function'&&typeof PUSH==='object'&&typeof ws!=='undefined'&&ws&&ws.readyState===1", timeout=40000)
    await p.wait_for_timeout(1500)
    await p.evaluate("()=>{try{obClose()}catch(e){};const w=document.getElementById('ob-wiz');if(w)w.remove()}")
    await p.wait_for_timeout(700)
    return p


async def card_on(p, size, tab=None):
    if size == "phone" and tab != "settings":
        await p.evaluate("()=>{[...WM.wins.values()].forEach(w=>closeWin(w));phoneTab('more')}")
    else:
        await p.evaluate("()=>placeSettings('channels','Notifications')()")
    await p.wait_for_timeout(1800)


async def screens(push, me):
    from playwright.async_api import async_playwright
    async with async_playwright() as pw:
        b = await pw.chromium.launch(channel="chromium")      # the small headless shell refuses every notification
        for size in ("desk", "phone"):
            p = await page(b, size)

            async def shot(name):
                await p.evaluate("()=>document.querySelectorAll('#toasts .toast').forEach(t=>t.remove())")
                # the card itself in view: More is a long page on a phone
                await p.evaluate("""([sel,mid])=>{const c=[...document.querySelectorAll(sel)].find(e=>e.offsetWidth);if(!c)return;
                  if(mid)return c.scrollIntoView({block:'center'});for(let e=c;e;e=e.parentElement)e.scrollTop=0}""", [CARD, size == "phone" and "settings" not in name])
                await p.wait_for_timeout(400)
                await p.screenshot(path=str(OUT / f"{name}-{size}.png"))
                m = await p.evaluate(MEASURE, [CARD, 43.5 if size == "phone" else 24])
                check(not m["wide"], f"{size} {name}: nothing wider than the screen {m['wide'][:3] or ''}")
                check(not m["small"], f"{size} {name}: every control is tall enough {m['small'][:4] or ''}")

            await card_on(p, size)
            check("Turn on" in await p.inner_text(f"{CARD} >> visible=true"), f"{size}: the card offers Turn on")
            await shot("off")
            if size == "desk":
                # pressed for real. With no way to a push service this ends in a sentence, never a stuck button
                await p.locator(f"{CARD} >> visible=true").get_by_text("Turn on", exact=True).click()
                await p.wait_for_function("()=>!PUSH.busy", timeout=60000)
                print("       Turn on said:", await p.evaluate("()=>PUSH.err||pushStand()"))
                await shot("pressed")
                await p.evaluate("()=>{PUSH.err=''}")
            await p.evaluate(SUB, [me["subscription"], me["id"]])
            await p.wait_for_timeout(500)
            await shot("on")
            if size == "phone":
                await card_on(p, size, "settings")
                await shot("on-settings")
            # each state that isn't "works", through the page's own reading of the browser
            for name, js in (("needs-https", "pushStand=()=>'http'"), ("blocked", "pushStand=()=>'blocked'"), ("home-screen", "pushStand=()=>'home'")):
                await p.evaluate(f"()=>{{window._ps=window._ps||pushStand;{js};pushPaint()}}")
                await shot(name)
            await p.evaluate("()=>{pushStand=window._ps;pushPaint()}")
            if size == "desk":
                # one switch, pressed, and read back from the server
                await p.locator(f"{CARD} >> visible=true").get_by_text("Long work that finished").first.click()
                await p.wait_for_timeout(700)
                d = next(x for x in call("GET", "/api/push/devices")["devices"] if x["id"] == me["id"])
                check(d["kinds"]["done"] is False, "desk: a switch pressed on the card is kept by the server")
                await p.locator(f"{CARD} >> visible=true").get_by_text("Send a test").click()
                n = push.ask(do="wait", name="phone", n=4)
                check(n[-1]["tag"] == "test", "desk: Send a test on the card reaches the browser")
                await shot("after-test")
                # the real worker, handed a push by the browser itself
                reg = await p.evaluate("async()=>{await navigator.serviceWorker.register('/sw.js',{scope:'/'});await navigator.serviceWorker.ready;return 1}")
                cdp = await p.context.new_cdp_session(p)
                regs = []
                cdp.on("ServiceWorker.workerRegistrationUpdated", lambda e: regs.extend(e["registrations"]))
                await cdp.send("ServiceWorker.enable")
                await p.wait_for_timeout(800)
                note = {"title": "Bento needs your yes", "body": "Your agent wants to run a command on this machine.", "tag": "approval", "open": "approval:x"}
                await cdp.send("ServiceWorker.deliverPushMessage", {"origin": BASE, "registrationId": regs[-1]["registrationId"], "data": json.dumps(note)})
                await p.wait_for_timeout(900)
                shown = await p.evaluate("async()=>(await (await navigator.serviceWorker.ready).getNotifications()).map(n=>[n.title,n.body,n.tag])")
                check(reg and shown == [[note["title"], note["body"], "approval"]], f"desk: Chromium's own worker showed it {shown}")
                await cdp.send("ServiceWorker.deliverPushMessage", {"origin": BASE, "registrationId": regs[-1]["registrationId"], "data": json.dumps({"title": "Bento", "body": "You answered it. Nothing is waiting.", "tag": "approval", "quiet": True})})
                await p.wait_for_timeout(900)
                shown = await p.evaluate("async()=>(await (await navigator.serviceWorker.ready).getNotifications()).map(n=>n.body)")
                check(shown == ["You answered it. Nothing is waiting."], f"desk: the answer took its place, not a second notice {shown}")
                await p.evaluate("()=>pushGo('goal:')")
                await p.wait_for_timeout(600)
                check(await p.evaluate("()=>winsOf('goals').length") == 1, "desk: a tapped notice opens its app")
            check(not p.errs, f"{size}: no page errors {p.errs[:2]}")
            await p.context.close()
        # an address that names a place opens it, once
        p = await page(b, "desk")
        await p.goto(BASE + "/?n=brief%3A")
        await p.wait_for_timeout(5000)
        check(await p.evaluate("()=>winsOf('brief').length===1&&!location.search"), "an address from a tapped notice opens the Brief")
        await b.close()


def main():
    home = Path(tempfile.mkdtemp(prefix="bento-push-"))
    (home / "config.json").write_text(json.dumps({"setup_complete": True, "port": PORT, "autonomy": "balanced", "browser": {"auto": False},
        "permissions_migrated": True, "default_model": "custom/fake-1", "pricing": {"custom/fake-1": {"in": 0, "out": 0}},
        "pricing_skip": ["custom/fake-1"], "memory": {"auto_learn": False},
        "providers": {"custom": {"enabled": True, "base_url": f"http://127.0.0.1:{PORT + 2}/v1", "api_key": "", "models": ["fake-1"]}}}))
    env = {**{k: v for k, v in os.environ.items() if not k.startswith("AGENTOS_") and "PROXY" not in k.upper()}, "AGENTOS_HOME": str(home), "AGENTOS_VAULT_KEYRING": "0",
           "AGENTOS_NO_ACCOUNT_STEP": "1", "AGENTOS_NO_AUTOPICK": "1", "AGENTOS_PUSH_HOSTS": f"127.0.0.1:{PORT + 1}"}
    push = Push(PORT + 1)
    brain = subprocess.Popen([PY, str(Path(__file__).with_name("brain.py")), str(PORT + 2), MARKER])
    log = open(OUT / "server.log", "w")
    srv = subprocess.Popen([PY, "-m", "agentos", "serve", "--port", str(PORT), "--no-browser"], cwd=ROOT, env=env, stdout=log, stderr=log)
    try:
        for _ in range(120):
            try:
                urllib.request.urlopen(BASE + "/login", timeout=2)
                break
            except Exception:
                time.sleep(.5)
        me = push.ask(do="browser", name="phone")
        r = call("POST", "/api/push/subscribe", {"subscription": me["subscription"], "name": "iPhone, Bento app"})
        check(r.get("id") == me["id"], f"the browser is kept {r.get('error', '')}")
        other = push.ask(do="browser", name="laptop")
        call("POST", "/api/push/subscribe", {"subscription": other["subscription"], "name": "Mac, Safari"})
        check(call("POST", "/api/push/subscribe", {"subscription": {**me["subscription"], "endpoint": "https://example.com/x"}}).get("status") == 400, "an address that isn't a push service is refused")

        # a real approval, from a chat turn whose page is open and out of sight. Its command must not reach the notice
        push.ask(do="chat", port=PORT, text="Please tidy up the old files.")
        n = push.ask(do="wait", name="phone", n=1, s=20)
        waiting = call("GET", "/api/fabric/approvals")
        check(bool(n), "an approval raised by a chat reached the phone")
        if n:
            print("       ", json.dumps(n[0], ensure_ascii=False))
            check(MARKER in json.dumps(waiting) and MARKER not in json.dumps(n), "the card holds the command and the notice doesn't")
            for a in waiting if isinstance(waiting, list) else waiting.get("approvals", []):
                call("POST", f"/api/fabric/approvals/{a['id']}", {"approved": False})
            back = push.ask(do="wait", name="phone", n=2)
            check(len(back) == 2 and back[1].get("clears"), f"answering it takes the notice back: {back[-1]['body']}")
        r = call("POST", "/api/push/test", {"id": me["id"]})
        check(r.get("ok") and push.ask(do="wait", name="phone", n=3)[-1]["tag"] == "test", "a test push arrives")
        raw = push.ask(do="raw", marker="Bento")
        check(all(x["claims"].get("aud") == f"http://127.0.0.1:{PORT + 1}" for x in raw), "every request is signed for this push service")
        check(not any(x["marker"] for x in raw), f"the push service sees only encrypted bytes ({sorted({x['bytes'] for x in raw})} bytes)")
        cli = subprocess.run([PY, "-m", "agentos", "notify"], cwd=ROOT, env=env, capture_output=True, text=True).stdout
        (OUT / "terminal.txt").write_text(cli)
        check("iPhone, Bento app" in cli, "bento notify lists it")
        asyncio.run(screens(push, me))
    finally:
        srv.terminate()
        try:
            srv.wait(60)
        except subprocess.TimeoutExpired:
            srv.kill()
        brain.terminate()
        push.p.stdin.close()
        push.p.terminate()
        shutil.rmtree(home, ignore_errors=True)
    print(f"\nFINDINGS: {len(FINDINGS)}")
    for f in FINDINGS:
        print("  -", f)
    sys.exit(1 if FINDINGS else 0)


if __name__ == "__main__":
    main()
