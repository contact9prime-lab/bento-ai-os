"""The words inside a Word document, a spreadsheet or a deck, as plain text.

Found by a real run: a mission was sent to compare the companies in a spreadsheet Bento itself had made, and the only tool that
reads files gave its agents the bytes of a zip. They asked for the ability to run code, nobody was there, and the mission came
back unfinished. These files are zips of XML, so the standard library is enough (maker/office.py writes them the same way).

The file is somebody else's bytes: a part that declares its own entities is refused, each part and all of them together have a
ceiling before anything is unpacked, and nothing is ever written to disk. No macros, no links followed, no pictures.
"""
from __future__ import annotations

import datetime as dt
import io
import re
import zipfile
from xml.etree import ElementTree as ET

#: What is read, by what the file is called.
KINDS = (".xlsx", ".docx", ".pptx")
#: The largest file read, one part of it unpacked, and all of it.
MAX_FILE, PART, WHOLE = 20_000_000, 12_000_000, 40_000_000
ROWS, COLS = 5000, 60
#: Excel's own number formats that are a day or a time.
_DAYS = {*range(14, 23), 45, 46, 47}


class Unreadable(ValueError):
    """Said to whoever asked, in a sentence."""


def is_one(name: str) -> bool:
    return str(name or "").lower().endswith(KINDS)


def _tag(e) -> str:
    return e.tag.rsplit("}", 1)[-1]


class _Zip:
    def __init__(self, data: bytes):
        try:
            self.z = zipfile.ZipFile(io.BytesIO(data))
        except (zipfile.BadZipFile, ValueError, OSError):
            raise Unreadable("it isn't a file of that kind, or it is damaged or has a password") from None
        self.left = WHOLE

    def names(self) -> list[str]:
        return self.z.namelist()

    def xml(self, name: str):
        try:
            info = self.z.getinfo(name)
        except KeyError:
            return None
        if info.file_size > min(PART, self.left):
            raise Unreadable("it is too large to read whole")
        try:
            with self.z.open(info) as f:
                data = f.read(min(PART, self.left) + 1)
        except (zipfile.BadZipFile, RuntimeError, OSError, EOFError, NotImplementedError):
            raise Unreadable("it is damaged or has a password") from None
        self.left -= len(data)
        if self.left < 0 or len(data) > PART:
            raise Unreadable("it is too large to read whole")
        if b"<!DOCTYPE" in data[:4096] or b"<!ENTITY" in data:
            raise Unreadable("it holds something no ordinary document has")
        try:
            return ET.fromstring(data)
        except ET.ParseError:
            raise Unreadable("it is damaged") from None


def _rels(z: _Zip, name: str) -> dict:
    r = z.xml(name)
    return {} if r is None else {x.get("Id") or "": x.get("Target") or "" for x in r if _tag(x) == "Relationship"}


def _num(text: str, day: bool) -> str:
    try:
        n = float(text)
    except ValueError:
        return text
    if day and 0 < n < 2_958_466:
        at = dt.datetime(1899, 12, 30) + dt.timedelta(days=n)
        return at.strftime("%Y-%m-%d") if n == int(n) else at.strftime("%Y-%m-%d %H:%M")
    return str(int(n)) if n == int(n) and abs(n) < 1e15 else f"{n:.10g}"


def _sheets(z: _Zip) -> str:
    book, rels = z.xml("xl/workbook.xml"), _rels(z, "xl/_rels/workbook.xml.rels")
    if book is None:
        raise Unreadable("it has no sheets")
    shared = z.xml("xl/sharedStrings.xml")
    words = [] if shared is None else ["".join(t.text or "" for t in si.iter() if _tag(t) == "t") for si in shared if _tag(si) == "si"]
    styles, days = z.xml("xl/styles.xml"), []
    if styles is not None:
        own = {f.get("numFmtId"): f.get("formatCode") or "" for f in styles.iter() if _tag(f) == "numFmt"}
        for xfs in (e for e in styles if _tag(e) == "cellXfs"):
            for xf in xfs:
                i = xf.get("numFmtId") or "0"
                code = re.sub(r'"[^"]*"|\[[^\]]*\]|\\.', "", own.get(i, "")).lower()
                days.append((i.isdigit() and int(i) in _DAYS) or bool(re.search(r"[yd]|h+:", code)))
    out = []
    for s in (e for e in book.iter() if _tag(e) == "sheet"):
        rid = next((v for k, v in s.attrib.items() if k.endswith("}id")), "")
        at = rels.get(rid, "").lstrip("/")
        x = z.xml(at if at.startswith("xl/") else "xl/" + at) if at else None
        if x is None:
            continue
        lines, more = [], 0
        for row in (e for e in x.iter() if _tag(e) == "row"):
            if len(lines) >= ROWS:
                more += 1
                continue
            cells: dict[int, str] = {}
            for c in (e for e in row if _tag(e) == "c"):
                col = 0
                for ch in re.match(r"[A-Z]*", c.get("r") or "").group(0)[:3]:
                    col = col * 26 + ord(ch) - 64
                col = (col or len(cells) + 1) - 1
                kind, v = c.get("t") or "n", next((e.text or "" for e in c if _tag(e) == "v"), "")
                if kind == "s":
                    v = words[int(v)] if v.isdigit() and int(v) < len(words) else ""
                elif kind == "inlineStr":
                    v = "".join(t.text or "" for t in c.iter() if _tag(t) == "t")
                elif kind == "b":
                    v = "yes" if v == "1" else "no"
                elif kind == "n" and v:
                    st = c.get("s") or ""
                    v = _num(v, st.isdigit() and int(st) < len(days) and days[int(st)])
                if v and col < COLS:
                    cells[col] = " ".join(v.split())
            if cells:
                lines.append(" | ".join(cells.get(i, "") for i in range(max(cells) + 1)))
        out.append(f"## Sheet: {s.get('name') or 'Sheet'}\n" + ("\n".join(lines) or "(empty)") + (f"\n({more} more rows)" if more else ""))
    return "\n\n".join(out)


def _para(p) -> str:
    return "".join("\t" if _tag(t) == "tab" else "\n" if _tag(t) in ("br", "cr") else t.text or "" for t in p.iter() if _tag(t) in ("t", "tab", "br", "cr"))


def _blocks(e, out: list[str]) -> None:
    for x in e:
        t = _tag(x)
        if t == "p":
            style = next((s.get(k) or "" for s in x.iter() if _tag(s) == "pStyle" for k in s.attrib if k.endswith("}val")), "")
            line, h = _para(x).strip(), re.match(r"(?i)heading\s*(\d)", style)
            if line:
                out.append(("#" * min(6, int(h.group(1))) + " " if h else "# " if style.lower() == "title" else "") + line)
        elif t == "tbl":
            for r in (r for r in x if _tag(r) == "tr"):
                out.append(" | ".join(" ".join(" ".join(_para(p).split()) for p in c.iter() if _tag(p) == "p").strip() for c in r if _tag(c) == "tc"))
        elif t in ("sdt", "sdtContent", "body", "ins", "smartTag"):
            _blocks(x, out)


def _document(z: _Zip) -> str:
    d = z.xml("word/document.xml")
    if d is None:
        raise Unreadable("it has no pages")
    out: list[str] = []
    _blocks(d, out)
    return "\n".join(out)


def _slides(z: _Zip) -> str:
    deck, rels = z.xml("ppt/presentation.xml"), _rels(z, "ppt/_rels/presentation.xml.rels")
    order = [] if deck is None else ["ppt/" + rels.get(next((v for k, v in s.attrib.items() if k.endswith("}id")), ""), "").lstrip("/").removeprefix("ppt/") for s in deck.iter() if _tag(s) == "sldId"]
    out = []
    for n, name in enumerate([x for x in order if x != "ppt/"], 1):
        s = z.xml(name)
        if s is None:
            continue
        said = [x for x in (" ".join(_para(p).split()) for p in s.iter() if _tag(p) == "p") if x]
        note = next((r for r in _rels(z, name.replace("slides/", "slides/_rels/") + ".rels").values() if "notesSlide" in r), "")
        ns = z.xml("ppt/" + note.replace("../", "").lstrip("/").removeprefix("ppt/")) if note else None
        notes = [] if ns is None else [x for x in (" ".join(_para(p).split()) for p in ns.iter() if _tag(p) == "p") if x and not x.isdigit()]
        out.append(f"## Slide {n}\n" + "\n".join(said) + ("\nNotes: " + " ".join(notes) if notes else ""))
    if not out:
        raise Unreadable("it has no slides")
    return "\n\n".join(out)


def text(name: str, data: bytes) -> str:
    """What the file says. Raises Unreadable with why not."""
    if len(data) > MAX_FILE:
        raise Unreadable("it is too large to read whole")
    z, n = _Zip(data), name.lower()
    return (_sheets(z) if n.endswith(".xlsx") else _document(z) if n.endswith(".docx") else _slides(z)).strip() or "(nothing written in it)"
