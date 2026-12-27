"""A goal and the mission on it are one thing (agentos/goalwork.py): started from the goal's own plan, its
steps marked by code, one finish, one number, one state, and never two of them doing Bento's work."""
import json
import time

import pytest

from agentos import goals as gm
from agentos import goalwork as gw
from agentos import parts
from agentos import pursuit as pm
from agentos import pursuitsteer as steer
from tests.test_pursuit import DAY, NOW, World, nxt

PLAN = [{"title": "Count who is on the class list", "by": "bento"}, {"title": "Write an invitation for last month's visitors", "by": "bento"},
        {"title": "Ask the three regulars to bring a friend", "by": "you", "due": "2027-01-10"}, {"title": "Pick the date of the next open evening", "by": "bento"}]


@pytest.fixture()
def w(tmp_path):
    w = World(tmp_path)
    w.g = gm.create(w.cfg, w.store, "Fill the Thursday class", target="40 students on the list", due=gm.today(NOW + 90 * DAY), plan=PLAN, unit="students", from_n=12, to_n=40, now=NOW)["goal"]
    return w


def ids(w):
    return {s["title"]: s for s in gm.steps(w.store, w.g["id"])}


def go(w):
    return gw.start(w.cfg, w.store, w.g["id"], now=w.t)


def picks(ref, finishes=True, **more):
    """A decision that does this step of the plan."""
    d = json.loads(json.dumps(nxt()))
    d["options"][d["pick"] - 1].update(plan=ref, finishes=finishes)
    return {**d, **more}


def test_it_starts_from_what_the_goal_says_and_asks_no_ai(w):
    o = gw.from_goal(w.cfg, w.store, w.g, now=NOW)
    assert (o["title"], o["target"], o["from_n"], o["to_n"], o["unit"], o["due"]) == ("Fill the Thursday class", "40 students on the list", 12, 40, "students", w.g["due"])
    assert o["bento"] == 3 and o["yours"] == 1 and o["worth"] and o["may"] and o["people"], "it says how much is Bento's and what Start allows"
    assert "message" in o["risks"], "an invitation to visitors is something it asks before"
    p = go(w)
    assert p["goal_id"] == w.g["id"] and p["to_n"] == 40 and not w.asked
    assert gm.get(w.store, w.g["id"])["state"] == "active", "the goal stays on: it is what the person looks at"
    v = gm.view(w.store, gm.get(w.store, w.g["id"]), w.cfg, full=True)
    assert v["mission"]["id"] == p["id"] and len(v["mission"]["loop"]) == 8 and v["offer"] is None
    assert "Bento works on it by itself" in gm.text(v)
    with pytest.raises(pm.PursuitError):
        go(w)


def test_a_plan_that_is_mostly_yours_is_not_pushed_on_you(w):
    g = gm.create(w.cfg, w.store, "Run a half marathon", plan=[{"title": "Run 5 km"}, {"title": "Run 8 km"}, {"title": "Find a race near here", "by": "bento"}], now=NOW)["goal"]
    o = gm.view(w.store, g, w.cfg, full=True)["offer"]
    assert o["bento"] == 1 and not o["worth"], "it can be asked for, and isn't offered"


def test_only_one_of_the_two_does_bentos_steps(w):
    assert gm.due_work(w.store, NOW), "with no mission Goals starts them"
    p = go(w)
    mine = [s for s in gm.steps(w.store, w.g["id"]) if s["state"] == "doing"]
    assert len(mine) == 1 and not gw.step_of(w.store, p, mine[0]["id"]), "what Goals had in hand finishes where it is, and the mission can't pick it"
    assert "already being done, not to pick" in gw.plan_text(w.store, p)
    gm.unstick(w.store)
    assert gw.step_of(w.store, p, "#" + mine[0]["id"]), "cut off by a restart, it is anybody's again"
    assert not gm.due_work(w.store, NOW) and not gm.due_reviews(w.store, NOW + 30 * DAY)
    pm.set_state(w.store, p["id"], "paused", now=NOW)
    assert not gm.due_work(w.store, NOW), "you paused Bento, so Bento doesn't start through the other door"
    pm.set_state(w.store, p["id"], "ended", "You ended it.", NOW)
    assert gm.due_work(w.store, NOW), "and Goals takes them up again when it is over"
    assert gm.get(w.store, w.g["id"])["state"] == "active"


def test_the_plan_is_ticked_by_the_step_that_did_it(w):
    first = ids(w)["Count who is on the class list"]["id"]
    w.answers["next"] = lambda: picks("#" + first)
    seen = {}

    def run(p, brief, rid):
        if "This step of the goal" in brief:
            seen.update(state=ids(w)["Count who is on the class list"]["state"], brief=brief)
            w.students += 2
            w.store.fabric_run_finish(rid, "ok")
            return {"status": "ok", "content": f"**FINISHED**\n\n{w.students} on the class list."}
    w.on_run = run
    go(w)
    w.go(3, lambda: ids(w)["Count who is on the class list"]["state"] == "done")
    s = ids(w)["Count who is on the class list"]
    assert seen["state"] == "doing" and s["state"] == "done" and "on the class list" in s["result"], "lit while it runs, done with what came of it"
    assert "FINISHED" not in s["result"] and "NOT FINISHED" in seen["brief"], "it is asked to say so, and that line isn't part of the work"
    assert "THE PLAN KEPT ON THE GOAL" in next(q for k, q, _ in w.asked if k == "next") and "#" + first in next(q for k, q, _ in w.asked if k == "next")
    assert gm.get(w.store, w.g["id"])["now_n"] == pm.get(w.store, gw.mission(w.store, w.g["id"])["id"])["now_n"] > 12, "one number"


def test_a_step_that_fails_or_only_begins_is_not_ticked(w):
    first = ids(w)["Count who is on the class list"]["id"]
    p = go(w)
    p = pm.get(w.store, p["id"])
    d = pm.read_next(json.dumps(picks(first, finishes=False)))
    s = pm.start_step(w.store, p, d, NOW)
    pm.came_back(w.store, p, s["id"], True, "FINISHED\nHalf of it.", NOW)
    assert ids(w)["Count who is on the class list"]["state"] == "doing", "it said it isn't finished after this"
    s = pm.start_step(w.store, p, pm.read_next(json.dumps(picks(first))), NOW)
    pm.came_back(w.store, p, s["id"], False, "no access", NOW)
    assert ids(w)["Count who is on the class list"]["state"] == "todo"


def test_a_run_that_ended_well_without_finishing_the_step_never_ticks_it(w):
    first = ids(w)["Count who is on the class list"]["id"]
    at = lambda: ids(w)["Count who is on the class list"]["state"]  # noqa: E731
    p = pm.get(w.store, go(w)["id"])

    def one(said, **j):
        s = pm.start_step(w.store, p, pm.read_next(json.dumps(picks(first))), NOW)
        pm.came_back(w.store, p, s["id"], True, said, NOW)
        got = at()
        if j:
            pm.judge(w.store, p, pm.step(w.store, s["id"]), pm.read_judge(json.dumps({"words": "It ran.", **j})), NOW)
        return got, at(), pm.step(w.store, s["id"])
    got, _, s = one("## NOT FINISHED: 0 of 41 figures, every page was refused\n\nThe list is provisional.")
    assert got == "todo" and s["result"] == "The list is provisional." and pm._did(s, NOW)["sub"].startswith("Not finished")
    assert "0 of 41 figures" in pm.log(w.store, p["id"], 1, "result")[0]["text"]
    assert one("The list is provisional.", finished=False)[:2] == ("doing", "todo"), "when it doesn't say, the judging does"
    assert one("NOT FINISHED: no pages", finished=True)[1] == "todo", "what the work said comes first"
    assert one("The list.", finished=True)[:2] == ("doing", "done")
    assert pm.said_whole("Our step is FINISHED")[0] == 0 and pm.said_whole("FINISHED.")[0] == 1


def test_a_step_waiting_for_your_yes_is_done_when_it_went_out(w):
    st = ids(w)["Write an invitation for last month's visitors"]["id"]
    p = pm.get(w.store, go(w)["id"])
    s = pm.start_step(w.store, p, pm.read_next(json.dumps(picks(st))), NOW)
    aid = pm.add_ask(w.store, p["id"], "action", "Send the invitation", step_id=s["id"], tool="mail_send", now=NOW)
    pm.came_back(w.store, p, s["id"], True, "FINISHED\nWritten, waiting to be sent.", NOW)
    at = lambda: ids(w)["Write an invitation for last month's visitors"]["state"]  # noqa: E731
    assert at() == "doing"
    aid = aid["id"] if isinstance(aid, dict) else aid or pm.asks(w.store, p["id"])[0]["id"]
    pm.answer(w.store, aid, True, now=NOW)
    pm.begin(w.store, aid, NOW)
    pm.finish(w.store, aid, True, "Sent", NOW)
    assert at() == "done"


def test_the_model_can_never_touch_a_step_of_yours(w):
    yours = ids(w)["Ask the three regulars to bring a friend"]["id"]
    late = ids(w)["Pick the date of the next open evening"]["id"]
    p = pm.get(w.store, go(w)["id"])
    s = pm.start_step(w.store, p, pm.read_next(json.dumps(picks(yours))), NOW)
    assert not s["goal_step"], "it can't say its step was yours"
    ch = gw.read_change({"add": [{"title": "Tell us who said yes", "by": "you", "due": "2027-01-12"}, {"title": "Compare the two evenings", "by": "bento"}, {"title": ""}, "x"],
                         "drop": [{"id": yours, "why": "no use"}, {"id": "#" + late, "why": "There is a date already"}]})
    gw.change_plan(w.cfg, w.store, p, ch)
    got = ids(w)
    assert got["Ask the three regulars to bring a friend"]["state"] == "todo", "it can't drop yours"
    assert got["Pick the date of the next open evening"]["state"] == "skipped"
    assert got["Tell us who said yes"]["kind"] == "step" and got["Compare the two evenings"]["kind"] == "work"
    assert gw.read_change({"add": [{"title": f"n{i}"} for i in range(9)]})["add"].__len__() == gw.CHANGES


def test_what_you_do_on_the_goal_is_heard_at_once(w):
    p = go(w)
    pm._set(w.store, p["id"], next_look=NOW + 9 * DAY)
    gm.set_step(w.store, ids(w)["Ask the three regulars to bring a friend"]["id"], "done", note="Two said yes", now=NOW)
    p = pm.get(w.store, p["id"])
    assert p["next_look"] <= time.time() and "Two said yes" in pm.log(w.store, p["id"], 1, "you")[0]["text"]
    assert "The person said: Two said yes" in gw.plan_text(w.store, p)
    n = len(pm.log(w.store, p["id"], 50, "you"))
    gm.set_step(w.store, ids(w)["Pick the date of the next open evening"]["id"], "done", who="Bento", now=NOW)
    assert len(pm.log(w.store, p["id"], 50, "you")) == n, "its own steps aren't news from you"


def test_there_is_one_finish_whichever_side_it_is_changed_on(w):
    p, gid = go(w), w.g["id"]
    day = gm.today(time.time() + 40 * DAY)
    gm.edit(w.cfg, w.store, gid, {"due": day, "to_n": 30, "title": "Fill the Monday class"})
    q = pm.get(w.store, p["id"])
    assert (q["due"], q["to_n"], q["title"], q["flow"]) == (day, 30, "Fill the Monday class", p["flow"])
    pm.edit(w.cfg, w.store, p["id"], {"target": "30 names on the sheet", "measure": "The sheet"})
    assert gm.get(w.store, gid)["target"] == "30 names on the sheet"
    steer.redirect(w.store, p["id"], "Make it 50", NOW)
    steer.propose(w.store, pm.get(w.store, p["id"]), {**steer.plain_turn("Make it 50"), "goal": {"to_n": 50}}, "you", NOW)
    pm.answer(w.store, steer.pending(w.store, p["id"])["id"], True, now=NOW)
    assert gm.get(w.store, gid)["to_n"] == 50, "a change of direction you agreed to moves the goal too"
    gm.set_progress(w.store, gid, 21)
    assert pm.get(w.store, p["id"])["now_n"] == 21
    gm.edit(w.cfg, w.store, gid, {"state": "paused"})
    assert pm.get(w.store, p["id"])["state"] == "paused"
    gm.edit(w.cfg, w.store, gid, {"state": "active"})
    assert pm.get(w.store, p["id"])["state"] == "active"
    pm.set_state(w.store, p["id"], "reached", "You said so.", NOW)
    assert gm.get(w.store, gid)["state"] == "reached"


def test_reached_or_let_go_on_the_goal_ends_the_mission(w):
    p = go(w)
    gm.edit(w.cfg, w.store, w.g["id"], {"state": "dropped"})
    assert pm.get(w.store, p["id"])["state"] == "ended"
    gm.edit(w.cfg, w.store, w.g["id"], {"state": "active"})
    q = go(w)
    gm.remove(w.store, w.g["id"])
    assert pm.get(w.store, q["id"]) is None and not w.store.get_flow(q["flow"]), "a deleted goal takes its thinking and its missions with it"


def test_one_already_working_on_the_same_thing_is_tied_when_you_say_so(w):
    p = pm.create(w.cfg, w.store, {"title": "Fill the Thursday pottery class", "target": "Students on the list", "due": gm.today(time.time() + 200 * DAY)}, now=NOW)
    v = gm.view(w.store, w.g, w.cfg, full=True)
    assert v["untied"]["id"] == p["id"] and v["mission"] is None, "offered, never done by itself"
    assert pm.view(w.store, p, w.cfg, NOW, full=True)["twin"] == {"id": w.g["id"], "title": w.g["title"]}
    gw.tie(w.cfg, w.store, p["id"], w.g["id"], NOW)
    q = pm.get(w.store, p["id"])
    assert q["goal_id"] == w.g["id"] and q["to_n"] == 40 and q["target"] == "40 students on the list" and q["now_n"] == 12, "the goal's finish wins"
    assert "Count who is on the class list" in pm.next_prompt(w.store, q, NOW)


def test_the_newest_number_is_the_number(w):
    p = pm.create(w.cfg, w.store, {"title": "Fill the Thursday pottery class", "target": "Students on the list"}, now=NOW)
    pm.measured(w.store, pm.get(w.store, p["id"]), 19, "classes.csv", NOW)
    gw.tie(w.cfg, w.store, p["id"], w.g["id"])
    assert gm.get(w.store, w.g["id"])["now_n"] == 19 == pm.get(w.store, p["id"])["now_n"], "it had counted since the goal was written"


def test_the_goal_and_its_mission_say_one_thing_about_the_pace(w):
    p = go(w)
    late = NOW + 60 * DAY
    for n, d in ((13, 10), (13, 25), (14, 55)):
        pm.measured(w.store, pm.get(w.store, p["id"]), n, "the list", NOW + d * DAY)
    b = {**gw.brief(w.store, gm.get(w.store, w.g["id"])), "pace": pm.standing(pm.get(w.store, p["id"]), pm.points(w.store, p["id"]), late)["state"]}
    assert b["pace"] == "out of reach at this pace"
    st = gw.pace({"state": "on", "words": "On track", "tone": "ok"}, b)
    assert (st["words"], st["tone"]) == ("Out of reach at this pace", "warn")
    assert gw.pace({"state": "date", "words": "The date has passed"}, b)["words"] == "The date has passed"
    assert gw.pace({"state": "on", "words": "On track"}, None)["words"] == "On track"


def test_a_misnamed_argument_is_said_to_the_orchestrator_and_never_ends_the_run():
    import asyncio

    from agentos.fabric import _RunToolbox
    done = []

    async def finish(summary: str = "", handles=None):
        done.append(summary)
        return "ok"
    box = _RunToolbox(None, [], {"finish": finish}, [])
    assert "unexpected keyword argument 'output'" in asyncio.run(box.execute("finish", {"output": "All done"})) and not done
    assert asyncio.run(box.execute("finish", {"summary": "All done", "_x": 1})) == "ok" and done == ["All done"]


def test_asked_for_in_chat_it_starts_from_the_goal_you_keep(w):
    a = {"title": "Fill the Thursday class", "target": "Lots of students", "measure": "the class list", "company": "none"}
    d = parts._pursuit_draft(a, w.cfg, w.store)
    assert d["goal_id"] == w.g["id"] and d["target"] == "40 students on the list" and d["measure"] == "the class list" and d["to_n"] == 40
    assert "From your goal" in parts.card(w.cfg, w.store, "work_on_goal", a)
    assert not parts._pursuit_draft({"title": "Learn the violin", "target": "Play a song"}, w.cfg, w.store).get("goal_id")


def test_goals_an_older_version_paused_are_on_again_after_a_start(w):
    p = go(w)
    w.store.db.execute("UPDATE goals SET state='paused' WHERE id=?", (w.g["id"],))
    gw.mend(w.store)
    assert gm.get(w.store, w.g["id"])["state"] == "active" and pm.get(w.store, p["id"])["state"] == "active"


def test_a_new_plan_says_what_letting_bento_start_would_be(w):
    d = gm.preview(w.cfg, w.store, {"title": "Launch the spring course", "target": "It is on the website", "plan": PLAN}, NOW)
    assert d["offer"]["worth"] and d["offer"]["bento"] == 3 and d["offer"]["may"]
    assert gm.preview(w.cfg, w.store, {"title": "Sleep better", "plan": [{"title": "Be in bed by eleven"}]}, NOW)["offer"] is None


def test_whats_next_offers_it_until_it_is_started(w):
    from agentos import nextup
    keys = lambda: [r["key"] for r in nextup._goals(w.cfg, w.store)]  # noqa: E731
    assert keys() == [f"goal:{w.g['id']}:start"]
    go(w)
    assert not keys()


def test_the_terminal_starts_it_from_the_goal(w, monkeypatch, capsys):
    import sys

    from agentos import __main__ as cli
    monkeypatch.setattr(cli, "_open_store", lambda user="": (w.cfg, w.store))
    monkeypatch.setattr(sys, "argv", ["bento", "goals", "start", "Thursday", "--yes"])
    cli.main()
    assert "From your goal" in capsys.readouterr().out or gw.mission(w.store, w.g["id"])
    assert gw.mission(w.store, w.g["id"])
    monkeypatch.setattr(sys, "argv", ["bento", "goals", "start", "Thursday", "--yes"])
    with pytest.raises(SystemExit):
        cli.main()
    assert "already works on that goal" in capsys.readouterr().out


def test_a_class_on_another_day_is_not_the_same_class():
    a = lambda t, target="40 students on the list": {"title": t, "target": target}                    # noqa: E731
    assert gw._alike(a("Fill the Thursday pottery class"), a("Fill the Monday pottery class")) == 0
    assert gw._alike(a("Fill the Thursday pottery class"), a("Fill my pottery class on Thursdays")) >= 2
    assert gw._alike(a("Fill the Thursday pottery class"), a("Get the pottery class full")) >= 2
    assert gw._alike(a("Run the spring sale"), a("Run the autumn sale")) == 0
