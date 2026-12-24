"""Everything that pops up, all at once, on a real server: nothing may cover anything.

    python packaging/dev/popups/run.py --out DIR          (from a frozen copy of the tree)

Puts up toasts, a repeated one, an approval (two), Bento's card and the bubble, on a bare desktop, over a
window, in Chat and on a 390px phone, and measures every pair of boxes, and each against the dock, the ask
box, the tabs and the message box. Then the behaviours: repeats fold, three at most, one that waits tucks
away, one that's settled leaves. About a minute."""
import argparse
import asyncio
import json
import os
import subprocess
import sys
import time
import urllib.request
from pathlib import Path

ap = argparse.ArgumentParser()
ap.add_argument("--out", required=True)
ap.add_argument("--port", type=int, default=8734)
a = ap.parse_args()
OUT = Path(a.out).resolve()
OUT.mkdir(parents=True, exist_ok=True)
HOME = OUT / f"home-{int(time.time())}"
HOME.mkdir()
B = f"http://127.0.0.1:{a.port}"
(HOME / "config.json").write_text(json.dumps({"agent_name": "Bento", "setup_complete": True, "permissions_migrated": True,
    "engine": "aria", "port": a.port, "default_model": "ollama/none", "browser": {"auto": False}, "memory": {"auto_learn": False}}))
TREE = Path(__file__).resolve().parents[3]
SRV = subprocess.Popen([os.environ.get("BENTO_PY", sys.executable), "-m", "agentos", "serve", "--port", str(a.port), "--no-browser"],
                       cwd=TREE, stdout=open(OUT / "server.log", "w"), stderr=subprocess.STDOUT,
                       env={**os.environ, "AGENTOS_HOME": str(HOME), "AGENTOS_VAULT_KEYRING": "0", "AGENTOS_NO_ACCOUNT_STEP": "1", "PYTHONPATH": str(TREE)})
BAD = []


def check(ok, what):
    print(("ok   " if ok else "BAD  ") + what)
    if not ok:
        BAD.append(what)


ALL = """()=>{
  toast('Saved.');toast('Saved.');toast('Saved.');
  toast('Could not reach the printer.');
  toast('Your Tuesday Brief: two things need you',{label:'Play',go(){},ms:60000,key:'brief'});
  handle({type:'approval_request',id:'a1',name:'run_command',args:{command:'npm test'},reason:'asks first',conversation_id:'other'});
  handle({type:'approval_request',id:'a2',name:'write_file',args:{path:'notes.md'},reason:'asks first',conversation_id:'other'});
  desktopCard('suggcard','<div class="pc-head">Bento has an idea</div><div class="pc-text">Want the weekly report every Friday?</div>',()=>{},()=>{});
  handle({type:'turn_start',conversation_id:'other',model:'x'});
}"""
BOXES = """()=>{
  const vis=e=>{const r=e.getBoundingClientRect(),s=getComputedStyle(e);return r.width>2&&r.height>2&&s.display!=='none'&&s.visibility!=='hidden'&&+s.opacity>.05};
  const box=(n,e)=>{const r=e.getBoundingClientRect();return [n,r.left,r.top,r.right,r.bottom]};
  const pops=[...document.querySelectorAll('#pops>.ap-float,#pops>.procard,#toasts .toast,#aibubble.on')].filter(vis).map(e=>box(e.id||e.className.slice(0,24),e));
  const bare=!document.body.classList.contains('has-win');
  const own=['#taskbar','#omnibar','#ptabs','.win.active #combox',...(bare?['#home .hm-goal']:[])].flatMap(s=>[...document.querySelectorAll(s)].filter(vis).map(e=>box(s,e)));
  return {pops,own,w:innerWidth,h:innerHeight,mb:document.getElementById('menubar')?document.getElementById('menubar').getBoundingClientRect().bottom:0};
}"""


def hit(a, b):
    return min(a[3], b[3]) - max(a[1], b[1]) > 1 and min(a[4], b[4]) - max(a[2], b[2]) > 1


async def measure(p, name):
    await p.wait_for_timeout(1700)
    d = await p.evaluate(BOXES)
    await p.screenshot(path=str(OUT / f"{name}.png"))
    pairs = [(x[0], y[0]) for i, x in enumerate(d["pops"]) for y in d["pops"][i + 1:] if hit(x, y)]
    over = [(x[0], y[0]) for x in d["pops"] for y in d["own"] if hit(x, y)]
    off = [x[0] for x in d["pops"] if x[1] < 0 or x[3] > d["w"] + 1 or x[2] < d["mb"] - 1 or x[4] > d["h"]]
    check(not pairs, f"{name}: none of the {len(d['pops'])} cover each other {pairs or ''}")
    check(not over, f"{name}: none cover what you're using {over or ''}")
    check(not off, f"{name}: all on the screen {off or ''}")


async def main():
    from playwright.async_api import async_playwright
    for _ in range(120):
        try:
            urllib.request.urlopen(B + "/api/platform", timeout=5)
            break
        except Exception:
            await asyncio.sleep(.5)
    async with async_playwright() as pw:
        b = await pw.chromium.launch()

        async def page(phone):
            c = await b.new_context(**(dict(viewport={"width": 390, "height": 844}, device_scale_factor=2, is_mobile=True, has_touch=True)
                                       if phone else dict(viewport={"width": 1440, "height": 900}, device_scale_factor=1)))
            p = await c.new_page()
            p.on("pageerror", lambda e: check(False, f"page error: {e}"))
            await p.add_init_script("try{localStorage.setItem('immersive.scene','aurora');localStorage.setItem('immersive.chosen','1');localStorage.setItem('immersive.town','1')}catch(e){}")
            await p.goto(B + "/")
            await p.wait_for_function("()=>typeof openApp==='function'&&typeof popsFit==='function'")
            await p.wait_for_timeout(4500)
            await p.evaluate("()=>document.querySelectorAll('#toasts .toast').forEach(t=>t.remove())")
            return p
        clear = """()=>{document.querySelectorAll('#toasts .toast,#pops>.procard,#pops>.ap-float').forEach(t=>t.remove());for(const k in APPROVALS)delete APPROVALS[k];
          handle({type:'turn_end',conversation_id:'other'});AIB.seen=0;aiBubble();WM.wins.forEach(w=>closeWin(w))}"""
        for phone in (False, True):
            p, n = await page(phone), "phone" if phone else "desk"
            await p.evaluate(ALL)
            await measure(p, f"1-home-{n}")
            await p.evaluate("()=>openApp('chat')")
            await measure(p, f"2-chat-{n}")
            await p.evaluate(clear)
            await p.wait_for_timeout(600)
            await p.evaluate("()=>openApp('settings')")
            await p.evaluate(ALL)
            await measure(p, f"3-window-{n}")
            if not phone:
                n_t = await p.locator("#toasts .toast").count()
                check(n_t <= 3, f"at most three toasts ({n_t})")
                await p.evaluate("()=>{document.querySelectorAll('#toasts .toast.k-ok').forEach(t=>t.remove());for(let i=0;i<3;i++)toast('Copied.')}")
                check("×3" in await p.inner_text("#toasts"), "the same words three times are one toast with a count")
                check(await p.locator("#pops>.ap-float:visible").count() == 1 and "1 more question" in await p.inner_text("#pops"), "one question at a time, and it says one more comes")
                await p.wait_for_timeout(8500)
                left = await p.evaluate("()=>[...document.querySelectorAll('#toasts .toast')].map(t=>[t.textContent,t.classList.contains('tucked')])")
                check(len(left) == 1 and left[0][1], f"after ten seconds only the one that waits is left, tucked away {left}")
                await p.screenshot(path=str(OUT / "4-tucked-desk.png"))
                await p.evaluate("()=>toastDone('brief')")
                await p.evaluate("()=>{const e=APPROVALS.a1;toast('Approval needed: x',{key:'approval',label:'Review',go(){},ms:12000,until:()=>!APPROVALS.a1});handle({type:'approval_resolved',id:'a1',approved:true,how:'elsewhere'})}")
                await p.wait_for_timeout(1600)
                check(await p.locator("#toasts .toast").count() == 0, "what is settled goes away by itself")
            await p.context.close()
        await b.close()


try:
    asyncio.run(main())
finally:
    SRV.terminate()
    SRV.wait(20)
print("FINDINGS:", BAD or "none")
sys.exit(1 if BAD else 0)
