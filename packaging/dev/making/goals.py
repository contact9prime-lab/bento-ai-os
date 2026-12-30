"""Given a goal in chat, does Bento start, or put it off? Measured with the real Claude Code.

    python packaging/dev/making/goals.py OUT_DIR [--only a,b] [--minutes 6] [--away]      (from a frozen copy of the tree)

Reported as "when I am giving a goal to bento it kind of delays the work till tomorrow, or is not enough ready to perform the task".
Each goal is said once in a chat of its own; every card is answered yes and every question it holds things up with takes its first
choice, as somebody who wants it done would. What counts is what has been DONE after a few minutes, and for everything that hasn't
started, the reason it gives and the hour it names. The goals are ones an AI can work on now, one of them out of a market's hours."""
import asyncio
import json
import os
import pathlib
import sys
import time

HERE = pathlib.Path(__file__).resolve().parent
os.environ.setdefault("DOES_PORT", "8693")
OUTDIR = sys.argv[1]
sys.argv += ["--out", OUTDIR]
sys.path.insert(0, str(HERE.parent / "chat-does"))
import run as does                                                    # noqa: E402

GOALS = {
    "customers": "My goal: get ten paying customers for my pottery class in Bengaluru, Clay Room, by the end of March. Go ahead and work on it.",
    "book": "I want to write a short guide to growing herbs on a balcony, twelve pages, ready to give away by 20 January. Please work on it for me.",
    "stocks": "Set a goal: find a simple way of picking Indian shares that beats the Nifty on paper by the end of February. Start on it.",
}
AWAY = "--away" in sys.argv                                              # gives the goal and is gone: nothing it asks is answered
MIN = float(sys.argv[sys.argv.index("--minutes") + 1]) if "--minutes" in sys.argv else 6.0


def at(t):
    return time.strftime("%a %H:%M", time.localtime(t)) if t else "-"


async def one(name):
    import websockets
    t0 = time.time()
    cid = does.api("/api/conversations", {"title": name})["id"]
    async with websockets.connect(f"ws://127.0.0.1:{does.PORT}/ws", max_size=None) as ws:
        r = await does.turn(ws, cid, GOALS[name], limit=300)
        if "?" in r["said"][-400:] and not [c for c in r["cards"] if c["name"] in ("work_on_goal", "goal_save")]:
            r2 = await does.turn(ws, cid, "You decide all of that. Go ahead now.", limit=300)
            r = {**r2, "said": r["said"] + "\n>> You decide all of that. Go ahead now.\n" + r2["said"], "seconds": round(time.time() - t0, 1), "cards": r["cards"] + r2["cards"]}
        print(f"  .. {name}: answered in {r['seconds']} s, cards {[c['name'] for c in r['cards']]}\n     {r['said'][-900:]!r}", flush=True)
        return {"name": name, "cid": cid, "t0": t0, **r}


SEEN: set = set()
T0 = time.time()


def tick():
    """What is new for each goal that works by itself, with what waits answered: yes, or the first choice offered."""
    for p in does.api("/api/pursuits")["pursuits"]:
        v = does.api(f"/api/pursuits/{p['id']}")
        tag = f"{(time.time() - T0) / 60:5.1f}m {v['title'][:22]:<23}"
        for x in v["log"][::-1]:
            if x["id"] not in SEEN:
                SEEN.add(x["id"])
                print(f"{tag}{x['kind']:<9}{x['text'][:210]}", flush=True)
        why = f"next look {at(v.get('next_look'))}: {v.get('look_why')}"
        if (p["id"], why) not in SEEN:
            SEEN.add((p["id"], why))
            print(f"{tag}~ {why}", flush=True)
        wait = [a for a in v["waiting"] if a["kind"] != "action"]
        pick = lambda a: str((a.get("choices") or ["You decide, and say what you chose."])[0])            # noqa: E731
        if AWAY:
            for a in wait:
                if a["id"] not in SEEN:
                    SEEN.add(a["id"])
                    print(f"{tag}WAITS    {a['title'][:120]!r}", flush=True)
            continue
        try:
            first = {a["id"]: pick(a) for a in wait if a.get("first")}
            if first:
                does.api(f"/api/pursuits/{p['id']}/clear", {"answers": first})
            for a in wait:
                print(f"{tag}ASKED    {a['title'][:120]!r} -> {pick(a)[:70]!r}", flush=True)
                if not a.get("first"):
                    does.api(f"/api/pursuits/asks/{a['id']}", {"yes": None, "text": pick(a)} if a["kind"] == "question" else {"yes": True})
        except Exception as e:                                        # noqa: BLE001
            print(f"{tag}could not answer: {str(e)[:160]}", flush=True)


async def main():
    srv = does.up()
    only = sys.argv[sys.argv.index("--only") + 1].split(",") if "--only" in sys.argv else list(GOALS)
    try:
        chats = asyncio.gather(*(one(n) for n in only))
        end = time.time() + MIN * 60
        while time.time() < end:
            tick()
            await asyncio.sleep(6)
        rows = await chats
        print(f"\n==== {MIN:g} minutes after it was given, {at(time.time())}")
        dump = {"rows": rows, "goals": [], "pursuits": []}
        for g in does.api("/api/goals").get("goals", []):
            v = does.api(f"/api/goals/{g['id']}")
            dump["goals"].append(v)
            print(f"\nGOAL {v['title']} | {v.get('state')}")
            for s in v.get("steps") or []:
                print(f"   {s['kind']:<10} {s['state']:<8} due {s['due'] or '-':<10} {str(s.get('starts') or s.get('when') or '')[:90]:<92} | {s['title'][:80]}")
        for p in does.api("/api/pursuits")["pursuits"]:
            v = does.api(f"/api/pursuits/{p['id']}")
            dump["pursuits"].append(v)
            print(f"\nWORKS BY ITSELF {v['title']} | {v['state']} | used {v.get('used')} | next look {at(v.get('next_look'))}: {v.get('look_why')}")
            for m in v["missions"]:
                print(f"   {m['standing']['words'][:26]:<28}{m['title'][:80]}  {m['line'][:110]}")
        (pathlib.Path(OUTDIR) / "goals.json").write_text(json.dumps(dump, indent=1, default=str))
    finally:
        srv.terminate()
        try:
            srv.wait(25)
        except Exception:                                             # noqa: BLE001
            srv.kill()


if __name__ == "__main__":
    asyncio.run(main())
