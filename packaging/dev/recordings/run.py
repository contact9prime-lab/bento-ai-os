"""Recordings, live: record a browser task by hand in the Web window, replay it, and compare
with an agent doing the same task one model call at a time.

    .venv/bin/python packaging/dev/recordings/run.py OUT_DIR [TREE]

A real server on a throwaway home, a stand-in site (site.py) and a scripted model (brain.py)
that answers at once, so the times below are the tools' own and hold no model time. The page
is driven as a person drives it: pointer and keys on the Web window's picture. TREE is the
code to run (this checkout by default; run it from a frozen copy, because editing the tree a
throwaway server runs from trips the integrity hold)."""
import asyncio
import json
import os
import shutil
import subprocess
import sys
import time
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
TREE = Path(sys.argv[2]).resolve() if len(sys.argv) > 2 else ROOT
OUT = Path(sys.argv[1] if len(sys.argv) > 1 else "/tmp/recordings")
OUT.mkdir(parents=True, exist_ok=True)
PY = sys.executable
PORT, BRAIN, SITEP = 18881, 18882, 18883
BASE, SITE = f"http://127.0.0.1:{PORT}", f"http://127.0.0.1:{SITEP}"
FINDINGS: list[str] = []
NUM: dict = {}


def call(method, path, body=None, t=60, base=BASE):
    r = urllib.request.Request(base + path, method=method,
                               data=None if body is None else json.dumps(body).encode(),
                               headers={"Content-Type": "application/json", "Origin": BASE})
    return json.loads(urllib.request.urlopen(r, timeout=t).read())


def wait(fn, t=40.0, every=0.2):
    end = time.time() + t
    while time.time() < end:
        try:
            got = fn()
            if got:
                return got
        except Exception:  # noqa: BLE001
            pass
        time.sleep(every)
    return None


def check(ok, words):
    print(("  ok   " if ok else "  FAIL ") + words, flush=True)
    if not ok:
        FINDINGS.append(words)


def sent():
    return call("GET", "/sent", base=SITE)


def up(home, autonomy="full"):
    shutil.rmtree(home, ignore_errors=True)
    (home / "work").mkdir(parents=True)
    (home / "config.json").write_text(json.dumps({
        "agent_name": "Bento", "setup_complete": True, "permissions_migrated": True, "autonomy": autonomy,
        "default_model": "custom/fake-1", "workspace": str(home / "work"),
        "pricing": {"custom/fake-1": {"in": 0, "out": 0}}, "pricing_skip": ["custom/fake-1"],
        "memory": {"inject_facts": 0, "auto_learn": False},
        "providers": {"custom": {"enabled": True, "base_url": f"http://127.0.0.1:{BRAIN}/v1",
                                 "api_key": "", "models": ["fake-1"]}}}))
    env = {k: v for k, v in os.environ.items() if "PROXY" not in k.upper() and not k.startswith("AGENTOS_")}
    # the stand-in site is on this machine, which an agent may not open by itself: allowed
    # here by name, as an admin would in Settings → Permissions → Local addresses
    env.update(AGENTOS_HOME=str(home), AGENTOS_VAULT_KEYRING="0", NO_PROXY="127.0.0.1,localhost",
               PYTHONPATH=str(TREE), AGENTOS_FETCH_ALLOW=f"127.0.0.1:{SITEP}")
    here = Path(__file__).parent
    procs = [subprocess.Popen([PY, str(here / "site.py"), str(SITEP), "0.15"], env=env),
             subprocess.Popen([PY, str(here / "brain.py"), str(BRAIN), SITE], env=env,
                              stdout=open(home / "brain.log", "w"), stderr=subprocess.STDOUT),
             subprocess.Popen([PY, "-m", "agentos", "serve", "--port", str(PORT), "--no-browser",
                               "--if-running", "fail"], env=env, cwd=TREE,
                              stdout=open(home / "server.log", "w"), stderr=subprocess.STDOUT)]
    assert wait(lambda: call("GET", "/api/platform", t=3), 60), "the server did not start"
    return procs, env


def down(procs):
    for p in procs:
        p.terminate()
    for p in procs:
        try:
            p.wait(30)
        except subprocess.TimeoutExpired:
            p.kill()


async def tidy(p):
    await p.evaluate("()=>document.querySelectorAll('#toasts .toast').forEach(t=>t.remove())")


async def press(p, x, y, touch=False):
    """Press a point of the remote page through the Web window's picture."""
    box = await p.evaluate("""()=>{const c=document.querySelector('.bw-view .sv-cv');const r=c.getBoundingClientRect();
        return {l:r.left,t:r.top,w:r.width,h:r.height,W:c.width,H:c.height}}""")
    px, py = box["l"] + x * box["w"] / box["W"], box["t"] + y * box["h"] / box["H"]
    await p.mouse.click(px, py)
    await p.wait_for_timeout(350)


async def open_web(p, url):
    await p.evaluate("(u)=>{try{obClose()}catch(e){};openApp('browser');}", url)
    await p.wait_for_selector(".bw-url", timeout=20000)
    await p.fill(".bw-url", url)
    await p.press(".bw-url", "Enter")
    await p.wait_for_function("()=>{const c=document.querySelector('.bw-view .sv-cv');return c&&c.width>300}", timeout=30000)
    await p.wait_for_timeout(1500)


async def replay_end(p, t=30000):
    """Wait for the replay's last word on this page; returns the toast's text."""
    await p.wait_for_function("()=>window.__rcdEnd", timeout=t)
    return await p.evaluate("()=>{const e=window.__rcdEnd;window.__rcdEnd=null;return e}")


HOOK = """()=>{ if(window.__rcdHooked)return; window.__rcdHooked=1; const old=rcdEvent;
  window.rcdEvent=rcdEvent=function(ev){ if(ev.type==='recording_run'&&ev.phase==='end')window.__rcdEnd=ev;
    if(ev.type==='recording_offer')window.__rcdOffer=ev; return old(ev)} }"""


async def by_hand(pw):
    b = await pw.chromium.launch()
    ctx = await b.new_context(viewport={"width": 1440, "height": 900}, device_scale_factor=2, reduced_motion="reduce")
    p = await ctx.new_page()
    await p.goto(BASE + "/")
    await p.wait_for_function("typeof openApp === 'function' && typeof rcdEvent === 'function'", timeout=30000)
    await p.wait_for_timeout(2500)
    await p.evaluate(HOOK)
    print("\n1. Record it by hand in the Web window", flush=True)
    await open_web(p, SITE + "/")
    await p.click(".bw-rec")
    await p.wait_for_selector(".bw-recbar:not([hidden])", timeout=10000)
    await press(p, 190, 138)
    await p.keyboard.type("Acmee", delay=40)
    await p.keyboard.press("Backspace")
    await p.wait_for_timeout(300)
    await p.keyboard.press("Enter")
    await p.wait_for_timeout(1500)
    await press(p, 190, 135)                    # "Acme Traders"
    await p.wait_for_timeout(1500)
    await press(p, 90, 135)                     # the Invoices tab
    await press(p, 240, 220)                    # the note
    await p.keyboard.type("Due Friday", delay=30)
    await p.wait_for_timeout(400)
    await tidy(p)
    await p.screenshot(path=str(OUT / "recordings-recording-desk.png"))
    await press(p, 125, 298)                    # Send reminder
    await p.wait_for_timeout(600)
    bar = await p.inner_text(".bw-recbar")
    check("Recording" in bar and "Send reminder" in bar, f"the strip says what was just noted ({' '.join(bar.split())[:70]!r})")
    await p.click(".rcd-keep")
    await p.wait_for_selector(".rcd-items li", timeout=10000)
    items = await p.eval_on_selector_all(".rcd-items li", "els=>els.map(e=>e.querySelector('label').textContent.trim())")
    print("     steps:", items, flush=True)
    want = ["Open 127.0.0.1", "Type “Acme” into “Customer”, then Enter", "Click “Acme Traders”", "Click “Invoices”",
            "Type “Due Friday” into “Note”", "Click “Send reminder”"]
    check(len(items) == 6 and all(w in it for w, it in zip(want, items)), "six steps, named as a person would name them, the typo corrected")
    check("Send reminder" in await p.inner_text(".rcd-warn"), "the card says it presses Send reminder before it is kept")
    await p.fill(".rcd-name", "Remind Acme")
    await tidy(p)
    await p.screenshot(path=str(OUT / "recordings-keep-desk.png"))
    await p.click(".rcd-save")
    await p.wait_for_selector(".rcd-row", timeout=10000)
    before = len(sent())
    check(before == 1, "doing it by hand sent one reminder")

    print("\n2. Replay it from the list", flush=True)
    await tidy(p)
    await p.screenshot(path=str(OUT / "recordings-list-desk.png"))
    await p.click(".rcd-row .rcd-go")
    await p.wait_for_selector(".dlg", timeout=10000)
    said = await p.inner_text(".dlg")
    check("Send reminder" in said, "a replay that sends asks first, naming what it presses")
    await p.screenshot(path=str(OUT / "recordings-confirm-desk.png"))
    await p.click(".dlg-ok")
    end = await replay_end(p)
    NUM["replay_ms"] = [end.get("ms")]
    check(end.get("ok") and len(sent()) == before + 1, f"replayed: {end.get('words')}")
    await p.wait_for_timeout(500)
    await p.screenshot(path=str(OUT / "recordings-replayed-desk.png"))
    for _ in range(2):                           # two more, straight through the route, for the spread
        r = call("POST", f"/api/recordings/{end['id']}/run", {"confirm": True, "wait": True})
        NUM["replay_ms"].append(r["result"]["ms"])
    print("     replay times, ms:", NUM["replay_ms"], "(the site itself takes 300 ms for its two pages)", flush=True)
    check(max(NUM["replay_ms"]) < 3000, "every replay of the six steps took under 3 s")

    print("\n3. Say its name", flush=True)
    await p.evaluate("()=>rcdLoad(true)")
    await p.wait_for_timeout(400)
    got = await p.evaluate("()=>{const q=quickFind('Replay Remind Acme, please.');return q&&q.label}")
    check(got == "Replay “Remind Acme”", f"the words find it with no model ({got!r})")
    none = await p.evaluate("()=>[quickFind('remind'),quickFind('what is the weather'),quickFind('acme')].map(x=>x&&x.label)")
    check(none == [None, None, None], "half a name, or ordinary words, start nothing")
    opens = await p.evaluate("()=>['open settings','show the office','minimise all windows'].map(t=>{const q=quickFind(t);return q&&q.kind})")
    check(opens == ["open", "open", "action"], f"apps and window actions are found by name too ({opens})")
    await p.evaluate("()=>{const r=RCD.list[0];return apiJSON('/api/recordings/'+r.id,{method:'PUT',headers:{'Content-Type':'application/json'},body:JSON.stringify({trusted:true})})}")
    await p.wait_for_timeout(300)
    n0 = len(sent())
    t0 = time.time()
    await p.evaluate("()=>{window.__rcdEnd=null;quickHear('replay remind acme',true)}")
    end = await replay_end(p)
    NUM["said_to_done_ms"] = int((time.time() - t0) * 1000)
    check(end.get("ok") and len(sent()) == n0 + 1, f"said to done in {NUM['said_to_done_ms']} ms, no model call")

    print("\n4. The page was redesigned, then the button is gone", flush=True)
    call("GET", "/mode?v=2", base=SITE)
    r = call("POST", f"/api/recordings/{end['id']}/run", {"confirm": True, "wait": True})
    check(r["ok"], f"things moved and the button's id changed: {r['words']}")
    call("GET", "/mode?v=3", base=SITE)
    r = call("POST", f"/api/recordings/{end['id']}/run", {"confirm": True, "wait": True}, t=90)
    NUM["stopped_words"] = r["words"]
    check(not r["ok"] and "Send reminder" in r["words"] and "step 6 of 6" in r["words"], f"the button is gone: {r['words']}")
    call("GET", "/mode?v=1", base=SITE)

    print("\n5. A sign-in is never kept, and a replay stops there for you", flush=True)
    await open_web(p, SITE + "/login")
    await p.click(".bw-rec")
    await p.wait_for_selector(".bw-recbar:not([hidden])", timeout=10000)
    await press(p, 190, 138)
    await p.keyboard.type("ada@example.com", delay=20)
    await press(p, 190, 198)
    await p.keyboard.type("correct horse battery", delay=20)
    await p.keyboard.press("Enter")
    await p.wait_for_timeout(1500)
    await press(p, 190, 135)                    # Download statement
    await p.wait_for_timeout(800)
    await p.click(".rcd-keep")
    await p.wait_for_selector(".rcd-items li", timeout=10000)
    items = await p.eval_on_selector_all(".rcd-items li", "els=>els.map(e=>e.querySelector('label').textContent.trim())")
    print("     steps:", items, flush=True)
    check(any("You type into “Password”" in i for i in items), "the password step says you type it")
    await p.fill(".rcd-name", "Get my statement")
    await p.click(".rcd-save")
    await p.wait_for_selector(".rcd-row", timeout=10000)
    files = list((Path(os.environ["RCD_HOME"]) / "recordings").glob("*.json"))
    check(files and not any("correct horse" in f.read_text() for f in files), "the password is in no recording file")
    rid = next(r["id"] for r in call("GET", "/api/recordings")["recordings"] if r["name"] == "Get my statement")
    await p.evaluate("()=>{window.__rcdEnd=null}")
    call("POST", f"/api/recordings/{rid}/run", {"confirm": True})
    await p.wait_for_selector(".bw-ask:not([hidden])", timeout=20000)
    asks = await p.inner_text(".bw-ask")
    check("Password" in asks, f"the replay stops and asks ({' '.join(asks.split())[:90]!r})")
    await tidy(p)
    await p.screenshot(path=str(OUT / "recordings-needs-you-desk.png"))
    await press(p, 190, 198)
    await p.keyboard.type("correct horse battery", delay=20)
    await p.keyboard.press("Enter")
    end = await replay_end(p, 40000)
    check(end.get("ok"), f"you typed it, and it carried on: {end.get('words')}")
    await ctx.close()
    await b.close()


async def chat_turn(text, t=120):
    """One chat turn over the socket; returns seconds, tool names and whether an offer came."""
    import websockets
    out = {"tools": [], "offer": None, "approvals": 0}
    async with websockets.connect(f"ws://127.0.0.1:{PORT}/ws", origin=BASE, max_size=None) as ws:
        await ws.recv()
        t0 = time.time()
        await ws.send(json.dumps({"type": "chat", "text": text}))
        while time.time() - t0 < t:
            try:
                ev = json.loads(await asyncio.wait_for(ws.recv(), 30))
            except asyncio.TimeoutError:
                break
            k = ev.get("type")
            if k == "conversation":
                out["cid"] = ev["id"]
            if k == "tool_start" and not ev.get("pending_approval"):
                out["tools"].append(ev.get("name"))
            if k == "approval_request":
                out["approvals"] += 1
                out["card"] = ev
                await ws.send(json.dumps({"type": "approval", "id": ev.get("id"), "approved": True}))
            if k == "turn_end":
                out["s"] = round(time.time() - t0, 2)
                try:                              # the offer follows the turn's end
                    while True:
                        ev = json.loads(await asyncio.wait_for(ws.recv(), 1.5))
                        if ev.get("type") == "recording_offer":
                            out["offer"] = ev
                            break
                except asyncio.TimeoutError:
                    pass
                break
    return out


def model_calls():
    return call("GET", "/calls", base=f"http://127.0.0.1:{BRAIN}")["n"]


async def the_agent(pw):
    print("\n6. The agent does the task step by step, and its steps are offered", flush=True)
    n0, c0 = len(sent()), model_calls()
    a = await chat_turn("Remind Globex that their invoice is due.")
    NUM["agent_steps_s"], NUM["agent_model_calls"] = a.get("s"), model_calls() - c0
    check(len(sent()) == n0 + 1 and sent()[-1]["n"] == "Globex", f"the agent did it in {a.get('s')} s with {NUM['agent_model_calls']} model calls: {a['tools']}")
    offer = a.get("offer")
    check(bool(offer) and len(offer.get("items") or []) == 6, "after the turn its six steps are offered as a recording")
    if not offer:
        return
    ask = {str(i): "customer" for i, it in enumerate(offer["items"]) if "Globex" in it["words"] and it["can_ask"]}
    r = call("POST", "/api/recordings", {"draft": offer["draft"], "name": "Remind a customer", "ask": ask})
    check(r.get("ok") and list(r["recording"]["values"]) == ["customer"], f"kept with the customer asked each time: {r['recording']['steps']}")

    print("\n7. Next time the agent replays it", flush=True)
    n0, c0 = len(sent()), model_calls()
    a = await chat_turn("Remind Initech again.")
    NUM["agent_replay_s"], NUM["agent_replay_model_calls"] = a.get("s"), model_calls() - c0
    check(len(sent()) == n0 + 1 and sent()[-1]["n"] == "Initech",
          f"replayed for Initech in {a.get('s')} s with {NUM['agent_replay_model_calls']} model calls: {a['tools']}")
    rows = call("GET", "/api/audit?limit=60").get("entries") or []
    acts = [r.get("action") for r in rows]
    check("recording.replay" in acts and "browser.commit" in acts, "the ledger has the replay and each of its steps, the Send as its own row")


async def offer_in_chat(pw):
    print("\n7b. The offer in the chat itself", flush=True)
    b = await pw.chromium.launch()
    ctx = await b.new_context(viewport={"width": 1440, "height": 900}, device_scale_factor=2, reduced_motion="reduce")
    p = await ctx.new_page()
    await p.goto(BASE + "/")
    await p.wait_for_function("typeof openApp === 'function' && typeof rcdEvent === 'function'", timeout=30000)
    await p.wait_for_timeout(2500)
    await p.evaluate("()=>{try{obClose()}catch(e){};openApp('chat')}")
    await p.wait_for_selector("#input", timeout=20000)
    await p.wait_for_timeout(800)
    await p.fill("#input", "Remind Wonka that their invoice is due.")
    await p.press("#input", "Enter")
    try:
        await p.wait_for_selector(".rcd-offer", timeout=40000)
        ok = True
    except Exception:  # noqa: BLE001
        ok = False
    check(ok, "the chat offers to keep the steps, under the answer")
    await p.wait_for_timeout(400)
    await tidy(p)
    await p.screenshot(path=str(OUT / "recordings-offer-desk.png"))
    if ok:
        await p.click(".rcd-offer .ho-go")
        try:
            await p.wait_for_selector(".rcd-items li", timeout=15000)
            n = await p.locator(".rcd-items li").count()
        except Exception:  # noqa: BLE001
            n = 0
        check(n == 6, f"its button opens the Web window on the six steps to name ({n})")
        if n:
            await p.click(".rcd-cancel")
    await ctx.close()
    await b.close()


async def asked_once(home_env):
    print("\n8. At the default autonomy the replay is asked once, with its steps on the card", flush=True)
    n0 = len(sent())
    a = await chat_turn("Remind Umbrella again.")
    card = a.get("card") or {}
    body = ((card.get("card") or {}).get("body") or "")
    check(a["approvals"] == 1, f"one card for the whole replay ({a['approvals']})")
    check("Click “Send reminder”" in body and "customer = Umbrella" in body, "the card lists every step and the value")
    check(len(sent()) == n0 + 1 and sent()[-1]["n"] == "Umbrella", "one yes and it ran")
    NUM["card"] = body


async def phone(pw):
    print("\n9. On a 390px phone", flush=True)
    b = await pw.chromium.launch()
    ctx = await b.new_context(viewport={"width": 390, "height": 844}, device_scale_factor=2, is_mobile=True,
                              has_touch=True, reduced_motion="reduce")
    p = await ctx.new_page()
    await p.goto(BASE + "/")
    await p.wait_for_function("typeof openApp === 'function' && typeof rcdEvent === 'function'", timeout=30000)
    await p.wait_for_timeout(2500)
    await p.evaluate(HOOK)
    await p.evaluate("()=>{try{obClose()}catch(e){};openApp('browser')}")
    await p.wait_for_selector(".bw-recs", timeout=20000)
    await p.wait_for_timeout(1500)
    await p.tap(".bw-recs")
    await p.wait_for_selector(".rcd-row", timeout=10000)
    sizes = await p.eval_on_selector_all(".bw-panel button, .bw-bar .bw-rec, .bw-bar .bw-recs",
                                         "els=>els.filter(e=>e.offsetParent).map(e=>{const r=e.getBoundingClientRect();return [e.textContent.trim().slice(0,14),Math.round(r.width),Math.round(r.height)]})")
    small = [s for s in sizes if s[2] < 44 or s[1] < 44]
    check(not small, f"every control is at least 44px ({small or 'all ' + str(len(sizes))})")
    wide = await p.evaluate("()=>document.documentElement.scrollWidth<=window.innerWidth")
    check(wide, "nothing runs off the side")
    await tidy(p)
    await p.screenshot(path=str(OUT / "recordings-list-phone.png"))
    row = p.locator(".rcd-row", has_text="Remind Acme").locator(".rcd-go")
    n0 = len(sent())
    await row.tap()
    end = await replay_end(p)
    check(end.get("ok") and len(sent()) == n0 + 1, f"a tap replays it: {end.get('words')}")
    await p.wait_for_timeout(400)
    await p.screenshot(path=str(OUT / "recordings-replayed-phone.png"))
    await ctx.close()
    await b.close()


def terminal(env):
    print("\n10. From a terminal", flush=True)
    def run(*a):
        return subprocess.run([PY, "-m", "agentos", *a], env={**env, "AGENTOS_PORT": str(PORT)}, cwd=TREE,
                              capture_output=True, text=True, timeout=120)
    ls = run("recordings", "list")
    (OUT / "terminal.txt").write_text("$ bento recordings list\n" + ls.stdout)
    check("Remind Acme" in ls.stdout and "Remind a customer" in ls.stdout, "bento recordings list names them")
    sh = run("recordings", "show", "Remind", "a", "customer")
    with open(OUT / "terminal.txt", "a") as f:
        f.write("\n$ bento recordings show Remind a customer\n" + sh.stdout)
    check("{customer}" in sh.stdout, "show prints the steps and what is asked each time")
    n0 = len(sent())
    go = run("recordings", "run", "Remind", "a", "customer", "--value", "customer=Hooli", "--yes")
    with open(OUT / "terminal.txt", "a") as f:
        f.write("\n$ bento recordings run Remind a customer --value customer=Hooli --yes\n" + go.stdout + go.stderr)
    check(go.returncode == 0 and len(sent()) == n0 + 1 and sent()[-1]["n"] == "Hooli", f"run replays it: {go.stdout.strip()[:90]}")


async def main():
    from playwright.async_api import async_playwright
    home = OUT / "home"
    os.environ["RCD_HOME"] = str(home)
    procs, env = up(home, "full")
    try:
        async with async_playwright() as pw:
            if os.environ.get("RCD_ONLY") == "offer":      # re-shoot one picture
                await offer_in_chat(pw)
                return
            await by_hand(pw)
            await the_agent(pw)
            await offer_in_chat(pw)
            call("PUT", "/api/config", {"autonomy": "balanced"})
            await asked_once(env)
            call("PUT", "/api/config", {"autonomy": "full"})
            await phone(pw)
        terminal(env)
    finally:
        down(procs)
    print("\nNUMBERS", json.dumps({k: v for k, v in NUM.items() if k != "card"}, indent=1))
    print("FINDINGS", FINDINGS)
    (OUT / "result.json").write_text(json.dumps({"numbers": NUM, "findings": FINDINGS}, indent=1))


if __name__ == "__main__":
    asyncio.run(main())
