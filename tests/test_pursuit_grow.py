"""A mission that drives and evolves (pursuitgrow.py).

Reported after a real one for a YouTube channel: "it doesn't perform enough background checks and research … there has to
be more initiative … missions has to be driving it, and then it needs to evolve … once it's done and I'm refreshing it,
it's not evolving … it's not very easy for anybody to comprehend"."""
import asyncio
import json
from types import SimpleNamespace

import pytest

from agentos import goals as gm, goalwork as gw, pursuit as pm, pursuitgrow as grow, pursuitstudy as study
from tests.test_pursuit import DAY, HOUR, MIN, World, clear, grown, nxt, plan, start


@pytest.fixture()
def w(tmp_path, monkeypatch):
    w = World(tmp_path)
    monkeypatch.setattr(pm, "time", SimpleNamespace(time=lambda: w.t))
    return w


def tick(w):
    return asyncio.run(w.engine.tick())


def now_of(w, p):
    return pm.get(w.store, p["id"])


def asked(w, kind):
    return [x for k, x, _ in w.asked if k == kind]


ROAD = [{"title": "Learn what fills a class", "done_when": "three ways counted", "state": "now"}, {"title": "Fill the evenings", "done_when": "30 names"}, {"title": "Reach 40", "done_when": "40 names"}]


# ---- it looks, then asks, then digs again

def test_it_looks_before_it_asks_and_digs_again_after(w):
    w.answers["clear"] = lambda: clear(blanket=True, ask=[{"about": "budget", "q": "What may it cost?", "why": "The three nearest classes spend about 200 a month", "choices": ["Nothing", "200 a month"]}]
                                       if not pm.log(w.store, p["id"], kind="you")[1:] else [], learned=[{"text": "Classes nearby fill on Tuesdays.", "from": "their pages"}])
    w.answers["dig"] = {"questions": [{"q": "What did the fullest class nearby do in its first month?", "why": "To copy it", "where": "here"}]}
    p = start(w)
    tick(w)
    assert [k for k, *_ in w.asked] == ["study", "clear"] and now_of(w, p)["learned"][0]["text"].startswith("Classes nearby"), "what it found is there with its question"
    assert "on the class list" in asked(w, "clear")[0]
    a = pm.asks(w.store, p["id"])[0]
    assert "200 a month" in a["body"]
    pm.answer(w.store, a["id"], True, "Nothing", w.t)
    tick(w)
    assert [k for k, *_ in w.asked][2:5] == ["clear", "dig", "plan"] and "They said: Nothing" in asked(w, "dig")[0]
    assert "What did the fullest class nearby do" in asked(w, "plan")[0] and len(study.rows(w.store, p["id"])) == 2


def test_no_answer_to_the_second_pass_stops_nothing(w):
    w.answers["dig"] = "nobody answered"
    p = start(w)
    tick(w)
    assert now_of(w, p)["prepared_at"] and now_of(w, p)["looked"] == 2


def test_a_stop_between_the_two_passes_goes_on_from_there(w):
    p = start(w)
    w.answers["clear"] = lambda: clear(blanket=True, ask=[{"about": "budget", "q": "What may it cost?", "why": "", "choices": ["Nothing"]}])
    tick(w)
    n = len(asked(w, "study"))
    w.answers["clear"] = clear
    w.open()
    pm.answer(w.store, pm.asks(w.store, p["id"])[0]["id"], True, "Nothing", w.t)
    tick(w)
    assert len(asked(w, "study")) == n == 1 and now_of(w, p)["prepared_at"]


# ---- a plan somebody can see

def test_its_stages_are_read_strictly_with_one_being_worked_on():
    r = grow.read_road([{"title": "A", "state": "todo"}, {"title": "B", "state": "now"}, {"title": "C", "state": "done"}, {"nope": 1}, "x"])
    assert [(s["title"], s["state"]) for s in r] == [("A", "done"), ("B", "now"), ("C", "todo")]
    assert [s["state"] for s in grow.read_road([{"title": "A", "state": "done"}, {"title": "B"}])] == ["done", "now"]
    assert [s["state"] for s in grow.read_road([{"title": "A", "state": "done"}])] == ["now"] and grow.read_road("x") == [] and len(grow.read_road([{"title": str(i)} for i in range(20)])) == grow.MAX_STAGES


def test_the_plan_and_what_it_learned_are_on_every_face(w):
    w.answers["plan"] = lambda: plan(road=ROAD, learned=[{"text": "Evenings fill twice as fast as mornings.", "from": "last spring's list"}])
    p = start(w)
    tick(w)
    v = pm.view(w.store, now_of(w, p), w.cfg, w.t, full=True)
    assert [s["title"] for s in v["grow"]["road"]] == [s["title"] for s in ROAD] and v["grow"]["learned"][0]["from"] == "last spring's list"
    t = pm.text(v)
    assert "> 1. Learn what fills a class" in t and "Evenings fill twice as fast" in t
    assert "THE SMALLER GOALS, in order" in asked(w, "next")[0] and "[now] Learn what fills a class" in asked(w, "next")[0]
    assert v["standing"]["state"] == "just started" or v["standing"]["state"] == "ahead", "no pace on the first day"


# ---- it drives

def test_it_goes_straight_on_while_there_is_something_worth_doing(w):
    left = [3]

    def decide():
        left[0] -= 1
        return nxt(go_on=left[0] > 0, then={"title": "Write to who came", "why": ""}, wake_in_minutes=3 * 24 * 60)
    w.answers["next"] = decide
    p, t0 = start(w), w.t
    w.go(0.2, until=lambda: left[0] <= 0 and now_of(w, p)["next_look"] > w.t + HOUR)
    assert len(pm.steps(w.store, p["id"])) == 3 and w.t - t0 < 2 * HOUR, "three steps in a row, then it sleeps as it said"
    assert "YOU DRIVE THIS" in asked(w, "next")[0]


def test_going_on_never_passes_the_limits(w):
    w.answers["next"] = lambda: nxt(go_on=True, wake_in_minutes=60)
    p = start(w, limits={"looks_day": 4})
    w.go(0.6)
    assert len(asked(w, "next")) <= 4 and "your limit" in now_of(w, p)["look_why"]


# ---- it steps back and gets better

def test_after_a_few_results_it_steps_back_and_works_a_better_way(w):
    w.answers["next"] = lambda: nxt(go_on=True)
    w.answers["grow"] = lambda: grown(better={"approach": "Run two try-out evenings a week, Tuesdays first.", "why": "Tuesday brought twice as many.", "same_direction": True},
                                      questions=[{"q": "Which Tuesdays are school holidays?", "why": "", "where": "here"}])
    p = start(w)
    w.go(1, until=lambda: bool(asked(w, "grow")))
    q = now_of(w, p)
    assert len([s for s in pm.steps(w.store, p["id"]) if s["state"] == "judged"]) >= grow.EVERY
    assert q["approach"].startswith("Run two try-out evenings") and q["plan_ver"] == 2 and q["learned"][0]["text"] == "Evenings bring two people each."
    assert not [a for a in pm.asks(w.store, p["id"]) if a["kind"] == "turn"], "a better way of doing the same thing is its own to take"
    g = pm.view(w.store, q, w.cfg, w.t, full=True)["grow"]
    assert "Because: Tuesday brought twice as many." in g["grew"][0]["text"] and "Which Tuesdays are school holidays?" in [r["q"] for r in study.rows(w.store, p["id"])]
    n = len(asked(w, "grow"))
    tick(w)
    assert len(asked(w, "grow")) == n, "not at every look"


def test_another_direction_is_still_asked(w):
    w.answers["grow"] = lambda: grown(better={"approach": "Sell whole evenings to companies.", "why": "Nobody new comes alone.", "same_direction": False})
    p = start(w)
    tick(w)
    was = now_of(w, p)["approach"]
    grow.ask_for(w.store, p["id"], w.t)
    w.t += 2 * DAY
    tick(w)
    assert now_of(w, p)["approach"] == was and [a["kind"] for a in pm.asks(w.store, p["id"])] == ["turn"]


def test_rethink_is_a_button_and_works_at_once(w):
    p = start(w)
    tick(w)
    assert not asked(w, "grow") and now_of(w, p)["next_look"] > w.t + DAY
    grow.ask_for(w.store, p["id"], w.t)
    tick(w)
    assert len(asked(w, "grow")) == 1 and not now_of(w, p)["rethink"] and "You asked it to think it over again" in " ".join(x["text"] for x in pm.log(w.store, p["id"], 10, "you"))
    pm.set_state(w.store, p["id"], "paused")
    with pytest.raises(pm.PursuitError, match="paused"):
        grow.ask_for(w.store, p["id"], w.t)


def test_no_answer_to_stepping_back_never_stops_the_mission(w):
    w.answers["grow"], w.answers["next"] = "nobody answered", (lambda: nxt(go_on=True))
    p = start(w)
    w.go(0.2)
    assert len(pm.steps(w.store, p["id"])) > grow.EVERY and now_of(w, p)["state"] == "reached"


# ---- out of reach: something else to aim for

def test_out_of_reach_comes_with_finishes_that_can_be_reached(w):
    w.answers["plan"] = lambda: plan(reachable=False, reach_why="It needs 28 in 10 weeks and the best class added 9.", instead=[
        {"words": "25 by the end of February", "target": "25 students on the class list", "to_n": 25, "due": "2027-02-28"}, {"words": "40 by summer", "target": "40 students", "to_n": 40, "due": "2027-06-30"},
        {"words": "Last year", "to_n": 3, "due": "2020-01-01"}, {"words": "", "to_n": 1}])
    p = start(w)
    tick(w)
    a = next(a for a in pm.asks(w.store, p["id"]) if a["kind"] == "question")
    assert a["args"]["choices"][:2] == ["25 by the end of February", "40 by summer"] and "as far as it can" in a["args"]["choices"][-1]
    pm.answer(w.store, a["id"], True, "40 by summer", w.t)
    q = now_of(w, p)
    assert q["due"] == "2027-06-30" and q["reachable"] and gm.get(w.store, q["goal_id"])["due"] == "2027-06-30", "one tap moves the finish, on the goal too"


def test_a_finish_that_counts_something_else_starts_its_count_again(w):
    """Found with a real goal about shares: it went from dollars to trading days checked, and its page read "1,000 of 41 dollars"."""
    w.answers["plan"] = lambda: plan(reachable=False, reach_why="Ten more in ten weeks is more than the best class added.", instead=[
        {"words": "Keep the list every week", "target": "Every week to the end of June has the list checked.", "to_n": 26, "unit": "weeks checked", "due": "2027-06-30"},
        {"words": "25 by summer", "target": "25 students", "to_n": 25, "unit": "Students", "due": "2027-06-30"}])
    p = start(w)
    tick(w)
    a = next(a for a in pm.asks(w.store, p["id"]) if a["kind"] == "question")
    before = now_of(w, p)
    assert before["now_n"] is not None and before["unit"] == "students"
    pm.answer(w.store, a["id"], True, "Keep the list every week", w.t)
    q, g = now_of(w, p), gm.get(w.store, p["goal_id"])
    assert (q["unit"], q["to_n"], q["now_n"], q["from_n"]) == ("weeks checked", 26, None, None), "what was counted in students is no start for weeks"
    assert (g["unit"], g["to_n"], g["now_n"], g["from_n"]) == ("weeks checked", 26, None, None), "and the goal's own number goes with it"
    words = pm.standing(q, pm.points(w.store, q["id"]), w.t)["words"]
    assert "students" not in words and " of 26" not in words, words


def test_a_finish_in_the_same_unit_keeps_the_count(w):
    w.answers["plan"] = lambda: plan(reachable=False, reach_why="Too many.", instead=[{"words": "25 by summer", "target": "25 students", "to_n": 25, "unit": "Students", "due": "2027-06-30"}])
    p = start(w)
    tick(w)
    a = next(a for a in pm.asks(w.store, p["id"]) if a["kind"] == "question")
    was = now_of(w, p)["now_n"]
    pm.answer(w.store, a["id"], True, "25 by summer", w.t)
    q = now_of(w, p)
    assert q["unit"] == "students" and q["to_n"] == 25 and q["now_n"] == was is not None


# ---- what comes after

ONWARD = {"words": "40 joined in nine weeks.", "learned": [{"text": "Tuesdays fill first.", "from": "nine weeks of names"}],
          "aims": [{"words": "Open a second class", "title": "Fill a second class", "target": "40 students on the second list", "to_n": 80, "due": "2027-06-30", "why": "31 are waiting."}]}


def test_a_finish_is_not_the_end_of_it(w):
    w.answers["onward"] = ONWARD
    p = start(w)
    w.go(80, until=lambda: pm.get(w.store, p["id"])["state"] == "reached")
    tick(w)
    a = pm.asks(w.store, p["id"])[0]
    assert a["kind"] == "onward" and a["args"]["choices"] == ["Open a second class", grow.DONE] and a["body"] == "40 joined in nine weeks."
    r = w.store.db.execute("SELECT options FROM brief_items WHERE key=?", ("mission:" + a["id"],)).fetchone()
    assert json.loads(r["options"]) == ["Open a second class", grow.DONE], "in the Brief too, so a phone can answer it"
    beliefs, steps = len(pm.beliefs(w.store, p["id"])), len(pm.steps(w.store, p["id"]))
    pm.answer(w.store, a["id"], None, "Open a second class", w.t)
    q = now_of(w, p)
    assert q["state"] == "active" and q["round"] == 2 and q["title"] == "Fill a second class" and q["to_n"] == 80 and q["from_n"] >= 40 and w.store.get_flow(q["flow"])["enabled"]
    assert len(pm.beliefs(w.store, p["id"])) == beliefs and len(pm.steps(w.store, p["id"])) == steps, "it keeps what it knows"
    g = gm.get(w.store, q["goal_id"])
    assert g["state"] == "active" and g["title"] == "Fill a second class"
    n = len(w.asked)
    tick(w)
    ks = [k for k, *_ in w.asked[n:]]
    assert ks[:3] == ["study", "dig", "plan"] and "clear" not in ks and "This is round 2" in w.asked[n][1] and "Tuesdays fill first." in w.asked[n][1], "it studies again, with what it learned, and asks nothing it was told"


def test_with_no_ai_it_still_offers_something(w):
    p = start(w)
    w.go(80, until=lambda: pm.get(w.store, p["id"])["state"] == "reached")
    tick(w)
    a = pm.asks(w.store, p["id"])[0]
    assert a["args"]["choices"][0] == "Go on to 68 students" and a["args"]["aims"][0]["to_n"] == 68


def test_the_date_came_first_and_the_same_finish_gets_a_later_one(w):
    p = start(w, due="2026-12-05")
    w.go(8)
    a = pm.asks(w.store, p["id"])[0]
    assert a["kind"] == "onward" and a["args"]["choices"][0].startswith("Keep going until")
    pm.answer(w.store, a["id"], None, a["args"]["choices"][0], w.t)
    q = now_of(w, p)
    assert q["state"] == "active" and q["to_n"] == 40 and q["due"] > "2026-12-05"


def test_finished_is_an_answer_and_your_own_words_are_a_finish(w):
    p = start(w, due="2026-12-05")
    w.go(8)
    pm.answer(w.store, pm.asks(w.store, p["id"])[0]["id"], None, grow.DONE, w.t)
    assert now_of(w, p)["state"] == "ended" and not pm.asks(w.store, p["id"]) and not now_of(w, p)["onward"]
    grow.ask_for(w.store, p["id"], w.t)
    tick(w)
    pm.answer(w.store, pm.asks(w.store, p["id"])[0]["id"], None, "Only keep the Tuesdays full", w.t)
    assert now_of(w, p)["state"] == "active" and now_of(w, p)["target"] == "Only keep the Tuesdays full"


def test_one_you_ended_stays_ended_until_you_ask(w):
    p = start(w)
    tick(w)
    pm.set_state(w.store, p["id"], "ended", "You ended it.", w.t)
    assert not w.engine.over()


# ---- one thing in two apps

def test_a_mission_asked_for_in_chat_is_in_goals_too(w):
    p = start(w)
    g = gm.get(w.store, p["goal_id"])
    assert g["title"] == p["title"] and g["to_n"] == 40 and g["now_n"] == 12 and g["due"] == p["due"] and gw.mission(w.store, g["id"])["id"] == p["id"]
    gm.remove(w.store, g["id"])
    gw.mend(w.store, w.cfg)
    assert now_of(w, p) is None and not gm.listing(w.store), "let go by the person, its thinking goes too and nothing is made again"


def test_one_from_before_gets_its_goal_once(w):
    p = start(w)
    pm._set(w.store, p["id"], goal_given=0, goal_id="")
    pm._set(w.store, p["id"], road=[{"title": "Find out what brings people", "state": "done"}, {"title": "Fill the evenings", "state": "now"}])
    w.store.db.execute("DELETE FROM goals")
    gw.mend(w.store, w.cfg)
    assert [a["state"] for a in now_of(w, p)["road"]] == ["done", "now"], "its stages are the goal's smaller goals now"
    assert gm.get(w.store, now_of(w, p)["goal_id"])["title"] == p["title"]


def test_a_goal_you_keep_for_the_same_thing_is_offered_and_never_joined_by_itself(w):
    g = gm.create(w.cfg, w.store, "Fill the pottery classes this winter", target="40 students")["goal"]
    p = start(w)
    v = pm.view(w.store, p, w.cfg, w.t, full=True)
    assert p["goal_id"] not in ("", g["id"]) and v["goal"]["id"] == p["goal_id"] and v["twin"]["id"] == g["id"], "the thinking is always a goal's; which goal is theirs to say"
    q = gw.tie(w.cfg, w.store, p["id"], g["id"], w.t)
    assert q["goal_id"] == g["id"] and [x["id"] for x in gm.listing(w.store)] == [g["id"]] and pm.view(w.store, q, w.cfg, w.t, full=True)["twin"] is None


# ---- a mission that runs again

def test_the_next_run_starts_from_the_last_one(tmp_path):
    from agentos.fabric import LAST, ControlPlane
    from agentos.memory import Store
    st = Store(str(tmp_path / "a.db"))
    cp = SimpleNamespace(store=st)
    last = lambda name, rid, origin=None: ControlPlane._last_time(cp, {"name": name}, rid, origin or {}, "")      # noqa: E731
    assert last("prices", "r0") == "", "the first run has nothing before it"
    old = st.fabric_run_start("flow", "prices", "go", flow="prices")
    st.fabric_run_finish(old, "ok", output="Two shops dropped to 410.")
    st.artifact_add(old, "h1", "a page", tainted=1)
    new = st.fabric_run_start("flow", "prices", "go", flow="prices")
    said = last("prices", new)
    art = st.artifact_get(new, LAST)
    assert "has run before: 1 time" in said and "don't hand back again what hasn't changed" in said and art["content"] == "Two shops dropped to 410." and art["tainted"]
    assert "410" not in said, "its words are on the board, marked, never in the instructions"
    assert last("prices", new, {"pursuit": "x"}) == "" and last("sales-desk", new) == "" and last("prices", new, {"department": "Sales"}) == ""


# ---- the same from chat and the terminal

def test_rethink_and_the_next_stretch_are_words_in_chat(w, monkeypatch):
    from agentos import parts, pursuitmind as mind
    monkeypatch.setattr(parts, "time", SimpleNamespace(time=lambda: w.t))
    tb = SimpleNamespace(store=w.store, cfg=w.cfg)
    tell = lambda **kw: asyncio.run(parts.mission_tell(tb, "pottery", **kw))      # noqa: E731
    p = start(w, due="2026-12-05")
    tick(w)
    assert "goes over all of it" in tell(action="rethink") and now_of(w, p)["rethink"]
    w.go(8)
    s = mind.status(w.store, now_of(w, p), w.t)
    assert s["state"] == "ended" and s["also"] == "It has ideas for what comes next."
    out = tell(action="yes")
    assert now_of(w, p)["state"] == "active" and now_of(w, p)["round"] == 2 and "Passed on" in out


def test_out_of_todays_ai_it_always_asks_and_never_goes_quiet(w, monkeypatch):
    w.answers["next"] = lambda: nxt(go_on=True)
    p = start(w, limits={"tokens_day": 50_000})
    used = [0]
    monkeypatch.setattr(pm, "tokens_today", lambda st, q, now, **kw: used[0])
    tick(w)
    used[0] = 60_000
    w.go(0.1)
    a = [x for x in pm.asks(w.store, p["id"]) if x["kind"] == "more"]
    assert len(a) == 1 and a[0]["title"] == "Carry on now, or wait until tomorrow?" and "50,000 more" in a[0]["body"]
    n = len(asked(w, "next"))
    assert pm.brief_acted(w.store, {"source": {"type": "mission", "ref": a[0]["id"]}}, "decide", "Yes, carry on now"), "from a phone as well"
    assert pm.day_tokens(now_of(w, p), w.t) == 100_000 and pm.day_tokens(now_of(w, p), w.t + DAY) == 50_000, "today only"
    w.go(0.05)
    assert len(asked(w, "next")) > n
    used[0] = 120_000
    w.go(0.1)
    more = lambda: [x for x in pm.log(w.store, p["id"], 200, "ask") if "Carry on now" in x["text"]]                     # noqa: E731
    assert len(more()) == 2, "what they added is used up too: it stopped again, so it asks again"
    pm.answer(w.store, next(x for x in pm.asks(w.store, p["id"]) if x["kind"] == "more")["id"], False, now=w.t)
    w.go(0.1)
    assert len(more()) == 2, "they said to wait: it sleeps until tomorrow and doesn't ask again"


def test_a_second_class_isnt_full_because_the_first_one_is(w):
    w.answers["onward"] = {**ONWARD, "aims": [{**ONWARD["aims"][0], "to_n": 40}]}
    p = start(w)
    w.go(80, until=lambda: pm.get(w.store, p["id"])["state"] == "reached")
    tick(w)
    pm.answer(w.store, pm.asks(w.store, p["id"])[0]["id"], None, "Open a second class", w.t)
    q = now_of(w, p)
    assert q["to_n"] is None and q["now_n"] is None and gm.get(w.store, q["goal_id"])["now_n"] is None, "the first class's 40 doesn't count"
    tick(w)
    assert now_of(w, p)["state"] == "active", "and it isn't finished the moment it starts"


def test_out_of_looks_it_still_does_what_you_ask_and_asks_to_carry_on(w):
    """Found by pressing it: with the day's looks used up, "Do it now" was noted and then nothing happened until tomorrow."""
    from agentos import pursuitsteer as ps
    w.answers["next"] = lambda: nxt(go_on=True)
    p = start(w, limits={"looks_day": 2})
    w.go(0.2, until=lambda: "your limit" in now_of(w, p)["look_why"])
    assert "your limit" in now_of(w, p)["look_why"] and pm.looks_today(w.store, p["id"], w.t) == 2
    a = [x for x in pm.asks(w.store, p["id"]) if x["kind"] == "more"]
    assert len(a) == 1 and "has done that 2 times for this goal today, which is its limit" in a[0]["body"]
    ps.set_next(w.store, p["id"], "Count who came in March", w.t, at_once=True)
    w.go(0.02)
    assert any("Count who came in March" in s["title"] for s in pm.steps(w.store, p["id"], 10)), "what the person asked for is done"
    assert pm.looks_today(w.store, p["id"], w.t) == 2, "and it isn't counted against its own looks"
    pm.answer(w.store, a[0]["id"], True, now=w.t)
    assert pm.day_looks(now_of(w, p), w.t) == 4 and pm.day_looks(now_of(w, p), w.t + DAY) == 2 and pm.day_tokens(now_of(w, p), w.t) == p["limits"]["tokens_day"]


def test_a_reason_the_ai_wrote_never_passes_for_the_persons(w):
    p = start(w)
    pm.sleep_until(w.store, p, 60, "You asked for this", w.t)
    assert not pm.asked_for(now_of(w, p))
