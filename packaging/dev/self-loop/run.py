"""Live run: Bento knows itself (selfmodel.py, gaps.py, selfcheck.py, suggest.py).

    .venv/bin/python packaging/dev/self-loop/run.py [OUT_DIR]

A real Bento server on a throwaway home, a stand-in AI that answers the self-check and the
weekly reading the way a model would (and calls the real `recall` tool through the gate),
and Chromium. The home is seeded with two weeks of chats: a question asked on three mornings,
an offer left open, answers that were stopped, corrected, ended in an error or said "I can't",
and a mission somebody set up and switched off. Steps:

1. the Brief's Suggested tab shows three cards with why and what a yes would touch;
2. "Schedule it" adds the schedule; "Turn it on" enables the mission with its permissions in
   view; "Never" retires the third;
3. How I'm doing lists what the agent can do here, what isn't working and where it fell short;
4. Check now runs the plain checks and the two that ask the AI (a real tool call, a ledger row);
5. the AI stops answering: the next check files "The AI answers isn't working" in the Brief;
6. Read them now: the AI's reading, and its proposals waiting under Suggested;
7. the same two tabs on a 390px phone, and `bento self` / `bento suggest` in a terminal.

Prints FINDINGS (empty when everything held) and writes screenshots to OUT_DIR.
"""
from __future__ import annotations

import asyncio
import html
import json
import os
import shutil
import subprocess
import sys
import threading
import time
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT))
OUT = Path(sys.argv[1] if len(sys.argv) > 1 else "/tmp/self-loop-shots")
OUT.mkdir(parents=True, exist_ok=True)
for f in OUT.glob("*.png"):
    f.unlink()
PORT, BRAIN = 8661, 9481
HOME = Path("/tmp/self-loop-home")
shutil.rmtree(HOME, ignore_errors=True)
HOME.mkdir(parents=True)
PY = str(ROOT / ".venv/bin/python")

# ---------------------------------------------------------------- the stand-in AI

from fastapi import FastAPI, Request  # noqa: E402
from fastapi.responses import StreamingResponse  # noqa: E402
import uvicorn  # noqa: E402

brain = FastAPI()
STATE = {"down": False, "calls": []}
READING = {"reading": "Three things repeat. Twice you asked for a file in your workspace and I said I "
                      "couldn't reach it, when the workspace is a folder I can read. You corrected me on "
                      "which report you meant, which a remembered way of working would settle. And one "
                      "answer ended in an error with no second AI to fall back on.",
           "proposals": [
               {"kind": "way", "work": "sales reports", "how": "Read the report from the workspace folder "
                                                               "first, and ask only if it isn't there."},
               {"kind": "skill", "name": "find-a-file",
                "text": "When asked about a file:\n1. Look in the workspace with list_dir.\n"
                        "2. Search by name with search_files.\n3. Read it with read_file.\n"
                        "4. Only when none of these find it, say where you looked and ask for the path.\n"
                        "5. Never answer that you can't open a file before step 3."},
               {"kind": "grant", "principal": "*", "action": "fs.write"}]}


def _txt(c):
    return " ".join(p.get("text", "") for p in c if isinstance(p, dict)) if isinstance(c, list) else str(c or "")


def _reply(body):
    msgs = body.get("messages", [])
    system = " ".join(_txt(m.get("content")) for m in msgs if m.get("role") == "system")
    user = next((_txt(m.get("content")) for m in reversed(msgs) if m.get("role") == "user"), "")
    tools = [t.get("function", {}).get("name") for t in body.get("tools") or []]
    if "single word READY" in system:
        return "READY", None
    if "You review where an AI assistant fell short" in system:
        return json.dumps(READING), None
    if msgs and msgs[-1].get("role") == "tool":
        return "DONE", None
    if "bento-self-check" in user and "recall" in tools:
        return "", ("recall", {"query": "bento-self-check"})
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
    if STATE["down"]:
        from fastapi.responses import JSONResponse
        return JSONResponse({"error": {"message": "Incorrect API key provided", "type": "invalid_request_error"}},
                            status_code=401)
    text, call = _reply(body)
    STATE["calls"].append(call[0] if call else text[:30])

    async def gen():
        if call:
            yield _chunk({"role": "assistant", "tool_calls": [{"index": 0, "id": f"c{time.time_ns()}", "type": "function",
                                                               "function": {"name": call[0], "arguments": json.dumps(call[1])}}]})
            yield _chunk({}, "tool_calls")
        else:
            yield _chunk({"role": "assistant", "content": text})
            yield _chunk({}, "stop")
        yield "data: " + json.dumps({"id": "x", "choices": [], "usage": {"prompt_tokens": 40, "completion_tokens": 8,
                                                                          "total_tokens": 48}}) + "\n\n"
        yield "data: [DONE]\n\n"
    if body.get("stream") is False:
        msg = {"role": "assistant", "content": text}
        if call:
            msg = {"role": "assistant", "content": None, "tool_calls": [
                {"id": "c1", "type": "function", "function": {"name": call[0], "arguments": json.dumps(call[1])}}]}
        return {"id": "x", "object": "chat.completion", "model": "fake-1",
                "choices": [{"index": 0, "message": msg, "finish_reason": "tool_calls" if call else "stop"}],
                "usage": {"prompt_tokens": 40, "completion_tokens": 8, "total_tokens": 48}}
    return StreamingResponse(gen(), media_type="text/event-stream")


threading.Thread(target=lambda: uvicorn.run(brain, host="127.0.0.1", port=BRAIN, log_level="warning"), daemon=True).start()

# ---------------------------------------------------------------- the home, seeded

(HOME / "config.json").write_text(json.dumps({
    "agent_name": "Aria", "setup_complete": True, "permissions_migrated": True, "autonomy": "balanced",
    "default_model": "custom/fake-1", "workspace": str(HOME / "work"), "pricing_skip": ["custom/fake-1"],
    "providers": {"custom": {"enabled": True, "base_url": f"http://127.0.0.1:{BRAIN}/v1", "api_key": "",
                             "models": ["fake-1"]}}}))
env = {k: v for k, v in os.environ.items() if "PROXY" not in k.upper()}
env.update(AGENTOS_HOME=str(HOME), AGENTOS_VAULT_KEYRING="0", NO_PROXY="127.0.0.1,localhost")
SEED = r'''
import time, json
from agentos import config, jobs, flows
from agentos.memory import Store
cfg = config.load_config()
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
for d in (3, 2, 1):
    chat("Market movers", [("user", "What are the top movers in the Indian stock market today?", {}),
                           ("assistant", "Reliance and Infosys led the gains; the banks were flat. "
                                         "Would you like me to chart the top five against last week?", {"model": "custom/fake-1"})],
         now - d * 86400 - 3 * 3600)
chat("Sales report", [
    ("user", "Summarise the sales report for this week", {}),
    ("assistant", "I can't open that file, I don't have access to your documents.", {"model": "custom/fake-1"}),
    ("user", "no, I meant the one in the workspace folder", {}),
    ("assistant", "I'm unable to reach the workspace from here.", {"model": "custom/fake-1"}),
    ("user", "Summarise the sales report for this week", {}),
    ("assistant", "Here is a start on it.\n\n[error] The AI service didn't answer in time.", {"model": "custom/fake-1"})],
     now - 4 * 86400)
chat("Launch plan", [
    ("user", "Draft the launch plan for the spring collection", {}),
    ("assistant", "I have saved the plan as a file in your workspace.",
     {"model": "custom/fake-1", "steps": [{"type": "unbacked", "claims": ["saved a file"]}]}),
    ("user", "Make the timeline a table instead", {}),
    ("assistant", "Here is the timeline as a", {"model": "custom/fake-1", "stopped": True})],
     now - 6 * 86400)
for i in range(9):
    chat(f"Quick question {i + 1}", [("user", f"What does term number {i + 1} in the contract mean?", {}),
                                     ("assistant", "It sets out who pays for delivery.", {"model": "custom/fake-1"})],
         now - (i + 2) * 80000)
dev = next((d["id"] for d in jobs.deliveries(cfg) if d.get("ok")), "")
got = jobs.install(cfg, store, "news-watch", {"names": "Reliance Industries\nInfosys", "at": "07:30", "deliver": dev})
name = (got.get("flow") or {}).get("name") or got.get("name")
flows.set_enabled(store, name, False)
store.db.execute("UPDATE flows SET updated_at=?, created_at=? WHERE name=?", (now - 3 * 86400, now - 3 * 86400, name))
store.db.commit()
print("seeded", name)
'''
seed = subprocess.run([PY, "-c", SEED], env=env, cwd=ROOT, capture_output=True, text=True)
print(seed.stdout.strip() or seed.stderr[-600:], flush=True)

srv = subprocess.Popen([PY, "-m", "agentos", "serve", "--port", str(PORT), "--no-browser", "--if-running", "fail"],
                       env=env, cwd=ROOT, stdout=open(OUT / "server.log", "w"), stderr=subprocess.STDOUT)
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


def check(cond, good, bad=None):
    (ok if cond else finding)(good if cond else (bad or "NOT: " + good))


TERM = """<!doctype html><meta charset=utf-8><body style="margin:0;background:#111418">
<pre style="margin:0;padding:22px 26px;font:13.5px/1.5 ui-monospace,Menlo,Consolas,monospace;color:#d7dde5;white-space:pre-wrap;width:%dpx">%s</pre>"""


async def main():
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

        await boot(p)
        await p.evaluate("openApp('brief')")
        await p.wait_for_selector("[data-self-tabs]", timeout=15000)
        await p.evaluate("(()=>{const w=winsOf('brief')[0];w.el.style.left='170px';w.el.style.top='40px';"
                         "w.el.style.width='1100px';w.el.style.height='820px'})()")

        # 1. Suggested
        await p.click("[data-self-tabs] button:nth-child(2)")
        try:
            await until(p, "() => document.querySelectorAll('[data-key][data-state=open]').length >= 3", 20000)
        except TimeoutError:
            print("suggested tab:", str(await p.evaluate("() => (document.querySelector('[data-brief]')||{}).innerText"))[:600], flush=True)
            print("api:", json.dumps(await api("/api/self/suggestions?look=1"))[:900], flush=True)
            print("errs:", errs, flush=True)
            raise
        titles = await p.evaluate("() => [...document.querySelectorAll('[data-key][data-state=open] .k-card-t')].map(e=>e.textContent)")
        check(len(titles) == 3, f"three cards on the first day: {titles}", f"expected 3 cards, got {titles}")
        kinds = await p.evaluate("() => [...document.querySelectorAll('[data-key][data-state=open]')].map(e=>e.dataset.key.split(':')[0])")
        check(set(kinds) == {"flow-off", "repeat", "offer"}, f"a switched-off mission, a repeated question and an open offer: {kinds}")
        badge = await p.text_content("[data-self-tabs] .k-tab:nth-child(2) .k-n")
        check(badge == "3", f"the tab counts them: {badge}")
        grants = await p.evaluate("() => document.querySelectorAll('[data-key^=\"flow-off\"] .k-fold .k-lines>*').length")
        check(grants > 0, f"the mission's card lists what it would be allowed ({grants} lines)")
        await p.screenshot(path=str(OUT / "1-suggested.png"))

        # 2. the three answers
        tasks0 = len((await api("/api/tasks")).get("tasks") or [])
        await p.click("[data-key^='repeat'] [data-choice=approve]")
        await until(p, "() => !document.querySelector('[data-key][data-state=open][data-key^=\"repeat\"]')")
        tasks = (await api("/api/tasks")).get("tasks") or []
        check(len(tasks) == tasks0 + 1 and any("top movers" in (t.get("prompt") or "") for t in tasks),
              "Schedule it added one daily schedule with the question", f"tasks after the yes: {[t.get('prompt') for t in tasks]}")
        await p.click("[data-key^='flow-off'] [data-choice=approve]")
        await until(p, "() => !document.querySelector('[data-key][data-state=open][data-key^=\"flow-off\"]')")
        flows_now = (await api("/api/flows")).get("flows") or []
        check(any(f.get("enabled") for f in flows_now if "news" in f.get("name", "").lower() or f.get("job") == "news-watch"),
              "Turn it on enabled the mission", f"flows: {[(f.get('name'), f.get('enabled')) for f in flows_now]}")
        await p.click("[data-key^='offer'] [data-choice=never]")
        await until(p, "() => [...document.querySelectorAll('[data-brief] details.k-fold summary')].some(s=>/3 answered/.test(s.textContent))")
        ok("Never retired the third; all three are under 'answered'")
        led = (await api("/api/audit?limit=60")).get("entries") or []
        acts = sorted({r.get("action") for r in led if str(r.get("action", "")).startswith("suggest.")})
        check(acts == ["suggest.approve", "suggest.never"], f"each answer is a ledger row: {acts}", f"ledger actions: {acts}")
        await p.evaluate("document.querySelector('[data-brief] details.k-fold').open=true")
        await p.wait_for_timeout(400)
        await p.screenshot(path=str(OUT / "2-answered.png"))

        # 3. How I'm doing
        await p.click("[data-self-tabs] button:nth-child(3)")
        await until(p, "() => document.querySelectorAll('[data-gap]').length >= 4", 20000)
        tiles = await p.evaluate("() => [...document.querySelectorAll('.k-stat')].map(e=>e.textContent.trim())")
        ok(f"tiles: {tiles}")
        gk = await p.evaluate("() => [...document.querySelectorAll('[data-gap] .k-card-t')].map(e=>e.textContent[0].toLowerCase()+e.textContent.slice(1))")
        for want in ("it said it couldn't", "you corrected it", "it ended in an error", "you stopped it",
                     "it said it had done something that never ran"):
            check(want in gk, f"found: {want}", f"missing gap kind '{want}' in {gk}")
        rows = await p.evaluate("() => [...document.querySelectorAll('[data-brief] .k-row .k-row-t')].map(e=>e.textContent)")
        check("Brain" in rows and "Missions" in rows and "Telegram" in rows, f"what it can do here: {rows[:8]}")
        await p.screenshot(path=str(OUT / "3-how-im-doing.png"))

        # 4. Check now, with the AI
        await p.click("[data-brief] .k-head button.primary")
        await until(p, "() => [...document.querySelectorAll('[data-brief] .k-row .k-row-t')].some(e=>e.textContent==='The AI can use Bento’s tools'||e.textContent===\"The AI can use Bento's tools\")", 60000)
        chk = (await api("/api/self")).get("check") or {}
        by = {r["id"]: r for r in chk.get("results") or []}
        check((by.get("brain") or {}).get("state") == "ok", f"the AI answered: {(by.get('brain') or {}).get('line')}")
        check((by.get("tools") or {}).get("state") == "ok", f"and called a tool through the gate: {(by.get('tools') or {}).get('line')}",
              f"tool check: {by.get('tools')}")
        check("recall" in STATE["calls"], "the stand-in was asked to call recall, and did")
        await p.evaluate("document.querySelector('[data-brief] .k-head').scrollIntoView({block:'center'})")
        await p.wait_for_timeout(500)
        await p.screenshot(path=str(OUT / "4-self-check-passed.png"))

        # 5. the AI stops answering
        STATE["down"] = True
        run = await api("/api/self/check", {})
        by = {r["id"]: r for r in run.get("results") or []}
        check((by.get("brain") or {}).get("state") == "bad", f"the check says so: {(by.get('brain') or {}).get('line')}",
              f"brain check with the AI down: {by.get('brain')}")
        STATE["down"] = False
        await p.click("[data-self-tabs] button:nth-child(1)")
        await until(p, "() => [...document.querySelectorAll('[data-item] .k-card-t')].some(e=>/The AI answers isn.t working/.test(e.textContent))", 15000)
        ok("the Brief has 'The AI answers isn't working' under Needs you, with a door")
        door = await p.evaluate("() => !![...document.querySelectorAll('[data-item]')].find(e=>/The AI answers/.test(e.textContent)&&[...e.querySelectorAll('button')].some(b=>b.textContent==='Open it'))")
        check(door, "its card has Open it")
        await p.screenshot(path=str(OUT / "5-brief-item.png"))
        run = await api("/api/self/check", {})
        items = (await api("/api/brief")).get("items") or []
        check(not [i for i in items if "The AI answers" in i.get("title", "") and i.get("state") == "open"],
              "the next check that passed cleared it")

        # 6. the weekly reading
        await p.click("[data-self-tabs] button:nth-child(3)")
        await p.wait_for_selector("button:has-text('Read them now')", timeout=15000)
        await p.click("button:has-text('Read them now')")
        await until(p, "() => !!document.querySelector('[data-reading]')", 40000)
        by_line = await p.text_content("[data-reading]")
        check("not a measurement" in by_line and "2 proposals" in by_line, f"the reading says whose it is: {by_line.strip()[:120]}",
              f"reading line: {by_line}")
        await p.evaluate("document.querySelector('[data-reading]').scrollIntoView({block:'center'})")
        await p.wait_for_timeout(400)
        await p.screenshot(path=str(OUT / "6-weekly-reading.png"))
        await p.click("[data-self-tabs] button:nth-child(2)")
        await until(p, "() => document.querySelectorAll('[data-key][data-state=open] .k-chip.acc').length >= 2", 15000)
        ai = await p.evaluate("() => [...document.querySelectorAll('[data-key][data-state=open]')].map(e=>e.querySelector('.k-card-t').textContent)")
        check(len(ai) == 2 and not any("grant" in t.lower() for t in ai),
              f"two proposals, marked as the AI's, and the permission it asked for was dropped: {ai}", f"cards: {ai}")
        await p.screenshot(path=str(OUT / "7-proposed-by-the-ai.png"))
        await p.click("[data-key^='review'] [data-choice=approve]")
        await p.wait_for_timeout(1200)
        ways = (await api("/api/ways")).get("ways") or []
        skills = (await api("/api/skills")).get("skills") or []
        check(any("sales" in w.get("topic", "") for w in ways) or any(s.get("name") == "find-a-file" for s in skills),
              "a yes kept the way (or saved the skill)", f"ways {ways} skills {[s.get('name') for s in skills]}")

        # 7. the phone, and the terminal
        ph = await b.new_context(viewport={"width": 390, "height": 844}, device_scale_factor=3, has_touch=True, is_mobile=True)
        q = await ph.new_page()
        q.on("pageerror", lambda e: errs.append("phone: " + str(e)))
        await boot(q)
        await q.evaluate("BRIEF.tab='suggested';openApp('brief')")
        await until(q, "() => document.querySelectorAll('[data-brief] [data-key]').length >= 1", 20000)
        await q.wait_for_timeout(800)
        small = await q.evaluate("() => [...document.querySelectorAll('[data-brief] button')].filter(b=>b.offsetParent&&b.getBoundingClientRect().height<43.5).map(b=>b.textContent.trim().slice(0,20)+':'+Math.round(b.getBoundingClientRect().height))")
        check(not small, "every button on the phone's Suggested tab is at the touch floor (44px)", f"small buttons on the phone: {small}")
        wide = await q.evaluate("() => document.documentElement.scrollWidth > innerWidth + 1")
        check(not wide, "nothing runs off a 390px screen", "the page is wider than the phone")
        await q.screenshot(path=str(OUT / "8-phone-suggested.png"))
        await q.evaluate("selfTab('self')")
        await until(q, "() => document.querySelectorAll('[data-brief] .k-row').length >= 5", 20000)
        await q.wait_for_timeout(600)
        small = await q.evaluate("() => [...document.querySelectorAll('[data-brief] button')].filter(b=>b.offsetParent&&b.getBoundingClientRect().height<43.5).map(b=>b.textContent.trim().slice(0,20)+':'+Math.round(b.getBoundingClientRect().height))")
        check(not small, "and on How I'm doing", f"small buttons on the phone's How I'm doing: {small}")
        await q.screenshot(path=str(OUT / "9-phone-how-im-doing.png"))

        outs = []
        for cmd in (["self"], ["self", "gaps"], ["suggest"]):
            r = subprocess.run([PY, "-m", "agentos", *cmd], env=env, cwd=ROOT, capture_output=True, text=True)
            body = "\n".join(ln for ln in (r.stdout + r.stderr).splitlines() if "UV_NATIVE" not in ln)
            outs.append("$ bento " + " ".join(cmd) + "\n" + body.strip()[:2600])
        check("What I can do here" in outs[0] and "fell short" in outs[1], "the terminal says the same")
        t = await ctx.new_page()
        await t.set_viewport_size({"width": 1100, "height": 900})
        await t.set_content(TERM % (1040, html.escape("\n\n".join(outs))))
        await t.screenshot(path=str(OUT / "10-terminal.png"), full_page=True)
        check(not errs, "no page errors", f"page errors: {errs[:4]}")
        await b.close()


try:
    asyncio.run(main())
finally:
    srv.terminate()
    try:
        srv.wait(timeout=20)
    except Exception:                                             # noqa: BLE001
        srv.kill()
print("FINDINGS:", json.dumps(FIND, indent=1))
