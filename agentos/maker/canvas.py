"""One page of a deck as shapes in inches, drawn two ways: PowerPoint's own XML, and a web page.

The layout is worked out once (deck.py) and both painters read it, so the preview in Chat and a PDF
can't show something the file doesn't have. Nothing here knows what a slide is about."""
from __future__ import annotations

import base64
import html
import re

from .. import stagedoc as D
from . import charts, look

EMU = D.EMU
PX = 96                                         # the page's pixels to an inch


def e(v) -> str:
    return D.e(v)


def bits(text: str) -> list[tuple[str, bool]]:
    """**bold** inside a line, as (words, bold)."""
    out = [(s, i % 2 == 1) for i, s in enumerate(re.split(r"\*\*(.+?)\*\*", str(text)))]
    return [b for b in out if b[0]] or [("", False)]


def para(text, size, col, bold=False, font="body", align="l", after=0.0, bullet="", lead=None) -> dict:
    """`lead` is the line height; a large heading is set tighter than a sentence."""
    return {"t": str(text), "lead": lead or (1.14 if font == "head" and size > 21 else look.LEAD), "size": size, "col": col, "bold": bold, "font": font, "align": align, "after": after, "bullet": bullet}


class Page:
    def __init__(self, t: dict, w: float, h: float, bg: str = ""):
        self.t, self.w, self.h, self.bg, self.items, self.notes = t, w, h, bg or t["bg"], [], ""

    def rect(self, x, y, w, h, fill="", line="", r=0.0, kind="rect"):
        self.items.append({"k": kind, "x": x, "y": y, "w": w, "h": h, "fill": fill, "line": line, "r": r})

    def oval(self, x, y, d, fill="", line=""):
        self.rect(x, y, d, d, fill, line, kind="oval")

    def rule(self, x, y, w, col="", wide=1.0):
        self.items.append({"k": "rule", "x": x, "y": y, "w": w, "h": 0, "fill": col or self.t["rule"], "wide": wide})

    def text(self, x, y, w, h, paras, anchor="t", title=False):
        """`title` is the slide's own title: PowerPoint lists it in the outline and a screen reader says it first."""
        self.items.append({"k": "text", "x": x, "y": y, "w": w, "h": h, "paras": paras if isinstance(paras, list) else [paras],
                           "anchor": anchor, "title": title})

    def image(self, data: bytes, size: tuple[int, int], x, y, w, h, alt="", whole=False):
        """Fills the box, cropped from the middle; `whole` shows all of it, centred."""
        iw, ih = size
        a, b = iw / max(1, ih), w / h
        crop = (0.0, 0.0)
        if whole:
            nw, nh = (w, w / a) if a > b else (h * a, h)
            x, y, w, h = x + (w - nw) / 2, y + (h - nh) / 2, nw, nh
        elif a > b:
            crop = ((1 - b / a) / 2, 0.0)
        else:
            crop = (0.0, (1 - a / b) / 2)
        self.items.append({"k": "image", "x": x, "y": y, "w": w, "h": h, "data": data, "crop": crop, "alt": alt})

    def shape(self, x, y, w, h, rings, fill="", line=""):
        """Outlines as one shape: each ring is points in inches from x, y."""
        self.items.append({"k": "shape", "x": x, "y": y, "w": w, "h": h, "rings": rings, "fill": fill, "line": line})

    def chart(self, x, y, w, h, spec: dict):
        self.items.append({"k": "chart", "x": x, "y": y, "w": w, "h": h, "spec": spec})

    def table(self, x, y, w, spec: dict):
        self.items.append({"k": "table", "x": x, "y": y, "w": w, "h": sum(spec["heights"]), "spec": spec})


# ---------------------------------------------------------------- PowerPoint

def _u(v: float) -> int:
    return round(v * EMU)


def _fill(c: str) -> str:
    return f'<a:solidFill><a:srgbClr val="{c}"/></a:solidFill>' if c else "<a:noFill/>"


def _font(t: dict, which: str) -> str:
    f = t["head"] if which == "head" else t["body"]
    return f'<a:latin typeface="{f}"/><a:cs typeface="{f}"/>'


def _paras(t: dict, paras: list[dict]) -> str:
    out = ""
    for p in paras:
        ind = ' marL="228600" indent="-228600"' if p["bullet"] else ""
        bul = (f'<a:buClr><a:srgbClr val="{t["word"]}"/></a:buClr><a:buFont typeface="Arial"/><a:buChar char="{e(p["bullet"])}"/>'
               if p["bullet"] else "<a:buNone/>")
        runs = "".join(
            f'<a:r><a:rPr lang="en-US" sz="{round(p["size"] * 100)}" b="{int(p["bold"] or b)}" dirty="0">{_fill(p["col"])}'
            f'{_font(t, p["font"])}</a:rPr><a:t>{e(s)}</a:t></a:r>' for s, b in bits(p["t"]))
        out += (f'<a:p><a:pPr algn="{p["align"]}"{ind}><a:lnSpc><a:spcPct val="{round(p["lead"] / look.LEAD * 100000)}"/></a:lnSpc><a:spcBef><a:spcPts val="0"/></a:spcBef><a:spcAft>'
                f'<a:spcPts val="{round(p["after"] * 100)}"/></a:spcAft>{bul}</a:pPr>{runs}</a:p>')
    return out or "<a:p/>"


class Pptx:
    """The slides of one deck as parts of a .pptx, with their pictures, charts and speaker notes."""

    def __init__(self, t: dict, w: float, h: float):
        self.t, self.w, self.h = t, w, h
        self.slides, self.media, self.charts = [], {}, []

    def _pic(self, data: bytes) -> str:
        for k, v in self.media.items():
            if v == data:
                return k
        name = f"image{len(self.media) + 1}.{'png' if data[:1] == bytes([0x89]) else 'jpg'}"
        self.media[name] = data
        return name

    def add(self, page: Page) -> None:
        t, rels, sh, n = self.t, [], "", 1

        def rel(kind, target):
            rels.append((f"rId{len(rels) + 2}", kind, target))
            return rels[-1][0]
        for it in page.items:
            n += 1
            at = f'<a:xfrm><a:off x="{_u(it["x"])}" y="{_u(it["y"])}"/><a:ext cx="{_u(it["w"])}" cy="{_u(it["h"])}"/></a:xfrm>'
            k = it["k"]
            if k in ("rect", "oval"):
                adj = f'<a:gd name="adj" fmla="val {round(it["r"] / max(.01, min(it["w"], it["h"])) * 100000)}"/>' if it["r"] else ""
                geom = "ellipse" if k == "oval" else "roundRect" if it["r"] else "rect"
                ln = f'<a:ln w="9525">{_fill(it["line"])}</a:ln>' if it["line"] else "<a:ln><a:noFill/></a:ln>"
                sh += (f'<p:sp><p:nvSpPr><p:cNvPr id="{n}" name="Shape {n}"/><p:cNvSpPr/><p:nvPr/></p:nvSpPr><p:spPr>{at}'
                       f'<a:prstGeom prst="{geom}"><a:avLst>{adj}</a:avLst></a:prstGeom>{_fill(it["fill"])}{ln}</p:spPr>'
                       '<p:txBody><a:bodyPr/><a:lstStyle/><a:p><a:endParaRPr lang="en-US"/></a:p></p:txBody></p:sp>')
            elif k == "shape":
                path = "".join("".join(f'<a:{"lnTo" if i else "moveTo"}><a:pt x="{_u(a)}" y="{_u(b)}"/></a:{"lnTo" if i else "moveTo"}>'
                                       for i, (a, b) in enumerate(r)) + "<a:close/>" for r in it["rings"])
                sh += (f'<p:sp><p:nvSpPr><p:cNvPr id="{n}" name="Map {n}"/><p:cNvSpPr/><p:nvPr/></p:nvSpPr><p:spPr>{at}<a:custGeom><a:avLst/><a:gdLst/>'
                       f'<a:ahLst/><a:cxnLst/><a:rect l="0" t="0" r="r" b="b"/><a:pathLst><a:path w="{_u(it["w"])}" h="{_u(it["h"])}">{path}</a:path></a:pathLst></a:custGeom>'
                       f'{_fill(it["fill"])}<a:ln w="6350">{_fill(it["line"])}</a:ln></p:spPr><p:txBody><a:bodyPr/><a:lstStyle/><a:p><a:endParaRPr lang="en-US"/></a:p></p:txBody></p:sp>')
            elif k == "rule":
                sh += (f'<p:cxnSp><p:nvCxnSpPr><p:cNvPr id="{n}" name="Line {n}"/><p:cNvCxnSpPr/><p:nvPr/></p:nvCxnSpPr><p:spPr>'
                       f'{at}<a:prstGeom prst="line"><a:avLst/></a:prstGeom><a:ln w="{round(it["wide"] * 12700)}">'
                       f'{_fill(it["fill"])}</a:ln></p:spPr></p:cxnSp>')
            elif k == "text":
                sh += (f'<p:sp><p:nvSpPr><p:cNvPr id="{n}" name="{"Title" if it["title"] else "Text"} {n}"/>'
                       + ('<p:cNvSpPr><a:spLocks noGrp="1"/></p:cNvSpPr><p:nvPr><p:ph type="title"/></p:nvPr>' if it["title"] else
                          '<p:cNvSpPr txBox="1"/><p:nvPr/>') + f'</p:nvSpPr><p:spPr>{at}'
                       '<a:prstGeom prst="rect"><a:avLst/></a:prstGeom><a:noFill/></p:spPr><p:txBody><a:bodyPr wrap="square" '
                       f'lIns="0" tIns="0" rIns="0" bIns="0" anchor="{it["anchor"]}"><a:normAutofit/></a:bodyPr><a:lstStyle/>'
                       f'{_paras(t, it["paras"])}</p:txBody></p:sp>')
            elif k == "image":
                cx, cy = (round(v * 100000) for v in it["crop"])
                rid = rel("image", "../media/" + self._pic(it["data"]))
                src = f'<a:srcRect l="{cx}" r="{cx}" t="{cy}" b="{cy}"/>' if cx or cy else ""
                sh += (f'<p:pic><p:nvPicPr><p:cNvPr id="{n}" name="Picture {n}" descr="{e(it["alt"])}"/><p:cNvPicPr>'
                       '<a:picLocks noChangeAspect="1"/></p:cNvPicPr><p:nvPr/></p:nvPicPr><p:blipFill>'
                       f'<a:blip r:embed="{rid}"/>{src}<a:stretch><a:fillRect/></a:stretch></p:blipFill><p:spPr>{at}'
                       '<a:prstGeom prst="rect"><a:avLst/></a:prstGeom></p:spPr></p:pic>')
            else:
                if k == "chart":
                    self.charts.append(it["spec"])
                    rid = rel("chart", f"../charts/chart{len(self.charts)}.xml")
                    inner = (f'<a:graphicData uri="{charts.NS}"><c:chart xmlns:c="{charts.NS}" r:id="{rid}"/></a:graphicData>')
                else:
                    inner = _table(t, it["spec"])
                sh += (f'<p:graphicFrame><p:nvGraphicFramePr><p:cNvPr id="{n}" name="{k.title()} {n}"/><p:cNvGraphicFramePr/>'
                       f'<p:nvPr/></p:nvGraphicFramePr>{at.replace("a:xfrm", "p:xfrm")}<a:graphic>{inner}</a:graphic></p:graphicFrame>')
        self.slides.append({"xml": sh, "rels": rels, "bg": page.bg, "notes": page.notes})

    def save(self, title: str, by: str, date: str) -> bytes:
        from . import office
        return office.pptx(self, title, by, date)


def _table(t: dict, s: dict) -> str:
    """Hairlines and space, the way a printed table looks: no grid, no filled header."""
    last = len(s["rows"])

    def cell(c, r, j):
        head, total = r == 0, s.get("total") and r == last
        hot = s.get("highlight") == r
        col = t["soft"] if head else t["ink"]
        bold = total or hot or (j == 0 and not head and s.get("lead", True))
        line = (t["ink"], 12700) if head else (t["rule"], 6350)
        if s.get("total") and r == last - 1:
            line = (t["ink"], 12700)
        if r == last:
            line = ("", 0)
        b = (f'<a:lnB w="{line[1]}">{_fill(line[0])}</a:lnB>' if line[0] else '<a:lnB w="0"><a:noFill/></a:lnB>')
        none = "".join(f'<a:{x} w="0"><a:noFill/></a:{x}>' for x in ("lnL", "lnR", "lnT"))
        runs = "".join(f'<a:r><a:rPr lang="en-US" sz="{round((s["size"] - (1 if head else 0)) * 100)}" b="{int(bold or bb)}" dirty="0">'
                       f'{_fill(col)}{_font(t, "body")}</a:rPr><a:t>{e(x)}</a:t></a:r>' for x, bb in bits(c))
        return (f'<a:tc><a:txBody><a:bodyPr/><a:lstStyle/><a:p><a:pPr algn="{s["align"][j]}"/>{runs}</a:p></a:txBody>'
                f'<a:tcPr marL="{_u(.1)}" marR="{_u(.1)}" marT="{_u(.06)}" marB="{_u(.06)}" anchor="{"b" if head else "ctr"}">{none}{b}'
                f'{_fill(t["pale"]) if hot else "<a:noFill/>"}</a:tcPr></a:tc>')
    grid = "".join(f'<a:gridCol w="{_u(w)}"/>' for w in s["widths"])
    trs = "".join(f'<a:tr h="{_u(s["heights"][i])}">' + "".join(cell(c, i, j) for j, c in enumerate(r)) + "</a:tr>"
                  for i, r in enumerate([s["columns"], *s["rows"]]))
    return (f'<a:graphicData uri="http://schemas.openxmlformats.org/drawingml/2006/table"><a:tbl><a:tblPr firstRow="1"/>'
            f'<a:tblGrid>{grid}</a:tblGrid>{trs}</a:tbl></a:graphicData>')


# ---------------------------------------------------------------- a web page

def h(v) -> str:
    return html.escape(str(v), quote=True)


def _rich(text: str) -> str:
    return "".join(f"<b>{h(s)}</b>" if b else h(s) for s, b in bits(text)).replace("\n", "<br>")


def page_html(p: Page) -> str:
    """The same page as absolutely placed boxes, in inches, so a browser scales and prints it."""
    t, out = p.t, ""
    for it in p.items:
        k = it["k"]
        at = f'left:{it["x"]:.3f}in;top:{it["y"]:.3f}in;width:{it["w"]:.3f}in;height:{it["h"]:.3f}in;'
        if k in ("rect", "oval"):
            rad = "50%" if k == "oval" else f'{it["r"]:.3f}in'
            out += (f'<i style="{at}border-radius:{rad};' + (f'background:#{it["fill"]};' if it["fill"] else "")
                    + (f'box-shadow:inset 0 0 0 1px #{it["line"]};' if it["line"] else "") + '"></i>')
        elif k == "shape":
            path = "".join("M" + "L".join(f"{a:.3f} {b:.3f}" for a, b in r) + "Z" for r in it["rings"])
            out += (f'<svg style="{at}" viewBox="0 0 {it["w"]} {it["h"]}" aria-hidden="true"><path d="{path}" fill="#{it["fill"]}" fill-rule="evenodd" '
                    f'stroke="#{it["line"] or it["fill"]}" stroke-width=".007"/></svg>')
        elif k == "rule":
            out += f'<i style="{at}height:{it["wide"]:.2f}pt;margin-top:-{it["wide"] / 2:.2f}pt;background:#{it["fill"]}"></i>'
        elif k == "text":
            just = {"t": "flex-start", "ctr": "center", "b": "flex-end"}[it["anchor"]]
            ps = "".join(
                f'<p style="font:{"700" if q["bold"] else "400"} {q["size"]:.1f}pt/{q["lead"]} {h(look.STACK[t["head"] if q["font"] == "head" else t["body"]])};'
                f'color:#{q["col"]};text-align:{ {"l": "left", "ctr": "center", "r": "right"}[q["align"]] };margin:0 0 {q["after"]:.1f}pt;'
                + ('padding-left:.25in;text-indent:-.25in' if q["bullet"] else "") + '">'
                + (f'<span style="display:inline-block;width:.25in;text-indent:0;color:#{t["word"]}">{h(q["bullet"])}</span>' if q["bullet"] else "")
                + _rich(q["t"]) + "</p>" for q in it["paras"])
            out += f'<div style="{at}justify-content:{just}">{ps}</div>'
        elif k == "image":
            mime = "png" if it["data"][:1] == b"\x89" else "jpeg"
            out += (f'<img alt="{h(it["alt"])}" style="{at}object-fit:cover" src="data:image/{mime};base64,'
                    f'{base64.b64encode(it["data"]).decode()}">')
        elif k == "chart":
            out += f'<div style="{at}">{charts.svg(t, it["spec"], it["w"], it["h"])}</div>'
        elif k == "table":
            out += f'<div style="{at}height:auto">{table_html(t, it["spec"])}</div>'
    return f'<section class="pg" style="width:{p.w}in;height:{p.h}in;background:#{p.bg}">{out}</section>'


def table_html(t: dict, s: dict) -> str:
    last, rows = len(s["rows"]), ""
    for i, r in enumerate([s["columns"], *s["rows"]]):
        head, total, hot = i == 0, s.get("total") and i == last, s.get("highlight") == i
        edge = f'1pt solid #{t["ink"]}' if head or (s.get("total") and i == last - 1) else "0" if i == last else f'.5pt solid #{t["rule"]}'
        cells = "".join(
            f'<td style="text-align:{ {"l": "left", "ctr": "center", "r": "right"}[s["align"][j]] };'
            f'color:#{t["soft"] if head else t["ink"]};font-weight:{700 if total or hot or (j == 0 and not head and s.get("lead", True)) else 400}">{_rich(c)}</td>'
            for j, c in enumerate(r))
        rows += (f'<tr style="height:{s["heights"][i]:.3f}in;border-bottom:{edge};vertical-align:{"bottom" if head else "middle"}'
                 + (f';background:#{t["pale"]}' if hot else "") + f'">{cells}</tr>')
    cols = "".join(f'<col style="width:{w:.3f}in">' for w in s["widths"])
    return (f'<table style="font:400 {s["size"]}pt/1.2 {h(look.STACK[t["body"]])};border-collapse:collapse;table-layout:fixed;'
            f'width:{sum(s["widths"]):.3f}in"><colgroup>{cols}</colgroup>{rows}</table>')


CSS = """*{box-sizing:border-box}html,body{margin:0}.pg{position:relative;overflow:hidden;break-after:page}.pg>*{position:absolute;display:block}
.pg>div{display:flex;flex-direction:column}.pg td{padding:.06in .1in;overflow-wrap:break-word}.pg p{overflow-wrap:break-word}svg{display:block;width:100%;height:100%}"""
