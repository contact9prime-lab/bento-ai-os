"""The registry's pictures show an app working: a tour, framed, chosen with the AI.

Reported as "the images look very dull; it needs to take images of different things to make it more
intuitive to download". apppublish.screenshots tours the app: its example, the views the AI picks, a phone
when the app fits one, the widget; each framed with a caption; nothing pressed that changes, sends or
spends; no picture of an error or of the same screen twice.
"""
import asyncio
import shutil
from pathlib import Path

import pytest

from agentos import apppublish as ap

ROOT = Path(__file__).resolve().parents[1]
C = [{"i": 0, "text": "Try it with an example", "tab": False}, {"i": 1, "text": "Today", "tab": True},
     {"i": 2, "text": "History", "tab": True}, {"i": 3, "text": "Delete all", "tab": False},
     {"i": 4, "text": "Settings", "tab": True}, {"i": 5, "text": "Send to Sam", "tab": True}]


def test_the_tour_presses_the_example_first_and_never_anything_that_changes_sends_or_spends():
    assert ap.tour_plan(C) == {"example": 0, "views": [[1, "Today"], [2, "History"]]}
    got = ap.tour_plan(C, [[3, "x"], [5, "y"], [2, "See your week"], [9, "?"], [4, "Set your goal"]])
    assert got["views"] == [[2, "See your week"], [4, "Set your goal"]], "delete/send and unknown indexes are dropped"
    assert ap.tour_plan(C, [[2, "\x1b[31mred\x07"]])["views"][0][1] == "[31mred", "a caption is plain text"
    assert ap.tour_plan([{"i": 0, "text": "Clear done", "tab": True}]) == {"example": None, "views": []}


def test_the_ais_choice_is_read_strictly_and_its_prompt_lists_only_safe_controls():
    assert ap.read_choice('Sure: [[2, "See your week"], [4, "Set a goal"]]') == [[2, "See your week"], [4, "Set a goal"]]
    assert ap.read_choice("I'd pick the second one") == [] and ap.read_choice('[["two", "x"]]') == []
    msgs = ap.choose_prompt("Habits", "track habits", C)
    assert "Never pick one that deletes, sends, buys" in msgs[0]["content"]
    assert "ask an AI or fetch" in msgs[0]["content"], "a view that needs the AI may not answer while photographed"
    assert "1: Today (tab)" in msgs[1]["content"]


def test_failures_and_empty_presses_get_no_picture():
    assert ap.TOUR_FAILED.search("The coach could not answer: llm stream unavailable (HTTP 403)")
    assert not ap.TOUR_FAILED.search("Read 10 pages\n12 days")
    src = (ROOT / "agentos/apppublish.py").read_text()
    tour = src[src.index("async def _tour("):]
    assert "if TOUR_FAILED.search(new):" in tour and "if len(new.strip()) < 12:" in tour
    assert "if wide <= 392:" in tour, "a phone picture only of an app that fits a phone"
    assert "SHOT_WHY[0] = f\"the browser stopped" in src, "a crash is said, never 'no browser here'"


@pytest.mark.skipif(not ap.__dict__.get("screenshots") or not shutil.which("google-chrome") and not shutil.which("chromium"),
                    reason="needs a Chromium-family browser")
def test_a_real_app_gets_framed_pictures_of_different_things():
    html = (ROOT / "agentos/sampleapps/habit-tracker.html").read_text()
    shots = asyncio.run(ap.screenshots(html, html, "http://127.0.0.1:9", name="Habit Tracker"))
    assert len(shots) >= 2 and len({hash(s) for s in shots}) == len(shots)
    import struct
    assert all(struct.unpack(">II", s[16:24]) == (1600, 1000) for s in shots), "every picture framed at 1600x1000"
