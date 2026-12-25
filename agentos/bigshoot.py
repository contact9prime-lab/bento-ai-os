"""Photographs a BIG scene: the picture its writer judges, the one a small machine shows, and a phone's.

A throwaway headless Chromium opens the scene's page (bigscene.document) at an address that does not
exist. This process answers that one request with the page and its policy, and refuses every other,
so the scene has the same box here as on the Stage and no file or address is ever reached.
"""
from __future__ import annotations

import asyncio
import base64
import contextlib
import json
import os
import re
import shutil
import sys
import tempfile
from pathlib import Path

from . import bigscene

PAGE = "http://bento-stage.invalid/"
WIDE, TALL = (1440, 900), (390, 844)
WAIT = 150.0                    # one page's photographs, drawn without a graphics card


class Eye:
    """One browser, kept for a scene's few tries: a start costs seconds."""

    def __init__(self, cfg: dict | None = None):
        self.cfg, self.proc, self.cdp, self.tmp, self.card = cfg, None, None, None, False

    async def __aenter__(self):
        """The graphics card when there is one that draws, else in software: tens of times slower, the same picture."""
        from . import stageclip
        kinds = {**stageclip.GL_FLAGS, "metal": ("--use-angle=metal", "--enable-gpu")}
        order = (os.environ.get("AGENTOS_BIG_GL") or ("metal,soft" if sys.platform == "darwin" else "vulkan,soft")).split(",")
        order = [g for g in order if g in kinds] or ["soft"]
        for gl in order:
            try:
                await self._start(kinds[gl])
                name = await asyncio.wait_for(self._card(), 60)
                self.card = bool(name) and not re.search("swiftshader|llvmpipe|software|basic render", name, re.I)
                if name and (self.card or gl == order[-1] or gl == "soft"):
                    return self
            except Exception:                                          # noqa: BLE001 - a card that won't start is not an error while software is left
                if gl == order[-1]:
                    await self.__aexit__()
                    raise
            await self.__aexit__()
        raise RuntimeError("the browser here can't draw in 3D")

    async def _card(self) -> str:
        """What draws WebGL here, by name; '' when nothing does."""
        tgt = (await self.cdp.send("Target.createTarget", {"url": "about:blank"}))["targetId"]
        s = (await self.cdp.send("Target.attachToTarget", {"targetId": tgt, "flatten": True}))["sessionId"]
        r = await self.cdp.send("Runtime.evaluate", {"returnByValue": True, "expression":
            "(()=>{const g=document.createElement('canvas').getContext('webgl2');if(!g||!g.getExtension('EXT_color_buffer_float'))return '';"
            "const x=g.getExtension('WEBGL_debug_renderer_info');return String(x?g.getParameter(x.UNMASKED_RENDERER_WEBGL):'unknown')})()"}, session=s, timeout=50)
        await self.cdp.send("Target.closeTarget", {"targetId": tgt})
        return str((r.get("result") or {}).get("value") or "")

    async def _start(self, flags) -> None:
        from . import cdpbrowser
        binary = cdpbrowser.binary(self.cfg)
        if not binary:
            raise RuntimeError("no browser here can draw it (Bento needs Chromium or Chrome)")
        self.tmp = Path(tempfile.mkdtemp(prefix="bento-big-"))
        args = [binary, "--headless=new", "--remote-debugging-pipe", f"--user-data-dir={self.tmp / 'p'}",
                "--no-first-run", "--no-default-browser-check", "--disable-background-networking", "--disable-sync",
                "--mute-audio", "--hide-scrollbars", "--force-color-profile=srgb", *flags,
                "--ignore-gpu-blocklist", "about:blank"]
        if hasattr(os, "geteuid") and os.geteuid() == 0:
            args.insert(2, "--no-sandbox")
        self.proc = await asyncio.create_subprocess_exec(
            "sh", "-c", 'exec "$0" "$@" 3<&0 4>&1 0</dev/null 1>/dev/null', *args, stdin=asyncio.subprocess.PIPE,
            stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.DEVNULL, limit=256 * 1024 * 1024,
            env=cdpbrowser.throwaway_env())
        self.cdp = cdp = cdpbrowser.CDP(self.proc)
        await cdpbrowser.started(cdp)        # a first start can take longer than one command may

    async def __aexit__(self, *_):
        if self.proc is not None and self.proc.returncode is None:
            with contextlib.suppress(Exception):
                self.proc.kill()
                await self.proc.wait()
        if self.tmp:
            shutil.rmtree(self.tmp, ignore_errors=True)

    async def sheet(self, jpegs: list[bytes], wide: int = 1560, wrap: bool = False) -> bytes:
        """The photographs side by side as one picture, for whoever judges them."""
        tgt = (await self.cdp.send("Target.createTarget", {"url": "about:blank"}))["targetId"]
        s = (await self.cdp.send("Target.attachToTarget", {"targetId": tgt, "flatten": True}))["sessionId"]
        try:
            h = 740
            each = 740 if not wrap else max(200, min(500, 1500 // max(1, len(jpegs) or 1) if len(jpegs) < 4 else 360))
            await self.cdp.send("Emulation.setDeviceMetricsOverride", {"width": wide, "height": h, "deviceScaleFactor": 1, "mobile": False}, session=s)
            imgs = "".join(f'<img style="height:{each}px;max-width:{wide - 10}px;margin:0 8px 8px 0;object-fit:contain" src="data:image/jpeg;base64,{base64.b64encode(j).decode()}">' for j in jpegs if j)
            await self.cdp.send("Runtime.evaluate", {"expression": f"document.body.style='margin:0;background:#777;white-space:{'normal' if wrap else 'nowrap'};overflow:hidden';document.body.innerHTML={json.dumps(imgs)};"
                                                     "Promise.all([...document.images].map(i=>i.decode())).then(()=>1)", "awaitPromise": True}, session=s)
            shot = await self.cdp.send("Page.captureScreenshot", {"format": "jpeg", "quality": 80}, session=s, timeout=60)
            return base64.b64decode(shot["data"])
        finally:
            with contextlib.suppress(Exception):
                await self.cdp.send("Target.closeTarget", {"targetId": tgt})

    async def shoot(self, html: str, size=WIDE, shots=("",), samples: int = 12, dpr: float = 1, bare: bool = False, clean: bool = False, wait: float = WAIT, each=None) -> list[dict]:
        """[{name, jpeg, report}] for each named shot ('' is the first), `each` told of every one as it is taken. `clean` adds the same picture with no words on it."""
        from . import cdpbrowser
        cdp, body = self.cdp, base64.b64encode(html.encode("utf-8")).decode()
        tgt = (await cdp.send("Target.createTarget", {"url": "about:blank"}))["targetId"]
        s = (await cdp.send("Target.attachToTarget", {"targetId": tgt, "flatten": True}))["sessionId"]

        async def paused(params, sid):
            if sid != s:
                return
            rid, url = params.get("requestId"), str((params.get("request") or {}).get("url") or "")
            with contextlib.suppress(cdpbrowser.CDPError):
                if url.split("#", 1)[0] == PAGE:
                    await cdp.send("Fetch.fulfillRequest", {"requestId": rid, "responseCode": 200, "body": body, "responseHeaders": [
                        {"name": "Content-Type", "value": "text/html; charset=utf-8"},
                        {"name": "Content-Security-Policy", "value": bigscene.CSP}]}, session=s)
                else:
                    await cdp.send("Fetch.failRequest", {"requestId": rid, "errorReason": "BlockedByClient"}, session=s)
        cdp.on("Fetch.requestPaused", paused)

        async def ev(expr, wait=30.0):
            r = await cdp.send("Runtime.evaluate", {"expression": expr, "returnByValue": True, "awaitPromise": True}, session=s, timeout=wait)
            if r.get("exceptionDetails"):
                raise RuntimeError(str(((r["exceptionDetails"].get("exception") or {}).get("description")) or r["exceptionDetails"].get("text"))[:300])
            return (r.get("result") or {}).get("value")
        try:
            await cdp.send("Page.enable", session=s)
            await cdp.send("Emulation.setDeviceMetricsOverride", {"width": size[0], "height": size[1], "deviceScaleFactor": dpr, "mobile": size[0] < 700}, session=s)
            await cdp.send("Fetch.enable", {"patterns": [{"urlPattern": "http*"}]}, session=s)
            await cdp.send("Page.navigate", {"url": PAGE}, session=s, timeout=60)
            for _ in range(int(WAIT / .25)):
                if await ev("window.BIG_READY===true"):
                    break
                await asyncio.sleep(.25)
            else:
                return [{"name": "", "jpeg": b"", "report": {"errors": ["the scene never finished building"]}}]
            names = list(shots) if any(shots) else [(json.loads(await ev("JSON.stringify(BIG.shots)")) or [""])[0]]
            if shots == "all":
                names = json.loads(await ev("JSON.stringify(BIG.shots)"))
            out = []
            for n in names:
                rep = json.loads(await ev(f"BIG.take({json.dumps(n)},{int(samples)},{'true' if bare else 'false'}).then(r=>JSON.stringify(r))", wait))
                shot = await cdp.send("Page.captureScreenshot", {"format": "jpeg", "quality": 88}, session=s, timeout=60)
                out.append({"name": n, "jpeg": base64.b64decode(shot["data"]), "report": rep})
                if clean:
                    await ev("document.getElementById('u').style.visibility='hidden';new Promise(r=>requestAnimationFrame(()=>r(1)))")
                    shot = await cdp.send("Page.captureScreenshot", {"format": "jpeg", "quality": 86}, session=s, timeout=60)
                    out[-1]["clean"] = base64.b64decode(shot["data"])
                if each:
                    await each(out[-1])
            return out
        finally:
            with contextlib.suppress(Exception):
                await cdp.send("Target.closeTarget", {"targetId": tgt})
