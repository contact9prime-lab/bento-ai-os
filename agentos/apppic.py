"""A picture of each of your apps, so a list of apps shows the apps and not a row of small icons.

Asked for after the Goals scene ("everything else is looking bland"): App Studio's start page and the Store named
an app and gave it a 32px icon, which says nothing about what is inside. Here the app is opened in a throwaway
headless browser, as its own frame is (appservices.open_app_page), and photographed once per version.

What a picture must never do is act. Nobody asked for the app to be run, so its page may only READ: any request that
isn't a GET is refused before it leaves (`LOOK`), which is every AI call, tool, save and schedule an app has.

Kept in `<home>/.app-pictures`, one file per app named by the code it shows, outside every backup (backup.SKIP_NAMES):
it is made again from the app. A small machine (a Pi) and one with no browser take none, and the page draws the app's
own mark instead. Free of HTTP: the server asks `path`, and hands `take` what is missing.

Faces. GUI, SUI and phone: App Studio's start page, the Store. TUI: none, a terminal has no picture to show."""
from __future__ import annotations

import asyncio
import base64
import contextlib
import hashlib
import os
import re
import shutil
import tempfile
from pathlib import Path

DIR = ".app-pictures"
W, H = 960, 600
QUALITY = 82
VERSIONS_KEPT = 40
#: what a page being photographed may ask with (OPTIONS is the browser's own preflight for a GET that carries the token)
LOOK = ("GET", "HEAD", "OPTIONS")
#: an app that couldn't be photographed isn't tried again until its code changes
_FAILED: set[str] = set()


def key(html: str) -> str:
    return hashlib.sha256((html or "").encode("utf-8")).hexdigest()[:16]


def path(home: Path, aid: str, html: str) -> Path:
    return Path(home) / DIR / f"{re.sub(r'[^A-Za-z0-9_-]', '', aid)}-{key(html)}.webp"


def named(aid: str, version: int = 0) -> str:
    """What a picture is kept under: the app as it is now, or one of its versions (compared in a chat's paths)."""
    return f"{aid}_v{int(version)}" if version else aid


def keep(home: Path, aid: str, html: str, data: bytes) -> Path:
    """Save one, and drop this app's older ones."""
    p = path(home, aid, html)
    p.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    for old in p.parent.glob(p.name.rsplit("-", 1)[0] + "-*.webp"):
        if old != p:
            with contextlib.suppress(OSError):
                old.unlink()
    tmp = p.with_suffix(".part")
    tmp.write_bytes(data)
    os.replace(tmp, p)
    if "_v" in p.name:                       # a version's picture is only wanted while somebody compares
        for old in sorted(p.parent.glob("*_v*.webp"), key=lambda x: x.stat().st_mtime)[:-VERSIONS_KEPT]:
            with contextlib.suppress(OSError):
                old.unlink()
    return p


def forget(home: Path, aid: str) -> None:
    plain = re.sub(r"[^A-Za-z0-9_-]", "", aid)
    for old in [*(Path(home) / DIR).glob(plain + "-*.webp"), *(Path(home) / DIR).glob(plain + "_v*.webp")]:
        with contextlib.suppress(OSError):
            old.unlink()


def failed(aid: str, html: str) -> bool:
    return f"{aid}-{key(html)}" in _FAILED


def note_failed(aid: str, html: str) -> None:
    if len(_FAILED) > 500:
        _FAILED.clear()
    _FAILED.add(f"{aid}-{key(html)}")


async def take(pages: list[str], base: str, binary: str = "") -> list[bytes]:
    """One browser for the whole list; b'' where an app drew nothing worth showing."""
    from . import apppublish, appservices, cdpbrowser
    binary = binary or cdpbrowser.binary(None)
    if not binary or not pages:
        return [b""] * len(pages)
    tmp, proc, out = Path(tempfile.mkdtemp(prefix="bento-apppic-")), None, []
    tag = f'<base href="{base.rstrip("/")}/">'
    try:
        proc = await asyncio.create_subprocess_exec(
            "sh", "-c", 'exec "$0" "$@" 3<&0 4>&1 0</dev/null 1>/dev/null', *apppublish.browser_args(binary, tmp / "p"),
            stdin=asyncio.subprocess.PIPE, stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.DEVNULL,
            limit=64 * 1024 * 1024, env=cdpbrowser.throwaway_env())
        cdp = cdpbrowser.CDP(proc)
        await cdpbrowser.started(cdp)
        for html in pages:
            page = re.sub(r"(<head[^>]*>)", r"\1" + tag, html, count=1, flags=re.I) if re.search(r"<head[^>]*>", html, re.I) else tag + html
            png = b""
            with contextlib.suppress(Exception):
                png = await asyncio.wait_for(_one(cdp, page, base), 40)
            out.append(png)
    except Exception:                                             # noqa: BLE001
        pass
    finally:
        if proc is not None and proc.returncode is None:
            with contextlib.suppress(Exception):
                proc.kill()
                await proc.wait()
        shutil.rmtree(tmp, ignore_errors=True)
    return out + [b""] * (len(pages) - len(out))


async def _one(cdp, page: str, base: str) -> bytes:
    from . import apppublish
    tgt, s = await apppublish._tab(cdp, (page, base, LOOK), W, H, 1, settle=2.2)
    try:
        shot = await cdp.send("Page.captureScreenshot", {"format": "webp", "quality": QUALITY,
                                                         "clip": {"x": 0, "y": 0, "width": W, "height": H, "scale": 1}}, session=s)
        # an app that drew nothing is a flat sheet, and its mark says more than that
        drawn = await apppublish._eval(cdp, s, "document.body.innerText.trim().length+document.body.querySelectorAll('canvas,svg,img').length*20")
        return base64.b64decode(shot["data"]) if int(drawn or 0) >= 3 else b""
    finally:
        with contextlib.suppress(Exception):
            await cdp.send("Target.closeTarget", {"targetId": tgt})
