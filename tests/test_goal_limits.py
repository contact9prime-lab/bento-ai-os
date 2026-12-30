"""Limits are an option on the goal, and one of the options is no daily limit (agentos/pursuit.py).

Reported as "the limits should be an option in the goals, I am getting the limits hit again and again". A goal stopped at
its daily AI or its daily looks, asked "carry on?", and "Yes, and stop asking me this" doubled the number, so it asked
again at twice that, and again."""
import re
from pathlib import Path

import pytest

from agentos import pursuit as pm
from agentos.tools import TOOL_SCHEMAS
from tests.test_pursuit import World, start  # noqa: F401

SRC = Path(__file__).resolve().parents[1] / "agentos"


@pytest.fixture()
def w(tmp_path):
    return World(tmp_path)


def looked(w, p, n):
    for _ in range(n):
        pm.note(w.store, p["id"], "look", "It looked.", w.t)


def test_no_daily_limit_is_the_persons_to_set_and_nobody_elses(w):
    p = start(w)
    assert p["limits"]["tokens_day"] == 2_000_000 and p["limits"]["looks_day"] >= pm.LEAST_LOOKS
    # a draft, a tool or a model's answer can't take a limit off: it comes back inside the lowest and highest
    assert pm.clean_limits({"tokens_day": 0, "looks_day": "none"}) == pm.clean_limits({})
    assert start(w, title="Another", limits={"tokens_day": 0, "looks_day": 0})["limits"]["tokens_day"] == 2_000_000
    # the person's own door keeps it, and it is still off when read back
    got = pm.edit(w.cfg, w.store, p["id"], {"limits": {"tokens_day": 0, "looks_day": "none"}}, w.t)
    assert got["limits"]["tokens_day"] == 0 and got["limits"]["looks_day"] == 0 and pm.get(w.store, p["id"])["limits"]["tokens_day"] == 0
    assert got["limits"]["sends_day"] == p["limits"]["sends_day"]          # what it may post keeps its limit
    said = [x["text"] for x in pm.log(w.store, p["id"], 5)]
    assert any("no daily limit on AI" in t and "it was at most 2,000,000 AI tokens a day" in t for t in said)
    assert pm.limit_words("tokens_day", 0) == "no daily limit on AI" and "no daily limit" in pm.limit_words("looks_day", 0)
    # posts and messages have no such thing: 0 there still means none may go
    assert pm.clean_limits({"sends_day": 0}, free=True)["sends_day"] == 0 and "sends_day" not in pm.UNLIMITED


def test_with_no_daily_limit_it_isnt_stopped_and_isnt_asked(w):
    p = start(w)
    looked(w, p, p["limits"]["looks_day"])
    assert pm.may_look(w.store, pm.get(w.store, p["id"]), w.t)[0] is False
    pm.edit(w.cfg, w.store, p["id"], {"limits": {"looks_day": 0, "tokens_day": 0}}, w.t)
    p = pm.get(w.store, p["id"])
    looked(w, p, 200)
    assert pm.may_look(w.store, p, w.t) == (True, "", w.t)
    # a "carry on?" that was waiting is answered by that: it leaves the page, and the goal isn't held for it
    q = start(w, title="Find a second room")
    looked(w, q, q["limits"]["looks_day"])
    assert pm.ask_more(w.store, q, w.t, looks=True) and [a for a in pm.asks(w.store, q["id"]) if a["kind"] == "more"]
    pm.edit(w.cfg, w.store, q["id"], {"limits": {"sends_day": 4}}, w.t)                # another limit: the question stays
    assert [a for a in pm.asks(w.store, q["id"]) if a["kind"] == "more"]
    pm.set_limits(w.cfg, w.store, {"looks_day": 0}, q["id"], now=w.t)
    q = pm.get(w.store, q["id"])
    assert not [a for a in pm.asks(w.store, q["id"]) if a["kind"] == "more"] and q["next_look"] <= w.t
    assert not [h for h in pm.view(w.store, q, w.cfg, now=w.t, full=True)["stands"]["held"] if h["id"] == "limit"]
    assert pm.day_tokens(p, w.t) == pm.NO_LIMIT and pm.day_looks(p, w.t) == pm.NO_LIMIT
    v = pm.view(w.store, p, w.cfg, now=w.t, full=True)
    ai = next(m for m in v["stands"]["meters"] if m["id"] == "ai")
    assert "no daily limit" in ai["words"] and ai["frac"] == 0 and not ai["tone"]
    # one step still has a share it is told at: a third of an ordinary day, or one shut door could run all night
    assert pm.LIMITS["tokens_day"][0] * pm.STEP_SHARE > 0


def test_stop_asking_me_this_stops_asking(w):
    """It doubled the number before, so the same question came back at twice it, and again after that."""
    p = start(w)
    looked(w, p, p["limits"]["looks_day"])
    assert pm.ask_more(w.store, p, w.t, looks=True)
    a = next(x for x in pm.asks(w.store, p["id"]) if x["kind"] == "more")
    assert pm.STOP_ASKING in a["body"]
    pm.answer(w.store, a["id"], True, pm.MORE_ALWAYS, now=w.t)
    p = pm.get(w.store, p["id"])
    assert p["limits"]["looks_day"] == 0 and p["limits"]["tokens_day"] == 2_000_000          # that limit, and only that one
    assert any("no daily limit on how often it looks" in x["text"] and "Limits" in x["text"] for x in pm.log(w.store, p["id"], 6))
    looked(w, p, 500)
    assert pm.may_look(w.store, p, w.t)[0] is True
    # a plain yes is still for today only
    q = start(w, title="Find a second room")
    pm.ask_more(w.store, q, w.t)
    b = next(x for x in pm.asks(w.store, q["id"]) if x["kind"] == "more")
    pm.answer(w.store, b["id"], True, "Yes, carry on now", now=w.t)
    q = pm.get(w.store, q["id"])
    assert q["limits"]["tokens_day"] == 2_000_000 and pm.day_tokens(q, w.t) == 4_000_000


def test_one_choice_for_this_goal_the_others_and_new_ones(w):
    a, b = start(w), start(w, title="Find a second room")
    did = pm.set_limits(w.cfg, w.store, {"tokens_day": 0}, a["id"])
    assert did["changed"] == [a["title"]] and not did["new"] and did["words"] == "No daily limit on AI."
    assert pm.get(w.store, b["id"])["limits"]["tokens_day"] == 2_000_000 and "goal_limits" not in w.cfg
    did = pm.set_limits(w.cfg, w.store, {"tokens_day": 10_000_000, "looks_day": 0}, a["id"], others=True, new=True)
    assert sorted(did["changed"]) == sorted([a["title"], b["title"]]) and did["new"]
    assert [pm.get(w.store, x["id"])["limits"]["tokens_day"] for x in (a, b)] == [10_000_000, 10_000_000]
    assert w.cfg["goal_limits"] == {"tokens_day": 10_000_000, "looks_day": 0} and pm.defaults(w.cfg) == w.cfg["goal_limits"]
    # a goal started from now on has them, whatever a draft guessed for how often to look
    c = start(w, title="Sell forty mugs", limits={"looks_day": 20, "sends_day": 5})
    assert (c["limits"]["tokens_day"], c["limits"]["looks_day"], c["limits"]["sends_day"]) == (10_000_000, 0, 5)
    assert pm.offer(w.cfg, w.store, {"title": "Sell forty mugs"}, w.t)["limits"]["looks_day"] == 0          # and the set-up screen says the same
    # a number of their own for new goals gives way to what one goal is given; a limit they took off doesn't
    w.cfg["goal_limits"] = {"tokens_day": 500_000}
    assert start(w, title="Paint the hall", limits={"tokens_day": 3_000_000})["limits"]["tokens_day"] == 3_000_000
    assert start(w, title="Mend the kiln")["limits"]["tokens_day"] == 500_000
    with pytest.raises(pm.PursuitError):
        pm.set_limits(w.cfg, w.store, {"nonsense": 1}, a["id"])
    w.cfg["goal_limits"] = "all of it"                                     # a setting somebody mangled changes nothing
    assert pm.defaults(w.cfg) == {} and start(w, title="Glaze the bowls")["limits"]["tokens_day"] == 2_000_000


def test_only_a_person_reaches_the_limits():
    from agentos import users
    from agentos.tools import CONFIG_SAFE_KEYS
    assert "goal_limits" in users.USER_KEYS and "goal_limits" not in CONFIG_SAFE_KEYS
    names = {(t.get("function") or t).get("name") for t in TOOL_SCHEMAS}
    assert not [n for n in names if "limit" in n]
    srv = (SRC / "server.py").read_text()
    route = srv[srv.index('@app.put("/api/limits/goals")'):srv.index('@app.put("/api/pursuits/{pid}")')]
    assert "set_limits" in route and 'action="goal.limits"' in route and "save_config" in route
    for f in ("parts.py", "tools.py", "agent.py"):
        assert "pursuit.set_limits" not in (SRC / f).read_text() and "pm.set_limits" not in (SRC / f).read_text(), f
    assert "free=True" not in (SRC / "parts.py").read_text()               # the lead's own tool can't take one off


def test_the_page_offers_it_as_a_choice_and_the_terminal_takes_none():
    js = (SRC / "ui/src/js/14h-pursuit.js").read_text()
    fn = js[js.index("function pursuitLimitOpts("):js.index("function pursuitPlan(")]
    assert "No daily limit" in fn and "/api/limits/goals" in fn and "Also for my other goals" in fn and "innerHTML" not in fn
    assert set(map(int, re.findall(r"\[(\d+),'", fn))) == {v for vs in pm.CHOICES.values() for v in vs}      # the page offers what CHOICES says
    think = (SRC / "ui/src/js/27i-goalthink.js").read_text()
    assert "limits:()=>goalLimits(m)" in think and "goalLimitsBtn(m)" in (SRC / "ui/src/js/27h-goalguide.js").read_text()
    cli = (SRC / "__main__.py").read_text()
    assert "tokens=none and looks=none" in cli and '"--all", dest="all_goals"' in cli and '"--new", dest="new_goals"' in cli
