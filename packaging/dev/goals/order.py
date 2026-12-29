"""What each step of a goal waits for, live: a plan kept before Bento knew to ask, left alone for two minutes.

Reported as "why is bento waiting so much of time in the goals to reach to the next step, I mean somethings can be done" and "why is
it checking for 9th Jan target today". A market stall stands in for the goal in the report: three pieces of research and a table
that needs one of them, all dated tomorrow, then a trial on its own day, a check, and a step that hangs on the check.

    .venv/bin/python packaging/dev/goals/order.py OUT_DIR [TREE] [--phone] [--real]

Nobody touches anything: what began and when is read from the server, and the page is photographed. On a tree from before
goalorder.py it prints the same lines, so the two can be put side by side (nothing is a finding there). `--real` has Claude
Code sort the plan and do the work instead of the stand-in here."""
import asyncio
import json
import os
import re
import shutil
import subprocess
import sys
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import run
from run import BASE, MEASURE, OUT, PORT, TREE, call, page

REAL, SIZE = "--real" in sys.argv, "phone" if "--phone" in sys.argv else "desk"
NEW = (TREE / "agentos" / "goalorder.py").exists()
PY = os.environ.get("BENTO_PY", sys.executable)
WORK_S, FOR_S = 7, 420 if REAL else 110
found: list[str] = []

SEED = r'''
import datetime as dt, json
from agentos import config as cfgmod, goals
from agentos.memory import Store
cfg, store = cfgmod.load_config(), Store()
for n, soul in (("researcher", "You find things out and say where."), ("money-checker", "You check numbers and say what is realistic."), ("analyst", "You make tables and work out costs.")):
    store.save_subagent({"name": n, "soul": soul, "tools": [], "builtin": 0, "model": ""})
day = lambda n: (dt.date.today() + dt.timedelta(days=n)).isoformat()
g = goals.create(cfg, store, "Earn 3,000 a week from a market stall", target="An average of 3,000 a week after costs, over eight weeks", due=day(120), unit="a week after costs", from_n=0, to_n=3000,
  company="none", plan=[
  {"kind": "work", "title": "Find what a stall costs and the rules for one", "by": "researcher", "due": day(1), "detail": "Pitch fee, insurance, a food licence or not, and what a card reader takes. Short, with typical figures."},
  {"kind": "work", "title": "Check 3,000 a week against what small stalls earn", "by": "money-checker", "due": day(1), "detail": "Say what is realistic in the first two months and the biggest risks. Six lines at most."},
  {"kind": "work", "title": "Work out the costs table with the real fees", "by": "analyst", "due": day(1), "detail": "Use the fees that were found. Losing, breaking even, and the goal."},
  {"kind": "work", "title": "Write up how the first practice stall went", "by": "analyst", "due": day(11), "detail": "From the takings of that day's stall."},
  {"kind": "checkpoint", "title": "Did the practice stall make money after real costs?", "due": day(12), "detail": "Only a yes allows the yearly pitch."},
  {"title": "Pay for the yearly pitch, only if the practice made money", "due": day(14), "detail": "Not before the check is a yes."}])["goal"]
goals.hello(store, g["id"])
print(g["id"])
'''


def check(ok, words):
    print(("  ok   " if ok else "  FAIL " if NEW else "  --   ") + words, flush=True)
    if not ok and NEW:
        found.append(words)


class Brain(BaseHTTPRequestHandler):
    """An OpenAI-shaped stand-in: sorts the plan as a careful reader would, and takes a few seconds over each piece of work."""
    protocol_version = "HTTP/1.1"

    def log_message(self, *a):
        pass

    def do_GET(self):
        self._send(json.dumps({"data": [{"id": "fake-1", "object": "model"}]}), "application/json")

    def _send(self, body, kind):
        b = body.encode()
        self.send_response(200)
        self.send_header("Content-Type", kind)
        self.send_header("Content-Length", str(len(b)))
        self.end_headers()
        self.wfile.write(b)

    def do_POST(self):
        body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        said = json.dumps(body.get("messages"))
        if "put the steps of a plan in order" in said:
            text = json.dumps({"steps": [{"n": 1, "needs": [], "only_on": ""}, {"n": 2, "needs": [], "only_on": ""}, {"n": 3, "needs": [1], "only_on": ""},
                                         {"n": 4, "needs": [], "only_on": "the takings exist only after that day's stall"}, {"n": 5, "needs": [4], "only_on": ""}, {"n": 6, "needs": [5], "only_on": ""}]})
        elif "one step towards a goal" in said:
            time.sleep(WORK_S)
            text = "Pitch 45 a day, insurance 90 a year, card fees 1.7%." if "Find what a stall costs" in said.split("one step towards")[0][-600:] else "A first stall usually takes 150 to 400 a day. 3,000 a week needs five good days."
        else:
            text = "{}"
        chunk = lambda d, f=None, u=None: "data: " + json.dumps({"id": "x", "object": "chat.completion.chunk", "model": "fake-1", "choices": [] if u else [{"index": 0, "delta": d, "finish_reason": f}], **({"usage": u} if u else {})}) + "\n\n"  # noqa: E731
        if body.get("stream"):
            self._send(chunk({"role": "assistant", "content": text}) + chunk({}, "stop") + chunk({}, u={"prompt_tokens": 500, "completion_tokens": 90, "total_tokens": 590}) + "data: [DONE]\n\n", "text/event-stream")
        else:
            self._send(json.dumps({"id": "x", "model": "fake-1", "choices": [{"index": 0, "finish_reason": "stop", "message": {"role": "assistant", "content": text}}], "usage": {"total_tokens": 590}}), "application/json")


async def main():
    from playwright.async_api import async_playwright
    home = OUT / "home"
    shutil.rmtree(home, ignore_errors=True)
    (home / "work").mkdir(parents=True)
    env = {k: v for k, v in os.environ.items() if not k.startswith("AGENTOS_") and (REAL or "PROXY" not in k.upper())}
    env.update(AGENTOS_HOME=str(home), AGENTOS_VAULT_KEYRING="0", AGENTOS_NO_ACCOUNT_STEP="1", PYTHONPATH=str(TREE), NO_PROXY="127.0.0.1,localhost")
    if not REAL:
        env["HOME"] = str(home)
        threading.Thread(target=ThreadingHTTPServer(("127.0.0.1", PORT + 1), Brain).serve_forever, daemon=True).start()
    (home / "config.json").write_text(json.dumps({
        "port": PORT, "setup_complete": True, "permissions_migrated": True, "agent_name": "Bento", "workspace": str(home / "work"), "profile": "full",
        "netwatch": {"mode": "off"}, "browser": {"auto": False}, "pool": {"on": False}, "autonomy": "balanced", "sandbox": {"root": str(home / "work")},
        "memory": {"inject_facts": 0, "auto_learn": False}, **({"engine": "claude-code"} if REAL else {
            "default_model": "custom/fake-1", "pricing": {"custom/fake-1": {"in": 0, "out": 0}}, "pricing_skip": ["custom/fake-1"],
            "providers": {"custom": {"enabled": True, "base_url": f"http://127.0.0.1:{PORT + 1}/v1", "api_key": "", "models": ["fake-1"]}}})}))
    got = subprocess.run([PY, "-c", SEED], cwd=TREE, env=env, capture_output=True, text=True)
    if got.returncode:
        raise SystemExit(got.stderr[-3000:])
    gid = got.stdout.strip().splitlines()[-1]
    srv = subprocess.Popen([PY, "-m", "agentos", "serve", "--port", str(PORT), "--host", "127.0.0.1", "--no-browser"], cwd=TREE, env=env, stdout=(OUT / "server.log").open("w"), stderr=subprocess.STDOUT)
    try:
        for _ in range(160):
            try:
                call("GET", "/api/goals", t=3)
                break
            except Exception:                                         # noqa: BLE001
                time.sleep(.25)
        t0, began, back = time.time(), {}, {}
        one = lambda: call("GET", f"/api/goals/{gid}")                # noqa: E731
        most, shot, first = 0, False, one()["now"]
        async with async_playwright() as pw:
            b = await pw.chromium.launch()
            p = await page(b, SIZE)
            await p.evaluate(f"()=>goalOpen('{gid}')")

            async def snap(name, tab="", near=""):
                await p.evaluate("([tab,near])=>{if(tab)goalTab(tab);const w=goalRoot();setTimeout(()=>{const e=near&&document.querySelector(near);if(e)e.scrollIntoView({block:'start'});else if(w)w.scrollTop=0},300)}", [tab, near])
                await p.wait_for_timeout(1100)
                await p.screenshot(path=str(OUT / f"order-{name}-{SIZE}.png"))
                m = await p.evaluate(MEASURE, [None, 43.5])
                check(not m["wide"] and not m["hit"] and (SIZE == "desk" or not m["small"]), f"{SIZE} {name}: fits, nothing on another control, a fingertip tall {m['wide'] or ''}{m['hit'][:3] or ''}{m['small'][:3] if SIZE == 'phone' else ''}")
            while time.time() - t0 < FOR_S:
                g = one()
                for s in g["steps"]:
                    if s["kind"] == "work" and s["state"] in ("doing", "done") and s["title"] not in began:
                        began[s["title"]] = round(time.time() - t0)
                    if s["kind"] == "work" and s["state"] == "done" and s["title"] not in back:
                        back[s["title"]] = round(time.time() - t0)
                doing = sum(s["state"] == "doing" for s in g["steps"])
                most = max(most, doing)
                if doing >= 2 and not shot:
                    shot = True
                    await snap("working")
                    await snap("working-list", "bento", "[role=tablist]")
                if len(back) >= 3:
                    break
                await asyncio.sleep(1)
            await p.wait_for_timeout(1500)
            asked = one()
            await snap("after")
            await snap("after-plan", "plan", "[role=tablist]")
            await snap("after-list", "bento", "[role=tablist]")
            r = subprocess.run([PY, "-m", "agentos", "goals", "show", gid], cwd=TREE, env=env, capture_output=True, text=True)
            (OUT / "terminal.txt").write_text(r.stdout + r.stderr)
            check("Starts on" in r.stdout or "Starts after" in r.stdout, "terminal: bento goals show says what waits for what")
            if NEW:
                left = next(s for s in asked["steps"] if s["title"].startswith("Write up"))
                call("POST", f"/api/goals/{gid}/steps/{left['id']}", {"action": "now"})
                for _ in range(30):
                    if next(s for s in one()["steps"] if s["id"] == left["id"])["state"] != "todo":
                        break
                    time.sleep(.5)
                check(next(s for s in one()["steps"] if s["id"] == left["id"])["state"] in ("doing", "done"), "Start now starts it now")
            if NEW:
                mine = [i for i in call("GET", "/api/brief").get("items", []) if str(i.get("key", "")).startswith("goalmission:")]
                check(len(mine) == 1 and mine[0]["options"] == ["Yes, start it", "Not now"], "asked once in the Brief, so on Home and their phone too")
                await p.evaluate("()=>{goalRoot().scrollTop=0}")
                await p.locator("[data-nomission=ask]").get_by_role("button", name="Yes, start it").click()
                await p.wait_for_timeout(4000)
                m = one()
                left = [i for i in call("GET", "/api/brief").get("items", []) if str(i.get("key", "")).startswith("goalmission:") and i["state"] in ("open", "later")]
                check(bool(m.get("mission")) and not m.get("ask"), "Yes, start it starts a mission from the plan")
                await asyncio.sleep(0 if not left else 2)
                await snap("mission")
            await b.close()
        g = one()
        print(json.dumps({"asked first": {"kind": first["kind"], "title": (first.get("step") or {}).get("title"), "when": (first.get("step") or {}).get("when")}, "began after s": began, "back after s": back, "at once": most,
                          "waits": {s["title"]: s.get("wait") or s["when"] for s in asked["steps"] if s["state"] == "todo"}}, indent=1))
        check(first["kind"] != "checkpoint" and asked["now"]["kind"] != "checkpoint", f"the check in twelve days isn't asked today: {asked['now']['kind']}")
        if NEW:
            check("No mission is running" in (asked.get("ask") or "") and (asked.get("today") or "").startswith("Bento did today:"), f"it says what it did today and asks about a mission: {asked.get('today')!r}")
        check(len(back) == 3 and most >= 2, f"the three that could be done today were, {most} at once")
        check(began.get("Work out the costs table with the real fees", 0) >= back.get("Find what a stall costs and the rules for one", 1e9), "the table waited for the fees, and for nothing else")
        check("Write up how the first practice stall went" not in began, "what needs its day waits for it")
    finally:
        srv.terminate()
        try:
            srv.wait(20)
        except Exception:                                             # noqa: BLE001
            srv.kill()
    err = re.findall(r"Traceback.*", (OUT / "server.log").read_text())
    check(not err, f"no error in the server's log {err[:1] or ''}")
    print(json.dumps({"findings": len(found)}))


if __name__ == "__main__":
    asyncio.run(main())
