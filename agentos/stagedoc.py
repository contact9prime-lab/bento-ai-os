"""A story from the Stage as a file: PowerPoint, Word or PDF.

Asked for as "have word documents, pdf and ppt in the stage". A story could be kept, photographed for a
phone and filmed, and a blueprint could be printed, but an answer could not leave as the file people pass
on: a deck, a document. Three rules:

- **Made from the scenes, by the same maker as every other file** (maker/story.py): numbers, charts, tables,
  steps, timelines and maps are real slides and real tables. Pasted in as the phone's pictures they were
  dark cards on white paper with their sentences cut, under the whole request as a title.
- **What only a picture can show is the picture a phone gets** (a film, a model, a photograph, a blueprint's
  drawing), one per `stage.still_items` view. With no browser here the file carries the words and says so.
- **A story with a blueprint keeps its own deck** (stagedeck.py): its facts, its drawing, a slide for every
  part that has more to say, and a tall drawing in overlapping bands by the format's own crop.

Kept free of HTTP. `make` is the one door: the route, the agent's tool and `bento stage export` call it.
"""
from __future__ import annotations

import asyncio
import datetime
import io
import json
import math
import re
import struct
import unicodedata
import zipfile
from pathlib import Path
from xml.sax.saxutils import escape as _x

FORMATS = {
    "pptx": ("PowerPoint", "application/vnd.openxmlformats-officedocument.presentationml.presentation"),
    "docx": ("Word", "application/vnd.openxmlformats-officedocument.wordprocessingml.document"),
    "pdf": ("PDF", "application/pdf"),
}
ALIASES = {"ppt": "pptx", "powerpoint": "pptx", "slides": "pptx", "deck": "pptx", "presentation": "pptx",
           "word": "docx", "doc": "docx", "document": "docx"}
MAX_LINES = 14            # lines of words beside one picture
LINE_CHARS = 220
BAND = 1.15               # a band of a tall picture is at most this many times as tall as it is wide
OVERLAP = .06             # and shares this much with the band before, so no row is cut in two unseen
_BAD = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f￾￿]")   # not allowed in XML at all


def fmt_of(word: str) -> str:
    """'ppt', 'Word', '.pdf' → the format's own name; a ValueError names the choices."""
    w = str(word or "").strip().lower().lstrip(".")
    w = ALIASES.get(w, w)
    if w not in FORMATS:
        raise ValueError("a story is saved as pptx (PowerPoint), docx (Word) or pdf")
    return w


def e(v) -> str:
    return _x(_BAD.sub("", str(v if v is not None else "")), {'"': "&quot;"})


def png_size(data: bytes) -> tuple[int, int]:
    """Width and height from a PNG's own header; (0, 0) when it is not one."""
    if len(data) < 24 or data[:8] != b"\x89PNG\r\n\x1a\n" or data[12:16] != b"IHDR":
        return 0, 0
    return struct.unpack(">II", data[16:24])


def bands(w: int, h: int, most: float = BAND) -> list[tuple[float, float]]:
    """A picture as (top, bottom) fractions: one band when it fits, overlapping bands when it is tall."""
    if not w or not h or h / w <= most * 1.3:               # a little over is fitted whole, not cut for a sliver
        return [(0.0, 1.0)]
    part = most * w / h                                   # one band, as a fraction of the height
    n = max(2, math.ceil((1 - part * OVERLAP) / (part * (1 - OVERLAP)) - 1e-9))
    step = (1 - part) / (n - 1)
    return [(round(i * step, 5), round(min(1.0, i * step + part), 5)) for i in range(n)]


def slug(title: str) -> str:
    plain = unicodedata.normalize("NFKD", title or "story").encode("ascii", "ignore").decode()     # café is cafe, not caf-
    return re.sub(r"[^a-z0-9]+", "-", plain.lower().replace("'", "")).strip("-")[:48] or "story"


def _lines(text: str, *titles: str) -> list[str]:
    """A caption as lines for a page: without the phone's "2/8", the title it already has, or its source."""
    out = []
    for ln in str(text or "").splitlines():
        ln = re.sub(r"^\s*(?:▶\s*)?(?:\d+/\d+ · )?", "", ln).strip()
        if not ln or ln in titles or ln in out or re.match(r"(?i)^(source:|illustrative\b)", ln):
            continue
        out.append(ln[:LINE_CHARS])
    return out[:MAX_LINES]


def _view_name(sc: dict, view) -> str:
    title = sc.get("title") or sc.get("subject") or sc.get("kind") or "Scene"
    if not view or sc.get("kind") != "blueprint":
        return title
    subject = sc.get("subject") or title
    if view["mode"] == "model":
        return f"{subject}: built in 3D"
    if view["mode"] == "look":
        return f"{subject}: the drawing"
    if view["mode"] == "flows":
        return f"{subject}: how it works"
    if view["path"]:
        from . import stage
        name = {p["id"]: p["name"] for p, _ in stage.bp_walk(sc.get("parts") or [])}
        return f"{subject}: {name.get(view['path'][-1], 'a part')}"
    return f"{subject}: the parts"


def _source(sc: dict) -> str:
    if sc.get("source"):
        return f"Source: {sc['source']}"
    return "Illustrative: these numbers were not measured" if sc.get("illustrative") else ""


async def gather(store, cfg: dict, conversation_id: str, answer_to: str, agent: str = "") -> dict:
    """The story as pages: a title, the picture a phone would get, its words and its source."""
    from . import stage, stagestill
    rows = stage.story(store, conversation_id, answer_to)
    scenes = [r["scene"] for r in rows]
    if not scenes:
        raise KeyError("no story")
    if all(sc.get("kind") == "big" for sc in scenes):
        raise ValueError("a BIG picture can't be saved as a file yet. For a deck or a document, ask for the same answer as charts and tables.")
    scenes = [sc for sc in scenes if sc.get("kind") != "big"]
    question = stage.question_of(store, answer_to) if answer_to else ""
    items = stage.still_items(scenes)
    pngs = []
    try:
        pngs = await stagestill.render(
            stage.report_html(store, conversation_id, answer_to, agent=agent, still=True), cfg)
    except Exception:
        pngs = []
    drawn = len(pngs) == len(items)
    pages = []
    which = {id(sc): k for k, sc in enumerate(scenes)}
    for i, (sc, view) in enumerate(items):
        title = _view_name(sc, view)
        if drawn:
            words = _lines(stage.still_caption_for(sc, view, i, len(items)), title, sc.get('title') or '', sc.get('subject') or '')
            if sc.get("say") and sc["say"] not in words:
                words.append(str(sc["say"])[:LINE_CHARS])
        else:
            words = _lines(stage.text(sc), title, sc.get('title') or '') if not view or not view.get("path") else []
            if view and view.get("path"):
                continue                                   # with no picture, a part's sheet says nothing new
        png = pngs[i] if drawn else b""
        w, h = png_size(png)
        pages.append({"title": title, "png": png if w else b"", "w": w, "h": h, "words": words,
                      "source": _source(sc), "kind": sc.get("kind") or "", "scene": which.get(id(sc), -1),
                      "mode": (view or {}).get("mode") or "", "path": list((view or {}).get("path") or [])})
        if sc.get("kind") == "video" and sc.get("video"):
            pages[-1]["words"].append(f"https://www.youtube.com/watch?v={sc['video']}")
    title = scenes[0].get("subject") or scenes[0].get("title") or "Story"
    if len(scenes) > 1 and question:
        title = question
    return {"title": str(title)[:160], "question": str(question or "")[:400], "agent": agent or "",
            "date": datetime.date.today().isoformat(), "pages": pages, "drawn": drawn, "scenes": scenes}


# ---------------------------------------------------------------- the zip both formats are

def _zip(parts: dict) -> bytes:
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
        for name, data in parts.items():
            info = zipfile.ZipInfo(name, date_time=(2026, 1, 1, 0, 0, 0))
            info.compress_type = zipfile.ZIP_STORED if name.endswith(".png") else zipfile.ZIP_DEFLATED
            z.writestr(info, data if isinstance(data, bytes) else data.encode("utf-8"))
    return buf.getvalue()


HEAD = '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n'
REL = "http://schemas.openxmlformats.org/officeDocument/2006/relationships"
PKG_REL = "http://schemas.openxmlformats.org/package/2006/relationships"
A_NS = "http://schemas.openxmlformats.org/drawingml/2006/main"


def _rels(rows: list[tuple[str, str, str]]) -> str:
    return (HEAD + f'<Relationships xmlns="{PKG_REL}">'
            + "".join(f'<Relationship Id="{i}" Type="{REL}/{t}" Target="{e(tg)}"'
                      + (' TargetMode="External"' if t == "hyperlink" else "") + "/>" for i, t, tg in rows)
            + "</Relationships>")


def _core(doc: dict) -> str:
    stamp = doc["date"] + "T00:00:00Z"
    return (HEAD + '<cp:coreProperties xmlns:cp="http://schemas.openxmlformats.org/package/2006/metadata/'
            'core-properties" xmlns:dc="http://purl.org/dc/elements/1.1/" xmlns:dcterms="http://purl.org/dc/terms/" '
            'xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance">'
            f'<dc:title>{e(doc["title"])}</dc:title><dc:creator>{e(doc["agent"] or "Bento Box AI")}</dc:creator>'
            f'<dcterms:created xsi:type="dcterms:W3CDTF">{stamp}</dcterms:created>'
            f'<dcterms:modified xsi:type="dcterms:W3CDTF">{stamp}</dcterms:modified></cp:coreProperties>')


def _crop(top: float, bottom: float) -> str:
    if top <= 0 and bottom >= 1:
        return ""
    return f'<a:srcRect t="{round(top * 100000)}" b="{round((1 - bottom) * 100000)}"/>'


def _byline(doc: dict) -> str:
    return " · ".join(x for x in (doc["agent"], doc["date"], "Bento Box AI") if x)


# ---------------------------------------------------------------- PowerPoint

EMU = 914400
SLIDE_W, SLIDE_H = 12192000, 6858000            # 13.333 x 7.5 in, 16:9
INK, PALE, GOLD, NIGHT = "F4EAD6", "A9B8CC", "FFD98A", "0F1724"

_THEME = (HEAD + f'<a:theme xmlns:a="{A_NS}" name="Bento"><a:themeElements><a:clrScheme name="Bento">'
          '<a:dk1><a:srgbClr val="0F1724"/></a:dk1><a:lt1><a:srgbClr val="F4EAD6"/></a:lt1>'
          '<a:dk2><a:srgbClr val="1C2A40"/></a:dk2><a:lt2><a:srgbClr val="A9B8CC"/></a:lt2>'
          '<a:accent1><a:srgbClr val="FFD98A"/></a:accent1><a:accent2><a:srgbClr val="6FB7E9"/></a:accent2>'
          '<a:accent3><a:srgbClr val="8FD19E"/></a:accent3><a:accent4><a:srgbClr val="E9886F"/></a:accent4>'
          '<a:accent5><a:srgbClr val="B79CE9"/></a:accent5><a:accent6><a:srgbClr val="E9C46F"/></a:accent6>'
          '<a:hlink><a:srgbClr val="6FB7E9"/></a:hlink><a:folHlink><a:srgbClr val="B79CE9"/></a:folHlink>'
          '</a:clrScheme><a:fontScheme name="Bento"><a:majorFont><a:latin typeface="Calibri"/><a:ea typeface=""/>'
          '<a:cs typeface=""/></a:majorFont><a:minorFont><a:latin typeface="Calibri"/><a:ea typeface=""/>'
          '<a:cs typeface=""/></a:minorFont></a:fontScheme><a:fmtScheme name="Bento"><a:fillStyleLst>'
          + '<a:solidFill><a:schemeClr val="phClr"/></a:solidFill>' * 3 + '</a:fillStyleLst><a:lnStyleLst>'
          + '<a:ln w="9525"><a:solidFill><a:schemeClr val="phClr"/></a:solidFill></a:ln>' * 3
          + '</a:lnStyleLst><a:effectStyleLst>' + '<a:effectStyle><a:effectLst/></a:effectStyle>' * 3
          + '</a:effectStyleLst><a:bgFillStyleLst>' + '<a:solidFill><a:schemeClr val="phClr"/></a:solidFill>' * 3
          + '</a:bgFillStyleLst></a:fmtScheme></a:themeElements></a:theme>')

_P_NS = (f'xmlns:a="{A_NS}" xmlns:r="{REL}" '
         'xmlns:p="http://schemas.openxmlformats.org/presentationml/2006/main"')
_TREE = ('<p:nvGrpSpPr><p:cNvPr id="1" name=""/><p:cNvGrpSpPr/><p:nvPr/></p:nvGrpSpPr><p:grpSpPr><a:xfrm>'
         '<a:off x="0" y="0"/><a:ext cx="0" cy="0"/><a:chOff x="0" y="0"/><a:chExt cx="0" cy="0"/></a:xfrm></p:grpSpPr>')
_CLR = ('<p:clrMap bg1="dk1" tx1="lt1" bg2="dk2" tx2="lt2" accent1="accent1" accent2="accent2" accent3="accent3" '
        'accent4="accent4" accent5="accent5" accent6="accent6" hlink="hlink" folHlink="folHlink"/>')
_BG = (f'<p:bg><p:bgPr><a:solidFill><a:srgbClr val="{NIGHT}"/></a:solidFill><a:effectLst/></p:bgPr></p:bg>')


def _box(n: int, x: int, y: int, w: int, h: int, paras: list[tuple[str, int, str, bool]], anchor: str = "t") -> str:
    """A text box: paras are (text, size in points, colour, bold)."""
    body = "".join(
        f'<a:p><a:pPr><a:spcAft><a:spcPts val="{round(sz * 45)}"/></a:spcAft></a:pPr><a:r>'
        f'<a:rPr lang="en-US" sz="{sz * 100}" b="{1 if bold else 0}" dirty="0"><a:solidFill><a:srgbClr val="{col}"/>'
        f'</a:solidFill></a:rPr><a:t>{e(text)}</a:t></a:r></a:p>' for text, sz, col, bold in paras) or "<a:p/>"
    return (f'<p:sp><p:nvSpPr><p:cNvPr id="{n}" name="Text {n}"/><p:cNvSpPr txBox="1"/><p:nvPr/></p:nvSpPr><p:spPr>'
            f'<a:xfrm><a:off x="{x}" y="{y}"/><a:ext cx="{w}" cy="{h}"/></a:xfrm><a:prstGeom prst="rect"><a:avLst/>'
            f'</a:prstGeom><a:noFill/></p:spPr><p:txBody><a:bodyPr wrap="square" lIns="0" tIns="0" rIns="0" bIns="0" '
            f'anchor="{anchor}"><a:normAutofit/></a:bodyPr><a:lstStyle/>{body}</p:txBody></p:sp>')


def _pic(n: int, rid: str, x: int, y: int, w: int, h: int, top: float, bottom: float, name: str) -> str:
    return (f'<p:pic><p:nvPicPr><p:cNvPr id="{n}" name="Picture {n}" descr="{e(name)}"/><p:cNvPicPr>'
            '<a:picLocks noChangeAspect="1"/></p:cNvPicPr><p:nvPr/></p:nvPicPr><p:blipFill>'
            f'<a:blip r:embed="{rid}"/>{_crop(top, bottom)}<a:stretch><a:fillRect/></a:stretch></p:blipFill><p:spPr>'
            f'<a:xfrm><a:off x="{x}" y="{y}"/><a:ext cx="{w}" cy="{h}"/></a:xfrm><a:prstGeom prst="rect"><a:avLst/>'
            '</a:prstGeom></p:spPr></p:pic>')


def _slide(shapes: str) -> str:
    return (HEAD + f'<p:sld {_P_NS}><p:cSld>{_BG}<p:spTree>{_TREE}{shapes}</p:spTree></p:cSld>'
            '<p:clrMapOvr><a:masterClrMapping/></p:clrMapOvr></p:sld>')


def pptx(doc: dict) -> bytes:
    """A story with a blueprint, built slide by slide from its data (stagedeck.py): its facts, its drawing, every part."""
    from . import stagedeck
    return stagedeck.build(doc)


# ---------------------------------------------------------------- the one door

async def make(store, cfg: dict, conversation_id: str, answer_to: str, fmt: str, agent: str = "") -> tuple[bytes, str, dict]:
    """(the file's bytes, its name, the story it was made from). KeyError when there is no story;
    RuntimeError, in a sentence, when a PDF was asked for and this machine has no browser to print it."""
    from . import maker
    from .maker import story
    fmt = fmt_of(fmt)
    doc = await gather(store, cfg, conversation_id, answer_to, agent)
    doc["title"] = story.title(doc)                  # a name for the file, never the whole request
    name = f"{slug(doc['title'])}.{fmt}"
    blueprint = any(s.get("kind") == "blueprint" for s in doc["scenes"])
    if fmt == "pptx" and blueprint:                  # a blueprint keeps its own sheet, part by part (stagedeck.py)
        return await asyncio.to_thread(pptx, doc), name, doc
    made = await asyncio.to_thread(remake, cfg, doc, "deck" if fmt == "pptx" else "document")
    if fmt != "pdf":
        return await asyncio.to_thread(made.file), name, doc
    data = await maker.pdf(made, cfg)
    if not data:
        raise RuntimeError("this machine has no browser to print a PDF with; save it as Word or PowerPoint instead")
    return data, name, doc


def remake(cfg: dict, doc: dict, kind: str):
    """The story made into slides or pages from its own numbers and words (maker/story.py)."""
    from . import maker
    from .maker import story
    said = "" if doc["drawn"] or not any(s.get("kind") in story.PICTURED for s in doc["scenes"]) \
        else "This machine had no browser to draw the pictures with, so they are given in words."
    spec = {"title": doc["title"], "by": doc["agent"], "date": doc["date"]}
    if kind == "deck":
        spec["slides"], pics = story.slides(doc)
        if said:
            spec["slides"].append({"kind": "statement", "title": said})
    else:
        spec["body"], pics = story.body(doc)
        if said:
            spec["body"] += "\n\n*" + said + "*"
    return maker.build(cfg, kind, spec, lambda n: pics.get(n, b""))


async def to_file(store, cfg: dict, conversation_id: str, answer_to: str, fmt: str, folder, agent: str = "") -> Path:
    """The file written under `folder`/stage, where the chat's file chips and a phone's send_files find it."""
    data, name, _doc = await make(store, cfg, conversation_id, answer_to, fmt, agent)
    d = Path(folder) / "stage"
    if d.is_symlink():                       # save_report's lesson: a planted link wrote into another folder
        raise RuntimeError("the stage folder is a link, so nothing was saved there")
    d.mkdir(parents=True, exist_ok=True)
    p = d / name
    p.write_bytes(data)
    return p


def newest(store, conversation_id: str) -> str:
    """The question (message id) of the newest story a chat showed; KeyError when it showed none. Asked "send
    it as a deck", the person's last message is that request, which has no scenes of its own."""
    from . import stage
    told = [st for st in stage.stories(store, conversation_id) if st.get("scenes")]
    if not told:
        raise KeyError("no story")
    return max(told, key=lambda st: max(r["created_at"] for r in st["scenes"]))["answer_to"]


def describe(doc: dict, fmt: str) -> str:
    n = len(doc["pages"])
    return (f"{FORMATS[fmt][0]}, {n} scene{'s' if n != 1 else ''}"
            + ("" if doc["drawn"] else ", in words only (no browser here to draw the pictures)"))


__all__ = ["FORMATS", "fmt_of", "gather", "pptx", "make", "remake", "to_file", "bands", "png_size", "describe"]
_ = json   # kept for callers that read a scene row beside this module
