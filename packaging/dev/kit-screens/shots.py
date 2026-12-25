"""Every tab of the Store, App Studio, Chat, Settings and the Brief, photographed and measured.

    python packaging/dev/kit-screens/shots.py OUT [--only store,brief,press] [--size desk|phone]

A real `bento serve` on a throwaway home with five apps, a company, a Brief with work in it and a chat,
against the stand-in registry (registry-reel/hub.py). Run it from a frozen copy. It prints FINDINGS: a
control under 44px on a phone, one over another, anything wider than the screen, an error on the page.
Two sizes run side by side in two processes, so a whole look is about a minute."""
import contextlib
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
st.add_message(c, "user", "Look at what the other shops charge and tell me if 900 still holds.")
st.add_message(c, "assistant", "## 900 still holds\n\nThree shops sell a monthly paper box. You're in the middle, and yours is the only one with a pen in it.\n\n1. **Corner Shop** went up to 950 in March.\n2. **Paper Lane** stays at 880, with no refill.\n3. **Inkwell** asks 1,050 and ships every six weeks.\n\n### If you want to move\n\nRaise it to 950 for new customers only. At your numbers that is about 2,000 a month more by June.\n\n> Paper went up by 6 percent this week, so each box now leaves 126 instead of 180.",
               meta={"steps": [{"type": "tool", "name": "web_search", "args": {"query": "monthly notebook box price India"}, "ok": True, "output": "3 shops"}, {"type": "tool", "name": "fetch_url", "args": {"url": "https://paperlane.example/box"}, "ok": True, "output": "880 a month"},
                               {"type": "tool", "name": "read_file", "args": {"path": "prices.csv"}, "ok": True, "output": "small 600"}, {"type": "tool", "name": "run_python", "args": {"code": "126*40"}, "ok": True, "output": "5040"}]})
st.create_conversation("Holiday reading list"); st.create_conversation("Kitchen quotes")
# what a few weeks of use leaves behind: goals, a project, things it knows, files, runs and what they cost
import datetime as dt, random, zlib, struct
from agentos import fabric, goals, pursuit, projects, usage
fabric.seed_builtins(cfg, st)
on = lambda n: (dt.date.today() + dt.timedelta(days=n)).isoformat()
g = goals.create(cfg, st, "Run a half marathon", target="21.1 km without walking", due=on(80), unit="km", from_n=0, to_n=21.1, company="none",
                 plan=[{"title": "Run 3 km, easy", "due": on(-2)}, {"title": "Run 4 km, easy", "due": on(0)}, {"title": "Long run, 7 km", "due": on(3)}])["goal"]
goals.set_progress(st, g["id"], 5)
c2 = goals.create(cfg, st, "Ten paying customers", target="Ten people paying each month", due=on(98), unit="customers", from_n=0, to_n=10, company="none",
                  plan=[{"title": "Write to twenty people who asked", "due": on(2)}])["goal"]
goals.set_progress(st, c2["id"], 2)
m = pursuit.create(cfg, st, {"title": "Fill the pottery class", "target": "40 people booked", "unit": "places", "from_n": 0, "to_n": 40, "due": on(37), "company": "none"})
pursuit.set_state(st, m["id"], "paused"); st.db.execute("UPDATE pursuits SET now_n=19 WHERE id=?", (m["id"],))
goals.file_due(st)
projects.create(cfg, st, {"name": "Tea shop site", "kind": "landing", "brief": "A one page site for a tea shop in Pune, with a waitlist."})
for x in ("Sells handmade notebooks under the name Paper & Co.", "Prefers short answers with the number first.", "Lives in Pune and works from home on Fridays.",
          "Ships every Thursday; the courier comes at four.", "Is training for a first half marathon.", "Doesn't want calls before ten."):
    st.add_memory(x, source="auto")
for a, r, b, ta, tb in (("Paper & Co", "sells", "Notebook box", "company", "product"), ("Dana", "buys from", "Paper & Co", "person", "company"), ("Notebook box", "costs", "900 rupees", "product", "price"),
                        ("Asha", "prints for", "Paper & Co", "person", "company"), ("Dana", "runs", "Corner Shop", "person", "company"), ("Corner Shop", "is in", "Pune", "company", "place"), ("Asha", "is in", "Mumbai", "person", "place")):
    st.kg_add(a, r, b, ta, tb, source="ui")
work = Path(cfg["workspace"]); (work / "notes").mkdir(parents=True, exist_ok=True); (work / "photos").mkdir(exist_ok=True)
(work / "notes/courier.md").write_text("# Courier\n\nPick up is **Thursday at four**. Labels go on the short side.\n")
(work / "prices.csv").write_text("box,price,cost\nsmall,600,410\nmonthly,900,720\nyear,9900,7800\n")
def png(path, w, h, f):
    raw = b"".join(b"\0" + b"".join(bytes(f(x / w, y / h)) for x in range(w)) for y in range(h)); ch = lambda t, d: struct.pack(">I", len(d)) + t + d + struct.pack(">I", zlib.crc32(t + d))
    path.write_bytes(b"\x89PNG\r\n\x1a\n" + ch(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 2, 0, 0, 0)) + ch(b"IDAT", zlib.compress(raw)) + ch(b"IEND", b""))
png(work / "photos/shelf.png", 240, 160, lambda x, y: (150 + int(60 * y), 96 + int(40 * y), 60) if (x * 9) % 1 < .8 and y > .25 else (238, 228, 208))
png(work / "photos/evening.png", 240, 160, lambda x, y: (250 - int(90 * y), 170 - int(90 * y), 110 + int(30 * x)))
try:                                                       # two real files, through the tool an agent uses
    import asyncio
    from agentos.tools import Toolbox
    tb = Toolbox(cfg, st)
    say = [asyncio.run(tb.make_document(title="Proposal for Corner Shop", body="## What we send\n\nForty notebook boxes, packed by Thursday.\n\n## What it costs\n\n| Box | Each |\n|---|---|\n| Monthly | 900 |\n| Year | 9,900 |", by="Paper & Co")),
           asyncio.run(tb.make_deck(title="Paper & Co, spring", slides=[{"title": "Forty boxes a month", "points": ["Two shops reorder", "The year box sells best in March"]}]))]
    [print(x[:200]) for x in say if x.startswith("[error")]
except Exception as e:
    print("maker:", repr(e)[:300])
# two companies: the open one with its people and a week of work, one kept from an industry pack
from agentos import company, industries
co = {"company": {"name": "Paper & Co", "about": "Notebook boxes by post, once a month.", "objective": "Forty boxes a month by March."}, "departments": [
    {"name": "Sales", "about": "Finds shops and answers them", "color": "sky", "people": [{"name": "maya", "title": "Head of sales", "head": True, "soul": "You find shops that would sell the box."}, {"name": "omar", "title": "Writes to shops", "soul": "You write short, friendly notes."}]},
    {"name": "Studio", "about": "Designs what goes in the box", "color": "rose", "people": [{"name": "ivy", "title": "Designer", "head": True, "soul": "You design paper things."}, {"name": "quill", "title": "Copy", "soul": "You write the card inside."}, {"name": "tess", "title": "Photos", "soul": "You plan the pictures."}]},
    {"name": "Money", "about": "Costs, prices and invoices", "color": "lime", "people": [{"name": "noor", "title": "Keeps the books", "head": True, "soul": "You keep the books."}]}]}
names = [t["name"] for t in __import__("agentos.tools", fromlist=["TOOL_SCHEMAS"]).TOOL_SCHEMAS]
industries.install(cfg, st, "restaurant", "Corner Kitchen", tools=names)
company.create(cfg, st, "Paper & Co", co["company"]["about"], co["company"]["objective"])
print("plan:", company.normalize(co, names)[1] or "whole")
company.apply(cfg, st, company.normalize(co, names)[0], {"mail": False, "calendar": False}, talk=False)
config.save_config(cfg)
def ran(who, task, said, ago, status="ok"):
    rid = st.fabric_run_start("delegate", who, task, origin_surface="gui")
    st.db.execute("UPDATE fabric_runs SET status=?, output=?, started_at=?, finished_at=? WHERE id=?", (status, said, time.time() - ago - 240, None if status == "running" else time.time() - ago, rid))
ran("omar", "Write to the three shops that asked in October", "Three notes sent for your yes. Paper Lane asked for photos.", 7200)
ran("noor", "What does each box cost since the paper went up?", "774 a box, up from 720. The year box still leaves 2,000.", 90000)
ran("tess", "Plan six pictures of the winter box", "", -200, "running")
rnd, now = random.Random(4), time.time()
for d in range(28):
    for _ in range(rnd.randint(1, 5)):
        usage.record(st, cfg, rnd.choice(["claude-code/opus", "claude-code/opus", "google/gemini-flash", "ollama/qwen3:8b"]), {"input": rnd.randint(2000, 26000), "output": rnd.randint(200, 2600)}, surface=rnd.choice(["gui", "task", "telegram"]), cost_usd=round(rnd.random() * .3, 4))
        st.db.execute("UPDATE usage SET ts=? WHERE rowid=(SELECT max(rowid) FROM usage)", (now - d * 86400 - rnd.randint(0, 30000),))
st.db.commit()
'''

# what a few days of work leave in the diary and on the timeline: a turn and its steps, two agents at once, a yes, two failures, pictures made
SEED += r'''
def L(ago, kind, msg, meta=None, cid=""):
    st.log(kind, msg, meta or {}, conversation_id=cid)
    st.db.execute("UPDATE logs SET created_at=? WHERE rowid=(SELECT max(rowid) FROM logs)", (now - ago * 60,))
def T(ago, tool, who="user", ok=True, **a):
    L(ago, "tool", tool, {"args": a, "ok": ok, "level": "safe", "principal": who, "decision": "default"}, c)
R = "subagent:researcher"
day0 = min(180.0, (now - time.mktime(time.localtime(now)[:3] + (0, 0, 0, 0, 0, -1))) / 60 - 30)   # inside today, whatever the hour
F = max(.05, day0 / 180)
for off, f in ((0, F), (1440 + 60, 1.0), (4 * 1440 + 200, 1.0)):
    q = lambda m: off + m * f                                                                     # noqa: E731
    L(q(150), "turn", "What do the two shops near us charge for a monthly notebook box?", {"conversation_id": c, "model": "claude-code", "steps": 6, "in": 41200, "out": 1310}, c)
    T(q(149), "recall", query="notebook box price"); T(q(148), "read_file", path="prices.csv"); T(q(147), "delegate", subagent="researcher", task="Find what Paper Lane and Inkwell charge")
    T(q(146), "fetch_url", R, url="https://paperlane.example/boxes"); T(q(145), "fetch_url", R, url="https://inkwell.example/prices"); T(q(144), "fetch_url", R, ok=off == 0, url="https://inkwell.example/subscribe")
    L(q(143), "policy", "ask: subagent:researcher → fs.write fs:notes/rivals.md", {"principal": R, "action": "fs.write", "resource": "fs:notes/rivals.md", "effect": "ask", "rule": "default", "reason": "Writes to notes/rivals.md.", "tool": "write_file", "approved": True, "surface": "gui"}, c)
    T(q(142), "write_file", R, path="notes/rivals.md"); T(q(140), "show_scene", kind="table"); T(q(139), "remember", content="Paper Lane charges 950")
    L(q(130), "memory", "auto-extracted: 2 user, 1 session, 3 facts", {"conversation_id": c, "model": "claude-code"}, c)
    L(q(90), "telegram", "→ sent: Good morning Asha. Two things need you today.")
    if off != 1500:
        L(q(60), "error", "knowledge extraction failed: ConnectError: [Errno 111] Connection refused")
        L(q(30), "error", "flow 'price-watch': delivery to telegram failed: the bot isn't paired")
    L(q(20), "mcp", "MCP 'supabase' connected (5 tools)")
for ago, kind, ref, status, ask in ((200 * F, "subagent", "researcher", "ok", "Find what Paper Lane and Inkwell charge for a monthly notebook box, with the page each price was on."), (90 * F, "flow", "price-watch", "ok", "Read the three pages and say what changed since last time."),
        (1500, "subagent", "writer", "ok", "Write the June newsletter from the notes, under 200 words."), (1560, "subagent", "validator", "error", "Check the totals in prices.csv."), (3000, "flow", "morning-brief", "ok", "Mail, calendar and what waits, in one page."), (5900, "subagent", "writer", "ok", "Shorten the product page.")):
    rid = st.fabric_run_start(kind, ref, ask); st.fabric_run_finish(rid, status, output="Done.", steps=4)
    st.db.execute("UPDATE timeline_events SET ts=? WHERE ref_id=?", (now - ago * 60, rid))
for f, title, ago in (("shelf", "The shelf, for the shop page", 70 * F), ("evening", "Evening light on the box", 3100)):
    aid = st.asset_add(f + "0" * 58, str(work / f"photos/{f}.png"), "image", "image/png", 900, title=title)
    st.db.execute("UPDATE timeline_events SET ts=? WHERE ref_id=?", (now - ago * 60, aid))
st.db.commit()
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
SCREENS += [('app-' + a, f"()=>{{if(APPS['{a}'])openApp('{a}')}}", a) for a in ("goals jobs projects profile files office permissions devices tokens logs docs oversight "
            "train terminal browser gallery timeline spaces themes teamchat stage taskmgr work about shortcuts control").split()]
SCREENS += [("docs-guide", "()=>{docsCur='goals.md';openApp('docs');refreshApp('docs')}", "docs"), ("profile-memory", "()=>{PROFILE_TAB='memory';openApp('profile');refreshApp('profile')}", "profile"),
            ("profile-graph", "()=>{PROFILE_TAB='graph';openApp('profile');refreshApp('profile')}", "profile"), ("profile-soul", "()=>{PROFILE_TAB='soul';openApp('profile');refreshApp('profile')}", "profile")]
SCREENS += [("company-new", "()=>{openApp('settings');placeSettings('companies','New company')();setTimeout(()=>{COSET.adding=true;coSetDraw();setSubShow('New company')},900)}", "settings")]
SCREENS += [("office-company", "()=>{openApp('office');setTimeout(()=>officeCompany(true),900)}", "office"), ("company-kept", "()=>{openApp('spaces');setTimeout(()=>{COPG.sel=(SPCO.data.companies.find(c=>!c.active&&c.departments_list.length>2)||{}).id;refreshApp('spaces')},900)}", "spaces")]
SCREENS += [("fold-mcp", "()=>openApp('mcp')", "store"), ("fold-skills", "()=>openApp('skills')", "store"), ("fold-models", "()=>openApp('models')", "settings"),
            ("fold-server", "()=>{openApp('mcp');setTimeout(()=>document.querySelector('[data-mcp] .k-btn:last-child').click(),1500)}", "store")]
SCREENS += [("project-one", "()=>{openApp('projects');setTimeout(()=>projOpen(PROJ.d.projects[0].name),900)}", "projects"), ("mission-new", "()=>{openApp('jobs');setTimeout(()=>jobGo('new'),900)}", "jobs"),
            ("mission-one", "()=>{openApp('jobs');setTimeout(()=>jobStudio(JOBS.installed[0].name),900)}", "jobs")]
SCREENS += [("logs-wrong", "()=>{openApp('logs');const w=winsOf('logs')[0];w.kind='error';refreshApp('logs')}", "logs"), ("logs-open", "()=>{openApp('logs');setTimeout(()=>[...document.querySelectorAll('[data-logs] .k-log summary')].slice(3,5).forEach(x=>x.click()),700)}", "logs"),
            ("tokens-month", "()=>{USAGE.days=30;openApp('tokens');refreshApp('tokens')}", "tokens"), ("profile-soul-edit", "()=>{PROFILE_TAB='soul';openApp('profile');refreshApp('profile');setTimeout(()=>[...document.querySelectorAll('[data-profile] .k-btn')].find(b=>b.textContent==='Edit').click(),500)}", "profile"),
            ("profile-correct", "()=>{SOULED.on=false;PROFILE_TAB='overview';openApp('profile');refreshApp('profile');setTimeout(()=>document.querySelectorAll('[data-mem]')[1].click(),800)}", "profile")]
SCREENS += [("perm-" + t, f"()=>permGo('{t}')", "permissions") for t in "home map approvals grants rules attach review quarantine ledger flow".split()]
SCREENS += [("over-" + t, f"()=>{{OVERSIGHT.tab='{t}';openApp('oversight');ovPaint()}}", "oversight") for t in "overview access findings exposure connections activity reports".split()]
SCREENS += [("brief-" + t, f"()=>{{openApp('brief');try{{briefTab('{t}')}}catch(e){{}}}}", "brief") for t in ("today",)]

MEASURE = """(phone)=>{const w=[...WM.wins.values()].filter(x=>!x.minimized).pop();if(!w)return['no window'];const root=w.el.querySelector('.wbody')||w.el,out=[];
 const vis=e=>{const r=e.getBoundingClientRect();return r.width>1&&r.height>1&&getComputedStyle(e).visibility!=='hidden'&&!e.closest('.av-app,iframe')};
 const c=[...root.querySelectorAll('button,select,input:not([type=checkbox]):not([type=radio]):not([type=range]):not([type=file]):not([type=color]),textarea,a.k-btn')].filter(vis);
 const n=e=>(e.textContent||e.placeholder||e.title||e.id||e.className||'?').trim().slice(0,24)+' .'+String(e.className).split(' ')[0];
 const bg=getComputedStyle(w.el).backgroundColor;if(phone&&!/^(rgb|color)\\((?!.*[,/] *0?\\.\\d+\\)$)(?!0, 0, 0, 0)/.test(bg))out.push('see-through '+bg);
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
        for _ in range(8):                  # one card a screen: page to the decision, past the goals' own steps
            if p.locator("[data-item] button:has-text('Raise it for new customers')").count():
                break
            p.click("[data-brief] button:has-text('Next')")
            p.wait_for_timeout(400)
    p.click("[data-item] button:has-text('Raise it for new customers')")
    ok(until("()=>/You chose: Raise it for new customers/.test(document.querySelector('[data-brief]').textContent)"), "a decision is kept on its card")
    if size == "phone":
        p.evaluate("()=>{BRIEF.i=0;refreshApp('brief')}")
        p.wait_for_timeout(500)
        for _ in range(8):
            if p.locator("[data-item]:has-text('Reply to Dana')").count():
                break
            p.click("[data-brief] button:has-text('Next')")
            p.wait_for_timeout(400)
    p.click("[data-item]:has-text('Reply to Dana') button:text-is('Done')")
    ok(until("()=>/handled/.test(document.querySelector('[data-brief] .k-fold:last-of-type summary').textContent)"), "Done moves the item under handled")
    st = {i["title"]: i["state"] for i in http(base, "/api/brief")["items"]}
    ok(st.get("Reply to Dana about the June delivery") == "done", "and the server says done")
    p.evaluate("() => document.querySelectorAll('#toasts .toast').forEach(x => x.remove())")      # a notice passes by itself; this doesn't wait for it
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
                                                  "voice": {"tts": False}, "usage": {"skip": True}, "engine": "claude-code", "onboarding": {"seen": ["registry"]}}))
    env = {**os.environ, "AGENTOS_HOME": str(home), "AGENTOS_VAULT_KEYRING": "0", "AGENTOS_NO_ACCOUNT_STEP": "1", "TREE": str(ROOT), "AGENTOS_REGISTRY_BASE": f"http://127.0.0.1:{hub}",
           "AGENTOS_BROWSER_DIR": str(home / "br")}
    if subprocess.run([sys.executable, "-c", SEED], env=env, cwd=ROOT).returncode:
        sys.exit("the home could not be filled")
    if not ONLY or any("perm" in o or "over" in o for o in ONLY):
        subprocess.run([sys.executable, str(Path(__file__).with_name("seed_permissions.py"))], env={**env, "PYTHONPATH": f"{ROOT}:{env.get('PYTHONPATH', '')}"}, cwd=ROOT, check=True)
    procs = [subprocess.Popen([sys.executable, str(ROOT / "packaging/dev/registry-reel/hub.py"), str(hub)], cwd=ROOT, env=env, stdout=open(out / "hub.log", "w"), stderr=subprocess.STDOUT),
             subprocess.Popen([sys.executable, "-m", "agentos", "serve", "--port", str(port), "--no-browser", "--if-running", "fail"], cwd=ROOT, env=env, stdout=open(out / "server.log", "w"), stderr=subprocess.STDOUT)]
    try:
        for _ in range(200):
            try:
                http(base, "/api/platform")
                break
            except Exception:                                 # noqa: BLE001
                time.sleep(.2)
        for f, name in (("shelf.png", "The shelf at Corner Shop"), ("evening.png", "Evening light for the card")):
            urllib.request.urlopen(urllib.request.Request(base + "/api/assets/raw?name=" + name.replace(" ", "%20") + ".png", data=(home / "work/photos" / f).read_bytes(), method="PUT", headers={"Content-Type": "image/png", "Origin": base}), timeout=30)
        http(base, "/api/skills", {"name": "Packing a box", "description": "When an order is about to go out", "content": "1. Two notebooks at the bottom.\n2. The card on top, face up.\n3. Weigh it, then print the label."})
        http(base, "/api/skills", {"name": "Our voice", "description": "Before writing to a shop", "content": "Short and warm. No exclamation marks."})
        http(base, "/api/mcp", {"servers": {"Market": {"transport": "stdio", "command": sys.executable, "args": str(ROOT / "packaging/dev/look-fixes/market_mcp.py"), "enabled": True}}}, method="PUT")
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
            p.add_init_script("try{localStorage.setItem('immersive.scene','plain');localStorage.setItem('immersive.town','1');localStorage.setItem('immersive.goals.said','1')}catch(e){}")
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
                    p.evaluate("() => document.querySelectorAll('.k-scrim').forEach(x => x.remove())")      # a sheet the last screen left open
                    p.evaluate("(a) => { [...WM.wins.values()].filter(w => (w.id || w.key || w.app) !== a && !String(w.key || '').startsWith(a)).forEach(w => closeWin(w)) }", app)
                    p.evaluate(go)
                    p.evaluate("() => { const w = [...WM.wins.values()].pop(); if (w && !w.max && !document.body.classList.contains('phone')) toggleMax(w) }")
                except Exception as e:                        # noqa: BLE001
                    FIND.append(f"{size} {name}: {str(e)[:140]}")
                p.wait_for_timeout(1300)
                if name.startswith(("studio-home", "store-")):      # the apps' pictures are taken the first time they're asked for
                    with contextlib.suppress(Exception):
                        p.wait_for_function("() => ![...document.querySelectorAll('[data-app-pic]')].slice(0,6).some(x => !x.classList.contains('on'))", timeout=40000)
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
