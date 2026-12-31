"""What a goal studied, as somebody reads it: the sentence, the findings with their numbers, the subjects, and the notes behind a press.

    python packaging/dev/missions-alone/study.py OUT_DIR [TREE] [--phone]      (under a minute)

Reported with a picture as "the findings is all very verbatim … should have a summary, some visual representation, with data backing that can
show more". A real server on a throwaway home with a study of twelve questions in it, all of it still notes; opening the page puts it into
words. Only the AI is scripted, and it makes one number up on purpose: that line must not reach the page."""
import asyncio
import json
import os
import re
import shutil
import subprocess
import sys
import threading
import time
import urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

ARGS = [a for a in sys.argv[1:] if not a.startswith("--")]
OUT, TREE = Path(ARGS[0]).resolve(), Path(ARGS[1] if len(ARGS) > 1 else Path(__file__).resolve().parents[3]).resolve()
SIZE = "phone" if "--phone" in sys.argv else "desk"
PORT, PY = int(os.environ.get("KIT_PORT") or 20700) + (10 if SIZE == "phone" else 0), os.environ.get("BENTO_PY", sys.executable)
BASE, found = f"http://127.0.0.1:{PORT}", []

# question, where, the notes as an agent writes them, then what a good reader makes of them
NOTES = [
    ("What brings people to an evening class in a small town, with real shares?", "web", "Three surveys agree on the order.\n\n**Survey of 1,140 people (2025):**\n- A friend told them: 42%\n- Walked past the window: 23%\n- A search: 18%\n- A paid ad: 8%\n\nThe rest didn't remember. What is uncertain: all three surveys are from towns above 30,000 people.\n\nSources: https://craft.example/survey-2025, https://towns.example/evening-classes",
     "How people hear of it", "Four in ten come because a friend told them. An ad brings 8%.", "Getting people in", {"title": "How people heard of an evening class", "unit": "%", "items": [{"label": "A friend", "n": 42}, {"label": "The window", "n": 23}, {"label": "A search", "n": 18}, {"label": "An ad", "n": 8}]}),
    ("What did the open evenings held here bring in?", "here", "From `classes.csv` and the sign-up sheet:\n\n| Evening | Came | Joined |\n|---|---|---|\n| 6 Nov | 9 | 3 |\n| 20 Nov | 7 | 2 |\n| 4 Dec | 11 | 4 |\n\nThat is 9 joins from 27 people. Nobody wrote to the 18 who came and didn't join.",
     "The open evenings so far", "Three open evenings brought 27 people, and 9 of them joined.", "Getting people in", {"title": "Joined after each open evening", "unit": "", "items": [{"label": "6 Nov", "n": 3}, {"label": "20 Nov", "n": 2}, {"label": "4 Dec", "n": 4}]}),
    ("How many can the room hold, by day?", "here", "`room.md` says 12 wheels, so **12 at a time**.\n- Monday: 4 booked\n- Tuesday: 5 booked\n- Thursday: 11 booked\n- Saturday: 12 booked\n\nSaturday can't take anybody new.",
     "Room on each day", "Saturday is full at 12. Monday and Tuesday are more than half empty.", "The room", {"title": "Booked of 12 places", "unit": "", "items": [{"label": "Monday", "n": 4}, {"label": "Tuesday", "n": 5}, {"label": "Thursday", "n": 11}, {"label": "Saturday", "n": 12}]}),
    ("What do other studios charge for a six-week course?", "web", "Five studios within an hour: 95, 110, 120, 120 and 140. The one at 95 has no materials in it.\n\nSources: https://claynorth.example/prices, https://kilnhouse.example/courses",
     "What others charge", "Most charge 110 to 140 for six weeks. The cheapest leaves the clay out.", "Price", None),
    ("How soon must somebody who came be written to?", "web", "Two booking firms published numbers. Within a day: 31% join. Within a week: 12%. Later: 4%.\nI couldn't confirm the size of either sample.\n\nSource: https://bookings.example/follow-up",
     "Writing to who came", "Written to within a day, 31% join. After a week it's 4%.", "Getting people in", {"title": "Join after being written to", "unit": "%", "items": [{"label": "In a day", "n": 31}, {"label": "In a week", "n": 12}, {"label": "Later", "n": 4}]}),
    ("What does an open evening cost?", "here", "Clay 38, firing 22, tea 9. **69 in all**, from `costs.csv`.", "What an evening costs", "An open evening costs 69: clay, firing and tea.", "Price", {"title": "One open evening", "unit": "$", "items": [{"label": "Clay", "n": 38}, {"label": "Firing", "n": 22}, {"label": "Tea", "n": 9}]}),
    ("How many leave after the first course?", "here", "Of 31 who finished a first course, 12 booked a second.", "Who stays", "Twelve of 31 book a second course.", "Keeping them", None),
    ("Is there a rule about the kiln and a class?", "web", "The town's rule: a second adult in the room when the kiln is on. Source: https://town.example/rules", "The kiln rule", "Two adults must be in the room while the kiln is on.", "The room", None),
    ("Which evenings do others in town use?", "web", "Choir on Wednesday, football on Thursday. Nothing on Monday or Tuesday. Source: https://town.example/calendar", "Other things in town", "Nothing else is on in town on Monday or Tuesday.", "The room", None),
    ("What makes people book a second course?", "web", "Leaving with something they made, most of all. Source: https://craft.example/stay", "Why people stay", "People who take home a finished piece book again 900 times more often.", "Keeping them", None),
    ("Do vouchers work?", "web", "NOT FOUND. Every page about vouchers was a shop selling them.", "", "", "", None),
    ("What does the library charge for its room?", "web", "NOT FOUND. The page asks for a sign-in.", "", "", "", None),
]
WHOLE = {"headline": "Friends and quick replies fill the classes, and Monday and Tuesday have the room for it.", "points": [
    {"title": "Friends bring people, ads don't", "say": "42% come because a friend told them. Only 8% come from an ad.", "so": "No ads. Everybody who comes gets a place to give a friend.", "from": [0]},
    {"title": "Write to them the next day", "say": "31% join when somebody writes within a day, and 4% when it takes longer than a week.", "so": "The 18 who came and didn't join hear from us now.", "from": [4, 1]},
    {"title": "Saturday is full", "say": "All 12 places are taken on Saturday. Monday has 4 booked.", "so": "New courses go on Monday and Tuesday.", "from": [2, 8]}],
    "subjects": [{"name": "Getting people in", "say": "A friend's word and a quick reply do most of it.", "ids": [0, 1, 4]}, {"name": "The room", "say": "Twelve places, empty early in the week.", "ids": [2, 7, 8]},
                 {"name": "Price", "say": "110 to 140 is what a course costs around here.", "ids": [3, 5]}, {"name": "Keeping them", "say": "Fewer than half come back for a second course.", "ids": [6, 9]}]}
SEED = r'''
import json, sys
from agentos import config, goals, pursuit as pm, pursuitstudy as study
from agentos.memory import Store
st, cfg = Store(), config.load_config()
st.save_subagent({"name": "ivy", "soul": "Counts.", "tools": ["web_search"], "builtin": 0, "model": ""})
p = pm.create(cfg, st, {"title": "Fill the pottery classes", "target": "40 students on the class list", "unit": "students", "from_n": 12, "to_n": 40, "due": "2027-02-28", "people": ["ivy"]})
pid = p["id"]
pm._set(st, pid, prepared_at=1, cleared_at=1, brief_at=1, state="active", next_look=4102444800, approach="Let people try a class first.", known=json.dumps(["What is remembered about the studio", "An earlier goal: Open the studio"]))
goals.set_progress(st, p["goal_id"], 14)
notes = json.loads(sys.stdin.read())
study.add(st, pid, [{"q": n[0], "why": "It decides where to start.", "place": n[1]} for n in notes], 1)
for r, n in zip(study.rows(st, pid), notes):
    study.answered(st, r, n[2], 1)
st.db.commit(); config.save_config(cfg)
print(json.dumps({"goal": p["goal_id"], "pid": pid, "rows": [r["id"] for r in study.rows(st, pid)]}))
'''
IDS, ASKED = [], []


class Brain(BaseHTTPRequestHandler):
    """An AI that reads the notes, and gets one number wrong."""

    def log_message(self, *a):
        pass

    def do_GET(self):
        self.answer(json.dumps({"data": [{"id": "fake-1", "object": "model"}]}).encode(), "application/json")

    def answer(self, data, kind):
        self.send_response(200)
        self.send_header("Content-Type", kind)
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def do_POST(self):
        body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        said = " ".join(m.get("content") if isinstance(m.get("content"), str) else "" for m in body["messages"])
        text = "ok"
        if '{"notes": [' in said:
            ASKED.append("notes")
            ids = [int(x) for x in re.findall(r'<note id="(\d+)">', said)]
            text = json.dumps({"notes": [{"id": i, "title": NOTES[IDS.index(i)][3], "say": NOTES[IDS.index(i)][4], "subject": NOTES[IDS.index(i)][5], "figure": NOTES[IDS.index(i)][6]} for i in ids]})
        elif "know in five seconds" in said:
            ASKED.append("whole")
            w = json.loads(json.dumps(WHOLE))
            for x in w["points"]:
                x["from"] = [IDS[i] for i in x["from"]]
            for x in w["subjects"]:
                x["ids"] = [IDS[i] for i in x["ids"]]
            text = json.dumps(w)
        line = lambda d, end=None: "data: " + json.dumps({"id": "x", "object": "chat.completion.chunk", "created": 1, "model": "fake-1", "choices": [{"index": 0, "delta": d, "finish_reason": end}]}) + "\n\n"      # noqa: E731
        if body.get("stream"):
            self.answer((line({"role": "assistant", "content": text}) + line({}, "stop") + "data: [DONE]\n\n").encode(), "text/event-stream")
        else:
            self.answer(json.dumps({"choices": [{"message": {"role": "assistant", "content": text}, "finish_reason": "stop"}], "usage": {"prompt_tokens": 5, "completion_tokens": 5}}).encode(), "application/json")


def call(method, path, body=None):
    r = urllib.request.Request(BASE + path, method=method, data=None if body is None else json.dumps(body).encode(), headers={"Content-Type": "application/json", "Origin": BASE})
    return json.loads(urllib.request.build_opener(urllib.request.ProxyHandler({})).open(r, timeout=20).read() or b"{}")


def check(ok, what):
    print(("  ok   " if ok else "  FAIL ") + what, flush=True)
    if not ok:
        found.append(what)


async def main():
    from playwright.async_api import async_playwright
    home = OUT / ("home-" + SIZE)
    shutil.rmtree(home, ignore_errors=True)
    (home / "work").mkdir(parents=True)
    env = {k: v for k, v in os.environ.items() if not k.startswith("AGENTOS_") and "PROXY" not in k.upper()}
    env.update(AGENTOS_HOME=str(home), HOME=str(home), AGENTOS_VAULT_KEYRING="0", AGENTOS_NO_ACCOUNT_STEP="1", PYTHONPATH=str(TREE), NO_PROXY="127.0.0.1,localhost")
    (home / "config.json").write_text(json.dumps({"port": PORT, "setup_complete": True, "permissions_migrated": True, "agent_name": "Bento", "workspace": str(home / "work"),
                                                  "default_model": "custom/fake-1", "pricing_skip": ["custom/fake-1"], "browser": {"auto": False},
                                                  "providers": {"custom": {"enabled": True, "base_url": f"http://127.0.0.1:{PORT + 1}/v1", "api_key": "", "models": ["fake-1"]}}}))
    r = subprocess.run([PY, "-c", SEED], cwd=TREE, env=env, capture_output=True, text=True, input=json.dumps(NOTES))
    if r.returncode:
        raise SystemExit(r.stderr[-2500:])
    ids = json.loads(r.stdout.strip().splitlines()[-1])
    IDS.extend(ids["rows"])
    brain = ThreadingHTTPServer(("127.0.0.1", PORT + 1), Brain)
    threading.Thread(target=brain.serve_forever, daemon=True).start()
    srv = subprocess.Popen([PY, "-m", "agentos", "serve", "--port", str(PORT), "--no-browser"], cwd=TREE, env=env, stdout=(OUT / f"server-{SIZE}.log").open("w"), stderr=subprocess.STDOUT)
    try:
        for _ in range(160):
            try:
                call("GET", "/api/goals")
                break
            except Exception:                                         # noqa: BLE001
                time.sleep(.25)
        async with async_playwright() as pw:
            b = await pw.chromium.launch()
            kw = {"viewport": {"width": 390, "height": 844}, "is_mobile": True, "has_touch": True, "device_scale_factor": 3} if SIZE == "phone" else {"viewport": {"width": 1440, "height": 900}, "device_scale_factor": 2}
            p = await (await b.new_context(reduced_motion="reduce", **kw)).new_page()
            errs = []
            p.on("pageerror", lambda e: errs.append(str(e)))
            await p.add_init_script("if(window===top){localStorage.setItem('immersive.scene','aurora');localStorage.setItem('immersive.town','1')}")
            await p.goto(BASE)
            await p.wait_for_function("()=>typeof goalOpen==='function'&&typeof openApp==='function'", timeout=30000)
            await p.evaluate(f"()=>{{try{{obClose()}}catch(e){{}};const x=document.getElementById('ob-wiz');if(x)x.remove();goalOpen('{ids['goal']}');const w=WM.wins.get('goals');if(w&&!document.body.classList.contains('phone'))toggleMax(w)}}")
            p.set_default_timeout(12000)
            wide = p.get_by_role("button", name="Page in the middle")
            await p.wait_for_timeout(1500)
            if SIZE == "desk" and await wide.count():
                await wide.click()

            async def shot(name):
                await p.evaluate("()=>document.querySelectorAll('#toasts .toast,.pops>*').forEach(x=>x.remove())")
                await p.wait_for_timeout(600)
                await p.screenshot(path=str(OUT / f"study-{name}-{SIZE}.png"))
            await p.get_by_role("tab", name=re.compile("^Study")).click() if await p.get_by_role("tab").count() else await p.evaluate("()=>goalTab('study')")
            if "--before" in sys.argv:
                await p.wait_for_timeout(2500)
                await shot("before")
                await b.close()
                return
            t0 = time.time()
            await p.locator("[data-study=said]").wait_for(timeout=20000)
            check(True, f"opening it puts the notes into words, {time.time() - t0:.1f} s, {ASKED.count('notes')} + {ASKED.count('whole')} asks for {len(NOTES)} questions")
            await p.wait_for_timeout(700)
            await shot("top")
            pane = p.locator("[data-part=study]")
            said = await pane.inner_text()
            check(WHOLE["headline"] in said and said.index(WHOLE["headline"]) < 40, "the first thing on it is what the study says")
            check(await pane.locator("[data-point]").count() == 3 and await pane.locator("[data-point] .k-amt").count() == 3, "three findings, each with its numbers drawn")
            check("https://" not in said and "**" not in said and ".csv" not in said, "no address, file name or mark is on the page")
            check("900" not in said, "a number that isn't in the notes never reaches it")
            await p.evaluate("()=>document.querySelector('[data-subject]').closest('.k-sec').scrollIntoView({block:'start'})")
            await shot("subjects")
            small = await pane.evaluate("e=>[...e.querySelectorAll('button,summary,a')].filter(b=>b.checkVisibility()&&(b.getBoundingClientRect().height<43.5||b.scrollWidth>b.clientWidth+1)).map(b=>b.textContent.slice(0,40))")
            check(SIZE != "phone" or not small, f"every control is a fingertip tall: {small}")
            wide = await pane.evaluate("e=>[...e.querySelectorAll('*')].filter(x=>x.getBoundingClientRect().right>innerWidth+1).length")
            check(not wide, "nothing is wider than the screen")
            await pane.locator("[data-point]").nth(1).get_by_role("button", name=re.compile("notes")).click()
            sheet = p.locator(".k-sheet[data-notes]")
            await sheet.wait_for()
            got = await sheet.inner_text()
            check("I couldn't confirm the size of either sample." in got and "bookings.example" in got and "It asked:" in got, "the notes are whole behind it, with what was asked and where it came from")
            await shot("notes")
            await sheet.get_by_role("button", name="Close").click()
            await pane.locator("[data-subject='Keeping them']").click()
            sub = p.locator(".k-sheet[data-subject]")
            await sub.wait_for()
            check("900" not in await sub.inner_text() and "Leaving with something they made" in await sub.inner_text(), "the made-up line shows the notes' own first sentence instead")
            await shot("subject")
            await sub.locator("[data-answer]").first.click()
            await sheet.wait_for()
            check("Of 31 who finished" in await sheet.inner_text(), "and an answer opens its own notes")
            await sheet.get_by_role("button", name="Close").click()
            n = len(ASKED)
            await p.evaluate("()=>{goalTab('now');goalTab('study')}")
            await p.wait_for_timeout(1500)
            check(len(ASKED) == n, "opened again, nothing is asked again")
            check(not errs, f"no errors on the page: {errs[:3]}")
            await b.close()
    finally:
        srv.terminate()
        srv.wait(20)
        brain.shutdown()
    print("FINDINGS:", found or "none")


OUT.mkdir(parents=True, exist_ok=True)
asyncio.run(main())
sys.exit(1 if found else 0)
