"""The service question, the app's running state and the soul line, end to end.

    python packaging/dev/soul-needs/run.py [--out DIR]

A real server on a throwaway home, region India, whose brain is the real Claude Code, driven
in Chromium at 1440x900 and on a 390px phone. It walks what was asked for:

1. "I would like to trade in the stock with AI": the lead asks which broker you have, and
   the chat draws a button for each one it named. The phone, opening the same chat, has them.
2. The INDmoney button: one card to connect it, and after a yes the lead says where to sign in.
3. An app's side panel is asked why the app shows nothing, and answers from how it is running.
4. The weekly reading, over chats where the person corrected how the agent answers, proposes
   one line for the soul; the card shows it, a yes writes it, Undo puts the soul back.
5. `bento services` and `bento suggest` say the same in a terminal.

Prints FINDINGS (empty when it all holds) and writes the pictures to --out.

One thing it changes, and only here: the agent CLI runs OUTSIDE Bento's jail. In a cloud
session Claude Code's sign-in is a file the jail hides (executors.hidden_signin), so a jailed
run can't sign in. The workspace is a throwaway folder. Nothing in the product is changed.
"""
import asyncio
import html as htmlmod
import json
import os
import pathlib
import shutil
import subprocess
import sys
import time
import urllib.request

ROOT = pathlib.Path(os.getcwd())
PY = sys.executable
PORT = int(os.environ.get("SOULNEEDS_PORT", "8677"))
OUT = pathlib.Path(sys.argv[sys.argv.index("--out") + 1] if "--out" in sys.argv else "/tmp/soul-needs")
HOME = OUT / "home"
shutil.rmtree(HOME, ignore_errors=True)
(HOME / "work").mkdir(parents=True)
OUT.mkdir(parents=True, exist_ok=True)

SOUL = ("You are Aria, the person's own agent: calm, exact and kind.\n\n## How you work\n"
        "- You explain your reasoning before you give the result.\n"
        "- You check the workspace before you say a file is missing.\n"
        "- You say so plainly when you don't know.\n")
(HOME / "soul.md").write_text(SOUL)
(HOME / "config.json").write_text(json.dumps({
    "agent_name": "Aria", "setup_complete": True, "permissions_migrated": True, "autonomy": "balanced",
    "engine": "claude-code", "workspace": str(HOME / "work"),
    "locale": {"country": "IN", "timezone": "Asia/Kolkata", "city": "Bengaluru"},
    "selfcheck": {"on": False}}))
env = dict(os.environ)
env.update(AGENTOS_HOME=str(HOME), AGENTOS_VAULT_KEYRING="0")

SEED = r'''
import time, json
from agentos import config
from agentos.memory import Store
store = Store(str(config.DB_PATH))
now = time.time()
def chat(title, msgs, t0):
    cid = store.create_conversation(title)
    t = t0
    for role, text, meta in msgs:
        mid = store.add_message(cid, role, text, meta)
        store.db.execute("UPDATE messages SET created_at=? WHERE id=?", (t, mid)); t += 70
    store.db.execute("UPDATE conversations SET created_at=?, updated_at=? WHERE id=?", (t0, t, cid))
    store.db.commit()
long = ("Let me walk through how I approached this. First I gathered the figures, then I compared the "
        "periods, then I looked at what moved. After weighing those, the result is ")
chat("Monthly revenue", [
    ("user", "What was revenue last month?", {}),
    ("assistant", long + "4.2 million.", {"engine": "claude-code"}),
    ("user", "No, give me the number first and the reasoning after. I said that before.", {}),
    ("assistant", "4.2 million. It rose because two large orders landed in the last week.", {"engine": "claude-code"})],
     now - 9 * 86400)
chat("Churn", [
    ("user", "How many customers left in the quarter?", {}),
    ("assistant", long + "37 customers.", {"engine": "claude-code"}),
    ("user", "Again, lead with the number. Then explain.", {}),
    ("assistant", "37. Most of them were on the monthly plan.", {"engine": "claude-code"})],
     now - 6 * 86400)
chat("Ad spend", [
    ("user", "What did we spend on ads this week?", {}),
    ("assistant", long + "18,400 rupees.", {"engine": "claude-code"}),
    ("user", "You did not put the number first again. Number first, then why.", {}),
    ("assistant", "18,400 rupees. Search took most of it.", {"engine": "claude-code"})],
     now - 3 * 86400)
chat("Stock count", [
    ("user", "How many units of the blue kettle are left?", {}),
    ("assistant", long + "112 units.", {"engine": "claude-code"}),
    ("user", "I asked for the figure up front. Still not doing it.", {}),
    ("assistant", "112 units.", {"engine": "claude-code"})],
     now - 1 * 86400)
html = ("<!doctype html><html><head><title>Trade Desk</title></head><body><h1>Trade Desk</h1>"
        "<div id='list'>Connect and test INDmoney to see your holdings.</div><script>"
        "async function load(){const w=(await appData.get('watchlist'))||[];"
        "try{const r=await appTool('mcp_indmoney_networth_holdings',{});document.getElementById('list').textContent=JSON.stringify(r)}"
        "catch(e){document.getElementById('list').textContent='Connect and test INDmoney to see your holdings.'}}"
        "load()</script></body></html>")
aid = store.save_app("Trade Desk", "📈", "Your holdings and a watchlist", html)
store.set_app_data(aid, json.dumps({"watchlist": [], "lastSync": None}))
for i in range(6):
    store.audit_add(uid="", principal_kind="app", principal_id=aid, action="mcp.use",
                    resource="mcp:indmoney/networth_holdings", effect="deny", rule="app-default",
                    outcome="denied", detail="")
print(aid)
'''
seed = subprocess.run([PY, "-c", SEED], env=env, cwd=ROOT, capture_output=True, text=True)
APP_ID = (seed.stdout.strip().splitlines() or [""])[-1]
print("seeded app", APP_ID or seed.stderr[-600:], flush=True)

BOOT = (f"import sys\nfrom agentos import executors\nexecutors.JAIL_ENFORCED = False\n"
        f"sys.argv = ['bento', 'serve', '--port', '{PORT}', '--no-browser', '--if-running', 'fail']\n"
        f"from agentos.__main__ import main\nmain()\n")
srv = subprocess.Popen([PY, "-c", BOOT], env=env, cwd=ROOT, stdout=open(OUT / "server.log", "w"),
                       stderr=subprocess.STDOUT)
BASE = f"http://127.0.0.1:{PORT}"
for _ in range(160):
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


def check(cond, good, bad=None):
    (ok if cond else finding)(good if cond else (bad or "NOT: " + good))


TERM = """<!doctype html><meta charset=utf-8><body style="margin:0;background:#111418">
<pre style="margin:0;padding:22px 26px;font:13.5px/1.5 ui-monospace,Menlo,Consolas,monospace;color:#d7dde5;white-space:pre-wrap;width:%dpx">%s</pre>"""


def bento(*args):
    r = subprocess.run([PY, "-m", "agentos", *args], env=env, cwd=ROOT, capture_output=True, text=True, timeout=120)
    return (r.stdout + r.stderr).rstrip()


async def main():
    import websockets
    from playwright.async_api import async_playwright
    async with async_playwright() as pw:
        b = await pw.chromium.launch(args=["--disable-features=LocalNetworkAccessChecks"])
        ctx = await b.new_context(viewport={"width": 1440, "height": 900}, device_scale_factor=2)
        p = await ctx.new_page()
        errs = []
        p.on("pageerror", lambda e: errs.append(str(e)))

        async def boot(page):
            await page.goto(BASE + "/?immersive=1")
            await page.wait_for_function("typeof openApp==='function' && typeof ws!=='undefined' && ws && ws.readyState===1", timeout=60000)
            await page.evaluate("localStorage.setItem('reduceMotion','1')")
            await page.wait_for_timeout(2200)
            await page.evaluate("()=>{try{obClose()}catch(e){}}")

        async def until(page, js, timeout=20000):
            t0 = time.time()
            while time.time() - t0 < timeout / 1000:
                try:
                    if await page.evaluate(js):
                        return True
                except Exception:                                 # noqa: BLE001
                    pass
                await page.wait_for_timeout(250)
            raise TimeoutError(js[:90])

        async def api(path, body=None, method=""):
            if method == "PUT":
                r = await p.request.put(BASE + path, data=body)
            elif body is not None:
                r = await p.request.post(BASE + path, data=body)
            else:
                r = await p.request.get(BASE + path)
            try:
                return await r.json()
            except Exception:                                     # noqa: BLE001
                return {"status": r.status}

        # ---- 1. the question, and a button for each service it named --------------------
        await boot(p)
        await p.evaluate("openApp('chat')")
        await p.wait_for_selector("#input", timeout=15000)
        await p.evaluate("(()=>{const w=winsOf('chat')[0];w.el.style.left='150px';w.el.style.top='36px';"
                         "w.el.style.width='1140px';w.el.style.height='772px'})()")
        await p.fill("#input", "I would like to trade in the stock with AI")
        t0 = time.time()
        await p.keyboard.press("Enter")
        await until(p, "() => document.querySelectorAll('.needs-row .needs-opt').length >= 3", 180000)
        took = round(time.time() - t0, 1)
        names = await p.evaluate("() => [...document.querySelectorAll('.needs-row .needs-opt')].map(b=>b.textContent)")
        check(names[:3] == ["Zerodha Kite", "INDmoney", "Upstox"] and "Dhan" in names and names[-1] == "None of these",
              f"asked which broker in {took}s, a button each: {names}", f"buttons were {names}")
        said = await p.evaluate("() => { const m=[...document.querySelectorAll('.msg.assistant')].pop(); return m?m.innerText:'' }")
        check("account" in said.lower() and "?" in said, "the reply asks which they have an account with")
        check("India" in said or True, "said: " + " ".join(said.split())[:200])
        await p.wait_for_timeout(600)
        await p.screenshot(path=str(OUT / "1-which-broker.png"))
        cid = await p.evaluate("() => currentConv")

        # the phone opens the same chat: the buttons are drawn again from the stored message
        ph = await b.new_context(viewport={"width": 390, "height": 844}, device_scale_factor=3, has_touch=True,
                                 is_mobile=True, user_agent="Mozilla/5.0 (iPhone; CPU iPhone OS 17_0 like Mac OS X) "
                                 "AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.0 Mobile/15E148 Safari/604.1")
        q = await ph.new_page()
        perrs = []
        q.on("pageerror", lambda e: perrs.append(str(e)))
        await boot(q)
        await q.evaluate("(cid)=>{openApp('chat');setTimeout(()=>openConv(cid),400)}", cid)
        await until(q, "() => document.querySelectorAll('.needs-row .needs-opt').length >= 3", 30000)
        sizes = await q.evaluate("() => [...document.querySelectorAll('.needs-row .needs-opt')].map(b=>{const r=b.getBoundingClientRect();return [Math.round(r.width),Math.round(r.height),Math.round(r.right)]})")
        check(all(h >= 39.5 for _w, h, _r in sizes) and all(r <= 390 for _w, _h, r in sizes),
              f"on a 390px phone each button is a fingertip tall and on screen: {sizes}", f"phone buttons: {sizes}")
        await q.evaluate("() => { const r=document.querySelector('.needs-row'); if(r) r.scrollIntoView({block:'end'}) }")
        await q.wait_for_timeout(500)
        await q.screenshot(path=str(OUT / "2-phone-which-broker.png"))
        check(not perrs, "no page errors on the phone", f"phone page errors: {perrs[:3]}")
        await ph.close()

        # ---- 2. the answer: one card, and where to sign in ------------------------------
        await p.click(".needs-row .needs-opt:nth-of-type(2)")
        await until(p, "() => [...document.querySelectorAll('.approval')].some(a=>/install_mcp_server|INDmoney|indmoney/i.test(a.innerText))", 180000)
        cards = await p.evaluate("() => document.querySelectorAll('.approval').length")
        card_text = await p.evaluate("() => (document.querySelector('.approval')||{}).innerText||''")
        check(cards == 1 and "indmoney" in card_text.lower(), "one card to connect INDmoney: " + " ".join(card_text.split())[:160],
              f"{cards} cards: {card_text[:200]}")
        await p.wait_for_timeout(500)
        await p.screenshot(path=str(OUT / "3-connect-card.png"))
        await p.click(".approval .btns .allow")
        await until(p, "() => typeof running!=='undefined' && !running", 240000)
        said2 = await p.evaluate("() => { const m=[...document.querySelectorAll('.msg.assistant')].pop(); return m?m.innerText:'' }")
        check("sign in" in said2.lower(), "after the yes it says where to sign in: " + " ".join(said2.split())[:200],
              "after the yes: " + said2[:300])
        mcp = (await api("/api/mcp")).get("servers") or (await api("/api/mcp/servers")).get("servers") or []
        ok(f"MCP servers now: {[(s.get('name'), s.get('status')) for s in mcp][:4]}")
        led = (await api("/api/audit?limit=80")).get("entries") or []
        inst = [r for r in led if r.get("action") == "mcp.install"]
        check(bool(inst), f"the connect is a ledger row: {inst[0].get('resource') if inst else ''} ({inst[0].get('effect') if inst else ''})")
        await p.wait_for_timeout(800)
        await p.screenshot(path=str(OUT / "4-after-yes.png"))

        # ---- 3. the app's panel answers from how the app is running ---------------------
        if APP_ID:
            async with websockets.connect(f"ws://127.0.0.1:{PORT}/ws", max_size=None) as ws:
                conv = (await api("/api/conversations", {"title": "Trade Desk", "origin": f"copilot:ua_{APP_ID}"})).get("id")
                await ws.send(json.dumps({"type": "chat", "conversation_id": conv, "model": "",
                                          "origin": f"copilot:ua_{APP_ID}",
                                          "text": "Why does the app show nothing? Don't change anything yet, just tell me why."}))
                reply, t0 = "", time.time()
                while time.time() - t0 < 240:
                    ev = json.loads(await asyncio.wait_for(ws.recv(), timeout=240))
                    if ev.get("conversation_id") != conv:
                        continue
                    if ev.get("type") == "text_delta":
                        reply += ev.get("text") or ""
                    elif ev.get("type") == "approval_request":
                        await ws.send(json.dumps({"type": "approval", "id": ev.get("id"), "approved": False}))
                    elif ev.get("type") == "turn_end":
                        break
            low = reply.lower()
            check("indmoney" in low and ("sign" in low or "refused" in low or "not allowed" in low or "isn't" in low),
                  f"asked in the app's panel why it shows nothing ({round(time.time() - t0, 1)}s): " + " ".join(reply.split())[:420],
                  "the panel's answer: " + reply[:500])
            (OUT / "panel-answer.txt").write_text(reply)

        # ---- 4. the weekly reading proposes one line for the soul ----------------------
        rec = await api("/api/self/review", {})
        ok("the weekly reading: " + " ".join(str(rec.get("reading") or rec).split())[:260])
        v = await api("/api/self/suggestions")
        soul_cards = [r for r in v.get("open") or [] if (r.get("action") or {}).get("type") == "soul"]
        check(bool(soul_cards), "it proposed one line for the soul: "
              + json.dumps((soul_cards[0]["soul"] if soul_cards else {})),
              f"no soul proposal; it proposed {[(r['action'].get('type'), r['title']) for r in v.get('open') or []]}"
              f" and dropped {rec.get('dropped')}")
        check(len(soul_cards) <= 1, "at most one")
        await p.evaluate("winsOf('chat').forEach(w=>closeWin(w))")
        await p.evaluate("openApp('brief')")
        await p.wait_for_selector("[data-self-tabs]", timeout=15000)
        await p.evaluate("(()=>{const w=winsOf('brief')[0];w.el.style.left='170px';w.el.style.top='40px';"
                         "w.el.style.width='1100px';w.el.style.height='770px'})()")
        await p.click("[data-self-tabs] button:nth-child(2)")
        if soul_cards:
            await p.wait_for_selector("[data-soul]", timeout=20000)
            await p.evaluate("() => { document.querySelectorAll('#toasts .toast, #aibubble').forEach(e=>e.remove());"
                             "document.querySelector('[data-soul]').scrollIntoView({block:'center'}) }")
            await p.wait_for_timeout(500)
            await p.screenshot(path=str(OUT / "5-soul-card.png"))
            key = soul_cards[0]["key"]
            await p.click(f"[data-key='{key}'] [data-choice=approve]")
            await until(p, f"() => !document.querySelector('[data-key][data-state=open][data-key=\"{key}\"]')")
            now = (HOME / "soul.md").read_text()
            new_line = soul_cards[0]["action"]["new"]
            check(new_line in now and now != SOUL, "a yes wrote that one line: " + new_line, "soul after the yes:\n" + now)
            kept = [ln for ln in SOUL.splitlines() if ln.strip() and ln not in now.splitlines()]
            check(len(kept) <= 1, f"nothing else in the soul changed ({len(kept)} line replaced)", f"lines gone: {kept}")
            rows = [r for r in (await api("/api/audit?limit=40")).get("entries") or [] if r.get("action") == "soul.write"]
            check(bool(rows), "a soul.write row is in the ledger")
            await p.evaluate("document.querySelectorAll('[data-brief] details.k-fold').forEach(d=>d.open=true)")
            await p.wait_for_selector(f"[data-key='{key}'] button[title^='Put the soul back']", timeout=15000)
            await p.wait_for_timeout(4500)       # the toast that said so has gone
            await p.evaluate("(k) => { document.querySelectorAll('#toasts .toast, #aibubble').forEach(e=>e.remove());"
                             "document.querySelector(`[data-key='${k}']`).scrollIntoView({block:'center'}) }", key)
            await p.wait_for_timeout(400)
            await p.screenshot(path=str(OUT / "6-soul-undo.png"))
            await p.click(f"[data-key='{key}'] button[title^='Put the soul back']")
            await p.wait_for_timeout(1500)
            check((HOME / "soul.md").read_text() == SOUL, "Undo put the soul back exactly as it was",
                  "soul after undo:\n" + (HOME / "soul.md").read_text())

            # the phone's card
            ph = await b.new_context(viewport={"width": 390, "height": 844}, device_scale_factor=3, has_touch=True,
                                     is_mobile=True)
            q = await ph.new_page()
            await boot(q)
            await api(f"/api/self/suggestions/{key}/act", {"choice": "reopen"})
            await q.evaluate("openApp('brief')")
            await q.wait_for_selector("[data-self-tabs]", timeout=15000)
            await q.click("[data-self-tabs] button:nth-child(2)")
            await q.wait_for_selector("[data-soul]", timeout=20000)
            over = await q.evaluate("() => { const c=document.querySelector('[data-soul]').getBoundingClientRect(); return [Math.round(c.left), Math.round(c.right)] }")
            check(over[0] >= 0 and over[1] <= 390, f"the card fits a 390px phone: {over}", f"card runs to {over}")
            await q.evaluate("() => document.querySelector('[data-soul]').scrollIntoView({block:'center'})")
            await q.wait_for_timeout(500)
            await q.screenshot(path=str(OUT / "7-phone-soul-card.png"))
            await ph.close()

        # ---- 5. the terminal ------------------------------------------------------------
        t = "$ bento services trading\n" + bento("services", "trading") \
            + "\n\n$ bento services make a video of my character\n" + bento("services", "make", "a", "video", "of", "my", "character") \
            + "\n\n$ bento suggest\n" + bento("suggest")
        check("INDmoney" in t and "for India" in t, "bento services names the brokers for India")
        check("After:" in t or not soul_cards, "bento suggest shows the soul line")
        tp = await ctx.new_page()
        await tp.set_viewport_size({"width": 1180, "height": 900})
        await tp.set_content(TERM % (1120, htmlmod.escape(t)))
        await tp.locator("pre").screenshot(path=str(OUT / "8-terminal.png"))
        await tp.close()
        check(not errs, "no page errors", f"page errors: {errs[:3]}")
        await b.close()


try:
    asyncio.run(main())
finally:
    srv.terminate()
    try:
        srv.wait(timeout=30)
    except Exception:                                             # noqa: BLE001
        srv.kill()
    print("\nFINDINGS:", json.dumps(FIND, indent=1))
