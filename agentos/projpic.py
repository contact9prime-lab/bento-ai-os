"""A project's page as a picture, for a chat on a phone.

The page is the project's own files, read from its folder and handed to a throwaway headless Chromium at an address
that doesn't exist. Every other request is refused, so a page that is only being looked at reaches nothing and
nobody, and only files inside the site's own folder are read. Faces: Telegram and WhatsApp (/projects, See its page).
GUI and SUI show the page itself; TUI says where it is."""
from __future__ import annotations

import asyncio
import base64
import contextlib
import mimetypes
import os
import shutil
import tempfile
from pathlib import Path
from urllib.parse import unquote, urlsplit

HOME = "http://bento-site.invalid/"
SIZE = (430, 760)
CAP = 12 * 1024 * 1024


def _file(root: Path, url: str) -> Path | None:
    """The file this address means, inside the folder and never through a link out of it."""
    rel = unquote(urlsplit(url).path).lstrip("/") or "index.html"
    if any(part.startswith(".") for part in Path(rel).parts):
        return None
    f = (root / rel).resolve()
    if f.is_dir():
        f = f / "index.html"
    return f if f.is_file() and root.resolve() in f.parents and f.stat().st_size <= CAP else None


async def shoot(root: Path, cfg: dict, size: tuple = SIZE) -> bytes | None:
    from . import cdpbrowser
    binary = cdpbrowser.binary(cfg)
    if not binary or not (root / "index.html").is_file():
        return None
    tmp, proc = Path(tempfile.mkdtemp(prefix="bento-site-")), None
    try:
        args = [binary, "--headless=new", "--remote-debugging-pipe", f"--user-data-dir={tmp}", "--no-first-run", "--no-default-browser-check",
                "--disable-background-networking", "--disable-sync", "--mute-audio", "--hide-scrollbars", f"--window-size={size[0]},{size[1]}", "about:blank"]
        if hasattr(os, "geteuid") and os.geteuid() == 0:
            args.insert(2, "--no-sandbox")
        proc = await asyncio.create_subprocess_exec("sh", "-c", 'exec "$0" "$@" 3<&0 4>&1 0</dev/null 1>/dev/null', *args, stdin=asyncio.subprocess.PIPE,
                                                    stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.DEVNULL, limit=64 * 1024 * 1024, env=cdpbrowser.throwaway_env())
        cdp = cdpbrowser.CDP(proc)
        await cdpbrowser.started(cdp)
        tgt = (await cdp.send("Target.createTarget", {"url": "about:blank"}))["targetId"]
        s = (await cdp.send("Target.attachToTarget", {"targetId": tgt, "flatten": True}))["sessionId"]

        async def paused(params, sid):
            if sid != s:
                return
            rid, url = params.get("requestId"), str((params.get("request") or {}).get("url") or "")
            f = await asyncio.to_thread(_file, root, url) if url.startswith(HOME) else None
            with contextlib.suppress(cdpbrowser.CDPError):
                if not f:
                    return await cdp.send("Fetch.failRequest", {"requestId": rid, "errorReason": "BlockedByClient"}, session=s)
                kind = mimetypes.guess_type(f.name)[0] or "application/octet-stream"
                await cdp.send("Fetch.fulfillRequest", {"requestId": rid, "responseCode": 200, "body": base64.b64encode(await asyncio.to_thread(f.read_bytes)).decode(),
                                                        "responseHeaders": [{"name": "Content-Type", "value": kind}]}, session=s)
        cdp.on("Fetch.requestPaused", paused)
        await cdp.send("Page.enable", session=s)
        await cdp.send("Emulation.setDeviceMetricsOverride", {"width": size[0], "height": size[1], "deviceScaleFactor": 2.5, "mobile": True}, session=s)
        await cdp.send("Fetch.enable", {"patterns": [{"urlPattern": "*"}]}, session=s)
        await cdp.send("Page.navigate", {"url": HOME}, session=s, timeout=30)
        await asyncio.sleep(1.6)                                      # its fonts, its pictures and its opening move
        shot = await cdp.send("Page.captureScreenshot", {"format": "jpeg", "quality": 86}, session=s, timeout=30)
        return base64.b64decode(shot["data"])
    finally:
        if proc is not None and proc.returncode is None:
            with contextlib.suppress(Exception):
                proc.kill()
                await proc.wait()
        shutil.rmtree(tmp, ignore_errors=True)


async def for_phone(cfg: dict, store, name: str) -> tuple[bytes | None, str]:
    """(picture, words). With no page yet, only the words."""
    from . import projects as pj
    p = await asyncio.to_thread(pj.need, name)
    title, root = p.get("title") or name, await asyncio.to_thread(pj.site_folder, cfg, p)
    if not root:
        return None, f"{title} has no page to show yet."
    pic = None
    with contextlib.suppress(Exception):
        pic = await asyncio.wait_for(shoot(Path(root), cfg), 60)
    return (pic, f"{title}, as it stands now.") if pic else (None, f"{title} has a page. It's in Projects on your desktop.")
