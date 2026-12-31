"""The same with real Claude Code: a goal said in chat, one yes, and then nobody touches it.

    .venv/bin/python packaging/dev/missions-alone/real.py --out DIR [--minutes 9] [--case shut]

Run it from a frozen copy of the tree. Somebody who makes notebooks has three customers in a file, a page of
what worked before, and wants ten by the end of March. (A job of one sitting doesn't become a mission:
asked to sort 24 notes, the lead did it in its own turn in 21 s.) The records are read, never the reply: how each step was decided, what it expected and what came
back, how many tokens each took (that is what the daily limit is set from), and whether anything
went out without a yes. `--case shut` is a goal about a market that is closed when it starts, with a plan
already kept in Goals: it has to read that plan and study now, never sleep until the market opens (reported
with exactly that). Add `--all-in` to go all in as soon as it starts (it counts the cards that came up: none should). Add `--from-goal` to press Start on that goal instead of saying it in chat. `--say "words"` runs any other request, with no
files (the money case: "I have $100…", no broker connected, so nothing can be bought). `--change "words" N` rewrites the
goal's finish to those words and that number as soon as a mission is out, and says yes to what it says happens to each mission. The last line is the page in words, as `bento mission show` prints it."""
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

SHUT = "--case" in sys.argv and sys.argv[sys.argv.index("--case") + 1] == "shut"
KEPT = "--from-goal" in sys.argv and not SHUT                          # the notebooks, as a goal with a plan done from the files alone
if SHUT:
    SAY = ("Work by yourself on my goal “Find three shares worth holding for a year”, day after day. Paper only, nothing is bought. The market is open Monday to "
           "Friday, 09:15 to 15:30, and shut now.")
    FILES = {"what-i-hold.csv": "share,since\nTata Steel,2025-02-11\nInfosys,2024-08-30\n"}
if "--case" in sys.argv and sys.argv[sys.argv.index("--case") + 1] == "youtube":
    # reported: "I tried it for a particular YouTube channel. It does few things, not enough background checks and
    # research, and it is not evolving." The channel is real and public; nothing is posted to it.
    SAY, FILES = ("I run a YouTube channel about home composting and small balcony gardens in Indian cities, 412 subscribers, 23 videos, one a week. "
                  "I want 2,000 subscribers by the end of March. Work on it by yourself."), {}
if "--say" in sys.argv:
    SAY, FILES = sys.argv[sys.argv.index("--say") + 1], {}


def answer(pid, v):
    """What waits on the page, answered with its first choice, as somebody in a hurry would. A held action is left."""
    link = "@BalconyCompostHindi. It's small, so search may not find it: 412 subscribers, 38 videos, about 600 views each. Show me each post first"
    pick = lambda a: link if any(w in a["title"].lower() for w in ("link", "handle", "url")) else str((a.get("choices") or ["You decide, and say what you chose."])[0])   # noqa: E731
    first = [a for a in v["waiting"] if a.get("first")]
    try:
        if first:
            does.api(f"/api/pursuits/{pid}/clear", {"answers": {a["id"]: pick(a) for a in first}})
        for a in v["waiting"]:
            if not a.get("first") and a["kind"] == "action":
                continue
            print(f"    {time.strftime('%H:%M:%S')} asked ({a['kind']}{', before it starts' if a.get('first') else ''}): “{a['title'][:200]}” → “{pick(a)[:90] if a['kind'] == 'question' else 'yes'}”", flush=True)
            if not a.get("first"):
                does.api(f"/api/pursuits/asks/{a['id']}", {"yes": None, "text": pick(a)} if a["kind"] == "question" else {"yes": True})
    except Exception as e:                                            # noqa: BLE001
        print("    couldn't answer:", str(e)[:200], flush=True)


async def main():
    import websockets
    srv = does.up()
    try:
        for n, words in FILES.items():
            (does.WORK / n).parent.mkdir(parents=True, exist_ok=True)
            (does.WORK / n).write_text(words)
        async with websockets.connect(f"ws://127.0.0.1:{does.PORT}/ws", max_size=None) as ws:
            if SHUT:
                h = time.gmtime()
                away = "09:15-15:30" if not 9 <= h.tm_hour < 16 else "20:00-23:30"          # shut, whenever this is run
                globals()["SAY"] = SAY.replace("09:15 to 15:30", away.replace("-", " to "))
                g = does.api("/api/goals", {"title": "Find three shares worth holding for a year", "target": "Three shares, each with a written reason", "plan": [
                    {"title": "List what I hold and why", "by": "you"}, {"title": "Pick ten large companies to compare", "by": "bento"},
                    {"title": "Compare their last three years of results", "by": "bento"}, {"title": "Write the case for the best three", "by": "bento"}]})
                print("goal kept:", (g.get("goal") or g).get("title"), flush=True)
            if KEPT:
                g = does.api("/api/goals", {"title": "Ten people paying for the monthly notebook", "target": "Ten paying customers", "due": "2027-03-31", "unit": "customers", "from_n": 3, "to_n": 10, "plan": [
                    {"title": "Work out from the notes what brought each customer and what lost Tom", "by": "bento"}, {"title": "Write the message for the two people from the book fair", "by": "bento"},
                    {"title": "Find the two phone numbers from the fair", "by": "you"}, {"title": "Write what to say to Tom about thicker paper", "by": "bento"}]})
            if "--from-goal" in sys.argv:                             # Start on the goal's page: no chat, no AI asked to set it up
                t0 = time.time()
                gid = (g.get("goal") or g)["id"]
                does.api(f"/api/goals/{gid}/mission", {})
                print(f"started from the goal in {time.time() - t0:.1f} s", flush=True)
            cid = does.api("/api/conversations", {"title": "New chat"})["id"]
            r = {"seconds": 0, "tools": [], "cards": 0, "errors": [], "said": ""} if "--from-goal" in sys.argv else await does.turn(ws, cid, SAY, limit=240)
            print(f"chat: {r['seconds']} s, tools {r['tools']}, cards {r['cards']}, errors {r['errors']}\n  > " + r["said"][-3000:].replace("\n", "\n  > "), flush=True)
            rows = does.api("/api/pursuits")["pursuits"]
            if not rows:
                print("NO MISSION CAME OF IT")
                return
            pid, end, shown = rows[0]["id"], time.time() + MINUTES * 60, set()
            change = sys.argv[sys.argv.index("--change") + 1:][:2] if "--change" in sys.argv else []
            went, seen_cards = "--all-in" not in sys.argv, set()
            while time.time() < end:
                v = does.api(f"/api/pursuits/{pid}")
                if not went and v["state"] == "active":
                    went = bool(does.api(f"/api/pursuits/{pid}/do", {"action": "allin"}))
                    print(f"  {time.strftime('%H:%M:%S')} ALL IN", flush=True)
                for c in [v["status"].get("card")] if v["status"].get("card") else []:
                    if str(c) not in seen_cards:
                        seen_cards.add(str(c))
                        print(f"  {time.strftime('%H:%M:%S')} A CARD CAME UP: {v['status'].get('line')}", flush=True)
                out = [m for m in v["missions"] if m["standing"]["state"] in ("working", "yes")]
                if change and out:
                    print(f"  {time.strftime('%H:%M:%S')} THE GOAL CHANGES to “{change[0]}” with {len(out)} out: {[m['title'] for m in out]}", flush=True)
                    t0, change = time.time(), []
                    does.api(f"/api/goals/{v['goal_id']}", {"target": sys.argv[sys.argv.index("--change") + 1], "to_n": float(sys.argv[sys.argv.index("--change") + 2])}, method="PUT")
                turn = next((a for a in v["waiting"] if a["kind"] == "turn"), None)
                if turn and "--change" in sys.argv:
                    print(f"  {time.strftime('%H:%M:%S')} {time.time() - t0:.0f} s later: {turn['turn']['understood']}", flush=True)
                    for r in turn["turn"]["rows"]:
                        print(f"{'':11}{r['do']:<7}{r['title'][:70]}  {r['how'][:150]} {r.get('note') or ''}", flush=True)
                    print(f"{'':11}the way there: {[x['title'] for x in turn['turn']['road']]}", flush=True)
                    does.api(f"/api/pursuits/asks/{turn['id']}", {"yes": True})
                    continue
                if "--answer" in sys.argv:                            # somebody who answers what they are asked, with the first choice
                    answer(pid, v)
                for x in v["log"][::-1]:
                    if x["id"] not in shown:
                        shown.add(x["id"])
                        print(f"  {time.strftime('%H:%M:%S', time.localtime(x['at']))} {x['kind']:<9}{x['text'][:220]}" + (f"\n{'':20}expected {x['expect']}" if x.get("expect") and x["kind"] == "decision" else ""), flush=True)
                if v["state"] != "active":
                    break
                await asyncio.sleep(4)
        v = does.api(f"/api/pursuits/{pid}")
        if "--all-in" in sys.argv:
            print(f"  all in: {len(seen_cards)} cards came up, {len(v['waiting'])} wait for the person {[(a['kind'], a['title'][:60]) for a in v['waiting']]}, went on without {[x['words'] for x in v['allin']['without']]}", flush=True)
        for a in v["aims"]:
            print(f"  smaller goal {a['state']:<6}{a['title'][:70]}  {a['words'] or a['done_when']}" + (f"  → {a['came'][:140]}" if a["came"] else ""), flush=True)
        for m in v["missions"]:
            print(f"  mission      {m['standing']['words']:<18}{m['title'][:70]}  {m['line'][:140]}", flush=True)
        for s in (does.api(f"/api/goals/{v['goal']['id']}")["steps"] if (v.get("goal") or {}).get("tied") else []):
            print(f"  goal's plan  {s['state']:<8}{s['kind']:<11}{s['title'][:80]}" + (f"  → {s['result'][:140]}" if s["result"] else ""), flush=True)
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
