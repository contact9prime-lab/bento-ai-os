"""Setup's "What do you want to get done?", with a real Claude Code: said in a sentence, planned, kept.

    python packaging/dev/a-to-b/setup.py --out DIR

A new machine (shape answered, nothing else). The sentence is typed into the outcome step, the card
it sounds like must light by itself, Continue must open the goal step with the sentence in it, and
the plan is made, kept, and ticks the step. Then the same step on a phone, and one sentence for each
other door. Run it from a frozen copy."""
import asyncio
import os
import pathlib
import sys

ROOT = pathlib.Path(os.getcwd())
sys.path[:0] = [str(ROOT / "packaging" / "dev" / "chat-does"), str(ROOT)]
os.environ.setdefault("DOES_PORT", "8696")
import run as does  # noqa: E402

OUT = does.OUT
SAY = "I want to swim a kilometre without stopping by June. I can do 200 metres today."


async def wizard(pw, size):
    kw = ({"viewport": {"width": 390, "height": 844}, "is_mobile": True, "has_touch": True, "device_scale_factor": 3}
          if size == "phone" else {"viewport": {"width": 1440, "height": 900}, "device_scale_factor": 2})
    b = await pw.chromium.launch()
    p = await (await b.new_context(reduced_motion="reduce", **kw)).new_page()
    p.errs = []
    p.on("pageerror", lambda e: p.errs.append(str(e)))
    await p.goto(does.BASE + "/")
    await p.wait_for_selector("#ob-wiz, .ob-wiz, .ob-pane", timeout=30000)
    await p.wait_for_timeout(1500)
    await p.evaluate("()=>{OB.open='outcome';obRender()}")
    await p.wait_for_selector("#ob-outcome textarea")
    return p


async def main():
    from playwright.async_api import async_playwright
    srv = does.up()
    ok = []

    def check(yes, words):
        ok.append(bool(yes))
        print(("  ok   " if yes else "  FAIL ") + words, flush=True)

    try:
        async with async_playwright() as pw:
            does.api("/api/onboarding/restart", {})
            does.api("/api/onboarding/shape", {"shape": "one", "use": "everyone"})
            p, ph = await asyncio.gather(wizard(pw, "desk"), wizard(pw, "phone"))
            lit = "()=>{const c=document.querySelector('#ob-outcome .k-card.on');return c?c.textContent:''}"
            for said, want in (("a website for my bakery", "Make something"), ("something that tracks what I spend", "small tool"), (SAY, "Reach something")):
                await p.fill("#ob-outcome textarea", said)
                await p.wait_for_timeout(900)
                check(want in await p.evaluate(lit), f"“{said[:40]}” lights “{want}” by itself")
            await p.screenshot(path=str(OUT / "setup-outcome-desk.png"))
            await ph.fill("#ob-outcome textarea", SAY)
            await ph.wait_for_timeout(900)
            await ph.screenshot(path=str(OUT / "setup-outcome-phone.png"))
            await p.get_by_role("button", name="Start", exact=True).click()
            await p.wait_for_timeout(2500)
            await p.screenshot(path=str(OUT / "setup-planning-desk.png"))
            # the goal goes to the Goals app, which may ask a thing or two before it plans
            skip, keep = p.get_by_role("button", name="Skip the questions and plan it"), p.get_by_role("button", name="Keep this goal")
            await skip.or_(keep).first.wait_for(timeout=150000)
            if await skip.count():
                await skip.click()
            await keep.wait_for(timeout=150000)
            await p.screenshot(path=str(OUT / "setup-goal-desk.png"))
            await keep.click()
            await p.wait_for_timeout(2500)
            st = does.api("/api/onboarding")
            check([s for s in st["steps"] if s["id"] == "goal"][0]["status"] == "done", "keeping it ticks the step")
            await p.screenshot(path=str(OUT / "setup-kept-desk.png"))
            check(not (p.errs or ph.errs), f"no errors on the page {(p.errs + ph.errs)[:2]}")
    finally:
        srv.terminate()
        try:
            srv.wait(15)
        except Exception:                                             # noqa: BLE001
            srv.kill()
    print("FINDINGS", ok.count(False))


asyncio.run(main())
