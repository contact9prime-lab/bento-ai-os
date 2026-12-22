"""Spreadsheets that calculate: the agent names things, this file finds the cells.

A sheet is a title, a few named numbers at the top (the ones a person changes are coloured), then a
table whose columns have a type, then a total and charts. Formulas are written with those names, so
no agent ever counts rows; every one is worked out here before the file is saved (formula.py), and
one that can't work is said, by name, instead of being delivered."""
from __future__ import annotations

import datetime
import re

from .. import stagedoc as D
from . import canvas, charts, formula, look, office

TYPES = ("text", "number", "money", "percent", "date", "check")
MAX_ROWS, MAX_COLS, MAX_SHEETS = 5000, 24, 12
S_NS = office.S_NS
_NAME = re.compile(r"[^A-Za-z0-9_]+")


def name_of(label: str) -> str:
    n = _NAME.sub("_", str(label).strip()).strip("_")
    return ("_" + n if not n or n[0].isdigit() or re.fullmatch(r"[A-Za-z]{1,3}\d+|[RrCc]", n) else n)[:60]


def value(v, typ: str):
    """A cell's own value: a number, a day as Excel counts them, words, or a formula as written."""
    if v is None or v == "":
        return None
    if isinstance(v, str) and v.startswith("="):
        return v
    if typ == "date":
        try:
            return (datetime.date.fromisoformat(str(v)[:10]) - formula.EPOCH).days
        except ValueError:
            return str(v)
    if typ in ("number", "money", "percent"):
        n = charts.num(v)
        if n is None:
            return str(v)
        return n / 100 if typ == "percent" and (isinstance(v, str) and "%" in v or abs(n) > 1.5) else n
    return v if isinstance(v, (int, float)) and not isinstance(v, bool) else ("Yes" if v is True else "" if v is False else str(v)[:2000])


class Sheet:
    def __init__(self, name: str, raw: dict, cur: str, said: list):
        self.name, self.title, self.note = name, str(raw.get("title") or "")[:160], str(raw.get("note") or "")[:300]
        self.cols, self.top, self.rows, self.charts, self.said = [], [], [], [], said
        for c in (raw.get("columns") or [])[:MAX_COLS]:
            c = c if isinstance(c, dict) else {"name": c}
            typ = str(c.get("type") or "text").lower()
            self.cols.append({"name": str(c.get("name") or c.get("title") or f"Column {len(self.cols) + 1}")[:60], "type": typ if typ in TYPES else "text",
                              "cur": str(c.get("currency") or cur)[:4], "total": str(c.get("total") or "").lower(), "formula": str(c.get("formula") or ""),
                              "options": [str(o)[:60] for o in (c.get("options") or [])][:40], "input": bool(c.get("input"))})
        for x in (raw.get("numbers") or raw.get("top") or raw.get("inputs") or [])[:24]:
            if isinstance(x, dict) and x.get("label"):
                typ = str(x.get("type") or "number").lower()
                f = isinstance(x.get("value"), str) and x["value"].startswith("=")
                self.top.append({"label": str(x["label"])[:80], "value": x.get("value"), "type": typ if typ in TYPES else "number", "cur": str(x.get("currency") or cur)[:4],
                                 "note": str(x.get("note") or "")[:160], "name": name_of(x.get("name") or x["label"]), "input": bool(x.get("input", not f)), "big": bool(x.get("big"))})
        for r in (raw.get("rows") or [])[:MAX_ROWS]:
            if isinstance(r, dict):
                low = {str(k).lower(): v for k, v in r.items()}
                r = [low.get(c["name"].lower()) for c in self.cols]
            r = list(r)[:len(self.cols)] if isinstance(r, list) else [r]
            r += [None] * (len(self.cols) - len(r))
            self.rows.append([c["formula"] if c["formula"] and (v is None or v == "") else v for v, c in zip(r, self.cols, strict=True)])
        if len(raw.get("rows") or []) > MAX_ROWS:
            said.append(f"“{name}” holds {MAX_ROWS} rows; the rest were left out")
        extra = raw.get("spare")
        self.spare = min(200, int(extra)) if isinstance(extra, int) and not isinstance(extra, bool) and extra > 0 else 0
        self.raw_charts = [c for c in (raw.get("charts") or []) if isinstance(c, dict)][:4]
        # where things go: a title, its note, the numbers, a gap, the table
        self.r_top = 1 + bool(self.title) + bool(self.note) + bool(self.title or self.note)
        self.r_head = self.r_top + len(self.top) + (1 if self.top else 0)
        self.r_first = self.r_head + 1
        self.n = len(self.rows) + self.spare
        self.r_last = self.r_first + max(0, self.n - 1)
        self.has_total = any(c["total"] for c in self.cols) and self.n
        self.r_total = self.r_last + 1

    def col(self, name: str) -> int:
        n = name.strip().lower()
        for i, c in enumerate(self.cols):
            if c["name"].lower() == n:
                return i
        raise formula.Bad(f"there is no column called “{name.strip()}”")

    def whole(self, i: int, sheet: str = "") -> str:
        c = charts.col_name(i)
        return f"{sheet}${c}${self.r_first}:${c}${self.r_last}"


class Workbook:
    def __init__(self, title: str, raw: list, t: dict, said: list, *, by="", date="", currency="₹"):
        self.title, self.t, self.said, self.by, self.date = title, t, said, by, date
        self.sheets: list[Sheet] = []
        for i, s in enumerate((raw if isinstance(raw, list) else [])[:MAX_SHEETS], 1):
            if not isinstance(s, dict):
                continue
            nm = re.sub(r"[\[\]:*?/\\']", " ", str(s.get("name") or s.get("title") or f"Sheet {i}")).strip()[:31] or f"Sheet {i}"
            while nm.lower() in {x.name.lower() for x in self.sheets}:
                nm = nm[:28] + f" {i}"
            self.sheets.append(Sheet(nm, s, currency, said))
        self.sheets = [s for s in self.sheets if s.cols or s.top]
        if not self.sheets:
            raise ValueError("a spreadsheet needs at least one sheet with columns and rows")
        self.book = formula.Book()
        for s in self.sheets:
            for j, x in enumerate(s.top):
                while x["name"] in self.book.names:
                    x["name"] += "_2"
                self.book.names[x["name"]] = (s.name, 1, s.r_top + j)
        self.wrong: list[str] = []
        for s in self.sheets:
            for j, x in enumerate(s.top):
                self._put(s, 0, s.r_top + j, x["label"])
                self._put(s, 1, s.r_top + j, value(x["value"], x["type"]), x["label"], None)
            for i, c in enumerate(s.cols):
                self._put(s, i, s.r_head, c["name"])
                for k in range(s.n):
                    v = s.rows[k][i] if k < len(s.rows) else (c["formula"] or None)
                    self._put(s, i, s.r_first + k, value(v, c["type"]), c["name"], s.r_first + k)
                if s.has_total:
                    f = {"sum": "SUM", "average": "AVERAGE", "avg": "AVERAGE", "count": "COUNTA", "max": "MAX", "min": "MIN", "true": "SUM", "1": "SUM"}.get(c["total"])
                    v = f"={f}({s.whole(i)})" if f else c["total"] if c["total"].startswith("=") else ("Total" if i == 0 else None)
                    self._put(s, i, s.r_total, v, c["name"] + "'s total", None)
        for (sheet, c, r), v in list(self.book.cells.items()):
            if isinstance(v, str) and v.startswith("="):
                try:
                    self.book.value(sheet, c, r)
                except (formula.Bad, RecursionError) as e:
                    self.book.done[(sheet, c, r)] = "#VALUE!"
                    self.wrong.append(f"{sheet}!{charts.col_name(c)}{r} ({v[:70]}): {e}")
        for s in self.sheets:
            for c in s.raw_charts:
                self._chart(s, c)

    def _put(self, s: Sheet, c: int, r: int, v, what="", row=None):
        if isinstance(v, str) and v.startswith("="):
            try:
                v = self.resolve(s, v, row)
            except formula.Bad as e:
                self.wrong.append(f"{s.name}, {what}: {v[:80]}: {e}")
                v = "#NAME?"
        self.book.cells[(s.name, c, r)] = v

    def resolve(self, s: Sheet, f: str, row) -> str:
        """[Column] is this row's cell, or the whole column inside a function that takes many; Sheet![Column] is another sheet's."""
        many = re.compile(r"\b(SUM|AVERAGE|MIN|MAX|COUNT|COUNTA|SUMIF|SUMIFS|COUNTIF|COUNTIFS|AVERAGEIF|SUMPRODUCT|MEDIAN)\s*\($", re.I)

        def one(m):
            sh, at = m.group(1), m.group(2)
            o = s
            if sh:
                want = sh.strip("'!").strip("'").lower()
                o = next((x for x in self.sheets if x.name.lower() == want), None)
                if not o:
                    raise formula.Bad(f"there is no sheet called “{sh.strip(chr(39) + '!')}”")
            i = o.col(at)
            depth, k = 0, m.start()
            inside = row is None or bool(sh)
            while k > 0 and not inside:                     # inside SUM( … ) it means the column
                k -= 1
                if f[k] == ")":
                    depth += 1
                elif f[k] == "(":
                    if depth:
                        depth -= 1
                    elif many.search(f[:k + 1]):
                        # the condition of SUMIF is a cell of this row: SUMIF([Kind], [Name], [Cost]) with [Name] here
                        fn = many.search(f[:k + 1]).group(1).upper()
                        arg = f[k + 1:m.start()].count(",") if "(" not in f[k + 1:m.start()] else 0
                        inside = not (fn in ("SUMIF", "COUNTIF", "AVERAGEIF") and arg == 1 or fn == "SUMIFS" and arg and arg % 2 == 0 or fn == "COUNTIFS" and arg % 2 == 1)
                        break
            pre = f"'{o.name}'!" if o is not s else ""
            return o.whole(i, pre) if inside else f"{pre}{charts.col_name(i)}{row}"
        out = re.sub(r"((?:'[^']+'|[A-Za-z_][\w ]*)!)?\[([^\[\]]+)\]", one, f)
        known = {n.lower(): n for n in self.book.names}

        def named(m):                                      # "Total budget" said as it is labelled, or by its name
            return known.get(name_of(m.group(1)).lower()) or m.group(0)
        return re.sub(r"\{([^{}]+)\}", named, out)

    def _chart(self, s: Sheet, c: dict):
        try:
            li = s.col(str(c.get("labels") or s.cols[0]["name"]))
            vs = c.get("values") or c.get("series") or [next(x["name"] for x in s.cols if x["type"] in ("money", "number", "percent"))]
            vi = [s.col(str(v)) for v in (vs if isinstance(vs, list) else [vs])[:charts.MAX_SERIES]]
        except (formula.Bad, StopIteration) as e:
            self.said.append(f"a chart on “{s.name}” was left out: {e or 'there are no numbers to draw'}")
            return
        rows = range(s.r_first, s.r_first + len(s.rows))
        labels = [formula.text(self.shown(s, li, r)) for r in rows]
        spec = charts.clean({"type": c.get("type") or "bar", "labels": labels, "unit": {"money": s.cols[vi[0]]["cur"]}.get(s.cols[vi[0]]["type"], ""),
                             "series": [{"name": s.cols[i]["name"], "values": [self.book.value(s.name, i, r) for r in rows]} for i in vi]}, self.said)
        if not spec:
            return
        if spec["type"] == "pie":
            spec["type"] = "row"
        n, pre = s.r_first + len(spec["labels"]) - 1, f"'{s.name}'!"
        refs = {"cat": f"{pre}${charts.col_name(li)}${s.r_first}:${charts.col_name(li)}${n}", "val": [f"{pre}${charts.col_name(i)}${s.r_first}:${charts.col_name(i)}${n}" for i in vi],
                "name": [f"{pre}${charts.col_name(i)}${s.r_head}" for i in vi]}
        s.charts.append({"spec": spec, "refs": refs, "title": str(c.get("title") or "")[:120]})

    def shown(self, s: Sheet, i: int, r: int) -> str:
        """A table cell as a person sees it."""
        return show(self.book.value(s.name, i, r), s.cols[i]["type"], s.cols[i]["cur"])

    # -------------------------------------------------------------- Excel

    def xlsx(self) -> bytes:
        t = self.t
        self.fmts, self.xfs, self.fonts, self.fills, self.borders = {}, [], [], [], []
        base = f'<name val="{t["body"]}"/>'
        self.fonts.append(f'<font><sz val="11"/><color rgb="FF{t["ink"]}"/>{base}</font>')
        self.fills += ['<fill><patternFill patternType="none"/></fill>', '<fill><patternFill patternType="gray125"/></fill>']
        self.borders.append("<border><left/><right/><top/><bottom/><diagonal/></border>")
        self.xf()
        parts, over, wrels, k = {}, [], [], 0
        for i, s in enumerate(self.sheets, 1):
            rel = [("rId1", "drawing", f"../drawings/drawing{i}.xml")] if s.charts else []
            parts[f"xl/worksheets/sheet{i}.xml"] = self._sheet(s, i == 1)
            over.append((f"xl/worksheets/sheet{i}.xml", "spreadsheetml.worksheet"))
            wrels.append((f"rId{i}", "worksheet", f"worksheets/sheet{i}.xml"))
            if rel:
                parts[f"xl/worksheets/_rels/sheet{i}.xml.rels"] = D._rels(rel)
                crels = []
                for j, c in enumerate(s.charts, 1):
                    k += 1
                    parts[f"xl/charts/chart{k}.xml"] = charts.xml({**t, "bg": "FFFFFF"}, c["spec"], 10, refs=c["refs"])
                    over.append((f"xl/charts/chart{k}.xml", "drawingml.chart"))
                    crels.append((f"rId{j}", "chart", f"../charts/chart{k}.xml"))
                parts[f"xl/drawings/drawing{i}.xml"], parts[f"xl/drawings/_rels/drawing{i}.xml.rels"] = self._drawing(s), D._rels(crels)
                over.append((f"xl/drawings/drawing{i}.xml", "drawing"))
        n = len(self.sheets)
        wrels += [(f"rId{n + 1}", "styles", "styles.xml"), (f"rId{n + 2}", "theme", "theme/theme1.xml")]
        names = "".join(f"<definedName name=\"{nm}\">'{D.e(sh)}'!${charts.col_name(c)}${r}</definedName>" for nm, (sh, c, r) in sorted(self.book.names.items()))
        names += "".join(f"<definedName name=\"_xlnm.Print_Titles\" localSheetId=\"{i}\">'{D.e(s.name)}'!${s.r_head}:${s.r_head}</definedName>" for i, s in enumerate(self.sheets) if s.cols)
        fm = "".join(f'<numFmt numFmtId="{i}" formatCode="{D.e(c)}"/>' for c, i in self.fmts.items())
        parts["xl/styles.xml"] = (D.HEAD + f'<styleSheet xmlns="{S_NS}">' + (f'<numFmts count="{len(self.fmts)}">{fm}</numFmts>' if fm else "")
                                  + "".join(f'<{tag} count="{len(v)}">{"".join(v)}</{tag}>' for tag, v in (("fonts", self.fonts), ("fills", self.fills), ("borders", self.borders)))
                                  + '<cellStyleXfs count="1"><xf numFmtId="0" fontId="0" fillId="0" borderId="0"/></cellStyleXfs>'
                                  + f'<cellXfs count="{len(self.xfs)}">{"".join(self.xfs)}</cellXfs><cellStyles count="1"><cellStyle name="Normal" xfId="0" builtinId="0"/></cellStyles>'
                                  + f'<dxfs count="2"><dxf><font><color rgb="FFB3261E"/></font></dxf><dxf><fill><patternFill><bgColor rgb="FF{t["panel"]}"/></patternFill></fill></dxf></dxfs></styleSheet>')
        return D._zip({
            "[Content_Types].xml": office.types([("xl/workbook.xml", "spreadsheetml.sheet.main"), ("xl/styles.xml", "spreadsheetml.styles"), ("xl/theme/theme1.xml", "theme"), *over]),
            "_rels/.rels": office.root("xl/workbook.xml"), "docProps/core.xml": office.core(self.title, self.by, datetime.date.today().isoformat()),
            "xl/workbook.xml": D.HEAD + f'<workbook xmlns="{S_NS}" xmlns:r="{D.REL}"><bookViews><workbookView activeTab="0"/></bookViews><sheets>'
            + "".join(f'<sheet name="{D.e(s.name)}" sheetId="{i}" r:id="rId{i}"/>' for i, s in enumerate(self.sheets, 1)) + "</sheets>"
            + (f"<definedNames>{names}</definedNames>" if names else "") + '<calcPr calcId="191029" fullCalcOnLoad="1"/></workbook>',
            "xl/_rels/workbook.xml.rels": D._rels(wrels), "xl/theme/theme1.xml": office.theme({**t, "bg": "FFFFFF"}), **parts})

    def _i(self, kind: list, x: str) -> int:
        if x not in kind:
            kind.append(x)
        return kind.index(x)

    def xf(self, *, fmt="", size=11, bold=False, col="", fill="", bottom="", heavy=False, align="", head=False, wrap=False, top=False) -> int:
        t = self.t
        font = (f'<font>{"<b/>" if bold else ""}<sz val="{size}"/><color rgb="FF{col or t["ink"]}"/><name val="{t["head"] if head else t["body"]}"/></font>')
        fl = f'<fill><patternFill patternType="solid"><fgColor rgb="FF{fill}"/><bgColor indexed="64"/></patternFill></fill>' if fill else self.fills[0]
        bd = (f'<border><left/><right/><top/><bottom style="{"medium" if heavy else "thin"}"><color rgb="FF{bottom}"/></bottom><diagonal/></border>' if bottom else self.borders[0])
        nid = 0
        if fmt:
            nid = self.fmts.setdefault(fmt, 164 + len(self.fmts))
        al = (f' horizontal="{align}" indent="1"' if align in ("left", "right") and not (fmt.endswith("_)")) else f' horizontal="{align}"' if align else "") + (' wrapText="1"' if wrap else "")
        x = (f'<xf numFmtId="{nid}" fontId="{self._i(self.fonts, font)}" fillId="{self._i(self.fills, fl)}" borderId="{self._i(self.borders, bd)}" xfId="0" '
             f'applyNumberFormat="1" applyFont="1" applyFill="1" applyBorder="1" applyAlignment="1"><alignment vertical="{"top" if top else "center"}"{al}/></xf>')
        return self._i(self.xfs, x)

    def _cell(self, s: Sheet, c: int, r: int, st: int) -> str:
        v, ref = self.book.cells.get((s.name, c, r)), f"{charts.col_name(c)}{r}"
        if v is None or v == "":
            return f'<c r="{ref}" s="{st}"/>'
        if isinstance(v, str) and v.startswith("="):
            got = self.book.done.get((s.name, c, r))
            if isinstance(got, bool):
                return f'<c r="{ref}" s="{st}" t="b"><f>{D.e(v[1:])}</f><v>{int(got)}</v></c>'
            if isinstance(got, (int, float)):
                return f'<c r="{ref}" s="{st}"><f>{D.e(v[1:])}</f><v>{got:.12g}</v></c>'
            return f'<c r="{ref}" s="{st}" t="str"><f>{D.e(v[1:])}</f><v>{D.e(got if got is not None else "")}</v></c>'
        if isinstance(v, (int, float)):
            return f'<c r="{ref}" s="{st}"><v>{v:.12g}</v></c>'
        return f'<c r="{ref}" s="{st}" t="inlineStr"><is><t xml:space="preserve">{D.e(v)}</t></is></c>'

    def widths(self, s: Sheet) -> list[float]:
        out = []
        for i in range(max(len(s.cols), 3 if s.top else 0)):
            w = 9.0
            if i < len(s.cols):
                seen = [self.shown(s, i, r) for r in range(s.r_first, s.r_first + min(len(s.rows), 300))]
                w = max([len(s.cols[i]["name"]) * 1.12 + 5, *(len(x) * 1.08 + 4.5 for x in seen)] + ([len(self.shown(s, i, s.r_total)) * 1.2 + 2.5] if s.has_total else []))
            if s.top and i < 2:
                w = max(w, *(len(x["label"]) * 1.1 + 2 if i == 0 else len(show(self.book.value(s.name, 1, s.r_top + j), x["type"], x["cur"])) * (1.5 if x["big"] else 1.1) + 3
                             for j, x in enumerate(s.top)))
            out.append(min(52.0, max(9.0, w)))
        return out

    def _sheet(self, s: Sheet, first: bool) -> str:
        t, rows = self.t, {}
        soft, rule = t["soft"], t["rule"]
        put = rows.setdefault
        r = 1
        if s.title:
            put(r, [28, ""])[1] += f'<c r="A{r}" s="{self.xf(size=18, bold=True, head=True)}" t="inlineStr"><is><t>{D.e(s.title)}</t></is></c>'
            r += 1
        if s.note:
            put(r, [18, ""])[1] += f'<c r="A{r}" s="{self.xf(size=10, col=soft)}" t="inlineStr"><is><t>{D.e(s.note)}</t></is></c>'
        for j, x in enumerate(s.top):
            r = s.r_top + j
            size = 16 if x["big"] else 11
            row = self._cell(s, 0, r, self.xf(col=t["ink"] if x["big"] else soft, bold=x["big"], bottom=rule))
            row += self._cell(s, 1, r, self.xf(fmt=fmt_of(x["type"], x["cur"], self.book.value(s.name, 1, r)), size=size, bold=x["big"] or not x["input"], align="right", bottom=rule,
                                               fill="FFF6D6" if x["input"] else "", col=t["word"] if x["big"] else ""))
            if x["note"]:
                row += f'<c r="C{r}" s="{self.xf(size=10, col=soft)}" t="inlineStr"><is><t>{D.e(x["note"])}</t></is></c>'
            put(r, [26 if x["big"] else 20, ""])[1] += row
        if s.cols:
            put(s.r_head, [24, ""])[1] += "".join(self._cell(s, i, s.r_head, self.xf(bold=True, col=t["on"], fill=t["accent"], align="right" if c["type"] in ("number", "money", "percent") else "left"))
                                                  for i, c in enumerate(s.cols))
            for k in range(s.n):
                r = s.r_first + k
                put(r, [19, ""])[1] += "".join(self._cell(s, i, r, self.xf(
                    fmt=_quiet(fmt_of(c["type"], c["cur"], self.book.value(s.name, i, r) if c["type"] == "number" else 0)) if c["formula"] and k >= len(s.rows) else
                    fmt_of(c["type"], c["cur"], self.book.value(s.name, i, r) if c["type"] == "number" else 0), bottom=rule, align="center" if c["type"] == "check" else "right" if c["type"] in ("number", "money", "percent") else "left",
                    fill="FFF6D6" if c["input"] and (c["type"] != "text" or c["options"]) else "", wrap=c["type"] == "text")) for i, c in enumerate(s.cols))
            if s.has_total:
                put(s.r_total, [23, ""])[1] += "".join(self._cell(s, i, s.r_total, self.xf(
                    fmt=fmt_of(c["type"], c["cur"], 0) if c["total"] != "count" else "", bold=True, fill=t["pale"], align="right" if c["type"] in ("number", "money", "percent") else "left")) for i, c in enumerate(s.cols))
        body = "".join(f'<row r="{r}" ht="{ht}" customHeight="1">{x}</row>' if x else "" for r, (ht, x) in sorted(rows.items()))
        cols = "".join(f'<col min="{i + 1}" max="{i + 1}" width="{w:.1f}" customWidth="1"/>' for i, w in enumerate(self.widths(s)))
        pane = (f'<pane ySplit="{s.r_head}" topLeftCell="A{s.r_first}" activePane="bottomLeft" state="frozen"/><selection pane="bottomLeft"/>'
                if s.cols and s.n > 12 and s.r_head <= 14 else "")
        end = f"{charts.col_name(max(0, len(s.cols) - 1))}{s.r_last}"
        filt = f'<autoFilter ref="A{s.r_head}:{end}"/>' if s.cols and len(s.rows) > 5 and not s.has_total else ""
        val = "".join(f'<dataValidation type="list" allowBlank="1" showErrorMessage="0" sqref="{charts.col_name(i)}{s.r_first}:{charts.col_name(i)}{s.r_last}"><formula1>"{D.e(",".join(o.replace(",", " ") for o in opts))}"</formula1></dataValidation>'
                      for i, c in enumerate(s.cols) for opts in [c["options"] or (["Yes", "No"] if c["type"] == "check" else [])] if opts and s.n and len(",".join(opts)) < 250)
        nval = val.count("<dataValidation ")
        # a negative amount reads as one, in every column and number that can go below zero
        neg = "".join(f'<conditionalFormatting sqref="{ref}"><cfRule type="cellIs" dxfId="0" priority="{p}" operator="lessThan"><formula>0</formula></cfRule></conditionalFormatting>'
                      for p, ref in enumerate([f"{charts.col_name(i)}{s.r_first}:{charts.col_name(i)}{s.r_total}" for i, c in enumerate(s.cols) if c["type"] in ("money", "number") and s.n]
                                              + ([f"B{s.r_top}:B{s.r_top + len(s.top) - 1}"] if s.top else []), 1))
        land = sum(self.widths(s)) > 95
        return (D.HEAD + f'<worksheet xmlns="{S_NS}" xmlns:r="{D.REL}"><sheetPr><tabColor rgb="FF{t["accent"]}"/><pageSetUpPr fitToPage="1"/></sheetPr>'
                f'<sheetViews><sheetView showGridLines="0" workbookViewId="0"{" tabSelected=" + chr(34) + "1" + chr(34) if first else ""}>{pane}</sheetView></sheetViews><sheetFormatPr defaultRowHeight="18"/>'
                f'<cols>{cols}</cols><sheetData>{body}</sheetData>{filt}{neg}' + (f'<dataValidations count="{nval}">{val}</dataValidations>' if nval else "")
                + f'<pageMargins left="0.5" right="0.5" top="0.6" bottom="0.6" header="0.3" footer="0.3"/><pageSetup paperSize="9" orientation="{"landscape" if land else "portrait"}" fitToWidth="1" fitToHeight="0"/>'
                + ('<drawing r:id="rId1"/>' if s.charts else "") + "</worksheet>")

    def _drawing(self, s: Sheet) -> str:
        """Charts beside the table when it is narrow, under it when it is wide."""
        out, side = "", len(s.cols) <= 6
        c0 = (max(len(s.cols), 2) + 1) if side else 0
        r = (max(0, s.r_head - 2) if side else (s.r_total if s.has_total else s.r_last) + 1)
        ns = "http://schemas.openxmlformats.org/drawingml/2006/spreadsheetDrawing"
        for j, c in enumerate(s.charts, 1):
            tall = 15 if c["spec"]["type"] != "row" else max(8, len(c["spec"]["labels"]) * 2 + 1)
            if c["title"]:
                out += (f'<xdr:twoCellAnchor><xdr:from><xdr:col>{c0}</xdr:col><xdr:colOff>0</xdr:colOff><xdr:row>{r}</xdr:row><xdr:rowOff>0</xdr:rowOff></xdr:from><xdr:to><xdr:col>{c0 + 8}</xdr:col><xdr:colOff>0</xdr:colOff>'
                        f'<xdr:row>{r + 1}</xdr:row><xdr:rowOff>60000</xdr:rowOff></xdr:to><xdr:sp macro="" textlink=""><xdr:nvSpPr><xdr:cNvPr id="{j + 50}" name="Title {j}"/><xdr:cNvSpPr txBox="1"/></xdr:nvSpPr><xdr:spPr><a:prstGeom prst="rect"><a:avLst/></a:prstGeom>'
                        f'<a:noFill/></xdr:spPr><xdr:txBody><a:bodyPr lIns="0" anchor="ctr"/><a:lstStyle/><a:p><a:r><a:rPr lang="en-US" sz="1300" b="1"><a:solidFill><a:srgbClr val="{self.t["ink"]}"/></a:solidFill><a:latin typeface="{self.t["head"]}"/></a:rPr>'
                        f'<a:t>{D.e(c["title"])}</a:t></a:r></a:p></xdr:txBody></xdr:sp><xdr:clientData/></xdr:twoCellAnchor>')
                r += 1
            out += (f'<xdr:twoCellAnchor><xdr:from><xdr:col>{c0}</xdr:col><xdr:colOff>0</xdr:colOff><xdr:row>{r}</xdr:row><xdr:rowOff>90000</xdr:rowOff></xdr:from><xdr:to><xdr:col>{c0 + 8 if side else min(8, max(4, len(s.cols)))}</xdr:col>'
                    f'<xdr:colOff>0</xdr:colOff><xdr:row>{r + tall}</xdr:row><xdr:rowOff>0</xdr:rowOff></xdr:to><xdr:graphicFrame macro=""><xdr:nvGraphicFramePr><xdr:cNvPr id="{j + 1}" name="Chart {j}" descr="{D.e(c["title"])}"/><xdr:cNvGraphicFramePr/>'
                    '</xdr:nvGraphicFramePr><xdr:xfrm><a:off x="0" y="0"/><a:ext cx="0" cy="0"/></xdr:xfrm>'
                    f'<a:graphic><a:graphicData uri="{charts.NS}"><c:chart xmlns:c="{charts.NS}" r:id="rId{j}"/></a:graphicData></a:graphic></xdr:graphicFrame><xdr:clientData/></xdr:twoCellAnchor>')
            r += tall + 1
        return D.HEAD + f'<xdr:wsDr xmlns:xdr="{ns}" xmlns:a="{D.A_NS}" xmlns:r="{D.REL}">{out}</xdr:wsDr>'

    # -------------------------------------------------------------- the page

    def html(self) -> str:
        h, out = canvas.h, ""
        for s in self.sheets:
            out += f'<section class="sh"><small>{h(s.name)}</small>' + (f"<h1>{h(s.title)}</h1>" if s.title else "") + (f"<p class=soft>{h(s.note)}</p>" if s.note else "")
            if s.top:
                out += '<div class="nums">' + "".join(
                    f'<div class="{"in" if x["input"] else ""}{" big" if x["big"] else ""}"><span>{h(x["label"])}</span><b>{h(show(self.book.value(s.name, 1, s.r_top + j), x["type"], x["cur"]))}</b>'
                    + (f"<small>{h(x['note'])}</small>" if x["note"] else "") + "</div>" for j, x in enumerate(s.top)) + "</div>"
            if s.cols:
                num = ["r" if c["type"] in ("number", "money", "percent") else "" for c in s.cols]
                rows = "".join("<tr>" + "".join(f'<td class="{num[i]}{" in" if c["input"] and (c["type"] != "text" or c["options"]) else ""}">{h("" if c["formula"] and r >= s.r_first + len(s.rows) and not self.book.value(s.name, i, r) else self.shown(s, i, r))}</td>' for i, c in enumerate(s.cols)) + "</tr>"
                               for r in range(s.r_first, s.r_first + min(len(s.rows), 200)))
                tot = '<tr class="tot">' + "".join(f'<td class="{num[i]}">{h(self.shown(s, i, s.r_total))}</td>' for i in range(len(s.cols))) + "</tr>" if s.has_total else ""
                out += ('<div class="wide"><table><thead><tr>' + "".join(f'<th class="{num[i]}">{h(c["name"])}</th>' for i, c in enumerate(s.cols)) + f"</tr></thead><tbody>{rows}{tot}</tbody></table></div>"
                        + (f"<p class=soft>and {len(s.rows) - 200} more rows</p>" if len(s.rows) > 200 else ""))
            for c in s.charts:
                n = len(c["spec"]["labels"])
                hi = max(1.6, .36 * n + .4) if c["spec"]["type"] == "row" else 2.9
                out += f'<figure><h2>{h(c["title"])}</h2><div style="aspect-ratio:6.6/{hi:.2f}">{charts.svg(self.t, c["spec"], 6.6, hi, 9.5)}</div></figure>'
            out += "</section>"
        return out

    def css(self) -> str:
        t = self.t
        return f"""*{{box-sizing:border-box}}body{{margin:0;font:14px/1.45 {look.STACK[t["body"]]};color:#{t["ink"]};background:#fff}}.sh{{padding:28px 32px;max-width:1080px;margin:0 auto}}.sh+.sh{{border-top:1px solid #{t["rule"]}}}
small,.soft{{color:#{t["soft"]}}}h1{{font:700 26px/1.2 {look.STACK[t["head"]]};margin:2px 0 6px}}h2{{font:700 16px/1.3 {look.STACK[t["head"]]};margin:22px 0 8px}}.nums{{display:grid;grid-template-columns:repeat(auto-fill,minmax(150px,1fr));gap:10px;margin:16px 0}}
.nums div{{display:flex;flex-direction:column;padding:10px 14px;background:#{t["panel"]};border-radius:8px}}.nums span{{color:#{t["soft"]};font-size:12.5px}}.nums b{{font-size:18px}}.nums .big b{{font-size:26px;color:#{t["word"]}}}.nums .in,td.in{{background:#FFF6D6}}
.wide{{overflow-x:auto}}table{{border-collapse:collapse;width:100%;font-variant-numeric:tabular-nums;margin:12px 0}}th{{background:#{t["accent"]};color:#{t["on"]};text-align:left;padding:8px 10px;white-space:nowrap}}td{{padding:7px 10px;border-bottom:1px solid #{t["rule"]}}}
.r{{text-align:right!important}}.tot td{{font-weight:700;background:#{t["pale"]}}}figure{{margin:0;max-width:720px;break-inside:avoid}}svg{{display:block;width:100%;height:100%}}@media(max-width:600px){{.sh{{padding:18px 14px}}}}"""


def fmt_of(typ: str, cur: str, v=0) -> str:
    if typ == "money":
        return ";".join(p + "_)" for p in charts.code(cur).split(";"))     # a right-aligned number keeps clear of the next column
    if typ == "percent":
        return "0.0%_)" if isinstance(v, float) and v and round(v * 100, 6) % 1 else "0%_)"
    if typ == "date":
        return "d mmm yyyy"
    if typ == "number":
        return "#,##0.##_)" if isinstance(v, float) and v % 1 else "#,##0_)"
    return ""


def _quiet(f: str) -> str:
    """The same format with nothing for a zero: a row nobody has filled in yet says ₹0 to no one."""
    if not f:
        return ""
    parts = f.split(";")
    if len(parts) == 3:                              # lakh and crore already use two conditions, all a format has
        return ";".join(['[=0]""', parts[1], parts[2]])
    return ";".join([parts[0], parts[1] if len(parts) > 1 else "-" + parts[0], '""'])


def show(v, typ: str, cur: str = "") -> str:
    if v is None or v == "":
        return ""
    if isinstance(v, bool):
        return "Yes" if v else "No"
    if isinstance(v, (int, float)):
        if typ == "money":
            v = float(formula.FUNCS["ROUND"](v))                 # half a rupee goes up, as Excel shows it
            return charts.say(v, cur) if len(cur) == 1 else f"{cur} {v:,.0f}"
        if typ == "percent":
            return f"{v * 100:.1f}".removesuffix(".0") + "%"
        if typ == "date":
            d = formula.EPOCH + datetime.timedelta(int(v))
            return f"{d.day} {d.strftime('%b %Y')}"
        return charts.say(v)
    return str(v)
