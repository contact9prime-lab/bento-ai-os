"""A goal with real Claude Code: from the wish to the first step with everything ready, timed and printed.

    .venv/bin/python packaging/dev/goal-guide/real.py --out DIR --case channel|money [--stay]

Run it from a frozen copy of the tree. A company that writes newsletters is there, so "who should do this?" has
something to judge. The person taps what Bento recommends at every turn, as somebody in a hurry would: its
questions, its way, its pick. What is printed is what the page shows. `--stay` leaves the server up for pictures."""
import json
import os
import pathlib
import sys
import time

ROOT = pathlib.Path(os.getcwd())
sys.path[:0] = [str(ROOT / "packaging" / "dev" / "chat-does"), str(ROOT)]
os.environ.setdefault("DOES_PORT", "8701")
import run as does  # noqa: E402

CASE = sys.argv[sys.argv.index("--case") + 1] if "--case" in sys.argv else "channel"
SAY = {"channel": {"text": "Grow a daily YouTube channel about wellbeing and space to five million subscribers", "due": "2027-11-25"},
       "money": {"text": "I want to grow my money", "due": ""}}[CASE]
COMPANY = {"company": {"name": "Open Air", "about": "Writes and sends a weekly newsletter about living well"}, "departments": [
    {"name": "Writing", "about": "Writes each issue", "people": [{"name": "nora", "title": "Editor", "soul": "You plan and edit each issue.", "tools": ["recall", "save_report"]},
                                                                 {"name": "omar", "title": "Writer", "soul": "You write clear, warm pieces.", "tools": ["recall", "save_report"]}]}]}


def slow(path, body):
    import urllib.request
    r = urllib.request.Request(does.BASE + path, data=json.dumps(body).encode(), headers={"content-type": "application/json"})
    return json.loads(urllib.request.urlopen(r, timeout=900).read())


def show(words, x):
    print(f"\n== {words}\n" + (x if isinstance(x, str) else json.dumps(x, indent=1, ensure_ascii=False)), flush=True)


def ready(gid, was=""):
    """The page's one thing, once Bento's part of it is there."""
    t0 = time.time()
    while time.time() - t0 < 600:
        g = does.api(f"/api/goals/{gid}")
        n = g["now"]
        if n["kind"] == "fit" or n["kind"] not in ("step", "question") or (n.get("help") and n["help"]["state"] != "making" and n["help"]["state"] + n["help"].get("choice", "") + n["step"]["id"] != was):
            return g, round(time.time() - t0, 1)
        time.sleep(2)
    return g, -1


def main():
    srv = does.up()
    try:
        does.api("/api/company/apply", {"plan": COMPANY})
        t0 = time.time()
        r = slow("/api/goals/draft", {**SAY, "start": ""})
        show(f"{time.time() - t0:.0f} s: it asks", r if r["stage"] == "ask" else r["stage"])
        got = []
        if r["stage"] == "ask":
            got = [{"q": q["q"], "a": q["choices"][q["pick"]] if q["pick"] >= 0 else (q["choices"] or [""])[0]} for q in r["ask"]]
            t0, wide = time.time(), r["open"]
            r = slow("/api/goals/draft", {**SAY, "start": "", "answers": got, "open": wide})
        if r["stage"] == "ways":
            show(f"{time.time() - t0:.0f} s: ways", r)
            w, t0 = r["ways"][r["pick"]], time.time()
            r = slow("/api/goals/draft", {**SAY, "start": "", "answers": got, "open": True, "way": f"{w['title']}: {w['how']}"})
        show(f"{time.time() - t0:.0f} s: the plan", {k: r.get(k) for k in ("title", "target", "company_name", "fit", "dropped")})
        for s in r["plan"]:
            print(f"   {s['kind']:<11}{s.get('due', ''):<12}{s.get('owner_words', ''):<22}{s['title']}")
        f = r.get("fit") or {}
        do = {"add": "add", "new": "new"}.get(f.get("verdict"), "")
        k = slow("/api/goals", {**{x: r.get(x) for x in ("title", "target", "due", "start", "why", "plan", "company", "unit", "from_n", "to_n", "fit")}, "fit_do": do})
        gid = (k.get("goal") or {}).get("id")
        if not gid:
            return show("not kept", k)
        g, s = ready(gid)
        show(f"kept; {s} s until its part is ready ({g['company_name'] or 'no company'})", g["now"])
        for _ in range(3):
            n = g["now"]
            h = n.get("help") or {}
            if not h.get("choose"):
                break
            was = h["state"] + h.get("choice", "") + n["step"]["id"]
            slow(f"/api/goals/{gid}/guide", {"step": n["step"]["id"], "choose": ""})
            g, s = ready(gid, was)
            show(f"you choose; {s} s", g["now"])
        from agentos import goalguide
        show("in a terminal", goalguide.words(g["now"]))
        pathlib.Path(does.OUT / "goal.json").write_text(json.dumps(g, indent=1))
        while "--stay" in sys.argv:
            time.sleep(5)
    finally:
        srv.terminate()
        srv.wait(30)


main()
