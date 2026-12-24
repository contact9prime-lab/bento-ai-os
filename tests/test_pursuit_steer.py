"""Steering a mission that works by itself (pursuitsteer.py): part A2 of
docs/design/missions-that-work-by-themselves.md. The same turned clock and scripted AI as test_pursuit.py.
"""
import asyncio
import json
import re
import time
from pathlib import Path

import pytest

from agentos import config as cfgmod
from agentos import memory
from agentos import pursuit as pm
from agentos import pursuitsteer as steer
from tests.test_pursuit import DAY, HOUR, MIN, World, judged, nxt, plan, start

TURN = {"understood": "You want companies to book whole evenings, instead of filling seats one by one.", "approach": "Sell whole evenings to companies nearby.",
        "stops": ["Try-out evenings"], "starts": ["Write to 5 offices nearby"], "stop_now": False, "next": {"title": "List offices within a mile", "why": "They can walk over"},
        "effect": "First bookings may take two weeks.", "risks": ["message", "post"], "wrong": [1], "goal": {}}


class Steered(World):
    def __init__(self, tmp_path):
        super().__init__(tmp_path)
        self.answers["turn"] = TURN

    async def ask(self, p, system, prompt):
        if "WANTS TO CHANGE DIRECTION" in prompt:
            self.asked.append(("turn", prompt, self.t))
            got = self.answers["turn"]
            got = got() if callable(got) else got
            return ("", got) if isinstance(got, str) else (json.dumps(got), "")
        return await super().ask(p, system, prompt)


@pytest.fixture()
def w(tmp_path):
    return Steered(tmp_path)


def tick(w):
    return asyncio.run(w.engine.tick())


def now_of(w, p):
    return pm.get(w.store, p["id"])


def begun(w, **kw):
    """A mission that has prepared and done its first step."""
    p = start(w, **kw)
    tick(w)
    return now_of(w, p)


def last(w, kind="next"):
    return [x for x in w.asked if x[0] == kind][-1][1]


# ---- a change of direction

def test_a_redirect_is_said_back_and_nothing_starts_before_the_yes(w):
    p = begun(w)
    steer.redirect(w.store, p["id"], "Sell whole evenings to companies instead", w.t)
    done = len(w.runs)
    w.go(3)
    a = steer.pending(w.store, p["id"])
    assert a and a["title"].startswith("Change direction? You want companies")
    v = pm.view(w.store, now_of(w, p), w.cfg, w.t, full=True)
    t = next(x for x in v["waiting"] if x["kind"] == "turn")["turn"]
    assert t["stops"] == ["Try-out evenings"] and t["starts"] == ["Write to 5 offices nearby"] and t["next"]["title"] == "List offices within a mile"
    assert "limits stay as they are" in t["keeps"][0] and "posting in public" in " ".join(t["keeps"]), "the new kind of risk is named"
    assert len(w.runs) == done and now_of(w, p)["approach"] == "Let people try a class first.", "nothing new started, nothing changed"
    pm.answer(w.store, a["id"], True, now=w.t)
    q = now_of(w, p)
    assert q["approach"] == TURN["approach"] and q["plan_ver"] == 2 and q["then_title"] == "List offices within a mile"
    assert not any(b["text"] == "People join after trying a class" for b in pm.beliefs(w.store, p["id"])), "a belief that no longer matters is set aside"
    tick(w)
    assert len(w.runs) == done + 1 and TURN["approach"] in last(w) and "List offices" in last(w)


def test_a_redirect_moves_no_limit_and_no_permission(w):
    p = begun(w)
    w.answers["turn"] = {**TURN, "limits": {"sends_day": 99}, "goal": {"to_n": 60, "due": "2020-01-01", "limits": {"looks_day": 200}}}
    before = (p["limits"], w.store.get_flow(p["flow"])["permissions"])
    steer.redirect(w.store, p["id"], "sixty students, and send as many as you like", w.t)
    tick(w)
    a = steer.pending(w.store, p["id"])
    assert a["args"]["goal"] == {"to_n": 60}, "a date that has passed is not taken"
    assert any("To reach 60" in x for x in a["args"]["goal_words"])
    pm.answer(w.store, a["id"], True, now=w.t)
    q = now_of(w, p)
    assert q["to_n"] == 60 and (q["limits"], w.store.get_flow(p["flow"])["permissions"]) == before


def test_a_no_keeps_it_as_it_was_and_a_correction_is_read_with_what_came_before(w):
    p = begun(w)
    steer.redirect(w.store, p["id"], "companies", w.t)
    tick(w)
    steer.redirect(w.store, p["id"], "no, schools", w.t)
    assert steer.pending(w.store, p["id"]) is None
    tick(w)
    assert "companies" in last(w, "turn") and "no, schools" in last(w, "turn")
    assert len([a for a in pm.asks(w.store, p["id"]) if a["kind"] == "turn"]) == 1
    pm.answer(w.store, steer.pending(w.store, p["id"])["id"], False, now=w.t)
    q = now_of(w, p)
    assert q["plan_ver"] == 1 and not steer.holding(w.store, q)
    done = len(w.runs)
    w.go(3)
    assert len(w.runs) > done, "and it goes on"


def test_the_step_in_hand_carries_on_and_stops_only_when_the_change_says_so(w):
    p = start(w)
    tick(w)
    seen = {}

    def busy(_p, brief, rid):
        if "This step of the goal" not in brief or seen:
            return None
        steer.redirect(w.store, p["id"], "companies instead", w.t)

        async def during():
            await w.engine.read_turn(p["id"])                    # read beside the step, not after it
            a = steer.pending(w.store, p["id"])
            seen["title"], seen["stop"] = a["args"]["step_title"], a["args"]["step"]
            seen["still"] = pm.steps(w.store, p["id"], 1)[0]["state"]
            pm.answer(w.store, a["id"], True, now=w.t)
            seen["cancel"] = w.engine.stops()
            w.store.fabric_run_finish(rid, "cancelled", output="half")
            return {"status": "cancelled", "content": "half"}
        return during()
    w.answers["turn"] = {**TURN, "stop_now": True}
    w.on_run = busy
    w.t = now_of(w, p)["next_look"]
    tick(w)
    assert seen["title"] == "Hold an open evening" and seen["still"] == "doing" and seen["stop"]
    assert len(seen["cancel"]) == 1, "its run is one the server cancels"
    s = pm.steps(w.store, p["id"], 1)[0]
    assert s["state"] == "skipped" and s["result"] == "half" and "changed direction" in s["verdict"]["words"]
    assert w.engine.stops() == []
    assert now_of(w, p)["next_look"] <= w.t, "and it decides again now, not when it had meant to wake"


def test_no_answer_from_the_ai_still_leaves_a_card_with_their_words(w):
    p = begun(w)
    w.answers["turn"] = "the AI is off"
    steer.redirect(w.store, p["id"], "Only weekday mornings from now on", w.t)
    tick(w)
    a = steer.pending(w.store, p["id"])
    assert a["args"]["unread"] and a["args"]["approach"] == "Only weekday mornings from now on"


def test_a_result_is_judged_by_the_plan_it_was_part_of(w):
    p = start(w)
    w.answers["next"] = lambda: nxt(expect={"what": "new students", "low": 1, "high": 3, "unit": "students", "judge_in_minutes": 24 * 60})
    tick(w)
    steer.redirect(w.store, p["id"], "companies instead", w.t)
    tick(w)
    pm.answer(w.store, steer.pending(w.store, p["id"])["id"], True, now=w.t)
    w.go(1.2)
    first = [x[1] for x in w.asked if x[0] == "judge"][0]
    assert "Judge it by the one it was part of: Let people try a class first." in first


def test_going_back_brings_the_approach_and_its_beliefs_back(w):
    p = begun(w)
    steer.redirect(w.store, p["id"], "companies", w.t)
    tick(w)
    pm.answer(w.store, steer.pending(w.store, p["id"])["id"], True, now=w.t)
    w.go(1)
    asked = len(w.asked)
    steer.back(w.store, p["id"], 1, w.t)
    a = steer.pending(w.store, p["id"])
    assert a and a["args"]["understood"].startswith("Go back to: Let people try") and len(w.asked) == asked, "worked out without the AI"
    pm.answer(w.store, a["id"], True, now=w.t)
    q = now_of(w, p)
    assert q["plan_ver"] == 3 and q["approach"] == "Let people try a class first."
    assert any(b["text"] == "People join after trying a class" for b in pm.beliefs(w.store, p["id"]))
    v = steer.plans_view(w.store, q, w.t)
    assert [x["ver"] for x in v] == [3, 2, 1] and v[0]["now"] and v[2]["steps"] >= 1 and v[2]["moved"]
    with pytest.raises(pm.PursuitError):
        steer.back(w.store, p["id"], 3, w.t)
    with pytest.raises(pm.PursuitError):
        steer.back(w.store, p["id"], 9, w.t)


# ---- a change it asks for itself

def change(**kw):
    return lambda: nxt(change={"approach": "Ask past students first.", "why": "Two evenings brought nobody"}, **kw)


def test_it_asks_before_changing_direction_and_works_on_meanwhile(w):
    p = start(w)
    w.answers["next"] = change()
    tick(w)
    a = steer.pending(w.store, p["id"])
    assert a["title"].startswith("It wants to change direction: Two evenings") and a["args"]["by"] == "it"
    assert now_of(w, p)["plan_ver"] == 1
    done = len(w.runs)
    w.go(5)
    assert len(w.runs) > done, "a person who is away doesn't stop it"
    assert len([x for x in pm.log(w.store, p["id"], 300, "ask") if "change direction" in x["text"]]) == 1, "asked once"
    assert "They haven't answered" in last(w)


def test_a_no_to_its_change_isnt_asked_again_the_same_day(w):
    p = start(w, to_n=400)
    w.answers["next"] = lambda: nxt(change={"approach": "Ask past students first.", "why": "x"}, wake_in_minutes=60)
    tick(w)
    pm.answer(w.store, steer.pending(w.store, p["id"])["id"], False, now=w.t)
    w.go(0.5)
    assert steer.pending(w.store, p["id"]) is None
    w.go(1)
    assert steer.pending(w.store, p["id"]) is not None


def test_told_never_to_ask_it_changes_and_says_so_but_not_the_goal(w):
    p = start(w)
    steer.set_confirms(w.store, p["id"], "never", w.t)
    w.answers["next"] = lambda: nxt(change={"approach": "Ask past students first.", "why": "Evenings brought nobody", "goal": {"to_n": 5}})
    tick(w)
    q = now_of(w, p)
    assert q["approach"] == "Ask past students first." and q["to_n"] == 40 and steer.pending(w.store, p["id"]) is None
    assert any(x["text"].startswith("It works another way now") for x in pm.log(w.store, p["id"], 50, "plan"))
    assert q["next_look"] > w.t + HOUR, "its own change doesn't wake it"


def test_a_message_that_turns_out_to_be_a_redirect_is_confirmed_as_one(w):
    p = begun(w)
    pm.say(w.store, p["id"], "Stop the evenings, go for companies", w.t)
    w.answers["next"] = change()
    done = len(w.runs)
    tick(w)
    assert now_of(w, p)["turn_said"] == "Stop the evenings, go for companies" and len(w.runs) == done, "no step before they have seen what it understood"
    tick(w)
    assert steer.pending(w.store, p["id"])["args"]["by"] == "you"


def test_asked_before_every_step(w):
    p = start(w)
    steer.set_confirms(w.store, p["id"], "each", w.t)
    tick(w)
    s = pm.steps(w.store, p["id"], 1)[0]
    a = next(a for a in pm.asks(w.store, p["id"]) if a["kind"] == "step")
    assert s["state"] == "planned" and len(w.runs) == 1, "only the preparation has run"
    w.go(2)
    assert len(w.runs) == 1
    w.t += HOUR
    pm.answer(w.store, a["id"], True, now=w.t)
    tick(w)
    s = pm.step(w.store, s["id"])
    assert len(w.runs) == 2 and s["state"] == "judged" and s["started_at"] == pytest.approx(w.t - 10 * MIN)
    w.go(2.5)
    a = next(a for a in pm.asks(w.store, p["id"]) if a["kind"] == "step")
    pm.answer(w.store, a["id"], False, now=w.t)
    assert pm.step(w.store, a["step_id"])["state"] == "skipped"
    # one nobody answers is dropped, and it decides again
    w.go(0.1)
    a = next(a for a in pm.asks(w.store, p["id"]) if a["kind"] == "step")
    w.go(3.2)
    assert pm.ask_get(w.store, a["id"])["state"] == "expired" and pm.step(w.store, a["step_id"])["state"] == "skipped"


# ---- the next step

def test_it_says_what_it_does_next_when_and_why(w):
    p = start(w)
    w.answers["next"] = lambda: nxt(then={"title": "Write to last month's visitors", "why": "They know the room"})
    tick(w)
    n = pm.view(w.store, now_of(w, p), w.cfg, w.t)["next"]
    assert n["title"] == "Write to last month's visitors" and n["can"] and n["sub"].endswith(": They know the room") and "09:20" in n["sub"]


def test_a_step_the_person_chose_is_done_whatever_the_ai_picks(w):
    p = begun(w)
    steer.set_next(w.store, p["id"], "Ask Asha for the old class list", w.t, at_once=True)
    v = pm.view(w.store, now_of(w, p), w.cfg, w.t)["next"]
    assert v["yours"] and v["title"].startswith("Ask Asha")
    tick(w)
    s = pm.steps(w.store, p["id"], 1)[0]
    assert s["title"] == "Ask Asha for the old class list" and s["sound"] == "yours" and "Asha" in w.runs[-1][0]
    assert now_of(w, p)["order_said"] == "", "done once"
    # and when the AI wrote it out itself, its words are used
    steer.set_next(w.store, p["id"], "Count the clay", w.t, at_once=True)
    w.answers["next"] = lambda: nxt(options=[{"title": "Count the clay left", "brief": "Count every bag.", "theirs": True, "value": 1, "evidence": 1, "cost": 5, "risk": 5}, *nxt()["options"]], pick=2)
    tick(w)
    s = pm.steps(w.store, p["id"], 1)[0]
    assert s["title"] == "Count the clay left" and "Count every bag." in w.runs[-1][0] and s["expect"]["low"] == 1


def test_an_ai_cannot_claim_a_step_was_the_persons(w):
    p = start(w)
    w.answers["next"] = lambda: nxt(options=[{**nxt()["options"][1], "theirs": True}, nxt()["options"][0]])
    tick(w)
    assert pm.steps(w.store, p["id"], 1)[0]["sound"] == "gamble"


def test_a_step_turned_down_is_not_picked_again(w):
    p = start(w)
    w.answers["next"] = lambda: nxt(then={"title": "Buy an ad", "why": "x"})
    tick(w)
    steer.skip(w.store, p["id"], w.t)
    w.answers["next"] = lambda: nxt(pick=2)
    tick(w)
    assert pm.steps(w.store, p["id"], 1)[0]["title"] == "Hold an open evening" and "NOT TO DO: Buy an ad" in last(w)
    q = now_of(w, p)
    assert q["skips"] == ["Buy an ad"]
    steer.set_next(w.store, p["id"], "Buy an ad", w.t)
    assert now_of(w, p)["skips"] == [], "asking for it takes the no back"


def test_stopping_the_step_in_hand_decides_again_at_once(w):
    p = start(w)

    def stop(_p, brief, rid):
        if "This step of the goal" in brief and len(w.runs) == 2:
            pm.held(w.store, p["flow"], "mcp_outbox_send", {"to": "x"}, "risky", ("subagent", "researcher"), rid)
            steer.skip(w.store, p["id"], w.t)
            return {"status": "cancelled", "content": ""}
    w.on_run = stop
    tick(w)
    s = pm.steps(w.store, p["id"], 1)[0]
    assert s["state"] == "skipped" and not [a for a in pm.asks(w.store, p["id"]) if a["kind"] == "action"], "what it had prepared to send goes with it"
    assert not [x for x in pm.log(w.store, p["id"], 50, "result")], "a stopped step isn't a failed one"
    assert now_of(w, p)["next_look"] <= w.t
    assert pm.view(w.store, now_of(w, p), w.cfg, w.t)["did"]["sub"].startswith("Stopped.")


def test_pause_stops_the_step_from_any_face(w):
    p = start(w)

    def pause(_p, brief, rid):
        if "This step of the goal" in brief:
            pm.set_state(w.store, p["id"], "paused", now=w.t)          # as the terminal does it: no server call
            assert w.engine.stops() == [rid]
            return {"status": "cancelled", "content": ""}
    w.on_run = pause
    tick(w)
    s = pm.steps(w.store, p["id"], 1)[0]
    assert s["state"] == "skipped" and s["verdict"]["words"] == "You paused it."


# ---- what you write while it works

def test_what_you_write_during_a_step_is_read_right_after_it(w):
    p = start(w)

    def write(_p, brief, rid):
        if "This step of the goal" in brief and len(w.runs) == 2:
            pm.say(w.store, p["id"], "Weekdays only", w.t)
    w.on_run = write
    tick(w)
    assert now_of(w, p)["next_look"] <= w.t and now_of(w, p)["look_why"] == "You wrote to it"
    tick(w)
    assert "Weekdays only" in last(w)
    assert now_of(w, p)["next_look"] > w.t + HOUR, "and then it sleeps as it meant to"


def test_what_you_write_while_it_decides_is_part_of_that_decision(w):
    p = start(w)
    said = []

    def decide():
        if not said:
            said.append(1)
            pm.say(w.store, p["id"], "Weekdays only", w.t)
        return nxt()
    w.answers["next"] = decide
    tick(w)
    assert len([x for x in w.asked if x[0] == "next"]) == 2 and "Weekdays only" in last(w) and len(w.runs) == 2


def test_working_agents_hear_it_through_the_mission(w, monkeypatch):
    """The server keeps the note under the mission's own name; an agent in its run reads there."""
    from agentos import asides
    from agentos.agent import Agent
    from agentos.policy import Principal
    from agentos.tools import Toolbox
    p = start(w)
    asides.reset_for_tests()
    ag = Agent(w.cfg, Toolbox(w.cfg, w.store), "x", None, None, principal=Principal("subagent", "researcher"), flow=p["flow"])
    assert ag.aside_key() == "flow:" + p["flow"] and ag.aside_reader()[0] == "@researcher"
    asides.add("", "flow:" + p["flow"], "7", "Weekdays only", to="all")
    msgs = []
    assert asyncio.run(ag._take_asides(msgs, [])) and "Weekdays only" in msgs[0]["content"]
    assert not asyncio.run(ag._take_asides(msgs, []))
    asides.reset_for_tests()


# ---- what it believes

def test_steps_side_by_side_keep_their_own_answers_and_a_waiting_one_says_so(w):
    """Three pages read at once: each answer was put on whichever step was first in the list."""
    p = start(w)
    tick(w)
    st = w.store
    sid = pm.steps(st, p["id"], 1)[0]["id"]
    run = st.fabric_run_start("flow", p["flow"], "x")
    kid = st.fabric_run_start("subagent", "researcher", "x", parent_run=run)
    pm.step_set(st, sid, run_id=run, state="doing")
    for c, d in (("c1", "one.org"), ("c2", "two.org")):
        st.fabric_event(kid, "step", {"tool": "fetch_url", "status": "start", "detail": d, "call": c, "asks": False})
    st.fabric_event(kid, "step", {"tool": "write_file", "status": "start", "detail": "notes.md", "call": "c3", "asks": True})
    st.fabric_event(kid, "step", {"tool": "fetch_url", "status": "end", "ok": True, "came": "page two", "call": "c2"})
    rows = {r["detail"]: r for r in pm.live_rows(st, pm.step(st, sid), w.t)}
    assert rows["two.org"]["came"] == "page two" and rows["one.org"]["going"] and not rows["one.org"]["came"]
    assert rows["notes.md"]["came"] == "Waits for your yes."


def test_an_answer_given_during_a_step_reaches_whoever_is_working(w, monkeypatch):
    from agentos import asides, server
    p = start(w)
    tick(w)
    st = w.store
    sid = pm.steps(st, p["id"], 1)[0]["id"]
    pm.step_set(st, sid, run_id="r1", state="doing")
    aid = pm.add_ask(st, p["id"], "question", "Which broker holds it?", now=w.t)
    monkeypatch.setattr(server, "state", {"store": st, "cfg": w.cfg})
    monkeypatch.setattr(server, "_pursuit_changed", lambda p, words: {})
    asides.reset_for_tests()
    asyncio.run(server.api_pursuit_answer(aid, {"yes": True, "text": "None, stay on practice money"}))
    got = asides.take("", "flow:" + p["flow"], set(), lead=False)
    assert len(got) == 1 and "Which broker holds it?" in got[0]["text"] and "practice money" in got[0]["text"]
    pm.read_by(st, int(got[0]["id"]), "researcher")
    assert pm.log(st, p["id"], 1, "you")[0]["data"]["read_by"] == "researcher"
    asides.reset_for_tests()


def one(w, p):
    return next(b for b in pm.beliefs(w.store, p["id"]) if "trying a class" in b["text"])


def test_a_belief_marked_wrong_is_said_so_and_results_cannot_move_it_back(w):
    p = begun(w)
    steer.mark(w.store, p["id"], one(w, p)["id"], "wrong", w.t)
    w.answers["judge"] = lambda: judged(2, w.students, beliefs=[{"n": 1, "sure": 95, "evidence": "2 more joined"}])
    w.go(16)
    b = one(w, p)
    assert b["mark"] == "wrong" and b["source"] == "you" and "THE PERSON SAYS THIS IS NOT TRUE" in last(w)
    assert b["seen"] >= 75 and b["told"] == 1
    said = [x for x in pm.log(w.store, p["id"], 500) if "Results don't agree with you" in x["text"]]
    assert len(said) == 1, "told once"
    v = steer.belief_view(b)
    assert v["doubt"] and v["label"] == "You said no" and "say otherwise" in v["words"]
    steer.mark(w.store, p["id"], b["id"], "", w.t)
    assert one(w, p)["source"] == "guess" and one(w, p)["sure"] == b["seen"], "left to the evidence, it stands where the results put it"


def test_a_belief_is_reworded_added_and_taken_out(w):
    p = begun(w)
    steer.reword(w.store, p["id"], one(w, p)["id"], "People join when a friend brings them", w.t)
    steer.add_belief(w.store, p["id"], "The room holds ten", w.t)
    got = {b["text"]: steer.belief_view(b)["label"] for b in pm.beliefs(w.store, p["id"])}
    assert got["People join when a friend brings them"] == "Your words" and got["The room holds ten"] == "From you"
    with pytest.raises(pm.PursuitError):
        steer.add_belief(w.store, p["id"], "the room holds TEN", w.t)
    b = next(b for b in pm.beliefs(w.store, p["id"]) if "ten" in b["text"])
    steer.forget(w.store, p["id"], b["id"], w.t)
    assert "The room holds ten" not in {b["text"] for b in pm.beliefs(w.store, p["id"])}
    with pytest.raises(pm.PursuitError):
        steer.mark(w.store, p["id"], b["id"], "right", w.t)


def test_a_full_list_gives_up_its_weakest_guess_and_never_yours(w):
    p = begun(w)
    pm.believe(w.store, p, [{"text": f"Guess {i}", "sure": 20 + i, "evidence": "", "wrong_if": ""} for i in range(20)], w.t)
    assert len(pm.beliefs(w.store, p["id"])) == pm.MAX_BELIEFS
    for i in range(pm.MAX_BELIEFS):
        steer.add_belief(w.store, p["id"], f"Fact {i}", w.t)
    assert all(b["source"] == "you" for b in pm.beliefs(w.store, p["id"]))
    with pytest.raises(pm.PursuitError):
        steer.add_belief(w.store, p["id"], "One more", w.t)


def test_a_judgement_lands_on_the_belief_it_was_about(w):
    """The person adds one while it is being judged, so every number on the list moves."""
    p = begun(w)
    bid = one(w, p)["id"]
    was = one(w, p)["sure"]

    def judging():
        first = not any("ten" in b["text"] for b in pm.beliefs(w.store, p["id"]))
        if first:
            steer.add_belief(w.store, p["id"], "The room holds ten", w.t)
        return judged(2, w.students, beliefs=[{"n": 1, "sure": 0, "evidence": "nobody"}] if first else [])
    w.answers["judge"] = judging
    w.go(2.2)
    b = next(b for b in pm.beliefs(w.store, p["id"]) if b["id"] == bid)
    assert b["sure"] == was - 15
    assert next(b for b in pm.beliefs(w.store, p["id"]) if "ten" in b["text"])["seen_n"] == 0


# ---- what the page shows

def test_who_is_doing_what_and_what_came_back(w):
    p = start(w)
    got = {}

    def work(_p, brief, rid):
        if "This step of the goal" not in brief:
            return None
        s = w.store
        s.fabric_event(rid, "node_add", {"agent": "researcher", "task": "Count the names"})
        kid = s.fabric_run_start("subagent", "researcher", "x", parent_run=rid)
        s.fabric_event(kid, "step", {"tool": "read_file", "status": "start", "detail": "classes.csv"})
        s.fabric_event(kid, "step", {"tool": "read_file", "status": "end", "ok": True, "came": "19 names"})
        s.fabric_event(kid, "step", {"tool": "mcp_outbox_send_invitation", "status": "end", "ok": False, "outcome": "rules"})
        s.fabric_event(kid, "step", {"tool": "fetch_url", "status": "start", "detail": "example.com"})
        got.update(pm.view(s, now_of(w, p), w.cfg, w.t, full=True))
    w.on_run = work
    tick(w)
    rows = got["live"]
    assert [r["what"] for r in rows] == ["Open a web page", "Outbox: send invitation", "Read a file", "Handed this to researcher"]
    assert rows[0]["going"] and rows[1]["came"] == "It isn't allowed to." and rows[2]["came"] == "19 names" and rows[2]["who"] == "researcher"
    v = pm.view(w.store, now_of(w, p), w.cfg, w.t, full=True)
    assert v["live"] == [] and "Most answers come within two days" in v["wakes"][0]


def test_the_timeline_can_be_narrowed(w):
    p = begun(w)
    pm.say(w.store, p["id"], "Weekdays only", w.t)
    w.go(3)
    q = now_of(w, p)
    for show, kinds in pm.FILTERS.items():
        rows = pm.lines(w.store, q, w.t, w.cfg, show)
        assert rows and {r["kind"] for r in rows} <= set(kinds), show
        assert [r["id"] for r in rows] == sorted((r["id"] for r in rows), reverse=True)


def test_the_terminal_says_all_of_it(w):
    p = begun(w)
    steer.redirect(w.store, p["id"], "companies", w.t)
    assert "reading what you asked" in pm.text(pm.view(w.store, now_of(w, p), w.cfg, w.t, full=True))
    tick(w)
    t = pm.text(pm.view(w.store, now_of(w, p), w.cfg, w.t, full=True))
    assert "WAITING FOR YOU" in t and "It stops: Try-out evenings." in t and "limits stay" in t or "It may lead" in t
    pm.answer(w.store, steer.pending(w.store, p["id"])["id"], True, now=w.t)
    assert "Ways it has worked" in pm.text(pm.view(w.store, now_of(w, p), w.cfg, w.t, full=True))


# ---- kept where it must be

def test_a_database_from_before_gets_the_new_columns(tmp_path):
    """0.116.0's tables, with a mission in them."""
    from agentos.memory import Store
    s = Store(str(tmp_path / "old.db"))
    old = re.sub(r"CREATE TABLE IF NOT EXISTS pursuit_plans.*?\);\n", "", pm._DDL, flags=re.S)
    s.db.executescript(old)
    s.db.execute("INSERT INTO pursuits (id,flow,title,state,approach,plan_ver,prepared_at,created_at,next_look) VALUES ('a','a','A','active','Ask people.',1,5,5,0)")
    s.db.commit()
    p = pm.get(s, "a")
    assert p["confirms"] == "direction" and p["skips"] == [] and p["wakes"] == 0
    assert [x["approach"] for x in steer.plans(s, p)] == ["Ask people."]


def test_the_questions_can_be_answered_from_the_brief(w):
    from agentos import brief
    p = begun(w)
    steer.redirect(w.store, p["id"], "companies", w.t)
    tick(w)
    i = next(i for i in brief.page(w.store)["items"] if i["title"].startswith("Change direction?"))
    assert [o if isinstance(o, str) else o.get("label") for o in i["options"]] == ["Yes, go that way", "No, keep it as it was"]
    assert pm.brief_acted(w.store, i, "decide", "Yes, go that way")
    assert now_of(w, p)["plan_ver"] == 2


def test_no_agent_but_the_persons_own_steers():
    src = Path("agentos/tools.py").read_text() + Path("agentos/fabric.py").read_text()
    assert "pursuitsteer" not in src
    assert "pursuitsteer" in Path("agentos/parts.py").read_text()
    assert plan and DAY


def test_the_terminal_steers_it_too(tmp_path, monkeypatch, capsys):
    """Every way of steering has a verb, and each one is read back from the rows, not from what it printed."""
    import sys

    from agentos import __main__ as cli
    store = memory.Store(tmp_path / "agentos.db")
    cfg = dict(cfgmod.DEFAULTS)
    store.save_subagent({"name": "researcher", "soul": "Finds things out.", "tools": ["fetch_url"], "builtin": 0, "model": ""})
    p = pm.create(cfg, store, {"title": "Fill the class", "target": "40 students"}, now=time.time())
    steer.new_plan(store, p, "Try a class first.", "it", "", time.time() - 90, 1)
    steer.new_plan(store, pm.get(store, p["id"]), "Only open evenings.", "you", "", time.time() - 60)
    monkeypatch.setattr(cli, "_open_store", lambda user="": (cfg, store))

    def run(*a):
        monkeypatch.setattr(sys, "argv", ["bento", "mission", *a])
        cli.main()
        return capsys.readouterr().out
    run("knows", p["flow"], "The room holds ten")
    b = pm.beliefs(store, p["id"])[0]
    assert b["text"] == "The room holds ten" and b["source"] == "you"
    run("reword", p["flow"], "1", "The room holds twelve")
    assert pm.beliefs(store, p["id"])[0]["text"] == "The room holds twelve"
    run("next", p["flow"], "Count", "who", "came", "--now")
    assert pm.get(store, p["id"])["order_said"] == "Count who came"
    run("skip", p["flow"])
    assert not pm.get(store, p["id"])["order_said"]
    assert "before every step" in run("confirms", p["flow"], "each")
    assert "yes " in run("back", p["flow"], "1") and steer.pending(store, p["id"])
    with pytest.raises(SystemExit):
        run("wrong", p["flow"], "9")
    out = run("show", p["flow"])
    assert "The room holds twelve" in out and "Only open evenings." in out
