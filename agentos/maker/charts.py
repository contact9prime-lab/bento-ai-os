"""A chart, said once and drawn two ways: a real Office chart with its numbers, and an SVG.

At most four series (a fifth is one nobody can tell apart), one axis, the numbers written on the bars
when there are few enough to read, and one point that can be marked. The Office chart carries its
own small workbook, so Edit Data works in PowerPoint and Word."""
from __future__ import annotations

import html
import math

from .. import stagedoc as D
from . import look

NS = "http://schemas.openxmlformats.org/drawingml/2006/chart"
KINDS = ("bar", "row", "line", "area", "pie")
ALIAS = {"column": "bar", "columns": "bar", "bars": "bar", "hbar": "row", "horizontal": "row", "rows": "row", "lines": "line",
         "donut": "pie", "doughnut": "pie"}
MAX_SERIES, MAX_POINTS = 4, 40


def num(v) -> float | None:
    if isinstance(v, bool):
        return None
    try:
        f = float(str(v).replace(",", "").replace("₹", "").replace("$", "").replace("%", "").strip())
    except (TypeError, ValueError):
        return None
    return f if math.isfinite(f) else None


def clean(c, said: list | None = None) -> dict | None:
    """A chart as given, read field by field. None when there is nothing to draw."""
    said = said if said is not None else []
    if not isinstance(c, dict):
        return None
    kind = str(c.get("type") or c.get("kind") or "bar").lower()
    kind = ALIAS.get(kind, kind)
    if kind not in KINDS:
        said.append(f"a chart can't be a “{kind}”, so it's bars")
        kind = "bar"
    labels = [str(x)[:60] for x in (c.get("labels") or c.get("categories") or [])][:MAX_POINTS]
    raw = c.get("series")
    if not isinstance(raw, list) or not raw:
        raw = [{"name": c.get("title") or "", "values": c.get("values") or c.get("data") or []}]
    if raw and not isinstance(raw[0], dict):
        raw = [{"name": "", "values": raw}]
    series = []
    for s in raw[:MAX_SERIES]:
        vals = [num(v) for v in (s.get("values") or s.get("data") or [])][:len(labels)]
        if any(v is not None for v in vals):
            series.append({"name": str(s.get("name") or "")[:60], "values": vals + [None] * (len(labels) - len(vals))})
    if len(raw) > MAX_SERIES:
        said.append(f"a chart shows {MAX_SERIES} series at most; {len(raw) - MAX_SERIES} left out")
    if not labels or not series:
        said.append("a chart needs labels and numbers for them; it was left out")
        return None
    if kind == "pie":
        series = series[:1]
        if len(labels) > 4 or any((v or 0) < 0 for v in series[0]["values"]):
            kind = "row"                                 # five slices are a bar chart that is hard to read
    if kind in ("bar",) and (max(len(x) for x in labels) > 14 and len(labels) > 5 or len(labels) > 14) and len(series) == 1:
        kind = "row"
    mark = c.get("highlight")
    hi = labels.index(str(mark)) if str(mark) in labels else (mark if isinstance(mark, int) and 0 <= mark < len(labels) else None)
    return {"type": kind, "labels": labels, "series": series, "unit": str(c.get("unit") or "")[:12], "highlight": hi,
            "x": str(c.get("x_label") or "")[:60], "y": str(c.get("y_label") or "")[:60]}


CUR = "$₹£€¥"


def say(v: float | None, unit: str = "", indian: bool = False) -> str:
    if v is None:
        return ""
    s = f"{v:,.0f}" if abs(v) >= 100 or float(v).is_integer() else f"{v:,.2f}".rstrip("0").rstrip(".")
    if unit == "₹" and abs(v) >= 100000 and float(v).is_integer():
        s = lakh(int(v))
    if unit in CUR and unit:
        return ("-" if v < 0 else "") + unit + s.lstrip("-")
    return s + (unit if unit in ("%", "°", "x", "×") else f" {unit}" if unit else "")


def lakh(n: int) -> str:
    """1800000 as 18,00,000."""
    s, neg = str(abs(n)), n < 0
    out = s[-3:]
    s = s[:-3]
    while s:
        out, s = s[-2:] + "," + out, s[:-2]
    return ("-" if neg else "") + out


def _scale(lo: float, hi: float, n: int = 4) -> list[float]:
    lo, hi = min(0.0, lo), max(0.0, hi)
    if hi == lo:
        hi = lo + 1
    raw = (hi - lo) / n
    mag = 10 ** math.floor(math.log10(raw))
    step = next(m * mag for m in (1, 2, 2.5, 5, 10) if m * mag >= raw - 1e-12)
    a, b = math.floor(lo / step + 1e-9), math.ceil(hi / step - 1e-9)
    return [round(i * step, 10) for i in range(a, b + 1)]


def svg(t: dict, c: dict, w: float, h: float, size: float = 12) -> str:
    """The chart at this size in inches, in a 96-to-the-inch box."""
    W, H, S, lab = w * 96, h * 96, c["series"], c["labels"]
    px = size * 96 / 72
    fam = html.escape(look.STACK[t["body"]], quote=True)
    out = []

    def text(x, y, s, anchor="middle", col=None, bold=False, sz=1.0):
        out.append(f'<text x="{x:.1f}" y="{y:.1f}" text-anchor="{anchor}" font-size="{px * sz:.1f}" font-weight="{700 if bold else 400}" '
                   f'fill="#{col or t["soft"]}">{html.escape(str(s))}</text>')

    def wide(s, bold=False):
        return look.width(str(s), size, bold) * 96
    top = 6.0
    if len(S) > 1:
        x = 0.0
        for i, s in enumerate(S):
            out.append(f'<rect x="{x:.1f}" y="{top + 2:.1f}" width="{px * .8:.1f}" height="{px * .8:.1f}" rx="2" fill="#{t["series"][i]}"/>')
            text(x + px * 1.2, top + px * .85, s["name"] or f"Series {i + 1}", "start", t["ink"])
            x += px * 1.2 + wide(s["name"]) + px * 1.6
        top += px * 2.1
    vals = [v for s in S for v in s["values"] if v is not None]
    kind = c["type"]

    def col(i, j):
        if len(S) == 1 and c["highlight"] is not None and j != c["highlight"]:
            return look.mix(t["series"][0], t["bg"], .58)
        return t["series"][i]
    if kind == "pie":
        tot = sum(v or 0 for v in S[0]["values"]) or 1
        r = min(H - top, W) / 2 - 4
        cx, cy, a = W / 2, top + (H - top) / 2, -math.pi / 2
        for j, v in enumerate(S[0]["values"]):
            f = (v or 0) / tot
            b = a + min(f, .99999) * 2 * math.pi
            out.append(f'<path d="M{cx + r * math.cos(a):.1f} {cy + r * math.sin(a):.1f}A{r:.1f} {r:.1f} 0 {int(f > .5)} 1 '
                       f'{cx + r * math.cos(b):.1f} {cy + r * math.sin(b):.1f}L{cx + r * .58 * math.cos(b):.1f} {cy + r * .58 * math.sin(b):.1f}'
                       f'A{r * .58:.1f} {r * .58:.1f} 0 {int(f > .5)} 0 {cx + r * .58 * math.cos(a):.1f} {cy + r * .58 * math.sin(a):.1f}Z" '
                       f'fill="#{t["series"][j]}" stroke="#{t["bg"]}" stroke-width="3"/>')
            a = b
    elif kind == "row":
        left = min(W * .42, max(wide(x) for x in lab) + 10)
        ticks = _scale(min(vals), max(vals))
        lo, hi = ticks[0], max(vals + [0])
        right = max(wide(say(v, c["unit"]), True) for v in vals) + 10
        band = (H - top) / len(lab)
        bh = min(band * .72, 30 * len(S)) / len(S)

        def X(v):
            return left + (v - lo) / ((hi - lo) or 1) * (W - left - right)
        for j, name in enumerate(lab):
            cy = top + band * (j + .5)
            text(left - 10, cy + px * .35, name if wide(name) <= left - 8 else _cut(name, left / (px * .52)), "end", t["ink"])
            for i, s in enumerate(S):
                v = s["values"][j]
                if v is None:
                    continue
                y = cy - bh * len(S) / 2 + i * bh
                x0, x1 = sorted((X(0), X(v)))
                out.append(f'<rect x="{x0:.1f}" y="{y + 1:.1f}" width="{max(1, x1 - x0):.1f}" height="{bh - 2:.1f}" rx="3" fill="#{col(i, j)}"/>')
                text(x1 + 7, y + bh / 2 + px * .35, say(v, c["unit"]), "start", t["ink"], len(S) == 1)
    else:
        ticks = _scale(min(vals), max(vals))
        lo, hi = ticks[0], ticks[-1]
        few = kind == "bar" and len(lab) * len(S) <= 14
        left = 4 if few else max(wide(say(v, c["unit"])) for v in ticks) + 12
        bot = H - px * (3.0 if c["x"] else 1.7)
        head = top + (px * 1.2 if few else px * .5)
        ends = kind != "bar" and len(S) > 1
        right = W - (max(wide(s["name"]) for s in S) + 14 if ends else 6)

        def Y(v):
            return bot - (v - lo) / (hi - lo) * (bot - head)
        for v in ticks:
            if not few:
                out.append(f'<line x1="{left}" x2="{right:.1f}" y1="{Y(v):.1f}" y2="{Y(v):.1f}" stroke="#{t["rule"]}"/>')
                text(left - 9, Y(v) + px * .35, say(v, c["unit"]), "end")
        band = (right - left) / len(lab)
        every = max(1, math.ceil(max(wide(x) for x in lab) * 1.15 / band))
        for j, name in enumerate(lab):
            if j % every == 0:
                text(left + band * (j + .5), bot + px * 1.35, name, "middle", t["ink"] if few else None)
        if c["x"]:
            text((left + right) / 2, H - 3, c["x"])
        if kind == "bar":
            bw = min(band * .66, 92 * len(S)) / len(S)
            for j in range(len(lab)):
                for i, s in enumerate(S):
                    v = s["values"][j]
                    if v is None:
                        continue
                    x = left + band * (j + .5) - bw * len(S) / 2 + i * bw
                    y0, y1 = sorted((Y(0), Y(v)))
                    out.append(f'<rect x="{x + 1:.1f}" y="{y0:.1f}" width="{bw - 2:.1f}" height="{max(1, y1 - y0):.1f}" rx="3" fill="#{col(i, j)}"/>')
                    if few:
                        text(x + bw / 2, (y0 - 7) if v >= 0 else y1 + px * 1.1, say(v, c["unit"]), "middle", t["ink"], len(S) == 1)
        else:
            for i, s in enumerate(S):
                pts = [(left + band * (j + .5), Y(v)) for j, v in enumerate(s["values"]) if v is not None]
                d = "M" + "L".join(f"{x:.1f} {y:.1f}" for x, y in pts)
                if kind == "area":
                    out.append(f'<path d="{d}L{pts[-1][0]:.1f} {Y(0):.1f}L{pts[0][0]:.1f} {Y(0):.1f}Z" fill="#{look.mix(t["series"][i], t["bg"], .78)}"/>')
                out.append(f'<path d="{d}" fill="none" stroke="#{t["series"][i]}" stroke-width="3" stroke-linejoin="round" stroke-linecap="round"/>')
                x, y = pts[-1]
                out.append(f'<circle cx="{x:.1f}" cy="{y:.1f}" r="5" fill="#{t["series"][i]}" stroke="#{t["bg"]}" stroke-width="2"/>')
                last = next(v for v in reversed(s["values"]) if v is not None)
                if not ends:
                    text(x, y - 12, say(last, c["unit"]), "end" if x > right - 60 else "middle", t["ink"], True)
        out.append(f'<line x1="{left}" x2="{right:.1f}" y1="{Y(0):.1f}" y2="{Y(0):.1f}" stroke="#{t["soft"]}"/>')
        if ends:
            at = sorted((Y(next(v for v in reversed(s["values"]) if v is not None)), s["name"]) for s in S)
            prev = -99.0
            for y, name in at:
                y = max(y + px * .35, prev + px * 1.15)
                text(right + 8, y, name, "start", t["ink"])
                prev = y
    words = f"{', '.join(s['name'] for s in S if s['name'])}: " + "; ".join(f"{x} {say(S[0]['values'][j], c['unit'])}" for j, x in enumerate(lab[:12]))
    return f'<svg viewBox="0 0 {W:.0f} {H:.0f}" role="img" aria-label="{html.escape(words, quote=True)}" font-family="{fam}">{"".join(out)}</svg>'


def _cut(s: str, n: float) -> str:
    n = max(4, int(n))
    return s if len(s) <= n else s[:n - 1].rstrip() + "…"


# ---------------------------------------------------------------- the Office chart

def code(unit: str) -> str:
    """The number format a chart or a cell shows this unit with."""
    if unit == "₹":
        return '[>=10000000]"₹"##\\,##\\,##\\,##0;[>=100000]"₹"##\\,##\\,##0;"₹"##,##0'
    if unit in CUR and unit:
        return f'"{unit}"#,##0;-"{unit}"#,##0'
    if unit in ("%", "°", "x", "×"):
        return f'General"{unit}"'
    return f'#,##0" {unit}"' if unit else "General"


def _tx(sz: float, col: str, font: str, bold: bool = False) -> str:
    return (f'<c:txPr><a:bodyPr/><a:lstStyle/><a:p><a:pPr><a:defRPr sz="{round(sz * 100)}" b="{int(bold)}"><a:solidFill><a:srgbClr '
            f'val="{col}"/></a:solidFill><a:latin typeface="{font}"/></a:defRPr></a:pPr><a:endParaRPr lang="en-US"/></a:p></c:txPr>')


def col_name(i: int) -> str:
    s = ""
    i += 1
    while i:
        i, r = divmod(i - 1, 26)
        s = chr(65 + r) + s
    return s


def xml(t: dict, c: dict, size: float = 12, refs: dict | None = None, external: str = "") -> str:
    """The chart part. `refs` says where its numbers live in a sheet ({"cat": "S!$A$2:$A$5", "val": [...], "name": [...]});
    without it they are in the workbook behind the chart (`external`, book())."""
    lab, S, kind = c["labels"], c["series"], c["type"]
    n, fmt = len(lab), D.e(code(c["unit"]))
    refs = refs or {"cat": f"Sheet1!$A$2:$A${n + 1}", "val": [f"Sheet1!${col_name(i + 1)}$2:${col_name(i + 1)}${n + 1}" for i in range(len(S))],
                    "name": [f"Sheet1!${col_name(i + 1)}$1" for i in range(len(S))]}
    few = kind in ("bar", "row") and n * len(S) <= 14 or kind == "row"

    def solid(h):
        return f'<a:solidFill><a:srgbClr val="{h}"/></a:solidFill>'
    cat = (f'<c:cat><c:strRef><c:f>{D.e(refs["cat"])}</c:f><c:strCache><c:ptCount val="{n}"/>'
           + "".join(f'<c:pt idx="{j}"><c:v>{D.e(x)}</c:v></c:pt>' for j, x in enumerate(lab)) + "</c:strCache></c:strRef></c:cat>")
    flags = "".join(f'<c:{x} val="{{{x}}}"/>' for x in ("showLegendKey", "showVal", "showCatName", "showSerName", "showPercent", "showBubbleSize"))
    sers = ""
    for i, s in enumerate(S):
        name = s["name"] or (f"Series {i + 1}" if len(S) > 1 else "Value")
        fill = solid(t["series"][i])
        dpt = ""
        if kind == "pie" or (len(S) == 1 and c["highlight"] is not None):
            for j in range(n):
                h = t["series"][j] if kind == "pie" else (t["series"][0] if j == c["highlight"] else look.mix(t["series"][0], t["bg"], .58))
                dpt += (f'<c:dPt><c:idx val="{j}"/>' + ('<c:invertIfNegative val="0"/>' if kind != "pie" else "") + f'<c:bubble3D val="0"/><c:spPr>{solid(h)}'
                        + (f'<a:ln w="28575">{solid(t["bg"])}</a:ln>' if kind == "pie" else "") + "</c:spPr></c:dPt>")
        sp = (f'<c:spPr><a:ln w="34925" cap="rnd">{fill}<a:round/></a:ln></c:spPr><c:marker><c:symbol val="none"/></c:marker>' if kind == "line"
              else f'<c:spPr>{solid(look.mix(t["series"][i], t["bg"], .72))}<a:ln w="28575">{fill}</a:ln></c:spPr>' if kind == "area"
              else f"<c:spPr>{fill}</c:spPr>" if kind != "pie" else "")
        lbl = ""
        if few and kind != "pie":                     # a ring's names and numbers are written beside it
            f = flags.format(showLegendKey=0, showVal=1, showCatName=0, showSerName=0, showPercent=0, showBubbleSize=0)
            lbl = (f'<c:dLbls><c:numFmt formatCode="{fmt}" sourceLinked="0"/><c:spPr><a:noFill/><a:ln><a:noFill/></a:ln></c:spPr>'
                   + _tx(size, t["ink"], t["body"], len(S) == 1) + f'<c:dLblPos val="outEnd"/>{f}' + "</c:dLbls>")
        val = (f'<c:val><c:numRef><c:f>{D.e(refs["val"][i])}</c:f><c:numCache><c:formatCode>General</c:formatCode><c:ptCount val="{n}"/>'
               + "".join(f'<c:pt idx="{j}"><c:v>{v:g}</c:v></c:pt>' if abs(v) < 1e5 else f'<c:pt idx="{j}"><c:v>{v:.10g}</c:v></c:pt>'
                         for j, v in enumerate(s["values"]) if v is not None) + "</c:numCache></c:numRef></c:val>")
        inv = '<c:invertIfNegative val="0"/>' if kind in ("bar", "row") else ""
        sers += (f'<c:ser><c:idx val="{i}"/><c:order val="{i}"/><c:tx><c:strRef><c:f>{D.e(refs["name"][i])}</c:f><c:strCache><c:ptCount val="1"/>'
                 f'<c:pt idx="0"><c:v>{D.e(name)}</c:v></c:pt></c:strCache></c:strRef></c:tx>{sp}{inv}{dpt}{lbl}{cat}{val}'
                 + ('<c:smooth val="0"/>' if kind == "line" else "") + "</c:ser>")
    ids = '<c:axId val="500"/><c:axId val="501"/>'
    if kind == "pie":
        plot = f'<c:doughnutChart><c:varyColors val="1"/>{sers}<c:firstSliceAng val="0"/><c:holeSize val="58"/></c:doughnutChart>'
    else:
        plot = {"bar": f'<c:barChart><c:barDir val="col"/><c:grouping val="clustered"/><c:varyColors val="0"/>{sers}<c:gapWidth val="55"/>{ids}</c:barChart>',
                "row": f'<c:barChart><c:barDir val="bar"/><c:grouping val="clustered"/><c:varyColors val="0"/>{sers}<c:gapWidth val="45"/>{ids}</c:barChart>',
                "line": f'<c:lineChart><c:grouping val="standard"/><c:varyColors val="0"/>{sers}<c:marker val="1"/>{ids}</c:lineChart>',
                "area": f'<c:areaChart><c:grouping val="standard"/><c:varyColors val="0"/>{sers}{ids}</c:areaChart>'}[kind]
        row = kind == "row"
        tx = _tx(size, t["ink"] if few else t["soft"], t["body"])
        plot += (f'<c:catAx><c:axId val="500"/><c:scaling><c:orientation val="{"maxMin" if row else "minMax"}"/></c:scaling><c:delete val="0"/>'
                 f'<c:axPos val="{"l" if row else "b"}"/>{_title(c["x"], t, size)}<c:numFmt formatCode="General" sourceLinked="0"/><c:majorTickMark val="none"/>'
                 f'<c:minorTickMark val="none"/><c:tickLblPos val="low"/><c:spPr><a:ln w="9525">{"<a:noFill/>" if row else solid(t["soft"])}</a:ln></c:spPr>{tx}'
                 '<c:crossAx val="501"/><c:crosses val="autoZero"/><c:auto val="1"/><c:lblAlgn val="ctr"/><c:lblOffset val="100"/><c:noMultiLvlLbl val="0"/></c:catAx>'
                 f'<c:valAx><c:axId val="501"/><c:scaling><c:orientation val="minMax"/></c:scaling><c:delete val="{int(few)}"/><c:axPos val="{"b" if row else "l"}"/>'
                 + ("" if few else f'<c:majorGridlines><c:spPr><a:ln w="6350">{solid(t["rule"])}</a:ln></c:spPr></c:majorGridlines>')
                 + _title(c["y"], t, size)
                 + f'<c:numFmt formatCode="{fmt}" sourceLinked="0"/><c:majorTickMark val="none"/><c:minorTickMark val="none"/><c:tickLblPos val="nextTo"/>'
                 f'<c:spPr><a:ln><a:noFill/></a:ln></c:spPr>{_tx(size, t["soft"], t["body"])}<c:crossAx val="500"/><c:crosses val="autoZero"/>'
                 '<c:crossBetween val="between"/></c:valAx>')
    legend = f'<c:legend><c:legendPos val="t"/><c:overlay val="0"/>{_tx(size, t["ink"], t["body"])}</c:legend>' if len(S) > 1 else ""
    return (D.HEAD + f'<c:chartSpace xmlns:c="{NS}" xmlns:a="{D.A_NS}" xmlns:r="{D.REL}"><c:roundedCorners val="0"/><c:chart><c:autoTitleDeleted val="1"/>'
            f'<c:plotArea><c:layout/>{plot}<c:spPr><a:noFill/></c:spPr></c:plotArea>{legend}<c:plotVisOnly val="1"/><c:dispBlanksAs val="gap"/></c:chart>'
            f'<c:spPr><a:noFill/><a:ln><a:noFill/></a:ln></c:spPr>{_tx(size, t["soft"], t["body"])}'
            + (f'<c:externalData r:id="{external}"><c:autoUpdate val="0"/></c:externalData>' if external else "") + "</c:chartSpace>")


def _title(s: str, t: dict, size: float) -> str:
    if not s:
        return ""
    pr = f'sz="{round(size * 100)}" b="0"'
    fill = f'<a:solidFill><a:srgbClr val="{t["soft"]}"/></a:solidFill><a:latin typeface="{t["body"]}"/>'
    return (f'<c:title><c:tx><c:rich><a:bodyPr/><a:lstStyle/><a:p><a:pPr><a:defRPr {pr}>{fill}</a:defRPr></a:pPr><a:r><a:rPr lang="en-US" {pr}>{fill}'
            f'</a:rPr><a:t>{D.e(s)}</a:t></a:r></a:p></c:rich></c:tx><c:overlay val="0"/></c:title>')


def book(c: dict) -> bytes:
    """The small workbook behind a chart, so its numbers can be edited."""
    from . import office
    rows = [[""] + [s["name"] or "Value" for s in c["series"]]] + [[x] + [s["values"][j] for s in c["series"]] for j, x in enumerate(c["labels"])]
    return office.plain_xlsx(rows)
