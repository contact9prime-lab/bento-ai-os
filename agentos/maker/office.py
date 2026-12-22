"""The parts of an Office file that say nothing of their own: the zip, the theme, the relationships.

A .pptx, a .docx and an .xlsx are zips of XML, and what's needed of them is small, so no library is
installed for it (python-pptx, python-docx and openpyxl would each have to be on every machine)."""
from __future__ import annotations

from .. import stagedoc as D
from . import charts

CT = "application/vnd.openxmlformats-officedocument."
CORE_CT = '<Override PartName="/docProps/core.xml" ContentType="application/vnd.openxmlformats-package.core-properties+xml"/>'


def core(title: str, by: str, date: str) -> str:
    return D._core({"title": title, "agent": by, "date": date})


def theme(t: dict) -> str:
    """The theme's colours and fonts by name, so a person changing one in Office changes them all."""
    c = {"dk1": t["ink"], "lt1": t["bg"], "dk2": t["deep"], "lt2": t["panel"], "accent1": t["accent"], "accent2": t["series"][1],
         "accent3": t["series"][2], "accent4": t["series"][3], "accent5": t["soft"], "accent6": t["rule"], "hlink": t["word"], "folHlink": t["soft"]}
    f = "".join(f"<a:{k}Font><a:latin typeface=\"{t[v]}\"/><a:ea typeface=\"\"/><a:cs typeface=\"\"/></a:{k}Font>" for k, v in (("major", "head"), ("minor", "body")))
    ph = '<a:solidFill><a:schemeClr val="phClr"/></a:solidFill>'
    return (D.HEAD + f'<a:theme xmlns:a="{D.A_NS}" name="Bento {t["title"]}"><a:themeElements><a:clrScheme name="Bento {t["title"]}">'
            + "".join(f'<a:{k}><a:srgbClr val="{v}"/></a:{k}>' for k, v in c.items())
            + f'</a:clrScheme><a:fontScheme name="Bento {t["title"]}">{f}</a:fontScheme><a:fmtScheme name="Bento"><a:fillStyleLst>{ph * 3}</a:fillStyleLst>'
            + "<a:lnStyleLst>" + f'<a:ln w="9525">{ph}</a:ln>' * 3 + "</a:lnStyleLst><a:effectStyleLst>"
            + "<a:effectStyle><a:effectLst/></a:effectStyle>" * 3 + f"</a:effectStyleLst><a:bgFillStyleLst>{ph * 3}</a:bgFillStyleLst></a:fmtScheme>"
            "</a:themeElements></a:theme>")


def types(over: list[tuple[str, str]]) -> str:
    return (D.HEAD + '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
            '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
            '<Default Extension="xml" ContentType="application/xml"/><Default Extension="png" ContentType="image/png"/>'
            '<Default Extension="jpg" ContentType="image/jpeg"/>'
            f'<Default Extension="xlsx" ContentType="{CT}spreadsheetml.sheet"/>'
            + "".join(f'<Override PartName="/{p}" ContentType="{CT}{t}+xml"/>' for p, t in over) + CORE_CT + "</Types>")


def root(main: str) -> str:
    return (D.HEAD + f'<Relationships xmlns="{D.PKG_REL}"><Relationship Id="rId1" Type="{D.REL}/officeDocument" Target="{main}"/>'
            '<Relationship Id="rId2" Type="http://schemas.openxmlformats.org/package/2006/relationships/metadata/core-properties" '
            'Target="docProps/core.xml"/></Relationships>')


def chart_parts(t: dict, specs: list[dict], folder: str, size: float = 12) -> tuple[dict, list]:
    """Every chart with the workbook behind it."""
    parts, over = {}, []
    for i, c in enumerate(specs, 1):
        parts[f"{folder}/charts/chart{i}.xml"] = charts.xml(t, c, size, external="rId1")
        parts[f"{folder}/charts/_rels/chart{i}.xml.rels"] = D._rels([("rId1", "package", f"../embeddings/chart{i}.xlsx")])
        parts[f"{folder}/embeddings/chart{i}.xlsx"] = charts.book(c)
        over.append((f"{folder}/charts/chart{i}.xml", "drawingml.chart"))
    return parts, over


def pptx(x, title: str, by: str, date: str) -> bytes:
    from .. import stagedeck as S
    t, n, w, h = x.t, len(x.slides), round(x.w * D.EMU), round(x.h * D.EMU)

    def bg(c):
        return f'<p:bg><p:bgPr><a:solidFill><a:srgbClr val="{c}"/></a:solidFill><a:effectLst/></p:bgPr></p:bg>'
    clr = D._CLR.replace('bg1="dk1" tx1="lt1" bg2="dk2" tx2="lt2"', 'bg1="lt1" tx1="dk1" bg2="lt2" tx2="dk2"')
    ph = (f'<p:sp><p:nvSpPr><p:cNvPr id="2" name="Title"/><p:cNvSpPr><a:spLocks noGrp="1"/></p:cNvSpPr><p:nvPr><p:ph type="title"/></p:nvPr></p:nvSpPr>'
          f'<p:spPr><a:xfrm><a:off x="{round(.8 * D.EMU)}" y="{round(.72 * D.EMU)}"/><a:ext cx="{w - round(1.6 * D.EMU)}" cy="{round(1.1 * D.EMU)}"/></a:xfrm>'
          '<a:prstGeom prst="rect"><a:avLst/></a:prstGeom></p:spPr><p:txBody><a:bodyPr lIns="0" tIns="0" rIns="0" bIns="0"/><a:lstStyle/>'
          '<a:p><a:r><a:rPr lang="en-US"/><a:t>Title</a:t></a:r></a:p></p:txBody></p:sp>')
    title_style = ('<p:titleStyle><a:lvl1pPr algn="l"><a:defRPr sz="3000" b="1"><a:solidFill><a:schemeClr val="tx1"/></a:solidFill>'
                   '<a:latin typeface="+mj-lt"/></a:defRPr></a:lvl1pPr></p:titleStyle>')
    noted = [i for i, s in enumerate(x.slides, 1) if s["notes"]]
    over = [("ppt/presentation.xml", "presentationml.presentation.main"), ("ppt/slideMasters/slideMaster1.xml", "presentationml.slideMaster"),
            ("ppt/slideLayouts/slideLayout1.xml", "presentationml.slideLayout"), ("ppt/theme/theme1.xml", "theme")]
    over += [(f"ppt/slides/slide{i + 1}.xml", "presentationml.slide") for i in range(n)]
    if noted:
        over += [("ppt/notesMasters/notesMaster1.xml", "presentationml.notesMaster"), ("ppt/theme/theme2.xml", "theme")]
        over += [(f"ppt/notesSlides/notesSlide{i}.xml", "presentationml.notesSlide") for i in noted]
    extra, more = chart_parts(t, x.charts, "ppt", 13)
    parts = {
        "[Content_Types].xml": types(over + more), "_rels/.rels": root("ppt/presentation.xml"), "docProps/core.xml": core(title, by, date),
        "ppt/presentation.xml": D.HEAD + f'<p:presentation {D._P_NS}><p:sldMasterIdLst><p:sldMasterId id="2147483648" r:id="rId1"/></p:sldMasterIdLst>'
        + (f'<p:notesMasterIdLst><p:notesMasterId r:id="rId{n + 3}"/></p:notesMasterIdLst>' if noted else "")
        + "<p:sldIdLst>" + "".join(f'<p:sldId id="{256 + i}" r:id="rId{i + 2}"/>' for i in range(n))
        + f'</p:sldIdLst><p:sldSz cx="{w}" cy="{h}"/><p:notesSz cx="6858000" cy="9144000"/></p:presentation>',
        "ppt/_rels/presentation.xml.rels": D._rels(
            [("rId1", "slideMaster", "slideMasters/slideMaster1.xml")] + [(f"rId{i + 2}", "slide", f"slides/slide{i + 1}.xml") for i in range(n)]
            + [(f"rId{n + 2}", "theme", "theme/theme1.xml")] + ([(f"rId{n + 3}", "notesMaster", "notesMasters/notesMaster1.xml")] if noted else [])),
        "ppt/theme/theme1.xml": theme(t),
        "ppt/slideMasters/slideMaster1.xml": D.HEAD + f'<p:sldMaster {D._P_NS}><p:cSld>{bg(t["bg"])}<p:spTree>{D._TREE}{ph}</p:spTree></p:cSld>{clr}'
        f'<p:sldLayoutIdLst><p:sldLayoutId id="2147483649" r:id="rId1"/></p:sldLayoutIdLst><p:txStyles>{title_style}<p:bodyStyle/><p:otherStyle/></p:txStyles></p:sldMaster>',
        "ppt/slideMasters/_rels/slideMaster1.xml.rels": D._rels([("rId1", "slideLayout", "../slideLayouts/slideLayout1.xml"), ("rId2", "theme", "../theme/theme1.xml")]),
        "ppt/slideLayouts/slideLayout1.xml": D.HEAD + f'<p:sldLayout {D._P_NS} type="titleOnly" preserve="1"><p:cSld name="Title"><p:spTree>{D._TREE}{ph}</p:spTree>'
        '</p:cSld><p:clrMapOvr><a:masterClrMapping/></p:clrMapOvr></p:sldLayout>',
        "ppt/slideLayouts/_rels/slideLayout1.xml.rels": D._rels([("rId1", "slideMaster", "../slideMasters/slideMaster1.xml")]), **extra}
    if noted:
        parts["ppt/notesMasters/notesMaster1.xml"] = S._NOTES_MASTER
        parts["ppt/notesMasters/_rels/notesMaster1.xml.rels"] = D._rels([("rId1", "theme", "../theme/theme2.xml")])
        parts["ppt/theme/theme2.xml"] = theme(t)
    for i, s in enumerate(x.slides, 1):
        rels = [("rId1", "slideLayout", "../slideLayouts/slideLayout1.xml"), *s["rels"]]
        if s["notes"]:
            rels.append((f"rId{len(rels) + 1}", "notesSlide", f"../notesSlides/notesSlide{i}.xml"))
            parts[f"ppt/notesSlides/notesSlide{i}.xml"] = S._notes_xml(s["notes"])
            parts[f"ppt/notesSlides/_rels/notesSlide{i}.xml.rels"] = D._rels(
                [("rId1", "notesMaster", "../notesMasters/notesMaster1.xml"), ("rId2", "slide", f"../slides/slide{i}.xml")])
        parts[f"ppt/slides/slide{i}.xml"] = (D.HEAD + f'<p:sld {D._P_NS}><p:cSld>{bg(s["bg"])}<p:spTree>{D._TREE}{s["xml"]}</p:spTree></p:cSld>'
                                             '<p:clrMapOvr><a:masterClrMapping/></p:clrMapOvr></p:sld>')
        parts[f"ppt/slides/_rels/slide{i}.xml.rels"] = D._rels(rels)
    for name, data in x.media.items():
        parts[f"ppt/media/{name}"] = data
    return D._zip(parts)


S_NS = "http://schemas.openxmlformats.org/spreadsheetml/2006/main"


def plain_xlsx(rows: list[list]) -> bytes:
    """A sheet of words and numbers with no looks, for the numbers behind a chart."""
    def cell(v, r, c):
        ref = f"{charts.col_name(c)}{r}"
        if v is None:
            return ""
        return (f'<c r="{ref}"><v>{v:.12g}</v></c>' if isinstance(v, (int, float)) else
                f'<c r="{ref}" t="inlineStr"><is><t xml:space="preserve">{D.e(v)}</t></is></c>')
    body = "".join(f'<row r="{r}">' + "".join(cell(v, r, c) for c, v in enumerate(row)) + "</row>" for r, row in enumerate(rows, 1))
    return D._zip({
        "[Content_Types].xml": types([("xl/workbook.xml", "spreadsheetml.sheet.main"), ("xl/worksheets/sheet1.xml", "spreadsheetml.worksheet")]),
        "_rels/.rels": root("xl/workbook.xml"), "docProps/core.xml": core("Chart numbers", "", "2026-01-01"),
        "xl/workbook.xml": D.HEAD + f'<workbook xmlns="{S_NS}" xmlns:r="{D.REL}"><sheets><sheet name="Sheet1" sheetId="1" r:id="rId1"/></sheets></workbook>',
        "xl/_rels/workbook.xml.rels": D._rels([("rId1", "worksheet", "worksheets/sheet1.xml")]),
        "xl/worksheets/sheet1.xml": D.HEAD + f'<worksheet xmlns="{S_NS}"><sheetData>{body}</sheetData></worksheet>'})
