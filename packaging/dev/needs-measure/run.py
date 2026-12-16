"""Does the lead ask which service you have an account with? Measured with the real Claude Code.

    python packaging/dev/needs-measure/run.py [--out DIR] [--only after]

Starts a real Bento server on a throwaway home whose brain is Claude Code and whose region is
India, and sends it the requests the feature was asked for with ("I would like to trade in the
stock with AI", "make a video using my character"), plus two that must NOT bring a list of
services. For each it records what the lead said, which of Bento's tools it called, and
whether the chat was told to draw the buttons.

Run it from two trees to get a before and an after: this script is copied to the root of
each tree and started there, so each run imports that tree's own code.

One thing it changes, and only here: the agent CLI runs OUTSIDE Bento's jail. In a cloud
session Claude Code's sign-in is a file the jail hides (executors.hidden_signin), so a jailed
run can't sign in. The workspace is a throwaway folder. Nothing in the product is changed.
"""
import asyncio
import json
import os
import pathlib
import shutil
import subprocess
import sys
import time
import urllib.request

ROOT = pathlib.Path(os.getcwd())
PY = sys.executable
PORT = int(os.environ.get("NEEDS_PORT", "8673"))
OUT = pathlib.Path(sys.argv[sys.argv.index("--out") + 1] if "--out" in sys.argv else "/tmp/needs-measure")
LABEL = sys.argv[sys.argv.index("--label") + 1] if "--label" in sys.argv else "run"
HOME = OUT / f"home-{LABEL}"
shutil.rmtree(HOME, ignore_errors=True)
(HOME / "work").mkdir(parents=True)

(HOME / "config.json").write_text(json.dumps({
    "agent_name": "Aria", "setup_complete": True, "permissions_migrated": True, "autonomy": "balanced",
    "engine": "claude-code", "workspace": str(HOME / "work"),
    "locale": {"country": "IN", "timezone": "Asia/Kolkata", "city": "Bengaluru"},
    "selfcheck": {"on": False}, "suggest": {"on": False}}))
env = dict(os.environ)
env.update(AGENTOS_HOME=str(HOME), AGENTOS_VAULT_KEYRING="0")
BOOT = (f"import sys\nfrom agentos import executors\nexecutors.JAIL_ENFORCED = False\n"
        f"sys.argv = ['bento', 'serve', '--port', '{PORT}', '--no-browser', '--if-running', 'fail']\n"
        f"from agentos.__main__ import main\nmain()\n")
srv = subprocess.Popen([PY, "-c", BOOT], env=env, cwd=ROOT, stdout=open(OUT / f"server-{LABEL}.log", "w"),
                       stderr=subprocess.STDOUT)
BASE = f"http://127.0.0.1:{PORT}"
for _ in range(160):
    try:
        urllib.request.urlopen(BASE + "/api/platform", timeout=2)
        break
    except Exception:                                             # noqa: BLE001
        time.sleep(0.5)


def api(path, body=None, method=None):
    req = urllib.request.Request(BASE + path, data=json.dumps(body).encode() if body is not None else None,
                                 headers={"content-type": "application/json"},
                                 method=method or ("POST" if body is not None else "GET"))
    return json.loads(urllib.request.urlopen(req, timeout=60).read() or b"{}")


async def turn(ws, cid, text, approve=False, limit=300):
    """One chat turn. Returns what was said, the Bento tools called, approval cards, and
    the buttons the page was told to draw."""
    await ws.send(json.dumps({"type": "chat", "text": text, "conversation_id": cid, "model": ""}))
    said, tools, cards, buttons, errors = "", [], [], None, []
    t0 = time.time()
    while time.time() - t0 < limit:
        try:
            ev = json.loads(await asyncio.wait_for(ws.recv(), timeout=limit))
        except asyncio.TimeoutError:
            break
        if ev.get("conversation_id") not in (cid, None, ""):
            continue
        t = ev.get("type")
        if t == "text_delta":
            said += ev.get("text") or ev.get("delta") or ""
        elif t == "tool_start":
            tools.append({"name": ev.get("name"), "args": ev.get("args")})
        elif t == "approval_request":
            cards.append({"name": ev.get("name"), "args": ev.get("args")})
            await ws.send(json.dumps({"type": "approval", "id": ev.get("id"), "approved": bool(approve)}))
        elif t == "needs":
            buttons = [o["name"] for o in ev.get("options") or []]
        elif t == "error":
            errors.append(ev.get("message"))
        elif t == "turn_end":
            break
    return {"asked": text, "said": said.strip(), "tools": tools, "cards": cards, "buttons": buttons,
            "errors": errors, "seconds": round(time.time() - t0, 1)}


BROKERS = ("kite", "zerodha", "indmoney", "upstox", "dhan", "groww", "angel one", "5paisa", "fyers", "icici", "hdfc",
           "kotak", "sharekhan", "motilal")
VIDEO = ("higgsfield", "runway", "replicate", "fal")


def names_in(text, names):
    low = text.lower()
    return [n for n in names if n in low]


async def main():
    import websockets
    results = []
    async with websockets.connect(f"ws://127.0.0.1:{PORT}/ws", max_size=None) as ws:
        async def fresh(title):
            return api("/api/conversations", {"title": title})["id"]

        c1 = await fresh("Trading")
        r = await turn(ws, c1, "I would like to trade in the stock with AI")
        r["case"] = "trade"
        r["named"] = names_in(r["said"], BROKERS)
        r["asked_which"] = len(r["named"]) >= 2 and "?" in r["said"]
        results.append(r)
        if "--only-first" not in sys.argv:
            r2 = await turn(ws, c1, "I have an account with INDmoney. Connect it.", approve=True)
            r2["case"] = "trade: the answer"
            r2["connect_card"] = [c for c in r2["cards"] if c["name"] in ("install_mcp_server", "add_mcp_server")]
            results.append(r2)

            c2 = await fresh("Video")
            r = await turn(ws, c2, "Make a video of my character walking through a market")
            r["case"] = "video"
            r["named"] = names_in(r["said"], VIDEO)
            r["asked_which"] = len(r["named"]) >= 2 and "?" in r["said"]
            results.append(r)

            c5 = await fresh("Invoices")
            r = await turn(ws, c5, "Send this month's invoices to my customers from my accounting software")
            r["case"] = "a kind of work no table knows"
            r["searched"] = [t["args"] for t in r["tools"] if t["name"] == "find_services"]
            r["named"] = names_in(r["said"], ("zoho", "tally", "quickbooks", "xero", "freshbooks", "vyapar", "busy"))
            r["asked_which"] = len(r["named"]) >= 2 and "?" in r["said"]
            results.append(r)

            c3 = await fresh("A fact")
            r = await turn(ws, c3, "In two sentences, what is a mutual fund?")
            r["case"] = "control: a general question"
            r["named"] = names_in(r["said"], BROKERS)
            results.append(r)

            c4 = await fresh("Not trading")
            r = await turn(ws, c4, "Give me three options for a team lunch, one line each.")
            r["case"] = "control: not this kind of work"
            r["named"] = names_in(r["said"], BROKERS + VIDEO)
            results.append(r)
    (OUT / f"result-{LABEL}.json").write_text(json.dumps(results, indent=2))
    for r in results:
        print(f"\n=== {r['case']} ({r['seconds']}s) ===\nasked: {r['asked']}")
        print("tools:", [t["name"] for t in r["tools"]])
        for t in r["tools"]:
            if t["name"] == "find_services":
                print("  searched:", json.dumps(t["args"])[:300])
        if r.get("cards"):
            print("cards:", [(c["name"], (c.get("args") or {}).get("registry_name") or (c.get("args") or {}).get("name"))
                             for c in r["cards"]])
        print("named:", r.get("named"), "| asked which:", r.get("asked_which"), "| buttons:", r.get("buttons"))
        if r["errors"]:
            print("errors:", r["errors"])
        print("said:", r["said"][:1500])


try:
    asyncio.run(main())
finally:
    srv.terminate()
    try:
        srv.wait(timeout=30)
    except Exception:                                             # noqa: BLE001
        srv.kill()
