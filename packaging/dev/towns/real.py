"""The hill town drawn like a photograph (24to-townreal.js) and what departments bring (24tp-towngrow.js), as pictures.

    python packaging/dev/towns/real.py --out DIR [--depts 4] [--hours 17.62,10,22] [--views "x,z,h;…"] [--town highstair] [--phone] [--bare]

A throwaway home gets a company with that many departments; the town is opened on a real server and each picture is drawn once,
by hand, because a machine with no graphics card takes seconds for one. `s*.png` is the screen, `c*.png` the picture alone.
BAD lines are failures. With --phone use --quality low: that is what a phone draws. Needs BENTO_PY (the Python Bento runs on) and Playwright on PYTHONPATH."""
import argparse
import base64
import json
import os
import subprocess
import sys
import time
import urllib.request
from pathlib import Path

DEPTS = [("Design", "violet", ["iris", "otto"]), ("Sales", "amber", ["bo", "nora"]), ("Research", "sky", ["dana", "finn"]), ("Support", "rose", ["mila"]),
         ("Engineering", "teal", ["sam", "ivy", "ben"]), ("Marketing", "pink", ["omar", "maya"]), ("Finance", "lime", ["asha"]), ("Operations", "orange", ["ada", "lena"]),
         ("People", "blue", ["tom"]), ("Legal", "slate", ["wren"])]
ap = argparse.ArgumentParser()
ap.add_argument("--out", required=True)
ap.add_argument("--port", type=int, default=8781)
ap.add_argument("--depts", type=int, default=4)
ap.add_argument("--town", default="highstair", help="a ready-made town, or 'island' for the plain one")
ap.add_argument("--hours", default="")
ap.add_argument("--views", default="")
ap.add_argument("--js", default="")
ap.add_argument("--phone", action="store_true")
ap.add_argument("--bare", action="store_true")
ap.add_argument("--quality", default="high")
ap.add_argument("--serve", action="store_true", help=argparse.SUPPRESS)
a = ap.parse_args()
OUT, ROOT = Path(a.out).resolve(), Path(__file__).resolve().parents[3]
B, HOME = f"http://127.0.0.1:{a.port}", OUT / "home"

if a.serve:
    from agentos import company, config, fabric
    from agentos.memory import Store
    cfg, st = config.load_config(), Store(config.DB_PATH)
    fabric.seed_builtins(cfg, st)
    plan = company.normalize({"name": "Harbour Studio", "about": "A small studio", "departments": [
        {"name": n, "color": c, "people": [{"name": p, "title": n, "soul": "Works in " + n, "tools": []} for p in who]} for n, c, who in DEPTS[:a.depts]]})[0]
    company.apply(cfg, st, plan)
    config.save_config(cfg)
    sys.argv = ["bento", "serve", "--port", str(a.port), "--no-browser", "--if-running", "fail"]
    from agentos.__main__ import main as serve
    serve()
    sys.exit()

DRAW = """([h,js,bare])=>{if(h){localStorage.setItem('island.hour',h);islLight()}of3Fit();if(js)(0,eval)(js);OF3.r.shadowMap.needsUpdate=true;OF3._draw();const g=OF3.r.getContext();g.finish();
  if(bare)document.querySelectorAll('.of3-ui,#dock,#omnibar,#menubar,#home,#pops').forEach(x=>x.style.visibility='hidden');document.querySelectorAll('#pops .toast,#toasts .toast').forEach(x=>x.remove());
  return {gl:g.getError(),real:trOn(),why:OF3.why||'',grown:ISL.grown,png:OF3.cv.toDataURL('image/png')}}"""
HOLD = """()=>{const q=setInterval(()=>{if(typeof OF3==='object'&&OF3.r&&!OF3._held){OF3._held=1;OF3._draw=of3DrawNow;of3DrawNow=()=>{OF3.at=performance.now();OF3.dirty=false};window.tuPace=()=>{}}},5)}"""
SHOW = """u=>{const i=new Image();i.src=u;i.id='still';i.style.cssText='position:absolute;left:0;top:0;width:'+OF3.cv.clientWidth+'px;height:'+OF3.cv.clientHeight+'px';const o=document.getElementById('still');if(o)o.remove();OF3.cv.after(i);return i.decode()}"""


def main():
    from playwright.sync_api import sync_playwright
    HOME.mkdir(parents=True, exist_ok=True)
    if not (HOME / "config.json").exists():
        (HOME / "config.json").write_text(json.dumps({"agent_name": "Bento", "setup_complete": True, "permissions_migrated": True, "browser": {"auto": False}, "port": a.port}))
    env = {**os.environ, "AGENTOS_HOME": str(HOME), "HOME": str(HOME), "AGENTOS_VAULT_KEYRING": "0", "AGENTOS_NO_ACCOUNT_STEP": "1", "PYTHONPATH": str(ROOT)}
    srv = subprocess.Popen([os.environ.get("BENTO_PY", sys.executable), __file__, "--serve", "--out", str(OUT), "--port", str(a.port), "--depts", str(a.depts)],
                           env=env, cwd=ROOT, stdout=open(OUT / "server.log", "w"), stderr=subprocess.STDOUT)
    bad = []
    try:
        for _ in range(100):
            try:
                urllib.request.urlopen(B + "/api/office", timeout=5).read()
                break
            except Exception:                                         # noqa: BLE001
                time.sleep(.4)
        if a.town != "island":
            urllib.request.urlopen(urllib.request.Request(B + f"/api/office/towns/{a.town}/open", data=b"{}", headers={"Content-Type": "application/json"}), timeout=30).read()
        with sync_playwright() as pw:
            b = pw.chromium.launch(args=["--use-gl=angle", "--use-angle=swiftshader", "--enable-unsafe-swiftshader", "--ignore-gpu-blocklist"])
            c = b.new_context(**(dict(viewport={"width": 390, "height": 844}, device_scale_factor=2, is_mobile=True, has_touch=True) if a.phone else dict(viewport={"width": 1440, "height": 900})))
            keep = {"immersive": "1", "immersive.scene": "island", "immersive.town": "1", "theme.chosen": "1", "town.sound": "0", "world.quality": a.quality, "phone.shell": "0"}
            c.add_init_script("(()=>{const o=%s;for(const k in o)localStorage.setItem(k,o[k])})()" % json.dumps(keep))
            p = c.new_page()
            p.on("pageerror", lambda e: bad.append("page error: " + str(e)[:300]))
            p.on("console", lambda m: bad.append(m.text[:600]) if m.type == "error" and "404" not in m.text else None)
            p.goto(B + "/", timeout=30000)
            p.evaluate(HOLD)
            p.wait_for_function("()=>window.OF3&&(OF3.failed||OF3.scene&&OF3._held&&ISL.water&&OFFICE.L)", timeout=60000)
            p.wait_for_timeout(1500)
            views = ["of3Frame({x:%s,z:%s,h:%s})" % tuple(v.split(",")) for v in a.views.split(";") if v]
            runs = [(h, a.js) for h in (a.hours.split(",") if a.hours else [""])] + [("", v) for v in views]
            for k, (h, js) in enumerate(runs):
                t = time.time()
                r = p.evaluate(DRAW, [h, js, a.bare])
                png = r.pop("png")
                (OUT / f"c{k}.png").write_bytes(base64.b64decode(png.split(",")[1]))
                p.evaluate(SHOW, png)
                p.screenshot(path=str(OUT / f"s{k}.png"))
                if r["gl"] or r["why"]:
                    bad.append(json.dumps(r))
                print("ok   drawn in", round(time.time() - t, 1), "s", json.dumps(r["grown"]) if not k else "", flush=True)
            b.close()
    finally:
        srv.terminate()
    for x in bad:
        print("BAD ", x)
    print("FINDINGS", len(bad))


if __name__ == "__main__":
    main()
