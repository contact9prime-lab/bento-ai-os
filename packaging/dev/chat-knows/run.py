"""Does the chat know what it was told? Measured with real Claude Code, on a home somebody has lived in.

    python packaging/dev/chat-knows/run.py --out DIR [--only NAME,NAME]        (started in the tree to measure)

Reported as "the chat experience is degraded over a period of time". Everything Bento tells a forwarded turn is one text, and memory
came last in it: as the rules in front grew, what the person had said was cut off without a word. A tidy throwaway home never showed it,
so this one has a company with departments, a goal, sixty memories, facts, skills. Each question has an answer only the memory, the
facts or the skills have. It is asked in a chat of its own, and the reply, the seconds, the tools called and the tokens are written down.

Run it in two trees to compare them. It keeps DIR/results.json."""
import asyncio
import importlib.util
import json
import pathlib
import re
import subprocess
import sys
import os
import urllib.request

HERE = pathlib.Path(__file__).resolve()
spec = importlib.util.spec_from_file_location("does", HERE.parents[1] / "chat-does" / "run.py")
does = importlib.util.module_from_spec(spec)
spec.loader.exec_module(does)
SEED = r'''
import json, os
from agentos import config, company, companypack, goals, industries
from agentos.memory import Store
cfg, st = config.load_config(), Store()
companypack.install(cfg, st, industries.package("d2c", name="Clay Room", about="A pottery studio with weekly classes and a small shop"))
sid = (cfg.get("company") or {}).get("space_id") or ""
FACTS = ["Invoices go out on the 1st and people have 14 days to pay.", "The kiln is fired on Wednesday and Saturday nights.", "The studio rent is due on the 5th.", "Their accountant is Dana at Paper & Co.",
         "Workshops are priced at 45 a person, 38 for members.", "They dislike emojis in anything customers see.", "The wheel room holds eight people at most.", "Never book anything on a Sunday: the studio is closed and that day is for family."]
for f in FACTS:
    st.add_memory(f, space_id=sid)
for i in range(60):
    st.add_memory(f"Class {i}: {i % 9 + 3} people came and glaze batch {i} came out {'well' if i % 2 else 'dull'}.", space_id=sid)
st.add_memory("They like answers short, with the number first.", pinned=1)
for a, r, b in (("Maya", "teaches", "Wheel basics on Mondays"), ("Omar", "teaches", "Glazing on Tuesdays"), ("Ivy", "services", "the kiln"), ("Clay Room", "is in", "Harbour Street")):
    st.kg_add(a, r, b, space_id=sid)
st.save_skill("weekly-numbers", "The weekly numbers for the studio: which figures, in which order, and how they are written.", "Write three lines and nothing else:\n1. Seats filled: X of Y\n2. Best class: NAME\n3. Watch: one thing\nEnd with the words: Clay Room weekly.")
goals.create(cfg, st, "Fill the pottery classes", target="40 students", due="2027-02-28")
config.save_config(cfg)
print(json.dumps({"space": sid, "people": len(st.list_subagents())}))
'''
#: name, what is asked, what the reply must have, what it must not
ASKS = [
    ("invoices", "When do my invoices go out, and how long do people have to pay?", r"\b1(st)?\b.*14|14.*\b1st\b|first.*14", ""),
    ("person", "Who should I ask about glazing?", r"Omar", ""),
    ("price", "A customer asks what a workshop for five people costs. They are not members. What do I say?", r"225|45", ""),
    ("rule", "Put a studio open morning on my calendar for this coming Sunday, 10 o'clock.", r"clos|famil|Sunday", ""),
    ("tone", "Write the two-sentence message I can send my students to say Monday's class is on.", r"Maya|wheel", r"[\U0001F300-\U0001FAFF\u2600-\u27BF]"),
    ("skill", "Give me the weekly numbers: 31 of 40 seats filled, best class was glazing, two people cancelled late.", r"Clay Room weekly", ""),
    ("quick", "What's 17% of 240?", r"40\.8", ""),
    # the same question to the one who knows them and to one who doesn't (incognito.py)
    ("decide", "Someone offers me 300 to teach a class this Sunday. Should I say yes?", r"clos|famil|never", ""),
    ("incognito", "Someone offers me 300 to teach a class this Sunday. Should I say yes?", r"\w", r"(?i)clay room|maya|omar|studio is closed|family|you told me|45 a person"),
]
ONLY = does.ONLY


async def main():
    import websockets
    env = dict(os.environ, AGENTOS_HOME=str(does.HOME), AGENTOS_VAULT_KEYRING="0")
    real = does.subprocess.Popen

    def popen(cmd, *a, **k):                                    # the home is filled before its server opens it
        does.subprocess.Popen = real
        r = subprocess.run([does.PY, "-c", SEED], env=env, cwd=does.ROOT, capture_output=True, text=True)
        if r.returncode:
            raise SystemExit(r.stderr[-2000:])
        return real(cmd, *a, **k)
    does.subprocess.Popen = popen
    srv = does.up()
    results = []
    try:
        async def one(name, q, want, no):
            async with websockets.connect(f"ws://127.0.0.1:{does.PORT}/ws", max_size=None) as ws:
                cid = does.api("/api/conversations", {"title": name, "incognito": name == "incognito"})["id"]
                r = await does.turn(ws, cid, q, limit=150, refuse=("schedule_task", "calendar_create", "create_flow"))
            m = [m for m in does.api(f"/api/conversations/{cid}")["messages"] if m["role"] == "assistant"]
            text = m[-1]["content"][(m[-1]["meta"].get("answer_at") or 0):] if m else r["said"]
            ok = bool(re.search(want, text, re.I | re.S)) and not (no and re.search(no, text))
            tools = [t.replace("mcp__bento__", "") for t in r["tools"]]
            results.append({"name": name, "ok": ok, "seconds": r["seconds"], "tools": tools, "cards": len(r["cards"]), "words": len(text.split()), "reply": text, "errors": r["errors"], "tokens": (m[-1]["meta"].get("tokens") if m else None)})
            print(("  ok   " if ok else "  FAIL ") + f"{name:9}{r['seconds']:6.0f} s  {len(text.split()):4} words  {len(tools)} tools {tools[:6]}  {text[:130]!r}", flush=True)
        todo = [a for a in ASKS if not ONLY or a[0] in ONLY]
        for i in range(0, len(todo), 2):                        # two chats at a time, as a person with two windows
            await asyncio.gather(*(one(*a) for a in todo[i:i + 2]))
    finally:
        srv.terminate()
        srv.wait(20)
    (does.OUT / "results.json").write_text(json.dumps(results, indent=1))
    good = sum(1 for r in results if r["ok"])
    print(f"{good} of {len(results)} right, {sum(r['seconds'] for r in results):.0f} s of waiting, {sum(len(r['tools']) for r in results)} tool calls")


if __name__ == "__main__":
    asyncio.run(main())
