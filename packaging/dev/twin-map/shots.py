"""Screenshots for App Studio's Map, the twin in the Office and the Town, and the double-clicks,
from a real server on a throwaway home.

    .venv/bin/python packaging/dev/twin-map/shots.py OUT_DIR

The home gets a twin on Codex (twin.py reads the setting; Codex need not be installed to be
drawn) and an app with a schedule, ledger rows and a Telegram chat behind it, written into the
home's own database before the server starts. The twin's work is the events the server sends for
a hand-over (a delegate tool_start and the specialist's running status), played into the page's
one seam, scenePulse, because no signed-in Codex answers here.
"""
import asyncio
import json
import os
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "packaging/dev/industries"))
import shots as S  # noqa: E402

S.PORT, S.BRAIN = 18851, 18852
OUT = Path(sys.argv[1] if len(sys.argv) > 1 else "/tmp/twin-map")
OUT.mkdir(parents=True, exist_ok=True)

HTML = """<!doctype html><html><head><title>Price Watch</title>
<script type="application/json" id="bento-db">{"tables":{"quotes":{"symbol":"text","price":"real"}}}</script>
</head><body><h1>Price Watch</h1><div id="v"></div><script>
appTool('fetch_url',{url:'https://example.com/prices'});
appTool('remember',{text:'last check'});
appTool('mcp_kite_get_quotes',{symbols:['INFY']});
appLLM('Summarise the moves');
appData.set('last',{at:Date.now()});
appDB.query('SELECT * FROM quotes');
appServe('price', 'The latest price of a symbol', async a=>1);
</script></body></html>"""

SEED = r"""
import sys, time
from agentos.memory import Store
s = Store(sys.argv[1])
cid = s.create_conversation("Build me a price tracker for my watchlist", origin="telegram")
s.add_message(cid, "user", "Build me a price tracker for my watchlist")
aid = s.save_app("Price Watch", "▲", "Watch prices and tell me about drops", sys.argv[2], note="in Telegram: build", conversation_id=cid)
s.set_app_data(aid, '{"last": {"at": 1}, "watchlist": ["INFY", "TCS"]}')
s.add_task("refresh Price Watch's prices; if INFY drops 3%, telegram_send me", "interval", 600, None,
           time.time() + 600, app_id=aid)
s.add_grant("app", aid, "memory.write", "*", "allow")
s.add_grant("app", aid, "tool.use", "tool:llm_generate*", "allow")
for _ in range(14):
    s.audit_add("app", aid, "gui", "net.fetch", "net:https://example.com/prices", "allow")
for _ in range(5):
    s.audit_add("app", aid, "gui", "tool.use", "tool:llm_generate", "allow")
s.audit_add("app", aid, "gui", "mcp.use", "mcp:kite_get_quotes", "deny")
s.audit_add("app", aid, "gui", "fs.write", "fs:/tmp/prices.csv", "deny")
print(aid)
"""


def up(home):
    procs, base = S.up(home)
    S.down(procs[1:])
    cfgp = home / "config.json"
    cfg = json.loads(cfgp.read_text())
    cfg["twin"] = {"engine": "codex", "opinion": "asked"}
    cfg.setdefault("office", {})["look"] = "flat"
    cfgp.write_text(json.dumps(cfg))
    aid = subprocess.run([S.PY, "-c", SEED, str(home / "agentos.db"), HTML], env=S.env_for(home), cwd=S.ROOT,
                         capture_output=True, text=True)
    if aid.returncode:
        raise SystemExit(aid.stderr)
    procs[1] = subprocess.Popen([S.PY, "-m", "agentos", "serve", "--port", str(S.PORT), "--no-browser",
                                 "--if-running", "fail"], env=S.env_for(home), cwd=S.ROOT,
                                stdout=open(home / "logs" / "server.log", "a"), stderr=subprocess.STDOUT)
    S.wait_up(base + "/api/platform")
    return procs, base, aid.stdout.strip().splitlines()[-1]


HAND_OVER = """()=>{
  movementPulse('turn','c-twin',{type:'turn_start',conversation_id:'c-twin'});
  movementPulse('tool','delegate',{conversation_id:'c-twin',args:{subagent:'Bento-Codex',task:'a second opinion on the plan'}});
  setTimeout(()=>movementPulse('flow','Bento-Codex',{event:'status',ref:'Bento-Codex',status:'running',run_id:'r-twin'}),2600);
}"""


async def office_look(p, look):
    await p.evaluate(f"""async()=>{{await fetch('/api/office',{{method:'PUT',headers:{{'content-type':'application/json'}},
        body:JSON.stringify({{look:'{look}'}})}});document.querySelectorAll('.win').forEach(w=>{{try{{closeWin(w.id)}}catch(e){{}}}})}}""")
    await p.wait_for_timeout(500)


async def run(base, aid):
    from playwright.async_api import async_playwright
    async with async_playwright() as pw:
        b = await pw.chromium.launch(args=["--use-gl=angle", "--use-angle=swiftshader", "--enable-unsafe-swiftshader"])
        for name, kw in S.SIZES:
            ctx = await b.new_context(**kw)
            p = await ctx.new_page()
            await S.boot(p, base)
            # App Studio → Map
            await p.evaluate(f"()=>{{openApp('studio');setTimeout(()=>{{studioSelect('{aid}');setTimeout(()=>studioTab('map'),900)}},900)}}")
            await p.locator("#st-map .zm").wait_for(timeout=30000)
            await p.wait_for_timeout(1500)
            await S.shot(p, OUT / f"studio-map-{name}.png")
            await p.evaluate("()=>{const h=document.querySelector('#st-map');const id=h.dataset.zm;zmSelect(h,id,'g:tools')}")
            await p.wait_for_timeout(900)
            await S.shot(p, OUT / f"studio-map-tools-{name}.png")
            await p.evaluate("()=>{const h=document.querySelector('#st-map');const id=h.dataset.zm;zmSelect(h,id,'g:made')}")
            await p.wait_for_timeout(900)
            await S.shot(p, OUT / f"studio-map-built-in-{name}.png")
            if name != "desk":
                await ctx.close()
                continue
            # the flat Office: the twin steps out of the lead, then works beside it
            await office_look(p, "flat")
            await p.evaluate("()=>openApp('office')")
            await p.wait_for_timeout(500)
            await S.shot(p, OUT / f"office-twin-arrives-{name}.png")
            await p.wait_for_timeout(2500)
            await S.shot(p, OUT / f"office-twin-{name}.png")
            await p.evaluate(HAND_OVER)
            await p.wait_for_timeout(5200)
            await S.shot(p, OUT / f"office-twin-working-{name}.png")
            # the 3D office and the Town
            for look, tag in (("3d", "office3d"), ("island", "town")):
                await office_look(p, look)
                await p.evaluate("()=>openApp('office')")
                await p.wait_for_timeout(6000)
                await p.evaluate(HAND_OVER)
                await p.wait_for_timeout(5500)
                await S.shot(p, OUT / f"{tag}-twin-{name}.png")
                await p.evaluate("()=>{try{of3Focus(OFFICE.L.rooms[0].name)}catch(e){}}")
                await p.wait_for_timeout(2500)
                await S.shot(p, OUT / f"{tag}-twin-close-{name}.png")
            # double-click the bare desktop: the windows go, the scene shows; again: they come back
            await p.evaluate("()=>{openApp('chat');openApp('files')}")
            await p.wait_for_timeout(1500)
            await S.shot(p, OUT / f"desktop-before-dblclick-{name}.png")
            await p.evaluate("()=>document.getElementById('desktop').dispatchEvent(new MouseEvent('dblclick',{bubbles:true}))")
            await p.wait_for_timeout(1200)
            up_ = await p.evaluate("()=>[...WM.wins.values()].filter(w=>!w.min).length")
            await S.shot(p, OUT / f"desktop-after-dblclick-{name}.png")
            await p.evaluate("()=>document.getElementById('desktop').dispatchEvent(new MouseEvent('dblclick',{bubbles:true}))")
            await p.wait_for_timeout(1200)
            back = await p.evaluate("()=>[...WM.wins.values()].filter(w=>!w.min).length")
            print(f"windows up after a double-click: {up_}, after another: {back}")
            # the strip in Chat: a double-click opens the Office
            await p.evaluate("()=>{document.querySelectorAll('.win').forEach(w=>{try{closeWin(w.id)}catch(e){}})}")
            await p.wait_for_timeout(600)
            opened = await p.evaluate("""async()=>{openApp('chat');await new Promise(r=>setTimeout(r,1200));
              const s=document.createElement('div');s.className='pstrip';document.querySelector('.win .msgs,.win')?.appendChild(s);
              s.dispatchEvent(new MouseEvent('dblclick',{bubbles:true}));await new Promise(r=>setTimeout(r,1500));
              s.remove();return WM.wins.has('office')}""")
            print("double-click on the agents strip opened the Office:", opened)
            await ctx.close()
        await b.close()


def terminal(home, aid):
    out = subprocess.run([S.PY, "-m", "agentos", "studio", "map", "Price Watch"], env=S.env_for(home), cwd=S.ROOT,
                         capture_output=True, text=True)
    (OUT / "studio-map-terminal.txt").write_text("$ bento studio map \"Price Watch\"\n" + out.stdout + out.stderr)
    print(out.stdout)


def main():
    home = Path(os.environ.get("TMPDIR", "/tmp")) / "twin-map-home"
    procs, base, aid = up(home)
    try:
        asyncio.run(run(base, aid))
        terminal(home, aid)
    finally:
        S.down(procs)


if __name__ == "__main__":
    main()
