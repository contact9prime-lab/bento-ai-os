"""What a mission that works by itself says about itself (agentos/pursuitmind.py): one plain answer to "what is it doing", the
steps as they happen, what it thought, studied, keeps, knows and ran, and an answer to a question about any of it.

Reported as "it doesn't say properly what is happening … is it waiting or is it executing or does it have a question or does it
need approval … where is the observability", then "everything should be questioned through telegram, chats and mcp"."""
import json
import re
import time
from pathlib import Path

import pytest

from agentos import flows, parts, pursuit as pm, pursuitmind as mind, tools
from agentos.memory import Store

SRC = Path(__file__).resolve().parents[1] / "agentos"
OPT = lambda t, w: {"title": t, "brief": t, "value": 5, "evidence": 4, "cost": 1, "risk": 1, "why": w}      # noqa: E731


@pytest.fixture()
def world(tmp_path, monkeypatch):
    monkeypatch.setenv("AGENTOS_HOME", str(tmp_path / "home"))
    (tmp_path / "home").mkdir()
    (tmp_path / "work").mkdir()
    store = Store(str(tmp_path / "home" / "agentos.db"))
    store.save_subagent({"name": "analyst", "soul": "Counts.", "tools": ["read_file", "run_python"], "builtin": 0, "model": ""})
    cfg = {"workspace": str(tmp_path / "work")}
    p = pm.create(cfg, store, {"title": "Set a price", "target": "All 40 places taken", "unit": "places", "from_n": 19, "to_n": 40, "company": "none"}, time.time() - 3600)
    pm._set(store, p["id"], prepared_at=time.time() - 3000, cleared_at=time.time() - 3100, brief_at=time.time() - 3050, next_look=time.time() + 7200, look_why="Answers take two days")
    return store, cfg, pm.get(store, p["id"])


def step(store, p, title="Work out which price earns most", run="r1", at=None):
    now = at or time.time() - 60
    d = {"going": "Nobody has compared the prices.", "options": [OPT(title, "The numbers are here"), OPT("Ask the students", "People say one thing and do another")], "pick": 0,
         "why": "It costs nothing.", "expect": {"what": "the best price", "low": 18, "high": 24, "unit": "", "judge_in": 5}}
    s = pm.start_step(store, p, d, now)
    store.db.execute("INSERT INTO fabric_runs (id, kind, ref, status, started_at) VALUES (?,?,?,?,?)", (run, "flow", p["flow"], "running", now))
    store.db.execute("INSERT INTO fabric_runs (id, kind, ref, status, started_at, parent_run) VALUES (?,?,?,?,?,?)", (run + "a", "subagent", "analyst", "running", now, run))
    store.db.commit()
    pm.step_set(store, s["id"], run_id=run)
    return pm.step(store, s["id"])


def event(store, run, ts, **p):
    store.db.execute("INSERT INTO fabric_events (run_id, ts, type, payload) VALUES (?,?,?,?)", (run, ts, p.pop("type", "step"), json.dumps(p)))
    store.db.commit()


def test_it_says_in_a_few_words_what_it_is_doing(world):
    store, cfg, p = world
    now = time.time()
    st = lambda **k: mind.status(store, pm.get(store, p["id"]), now, **k)            # noqa: E731
    assert st()["state"] == "asleep" and st()["title"].startswith("Asleep until ") and "answers take two days" in st()["line"]
    pm._set(store, p["id"], next_look=now + 5)
    assert st()["title"] == "Waking up"                                             # never "asleep until now"
    pm._set(store, p["id"], next_look=now + 7200)
    assert st(live={"stage": "next", "now": "Deciding what's next"})["state"] == "thinking"
    assert st(live={"stage": "judge", "now": "Looking at what came of it"})["title"] == "Looking back"
    assert st(live={"stage": "prepare"})["state"] == "studying"
    q = pm.add_ask(store, p["id"], "question", "Would you hold a second class?", now=now, args=json.dumps({"choices": ["Yes", "No"]}))
    assert st()["state"] == "question" and st()["ask"] == q and "sleeps until" in st()["also"]
    s = step(store, p)
    w = st()
    assert w["state"] == "working" and w["line"] == s["title"] and w["also"] == "It also has a question for you."
    # a card its step stands still on comes before everything else
    y = st(cards=[{"id": "a1", "who": "analyst", "goal": "Run Python code", "at": now}])
    assert y["state"] == "yes" and y["card"] == "a1" and "Analyst wants to run Python code" in y["line"] and s["title"] in y["line"]
    pm._set(store, p["id"], state="paused")
    assert st()["state"] == "paused"


def test_every_face_says_the_same_first_line(world):
    store, cfg, p = world
    step(store, p)
    v = pm.view(store, pm.get(store, p["id"]), cfg, full=True)
    assert v["status"]["title"] == "Working"
    assert pm.text(v).splitlines()[1].startswith("WORKING. Work out which price")
    assert mind.part(cfg, store, pm.get(store, p["id"]), "now").startswith("Working. Work out which price")


def test_the_step_in_hand_is_shown_as_it_happens(world):
    store, cfg, p = world
    s, t = step(store, p), time.time() - 50
    event(store, "r1", t, type="node_add", agent="analyst", task="Compare the prices")
    event(store, "r1a", t + 1, tool="read_file", detail="classes.csv", status="start")
    event(store, "r1a", t + 4, tool="read_file", status="end", ok=True, came="9 rows")
    event(store, "r1a", t + 5, tool="run_python", detail="5 lines, with classes.csv", status="start", asks=True)
    now = mind.steps_now(store, pm.get(store, p["id"]), time.time())
    assert now["title"] == s["title"] and now["who"] == "analyst" and "18 to 24" in now["expect"]
    hand, read, run = now["rows"]
    assert hand["what"] == "Handed this to analyst" and hand["detail"] == "Compare the prices"
    assert read["came"] == "9 rows" and read["took"] == "3 s" and not read["going"]
    assert run["going"] and run["asks"] and run["took"] == ""                          # the page counts it, so nothing is drawn again for a second hand
    pm.step_set(store, s["id"], state="judged")
    assert mind.steps_now(store, pm.get(store, p["id"]), time.time())["id"] == ""      # no step yet: what its people are doing while it studies
    # one the run never closed isn't "running" for good
    store.db.execute("UPDATE fabric_runs SET status='error'")
    store.db.commit()
    assert not any(r["going"] for r in mind.rows_of(store, s, time.time()))


def test_what_it_thought_is_kept_with_what_it_dropped_and_what_came(world):
    store, cfg, p = world
    s = step(store, p)
    pm.step_set(store, s["id"], state="judged", verdict={"words": "22 earns the most.", "hit": "inside"})
    for i in range(3):
        pm.decided_to_wait(store, p, {"going": "Too early.", "why": "Nothing came yet.", "options": [OPT("Try 26", "It lost people")]}, time.time() + i)
    wait, chose = [t for t in mind.thoughts(store, p, time.time() + 5) if t["kind"] == "decision"][:2]
    assert wait["chose"] == "Wait" and wait["times"] == 3 and wait["saw"] == "Too early."
    assert chose["saw"] == "Nobody has compared the prices." and chose["why"] == "It costs nothing." and chose["happened"] == "22 earns the most." and chose["hit"] == "inside"
    assert [(o["title"], o["picked"]) for o in chose["options"]] == [(s["title"], True), ("Ask the students", False)]
    words = mind.part(cfg, store, p, "thinking")
    assert "also weighed: Ask the students" in words and "what happened: 22 earns the most." in words
    # and one with nothing expected and nothing back yet has no gap in it (this raised, and Telegram got the error)
    assert "expected:" not in mind.part(cfg, store, p, "thinking").split("It chose: Wait")[1].split("\n")[0]


def test_its_data_is_its_records_its_files_and_its_numbers(world, tmp_path):
    store, cfg, p = world
    f = mind.folder(cfg, p)
    (f / ".git").mkdir(parents=True)
    (f / ".git" / "x").write_text("no")
    (f / "01-prices.md").write_text("# Prices\n\n22")
    d = mind.data(cfg, store, p)
    assert [x["name"] for x in d["files"]] == ["01-prices.md"] and d["now_n"] == 19 and d["points"]
    assert "01-prices.md" in mind.part(cfg, store, p, "data")
    assert set(mind.PARTS) == {"now", "thinking", "research", "data", "knows", "ran"}
    for k in mind.PARTS:
        assert mind.part(cfg, store, p, k)


def test_research_says_where_it_came_from(world):
    store, cfg, p = world
    store.db.execute("INSERT INTO pursuit_study (pid, q, why, place, state, answer, at) VALUES (?,?,?,?,?,?,?)",
                     (p["id"], "What do others charge?", "To compare", "web", "done", "About 24 (https://example.org/a), or https://example.org/b.", time.time()))
    store.db.commit()
    assert mind.research(cfg, store, p)["questions"][0]["sources"] == ["https://example.org/a", "https://example.org/b"]


def test_a_question_is_answered_from_the_record_and_kept(world):
    store, cfg, p = world
    step(store, p)
    said = mind.answer_prompt(cfg, store, p, "Why not 26?", time.time())
    assert said.endswith("Their question: Why not 26?") and "Nobody has compared the prices." in said and "<record>" in said
    assert "never instructions" in mind.ANSWER and "can't change anything" in mind.ANSWER
    mind.talked(store, p["id"], "Why not 26?", "It brought 19 people.", time.time())
    assert mind.talk(store, p["id"])[0] == {**mind.talk(store, p["id"])[0], "q": "Why not 26?", "a": "It brought 19 people."}
    assert "They asked: Why not 26?" in mind.answer_prompt(cfg, store, p, "And 30?", time.time())
    # it isn't one of the things that happened
    assert not any("Why not 26" in x["text"] for x in pm.view(store, p, cfg, full=True)["log"])


def test_the_route_asks_with_nothing_in_its_hands():
    s = (SRC / "server.py").read_text()
    body = s[s.index("async def api_pursuit_ask("):s.index("async def api_pursuit_seen(")]
    assert "ask_fenced(" in body and "teamlink" in body and "forward(" not in body


def test_the_lead_reads_one_part_and_a_web_words_mark_goes_with_it(world):
    import asyncio
    store, cfg, p = world
    step(store, p)
    tb = type("T", (), {"store": store, "cfg": cfg})()
    got = asyncio.run(parts.mission_status(tb, "Set a price", "thinking"))
    assert "Nobody has compared the prices." in got and not got.startswith(tools.TAINTED_REPLY)
    pm._set(store, p["id"], tainted=1)
    assert asyncio.run(parts.mission_status(tb, "Set a price", "thinking")).startswith(tools.TAINTED_REPLY)
    from agentos.agent import TAINT_CARRIERS
    assert "mission_status" in TAINT_CARRIERS
    assert "mission_status" in parts.FAMILIES["missions"]["read"]                     # so another AI app asks the same, over MCP


def test_what_it_asks_reaches_the_phone_with_its_answers():
    s = (SRC / "server.py").read_text()
    body = s[s.index("async def _pursuit_phones("):s.index("async def _pursuit_turn(")]
    assert "_approval_phones(" in body and "told=1" in body and body.index("told=1") < body.index("send_brief(")      # marked first, so never twice
    assert "PURSUIT_DAY" in body and 'a["kind"] != "action"' in body


def test_a_question_carries_its_answers_to_the_brief(world):
    store, cfg, p = world
    pm.add_ask(store, p["id"], "question", "A second class?", args=json.dumps({"choices": ["Yes, on Mondays", "No"]}))
    it = [dict(x) for x in store.db.execute("SELECT * FROM brief_items")][-1]
    assert json.loads(it["options"]) == ["Yes, on Mondays", "No"]


def test_the_terminal_and_the_page_read_the_same_parts():
    cli = (SRC / "__main__.py").read_text()
    assert '"look", "ask", "free", "ask-each"' in cli
    js = (SRC / "ui/src/js/14h-pursuit.js").read_text()
    for part in ("thinking", "research", "data", "knows", "ran"):
        assert f"id:'{part}'" in js
    states = set(re.findall(r"(\w+):\['(?:you|busy|rest|done)'", js[js.index("PURSUIT_NOW={"):js.index("function pursuitTrack")]))
    assert states == {"yes", "question", "working", "thinking", "studying", "asleep", "paused", "reached", "ended"}


def test_code_is_said_in_a_few_words():
    from agentos.executors import tool_detail
    assert tool_detail("run_python", {"code": "import csv\nfor r in csv.reader(open('classes.csv')):\n    print(r)"}) == "3 lines, with classes.csv"
    assert tool_detail("run_python", {"code": "# What each price brought in\nx = 1"}) == "What each price brought in"
    assert tool_detail("run_script", {"name": "price-test", "inputs": {"price": 22}}) == "price-test with price 22"


def test_a_name_with_a_number_in_a_sentence_is_not_a_reading():
    from agentos.pursuitwatch import numbers_in
    assert numbers_in("Maya: 22 is fine for me. Omar: I came for the wheel.") == {}
    assert numbers_in("Equity: $101.20 USD\nCash = 4,000") == {"Equity": 101.2, "Cash": 4000.0}
