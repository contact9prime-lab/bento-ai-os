"""The narrator, live: nobody at first, the natural voices, hearing one and choosing it, another voice for a line, the person's own
voice into a microphone, one a connected service reads after a yes, and a short film that is read aloud.

    python packaging/dev/reels/narrator.py OUT_DIR [TREE] [--phone]

NATURAL_VOICES is a folder that holds the voices already (lib/ and the model, as components.py leaves them): the run starts without
them and has them arrive, so nothing is downloaded. The microphone is Chromium's own stand-in, playing a real recording."""
import asyncio
import importlib.util
import io
import json
import os
import re
import shutil
import subprocess
import sys
import threading
import time
import wave
from http.server import ThreadingHTTPServer
from pathlib import Path

HERE = Path(__file__).resolve().parent
_spec = importlib.util.spec_from_file_location("reels_studio", HERE / "studio.py")
st = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(st)
OUT, PORT, SIZE, TREE, call, check, found, page, PY = st.OUT, st.PORT, st.SIZE, st.TREE, st.call, st.check, st.found, st.page, st.PY
VOICES = Path(os.environ["NATURAL_VOICES"])


def recording(lines: list[str], to: Path) -> list[float]:
    """The lines read by a real voice with a pause after each, and when each pause began: what a person at a microphone makes."""
    os.environ["AGENTOS_NATURAL_VOICE_DIR"] = str(VOICES)
    sys.path.insert(0, str(TREE))
    from agentos import naturalvoice as nv
    ends, pcm, rate = [], bytearray(), 24000
    pcm += b"\0\0" * int(rate * .6)
    for s in lines:
        with wave.open(io.BytesIO(nv.speak(s, "am_michael"))) as w:
            rate = w.getframerate()
            pcm += w.readframes(w.getnframes())
        ends.append(len(pcm) / 2 / rate)
        pcm += b"\0\0" * int(rate * 1.1)
    nv.stop()
    with wave.open(str(to), "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(rate)
        w.writeframes(bytes(pcm))
    return ends


async def main():
    from playwright.async_api import async_playwright
    home, empty = OUT / "home", OUT / "voices"
    for d in (home, empty):
        shutil.rmtree(d, ignore_errors=True)
    (home / "work").mkdir(parents=True)
    empty.mkdir()
    log, clip, take = OUT / "maker.log", OUT / "clip.mp4", OUT / "take.wav"
    log.write_text("")
    clip.write_bytes(b"")
    lines = ["Your best idea won’t come at your desk.", "It comes when you stop trying.", "So go to bed."]
    ends = recording(lines, take)
    env = {k: v for k, v in os.environ.items() if not k.startswith("AGENTOS_") and "PROXY" not in k.upper()}
    env.update(AGENTOS_HOME=str(home), HOME=str(home), AGENTOS_VAULT_KEYRING="0", AGENTOS_NO_ACCOUNT_STEP="1", PYTHONPATH=str(TREE), NO_PROXY="127.0.0.1,localhost", AGENTOS_NATURAL_VOICE_DIR=str(empty))
    threading.Thread(target=ThreadingHTTPServer(("127.0.0.1", PORT + 1), st.Brain).serve_forever, daemon=True).start()
    (home / "config.json").write_text(json.dumps({
        "port": PORT, "setup_complete": True, "permissions_migrated": True, "agent_name": "Bento", "workspace": str(home / "work"), "profile": "full", "netwatch": {"mode": "off"}, "browser": {"auto": False},
        "selfcheck": {"on": False}, "suggest": {"on": False}, "autonomy": "balanced", "sandbox": {"root": str(home / "work")}, "memory": {"inject_facts": 0, "auto_learn": False}, "default_model": "custom/fake-1",
        "pricing": {"custom/fake-1": {"in": 0, "out": 0}}, "pricing_skip": ["custom/fake-1"], "providers": {"custom": {"enabled": True, "base_url": f"http://127.0.0.1:{PORT + 1}/v1", "api_key": "", "models": ["fake-1"]}},
        "mcp_servers": {"tuneroom": {"transport": "stdio", "command": PY, "args": f"{HERE / 'maker_mcp.py'} {log} {clip} {take}", "enabled": True}}}))
    seed = subprocess.run([PY, "-c", st.SEED, (HERE / "night.json").read_text(encoding="utf-8")], cwd=TREE, env=env, capture_output=True, text=True)
    if seed.returncode:
        raise SystemExit(seed.stderr[-3000:])
    rid = json.loads(seed.stdout.strip().splitlines()[-1])[0]
    srv = subprocess.Popen([PY, "-m", "agentos", "serve", "--port", str(PORT), "--host", "127.0.0.1", "--no-browser"], cwd=TREE, env=env, stdout=(OUT / "server.log").open("w"), stderr=subprocess.STDOUT, start_new_session=True)
    one = lambda: call("GET", f"/api/reels/{rid}")["reel"]             # noqa: E731

    async def quiet(n=60):
        for _ in range(n * 4):
            if not one()["busy"]:
                break
            await asyncio.sleep(.25)
        return one()
    try:
        for _ in range(200):
            try:
                if call("GET", "/api/reels/kit", t=3)["makers"]:
                    break
            except Exception:                                         # noqa: BLE001
                pass
            time.sleep(.25)
        shots = [{"say": s, "key": k, "thing": t} for s, k, t in zip(lines, ("best idea", "stop trying.", "bed."), ("bulb", "clock", "bed"))]
        call("PUT", f"/api/reels/{rid}", {"shots": shots, "openings": []})
        kit = call("GET", "/api/reels/kit")
        check(kit["narrator"] is None and not kit["voices_from"][0]["ok"] and "voice" in kit["makers"][0]["makes"], "nothing here can speak yet, and the service that reads aloud was found by its own tool")
        async with async_playwright() as pw:
            b = await pw.chromium.launch(args=["--use-fake-ui-for-media-stream", "--use-fake-device-for-media-stream", f"--use-file-for-fake-audio-capture={take}%noloop", "--autoplay-policy=no-user-gesture-required"])
            p = await page(b, SIZE)

            async def snap(name, wait=500, top=".rl-nar"):
                await p.evaluate("s=>{const m=document.querySelector('.rl-main'),e=document.querySelector(s);if(m&&e)m.scrollTop+=e.getBoundingClientRect().top-m.getBoundingClientRect().top-14}", top)
                await p.wait_for_timeout(wait)
                await p.screenshot(path=str(OUT / f"narrator-{name}-{SIZE}.png"))
                m = await p.evaluate(st.reels.MEASURE, 43.5 if SIZE == "phone" else 0)
                check(not any(m.values()), f"{SIZE} {name}: fits, nothing on another control, nothing cut { {k: v for k, v in m.items() if v} or ''}")
            await p.evaluate("id=>{localStorage.setItem('reel.sound','1');reelOpen(id);setTimeout(()=>{const w=WM.wins.get('stage');if(innerWidth>800&&w){w.el.style.width='1180px';w.el.style.height='726px';w.el.style.left='130px';w.el.style.top='78px'}},300)}", rid)
            await p.wait_for_selector(".rl-nar", timeout=25000)
            await p.wait_for_function("()=>REELS.wall.length===9&&REELS.wall.every(w=>w.R)", timeout=60000)
            check("No narrator" in await p.locator(".rl-nar").inner_text(), "the card says nobody reads it")
            await p.locator(".rl-nar .rl-sw").click()
            await p.wait_for_selector(".rl-vp .rl-main-b")
            check("38 voices" in await p.locator(".rl-vp").inner_text(), "switching it on offers the voices, and says what they are")
            await snap("offer")
            await p.locator(".rl-vp .rl-main-b").click()
            await p.wait_for_selector(".dlg-scrim", timeout=8000)
            await p.wait_for_timeout(400)
            await p.screenshot(path=str(OUT / f"narrator-ask-{SIZE}.png"))
            said = await p.locator("body").inner_text()
            check("350 MB" in said and "GPL-3.0" in said, "the download is asked with its size and its licences")
            await p.keyboard.press("Escape")
            # the voices arrive
            for x in VOICES.iterdir():
                if x.is_dir():
                    (empty / x.name).symlink_to(x)
            await p.evaluate("async()=>{const k=await apiJSON('/api/reels/kit');Object.assign(REELS,{voices_from:k.voices_from,narrator:k.narrator});reelPaint()}")
            await p.wait_for_selector(".rl-nar")
            await p.wait_for_timeout(1500)
            check("Heart" in await p.locator(".rl-nar").inner_text() and "American woman" in await p.locator(".rl-nar").inner_text(), "with voices here, one reads it without being asked for")
            await p.get_by_role("button", name="Change the voice").click()
            await p.wait_for_selector(".rl-v")
            check(await p.locator(".rl-v").count() == 38, "38 voices to choose from")
            await p.locator(".rl-vp .rl-tr", has_text=re.compile("^Men$")).click()
            await p.select_option(".rl-vp select", "British")
            await p.wait_for_timeout(300)
            check(await p.locator(".rl-v").count() == 4, "British men: four")
            t0 = time.time()
            await p.get_by_role("button", name="Hear George").click()
            await p.wait_for_function("()=>REELS.one&&REELS.one.a.currentTime>.05", timeout=30000)
            check(True, f"George is heard {time.time() - t0:.1f}s after the tap, before he is chosen")
            await p.locator(".rl-v-b", has_text="George").click()
            await p.wait_for_function("()=>(reelCur().reel.voice||{}).voice==='bm_george'", timeout=10000)
            await snap("voices", 700)
            # play it
            t0 = time.time()
            await p.locator(".rl-play").click()
            await p.wait_for_function("()=>REELS.P.src&&REELS.P.voices&&REELS.P.voices.length===3&&REELS.P.voices.every(Boolean)", timeout=60000)
            check(True, f"three lines read and playing {time.time() - t0:.1f}s after Play")
            fit = await p.evaluate("()=>REELS.P.R.shots.map(s=>[s.d,s.talk,s.at[0]])")
            check(all(d > t for d, t, _ in fit), f"each line has the time it takes to say: {[(round(d, 1), round(t, 1)) for d, t, _ in fit]}")
            await p.evaluate("()=>REELS.P.pause()")
            # another voice for one line
            await p.locator(".rl-line").nth(1).hover()
            await p.locator(".rl-line").nth(1).locator(".rl-lv").click()
            await p.wait_for_selector(".rl-drawer .rl-v")
            await p.locator(".rl-drawer .rl-vp .rl-tr", has_text=re.compile("^Women$")).click()
            await p.wait_for_timeout(300)
            await snap("line", 400, ".rl-drawer")
            await p.locator(".rl-drawer .rl-v-b", has_text="Emma").click()
            await p.wait_for_function("()=>((reelCur().reel.shots[1]||{}).voice||{}).voice==='bf_emma'", timeout=10000)
            check(one()["reel"]["voice"]["voice"] == "bm_george" and one()["reel"]["shots"][1]["voice"]["name"] == "Emma", "Emma says the second line, George the others")
            t0 = time.time()
            call("POST", f"/api/reels/{rid}/film", {"looks": ["cutout"]})
            r = await quiet(150)
            check(len(r["films"]) == 1 and not r["films"][0]["old"], f"filmed, read by both, in {time.time() - t0:.0f}s {r.get('said')}")
            f = next(iter((home / "work/stage").glob("*.mp4")), None)
            if f:
                shutil.copy(f, OUT / f"two-voices-{SIZE}.mp4")
            # their own voice
            await p.evaluate("()=>reelPaint()")
            await p.wait_for_selector(".rl-nar")
            await p.wait_for_function("()=>REELS.P&&REELS.P.R", timeout=20000)
            await p.get_by_role("button", name="My own voice").click()
            await p.get_by_role("button", name="Start reading").click()
            await p.wait_for_selector(".rl-rec-l")
            await snap("own", 300, ".rl-nar")
            await p.locator(".rl-rec").get_by_role("button", name="Stop").click()
            await p.get_by_role("button", name="Start reading").click()
            t0 = time.time()
            await p.wait_for_selector(".rl-rec-l")
            for e in ends:
                await asyncio.sleep(max(0, e + .35 - (time.time() - t0)))
                await p.locator(".rl-rec .rl-main-b").click()
            await p.wait_for_function("()=>(reelCur().reel.voice||{}).by==='take'", timeout=30000)
            v = one()["reel"]["voice"]
            check(v["name"] == "Your voice" and len(v["cuts"]) == 2 and re.fullmatch("[0-9a-f]{12}", v["of"]), f"their own voice, cut at the taps: {v['cuts']} (the lines ended at {[round(x, 1) for x in ends]})")
            L = await p.evaluate("async()=>(await reelVoices(reelCur())).map(v=>[v.at,v.end,v.dur])")
            check(len(L) == 3 and all(0.4 < e - a < 5 for a, e, _ in L), f"three lines came out of it: {[[round(x, 2) for x in y] for y in L]}")
            call("PUT", f"/api/reels/{rid}", {"shots": [{**s, "say": s["say"].replace("bed", "sleep")} for s in one()["reel"]["shots"]]})
            check(one()["voice_old"] is True, "a changed line is not spoken with the old words")
            call("POST", f"/api/reels/{rid}/film", {"looks": ["loud"]})
            await quiet(30)
            await p.wait_for_timeout(500)
            check("lines changed" in await p.locator(".rl-mk").inner_text(), "and a film of it says so instead of being made silent")
            # read by a service
            call("PUT", f"/api/reels/{rid}", {"shots": shots})
            await p.evaluate("async()=>{Object.assign(reelCur(),(await apiJSON('/api/reels/'+reelCur().id)).reel);reelPaint()}")
            await p.wait_for_function("()=>REELS.P&&REELS.P.R&&document.querySelector('.rl-nar')", timeout=20000)
            await p.get_by_role("button", name="Have it read").click()
            await p.fill(".rl-nar .rl-make-f input", "A calm British woman")
            await p.locator(".rl-nar").get_by_role("button", name="Ask tuneroom").click()
            await p.locator(".ap-float button:visible", has_text=re.compile("^(Yes|Allow|Do it|Go ahead)")).first.wait_for(timeout=30000)
            check("text_to_speech" not in log.read_text() and "estimate" in log.read_text(), "the price first, and nothing read yet")
            await p.locator(".ap-float button:visible", has_text=re.compile("^(Yes|Allow|Do it|Go ahead)")).first.click()
            r = await quiet()
            check("text_to_speech" in log.read_text() and r["reel"]["voice"]["by"] == "take" and "uneroom" in r["reel"]["voice"]["name"], f"read by the service after the yes: {r['reel']['voice']}")
            await p.wait_for_function("()=>REELS.P&&REELS.P.R&&(reelCur().reel.voice||{}).name!=='Your voice'", timeout=20000)
            L = await p.evaluate("async()=>(await reelVoices(reelCur())).map(v=>[v.at,v.end,v.dur])")
            check(len(L) == 3 and all(0.4 < e - a < 5 for a, e, _ in L), f"and cut into its lines at the silences: {[[round(x, 2) for x in y] for y in L]}")
            await p.wait_for_timeout(800)
            await p.locator(".rl-nar .rl-sw").click()
            await p.wait_for_function("()=>(reelCur().reel.voice||{}).by==='off'", timeout=10000)
            check("No narrator" in await p.locator(".rl-nar").inner_text(), "one tap and nobody reads it")
            check(not p.errs, f"nothing went wrong in the page {p.errs[:3] or ''}")
            await b.close()
        for a, want, f in ((["reel", "voices"], "George (man)", "voices"), (["reel", rid, "--voice", "a british woman"], "Emma reads it aloud", "voice")):
            t = subprocess.run([PY, "-m", "agentos", "stage", *a], cwd=TREE, env=env, capture_output=True, text=True)
            check(want in t.stdout, f"terminal: bento stage {' '.join(a).replace(rid, 'ID')} {'' if want in t.stdout else t.stdout[-300:] + t.stderr[-300:]}")
            (OUT / f"terminal-{f}.txt").write_text(t.stdout + t.stderr)
    finally:
        srv.terminate()
        try:
            srv.wait(20)
        except Exception:                                             # noqa: BLE001
            srv.kill()
    err = re.findall(r"Traceback.*", (OUT / "server.log").read_text())
    check(not err, f"no error in the server's log {err[:1] or ''}")
    print(json.dumps({"findings": found}, ensure_ascii=False))


if __name__ == "__main__":
    asyncio.run(main())
