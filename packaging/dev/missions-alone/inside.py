"""A mission that works inside its limits, watched from the page and from a phone.

    .venv/bin/python packaging/dev/missions-alone/inside.py OUT_DIR [TREE]

Reported as "the agents are running the python code directly and asking the users to accept again and again" and "it
doesn't say properly what is happening". A real `bento serve` on a throwaway home, a scripted model (this file with
`brain`), a stand-in connected service (outbox_mcp.py) and a stand-in Telegram that keeps every message. The same
mission works out a price twice, reading replies from outside and running calculations: first asked each time, then
with one yes. It counts the cards, photographs the banner in each state at both sizes, and asks it questions on the
page, on the phone and from the terminal. TREE is the code to run (run it from a frozen copy)."""
import asyncio
import json
import os
import re
import shutil
import subprocess
import sys
import threading
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
PRICE = "Set a price for the Thursday class that fills all 40 places"
STEPS = [("list_dir", {"path": "."}), ("read_file", {"path": "classes.csv"}), ("mcp_outbox_read_replies", {}),
         ("run_python", {"code": "import csv\nrows = list(csv.DictReader(open('classes.csv')))\nfor p in sorted({r['price'] for r in rows}):\n    got = [int(r['came']) for r in rows if r['price'] == p]\n    print(p, sum(got) / len(got))"}),
         ("run_python", {"code": "import csv\ncost = sum(float(r['cost']) for r in csv.DictReader(open('costs.csv')))\nprint('one evening costs', cost)"}),
         ("run_python", {"code": "for price, came in ((18, 34), (22, 31), (26, 19)):\n    print(price, came, price * came - 310)"}),
         ("run_python", {"code": "came = {18: 34, 22: 31, 26: 19}\nprint('places left at 22:', 40 - came[22])"})]


def brain(port):
    import uvicorn
    from fastapi import FastAPI, Request
    from fastapi.responses import StreamingResponse
    app = FastAPI()
    text = lambda c: " ".join(x.get("text", "") for x in c if isinstance(x, dict)) if isinstance(c, list) else str(c or "")         # noqa: E731

    def reply(body):
        msgs = body.get("messages", [])
        words = "\n".join(text(m.get("content")) for m in msgs if m.get("role") != "tool")
        tools = {(t.get("function") or t).get("name") for t in body.get("tools") or []}
        did = [tc["function"]["name"] for m in msgs if m.get("role") == "assistant" for tc in (m.get("tool_calls") or [])]
        if not tools:
            if "<record>" in words:
                q = words.rsplit("Their question:", 1)[-1].lower()
                return ("26 brought only 19 people, so an evening made less than at 22. That's from the class list, over three evenings at each price, so it's a small sample."
                        if "26" in q else "It has worked out what each price brought in and is choosing between 18 and 22. The class list says 22 kept 31 people and 18 kept 34."), None
            if "CLEAR ENOUGH TO START" in words:
                return json.dumps({"blanket": False, "settled": [{"about": k, "is": "as they said", "from": "you"} for k in ("who", "account")], "ask": []}), None
            if "HOW WILL THIS BE DONE" in words:
                return json.dumps({"way": "Compare what each price brought in, then try the best one.", "ways": [], "people": [], "code": False, "services": [], "keeps": [], "rules": [], "stops": "", "odds": ""}), None
            if "WHAT MUST BE KNOWN" in words:
                return json.dumps({"questions": [{"q": "What did each price bring in so far?", "why": "It is the only evidence there is", "where": "here"}]}), None
            if "Write the working plan" in words:
                return json.dumps({"approach": "Compare what each price brought in, then try the best one.", "beliefs": [{"text": "22 fills nearly as many places as 18", "sure": 55, "evidence": "31 people against 34", "wrong_if": "fewer than 28 come at 22"}],
                                   "missing": [], "now": {"n": 31, "source": "the class list"}}), None
            if "JUDGE THIS STEP" in words:
                return json.dumps({"actual": 22, "source": "the class list", "words": "At 22 an evening makes the most, and 31 of 40 places fill.", "now": {"n": 31, "source": "the class list"},
                                   "beliefs": [{"n": 1, "sure": 75, "evidence": "it held over three evenings"}], "new_belief": None}), None
            if "What should happen next?" in words:
                n = words.count("Work out which price")
                return json.dumps({"going": "The list has three evenings at each of three prices, and nobody has compared them.", "options": [
                    {"title": "Work out which price earns most", "brief": "Work out which price earns most from classes.csv and costs.csv, and check the replies.", "value": 5, "evidence": 4, "cost": 1, "risk": 1, "why": "The numbers are already here"},
                    {"title": "Ask the students what they'd pay", "brief": "Draft a question.", "value": 3, "evidence": 2, "cost": 2, "risk": 2, "why": "People say one thing and do another"},
                    {"title": "Try 26 again", "brief": "Try 26.", "value": 2, "evidence": 1, "cost": 3, "risk": 3, "why": "It brought 19 people the last time"}],
                    "pick": 1, "why": "It costs nothing and it decides the price.", "expect": {"what": "the best price", "low": 18, "high": 24, "unit": "", "judge_in_minutes": 1 if n else 1},
                    "wake_in_minutes": 1440, "wake_why": "The next evening is on Thursday", "ask": {"q": "Would you hold a second class if this one fills?", "why": "It decides whether a lower price is worth it", "choices": ["Yes, on Mondays", "No, one is enough"]},
                    "then": {"title": "Put 22 on the next invitation", "why": "It is the first evening it can be tried"}, "reached": False, "reachable": True}), None
            return "ok", None
        if "finish" in tools:
            if "delegate" not in did:
                return "", ("delegate", {"subagent": "analyst", "task": "Study: say what each price brought in." if "Study for this goal" in words else "Work out which price earns most, and check the replies."})
            return "", ("finish", {"summary": "Q1\nThree evenings at each price: 34 came at 18, 31 at 22 and 19 at 26 (classes.csv). Prices nearby: https://example.org/evening-classes" if "Study for this goal" in words else
                                   "FINISHED\n\n22 earns the most: 372 an evening after costs, against 302 at 18 and 184 at 26."})
        if "mission_status" in tools:                                  # the lead, asked in chat or on a phone
            if "mission_status" not in did:
                return "", ("mission_status", {"mission": "Thursday", "part": "thinking" if "why" in words.lower() else "now"})
            got = " ".join(text(m.get("content")) for m in msgs if m.get("role") == "tool")
            return ("It chose to work out which price earns most, because the numbers were already here. It also weighed asking the students, and trying 26 again." if "It chose" in got else "It's " + got.split("\n")[1][:200].lower() if "\n" in got else got[:200]), None
        if "run_python" in tools and "Work out which price" in words and "Study:" not in words:
            n = len(did)
            return ("22 earns the most: 372 an evening after costs.", None) if n >= len(STEPS) else ("", STEPS[n])
        return "34 came at 18, 31 at 22 and 19 at 26.", None

    def chunk(delta, finish=None):
        return "data: " + json.dumps({"id": "x", "object": "chat.completion.chunk", "model": "fake-1", "choices": [{"index": 0, "delta": delta, "finish_reason": finish}]}) + "\n\n"

    @app.get("/v1/models")
    async def models():
        return {"data": [{"id": "fake-1", "object": "model"}]}

    @app.post("/v1/chat/completions")
    async def chat(req: Request):
        body = await req.json()
        said, call = reply(body)
        await asyncio.sleep(1.6 if call else 0.6)
        if not body.get("stream"):
            return {"id": "x", "object": "chat.completion", "model": "fake-1", "choices": [{"index": 0, "finish_reason": "stop", "message": {"role": "assistant", "content": said}}], "usage": {"prompt_tokens": 900, "completion_tokens": 100, "total_tokens": 1000}}

        async def gen():
            yield chunk({"role": "assistant", "tool_calls": [{"index": 0, "id": f"call_{time.time_ns()}", "type": "function", "function": {"name": call[0], "arguments": json.dumps(call[1])}}]} if call else {"role": "assistant", "content": said})
            yield chunk({}, "tool_calls" if call else "stop")
            yield "data: [DONE]\n\n"
        return StreamingResponse(gen(), media_type="text/event-stream")
    uvicorn.run(app, host="127.0.0.1", port=port, log_level="warning")


if len(sys.argv) > 2 and sys.argv[1] == "brain":
    brain(int(sys.argv[2]))
    raise SystemExit

sys.argv = [sys.argv[0], *sys.argv[1:]]
import run as R                                                        # noqa: E402  (its page, its checks, its call)

OUT, TREE, PY, PORT, check, call = R.OUT, R.TREE, R.PY, R.PORT, R.check, R.call
CHAT = 777
UPD: list = []
SENT: list = []
NEXT = [100]


def telegram(port):
    import uvicorn
    from fastapi import FastAPI, Request
    app = FastAPI()

    @app.api_route("/bot{token}/{method}", methods=["GET", "POST"])
    async def api(token: str, method: str, req: Request):
        try:
            b = await req.json()
        except Exception:                                             # noqa: BLE001
            form = await req.form()                                                       # one that comes with a picture or a file is a form
            b = {**req.query_params, **{k: v for k, v in form.items() if isinstance(v, str)}, "file": getattr(form.get("document"), "filename", "")}
            b["reply_markup"] = json.loads(b["reply_markup"]) if b.get("reply_markup") else {}
        if method == "getMe":
            return {"ok": True, "result": {"id": 1, "is_bot": True, "username": "bento_bot", "first_name": "Bento"}}
        if method == "getUpdates":
            off, t0 = int(b.get("offset") or 0), time.time()
            UPD[:] = [u for u in UPD if u["update_id"] >= off]
            while time.time() - t0 < min(float(b.get("timeout") or 0), 2) and not UPD:
                await asyncio.sleep(0.2)
            return {"ok": True, "result": list(UPD)}
        if method in ("sendMessage", "sendPhoto"):
            NEXT[0] += 1
            SENT.append({"at": time.time(), "id": NEXT[0], "text": str(b.get("text") or b.get("caption") or ""), "rows": (b.get("reply_markup") or {}).get("inline_keyboard") or []})
            return {"ok": True, "result": {"message_id": NEXT[0], "chat": {"id": CHAT}, "date": int(time.time())}}
        if method == "sendDocument":
            NEXT[0] += 1
            SENT.append({"at": time.time(), "id": NEXT[0], "text": str(b.get("caption") or ""), "rows": [], "file": b.get("file") or "?"})
            return {"ok": True, "result": {"message_id": NEXT[0], "chat": {"id": CHAT}, "date": int(time.time())}}
        return {"ok": True, "result": {"message_id": int(b.get("message_id") or 0)} if method == "editMessageText" else True}
    uvicorn.run(app, host="127.0.0.1", port=port, log_level="warning")


def tap(m, data):
    NEXT[0] += 1
    UPD.append({"update_id": NEXT[0], "callback_query": {"id": str(NEXT[0]), "data": data, "from": {"id": CHAT, "is_bot": False, "first_name": "Ada"},
                                                         "message": {"message_id": m["id"], "text": m["text"], "chat": {"id": CHAT, "type": "private"}, "date": int(time.time())}}})


def say(text):
    NEXT[0] += 1
    SENT.append({"at": time.time(), "id": NEXT[0], "text": text, "rows": [], "me": True})
    UPD.append({"update_id": NEXT[0], "message": {"message_id": NEXT[0], "date": int(time.time()), "text": text, "from": {"id": CHAT, "is_bot": False, "first_name": "Ada"},
                                                  "chat": {"id": CHAT, "type": "private", "first_name": "Ada"}}})


SEED = f'''
from agentos import company, config as c
from agentos.memory import Store
cfg, store = c.load_config(), Store()
company.create(cfg, store, "Clay Room", "Pottery classes in the evening", "Fill every evening class by spring")
store.save_subagent({{"name": "analyst", "soul": "Counts and compares what worked.", "tools": ["list_dir", "read_file", "run_python", "mcp_outbox_read_replies", "recall", "save_report"], "builtin": 0, "model": ""}})
company.add_person(cfg, store, cfg["company"]["id"], "analyst", "Numbers")
cfg["company"]["desktop"] = {{"theme": "porcelain", "scenes": {{"1": "aurora"}}, "kept": True}}
c.save_config(cfg)
from agentos import scripts
CODE = {{"price-test": "# What each price brought in, evening by evening\\nimport argparse, csv\\na = argparse.ArgumentParser(); a.add_argument('--file'); a.add_argument('--cost', type=float)\\ng = a.parse_args()\\nrows = list(csv.DictReader(open(g.file)))\\nfor p in sorted({{r['price'] for r in rows}}):\\n    got = [int(r['came']) for r in rows if r['price'] == p]\\n    print(p, sum(got) / len(got) * float(p) - g.cost)\\n",
        "class-list-check": "# Names that are on the list twice\\nimport argparse, csv, collections\\na = argparse.ArgumentParser(); a.add_argument('--file')\\ng = a.parse_args()\\nprint([n for n, c in collections.Counter(r['evening'] for r in csv.DictReader(open(g.file))).items() if c > 1])\\n"}}
for n, h, w, i in (("price-test", "Prices", "What an evening makes at each price", [{{"name": "file", "kind": "file", "about": "the class list"}}, {{"name": "cost", "kind": "number", "about": "what an evening costs"}}]),
                   ("class-list-check", "Class list", "Finds names that are on the list twice", [{{"name": "file", "kind": "file", "about": "the class list"}}])):
    got = scripts.save(cfg, store, n, h, CODE[n], w, i, by="analyst")
    assert got["ok"], got
scripts.approve(cfg, store, "price-test", via="Files")
store.tg_upsert_chat({CHAT}, 'Ada', '', 'private')
store.tg_set_allowed({CHAT}, 1, by='the run')
'''


async def main():
    from playwright.async_api import async_playwright
    home = OUT / "home"
    shutil.rmtree(home, ignore_errors=True)
    work = home / "work"
    work.mkdir(parents=True)
    (work / "classes.csv").write_text("evening,price,came\n" + "\n".join(f"2026-1{m}-{d:02d},{p},{n}" for m, d, p, n in
                                      ((0, 1, 18, 34), (0, 8, 18, 35), (0, 15, 18, 33), (0, 22, 22, 31), (0, 29, 22, 30), (1, 5, 22, 32), (1, 12, 26, 19), (1, 19, 26, 18), (1, 26, 26, 20))) + "\n")
    (work / "costs.csv").write_text("what,cost\nroom,120\nclay,130\nfiring,60\n")
    env = {k: v for k, v in os.environ.items() if not k.startswith("AGENTOS_") and "PROXY" not in k.upper()}
    env.update(AGENTOS_HOME=str(home), HOME=str(home), AGENTOS_VAULT_KEYRING="0", AGENTOS_NO_ACCOUNT_STEP="1", PYTHONPATH=str(TREE), NO_PROXY="127.0.0.1,localhost",
               AGENTOS_TELEGRAM_API=f"http://127.0.0.1:{PORT + 2}")
    (home / "config.json").write_text(json.dumps({
        "port": PORT, "setup_complete": True, "permissions_migrated": True, "agent_name": "Bento", "workspace": str(work), "default_model": "custom/fake-1", "netwatch": {"mode": "off"},
        "browser": {"auto": False}, "pool": {"on": False}, "autonomy": "balanced", "sandbox": {"root": str(work)}, "memory": {"inject_facts": 0, "auto_learn": False},
        "pricing": {"custom/fake-1": {"in": 0, "out": 0}}, "pricing_skip": ["custom/fake-1"], "telegram": {"enabled": True, "bot_token": "1:T", "owner_chat_id": CHAT, "status_messages": False, "live_steps": False},
        "mcp_servers": {"outbox": {"transport": "stdio", "command": PY, "args": f"{HERE / 'outbox_mcp.py'} {home / 'sent.jsonl'}", "enabled": True}},
        "providers": {"custom": {"enabled": True, "base_url": f"http://127.0.0.1:{PORT + 1}/v1", "api_key": "", "models": ["fake-1"]}}}))
    got = subprocess.run([PY, "-c", SEED], cwd=TREE, env=env, capture_output=True, text=True)
    if got.returncode:
        raise SystemExit(got.stderr[-2000:])
    threading.Thread(target=telegram, args=(PORT + 2,), daemon=True).start()
    procs = [subprocess.Popen([PY, str(HERE / "inside.py"), "brain", str(PORT + 1)], env=env, stdout=(OUT / "brain.log").open("w"), stderr=subprocess.STDOUT),
             subprocess.Popen([PY, "-m", "agentos", "serve", "--port", str(PORT), "--host", "127.0.0.1", "--no-browser"], cwd=TREE, env=env, stdout=(OUT / "server.log").open("w"), stderr=subprocess.STDOUT)]
    cards = {"n": 0, "seen": set()}
    try:
        for _ in range(200):
            try:
                if any(s.get("status") == "connected" for s in call("GET", "/api/mcp", t=3).get("servers") or []):
                    break
            except Exception:                                         # noqa: BLE001
                pass
            time.sleep(0.25)
        async with async_playwright() as pw:
            b = await pw.chromium.launch()
            d, m = await R.page(b, "desk"), await R.page(b, "phone")
            pid = call("POST", "/api/pursuits", {"title": PRICE, "target": "All 40 places taken", "measure": "Names on the class list", "unit": "places", "from_n": 19, "to_n": 40, "company": "Clay Room",
                                                 "services": ["outbox"], "free": False})["pursuit"]["id"]
            one = lambda: call("GET", f"/api/pursuits/{pid}")          # noqa: E731
            for p in (d, m):
                await p.evaluate(f"()=>pursuitOpen('{pid}')")

            async def both(name, wait=900):
                await d.wait_for_timeout(wait)
                for p, z in ((d, "desk"), (m, "phone")):
                    await p.evaluate("()=>{" + R.CLEAR + "goalRoot().scrollTop=0}")
                    await p.wait_for_timeout(250)
                    await p.screenshot(path=str(OUT / f"{name}-{z}.png"))
                    x = await p.evaluate(R.MEASURE, ["none", 43.5])
                    check(not x["wide"] and not x["hit"] and not (z == "phone" and x["small"]), f"{z} {name}: fits, nothing on another, every control a fingertip {[v for v in x.values() if v][:2] or ''}")

            async def until(what, fn, secs=90):
                ok, t0 = None, time.time()
                while time.time() - t0 < secs and not ok:
                    ok = fn()
                    await d.wait_for_timeout(200)
                check(bool(ok), what)
                return ok or {}
            state = lambda *w: (s := one()["status"])["state"] in w and s   # noqa: E731
            await until("it says it is studying", lambda: state("studying"))
            await both("studying")
            await until("a calculation after outside words stops for a yes, and the banner says so", lambda: state("yes") and one()["status"]["card"])
            await d.locator(".k-now .approval").wait_for(timeout=9000)
            await both("needs-yes")
            check(await d.locator(".approval:visible").count() == 1, "there is one card, inside the banner, and no copy floating over it")
            check(any("run" in x["text"].lower() and x["rows"] for x in SENT), "the same card is on the phone, with buttons")
            # answered one at a time, as it was: every calculation asks
            for _ in range(3):
                s = await until("a card", lambda: (s := state("yes")) and s["card"] and s["card"] not in cards["seen"] and s, 40)
                cards["seen"].add(s["card"])
                await d.locator(f"[id='ap-{s['card']}']").first.wait_for(timeout=9000)
                if len(cards["seen"]) < 3:
                    await d.locator(".k-now .approval button", has_text="Only this once").click()
            print(f"       asked each time: {len(cards['seen'])} cards for three calculations")
            await d.locator(".k-now .approval .allow").click()
            await until("one press on that card and it works without asking", lambda: not one()["free"]["asks"])
            await until("the step goes on by itself", lambda: state("working", "thinking", "asleep", "question"), 30)
            await both("after-one-yes", 300)
            await until("the step ends", lambda: one()["did"] and not one()["step"], 90)
            # the same work again, now with the one yes: no card at all
            call("POST", f"/api/pursuits/{pid}/do", {"action": "next-now", "text": "Work out which price earns most, once more"})
            await until("it is working", lambda: state("working") and len((one()["step"] or {}).get("rows") or []) >= 4, 60)
            await both("working")
            t0, asked = time.time(), 0
            while one()["step"] and time.time() - t0 < 90:
                asked += bool(one()["status"]["card"])
                await d.wait_for_timeout(300)
            check(asked == 0, f"the same seven steps with the one yes: {asked} cards")
            await until("then it has a question", lambda: state("question"), 60)
            await both("question")
            q = await until("the question is on the phone, with its answers to tap or in words", lambda: next((x for x in SENT if "second class" in x["text"]), None), 90)
            if q.get("rows"):
                tap(q, q["rows"][0][0]["callback_data"])
                await until("a tap on the phone answers it", lambda: not any("second class" in a["title"] for a in one()["waiting"]), 40)
            say("Why did the Thursday mission do that?")
            a = await until("asked on Telegram, it answers from its own record", lambda: next((x for x in SENT if not x.get("me") and "It chose" in x["text"]), None), 60)
            print("       on Telegram:", a.get("text", "")[:160])
            await d.evaluate("()=>goalTab('think')")
            await d.locator("[data-mind=open]").first.click()
            await d.get_by_label("Ask it, or tell it something").fill("Why not 26?")
            await d.locator("[data-talk=ask]").click()
            await until("asked on its page, it answers there", lambda: any("26 brought" in t["a"] for t in one()["talk"]), 40)
            await until("after answering it goes back to sleep, or to its question", lambda: state("asleep", "question"), 60)
            print("       it says:", {k: one()["status"].get(k) for k in ("state", "title", "line", "also")}, "looks", one().get("limits"))
            await both("answered", 2500)
            for part in ("thinking", "ran", "data", "knows"):
                for p, z in ((d, "desk"), (m, "phone")):
                    await p.evaluate(f"()=>{{pursuitTab('{part}');setTimeout(()=>{{const s=document.querySelector('[data-ran] .k-bar button:last-child');if(s&&'{part}'==='ran'&&s.textContent.startsWith('Show'))s.click()}},1500);setTimeout(()=>document.querySelector('.win .k-tabs').scrollIntoView(),2500)}}")
                await d.wait_for_timeout(3400)
                for p, z in ((d, "desk"), (m, "phone")):
                    await p.screenshot(path=str(OUT / f"{part}-{z}.png"))
            for name, js in (("files", "openApp('files');setTimeout(()=>{const h=[...document.querySelectorAll('h2')].find(x=>/cripts/.test(x.textContent));if(h)h.scrollIntoView()},1500)"), ("script", "scriptOpen('price-test')"),
                             ("approvals", "document.querySelectorAll('.k-scrim').forEach(x=>x.remove());openApp('policies');PERM.tab='approvals';refreshApp('permissions')")):
                for p, z in ((d, "desk"), (m, "phone")):
                    await p.evaluate("()=>{" + js + "}")
                await d.wait_for_timeout(2800)
                for p, z in ((d, "desk"), (m, "phone")):
                    await p.screenshot(path=str(OUT / f"{name}-{z}.png"))
            check(not (d.errs + m.errs), f"no errors on the page {(d.errs + m.errs)[:2] or ''}")
            await b.close()
        cli = lambda *a: subprocess.run([PY, "-m", "agentos", "mission", *a], cwd=TREE, env=env, capture_output=True, text=True).stdout   # noqa: E731
        flow = one()["flow"]
        said = "$ bento mission look " + flow + "\n" + cli("look", flow) + "\n$ bento mission look " + flow + " thinking\n" + cli("look", flow, "thinking") + "\n$ bento mission look " + flow + " ran\n" + cli("look", flow, "ran") + \
            "\n$ bento mission ask " + flow + " \"Why not 26?\"\n" + cli("ask", flow, "Why not 26?") + "\n$ bento mission ask-each " + flow + "\n" + cli("ask-each", flow)
        (OUT / "terminal.txt").write_text(said)
        check("It chose" in said and "26 brought" in said and "before each calculation" in said, "the terminal says the same, and answers")
        (OUT / "telegram.json").write_text(json.dumps(SENT, indent=1))
    finally:
        for x in procs[::-1]:
            x.terminate()
            try:
                x.wait(15)
            except Exception:                                         # noqa: BLE001
                x.kill()
    print("\nFINDINGS", json.dumps(R.FINDINGS, indent=1))


if __name__ == "__main__":
    asyncio.run(main())
