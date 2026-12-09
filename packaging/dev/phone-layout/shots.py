"""The phone layout, photographed and measured on a real server.

    .venv/bin/python packaging/dev/phone-layout/shots.py OUT

A real `bento serve` on a throwaway home with a stand-in model and two of Bento's own apps
installed, opened in Chromium with touch emulation at 390x844 and 360x640. It takes the
pictures the docs use (Home, Apps, an app's sheet, an app open, Chat, an approval, More, the
"can't reach your Bento" screen), checks the same page at 1440x900 has none of the phone
layout, and measures every control on each tab: at least 44px both ways, a tap at its centre
hits it, and nothing is wider than the screen. Prints what it found; an empty list is the pass.
"""
import asyncio
import json
import sys
import tempfile
import urllib.request
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent / "industries"))
import shots as S  # noqa: E402
from playwright.async_api import async_playwright  # noqa: E402


def call(base, path, body=None, method=None):
    req = urllib.request.Request(base + path, data=json.dumps(body).encode() if body is not None else None,
                                 method=method or ("POST" if body is not None else "GET"),
                                 headers={"Content-Type": "application/json", "Origin": base})
    return json.loads(urllib.request.urlopen(req, timeout=60).read())

def seed(base):
    ids = {}
    for slug, icon in (("habit-tracker", "✅"), ("kanban-board", "🗂️")):
        pkg = json.load(open(f"registry/apps/{slug}/{slug}.agentapp.json"))
        name = pkg["manifest"].get("name") or slug
        made = call(base, "/api/apps/new", {"name": name, "icon": icon})
        src = call(base, f"/api/apps/{made['id']}/source")
        call(base, f"/api/apps/{made['id']}/source", {"html": pkg["html"], "base": src.get("version") or src.get("base")}, "PUT")
        ids[slug] = made["id"]
    a = ids["habit-tracker"]
    for action, res in (("tool.use", "tool:llm_generate*"), ("app.data.write", "app:" + a), ("net.fetch", "net:https://api.quotable.io/*")):
        call(base, "/api/grants", {"principal_kind": "app", "principal_id": a, "action": action, "resource": res})
    call(base, "/api/grants", {"principal_kind": "app", "principal_id": a, "action": "fs.read", "resource": "fs:*", "effect": "deny"})
    return ids


JS = """()=>{
  const out=[];
  const roots=['#phone .ph-pane:not([hidden])','#ptabs','#ph-sheet:not([hidden])','#omnibar','#composer'];
  for(const r of roots){const root=document.querySelector(r);if(!root)continue;
    for(const el of root.querySelectorAll('button,a,input,label.psw,[role=button]')){
      if(!el.checkVisibility||!el.checkVisibility())continue;
      const b=el.getBoundingClientRect();if(b.width<1||b.height<1)continue;
      if(b.bottom<0||b.top>innerHeight)continue;
      // what has scrolled under the tabs, the ask bar or a sheet is not on offer right now
      const cyy=b.top+b.height/2, tabsTop=document.getElementById('ptabs').getBoundingClientRect().top;
      const bar=document.getElementById('omnibar').getBoundingClientRect();
      if(r.startsWith('#phone')&&(cyy>Math.min(tabsTop,bar.height?bar.top:tabsTop)-4||!document.getElementById('ph-sheet').hidden))continue;
      if(r==='#ptabs'&&!document.getElementById('ph-sheet').hidden)continue;
      if(el.id==='ph-desk'||el.classList.contains('psw'))continue;   // the whole row is the target
      const cx=b.left+b.width/2, cy=b.top+b.height/2;
      const hit=document.elementFromPoint(cx,cy);
      const ok=hit&&(el===hit||el.contains(hit)||hit.contains(el)&&hit.closest('button,label,a')===el.closest('button,label,a'));
      const cls=(el.className||'').toString().slice(0,30);
      if(b.width<43.5||b.height<43.5||!ok||b.right>innerWidth+0.5||b.left<-0.5)
        out.push({r,tag:el.tagName,cls,id:el.id,t:(el.textContent||'').trim().slice(0,24),w:Math.round(b.width),h:Math.round(b.height),ok:!!ok,x:Math.round(b.left),y:Math.round(b.top),hit:hit?(hit.tagName+'.'+(hit.className||'').toString().slice(0,30)):''});
    }}
  return {bad:out,sw:document.documentElement.scrollWidth,iw:innerWidth};
}"""



async def measure(p, ids, label):
    bad = []
    for tab in ("home", "apps", "more"):
        await p.tap(f'#ptabs button[data-t="{tab}"]')
        await p.wait_for_timeout(500)
        got = await p.evaluate(JS)
        bad += [(label, tab, b) for b in got["bad"]]
        if got["sw"] > got["iw"]:
            bad.append((label, tab, f"page is {got['sw']}px wide on a {got['iw']}px screen"))
    await p.tap('#ptabs button[data-t="apps"]')
    await p.wait_for_timeout(300)
    await p.evaluate("(id)=>phoneAppSheet(id)", "ua_" + ids["habit-tracker"])
    await p.wait_for_timeout(800)
    bad += [(label, "sheet", b) for b in (await p.evaluate(JS))["bad"]]
    await p.evaluate("phoneSheetClose()")
    # Chat's composer: image, text, mic and send in one row
    await p.tap('#ptabs button[data-t="chat"]')
    await p.wait_for_timeout(1200)
    got = await p.evaluate(JS)
    bad += [(label, "chat", b) for b in got["bad"] if b["r"] == "#composer"]
    row = await p.evaluate("['attach-btn','input','mic','send'].map(i=>Math.round(document.getElementById(i).getBoundingClientRect().bottom))")
    if len(set(row)) != 1:
        bad.append((label, "chat", f"the composer is not one row: bottoms {row}"))
    top = await p.evaluate("['cs-toggle','execchip','modelchip','tb-more'].map(i=>{const b=document.getElementById(i).getBoundingClientRect();return [Math.round(b.top),Math.round(b.width),Math.round(b.height)]})")
    if len({t[0] for t in top}) != 1 or min(t[1] for t in top) < 44 or min(t[2] for t in top) < 44:
        bad.append((label, "chat", f"the header is not one row of fingertip controls: {top}"))
    await p.go_back()
    await p.wait_for_timeout(500)
    await p.tap('#ptabs button[data-t="home"]')
    await p.wait_for_timeout(300)
    return bad


APPROVAL = """()=>handle({type:'approval_request',id:'ph1',name:'run_command',args:{command:'npm test -- --watch=false'},
  card:{goal:'Run the tests before I change the parser',said:true,body:'npm test -- --watch=false',lines:1,chars:26,cut:0,who:'Bento',
        means:['It runs this command in your workspace.'],choices:[]}})"""

async def main(out):
    out.mkdir(parents=True, exist_ok=True)
    tmp = Path(tempfile.mkdtemp(prefix="bento-mob-"))
    procs, base = S.up(tmp / "home")
    try:
        ids = seed(base)
        async with async_playwright() as pw:
            b = await pw.chromium.launch()
            async def phone(w, h):
                ctx = await b.new_context(viewport={"width": w, "height": h}, device_scale_factor=2, is_mobile=True,
                                          has_touch=True, service_workers="allow")
                p = await ctx.new_page(); p.errs = []
                p.on("pageerror", lambda e: p.errs.append(str(e)))
                await S.boot(p, base); await p.wait_for_timeout(900)
                return p
            p = await phone(390, 844)
            found = await measure(p, ids, "390")
            await p.evaluate("localStorage.setItem('phone.install','no');phoneHomePaint()")
            await p.wait_for_timeout(300)
            await p.screenshot(path=str(out / "phone-layout-home.png"))
            await p.tap('#ptabs button[data-t="apps"]'); await p.wait_for_timeout(600)
            await p.screenshot(path=str(out / "phone-layout-apps.png"))
            ua = "ua_" + ids["habit-tracker"]
            await p.evaluate("(id)=>phoneAppSheet(id)", ua); await p.wait_for_timeout(900)
            await p.screenshot(path=str(out / "phone-layout-app-sheet.png"))
            await p.tap('.phs-btns [data-a="open"]'); await p.wait_for_timeout(2800)
            await p.screenshot(path=str(out / "phone-layout-app-open.png"))
            await p.go_back(); await p.wait_for_timeout(500)
            # chat: one question to the stand-in brain
            await p.tap('#ptabs button[data-t="chat"]'); await p.wait_for_timeout(1200)
            await p.fill('#input', 'What can you do from my phone?'); await p.keyboard.press('Enter')
            await p.wait_for_timeout(6000)
            await p.screenshot(path=str(out / "phone-layout-chat.png"))
            await p.go_back(); await p.wait_for_timeout(500)
            await p.tap('#ptabs button[data-t="home"]'); await p.wait_for_timeout(500)
            await p.evaluate(APPROVAL); await p.wait_for_timeout(1500)
            await p.screenshot(path=str(out / "phone-layout-approval.png"))
            await p.evaluate("handle({type:'approval_resolved',id:'ph1',how:{kind:'answered',where:'this screen'}})")
            await p.wait_for_timeout(4500)
            await p.evaluate("localStorage.removeItem('phone.install')")
            await p.tap('#ptabs button[data-t="more"]'); await p.wait_for_timeout(600)
            await p.screenshot(path=str(out / "phone-layout-more.png"))
            print("390 errors", p.errs[:5])
            # a small Android screen
            q = await phone(360, 640)
            found += await measure(q, ids, "360")
            print("measured, under the floor or covered:", found)
            await q.screenshot(path=str(out / "phone-layout-home-360.png"))
            await q.tap('#ptabs button[data-t="apps"]'); await q.wait_for_timeout(500)
            await q.screenshot(path=str(out / "phone-layout-apps-360.png"))
            print("360 errors", q.errs[:5])
            # the same page on a desktop: unchanged
            d = await (await b.new_context(viewport={"width": 1440, "height": 900}, device_scale_factor=1)).new_page()
            await S.boot(d, base); await d.wait_for_timeout(1500)
            await d.screenshot(path=str(out / "phone-layout-desktop-1440.png"))
            print("1440 phone class:", await d.evaluate("document.body.classList.contains('phone')"))
            # the machine goes away
            await p.wait_for_timeout(1200)
            S.down(procs[1:]); procs[:] = procs[:1]
            try: await p.reload(timeout=15000)
            except Exception as e: print("reload:", str(e)[:80])
            await p.wait_for_timeout(1200)
            await p.screenshot(path=str(out / "phone-layout-offline.png"))
            print("offline:", (await p.inner_text("h1"))[:60])
            await b.close()
    finally:
        S.down(procs)




if __name__ == "__main__":
    asyncio.run(main(Path(sys.argv[1])))
