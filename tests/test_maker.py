"""Documents, decks and spreadsheets Bento makes itself (agentos/maker).

Asked for as "we really need to ace up the game of outputs, it's just not the best". Measured first
(packaging/dev/outputs): a Word proposal took 163 seconds, a temporary "Word specialist" and a Python
library that happened to be installed, and nobody had looked at the pages. Pinned here:

- every file is a whole package: each part parses, each relationship points at something;
- the sums are Bento's: an invoice's totals, a workbook's formulas, and a formula that can't work is named;
- words are never cut silently: what doesn't fit, a missing picture and an unfilled blank are all said;
- the page Chat shows says what the file says, runs nothing, and escapes what it is given;
- it saves only in the workspace's documents folder, over its own last version and never over anybody's file;
- a story from the Stage is made from its scenes, under a name and not the whole request.
"""
import ast
import asyncio
import io
import json
import re
import subprocess
import sys
import zipfile
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).parent.parent))
sys.path.insert(0, str(Path(__file__).parent))

from agentos import agent, bpdoc, chatmade, executors, maker, policy, stage, stagedoc, stagestill, tools, toolscope  # noqa: E402
from agentos.maker import charts, deck, doc, formula, look, maps, sheet, story  # noqa: E402
from agentos.memory import Store  # noqa: E402
from test_stage_files import _check_package, _png  # noqa: E402

ROOT = Path(__file__).parent.parent
IN = {"locale": {"country": "IN"}}

SLIDES = [
    {"kind": "cover", "title": "A box that sells itself", "text": "For your shop"},
    {"kind": "statement", "title": "People buy paper when they can touch it"},
    {"kind": "points", "title": "What you get", "points": ["One: a full display", {"title": "Two", "text": "refills & more"}, "Three"]},
    {"kind": "numbers", "title": "You keep ₹270 on every box", "items": [{"value": "₹900", "label": "Price"}, {"value": "30%", "label": "Yours"}]},
    {"kind": "steps", "title": "How it starts", "items": [{"title": "Try", "text": "ten boxes"}, {"title": "Count"}, {"title": "Reorder"}]},
    {"kind": "compare", "title": "Two ways", "left": {"title": "Stock", "points": ["risk"]}, "right": {"title": "Box", "points": ["none"]}, "pick": "right"},
    {"kind": "chart", "title": "It grows", "chart": {"type": "bar", "labels": ["Jan", "Feb"], "values": [3, 5], "unit": "₹"}, "source": "Our shop"},
    {"kind": "table", "title": "Prices", "columns": ["Item", "Price"], "rows": [["Box", "₹900"], ["Refill", "₹300"]]},
    {"kind": "map", "title": "Where", "places": [{"label": "Pune", "lat": 18.5, "lon": 73.8, "value": 12, "note": "two shops"}]},
    {"kind": "quote", "text": "It sold out in a week", "by": "A shop owner"},
    {"kind": "close", "title": "Start with ten", "items": ["Say yes today"], "say": "Pause here."},
]


def _text(z, prefix):
    return "".join(z.read(n).decode() for n in z.namelist() if n.startswith(prefix) and n.endswith(".xml"))


def _tb(tmp_path):
    ws = tmp_path / "ws"
    ws.mkdir(exist_ok=True)
    (tmp_path / "home").mkdir(exist_ok=True)
    return tools.Toolbox({"workspace": str(ws), "sandbox": {"enabled": True, "root": str(ws)}, **IN}, Store(tmp_path / "home" / "a.db")), ws


# ---------------------------------------------------------------- a deck

@pytest.mark.parametrize("theme", list(look.THEMES))
def test_a_deck_of_every_kind_is_a_whole_package_in_every_theme(theme):
    m = maker.build(IN, "deck", {"title": "Box & <co>", "slides": SLIDES, "theme": theme, "by": "Ada"})
    z = _check_package(m.file(), "ppt/presentation.xml")
    slides = [n for n in z.namelist() if re.match(r"ppt/slides/slide\d+\.xml$", n)]
    assert len(slides) == len(SLIDES) == m.pages and m.said == [], m.said
    words = _text(z, "ppt/slides/slide")
    assert "refills &amp; more" in words and "Pause here." in _text(z, "ppt/notesSlides/")
    assert words.count('type="title"') >= 9, "a slide's title is one PowerPoint knows"
    assert "<c:barChart>" in _text(z, "ppt/charts/") and any(n.startswith("ppt/embeddings/") for n in z.namelist()), "the chart's numbers can be edited"
    assert "<a:tbl>" in words and "<a:custGeom>" in words


def test_too_many_words_are_said_and_an_unknown_theme_names_the_choices():
    m = maker.build(IN, "deck", {"slides": [{"kind": "points", "title": "All of it", "points": [{"title": f"Point {i} " + "word " * 12, "text": "many words here " * 16} for i in range(8)]}], "theme": "neon"})
    assert any("too" in s or "room" in s or "fit" in s for s in m.said), m.said
    assert any("neon" in s and "studio" in s and "night" in s for s in m.said)
    said = []
    assert deck.clean([{"kind": "table", "title": "x"}, "nonsense", {"kind": "chart", "title": "y"}], said) == [] and len(said) >= 3
    with pytest.raises(maker.MakeError, match="needs slides"):
        maker.build(IN, "deck", {"slides": []})


def test_a_missing_picture_is_said_and_a_real_one_is_in_the_file():
    s = [{"kind": "image", "title": "The shop", "image": "a.png"}, {"kind": "points", "title": "x", "points": ["a"], "image": "gone.png"}]

    def read(n):
        if n == "a.png":
            return _png(40, 30)
        raise ValueError("there is no such picture here")
    m = maker.build(IN, "deck", {"slides": s}, read)
    z = _check_package(m.file(), "ppt/presentation.xml")
    assert [n for n in z.namelist() if n.startswith("ppt/media/")] == ["ppt/media/image1.png"]
    assert any("gone.png" in x and "no such picture" in x for x in m.said)
    assert maker.pic_size(b"\xff\xd8\xff\xe0\x00\x04ab\xff\xc0\x00\x11\x08\x00\x20\x00\x10\x03") == (16, 32) and maker.pic_size(b"GIF89a") == (0, 0)


def test_a_map_is_cut_at_its_edge_and_a_country_is_found_by_its_usual_name():
    g = maps.draw([{"lat": 12.97, "lon": 77.6}, {"lat": 28.6, "lon": 77.2}], [], 6, 4, "IN")
    assert g["land"] and all(-1e-3 <= x <= 6.001 and -1e-3 <= y <= 4.001 for r in g["land"] for x, y in r)
    (_x1, south), (_x2, north) = g["at"]
    assert north < south, "north is up"
    assert maps.country("USA")["name"].startswith("United States") and maps.country("UK") and not maps.country("Narnia")
    assert maps.draw([], ["Fiji"], 6, 4)["hot"]
    said = []
    assert maps.clean({"places": [{"label": "Nowhere"}]}, said) is None and "Nowhere" in said[0]


# ---------------------------------------------------------------- a document

MD = """## What you get
A **new** design, see [the plan](https://example.com) & more.

- Home
  - Hours
- Menu

1. Pick
2. Book

> You approve it first.

| Item | Price |
|---|---:|
| Pages | ₹75,000 |
| Total | ₹75,000 |

```facts
Start: 5 January
```

```chart
{"type": "bar", "labels": ["a", "b"], "values": [1, 2], "title": "Weeks"}
```

```sign
Marigold
[Your business]
```
"""


@pytest.mark.parametrize("style", doc.STYLES)
def test_a_document_is_a_whole_package_with_real_styles_lists_and_tables(style):
    m = maker.build(IN, "document", {"title": "A new site", "body": MD, "style": style, "by": "Ada"})
    z = _check_package(m.file(), "word/document.xml")
    d = z.read("word/document.xml").decode()
    assert 'w:val="Heading1"' in d and "<w:tbl>" in d and "<w:numPr>" in d and "w:hyperlink" in d and "drawingml/2006/chart" in d
    assert "Total" in d and "You approve it first." in d and m.blanks == ["[Your business]"] and "FFF2A8" in d
    assert re.search(r'pgSz w:w="1190\d"', d), "India prints on A4"
    us = maker.build({"locale": {"country": "US"}}, "document", {"title": "x", "body": "y"}).file()
    assert 'w:w="12240"' in zipfile.ZipFile(io.BytesIO(us)).read("word/document.xml").decode()


def test_the_title_said_again_in_the_body_is_said_once():
    m = maker.build(IN, "document", {"title": "Weekly note", "body": "# Weekly note\n\nHello."})
    assert m.html().count("Weekly note</h1>") == 1 and "<h2>Weekly note" not in m.html()
    assert maker.build(IN, "document", {"body": "# From the body\n\nHello."}).title == "From the body"
    with pytest.raises(maker.MakeError, match="needs its words"):
        maker.build(IN, "document", {"title": "x"})


def test_an_invoices_sums_are_worked_out_here():
    inv = {"number": "INV-1", "from": ["Paper & Co"], "to": ["Marigold"], "items": [{"item": "Notebooks", "qty": 20, "price": 450}, {"item": "Sets", "qty": 5, "price": 1200}],
           "discount": "10%", "taxes": [{"name": "GST", "percent": 18}], "paid": 1000}
    m = maker.build(IN, "document", {"invoice": inv})
    t = re.sub(r"<[^>]+>", " ", m.html())
    # 15,000 less 1,500 is 13,500; 18% is 2,430; 15,930; less 1,000 paid
    assert all(x in t for x in ("₹9,000.00", "₹15,000.00", "₹1,500.00", "₹2,430.00", "₹14,930.00")), t
    assert m.title == "Tax Invoice INV-1"            # in rupees with GST on it
    _check_package(m.file(), "word/document.xml")
    with pytest.raises(maker.MakeError):
        maker.build(IN, "document", {"invoice": {"from": ["x"]}})


# ---------------------------------------------------------------- a spreadsheet

def _budget(**kw):
    return {"title": "Budget", "sheets": [
        {"name": "Costs", "numbers": [{"label": "Total budget", "value": 800000, "type": "money"}, {"label": "Left", "value": "={Total budget}-SUM([Cost])", "type": "money", "big": True}],
         "columns": [{"name": "What", "type": "text"}, {"name": "Group", "type": "text"}, {"name": "Qty", "type": "number", "input": True}, {"name": "Rate", "type": "money", "input": True},
                     {"name": "Cost", "type": "money", "formula": "=[Qty]*[Rate]", "total": "sum"}],
         "rows": [["Dinner", "Food", 150, 1400, None], ["Hall", "Venue", 1, 140000, None]], "spare": 3},
        {"name": "By group", "columns": [{"name": "Group"}, {"name": "Cost", "type": "money", "formula": "=SUMIF(Costs![Group],[Group],Costs![Cost])", "total": "sum"}],
         "rows": [["Food", None], ["Venue", None]], "charts": [{"type": "row", "title": "Where it goes", "labels": "Group", "values": ["Cost"]}]}], **kw}


def test_formulas_by_name_land_in_the_right_cells_and_are_worked_out():
    m = maker.build(IN, "sheet", _budget())
    assert m.wrong == [] and m.said == []
    z = _check_package(m.file(), "xl/workbook.xml")
    one, two = z.read("xl/worksheets/sheet1.xml").decode(), z.read("xl/worksheets/sheet2.xml").decode()
    vals = dict(re.findall(r'<c r="([A-Z]+\d+)"[^>]*>(?:<f>[^<]*</f>)?<v>([^<]*)</v>', one + two))
    assert "450000" in vals.values() or "350000" in vals.values()
    book = m.thing.book
    assert sorted(v for (s, _c, _r), v in book.done.items() if s == "By group" and isinstance(v, (int, float)) and v in (210000, 140000)) == [140000, 210000]
    assert 450000 in book.done.values(), "eight lakh less three and a half"
    assert re.search(r"<f>[A-Z]+\d+\*[A-Z]+\d+</f>", one) and "SUMIF(" in two and "[Qty]" not in one
    assert "₹4,50,000" in m.html() and "<c:barChart>" in _text(z, "xl/charts/")


def test_a_formula_that_cannot_work_is_named_and_the_file_is_still_made():
    spec = _budget()
    spec["sheets"][0]["columns"][4]["formula"] = "=[Quantity]*[Rate]"
    m = maker.build(IN, "sheet", spec)
    assert any("Quantity" in w and "Cost" in w for w in m.wrong)
    assert "THESE FORMULAS DON'T WORK" in maker.report(m, [Path("/x/b.xlsx")])
    _check_package(m.file(), "xl/workbook.xml")


@pytest.mark.parametrize("text, want", [("=1+2*3", 7), ("=(1+2)*3", 9), ("=2^3", 8), ("=-3+10%", -2.9), ('=IF(2>1,"yes","no")', "yes"), ("=ROUND(2.5,0)", 3), ("=SUM(1,2,3)/2", 3),
                                        ('="a"&"b"', "ab"), ("=IFERROR(1/0,5)", 5), ("=MAX(3,9,2)-MIN(3,9,2)", 7)])
def test_the_arithmetic_is_excels(text, want):
    b = formula.Book()
    b.cells[("S", 0, 1)] = text
    assert b.value("S", 0, 1) == pytest.approx(want) if not isinstance(want, str) else b.value("S", 0, 1) == want


def test_a_circle_of_formulas_is_an_error_and_not_a_hang():
    b = formula.Book()
    b.cells[("S", 0, 1)], b.cells[("S", 1, 1)] = "=B1+1", "=A1+1"
    with pytest.raises(formula.Bad):
        v = b.value("S", 0, 1)
        if isinstance(v, str) and v.startswith("#"):
            raise formula.Bad(v)


def test_half_a_rupee_goes_up_in_the_preview_as_it_does_in_excel():
    assert sheet.show(4602.5, "money", "₹") == "₹4,603" and sheet.show(0.05, "percent") == "5%"


# ---------------------------------------------------------------- one page the agent draws

ART = """<html><head><style>body{background:#ffd34d}h1{font-size:180px} </style><link rel=stylesheet href=x></head><body class="p" onload="x()">
<h1 onclick="x()" style="color:red">Yard Sale</h1><svg viewBox="0 0 9 9"><linearGradient id="g"/><circle r="2" fill="url(#g)"/><use href="file:///etc/passwd"/></svg>
<script>steal()</script><iframe src="file:///etc/passwd">inside</iframe><img src="https://x.example/a.png"><img src="art.png"><a href="javascript:x()">a</a>[Your address]</body></html>"""


def test_a_drawn_page_is_rebuilt_from_a_closed_set_and_reads_no_file():
    asked = []

    def read(n):
        asked.append(n)
        return _png(9, 9)
    m = maker.build(IN, "page", {"title": "Yard", "html": ART, "size": "A5 landscape"}, read)
    h = m.html()
    for bad in ("<script", "steal()", "<iframe", "inside", "onclick", "onload", "file:", "javascript:", "https://x.example", "<link"):
        assert bad not in h, bad
    assert asked == ["art.png"] and h.count("data:image/png;base64,") == 1 and "<linearGradient" in h and 'viewBox="0 0 9 9"' in h
    assert "default-src 'none'" in h and "img-src data:" in h and (m.thing.w, m.thing.h) == (794, 559) and m.blanks == ["[Your address]"]
    assert any("iframe, script" in s for s in m.said) and any("x.example" in s for s in m.said)
    sly = maker.build(IN, "page", {"html": "<style>a{} </style><script>x</script><p>b</p><style>@import url(x);b{}</sty"}).html()
    assert "<script" not in sly and "@import" not in sly
    with pytest.raises(maker.MakeError, match="draw the page"):
        maker.build(IN, "page", {"html": "<script>x</script>"})
    assert maker.page.size_of("instagram post")[1:] == (1080, 1080) and maker.page.size_of("US Letter")[1:] == (816, 1056)
    assert maker.formats("page", "") == ["pdf", "png"]


def test_a_drawn_page_is_printed_at_its_size_and_what_runs_off_it_is_said(tmp_path):
    from agentos import cdpbrowser
    if not cdpbrowser.binary({}):
        pytest.skip("no browser here")
    m = maker.build(IN, "page", {"html": "<style>h1{font-size:300px;white-space:nowrap}</style><h1>Far too wide for it</h1>", "size": "a5"})
    png = asyncio.run(maker.produce(m, "png", {}))
    if not png:
        pytest.skip("the browser here can't start")
    assert maker.pic_size(png) == (559 * 2, 794 * 2) and any("off the A5 page" in s for s in m.said)
    assert asyncio.run(maker.produce(m, "pdf", {})).startswith(b"%PDF")


# ---------------------------------------------------------------- the page, and what it may do

def test_the_page_runs_nothing_and_escapes_what_it_is_given():
    bad = '<script>alert(1)</script><img src=x onerror=alert(1)>"'
    pages = [maker.build(IN, "deck", {"title": bad, "slides": [{"kind": "points", "title": bad, "points": [bad]}, {"kind": "chart", "title": bad, "chart": {"type": "bar", "labels": [bad], "values": [1]}}]}),
             maker.build(IN, "document", {"title": bad, "body": bad + "\n\n[x](javascript:alert(1))\n\n| " + bad + " | b |\n|---|---|\n| " + bad + " | 1 |"}),
             maker.build(IN, "sheet", {"title": bad, "sheets": [{"name": "A", "columns": [{"name": bad}], "rows": [[bad]]}]})]
    for m in pages:
        h = m.html()
        assert "<script" not in h.lower() and "<img src=x" not in h.lower() and 'href="javascript' not in h.lower(), m.kind
        assert "&lt;script&gt;" in h


def test_a_themes_words_can_be_read_on_what_they_sit_on():
    for name in look.THEMES:
        t = look.theme(name)
        assert look.contrast(t["ink"], t["bg"]) >= 7 and look.contrast(t["soft"], t["bg"]) >= 4.5, name
        assert look.contrast(t["word"], t["bg"]) >= 4.5 and look.contrast(t["on"], t["accent"]) >= 4.5, name
    t = look.theme("studio", "#ffee00")                                    # a brand's yellow: words in it are darkened, not lost
    assert look.contrast(t["word"], t["bg"]) >= 4.5 and look.contrast(t["on"], t["accent"]) >= 4.5


# ---------------------------------------------------------------- saving, and changing it later

def test_it_saves_over_its_own_version_and_never_over_somebodys_file(tmp_path):
    tb, ws = _tb(tmp_path)
    out = asyncio.run(tb.make_document(title="My plan", body="One.", _conv="c1"))
    p = ws / "documents" / "My-plan.docx"
    assert str(p) in out and p.is_file() and "Checked" in out
    asyncio.run(tb.make_document(title="My plan", body="Two.", _conv="c1"))
    assert [x.name for x in p.parent.iterdir()] == ["My-plan.docx"], "a change replaces the version before"
    p.write_bytes(p.read_bytes() + b"edited in Word")
    out = asyncio.run(tb.make_document(title="My plan", body="Three.", _conv="c1"))
    assert "My-plan-2.docx" in out and p.read_bytes().endswith(b"edited in Word"), "somebody changed it, so it is theirs"
    src = asyncio.run(tb.file_source("documents/My-plan.docx"))
    assert "somebody has changed this file" in src and "Two." in src
    assert "nothing kept" in asyncio.run(tb.file_source("documents/other.docx"))


def test_it_never_writes_through_a_link(tmp_path):
    tb, ws = _tb(tmp_path)
    away = tmp_path / "away"
    away.mkdir()
    (ws / "documents").symlink_to(away)
    assert "is a link" in asyncio.run(tb.make_deck(slides=SLIDES)) and not list(away.iterdir())
    (ws / "documents").unlink()
    (ws / "documents").mkdir()
    (ws / "documents" / "x.docx").symlink_to(away / "y.docx")
    asyncio.run(tb.make_document(title="x", body="hi"))
    assert not list(away.iterdir()) and (ws / "documents" / "x-2.docx").is_file()


def test_a_picture_is_read_only_from_where_the_agent_may_read(tmp_path):
    tb, ws = _tb(tmp_path)
    (tmp_path / "secret.png").write_bytes(_png(9, 9))
    (ws / "ok.png").write_bytes(_png(9, 9))
    assert tb._made_picture("ok.png")
    with pytest.raises(ValueError):
        tb._made_picture(str(tmp_path / "secret.png"))
    with pytest.raises(ValueError):
        tb._made_picture("nope.png")


def test_a_pdf_needs_a_browser_and_says_so(tmp_path, monkeypatch):
    tb, ws = _tb(tmp_path)

    async def none(page, cfg=None, footer=""):
        assert "BP_DOC_DONE=true" in page
        return b""
    monkeypatch.setattr(bpdoc, "pdf", none)
    out = asyncio.run(tb.make_document(title="x", body="hi", format="pdf"))
    assert "no browser to print with" in out and "docx" in out and not list((ws / "documents").iterdir())

    async def yes(page, cfg=None, footer=""):
        assert "pageNumber" in footer
        return b"%PDF-1.7"
    monkeypatch.setattr(bpdoc, "pdf", yes)
    out = asyncio.run(tb.make_document(title="x", body="hi", format="both"))
    assert "x.docx" in out and "x.pdf" in out
    assert "saved as xlsx or pdf" in asyncio.run(tb.make_sheet(title="x", sheets=[{"columns": ["a"], "rows": [["1"]]}], format="docx"))


# ---------------------------------------------------------------- where it is offered, and where it shows

def test_the_tools_are_safe_on_the_door_and_the_chat_is_the_agents():
    for t in ("make_document", "make_deck", "make_sheet", "make_page"):
        assert t in tools.SAFE_TOOLS and t in toolscope.CORE and t in executors.DOOR_TOOLS and t not in policy.PARANOID_FREE
        assert '"_conv"' in (ROOT / "agentos/agent.py").read_text().split(f'"{t}"')[1][:700]
    assert "file_source" in executors.DOOR_TOOLS and "stage_file" not in executors.STAGE_DOOR_TOOLS
    n = stage.note({"stage": {"big": True}}, tool="mcp__bento__show_scene")
    assert n.startswith("FILES PEOPLE KEEP.") and "mcp__bento__make_document" in n and "mcp__bento__make_deck or mcp__bento__make_document" in n
    fab = (ROOT / "agentos/fabric.py").read_text()
    assert "_maker.LINE," in fab and '"make_document", "make_deck", "make_sheet", "make_page"' in fab
    assert agent


def test_what_was_made_is_under_the_answer_with_its_pages(tmp_path):
    tb, ws = _tb(tmp_path)
    cid = tb.store.create_conversation("t")
    asyncio.run(tb.make_deck(title="Pitch", slides=SLIDES, _conv=cid))
    asyncio.run(tb.make_deck(title="Other", slides=SLIDES, _conv="somewhere else"))
    got = chatmade.made(tb.store, cid, 0, "done", [ws])
    assert [g["name"] for g in got] == ["Pitch.pptx"], "this chat's, though the reply didn't name it"
    assert chatmade.state(tb.store, got, [ws])[0]["made"] == "deck"
    p = ws / "documents" / "Pitch.pptx"
    p.write_bytes(p.read_bytes() + b"x")
    assert "made" not in chatmade.state(tb.store, got, [ws])[0], "its pages would be the version before"


def test_the_pages_are_served_sandboxed_and_only_for_what_bento_made(tmp_path, monkeypatch):
    from fastapi.testclient import TestClient
    from agentos import server
    tb, ws = _tb(tmp_path)
    asyncio.run(tb.make_deck(title="Pitch", slides=SLIDES))
    (ws / "documents" / "mine.docx").write_bytes(b"PK")
    monkeypatch.setitem(server.state, "store", tb.store)
    monkeypatch.setitem(server.state, "cfg", tb.cfg)
    monkeypatch.setitem(server.state, "toolbox", tb)
    monkeypatch.setattr(server, "_authed", lambda *a, **k: True)
    c = TestClient(server.app, base_url="http://localhost")
    p = str(ws / "documents" / "Pitch.pptx")
    r = c.get("/api/files/pages", params={"path": p, "info": 1})
    assert r.json().get("kind") == "deck", r.text
    r = c.get("/api/files/pages", params={"path": p, "strip": 1})
    assert r.status_code == 200 and "A box that sells itself" in r.text and "display:flex" in r.text
    csp = r.headers["content-security-policy"]
    assert csp.startswith("sandbox;") and "default-src 'none'" in csp
    assert c.get("/api/files/pages", params={"path": str(ws / "documents" / "mine.docx")}).status_code == 404
    assert c.get("/api/files/pages", params={"path": "/etc/passwd"}).status_code == 404


def test_the_page_draws_them_with_text_nodes_in_a_frame_with_no_script():
    js = (ROOT / "agentos/ui/src/js/10k-madeview.js").read_text()
    assert "setAttribute('sandbox','')" in js and "innerHTML" not in js and "allow-" not in js
    assert "madeView(path)" in (ROOT / "agentos/ui/src/js/10c-filechips.js").read_text()


# ---------------------------------------------------------------- the terminal

def test_the_terminal_makes_one_too(tmp_path):
    (tmp_path / "note.md").write_text("# Weekly note\n\nAll good.\n")
    (tmp_path / "d.json").write_text(json.dumps({"title": "Pitch", "slides": SLIDES[:2]}))
    (tmp_path / "h").mkdir()
    (tmp_path / "h" / "config.json").write_text(json.dumps({"workspace": str(tmp_path / "ws")}))
    import os
    env = {**os.environ, "AGENTOS_HOME": str(tmp_path / "h"), "AGENTOS_VAULT_KEYRING": "0"}

    def run(*a):
        return subprocess.run([sys.executable, "-m", "agentos", "make", *a], cwd=ROOT, env=env, capture_output=True, text=True, timeout=120)
    r = run("document", str(tmp_path / "note.md"))
    assert r.returncode == 0 and "note.docx" in r.stdout and "Name the path" not in r.stdout, r.stderr
    assert (tmp_path / "ws/documents/Pitch.pptx").is_file() if run("deck", str(tmp_path / "d.json")).returncode == 0 else False
    assert "All good." in run("show", str(tmp_path / "ws/documents/note.docx")).stdout
    assert run("deck", str(tmp_path / "note.md")).returncode != 0


# ---------------------------------------------------------------- a story from the Stage

def test_a_storys_name_is_its_subject_and_not_the_request():
    sc = [{"kind": "numbers", "title": "A quarter closed"}]
    assert story.title({"question": "Give me a story about what is happening to small cafés, with a map", "scenes": sc}) == "What is happening to small cafés"
    assert story.title({"question": "Where is life cheapest?", "scenes": sc}) == "Where is life cheapest?"
    assert story.title({"question": "Show me how scooter sales grew over the last four years. Use rough numbers.", "scenes": sc}) == "How scooter sales grew over the last four years"
    assert story._said("Raised", "it went up", None) == "Raised. it went up" and story._said("Only") == "Only"
    assert story.title({"question": "make it nicer", "scenes": sc}) == "A quarter closed"
    assert stagedoc.slug("Independent cafés") == "independent-cafes"


def test_a_story_is_made_from_its_scenes_and_only_a_picture_stays_one(tmp_path, monkeypatch):
    store = Store(tmp_path / "a.db")
    cid = store.create_conversation("t")
    store.add_message(cid, "user", "Give me a story about small cafés, with a map")
    for sc in ({"kind": "numbers", "title": "A quarter closed", "source": "survey", "items": [{"label": "Closed", "value": "26", "unit": "%"}, {"label": "Open", "value": 140}]},
               {"kind": "chart", "chart_type": "line", "title": "Rent", "unit": "₹", "source": "survey", "series": [{"name": "Rent", "points": [["2024", 95], ["2025", 120]]}]},
               {"kind": "map", "title": "Where", "source": "survey", "points": [{"lat": 12.97, "lon": 77.6, "label": "Bengaluru", "value": 140, "note": "fewer than before"}]},
               {"kind": "timeline", "title": "When", "events": [{"when": "2024", "label": "Closures"}]},
               {"kind": "film", "title": "A shop", "shots": [{"subject": "tower", "camera": "orbit", "caption": "It stands"}]}):
        got = stage.clean(sc)[0]
        assert got, sc
        stage.add(store, cid, got)
    ans = stage.last_question(store, cid)
    n = len(stage.still_items([r["scene"] for r in stage.story(store, cid, ans)]))

    async def render(html, cfg=None):
        return [_png(1080, 1300)] * n
    monkeypatch.setattr(stagestill, "render", render)
    data, name, _ = asyncio.run(stagedoc.make(store, IN, cid, ans, "pptx", "Bento"))
    assert name == "small-cafes.pptx"
    z = _check_package(data, "ppt/presentation.xml")
    words = _text(z, "ppt/slides/slide")
    assert "In this story" not in words and "Give me a story" not in words
    assert "26%" in words and "140.0" not in words and "<a:custGeom>" in words and "<c:lineChart>" in _text(z, "ppt/charts/")
    assert len([x for x in z.namelist() if x.startswith("ppt/media/")]) == 1, "only the film is a picture"
    data, _n, _ = asyncio.run(stagedoc.make(store, IN, cid, ans, "docx", "Bento"))
    z = _check_package(data, "word/document.xml")
    d = z.read("word/document.xml").decode()
    assert "Bengaluru" in d and "fewer than before" in d and "Source: survey" in d and len([x for x in z.namelist() if x.startswith("word/media/")]) == 1


# ---------------------------------------------------------------- the answer itself

def test_the_answer_comes_first_and_what_was_said_while_working_is_kept_apart():
    notes, answer = "Sending the research out.\n\nThe search works, a second round next.\n\n", "Your report is ready. My pick is the Chetak, if you can get it for the lower price."
    assert (notes + answer)[executors.answer_at(notes + answer, answer):] == answer
    assert executors.answer_at(answer, answer) == 0 and executors.answer_at(notes + answer, "") == 0 and executors.answer_at(notes + "Done.", "Done.") == 0
    run = executors.Run()
    executors.translate({"type": "result", "subtype": "success", "result": answer}, run)
    assert run.final == answer
    srv, phone = (ROOT / "agentos/server.py").read_text(), (ROOT / "agentos/phoneturn.py").read_text()
    assert '"answer_at": len(' in srv and "utf-16-le" in srv and "execmod.answer_at(reply" in phone
    js = (ROOT / "agentos/ui/src/js/10-chat.js").read_text()
    assert "What it said while working" in js and "answer_at" in (ROOT / "agentos/ui/src/js/10i-chatmore.js").read_text()


# ---------------------------------------------------------------- the code

def test_it_parses_on_the_oldest_python_we_support_and_needs_no_library():
    for f in sorted((ROOT / "agentos/maker").glob("*.py")):
        tree = ast.parse(f.read_text(), feature_version=(3, 10))
        for n in ast.walk(tree):
            names = [a.name for a in n.names] if isinstance(n, ast.Import) else [n.module] if isinstance(n, ast.ImportFrom) and not n.level else []
            assert all(x.split(".")[0] in sys.stdlib_module_names for x in names), f"{f.name}: {names}"
    assert io and zipfile and charts
