"""A goal from the wish to the first thing done, pressed on both screens, with a stand-in for the AI.

    python packaging/dev/goal-guide/run.py OUT_DIR [TREE]

A real `bento serve` on a throwaway home with a company that writes a newsletter. On a desktop: a wish is
narrowed down one question at a time, a way is chosen, who should do it is answered, the plan is kept, Bento's
part of the first step arrives as names to choose from, one is taken, and the rest is ready. Then the same goal
in the Goals scene, answered there, its thought read and its picture changed. Then the phone. Every press is read
back from the server. Only the AI's answers are written here (they are what real Claude Code gave in real.py,
shortened). TREE is the code to run (run it from a frozen copy)."""
import asyncio
import importlib.util
import json
import os
import pathlib
import shutil
import subprocess
import sys
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

HERE = pathlib.Path(__file__).resolve()
spec = importlib.util.spec_from_file_location("goalsrun", HERE.parents[1] / "goals" / "run.py")
os.environ.setdefault("KIT_PORT", "18961")
base = importlib.util.module_from_spec(spec)
spec.loader.exec_module(base)
OUT, TREE, PORT, FINDINGS, check, call = base.OUT, base.TREE, base.PORT, base.FINDINGS, base.check, base.call
AI = PORT + 1
WISH = "Grow a daily YouTube channel about wellbeing and space"

CLEAR = {"open": True, "ask": [
    {"q": "What will people see and hear in the videos?", "why": "It decides the format, and how much can be made without you", "choices": ["Me on camera", "My voice over pictures", "Pictures and a narrator, without me"], "pick": 2,
     "because": "A video every day is hard to keep up if each one needs you to film, and space has wonderful pictures."},
    {"q": "How much can you spend on it each month, knowing it may not come back?", "why": "It decides whether we can pay for tools and editing", "choices": ["Almost nothing", "Up to 10,000 rupees", "More than that"], "pick": -1, "because": "Little money means simple videos made here; more buys editing."}]}
WAYS = {"ways": [
    {"title": "One short a day, a longer video a week", "how": "Each day one real space picture meets one small, sourced idea for living well. The best of the week becomes a longer video.", "needs": "Almost no money, and about 20 minutes of yours a day to check and approve.",
     "could": "1,000 to 10,000 subscribers in a year is realistic.", "risk": "Videos from one template can look mass-made, and YouTube may refuse to pay for them."},
    {"title": "Long, calm space films for the evening", "how": "Once a week a slow half hour past Saturn, with a short clip from it on the other days.", "needs": "3 to 5 hours of yours a week.", "could": "A few thousand subscribers, who watch for longer.", "risk": "It is a crowded field, and growth is slow at first."},
    {"title": "Build it out of your newsletter", "how": "Each issue becomes a video, and your readers are the first to watch.", "needs": "2 to 3 hours of yours a week.", "could": "A small, loyal first audience.", "risk": "What reads well may not hold somebody watching."}],
    "pick": 0, "because": "It keeps the daily rhythm you want, costs almost nothing, and shows soonest what people like.",
    "honest": "Five million in a year is out of reach whichever way: hardly one channel in a thousand has a million."}
DRAFT = {"title": "A daily space and wellbeing channel", "target": "10,000 people subscribe to the channel", "due": "2027-11-25", "company": "Open Air", "unit": "subscribers", "from": 0, "to": 10000,
         "who": {"verdict": "add", "company": "Open Air", "why": "Nora and Omar already write about living well, so they can plan and script the videos. Nobody there makes them.",
                 "missing": [{"title": "Video maker", "does": "Turns each script and space picture into a finished short, with a narrator and captions.", "department": "Video"}]},
         "steps": [{"kind": "step", "title": "Pick the name and open the channel", "detail": "The name is what people search for.", "due": "TODAY"},
                   {"kind": "work", "title": "Find fourteen ideas and a space picture for each", "by": "nora", "due": "+1"}, {"kind": "work", "title": "Write the first seven scripts", "by": "omar", "due": "+2"},
                   {"kind": "work", "title": "Make the first seven shorts", "by": "Open Air", "due": "+4"}, {"kind": "step", "title": "Watch the seven and say which to send out", "due": "+5"},
                   {"kind": "step", "title": "Tell Bento the numbers of the first week", "due": "+12"}, {"kind": "checkpoint", "title": "Has one short passed 10,000 views?", "due": "+35"},
                   {"kind": "question", "title": "Which language should the narrator speak?", "options": ["English", "Hindi", "Both"], "detail": "It decides who can find it."}]}
CHOOSE = {"say": "I looked for names people can say out loud and nobody uses on YouTube.", "choose": {"ask": "Which name do you want?", "pick": 1, "because": "It says both halves in two words, and it is easy to say in Hindi and in English.", "options": [
    {"title": "Small Blue Morning", "why": "Warm, and it fits a daily video. A little long for a search box."}, {"title": "Quiet Orbit", "why": "Calm and space in two words. Easy to say and to spell."},
    {"title": "Breathe From Here", "why": "Clear about wellbeing, says nothing about space."}, {"title": "Pale Dot Daily", "why": "Space people get it at once. Others may not."}]}, "ready": [], "yours": []}
READY = {"say": "The words for the page are written, so opening it is mostly pasting.", "choose": None, "ready": [
    {"title": "Channel description", "text": "One real picture from space and one small idea for a calmer day, every morning. Every picture is credited and every idea has its source below the video."},
    {"title": "First line under each video", "text": "Today's picture: {name}, {who took it}. Today's idea comes from {source}."}],
    "yours": [{"text": "Open the page, sign in, and type Quiet Orbit as the name", "link": "https://www.youtube.com/create_channel"}, {"text": "Paste the description, and save"}],
    "minutes": 8, "tell": "What address did YouTube give the channel?", "then": "I put the address on everything the team makes, and Omar starts on the scripts."}
ADVICE = {"advice": "Both", "because": "The picture is the same, so a second voice costs little and doubles who can find it.", "options": []}


def dated(d):
    day = lambda n: time.strftime("%Y-%m-%d", time.localtime(time.time() + n * 86400))    # noqa: E731
    return {**d, "steps": [{**s, "due": day(0 if s.get("due") == "TODAY" else int(s["due"]))} if s.get("due") else s for s in d["steps"]]}


def answer(text):
    if "Their companies, with who is in them" in text:
        return dated(DRAFT)
    if '"advice"' in text:
        return ADVICE
    if '"yours"' in text:
        time.sleep(2.5)
        return READY if "They chose:" in text else CHOOSE
    if '"ways"' in text:
        return WAYS
    if '"open"' in text:
        return CLEAR
    if '"verdict"' in text:
        return {"verdict": "you", "why": "It is yours."}
    return {}


class Stand(BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def do_GET(self):
        self.send_response(200)
        self.end_headers()
        self.wfile.write(b'{"data":[{"id":"fake-1"}]}')

    def do_POST(self):
        body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        text = "\n".join(str(m.get("content") or "") for m in body["messages"])
        out = json.dumps(answer(text))
        chunk = lambda d, f=None: ("data: " + json.dumps({"id": "x", "object": "chat.completion.chunk", "model": "fake-1", "choices": [{"index": 0, "delta": d, "finish_reason": f}]}) + "\n\n").encode()  # noqa: E731
        self.send_response(200)
        if body.get("stream"):
            self.send_header("Content-Type", "text/event-stream")
            self.end_headers()
            self.wfile.write(chunk({"role": "assistant", "content": out}) + chunk({}, "stop") + b"data: [DONE]\n\n")
        else:
            self.end_headers()
            self.wfile.write(json.dumps({"choices": [{"message": {"role": "assistant", "content": out}, "finish_reason": "stop"}]}).encode())


SEED = r'''
from agentos import company, config as cfgmod
from agentos.memory import Store
cfg, store = cfgmod.load_config(), Store()
company.create(cfg, store, "Open Air", "Writes and sends a weekly newsletter about living well")
plan = company.normalize({"company": {"name": "Open Air", "about": "Writes and sends a weekly newsletter about living well"}, "departments": [{"name": "Writing", "people": [
  {"name": "nora", "title": "Editor", "soul": "You plan and edit each issue.", "tools": ["recall"]}, {"name": "omar", "title": "Writer", "soul": "You write clear, warm pieces.", "tools": ["recall"]}]}]})[0]
company.apply(cfg, store, plan)
cfgmod.save_config(cfg)
'''
K = ".win .k"


async def shot(p, size, name, root=None, wait=900):
    await p.wait_for_timeout(wait)
    await p.screenshot(path=str(OUT / f"{name}-{size}.png"))
    if root is not False:
        m = await p.evaluate(base.MEASURE, [root, 43.5])
        check(not m["wide"], f"{size} {name}: nothing wider than the screen {m['wide'] or ''}")
        check(not m["hit"], f"{size} {name}: no control on another {m['hit'][:3] or ''}")
        if size == "phone":
            check(not m["small"], f"{size} {name}: every control is a fingertip tall {m['small'][:4] or ''}")


async def seen(p, k, text, secs=20):
    """Wait for words on the page; when they don't come, say what the page complained about."""
    try:
        await k.get_by_text(text).first.wait_for(timeout=secs * 1000)
    except Exception:
        await p.screenshot(path=str(OUT / "stuck.png"))
        now = await p.evaluate("async()=>{const o={now:JSON.stringify((GOALS.one||{}).now||GOALS.one||null)};for(const u of ['/api/box','/api/goals/'+GOALS.id])try{const r=await fetch(u);o[u]=r.status+' '+(await r.text()).slice(0,300)}catch(e){o[u]=String(e)}return o}")
        raise SystemExit(f"never saw “{text}”. The page said: {p.errs}. {json.dumps(now, indent=1)}") from None


async def until(p, what, fn, secs=12):
    ok = False
    for _ in range(int(secs * 5)):
        ok = bool(fn())
        if ok:
            break
        await p.wait_for_timeout(200)
    check(ok, "use: " + what)


async def desk(pw):
    b = await pw.chromium.launch()
    p = await base.page(b, "desk")
    k = p.locator(K).first
    btn = lambda name: k.get_by_role("button", name=name, exact=True).first      # noqa: E731
    await p.evaluate(f"()=>{{goalStartNew({json.dumps(WISH)})}}")
    await btn("Make a plan").click()
    await k.get_by_text("Question 1 of 2").wait_for()
    await shot(p, "desk", "1-asks")
    await btn("You choose").click()
    await btn("Almost nothing").click()
    await k.get_by_role("button", name="Go with this one").wait_for()
    await shot(p, "desk", "2-ways")
    await btn("Go with this one").click()
    await k.get_by_text("Who should do this?").wait_for()
    await shot(p, "desk", "3-plan")
    await btn("Add them").click()
    await shot(p, "desk", "4-plan-agreed")
    await btn("Keep this goal").click()
    await k.locator("[data-goalnow=step]").wait_for()
    g = lambda: next(x for x in call("GET", "/api/goals")["goals"])              # noqa: E731
    gid = g()["id"]
    one = lambda: call("GET", f"/api/goals/{gid}")                               # noqa: E731
    check(one()["company_name"] == "Open Air" and "video-maker" in json.dumps(call("GET", "/api/subagents")), "use: the missing person is on the company's team, and the goal is the company's")
    await shot(p, "desk", "5-its-part-first", wait=300)
    await seen(p, k, "Which name do you want?")
    await shot(p, "desk", "6-names")
    check(await k.locator(".k-btn.primary").count() == 1, "one thing to press first")
    await k.locator("[data-goal=take]").click()
    await seen(p, k, "Ready for you")
    await shot(p, "desk", "7-ready")
    check(one()["now"]["help"]["choice"] == "Quiet Orbit", "use: the name taken is on the record")
    for t in ("What Bento does", "What it has", "How it’s going"):
        await k.get_by_role("tab", name=t).click()
        await shot(p, "desk", "8-" + t.split()[-1].lower())
    await k.get_by_role("tab", name="The plan").click()
    await k.get_by_label("What address did YouTube give the channel?").fill("youtube.com/@quietorbit")
    await k.locator("[data-goal=did]").click()
    await until(p, "done, with what came of it", lambda: any(s["state"] == "done" and "quietorbit" in s["note"] for s in one()["steps"]))
    await k.locator("[data-goalnow=question]").wait_for(timeout=20000)
    await seen(p, k, "Bento would say “Both”")
    await shot(p, "desk", "9-question")
    # the same goal in the Goals scene: answered there
    await p.evaluate(base.CLOSE)
    await p.evaluate("()=>setImmersiveScene('goals')")
    await p.locator(".gb [data-go]").first.wait_for(timeout=20000)
    for _ in range(240):                                 # the server takes the finished pictures; software drawing needs a while
        if len(call("GET", "/api/box")["picture"]["shots"]) >= 2:
            break
        await p.wait_for_timeout(500)
    await p.evaluate("()=>gbLoad()")
    await shot(p, "desk", "10-scene", False, 2500)
    await p.locator(".gb [data-go^='goal:']").first.click()
    await p.locator(".gb-in").get_by_text("Bento has a question for you").wait_for()
    await shot(p, "desk", "11-scene-inside", False, 1500)
    await p.evaluate("()=>document.querySelector('.gb-thought').scrollIntoView()")
    moved = await p.evaluate("()=>{const o=[];for(let e=document.querySelector('.gb-in').parentElement;e;e=e.parentElement)if(e.scrollTop)o.push((e.id||e.className||e.tagName)+' '+e.scrollTop);return o}")
    check(not moved, f"desk: reading down the panel leaves the scene where it is {moved or ''}")
    await shot(p, "desk", "12-scene-thought", False, 700)
    await p.locator(".gb-in").get_by_label("How you would rather see it").fill("a garden path")
    await p.locator(".gb-in").get_by_role("button", name="Show me").click()
    await until(p, "said in words, it is shown another way", lambda: next(c for c in call("GET", "/api/box")["cells"] if c["kind"] == "goal")["thing"] == "stones")
    await p.locator(".gb-in").get_by_role("button", name="Hindi").click()
    await until(p, "the question answered on the scene itself", lambda: any(s["kind"] == "question" and s["note"] == "Hindi" for s in one()["steps"]))
    await shot(p, "desk", "13-scene-after", False, 1800)
    check(not p.errs, f"desk: no errors on the page {p.errs[:2] or ''}")
    await b.close()
    return gid


async def phone(pw, gid):
    b = await pw.chromium.launch()
    p = await base.page(b, "phone")
    s = call("GET", f"/api/goals/{gid}")["now"]["step"]["id"]
    await p.evaluate(f"()=>goalOpen('{gid}')")
    await p.wait_for_timeout(2600)
    await shot(p, "phone", "goal")
    await p.evaluate(f"()=>{{goalStartNew({json.dumps(WISH)})}}")
    await p.locator(K).first.get_by_role("button", name="Make a plan").click()
    await p.locator(K).first.get_by_text("Question 1 of 2").wait_for()
    await shot(p, "phone", "asks")
    k = p.locator(K).first
    await k.get_by_role("button", name="You choose").click()
    await k.get_by_role("button", name="You choose").click()
    await k.get_by_role("button", name="Go with this one").wait_for()
    await shot(p, "phone", "ways")
    await k.get_by_role("button", name="Go with this one").click()
    await k.get_by_text("Who should do this?").wait_for()
    await shot(p, "phone", "plan")
    d = {**dated(DRAFT)}
    got = call("POST", "/api/goals", {"title": "A second channel", "target": "Fifty people", "plan": d["steps"][:3], "company": "none"})["goal"]["id"]
    await p.evaluate(f"()=>goalOpen('{got}')")
    await seen(p, k, "Which name do you want?")
    await shot(p, "phone", "names")
    await k.get_by_role("button", name="Breathe From Here").click()
    await seen(p, k, "Ready for you")
    await shot(p, "phone", "ready")
    check(call("GET", f"/api/goals/{got}")["now"]["help"]["choice"] == "Breathe From Here", "use: another name taken on the phone")
    check(not p.errs, f"phone: no errors on the page {p.errs[:2] or ''}")
    await b.close()
    return s


async def main():
    from playwright.async_api import async_playwright
    home = OUT / "home"
    shutil.rmtree(home, ignore_errors=True)
    home.mkdir(parents=True)
    threading.Thread(target=ThreadingHTTPServer(("127.0.0.1", AI), Stand).serve_forever, daemon=True).start()
    env = {k: v for k, v in os.environ.items() if not k.startswith("AGENTOS_")}
    env.update(AGENTOS_HOME=str(home), HOME=str(home), AGENTOS_VAULT_KEYRING="0", AGENTOS_NO_ACCOUNT_STEP="1", PYTHONPATH=str(TREE))
    (home / "config.json").write_text(json.dumps({
        "port": PORT, "setup_complete": True, "agent_name": "Bento", "workspace": str(home / "work"), "netwatch": {"mode": "off"}, "browser": {"auto": False}, "pool": {"on": False},
        "engine": "aria", "default_model": "custom/fake-1", "pricing_skip": ["custom/fake-1"], "memory": {"auto_learn": False}, "selfcheck": {"on": False}, "suggest": {"on": False},
        "providers": {"custom": {"enabled": True, "base_url": f"http://127.0.0.1:{AI}/v1", "api_key": "", "models": ["fake-1"]}}}))
    py = os.environ.get("GOALS_PYTHON", sys.executable)
    got = subprocess.run([py, "-c", SEED], cwd=TREE, env=env, capture_output=True, text=True)
    if got.returncode:
        raise SystemExit(got.stderr[-3000:])
    log = (OUT / "server.log").open("w")
    srv = subprocess.Popen([py, "-m", "agentos", "serve", "--port", str(PORT), "--host", "127.0.0.1"], cwd=TREE, env=env, stdout=log, stderr=log)
    try:
        for _ in range(200):
            try:
                call("GET", "/api/goals", t=2)
                break
            except Exception:                                         # noqa: BLE001
                time.sleep(0.25)
        async with async_playwright() as pw:
            gid = await desk(pw)
            await phone(pw, gid)
    finally:
        srv.terminate()
        try:
            srv.wait(15)
        except Exception:                                             # noqa: BLE001
            srv.kill()
    print("\nFINDINGS", json.dumps(FINDINGS, indent=1))


if __name__ == "__main__":
    asyncio.run(main())
