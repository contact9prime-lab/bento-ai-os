"""Missions that work on a goal by themselves, live: set one up on the page, watch it get ready, decide,
hand its step out, and wait for a yes; say yes and see the exact step happen once; a restart in the
middle; the same from chat and from a terminal; and the page, the list and the form at both sizes.

    .venv/bin/python packaging/dev/missions-alone/run.py OUT_DIR [TREE] [--photos | --use]

A real `bento serve` on a throwaway home, a scripted model (brain.py) and a stand-in connected service
that writes down every invitation it sends (outbox_mcp.py). One mission has four weeks behind it,
lived on a turned clock through the real engine, so the pictures show what the engine kept. TREE is
the code to run (run it from a frozen copy)."""
import asyncio
import json
import os
import shutil
import subprocess
import sys
import time
import urllib.request
from pathlib import Path

HERE = Path(__file__).resolve().parent
ARGS = [a for a in sys.argv[1:] if not a.startswith("--")]
OUT = Path(ARGS[0] if ARGS else "/tmp/missions-alone").resolve()
TREE = Path(ARGS[1]).resolve() if len(ARGS) > 1 else HERE.parents[2]
OUT.mkdir(parents=True, exist_ok=True)
PY = os.environ.get("BENTO_PY", sys.executable)
PORT = int(os.environ.get("KIT_PORT", "18961"))
BASE = f"http://127.0.0.1:{PORT}"
FINDINGS: list[str] = []
CLASS = "Fill the Thursday pottery class: 40 students by the end of February"

SEED = r'''
import asyncio, datetime as dt, json, time
from agentos import company, config as cfgmod, pursuit as pm, pursuitsteer as steer
from agentos.memory import Store
from agentos.pursuitrun import Engine
cfg, store = cfgmod.load_config(), Store()
company.create(cfg, store, "Clay Room", "Pottery classes in the evening", "Fill every evening class by spring")
cfg["company"]["desktop"] = {"theme": "porcelain", "scenes": {"1": "aurora"}, "kept": True}    # one plain look behind every picture
cfgmod.save_config(cfg)
for n, soul, tools in (("growth", "Writes invitations and finds people who'd like a class.", ["mcp_outbox_send_invitation", "recall", "save_report"]),
                       ("analyst", "Counts names and compares what worked.", ["read_file", "recall", "save_report"])):
    store.save_subagent({"name": n, "soul": soul, "tools": tools, "builtin": 0, "model": ""})
store.save_subagent({"name": "researcher", "soul": "Looks things up and compares them.", "tools": ["read_file", "recall", "save_report"], "builtin": 0, "model": ""})
for n, d in (("growth", "Growth"), ("analyst", "Numbers")):
    company.add_person(cfg, store, cfg["company"]["id"], n, d)
cfgmod.save_config(cfg)
END = time.time()
T = [END - 26 * 86400]
due = (dt.date.today() + dt.timedelta(days=62)).isoformat()
STEPS = [("Compare the last two open evenings", "sign-ups each", 1, 3, 3, "Four people signed up at one and two at the other.", "Count who came and who joined.", 0),
         ("Try a small paid ad", "sign-ups", 1, 4, 0, "It ran for three days and nobody joined.", "Twenty credits, one picture.", 0),
         ("Hold a try-out evening", "new students", 2, 4, 4, "Eleven came and four joined.", "One evening, wheel for all.", 4),
         ("Move the start to 18:30", "new students", 0, 2, 1, "One person said the time was why.", "Ask three people first.", 1),
         ("Write to people who came once", "new students", 1, 3, 2, "Two of nine joined.", "Nine short notes.", 2)]
st = {"i": -1, "n": 12}
def nxt():
    st["i"] += 1
    late = END - T[0] < 1.6 * 86400
    if late and st["i"] >= len(STEPS): st["sent"] = st.get("sent", 0) + 1
    if st["i"] >= len(STEPS): return {"going": "Open evenings bring people in and ads don't, so it's planning another.", "options": [
        {"title": "Invite last month's visitors back", "brief": "Write and send one invitation.", "value": 5, "evidence": 4, "cost": 1, "risk": 2, "why": "They already know the room"},
        {"title": "Another paid ad", "brief": "x", "value": 3, "evidence": 1, "cost": 4, "risk": 3, "why": "The last one brought nobody"}],
        "pick": 1 if st.get("sent") == 1 else "wait", "why": "Most people who joined had visited first." if st.get("sent") == 1 else "Too early to tell what the last step did.", "expect": {"what": "new students", "low": 2, "high": 4, "unit": "students", "judge_in_minutes": 4000},
        "wake_in_minutes": 2600 if late else 1400, "wake_why": "Most answers come within two days", "then": {"title": "Ask March's visitors what stopped them", "why": "Half came once and never again"}, "reached": False, "reachable": True}
    s = STEPS[st["i"]]
    return {"going": "Open evenings bring people in.", "options": [{"title": s[0], "brief": s[6], "value": 5, "evidence": 3, "cost": 2, "risk": 1, "why": "The best guess so far"},
            {"title": "Print posters", "brief": "x", "value": 2, "evidence": 1, "cost": 3, "risk": 1, "why": "No way to tell whether a poster worked"}],
            "pick": 1, "why": "It finds out whether trying a class is what makes people join.", "expect": {"what": s[1], "low": s[2], "high": s[3], "unit": s[1], "judge_in_minutes": 0},
            "wake_in_minutes": 5.0 * 1440, "wake_why": "Sign-ups take a few days", "reached": False, "reachable": True}
def judge():
    s = STEPS[min(st["i"], len(STEPS) - 1)]; st["n"] += s[7]
    return {"actual": s[4], "source": "the sign-up sheet", "words": s[5], "now": {"n": st["n"], "source": "class list"}, "beliefs": [
        {"n": 1, "sure": 90 if s[7] else 60, "evidence": "31 of 38 who joined this year came to an evening first"}], "new_belief": None}
PLAN = {"approach": "Let people try a class before asking them to join.", "beliefs": [
    {"text": "People join after trying a class", "sure": 55, "evidence": "31 of 38 who joined this year came to an evening first", "wrong_if": "nobody who tries joins"},
    {"text": "Thursdays fill faster than Mondays", "sure": 40, "evidence": "12 names so far, too few to tell", "wrong_if": "Monday has more"}],
    "missing": [{"ask": "How many can you teach at once?", "why": "It decides how many evenings to plan."}], "now": {"n": 12, "source": "class list"},
    "road": [{"title": "Find out why people join", "done_when": "We know where all of them came from", "state": "done"}, {"title": "Fill two try-out evenings", "done_when": "20 people have a seat", "to_n": 20, "unit": "seats", "state": "now"},
             {"title": "Turn visitors into members", "done_when": "30 on the class list", "to_n": 30, "unit": "students", "state": "todo"}, {"title": "Keep the class full", "done_when": "40 on the list for two weeks", "state": "todo"}]}
STUDY = {"questions": [{"q": "What brings people to evening classes, and how many who try one join?", "why": "It decides what to do first", "where": "web"},
    {"q": "Who is on the class list, and how did each of them find the room?", "why": "The real starting number", "where": "here"},
    {"q": "What does a try-out evening cost to run?", "why": "How many can be held", "where": "here"},
    {"q": "Do weekday or weekend evenings fill faster in this town?", "why": "Which nights to plan", "where": "web"}]}
async def look_up(p, system, prompt):
    if "weekend" in prompt: return "NOT FOUND. Two local boards list evenings, and neither says how full they were.", ""
    return "Between 30 and 40 in 100 people who try one evening join within a month. Trying it with a friend about doubles that.\nSources: example.org/evening-classes, example.org/adult-learning", ""
async def ask(p, system, prompt):
    if "CLEAR ENOUGH TO START" in prompt: return json.dumps({"blanket": False, "settled": [{"about": k, "is": "as they said", "from": "you"} for k in ("who", "account")], "ask": []}), ""
    if "HOW WILL THIS BE DONE" in prompt: return json.dumps({"way": PLAN["approach"], "ways": [], "people": [], "code": False, "services": [], "keeps": [], "rules": [], "stops": "", "odds": ""}), ""
    if "WHAT MUST BE KNOWN" in prompt: return json.dumps(STUDY), ""
    return json.dumps(PLAN if "Write the working plan" in prompt else judge() if "JUDGE THIS STEP" in prompt else nxt()), ""
async def run(p, brief, started):
    rid = store.fabric_run_start("flow", p["flow"], brief, flow=p["flow"]); started(rid)
    store.db.execute("UPDATE fabric_runs SET started_at=? WHERE id=?", (T[0], rid)); T[0] += 1500
    if "Invite last month" in brief:
        pm.held(store, p["flow"], "mcp_outbox_send_invitation", {"to": "the 86 people who came to an evening", "words": "Come back on Thursday 14 January. The wheel is yours for an hour, the clay is free and there is tea.\n\nBring a friend."},
                "risky", ("subagent", "growth"), rid)
    said = "Q1\n19 people. 12 heard of it from a friend and 7 walked past (classes.csv).\n\nQ2\nAbout 40 in clay and firing for ten people (costs.csv)." if "Study for this goal" in brief else "Done."
    store.fabric_run_finish(rid, "ok", output=said, tokens_in=9000, tokens_out=900)
    return {"status": "ok", "content": said, "run_id": rid}
e = Engine(cfg, store, ask, run, now=lambda: T[0], look_up=look_up)
# everything it writes is stamped by the turned clock
real = time.time; time.time = lambda: T[0]
p = pm.create(cfg, store, {"title": "Fill the Thursday pottery class", "target": "40 students on the class list", "measure": "Names on the class list, read from classes.csv",
    "unit": "students", "from_n": 12, "to_n": 40, "due": due, "limits": {"looks_day": 12}, "risks": ["message", "post"], "company": "Clay Room"}, now=T[0])
end = real()
while T[0] < end - 3000:
    if not asyncio.run(e.tick()):
        T[0] = min(end - 2999, max(T[0] + 60, pm.get(store, p["id"])["next_look"]))
    for a in pm.asks(store, p["id"]):
        if a["kind"] == "question": pm.answer(store, a["id"], True, "Ten in a class is the most I can teach", now=T[0])
    if st["i"] == 2 and not st.get("turned"):                     # the person sent it another way after two steps
        st["turned"] = 1
        steer.redirect(store, p["id"], "Stop spending on ads, it's all about people trying a class", T[0])
        steer.propose(store, pm.get(store, p["id"]), {"understood": "You want no more ads, and every step to be about people trying a class.", "approach": "Only try-out evenings, no ads.",
            "stops": ["Paid ads"], "starts": ["More try-out evenings"], "next": {"title": "Hold a try-out evening", "why": ""}, "effect": "", "risks": [], "wrong": [], "goal": {}}, "you", T[0])
        pm.answer(store, steer.pending(store, p["id"])["id"], True, now=T[0])
    if st["i"] == 4: pm.seen(store, p["id"], T[0])
pm._set(store, p["id"], seen_at=end - 4 * 86400, alive_at=end, next_look=end + 2 * 86400 - 5000)
b = next(b for b in pm.beliefs(store, p["id"]) if "Thursdays" in b["text"])
steer.mark(store, p["id"], b["id"], "wrong", end - 86400)
steer.add_belief(store, p["id"], "The room holds ten people", end - 86400)
pm._set(store, p["id"], next_look=end + 2 * 86400 - 5000, look_why="Most answers come within two days")
time.time = real
# one that has just started: studying, in the middle of it
n = pm.create(cfg, store, {"title": "Find a second room for Mondays", "target": "A signed lease", "company": "Clay Room", "hours": {"from": "09:00", "to": "17:00", "days": [0, 1, 2, 3, 4]}}, now=end)
from agentos import pursuitstudy as study
study.add(store, n["id"], study.read_questions(json.dumps({"questions": [{"q": "What do rooms with a kiln cost to rent within two miles?", "where": "web"}, {"q": "What does the lease on the first room say about a second one?", "where": "here"},
    {"q": "Which permits does a kiln need here?", "where": "web"}]})), end)
rs = study.rows(store, n["id"])
study.answered(store, rs[0], "Between 900 and 1,400 a month. Three are free now.\nSources: example.org/rooms", end); study.set_row(store, rs[1]["id"], state="doing")
pm._set(store, n["id"], state="paused", known=["What Clay Room is for", "The mission “Fill the Thursday pottery class” (active)"])
o = pm.create(cfg, store, {"title": "Sort 4,000 photos by who is in them", "target": "Every photo in a folder with a name", "measure": "Photos left without a name", "unit": "photos",
    "from_n": 4000, "to_n": 0, "company": "none"})
pm.measured(store, o, 1240, "the photos folder", real()); pm.set_state(store, o["id"], "paused")
print(json.dumps({"class": p["id"], "photos": o["id"], "room": n["id"]}))
'''


def call(method, path, body=None, t=60):
    r = urllib.request.Request(BASE + path, method=method, data=None if body is None else json.dumps(body).encode(),
                               headers={"Content-Type": "application/json", "Origin": BASE})
    return json.loads(urllib.request.urlopen(r, timeout=t).read() or b"{}")


def check(ok, words):
    print(("  ok   " if ok else "  FAIL ") + words, flush=True)
    if not ok:
        FINDINGS.append(words)


MEASURE = """([root,floor]) => {
  root=document.querySelector(root)||(document.querySelector('.win.active .wbody')||(winsOf('goals')[0]||winsOf('jobs')[0]).el.querySelector('.wbody'));
  const vis=e=>{if(!e.checkVisibility({contentVisibilityAuto:true}))return false;const r=e.getBoundingClientRect();return r.width>0&&r.height>0&&getComputedStyle(e).visibility!=='hidden'};
  const ctl=[...root.querySelectorAll('button,select,summary,input:not([type=checkbox]),textarea')].filter(vis);
  const small=ctl.filter(e=>e.getBoundingClientRect().height<floor&&!e.closest('.k-lines,.k-p')).map(e=>(e.textContent||e.placeholder||e.tagName).trim().slice(0,30)+' '+Math.round(e.getBoundingClientRect().height));
  const box=root.getBoundingClientRect(),wide=[...root.querySelectorAll('.k *')].filter(vis).filter(e=>e.getBoundingClientRect().right>box.right+1&&!e.closest('.k-tabs,.k-pic,.k-seg')).map(e=>e.className+' '+Math.round(e.getBoundingClientRect().right)).slice(0,5);
  const hit=[];for(let i=0;i<ctl.length;i++)for(let j=i+1;j<ctl.length;j++){if(ctl[i].contains(ctl[j])||ctl[j].contains(ctl[i])||ctl[i].closest('.cp-feed')!==ctl[j].closest('.cp-feed'))continue;
    if([ctl[i],ctl[j]].some(e=>e.closest('.stick-pill,.approval .btns')))continue;                       // both stay in view over what scrolls, on purpose   // what is scrolled out of the chat lies under its box, not on it
    const a=ctl[i].getBoundingClientRect(),b=ctl[j].getBoundingClientRect();
    if(Math.min(a.right,b.right)-Math.max(a.left,b.left)>2&&Math.min(a.bottom,b.bottom)-Math.max(a.top,b.top)>2)hit.push(ctl[i].textContent.slice(0,20)+' x '+ctl[j].textContent.slice(0,20))}
  // words spilling out of a button land on the one beside it, though the two boxes never touch
  ctl.filter(e=>e.tagName==='BUTTON'&&e.scrollWidth>e.clientWidth+1).forEach(e=>hit.push('words out of '+e.textContent.slice(0,24)));
  return {small,wide,hit};
}"""
CLEAR = "document.querySelectorAll('#toasts .toast,.k-scrim').forEach(t=>t.remove());"


LAY = "page"          # the page in the middle: what these harnesses read. chat-side/run.py asks for the chat there


async def page(b, size, room=False):
    """`room`: let the room a goal opens on the Stage by itself stay in front; the harness of any other page puts it away as it comes."""
    kw = ({"viewport": {"width": 390, "height": 844}, "is_mobile": True, "has_touch": True, "device_scale_factor": 3}
          if size == "phone" else {"viewport": {"width": 1440, "height": 900}, "device_scale_factor": 2})
    p = await (await b.new_context(reduced_motion="reduce", **kw)).new_page()
    await p.add_init_script("if(window===top&&!localStorage.getItem('theme.chosen')){localStorage.setItem('theme','porcelain');localStorage.setItem('theme.chosen','1');localStorage.setItem('immersive.scene','aurora');localStorage.setItem('immersive.town','1')}")
    await p.add_init_script("if(window===top&&!localStorage.getItem('page.lay'))localStorage.setItem('page.lay','" + LAY + "')")
    p.errs = []
    p.on("pageerror", lambda e: p.errs.append(str(e)))
    await p.goto(BASE + "/")
    await p.wait_for_function("()=>typeof openApp==='function'&&typeof PURSUIT==='object'", timeout=30000)
    await p.evaluate("()=>{try{obClose()}catch(e){};const w=document.getElementById('ob-wiz');if(w)w.remove()}")
    await p.wait_for_timeout(2000)
    p.set_default_timeout(8000)
    if not room:
        await p.evaluate("()=>{setInterval(()=>{if(typeof WR==='object'&&WR.on)wrClose()},200)}")
    return p


async def shoot(pw, size, ids):
    b = await pw.chromium.launch()
    p = await page(b, size)

    async def shot(name, js, root="none", wait=1500):
        await p.evaluate("()=>{" + CLEAR + js + "}")
        await p.wait_for_timeout(wait)
        await p.screenshot(path=str(OUT / f"{name}-{size}.png"))
        m = await p.evaluate(MEASURE, [root, 43.5])
        check(not m["wide"], f"{size} {name}: nothing wider than its window {m['wide'] or ''}")
        check(not m["hit"], f"{size} {name}: no control on another {m['hit'][:3] or ''}")
        if size == "phone":
            check(not m["small"], f"{size} {name}: every control is a fingertip tall {m['small'][:4] or ''}")
    root = "goalRoot()"
    await shot("list", "JOBS.view='list';JOBS.tab='run';winRoom(openApp('jobs'),1240);refreshApp('jobs')", wait=2500)
    await shot("one", f"pursuitOpen('{ids['class']}')", wait=2500)
    text = await p.evaluate("()=>goalRoot().innerText")
    check(any(w in text for w in ("Waiting for your yes", "Asleep ", "It has a question")) and "40" in text and all(t in text for t in ("Study", "Thinking", "Missions", "Results", "The way there")),
          f"{size}: the page says what it is doing now, how it stands, the way there and what it thinks")
    for k in (1, 2, 3) if size == "phone" else (1,):
        await shot(f"one-{k + 1}", f"{root}.scrollTop={700 * k}")
    for part in ("thinking", "research", "data", "knows", "ran"):
        await shot(part, f"goalMind('{part}');setTimeout(()=>goalRoot().querySelector('.k-tabs').scrollIntoView(),1300)", wait=1900)
    await shot("ran-open", "document.querySelectorAll('[data-ran] button').forEach((b,i)=>{if(b.textContent.startsWith('Show')&&!window._o){window._o=1;b.click()}})", wait=1500)
    await shot("made", f"missionOpen([...document.querySelectorAll('[data-ran]')].find(c=>c.textContent.includes('Read')).dataset.ran);setTimeout(()=>[...document.querySelectorAll('.win.active button')].find(x=>x.textContent==='Read all of it')?.click(),1500)", ".k-sheet", 2600)
    await shot("mission", "missionOpen(GMISSION.id)", wait=1800)
    await shot("read", f"pursuitOpen('{ids['class']}');setTimeout(()=>[...goalRoot().querySelectorAll('button')].find(x=>x.textContent==='Read it')?.click(),1800)", ".k-sheet", 2600)
    await shot("studying", f"pursuitOpen('{ids['room']}')", wait=2200)
    if size != "phone":                                            # a window as narrow as somebody might leave it
        await shot("narrow", f"pursuitOpen('{ids['class']}');const w=goalWin().el;w.style.width='430px';w.style.height='780px'", wait=2600)
        await p.evaluate("()=>{const w=goalWin().el;w.style.width='1240px'}")
    await shot("belief", f"pursuitOpen('{ids['class']}');setTimeout(()=>pursuitTab('knows'),900);setTimeout(()=>[...goalRoot().querySelectorAll('[data-belief]')].find(x=>x.textContent.includes('trying')).click(),1800)", ".k-sheet", 2600)
    await shot("next", "pursuitNextSheet(PURSUIT.one)", ".k-sheet", 800)
    await shot("limits", "PURSUIT.show='';goalMind('plan')", wait=1800)
    await shot("limits-setup", f"{root}.querySelector('[data-limit=setup]').scrollIntoView({{block:'center'}})", wait=1500)
    box = await p.locator("[data-limit=setup]").bounding_box()
    check(bool(box) and 60 < box["y"] < (await p.evaluate("()=>innerHeight")) - 60, f"{size}: the page stays where it was scrolled to while it reads again")
    check(await p.locator("[data-limit=setup] input").is_checked(), f"{size}: setting up counts towards the first day unless they say otherwise")
    if size == "phone":
        await shot("limits-2", f"{root}.scrollTop=1500")
    d = call("POST", "/api/pursuits/draft", {"text": CLASS})
    await shot("setup", f"pursuitNew('');PURSUIT.draft={json.dumps(d)};goalPaint()", wait=1800)
    if size == "phone":
        await shot("setup-2", f"{root}.scrollTop=900")
    await p.evaluate("()=>{PURSUIT.draft=null}")
    await shot("brief", "openApp('brief')", "[data-brief]", 2000)
    check(not [e for e in p.errs], f"{size}: no errors on the page {p.errs[:2] or ''}")
    await b.close()


async def use(pw, home, start, stop):
    """A whole life of one, with every answer pressed on a screen and read back from the server."""
    b = await pw.chromium.launch()
    p = await page(b, "desk")
    sent = lambda: [json.loads(x) for x in (home / "sent.jsonl").read_text().splitlines()] if (home / "sent.jsonl").exists() else []  # noqa: E731

    async def until(what, fn, secs=40):
        ok = None
        for _ in range(int(secs * 4)):
            ok = fn()
            if ok:
                break
            await p.wait_for_timeout(250)
        check(bool(ok), "use: " + what)
        return ok or {}

    call("POST", f"/api/pursuits/{IDS['class']}/do", {"action": "end"})          # one that is already worked on isn't started twice
    t0 = time.time()
    await p.evaluate(f"()=>pursuitNew({json.dumps(CLASS)})")
    k = p.locator(".win .k").first
    await k.locator("[data-pursuit=start]").wait_for(timeout=20000)
    await k.locator("[data-pursuit=start]").click()
    mine = lambda: next((x for x in call("GET", "/api/pursuits")["pursuits"] if x["title"].startswith("Fill the Thursday") and x["id"] != IDS["class"]), None)  # noqa: E731
    one = lambda: call("GET", f"/api/pursuits/{mine()['id']}")          # noqa: E731
    v = await until("a goal in words becomes a mission with one Start", mine)
    if not v:
        await p.screenshot(path=str(OUT / "start-desk.png"))
        print("       ", await p.evaluate("()=>[GOALS.view,GOALS.id,...document.querySelectorAll('#toasts .toast,.k-note')].map(t=>t&&t.textContent||t)"))
    print(f"       {time.time() - t0:.1f} s from typing it to started")
    await until("it gets ready, decides and hands its first step out by itself", lambda: one()["doing"]["run_id"] or one()["did"])
    await until("who is doing what is shown while they do it", lambda: (one()["step"] or {}).get("rows") or one()["did"])
    await p.wait_for_timeout(1200)
    await p.screenshot(path=str(OUT / "working-desk.png"))
    v = await until("the step that would go out waits for a yes", lambda: next((a for a in one()["waiting"] if a["kind"] == "action"), None))
    print(f"       {time.time() - t0:.1f} s from typing it to the first thing waiting")
    check(not sent(), "use: and nothing went out before the yes")
    await until("it is on the Brief too", lambda: any((i.get("source") or {}).get("ref") == v["id"] for i in call("GET", "/api/brief")["items"]))
    await until("its question waits as well", lambda: any(a["kind"] == "question" for a in one()["waiting"]))
    # the machine stops in the middle and comes back
    stop()
    start()
    check(any(a["id"] == v["id"] for a in one()["waiting"]), "use: after a restart the same step is still waiting")
    check(not sent(), "use: and still nothing went out")
    p = await page(b, "phone")
    await p.evaluate(f"()=>pursuitOpen('{mine()['id']}')")
    await p.locator(".k [data-ask=yes]").first.click()
    await until("Yes on a phone does that exact step", sent)
    await p.wait_for_timeout(4000)
    check(len(sent()) == 1, f"use: once ({len(sent())})")
    await until("and it is written down", lambda: any("wheel" in x["text"] or "Done" in x["text"] or x["kind"] == "result" for x in one()["log"]))
    await p.locator(".k").get_by_label("Your answer").fill("Ten is the most")
    await p.screenshot(path=str(OUT / "answer-phone.png"))
    m = await p.evaluate(MEASURE, ["none", 43.5])
    check(not m["hit"], f"use: the answers beside a question don't cover each other {m['hit'][:3] or ''}")
    await p.locator(".k").get_by_role("button", name="Answer", exact=True).click()
    await until("a question answered becomes something it knows from you", lambda: any(x["kind"] == "you" and "Ten is the most" in x["text"] for x in one()["log"]))
    await p.evaluate("()=>goalTab('think')")
    await p.locator("[data-mind=open]").click()
    await p.get_by_label("Ask it, or tell it something").fill("Weekday evenings only")
    await p.get_by_role("button", name="Tell it", exact=True).click()
    await until("something told to it is kept", lambda: any("Weekday evenings" in x["text"] for x in one()["log"]))
    check(one()["study"]["done"] == 3 and one()["study"]["file"], "use: it studied three questions before its first step, kept as one paper")
    # steering, each pressed on the phone and read back
    await p.locator(".win .k-tab", has_text="What it knows").click()
    await p.locator("[data-belief]", has_text="Thursdays").click()
    await p.get_by_role("button", name="Not true", exact=True).click()
    await until("a belief marked not true", lambda: any(b["mark"] == "wrong" for b in one()["beliefs"]))
    await p.get_by_role("button", name="Add", exact=True).click()
    await p.get_by_label("What it should know").fill("The room holds ten people")
    await p.locator(".k-sheet").get_by_role("button", name="Tell it", exact=True).click()
    await until("something it didn't know", lambda: any(b["text"] == "The room holds ten people" and b["label"] == "From you" for b in one()["beliefs"]))
    await until("it settles", lambda: one()["doing"]["title"] == "Sleeping", 60)
    await p.evaluate("()=>pursuitNextSheet(PURSUIT.one)")
    await p.get_by_label("The next step").fill("Count who came in March")
    await p.get_by_role("button", name="Do it now", exact=True).last.click()
    await until("the step the person chose is the one done", lambda: any(x["kind"] == "decision" and "Count who came in March" in x["text"] for x in one()["log"]), 60)
    await until("it settles again", lambda: one()["doing"]["title"] == "Sleeping", 60)
    ver = one()["approaches"][0]["ver"]
    t1 = time.time()
    await p.get_by_label("Ask it, or tell it something").fill("Stop the open evenings, sell whole evenings to companies nearby")
    await p.get_by_role("button", name="Change direction", exact=True).first.click()
    await until("a change of direction is said back", lambda: any(a["kind"] == "turn" for a in one()["waiting"]))
    print(f"       {time.time() - t1:.1f} s from sending it to seeing what it understood")
    await p.wait_for_timeout(1200)
    await p.evaluate("()=>{goalMindBack();goalRoot().scrollTop=0}")
    await p.wait_for_timeout(1200)
    await p.wait_for_timeout(300)
    await p.screenshot(path=str(OUT / "turn-phone.png"))
    m = await p.evaluate(MEASURE, ["none", 43.5])
    check(not m["hit"] and not m["small"] and not m["wide"], f"use: the change card fits a phone {m}")
    check(one()["approaches"][0]["ver"] == ver, "use: nothing has changed yet")
    big = await page(b, "desk")
    await big.evaluate(f"()=>pursuitOpen('{mine()['id']}')")
    await big.wait_for_timeout(2500)
    await big.screenshot(path=str(OUT / "turn-desk.png"))
    await p.locator(".k-card [data-ask=yes]").first.click()
    await until("Yes changes it", lambda: one()["approaches"][0]["approach"].startswith("Sell whole evenings"))
    await p.evaluate("()=>goalTab('think')")
    await p.locator("[data-mind=open]").click()
    await p.locator(".win .k-tab", has_text="Ways and limits").click()
    await p.wait_for_timeout(1200)
    await p.get_by_role("button", name="Go back to this", exact=True).last.click()
    await until("going back is asked first", lambda: any(a["kind"] == "turn" and a["turn"]["back"] for a in one()["waiting"]))
    await p.wait_for_timeout(1200)
    await p.evaluate("()=>goalMindBack()")
    await p.locator(".k-card [data-ask=yes]").first.click()
    await until("and done on a yes", lambda: one()["approaches"][0]["approach"].startswith("Let people try") and one()["approaches"][0]["ver"] > ver)
    await p.wait_for_timeout(800)
    await p.screenshot(path=str(OUT / "back-phone.png"), full_page=True)
    await p.get_by_role("button", name="Pause", exact=True).click()
    await until("Pause stops it", lambda: one()["state"] == "paused")
    await p.get_by_role("button", name="Carry on", exact=True).click()
    await until("Carry on starts it again", lambda: one()["state"] == "active")
    # from chat
    d = await page(b, "desk")
    await d.evaluate("()=>{openApp('chat');newChat()}")
    await d.wait_for_timeout(900)
    await d.locator("#input").fill("I want to grow my Monday pottery class to 12 by the end of February. Can you do it by yourself?")
    await d.evaluate("()=>send()")
    await d.locator(".ap-card, .approval, [data-approval]").first.wait_for(timeout=30000)
    await d.wait_for_timeout(700)
    await d.screenshot(path=str(OUT / "chat-card-desk.png"))
    await d.get_by_role("button", name="Allow", exact=False).first.click()
    await until("asked in chat, one yes starts it", lambda: any("Monday" in x["title"] for x in call("GET", "/api/pursuits")["pursuits"]))
    check(not (p.errs or d.errs), f"use: no errors on the page {(p.errs + d.errs)[:2] or ''}")
    await b.close()


IDS: dict = {}


TERMINAL = "WAITING FOR YOU"


async def main():
    from playwright.async_api import async_playwright
    home = OUT / "home"
    shutil.rmtree(home, ignore_errors=True)
    (home / "work").mkdir(parents=True)
    env = {k: v for k, v in os.environ.items() if not k.startswith("AGENTOS_") and "PROXY" not in k.upper()}
    env.update(AGENTOS_HOME=str(home), HOME=str(home), AGENTOS_VAULT_KEYRING="0", AGENTOS_NO_ACCOUNT_STEP="1", PYTHONPATH=str(TREE), NO_PROXY="127.0.0.1,localhost")
    (home / "config.json").write_text(json.dumps({
        "port": PORT, "setup_complete": True, "permissions_migrated": True, "agent_name": "Bento", "workspace": str(home / "work"), "default_model": "custom/fake-1",
        "netwatch": {"mode": "off"}, "browser": {"auto": False}, "pool": {"on": False}, "autonomy": "balanced", "sandbox": {"root": str(home / "work")},
        "memory": {"inject_facts": 0, "auto_learn": False}, "pricing": {"custom/fake-1": {"in": 0, "out": 0}}, "pricing_skip": ["custom/fake-1"],
        "mcp_servers": {"outbox": {"transport": "stdio", "command": PY, "args": f"{HERE / 'outbox_mcp.py'} {home / 'sent.jsonl'}", "enabled": True}},
        "providers": {"custom": {"enabled": True, "base_url": f"http://127.0.0.1:{PORT + 1}/v1", "api_key": "", "models": ["fake-1"]}}}))
    got = subprocess.run([PY, "-c", SEED], cwd=TREE, env=env, capture_output=True, text=True)
    if got.returncode:
        raise SystemExit(got.stderr[-3000:])
    IDS.update(json.loads(got.stdout.strip().splitlines()[-1]))
    brain = subprocess.Popen([PY, str(HERE / "brain.py"), str(PORT + 1)], env=env, stdout=(OUT / "brain.log").open("w"), stderr=subprocess.STDOUT)
    srv: list = []

    def start():
        srv.append(subprocess.Popen([PY, "-m", "agentos", "serve", "--port", str(PORT), "--host", "127.0.0.1", "--no-browser"], cwd=TREE, env=env,
                                    stdout=(OUT / f"server-{len(srv)}.log").open("w"), stderr=subprocess.STDOUT))
        for _ in range(200):
            try:
                call("GET", "/api/pursuits", t=3)
                break
            except Exception:                                         # noqa: BLE001
                time.sleep(0.25)
        for _ in range(60):
            if any(s.get("status") == "connected" for s in call("GET", "/api/mcp").get("servers") or []):
                break
            time.sleep(0.25)

    def stop():
        srv[-1].terminate()
        try:
            srv[-1].wait(20)
        except Exception:                                             # noqa: BLE001
            srv[-1].kill()
    try:
        start()
        async with async_playwright() as pw:
            if "--use" not in sys.argv:
                await asyncio.gather(shoot(pw, "desk", IDS), shoot(pw, "phone", IDS))
                t = subprocess.run([PY, "-m", "agentos", "mission", "show", IDS["class"], "--why", "--lines", "6"], cwd=TREE, env=env, capture_output=True, text=True)
                (OUT / "terminal.txt").write_text(t.stdout + t.stderr)
                check(TERMINAL in t.stdout and "Expected" in t.stdout, "terminal: bento mission show says the same")
            if "--photos" not in sys.argv:
                await use(pw, home, start, stop)
    finally:
        stop()
        brain.terminate()
    print("\nFINDINGS", json.dumps(FINDINGS, indent=1))


if __name__ == "__main__":
    asyncio.run(main())
