"""Agents can read a Word document, a spreadsheet and a deck (agentos/officetext.py), and a file with no words says so."""
import asyncio
import io
import zipfile

import pytest

from agentos import maker, officetext as ot
from agentos.tools import Toolbox

IN = {"locale": {"country": "IN"}}


def made(kind, spec):
    return maker.build(IN, kind, spec).file()


def xlsx(sheet, shared="", styles=""):
    b = io.BytesIO()
    with zipfile.ZipFile(b, "w") as z:
        z.writestr("xl/workbook.xml", '<workbook xmlns="m" xmlns:r="r"><sheets><sheet name="Orders" sheetId="1" r:id="a"/></sheets></workbook>')
        z.writestr("xl/_rels/workbook.xml.rels", '<Relationships><Relationship Id="a" Target="worksheets/sheet1.xml"/></Relationships>')
        z.writestr("xl/worksheets/sheet1.xml", f"<worksheet><sheetData>{sheet}</sheetData></worksheet>")
        if shared:
            z.writestr("xl/sharedStrings.xml", f"<sst>{shared}</sst>")
        if styles:
            z.writestr("xl/styles.xml", styles)
    return b.getvalue()


def test_what_bento_makes_it_can_read_back():
    doc = ot.text("a.docx", made("document", {"title": "Weekly note", "body": "# Weekly note\n\nNine came & two joined.\n\n| Who | Paid |\n|---|---|\n| Asha | 400 |"}))
    assert "Nine came & two joined." in doc and "Asha | 400" in doc
    deck = ot.text("a.PPTX", made("deck", {"title": "A box", "slides": [{"kind": "points", "title": "Why it works", "points": [{"title": "Cheap", "text": "It costs little"}]}]}))
    assert "## Slide 1" in deck and "Why it works" in deck and "It costs little" in deck


def test_a_spreadsheet_is_rows_with_days_as_days():
    styles = '<styleSheet><numFmts><numFmt numFmtId="164" formatCode="d mmm yyyy"/></numFmts><cellXfs><xf numFmtId="0"/><xf numFmtId="164"/></cellXfs></styleSheet>'
    said = ot.text("o.xlsx", xlsx('<row r="1"><c r="A1" t="s"><v>0</v></c><c r="C1" t="inlineStr"><is><t>Paid</t></is></c></row>'
                                  '<row r="2"><c r="A2" s="1"><v>46023</v></c><c r="C2"><v>12.50</v></c><c r="D2" t="b"><v>1</v></c></row>', "<si><t>Day</t></si>", styles))
    assert said == "## Sheet: Orders\nDay |  | Paid\n2026-01-01 |  | 12.5 | yes"


@pytest.mark.parametrize("data", [b"not a zip", xlsx('<row/>', shared="")[:80]])
def test_what_cannot_be_read_says_why(data):
    with pytest.raises(ot.Unreadable):
        ot.text("x.xlsx", data)


def test_a_file_that_would_unpack_into_a_flood_is_refused(monkeypatch):
    monkeypatch.setattr(ot, "PART", 20_000)
    with pytest.raises(ot.Unreadable, match="too large"):
        ot.text("x.xlsx", xlsx("<row/>" * 9000))
    b = io.BytesIO()
    with zipfile.ZipFile(b, "w") as z:
        z.writestr("word/document.xml", '<!DOCTYPE d [<!ENTITY a "aaaa">]><document><body><p><r><t>&a;</t></r></p></body></document>')
    with pytest.raises(ot.Unreadable, match="no ordinary document"):
        ot.text("x.docx", b.getvalue())


def test_read_file_reads_them_and_never_hands_back_bytes(tmp_path):
    box = Toolbox({"workspace": str(tmp_path), "sandbox": {"root": str(tmp_path)}}, None)
    (tmp_path / "ten.xlsx").write_bytes(xlsx('<row r="1"><c r="A1" t="inlineStr"><is><t>Paper and Co</t></is></c></row>'))
    (tmp_path / "a.pdf").write_bytes(b"%PDF-1.7\n\0\1\2")
    (tmp_path / "a.bin").write_bytes(b"\0\1\2")
    (tmp_path / "a.txt").write_text("plain")
    read = lambda n: asyncio.run(box.read_file(str(tmp_path / n)))    # noqa: E731
    assert "Paper and Co" in read("ten.xlsx") and read("a.txt") == "plain"
    assert "it is a PDF" in read("a.pdf") and "isn't a text file" in read("a.bin")
