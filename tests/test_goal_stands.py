"""How far a goal is and what holds it up, said at the top of its page, and whether setting up counts towards the first
day's AI, which is the person's to choose.

Asked for after a real goal used three quarters of its daily allowance setting itself up ("that should be users choice")
and a page nobody could read at a glance ("showing the progress or where it is stuck")."""
import asyncio
import pathlib
from types import SimpleNamespace

import pytest

from agentos import parts
from agentos import pursuit as pm
from agentos.tools import TOOL_SCHEMAS
from tests.test_pursuit import DAY, HOUR, MIN, World, start

ROOT = pathlib.Path(__file__).resolve().parent.parent

ALL = [*TOOL_SCHEMAS, *parts.SCHEMAS]


@pytest.fixture()
def w(tmp_path, monkeypatch):
    w = World(tmp_path)
    monkeypatch.setattr(pm, "time", SimpleNamespace(time=lambda: w.t))
    return w


def spend(w, p, n, at):
    """The goal's own thinking used this much AI at that moment."""
    w.store.db.execute("INSERT INTO usage (id, ts, model, surface, principal, tokens_in, tokens_out, cost_usd, kind) VALUES (?,?,?,?,?,?,?,?,?)",
                       (f"u{at}{n}", at, "m", "background", pm.thinker(p), n, 0, 0, "background"))
    w.store.db.commit()


def first_mission(w, p, at):
    w.store.db.execute("INSERT INTO pursuit_steps (id, pid, n, title, state, started_at) VALUES (?,?,?,?,?,?)", (f"s{at}", p["id"], 1, "Count the names", "doing", at))
    w.store.db.commit()


def now(w, p):
    return pm.get(w.store, p["id"])


# ---- setting up and the first day's AI

def test_setting_up_counts_unless_the_person_says_otherwise(w):
    p = start(w)
    assert p["limits"]["setup_day"] == 1, "nothing changes for a goal nobody chose for"
    spend(w, p, 900_000, w.t + 60)
    first_mission(w, p, w.t + 10 * MIN)
    spend(w, p, 50_000, w.t + 11 * MIN)
    t = w.t + 12 * MIN
    assert pm.tokens_today(w.store, p, t) == 950_000 and pm.setup_used(w.store, p, t) == 0


def test_set_apart_today_starts_when_its_first_mission_goes_out(w):
    p = start(w)
    spend(w, p, 900_000, w.t + 60)
    p = pm.edit(w.cfg, w.store, p["id"], {"limits": {"setup_day": False}}, w.t + 2 * MIN)
    assert p["limits"]["setup_day"] == 0 and "its own AI allowance" in pm.log(w.store, p["id"], 5)[0]["text"]
    assert pm.tokens_today(w.store, p, w.t + 3 * MIN) == 900_000, "while it is still setting up, setting up is held to a day's allowance itself"
    first_mission(w, p, w.t + 10 * MIN)
    spend(w, p, 50_000, w.t + 11 * MIN)
    t = w.t + 12 * MIN
    assert pm.tokens_today(w.store, p, t) == 50_000 and pm.setup_used(w.store, p, t) == 900_000
    v = pm.view(w.store, now(w, p), w.cfg, t, full=True)
    assert v["used"]["tokens"] == 50_000 and v["used"]["setup"] == 900_000
    spend(w, p, 70_000, w.t + DAY + HOUR)
    assert pm.tokens_today(w.store, p, w.t + DAY + 2 * HOUR) == 70_000 and pm.setup_used(w.store, p, w.t + DAY + 2 * HOUR) == 0, "the day after is an ordinary day"


def test_the_limit_question_offers_it_and_only_the_person_takes_it(w):
    p = start(w)
    spend(w, p, 2_100_000, w.t + 60)
    first_mission(w, p, w.t + 10 * MIN)
    t = w.t + 12 * MIN
    assert pm.may_look(w.store, p, t)[0] is False
    assert pm.ask_more(w.store, p, t)
    a = next(a for a in pm.asks(w.store, p["id"]) if a["kind"] == "more")
    assert pm.setup_offer(w.store, p, a)
    v = pm.view(w.store, now(w, p), w.cfg, t, full=True)
    assert [x.get("setup") for x in v["waiting"] if x["kind"] == "more"] == [pm.MORE_SETUP], "the page gets the answer to offer"
    assert pm.options(w.store, a)[-1] == pm.MORE_SETUP if hasattr(pm, "options") else True
    pm.answer(w.store, a["id"], True, pm.MORE_SETUP, t)
    q = now(w, p)
    assert q["limits"]["setup_day"] == 0 and q["limits"]["tokens_day"] == p["limits"]["tokens_day"], "their choice is kept, and the limit itself isn't raised"
    assert pm.may_look(w.store, q, t)[0] is True and pm.tokens_today(w.store, q, t) == 0
    assert not pm.setup_offer(w.store, q, a), "once chosen it isn't offered again"
    for tool in ALL:
        props = set((tool.get("parameters") or {}).get("properties") or {})
        assert not props & {"limits", "setup_day", "tokens_day", "looks_day"}, f"{tool['name']}: no agent tool sets a limit or what counts towards it"


def test_it_is_not_offered_for_looks_or_on_a_later_day(w):
    p = start(w)
    assert not pm.setup_offer(w.store, p, {"args": {"looks": True}, "at": w.t})
    assert not pm.setup_offer(w.store, p, {"args": {}, "at": w.t + 2 * DAY})
    assert not pm.setup_offer(w.store, p, {"args": {}, "at": w.t + 60}), "setting up used nothing, so there is nothing to count apart"
    spend(w, p, 400_000, w.t + 30)
    assert pm.setup_offer(w.store, p, {"args": {}, "at": w.t + 60})
    assert pm.limit_words("setup_day", 1) != pm.limit_words("setup_day", 0)


def test_the_goal_page_keeps_its_place_when_it_reads_again():
    """Found taking a picture: `GOALS.at` was both when the list was read and which page the scroll belonged to, so
    every reload sent the page to its top."""
    src = (ROOT / "agentos/ui/src/js/27f-goals.js").read_text()
    paint = src[src.index("function goalPaint()"):src.index("async function goalDo(")]
    assert "GOALS.where===at" in paint and "GOALS.where=at" in paint and "GOALS.at" not in paint.replace("(`at`)", "")
    assert "GOALS.at=Date.now()" in src, "the time the list was read keeps its own name"


# ---- how far it is and what holds it up

def stands(w, p, t=None):
    return pm.view(w.store, now(w, p), w.cfg, t or w.t, full=True)["stands"]


def test_how_far_is_counted_not_judged(w):
    p = start(w)
    s = stands(w, p, w.t + HOUR)
    m = {x["id"]: x for x in s["meters"]}
    assert m["number"]["words"] == "12 of 40" and m["number"]["label"] == "Students" and m["number"]["frac"] == 0
    assert m["time"]["words"].endswith("days to go") and 0 <= m["time"]["frac"] < 0.1
    assert m["ai"]["words"] == "0% used" and m["ai"]["tone"] == ""
    spend(w, p, 1_700_000, w.t + 60)
    assert {x["id"]: x for x in stands(w, p, w.t + HOUR)["meters"]}["ai"] == {"id": "ai", "label": "Today\u2019s AI", "words": "85% used", "frac": 0.85, "tone": "warn"}
    assert s["held"] == [] and s["clear"] == "Nothing is holding it up."


def test_what_holds_it_up_is_said_with_the_way_on(w):
    p = start(w)
    aid = pm.add_ask(w.store, p["id"], "question", "Which evening suits you?", "It decides the first try-out.", now=w.t)
    s = stands(w, p, w.t + 5 * MIN)
    assert [h["id"] for h in s["held"]] == ["ask"] and s["clear"] == ""
    h = s["held"][0]
    assert h["words"] == "It waits for your answer: Which evening suits you?" and h["go"] == {"label": "See it", "do": "ask", "arg": aid} and h["since"] == w.t
    spend(w, p, 2_000_000, w.t + 60)
    s = stands(w, p, w.t + 5 * MIN)
    assert [h["id"] for h in s["held"]] == ["ask", "limit"] and "carries on" in s["held"][1]["words"] and s["held"][1]["go"]["do"] == "limits"
    pm.set_state(w.store, p["id"], "paused", "", w.t + 6 * MIN)
    s = stands(w, p, w.t + 7 * MIN)
    assert [h["id"] for h in s["held"]] == ["paused"] and s["held"][0]["go"] == {"label": "Carry on", "do": "resume"}
    assert not any(m["id"] == "ai" for m in s["meters"]), "a paused goal uses nothing"


def test_a_goal_that_is_over_is_held_up_by_nothing(w):
    p = start(w)
    pm.set_state(w.store, p["id"], "reached", "You said so.", w.t + MIN)
    s = stands(w, p, w.t + 2 * MIN)
    assert s["held"] == [] and s["clear"] == ""


def test_only_three_are_said_and_the_rest_are_counted(w):
    p = start(w)
    for i in range(5):
        pm.add_ask(w.store, p["id"], "question", f"Question {i}?", "", now=w.t + i)
    s = stands(w, p, w.t + MIN)
    assert len(s["held"]) == pm.HELD_MAX and s["more"] == 2


def test_it_is_in_the_words_every_face_prints(w):
    p = start(w)
    pm.add_ask(w.store, p["id"], "question", "Which evening suits you?", "", now=w.t)
    text = pm.text(pm.view(w.store, now(w, p), w.cfg, w.t + MIN, full=True))
    assert "Held up by: It waits for your answer: Which evening suits you?" in text and "12 of 40" in text
