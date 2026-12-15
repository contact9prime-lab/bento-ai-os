"""A Stage story as a real PowerPoint deck: tiles, charts, tables and cards, not photographs.

Asked for as "when we say save, it should give a proper PPT with stage and tiles and everything in
detail". The first deck (stagedoc.pptx) was one photograph of each scene with its caption beside it:
nothing on a slide could be edited, a chart's numbers could not be read back, and a blueprint's parts
were a picture of a list. Here every scene is built from its own data, in PowerPoint's own shapes:

- numbers are tiles (value, unit, label, the change in its colour, the note);
- a chart is a PowerPoint chart with its numbers inside (bar, line, area, pie, scatter);
- a table is a table, paged so every row is on a slide;
- steps are numbered cards, a timeline is dated markers on a line, a film is its shot list;
- a map is its places and values as a table beside the drawing;
- a blueprint is its headline facts, a card per part, a slide per part with everything it says
  (what it does, how, what it is made of, its limits, its numbers, its own parts), how the parts
  connect, and what nobody can tell from outside.

The Stage's drawing still goes in where only a drawing can say it (a map, a picture, a film, a
3D build, a blueprint's sheet): those are the pictures a phone gets (stagestill.py), one painter.
What the agent said over a scene goes in the speaker notes. Every slide with numbers carries its
source, and an illustrative one says so.

Written here with no library, like the rest of stagedoc.py: a deck is a zip of XML. Charts carry
their numbers as literals (no embedded workbook), so PowerPoint and LibreOffice draw them and their
values can be read; "Edit Data" asks to rebuild the sheet.
"""
from __future__ import annotations

from . import stagedoc as D

EMU = D.EMU
W, H = D.SLIDE_W, D.SLIDE_H
M = EMU // 2                                   # margin
TOP = round(1.45 * EMU)                        # below a slide's heading
BOTTOM = H - round(.7 * EMU)                   # above its footer
NIGHT, CARD, EDGE = D.NIGHT, "1C2A40", "2E405C"
INK, PALE, GOLD = D.INK, D.PALE, D.GOLD
UP, DOWN = "8FD19E", "E9886F"
SERIES = ("FFD98A", "6FB7E9", "8FD19E", "E9886F", "B79CE9", "E9C46F", "7FD8D0", "D9A5C9")
C_NS = "http://schemas.openxmlformats.org/drawingml/2006/chart"
CHART_REL = "chart"
TABLE_ROWS = 10                                # rows of a table on one slide
TIMELINE_PER = 6
NATIVE = ("numbers", "chart", "table", "steps", "timeline")   # built in full, no photograph needed
MAX_PART_SLIDES = 12


def e(v) -> str:
    return D.e(v)


# ---------------------------------------------------------------- shapes

def fit_h(paras, w, inset=0, most=None, least=0):
    """About how tall a box must be for its words: a character is about half its size wide, and a line
    is 1.3 times its size tall plus the gap after a paragraph. A card sized to its words, not the slide."""
    width_pt = max(1.0, (w - 2 * inset) / 12700)
    h = 0.0
    for p in paras:
        t, sz = str(p[0]), p[1]
        per = max(1, int(width_pt / (sz * .52)))
        lines = sum(max(1, -(-len(seg) // per)) for seg in (t.split("\n") or [""]))
        h += lines * sz * 1.3 + sz * .3
    out = round(h * 12700 + 2 * inset + .08 * EMU)
    out = max(out, least)
    return min(out, most) if most else out


class Slide:
    def __init__(self, deck: "Deck", heading: str = "", sub: str = ""):
        self.deck, self.shapes, self.rels, self.notes, self.n = deck, [], [], "", 1
        if heading:
            self.text(M, round(.38 * EMU), W - 2 * M, round(.7 * EMU), [(heading, 28, INK, True)], anchor="ctr")
        if sub:
            self.text(M, round(1.02 * EMU), W - 2 * M, round(.38 * EMU), [(sub, 14, PALE, False)])

    def id(self) -> int:
        self.n += 1
        return self.n

    def rel(self, kind: str, target: str) -> str:
        rid = f"rId{len(self.rels) + 2}"           # rId1 is the layout
        self.rels.append((rid, kind, target))
        return rid

    def text(self, x, y, w, h, paras, anchor="t", fill="", line="", shape="rect", align="l", inset=0):
        """A box of text: paras are (text, points, colour, bold) or with a fifth item, the alignment."""
        n = self.id()
        body = ""
        for p in paras:
            t, sz, col, bold = p[:4]
            al = p[4] if len(p) > 4 else align
            body += (f'<a:p><a:pPr algn="{al}"><a:spcAft><a:spcPts val="{round(sz * 30)}"/></a:spcAft></a:pPr><a:r>'
                     f'<a:rPr lang="en-US" sz="{round(sz * 100)}" b="{1 if bold else 0}" dirty="0"><a:solidFill>'
                     f'<a:srgbClr val="{col}"/></a:solidFill></a:rPr><a:t>{e(t)}</a:t></a:r></a:p>')
        fill_x = f'<a:solidFill><a:srgbClr val="{fill}"/></a:solidFill>' if fill else "<a:noFill/>"
        line_x = (f'<a:ln w="12700"><a:solidFill><a:srgbClr val="{line}"/></a:solidFill></a:ln>' if line
                  else "<a:ln><a:noFill/></a:ln>")
        geom = f'<a:prstGeom prst="{shape}"><a:avLst>' + (
            '<a:gd name="adj" fmla="val 8000"/>' if shape == "roundRect" else "") + "</a:avLst></a:prstGeom>"
        ins = round(inset)
        self.shapes.append(
            f'<p:sp><p:nvSpPr><p:cNvPr id="{n}" name="Shape {n}"/><p:cNvSpPr/><p:nvPr/></p:nvSpPr><p:spPr>'
            f'<a:xfrm><a:off x="{round(x)}" y="{round(y)}"/><a:ext cx="{round(w)}" cy="{round(h)}"/></a:xfrm>{geom}'
            f'{fill_x}{line_x}</p:spPr><p:txBody><a:bodyPr wrap="square" lIns="{ins}" tIns="{ins}" rIns="{ins}" '
            f'bIns="{ins}" anchor="{anchor}"><a:normAutofit/></a:bodyPr><a:lstStyle/>{body or "<a:p/>"}</p:txBody></p:sp>')

    def line(self, x1, y1, x2, y2, col=EDGE, wpt=2.0):
        n = self.id()
        x, y, w, h = min(x1, x2), min(y1, y2), abs(x2 - x1), abs(y2 - y1)
        self.shapes.append(
            f'<p:cxnSp><p:nvCxnSpPr><p:cNvPr id="{n}" name="Line {n}"/><p:cNvCxnSpPr/><p:nvPr/></p:nvCxnSpPr>'
            f'<p:spPr><a:xfrm><a:off x="{round(x)}" y="{round(y)}"/><a:ext cx="{round(w)}" cy="{round(h)}"/></a:xfrm>'
            f'<a:prstGeom prst="line"><a:avLst/></a:prstGeom><a:ln w="{round(wpt * 12700)}"><a:solidFill>'
            f'<a:srgbClr val="{col}"/></a:solidFill></a:ln></p:spPr></p:cxnSp>')

    def picture(self, png: bytes, x, y, w, h, top=0.0, bottom=1.0, name=""):
        img = self.deck.media(png)
        rid = self.rel("image", f"../media/{img}")
        n = self.id()
        self.shapes.append(
            f'<p:pic><p:nvPicPr><p:cNvPr id="{n}" name="Picture {n}" descr="{e(name)}"/><p:cNvPicPr>'
            '<a:picLocks noChangeAspect="1"/></p:cNvPicPr><p:nvPr/></p:nvPicPr><p:blipFill>'
            f'<a:blip r:embed="{rid}"/>{D._crop(top, bottom)}<a:stretch><a:fillRect/></a:stretch></p:blipFill><p:spPr>'
            f'<a:xfrm><a:off x="{round(x)}" y="{round(y)}"/><a:ext cx="{round(w)}" cy="{round(h)}"/></a:xfrm>'
            '<a:prstGeom prst="rect"><a:avLst/></a:prstGeom></p:spPr></p:pic>')

    def frame(self, x, y, w, h, graphic: str, name: str):
        n = self.id()
        self.shapes.append(
            f'<p:graphicFrame><p:nvGraphicFramePr><p:cNvPr id="{n}" name="{e(name)} {n}"/><p:cNvGraphicFramePr/>'
            f'<p:nvPr/></p:nvGraphicFramePr><p:xfrm><a:off x="{round(x)}" y="{round(y)}"/>'
            f'<a:ext cx="{round(w)}" cy="{round(h)}"/></p:xfrm><a:graphic>{graphic}</a:graphic></p:graphicFrame>')

    def table(self, x, y, w, cols: list[str], rows: list[list[str]], widths: list[float] | None = None,
              size: int = 12):
        widths = widths or [1.0] * len(cols)
        tot = sum(widths)
        cw = [round(w * k / tot) for k in widths]
        rh = round((size * 2.1 + 6) * 12700)

        def cell(t, head):
            col, fill, b = (GOLD, EDGE, 1) if head else (INK, CARD, 0)
            return (f'<a:tc><a:txBody><a:bodyPr/><a:lstStyle/><a:p><a:r><a:rPr lang="en-US" sz="{size * 100}" '
                    f'b="{b}" dirty="0"><a:solidFill><a:srgbClr val="{col}"/></a:solidFill></a:rPr><a:t>{e(t)}</a:t>'
                    f'</a:r></a:p></a:txBody><a:tcPr marL="91440" marR="91440" marT="45720" marB="45720">'
                    f'<a:lnL w="6350"><a:solidFill><a:srgbClr val="{NIGHT}"/></a:solidFill></a:lnL>'
                    f'<a:lnR w="6350"><a:solidFill><a:srgbClr val="{NIGHT}"/></a:solidFill></a:lnR>'
                    f'<a:lnT w="6350"><a:solidFill><a:srgbClr val="{NIGHT}"/></a:solidFill></a:lnT>'
                    f'<a:lnB w="6350"><a:solidFill><a:srgbClr val="{NIGHT}"/></a:solidFill></a:lnB>'
                    f'<a:solidFill><a:srgbClr val="{fill}"/></a:solidFill></a:tcPr></a:tc>')
        grid = "".join(f'<a:gridCol w="{c}"/>' for c in cw)
        trs = "".join(f'<a:tr h="{rh}">' + "".join(cell(c, i == 0) for c in r) + "</a:tr>"
                      for i, r in enumerate([cols] + rows))
        tbl = (f'<a:graphicData uri="http://schemas.openxmlformats.org/drawingml/2006/table"><a:tbl>'
               f'<a:tblPr firstRow="1" bandRow="1"/><a:tblGrid>{grid}</a:tblGrid>{trs}</a:tbl></a:graphicData>')
        self.frame(x, y, w, rh * (len(rows) + 1), tbl, "Table")

    def chart(self, x, y, w, h, xml: str):
        name = self.deck.add_chart(xml)
        rid = self.rel(CHART_REL, f"../charts/{name}")
        self.frame(x, y, w, h, f'<a:graphicData uri="{C_NS}"><c:chart xmlns:c="{C_NS}" r:id="{rid}"/></a:graphicData>',
                   "Chart")

    def foot(self, text: str):
        n = len(self.deck.slides) + 1
        line = " · ".join(t for t in (text, str(n)) if t)
        self.text(M, H - round(.55 * EMU), W - 2 * M, round(.32 * EMU), [(line, 10, PALE, False)])

    def xml(self) -> str:
        return D._slide("".join(self.shapes))


class Deck:
    def __init__(self):
        self.slides: list[Slide] = []
        self.images: dict[str, bytes] = {}
        self.charts: dict[str, str] = {}

    def media(self, png: bytes) -> str:
        for k, v in self.images.items():
            if v is png or v == png:
                return k
        name = f"image{len(self.images) + 1}.png"
        self.images[name] = png
        return name

    def add_chart(self, xml: str) -> str:
        name = f"chart{len(self.charts) + 1}.xml"
        self.charts[name] = xml
        return name

    def slide(self, heading: str = "", sub: str = "") -> Slide:
        s = Slide(self, heading, sub)
        return s

    def add(self, s: Slide, foot: str = "", notes: str = "") -> None:
        s.foot(foot)
        s.notes = notes
        self.slides.append(s)


# ---------------------------------------------------------------- charts

def _txpr(sz: int = 1100, col: str = PALE) -> str:
    return (f'<c:txPr><a:bodyPr/><a:lstStyle/><a:p><a:pPr><a:defRPr sz="{sz}"><a:solidFill><a:srgbClr val="{col}"/>'
            '</a:solidFill></a:defRPr></a:pPr><a:endParaRPr lang="en-US"/></a:p></c:txPr>')


def _n(v):
    return int(v) if isinstance(v, float) and v.is_integer() else v


def _lit(tag: str, vals: list, num: bool) -> str:
    pts = "".join(f'<c:pt idx="{i}"><c:v>{e(_n(v) if num else v)}</c:v></c:pt>' for i, v in enumerate(vals) if v is not None)
    kind = "numLit" if num else "strLit"
    fmt = "<c:formatCode>General</c:formatCode>" if num else ""
    return f"<c:{tag}><c:{kind}>{fmt}<c:ptCount val=\"{len(vals)}\"/>{pts}</c:{kind}></c:{tag}>"


def _axis_title(t: str) -> str:
    if not t:
        return ""
    return (f'<c:title><c:tx><c:rich><a:bodyPr/><a:lstStyle/><a:p><a:pPr><a:defRPr sz="1100" b="0"><a:solidFill>'
            f'<a:srgbClr val="{PALE}"/></a:solidFill></a:defRPr></a:pPr><a:r><a:rPr lang="en-US" sz="1100" b="0">'
            f'<a:solidFill><a:srgbClr val="{PALE}"/></a:solidFill></a:rPr><a:t>{e(t)}</a:t></a:r></a:p></c:rich>'
            '</c:tx><c:overlay val="0"/></c:title>')


def _num(v) -> float | None:
    try:
        return float(v)
    except (TypeError, ValueError):
        return None


def chart_xml(sc: dict) -> str:
    """A PowerPoint chart of the scene's own numbers."""
    ct = sc.get("chart_type") or "line"
    series = sc.get("series") or []
    xs: list = []
    for s in series:
        for x, _y in s["points"]:
            if x not in xs:
                xs.append(x)
    numeric_x = all(_num(x) is not None for x in xs)
    if ct == "scatter" and not numeric_x:
        ct = "line"
    grid = (f'<c:majorGridlines><c:spPr><a:ln w="6350"><a:solidFill><a:srgbClr val="{EDGE}"/></a:solidFill></a:ln>'
            '</c:spPr></c:majorGridlines>')
    axln = f'<c:spPr><a:ln w="9525"><a:solidFill><a:srgbClr val="{EDGE}"/></a:solidFill></a:ln></c:spPr>'

    def ser(i, s):
        col = SERIES[i % len(SERIES)]
        by = {x: y for x, y in s["points"]}
        name = f'<c:tx><c:v>{e(s.get("name") or f"Series {i + 1}")}</c:v></c:tx>'
        if ct == "pie":
            dpts = "".join(f'<c:dPt><c:idx val="{k}"/><c:bubble3D val="0"/><c:spPr><a:solidFill><a:srgbClr '
                           f'val="{SERIES[k % len(SERIES)]}"/></a:solidFill><a:ln w="12700"><a:solidFill>'
                           f'<a:srgbClr val="{NIGHT}"/></a:solidFill></a:ln></c:spPr></c:dPt>'
                           for k in range(len(s["points"])))
            lbl = ('<c:dLbls><c:numFmt formatCode="General" sourceLinked="0"/><c:spPr><a:noFill/><a:ln><a:noFill/>'
                   f'</a:ln></c:spPr>{_txpr(1100, INK)}<c:showLegendKey val="0"/><c:showVal val="0"/>'
                   '<c:showCatName val="1"/><c:showSerName val="0"/><c:showPercent val="1"/><c:showBubbleSize val="0"/>'
                   '<c:showLeaderLines val="1"/></c:dLbls>')
            return (f'<c:ser><c:idx val="{i}"/><c:order val="{i}"/>{name}{dpts}{lbl}'
                    + _lit("cat", [str(x) for x, _ in s["points"]], False)
                    + _lit("val", [y for _, y in s["points"]], True) + "</c:ser>")
        if ct == "scatter":
            return (f'<c:ser><c:idx val="{i}"/><c:order val="{i}"/>{name}<c:spPr><a:ln w="19050"><a:noFill/></a:ln>'
                    f'</c:spPr><c:marker><c:symbol val="circle"/><c:size val="6"/><c:spPr><a:solidFill><a:srgbClr '
                    f'val="{col}"/></a:solidFill></c:spPr></c:marker>'
                    + _lit("xVal", [_num(x) for x, _ in s["points"]], True)
                    + _lit("yVal", [y for _, y in s["points"]], True) + '<c:smooth val="0"/></c:ser>')
        fill = (f'<c:spPr><a:solidFill><a:srgbClr val="{col}"/></a:solidFill></c:spPr>' if ct == "bar"
                else f'<c:spPr><a:solidFill><a:srgbClr val="{col}"><a:alpha val="45000"/></a:srgbClr></a:solidFill>'
                     f'<a:ln w="22225"><a:solidFill><a:srgbClr val="{col}"/></a:solidFill></a:ln></c:spPr>' if ct == "area"
                else f'<c:spPr><a:ln w="28575" cap="rnd"><a:solidFill><a:srgbClr val="{col}"/></a:solidFill>'
                     '<a:round/></a:ln></c:spPr><c:marker><c:symbol val="none"/></c:marker>')
        few = len(xs) <= 16 and ct == "bar"
        lbl = ('<c:dLbls><c:spPr><a:noFill/><a:ln><a:noFill/></a:ln></c:spPr>' + _txpr(1000, INK)
               + '<c:showLegendKey val="0"/><c:showVal val="1"/><c:showCatName val="0"/><c:showSerName val="0"/>'
               '<c:showPercent val="0"/><c:showBubbleSize val="0"/></c:dLbls>') if few else ""
        return (f'<c:ser><c:idx val="{i}"/><c:order val="{i}"/>{name}{fill}{lbl}'
                + _lit("cat", [str(x) for x in xs], False)
                + _lit("val", [by.get(x) for x in xs], True)
                + ('<c:smooth val="0"/>' if ct == "line" else "") + "</c:ser>")

    sers = "".join(ser(i, s) for i, s in enumerate(series))
    axes = ('<c:axId val="500"/><c:axId val="501"/>')
    unit = sc.get("unit") or ""
    ylab = sc.get("y_label") or ""
    if unit and unit not in ylab:
        ylab = f"{ylab} ({unit})" if ylab else unit
    if ct == "pie":
        plot = f'<c:pieChart><c:varyColors val="1"/>{sers}<c:firstSliceAng val="0"/></c:pieChart>'
    else:
        if ct == "bar":
            body = (f'<c:barChart><c:barDir val="{"bar" if len(xs) > 12 and len(series) == 1 else "col"}"/>'
                    f'<c:grouping val="clustered"/><c:varyColors val="0"/>{sers}<c:gapWidth val="60"/>{axes}</c:barChart>')
        elif ct == "area":
            body = f'<c:areaChart><c:grouping val="standard"/><c:varyColors val="0"/>{sers}{axes}</c:areaChart>'
        elif ct == "scatter":
            body = f'<c:scatterChart><c:scatterStyle val="lineMarker"/><c:varyColors val="0"/>{sers}{axes}</c:scatterChart>'
        else:
            body = (f'<c:lineChart><c:grouping val="standard"/><c:varyColors val="0"/>{sers}'
                    f'<c:marker val="1"/>{axes}</c:lineChart>')
        horiz = ct == "bar" and len(xs) > 12 and len(series) == 1
        catpos, valpos = ("l", "b") if horiz else ("b", "l")
        if ct == "scatter":
            cat = (f'<c:valAx><c:axId val="500"/><c:scaling><c:orientation val="minMax"/></c:scaling><c:delete val="0"/>'
                   f'<c:axPos val="b"/>{_axis_title(sc.get("x_label") or "")}<c:numFmt formatCode="General" sourceLinked="0"/>'
                   f'<c:majorTickMark val="out"/><c:minorTickMark val="none"/><c:tickLblPos val="nextTo"/>{axln}{_txpr()}'
                   '<c:crossAx val="501"/><c:crosses val="autoZero"/><c:crossBetween val="midCat"/></c:valAx>')
        else:
            skip = max(1, len(xs) // 12)
            cat = (f'<c:catAx><c:axId val="500"/><c:scaling><c:orientation val="{"maxMin" if horiz else "minMax"}"/>'
                   f'</c:scaling><c:delete val="0"/><c:axPos val="{catpos}"/>{_axis_title(sc.get("x_label") or "")}'
                   f'<c:numFmt formatCode="General" sourceLinked="0"/><c:majorTickMark val="none"/>'
                   f'<c:minorTickMark val="none"/><c:tickLblPos val="nextTo"/>{axln}{_txpr()}<c:crossAx val="501"/>'
                   f'<c:crosses val="autoZero"/><c:auto val="1"/><c:lblAlgn val="ctr"/><c:lblOffset val="100"/>'
                   f'<c:tickLblSkip val="{skip}"/><c:noMultiLvlLbl val="0"/></c:catAx>')
        val = (f'<c:valAx><c:axId val="501"/><c:scaling><c:orientation val="minMax"/></c:scaling><c:delete val="0"/>'
               f'<c:axPos val="{valpos}"/>{grid}{_axis_title(ylab)}<c:numFmt formatCode="General" sourceLinked="0"/>'
               f'<c:majorTickMark val="none"/><c:minorTickMark val="none"/><c:tickLblPos val="nextTo"/>'
               f'<c:spPr><a:ln><a:noFill/></a:ln></c:spPr>{_txpr()}<c:crossAx val="500"/><c:crosses val="autoZero"/>'
               f'<c:crossBetween val="{"between" if ct == "bar" else "midCat"}"/></c:valAx>')
        plot = body + cat + val
    legend = (f'<c:legend><c:legendPos val="{"r" if ct == "pie" else "t"}"/><c:overlay val="0"/>{_txpr(1100, INK)}</c:legend>'
              if len(series) > 1 or ct == "pie" else "")
    return (D.HEAD + f'<c:chartSpace xmlns:c="{C_NS}" xmlns:a="{D.A_NS}" xmlns:r="{D.REL}">'
            '<c:roundedCorners val="0"/><c:chart><c:autoTitleDeleted val="1"/>'
            f'<c:plotArea><c:layout/>{plot}<c:spPr><a:noFill/></c:spPr></c:plotArea>{legend}'
            '<c:plotVisOnly val="1"/><c:dispBlanksAs val="gap"/></c:chart>'
            '<c:spPr><a:noFill/><a:ln><a:noFill/></a:ln></c:spPr>'
            f'{_txpr(1100, PALE)}</c:chartSpace>')


# ---------------------------------------------------------------- the scenes

def _source(sc: dict) -> str:
    return D._source(sc)


def _cut(t, n: int) -> str:
    t = " ".join(str(t or "").split())
    if len(t) <= n:
        return t
    cut = t[:n].rsplit(" ", 1)[0]
    return (cut or t[:n]).rstrip(",;:") + "…"


def _notes(sc: dict) -> str:
    return "\n".join(x for x in (sc.get("say"), sc.get("caption")) if x)


def _delta_col(d: str) -> str:
    d = str(d or "").strip()
    if d[:1] in ("-", "−", "▼", "↓"):
        return DOWN
    if d[:1] in ("+", "▲", "↑"):
        return UP
    return PALE


def _grid(n: int, most: int = 4) -> tuple[int, int]:
    cols = n if n <= most else (3 if n in (5, 6, 9) else most)
    return cols, -(-n // cols)


def tiles(deck: Deck, sc: dict, heading: str):
    items = sc["items"]
    s = deck.slide(heading, _cut(sc.get("caption"), 160))
    cols, rows = _grid(len(items))
    gap = round(.22 * EMU)
    cw = (W - 2 * M - gap * (cols - 1)) / cols
    ch = min(round(2.9 * EMU), (BOTTOM - TOP - gap * (rows - 1)) / rows)
    y0 = TOP + max(0, (BOTTOM - TOP - rows * ch - gap * (rows - 1)) / 2.6)
    big = 40 if rows == 1 else 30 if rows == 2 else 24
    for i, it in enumerate(items):
        r, c = divmod(i, cols)
        x, y = M + c * (cw + gap), y0 + r * (ch + gap)
        paras = [(it["label"], 13, PALE, False),
                 (f'{it["value"]}{(" " + it["unit"]) if it["unit"] and it["unit"][:1].isalpha() else it["unit"]}',
                  big, GOLD, True)]
        if it.get("delta"):
            paras.append((it["delta"], 14, _delta_col(it["delta"]), True))
        if it.get("note"):
            paras.append((_cut(it["note"], 110), 11, INK, False))
        s.text(x, y, cw, ch, paras, anchor="ctr", fill=CARD, line=EDGE, shape="roundRect", inset=round(.16 * EMU))
    deck.add(s, _source(sc), _notes(sc))


def chart(deck: Deck, sc: dict, heading: str):
    s = deck.slide(heading, _cut(sc.get("caption"), 160))
    marks = sc.get("marks") or []
    w = W - 2 * M - (round(3.4 * EMU) if marks else 0)
    s.chart(M, TOP, w, BOTTOM - TOP, chart_xml(sc))
    if marks:
        u = sc.get("unit") or ""
        paras = [("Marked on it", 14, GOLD, True)] + [
            (_cut(m["text"], 90) + (f" ({m['y']:g}{u})" if isinstance(m.get("y"), (int, float)) else
                                     f" ({m['x']})" if m.get("x") is not None else ""), 12, INK, False)
            for m in marks[:10]]
        s.text(M + w + round(.25 * EMU), TOP, round(3.15 * EMU),
               fit_h(paras, round(3.15 * EMU), round(.14 * EMU), BOTTOM - TOP), paras, fill=CARD, line=EDGE,
               shape="roundRect", inset=round(.14 * EMU))
    deck.add(s, _source(sc), _notes(sc))


def table(deck: Deck, sc: dict, heading: str):
    rows, cols = sc["rows"], sc["columns"]
    pages = [rows[i:i + TABLE_ROWS] for i in range(0, len(rows), TABLE_ROWS)] or [[]]
    longest = [max([len(str(c)) for c in [cols[j]] + [r[j] if j < len(r) else "" for r in rows]] + [4])
               for j in range(len(cols))]
    widths = [min(30, max(6, n)) for n in longest]
    for k, page in enumerate(pages):
        head = heading + (f" ({k + 1} of {len(pages)})" if len(pages) > 1 else "")
        s = deck.slide(head, _cut(sc.get("caption"), 160) if k == 0 else "")
        body = [[_cut(r[j] if j < len(r) else "", 60) for j in range(len(cols))] for r in page]
        s.table(M, TOP, W - 2 * M, cols, body, widths, 12 if len(cols) <= 5 else 11)
        deck.add(s, _source(sc), _notes(sc) if k == 0 else "")


def steps(deck: Deck, sc: dict, heading: str):
    items, ordered = sc["items"], sc.get("ordered", True)
    s = deck.slide(heading, _cut(sc.get("caption"), 160))
    cols, rows = _grid(len(items), 4 if len(items) != 6 else 3)
    gap = round(.22 * EMU)
    cw = (W - 2 * M - gap * (cols - 1)) / cols
    room = (BOTTOM - TOP - gap * (rows - 1)) / rows
    tw = cw - round(.4 * EMU) - (round(.62 * EMU) if ordered else 0)
    need = max(fit_h([(_cut(it["title"], 80), 15, "", True), (_cut(it.get("text"), 190), 12, "", False),
                      (_cut(it.get("note"), 110), 11, "", False)], tw) for it in items) + round(.24 * EMU)
    ch = min(room, max(round(1.2 * EMU), need))
    for i, it in enumerate(items):
        r, c = divmod(i, cols)
        x, y = M + c * (cw + gap), TOP + r * (ch + gap)
        s.text(x, y, cw, ch, [], fill=CARD, line=EDGE, shape="roundRect")
        badge = round(.5 * EMU)
        if ordered:
            s.text(x + round(.14 * EMU), y + round(.14 * EMU), badge, badge, [(str(i + 1), 16, NIGHT, True, "ctr")],
                   anchor="ctr", fill=GOLD, shape="ellipse")
        tx = x + round(.14 * EMU) + (badge + round(.12 * EMU) if ordered else 0)
        paras = [(_cut(it["title"], 80), 15 if rows < 3 else 13, INK, True)]
        if it.get("text"):
            paras.append((_cut(it["text"], 190), 12 if rows < 3 else 11, PALE, False))
        if it.get("note"):
            paras.append((_cut(it["note"], 110), 11, GOLD, False))
        s.text(tx, y + round(.12 * EMU), x + cw - tx - round(.14 * EMU), ch - round(.24 * EMU), paras)
    deck.add(s, _source(sc), _notes(sc))


def timeline(deck: Deck, sc: dict, heading: str):
    ev = sc["events"]
    pages = [ev[i:i + TIMELINE_PER] for i in range(0, len(ev), TIMELINE_PER)]
    for k, page in enumerate(pages):
        head = heading + (f" ({k + 1} of {len(pages)})" if len(pages) > 1 else "")
        s = deck.slide(head, _cut(sc.get("caption"), 160) if k == 0 else "")
        ly = TOP + round(1.25 * EMU)
        s.line(M, ly, W - M, ly, EDGE, 3)
        step = (W - 2 * M) / len(page)
        for i, e_ in enumerate(page):
            cx = M + step * i + step / 2
            dot = round(.26 * EMU)
            s.text(cx - dot / 2, ly - dot / 2, dot, dot, [], fill=GOLD, shape="ellipse")
            s.text(cx - step / 2 + 40000, TOP + round(.2 * EMU), step - 80000, round(.75 * EMU),
                   [(e_["when"], 16, GOLD, True, "ctr")], anchor="b")
            paras = [(_cut(e_["label"], 70), 14, INK, True, "ctr")]
            if e_.get("note"):
                paras.append((_cut(e_["note"], 150), 11, PALE, False, "ctr"))
            cwid = step - 80000
            s.text(cx - step / 2 + 40000, ly + round(.35 * EMU), cwid,
                   max(fit_h(q, cwid, round(.1 * EMU), BOTTOM - ly - round(.4 * EMU), round(1.0 * EMU))
                       for q in [[(_cut(x_["label"], 70), 14, "", True), (_cut(x_.get("note"), 150), 11, "", False)]
                                 for x_ in page]), paras,
                   fill=CARD, line=EDGE, shape="roundRect", inset=round(.1 * EMU))
        deck.add(s, _source(sc), _notes(sc) if k == 0 else "")


def _pictured(deck: Deck, pages: list[dict], heading: str, side: list | None, sc: dict, notes: str):
    """The Stage's own drawing of a scene, a tall one over several slides, with words or a table beside it."""
    done = False
    for pg in pages:
        if not pg.get("png"):
            continue
        cuts = D.bands(pg["w"], pg["h"])
        for ci, (a, b) in enumerate(cuts):
            head = (pg.get("title") or heading) + (f" ({ci + 1} of {len(cuts)})" if len(cuts) > 1 else "")
            s = deck.slide(head)
            beside = side if (side and not done and ci == 0) else None
            boxw = round((7.3 if beside else 12.3) * EMU)
            hgt = BOTTOM - TOP
            ratio = pg["w"] / (pg["h"] * (b - a))
            w = min(boxw, round(hgt * ratio))
            h = round(w / ratio)
            x = M + (boxw - w) // 2 if beside else (W - w) // 2
            s.picture(pg["png"], x, TOP + (hgt - h) // 2, w, h, a, b, head)
            if beside:
                beside(s, M + boxw + round(.25 * EMU), W - M - (M + boxw + round(.25 * EMU)))
            deck.add(s, _source(sc), notes if not done else "")
            done = True
    return done


def with_unit(v, u: str) -> str:
    """A number with its unit, as the Stage writes it: '2.6 h', '14%', '$3'."""
    if not isinstance(v, (int, float)):
        return ""
    u = (u or "").strip()
    if not u:
        return f"{v:g}"
    if u in ("$", "£", "€", "¥", "₹"):
        return f"{u}{v:g}"
    return f"{v:g} {u}" if u[:1].isalpha() else f"{v:g}{u}"


def map_(deck: Deck, sc: dict, heading: str, pages: list[dict]):
    u = sc.get("unit") or ""
    rows = [[p["label"] or f"{p['lat']:.1f}, {p['lon']:.1f}", with_unit(p.get("value"), u), _cut(p.get("note"), 90)]
            for p in sc.get("points") or []]
    rows += [[r["country"], with_unit(r.get("value"), u), _cut(r.get("label"), 90)] for r in sc.get("regions") or []]
    has_val = any(r[1] for r in rows)
    has_note = any(r[2] for r in rows)
    cols = ["Place"] + (["Value"] if has_val else []) + (["What it means"] if has_note else [])
    body = [[r[0]] + ([r[1]] if has_val else []) + ([r[2]] if has_note else []) for r in rows]

    def side(s, x, w):
        s.table(x, TOP, w, cols, [[f"{i + 1}. {b[0]}"] + b[1:] for i, b in enumerate(body[:9])],
                [3, 2, 5][:len(cols)] if has_val else [3, 6][:len(cols)], 10)
    shown = _pictured(deck, pages[:1], heading, side if body else None, sc, _notes(sc))
    rest = body[9:] if shown else body
    if rest:
        start = 10 if shown else 1
        for k in range(0, len(rest), TABLE_ROWS):
            s = deck.slide(heading + (" (the places)" if shown else ""), _cut(sc.get("caption"), 160) if not shown else "")
            s.table(M, TOP, W - 2 * M, cols, [[f"{start + k + i}. {b[0]}"] + b[1:] for i, b in
                                              enumerate(rest[k:k + TABLE_ROWS])], [3, 2, 6][:len(cols)], 12)
            deck.add(s, _source(sc), _notes(sc) if not shown and k == 0 else "")


def film(deck: Deck, sc: dict, heading: str, pages: list[dict]):
    _pictured(deck, pages[:1], heading, None, sc, _notes(sc))
    rows = []
    for i, sh in enumerate(sc["shots"], 1):
        what = sh["subject"] + (f": {sh['value']:g}{sh.get('unit') or ''}" if isinstance(sh.get("value"), (int, float)) else "")
        if sh.get("items"):
            what += " (" + ", ".join(f"{it['label']} {it['value']:g}" for it in sh["items"][:6]) + ")"
        rows.append([str(i), f"{sh['seconds']} s", sh["camera"], _cut(what, 70), _cut(sh.get("text"), 110)])
    for k in range(0, len(rows), TABLE_ROWS):
        s = deck.slide(heading + ": the shots", _cut(sc.get("caption"), 160) if k == 0 else "")
        s.table(M, TOP, W - 2 * M, ["#", "Length", "Camera", "What is shown", "Said over it"], rows[k:k + TABLE_ROWS],
                [1, 2, 2, 5, 7], 12)
        deck.add(s, _source(sc), "")


# ---------------------------------------------------------------- a blueprint, in detail

def _facts_line(facts: list) -> str:
    from . import stage
    return " · ".join(f"{f['label']} {stage.bp_value(f)}".strip() for f in facts)


def blueprint(deck: Deck, sc: dict, heading: str, pages: list[dict]):
    from . import stage
    subject = sc.get("subject") or heading
    unit = sc.get("unit") or ""
    names = {p["id"]: p["name"] for p, _ in stage.bp_walk(sc.get("parts") or [])}
    # the whole: what it is and its headline numbers
    facts = sc.get("facts") or []
    s = deck.slide(subject, _cut(sc.get("caption"), 160))
    if facts:
        cols, rows = _grid(len(facts))
        gap = round(.2 * EMU)
        cw = (W - 2 * M - gap * (cols - 1)) / cols
        ch = min(round(1.6 * EMU), (BOTTOM - TOP - round(1.4 * EMU) - gap * (rows - 1)) / max(1, rows))
        for i, f in enumerate(facts):
            r, c = divmod(i, cols)
            s.text(M + c * (cw + gap), TOP + r * (ch + gap), cw, ch,
                   [(f["label"], 12, PALE, False, "ctr"), (stage.bp_value(f), 26 if rows == 1 else 20, GOLD, True, "ctr")],
                   anchor="ctr", fill=CARD, line=EDGE, shape="roundRect", inset=round(.1 * EMU))
        y = TOP + rows * (ch + gap)
    else:
        y = TOP
    top = sc.get("parts") or []
    lines = [(f"{len(top)} main parts, {len(names)} in all", 16, INK, True)]
    lines += [(f"{p['name']}: {_cut(p.get('role'), 120)}" if p.get("role") else p["name"], 13, PALE, False)
              for p in top[:8]]
    s.text(M, y + round(.1 * EMU), W - 2 * M, BOTTOM - y - round(.1 * EMU), lines)
    deck.add(s, _source(sc), _notes(sc))
    # its drawing and its 3D form, as the Stage draws them
    _pictured(deck, [pg for pg in pages if pg.get("mode") in ("look", "model")][:2], subject, None, sc, "")
    # the parts, a card each
    cols, rows = _grid(min(len(top), 12))
    gap = round(.18 * EMU)
    cw = (W - 2 * M - gap * (cols - 1)) / cols
    ch = min((BOTTOM - TOP - gap * (rows - 1)) / max(1, rows), round(2.6 * EMU))
    s = deck.slide(f"{subject}: the parts")
    for i, p in enumerate(top[:12]):
        r, c = divmod(i, cols)
        paras = [(p["name"], 14 if rows < 3 else 12, GOLD, True)]
        if p.get("role"):
            paras.append((_cut(p["role"], 110 if rows < 3 else 70), 11, INK, False))
        if p.get("facts"):
            paras.append((_cut(_facts_line(p["facts"][:3]), 90), 10, PALE, False))
        tag = " · ".join(x for x in (p.get("certainty") if p.get("certainty") not in ("", "known") else "",
                                     p.get("status") if p.get("status") not in ("", "ok") else "",
                                     (f"{len(p['parts'])} part{'s' if len(p['parts']) != 1 else ''} inside") if p.get("parts") else "") if x)
        if tag:
            paras.append((tag, 10, PALE, False))
        s.text(M + c * (cw + gap), TOP + r * (ch + gap), cw, ch, paras, fill=CARD, line=EDGE, shape="roundRect",
               inset=round(.12 * EMU))
    deck.add(s, _source(sc), "")
    # a slide per main part, with everything it says
    # a part with nothing past its card (a name, a role, a number or two) is already said in full there
    full = [p for p in top if any(p.get(k) for k in ("detail", "how", "made_of", "limits", "steps", "parts", "evidence"))
            or len(p.get("facts") or []) >= 3 or p.get("unknowns")]
    for p in full[:MAX_PART_SLIDES]:
        s = deck.slide(f"{subject}: {p['name']}", _cut(p.get("role"), 170))
        left = []
        for label, key, n in (("What it is", "detail", 380), ("How it works", "how", 380),
                              ("Made of", "made_of", 160), ("Its limits", "limits", 220), ("Like", "like", 140),
                              ("Evidence", "evidence", 180)):
            if p.get(key):
                left += [(label, 12, GOLD, True), (_cut(p[key], n), 12, INK, False)]
        if p.get("steps"):
            left += [("In order", 12, GOLD, True)] + [(f"{i}. {_cut(x, 110)}", 11, INK, False)
                                                      for i, x in enumerate(p["steps"][:6], 1)]
        right = []
        if p.get("facts"):
            right += [("Numbers", 12, GOLD, True)] + [(f"{f['label']}: {stage.bp_value(f)}", 12, INK, False)
                                                      for f in p["facts"][:8]]
        span = f"{p.get('from')}–{p.get('to')}{unit}" if p.get("from") is not None and p.get("to") is not None else ""
        if span:
            right += [("Where it sits", 12, GOLD, True), (span, 12, INK, False)]
        if p.get("parts"):
            right += [(f"Inside it ({len(p['parts'])})", 12, GOLD, True)] + [
                (f"{q['name']}" + (f": {_cut(q.get('role'), 70)}" if q.get("role") else ""), 11, INK, False)
                for q in p["parts"][:8]]
        if p.get("unknowns"):
            right += [("Not known", 12, GOLD, True)] + [(_cut(u, 100), 11, PALE, False) for u in p["unknowns"][:3]]
        sure = " · ".join(x for x in (f"how sure: {p['certainty']}" if p.get("certainty") not in (None, "", "known") else "",
                                      f"status: {p['status']}" if p.get("status") and p["status"] != "ok" else "") if x)
        if sure:
            right += [(sure, 10, PALE, False)]
        half = (W - 2 * M - round(.3 * EMU)) / 2
        ins = round(.16 * EMU)
        if left:
            lw = half if right else W - 2 * M
            s.text(M, TOP, lw, fit_h(left, lw, ins, BOTTOM - TOP), left, fill=CARD, line=EDGE,
                   shape="roundRect", inset=ins)
        if right:
            x = M + half + round(.3 * EMU) if left else M
            rw = half if left else W - 2 * M
            s.text(x, TOP, rw, fit_h(right, rw, ins, BOTTOM - TOP), right, fill=CARD, line=EDGE,
                   shape="roundRect", inset=ins)
        deck.add(s, p.get("source") and f"Source: {p['source']}" or _source(sc), "")
    if len(full) > MAX_PART_SLIDES:
        s = deck.slide(f"{subject}: the other parts")
        s.text(M, TOP, W - 2 * M, BOTTOM - TOP, [(f"{q['name']}: {_cut(q.get('role'), 120)}", 12, INK, False)
                                                  for q in full[MAX_PART_SLIDES:]])
        deck.add(s, _source(sc), "")
    # how the parts connect
    links = sc.get("links") or []
    for k in range(0, len(links), TABLE_ROWS):
        s = deck.slide(f"{subject}: how it works")
        s.table(M, TOP, W - 2 * M, ["From", "To", "What passes", "Kind"],
                [[names.get(ln["from"], ln["from"]), names.get(ln["to"], ln["to"]), ln.get("verb") or "",
                  ln.get("kind") or ""] for ln in links[k:k + TABLE_ROWS]], [4, 4, 4, 2], 12)
        deck.add(s, _source(sc), "")
    if sc.get("unknowns"):
        s = deck.slide(f"{subject}: what nobody outside can know")
        paras = [(f"• {u}", 15, INK, False) for u in sc["unknowns"]]
        s.text(M, TOP, W - 2 * M, fit_h(paras, W - 2 * M, round(.2 * EMU), BOTTOM - TOP), paras,
               fill=CARD, line=EDGE, shape="roundRect", inset=round(.2 * EMU))
        deck.add(s, _source(sc), "")


# ---------------------------------------------------------------- the deck

def build(doc: dict) -> bytes:
    deck = Deck()
    s = deck.slide()
    s.text(M, round(2.0 * EMU), W - 2 * M, round(1.9 * EMU), [(doc["title"], 40, INK, True)], anchor="b")
    sub = ([(doc["question"], 20, PALE, False)] if doc["question"] and doc["question"] != doc["title"] else [])
    s.text(M, round(4.1 * EMU), W - 2 * M, round(1.6 * EMU), sub + [(D._byline(doc), 14, GOLD, False)])
    if not doc["drawn"]:
        s.text(M, round(6.1 * EMU), W - 2 * M, round(.5 * EMU), [(
            "This machine had no browser to draw the pictures, so maps and drawings are given in words.",
            12, PALE, False)])
    deck.slides.append(s)
    scenes = doc.get("scenes") or []
    if len(scenes) >= 3:
        s = deck.slide("In this story")
        s.text(M, TOP, W - 2 * M, BOTTOM - TOP,
               [(f"{i}. {sc.get('title') or sc.get('subject') or sc['kind']}", 18, INK, False)
                for i, sc in enumerate(scenes, 1)])
        deck.add(s)
    for si, sc in enumerate(scenes):
        heading = sc.get("title") or sc.get("subject") or sc["kind"].title()
        pages = [pg for pg in doc["pages"] if pg.get("scene") == si]
        k = sc["kind"]
        try:
            if k == "numbers":
                tiles(deck, sc, heading)
            elif k == "chart":
                chart(deck, sc, heading)
            elif k == "table":
                table(deck, sc, heading)
            elif k == "steps":
                steps(deck, sc, heading)
            elif k == "timeline":
                timeline(deck, sc, heading)
            elif k == "map":
                map_(deck, sc, heading, pages)
            elif k == "film":
                film(deck, sc, heading, pages)
            elif k == "blueprint":
                blueprint(deck, sc, heading, pages)
            else:
                raise LookupError(k)
        except LookupError:
            words = [w for pg in pages for w in pg.get("words") or []]
            if not _pictured(deck, pages, heading, (lambda s, x, w: s.text(x, TOP, w, BOTTOM - TOP,
                                                                           [(t, 14, INK, False) for t in words[:12]]))
                             if words else None, sc, _notes(sc)):
                s = deck.slide(heading, _cut(sc.get("caption"), 160))
                s.text(M, TOP, W - 2 * M, BOTTOM - TOP, [(t, 15, INK, False) for t in words[:14]])
                deck.add(s, _source(sc), _notes(sc))
    return package(deck, doc)


def _notes_xml(text: str) -> str:
    paras = "".join(f'<a:p><a:r><a:rPr lang="en-US" dirty="0"/><a:t>{e(t)}</a:t></a:r></a:p>'
                    for t in text.splitlines() if t.strip()) or "<a:p/>"
    return (D.HEAD + f'<p:notes {D._P_NS}><p:cSld><p:spTree>{D._TREE}<p:sp><p:nvSpPr><p:cNvPr id="2" name="Notes"/>'
            '<p:cNvSpPr><a:spLocks noGrp="1"/></p:cNvSpPr><p:nvPr><p:ph type="body" idx="1"/></p:nvPr></p:nvSpPr>'
            f'<p:spPr/><p:txBody><a:bodyPr/><a:lstStyle/>{paras}</p:txBody></p:sp></p:spTree></p:cSld>'
            '<p:clrMapOvr><a:masterClrMapping/></p:clrMapOvr></p:notes>')


_NOTES_MASTER = (D.HEAD + f'<p:notesMaster {D._P_NS}><p:cSld><p:spTree>{D._TREE}<p:sp><p:nvSpPr>'
                 '<p:cNvPr id="2" name="Notes"/><p:cNvSpPr><a:spLocks noGrp="1"/></p:cNvSpPr><p:nvPr>'
                 '<p:ph type="body" idx="1"/></p:nvPr></p:nvSpPr><p:spPr><a:xfrm><a:off x="685800" y="4400550"/>'
                 '<a:ext cx="5486400" cy="3600450"/></a:xfrm><a:prstGeom prst="rect"><a:avLst/></a:prstGeom></p:spPr>'
                 '<p:txBody><a:bodyPr/><a:lstStyle/><a:p/></p:txBody></p:sp></p:spTree></p:cSld>'
                 '<p:clrMap bg1="lt1" tx1="dk1" bg2="lt2" tx2="dk2" accent1="accent1" accent2="accent2" '
                 'accent3="accent3" accent4="accent4" accent5="accent5" accent6="accent6" hlink="hlink" '
                 'folHlink="folHlink"/></p:notesMaster>')


def package(deck: Deck, doc: dict) -> bytes:
    slides = deck.slides
    ns = len(slides)
    ct = "application/vnd.openxmlformats-officedocument."
    parts = {
        "[Content_Types].xml": D.HEAD + '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
        '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
        '<Default Extension="xml" ContentType="application/xml"/><Default Extension="png" ContentType="image/png"/>'
        f'<Override PartName="/ppt/presentation.xml" ContentType="{ct}presentationml.presentation.main+xml"/>'
        f'<Override PartName="/ppt/slideMasters/slideMaster1.xml" ContentType="{ct}presentationml.slideMaster+xml"/>'
        f'<Override PartName="/ppt/slideLayouts/slideLayout1.xml" ContentType="{ct}presentationml.slideLayout+xml"/>'
        f'<Override PartName="/ppt/notesMasters/notesMaster1.xml" ContentType="{ct}presentationml.notesMaster+xml"/>'
        f'<Override PartName="/ppt/theme/theme1.xml" ContentType="{ct}theme+xml"/>'
        f'<Override PartName="/ppt/theme/theme2.xml" ContentType="{ct}theme+xml"/>'
        '<Override PartName="/docProps/core.xml" ContentType="application/vnd.openxmlformats-package.core-properties+xml"/>'
        + "".join(f'<Override PartName="/ppt/slides/slide{i + 1}.xml" ContentType="{ct}presentationml.slide+xml"/>'
                  for i in range(ns))
        + "".join(f'<Override PartName="/ppt/notesSlides/notesSlide{i + 1}.xml" ContentType="{ct}presentationml.'
                  'notesSlide+xml"/>' for i, s in enumerate(slides) if s.notes)
        + "".join(f'<Override PartName="/ppt/charts/{n}" ContentType="{ct}drawingml.chart+xml"/>' for n in deck.charts)
        + "</Types>",
        "_rels/.rels": D.HEAD + f'<Relationships xmlns="{D.PKG_REL}"><Relationship Id="rId1" Type="{D.REL}/officeDocument" '
        'Target="ppt/presentation.xml"/><Relationship Id="rId2" Type="http://schemas.openxmlformats.org/package/2006/'
        'relationships/metadata/core-properties" Target="docProps/core.xml"/></Relationships>',
        "docProps/core.xml": D._core(doc),
        "ppt/presentation.xml": D.HEAD + f'<p:presentation {D._P_NS}><p:sldMasterIdLst><p:sldMasterId id="2147483648" '
        f'r:id="rId1"/></p:sldMasterIdLst><p:notesMasterIdLst><p:notesMasterId r:id="rId{ns + 3}"/></p:notesMasterIdLst>'
        '<p:sldIdLst>' + "".join(f'<p:sldId id="{256 + i}" r:id="rId{i + 2}"/>' for i in range(ns))
        + f'</p:sldIdLst><p:sldSz cx="{W}" cy="{H}"/><p:notesSz cx="6858000" cy="9144000"/></p:presentation>',
        "ppt/_rels/presentation.xml.rels": D._rels(
            [("rId1", "slideMaster", "slideMasters/slideMaster1.xml")]
            + [(f"rId{i + 2}", "slide", f"slides/slide{i + 1}.xml") for i in range(ns)]
            + [(f"rId{ns + 2}", "theme", "theme/theme1.xml"),
               (f"rId{ns + 3}", "notesMaster", "notesMasters/notesMaster1.xml")]),
        "ppt/theme/theme1.xml": D._THEME,
        "ppt/theme/theme2.xml": D._THEME,
        "ppt/notesMasters/notesMaster1.xml": _NOTES_MASTER,
        "ppt/notesMasters/_rels/notesMaster1.xml.rels": D._rels([("rId1", "theme", "../theme/theme2.xml")]),
        "ppt/slideMasters/slideMaster1.xml": D.HEAD + f'<p:sldMaster {D._P_NS}><p:cSld>{D._BG}<p:spTree>{D._TREE}'
        f'</p:spTree></p:cSld>{D._CLR}<p:sldLayoutIdLst><p:sldLayoutId id="2147483649" r:id="rId1"/></p:sldLayoutIdLst>'
        '<p:txStyles><p:titleStyle/><p:bodyStyle/><p:otherStyle/></p:txStyles></p:sldMaster>',
        "ppt/slideMasters/_rels/slideMaster1.xml.rels": D._rels(
            [("rId1", "slideLayout", "../slideLayouts/slideLayout1.xml"), ("rId2", "theme", "../theme/theme1.xml")]),
        "ppt/slideLayouts/slideLayout1.xml": D.HEAD + f'<p:sldLayout {D._P_NS} type="blank" preserve="1">'
        f'<p:cSld name="Blank"><p:spTree>{D._TREE}</p:spTree></p:cSld><p:clrMapOvr><a:masterClrMapping/></p:clrMapOvr>'
        '</p:sldLayout>',
        "ppt/slideLayouts/_rels/slideLayout1.xml.rels": D._rels([("rId1", "slideMaster", "../slideMasters/slideMaster1.xml")]),
    }
    for i, s in enumerate(slides):
        rels = [("rId1", "slideLayout", "../slideLayouts/slideLayout1.xml")] + list(s.rels)
        if s.notes:
            rels.append((f"rId{len(rels) + 1}", "notesSlide", f"../notesSlides/notesSlide{i + 1}.xml"))
            parts[f"ppt/notesSlides/notesSlide{i + 1}.xml"] = _notes_xml(s.notes)
            parts[f"ppt/notesSlides/_rels/notesSlide{i + 1}.xml.rels"] = D._rels(
                [("rId1", "notesMaster", "../notesMasters/notesMaster1.xml"), ("rId2", "slide", f"../slides/slide{i + 1}.xml")])
        parts[f"ppt/slides/slide{i + 1}.xml"] = s.xml()
        parts[f"ppt/slides/_rels/slide{i + 1}.xml.rels"] = D._rels(rels)
    for name, xml in deck.charts.items():
        parts[f"ppt/charts/{name}"] = xml
    for name, data in deck.images.items():
        parts[f"ppt/media/{name}"] = data
    return D._zip(parts)
