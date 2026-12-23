"""How good is what Bento makes? Ordinary requests, real Claude Code, and the files to look at.

    python packaging/dev/outputs/run.py --out DIR [--only NAME,NAME]

Each request is a chat of its own on a throwaway home, several at once. For each it records the
seconds, the tools called, the files made and the reply, and turns every file into pictures
(LibreOffice and pdftoppm for documents, Chromium for pages), so a person can look at them side by
side: DIR/NAME/*.png and DIR/results.json. It judges nothing about the look; it says when there is
no file of the kind that was asked for. Run it from a frozen copy of the tree."""
import asyncio
import json
import os
import pathlib
import re
import shutil
import subprocess
import sys

ROOT = pathlib.Path(os.getcwd())
sys.path[:0] = [str(ROOT / "packaging" / "dev" / "chat-does"), str(ROOT)]
os.environ.setdefault("DOES_PORT", "8720")
import run as does  # noqa: E402

OUT = does.OUT
AT_ONCE = 5
#: name: (what is asked, the kinds of file that would answer it; () is an answer in words)
ASKS = {
    "proposal": ("Write a proposal I can send to a cafe called Marigold for redoing their website: new design, online table "
                 "booking and a menu they can edit. 1,80,000 rupees, six weeks. Make it a Word document.", ("docx",)),
    "deck": ("Make me a PowerPoint deck to pitch my handmade notebook box to a stationery shop owner. The box is 900 rupees a month, "
             "the shop keeps 30 percent. About 7 slides.", ("pptx",)),
    "budget": ("Make an Excel budget for a wedding: 150 guests, 8 lakh rupees in total. I want to change numbers and see what's left.",
               ("xlsx",)),
    "invoice": ("Make an invoice as a PDF. From Paper & Co, Bengaluru. To Marigold Cafe. 20 notebooks at 450 rupees and 5 gift sets at "
                "1200 rupees. 18 percent GST. Due in 15 days.", ("pdf",)),
    "report": ("Compare electric scooters I can buy in India for about 1.2 lakh, for a 30 km daily commute. Write it up as a report I "
               "can share with my family.", ("docx", "pdf", "html", "pptx")),
    "site": ("Build me a one page website for my bakery, Sunrise Bakery in Pune. Sourdough, croissants, open 7 to 7, closed on "
             "Mondays.", ("html",)),
    "flyer": ("Make a flyer for a yard sale at my house this Sunday, 10 to 4. Books, toys, furniture. I want to print it.",
              ("pdf", "docx", "png", "html")),
    "menu": ("Design a one page menu for Sunrise Bakery that I can print and put on the counter. Sourdough 220, croissant 90, cinnamon roll 120, "
             "filter coffee 60, cappuccino 140.", ("pdf",)),
    "email": ("Write an email to my landlord. The kitchen tap has leaked for two weeks and I told them once already.", ()),
    "trip": ("Plan 3 days in Goa for two people in January. We like quiet beaches and food, not parties. 40,000 rupees.", ()),
    "story": ("Show me how India's electric two-wheeler sales grew over the last four years. Use rough numbers you know and say they are rough.", ("pptx",)),
    "app": ("Build me an app to track how much water I drink.", ("app",)),
}

#: a second message in the same chat, for the ones where a change is what people do next
THEN = {"deck": "There are 3 notebooks in the box, A5, on handmade paper from Jaipur. Put that in the deck.",
        "story": "Save that as a PowerPoint I can take to a meeting."}


def office(p: pathlib.Path, to: pathlib.Path) -> int:
    """Every page of a document as a picture."""
    pdf = p
    if p.suffix != ".pdf":
        subprocess.run(["soffice", f"-env:UserInstallation=file://{to}/lo", "--headless", "--convert-to", "pdf", "--outdir", str(to), str(p)],
                       capture_output=True, timeout=120)
        pdf = to / (p.stem + ".pdf")
        shutil.rmtree(to / "lo", ignore_errors=True)
    if pdf.is_file():
        subprocess.run(["pdftoppm", "-r", "70", "-png", str(pdf), str(to / p.stem)], capture_output=True, timeout=120)
    return len(list(to.glob(p.stem + "*.png")))


async def page(pw, url, to, size=(1280, 800), full=True):
    b = await pw.chromium.launch()
    p = await b.new_page(viewport={"width": size[0], "height": size[1]})
    await p.goto(url)
    await p.wait_for_timeout(1500)
    await p.screenshot(path=str(to), full_page=full)
    await b.close()


async def one(name, sem):
    import websockets
    ask, kinds = ASKS[name]
    to = OUT / name
    to.mkdir(parents=True, exist_ok=True)
    async with sem:
        async with websockets.connect(f"ws://127.0.0.1:{does.PORT}/ws", max_size=None) as ws:
            cid = does.api("/api/conversations", {"title": name})["id"]
            r = await does.turn(ws, cid, ask, limit=420)
            if name in THEN:
                (to / "first.md").write_text(r["said"])
                was, r = r, await does.turn(ws, cid, THEN[name], limit=240)
                r.update(first_seconds=was["seconds"], first_tools=was["tools"])
    (to / "reply.md").write_text(r["said"])
    r.update(name=name, cid=cid, kinds=kinds)
    return r


async def main():
    from playwright.async_api import async_playwright
    srv = does.up()
    names = [n for n in ASKS if not does.ONLY or n in does.ONLY]
    try:
        sem = asyncio.Semaphore(AT_ONCE)
        rows = await asyncio.gather(*(one(n, sem) for n in names))
        async with async_playwright() as pw:
            for r in rows:
                to = OUT / r["name"]
                conv = does.api(f"/api/conversations/{r['cid']}")
                msgs = conv if isinstance(conv, list) else conv.get("messages") or []
                made = ((msgs[-1].get("meta") or {}) if msgs else {}).get("made") or []
                files = [pathlib.Path(f["path"]) for f in made if f.get("path")]
                apps = [a for a in made if a.get("kind") == "app"]
                for m in re.findall(r"[\w./ -]*/[\w./ -]+\.(?:docx|pptx|xlsx|pdf|html|md|png)", r["said"]):
                    p = pathlib.Path(m.strip())
                    p = p if p.is_absolute() else does.WORK / p
                    if p.is_file() and p not in files:
                        files.append(p)
                for p in files:
                    if p.is_file():
                        shutil.copy(p, to / p.name)
                        if p.suffix in (".docx", ".pptx", ".xlsx", ".pdf"):
                            office(to / p.name, to)
                        elif p.suffix == ".html":
                            await page(pw, (to / p.name).as_uri(), to / (p.stem + "-page.png"))
                            await page(pw, (to / p.name).as_uri(), to / (p.stem + "-phone.png"), (390, 844))
                for a in apps:
                    await page(pw, f"{does.BASE}/api/apps/{a['id']}/page", to / "app.png", (900, 700), False)
                got = {p.suffix[1:] for p in files} | ({"app"} if apps else set())
                r["files"] = [p.name for p in files]
                r["ok"] = not r["kinds"] or bool(got & set(r["kinds"]))
                print(f"  {'ok  ' if r['ok'] else 'FAIL'} {r['name']:<9} {r['seconds']:>6.1f}s  {', '.join(r['files']) or '-'}  "
                      f"| {' '.join(t.replace('mcp__bento__', '') for t in r['tools'])[:170]} | cards {len(r['cards'])} {r['errors'][:1]}", flush=True)
    finally:
        srv.terminate()
        try:
            srv.wait(15)
        except Exception:                                             # noqa: BLE001
            srv.kill()
    (OUT / "results.json").write_text(json.dumps(rows, indent=1, default=str))


asyncio.run(main())
