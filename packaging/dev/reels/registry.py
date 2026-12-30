"""A reel style to the registry and back, live: a person's own goes out, somebody else's is looked at, added and opened.

    .venv/bin/python packaging/dev/reels/registry.py OUT_DIR [TREE]

A real `bento serve` on a throwaway home, signed in to the stand-in registry (packaging/dev/registry-reel/hub.py, which lists the
style Seaside Postcard). Run it from a frozen copy: TREE is the code to run."""
import asyncio
import importlib.util
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
spec = importlib.util.spec_from_file_location("scenes_run", HERE.parent / "scenes/run.py")
sc = importlib.util.module_from_spec(spec)
spec.loader.exec_module(sc)
sc.SEED = r'''
from pathlib import Path
from agentos import config as cfgmod, reel as rm, reelstyle as rs, registryhub as hub
from agentos.memory import Store
hub.start_login('ada@example.com'); hub.finish_login('123456'); hub.set_handle('ada'); hub.register_machine("Ada's laptop")
store = Store()
row, _ = rs.save(store, {"name": "Night Shift", "line": "Dark, quiet and a little blue.", "base": "studio", "accent": "#2456e6", "grade": "cool", "frame": "corners", "mark": "sweep", "track": "lofi", "motion": "calm", "sign": "Paper & Co"})
raw = __import__('json').loads(Path("packaging/dev/reels/night.json").read_text(encoding="utf-8"))
rm.new(store, {**rm.clean(raw.get("reel") or raw)[0], "look": row["id"]}, directed=True)
print(row["id"])
'''


def listed():
    import urllib.request
    return [r["slug"] for r in json.loads(urllib.request.urlopen(f"http://127.0.0.1:{sc.HUB}/rest/v1/catalog?kind=eq.reel", timeout=5).read())]


async def walk(pw, mine):
    b, ctx, p, errs = await sc.page_for(pw)
    await p.evaluate(f"()=>regPublishFrom('reel',{mine!r})")
    await p.wait_for_selector("#rp-check", timeout=20000)
    await p.wait_for_timeout(700)
    await p.click("#rp-check")
    await p.wait_for_selector("#rp-go", timeout=30000)
    said = " ".join((await p.inner_text("#reg-pub-body")).split())
    sc.check("Studio" in said and "Lo-fi" in said, "the check says what the style is like, in words")
    sc.check("Paper & Co" not in said, "the name it's signed with doesn't go")
    await p.evaluate("()=>document.getElementById('rp-go').scrollIntoView({block:'end'})")
    await sc.tidy(p)
    await p.screenshot(path=str(sc.OUT / "reel-publish-desk.png"))
    await p.click("#rp-go")
    sc.check(bool(sc.wait(lambda: "night-shift" in listed(), 30)), "published: the registry lists reel/night-shift")
    await p.evaluate("()=>{for(const w of [...WM.wins.values()])closeWin(w);STORE_TAB='registry';openApp('store')}")
    await p.wait_for_selector(".reg-card", timeout=20000)
    await p.locator('.reg-kinds button[data-k="reel"]').click()
    card = p.locator(".reg-card", has_text="Seaside Postcard")
    await p.wait_for_function("()=>document.querySelectorAll('.reg-card').length===2", timeout=15000)       # the filter's own list, not the one before it
    await p.wait_for_timeout(500)
    await card.locator("[data-get]").click()
    await p.wait_for_selector(".reg-reel", timeout=20000)
    drawn = await p.wait_for_function("()=>{const c=document.querySelector('.reg-reel');if(!c||c.width<9)return false;const d=c.getContext('2d').getImageData(c.width>>1,c.height>>1,1,1).data;return d[3]>0}", timeout=30000)
    sc.check(bool(drawn), "it plays on its own card before anything is added")
    await p.locator(".reg-scene").evaluate("e=>e.scrollIntoView({block:'start'})")
    await p.wait_for_timeout(900)
    await sc.tidy(p)
    await p.screenshot(path=str(sc.OUT / "reel-get-desk.png"))
    await p.click("#reg-inst")
    await p.wait_for_selector("#reg-reel-open", timeout=20000)
    kit = {s["name"] for s in sc.call("GET", "/api/reels/kit")["styles"]}
    sc.check(kit == {"Night Shift", "Seaside Postcard"}, f"it joined the looks and yours is kept: {sorted(kit)}")
    await p.click("#reg-reel-open")
    await p.wait_for_function("()=>STAGE.tab==='reels' && REELS.cur", timeout=20000)
    await p.wait_for_timeout(4500)
    await sc.tidy(p)
    await p.screenshot(path=str(sc.OUT / "reel-opened-desk.png"))
    sc.check(not errs, "nothing went wrong in the page " + "; ".join(errs[:2]))
    await b.close()
    b, ctx, p, errs = await sc.page_for(pw, True)
    await p.evaluate("()=>{STORE_TAB='registry';openApp('store')}")
    await p.wait_for_selector(".reg-card", timeout=20000)
    await p.locator('.reg-kinds button[data-k="reel"]').click()
    card = p.locator(".reg-card", has_text="Seaside Postcard")
    await p.wait_for_function("()=>document.querySelectorAll('.reg-card').length===2", timeout=15000)
    await p.wait_for_timeout(500)
    await card.locator("[data-get]").click()
    await p.wait_for_selector(".reg-reel", timeout=20000)
    await p.wait_for_timeout(5000)
    wide = await p.evaluate("()=>document.documentElement.scrollWidth")
    sc.check(wide <= 390, f"phone: fits ({wide}px)")
    await p.locator(".reg-scene").evaluate("e=>e.scrollIntoView({block:'start'})")
    await p.wait_for_timeout(500)
    await sc.tidy(p)
    await p.screenshot(path=str(sc.OUT / "reel-get-phone.png"))
    sc.check(not errs, "phone: nothing went wrong in the page " + "; ".join(errs[:2]))
    await b.close()


async def main():
    from playwright.async_api import async_playwright
    procs, env, mine = sc.up(sc.OUT / "home")
    try:
        async with async_playwright() as pw:
            await walk(pw, mine)
    finally:
        for x in procs:
            x.terminate()
    print(json.dumps({"findings": sc.FINDINGS}))
    sys.exit(1 if sc.FINDINGS else 0)


if __name__ == "__main__":
    asyncio.run(main())
