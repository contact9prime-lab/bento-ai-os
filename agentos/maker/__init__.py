"""Documents, decks and spreadsheets, made by Bento and not by whatever the agent can improvise.

Measured before this existed (packaging/dev/outputs): asked for a Word proposal, the agent hired a
temporary "Word specialist", wrote a Python script against a library that happened to be installed,
took 163 seconds and then said nobody had looked at the pages. On a machine without that library
there was no document at all. Now the agent writes what the thing says, and this package lays it
out, checks it fits, works out every sum, saves a real .docx, .pptx or .xlsx (or a PDF of it), and
keeps what it was made from, so Chat shows the pages and a change starts from the last version.

- look.py     themes, and whether words fit
- canvas.py   one page as shapes, drawn as PowerPoint and as a web page
- deck.py     slides            - doc.py     documents and invoices
- sheet.py    spreadsheets      - formula.py formulas by name, worked out here
- page.py     one page the agent draws: a flyer, a poster, a menu
- charts.py   Office charts with their numbers, and the same as SVG
- office.py   the zips they are

No HTTP and no library. `make` is the one door; tools.py, the Stage's export and the CLI call it."""
from __future__ import annotations

import datetime
import hashlib
import json
import os
import re
import struct
from pathlib import Path

from . import canvas, charts, deck, doc, look, page, sheet

KINDS = {"document": ("docx", "pdf"), "deck": ("pptx", "pdf"), "sheet": ("xlsx", "pdf"), "page": ("pdf", "png")}
WORDS = {"docx": "Word", "pptx": "PowerPoint", "xlsx": "Excel", "pdf": "PDF", "png": "picture"}
FOLDER = "documents"
KEPT = 400                                       # descriptions kept, newest first
PIC_MAX = 12 * 1024 * 1024
CURRENCY = {"IN": "₹", "US": "$", "CA": "$", "AU": "$", "NZ": "$", "SG": "$", "GB": "£", "JP": "¥", "CN": "¥"}
EURO = {"AT", "BE", "CY", "DE", "EE", "ES", "FI", "FR", "GR", "HR", "IE", "IT", "LT", "LU", "LV", "MT", "NL", "PT", "SI", "SK"}

#: What every lead and specialist hears about files (stage.note and the persona carry it).
LINE = ("FILES PEOPLE KEEP. For a Word document, a PDF, a letter, a proposal, a report, an invoice or a quote call make_document; "
        "for slides or a pitch, make_deck; for a spreadsheet, a budget or a tracker, make_sheet; for one page with a design of its own (a flyer, a poster, an invitation, "
        "a menu, a certificate, a post), draw it and call make_page. Bento lays them out, checks that "
        "everything fits and works out the sums, so never write a script for one, never build one by hand and never hire somebody for it. "
        "You bring what it says: finished words, real numbers, and [Square brackets] only for what nobody told you. "
        "If the answer lists something to fix, fix it and call the tool again with the same file name.")


class MakeError(ValueError):
    """Said to the agent or the person as it is."""


def here(cfg: dict) -> dict:
    """The paper, the currency and today, as this machine's country writes them."""
    from .. import localeinfo
    try:
        c = (localeinfo.effective(cfg) or {}).get("country") or ""
    except Exception:                                             # noqa: BLE001
        c = ""
    d = datetime.date.today()
    day = f"{d.strftime('%B')} {d.day}, {d.year}" if c == "US" else f"{d.day} {d.strftime('%B %Y')}"
    return {"paper": "Letter" if c in ("US", "CA", "MX") else "A4", "currency": CURRENCY.get(c, "€" if c in EURO else "$" if not c else ""), "today": day, "country": c}


def slug(name: str) -> str:
    s = re.sub(r"\.(docx|pptx|xlsx|pdf|png)$", "", str(name or ""), flags=re.I)
    s = re.sub(r"[^\w]+", "-", s, flags=re.UNICODE).strip("-_")
    return s[:70].rstrip("-_") or "Untitled"


# ---------------------------------------------------------------- pictures

def pic_size(data: bytes) -> tuple[int, int]:
    """Width and height of a PNG or a JPEG, read from the file itself; (0, 0) for anything else."""
    from ..stagedoc import png_size
    if data[:1] == b"\x89":
        return png_size(data)
    if data[:2] != b"\xff\xd8":
        return 0, 0
    i = 2
    while i + 9 < len(data):
        if data[i] != 0xFF:
            i += 1
            continue
        m = data[i + 1]
        if m in (0xC0, 0xC1, 0xC2, 0xC3):
            h, w = struct.unpack(">HH", data[i + 5:i + 9])
            return w, h
        i += 2 if m in (0xFF, 0x01) or 0xD0 <= m <= 0xD9 else 2 + struct.unpack(">H", data[i + 2:i + 4])[0]
    return 0, 0


def pictures(names, read, said: list) -> dict:
    """The pictures asked for, through `read(name) -> bytes` (the caller's own rules on what may be read)."""
    out = {}
    for n in dict.fromkeys(x for x in names if x):
        try:
            data = read(n)
        except (OSError, ValueError) as e:
            said.append(f"the picture “{str(n)[-60:]}” wasn't used: {e}")
            continue
        size = pic_size(data or b"")
        if not data or not size[0] or len(data) > PIC_MAX:
            said.append(f"the picture “{str(n)[-60:]}” wasn't used: it has to be a PNG or a JPEG under 12 MB")
            continue
        out[n] = (data, size)
    return out


# ---------------------------------------------------------------- making one

class Made:
    """One thing made: its files' bytes, its page, and what to say about it."""

    def __init__(self, kind: str, title: str, thing, said: list, wrong: list, blanks: list, pages: int, words: str):
        self.kind, self.title, self.thing, self.said, self.wrong, self.blanks, self.pages, self.words = kind, title, thing, said, wrong, blanks, pages, words

    def file(self) -> bytes:
        return {"document": lambda: self.thing.docx(), "deck": lambda: self.thing.pptx(), "sheet": lambda: self.thing.xlsx()}[self.kind]()

    def html(self, strip: bool = False) -> str:
        """The page Chat shows and the PDF is printed from. Self-contained, no script but the one line that says it's drawn."""
        if self.kind == "page":
            return self.thing.doc()
        css = canvas.CSS + f"@page{{size:{deck.W}in {deck.H}in;margin:0}}@media screen{{.pg{{margin-bottom:14px}}}}" if self.kind == "deck" else self.thing.css()
        if strip and self.kind == "deck":                    # the small picture under an answer: the first slides in a row
            css += "body{display:flex;gap:18px}.pg{flex:none;margin:0!important}"
        return (f'<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">'
                f'<title>{canvas.h(self.title)}</title><style>{css}</style></head><body>{self.thing.html()}</body></html>')


def build(cfg: dict, kind: str, spec: dict, read=None) -> Made:
    """Lay one out. Raises MakeError, in a sentence, when there is nothing to make."""
    if kind not in KINDS:
        raise MakeError("that is made as a document, a deck, a spreadsheet or a page")
    h, said, read = here(cfg), [], read or (lambda n: b"")
    t = look.theme(spec.get("theme") or "", spec.get("accent") or "")
    if spec.get("theme") and str(spec["theme"]).lower() not in look.THEMES:
        said.append(f"there is no “{str(spec['theme'])[:30]}” theme, so it's {t['title']}. The themes: {', '.join(look.THEMES)}")
    title, by = str(spec.get("title") or "").strip()[:200], str(spec.get("by") or "").strip()[:120]
    date = spec.get("date")
    date = h["today"] if date is None else doc.day(date) if date else ""
    if kind == "deck":
        slides = deck.clean(spec.get("slides"), said)
        if not slides:
            raise MakeError("a deck needs slides: each with a kind and what it says")
        title = title or slides[0]["title"] or "Deck"
        d = deck.Deck(title, t, slides, pictures([s["image"] for s in slides], read, said), said, by, date, h["country"])
        n = len(d.pages)
        return Made(kind, title, d, said, [], _blanks(json.dumps(spec.get("slides"), ensure_ascii=False)), n, f"{n} slide{'s' * (n != 1)}")
    if kind == "document":
        style = str(spec.get("style") or "report").lower()
        if spec.get("invoice"):
            if not isinstance(spec["invoice"], dict):
                raise MakeError("an invoice needs from, to and items")
            inv = {"currency": h["currency"] or "$", **{k: v for k, v in spec["invoice"].items() if v not in (None, "")}}
            try:
                name, body = doc.invoice(inv, said)
            except ValueError as e:
                raise MakeError(str(e)) from None
            title = title or f"{name} {inv.get('number') or ''}".strip()
            body += doc.blocks(spec.get("body") or "", said)
        else:
            body = doc.blocks(spec.get("body") or "", said)
            if not body:
                raise MakeError("a document needs its words in `body`, as markdown")
            first = body[0]
            if first["k"] == "h" and (not title or doc.plain(first["t"]).strip().lower() == title.lower()):
                title, body = title or doc.plain(first["t"]), body[1:]         # the title said twice is said once
        d = doc.Doc(title, body, t, sub=str(spec.get("subtitle") or "")[:300], by=by, date=date, style=style if style in doc.STYLES else "report",
                    paper=spec.get("paper") if spec.get("paper") in doc.PAPER else h["paper"], pics=pictures([b["src"] for b in body if b["k"] == "image"], read, said))
        n = sum(len(str(b.get("t") or "").split()) + sum(len(str(x.get("t") or "").split()) for x in b.get("items") or [])
                + sum(len(str(c).split()) for r in b.get("rows") or [] for c in r) for b in body)
        return Made(kind, title or "Document", d, said, [], d.blanks(), 0, f"about {n} words")
    if kind == "page":
        try:
            p = page.Page(title or "Page", str(spec.get("html") or ""), spec.get("size") or "a4", read, said)
        except ValueError as e:
            raise MakeError(str(e)) from None
        return Made(kind, p.title, p, said, [], p.blanks(), 1, p.size)
    try:
        w = sheet.Workbook(title or "Spreadsheet", spec.get("sheets"), t, said, by=by, date=date, currency=str(spec.get("currency") or h["currency"] or "$")[:4])
    except ValueError as e:
        raise MakeError(str(e)) from None
    n, f = len(w.sheets), sum(1 for v in w.book.cells.values() if isinstance(v, str) and v.startswith("="))
    return Made(kind, title or w.sheets[0].title or "Spreadsheet", w, said, w.wrong, [], n,
                f"{n} sheet{'s' * (n != 1)}, {f} formula{'s' * (f != 1)} worked out")


def _blanks(text: str) -> list[str]:
    return [b for b in dict.fromkeys(m.group(0) for m in doc.BLANK.finditer(text)) if '"' not in b and ", " not in b][:12]


# ---------------------------------------------------------------- what it was made from

def _key(path) -> str:
    return hashlib.sha256(os.path.realpath(str(path)).encode()).hexdigest()[:24]


def keep(home: Path, path: Path, kind: str, spec: dict, data: bytes, conv: str = "") -> None:
    """The description a file was made from, in the account's own home, so it can be shown and changed later."""
    d = Path(home) / "made"
    d.mkdir(mode=0o700, parents=True, exist_ok=True)
    f = d / f"{_key(path)}.json"
    f.write_text(json.dumps({"kind": kind, "path": str(path), "sha": hashlib.sha256(data).hexdigest(), "conv": conv, "spec": spec}, ensure_ascii=False))
    f.chmod(0o600)
    old = sorted(d.glob("*.json"), key=lambda p: p.stat().st_mtime, reverse=True)[KEPT:]
    for x in old:
        x.unlink(missing_ok=True)


def kept(home: Path, path) -> dict | None:
    """What this file was made from: {kind, spec, path, edited}. `edited` when somebody changed the file since."""
    try:
        row = json.loads((Path(home) / "made" / f"{_key(path)}.json").read_text())
        row["edited"] = hashlib.sha256(Path(row["path"]).read_bytes()).hexdigest() != row["sha"]
        return row
    except (OSError, ValueError, KeyError):
        return None


def lately(home: Path, conv: str, since: float) -> list[Path]:
    """The files made in one chat since a moment: what the end of its answer shows."""
    out = []
    for f in sorted((Path(home) / "made").glob("*.json"), key=lambda p: p.stat().st_mtime):
        if f.stat().st_mtime >= since:
            try:
                row = json.loads(f.read_text())
            except (OSError, ValueError):
                continue
            if conv and row.get("conv") == conv and Path(row["path"]).is_file():
                out.append(Path(row["path"]))
    return out


def kept_for(home: Path, convs: set) -> list[tuple[str, Path]]:
    """(what it was made for, the file) for each of these chats and runs, while the file is there."""
    out = []
    for f in (Path(home) / "made").glob("*.json"):
        try:
            row = json.loads(f.read_text())
        except (OSError, ValueError):
            continue
        if row.get("conv") in convs and Path(row["path"]).is_file():
            out.append((row["conv"], Path(row["path"])))
    return out


def place(home: Path, folder: Path, name: str, ext: str) -> Path:
    """Where it is saved: over the last version Bento made under this name, and never over anybody's own file."""
    p = folder / f"{name}.{ext}"
    n = 1
    while p.exists() or p.is_symlink():
        row = None if p.is_symlink() else kept(home, p)
        if row and not row["edited"]:
            return p
        n += 1
        p = folder / f"{name}-{n}.{ext}"
    return p


async def produce(made: Made, ext: str, cfg: dict) -> bytes:
    """One file's bytes; b'' when it takes a browser and this machine has none."""
    import asyncio
    if made.kind == "page":
        return (await made.thing.draw(cfg)).get(ext) or b""
    return await pdf(made, cfg) if ext == "pdf" else await asyncio.to_thread(made.file)


async def pdf(made: Made, cfg: dict) -> bytes:
    """Printed by this machine's browser; b'' when it has none."""
    from .. import bpdoc
    markup = made.html().replace("</body>", "<script>window.BP_DOC_DONE=true</script></body>")
    foot = ""
    if made.kind == "document" and made.thing.style != "letter":
        t = made.thing.t
        foot = (f'<div style="width:100%;font:8px Arial,sans-serif;color:#{t["soft"]};padding:0 {doc.MX}in;display:flex;justify-content:space-between">'
                f'<span>{canvas.h(made.title)}</span><span class="pageNumber"></span></div>')
    return await bpdoc.pdf(markup, cfg, footer=foot)


def formats(kind: str, asked) -> list[str]:
    """What to save: the one asked for, or both."""
    ok = KINDS[kind]
    raw = asked if isinstance(asked, list) else [asked] if asked else ["both"] if kind == "page" else [ok[0]]
    names = {"word": "docx", "doc": "docx", "powerpoint": "pptx", "ppt": "pptx", "slides": "pptx", "excel": "xlsx", "xls": "xlsx", "image": "png", "picture": "png"}
    out = []
    for r in raw:
        f = str(r).lower().strip(". ")
        for x in ok if f == "both" else (names.get(f, f),):
            if x not in ok:
                raise MakeError(f"a {kind} is saved as {' or '.join(ok)}, not {x[:20]}")
            if x not in out:
                out.append(x)
    return out


def report(made: Made, saved: list[Path], missed: str = "") -> str:
    """What the agent is told: where it is, what was checked, and what is still wrong."""
    out = [f"[saved · {WORDS[p.suffix[1:]]}, {made.words}] {p}" for p in saved]
    if missed:
        out.append(missed)
    if made.wrong:
        out.append("THESE FORMULAS DON'T WORK. Fix them and call make_sheet again with the same file_name:\n" + "\n".join(f"- {x}" for x in made.wrong[:12]))
    if made.said:
        out.append("Fix these and make it again with the same file_name, or tell the person:\n" + "\n".join(f"- {x}" for x in made.said[:12]))
    if made.blanks:
        out.append("Still to be filled in, marked in the file: " + ", ".join(made.blanks[:16]) + ". Say so in your reply.")
    if not made.wrong and not made.said:
        out.append({"deck": "Checked: every slide fits.", "document": "Checked: the pages are laid out and any sums are worked out.", "sheet": "Checked: every formula works.", "page": "Checked: all its words are on the paper. If you can open pictures, look at the PNG once and fix what looks wrong before you answer."}[made.kind])
    out.append("Name the path in your reply, exactly as written: that is how the person gets the file. Its pages are shown under your answer, so don't describe the layout; "
               "say in a sentence or two what it is and what they should check.")
    return "\n".join(out)


__all__ = ["KINDS", "LINE", "MakeError", "Made", "build", "formats", "here", "keep", "kept", "place", "pdf", "report", "slug", "charts"]
