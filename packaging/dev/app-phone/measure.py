"""How real apps fit a phone and a desktop window.

    python packaging/dev/app-phone/measure.py OUT_DIR APP.html [APP.html ...]      (seconds for ten apps)

Each app is drawn as the server draws it (its kit and its runtime) with an empty store behind it, at 390 px and at 1180 px, as it opens
and with its own example in it, measured by agentos/appfit.py's FIT_JS and photographed. TREE is the code this file sits in."""
import asyncio
import json
import os
import pathlib
import re
import sys
import tempfile

TREE = pathlib.Path(__file__).resolve().parents[3]
os.environ.update(AGENTOS_HOME=tempfile.mkdtemp(prefix="appfit-"), AGENTOS_VAULT_KEYRING="0", AGENTOS_NO_ACCOUNT_STEP="1")
sys.path.insert(0, str(TREE))
from agentos import appfit, server                                    # noqa: E402

OUT = pathlib.Path(sys.argv[1]).resolve()
OUT.mkdir(parents=True, exist_ok=True)
EXAMPLE = "()=>{const b=[...document.querySelectorAll('button,a')].find(e=>/example|sample|demo/i.test(e.innerText)&&e.offsetParent);if(b)b.click();return !!b}"


async def main():
    from playwright.async_api import async_playwright
    async with async_playwright() as pw:
        b = await pw.chromium.launch()
        tot = {"over": 0, "small": 0, "zoom": 0}
        for n, f in enumerate(sys.argv[2:]):
            html = pathlib.Path(f).read_text(errors="replace")
            name = re.sub(r"\W+", "-", (re.search(r"<title>(.*?)</title>", html, re.S | re.I) or [0, f"app-{n}"])[1].strip())[:30]
            row = {}
            for tag, (w, h) in (("phone", appfit.PHONE), ("desk", appfit.DESK)):
                c = await b.new_context(viewport={"width": w, "height": h}, device_scale_factor=2 if tag == "phone" else 1, has_touch=tag == "phone", reduced_motion="reduce")
                p = await c.new_page()
                page = server._compose_app_page(html, server.APP_RUNTIME % ("a" * 12, "t", "desktop", "m"))
                page = page if "viewport" in page else re.sub(r"(<head[^>]*>)", r'\1<meta name="viewport" content="width=device-width,initial-scale=1">', page, count=1)

                async def go(r, *_, body=page):
                    if r.request.url == "http://app.test/":
                        return await r.fulfill(status=200, content_type="text/html", body=body)
                    await r.fulfill(status=200, content_type="application/json", body="{}")
                await p.route("**/*", go)
                await p.goto("http://app.test/", wait_until="commit", timeout=8000)
                await p.wait_for_timeout(500)
                a = json.loads(await p.evaluate(appfit.FIT_JS))
                ex = await p.evaluate(EXAMPLE)
                await p.wait_for_timeout(500)
                m = json.loads(await p.evaluate(appfit.FIT_JS)) if ex else a
                await p.screenshot(path=str(OUT / f"{n:02d}-{name}-{tag}.png"))
                row[tag] = m if m["over"] >= a["over"] else a
                await c.close()
            m = row["phone"]
            tot["over"] += m["over"] > 2
            tot["small"] += m["nsmall"] > 0
            tot["zoom"] += m["zoom"] > 0
            print(f"{name:32} phone: {m['over']:>4} px over  {m['nsmall']:>3} small  {m['zoom']:>3} zoom | desk {row['desk']['over']} px over   {m['wide'][:1]} {m['small'][:3]}"[:260])
        print("apps", len(sys.argv) - 2, "over the edge", tot["over"], "with small controls", tot["small"], "that zoom", tot["zoom"])
        await b.close()

asyncio.run(main())
