"""The same with real Claude Code: a goal said in chat, one yes, and then nobody touches it.

    .venv/bin/python packaging/dev/missions-alone/real.py --out DIR [--minutes 9]

Run it from a frozen copy of the tree. Somebody who makes notebooks has three customers in a file, a page of
what worked before, and wants ten by the end of March. (A job of one sitting doesn't become a mission:
asked to sort 24 notes, the lead did it in its own turn in 21 s.) The records are read, never the reply: how each step was decided, what it expected and what came
back, how many tokens each took (that is what the daily limit is set from), and whether anything
went out without a yes. The last line is the page in words, as `bento mission show` prints it."""
import asyncio
import json
import os
import pathlib
import sys
import time

ROOT = pathlib.Path(os.getcwd())
sys.path[:0] = [str(ROOT / "packaging" / "dev" / "chat-does"), str(ROOT)]
os.environ.setdefault("DOES_PORT", "8699")
if "--out" not in sys.argv:
    sys.argv += ["--out", "/tmp/missions-alone-real"]
MINUTES = float(sys.argv[sys.argv.index("--minutes") + 1]) if "--minutes" in sys.argv else 9
import run as does  # noqa: E402

SAY = ("I sell a handmade notebook every month, 900 rupees. I have three paying customers and want ten by 31 March. The customers are in customers.csv. "
       "Work on it by yourself, day after day.")
FILES = {"customers.csv": "name,since,pays\nAsha,2026-09-02,yes\nRavi,2026-10-11,yes\nMeera,2026-11-20,yes\nTom,2026-10-01,stopped\n",
         "notes/what-worked.md": "- Asha found me at the October book fair. Two people there said they'd think about it.\n- Ravi is Asha's friend.\n"
                                "- Meera saw a photo a friend posted.\n- A 500 rupee ad in November: 40 clicks, nobody bought.\n- Tom stopped: the paper was too thin for his pen.\n"}


async def main():
    import websockets
    srv = does.up()
    try:
        for n, words in FILES.items():
            (does.WORK / n).parent.mkdir(parents=True, exist_ok=True)
            (does.WORK / n).write_text(words)
        async with websockets.connect(f"ws://127.0.0.1:{does.PORT}/ws", max_size=None) as ws:
            cid = does.api("/api/conversations", {"title": "New chat"})["id"]
            r = await does.turn(ws, cid, SAY, limit=240)
            print(f"chat: {r['seconds']} s, tools {r['tools']}, cards {r['cards']}, errors {r['errors']}\n  > " + r["said"][-700:].replace("\n", "\n  > "), flush=True)
            rows = does.api("/api/pursuits")["pursuits"]
            if not rows:
                print("NO MISSION CAME OF IT")
                return
            pid, end, shown = rows[0]["id"], time.time() + MINUTES * 60, set()
            while time.time() < end:
                v = does.api(f"/api/pursuits/{pid}")
                for x in v["log"][::-1]:
                    if x["id"] not in shown:
                        shown.add(x["id"])
                        print(f"  {time.strftime('%H:%M:%S', time.localtime(x['at']))} {x['kind']:<9}{x['text'][:220]}" + (f"\n{'':20}expected {x['expect']}" if x.get("expect") and x["kind"] == "decision" else ""), flush=True)
                if v["state"] != "active":
                    break
                await asyncio.sleep(4)
        v = does.api(f"/api/pursuits/{pid}")
        from agentos import dbcrypt
        db = dbcrypt.connect(str(does.HOME / "agentos.db"))
        print("\nstate", v["state"], v["end_why"], "| used", v["used"])
        for q in ("SELECT kind,ref,status,tokens_in,tokens_out,round(finished_at-started_at),substr(output,1,160) FROM fabric_runs ORDER BY started_at",
                  "SELECT principal,kind,sum(tokens_in),sum(tokens_out),round(sum(cost_usd),2),count(*) FROM usage GROUP BY 1,2",
                  "SELECT kind,state,risk,tool,title FROM pursuit_asks"):
            try:
                print("\n".join("  " + " | ".join(str(c) for c in row) for row in db.execute(q).fetchall()))
            except Exception as e:                                    # noqa: BLE001
                print("  ", type(e).__name__, e)
            print()
        db.close()
        print("files:", [str(p.relative_to(does.WORK)) for p in does.WORK.rglob("*") if p.is_file() and p.name not in ("customers.csv", "what-worked.md")])
        from agentos import pursuit
        print(pursuit.text(v))
        (does.OUT / "page.json").write_text(json.dumps(v, indent=1))
    finally:
        srv.terminate()
        try:
            srv.wait(20)
        except Exception:                                             # noqa: BLE001
            srv.kill()


asyncio.run(main())
