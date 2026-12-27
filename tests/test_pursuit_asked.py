"""What somebody last asked a mission for, and where it is (pursuitasked.py): from the second they said it to the
first thing that came of it. Reported as "when I am asking it to do something it is not showing the progress"."""
import re
from pathlib import Path

from agentos import goalwork, pursuitasked, pursuitmind
from agentos import goals as gm
from agentos import pursuit as pm
from agentos import pursuitsteer as steer
from tests.test_pursuit import DAY, HOUR, MIN
from tests.test_pursuit_steer import begun, now_of, tick, w  # noqa: F401

SRC = Path(pm.__file__).parent / "ui" / "src"


def of(w, p, live=None):
    return pursuitasked.last(w.store, now_of(w, p), w.t, live)


def at(a):
    return next(x["label"] for x in a["track"] if x["state"] == "now") if a["state"] != "done" else "all" if all(x["state"] == "done" for x in a["track"]) else "?"


def test_a_change_of_direction_is_seen_from_the_moment_it_is_asked(w):  # noqa: F811
    p = begun(w)
    assert of(w, p) is None, "nothing was asked yet"
    steer.redirect(w.store, p["id"], "Sell whole evenings to companies instead", w.t)
    a = of(w, p)
    assert (a["state"], at(a)) == ("reading", "Read") and a["words"] == "Sell whole evenings to companies instead" and "Nothing changes until you say yes" in a["say"]
    s = pm.view(w.store, now_of(w, p), w.cfg, w.t)["status"]
    assert s["state"] == "reading" and s["title"] == "Reading what you asked" and "Sell whole evenings" in s["line"], "every face says it in the same words"
    tick(w)
    a = of(w, p)
    assert (a["state"], at(a)) == ("check", "You check")
    pm.answer(w.store, steer.pending(w.store, p["id"])["id"], True, now=w.t)
    a = of(w, p)
    assert (a["state"], at(a)) == ("starting", "On it") and "choosing the first step" in a["say"], "a yes is not followed by silence"
    tick(w)
    a = of(w, p)
    assert a["state"] == "done" and at(a) == "all" and a["say"]
    w.t += pursuitasked.DONE_FOR + HOUR
    assert of(w, p) is None, "its first result doesn't stay for ever"


def test_the_step_being_done_for_them_is_named(w):  # noqa: F811
    p = begun(w)
    steer.redirect(w.store, p["id"], "companies", w.t)
    tick(w)
    pm.answer(w.store, steer.pending(w.store, p["id"])["id"], True, now=w.t)
    seen = []
    real = w.engine.run_step

    async def run(q, brief, started):
        def then(rid):
            started(rid)
            seen.append(of(w, p))
        return await real(q, brief, then)
    w.engine.run_step = run
    tick(w)
    assert seen and seen[0]["state"] == "working" and seen[0]["title"] == "Working on what you asked" and seen[0]["say"].rstrip(".") == pm.steps(w.store, p["id"])[0]["title"]


def test_a_no_leaves_nothing_on_its_way(w):  # noqa: F811
    p = begun(w)
    steer.redirect(w.store, p["id"], "companies", w.t)
    tick(w)
    pm.answer(w.store, steer.pending(w.store, p["id"])["id"], False, now=w.t)
    assert of(w, p) is None


def test_something_said_or_chosen_is_heard_then_done(w):  # noqa: F811
    p = begun(w)
    pm.say(w.store, p["id"], "The room is free on Fridays", now=w.t)
    a = of(w, p)
    assert (a["state"], at(a)) == ("heard", "Taken in") and "Fridays" in a["words"]
    steer.set_next(w.store, p["id"], "Count who came in March", w.t + 1, at_once=True)
    w.t += 2
    assert of(w, p)["words"] == "Count who came in March", "the last thing they said"
    tick(w)
    a = of(w, p)
    assert a["state"] == "done" and a["say"].startswith("Count who came in March")
    pm.say(w.store, p["id"], "And bring tea", now=w.t + 1)
    w.t += 2
    pm.set_state(w.store, p["id"], "paused", now=w.t)
    assert of(w, p)["state"] == "held"
    w.t += 4 * DAY
    assert of(w, p) is None


def test_a_failed_first_step_is_said_as_one(w):  # noqa: F811
    p = begun(w)
    steer.set_next(w.store, p["id"], "Count who came in March", w.t, at_once=True)
    tick(w)
    pm.step_set(w.store, pm.steps(w.store, p["id"])[0]["id"], state="failed", result="The sheet couldn't be opened")
    assert "didn\u2019t work" in of(w, p)["title"]


def test_the_goals_page_and_the_terminal_say_it_too(w):  # noqa: F811
    p = begun(w)
    g = gm.create(w.cfg, w.store, "Forty people on Thursdays", target="40 students", company="none", plan=[{"title": "Count", "by": "bento"}])["goal"]
    goalwork.tie(w.cfg, w.store, p["id"], g["id"])
    steer.redirect(w.store, p["id"], "companies", w.t)
    b = goalwork.brief(w.store, gm.get(w.store, g["id"]), w.t)
    assert b["asked"]["state"] == "reading" and b["status"]["state"] == "reading"
    assert "You asked: companies" in pm.text(pm.view(w.store, now_of(w, p), w.cfg, w.t, full=True))


def test_what_it_understood_is_never_cut_in_the_middle(w):  # noqa: F811
    long = "You want the newest files checked and whatever is missing fetched. " + "It starts on Monday with the paper list and leaves the old files alone. " * 12
    t = steer.read_turn('{"understood": "%s", "approach": "Check, then fetch."}' % long, w.t)
    assert len(t["understood"]) <= 700 and t["understood"].endswith("alone.")
    assert pm.whole("Short.", 50) == "Short." and pm.whole("word " * 80, 40).endswith("…")


def test_a_waiting_approval_still_comes_first(w):  # noqa: F811
    p = begun(w)
    steer.redirect(w.store, p["id"], "companies", w.t)
    s = pursuitmind.status(w.store, now_of(w, p), w.t, None, [{"id": "a1", "who": "growth", "goal": "send a note", "at": w.t - MIN}])
    assert s["state"] == "yes" and s["card"] == "a1" and "reading what you asked" in s["also"]


def test_what_they_just_asked_comes_before_what_was_waiting_already(w):  # noqa: F811
    """Found by the live run: an older approval stood first, and the answer to what they had just said stood behind it."""
    from agentos import goalguide
    p = begun(w)
    g = gm.create(w.cfg, w.store, "Forty people on Thursdays", target="40 students", company="none", plan=[{"title": "Count", "by": "bento"}])["goal"]
    goalwork.tie(w.cfg, w.store, p["id"], g["id"])
    pm.add_ask(w.store, p["id"], "question", "How many can you teach at once?", now=w.t)
    steer.redirect(w.store, p["id"], "companies", w.t)
    tick(w)
    assert [a["kind"] for a in goalguide.asked(w.store, gm.get(w.store, g["id"]), w.t)][:2] == ["turn", "question"]


# ---- the page

def test_every_state_has_a_look_and_the_page_asks_for_it():
    js = (SRC / "js" / "27h-goalguide.js").read_text()
    table = js[js.index("var GOAL_ASKED"):].split("\n")[0]
    for states in pursuitasked.AT.values():
        for k in set(states) - {"check"}:                        # that one is the card that asks
            assert re.search(rf"\b{k}:\[", table), k
    assert "goalAskedCard(d)" in (SRC / "js" / "14h-pursuit.js").read_text(), "the mission's own page shows it too"
    assert "reading:[" in (SRC / "js" / "14h-pursuit.js").read_text()


def test_a_cursor_resting_in_the_chat_holds_nothing_back():
    live = (SRC / "js" / "09c-live.js").read_text()
    assert "!a.closest('.k-chat')" in live
    ws = (SRC / "js" / "09-websocket.js").read_text()
    assert "goalHear(_cid,true)" in ws and "goalHear(_cid,false)" in ws, "its page hears its chat start and stop"
