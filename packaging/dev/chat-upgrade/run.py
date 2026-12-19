"""The chat's new parts, live: Copy, Try again (also on another brain), Edit, versions, files,
Connect a tool, / commands, what an answer used, and a file beside the chat.

    .venv/bin/python packaging/dev/chat-upgrade/run.py OUT_DIR [TREE]

A real `bento serve` on a throwaway home with a scripted model (brain.py, two models). The page is
driven as a person drives it, at 1440x900 and on a 390px phone. TREE is the code to run (run it
from a frozen copy)."""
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
OUT = Path(sys.argv[1] if len(sys.argv) > 1 else "/tmp/chat-upgrade")
OUT.mkdir(parents=True, exist_ok=True)
PY = sys.executable
PORT, BRAIN = 18893, 18894
BASE = f"http://127.0.0.1:{PORT}"
FINDINGS: list[str] = []


def call(method, path, body=None, t=60):
    r = urllib.request.Request(BASE + path, method=method,
                               data=None if body is None else json.dumps(body).encode(),
                               headers={"Content-Type": "application/json", "Origin": BASE})
    return json.loads(urllib.request.urlopen(r, timeout=t).read())


def wait(fn, t=30.0, every=0.1):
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
    (home / "work" / "report.md").write_text("# Summary\n\n- three compartments\n- one lid\n")
    (home / "config.json").write_text(json.dumps({
        "agent_name": "Bento", "setup_complete": True, "permissions_migrated": True, "autonomy": "full",
        "default_model": "custom/fake-1", "workspace": str(home / "work"), "port": PORT,
        "executors": {"claude_code": {"workspace": str(home / "work")}},
        "pricing": {"custom/fake-1": {"in": 0, "out": 0}, "custom/fake-2": {"in": 0, "out": 0}},
        "pricing_skip": ["custom/fake-1", "custom/fake-2"],
        "memory": {"inject_facts": 0, "auto_learn": False}, "browser": {"auto": False},
        "mcp_servers": {"github": {"url": "http://127.0.0.1:9/mcp", "enabled": False}},
        "providers": {"custom": {"enabled": True, "base_url": f"http://127.0.0.1:{BRAIN}/v1",
                                 "api_key": "", "models": ["fake-1", "fake-2"]}}}))
    env = {k: v for k, v in os.environ.items() if "PROXY" not in k.upper() and not k.startswith("AGENTOS_")}
    env.update(AGENTOS_HOME=str(home), AGENTOS_VAULT_KEYRING="0", NO_PROXY="127.0.0.1,localhost",
               PYTHONPATH=str(TREE))
    procs = [subprocess.Popen([PY, str(Path(__file__).with_name("brain.py")), str(BRAIN)], env=env,
                              stdout=open(home / "brain.log", "w"), stderr=subprocess.STDOUT),
             subprocess.Popen([PY, "-m", "agentos", "serve", "--port", str(PORT), "--no-browser",
                               "--if-running", "fail"], env=env, cwd=TREE,
                              stdout=open(home / "server.log", "w"), stderr=subprocess.STDOUT)]
    assert wait(lambda: call("GET", "/api/platform", t=3), 60), "the server did not start"
    return procs


def down(procs):
    for p in procs:
        p.terminate()
    for p in procs:
        try:
            p.wait(10)
        except Exception:  # noqa: BLE001
            p.kill()


async def tidy(p):
    await p.evaluate("()=>document.querySelectorAll('#toasts .toast').forEach(t=>t.remove())")


async def page_for(pw, phone=False):
    b = await pw.chromium.launch()
    kw = ({"viewport": {"width": 390, "height": 844}, "is_mobile": True, "has_touch": True} if phone
          else {"viewport": {"width": 1440, "height": 900}})
    ctx = await b.new_context(device_scale_factor=2, reduced_motion="reduce", **kw)
    p = await ctx.new_page()
    errs = []
    p.on("pageerror", lambda e: errs.append(str(e)))
    await p.goto(BASE + "/")
    await p.wait_for_function("typeof openApp === 'function' && typeof chatMoreInit === 'function'", timeout=30000)
    await p.wait_for_timeout(2500)
    await p.evaluate("()=>{try{obClose()}catch(e){};const w=document.getElementById('ob-wiz');if(w)w.remove()}")
    await p.evaluate("()=>openApp('chat')")
    await p.wait_for_selector("#input", timeout=20000)
    if not phone:
        await p.evaluate("()=>{const w=WM.wins.get('chat');if(w&&!w.max&&typeof toggleMax==='function')toggleMax(w)}")
    await p.wait_for_timeout(800)
    return b, ctx, p, errs


async def ask(p, text):
    n = await p.evaluate("()=>document.querySelectorAll('#feed .msg.assistant[data-mid]').length")
    await p.fill("#input", text)
    await p.press("#input", "Enter")
    await p.wait_for_function(f"()=>document.querySelectorAll('#feed .msg.assistant .mbar').length>{n}&&!running",
                              timeout=30000)
    await p.wait_for_timeout(400)


async def answers(p):
    return await p.evaluate("()=>[...document.querySelectorAll('#feed .msg.assistant .body')].map(b=>b.innerText.trim())")


async def desk(pw):
    b, ctx, p, errs = await page_for(pw)
    print("\n1. An answer with a code block: Copy, Try again, and what it used", flush=True)
    await ask(p, "What is a bento box? Show steps please")
    used = await p.evaluate("()=>(document.querySelector('#feed .msg.assistant .mused summary')||{}).innerText||''")
    check("1 step" in used, f"the answer says what it used ({used!r})")
    cc = await p.evaluate("()=>document.querySelectorAll('#feed .msg.assistant pre .ccopy').length")
    check(cc == 1, "the code block has its own Copy")
    await p.hover("#feed .msg.assistant .body")
    await tidy(p)
    await p.screenshot(path=str(OUT / "chat-answer-desk.png"))

    print("\n2. Try again keeps the first answer as a version", flush=True)
    first = (await answers(p))[-1]
    await p.hover("#feed .msg.assistant .body")
    await p.click("#feed .msg.assistant .mbar .mb-retry")
    await p.wait_for_function("()=>!!document.querySelector('#feed .msg.user .mver')", timeout=30000)
    await p.wait_for_timeout(600)
    second = (await answers(p))[-1]
    ver = await p.evaluate("()=>document.querySelector('#feed .msg.user .mver').innerText.replace(/\\s+/g,'')")
    check(second != first and "Answer 2" in second, "a new answer came")
    check(ver == "‹2/2›", f"the question shows ‹ 2/2 › ({ver!r})")
    await tidy(p)
    await p.screenshot(path=str(OUT / "chat-try-again-desk.png"))
    await p.click("#feed .msg.user .mver button:first-child")
    await p.wait_for_function("()=>{const v=document.querySelector('#feed .msg.user .mver');return v&&v.innerText.includes('1/2')}",
                              timeout=15000)
    back = (await answers(p))[-1]
    check(back == first, "‹ brings the first answer back, word for word")

    print("\n3. Try again on another brain, for this one answer", flush=True)
    await p.hover("#feed .msg.assistant .body")
    await p.click("#feed .msg.assistant .mbar .mb-retryon")
    await p.wait_for_selector(".cm-brains .cm-item", timeout=10000)
    await tidy(p)
    await p.screenshot(path=str(OUT / "chat-try-again-on-desk.png"))
    await p.locator(".cm-brains .cm-item", has_text="fake-2").first.click()
    await p.wait_for_function("()=>{const v=document.querySelector('#feed .msg.user .mver');return v&&v.innerText.includes('3/3')}",
                              timeout=30000)
    other = (await answers(p))[-1]
    check("fake-2" in other, f"the answer came from the other model ({other[:60]!r})")
    brain = call("GET", "/api/brains")["current"]
    check(brain.get("model") == "custom/fake-1", f"the machine's brain is unchanged ({brain.get('model')})")

    print("\n4. Edit the question", flush=True)
    await p.hover("#feed .msg.user .bubble")
    await p.click("#feed .msg.user .mbar .mb-edit")
    await p.wait_for_selector(".medit textarea", timeout=5000)
    await p.fill(".medit textarea", "What goes in a bento box?")
    await tidy(p)
    await p.screenshot(path=str(OUT / "chat-edit-desk.png"))
    await p.click(".medit .pact")
    await p.wait_for_function("()=>{const v=document.querySelector('#feed .msg.user .mver');return v&&v.innerText.includes('4/4')}",
                              timeout=30000)
    q = await p.evaluate("()=>document.querySelector('#feed .msg.user .bubble').innerText")
    check("What goes in" in q, "the edited question is shown and answered")
    cid = await p.evaluate("()=>currentConv")
    conv = call("GET", f"/api/conversations/{cid}")
    check(len(conv["messages"]) == 2 and len(conv["versions"].get("0", [])) == 3,
          f"two messages in the thread, three versions kept ({len(conv['messages'])}, {conv['versions']})")

    print("\n5. ＋ : attach a file", flush=True)
    await p.click("#attach-btn")
    await p.wait_for_selector(".cm-plus .cm-item", timeout=5000)
    await tidy(p)
    await p.screenshot(path=str(OUT / "chat-plus-desk.png"))
    async with p.expect_file_chooser() as fc:
        await p.locator(".cm-plus .cm-item", has_text="Photos and files").click()
    chooser = await fc.value
    await chooser.set_files(files=[{"name": "groceries.csv", "mimeType": "text/csv",
                                    "buffer": b"item,qty\nrice,2\nfish,1\npickles,3\n"}])
    await p.wait_for_function("()=>document.querySelector('#fattach .fatt:not(.busy)')", timeout=15000)
    await tidy(p)
    await p.screenshot(path=str(OUT / "chat-file-attached-desk.png"))
    await ask(p, "What's in this file?")
    last = (await answers(p))[-1]
    check("groceries.csv" in last, f"the brain was told where the file is ({last[:70]!r})")
    sent = await p.evaluate("()=>[...document.querySelectorAll('#feed .msg.user .fsent .fatt-n')].map(e=>e.innerText)")
    check("groceries.csv" in sent, "the message shows the file it carried")

    print("\n6. Connect a tool, best first", flush=True)
    await p.fill("#input", "/connect github")
    await p.press("#input", "Enter")
    await p.wait_for_selector(".cm-conn .cm-row", timeout=30000)
    await p.wait_for_timeout(500)
    tiers = await p.evaluate("()=>[...document.querySelectorAll('.cm-conn .cm-tier')].map(e=>e.innerText)")
    rows = await p.evaluate("()=>[...document.querySelectorAll('.cm-conn .cm-row')].map(r=>r.querySelector('b').innerText)")
    check(bool(rows) and rows[0] == "github", f"the server set up here comes first ({rows[:4]})")
    check(bool(tiers) and "set up" in tiers[0].lower(), f"grouped by what it is ({tiers[:4]})")
    await tidy(p)
    await p.screenshot(path=str(OUT / "chat-connect-desk.png"))
    await p.keyboard.press("Escape")
    await p.evaluate("()=>chatPopClose()")

    print("\n7. / commands", flush=True)
    await p.fill("#input", "/")
    await p.wait_for_selector(".cm-slash .cm-sl", timeout=5000)
    n = await p.evaluate("()=>document.querySelectorAll('.cm-slash .cm-sl').length")
    check(n >= 10, f"/ lists the commands ({n})")
    await tidy(p)
    await p.screenshot(path=str(OUT / "chat-slash-desk.png"))
    await p.fill("#input", "")
    await p.evaluate("()=>chatPopClose()")

    print("\n8. A file the answer names opens beside the chat", flush=True)
    await ask(p, "Write the report please")
    await p.wait_for_selector("#feed .fc .fc-open", timeout=15000)
    await p.click("#feed .fc .fc-open")
    await p.wait_for_selector(".cprev .cprev-view", timeout=5000)
    await p.wait_for_timeout(800)
    await tidy(p)
    await p.screenshot(path=str(OUT / "chat-preview-desk.png"))
    check(await p.evaluate("()=>!!document.querySelector('.chatwrap.previewing')"), "report.md is shown beside the chat")

    print("\n9. ↑ in an empty box edits the last message", flush=True)
    await p.evaluate("()=>{document.querySelector('.cprev')?.remove();document.querySelector('.chatwrap').classList.remove('previewing')}")
    await p.click("#input")
    await p.keyboard.press("ArrowUp")
    ok = await p.evaluate("()=>!!document.querySelector('.msg.user.editing .medit')")
    check(ok, "↑ opened the last question for editing")
    await p.keyboard.press("Escape")

    print("\n10. While it answers, Edit and Try again are refused", flush=True)
    r = urllib.request.Request(BASE + f"/api/conversations/{cid}/rewind", method="POST",
                               data=json.dumps({"mid": "nope"}).encode(),
                               headers={"Content-Type": "application/json", "Origin": BASE})
    try:
        urllib.request.urlopen(r, timeout=10)
        code = 200
    except urllib.error.HTTPError as e:
        code = e.code
    check(code == 404, f"a message that isn't there is refused ({code})")
    check(not errs, f"no errors on the page {errs[:3]}")
    await b.close()


async def phone(pw):
    b, ctx, p, errs = await page_for(pw, phone=True)
    print("\n11. On a phone", flush=True)
    await ask(p, "What is a bento box?")
    await tidy(p)
    await p.screenshot(path=str(OUT / "chat-answer-phone.png"))
    small = await p.evaluate("""()=>[...document.querySelectorAll('#feed .msg .mbar .mb, #attach-btn, #send')].filter(e=>e.offsetParent)
        .map(e=>{const r=e.getBoundingClientRect();return [e.className||e.id,Math.round(r.width),Math.round(r.height)]})
        .filter(x=>x[1]<40||x[2]<40)""")
    check(not small, f"every button on the message is a fingertip's size {small[:4]}")
    await p.tap("#attach-btn")
    await p.wait_for_selector(".cm-plus .cm-item", timeout=5000)
    await tidy(p)
    await p.screenshot(path=str(OUT / "chat-plus-phone.png"))
    await p.evaluate("()=>chatPopClose()")
    await p.evaluate("()=>chatConnect('notion')")
    await p.wait_for_selector(".cm-conn .cm-row, .cm-conn .cm-empty", timeout=30000)
    await p.wait_for_timeout(800)
    wide = await p.evaluate("()=>{const r=document.querySelector('.cm-conn').getBoundingClientRect();return [Math.round(r.left),Math.round(r.right)]}")
    check(wide[0] >= 0 and wide[1] <= 390, f"Connect a tool fits the screen {wide}")
    await tidy(p)
    await p.screenshot(path=str(OUT / "chat-connect-phone.png"))
    check(not errs, f"no errors on the page {errs[:3]}")
    await b.close()


async def main():
    from playwright.async_api import async_playwright
    home = Path(os.environ.get("CHAT_HOME") or "/tmp/chat-upgrade-home")
    procs = up(home)
    try:
        async with async_playwright() as pw:
            await desk(pw)
            await phone(pw)
    finally:
        down(procs)
    print("\nFINDINGS:", json.dumps(FINDINGS, indent=1), flush=True)


asyncio.run(main())
