"""The box a BIG scene runs in, and what plain code can say about the picture.

An AI writes the scene (bigdraw.py). It is code, so it runs the way an app does: in a frame with
an origin of its own, no network, no cookies, no page to reach. The policy is on the response
(CSP), so it holds for the frame on the Stage, a tab somebody opens and the headless browser that
photographs it. Everything the scene may use is inside the document: the engine
(ui/assets/stage), the facts, and the pictures, models and maps that were gathered for it.

`check` reads the engine's own report of what it drew. Every number on the picture has to be one
of the facts, or worked out from them with the sum shown; a model saying so is not enough.

No HTTP, no asyncio.
"""
from __future__ import annotations

import ast
import base64
import json
import math
import mimetypes
import re
from functools import lru_cache
from pathlib import Path

_UI = Path(__file__).parent / "ui/assets"
_ENGINE = _UI / "stage"

# No network of any kind, no frames, no forms. `sandbox` without allow-same-origin is an origin
# nobody else has. 'unsafe-inline' and blob: are how one self-contained page runs its own parts.
CSP = ("sandbox allow-scripts; default-src 'none'; script-src 'unsafe-inline' blob:; "
       "style-src 'unsafe-inline'; img-src data: blob:; font-src data:; connect-src data: blob:; "
       "media-src 'none'; worker-src 'none'; frame-src 'none'; object-src 'none'; base-uri 'none'; "
       "form-action 'none'; webrtc 'block'; frame-ancestors 'self'")
CODE_MAX = 90_000
#: The scene draws through B and nothing else. The box is what keeps it in; this says so early,
#: in words the writer can act on.
_NOT = ("import", "eval", "Function", "ownerDocument", "constructor.constructor", "fetch", "XMLHttpRequest",
        "WebSocket", "EventSource", "importScripts", "RTCPeerConnection", "document", "window", "globalThis",
        "localStorage", "indexedDB", "navigator", "location", "innerHTML")
_SHADOW = ("window", "document", "self", "globalThis", "parent", "top", "frames", "opener", "fetch", "XMLHttpRequest",
           "WebSocket", "EventSource", "navigator", "location", "localStorage", "sessionStorage", "indexedDB",
           "Worker", "SharedWorker", "postMessage", "open", "RTCPeerConnection", "history", "caches")


def refuse(code: str) -> str:
    """Why this scene can't be run at all, or ''."""
    if not str(code or "").strip():
        return "there is no scene: send the body of async function scene(B)"
    if len(code) > CODE_MAX:
        return f"the scene is {len(code):,} characters; the most is {CODE_MAX:,}"
    bare = re.sub(r"/\*.*?\*/|//[^\n]*|'(?:\\.|[^'\\\n])*'|\"(?:\\.|[^\"\\\n])*\"", " ", code, flags=re.S)
    hit = [n for n in _NOT if re.search(r"(?<![\w$.])" + re.escape(n) + r"(?![\w$])" if "." not in n and n != "ownerDocument"
                                       and n != "innerHTML" else re.escape(n), bare)]
    return f"a scene draws through B and has no {', '.join(hit)}" if hit else ""


@lru_cache(maxsize=1)
def _parts() -> dict:
    font = lambda n, f, w: (f"@font-face{{font-family:{n};font-weight:{w};font-display:block;src:url(data:font/woff2;base64,"  # noqa: E731
                            + base64.b64encode((_ENGINE / "fonts" / f if f != "InterVariable.woff2" else _UI / f).read_bytes()).decode() + ")}")
    return {
        "three": (_UI / "three.module.min.js").read_text(encoding="utf-8"),
        "buf": (_UI / "three-addons/BufferGeometryUtils.js").read_text(encoding="utf-8"),
        "gltf": (_UI / "three-addons/GLTFLoader.js").read_text(encoding="utf-8"),
        **{n: (_ENGINE / f"{n}.js").read_text(encoding="utf-8") for n in ("engine", "surfaces", "place", "map")
           if (_ENGINE / f"{n}.js").exists()},
        "world": (_UI / "world-110m.json").read_text(encoding="utf-8"),
        "fonts": font("Fraunces", "fraunces-latin-wght-normal.woff2", "100 900")
        + font("Newsreader", "newsreader-latin-wght-normal.woff2", "200 800")
        + font("Corm", "cormorant-500.woff2", "300 700") + font("Inter", "InterVariable.woff2", "100 900"),
    }


def _js(d) -> str:
    return json.dumps(d, ensure_ascii=False).replace("<", "\\u003c").replace("\u2028", "\\u2028").replace("\u2029", "\\u2029")


def data_url(path: Path) -> str:
    kind = mimetypes.guess_type(path.name)[0] or "application/octet-stream"
    if path.suffix == ".gltf":
        kind = "model/gltf+json"
    return f"data:{kind};base64," + base64.b64encode(path.read_bytes()).decode()


_BOOT = """
const J=JSON.parse(document.getElementById('d').textContent),mod=(id,sub)=>{let t=J.js[id];for(const k in sub||{})t=t.split(k).join(sub[k]);return URL.createObjectURL(new Blob([t],{type:'text/javascript'}))};
const three=mod('three');
const T=await import(three),{start}=await import(mod('engine')),SF=await import(mod('surfaces')),kit={surfaces:SF.surfaces};
if(J.js.place){const P=await import(mod('place'));P.useNoise(SF.NOISE);kit.place=P.place}if(J.js.map){const P=await import(mod('map'));P.useNoise(SF.NOISE);kit.map=P.map}
const text=u=>new TextDecoder().decode(Uint8Array.from(atob(u.split(',')[1]),c=>c.charCodeAt(0)));let L;
const GLTF=async(main,at)=>{if(!L){const buf=mod('buf',{"'three'":"'"+three+"'","'../three.module.min.js'":"'"+three+"'"});L=new (await import(mod('gltf',{"'../three.module.min.js'":"'"+three+"'","'three'":"'"+three+"'","'./BufferGeometryUtils.js'":"'"+buf+"'","'../utils/BufferGeometryUtils.js'":"'"+buf+"'"}))).GLTFLoader()}const g=JSON.parse(text(main));for(const k of ['buffers','images'])for(const b of g[k]||[])if(b.uri&&!b.uri.startsWith('data:'))b.uri=at(decodeURIComponent(b.uri));return new Promise((ok,no)=>L.parse(JSON.stringify(g),'',ok,no))};
let scene=async()=>{};try{scene=(await import(URL.createObjectURL(new Blob([J.scene],{type:'text/javascript'})))).default}catch(e){const m=String(e&&e.message||e);scene=async()=>{throw new Error('the scene does not parse: '+m)}}
try{await start({T,GLTF,scene,data:J.data,kit,mode:J.mode})}catch(e){const m=String(e&&e.message||e);window.BIG={shots:[''],take:async()=>({errors:[m]})};window.BIG_READY=true;try{parent.postMessage({big:1,failed:m},'*')}catch(_){}}
"""


def document(code: str, facts: list, sources: dict, folder: Path | None = None, mode: str = "live",
             level: str = "full", dpr: float = 0, title: str = "", more: dict | None = None) -> str:
    """The whole thing as one page that needs nothing from anywhere. `more` is Bento's own (goalbox.page)."""
    p = _parts()
    assets: dict[str, str] = {}
    for s in (sources or {}).values():
        for rel in s.get("files") or ([s["file"]] if s.get("file") else []):
            f = (folder / rel) if folder else None
            if f and f.is_file() and folder.resolve() in f.resolve().parents:
                assets[rel] = data_url(f)
    js = {k: p[k] for k in ("three", "engine", "surfaces", "place", "map") if k in p}
    if any(s.get("kind") == "model" for s in (sources or {}).values()):
        js |= {"buf": p["buf"], "gltf": p["gltf"]}
    shadow = ",".join(f"{n}=undefined" for n in _SHADOW)
    body = f"export default async function scene(B){{const T=B.T;{{let {shadow};{{\n{code}\n}}}}}}"
    d = {"js": js, "scene": body, "mode": mode,
         "data": {"facts": facts or [], "sources": sources or {}, "assets": assets, "fonts": p["fonts"], "level": level,
                  "world": p["world"] if "B.map" in code else "null", **({"dpr": dpr} if dpr else {}), **(more or {})}}
    from html import escape
    return ("<!doctype html><html lang=\"en\"><head><meta charset=\"utf-8\"><meta name=\"viewport\" content=\"width=device-width,"
            f"initial-scale=1,viewport-fit=cover\"><title>{escape(title or 'Stage')}</title></head><body>"
            f"<script type=\"application/json\" id=\"d\">{_js(d)}</script><script type=\"module\">{_BOOT}</script></body></html>")


# ---------------------------------------------------------------------------
# What code can say about a picture
# ---------------------------------------------------------------------------

_NUM = re.compile(r"(?<![\w.])\d+(?:[ ,\u00a0\u202f]\d{3})*(?:\.\d+)?")


def numbers(text: str) -> set[float]:
    out = set()
    for m in _NUM.finditer(str(text or "")):
        try:
            out.add(round(float(re.sub(r"[ ,\u00a0\u202f]", "", m.group())), 6))
        except ValueError:
            continue
    return out


def known(facts: list, *texts: str) -> set[float]:
    have: set[float] = set()
    for f in facts or []:
        for k in ("label", "value", "note", "source", "unit"):
            have |= numbers(f.get(k, ""))
    for t in texts:
        have |= numbers(t)
    return have


_OPS = {ast.Add: lambda a, b: a + b, ast.Sub: lambda a, b: a - b, ast.Mult: lambda a, b: a * b, ast.Div: lambda a, b: a / b}


def work_out(sum_: str, have: set[float]) -> tuple[float | None, str]:
    """(the answer, why not) of a sum written with numbers that are known: + - * / and brackets.
    100, 60, 24, 12, 7 and 365 may be used as they are, for percent and time."""
    try:
        tree = ast.parse(str(sum_ or "").replace(",", "").replace("×", "*").replace("÷", "/").replace("Math.", "")[:200], mode="eval")
    except SyntaxError:
        return None, "that isn't a sum"

    def go(n):
        if isinstance(n, ast.Expression):
            return go(n.body)
        if isinstance(n, ast.BinOp) and type(n.op) in _OPS:
            return _OPS[type(n.op)](go(n.left), go(n.right))
        if isinstance(n, ast.Constant) and isinstance(n.value, (int, float)) and not isinstance(n.value, bool):
            if round(float(n.value), 6) not in have | {1.0, 100.0, 60.0, 24.0, 12.0, 7.0, 365.0}:
                raise ValueError(f"{n.value:g} isn't one of the facts")
            return float(n.value)
        if isinstance(n, ast.Call) and isinstance(n.func, ast.Name) and n.func.id in ("round", "floor", "ceil") and len(n.args) == 1 and not n.keywords:
            return float({"round": lambda v: math.floor(v + .5), "floor": math.floor, "ceil": math.ceil}[n.func.id](go(n.args[0])))
        raise ValueError("only numbers, + - * /, round and brackets")
    try:
        return go(tree), ""
    except ZeroDivisionError:
        return None, "it divides by nothing"
    except ValueError as e:
        return None, str(e)


def check(report: dict, facts: list, question: str = "", answer: str = "", worked: list | None = None) -> dict:
    """{must: [...], could: [...]} for one photograph. `must` stops a scene from being shown as finished."""
    must, could = [], []
    r = report or {}
    must += [f"it broke: {e}" for e in r.get("errors") or []]
    have, sums = known(facts, question, answer) | {round(float(n), 6) for n in r.get("measured") or [] if isinstance(n, (int, float))}, []
    for w in worked or []:
        if not isinstance(w, dict):
            continue
        got, why = work_out(w.get("sum"), have)
        val = next(iter(numbers(w.get("value"))), None)
        if got is None:
            must.append(f"{w.get('value')} = {w.get('sum')}: {why}")
        elif val is None or abs(got - val) > max(.51 if val >= 10 else .051, abs(got) * .006):
            must.append(f"{w.get('sum')} is {got:g}, and the picture says {w.get('value')}")
        else:
            sums.append(val)
    loose = {}
    for t in r.get("words") or []:
        for n in numbers(t) - have - set(sums):
            loose.setdefault(n, t)
    must += [f"the number {n:g} in “{t[:70]}” isn't in the facts: use a fact, or send the sum in worked_out" for n, t in list(loose.items())[:6]]
    if not r.get("title"):
        must.append("it has no headline: B.words({title: …})")
    elif len(r["title"]) > 64:
        could.append("the headline is long; say the finding in under 50 characters")
    if not any(w for w in (r.get("words") or []) if str(w).endswith("?")):
        could.append("give it a next question: B.words({ask: …?, button: …})")
    lit = r.get("light") or {}
    if lit:
        if lit.get("hi", 1) - lit.get("lo", 0) < .10:
            must.append("almost nothing can be seen: the picture is one flat tone. Check the shot, the light and that things are added to the scene")
        elif lit.get("mean", .5) < .07:
            must.append("it is too dark to read")
        elif lit.get("mean", .5) > .93:
            must.append("it is washed out")
    lost = [x for x in r.get("labels") or [] if x.get("hidden")]
    out = [x["text"] for x in lost if x["hidden"] == "not in view"]
    if [x for x in lost if x["hidden"] == "no room"]:
        could.append("no room for: " + ", ".join(x["text"] for x in lost if x["hidden"] == "no room")[:160] + ". Use fewer labels or shorter ones")
    if out:
        could.append(f"outside this shot: {', '.join(out)[:160]}. Put them in the shot's frame, or give the label shots: [names]")
    if r.get("labels") and len(lost) == len(r["labels"]):
        must.append("none of the labels can be seen")
    if not r.get("used") and not r.get("drawn"):
        must.append("say what is drawn: B.drawn('the room', 'the bowls')")
    return {"must": must, "could": could}
