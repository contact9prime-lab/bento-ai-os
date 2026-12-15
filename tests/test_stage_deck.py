"""A Stage story as a real PowerPoint deck (agentos/stagedeck.py).

Asked for as "when we say save, it should give a proper PPT with stage and tiles and everything in
detail". Pinned here: every scene is built from its own data in PowerPoint's own shapes (tiles, a
chart with its numbers, a table with every row, numbered cards, dated markers, a map's places, a
blueprint part by part), the Stage's drawing goes in only where only a drawing can say it, what the
agent said is in the speaker notes, and the package is whole.
"""
import asyncio
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))
sys.path.insert(0, str(Path(__file__).parent))

from agentos import stage, stagedeck, stagedoc, stagestill  # noqa: E402
from agentos.memory import Store  # noqa: E402
from test_stage_files import _check_package, _png  # noqa: E402

SCENES = [
    {"kind": "numbers", "title": "The short answer", "source": "Numbeo", "say": "Lisbon comes out ahead.",
     "items": [{"label": "Monthly cost", "value": "14,200", "unit": "€", "delta": "-31% vs Berlin", "note": "rent and food"},
               {"label": "Desk", "value": "190", "unit": "€/mo", "delta": "+4%"}]},
    {"kind": "chart", "chart_type": "line", "title": "Rent over time", "unit": "€", "source": "INE",
     "series": [{"name": "Lisbon", "points": [["2024", 1380], ["2025", 1420]]},
                {"name": "Berlin", "points": [["2024", 1900], ["2026", 2010]]}]},
    {"kind": "chart", "chart_type": "pie", "title": "Where the money goes", "illustrative": True,
     "series": [{"name": "", "points": [["Rent", 50], ["Food", 30], ["Desk", 20]]}]},
    {"kind": "table", "title": "Cities", "source": "Numbeo", "columns": ["City", "Cost"],
     "rows": [[f"City {i}", str(1000 + i)] for i in range(23)]},
    {"kind": "steps", "title": "How to move", "items": [{"title": "Pick", "text": "the area"}, {"title": "Sign", "note": "break clause"}]},
    {"kind": "timeline", "title": "By week", "events": [{"when": f"Week {i}", "label": f"Do {i}"} for i in range(1, 9)]},
    {"kind": "map", "title": "Where they live", "source": "survey", "unit": " h",
     "points": [{"lat": 51.5, "lon": -0.1, "label": "London", "value": 2.6, "note": "two people"},
                {"lat": 52.5, "lon": 13.4, "label": "Berlin", "value": 3.3}]},
    {"kind": "blueprint", "title": "The office", "subject": "Office", "illustrative": True,
     "facts": [{"label": "Size", "value": "120", "unit": "m²"}],
     "parts": [{"name": "Floor", "role": "where they sit", "how": "hot desks", "made_of": "timber",
                "facts": [{"label": "Desks", "value": "8"}], "parts": [{"name": "Booths", "role": "calls"}]},
               {"name": "Kitchen", "role": "coffee"}],
     "links": [{"from": "Kitchen", "to": "Floor", "verb": "coffee"}],
     "unknowns": ["the street noise"]},
]


def _deck(tmp_path, monkeypatch, drawn=True):
    store = Store(tmp_path / "a.db")
    cid = store.create_conversation("t")
    store.add_message(cid, "user", "Where should the team go?")
    for sc in SCENES:
        stage.add(store, cid, stage.clean(sc)[0])
    ans = stage.last_question(store, cid)
    n = len(stage.still_items([r["scene"] for r in stage.story(store, cid, ans)]))

    async def render(html, cfg=None):
        return [_png(1080, 1000) for _ in range(n)] if drawn else []
    monkeypatch.setattr(stagestill, "render", render)
    data, _name, doc = asyncio.run(stagedoc.make(store, {}, cid, ans, "pptx", "Bento"))
    z = _check_package(data, "ppt/presentation.xml")
    slides = sorted((x for x in z.namelist() if re.match(r"ppt/slides/slide\d+\.xml$", x)),
                    key=lambda x: int(re.findall(r"\d+", x)[0]))
    return z, [z.read(x).decode() for x in slides], doc


def _slide(texts, words):
    """The slide whose heading (its first words) says this."""
    words = words.strip("<>")
    got = [t for t in texts if words in (re.findall(r"<a:t>(.*?)</a:t>", t) or [""])[0]]
    assert got, f"no slide says {words!r}"
    return got[0]


def test_numbers_are_tiles_with_the_change_in_its_colour(tmp_path, monkeypatch):
    z, texts, _ = _deck(tmp_path, monkeypatch)
    s = _slide(texts, "The short answer")
    assert s.count('prst="roundRect"') >= 2 and "14,200€" in s and "190€/mo" in s
    assert f'val="{stagedeck.DOWN}"' in s and f'val="{stagedeck.UP}"' in s, "a fall and a rise are told apart"
    assert "<p:pic" not in s and "Source: Numbeo" in s


def test_a_chart_is_a_powerpoint_chart_with_its_numbers(tmp_path, monkeypatch):
    z, texts, _ = _deck(tmp_path, monkeypatch)
    charts = [z.read(x).decode() for x in z.namelist() if x.startswith("ppt/charts/")]
    line = next(c for c in charts if "<c:lineChart>" in c)
    # categories are every x either series has, in order, and a gap where one has none
    assert re.findall(r"<c:cat><c:strLit>.*?</c:strLit></c:cat>", line)[0].count("<c:pt ") == 3
    assert "<c:v>1380</c:v>" in line and "<c:v>2010</c:v>" in line and "<c:legend>" in line
    pie = next(c for c in charts if "<c:pieChart>" in c)
    assert '<c:showPercent val="1"/>' in pie and "<c:v>Rent</c:v>" in pie
    assert "Illustrative" in _slide(texts, "Where the money goes")


def test_a_table_is_a_table_and_every_row_is_on_a_slide(tmp_path, monkeypatch):
    _z, texts, _ = _deck(tmp_path, monkeypatch)
    pages = [t for t in texts if (re.findall(r"<a:t>(.*?)</a:t>", t) or [""])[0].startswith("Cities")]
    assert len(pages) == 3 and all("<a:tbl>" in t for t in pages) and "(1 of 3)" in pages[0]
    rows = "".join(pages)
    assert all(f"City {i}<" in rows for i in range(23))


def test_steps_timeline_and_the_map_are_built_from_their_items(tmp_path, monkeypatch):
    _z, texts, _ = _deck(tmp_path, monkeypatch)
    steps = _slide(texts, "How to move")
    assert 'prst="ellipse"' in steps and ">1<" in steps and ">2<" in steps and "break clause" in steps
    weeks = [t for t in texts if (re.findall(r"<a:t>(.*?)</a:t>", t) or [""])[0].startswith("By week")]
    assert len(weeks) == 2 and "Week 8" in weeks[1], "eight events over two slides of six"
    where = _slide(texts, "Where they live")
    assert "<p:pic" in where and "<a:tbl>" in where and "1. London" in where and "2.6 h" in where


def test_a_blueprint_is_its_facts_its_parts_and_a_slide_for_a_part_with_more_to_say(tmp_path, monkeypatch):
    _z, texts, _ = _deck(tmp_path, monkeypatch)
    assert "120 m²" in _slide(texts, ">Office<")
    cards = _slide(texts, "Office: the parts")
    assert "Floor" in cards and "Kitchen" in cards and "1 part inside" in cards
    floor = _slide(texts, "Office: Floor")
    assert "How it works" in floor and "hot desks" in floor and "Inside it (1)" in floor and "Booths: calls" in floor
    assert not [t for t in texts if (re.findall(r"<a:t>(.*?)</a:t>", t) or [""])[0] == "Office: Kitchen"], "a part with only a role is said on its card"
    assert "Kitchen" in _slide(texts, "Office: how it works") and "the street noise" in _slide(texts, "nobody outside")


def test_what_the_agent_said_is_in_the_notes_and_the_package_has_a_notes_master(tmp_path, monkeypatch):
    z, texts, _ = _deck(tmp_path, monkeypatch)
    notes = [z.read(x).decode() for x in z.namelist() if x.startswith("ppt/notesSlides/notesSlide")]
    assert any("Lisbon comes out ahead." in n for n in notes)
    pres = z.read("ppt/presentation.xml").decode()
    assert "<p:notesMasterIdLst>" in pres and pres.index("notesMasterIdLst") < pres.index("sldIdLst")


def test_with_no_browser_the_native_slides_stay_and_nothing_is_photographed(tmp_path, monkeypatch):
    z, texts, doc = _deck(tmp_path, monkeypatch, drawn=False)
    assert not doc["drawn"] and not [x for x in z.namelist() if x.startswith("ppt/media/")]
    assert "no browser to draw the pictures" in texts[0]
    assert "<a:tbl>" in _slide(texts, "Where they live") and "14,200€" in _slide(texts, "The short answer")


def test_a_box_is_sized_to_its_words():
    w = 4 * stagedeck.EMU
    short = stagedeck.fit_h([("one line", 12, "", False)], w)
    longer = stagedeck.fit_h([("word " * 120, 12, "", False)], w)
    assert short < longer and stagedeck.fit_h([("word " * 900, 12, "", False)], w, most=w) == w
