"""Screenshots of a whole company in the Registry: publishing one with a licence for each person,
and getting one, with the office it comes with. 1440x900 and a 390px phone.

    .venv/bin/python packaging/dev/registry-reel/company_shots.py OUT_DIR

The same world as film.py (a throwaway home, the stand-in registry and brain, a real `bento serve`),
whose registry lists Sunrise Bakery (hub.py). Maya's own company is made over HTTP first, through
the Company panel's own route, so there is one to publish.
"""
import asyncio
import json
import sys
import urllib.request
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parents[3]))
import film
from playwright.async_api import async_playwright

from agentos import company, tools

SIZES = (("desk", dict(viewport={"width": 1440, "height": 900}, device_scale_factor=2)),
         ("phone", dict(viewport={"width": 390, "height": 844}, device_scale_factor=2, is_mobile=True,
                        has_touch=True)))


def post(base, path, body):
    req = urllib.request.Request(base + path, data=json.dumps(body).encode(), method="POST",
                                 headers={"Content-Type": "application/json", "Origin": base})
    return json.loads(urllib.request.urlopen(req, timeout=60).read())


def mayas_company(base):
    plan = company.template_plan(["sales", "tech"], "Northwind Labs", "We make weather sensors for farms")
    plan, _ = company.normalize(plan, [t["name"] for t in tools.TOOL_SCHEMAS])
    out = post(base, "/api/company/apply", {"plan": plan, "talk": False})
    assert out.get("ok"), out
    req = urllib.request.Request(base + "/api/office", data=json.dumps({"style": "space", "pet": "robot"}).encode(),
                                 method="PUT", headers={"Content-Type": "application/json", "Origin": base})
    urllib.request.urlopen(req, timeout=30).read()


async def store(p, base):
    await p.goto(base + "/")
    await p.wait_for_function("typeof openApp === 'function'", timeout=30000)
    await p.wait_for_timeout(2500)
    await p.evaluate("()=>{STORE_TAB='registry';openApp('store')}")
    await p.wait_for_selector(".reg-card", timeout=20000)
    await p.wait_for_timeout(800)


async def main(out: Path):
    out.mkdir(parents=True, exist_ok=True)
    procs, base = film.up()
    try:
        mayas_company(base)
        async with async_playwright() as pw:
            b = await pw.chromium.launch()
            for name, kw in SIZES:
                c = await b.new_context(**kw)
                p = await c.new_page()
                await store(p, base)
                # the catalogue, Companies
                await p.locator('.reg-kinds button[data-k="company"]').click()
                await p.locator(".reg-card", has_text="Sunrise Bakery").wait_for(timeout=15000)
                await p.wait_for_timeout(600)
                await p.locator(".reg-card").first.evaluate("e=>e.scrollIntoView({block:'center'})")
                await p.screenshot(path=str(out / f"registry-company-card-{name}.png"))
                # get it: the look, the departments, every person's licence
                await p.locator(".reg-card", has_text="Sunrise Bakery").locator("[data-get]").click()
                await p.locator(".reg-co").wait_for(timeout=20000)
                await p.wait_for_timeout(1200)
                await p.locator(".reg-co").evaluate("e=>e.scrollIntoView({block:'start'})")
                await p.wait_for_timeout(400)
                await p.screenshot(path=str(out / f"registry-company-get-{name}.png"))
                await p.locator(".reg-co-deps").evaluate("e=>e.scrollIntoView({block:'start'})")
                await p.wait_for_timeout(300)
                await p.screenshot(path=str(out / f"registry-company-people-{name}.png"))
                if name == "desk":
                    await p.locator("#reg-acc").check()
                    await p.locator("#reg-inst").click()
                    await p.locator(".reg-done").wait_for(timeout=30000)
                    await p.wait_for_timeout(600)
                    await p.locator(".reg-done").evaluate("e=>e.scrollIntoView({block:'center'})")
                    await p.screenshot(path=str(out / f"registry-company-added-{name}.png"))
                    # back to Maya's own company, so the publish card has it open
                    await p.evaluate("""async()=>{const r=await (await fetch('/api/companies')).json();
                      const n=(r.companies||[]).find(c=>c.name==='Northwind Labs');
                      await fetch('/api/companies/active',{method:'PUT',headers:{'Content-Type':'application/json'},
                        body:JSON.stringify({id:n.id})}); REG.coDone=null; REG.pub=null}""")
                # publish: the company's licence and each person's
                await p.evaluate("()=>{REG.open=true; REG.want=null; refreshApp('store')}")
                await p.wait_for_selector("#rp-kind", state="attached", timeout=20000)
                await p.locator("#reg-pub").evaluate("e=>{e.open=true; e.scrollIntoView({block:'start'})}")
                await p.wait_for_timeout(500)
                await p.select_option("#rp-kind", "company")
                await p.wait_for_selector("#rp-people .reg-people", timeout=10000)
                await p.select_option("#rp-lic", "Apache-2.0")
                await p.locator("#rp-people details").evaluate("e=>{e.open=true}")
                sel = p.locator("#rp-people select[data-person]")
                await sel.nth(0).select_option("Proprietary")
                await p.locator("#rp-people").evaluate("e=>e.scrollIntoView({block:'start'})")
                await p.wait_for_timeout(400)
                await p.screenshot(path=str(out / f"registry-company-publish-{name}.png"))
                await p.locator("#rp-check2").click()
                await p.locator("#rp-go").wait_for(timeout=30000)
                await p.wait_for_timeout(600)
                await p.locator("#rp-rep .reg-needs").first.evaluate("e=>e.scrollIntoView({block:'start'})")
                await p.screenshot(path=str(out / f"registry-company-report-{name}.png"))
                await c.close()
            await b.close()
    finally:
        film.down(procs)


if __name__ == "__main__":
    asyncio.run(main(Path(sys.argv[1])))
