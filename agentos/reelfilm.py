"""Films a reel: every frame drawn in turn by a throwaway headless browser and encoded as it goes, so the video is exact and
smooth on a machine that needs half a second a frame. Measured with software drawing on four cores: 20 seconds at 1080x1920 in
about 30. ffmpeg joins the picture and the sound; without it the browser records itself, in real time and less smoothly, and
that is said.

One film at a time on a machine. The page is ours (ui/assets/reel), it is handed the script as data and every picture inside
it, and it can reach nothing.
"""
from __future__ import annotations

import asyncio
import base64
import contextlib
import json
import os
import shutil
import tempfile
from pathlib import Path

from . import reel as rm

PAGE = "https://bento-reel.invalid/"        # never reached; an encoder is only given to a page at a secure address
WAIT = 600.0
CSP = "default-src 'none'; script-src 'unsafe-inline' blob:; style-src 'unsafe-inline'; img-src data: blob:; font-src data:; connect-src data: blob:; media-src blob: data:"
_LOCK: asyncio.Lock | None = None
_LOCK_LOOP = None
FONTS = (("ReelAnton", "reel/fonts/anton-latin-400-normal.woff2", "400", "normal"), ("ReelFraunces", "reel/fonts/fraunces-latin-wght-italic.woff2", "100 900", "italic"),
         ("ReelBrush", "reel/fonts/caveat-brush-latin-400-normal.woff2", "400", "normal"), ("ReelInter", "InterVariable.woff2", "100 900", "normal"))


def _lock() -> asyncio.Lock:
    global _LOCK, _LOCK_LOOP
    loop = asyncio.get_running_loop()
    if _LOCK is None or _LOCK_LOOP is not loop:
        _LOCK, _LOCK_LOOP = asyncio.Lock(), loop
    return _LOCK


def cant(cfg: dict | None = None) -> str:
    from . import cdpbrowser
    return "" if cdpbrowser.binary(cfg) else "Making the video needs a browser on this computer. Bento gets its own in Settings → System → Browser."


def smooth() -> bool:
    """ffmpeg is here to join picture and sound, so a film is drawn frame by frame."""
    return bool(shutil.which("ffmpeg"))


#: the engine's files, each after the ones it stands on
MODULES = ("base", "music", "act", "more", "reel", "looks", "sound", "film")


def page(reel: dict, pics: dict[str, bytes], voices: list | None = None, shape: str = "tall", w: int = 1080, exact: bool = True, song: bytes = b"", clips: dict | None = None) -> str:
    """The film's page: the engine, the script and every picture, in one document that needs nothing from anywhere."""
    ui = rm.UI
    b64 = lambda b: base64.b64encode(b).decode()  # noqa: E731
    fonts = "".join(f"@font-face{{font-family:{n};font-weight:{wt};font-style:{st};src:url(data:font/woff2;base64,{b64((ui.parent / f).read_bytes())})}}" for n, f, wt, st in FONTS)
    names = {t for s in reel["shots"] for t in [s.get("thing"), *(s.get("things") or [])] if t in rm.things()}
    d = {"js": {n: (ui / f"{n}.js").read_text(encoding="utf-8") for n in MODULES}, "reel": reel, "exact": exact, "o": {"shape": shape, "w": w, "voices": [b64(v) if v else "" for v in voices or []], **({"song": b64(song)} if song else {}),
                                                         "band": [b64((ui / "band.mp3").read_bytes()), json.loads((ui / "band.json").read_text(encoding="utf-8"))]},
         "things": {n: "data:image/webp;base64," + b64((ui / f"props/{n}.webp").read_bytes()) for n in sorted(names)},
         "pics": {n: f"data:image/{'jpeg' if n.endswith('jpg') else n.rsplit('.', 1)[1]};base64," + b64(b) for n, b in pics.items()},
         "clips": {n: ["data:image/jpeg;base64," + b64(f) for f in F] for n, F in (clips or {}).items()},
         "world": json.loads((ui.parent / "world-110m.json").read_text(encoding="utf-8")) if any("map" in s for s in reel["shots"]) else None}
    boot = """
const J=JSON.parse(document.getElementById('d').textContent),U={},mod=n=>URL.createObjectURL(new Blob([J.js[n].replace(/'\\.\\/(\\w+)\\.js'/g,(m,k)=>"'"+(U[k]||m.slice(1,-1))+"'")],{type:'text/javascript'}));
window.REEL={p:0};try{for(const n of Object.keys(J.js))U[n]=mod(n);const F=await import(U.film),{LOOKS}=await import(U.looks);
await Promise.all(['400 20px ReelAnton','italic 600 20px ReelFraunces','400 20px ReelBrush','600 20px ReelInter'].map(f=>document.fonts.load(f,'Ag')));
const im=u=>new Promise((ok,no)=>{const i=new Image;i.onload=()=>ok(i);i.onerror=no;i.src=u}),load={looks:{LOOKS},thing:n=>im(J.things[n]),pic:n=>im(J.pics[n]),world:async()=>J.world,
clip:async n=>{const L=J.clips[n]||[];if(!L.length)return null;const a=await im(L[0]),c=document.createElement('canvas');c.width=a.width;c.height=a.height;const g=c.getContext('2d');g.drawImage(a,0,0);let was=0;c.at=async u=>{const i=Math.min(L.length-1,Math.max(0,Math.round(u*24)));if(i!==was){was=i;g.drawImage(await im(L[i]),0,0)}};return c}};
window.REEL.done=await(J.exact?F.shoot:F.record)(J.reel,J.o,load,p=>{window.REEL.p=p})}catch(e){window.REEL.bad=String(e&&e.message||e)}"""
    return (f"<!doctype html><meta charset=utf-8><style>{fonts}body{{margin:0;background:#000}}</style><body><script type=\"application/json\" id=\"d\">"
            + json.dumps(d, ensure_ascii=False).replace("<", "\\u003c") + f"</script><script type=\"module\">{boot}</script>")


async def clip_frames(p: Path, w: int = 960, secs: float = 6.5) -> list[bytes]:
    """A clip as the pictures it is made of, 24 a second, so a film can stop on each one. [] when ffmpeg isn't here."""
    ff = shutil.which("ffmpeg")
    if not ff:
        return []
    tmp = Path(tempfile.mkdtemp(prefix="bento-clip-"))
    try:
        proc = await asyncio.create_subprocess_exec(ff, "-nostdin", "-loglevel", "error", "-protocol_whitelist", "file", "-t", str(secs), "-i", str(p), "-an", "-sn", "-dn",
                                                    "-vf", f"fps=24,scale='min({w},iw)':-2", "-q:v", "4", str(tmp / "%04d.jpg"),
                                                    stdin=asyncio.subprocess.DEVNULL, stdout=asyncio.subprocess.DEVNULL, stderr=asyncio.subprocess.DEVNULL)
        try:
            await asyncio.wait_for(proc.wait(), 90)
        except asyncio.TimeoutError:
            proc.kill()
            await proc.wait()
        return await asyncio.to_thread(lambda: [f.read_bytes() for f in sorted(tmp.glob("*.jpg"))])
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


async def voices_for(cfg: dict, reel: dict, log=None) -> list | None:
    """Each line read aloud, when this computer has a voice of its own; None when it hasn't."""
    from . import speech
    if speech.conf(cfg).get("engine") in ("", "browser", None):
        return None
    out: list = []
    for s in reel["shots"]:
        try:
            audio, _mime, _i = await speech.speak(cfg, s["say"], agent=cfg.get("agent_name") or "", lead=True)
            out.append(audio)
        except Exception as e:                                        # noqa: BLE001 - a line that can't be spoken is still shown
            if log:
                log(f"a reel's line without a voice: {e}")
            out.append(b"")
    return out if any(out) else None


async def film(cfg: dict, store, r: dict, look: str, shape: str = "tall", voice: bool = True, tell=None, size: int = 0) -> dict:
    """Make one film and keep it beside the reel. The row `reel.films` gives for it, or RuntimeError in words."""
    why = cant(cfg)
    if why:
        raise RuntimeError(why)
    from . import reelstyle
    style = reelstyle.load(store, look)
    if look not in rm.LOOKS and not style or shape not in rm.SHAPES:
        raise RuntimeError("there is no such look")
    script = {**json.loads(json.dumps(r["reel"])), "look": look, "accent": r["reel"]["accent"] if look == r["reel"]["look"] else "", **({"style": style} if style else {})}
    async with _lock():
        said = await voices_for(cfg, script, lambda m: store.log("reel", m)) if voice else None
        name = f"{look}-{shape}-{rm.sig(r['reel'], look, shape, bool(said), style)}"
        at = rm.folder(store, r["id"]) / rm.FILMS
        have = next((f for f in rm.films(store, r["id"]) if f["name"].startswith(name + ".")), None)
        if have:
            return have
        pics, clips, song = {}, {}, b""
        p = rm.pic_path(store, r["id"], (script.get("music") or {}).get("song") or "")
        if p:
            song = await asyncio.to_thread(p.read_bytes)
        elif script.get("music"):
            script["music"].pop("song", None)
        for s in script["shots"]:
            p = rm.pic_path(store, r["id"], s.get("clip") or "")
            F = await clip_frames(p, w=720 if (size or 1080) < 900 else 960) if p else []
            if F:
                clips[s["clip"]] = F
            else:
                s.pop("clip", None)
            p = rm.pic_path(store, r["id"], s.get("pic") or "")
            if p:
                pics[s["pic"]] = await asyncio.to_thread(p.read_bytes)
            else:
                s = s.pop("pic", None)
        ff = shutil.which("ffmpeg")
        w = size or {"tall": 1080, "wide": 1920, "square": 1080}[shape]
        html = await asyncio.to_thread(page, script, pics, said, shape, w if ff else min(w, 720), bool(ff), song, clips)
        got = await _run(cfg, html, tell)
        at.mkdir(mode=0o700, parents=True, exist_ok=True)
        tmp = Path(tempfile.mkdtemp(prefix="bento-reel-"))
        try:
            ext = "mp4"
            if got.get("sound") is None:                              # it recorded itself: one file already
                ext = "mp4" if "mp4" in got["kind"] else "webm"
                await asyncio.to_thread((tmp / f"out.{ext}").write_bytes, base64.b64decode(got["video"]))
            else:
                await asyncio.to_thread((tmp / "v").write_bytes, base64.b64decode(got["video"]))
                await asyncio.to_thread((tmp / "a.wav").write_bytes, base64.b64decode(got["sound"]))
                raw = got["kind"] == "h264"
                args = [ff, "-nostdin", "-y", "-loglevel", "error", *(["-f", "h264", "-r", str(got["fps"])] if raw else ["-f", "ivf"]), "-i", str(tmp / "v"), "-i", str(tmp / "a.wav"),
                        "-map", "0:v", "-map", "1:a", *(["-c:v", "copy"] if raw else ["-c:v", "libx264", "-pix_fmt", "yuv420p", "-preset", "veryfast", "-crf", "19"]),
                        "-c:a", "aac", "-b:a", "160k", "-t", f"{got['seconds']:.3f}", "-movflags", "+faststart", str(tmp / "out.mp4")]
                p = await asyncio.create_subprocess_exec(*args, stdin=asyncio.subprocess.DEVNULL, stdout=asyncio.subprocess.DEVNULL, stderr=asyncio.subprocess.PIPE)
                _o, err = await asyncio.wait_for(p.communicate(), 180)
                if p.returncode or not (tmp / "out.mp4").is_file():
                    raise RuntimeError("the picture and the sound couldn't be joined: " + (err or b"").decode("utf-8", "replace")[-160:].strip())
            await asyncio.to_thread((at / f"{name}.jpg").write_bytes, base64.b64decode(got["cover"]))
            await asyncio.to_thread(shutil.move, str(tmp / f"out.{ext}"), str(at / f"{name}.{ext}"))
        finally:
            shutil.rmtree(tmp, ignore_errors=True)
        for f in rm.films(store, r["id"]):                            # the same look of an older script is not two films
            if f["look"] == look and f["shape"] == shape and not f["name"].startswith(name + "."):
                for n in (f["name"], f["cover"]):
                    with contextlib.suppress(OSError):
                        (at / n).unlink()
        return {**next(f for f in rm.films(store, r["id"]) if f["name"].startswith(name + ".")), "seconds": round(got["seconds"], 1), "smooth": bool(ff), "voice": bool(said)}


async def _run(cfg: dict, html: str, tell=None) -> dict:
    from . import cdpbrowser
    tmp, proc = Path(tempfile.mkdtemp(prefix="bento-reel-")), None
    try:
        args = [cdpbrowser.binary(cfg), "--headless=new", "--remote-debugging-pipe", f"--user-data-dir={tmp / 'p'}", "--no-first-run", "--no-default-browser-check",
                "--disable-background-networking", "--disable-sync", "--hide-scrollbars", "--force-color-profile=srgb", "--no-proxy-server",
                "--host-resolver-rules=MAP * ~NOTFOUND", "--autoplay-policy=no-user-gesture-required", "about:blank"]
        if hasattr(os, "geteuid") and os.geteuid() == 0:
            args.insert(2, "--no-sandbox")
        proc = await asyncio.create_subprocess_exec("sh", "-c", 'exec "$0" "$@" 3<&0 4>&1 0</dev/null 1>/dev/null', *args, stdin=asyncio.subprocess.PIPE, stdout=asyncio.subprocess.PIPE,
                                                    stderr=asyncio.subprocess.DEVNULL, limit=256 * 1024 * 1024, env=cdpbrowser.throwaway_env())
        cdp = cdpbrowser.CDP(proc)
        await cdpbrowser.started(cdp)
        tgt = (await cdp.send("Target.createTarget", {"url": "about:blank"}))["targetId"]
        s = (await cdp.send("Target.attachToTarget", {"targetId": tgt, "flatten": True}))["sessionId"]
        body = base64.b64encode(html.encode("utf-8")).decode()

        async def paused(params, sid):
            if sid != s:
                return
            rid, url = params.get("requestId"), str((params.get("request") or {}).get("url") or "")
            with contextlib.suppress(cdpbrowser.CDPError):
                if url.split("#", 1)[0] == PAGE:
                    await cdp.send("Fetch.fulfillRequest", {"requestId": rid, "responseCode": 200, "body": body, "responseHeaders": [
                        {"name": "Content-Type", "value": "text/html; charset=utf-8"}, {"name": "Content-Security-Policy", "value": CSP}]}, session=s, timeout=60)
                else:
                    await cdp.send("Fetch.failRequest", {"requestId": rid, "errorReason": "BlockedByClient"}, session=s)
        cdp.on("Fetch.requestPaused", paused)

        async def ev(expr):
            r = await cdp.send("Runtime.evaluate", {"expression": expr, "returnByValue": True}, session=s, timeout=90)
            return (r.get("result") or {}).get("value")
        await cdp.send("Page.enable", session=s)
        await cdp.send("Fetch.enable", {"patterns": [{"urlPattern": "http*"}]}, session=s)
        await cdp.send("Page.navigate", {"url": PAGE}, session=s, timeout=60)
        end, last = asyncio.get_running_loop().time() + WAIT, -1.0
        while True:
            st = await ev("window.REEL?{p:window.REEL.p||0,ok:!!window.REEL.done,bad:window.REEL.bad||''}:{p:0}") or {}
            if st.get("bad"):
                raise RuntimeError("the film couldn't be drawn: " + str(st["bad"])[:200])
            if st.get("ok"):
                break
            if tell and st.get("p", 0) - last >= .03:
                last = st["p"]
                await tell(last)
            if asyncio.get_running_loop().time() > end:
                raise RuntimeError("the film took too long to draw on this computer")
            await asyncio.sleep(.35)
        out = json.loads(await ev("JSON.stringify((({kind,seconds,fps,w,h})=>({kind,seconds,fps,w,h}))(window.REEL.done))"))
        for k in ("video", "sound", "cover"):
            n = await ev(f"window.REEL.done.{k}==null?-1:window.REEL.done.{k}.length")
            if n is None or n < 0:
                out[k] = None
                continue
            parts, step = [], 4 * 1024 * 1024
            for at in range(0, int(n), step):
                parts.append(await ev(f"window.REEL.done.{k}.slice({at},{at + step})") or "")
            out[k] = "".join(parts)
        return out
    except (asyncio.TimeoutError, OSError) as e:
        raise RuntimeError(f"the browser that films stopped answering: {e or type(e).__name__}") from None
    finally:
        if proc is not None and proc.returncode is None:
            with contextlib.suppress(Exception):
                proc.kill()
                await proc.wait()
        shutil.rmtree(tmp, ignore_errors=True)
