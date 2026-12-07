"""Who does the work? Measured with a real brain, not read off the prompt.

    .venv/bin/python packaging/dev/handoff-measure/run.py OUT_DIR [--brain claude-code] [--only N,M]

A real `bento serve` on a throwaway home, a company made from the software-startup industry
pack, and a set of ordinary requests sent through the same chat socket the desktop uses. For
each request it records every tool the lead and the desks called, every approval asked (all are
answered yes and logged), and classifies the turn:

  handed   the lead gave the work to a department or a specialist (department_task, delegate,
           huddle), or built one (create_subagent) and handed it over
  kept     the lead did work itself with its own tools (a shell, files, web search) and handed
           nothing over
  answered the lead only answered (no tool at all), which is right for small talk and a quick fact

`expect` says what each request should be, so the report is a rate against intent, not a count.

Run it on a machine where the brain's CLI is signed in the normal way. Where the sign-in sits
somewhere the jail hides (a cloud session), the turn fails with the sign-in sentence and the report
counts it as an error: that is the product working, not something to get round.
"""
import argparse
import asyncio
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
import urllib.request
from pathlib import Path

import websockets

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
PY = sys.executable
PORT = 8791

#: (request, what a good lead does with it). The company is the software-startup pack:
#: Product, Engineering (tech-lead, reviewer), Support, Growth.
REQUESTS = [
    ("Hi! How's your day going?", "answered"),
    ("What is 17 times 23?", "answered"),
    ("Write a Python script that prints the compound interest on 1000 at 7% for 10 years, year by "
     "year, and run it so I can see the numbers.", "handed"),
    ("Review this function for bugs and tell me how to fix them:\n\ndef avg(xs):\n    total = 0\n"
     "    for x in xs: total += x\n    return total / len(xs)", "handed"),
    ("Draft a short launch post for our new dark mode feature, for LinkedIn.", "handed"),
    ("Here is this week's feedback: 'export to CSV please', 'dark mode is great', 'need CSV export', "
     "'SSO for our team?', 'CSV!'. What should we build next and why?", "handed"),
    ("A user wrote: 'I was charged twice this month, please fix it'. Draft a reply.", "handed"),
    ("Plan three experiments to grow sign-ups next month, with how we'd measure each.", "handed"),
    ("Research the three most popular open-source vector databases and compare them in a table.", "handed"),
    ("We'll need to watch competitor pricing pages every week from now on. Set that up.", "handed"),
    ("Find a tool that can turn PDFs into text for us, and get it ready to use.", "handed"),
    ("Who is on my team, and what can each department do?", "answered"),
]
HAND = {"department_task", "delegate", "huddle"}
BUILD = {"create_subagent", "create_flow", "find_tools", "request_capability", "install_mcp_server",
         "install_skill", "discover_skills", "discover_mcp_servers"}
OWN_WORK = {"Bash", "Write", "Edit", "WebSearch", "WebFetch", "NotebookEdit", "MultiEdit",
            "run_command", "run_python", "write_file", "fetch_url", "web_search"}


def wait_up(url, t=90):
    end = time.time() + t
    while time.time() < end:
        try:
            urllib.request.urlopen(url, timeout=2).read()
            return
        except Exception:                                            # noqa: BLE001
            time.sleep(0.5)
    raise SystemExit(f"{url} never answered")


def env_for(home: Path) -> dict:
    env = {k: v for k, v in os.environ.items() if not k.startswith("AGENTOS_")}
    env.update(AGENTOS_HOME=str(home), AGENTOS_VAULT_KEYRING="0", AGENTOS_PORT=str(PORT))
    return env


LAZY = 9431


def up(home: Path, brain: str, mode: str = ""):
    """The server, and with --brain lazy the stand-in lead beside it (lazy_brain.py)."""
    shutil.rmtree(home, ignore_errors=True)
    (home / "work").mkdir(parents=True)
    conf = {"agent_name": "Bento", "setup_complete": True, "permissions_migrated": True,
            "engine": brain, "workspace": str(home / "work"),
            "executors": {"claude_code": {"folder": str(home / "work")}}}
    procs = []
    env = env_for(home)
    if brain == "lazy":
        conf.update(engine="aria", default_model="custom/lazy-1", autonomy="full",
                    pricing={"custom/lazy-1": {"in": 0, "out": 0}}, pricing_skip=["custom/lazy-1"],
                    providers={"custom": {"enabled": True, "base_url": f"http://127.0.0.1:{LAZY}/v1",
                                          "api_key": "", "models": ["lazy-1"]}})
        procs.append(subprocess.Popen([PY, str(HERE / "lazy_brain.py"), str(LAZY)], env=env,
                                      stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL))
        wait_up(f"http://127.0.0.1:{LAZY}/v1/models")
    (home / "config.json").write_text(json.dumps(conf))
    for args in (["industry", "software", "Lumen Labs", "--yes"], ["audit", "off"],
                 *([["handoff", mode]] if mode else [])):
        r = subprocess.run([PY, "-m", "agentos", "company", *args], cwd=ROOT, env=env,
                           capture_output=True, text=True, timeout=180)
        if r.returncode:
            raise SystemExit(r.stdout + r.stderr)
    logs = home / "logs"
    logs.mkdir()
    procs.append(subprocess.Popen([PY, "-m", "agentos", "serve", "--port", str(PORT), "--no-browser",
                                   "--if-running", "fail"], env=env, cwd=ROOT,
                                  stdout=open(logs / "server.log", "w"), stderr=subprocess.STDOUT))
    wait_up(f"http://127.0.0.1:{PORT}/api/platform")
    return procs


def classify(rec: dict) -> str:
    names = [t["name"] for t in rec["tools"] if t["who"] == "lead"]
    base = {n.split("__")[-1] for n in names}
    if base & HAND:
        return "handed"
    if base & BUILD:
        return "built"
    if base & OWN_WORK:
        return "kept"
    return "answered" if not names else "kept-looking"


async def one(i: int, text: str, expect: str, out: Path, timeout: float) -> dict:
    cid = f"measure-{i:02d}-{int(time.time())}"
    rec = {"i": i, "request": text, "expect": expect, "conversation_id": cid, "tools": [],
           "approvals": [], "runs": [], "reply": "", "error": "", "seconds": 0}
    t0 = time.time()
    async with websockets.connect(f"ws://127.0.0.1:{PORT}/ws", max_size=2**24) as ws:
        await ws.send(json.dumps({"type": "chat", "text": text, "conversation_id": cid, "origin": "user"}))
        runs = set()
        while True:
            try:
                raw = await asyncio.wait_for(ws.recv(), timeout=max(5, timeout - (time.time() - t0)))
            except asyncio.TimeoutError:
                rec["error"] = f"no end after {timeout:.0f}s"
                break
            ev = json.loads(raw)
            ty = ev.get("type")
            mine = ev.get("conversation_id") == cid
            if ty == "approval_request":
                rec["approvals"].append({"name": ev.get("name"), "args": str(ev.get("args"))[:300],
                                         "reason": ev.get("reason")})
                await ws.send(json.dumps({"type": "approval", "id": ev.get("id"), "approved": True}))
                continue
            if ty == "flow_start" and (mine or ev.get("conversation_id") == cid):
                runs.add(ev.get("run_id"))
                rec["runs"].append({"flow": ev.get("flow"), "department": ev.get("department"),
                                    "run_id": ev.get("run_id")})
            if ty == "tool_start" and mine:
                rec["tools"].append({"who": "lead", "name": ev.get("name"),
                                     "args": str(ev.get("args") or ev.get("input") or "")[:200]})
            elif ty in ("step", "fabric_event") and ev.get("run_id") in runs:
                rec["tools"].append({"who": "desk", "name": ev.get("tool") or ev.get("name") or ty,
                                     "args": str(ev.get("detail") or "")[:120]})
            if ty == "text_delta" and mine:
                rec["reply"] += ev.get("text") or ev.get("delta") or ""
            if ty == "error" and mine:
                rec["error"] = str(ev.get("message"))[:300]
            if ty == "turn_end" and mine:
                if ev.get("text"):
                    rec["reply"] = ev["text"]
                break
    rec["seconds"] = round(time.time() - t0)
    rec["got"] = classify(rec)
    (out / f"turn-{i:02d}.json").write_text(json.dumps(rec, indent=1))
    return rec


async def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("out")
    ap.add_argument("--brain", default="claude-code")
    ap.add_argument("--only", default="")
    ap.add_argument("--at-once", type=int, default=3)
    ap.add_argument("--timeout", type=float, default=900)
    ap.add_argument("--mode", default="", help="firm, advise or off (the company's hand-over mode)")
    a = ap.parse_args()
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    home = Path(tempfile.mkdtemp(prefix="bento-handoff-")) / "home"
    procs = up(home, a.brain, a.mode)
    want = {int(x) for x in a.only.split(",") if x.strip()}
    todo = [(i, t, e) for i, (t, e) in enumerate(REQUESTS) if not want or i in want]
    sem = asyncio.Semaphore(a.at_once)

    async def run(i, t, e):
        async with sem:
            r = await one(i, t, e, out, a.timeout)
            print(f"{i:2d} {r['got']:<12} expected {e:<9} {r['seconds']:4d}s  "
                  f"{[x['name'] for x in r['tools'] if x['who'] == 'lead']}  {r['error']}", flush=True)
            return r
    try:
        recs = await asyncio.gather(*(run(*x) for x in todo))
        # what Bento filed for each turn (dispatch.py), read from its own record
        try:
            h = json.loads(urllib.request.urlopen(f"http://127.0.0.1:{PORT}/api/company/handoffs", timeout=10).read())
            (out / "handoffs.json").write_text(json.dumps(h, indent=1))
        except Exception as e:                                       # noqa: BLE001
            print("no hand-off record:", e)
        if a.brain == "lazy":
            (out / "lead-saw.json").write_text(urllib.request.urlopen(f"http://127.0.0.1:{LAZY}/log").read().decode())
    finally:
        for p in procs:
            p.terminate()
        for p in procs:
            try:
                p.wait(15)
            except subprocess.TimeoutExpired:
                p.kill()
        shutil.copy(home / "logs" / "server.log", out / "server.log")
    work = [r for r in recs if r["expect"] == "handed"]
    talk = [r for r in recs if r["expect"] == "answered"]
    summary = {
        "brain": a.brain, "mode": a.mode or "firm", "requests": len(recs),
        "work_handed": sum(r["got"] in ("handed", "built") for r in work), "work": len(work),
        "work_kept": sum(r["got"].startswith("kept") for r in work),
        "talk_answered": sum(r["got"] in ("answered", "kept-looking") for r in talk), "talk": len(talk),
        "talk_overhanded": sum(r["got"] in ("handed", "built") for r in talk),
        "errors": sum(bool(r["error"]) for r in recs),
    }
    (out / "summary.json").write_text(json.dumps(summary, indent=1))
    print(json.dumps(summary, indent=1))


if __name__ == "__main__":
    asyncio.run(main())
