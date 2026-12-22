"""Every tab of the Store, App Studio, Chat, Settings and the Brief, photographed and measured.

    python packaging/dev/kit-screens/shots.py OUT [--only store,brief,press] [--size desk|phone]

A real `bento serve` on a throwaway home with five apps, a company, a Brief with work in it and a chat,
against the stand-in registry (registry-reel/hub.py). Run it from a frozen copy. It prints FINDINGS: a
control under 44px on a phone, one over another, anything wider than the screen, an error on the page.
Two sizes run side by side in two processes, so a whole look is about a minute."""
import json
import os
import shutil
import subprocess
import sys
import time
import urllib.request
from pathlib import Path

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[3]
OUT = Path(sys.argv[1]).resolve()
opt = lambda k, d="": sys.argv[sys.argv.index(k) + 1] if k in sys.argv else d          # noqa: E731
ONLY, SIZE, PORT = [x for x in opt("--only").split(",") if x], opt("--size"), int(os.environ.get("KIT_PORT", "8791"))
FIND = []

SEED = r'''
import json, os, time
from pathlib import Path
from agentos import config, sampleapps, company
from agentos.memory import Store
root = Path(os.environ["TREE"]); st = Store(); cfg = config.load_config()
for d in sorted((root / "registry/apps").iterdir()):
    for f in d.glob("*.json"):
        p = json.loads(f.read_text())
        if p.get("html"):
            st.save_app(p.get("name") or d.name, p.get("icon") or "◧", p.get("description") or "", p["html"])
day = time.strftime("%Y-%m-%d")
B = lambda m, k, **f: st.brief_upsert(day, m, k, f)
B("inbox-triage", "a", kind="needs_you", title="Reply to Dana about the June delivery", body="She asks whether 40 boxes can go out by Friday. The stock sheet says 52.", who="Dana", due="today", draft="Hi Dana, yes, 40 boxes can go out on Friday. I'll send the tracking number that morning.")
B("price-watch", "b", kind="decide", title="Raise the monthly box from 900 to 990?", body="Paper went up by 6 percent, so each box now leaves 126 instead of 180. Two rivals charge 950 and 1,050.", options=["Raise it", "Keep 900", "Raise it for new customers"])
B("price-watch", "b2", kind="fyi", title="A second shop asked for a price list", body="Paper Lane in Pune. Nothing was promised.")
B("page-watch", "c", kind="fyi", title="A rival changed their pricing page", body="The Team plan went from $12 to $15 a seat.")
B("morning-brief", "d", kind="done", title="Sent the weekly numbers to Bo", body="Sales were up 8 percent.")
c = st.create_conversation("Prices for the notebook box")
st.add_message(c, "user", "What should the notebook box cost?")
st.add_message(c, "assistant", "**900 rupees a month** works.\n\n- Paper and binding: 310\n- Packing and delivery: 140\n- The shop keeps 30 percent: 270\n\nThat leaves 180 for you on each box.\n\n| Price | You keep |\n|---|---|\n| 800 | 110 |\n| 900 | 180 |\n| 1,000 | 250 |")
st.create_conversation("Holiday reading list"); st.create_conversation("Kitchen quotes")
'''


def http(base, path, body=None, method=None):
    r = urllib.request.Request(base + path, data=None if body is None else json.dumps(body).encode(), method=method or ("GET" if body is None else "POST"),
                               headers={"Content-Type": "application/json", "Origin": base})
    return json.loads(urllib.request.urlopen(r, timeout=30).read() or b"{}")


SETTABS = "[...document.querySelectorAll('.prefs-side button[data-t]')].map(b=>b.dataset.t)"
SCREENS = [("store-" + t, f"()=>{{STORE_TAB='{t}';openApp('store');refreshApp('store')}}", "store") for t in
           ("apps", "discover", "registry", "extensions", "skills", "import", "build")]
SCREENS += [("studio-home", "()=>{openApp('studio');studioGoHome()}", "studio"), ("studio-app", "()=>{openApp('studio');studioSelect(APPS_ONE)}", "studio")]
SCREENS += [("chat", "()=>{openApp('chat');openConv(CHAT_ONE)}", "chat"), ("chat-new", "()=>{openApp('chat');newChat()}", "chat")]
SCREENS += [("brief-" + t, f"()=>{{openApp('brief');try{{briefTab('{t}')}}catch(e){{}}}}", "brief") for t in ("today",)]

MEASURE = """(phone)=>{const w=[...WM.wins.values()].filter(x=>!x.minimized).pop();if(!w)return['no window'];const root=w.el.querySelector('.wbody')||w.el,out=[];
 const vis=e=>{const r=e.getBoundingClientRect();return r.width>1&&r.height>1&&getComputedStyle(e).visibility!=='hidden'&&!e.closest('.av-app,iframe')};
 const c=[...root.querySelectorAll('button,select,input:not([type=checkbox]):not([type=radio]):not([type=range]):not([type=file]):not([type=color]),textarea,a.k-btn')].filter(vis);
 const n=e=>(e.textContent||e.placeholder||e.title||e.id||e.className||'?').trim().slice(0,24)+' .'+String(e.className).split(' ')[0];
 if(phone)c.forEach(e=>{const r=e.getBoundingClientRect();if(r.height<43.5&&!e.closest('p,.k-p'))out.push('small '+Math.round(r.height)+' '+n(e))});
 for(let i=0;i<c.length;i++)for(let j=i+1;j<Math.min(c.length,i+14);j++){const a=c[i].getBoundingClientRect(),b=c[j].getBoundingClientRect();if(c[i].contains(c[j])||c[j].contains(c[i]))continue;
   if(c[i].closest('#composer')||c[j].closest('#composer'))continue;   // the message box holds its own buttons, and the talk scrolls under it
  
   const x=Math.min(a.right,b.right)-Math.max(a.left,b.left),y=Math.min(a.bottom,b.bottom)-Math.max(a.top,b.top);if(x>3&&y>3&&a.top<innerHeight&&a.bottom>0&&b.top<innerHeight){const m=document.elementFromPoint((Math.max(a.left,b.left)+Math.min(a.right,b.right))/2,(Math.max(a.top,b.top)+Math.min(a.bottom,b.bottom))/2);if(m&&(c[i].contains(m)||c[j].contains(m)))out.push('over '+n(c[i])+' / '+n(c[j]))}}
 root.querySelectorAll('*').forEach(e=>{if(!vis(e))return;const r=e.getBoundingClientRect();if(r.right>innerWidth+2){let p=e.parentElement;while(p&&p!==document.body){const o=getComputedStyle(p).overflowX;if(o==='auto'||o==='scroll'||o==='hidden'||o==='clip')break;p=p.parentElement}if(!p||p===document.body)out.push('wide '+n(e))}});
 return [...new Set(out)].slice(0,9)}"""


def press(p, base, size):
    """The rebuilt screens, used: each step reads the change back from the server or the page."""
    def ok(cond, words):
        print(f"  {size} {'ok  ' if cond else 'FAIL'} {words}", flush=True)
        if not cond:
            FIND.append(f"{size} press: {words}")

    def until(js, t=9000):
        try:
            p.wait_for_function(js, timeout=t)
            return True
        except Exception:                                     # noqa: BLE001
            return False
    names = lambda: {a["name"] for a in (lambda r: r if isinstance(r, list) else r["apps"])(http(base, "/api/apps"))}      # noqa: E731
    fresh = "() => { [...WM.wins.values()].forEach(w => closeWin(w)) }"
    # the Store: a starter app, a repository tab with a package, a search
    p.evaluate(fresh)
    p.evaluate("()=>{STORE_TAB='apps';openApp('store')}")
    p.click("[data-store=apps] .k-card:has-text('Calculator') button")
    ok(until("()=>[...document.querySelectorAll('[data-store=apps] .k-card')].some(c=>/Calculator/.test(c.textContent)&&/Added/.test(c.textContent))") and "Calculator" in names(), "Get adds a starter app and the card says Added")
    p.click("[data-store] .k-tab:has-text('Add your own')")
    p.wait_for_selector("[data-store=import] input[type=file]")
    pkg = next((ROOT / "registry/apps/kanban-board").glob("*.json"))
    p.set_input_files("[data-store=import] input[type=file]", str(pkg))
    p.click("[data-store=import] .k-card:has(input[type=file]) button")
    ok(until("()=>/Kanban/i.test((document.querySelector('.consent-box')||{}).textContent||'')"), "a package file opens the consent screen")
    p.screenshot(path=str(OUT / size / "consent.png"))
    p.click(".consent-box .c-cancel")
    p.evaluate("()=>storeSetTab('discover')")                 # an old tab id still lands
    p.wait_for_selector("#disc-q")
    p.fill("#disc-q", "weather")
    ok(until("()=>{const k=document.querySelector('[data-known]'),f=document.querySelector('[data-found]');return k&&k.hidden&&f&&!f.hidden&&f.textContent.length>5}"), "a search hides the known connectors and says what it found")
    p.fill("#disc-q", "")
    ok(until("()=>!document.querySelector('[data-known]').hidden"), "clearing it brings them back")
    # the Brief: decide, then done
    p.evaluate(fresh)
    p.evaluate("()=>{BRIEF.tab='today';BRIEF.i=0;openApp('brief')}")
    p.wait_for_selector("[data-brief=today] [data-item]")
    if size == "phone":
        p.click("[data-brief] button:has-text('Next')")
        p.wait_for_timeout(500)
    p.click("[data-item] button:has-text('Raise it for new customers')")
    ok(until("()=>/You chose: Raise it for new customers/.test(document.querySelector('[data-brief]').textContent)"), "a decision is kept on its card")
    if size == "phone":
        p.evaluate("()=>{BRIEF.i=0;refreshApp('brief')}")
        p.wait_for_timeout(500)
    p.click("[data-item]:has-text('Reply to Dana') button:text-is('Done')")
    ok(until("()=>/handled/.test(document.querySelector('[data-brief] .k-fold:last-of-type summary').textContent)"), "Done moves the item under handled")
    st = {i["title"]: i["state"] for i in http(base, "/api/brief")["items"]}
    ok(st.get("Reply to Dana about the June delivery") == "done", "and the server says done")
    p.click("[data-brief] .k-card.sunk button")
    p.fill(".k-sheet .k-in", "08:15")
    p.click(".k-sheet button:has-text('Save')")
    ok(until("()=>/08:15/.test(document.querySelector('[data-brief]').textContent)"), "the times are saved from their sheet")
    # App Studio: what is typed survives a repaint, a card opens the editor
    p.evaluate(fresh)
    p.evaluate("()=>{STUDIO.sel='';STUDIO.home=true;openApp('studio')}")
    p.fill("#st-home-in", "a tea timer")
    p.evaluate("()=>refreshApp('studio')")
    p.wait_for_timeout(700)
    ok(p.input_value("#st-home-in") == "a tea timer", "a repaint keeps what was typed")
    p.click("[data-apps] .k-card button:text-is('Edit')")
    ok(until("()=>!!document.querySelector('.ide-ta')"), "Edit opens the app in the editor")


def shoot(size):
    """One size: its own server, home and browser."""
    phone, out = size == "phone", OUT / size
    shutil.rmtree(out, ignore_errors=True)
    out.mkdir(parents=True)
    port, home = PORT + (3 if phone else 0), out / "home"
    home.mkdir()
    base, hub = f"http://127.0.0.1:{port}", port + 1
    (home / "config.json").write_text(json.dumps({"port": port, "setup_complete": True, "workspace": str(home / "work"), "agent_name": "Bento", "update_check": False,
                                                  "voice": {"tts": False}, "usage": {"skip": True}}))
    env = {**os.environ, "AGENTOS_HOME": str(home), "AGENTOS_VAULT_KEYRING": "0", "AGENTOS_NO_ACCOUNT_STEP": "1", "TREE": str(ROOT), "AGENTOS_REGISTRY_BASE": f"http://127.0.0.1:{hub}",
           "AGENTOS_BROWSER_DIR": str(home / "br")}
    subprocess.run([sys.executable, "-c", SEED], env=env, cwd=ROOT, check=True)
    procs = [subprocess.Popen([sys.executable, str(ROOT / "packaging/dev/registry-reel/hub.py"), str(hub)], cwd=ROOT, env=env, stdout=open(out / "hub.log", "w"), stderr=subprocess.STDOUT),
             subprocess.Popen([sys.executable, "-m", "agentos", "serve", "--port", str(port), "--no-browser", "--if-running", "fail"], cwd=ROOT, env=env, stdout=open(out / "server.log", "w"), stderr=subprocess.STDOUT)]
    try:
        for _ in range(200):
            try:
                http(base, "/api/platform")
                break
            except Exception:                                 # noqa: BLE001
                time.sleep(.2)
        try:
            http(base, "/api/company/apply", {"plan": {"name": "Paper & Co", "about": "Handmade notebooks", "departments": [
                {"name": "Sales", "people": [{"name": "sam", "title": "Head of sales", "soul": "You sell.", "head": True}]},
                {"name": "Support", "people": [{"name": "sue", "title": "Support lead", "soul": "You help.", "head": True}]}]}})
        except Exception as e:                                # noqa: BLE001
            print("company:", e)
        apps = http(base, "/api/apps")
        apps = apps if isinstance(apps, list) else apps.get("apps", [])
        convs = http(base, "/api/conversations")
        convs = convs if isinstance(convs, list) else convs["conversations"]
        one = next((c["id"] for c in convs if c["title"].startswith("Prices")), "")
        with sync_playwright() as pw:
            b = pw.chromium.launch()
            ctx = b.new_context(viewport={"width": 390, "height": 844} if phone else {"width": 1440, "height": 900}, device_scale_factor=2, has_touch=phone, is_mobile=phone, reduced_motion="reduce")
            p = ctx.new_page()
            p.set_default_timeout(6000)
            errs = []
            p.on("pageerror", lambda e: errs.append(str(e)[:160]))
            p.add_init_script("try{localStorage.setItem('immersive.scene','plain');localStorage.setItem('immersive.town','1')}catch(e){}")
            p.goto(base)
            p.wait_for_function("() => typeof openApp === 'function' && typeof WM !== 'undefined'")
            p.wait_for_timeout(1500)
            p.evaluate("() => { try { obClose() } catch (e) {} obShow = async () => {}; const w = document.getElementById('ob-wiz'); if (w) w.remove() }")
            p.evaluate("([a,c]) => { window.APPS_ONE = a; window.CHAT_ONE = c }", [apps[0]["id"] if apps else "", one])
            jobs = list(SCREENS)
            if not ONLY or any(o.startswith("settings") for o in ONLY):
                p.evaluate("() => openApp('settings')")
                p.wait_for_selector(".prefs-side button[data-t]", timeout=15000, state="attached")
                tabs = p.evaluate(SETTABS)
                jobs += [("settings-" + t, f"()=>{{openApp('settings');setTimeout(()=>settingsGo('{t}'),200)}}", "settings") for t in tabs]
            for name, go, app in jobs:
                if ONLY and not any(name.startswith(o) for o in ONLY):
                    continue
                try:
                    p.evaluate("(a) => { [...WM.wins.values()].filter(w => (w.id || w.key || w.app) !== a && !String(w.key || '').startsWith(a)).forEach(w => closeWin(w)) }", app)
                    p.evaluate(go)
                    p.evaluate("() => { const w = [...WM.wins.values()].pop(); if (w && !w.max && !document.body.classList.contains('phone')) toggleMax(w) }")
                except Exception as e:                        # noqa: BLE001
                    FIND.append(f"{size} {name}: {str(e)[:140]}")
                p.wait_for_timeout(1300)
                p.screenshot(path=str(out / f"{name}.png"))
                got = p.evaluate(MEASURE, phone)
                if got:
                    FIND.append(f"{size} {name}: " + "; ".join(got))
            if not ONLY or "press" in ONLY:
                try:
                    press(p, base, size)
                except Exception as e:                        # noqa: BLE001
                    p.screenshot(path=str(out / "press-failed.png"))
                    FIND.append(f"{size} press: {str(e)[:200]}")
            FIND.extend(f"{size} page error: {e}" for e in dict.fromkeys(errs))
            b.close()
    finally:
        for x in procs:
            x.terminate()
        for x in procs:
            x.wait(20)


if SIZE:
    shoot(SIZE)
    (OUT / f"{SIZE}.json").write_text(json.dumps(FIND))
else:
    OUT.mkdir(parents=True, exist_ok=True)
    kids = [subprocess.Popen([sys.executable, __file__, str(OUT), "--size", s] + (["--only", ",".join(ONLY)] if ONLY else [])) for s in ("desk", "phone")]
    bad = [k.wait() for k in kids]
    FIND = [x for s in ("desk", "phone") if (OUT / f"{s}.json").exists() for x in json.loads((OUT / f"{s}.json").read_text())]
    print("\n".join(FIND))
    print("FINDINGS", len(FIND), "" if not any(bad) else f"(exit {bad})")
