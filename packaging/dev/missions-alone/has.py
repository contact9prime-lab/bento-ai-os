"""A goal's page, for somebody who comes back to find things: what it has so far, who is on it, a script explained before a yes,
and everything it runs said in its own chat.

    .venv/bin/python packaging/dev/missions-alone/has.py OUT_DIR [TREE]

Reported from a real goal: "I can't find things", "it should explain the script", "which agents are involved", "whatever is
getting executed by the goal should be also shown on the chat". A real server on a throwaway home with inside.py's stand-ins:
a mission reads replies from outside, saves a script in its folder, runs it, makes a file and hands back; an earlier one ran
out of time. Every press is read back from the server."""
import asyncio
import json
import re
import sys

import inside as I

SCRIPT = '''"""Works out which price earns most for one evening class.

Reads the class list and the costs, and writes one row for each price to price_check.csv."""
import argparse
import csv
from collections import defaultdict
from pathlib import Path

HERE = Path(__file__).resolve().parent


def read_evenings(path):
    """Read who came to each evening, and at what price."""
    with open(path) as f:
        return list(csv.DictReader(f))


def average_by_price(rows):
    """Average how many came at each price."""
    came = defaultdict(list)
    for r in rows:
        came[int(r["price"])].append(int(r["came"]))
    return {p: sum(n) / len(n) for p, n in sorted(came.items())}


def write_rows(made, path):
    """Write what an evening makes at each price."""
    with open(path, "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["price", "came", "makes"])
        w.writerows(made)


def main():
    ap = argparse.ArgumentParser(description="which price earns most")
    ap.add_argument("--classes", default="classes.csv")
    ap.add_argument("--costs", default="costs.csv")
    a = ap.parse_args()
    rows = read_evenings(a.classes)
    cost = sum(float(r["cost"]) for r in csv.DictReader(open(a.costs)))
    made = [(p, round(n), round(p * n - cost)) for p, n in average_by_price(rows).items()]
    write_rows(made, HERE / "price_check.csv")
    best = max(made, key=lambda x: x[2])
    print(f"{best[0]} earns the most: {best[2]} an evening")


if __name__ == "__main__":
    main()
'''
SAID = ("It takes your class list and what an evening costs, works out how much each price brings in, and writes a small table with one line for each price. "
        "You'll know which price earns the most. Worth knowing: it writes over the last table it made.")


def brain(port):
    was = I.STEPS[:]

    class Steps(list):
        """The mission's folder is in its order, so the script is saved where a real one is."""
    I.STEPS[:] = [was[0], was[1], was[2], ("write_file", {"path": "missions/FLOW/price_check.py", "content": SCRIPT}),
                  ("run_command", {"command": "python3 missions/FLOW/price_check.py"}),
                  ("make_sheet", {"title": "Price check", "file_name": "Price check", "sheets": [{"name": "Prices", "columns": [{"name": "Price"}, {"name": "Came"}, {"name": "Makes"}],
                                                                                                   "rows": [[18, 34, 302], [22, 31, 372], [26, 19, 184]]}]})]
    import fastapi
    app = {}
    keep = fastapi.FastAPI.post

    def post(self, path, *a, **k):
        def deco(fn):
            async def chat(req: fastapi.Request):
                body = await req.json()
                words = json.dumps(body.get("messages", []))
                m = re.search(r"missions/([a-z0-9][\w-]+)/", words)
                if m:
                    app["flow"] = m[1]
                if "You explain a script to somebody" in words:
                    await asyncio.sleep(2.5)
                    return {"id": "x", "object": "chat.completion", "model": "fake-1", "choices": [{"index": 0, "finish_reason": "stop", "message": {"role": "assistant", "content": SAID}}], "usage": {}} \
                        if not body.get("stream") else stream(SAID)
                res = await fn(req)
                if hasattr(res, "body_iterator"):
                    it = res.body_iterator

                    async def swap():
                        async for x in it:
                            yield x.replace("missions/FLOW/", f"missions/{app.get('flow', 'x')}/")
                    res.body_iterator = swap()
                return res
            return keep(self, path, *a, **k)(chat)
        return deco if path.endswith("completions") else keep(self, path, *a, **k)

    def stream(said):
        async def gen():
            for d, f in (({"role": "assistant", "content": said}, None), ({}, "stop")):
                yield "data: " + json.dumps({"id": "x", "object": "chat.completion.chunk", "model": "fake-1", "choices": [{"index": 0, "delta": d, "finish_reason": f}]}) + "\n\n"
            yield "data: [DONE]\n\n"
        from fastapi.responses import StreamingResponse
        return StreamingResponse(gen(), media_type="text/event-stream")
    fastapi.FastAPI.post = post
    I.brain(port)


if len(sys.argv) > 2 and sys.argv[1] == "hasbrain":
    brain(int(sys.argv[2]))
    raise SystemExit

import os                                                              # noqa: E402
import shutil                                                          # noqa: E402
import subprocess                                                      # noqa: E402
import threading                                                       # noqa: E402
import time                                                            # noqa: E402

R, OUT, TREE, PY, PORT, check, call = I.R, I.OUT, I.TREE, I.PY, I.PORT, I.check, I.call

#: What three days of work leave behind: a mission that ran out of time with two parts done, a finding, a belief about a day that is over.
BEHIND = '''
import json, sys, time
from agentos import config as c, pursuit as pm
from agentos.memory import Store
store, pid, now = Store(), sys.argv[1], time.time()
p = pm.get(store, pid)
s = pm.order(store, p, "Compare with three other studios", "Find what three studios nearby charge.", "Their prices say what people expect to pay", "three prices", now=now - 70000, by="bento")
pm.step_set(store, s["id"], state="failed", started_at=now - 70000, ended_at=now - 68000, result="This task stopped before it was finished (timeout: exceeded max_seconds=1500 of working time). Nobody put the pieces together and nobody checked them. 2 steps had finished:\\n\\n--- 1. analyst: look ---\\nx")
pm._set(store, pid, learned=[{"text": "An evening costs 310 before anybody comes, so 18 needs 18 people to break even.", "from": "costs.csv"}, {"text": "26 brought 19 people over three evenings, the fewest of the three prices.", "from": "the class list"}])
store.db.execute("INSERT INTO pursuit_beliefs (id,pid,text,sure,evidence,wrong_if,source,cases,at) VALUES (?,?,?,?,?,?,?,?,?)", ("oldday", pid, "20 Dec 2026 is a holiday, so no class can run today.", 97, "the calendar", "the calendar changes", "guess", 1, now - 5 * 86400))
from agentos import goals
gid = p["goal_id"]
goals.chat(store, gid)
from agentos import goalaims
goalaims.put(store, gid, [{"title": "Know what each price earns", "done_when": "each price has three evenings behind it"}, {"title": "Put the best price on the next invitation", "done_when": "it is on the invitation"}, {"title": "Fill every place", "done_when": "40 names are on the list"}])
store.db.commit()
'''


OUTLINE = """() => {
  const root=goalRoot(), top=root.getBoundingClientRect().top-root.scrollTop;
  const vis=e=>e.checkVisibility()&&e.getBoundingClientRect().height>0;
  const pick=[...root.querySelectorAll('.k-head,.k-card,.k-now,.k-shelf,.k-sec,.k-note,.k-ask,.k-chat,.k-bar')].filter(vis)
    .filter(e=>!e.parentElement.closest('.k-card,.k-now,.k-sec,.k-ask,.k-chat,.k-head'));
  const blocks=pick.map(e=>{const r=e.getBoundingClientRect();return {y:Math.round(r.top-top),h:Math.round(r.height),what:(e.className.split(' ').find(c=>c.startsWith('k-'))||'')+'  '+(e.innerText||'').trim().split('\\n').slice(0,2).join(' / ')}});
  const words=(root.innerText||'').trim().split(/\\s+/).length, seen=(t=>{let n=0;const w=document.createTreeWalker(root,NodeFilter.SHOW_TEXT);
    while(w.nextNode()){const el=w.currentNode.parentElement;if(!el||!el.checkVisibility())continue;const r=el.getBoundingClientRect();if(r.bottom>0&&r.top<innerHeight&&r.height)n+=w.currentNode.textContent.trim().split(/\\s+/).filter(Boolean).length}return n})();
  return {long:root.scrollHeight,tall:root.clientHeight,screens:(root.scrollHeight/root.clientHeight).toFixed(1),blocks,words,open:seen};
}"""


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
    env.update(AGENTOS_HOME=str(home), HOME=str(home), AGENTOS_VAULT_KEYRING="0", AGENTOS_NO_ACCOUNT_STEP="1", PYTHONPATH=str(TREE), NO_PROXY="127.0.0.1,localhost", AGENTOS_TELEGRAM_API=f"http://127.0.0.1:{PORT + 2}")
    (home / "config.json").write_text(json.dumps({
        "port": PORT, "setup_complete": True, "permissions_migrated": True, "agent_name": "Bento", "workspace": str(work), "default_model": "custom/fake-1", "netwatch": {"mode": "off"},
        "browser": {"auto": False}, "pool": {"on": False}, "autonomy": "balanced", "sandbox": {"root": str(work)}, "memory": {"inject_facts": 0, "auto_learn": False},
        "pricing": {"custom/fake-1": {"in": 0, "out": 0}}, "pricing_skip": ["custom/fake-1"], "telegram": {"enabled": True, "bot_token": "1:T", "owner_chat_id": I.CHAT, "status_messages": False, "approvals": True},
        "mcp_servers": {"outbox": {"transport": "stdio", "command": PY, "args": f"{I.HERE / 'outbox_mcp.py'} {home / 'sent.jsonl'}", "enabled": True}},
        "providers": {"custom": {"enabled": True, "base_url": f"http://127.0.0.1:{PORT + 1}/v1", "api_key": "", "models": ["fake-1"]}}}))
    seed = I.SEED.replace('"save_report"]', '"save_report", "write_file", "run_command", "make_sheet"]')
    seed += '\nstore.save_subagent({"name": "price-checker", "soul": "Checks every number twice before it goes out.", "tools": ["list_dir", "read_file", "recall"], "builtin": 0, "model": "", "description": "Checks every number before it goes out."})\ncompany.add_person(cfg, store, cfg["company"]["id"], "price-checker", "Numbers")\nc.save_config(cfg)\n'
    got = subprocess.run([PY, "-c", seed], cwd=TREE, env=env, capture_output=True, text=True)
    if got.returncode:
        raise SystemExit(got.stderr[-2000:])
    threading.Thread(target=I.telegram, args=(PORT + 2,), daemon=True).start()
    procs = [subprocess.Popen([PY, str(I.HERE / "has.py"), "hasbrain", str(PORT + 1)], env=env, stdout=(OUT / "brain.log").open("w"), stderr=subprocess.STDOUT),
             subprocess.Popen([PY, "-m", "agentos", "serve", "--port", str(PORT), "--host", "127.0.0.1", "--no-browser"], cwd=TREE, env=env, stdout=(OUT / "server.log").open("w"), stderr=subprocess.STDOUT)]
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
            pid = call("POST", "/api/pursuits", {"title": I.PRICE, "target": "A price that fills all 40 places and still pays for the evening", "measure": "", "unit": "", "from_n": None, "to_n": None, "company": "Clay Room", "services": ["outbox"], "free": False})["pursuit"]["id"]
            got = subprocess.run([PY, "-c", BEHIND, pid], cwd=TREE, env=env, capture_output=True, text=True)
            check(not got.returncode, f"three days behind it {got.stderr[-600:]}")
            one = lambda: call("GET", f"/api/pursuits/{pid}")          # noqa: E731
            gid = one()["goal_id"]
            goal = lambda: call("GET", f"/api/goals/{gid}")            # noqa: E731
            for p in (d, m):
                await p.evaluate(f"()=>goalOpen('{gid}')")

            async def both(name, wait=900, near=""):
                await d.wait_for_timeout(wait)
                for p, z in ((d, "desk"), (m, "phone")):
                    await p.evaluate("([n])=>{" + R.CLEAR + "goalRoot().scrollTop=0;const e=n&&document.querySelector(n);if(e)e.scrollIntoView({block:'start'})}", [near])
                    await p.wait_for_timeout(300)
                    await p.screenshot(path=str(OUT / f"{name}-{z}.png"))
                    x = await p.evaluate(R.MEASURE, ["none", 43.5])
                    check(not x["wide"] and not x["hit"] and not (z == "phone" and x["small"]), f"{z} {name}: fits, nothing on another, every control a fingertip {(x['wide'], x['hit'][:3]) if x['wide'] or x['hit'] else ''}")

            async def until(what, fn, secs=60):
                ok, t0 = None, time.time()
                while time.time() - t0 < secs and not ok:
                    ok = fn()
                    await d.wait_for_timeout(200)
                check(bool(ok), what)
                return ok or {}
            s = await until("saving the script after outside words stops for a yes", lambda: (x := one()["status"])["state"] == "yes" and x["card"] and x)
            card = d.locator(".k-now .approval")
            await card.wait_for(timeout=9000)
            await until("the AI has explained it, with nothing pressed", lambda: True)
            await d.locator(".approval .asay:not(.wait)").first.wait_for(timeout=20000)
            await m.locator(".approval .asay:not(.wait)").first.wait_for(timeout=20000)
            words = await card.inner_text()
            (OUT / "card.txt").write_text(words)
            for w in ("a small table with one line for each price", "Read who came to each evening", "Files it is given", "Goes online", "The main part of it", "Don’t ask again in this mission", "See the whole script"):
                check(w in words, f"the card says “{w}”")
            check("/home/" not in words and "/work/missions" not in words, "no whole path on it")
            await both("script-yes")
            scroll = await card.evaluate("c=>[...c.querySelectorAll('*')].filter(e=>e.scrollHeight>e.clientHeight+4&&/auto|scroll/.test(getComputedStyle(e).overflowY)).length")
            check(scroll == 0, "nothing in the card scrolls")
            await card.locator(".amore").click()
            await both("script-whole", 300)
            await card.locator(".amore").click()
            await both("script-card", 300, ".k-now .approval")
            await card.locator(".amore").click()
            scroll = await card.evaluate("c=>[...c.querySelectorAll('*')].filter(e=>e.scrollHeight>e.clientHeight+4&&/auto|scroll/.test(getComputedStyle(e).overflowY)).length")
            check(scroll == 0 and "def average_by_price" in await card.inner_text(), "one press shows the whole script, and it still doesn't scroll")
            phone = await until("the phone's card says it in words", lambda: next((x for x in I.SENT if "price_check.py" in x["text"]), None))
            check("doesn't go online" in phone.get("text", "") and "The main part of it" in phone.get("text", ""), "the phone hears what it does and sees the main lines")
            (OUT / "phone-card.txt").write_text(phone.get("text", ""))
            await card.locator(".allow").click()
            await until("one yes, and it saves and runs it without another card", lambda: not one()["status"]["card"] and any(x["file"] == "price_check.py" for x in goal()["has"]["scripts"]))
            await until("it is working, and the page says who", lambda: any(x["now"] for x in goal()["people"][1:]))
            await both("working", 700)
            t0, asked = time.time(), 0
            while one()["step"] and time.time() - t0 < 60:
                asked += bool(one()["status"]["card"])
                await d.wait_for_timeout(300)
            check(asked == 0, f"no more cards for its scripts: {asked}")
            await until("the mission is back", lambda: one()["did"] and not one()["step"])
            await d.wait_for_timeout(2500)
            g = goal()
            check(any(f["file"] == "Price-check.xlsx" and f["group"] == 0 for f in g["has"]["files"]), "the spreadsheet the mission made is first in Files")
            check(g["has"]["counts"]["files"] >= 2 and g["has"]["counts"]["built"] >= 1 and g["has"]["counts"]["findings"] >= 2, f"the goal has files, something built and findings {g['has']['counts']}")
            for p in (d, m):
                await p.evaluate("()=>goalTab('files')")
            for kind in ("files", "built", "findings", "remembered"):
                for p in (d, m):
                    await p.locator(f".k-shelf-b[data-on={kind}]").click()
                    await p.locator(f"[data-shelf-open={kind}]").wait_for()
                await both("shelf-" + kind, 500)
            await d.locator(".k-shelf-b[data-on=findings]").click()
            await d.locator("[data-shelf-open=findings] button", has_text="Remember it").first.click()
            await until("a finding is kept in memory on one press", lambda: goal()["has"]["counts"]["remembered"] == 1)
            await d.locator(".k-shelf-b[data-on=remembered]").click()
            await both("shelf-kept", 500)
            for p in (d, m):
                await p.evaluate("()=>goalTab('now')")
            await both("page", 600)
            # one card at the top says where it stands: how far, what it needs from you, what holds it up
            for p, z in ((d, "desk"), (m, "phone")):
                top = p.locator("[data-pulse]").first
                box = await top.bounding_box()
                tall = await p.evaluate("()=>goalRoot().clientHeight")
                check(box and box["y"] < tall, f"{z}: where it stands is on the first screen")
                check("unfinished" in await top.locator(".k-holds").inner_text(), f"{z}: what holds it up is said there, with a way to it")
                check(await top.get_by_role("button", name="Answer", exact=True).count() == 1, f"{z}: its question is answered in that card")
                check(await p.get_by_role("button", name="Pause", exact=True).count() == 1, f"{z}: one Pause on the page")
            # a page that reads its data again stays where you were reading it
            for p, z in ((d, "desk"), (m, "phone")):
                await p.evaluate("()=>{goalTab('came');window._sc=()=>{const c=goalRoot().querySelector('.k-duo-p');return c&&getComputedStyle(c).overflowY==='auto'?c:goalRoot()}}")
                await p.wait_for_timeout(900)
                put = await p.evaluate("()=>{_sc().scrollTop=160;return _sc().scrollTop}")
                await p.evaluate("()=>goalLoad()")
                await p.wait_for_timeout(1500)
                at = await p.evaluate("()=>_sc().scrollTop")
                check(abs(at - put) < 20, f"{z}: the page keeps its place when it reads its data again (at {at:.0f}, was {put:.0f})")
                await p.evaluate("()=>{_sc().scrollTop=0;goalTab('now')}")
            # how much there is to take in: how many screens long the page is, and each block on it with its height
            for p, z in ((d, "desk"), (m, "phone")):
                o = await p.evaluate(OUTLINE)
                print(f"  outline {z}: {o['screens']} screens ({o['long']} px of {o['tall']}), {len(o['blocks'])} blocks, {o['words']} words, {o['open']} of them in view at the top")
                check(float(o["screens"]) <= (2.2 if z == "desk" else 5), f"{z}: the page is short enough to take in ({o['screens']} screens; it was 2.8 on a desk before the parts went into tabs)")
                for blk in o["blocks"]:
                    print(f"      {blk['h']:>5} px  {blk['what'][:90]}")
                for i in range(min(4, int(float(o["screens"])) + 1)):
                    await p.evaluate(f"()=>{{goalRoot().scrollTop={i}*goalRoot().clientHeight}}")
                    await p.wait_for_timeout(250)
                    await p.screenshot(path=str(OUT / f"whole{i}-{z}.png"))
                await p.evaluate("()=>{goalRoot().scrollTop=0}")
            for sel, name, tab in (("[data-atwork]", "doing", "way"), ("[data-team]", "team", "more"), ("[data-way]", "way", "way")):
                for p in (d, m):                               # one part at a time under the card that says where it stands
                    await p.evaluate(f"()=>goalTab('{tab}')")
                await both(name, 200, sel)
                check(await d.locator(sel).count() == 1, f"the {name} part is one tap away, on its tab")
            for p in (d, m):
                await p.evaluate("()=>goalTab('way')")
            text = await d.locator(".win .k").first.inner_text()
            check("20 Dec" not in text, "a day that is over isn't the first thing it thinks")
            check("max_seconds" not in text and "--- 1" not in text, "no error text on the page")
            cid = g["conversation_id"]
            said = [x["meta"]["goal_work"]["kind"] for x in call("GET", f"/api/conversations/{cid}")["messages"] if (x.get("meta") or {}).get("goal_work")]
            check({"out", "back"} <= set(said), f"the chat has what it ran: {said}")
            check(await d.locator(".cp-feed [data-goal-work=back]").count() >= 1, "and the panel beside the goal shows it")
            await d.evaluate(f"()=>{{openApp('chat');openConv('{cid}')}}")
            await m.evaluate(f"()=>{{openApp('chat');openConv('{cid}')}}")
            await d.wait_for_timeout(1500)
            check(await d.locator(".win .msg, .win [data-goal-work]").count() >= 2, "Chat shows the same")
            for p, z in ((d, "desk"), (m, "phone")):
                await p.evaluate("()=>{" + R.CLEAR + "}")
                await p.screenshot(path=str(OUT / f"chat-{z}.png"))
            # the same goal, understood from Telegram: its buttons, one of its files, and talking about it there
            mark = len(I.SENT)
            fresh = lambda pick: next((x for x in I.SENT[mark:] if not x.get("me") and pick(x)), None)          # noqa: E731
            btn = lambda x, word: next(b["callback_data"] for r in x["rows"] for b in r if word in b["text"])    # noqa: E731
            I.say("/goals 1")
            one_ = await until("a goal opens on Telegram with what it has", lambda: fresh(lambda x: any("Files (" in b["text"] for r in x.get("rows") or [] for b in r)))
            told = [one_]
            for word, sure in (("Files", "Price-check.xlsx"), ("Findings", "An evening costs 310"), ("Who is on it", "analyst"), ("What it thinks", "22 fills nearly")):
                I.tap(one_, btn(one_, word))
                told.append(await until(f"Telegram: {word}", lambda sure=sure, word=word: fresh(lambda x: sure in x["text"] and x is not one_ and x not in told)))
            I.tap(told[1], btn(told[1], "Price-check"))
            await until("Telegram: the spreadsheet itself arrives", lambda: "Price-check.xlsx" in json.dumps(I.SENT[mark:]) and any(x.get("file") for x in I.SENT[mark:]), 30)
            I.tap(one_, btn(one_, "Talk about it"))
            told.append(await until("Telegram: the chat becomes the goal's own", lambda: fresh(lambda x: "This chat is now about your goal" in x["text"])))
            I.say("Why did it pick 22?")
            await until("what is asked there is in the goal's own chat", lambda: any("Why did it pick 22" in x["content"] for x in call("GET", f"/api/conversations/{cid}")["messages"]), 40)
            (OUT / "telegram.json").write_text(json.dumps(told, indent=1, ensure_ascii=False))
            check(not (d.errs + m.errs), f"no errors on the page {(d.errs + m.errs)[:2] or ''}")
            await b.close()
        say = subprocess.run([PY, "-m", "agentos", "goals", "show", gid], cwd=TREE, env=env, capture_output=True, text=True)
        (OUT / "terminal.txt").write_text(say.stdout + say.stderr[-500:])
        check("FILES" in say.stdout and "WHO IS ON IT" in say.stdout, "the terminal lists the same")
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
