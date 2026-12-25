"""Documents: the agent writes the words, this file gives them a page.

The body is markdown, the one thing every model writes well: headings, paragraphs, lists, tables,
quotes, and three blocks of ours (```chart, ```facts, ```sign). It is read once into blocks, and the
blocks are drawn twice: Word's own styles, lists, tables and charts in a .docx, and a printed page in
HTML, which is the preview and, through the browser, the PDF. An invoice is a kind of its own, because
its sums must be right: they are worked out here, never by the agent."""
from __future__ import annotations

import base64
import datetime
import json
import re

from .. import stagedoc as D
from . import canvas, charts, look, office

EMU = D.EMU
KEEP = 14                                       # rows of a table kept on one page
STYLES = ("report", "letter", "plain")
PAPER = {"A4": (8.27, 11.69), "Letter": (8.5, 11.0)}
MX, MT, MB = .95, .95, .9                       # margins in inches
BLANK = re.compile(r"\[(?!\s?\])(?=[^\]\n]*[A-Za-z])([^\]\n]{2,90})\](?!\()")       # [Your name], not [x](link)
_INLINE = re.compile(r"(\*\*(?=\S)(.+?)(?<=\S)\*\*|__(?=\S)(.+?)(?<=\S)__|(?<![\w*])\*(?=\S)([^*\n]+?)(?<=\S)\*(?![\w*])|(?<!\w)_(?=\S)([^_\n]+?)(?<=\S)_(?!\w)"
                     r"|`([^`\n]+)`|\[([^\]\n]+)\]\((https?://[^\s)]+|mailto:[^\s)]+)\)|\[(?!\s?\])(?=[^\]\n]*[A-Za-z])([^\]\n]{2,48})\])")


def runs(text: str, bold=False, ital=False) -> list[dict]:
    """A line as runs: bold, italic, code, a link, or a blank somebody still has to fill in."""
    out, at = [], 0
    text = str(text)

    def add(s, **k):
        if s:
            out.append({"t": s, "b": bold, "i": ital, **k})
    for m in _INLINE.finditer(text):
        add(text[at:m.start()])
        b, u, i, i2, code, lt, href, blank = m.groups()[1:]
        if b or u:
            out += runs(b or u, True, ital)
        elif i or i2:
            out += runs(i or i2, bold, True)
        elif code:
            add(code, code=True)
        elif href:
            add(lt, href=href)
        else:
            add(f"[{blank}]", blank=True)
        at = m.end()
    add(text[at:])
    return out or [{"t": "", "b": bold, "i": ital}]


def plain(text: str) -> str:
    return "".join(r["t"] for r in runs(text))


def cells(line: str) -> list[str]:
    return [c.strip().replace("\\|", "|") for c in re.split(r"(?<!\\)\|", line.strip().strip("|"))]


_W_NS = ('xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main" '
         f'xmlns:r="{D.REL}" xmlns:wp="http://schemas.openxmlformats.org/drawingml/2006/wordprocessingDrawing" '
         f'xmlns:a="{D.A_NS}" xmlns:pic="http://schemas.openxmlformats.org/drawingml/2006/picture"')


def blocks(md: str, said: list) -> list[dict]:
    """Markdown into blocks. Anything it doesn't know is a paragraph, so no words are ever lost."""
    out, ln = [], str(md or "").replace("\r", "").replace("\t", "    ").split("\n")
    i = 0

    def items(i: int, base: int) -> tuple[list, int]:
        its = []
        while i < len(ln):
            m = re.match(r"^(\s*)(?:([-*•+])|(\d+)[.)])\s+(.*)$", ln[i])
            if not m or len(m.group(1)) < base:
                if ln[i].strip() and its and re.match(r"^\s{2,}\S", ln[i]) and not m:
                    its[-1]["t"] += " " + ln[i].strip()
                    i += 1
                    continue
                if not ln[i].strip() and i + 1 < len(ln) and re.match(r"^\s*(?:[-*•+]|\d+[.)])\s+", ln[i + 1]):
                    i += 1
                    continue
                break
            its.append({"t": m.group(4), "level": 1 if len(m.group(1)) >= base + 2 else 0, "num": bool(m.group(3))})
            i += 1
        return its, i
    while i < len(ln):
        s = ln[i].strip()
        if not s:
            i += 1
        elif s.startswith("```"):
            kind, j = s.strip("`").strip().lower(), i + 1
            while j < len(ln) and not ln[j].strip().startswith("```"):
                j += 1
            body = "\n".join(ln[i + 1:j])
            i = j + 1
            if kind == "chart":
                try:
                    raw = json.loads(body)
                except ValueError:
                    said.append("a chart block isn't JSON, so it was left out")
                    continue
                c = charts.clean(raw, said)
                if c:
                    if c["type"] == "pie":
                        c["type"] = "row"
                    out.append({"k": "chart", "c": c, "title": str(raw.get("title") or "")[:160], "source": str(raw.get("source") or "")[:200]})
            elif kind == "facts":
                rows = [[p.strip() for p in x.split(":", 1)] for x in body.split("\n") if ":" in x]
                out.append({"k": "facts", "rows": rows[:16]})
            elif kind == "sign":
                out.append({"k": "sign", "who": [x.strip() for x in body.split("\n") if x.strip()][:4]})
            else:
                out.append({"k": "code", "t": body})
        elif re.match(r"^#{1,4}\s+\S", s):
            n = len(s) - len(s.lstrip("#"))
            out.append({"k": "h", "n": min(3, n), "t": s.lstrip("#").strip().rstrip("#").strip()})
            i += 1
        elif re.match(r"^(-{3,}|\*{3,}|_{3,})$", s):
            out.append({"k": "rule"})
            i += 1
        elif s.lower() in ("\\pagebreak", "<!-- pagebreak -->", "[pagebreak]", "\\newpage"):
            out.append({"k": "break"})
            i += 1
        elif "|" in s and i + 1 < len(ln) and re.match(r"^\s*\|?\s*:?-{2,}:?\s*(\|\s*:?-{2,}:?\s*)*\|?\s*$", ln[i + 1]):
            head, sep, rows = cells(s), cells(ln[i + 1]), []
            i += 2
            while i < len(ln) and "|" in ln[i] and ln[i].strip():
                rows.append(cells(ln[i]))
                i += 1
            from . import deck
            tot = bool(rows) and plain(rows[-1][0]).strip().lower().startswith(("total", "grand total", "sum"))
            tb = deck.table(head, rows, tot)
            if tb:
                for j, x in enumerate(sep[:len(tb["align"])]):
                    if x.endswith(":"):
                        tb["align"][j] = "ctr" if x.startswith(":") else "r"
                out.append({"k": "table", **tb})
        elif s.startswith(">"):
            q = []
            while i < len(ln) and ln[i].strip().startswith(">"):
                q.append(ln[i].strip()[1:].strip())
                i += 1
            t = " ".join(x for x in q if x)
            m = re.match(r"^\[!(\w+)\]\s*", t)
            out.append({"k": "note", "t": t[m.end():] if m else t})
        elif re.match(r"^(?:[-*•+]|\d+[.)])\s+", s):
            its, i = items(i, len(ln[i]) - len(ln[i].lstrip()))
            out.append({"k": "list", "items": its})
        elif re.match(r"^!\[([^\]]*)\]\(([^)]+)\)$", s):
            m = re.match(r"^!\[([^\]]*)\]\(([^)]+)\)$", s)
            out.append({"k": "image", "alt": m.group(1), "src": m.group(2).strip()})
            i += 1
        else:
            p = [s]
            i += 1
            while i < len(ln) and ln[i].strip() and not re.match(r"^\s*(#{1,4}\s|```|>|[-*•+]\s|\d+[.)]\s|\||!\[)", ln[i]):
                p.append(ln[i].strip())
                i += 1
            # a letter's address is lines, an ordinary paragraph is one
            out.append({"k": "p", "t": ("\n" if all(len(x) < 46 for x in p) and len(p) > 1 else " ").join(p)})
    for a, b in zip(out, out[1:]):                       # one line leading into a table or a chart stays with it
        if a["k"] == "p" and (b["k"] in ("chart", "facts") or b["k"] == "table" and len(b["rows"]) <= KEEP):
            a["keep"] = True
    # the title is given apart, so a body that starts at ## starts at the first level
    least = min((b["n"] for b in out if b["k"] == "h"), default=1)
    for b in out:
        if b["k"] == "h":
            b["n"] = max(1, b["n"] - least + 1)
    return out


# ---------------------------------------------------------------- an invoice's sums

def money(v: float, cur: str) -> str:
    s = f"{abs(v):,.2f}"
    if cur in ("₹", "INR", "Rs", "Rs."):
        whole, _, dec = f"{abs(v):.2f}".partition(".")
        s = charts.lakh(int(whole)) + "." + dec
    sym = cur if len(cur) == 1 else cur + " "
    return ("-" if v < 0 else "") + sym + s


def day(v) -> str:
    try:
        d = datetime.date.fromisoformat(str(v)[:10])
        return f"{d.day} {d.strftime('%B %Y')}"
    except ValueError:
        return str(v or "")[:40]


_ONES = ("zero one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen sixteen seventeen eighteen nineteen").split()
_TENS = "- - twenty thirty forty fifty sixty seventy eighty ninety".split()
GSTIN = re.compile(r"\b\d{2}[A-Z]{5}\d{4}[A-Z][A-Z0-9]Z[A-Z0-9]\b")


def number_words(n: int) -> str:
    """A whole number as an Indian invoice says it: 4,25,180 is "four lakh twenty-five thousand one hundred and eighty"."""
    def under(n: int) -> str:
        if n < 20:
            return _ONES[n]
        if n < 100:
            return _TENS[n // 10] + ("-" + _ONES[n % 10] if n % 10 else "")
        return _ONES[n // 100] + " hundred" + (" and " + under(n % 100) if n % 100 else "")
    if n < 1000:
        return under(n)
    out = []
    for size, name in ((10_000_000, "crore"), (100_000, "lakh"), (1000, "thousand")):
        if n >= size:
            out.append(f"{number_words(n // size)} {name}")
            n %= size
    return " ".join(out + ([("and " if n < 100 else "") + under(n)] if n else []))


def invoice(x: dict, said: list) -> tuple[str, list[dict]]:
    """An invoice, a quote or a receipt from its lines, with every sum worked out here. One in rupees with GST on it is a
    tax invoice, and gets what the client's accountant looks for: a code on each line, the place of supply, both GST
    numbers, the amount in words, where to pay and who signs. What wasn't given is a marked blank, never made up."""
    cur = str(x.get("currency") or "₹")[:4]
    kind = str(x.get("kind") or "Invoice").strip().title()[:24]
    given = x.get("taxes") if isinstance(x.get("taxes"), list) else [{"name": x.get("tax_name")}] if x.get("tax_percent") else []
    gst = (cur.strip().upper() in ("₹", "RS", "RS.", "INR") and kind in ("Invoice", "Tax Invoice")
           and any(re.search(r"gst", str((tx or {}).get("name") or ""), re.I) for tx in given))
    kind = "Tax Invoice" if gst else kind
    code = next((k for it in x.get("items") or [] if isinstance(it, dict) for k in ("sac", "hsn", "code") if it.get(k)), "sac" if gst else "")
    rows, sub = [], 0.0
    for it in (x.get("items") or [])[:60]:
        if not isinstance(it, dict):
            continue
        q, pr = charts.num(it.get("qty", it.get("quantity", 1))), charts.num(it.get("price", it.get("rate")))
        if pr is None:
            said.append(f"“{str(it.get('item') or '')[:40]}” has no price, so it's on the {kind.lower()} at 0")
        q, pr = 1.0 if q is None else q, pr or 0.0
        sub += round(q * pr, 2)
        mark = [str(it.get("sac") or it.get("hsn") or it.get("code") or "[SAC code]")[:16]] if code else []
        rows.append([str(it.get("item") or it.get("description") or "")[:160], *mark, f"{q:g}", money(pr, cur), money(round(q * pr, 2), cur)])
    if not rows:
        raise ValueError("an invoice needs items: each with item, qty and price")
    sums = [["Subtotal", money(sub, cur)]]
    off = charts.num(x.get("discount")) or 0.0
    if off:
        off = round(sub * off / 100, 2) if "%" in str(x.get("discount")) else off
        sums.append(["Discount", money(-off, cur)])
    base, tax = sub - off, 0.0
    taxes = x.get("taxes") if isinstance(x.get("taxes"), list) else ([{"name": x.get("tax_name") or "Tax", "percent": x.get("tax_percent")}] if x.get("tax_percent") else [])
    for tx in taxes[:4]:
        pc = charts.num((tx or {}).get("percent"))
        if pc:
            a = round(base * pc / 100, 2)
            tax += a
            sums.append([f"{str(tx.get('name') or 'Tax')[:24]} {pc:g}%", money(a, cur)])
    total = round(base + tax, 2)
    paid = charts.num(x.get("paid")) or 0.0
    if paid:
        sums += [["Total", money(total, cur)], ["Paid", money(-paid, cur)]]

    def who(v) -> list[str]:
        if isinstance(v, dict):
            v = [v.get("name"), v.get("address"), v.get("email"), v.get("phone"), v.get("tax_id") and f"Tax no. {v['tax_id']}"]
        return [str(s) for s in (v if isinstance(v, list) else str(v or "").split("\n")) if s]
    dates = [["Number", str(x.get("number") or "[Number]")], ["Date", day(x.get("date") or datetime.date.today().isoformat())]]
    if x.get("due"):
        dates.append(["Due", day(x["due"])])
    a, b, pay = who(x.get("from")), who(x.get("to")), str(x.get("pay") or "")[:600]
    if gst:
        dates.append(["Place of supply", str(x.get("place") or "[the client's state]")[:60]])
        for side, whose in ((a, "your"), (b, "the client's")):
            if len(side) < 2:
                side.append(f"[{whose} address]")
            if not any(GSTIN.search(s) or "gstin" in s.lower() for s in side):
                side.append(f"GSTIN: [{whose} GSTIN]")
        pay = pay or "[Bank name, account number and IFSC, or a UPI ID]"
        if any(re.fullmatch(r"\s*gst\s*", str((tx or {}).get("name") or ""), re.I) for tx in given):
            said.append("one GST line: a client in the same state is charged it as CGST and SGST, half each, and one in another state as IGST. Say so, and ask which")
    due = round(total - paid, 2)
    out = [{"k": "invoice", "kind": kind, "from": a, "to": b, "dates": dates},
           {"k": "table", **size_free(["Item", *([{"sac": "SAC", "hsn": "HSN"}.get(code, "Code")] if code else []), "Qty", "Price", "Amount"], rows)},
           {"k": "sums", "rows": sums, "total": ["Amount due" if paid or kind.endswith("Invoice") else "Total", money(due, cur)]}]
    if code:
        out[1]["align"][1] = "l"
    if gst and 0 < due < 1e11:
        paise = round((due - int(due)) * 100)
        out.append({"k": "p", "t": f"Rupees {number_words(int(due))}{f' and {number_words(paise)} paise' if paise else ''} only.", "soft": True})
    if pay:
        out += [{"k": "h", "n": 3, "t": "How to pay"}, {"k": "p", "t": pay}]
    if x.get("note") or x.get("notes"):
        out.append({"k": "p", "t": str(x.get("note") or x.get("notes"))[:600], "soft": True})
    if gst:
        out.append({"k": "sign", "who": [a[0] if a else "[your name]"]})
    return kind, out


def size_free(cols, rows) -> dict:
    return {"columns": cols, "rows": rows, "align": ["l"] + ["r"] * (len(cols) - 1), "total": False, "highlight": None}


# ---------------------------------------------------------------- the document

class Doc:
    def __init__(self, title: str, body: list[dict], t: dict, *, sub="", by="", date="", style="report", paper="A4", pics=None):
        self.title, self.body, self.t, self.sub, self.by, self.date, self.style = title, body, t, sub, by, date, style
        self.pw, self.ph = PAPER.get(paper, PAPER["A4"])
        self.w, self.pics = self.pw - 2 * MX, pics or {}

    def blanks(self) -> list[str]:
        """What somebody still has to fill in, once each, in order."""
        words = [self.title, self.sub, self.by]
        for b in self.body:
            words += [b.get("t") or ""] + [x["t"] for x in b.get("items") or []] + [str(c) for r in b.get("rows") or [] for c in r]
            words += [str(x) for k in ("from", "to", "who", "columns") for x in b.get(k) or []] + [str(c) for r in b.get("dates") or [] for c in r]
        return list(dict.fromkeys(m.group(0) for w in words for m in BLANK.finditer(w)))

    def table(self, b: dict, w: float = 0, size: float = 10.5) -> dict:
        from . import deck
        return deck.size_table({k: b[k] for k in ("columns", "rows", "align", "total", "highlight")}, w or self.w, size, .3)

    def pic(self, b):
        return self.pics.get(b["src"])

    # -------------------------------------------------------------- Word

    def docx(self) -> bytes:
        t = self.t
        self.rels, self.media, self.specs, self.nums, self.n = [], {}, [], 0, 0
        out = self._w_top() + "".join(self._w(b, i) for i, b in enumerate(self.body))
        num = "".join(f'<w:num w:numId="{i + 2}"><w:abstractNumId w:val="1"/><w:lvlOverride w:ilvl="0"><w:startOverride w:val="1"/></w:lvlOverride></w:num>'
                      for i in range(self.nums + 1))

        def lvl(i, fmt, txt, left):
            return (f'<w:lvl w:ilvl="{i}"><w:start w:val="1"/><w:numFmt w:val="{fmt}"/><w:lvlText w:val="{txt}"/><w:lvlJc w:val="left"/>'
                    f'<w:pPr><w:ind w:left="{left}" w:hanging="300"/></w:pPr><w:rPr><w:color w:val="{t["word"]}"/></w:rPr></w:lvl>')
        ns = _W_NS
        numbering = (D.HEAD + f'<w:numbering {ns}><w:abstractNum w:abstractNumId="0"><w:multiLevelType w:val="hybridMultilevel"/>'
                     + lvl(0, "bullet", "•", 360) + lvl(1, "bullet", "–", 720) + '</w:abstractNum><w:abstractNum w:abstractNumId="1">'
                     '<w:multiLevelType w:val="hybridMultilevel"/>' + lvl(0, "decimal", "%1.", 360) + lvl(1, "lowerLetter", "%2.", 720)
                     + '</w:abstractNum><w:num w:numId="1"><w:abstractNumId w:val="0"/></w:num>' + num + "</w:numbering>")
        foot = (D.HEAD + f'<w:ftr {ns}><w:p><w:pPr><w:tabs><w:tab w:val="right" w:pos="{self._tw(self.w)}"/></w:tabs></w:pPr>'
                + self._r(self.title if self.style != "letter" else "", 8.5, t["soft"]) + "<w:r><w:tab/></w:r>"
                + "".join(f'<w:r><w:rPr><w:color w:val="{t["soft"]}"/><w:sz w:val="17"/></w:rPr>{x}</w:r>' for x in
                          ('<w:fldChar w:fldCharType="begin"/>', '<w:instrText xml:space="preserve"> PAGE </w:instrText>', '<w:fldChar w:fldCharType="end"/>'))
                + "</w:p></w:ftr>")
        extra, more = office.chart_parts(t, self.specs, "word", 9.5)
        sect = (f'<w:sectPr><w:footerReference w:type="default" r:id="rIdF"/><w:pgSz w:w="{self._tw(self.pw)}" w:h="{self._tw(self.ph)}"/>'
                f'<w:pgMar w:top="{self._tw(MT)}" w:right="{self._tw(MX)}" w:bottom="{self._tw(MB)}" w:left="{self._tw(MX)}" w:header="500" w:footer="500" w:gutter="0"/></w:sectPr>')
        return D._zip({
            "[Content_Types].xml": office.types([("word/document.xml", "wordprocessingml.document.main"), ("word/styles.xml", "wordprocessingml.styles"),
                                                 ("word/numbering.xml", "wordprocessingml.numbering"), ("word/footer1.xml", "wordprocessingml.footer"),
                                                 ("word/theme/theme1.xml", "theme"), *more]),
            "_rels/.rels": office.root("word/document.xml"), "docProps/core.xml": office.core(self.title, self.by, _iso(self.date)),
            "word/document.xml": D.HEAD + f"<w:document {ns}><w:body>{out}{sect}</w:body></w:document>",
            "word/_rels/document.xml.rels": D._rels([("rIdS", "styles", "styles.xml"), ("rIdN", "numbering", "numbering.xml"), ("rIdF", "footer", "footer1.xml"),
                                                     ("rIdT", "theme", "theme/theme1.xml"), *self.rels]),
            "word/styles.xml": self._styles(), "word/numbering.xml": numbering, "word/footer1.xml": foot, "word/theme/theme1.xml": office.theme(t),
            **{f"word/media/{k}": v for k, v in self.media.items()}, **extra})

    @staticmethod
    def _tw(v: float) -> int:
        return round(v * 1440)

    def _styles(self) -> str:
        t = self.t

        def font(f):
            return f'<w:rFonts w:ascii="{f}" w:hAnsi="{f}" w:cs="{f}" w:eastAsia="{f}"/>'

        def st(sid, name, size, col, *, bold=False, head=False, before=0, after=0, line=0, keep=False, lvl=None, extra=""):
            return (f'<w:style w:type="paragraph" w:styleId="{sid}"><w:name w:val="{name}"/><w:basedOn w:val="Normal"/><w:next w:val="Normal"/><w:qFormat/><w:pPr>'
                    + ("<w:keepNext/><w:keepLines/>" if keep else "") + extra + f'<w:spacing w:before="{before * 20}" w:after="{after * 20}"'
                    + (f' w:line="{line}" w:lineRule="auto"' if line else "") + "/>" + (f'<w:outlineLvl w:val="{lvl}"/>' if lvl is not None else "") + "</w:pPr><w:rPr>"
                    + (font(t["head"]) if head else "") + ("<w:b/>" if bold else "") + f'<w:color w:val="{col}"/><w:sz w:val="{round(size * 2)}"/></w:rPr></w:style>')
        return (D.HEAD + f'<w:styles {_W_NS}><w:docDefaults><w:rPrDefault><w:rPr>{font(t["body"])}<w:color w:val="{t["ink"]}"/><w:sz w:val="21"/><w:lang w:val="en-US"/>'
                '</w:rPr></w:rPrDefault><w:pPrDefault><w:pPr><w:spacing w:after="140" w:line="288" w:lineRule="auto"/></w:pPr></w:pPrDefault></w:docDefaults>'
                '<w:style w:type="paragraph" w:default="1" w:styleId="Normal"><w:name w:val="Normal"/><w:qFormat/></w:style>'
                + st("Title", "Title", 28, t["ink"], bold=True, head=True, after=6, line=252, keep=True)
                + st("Subtitle", "Subtitle", 13, t["soft"], after=8, line=276)
                + st("Heading1", "heading 1", 16, t["ink"], bold=True, head=True, before=20, after=6, line=252, keep=True, lvl=0)
                + st("Heading2", "heading 2", 12.5, t["word"], bold=True, head=True, before=13, after=4, line=252, keep=True, lvl=1)
                + st("Heading3", "heading 3", 10.5, t["ink"], bold=True, before=10, after=3, keep=True, lvl=2)
                + st("Small", "Small", 9, t["soft"], after=6)
                + st("Code", "Code", 9, t["ink"], after=6, extra=f'<w:shd w:val="clear" w:color="auto" w:fill="{t["panel"]}"/>')
                + "</w:styles>")

    def _r(self, text, size=0.0, col="", **k) -> str:
        """Runs of a line: (bold, italic, a link's colour, a blank marked)."""
        out = ""
        for r in runs(text) if not k.get("raw") else [{"t": str(text), "b": False, "i": False}]:
            pr = ('<w:rFonts w:ascii="Consolas" w:hAnsi="Consolas"/>' if r.get("code") else "") + ("<w:b/>" if r["b"] or k.get("bold") else "") + ("<w:i/>" if r["i"] else "")
            c = self.t["word"] if r.get("href") else col
            pr += (f'<w:color w:val="{c}"/>' if c else "") + (f'<w:sz w:val="{round(size * 2)}"/>' if size else "")
            pr += ('<w:u w:val="single"/>' if r.get("href") else "") + ('<w:shd w:val="clear" w:color="auto" w:fill="FFF2A8"/>' if r.get("blank") else "")
            ts = "<w:br/>".join(f'<w:t xml:space="preserve">{D.e(x)}</w:t>' for x in r["t"].split("\n"))
            run = f'<w:r>{"<w:rPr>" + pr + "</w:rPr>" if pr else ""}{ts}</w:r>'
            if r.get("href"):
                rid = f"rId{len(self.rels) + 1}"
                self.rels.append((rid, "hyperlink", r["href"]))
                run = f'<w:hyperlink r:id="{rid}">{run}</w:hyperlink>'
            out += run
        return out

    def _p(self, inner: str, style="", ppr="") -> str:
        s = (f'<w:pStyle w:val="{style}"/>' if style else "") + ppr
        return f'<w:p>{"<w:pPr>" + s + "</w:pPr>" if s else ""}{inner}</w:p>'

    def _w_top(self) -> str:
        t = self.t
        if self.body and self.body[0]["k"] == "invoice":
            return ""
        if self.style == "letter":
            return self._p(self._r(self.date), "", '<w:spacing w:after="360"/>') if self.date else ""
        if not self.title:
            return ""
        out = ""
        if self.style == "report":
            out = self._p("", "", f'<w:pBdr><w:top w:val="single" w:sz="36" w:space="0" w:color="{t["accent"]}"/></w:pBdr><w:spacing w:after="60" w:line="120" w:lineRule="exact"/>'
                          f'<w:ind w:right="{self._tw(self.w - .8)}"/>')
        out += self._p(self._r(self.title), "Title")
        if self.sub:
            out += self._p(self._r(self.sub), "Subtitle")
        by = " · ".join(x for x in (self.by, self.date) if x)
        if by:
            out += self._p(self._r(by), "Small", f'<w:pBdr><w:bottom w:val="single" w:sz="4" w:space="9" w:color="{t["rule"]}"/></w:pBdr><w:spacing w:after="260"/>')
        return out

    def _cell(self, inner: str, w: float, *, bottom="", bsz=4, fill="", top="", left="", pad=(60, 90), valign="") -> str:
        brd = (f'<w:top w:val="single" w:sz="{bsz}" w:color="{top}"/>' if top else "") + (f'<w:left w:val="single" w:sz="24" w:color="{left}"/>' if left else "") + (f'<w:bottom w:val="single" w:sz="{bsz}" w:color="{bottom}"/>' if bottom else "")
        return (f'<w:tc><w:tcPr><w:tcW w:w="{self._tw(w)}" w:type="dxa"/>' + (f"<w:tcBorders>{brd}</w:tcBorders>" if brd else "")
                + (f'<w:shd w:val="clear" w:color="auto" w:fill="{fill}"/>' if fill else "")
                + f'<w:tcMar><w:top w:w="{pad[0]}" w:type="dxa"/><w:left w:w="{pad[1]}" w:type="dxa"/><w:bottom w:w="{pad[0]}" w:type="dxa"/><w:right w:w="{pad[1]}" w:type="dxa"/></w:tcMar>'
                + (f'<w:vAlign w:val="{valign}"/>' if valign else "") + f"</w:tcPr>{inner}</w:tc>")

    def _tbl(self, widths: list[float], rows: list[str], head=False, jc="") -> str:
        trs = "".join('<w:tr><w:trPr><w:cantSplit/>' + ("<w:tblHeader/>" if head and i == 0 else "") + f"</w:trPr>{r}</w:tr>" for i, r in enumerate(rows))
        return (f'<w:tbl><w:tblPr><w:tblW w:w="{self._tw(sum(widths))}" w:type="dxa"/>' + (f'<w:jc w:val="{jc}"/>' if jc else "") + '<w:tblLayout w:type="fixed"/></w:tblPr><w:tblGrid>'
                + "".join(f'<w:gridCol w:w="{self._tw(w)}"/>' for w in widths) + f"</w:tblGrid>{trs}</w:tbl>" + self._p("", "", '<w:spacing w:after="120" w:line="120" w:lineRule="exact"/>'))

    def _w(self, b: dict, at: int) -> str:
        t, k = self.t, b["k"]
        tight = '<w:spacing w:before="0" w:after="0" w:line="252" w:lineRule="auto"/>'
        if k == "h":
            return self._p(self._r(b["t"]), f"Heading{b['n']}")
        if k == "p":
            return self._p(self._r(b["t"], col=t["soft"] if b.get("soft") else ""), "", "<w:keepNext/>" if b.get("keep") else "")
        if k == "note":
            return self._tbl([self.w], [self._cell(self._p(self._r(b["t"], 11), "", tight), self.w, fill=t["panel"], left=t["accent"], pad=(130, 200))])
        if k == "code":
            return self._p(self._r(b["t"], raw=True), "Code")
        if k == "rule":
            return self._p("", "", f'<w:pBdr><w:bottom w:val="single" w:sz="4" w:space="1" w:color="{t["rule"]}"/></w:pBdr>')
        if k == "break":
            return '<w:p><w:r><w:br w:type="page"/></w:r></w:p>'
        if k == "list":
            if any(x["num"] and not x["level"] for x in b["items"]):
                self.nums += 1
            out = ""
            for i, x in enumerate(b["items"]):
                nid = self.nums + 1 if x["num"] else 1
                out += self._p(self._r(x["t"]), "", f'<w:numPr><w:ilvl w:val="{x["level"]}"/><w:numId w:val="{nid}"/></w:numPr><w:spacing w:after="{150 if i == len(b["items"]) - 1 else 50}"/>')
            return out
        if k == "table":
            s = self.table(b)
            rows, last = [], len(s["rows"])
            for i, r in enumerate([s["columns"], *s["rows"]]):
                head, tot = i == 0, s["total"] and i == last
                # a short table stays on one page, and a total never sits alone on the next
                keep = "<w:keepNext/>" if i < last and (last <= KEEP or head or i >= last - 2) else ""
                line = t["ink"] if head or (s["total"] and i == last - 1) else "" if tot else t["rule"]
                rows.append("".join(self._cell(
                    self._p(self._r(c, s["size"] - (.5 if head else 0), t["soft"] if head else "", bold=tot or head), "",
                            keep + tight + (f'<w:jc w:val="{"right" if s["align"][j] == "r" else "center"}"/>' if s["align"][j] != "l" else "")),
                    s["widths"][j], bottom=line, bsz=8 if head else 4, fill=t["pale"] if s["highlight"] == i else "", valign="bottom" if head else "center")
                    for j, c in enumerate(r)))
            return self._tbl(s["widths"], rows, True)
        if k in ("facts", "sums"):
            wide = [2.0, self.w - 2.0] if k == "facts" else [1.9, 1.6]
            rows = []
            for i, (a, v) in enumerate(b["rows"]):
                rows.append(self._cell(self._p(self._r(a, col=t["soft"]), "", tight), wide[0], bottom=t["rule"] if k == "facts" else "")
                            + self._cell(self._p(self._r(v), "", tight + ("" if k == "facts" else '<w:jc w:val="right"/>')), wide[1], bottom=t["rule"] if k == "facts" else ""))
            if k == "sums":
                rows.append(self._cell(self._p(self._r(b["total"][0], 12, t["on"], bold=True), "", tight), wide[0], fill=t["accent"], pad=(110, 130))
                            + self._cell(self._p(self._r(b["total"][1], 12, t["on"], bold=True), "", tight + '<w:jc w:val="right"/>'), wide[1], fill=t["accent"], pad=(110, 130)))
            return self._tbl(wide, rows, jc="right" if k == "sums" else "")
        if k == "sign":
            n = len(b["who"])
            ws = [self.w / max(2, n)] * n
            line = '<w:tabs><w:tab w:val="left" w:leader="underscore" w:pos="' + str(self._tw(ws[0] - .5)) + '"/></w:tabs><w:spacing w:before="330" w:after="0"/>'
            return self._tbl(ws, ["".join(self._cell(self._p(self._r(f"For {w}" if not w.lower().startswith("for ") else w, bold=True), "", tight)
                                                     + "".join(self._p(self._r(x + " ", 9.5, t["soft"]) + "<w:r><w:tab/></w:r>", "", line) for x in ("Name", "Signature", "Date")), ws[0], pad=(60, 0))
                                          for w in b["who"])])
        if k == "invoice":
            a = "".join(self._p(self._r(x, 17 if i == 0 else 10, t["ink"] if i == 0 else t["soft"], bold=i == 0), "", tight) for i, x in enumerate(b["from"])) or self._p("")
            c = self._p(self._r(b["kind"], 24, t["word"], bold=True), "", tight + '<w:jc w:val="right"/>')
            top = self._tbl([self.w * .6, self.w * .4], [self._cell(a, self.w * .6, pad=(0, 0)) + self._cell(c, self.w * .4, pad=(0, 0))])
            to = self._p(self._r("Billed to", 9, t["soft"]), "", tight) + "".join(self._p(self._r(x, bold=i == 0), "", tight) for i, x in enumerate(b["to"]))
            ds = "".join(self._p(self._r(f"{p}:  ", 10, t["soft"]) + self._r(v, 10, bold=p == "Due"), "", tight + '<w:jc w:val="right"/>') for p, v in b["dates"])
            return top + self._tbl([self.w * .6, self.w * .4], [self._cell(to, self.w * .6, pad=(200, 0), top=t["ink"], bsz=8)
                                                               + self._cell(ds, self.w * .4, pad=(200, 0), top=t["ink"], bsz=8)])
        if k == "chart":
            self.specs.append(b["c"])
            rid = f"rId{len(self.rels) + 1}"
            self.rels.append((rid, "chart", f"charts/chart{len(self.specs)}.xml"))
            h = self._chart_h(b["c"])
            return (self._p(self._r(b["title"]), "Heading3") if b["title"] else "") + self._inline(
                f'<a:graphicData uri="{charts.NS}"><c:chart xmlns:c="{charts.NS}" r:id="{rid}"/></a:graphicData>', self.w, h, b["title"] or "Chart") + (
                self._p(self._r(f"Source: {b['source']}"), "Small") if b["source"] else "")
        if k == "image" and self.pic(b):
            data, (iw, ih) = self.pic(b)
            w = min(self.w, 5.6 * iw / ih, iw / 96 if iw < 400 else 99)
            name = f"image{len(self.media) + 1}.{'png' if data[:1] == bytes([0x89]) else 'jpg'}"
            self.media[name] = data
            rid = f"rId{len(self.rels) + 1}"
            self.rels.append((rid, "image", f"media/{name}"))
            self.n += 1
            g = (f'<a:graphicData uri="http://schemas.openxmlformats.org/drawingml/2006/picture"><pic:pic><pic:nvPicPr><pic:cNvPr id="{self.n}" name="{name}"/><pic:cNvPicPr/></pic:nvPicPr>'
                 f'<pic:blipFill><a:blip r:embed="{rid}"/><a:stretch><a:fillRect/></a:stretch></pic:blipFill><pic:spPr><a:xfrm><a:off x="0" y="0"/><a:ext cx="{round(w * EMU)}" '
                 f'cy="{round(w * ih / iw * EMU)}"/></a:xfrm><a:prstGeom prst="rect"><a:avLst/></a:prstGeom></pic:spPr></pic:pic></a:graphicData>')
            return self._inline(g, w, w * ih / iw, b["alt"]) + (self._p(self._r(b["alt"]), "Small") if b["alt"] else "")
        return ""

    def _inline(self, graphic: str, w: float, h: float, name: str) -> str:
        self.n += 1
        return self._p('<w:r><w:drawing><wp:inline distT="0" distB="0" distL="0" distR="0">'
                       f'<wp:extent cx="{round(w * EMU)}" cy="{round(h * EMU)}"/><wp:docPr id="{self.n + 100}" name="{D.e(name[:60])}" descr="{D.e(name)}"/>'
                       f'<a:graphic>{graphic}</a:graphic></wp:inline></w:drawing></w:r>', "", '<w:keepNext/>')

    def _chart_h(self, c: dict) -> float:
        return min(5.5, .36 * len(c["labels"]) * max(1, .7 * len(c["series"])) + .4) if c["type"] == "row" else 2.9

    # -------------------------------------------------------------- the page

    def _x(self, text: str) -> str:
        out = ""
        for r in runs(text):
            s = canvas.h(r["t"]).replace("\n", "<br>")
            s = f"<code>{s}</code>" if r.get("code") else f'<a href="{canvas.h(r["href"])}">{s}</a>' if r.get("href") else f"<mark>{s}</mark>" if r.get("blank") else s
            out += f"<b>{s}</b>" if r["b"] and not r["i"] else f"<i>{s}</i>" if r["i"] and not r["b"] else f"<b><i>{s}</i></b>" if r["b"] else s
        return out

    def html(self) -> str:
        t, x = self.t, self._x
        inv = bool(self.body and self.body[0]["k"] == "invoice")
        by = " · ".join(v for v in (self.by, self.date) if v)
        top = ("" if inv else f'<p class="date">{canvas.h(self.date)}</p>' if self.style == "letter" else
               ('<i class="bar"></i>' if self.style == "report" else "") + f"<h1>{x(self.title)}</h1>" + (f'<p class="sub">{x(self.sub)}</p>' if self.sub else "")
               + (f'<p class="by">{x(by)}</p>' if by else ""))
        out = ""
        for b in self.body:
            k = b["k"]
            if k == "h":
                out += f"<h{b['n'] + 1}>{x(b['t'])}</h{b['n'] + 1}>"
            elif k == "p":
                out += f'<p{" class=soft" if b.get("soft") else " class=kn" if b.get("keep") else ""}>{x(b["t"])}</p>'
            elif k == "note":
                out += f"<blockquote>{x(b['t'])}</blockquote>"
            elif k == "code":
                out += f"<pre>{canvas.h(b['t'])}</pre>"
            elif k == "rule":
                out += "<hr>"
            elif k == "break":
                out += '<div class="brk"></div>'
            elif k == "list":
                tag, lvl, last = "ol" if b["items"][0]["num"] else "ul", 0, ""
                out += f"<{tag}>"
                for q in b["items"]:
                    sub = "ol" if q["num"] else "ul"
                    if q["level"] > lvl:
                        out += f"<{sub}>"
                    if q["level"] < lvl:
                        out += f"</{last}>"
                    lvl, last = q["level"], sub if q["level"] else ""
                    out += f"<li>{x(q['t'])}</li>"
                out += (f"</{last}>" if lvl else "") + f"</{tag}>"
            elif k == "table":
                s = self.table(b)
                rows, n = "", len(s["rows"])
                for i, r in enumerate([s["columns"], *s["rows"]]):
                    c = " ".join(v for v, on in (("hd", i == 0), ("tot", s["total"] and i == n), ("pre", s["total"] and i == n - 1), ("hot", s["highlight"] == i)) if on)
                    rows += f'<tr class="{c}">' + "".join(f'<td class="{s["align"][j]}">{x(v)}</td>' for j, v in enumerate(r)) + "</tr>"
                cols = "".join(f'<col style="width:{w / self.w * 100:.2f}%">' for w in s["widths"])
                out += f'<table class="t{" one" if n <= KEEP else ""}"><colgroup>{cols}</colgroup>{rows}</table>'
            elif k == "facts":
                out += '<table class="f">' + "".join(f"<tr><td>{x(a)}</td><td>{x(v)}</td></tr>" for a, v in b["rows"]) + "</table>"
            elif k == "sums":
                out += ('<table class="s">' + "".join(f"<tr><td>{x(a)}</td><td>{x(v)}</td></tr>" for a, v in b["rows"])
                        + f'<tr class="due"><td>{x(b["total"][0])}</td><td>{x(b["total"][1])}</td></tr></table>')
            elif k == "sign":
                out += '<div class="sign">' + "".join(f'<div><b>{x(w if w.lower().startswith("for ") else "For " + w)}</b><p>Name</p><p>Signature</p><p>Date</p></div>' for w in b["who"]) + "</div>"
            elif k == "invoice":
                out += ('<div class="two"><div>' + "".join(f'<{"h1" if i == 0 else "p"} class="from">{x(v)}</{"h1" if i == 0 else "p"}>' for i, v in enumerate(b["from"]))
                        + f'</div><div class="kind">{canvas.h(b["kind"])}</div></div><div class="two to"><div><small>Billed to</small>'
                        + "".join(f"<p>{'<b>' if i == 0 else ''}{x(v)}{'</b>' if i == 0 else ''}</p>" for i, v in enumerate(b["to"])) + "</div><div class=dates>"
                        + "".join(f"<p><span>{canvas.h(p)}</span> {x(v)}</p>" for p, v in b["dates"]) + "</div></div>")
            elif k == "chart":
                h = self._chart_h(b["c"])
                out += (f'<figure>{"<h4>" + x(b["title"]) + "</h4>" if b["title"] else ""}<div style="aspect-ratio:{self.w:.2f}/{h:.2f}">{charts.svg(t, b["c"], self.w, h, 9.5)}</div>'
                        + (f"<figcaption>Source: {canvas.h(b['source'])}</figcaption>" if b["source"] else "") + "</figure>")
            elif k == "image" and self.pic(b):
                data, (iw, ih) = self.pic(b)
                out += (f'<figure><img alt="{canvas.h(b["alt"])}" style="max-height:5.6in;max-width:100%" src="data:image/{"png" if data[:1] == bytes([0x89]) else "jpeg"};base64,'
                        f'{base64.b64encode(data).decode()}">' + (f"<figcaption>{canvas.h(b['alt'])}</figcaption>" if b["alt"] else "") + "</figure>")
        return f'<article class="doc {self.style}">{top}{out}</article>'

    def css(self) -> str:
        t = self.t
        hd, bd = look.STACK[t["head"]], look.STACK[t["body"]]
        return f"""@page{{size:{self.pw}in {self.ph}in;margin:{MT}in {MX}in {MB}in}}*{{box-sizing:border-box}}html{{background:#fff}}body{{margin:0}}
.doc{{font:10.5pt/1.5 {bd};color:#{t["ink"]};max-width:{self.pw}in;margin:0 auto;padding:{MT}in {MX}in}}
@media print{{.doc{{padding:0;max-width:none}}}}@media screen and (max-width:620px){{.doc{{padding:22px 18px}}.doc h1{{font-size:21pt}}}}
.doc p{{margin:0 0 7pt}}.doc .bar{{display:block;width:.8in;height:4.5pt;background:#{t["accent"]};margin-bottom:12pt}}
.doc h1,.doc h2,.doc h3{{font-family:{hd};line-height:1.16;break-after:avoid;text-wrap:balance}}.doc h1{{font-size:28pt;margin:0 0 7pt;letter-spacing:-.01em}}.doc h2{{font-size:16pt;margin:20pt 0 6pt}}
.doc h3{{font-size:12.5pt;color:#{t["word"]};margin:13pt 0 4pt}}.doc h4{{font-size:10.5pt;margin:10pt 0 3pt;break-after:avoid}}
.doc .sub{{font-size:13pt;color:#{t["soft"]};line-height:1.4}}.doc .by{{font-size:9pt;color:#{t["soft"]};border-bottom:.5pt solid #{t["rule"]};padding-bottom:9pt;margin-bottom:14pt}}.doc .date{{margin-bottom:18pt}}
.doc ul,.doc ol{{margin:0 0 8pt;padding-left:16pt}}.doc li{{margin-bottom:3pt}}.doc li::marker{{color:#{t["word"]}}}.doc a{{color:#{t["word"]}}}.doc mark{{background:#FFF2A8;color:inherit}}
.doc code,.doc pre{{font:9pt/1.45 Consolas,monospace;background:#{t["panel"]}}}.doc pre{{padding:8pt;white-space:pre-wrap}}.doc hr{{border:0;border-top:.5pt solid #{t["rule"]};margin:12pt 0}}
.doc blockquote{{margin:9pt 0;padding:8pt 12pt;border-left:3pt solid #{t["accent"]};background:#{t["panel"]};font-size:11pt;break-inside:avoid}}.doc .soft{{color:#{t["soft"]}}}.brk{{break-after:page}}.kn{{break-after:avoid}}
.doc table{{border-collapse:collapse;margin:5pt 0 13pt;font-variant-numeric:tabular-nums}}.doc td{{padding:3.2pt 4.5pt;overflow-wrap:break-word}}.doc tr,.one{{break-inside:avoid}}
.t{{width:100%;table-layout:fixed;line-height:1.3}}.t tr{{border-bottom:.5pt solid #{t["rule"]}}}.t .hd{{border-bottom:1pt solid #{t["ink"]};font-weight:700;font-size:10pt;color:#{t["soft"]};vertical-align:bottom}}
.t .pre{{border-bottom-color:#{t["ink"]}}}.t .tot{{font-weight:700;border:0}}.t .hot{{background:#{t["pale"]}}}.r{{text-align:right}}.ctr{{text-align:center}}
.f{{width:100%}}.f tr{{border-bottom:.5pt solid #{t["rule"]}}}.f td:first-child{{width:2in;color:#{t["soft"]}}}
.s{{margin-left:auto!important}}.s td{{min-width:1.6in}}.s td:last-child{{text-align:right}}.s td:first-child{{color:#{t["soft"]}}}.s .due td{{background:#{t["accent"]};color:#{t["on"]}!important;font-weight:700;font-size:12pt;padding:7pt 8pt}}
.sign{{display:grid;grid-template-columns:repeat(2,1fr);gap:.5in;break-inside:avoid;margin-top:10pt}}.sign p{{border-bottom:.5pt solid #{t["ink"]};margin:17pt 0 0;color:#{t["soft"]};font-size:9.5pt}}
.two{{display:grid;grid-template-columns:3fr 2fr}}.two p{{margin:0}}.doc .from{{color:#{t["soft"]};font-size:10pt}}.doc h1.from{{font-family:{bd};color:#{t["ink"]};font-size:17pt;margin-bottom:2pt}}.kind{{text-align:right;font:700 24pt/1 {bd};color:#{t["word"]}}}
.to{{border-top:1pt solid #{t["ink"]};margin:15pt 0 17pt;padding-top:10pt}}.to small{{color:#{t["soft"]};font-size:9pt}}.dates{{text-align:right}}.dates span{{color:#{t["soft"]};margin-right:6pt}}
figure{{margin:8pt 0 12pt;break-inside:avoid}}figcaption{{font-size:9pt;color:#{t["soft"]}}}svg{{display:block;width:100%;height:100%}}
@media screen and (max-width:640px){{.doc{{padding:22px 18px}}.doc h1{{font-size:22pt}}.t{{table-layout:auto;font-size:9.5pt}}.sign{{grid-template-columns:1fr}}.f td:first-child{{width:38%}}}}"""


def _iso(d: str) -> str:
    for f in ("%d %B %Y", "%Y-%m-%d"):
        try:
            return datetime.datetime.strptime(d, f).date().isoformat()
        except ValueError:
            continue
    return datetime.date.today().isoformat()
