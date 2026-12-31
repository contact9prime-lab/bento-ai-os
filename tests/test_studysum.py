"""What a study says, read first: a sentence, a few findings with their numbers drawn, and the notes behind them (studysum.py)."""
import asyncio
import json

import pytest

from agentos import pursuit as pm, pursuitmind, pursuitstudy as study, studysum as ss
from tests.test_pursuit import World, start

A = "An open evening brings in 6 people and 2 of them join, so a join rate of 33%. A paid ad brings 1,200 views and 3 people. Source: https://studio.example/numbers"
B = "**The room** holds 12 at a time.\n- Monday 4\n- Thursday 11\n- Saturday 12\nSources: https://studio.example/room"


@pytest.fixture()
def w(tmp_path):
    return World(tmp_path)


def studied(w, *answers):
    p = start(w)
    study.add(w.store, p["id"], [{"q": f"What about number {i}?", "why": "It decides", "place": "web"} for i, _ in enumerate(answers)], w.t)
    for r, a in zip(study.rows(w.store, p["id"]), answers):
        study.answered(w.store, r, a, w.t)
    return pm.get(w.store, p["id"]), study.rows(w.store, p["id"])


def note(r, **kw):
    return {"id": r["id"], "title": "Open evenings", "say": "An open evening brings 6 people and 2 join.", "subject": "What works", "figure": None, **kw}


def test_a_number_that_isnt_in_the_notes_never_reaches_the_page(w):
    p, rs = studied(w, A, B)
    good = {"title": "People by day", "unit": "people", "items": [{"label": "Monday", "n": 4}, {"label": "Thursday", "n": 11}, {"label": "Saturday", "n": 12}]}
    got = ss.read(json.dumps({"notes": [note(rs[0], say="An open evening brings 60 people."), note(rs[1], say="The room holds 12.", figure=good)]}), rs)
    assert got[rs[0]["id"]]["say"] == "" and got[rs[1]["id"]]["figure"] == {**good, "items": [{**x, "n": float(x["n"])} for x in good["items"]]}
    bad = {**good, "items": [*good["items"][:2], {"label": "Saturday", "n": 19}]}
    assert ss.read(json.dumps({"notes": [note(rs[1], figure=bad)]}), rs)[rs[1]["id"]]["figure"] is None, "one made-up bar and there is no picture"
    assert ss.traced("1,200 views", A) and ss.traced("three of the 5", A) and not ss.traced("about 45%", A)


def test_a_picture_is_two_to_eight_different_amounts():
    n = "1 2 3 4 5 5"
    f = lambda *ns: ss._figure({"title": "x", "items": [{"label": f"l{i}", "n": v} for i, v in enumerate(ns)]}, n)     # noqa: E731
    assert f(1, 2) and not f(1) and not f(5, 5) and not f(-1, 2) and not ss._figure({"items": "no"}, n)


def test_the_whole_is_a_sentence_findings_and_subjects(w):
    p, rs = studied(w, A, B, "NOT FOUND. Nobody says.")
    fig = {"title": "People by day", "unit": "people", "items": [{"label": "Monday", "n": 4}, {"label": "Saturday", "n": 12}]}
    ss.keep(w.store, rs[:2], ss.read(json.dumps({"notes": [note(rs[0]), note(rs[1], title="The room", say="The room is full on Saturday at 12.", subject="The room", figure=fig)]}), rs))
    rs = study.rows(w.store, p["id"])
    whole = {"headline": "Open evenings fill the classes, and Saturday has no room left.", "points": [
        {"title": "Evenings work", "say": "6 come and 2 join.", "so": "Hold one every week.", "from": [rs[0]["id"], 999]},
        {"title": "Saturday is full", "say": "12 come on Saturday.", "so": "Use Monday.", "from": [rs[1]["id"]]},
        {"title": "Made up", "say": "It brings 480 people.", "so": "", "from": [rs[0]["id"]]}],
        "subjects": [{"name": "What works", "say": "Evenings.", "ids": [rs[0]["id"]]}, {"name": "The room", "say": "", "ids": [rs[1]["id"], rs[0]["id"]]}]}
    got = ss.read_whole(json.dumps(whole), rs)
    assert [x["title"] for x in got["points"]] == ["Evenings work", "Saturday is full"] and got["points"][0]["from"] == [rs[0]["id"]]
    assert [s["ids"] for s in got["subjects"]] == [[rs[0]["id"]], [rs[1]["id"]]], "a question is in one subject"
    pm._set(w.store, p["id"], found=json.dumps(got))
    v = pursuitmind.research(w.cfg, w.store, pm.get(w.store, p["id"]))
    assert v["sum"]["headline"].startswith("Open evenings") and v["sum"]["points"][1]["figure"]["title"] == "People by day" and v["sum"]["lost"] == [rs[2]["id"]] and not v["sum"]["waits"]
    assert v["questions"][0]["title"] == "Open evenings" and v["questions"][0]["answer"] == A and v["questions"][0]["sources"], "the notes are whole, behind it"
    said = pursuitmind.text(w.cfg, w.store, pm.get(w.store, p["id"]), "research", w.t) if hasattr(pursuitmind, "text") else ss.text(pm.get(w.store, p["id"]), rs)
    assert said.startswith("Open evenings fill") and "Monday 4 people, Saturday 12 people" in said
    assert ss.read_whole(json.dumps({**whole, "headline": "You need 700 people."}), rs) is None, "asked again, never shown"


def test_the_engine_sums_up_what_it_studied_and_only_what_is_new(w):
    p, rs = studied(w, A, B, A.replace("33", "34"))
    asked = []

    async def ask(p_, system, prompt):
        asked.append(prompt)
        if '"notes"' in prompt:
            ids = [r["id"] for r in rs_now() if f'<note id="{r["id"]}">' in prompt]
            return json.dumps({"notes": [{"id": i, "title": "T", "say": "It works.", "subject": "Ways", "figure": None} for i in ids]}), ""
        return json.dumps({"headline": "It can be reached.", "points": [{"title": "It works", "say": "It works.", "so": "Do it.", "from": [rs[0]["id"]]}], "subjects": []}), ""
    rs_now = lambda: study.rows(w.store, p["id"])                    # noqa: E731
    e = w.engine
    e.ask = ask
    assert asyncio.run(e.sum_up(p["id"])) and len(asked) == 2
    assert not asyncio.run(e.sum_up(p["id"])) and len(asked) == 2, "nothing new, nothing asked"
    v = ss.view(pm.get(w.store, p["id"]), rs_now())
    assert v["headline"] == "It can be reached." and v["subjects"] == [{"name": "Ways", "say": "", "ids": [r["id"] for r in rs]}] or v["subjects"][0]["name"] == "Also found"


def test_the_notes_end_where_the_addresses_start():
    assert study.notes(A) == "An open evening brings in 6 people and 2 of them join, so a join rate of 33%. A paid ad brings 1,200 views and 3 people."
    assert study.notes(B).endswith("Saturday 12") and study.notes("Source: x") == "Source: x" and study.notes("The source: a book.") == "The source: a book."
    assert "http" not in study.first_words("It works. Source: https://a.example/b") and study.bare("**It has not** run `x.py`, see [the page](https://a)") == "It has not run x.py, see the page"


def test_an_ai_that_doesnt_answer_leaves_the_notes(w):
    p, rs = studied(w, A, B)

    async def ask(p_, system, prompt):
        return "", "no brain"
    e = w.engine
    e.ask = ask
    assert not asyncio.run(e.sum_up(p["id"]))
    v = pursuitmind.research(w.cfg, w.store, pm.get(w.store, p["id"]))
    assert v["sum"]["headline"] == "" and v["sum"]["waits"] and v["questions"][0]["say"].startswith("An open evening"), "its first sentence, until there is better"
