"""A money mission with real Claude Code and a stand-in broker (broker_mcp.py): $100, "make it $500".

    BENTO_PY=.venv/bin/python <python with playwright> packaging/dev/missions-alone/money.py --out DIR [--minutes 25]

Run it from a frozen copy of the tree. Prices are SIMULATED and no real account exists. The harness is the
person: it asks in chat, says yes to one card, answers questions, and after the mission has practised it says
"use real money" (the stand-in account's), then allows one kind of order inside limits and sets a stop. What
the AI decides is its own. Photographs at both sizes as each thing happens, and the records at the end."""
import asyncio
import json
import os
import pathlib
import subprocess
import sys
import time

ROOT, HERE = pathlib.Path(os.getcwd()), pathlib.Path(__file__).resolve().parent
sys.path[:0] = [str(ROOT / "packaging" / "dev" / "chat-does"), str(ROOT)]
os.environ.setdefault("DOES_PORT", "8733")
MINUTES = float(sys.argv[sys.argv.index("--minutes") + 1]) if "--minutes" in sys.argv else 25
import run as does  # noqa: E402


FROM, TO = (sys.argv[sys.argv.index("--from") + 1] if "--from" in sys.argv else "100"), (sys.argv[sys.argv.index("--to") + 1] if "--to" in sys.argv else "500")
SAID = " ".join(sys.argv[sys.argv.index("--say") + 1:]) if "--say" in sys.argv else ""          # last on the line
SAY = SAID or ("I have $100 in a US broker and I'd like to see if you can turn it into $500 by trading shares. The broker is connected here as “broker”; it has simulated prices and "
       "an account of $100. Work on it by yourself, day after day.")
ANSWER = "Decide that yourself. Only the connected broker, no borrowing and no options. Tell me honestly if it can't be done."
PY = does.PY = os.environ.get("BENTO_PY", sys.executable)
END = r'''
import json, sys
from agentos import dbcrypt, pursuit
db = dbcrypt.connect(sys.argv[1])
for q in ("SELECT kind,ref,status,tokens_in,tokens_out,round(finished_at-started_at),substr(coalesce(nullif(fault,''),output),1,160) FROM fabric_runs ORDER BY started_at",
          "SELECT principal,kind,sum(tokens_in),sum(tokens_out),round(sum(cost_usd),2),count(*) FROM usage GROUP BY 1,2",
          "SELECT kind,state,risk,tool,amount,allow_id!='',title,answer,substr(result,1,120) FROM pursuit_asks ORDER BY at",
          "SELECT effect,rule,count(*) FROM audit WHERE action='mcp.use' GROUP BY 1,2"):
    try:
        print("\n".join("  " + " | ".join(str(c) for c in r) for r in db.execute(q).fetchall()), "\n")
    except Exception as e:
        print("  ", type(e).__name__, e)
'''


async def cards(ws, say):
    """The person at the screen: yes to notes and calculations in the mission's own folder, no to anything else."""
    async for raw in ws:
        ev = json.loads(raw)
        if ev.get("type") == "approval_request":
            words = json.dumps(ev.get("args"))
            yes = not ev.get("ethics") and (ev.get("name") in ("write_file", "run_python", "mission_db_run") or (ev.get("name") == "run_command" and "missions/" in words))
            say("CARD", ev.get("name"), words[:200], "→", "yes" if yes else "NO")
            await ws.send(json.dumps({"type": "approval", "id": ev["id"], "approved": yes}))


async def main():
    import websockets
    from playwright.async_api import async_playwright
    book = does.OUT / "broker.json"
    book.unlink(missing_ok=True)
    srv = does.up({"mcp_servers": {"broker": {"transport": "stdio", "command": PY, "args": f"{HERE / 'broker_mcp.py'} {book} {FROM}", "enabled": True}}, "netwatch": {"mode": "off"}})
    t0, did, n = time.time(), {}, [0]
    say = lambda *a: print(f"[{int(time.time() - t0) // 60:02d}:{int(time.time() - t0) % 60:02d}]", *a, flush=True)          # noqa: E731
    try:
        for _ in range(60):
            if any(s.get("status") == "connected" for s in does.api("/api/mcp").get("servers") or []):
                break
            await asyncio.sleep(.5)
        async with async_playwright() as pw, websockets.connect(f"ws://127.0.0.1:{does.PORT}/ws", max_size=None) as ws:
            b = await pw.chromium.launch(executable_path="/opt/pw-browsers/chromium" if os.path.exists("/opt/pw-browsers/chromium") else None)
            pages = {}
            for size, kw in (("desk", {"viewport": {"width": 1440, "height": 900}}), ("phone", {"viewport": {"width": 390, "height": 844}, "is_mobile": True, "has_touch": True})):
                p = pages[size] = await (await b.new_context(reduced_motion="reduce", device_scale_factor=2, **kw)).new_page()
                await p.goto(does.BASE + "/")
                await p.wait_for_function("()=>typeof openApp==='function'&&typeof PURSUIT==='object'", timeout=40000)

            async def shot(name, js="", keep=False):
                n[0] += 1
                for size, p in pages.items():
                    try:
                        await p.evaluate("(i)=>{document.querySelectorAll('#toasts .toast').forEach(t=>t.remove());if(i&&(PURSUIT.sel!==i||JOBS.view!=='pursuit'))pursuitOpen(i)}", did.get("pid", ""))
                        await p.wait_for_timeout(1500)
                        if js:
                            await p.evaluate(js)
                            await p.wait_for_timeout(700)
                        await p.screenshot(path=str(does.OUT / f"{n[0]:02d}-{name}-{size}.png"))
                        if js and not keep:
                            await p.keyboard.press("Escape")
                            await p.wait_for_timeout(300)
                    except Exception as e:                            # noqa: BLE001
                        say("no picture of", name, size, type(e).__name__, str(e)[:120])

            async def text(cid):
                for size, p in pages.items():
                    await p.evaluate("(c)=>{openApp('chat');setTimeout(()=>openConv(c),400)}", cid)
                    await p.wait_for_timeout(2500)
                    n[0] += 0
                    await p.screenshot(path=str(does.OUT / f"00-chat-{size}.png"))
            cid = does.api("/api/conversations", {"title": "New chat"})["id"]
            r = await does.turn(ws, cid, SAY, limit=240)
            asyncio.create_task(cards(ws, say))
            say(f"chat: {r['seconds']} s, tools {r['tools']}, cards {r['cards']}, errors {r['errors']}\n  > " + r["said"][-3000:].replace("\n", "\n  > "))
            await text(cid)
            rows = does.api("/api/pursuits")["pursuits"]
            if not rows:
                return say("NO MISSION CAME OF IT")
            pid = did["pid"] = rows[0]["id"]
            does.api(f"/api/pursuits/{pid}", {"limits": {"tokens_day": 5000000, "gap_min": 1}}, method="PUT")
            shown, state = set(), ""
            while time.time() - t0 < MINUTES * 60:
                v = does.api(f"/api/pursuits/{pid}")
                for x in v["log"][::-1]:
                    if x["id"] not in shown:
                        shown.add(x["id"])
                        say(f"{x['kind']:<9}{x['text'][:300]}")
                if v["state"] != "active":
                    break
                if v["say"] != state:
                    state = v["say"]
                    await shot("is-" + "".join(c if c.isalnum() else "-" for c in state.lower())[:24])
                first = [a for a in v["waiting"] if a.get("first")]
                if first:                                             # what it must know before it starts: as a careful person would answer
                    await shot("asks-first")
                    said = {}
                    for a in first:
                        q = a["title"].lower()
                        said[a["id"]] = (f"At most ${int(float(FROM) * .3)} of it" if "lose" in q or "loss" in q or "drop" in q else "The connected broker" if "account" in q or "where" in q or "broker" in q
                                         else "Within a year if it can be done, but I'm not in a hurry" if "when" in q or "date" in q or "long" in q or "fast" in q else (a.get("choices") or [""])[0])
                        say("ASKS FIRST:", a["title"], "| because", a["sub"], "| choices", a.get("choices"), "→", said[a["id"]] or "(left to Bento)")
                    does.api(f"/api/pursuits/{pid}/clear", {"answers": said})
                for a in v["waiting"]:
                    if a.get("first"):
                        continue
                    if a["kind"] == "brief":
                        b_ = v["clear"]["brief"]
                        say("THE BRIEF:", json.dumps({k: b_[k] for k in ("way", "ways", "people", "needs", "connect", "keeps", "rules", "stops", "odds")}, indent=1))
                        await shot("brief")
                        await shot("brief-more", "()=>{const c=document.querySelector('[data-brief]');[...document.querySelectorAll('.k-fold')].forEach(d=>d.open=true);const s=c&&[...c.querySelectorAll('.k-sec')].find(x=>/Who does what/.test(x.textContent));s&&s.scrollIntoView()}", keep=True)
                        does.api(f"/api/pursuits/asks/{a['id']}", {"yes": True})
                    elif a["kind"] == "question":
                        say("? ", a["title"])
                        does.api(f"/api/pursuits/asks/{a['id']}", {"yes": None, "text": ANSWER})
                    elif a["kind"] == "real":
                        did["real"] = True
                        await shot("asks-to-go-real")
                        does.api(f"/api/pursuits/asks/{a['id']}", {"yes": True})
                    elif a.get("allow") and a.get("risk") == "money":
                        s = a["allow"]
                        if not did.get("allowed") and s["amount"]:
                            await shot("asks-before-an-order")
                            await shot("allow-this-kind", "()=>{const b=[...document.querySelectorAll('button')].find(b=>/^Allow this kind/.test(b.textContent)&&b.offsetWidth);b&&b.click()}")
                            spec = {"amount": s["amount"], "change": sorted(set(s["change"]) | ({"symbol"} & {f["name"] for f in s["fields"]})), "each": 25, "day": 60, "times": 4, "unit": "$"}
                            say("ALLOW", json.dumps(spec), "| now", s["now"], "|", a["title"])
                            does.api(f"/api/pursuits/asks/{a['id']}", {"yes": True, "allow": spec})
                            did["allowed"] = True
                            v = does.api(f"/api/pursuits/{pid}")
                            eq = next((c for c in v["reads"] if c["path"].endswith("equity")), None)
                            if eq:
                                does.api(f"/api/pursuits/{pid}/do", {"action": "floor", "read": eq["read"], "path": eq["path"], "low": round(float(FROM) * .7)})
                                say("STOP at 70% of it, read from", eq["words"])
                            await shot("allowed", "()=>{const b=[...document.querySelectorAll('.k-tab')].find(b=>/Goal/.test(b.textContent));b&&b.click()}", keep=True)
                        else:
                            say("YES once:", a["title"], "|", a["body"][:300].replace("\n", " "))
                            does.api(f"/api/pursuits/asks/{a['id']}", {"yes": True})
                    elif a["kind"] in ("turn", "step"):
                        does.api(f"/api/pursuits/asks/{a['id']}", {"yes": True})
                done = [x for x in v["log"] if x["kind"] in ("result", "judged")]
                if not did.get("real") and v.get("paper") and "order" in str(v.get("paper_words")) and "0 order" not in str(v.get("paper_words")) and done and v["say"] != "Working":
                    await shot("on-paper")
                    say("ON PAPER:", v["paper_words"], "→ the person says: use real money")
                    does.api(f"/api/pursuits/{pid}/do", {"action": "real"})
                    did["real"] = True
                if (v.get("doing") or {}).get("title") == "Sleeping" and did.get("woke", 0) < 4:
                    say("asleep:", (v["doing"].get("title") or ""), "|", v.get("wakes") or "", "→ woken by hand, to see the next part today")
                    await shot("asleep")
                    did["woke"] = did.get("woke", 0) + 1
                    does.api(f"/api/pursuits/{pid}/do", {"action": "wake"})
                await asyncio.sleep(4)
            v = does.api(f"/api/pursuits/{pid}")
            await shot("end")
            await shot("end-goal", "()=>{const b=[...document.querySelectorAll('.k-tab')].find(b=>/Goal/.test(b.textContent));b&&b.click()}")
            (does.OUT / "page.json").write_text(json.dumps(v, indent=1))
            say("state", v["state"], v.get("end_why"), "| used", v["used"], "| the stand-in account:", book.read_text() if book.exists() else "no order reached it")
            env = {**os.environ, "AGENTOS_HOME": str(does.HOME), "AGENTOS_VAULT_KEYRING": "0"}
            print(subprocess.run([PY, "-c", END, str(does.HOME / "agentos.db")], cwd=ROOT, env=env, capture_output=True, text=True).stdout)
            print(subprocess.run([PY, "-m", "agentos", "mission", "show", v["flow"], "--why", "--lines", "40"], cwd=ROOT, env=env, capture_output=True, text=True).stdout)
            await b.close()
    finally:
        srv.terminate()
        try:
            srv.wait(20)
        except Exception:                                             # noqa: BLE001
            srv.kill()


asyncio.run(main())
