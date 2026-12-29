"""A finished picture on the Stage is shown whole, clear of its words, and redrawn when the room changes shape.

Reported with a screenshot: "look at the stage it so horrible when the looks were made the best". A chart drawn for a narrow
Stage (400x690) had stayed on after the window was made wide and the chat opened beside it. `object-fit: cover` blew it up to
fill a 990x600 room: its top was cut off, it was soft, and its labels (laid out for the narrow picture) were one word a line."""
import json
import re
import subprocess
from pathlib import Path

from agentos import storyroom

ROOT = Path(__file__).resolve().parents[1]
JS = (ROOT / "agentos" / "ui" / "src" / "js" / "24zo-story.js").read_text()
CSS = (ROOT / "agentos" / "ui" / "src" / "css" / "55d-story.css").read_text()
CHART = {"kind": "chart", "chart_type": "bar", "title": "t", "series": [{"name": "a", "points": [["x", 1], ["y", 2]]}]}


def test_the_page_is_told_how_each_picture_was_drawn():
    for shape, (w, h) in storyroom.SIZES.items():
        f = storyroom.frame_of(CHART, shape)
        p = storyroom.pad_of(CHART, shape)
        assert (f["w"], f["h"], f["top"], f["bottom"], f["shape"]) == (w, h, p[0], p[2], shape), "one reading for the photographer and the page"
        assert f["top"] + f["bottom"] < h * .75, "what it shows has room between the question and the words"
    src = (ROOT / "agentos" / "storyroom.py").read_text()
    assert src.count('"wide": [70, 0, 220, 0]') == 1 and "pad_of(sc, shape)" in src[src.index("async def draw"):], "the clear space is written once"
    assert '"frame": frame_of(sc, shape)' in src


def test_a_picture_is_placed_by_its_numbers_and_the_room_is_watched():
    assert "function storyFit()" in JS and "function storyRoomChanged()" in JS and "new ResizeObserver(" in JS
    assert "i._frame=d.frame" in JS and "storyFit();i.classList.add('in')" in JS, "it is fitted before it is shown"
    assert re.search(r"sh!==STORY\.shape\)\{STORY\.shape=sh;STORY\.key='';if\(STORY\.id\)storyLoad\(STORY\.id\)", JS), "another shape of room asks for that shape's picture"
    assert "postMessage({pad:storyPad()}" in JS, "a live one is told the room the words leave"
    assert ".sy-pic.whole{object-fit:fill" in CSS and ".sy-soft{" in CSS, "shown whole it stands on a soft copy of itself"
    assert "STORY.ro.disconnect()" in JS, "and the watcher goes when the picture does"


def _fit(room, pic, frame, pad):
    """storyFit's own arithmetic, run in Node on its source so the test can't drift from the page."""
    m = re.search(r"const \[pt,,pb\]=storyPad\(\),(.*?)\n\s*Object\.assign\(i\.style", JS, re.S)
    code = ("const rw=%d,rh=%d,W=%d,H=%d,f=%s,storyPad=()=>%s;const [pt,,pb]=storyPad(),%s;console.log(JSON.stringify({whole,x,y,w,h,pt,pb}))"
            % (room[0], room[1], pic[0], pic[1], json.dumps(frame), json.dumps(pad), m[1].rstrip().rstrip(";")))
    return json.loads(subprocess.run(["node", "-e", code], capture_output=True, text=True, check=True).stdout)


def test_the_arithmetic_never_cuts_or_covers_what_the_picture_shows():
    tall = storyroom.frame_of(CHART, "tall")
    r = _fit((934, 599), (800, 1380), tall, [50, 0, 190, 0])                  # the reported case: a narrow picture in a wide room
    assert r["whole"] and r["w"] <= 934 and r["x"] >= 0, "its sides stay in"
    top, bottom = r["y"] + r["h"] * tall["top"] / tall["h"], r["y"] + r["h"] * (1 - tall["bottom"] / tall["h"])
    assert top >= 50 - 1 and bottom <= 599 - 190 + 1, f"and what it shows stands between the question and the words {top, bottom}"
    wide = storyroom.frame_of(CHART, "wide")
    r = _fit((1440, 900), (1800, 1125), wide, [60, 0, 215, 0])                # drawn for this room: it fills it
    assert not r["whole"] and abs(r["w"] - 1440) < 2 and abs(r["h"] - 900) < 2 and abs(r["y"]) < 2
    r = _fit((934, 599), (1800, 1125), wide, [50, 0, 240, 0])                 # the same picture under taller words: whole, never covered
    bottom = r["y"] + r["h"] * (1 - wide["bottom"] / wide["h"])
    assert r["whole"] and bottom <= 599 - 240 + 1
