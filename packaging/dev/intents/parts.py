"""Does a setup made from one sentence use every part of Bento? A test run with the real Claude Code.

    cd FROZEN_COPY && python packaging/dev/intents/parts.py OUT_DIR        (about fifteen minutes)

The setup is made from "I'm a freelance marketer and I want more clients" on a throwaway home. Then each
part is used the way a person would, and checked in the records, never by the reply:

  goals        the person's first step is done; does Bento's next step start, and who does it?
  missions     one of the company's missions is switched on and run; does it finish, and file anything?
  app studio   "build the client tracker" in chat; is there an app in App Studio?
  projects     "start a project for my first client's website" in chat; is there a project, in this company?
  integration  a stand-in Supermetrics is connected; does the company use it when asked about the ads?
  the gate     how many steps were decided, asked and refused, and which permissions exist afterwards

As chat-does, the agent CLI runs outside Bento's jail here and only here."""
import asyncio
import json
import os
import pathlib
import sqlite3
import sys
import time

HERE = pathlib.Path(__file__).resolve().parent
os.environ.setdefault("DOES_PORT", "8693")
OUTDIR = sys.argv[1]
sys.argv += ["--out", OUTDIR]
sys.path.insert(0, str(HERE.parent / "chat-does"))
import run as does                                                    # noqa: E402

SAID = "I'm a freelance marketer and I want more clients"
ROWS = []
SEEN = {}                                                              # what the pictures open: chats, the app, the project, the run


def row(part, used, proof, **more):
    ROWS.append({"part": part, "used": bool(used), "proof": proof, **more})
    print(f"  {'USED    ' if used else 'NOT USED'} {part:<12} | {proof}", flush=True)


def ledger():
    d = does.api("/api/audit?limit=2000")
    return [{k: str(r.get(k) or "") for k in ("principal", "action", "resource", "effect", "rule", "outcome")}
            for r in (d.get("entries") if isinstance(d, dict) else d) or []]


def flows():
    f = does.api("/api/flows")
    return f.get("flows") if isinstance(f, dict) else f


async def wait_for(fn, limit, every=5):
    end = time.time() + limit
    while time.time() < end:
        got = fn()
        if got:
            return got
        await asyncio.sleep(every)
    return None


async def goal_part(gid):
    g = does.api(f"/api/goals/{gid}")
    g = g.get("goal") or g
    first = g["steps"][0]
    t0 = time.time()
    does.api(f"/api/goals/{gid}/steps/{first['id']}", {"action": "done", "note":
             "I sell a monthly social media and Meta ads package at 900 USD a month, for independent cafes and bakeries in Bengaluru."})

    def moved():
        s = (does.api(f"/api/goals/{gid}").get("goal") or does.api(f"/api/goals/{gid}"))["steps"][1]
        return s if s.get("state") in ("done", "failed") else None
    s = await wait_for(moved, 600, 10)
    now = (does.api(f"/api/goals/{gid}").get("goal") or does.api(f"/api/goals/{gid}"))["steps"]
    runs = [r for r in (does.api("/api/fabric/runs").get("runs") or []) if "new-business" in str(r.get("flow") or r.get("name") or "")]
    row("goals", s and s.get("state") == "done",
        f"step 2 “{now[1]['title'][:44]}” is {now[1].get('state')} after {time.time() - t0:.0f} s; New business desk runs: {len(runs)}; "
        f"result: {str(now[1].get('result') or now[1].get('note') or '')[:160]!r}", steps=[{k: x.get(k) for k in ("title", "state", "owner", "kind")} for x in now])


async def mission_part():
    name = next(f["name"] for f in flows() if f["name"].startswith("new-client-pipeline"))
    does.api(f"/api/flows/{name}/enable", {"enabled": True})
    t0 = time.time()
    rid = does.api(f"/api/flows/{name}/run", {"surface": "gui"}).get("run_id")
    SEEN["mission"] = name

    def over():
        r = does.api(f"/api/fabric/runs/{rid}")
        r = r.get("run") or r
        return r if r.get("status") not in ("running", "queued", None) else None
    r = await wait_for(over, 600, 10) or {}
    brief = does.api("/api/brief")
    items = [i for i in (brief.get("items") or (brief.get("page") or {}).get("items") or []) if name in str(i.get("mission") or "")]
    row("missions", r.get("status") in ("ok", "done", "partial", "parked"),
        f"{name} switched on and run: {r.get('status')} after {time.time() - t0:.0f} s; Brief items from it: {len(items)}; "
        f"handed back {len(str(r.get('output') or ''))} characters", status=r.get("status"), output=str(r.get("output") or "")[:600])


async def chat_parts(ws, company):
    def fresh(t):
        return does.api("/api/conversations", {"title": t})["id"]
    # the integration, asked of the department it belongs to
    SEEN["ads"] = fresh("Ads")
    r = await does.turn(ws, SEEN["ads"], "@Campaigns what did Harbour Cafe's Meta ads return in the last 7 days? Read it from Supermetrics, don't guess.", limit=420)
    used = [x for x in ledger() if x["action"] == "mcp.use" or "supermetrics" in x["resource"].lower()]
    row("integration", any(x["effect"] == "allow" for x in used) and "3.4" in r["said"],
        f"{len(used)} ledger rows for the service, by {sorted({x['principal'] for x in used})}; the reply {'has' if '3.4' in r['said'] else 'does not have'} "
        f"the real figure; {r['seconds']} s, cards {[c['name'] for c in r['cards']]}", said=r["said"][-500:], tools=r["tools"])
    # an app, by the name the card gave it
    before = {a["id"] for a in (does.api("/api/apps").get("apps") or [])}
    r = await does.turn(ws, fresh("Tracker"), "Build the client tracker app: every client, their monthly fee, what is due this week and what is late.", limit=600)
    apps = [a for a in (does.api("/api/apps").get("apps") or []) if a["id"] not in before]
    SEEN["app"] = apps[0]["id"] if apps else ""
    row("app studio", apps, f"new in App Studio: {[a['name'] for a in apps]}; {r['seconds']} s, cards {[c['name'] for c in r['cards']]}, tools {r['tools'][:8]}",
        said=r["said"][-300:])
    # a project for the first client
    before = {p["name"] for p in (does.api("/api/projects").get("projects") or [])}
    r = await does.turn(ws, fresh("Client site"), "Start a project for my first client: a one-page website for Harbour Cafe, a cafe in Bengaluru.", limit=600)
    ps = [p for p in (does.api("/api/projects").get("projects") or []) if p["name"] not in before]
    SEEN["project"] = ps[0]["name"] if ps else ""
    row("projects", ps, f"new projects: {[(p['name'], p.get('kind'), p.get('company') or p.get('company_name')) for p in ps]}; open company {company}; "
        f"{r['seconds']} s, cards {[c['name'] for c in r['cards']]}", said=r["said"][-300:], tools=r["tools"][:12])


async def main():
    import websockets
    srv = does.up({"mcp_servers": {"supermetrics": {"command": does.PY, "args": str(HERE / "ads_mcp.py"), "enabled": True}}})
    try:
        made = does.api("/api/intents/start", {"text": SAID, "surface": "gui"})
        gid, company = made["goal"]["id"], made["company"]["name"]
        fl = flows()
        grants = does.api("/api/grants")
        grants = grants.get("grants") if isinstance(grants, dict) else grants
        row("setup", True, f"{company}: {len(made['made'])} people, {len(fl)} missions ({len([f for f in fl if f.get('enabled')])} on), goal “{made['goal']['title']}”, "
            f"{len([g for g in grants if g.get('source') in ('user', 'definition')])} permissions written")
        plan = does.api("/api/intents/preview", {"text": SAID})["plan"]
        print("  services on the card:", [(s["name"], "ready" if s["ready"] else "not connected") for s in plan["services"]], flush=True)
        async with websockets.connect(f"ws://127.0.0.1:{does.PORT}/ws", max_size=None) as ws:
            await asyncio.gather(goal_part(gid), mission_part(), chat_parts(ws, company))
        led = ledger()
        by = {}
        for x in led:
            by[x["effect"]] = by.get(x["effect"], 0) + 1
        grants = does.api("/api/grants")
        grants = grants.get("grants") if isinstance(grants, dict) else grants
        src = {}
        for g in grants:
            src[g.get("source")] = src.get(g.get("source"), 0) + 1
        row("the gate", True, f"{len(led)} ledger rows {by}; permissions now by source {src}")
        SEEN["goal"] = gid
        # the proof, photographed from this same server before it stops: each part at 1440x900 and on a phone
        import subprocess
        r = subprocess.run(["node", str(HERE / "parts.js"), does.BASE, OUTDIR, json.dumps(SEEN)], capture_output=True, text=True, timeout=400)
        print(r.stdout.strip(), r.stderr.strip()[-600:], flush=True)
    finally:
        (pathlib.Path(OUTDIR) / "parts.json").write_text(json.dumps(ROWS, indent=1))
        srv.terminate()
        try:
            srv.wait(25)
        except Exception:                                             # noqa: BLE001
            srv.kill()


if __name__ == "__main__":
    asyncio.run(main())
