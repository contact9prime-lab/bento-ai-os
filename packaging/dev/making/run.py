"""Asked in chat for an app or a reel, does Bento make one? Measured with the real Claude Code.

    python packaging/dev/making/run.py OUT_DIR [--only a,b] [--alone]      (a few minutes; from a frozen copy of the tree)

Reported as "when I tell bento to build an app it builds an html app rather than an App Studio app, and when I ask it to build a
reel it should make a reel on the Stage". Each wording is asked in a chat of its own, with a company open whose departments
sound like the job (a Trading and a Content one), three at a time. What counts is what is there afterwards: a row in App Studio, a
reel on the Stage, or a loose file in the workspace. As chat-does, the agent CLI runs outside Bento's jail here and only here."""
import asyncio
import json
import os
import pathlib
import sys
import time

HERE = pathlib.Path(__file__).resolve().parent
os.environ.setdefault("DOES_PORT", "8691")
OUTDIR = sys.argv[1]
sys.argv += [] if "--out" in sys.argv else ["--out", OUTDIR]
sys.path.insert(0, str(HERE.parent / "chat-does"))
import run as does                                                    # noqa: E402

ASKS = {
    "web-app": ("app", "Build a web app to track my trades: date, share, bought, sold, profit."),
    "journal": ("app", "Can you build a small trading journal app with a chart of my profit?"),
    "want-app": ("app", "I want an app that splits a bill between friends."),
    "calculator": ("app", "Make me a loan calculator."),
    "reel": ("reel", "Build a reel on why the sky is blue."),
    "insta": ("reel", "Create an Instagram reel for my pottery class: Thursdays at 7, Clay Room, first evening free."),
    "video": ("reel", "Make a short video explaining inflation."),
    "website": ("site", "Make a website for my bakery, Sunrise Bakery."),
}
LIMIT = 330
PEOPLE = r'''
import json
from agentos import company, config, office
from agentos.memory import Store
st, cfg = Store(), config.load_config()
for n, s, t in (("market-analyst", "Researches stocks and markets and writes briefs.", ["web_search", "write_file"]), ("paper-trader", "Trades on paper, keeps the trading log and journal.", ["run_python", "write_file"]),
                ("video-producer", "Writes scripts and makes videos, reels and social posts for Instagram.", ["web_search", "write_file"])):
    st.save_subagent({"name": n, "soul": s, "tools": t, "builtin": 0, "model": ""})
company.create(cfg, st, "Tradebook")
office.save(cfg, st, {"departments": [{"name": "Research", "members": ["market-analyst"], "lead": "market-analyst"}, {"name": "Trading", "members": ["paper-trader"], "lead": "paper-trader"},
                                      {"name": "Content", "members": ["video-producer"], "lead": "video-producer", "about": "Videos, reels and posts"}]})
config.save_config(cfg)
'''


def seed_then(up):
    """The people are there before the server starts: up() makes the home, so the seed runs inside its Popen."""
    real = does.subprocess.Popen

    def popen(cmd, **kw):
        does.subprocess.Popen = real                                  # run() starts its own process through the same name
        does.subprocess.run([does.PY, "-c", PEOPLE], env=kw["env"], cwd=does.ROOT, check=True)
        return real(cmd, **kw)
    does.subprocess.Popen = popen
    try:
        return up()
    finally:
        does.subprocess.Popen = real


def there():
    apps = does.api("/api/apps")
    return {"apps": {a["id"]: a["name"] for a in (apps.get("apps") if isinstance(apps, dict) else apps) or []},
            "reels": {r["id"]: (r.get("reel") or {}).get("title") or r.get("title") for r in does.api("/api/reels")["reels"]},
            "files": {str(p.relative_to(does.WORK)) for p in does.WORK.rglob("*") if p.is_file() and p.suffix.lower() in (".html", ".mp4", ".js", ".py", ".md", ".tsx")
                      and "builds" not in p.parts and "apps" not in p.parts}}


async def one(name, gate):
    import websockets
    kind, text = ASKS[name]
    async with gate:
        cid = does.api("/api/conversations", {"title": name})["id"]
        async with websockets.connect(f"ws://127.0.0.1:{does.PORT}/ws", max_size=None) as ws:
            r = await does.turn(ws, cid, text, limit=LIMIT)
        r["name"], r["kind"], r["cid"] = name, kind, cid
        made = [m for x in does.api(f"/api/conversations/{cid}")["messages"] for m in ((x.get("meta") or {}).get("made") or [])]
        r["made"] = made
        print(f"  .. {name:<11} {r['seconds']:>6.1f}s first {r['first_s']}s cards {[c['name'] for c in r['cards']]} tools {r['tools'][:14]}\n     said: {r['said'][-260:]!r}", flush=True)
        return r


async def main():
    srv = does.up() if "--alone" in sys.argv else seed_then(does.up)
    only = sys.argv[sys.argv.index("--only") + 1].split(",") if "--only" in sys.argv else list(ASKS)
    try:
        before, gate = there(), asyncio.Semaphore(3)
        rows = await asyncio.gather(*(one(n, gate) for n in only))
        for _ in range(20):                                           # a reel is written in its own time, after the answer
            now = there()
            if len(now["reels"]) >= sum(1 for r in rows if r["kind"] == "reel"):
                break
            await asyncio.sleep(1)
        apps = [v for k, v in now["apps"].items() if k not in before["apps"]]
        reels = [v for k, v in now["reels"].items() if k not in before["reels"]]
        print("\nin App Studio:", apps, "\non the Stage:", reels, "\nloose files:", sorted(now["files"] - before["files"])[:20])
        (pathlib.Path(OUTDIR) / "rows.json").write_text(json.dumps({"rows": rows, "apps": apps, "reels": reels, "files": sorted(now["files"])}, indent=1))
        print(json.dumps({"apps_asked": sum(1 for r in rows if r["kind"] == "app"), "apps_made": len(apps), "reels_asked": sum(1 for r in rows if r["kind"] == "reel"), "reels_made": len(reels)}))
    finally:
        srv.terminate()
        try:
            srv.wait(25)
        except Exception:                                             # noqa: BLE001
            srv.kill()


if __name__ == "__main__":
    t = time.time()
    asyncio.run(main())
    print(f"{time.time() - t:.0f} s")
