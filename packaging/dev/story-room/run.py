"""An ordinary answer on the Stage, photographed from a real server on a throwaway home (agentos/storyroom.py).

    python packaging/dev/story-room/run.py OUT [--port 8790] [--phone] [--day] [--only cafes,moon,chips,rain,earn,week,loaf] [--size 1300x740] [--chat]

Scenes are put on the Stage as show_scene puts them, with no AI, then the page is opened and each one is waited for. It
prints how long each picture took, and any error the page had. The streets are the real open map's, so it needs that
host; without it the cafés are shown on the world from orbit. Run it from a copy of the tree nobody is editing."""
import argparse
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
SCENES = {
    "cafes": ("Show me the best cafés in Bangalore", dict(kind="map", title="Eight cafés, four of them in Indiranagar", caption="Four of them stand close together, so start there.", source="Café guides", points=[
        dict(lat=12.9631, lon=77.6387, label="Lavonne", note="Croissants and pastry"), dict(lat=12.9698, lon=77.6412, label="Kopitiam Lah", note="Kaya toast and kopi"),
        dict(lat=12.9352, lon=77.6245, label="Third Wave Coffee", note="Flat whites, all day"), dict(lat=12.9757, lon=77.6011, label="Koshy's", note="Open since 1940"),
        dict(lat=12.9701, lon=77.6370, label="Araku Coffee", note="Beans from one valley"), dict(lat=12.9372, lon=77.6177, label="Dyu Art Cafe", note="A courtyard under old trees"),
        dict(lat=12.9540, lon=77.5688, label="Brahmin's Coffee Bar", note="Filter coffee since 1965"), dict(lat=12.9789, lon=77.6400, label="Blue Tokai", note="Roasts here")])),
    "moon": ("How far did each Moon mission go?", dict(kind="chart", chart_type="bar", title="How far each Moon mission went", caption="Artemis I went further from Earth than any ship built for people.", source="NASA", unit="km",
             series=[dict(name="Distance", points=[["Apollo 11", 389600], ["Apollo 13", 400200], ["Artemis I", 432200]])])),
    "chips": ("Show me how the chip makers grew", dict(kind="chart", chart_type="line", title="Two chip makers, eight years", caption="One line is nearly the whole picture.", illustrative=True, unit="$", y_label="Trillion",
              series=[dict(name="Maker A", points=list(zip(range(2019, 2027), [.14, .32, .73, .36, 1.2, 3.3, 4.1, 4.6]))), dict(name="Maker B", points=list(zip(range(2019, 2027), [.05, .11, .17, .1, .24, .2, .35, .4])))])),
    "rain": ("Where does it rain most?", dict(kind="map", title="The wettest places on Earth", caption="All four stand where wet sea air meets a hill.", source="World Meteorological Organization", unit="mm", points=[
        dict(lat=25.27, lon=91.73, label="Mawsynram", value=11871), dict(lat=5.38, lon=-77.0, label="Tutunendo", value=11770), dict(lat=22.07, lon=-159.5, label="Mount Waialeale", value=9763), dict(lat=3.5, lon=8.7, label="Debundscha", value=10299)])),
    # two series, one bar below nothing and one far above the rest: the picture that was cut off at the top beside the chat
    "earn": ("What could a stall earn a month?", dict(kind="chart", chart_type="bar", title="What a small and a large stall could earn a month", illustrative=True,
             caption="A usual month already earns a little. The best month is several times what even a busy fair brings in.",
             series=[dict(name="Small stall", points=[["A wet month: about break-even", -3000], ["A usual month", 800], ["A busy month: two fairs", 2000], ["Festival month", 4000], ["The best month on record", 15000]]),
                     dict(name="Large stall", points=[["A wet month: about break-even", -12000], ["A usual month", 3200], ["A busy month: two fairs", 8000], ["Festival month", 16000], ["The best month on record", 60000]])])),
    "week": ("How was our week?", dict(kind="numbers", title="A week at the counter", caption="More people came, and each spent about the same.", source="Your till", items=[
        dict(label="Cups a day", value="1,840", delta="+12%"), dict(label="Average bill", value="320", unit="₹"), dict(label="Busiest hour", value="17:00", note="Most of it on Fridays"), dict(label="New regulars", value="64", delta="-3 on last week")])),
    "loaf": ("How do I bake sourdough?", dict(kind="steps", title="Bread from a starter", caption="Two days, and about an hour of work.", items=[
        dict(title="Feed the starter", text="Equal flour and water, by weight."), dict(title="Wait for bubbles", text="It should double in about six hours."), dict(title="Mix the dough", text="Hold back a little water."),
        dict(title="Fold, don't knead", text="Four times, half an hour apart."), dict(title="Bake it hot", text="A closed pot, lid off for the last twenty minutes.")])),
}


async def look(a, port, at, out):
    from playwright.async_api import async_playwright
    async with async_playwright() as p:
        b = await p.chromium.launch()
        w, h = (int(v) for v in a.size.split("x"))
        x = await b.new_context(viewport={"width": 390, "height": 844} if a.phone else {"width": w, "height": h}, is_mobile=a.phone, has_touch=a.phone, device_scale_factor=2 if a.phone else 1)
        pg, bad = await x.new_page(), []
        pg.on("pageerror", lambda e: bad.append(str(e)[:300]))
        if a.day:
            await pg.clock.set_system_time("2026-12-26T11:00:00")
        await pg.goto(f"http://127.0.0.1:{port}/")
        await pg.wait_for_timeout(2500)
        for n, cid, ans in at:
            t = time.time()
            await pg.evaluate("a=>stageOpen(a[0],a[1],0)", [cid, ans])
            if n == at[0][0] and a.grow:                      # asked for in a narrow window, which is then made wide
                await pg.wait_for_timeout(900)
                await pg.evaluate("()=>{const w=WM.wins.get('stage').el;w.style.left='40px';w.style.top='60px';w.style.width='430px';w.style.height='640px'}")
                try:
                    await pg.wait_for_function("()=>document.querySelector('.stg.on .sy-pic.in,.stg.on .sy-frame.in')", timeout=60000)
                except Exception:                                 # noqa: BLE001
                    print(f"{n}: no picture in the narrow window after 60 s")
                await pg.wait_for_timeout(1200)
                await pg.screenshot(path=str(out / f"{n}-narrow.png"))
                await pg.evaluate("()=>{const w=WM.wins.get('stage');if(w&&!w.max)toggleMax(w)}")
                if a.chat and await pg.locator(".st-chat-b:not(.on)").count():
                    await pg.locator(".st-chat-b:not(.on)").first.click()
                await pg.wait_for_timeout(1500)
                await pg.screenshot(path=str(out / f"{n}-widened.png"))       # the moment after: what was there, in the new room
                fit = await pg.evaluate("()=>{const t=document.querySelector('.stg'),i=[...document.querySelectorAll('.sy-pic')].pop();if(!t||!i)return null;const a=t.getBoundingClientRect(),b=i.getBoundingClientRect();"
                                        "return {room:[Math.round(a.width),Math.round(a.height)],pic:[Math.round(b.left-a.left),Math.round(b.top-a.top),Math.round(b.width),Math.round(b.height)],natural:[i.naturalWidth,i.naturalHeight],whole:i.classList.contains('whole')}}")
                print("  just after it was widened:", fit)
            elif n == at[0][0]:
                await pg.wait_for_timeout(900)
                await pg.evaluate("()=>{const w=WM.wins.get('stage');if(w&&!w.max&&!document.body.classList.contains('phone'))toggleMax(w)}")
                if a.chat:                                    # the chat beside it makes the picture's room nearly square
                    if await pg.locator(".st-chat-b:not(.on)").count():
                        await pg.locator(".st-chat-b:not(.on)").first.click()
                    await pg.wait_for_timeout(900)
                await pg.screenshot(path=str(out / f"{n}-first.png"))
            try:
                await pg.wait_for_function("()=>document.querySelector('.stg.on .sy-pic.in,.stg.on .sy-frame.in')", timeout=45000)
                print(f"{n}: {time.time() - t:.0f} s,", await pg.evaluate("()=>STORY.frame?'live':'a finished picture'"))
            except Exception:                                     # noqa: BLE001
                print(f"{n}: no picture after 45 s")
            await pg.wait_for_timeout(1300)
            await pg.screenshot(path=str(out / f"{n}.png"))
            said = await pg.evaluate("()=>{const p=document.querySelector('.stg')?.parentElement?.querySelector('.st-chat');return p?p.textContent:''}")
            if said and SCENES[n][0] not in said:
                print("  the chat beside it is another answer's")
            if n == "cafes":
                await pg.wait_for_function("()=>((STORY.by[STORY.id]||{}).taken||[]).length>4||STORY.frame", timeout=45000)
                await pg.click(".sy-places button:nth-child(5)")
                await pg.wait_for_timeout(1500)
                await pg.screenshot(path=str(out / f"{n}-place.png"))
            small = await pg.evaluate("()=>[...document.querySelectorAll('.stg button')].filter(b=>b.offsetParent&&(b.offsetHeight<(document.body.classList.contains('phone')?44:32))&&!b.closest('.stg-prog')).map(b=>b.textContent+' '+b.offsetHeight)")
            if small:
                print("  too small:", small)
        print("page errors:", bad or "none")
        await b.close()


def main():
    q = argparse.ArgumentParser()
    q.add_argument("out")
    q.add_argument("--port", type=int, default=8790)
    q.add_argument("--phone", action="store_true")
    q.add_argument("--day", action="store_true")
    q.add_argument("--only", default="")
    q.add_argument("--size", default="1440x900", help="the window, as WIDTHxHEIGHT")
    q.add_argument("--chat", action="store_true", help="with the Stage's chat open beside the picture")
    q.add_argument("--grow", action="store_true", help="ask for the first scene in a narrow window, then make it wide")
    a = q.parse_args()
    out = Path(a.out).resolve()
    home = out / "home"
    shutil.rmtree(home, ignore_errors=True)
    home.mkdir(parents=True)
    os.environ.update(AGENTOS_HOME=str(home), AGENTOS_VAULT_KEYRING="0", AGENTOS_NO_ACCOUNT_STEP="1", AGENTOS_NO_AUTOPICK="1")
    sys.path.insert(0, str(ROOT))
    (home / "config.json").write_text(json.dumps({"port": a.port, "setup_complete": True, "agent_name": "Bento", "engine": "aria", "default_model": "ollama/none", "pricing_skip": ["*"]}))
    from agentos import memory, stage
    st, at = memory.Store(), []
    for n in [x for x in (a.only.split(",") if a.only else SCENES)]:
        say, sc = SCENES[n]
        cid = st.create_conversation(say[:40], origin="user")
        st.add_message(cid, "user", say)
        st.add_message(cid, "assistant", sc["caption"])
        stage.add(st, cid, stage.clean(sc)[0])
        at.append((n, cid, stage.stories(st, cid)[-1]["answer_to"]))
    st.db.close()
    env = {k: v for k, v in os.environ.items() if k != "PYTHONPATH"}
    with open(out / "server.log", "w") as log:
        srv = subprocess.Popen([os.environ.get("BENTO_PYTHON", sys.executable), "-m", "agentos", "serve", "--port", str(a.port), "--no-browser"], cwd=ROOT, env=env, stdout=log, stderr=subprocess.STDOUT)
    try:
        for _ in range(120):
            try:
                urllib.request.urlopen(f"http://127.0.0.1:{a.port}/login", timeout=1)
                break
            except OSError:
                time.sleep(.5)
        asyncio.run(look(a, a.port, at, out))
    finally:
        srv.terminate()
        srv.wait(20)


if __name__ == "__main__":
    main()
