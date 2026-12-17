"""A message sent while a specialist works: does it reach the specialist, or wait for the turn?

    .venv/bin/python packaging/dev/send-now/run.py OUT_DIR [TREE]

A real server on a throwaway home, a scripted model (brain.py). The lead hands a survey to the
specialist `analyst`, which takes two slow steps. While it works, the person sends "use INDmoney
for the datasource". Twice: once as an ordinary message (it waits, as before), once with Send now.
Then the same in a browser at 1440x900 and on a 390px phone, pressing the button, for the pictures.
TREE is the code to run (this checkout by default; a copy of master gives the "before" numbers).
"""
import asyncio
import json
import os
import shutil
import subprocess
import sys
import time
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
TREE = Path(sys.argv[2]).resolve() if len(sys.argv) > 2 else ROOT
OUT = Path(sys.argv[1] if len(sys.argv) > 1 else "/tmp/send-now")
OUT.mkdir(parents=True, exist_ok=True)
PY = sys.executable
PORT, BRAIN = 18871, 18872
BASE = f"http://127.0.0.1:{PORT}"
STEP = 6
NOTE = "use INDmoney for the datasource"
FINDINGS: list[str] = []
# a copy of this checkout runs the whole thing; a copy of master only gives the "before" numbers
AFTER = (TREE / "agentos" / "asides.py").exists()


def call(method, path, body=None, t=60):
    r = urllib.request.Request(BASE + path, method=method,
                               data=None if body is None else json.dumps(body).encode(),
                               headers={"Content-Type": "application/json", "Origin": BASE})
    return json.loads(urllib.request.urlopen(r, timeout=t).read())


def wait(fn, t=40.0, every=0.3):
    end = time.time() + t
    while time.time() < end:
        try:
            got = fn()
            if got:
                return got
        except Exception:  # noqa: BLE001
            pass
        time.sleep(every)
    return None


def check(ok, words):
    print(("  ok   " if ok else "  FAIL ") + words, flush=True)
    if not ok:
        FINDINGS.append(words)


def up(home):
    shutil.rmtree(home, ignore_errors=True)
    (home / "work").mkdir(parents=True)
    (home / "config.json").write_text(json.dumps({
        "agent_name": "Bento", "setup_complete": True, "permissions_migrated": True, "autonomy": "full",
        "default_model": "custom/fake-1", "workspace": str(home / "work"),
        "pricing": {"custom/fake-1": {"in": 0, "out": 0}}, "pricing_skip": ["custom/fake-1"],
        "memory": {"inject_facts": 0, "auto_learn": False},
        "providers": {"custom": {"enabled": True, "base_url": f"http://127.0.0.1:{BRAIN}/v1",
                                 "api_key": "", "models": ["fake-1"]}}}))
    env = {k: v for k, v in os.environ.items() if "PROXY" not in k.upper() and not k.startswith("AGENTOS_")}
    env.update(AGENTOS_HOME=str(home), AGENTOS_VAULT_KEYRING="0", NO_PROXY="127.0.0.1,localhost",
               PYTHONPATH=str(TREE))
    procs = [subprocess.Popen([PY, str(Path(__file__).with_name("brain.py")), str(BRAIN), str(STEP)], env=env,
                              stdout=open(home / "brain.log", "w"), stderr=subprocess.STDOUT),
             subprocess.Popen([PY, "-m", "agentos", "serve", "--port", str(PORT), "--no-browser",
                               "--if-running", "fail"], env=env, cwd=TREE,
                              stdout=open(home / "server.log", "w"), stderr=subprocess.STDOUT)]
    assert wait(lambda: call("GET", "/api/platform", t=3), 60), "the server did not start"
    call("POST", "/api/subagents", {"name": "analyst", "description": "Surveys the market.",
                                    "soul": "ANALYST-SOUL. You survey the market.", "autonomy_cap": "full",
                                    "tools": ["list_dir"], "max_steps": 6})
    return procs


def down(procs):
    for p in procs:
        p.terminate()
    for p in procs:
        try:
            p.wait(30)
        except subprocess.TimeoutExpired:
            p.kill()


async def one_turn(now: bool) -> dict:
    """Over the socket: ask for the survey, send the note while the analyst works."""
    import websockets
    out = {"now": now, "events": []}
    async with websockets.connect(f"ws://127.0.0.1:{PORT}/ws", origin=BASE, max_size=None) as ws:
        await ws.recv()
        await ws.send(json.dumps({"type": "chat", "text": "Survey the market for me."}))
        cid, t0, sent, ends, steer_at = None, time.time(), False, 0, None
        while time.time() - t0 < 120:
            try:
                ev = json.loads(await asyncio.wait_for(ws.recv(), 60))
            except asyncio.TimeoutError:
                break
            kind = ev.get("type")
            if kind == "conversation":
                cid = ev["id"]
            if cid and not sent and time.time() - t0 > STEP * 0.5:
                # the analyst is inside its first slow step now
                await ws.send(json.dumps({"type": "chat", "text": NOTE, "conversation_id": cid, "now": now}))
                sent = time.time()
            if kind == "steer" and ev.get("mode") == "now":
                out.setdefault("steers", []).append({"who": ev.get("who") or "", "reason": ev.get("reason"),
                                                     "at": round(time.time() - t0, 1)})
                if steer_at is None:        # the first reader is who took it
                    steer_at = time.time()
                    out["taken_by"] = ev.get("who") or "the lead"
            if kind in ("steer", "queue_update", "turn_start", "turn_end"):
                out["events"].append(kind + (":" + str(ev.get("mode")) if kind == "steer" else ""))
            if kind == "turn_end":
                ends += 1
                if ends == 1:
                    out["first_turn_s"] = round(time.time() - t0, 1)
                    if steer_at:
                        break
                else:
                    break
        out["note_to_agent_s"] = round(steer_at - sent, 1) if steer_at and sent else None
        out["total_s"] = round(time.time() - t0, 1)
    msgs = call("GET", f"/api/conversations/{cid}")["messages"]
    out["replies"] = [m["content"][:160] for m in msgs if m["role"] == "assistant"]
    out["user_messages"] = [m["content"] for m in msgs if m["role"] == "user"]
    out["heard_by_analyst"] = any("followed what you added" in r for r in out["replies"])
    return out


async def pictures():
    from playwright.async_api import async_playwright
    async with async_playwright() as pw:
        b = await pw.chromium.launch()
        for name, kw in (("desk", dict(viewport={"width": 1440, "height": 900}, device_scale_factor=2)),
                         ("phone", dict(viewport={"width": 390, "height": 844}, device_scale_factor=2,
                                        is_mobile=True, has_touch=True))):
            ctx = await b.new_context(reduced_motion="reduce", **kw)
            p = await ctx.new_page()
            await p.goto(BASE + "/")
            await p.wait_for_function("typeof openApp === 'function'", timeout=30000)
            await p.wait_for_timeout(2500)
            await p.evaluate("()=>{try{obClose()}catch(e){};openApp('chat')}")
            await p.wait_for_selector("#input", timeout=20000)
            await p.wait_for_timeout(800)
            await p.fill("#input", "Survey the market for me.")
            await p.press("#input", "Enter")
            await p.wait_for_timeout(int(STEP * 500))
            await p.fill("#input", NOTE)
            await p.press("#input", "Enter")
            row = p.locator("#queue .qitem .qnow")
            try:
                await row.wait_for(timeout=15000)
            except Exception:  # noqa: BLE001
                check(False, f"{name}: the waiting message offers Send now")
                await p.screenshot(path=str(OUT / f"send-now-missing-{name}.png"))
                await ctx.close()
                continue
            box = await row.bounding_box()
            check(bool(box) and box["height"] >= (44 if name == "phone" else 24),
                  f"{name}: Send now is {round(box['width'])}x{round(box['height'])}px")
            await p.evaluate("()=>document.querySelectorAll('#toasts .toast').forEach(t=>t.remove())")
            await p.screenshot(path=str(OUT / f"send-now-waiting-{name}.png"))
            if name == "phone":
                await row.tap()
            else:
                await row.click()
            try:
                await p.locator(".steer").first.wait_for(timeout=STEP * 3000)
                took = await p.locator(".steer").first.inner_text()
            except Exception:  # noqa: BLE001
                took = ""
            check("@analyst took in" in took, f"{name}: the chat says who took it in ({took[:60]!r})")
            await p.wait_for_timeout(600)
            await p.evaluate("()=>document.querySelectorAll('#toasts .toast').forEach(t=>t.remove())")
            await p.screenshot(path=str(OUT / f"send-now-taken-{name}.png"))
            try:
                await p.wait_for_function(
                    "()=>[...document.querySelectorAll('#feed .msg')].some(m=>m.textContent.includes('followed what you added'))",
                    timeout=STEP * 5000)
                ok = True
            except Exception:  # noqa: BLE001
                ok = False
            check(ok, f"{name}: the answer says the analyst followed it")
            await p.evaluate("()=>document.querySelectorAll('#toasts .toast').forEach(t=>t.remove())")
            await p.screenshot(path=str(OUT / f"send-now-answer-{name}.png"))
            await ctx.close()
        await b.close()


def main():
    home = OUT / "home"
    procs = up(home)
    result = {"tree": str(TREE)}
    try:
        print("1. an ordinary message sent while the analyst works", flush=True)
        a = asyncio.run(one_turn(False))
        print("    ", {k: a[k] for k in ("heard_by_analyst", "note_to_agent_s", "first_turn_s", "total_s")},
              flush=True)
        result["ordinary"] = a
        if AFTER:
            check(not a["heard_by_analyst"], "an ordinary message is not pushed onto a specialist")
            check(a["user_messages"].count(NOTE) == 1, "it is in the chat once")
            print("2. the same, sent now", flush=True)
            b = asyncio.run(one_turn(True))
            print("    ", {k: b.get(k) for k in ("heard_by_analyst", "taken_by", "note_to_agent_s",
                                                  "first_turn_s", "total_s")}, flush=True)
            result["now"] = b
            check(b["heard_by_analyst"], "the analyst followed what was sent now")
            check(b.get("taken_by") == "@analyst", f"the page is told who took it ({b.get('taken_by')})")
            check(b["user_messages"].count(NOTE) == 1, "it is in the chat once")
            check("turn_start" not in b["events"][b["events"].index("steer:now"):] if "steer:now" in b["events"]
                  else False, "it did not also run as a turn of its own")
            print("3. in a browser, pressing Send now", flush=True)
            asyncio.run(pictures())
    finally:
        down(procs)
    result["findings"] = FINDINGS
    (OUT / f"result-{'after' if AFTER else 'before'}.json").write_text(json.dumps(result, indent=1))
    print("FINDINGS:", FINDINGS)


if __name__ == "__main__":
    main()
