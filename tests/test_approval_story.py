"""An approval says whose work it is, why it came up, and what the code is for (agentos/askedfor.py)."""
from __future__ import annotations

import pytest

from agentos import approvalcard, askedfor
from agentos.memory import Store


@pytest.fixture()
def store(tmp_path):
    return Store(tmp_path / "a.db")


CFG = {"company": {"id": "0be0be00", "name": "Open Air", "space_id": "s-open"},
       "office": {"departments": []},
       "companies": {"c1a7c1a7": {"company": {"id": "c1a7c1a7", "name": "Clay Room", "space_id": "s-clay"}, "office": {"departments": []}}}}


def _flow(store, name="market-watch", space="s-clay"):
    from agentos import flows
    f = flows.save(store, {"name": name, "title": "Watch the market", "mission": "Read the prices each morning and say what moved.", "roster": [], "permissions": {"own": {"tools": ["fetch_url"]}}})
    store.db.execute("UPDATE flows SET space_id=? WHERE name=?", (space, name))
    store.db.commit()
    return f


def test_a_step_of_another_companys_mission_says_so(store):
    _flow(store)
    s = askedfor.story(CFG, store, flow="market-watch")
    assert s["company"] == "Clay Room" and s["other"] is True
    assert s["mission"] and "Clay Room" in s["line"] and "Read the prices" in s["line"]
    tok = askedfor.NOW.set(s)
    try:
        c = approvalcard.card("run_python", {"code": "print(1)"})
    finally:
        askedfor.NOW.reset(tok)
    assert c["story"]["company"] == "Clay Room"
    for t in (approvalcard.told(c), approvalcard.message(c, "because")):
        assert "Clay Room" in t and "answer here" in t


def test_the_mission_is_found_from_the_run_of_somebody_it_handed_work_to(store):
    _flow(store)
    db = store.db
    db.execute("INSERT INTO fabric_runs(id,kind,ref,status) VALUES('top','flow','market-watch','running')")
    db.execute("INSERT INTO fabric_runs(id,kind,ref,parent_run,status) VALUES('kid','delegate','nora','top','running')")
    db.commit()
    assert askedfor.story(CFG, store, run_id="kid")["mission"]


def test_a_chat_says_the_question_that_led_here(store):
    cid = store.create_conversation("Channel names")
    store.add_message(cid, "user", "find me three names nobody uses")
    s = askedfor.story(CFG, store, cid=cid)
    assert "three names nobody uses" in s["line"] and s["chat"] == "Channel names" and not s["other"]


def test_nothing_known_says_nothing(store):
    assert askedfor.story({}, store) is None
    assert "story" not in approvalcard.card("run_python", {"code": "print(1)"})


def test_python_is_explained_before_it_is_shown():
    c = approvalcard.card("run_python", {"purpose": "Work out how fast the option prices moved this week", "code":
        "import requests, pandas\nr = requests.get('https://prices.example.com/x')\nopen('moves.csv','w').write(r.text)\n"})
    words = " ".join(c["means"])
    assert c["goal"].startswith("Work out how fast") and c["code"] is True
    assert "wants to run" in words and "3 lines" in words or "4 lines" in words
    assert "moves.csv" in words and "prices.example.com" in words and "pandas" in words
    assert c["body"].startswith("import requests"), "the code as it is, with no label in front"
    quiet = " ".join(approvalcard.card("run_python", {"code": "print(sum(range(9)))"})["means"])
    assert "didn't say what for" in quiet and "Nothing in its text" in quiet


def test_the_agent_is_asked_what_the_code_is_for_and_the_tools_take_it():
    from agentos import tools
    by = {t["name"]: t for t in tools.TOOL_SCHEMAS}
    assert "purpose" in by["run_python"]["parameters"]["required"]
    assert "purpose" in by["run_command"]["parameters"]["properties"]


def test_the_page_draws_the_story_and_folds_the_code():
    from pathlib import Path
    js = (Path(__file__).parent.parent / "agentos/ui/src/js/09-websocket.js").read_text()
    assert "apStory(card.story)" in js and "coOpenNamed(card.story.company)" in js and "See the code" in js
