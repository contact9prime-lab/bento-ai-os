"""Another company's mission asks to run code while you are doing something else.

    python packaging/dev/approval-story/run.py OUT_DIR [TREE]

A real `bento serve` on a throwaway home with two companies: Open Air is open, with a goal's page in front of the
person; Clay Room's mission runs behind it and its analyst asks to run Python. The card has to say whose work it
is, what it is for and what the code touches, with the code folded; opening Clay Room keeps the card; the answer
counts from either company. Pressed on a desktop and on a phone, and printed from the terminal. Only the AI's
answers are written here. OUT_DIR must be new or empty."""
import asyncio
import importlib.util
import json
import os
import pathlib
import subprocess
import sys
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

HERE = pathlib.Path(__file__).resolve()
spec = importlib.util.spec_from_file_location("goalsrun", HERE.parents[1] / "goals" / "run.py")
os.environ.setdefault("KIT_PORT", "18971")
base = importlib.util.module_from_spec(spec)
spec.loader.exec_module(base)
OUT, TREE, PORT, FINDINGS, check, call = base.OUT, base.TREE, base.PORT, base.FINDINGS, base.check, base.call
AI = PORT + 1
CODE = """import csv, math, pathlib, statistics

rows = list(csv.DictReader(open('prices.csv'))) if pathlib.Path('prices.csv').exists() else []
prices = [float(r['close']) for r in rows] or [101.0, 102.4, 101.8, 103.9, 104.2]
moves = [math.log(b / a) for a, b in zip(prices, prices[1:])]
spread = statistics.pstdev(moves) * math.sqrt(252)
pathlib.Path('swing.csv').write_text(f'yearly swing,{spread:.3f}\\n')
print(f'Prices swung about {spread:.0%} a year.')
"""
WHY = "Work out how much the prices swung last week, so the note can say if it was a calm one"


QUIET = CODE.replace("spread = statistics.pstdev(moves) * math.sqrt(252)", "spread = max(moves) - min(moves)")     # other code: the same again isn't asked twice
ROUND = {"n": 0}


def say(names, msgs):
    """The next step of whoever is asking: the mission hands over, its analyst runs the code, both finish."""
    used = sum(m.get("role") == "tool" for m in msgs)
    if used == 0 and "delegate" in names:
        return ("delegate", {"subagent": "maya", "task": "Work out last week's swing from the prices file."})
    if used == 0 and "run_python" in names:
        return ("run_python", {"code": QUIET if ROUND["n"] > 1 else CODE, "purpose": WHY})
    if "finish" in names:
        return ("finish", {"summary": "Last week was a calm one."})
    return "Last week was a calm one."


class Stand(BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def do_GET(self):
        self.send_response(200)
        self.end_headers()
        self.wfile.write(b'{"data":[{"id":"fake-1"}]}')

    def do_POST(self):
        body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        got = say([t["function"]["name"] for t in body.get("tools") or []], body["messages"])
        d = {"role": "assistant", "content": got} if isinstance(got, str) else {"role": "assistant", "content": "", "tool_calls": [
            {"index": 0, "id": f"c{time.time_ns()}", "type": "function", "function": {"name": got[0], "arguments": json.dumps(got[1])}}]}
        with (OUT / "calls.log").open("a") as f:
            f.write(json.dumps([got if isinstance(got, str) else got[0], [m.get("role") for m in body["messages"]], [t["function"]["name"] for t in body.get("tools") or []]]) + "\n")
        end = "stop" if isinstance(got, str) else "tool_calls"
        self.send_response(200)
        if body.get("stream"):
            self.send_header("Content-Type", "text/event-stream")
            self.end_headers()
            for delta, f in ((d, None), ({}, end)):
                self.wfile.write(("data: " + json.dumps({"id": "x", "object": "chat.completion.chunk", "model": "fake-1", "choices": [{"index": 0, "delta": delta, "finish_reason": f}]}) + "\n\n").encode())
            self.wfile.write(b"data: [DONE]\n\n")
        else:
            self.end_headers()
            self.wfile.write(json.dumps({"choices": [{"message": d, "finish_reason": end}]}).encode())


SEED = r'''
from agentos import company, config as cfgmod, flows, goals
from agentos.memory import Store
cfg, store = cfgmod.load_config(), Store()
def make(name, about, dept, people):
    company.create(cfg, store, name, about)
    company.apply(cfg, store, company.normalize({"company": {"name": name, "about": about}, "departments": [{"name": dept, "people": people}]})[0])
make("Clay Room", "Makes and sells pots, and puts a little money aside", "Money", [{"name": "maya", "title": "Analyst", "soul": "You read numbers and say what they mean.", "tools": ["run_python", "recall"]}])
sid = cfg["company"]["space_id"]
flows.save(store, {"name": "savings-watch", "title": "Watch the savings", "description": "", "mission": "Look at the prices each week and write a short note on whether the savings are safe.", "roster": ["maya"], "enabled": True})
store.db.execute("UPDATE flows SET space_id=? WHERE name='savings-watch'", (sid,)); store.db.commit()
make("Open Air", "Writes and sends a weekly newsletter about living well", "Writing", [{"name": "nora", "title": "Editor", "soul": "You plan and edit each issue.", "tools": ["recall"]}])
goals.create(cfg, store, "A daily space and wellbeing channel", target="10,000 people subscribe", due="2027-11-25", company="Open Air", unit="subscribers", from_n=0, to_n=10000,
             plan=[{"title": "Pick the name and open the channel", "due": goals.today()}])
cfgmod.save_config(cfg)
'''


async def shot(p, name, wait=700):
    await p.wait_for_timeout(wait)
    await p.screenshot(path=str(OUT / f"{name}.png"))


def waiting():
    return call("GET", "/api/fabric/approvals").get("approvals") or []


def runs():
    return call("GET", "/api/fabric/runs")["runs"]


async def ask(p):
    ROUND["n"] += 1
    call("POST", "/api/flows/savings-watch/run", {"task": ""})
    for _ in range(100):
        if waiting():
            return waiting()[0]
        await p.wait_for_timeout(200)
    raise SystemExit("nothing asked: " + json.dumps(runs())[:1500])


async def ended(p):
    for _ in range(100):
        r = [x for x in runs() if x["kind"] == "flow"]
        if r and r[0]["status"] != "running":
            return r[0]["status"]
        await p.wait_for_timeout(200)
    return "still running"


async def one(pw, size, terminal):
    b = await pw.chromium.launch()
    p = await base.page(b, size)
    gid = call("GET", "/api/goals")["goals"][0]["id"]
    await p.evaluate(f"()=>goalOpen('{gid}')")
    await p.wait_for_timeout(1500)
    a = await ask(p)
    box = p.locator(f"[id='ap-{a['id']}']").last
    await box.wait_for(state="visible", timeout=8000)
    await shot(p, f"{size}-1-asked")
    said = await box.inner_text()
    for w in ("Clay Room", "Savings watch", "Work out how much the prices swung", "prices.csv", "swing.csv", "You have another company open"):
        check(w in said, f"{size}: the card says “{w}”")
    check("csv.DictReader" not in said, f"{size}: the code is folded")
    if terminal:
        got = subprocess.run([sys.executable, "-m", "agentos", "flow", "approvals"], cwd=TREE, env=terminal, capture_output=True, text=True)
        (OUT / "terminal.txt").write_text(got.stdout + got.stderr)
        check("Clay Room" in got.stdout and "Work out how much" in got.stdout, "terminal: the same story")
    await box.locator(".amore").click()
    check("csv.DictReader" in await box.inner_text(), f"{size}: and it opens")
    await shot(p, f"{size}-2-code")
    await box.locator(".amore").click()
    if size == "phone":
        small = await box.evaluate("b=>[...b.querySelectorAll('button')].filter(x=>x.offsetParent).map(x=>[x.textContent,Math.round(x.getBoundingClientRect().height)]).filter(x=>x[1]<44)")
        check(not small, f"phone: every button is a fingertip tall {small or ''}")
    open_ = lambda: call("GET", "/api/companies")["companies"][0]["name"]        # noqa: E731
    was = open_()
    if size == "desk":
        await box.locator(".aother button").click()
        for _ in range(40):
            if open_() == "Clay Room":
                break
            await p.wait_for_timeout(200)
        check(open_() == "Clay Room", "desk: the company it is for was opened")
        await p.wait_for_timeout(4500)
        box = p.locator(f"[id='ap-{a['id']}']").last
        check(await box.is_visible(), "desk: and the card is still there")
        check(not await box.locator(".aother").is_visible(), "desk: and it no longer says another company is open")
        await shot(p, "desk-3-there")
        await box.locator(".allow").click()
        st = await ended(p)
        check(st == "ok", f"desk: yes, and the mission finished ({st})")
        call("PUT", "/api/companies/active", {"name": was})
    else:
        await box.locator(".deny:not(.always)").click()
        await ended(p)
        check(open_() == was and not waiting(), "phone: answered without leaving the company that was open")
    check(not p.errs, f"{size}: no errors on the page {p.errs[:2] or ''}")
    await b.close()


async def main():
    from playwright.async_api import async_playwright
    home = OUT / "home"
    home.mkdir(parents=True)
    threading.Thread(target=ThreadingHTTPServer(("127.0.0.1", AI), Stand).serve_forever, daemon=True).start()
    env = {k: v for k, v in os.environ.items() if not k.startswith("AGENTOS_")}
    env.update(AGENTOS_HOME=str(home), HOME=str(home), AGENTOS_VAULT_KEYRING="0", AGENTOS_NO_ACCOUNT_STEP="1", PYTHONPATH=str(TREE))
    (home / "config.json").write_text(json.dumps({
        "port": PORT, "setup_complete": True, "agent_name": "Bento", "workspace": str(home / "work"), "netwatch": {"mode": "off"}, "browser": {"auto": False}, "pool": {"on": False}, "sandbox": {"enabled": False},
        "engine": "aria", "default_model": "custom/fake-1", "pricing_skip": ["custom/fake-1"], "memory": {"auto_learn": False}, "selfcheck": {"on": False}, "suggest": {"on": False},
        "providers": {"custom": {"enabled": True, "base_url": f"http://127.0.0.1:{AI}/v1", "api_key": "", "models": ["fake-1"]}}}))
    got = subprocess.run([sys.executable, "-c", SEED], cwd=TREE, env=env, capture_output=True, text=True)
    if got.returncode:
        raise SystemExit(got.stderr[-3000:])
    log = (OUT / "server.log").open("w")
    srv = subprocess.Popen([sys.executable, "-m", "agentos", "serve", "--port", str(PORT), "--host", "127.0.0.1"], cwd=TREE, env=env, stdout=log, stderr=log)
    try:
        for _ in range(200):
            try:
                call("GET", "/api/goals", t=2)
                break
            except Exception:                                         # noqa: BLE001
                time.sleep(0.25)
        async with async_playwright() as pw:
            await one(pw, "desk", env)
            await one(pw, "phone", None)
    finally:
        srv.terminate()
        try:
            srv.wait(15)
        except Exception:                                             # noqa: BLE001
            srv.kill()
    print("\nFINDINGS", json.dumps(FINDINGS, indent=1))


if __name__ == "__main__":
    asyncio.run(main())
