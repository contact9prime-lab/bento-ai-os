"""Turning the Town, moving over it and walking in it (24tm-townturn.js, 24tn-townwalk.js), in a real browser.

    python packaging/dev/towns/walk.py --out DIR [--town emberwick] [--phone]     (from a frozen copy)

A throwaway home gets the same small company as town-game. Real drags, keys, wheel and touches, each
read back from where the eye is: from above, then on the street, then back where it began. Every state
is a picture. BAD lines are failures. On software drawing a picture takes a second or two, so the
moves are read while nothing is painted and each picture is painted by itself."""
import argparse
import json
import os
import subprocess
import sys
import time
import urllib.request
from pathlib import Path

ap = argparse.ArgumentParser()
ap.add_argument("--out", required=True)
ap.add_argument("--port", type=int, default=8761)
ap.add_argument("--town", default="", help="a ready-made town, or the island")
ap.add_argument("--phone", action="store_true")
ap.add_argument("--quality", default="high")
a = ap.parse_args()
OUT = Path(a.out).resolve()
OUT.mkdir(parents=True, exist_ok=True)
ROOT = Path(__file__).resolve().parents[3]
B, NAME, BAD = f"http://127.0.0.1:{a.port}", ("phone-" if a.phone else "") + (a.town or "island"), []
READY = "()=>window.OF3&&OF3.scene&&ISL.water&&typeof wkOpenTown==='function'"
AT = "()=>({yaw:+(OF3.yaw||0).toFixed(3),tilt:+(OF3.tilt||0).toFixed(3),x:+OF3.view.x.toFixed(2),z:+OF3.view.z.toFixed(2),h:+OF3.view.h.toFixed(2)})"
ME = "()=>({on:WK.on,x:+WK.x.toFixed(2),z:+WK.z.toFixed(2),a:+WK.a.toFixed(2),lift:+WK.lift.toFixed(2),room:WK.room})"


def check(ok, what):
    print(("ok   " if ok else "BAD  ") + what, flush=True)
    if not ok:
        BAD.append(what)


def main():
    from playwright.sync_api import sync_playwright
    for _ in range(90):
        try:
            urllib.request.urlopen(B + "/api/office", timeout=30).read()
            break
        except Exception:
            time.sleep(.5)
    with sync_playwright() as pw:
        b = pw.chromium.launch(executable_path=os.environ.get("BENTO_CHROME") or None, args=[
            "--use-gl=angle", "--use-angle=swiftshader", "--enable-unsafe-swiftshader", "--ignore-gpu-blocklist"])
        c = b.new_context(**(dict(viewport={"width": 390, "height": 844}, device_scale_factor=2, is_mobile=True, has_touch=True) if a.phone
                             else dict(viewport={"width": 1440, "height": 900})))
        keep = {"immersive": "1", "immersive.scene": "island", "immersive.town": "1", "theme.chosen": "1", "town.sound": "0",
                "island.weather": "clear", "world.quality": a.quality, "phone.shell": "0", **({} if a.town else {"island.hour": "10"})}
        c.add_init_script("(()=>{const o=%s;for(const k in o)localStorage.setItem(k,o[k])})()" % json.dumps(keep))
        p = c.new_page()
        p.on("pageerror", lambda e: check(False, f"page error: {e}"))
        p.goto(B + "/", timeout=30000)
        p.wait_for_function(READY, timeout=60000)
        if a.town:
            p.evaluate("t=>fetch('/api/office/towns/'+t+'/open',{method:'POST',headers:{'Content-Type':'application/json'},body:'{}'})", a.town)
            p.reload()
            p.wait_for_function(READY, timeout=60000)
        p.wait_for_timeout(1500)
        # the pace gives a slow card a softer picture, and a new sharpness wipes the canvas: held, since nothing repaints it here
        p.evaluate("()=>{OF3._paint=OF3.r.render.bind(OF3.r);OF3.r.render=()=>{};window.tuPace=()=>{}}")

        def shot(name):
            p.evaluate("()=>document.querySelectorAll('#pops .toast,#toasts .toast,#omnicards>*').forEach(t=>t.remove())")
            p.wait_for_timeout(400)     # the picture is sharp again once it is still
            p.evaluate("()=>{OF3.r.shadowMap.needsUpdate=true;OF3._paint(OF3.scene,OF3.cam);OF3.dirty=false}")
            p.screenshot(path=str(OUT / f"{NAME}-{name}.png"))

        def hold(key, ms):
            p.keyboard.down(key)
            p.wait_for_timeout(ms)
            p.keyboard.up(key)
        far = p.evaluate("()=>OFFICE.L.rooms.length") > 0
        front = p.evaluate(AT)
        check(far and front["yaw"] == 0 and front["tilt"] == 0, f"it opens from the front, as it always did: {front}")
        if a.phone:
            cd = c.new_cdp_session(p)

            def touch(kind, *pts):
                cd.send("Input.dispatchTouchEvent", {"type": kind, "touchPoints": [{"x": x, "y": y, "id": i} for i, (x, y) in enumerate(pts)]})
            touch("touchStart", (120, 640))
            for i in range(1, 14):
                touch("touchMove", (120 + i * 12, 640))
            touch("touchEnd")
            p.wait_for_timeout(600)
            v = p.evaluate(AT)
            check(v["yaw"] > .4, f"one finger turns it: {v}")
            shot("1-turned")
            touch("touchStart", (150, 640), (240, 640))
            for i in range(1, 14):
                touch("touchMove", (150 - i * 6, 640), (240 + i * 6, 640))
            touch("touchEnd")
            p.wait_for_timeout(400)
            w = p.evaluate(AT)
            check(w["h"] < v["h"] * .6, f"two fingers bring it closer: {v['h']} to {w['h']}")
            p.tap(".tq-more")
            p.tap("button:text-is('Walk')")
        else:
            y = 640
            p.mouse.move(500, y)
            p.mouse.down()
            for i in range(1, 21):
                p.mouse.move(500 + i * 15, y)
            p.mouse.up()
            p.wait_for_timeout(900)
            v = p.evaluate(AT)
            check(v["yaw"] > .5, f"a drag turns it: {v}")
            shot("1-turned")
            p.evaluate("()=>[...OF3.ui.querySelectorAll('.of3-zb')].find(b=>b.textContent==='⤢').click()")
            p.wait_for_timeout(1400)
            v = p.evaluate(AT)
            check(abs(v["yaw"]) < .01 and abs(v["h"] - front["h"]) < .2, f"the whole-town button puts it back: {v}")
            check(p.evaluate("()=>tuWhole()"), "and the next drag turns it again")
            p.mouse.move(700, 560)
            for _ in range(8):
                p.mouse.wheel(0, -90)
                p.wait_for_timeout(60)
            p.wait_for_timeout(700)
            v = p.evaluate(AT)
            check(v["h"] < front["h"] * .6, f"the wheel comes closer: {v}")
            p.mouse.down()
            for i in range(1, 16):
                p.mouse.move(700 + i * 12, 560 + i * 4)
            p.mouse.up()
            p.wait_for_timeout(300)
            w = p.evaluate(AT)
            check(abs(w["x"] - v["x"]) + abs(w["z"] - v["z"]) > .5 and w["yaw"] == v["yaw"], f"closer, a drag moves you over it: {w}")
            hold("ArrowUp", 600)
            check(p.evaluate(AT) != w, f"and so do the arrow keys: {p.evaluate(AT)}")
            shot("2-closer")
            p.evaluate("()=>[...OF3.ui.querySelectorAll('.of3-zb')].find(b=>b.textContent==='⤢').click()")
            p.wait_for_timeout(1400)
            p.click("button:text-is('Walk')")
        p.wait_for_timeout(1800)
        me = p.evaluate(ME)
        check(me["on"] and p.evaluate("()=>!!document.querySelector('.twk')"), f"Walk takes you to the street: {me}")
        shot("3-street")
        if a.phone:
            r = p.evaluate("()=>{const r=document.querySelector('.twk-stick').getBoundingClientRect();return [r.x+r.width/2,r.y+r.height/2]}")
            touch("touchStart", tuple(r))
            touch("touchMove", (r[0] + 10, r[1] - 40))
            p.wait_for_timeout(1500)
            touch("touchEnd")
            n = p.evaluate(ME)
            check(abs(n["x"] - me["x"]) + abs(n["z"] - me["z"]) > .5, f"the stick walks: {n}")
            small = p.evaluate("()=>[...document.querySelectorAll('.twk button')].map(e=>{const r=e.getBoundingClientRect();return [r.width,r.height,r.left,r.right,e.textContent]})"
                               ".filter(r=>r[0]<43.5||r[1]<43.5||r[2]<0||r[3]>390.5)")
            check(not small, f"every control is 44px and on the screen: {small[:4]}")
        else:
            hold("w", 4000)
            n = p.evaluate(ME)
            check(abs(n["x"] - me["x"]) + abs(n["z"] - me["z"]) > 2, f"W walks, round the fountain: {n}")
            p.mouse.move(700, 400)
            p.mouse.down()
            for i in range(1, 21):
                p.mouse.move(700 - i * 14, 400)
            p.mouse.up()
            check(abs(p.evaluate(ME)["a"] - n["a"]) > .1, "a drag looks round")
        # to a department's door, then in
        room = p.evaluate("()=>{const r=OFFICE.L.rooms.find(q=>q.kind==='dept'),U=OF3_U,x=(r.x+r.w/2)/U,z=(r.y+r.h/2)/U,q=Math.hypot(x,z),d=q-2.7;"
                          "const o=wkOpen(x/q*d,z/q*d);WK.x=o.x;WK.z=o.z;WK.a=Math.atan2(-x,-z);WK.p=0;officeKick();return r.kind+':'+r.name}")
        p.wait_for_timeout(500)
        if not a.phone:
            hold("w", 1100)
        else:
            touch("touchStart", tuple(r))
            touch("touchMove", (r[0], r[1] - 45))
            p.wait_for_timeout(1100)
            touch("touchEnd")
        p.wait_for_timeout(1600)
        check(p.evaluate(ME)["room"] == room, f"the building you come up to opens: {room}")
        shot("4-inside")
        # nothing you can see is walked through, wherever you start
        worst = p.evaluate("""()=>{const was=[WK.x,WK.z];let bad=0,went=0;for(let k=0;k<40;k++){const a=k*2.399,o=wkOpen(Math.cos(a)*(2+k*.2),Math.sin(a)*(2+k*.2));WK.x=o.x;WK.z=o.z;
            for(let i=0;i<200;i++){const x=WK.x,z=WK.z;if(wkStep(Math.cos(a+k)*.03,Math.sin(a+k)*.03))went++;if(wkShut(WK.x,WK.z))bad++}}WK.x=was[0];WK.z=was[1];return [bad,went]}""")
        check(worst[0] == 0 and worst[1] > 2000, f"walls hold in 40 walks of 200 steps: {worst}")
        if not a.phone:
            hold("r", 1500)
            check(p.evaluate(ME)["lift"] > 2, "R lifts you over the roofs")
            shot("5-over")
            hold("f", 2200)
            p.wait_for_timeout(500)
            check(p.evaluate("()=>!wkShut(WK.x,WK.z)&&WK.lift<.1"), "and F sets you down where there is ground")
            p.keyboard.press("Escape")
        else:
            p.tap(".twk-done")
        p.wait_for_timeout(700)
        v = p.evaluate(AT)
        check(not p.evaluate(ME)["on"] and p.evaluate("()=>!document.querySelector('.twk')&&!WK.sky"), "leaving takes it all away")
        check(a.phone or abs(v["h"] - front["h"]) < .2 and abs(v["yaw"]) < .01, f"and you are back where you looked from: {v}")
        shot("6-back")
        b.close()
    print("FINDINGS", json.dumps(BAD))
    return 1 if BAD else 0


if __name__ == "__main__":
    home = OUT / f"home-{a.port}-{int(time.time())}"
    home.mkdir()
    (home / "config.json").write_text(json.dumps({"agent_name": "Bento", "port": a.port, "setup_complete": True, "default_model": "ollama/x",
                                                  "selfcheck": {"on": False}, "office": {"departments": []}}))
    srv = subprocess.Popen([os.environ.get("BENTO_PY", sys.executable), str(ROOT / "packaging/dev/town-game/run.py"), "--serve", "--out", str(OUT),
                            "--port", str(a.port)], cwd=ROOT, stdout=open(OUT / f"server-{a.port}.log", "w"), stderr=subprocess.STDOUT,
                           env={**os.environ, "AGENTOS_HOME": str(home), "HOME": str(home), "AGENTOS_VAULT_KEYRING": "0", "AGENTOS_NO_ACCOUNT_STEP": "1",
                                "PYTHONPATH": str(ROOT)})
    try:
        raise SystemExit(main())
    finally:
        srv.terminate()
        srv.wait(20)
