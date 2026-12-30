"""Does an app fit the screens it is used on: a phone and a desktop window. Measured in a browser, never read off the code.

Asked for as "the app that is being built has to be built for phone as well as desktop". An app is one HTML file shown in a
window on a desktop and full screen on a phone, and nothing ever looked at it on the second one. A person pinches, scrolls
sideways and misses buttons there, and none of that is visible in the source.

`FIT_JS` is the one measurement: what sticks out past the edge, which controls are too small for a fingertip, and which fields
are so small that a phone zooms the whole page when they are tapped. `look` opens the app as its frame does, in a throwaway
browser, at both sizes, first as it opens and again with its own example in it, because an empty app always fits.
`problems` turns that into the same Issue the static check uses (appcheck.py), so App Studio and a chat repair it through the
door they already have. No browser here means nothing is said: a guess would be worse.

It only looks. The page is opened read only (GET): an app's own example is pressed on a page that can save nothing."""
from __future__ import annotations

import asyncio
import contextlib
import json
import shutil
import tempfile
from pathlib import Path

PHONE, DESK = (390, 780), (1180, 760)
TAP = 40                       # px: under this a fingertip misses. The kit gives 44, so an app keeps clear of it by using the kit
LOOK_S = 45.0

FIT_JS = r"""(()=>{
 const W=document.documentElement.clientWidth,see=e=>{const r=e.getBoundingClientRect(),s=getComputedStyle(e);return r.width>0&&r.height>0&&s.visibility!=='hidden'&&s.display!=='none'&&+s.opacity>.02};
 const name=e=>{const t=(e.getAttribute('aria-label')||e.innerText||e.placeholder||e.value||'').trim().replace(/\s+/g,' ').slice(0,40);
   return e.tagName.toLowerCase()+(e.id?'#'+e.id:e.classList.length?'.'+[...e.classList].slice(0,2).join('.'):'')+(t?' "'+t+'"':'')};
 const scrolls=e=>{for(let p=e.parentElement;p&&p!==document.body;p=p.parentElement){const o=getComputedStyle(p).overflowX;if(o!=='visible')return true}return false};
 const over=Math.max(document.documentElement.scrollWidth,document.body.scrollWidth)-W,wide=[],small=[],zoom=[],seen=new Set();
 for(const e of document.body.querySelectorAll('*')){if(!see(e)||e.closest('svg')&&e.tagName!=='svg')continue;const r=e.getBoundingClientRect();
   if(r.right>W+2&&!scrolls(e)&&![...e.children].some(c=>c.getBoundingClientRect().right>W+2))wide.push([Math.round(r.right-W),name(e)])}
 for(const e of document.body.querySelectorAll('button,a[href],input:not([type=hidden]),select,textarea,[role=button],[role=tab],[onclick]')){
   if(!see(e)||e.closest('[id^=agentos-],[class^=acp-],[class^=ao-]'))continue;
   const box=/^(checkbox|radio)$/.test(e.type||'')?(e.closest('label')||e):e,r=box.getBoundingClientRect(),h=Math.round(r.height),w=Math.round(r.width);
   if(e.tagName==='A'&&getComputedStyle(e).display==='inline')continue;
   if((h<TAP||w<28)&&e.type!=='range'){const n=name(e);if(!seen.has(n)){seen.add(n);small.push([Math.min(h,w<28?w:h),n])}}
   if(/^(INPUT|SELECT|TEXTAREA)$/.test(e.tagName)&&!/^(checkbox|radio|range|color|file|button|submit)$/.test(e.type||'')&&parseFloat(getComputedStyle(e).fontSize)<16)zoom.push(name(e))}
 return JSON.stringify({w:W,over:Math.max(0,over),wide:wide.sort((a,b)=>b[0]-a[0]).slice(0,6),small:small.slice(0,12),nsmall:small.length,zoom:zoom.length,words:document.body.innerText.trim().split(/\s+/).length})
})()""".replace("TAP", str(TAP))

#: where the page stands: an address nothing answers. Every request it makes is met here, so an app being
#: looked at reaches nothing: no tool, no AI, no saved data, no web page
HOME = "https://app-fit.bento.invalid/"
SKIP_ENV = "AGENTOS_NO_APPFIT"


async def _open(cdp, page: str, size: tuple[int, int]):
    import base64
    tgt = (await cdp.send("Target.createTarget", {"url": "about:blank"}))["targetId"]
    s = (await cdp.send("Target.attachToTarget", {"targetId": tgt, "flatten": True}))["sessionId"]
    b64 = lambda t: base64.b64encode(t.encode("utf-8")).decode()                              # noqa: E731

    async def paused(params, sid):
        if sid != s:
            return
        url = str((params.get("request") or {}).get("url") or "").split("#", 1)[0]
        with contextlib.suppress(Exception):
            await cdp.send("Fetch.fulfillRequest", {
                "requestId": params["requestId"], "responseCode": 200, "body": b64(page if url == HOME else "{}"),
                "responseHeaders": [{"name": "Content-Type", "value": "text/html; charset=utf-8" if url == HOME else "application/json"},
                                    {"name": "Access-Control-Allow-Origin", "value": "*"}, {"name": "Access-Control-Allow-Headers", "value": "*"},
                                    *([{"name": "Content-Security-Policy", "value": "sandbox allow-scripts allow-forms"}] if url == HOME else [])]}, session=s)
    cdp.on("Fetch.requestPaused", paused)
    await cdp.send("Page.enable", session=s)
    await cdp.send("Fetch.enable", {"patterns": [{"urlPattern": "*"}]}, session=s)
    await cdp.send("Emulation.setDeviceMetricsOverride", {"width": size[0], "height": size[1], "deviceScaleFactor": 1, "mobile": False}, session=s)     # its frame never shrinks to fit, as a phone's own page would
    await cdp.send("Emulation.setEmulatedMedia", {"features": [{"name": "prefers-reduced-motion", "value": "reduce"}]}, session=s)
    await cdp.send("Page.navigate", {"url": HOME}, session=s)
    await asyncio.sleep(1.0)
    return tgt, s


async def _walk(cdp, page: str, size: tuple[int, int]) -> dict:
    """One size: as it opens, with its example in it, and on up to three of its own tabs. The worst of what was seen."""
    from . import apppublish as ap
    tgt, s = await _open(cdp, page, size)
    worst: dict = {}

    async def measure():
        m = json.loads(await ap._eval(cdp, s, FIT_JS) or "{}")
        if not m:
            return
        if not worst:
            worst.update(m, small=list(m["small"]))
            return
        if m["over"] > worst["over"]:
            worst.update(over=m["over"], wide=m["wide"])
        had = {n for _h, n in worst["small"]}
        worst["small"] += [x for x in m["small"] if x[1] not in had]
        worst["zoom"], worst["words"] = max(worst["zoom"], m["zoom"]), max(worst["words"], m["words"])
    try:
        await measure()
        plan = ap.tour_plan(json.loads(await ap._eval(cdp, s, ap._CANDIDATES_JS) or "[]"), most=3)
        for i in [x for x in [plan["example"]] if x is not None] + [v[0] for v in plan["views"]]:
            await ap._eval(cdp, s, f"(()=>{{const e=document.querySelector('[data-bento-shot=\"{int(i)}\"]');if(e)e.click()}})()")
            await asyncio.sleep(0.6)
            await measure()
    finally:
        with contextlib.suppress(Exception):
            await cdp.send("Target.closeTarget", {"targetId": tgt})
    return worst


def ready(binary: str = "") -> str:
    """The browser it can look with, or '' (none here, a small machine, or switched off)."""
    import os
    if os.environ.get(SKIP_ENV):
        return ""
    from . import cdpbrowser
    return binary or cdpbrowser.binary(None) or ""


async def look(page: str, binary: str = "") -> dict:
    """{'phone': …, 'desk': …} for the app as the server composes it, or {} when nothing here can look."""
    from . import apppublish, cdpbrowser
    binary = ready(binary)
    if not binary or not (page or "").strip():
        return {}
    tmp, proc = Path(tempfile.mkdtemp(prefix="bento-appfit-")), None

    async def go():
        nonlocal proc
        proc = await asyncio.create_subprocess_exec(
            "sh", "-c", 'exec "$0" "$@" 3<&0 4>&1 0</dev/null 1>/dev/null', *apppublish.browser_args(binary, tmp / "p"),
            stdin=asyncio.subprocess.PIPE, stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.DEVNULL,
            limit=64 * 1024 * 1024, env=cdpbrowser.throwaway_env())
        cdp = cdpbrowser.CDP(proc)
        await cdpbrowser.started(cdp)
        phone, desk = await asyncio.gather(_walk(cdp, page, PHONE), _walk(cdp, page, DESK))
        return {"phone": phone, "desk": desk} if phone and desk else {}
    try:
        return await asyncio.wait_for(go(), LOOK_S)
    except Exception:                                             # noqa: BLE001
        return {}
    finally:
        if proc is not None and proc.returncode is None:
            with contextlib.suppress(Exception):
                proc.kill()
                await proc.wait()
        shutil.rmtree(tmp, ignore_errors=True)


def problems(seen: dict) -> list:
    """What was seen, as the static check's own findings. Wider than the screen is broken: half of it can't be reached."""
    from .appcheck import BROKEN, CONTRACT, Issue
    out, p, d = [], (seen or {}).get("phone") or {}, (seen or {}).get("desk") or {}
    who = lambda m: "; ".join(f"{n} by {px} px" for px, n in (m.get("wide") or [])[:3])      # noqa: E731
    if p.get("over", 0) > 2:
        out.append(Issue(BROKEN, "phone-too-wide", f"on a phone ({PHONE[0]} px wide) the app is {p['over']} px too wide, so part of it is off the screen"
                         + (f": {who(p)}" if who(p) else ""),
                         "no fixed widths; let rows wrap (.row, .cols), give text min-width:0, and put a wide table or chart in a box with overflow-x:auto"))
    if d.get("over", 0) > 2:
        out.append(Issue(BROKEN, "window-too-wide", f"in a {DESK[0]} px desktop window the app is {d['over']} px too wide" + (f": {who(d)}" if who(d) else ""),
                         "no fixed widths wider than the window"))
    if p and d and d.get("words", 0) >= 8 and p.get("words", 0) < 3:
        out.append(Issue(BROKEN, "phone-empty", "on a phone the app shows nothing", "a phone gets the same .desktop-only application, laid out for its width"))
    small = p.get("small") or []
    if small:
        out.append(Issue(CONTRACT, "phone-small", f"on a phone {len(small)} control{'s are' if len(small) > 1 else ' is'} too small for a fingertip: "
                         + "; ".join(f"{n} is {h} px" for h, n in small[:4]), "44px high on a phone: use the kit's button, .chip, .tabs, input as they are"))
    return out


def words(seen: dict) -> str:
    """One line for the person."""
    if not seen:
        return ""
    bad = problems(seen)
    return "It fits a phone and a desktop window." if not bad else "; ".join(i.message for i in bad)


async def add_to(report, page: str):
    """The static report with what was seen on the two screens in it."""
    have = {i.rule for i in report.issues}
    report.issues += [i for i in problems(await look(page)) if i.rule not in have]
    return report
