"""The goal thinks and its missions do (goalaims.py, goalmission.py, pursuitsteer.goal_moved): several orders out at once, each
handed back and weighed, and what happens to them when the goal changes. docs/design/goals-think-missions-do.md.

Missions run here as the server runs them, each beside the thinking: a run waits until the test lets it finish.
"""
import asyncio
import json

import pytest

from agentos import goalaims, goalmission, goals as gm, goalwork, pursuit as pm, pursuitmind, pursuitsteer as steer
from agentos import fabric, slash  # noqa: F401
from tests.test_pursuit import AD, DAY, HOUR, OPTION, SETTLED, brief, judged, nxt, start  # noqa: F401
from tests.test_pursuit_steer import TURN, Steered

ASK = {"title": "Ask five members why they came", "brief": "Write to five and count what they say.", "value": 4, "evidence": 3, "cost": 1, "risk": 1, "why": "Nobody knows yet"}
THREE = nxt(options=[{**OPTION, "expect": {"what": "names", "low": 1, "high": 4, "unit": "names"}}, {**ASK, "expect": {"what": "answers", "low": 3, "high": 5, "unit": "answers"}}, AD], **{"with": [2]})
WAIT = nxt(pick="wait", why="Both are out; what they bring decides the rest")
ROAD = [{"title": "Find out what brings people", "done_when": "3 reasons", "state": "now"}, {"title": "Fill the evenings", "done_when": "30 names", "state": "todo"}]


class Beside(Steered):
    """Every run waits until it is let go, and the engine sends missions out beside the thinking."""

    def __init__(self, tmp_path):
        super().__init__(tmp_path)
        self.gates, self.tasks, self.rang = {}, set(), []
        self.answers["next"] = lambda: THREE if not self.out() else WAIT
        self.engine.spawn, self.engine.back = self.spawn, self.rang.append

    async def ask(self, p, system, prompt):
        return await super().ask(p, system, prompt.replace("THE PERSON CHANGED THE GOAL", "THE PERSON CHANGED THE GOAL (WANTS TO CHANGE DIRECTION)"))

    def spawn(self, coro):
        t = asyncio.ensure_future(coro)
        self.tasks.add(t)
        t.add_done_callback(self.tasks.discard)

    def out(self):
        return [s["title"] for p in pm.listing(self.store) for s in pm.at_work(self.store, p["id"])]

    async def run(self, p, text, started):
        if "This step of the goal" not in text:
            return await super().run(p, text, started)
        rid = self.store.fabric_run_start("flow", p["flow"], text, flow=p["flow"])
        started(rid)
        title = next(s["title"] for s in pm.at_work(self.store, p["id"]) if s["run_id"] == rid)
        self.runs.append((text, self.t))
        gate = self.gates[title] = asyncio.get_running_loop().create_future()
        got = await gate
        self.store.fabric_run_finish(rid, "ok", output=got, tokens_in=100, tokens_out=10)
        return {"status": "ok", "content": got, "run_id": rid}

    async def settle(self):
        for _ in range(30):
            await asyncio.sleep(0)

    async def back(self, title, words):
        self.gates.pop(title).set_result(words)
        await self.settle()


@pytest.fixture()
def w(tmp_path):
    return Beside(tmp_path)


def drive(coro):
    return asyncio.run(asyncio.wait_for(coro, 30))


async def begun(w, **kw):
    p = start(w, **kw)
    await w.engine.tick()
    await w.settle()
    return pm.get(w.store, p["id"])


# ---- several at once

def test_two_missions_go_out_together_and_the_thinking_goes_on(w):
    async def go():
        p = await begun(w)
        assert sorted(w.out()) == ["Ask five members why they came", "Hold an open evening"] and p["id"] not in w.engine.live, "the look that sent them is over"
        a, b = pm.at_work(w.store, p["id"])
        assert (b["expect"]["what"], b["expect"]["unit"]) == ("answers", "answers"), "each is weighed against what was expected of it"
        st = pursuitmind.status(w.store, p, w.t)
        assert st["state"] == "working" and st["line"].startswith("2 missions are out: ")
        rows = goalmission.listing(w.store, p, w.t)
        assert [r["standing"]["words"] for r in rows] == ["Working", "Working"] and all(r["goal"]["id"] == p["goal_id"] for r in rows)
        await w.back("Ask five members why they came", "Four of five came because a friend did.")
        assert w.rang == [p["id"]] and w.out() == ["Hold an open evening"], "one handed back rings the goal, and the other goes on"
        assert pm.get(w.store, p["id"])["next_look"] <= w.t
        await w.engine.tick()
        s = next(x for x in pm.steps(w.store, p["id"]) if x["title"].startswith("Ask"))
        assert s["state"] == "judged" and w.out() == ["Hold an open evening"], "weighed at once, while the other works"
        assert "[OUT NOW: being done, not to pick]" in next(x[1] for x in w.asked[::-1] if x[0] == "judge")
        await w.back("Hold an open evening", "Two joined.")
    drive(go())


def test_never_more_than_three_and_one_you_turned_down_is_not_slipped_in(w):
    async def go():
        five = [{**OPTION, "title": f"Way {i}"} for i in range(1, 6)]
        w.answers["next"] = lambda: nxt(options=five, pick=1, **{"with": [2, 3, 4, 5]})
        p = start(w)
        pm._set(w.store, p["id"], skips=["Way 2"])
        await w.engine.tick()
        await w.settle()
        assert w.out() == ["Way 1", "Way 3", "Way 4"] and pm.OUT_AT_ONCE == 3
        pm.wake(w.store, p["id"], "", w.t)
        n = len([x for x in w.asked if x[0] == "next"])
        await w.engine.tick()
        assert len([x for x in w.asked if x[0] == "next"]) == n, "with all its places taken it doesn't ask the AI what to do"
        for t in list(w.gates):
            await w.back(t, "Done.")
    drive(go())


def test_stopping_one_leaves_the_others_and_is_never_put_forward_again(w):
    async def go():
        p = await begun(w)
        s = goalmission.find(w.store, "Hold an open evening")
        goalmission.stop(w.store, s["id"], w.t)
        assert w.engine.stops() == [s["run_id"]] and w.out() == ["Ask five members why they came"]
        assert goalmission.view(w.cfg, w.store, s["id"], w.t)["standing"]["words"] == "Stopped"
        assert "Hold an open evening" in pm.get(w.store, p["id"])["skips"]
        with pytest.raises(pm.PursuitError):
            goalmission.stop(w.store, s["id"], w.t)
        for t in list(w.gates):
            await w.back(t, "Done.")
    drive(go())


def test_a_mission_page_says_its_order_and_what_the_goal_made_of_it(w):
    async def go():
        p = await begun(w)
        s = goalmission.find(w.store, "Ask five members why they came")
        v = goalmission.view(w.cfg, w.store, s["id"], w.t)
        assert v["order"]["what"] == ASK["brief"] and "answers" in v["order"]["expect"] and [x["state"] for x in v["track"]] == ["done", "now", "", ""]
        assert v["goal"]["title"] == p["title"] and v["goal"]["tied"] and v["open"]
        await w.back(s["title"], "Four of five came because a friend did.\nOFF COURSE: nobody saw the poster, so the poster work is no use.")
        got = goalmission.view(w.cfg, w.store, s["id"], w.t)
        assert got["off"].startswith("nobody saw the poster") and "OFF COURSE" in w.runs[-1][0], "it was told it may say so, and to change nothing itself"
        w.answers["next"] = WAIT
        await w.engine.tick()
        v = goalmission.view(w.cfg, w.store, s["id"], w.t)
        assert v["standing"]["words"] == "Done" and v["made_of_it"]["words"] == "2 people joined." and "Four of five" in v["result"]
        assert "nobody saw the poster" in next(x[1] for x in w.asked[::-1] if x[0] == "next"), "the goal hears it and decides"
        assert "What the goal made of it" in goalmission.text(v)
        await w.back("Hold an open evening", "Done.")
    drive(go())


def test_after_a_restart_both_that_were_cut_are_said_and_neither_is_done_twice(w):
    async def go():
        p = await begun(w)
        for t in list(w.tasks):
            t.cancel()
        await asyncio.gather(*list(w.tasks), return_exceptions=True)
        w.open()
        w.engine.spawn, w.engine.back = w.spawn, w.rang.append
        w.store.db.execute("UPDATE fabric_runs SET status='interrupted' WHERE status='running'")
        n = len(w.runs)
        w.answers["next"] = WAIT
        w.t += HOUR
        await w.engine.tick()
        assert [s["state"] for s in pm.steps(w.store, p["id"])] == ["cut", "cut"] and len(w.runs) == n
    drive(go())


# ---- the smaller goals

def test_the_way_there_is_kept_on_the_goal_and_a_mission_is_for_one_of_them(w):
    async def go():
        p = start(w)
        goalaims.put(w.store, p["goal_id"], ROAD, w.t)
        a = goalaims.current(w.store, p["goal_id"])
        w.answers["next"] = lambda: nxt(options=[{**ASK, "for": "#" + a["id"]}], pick=1) if not w.out() else WAIT
        w.answers["judge"] = judged(aim={"done": True, "came": "Friends bring friends."})
        await w.engine.tick()
        await w.settle()
        assert f"#{a['id']} [now] Find out what brings people" in next(x[1] for x in w.asked[::-1] if x[0] == "next")
        assert goalmission.listing(w.store, pm.get(w.store, p["id"]), w.t)[0]["aim"]["title"] == a["title"]
        await w.back(ASK["title"], "Friends.")
        w.answers["next"] = WAIT
        await w.engine.tick()
        rows = goalaims.listing(w.store, p["goal_id"])
        assert [r["state"] for r in rows] == ["done", "now"] and rows[0]["came"] == "Friends bring friends."
        assert any("Reached: Find out what brings people" in x["text"] for x in pm.log(w.store, p["id"], 50))
    drive(go())


def test_a_smaller_goal_with_a_number_is_reached_when_the_number_is(w):
    p = start(w)
    goalaims.put(w.store, p["goal_id"], [{"title": "Ten names", "to_n": 10, "unit": "names"}, {"title": "Fewer drop out", "to_n": 5, "unit": "people"}], w.t)
    up, down = goalaims.listing(w.store, p["goal_id"])
    assert goalaims.heard(w.store, up["id"], {"n": 8, "done": True}, w.t) is None, "8 of 10 isn't there, whatever the AI says"
    assert goalaims.heard(w.store, up["id"], {"n": 10}, w.t)["state"] == "done"
    assert goalaims.heard(w.store, down["id"], {"n": 9}, w.t) is None and goalaims.heard(w.store, down["id"], {"n": 5}, w.t), "it started past its number, so it has to come down"


def test_a_smaller_goal_of_yours_stays_as_you_said_it(w):
    p = start(w)
    g = p["goal_id"]
    goalaims.put(w.store, g, ROAD, w.t)
    goalaims.change(w.store, g, {"add": "Open the back room", "due": "2027-01-10"}, w.t)
    mine = goalaims.listing(w.store, g)[-1]
    goalaims.put(w.store, g, [{"id": mine["id"], "title": "Rent a hall", "state": "todo"}, {"title": "Find out what brings people", "state": "now"}], w.t)
    names = [a["title"] for a in goalaims.listing(w.store, g)]
    assert "Open the back room" in names and "Rent a hall" not in names and "Fill the evenings" not in names, "Bento may drop its own, never yours"
    assert "THE PERSON PUT THIS IN" in goalaims.text(w.store, g)
    goalaims.change(w.store, g, {"id": mine["id"], "now": True}, w.t)
    assert goalaims.current(w.store, g)["title"] == "Open the back room"
    assert pm.get(w.store, p["id"])["next_look"] <= w.t, "and the thinking hears it now"


# ---- the goal changes

def change(w, p, **kw):
    gm.edit(w.cfg, w.store, p["goal_id"], kw)
    return pm.get(w.store, p["id"])


def test_a_changed_goal_says_what_happens_to_each_mission_and_waits_for_the_yes(w):
    async def go():
        p = await begun(w)
        eve, five = (goalmission.find(w.store, t) for t in ("Hold an open evening", "Ask five members why they came"))
        w.answers["turn"] = {**TURN, "understood": "60 students now, so evenings alone won't do.", "risks": [], "wrong": [], "next": None, "missions": [
            {"id": "#" + eve["id"], "do": "stop", "how": "An evening brings two at a time"}, {"id": five["id"], "do": "change", "how": "Ask whether they'd bring their office"}, {"id": "#nothere", "do": "stop"}],
            "new": [{"title": "List offices nearby", "brief": "Find ten offices within a mile.", "done_when": "10 names"}], "road": [{"title": "Sell whole evenings", "to_n": 5, "unit": "offices", "state": "now"}]}
        p = change(w, p, target="60 students on the class list", to_n=60)
        assert p["to_n"] == 60 and p["turn_said"], "the goal is what they said; its missions haven't moved"
        await w.engine.tick()
        assert any("THE PERSON CHANGED THE GOAL" in x[1] for x in w.asked if x[0] == "turn")
        a = steer.pending(w.store, p["id"])
        t = pm.ask_view(p, a, w.t)["turn"]
        assert [(r["title"], r["do"]) for r in t["rows"]] == [("Hold an open evening", "stop"), ("Ask five members why they came", "change"), ("List offices nearby", "new")]
        assert len(w.out()) == 2 and not goalaims.listing(w.store, p["goal_id"]), "nothing moved before the yes"
        pm.answer(w.store, a["id"], True, now=w.t)
        assert w.engine.stops() == [eve["run_id"]] and pm.step(w.store, five["id"])["changed"] == "Ask whether they'd bring their office"
        assert [s["id"] for s in goalmission.changed_untold(w.store)] == [five["id"]]
        assert [x["title"] for x in goalaims.listing(w.store, p["goal_id"])] == ["Sell whole evenings"]
        await w.engine.tick()
        await w.settle()
        assert "List offices nearby" in w.out(), "the new one went out"
        for t in [t for t in w.gates if t != "Hold an open evening"]:
            await w.back(t, "Done.")
    drive(go())


def test_the_number_in_the_finish_is_the_number(w):
    p = start(w)
    gm.edit(w.cfg, w.store, p["goal_id"], {"target": "60 students on the class list"})
    assert gm.get(w.store, p["goal_id"])["to_n"] == 60 == pm.get(w.store, p["id"])["to_n"]
    gm.edit(w.cfg, w.store, p["goal_id"], {"target": "A full class every week"})
    assert gm.get(w.store, p["goal_id"])["to_n"] == 60, "nothing to read there, so it stays"


def test_the_agent_in_chat_changes_the_goal_and_speaks_to_one_mission(w):
    from agentos import parts
    from types import SimpleNamespace

    async def go():
        p = await begun(w)
        tb = SimpleNamespace(store=w.store, cfg=w.cfg, fabric=None)
        s = goalmission.find(w.store, "Hold an open evening")
        got = await parts.mission_status(tb, "#" + s["id"])
        assert "Its order: Plan one evening" in got and "Hold an open evening" in await parts.mission_status(tb)
        assert "Its goal hears that now" in await parts.mission_tell(tb, s["id"], "The room is shut in January")
        assert "THE WAY THERE" not in got and p["title"] in await parts.mission_status(tb, p["title"])
        assert "which of its missions" in await parts.mission_tell(tb, p["title"], action="stop")
        assert "Stopped" in await parts.mission_tell(tb, "#" + s["id"], action="stop") and w.engine.stops() == [s["run_id"]]
        assert "Fill the pottery classes" in pm.line(w.store, "hello") and "goal_update changes its finish" in pm.line(w.store, "hello")
        for t in list(w.gates):
            await w.back(t, "Done.")
    drive(go())


def test_a_no_puts_the_goal_back(w):
    async def go():
        p = await begun(w)
        s = goalmission.find(w.store, "Hold an open evening")
        w.answers["turn"] = {**TURN, "risks": [], "missions": [{"id": s["id"], "do": "stop", "how": "No use now"}]}
        change(w, p, target="60 students", to_n=60)
        await w.engine.tick()
        a = steer.pending(w.store, p["id"])
        assert a["args"]["was"] == {"target": "40 students on the class list", "to_n": 40}
        pm.answer(w.store, a["id"], False, now=w.t)
        p = pm.get(w.store, p["id"])
        g = gm.get(w.store, p["goal_id"])
        assert (p["to_n"], g["to_n"], g["target"]) == (40, 40, "40 students on the class list") and len(w.out()) == 2 and not p["turn_said"], "goal and missions as they were"
        for t in list(w.gates):
            await w.back(t, "Done.")
    drive(go())


def test_a_change_that_stops_nothing_just_happens_and_is_said(w):
    async def go():
        p = await begun(w)
        w.answers["turn"] = {**TURN, "understood": "A month more, so the same work carries on.", "approach": p["approach"], "stops": [], "risks": [], "wrong": [], "next": None, "missions": []}
        change(w, p, due="2027-03-31")
        await w.engine.tick()
        assert not steer.pending(w.store, p["id"]) and len(w.out()) == 2 and pm.get(w.store, p["id"])["due"] == "2027-03-31"
        assert any("nothing at work had to" in x["text"] for x in pm.log(w.store, p["id"], 50))
        for t in list(w.gates):
            await w.back(t, "Done.")
    drive(go())


def test_two_changes_before_a_yes_are_one_and_a_no_goes_all_the_way_back(w):
    async def go():
        p = await begun(w)
        s = goalmission.find(w.store, "Hold an open evening")
        w.answers["turn"] = {**TURN, "risks": [], "missions": [{"id": s["id"], "do": "stop"}]}
        change(w, p, to_n=60)
        await w.engine.tick()
        change(w, p, to_n=80)
        await w.engine.tick()
        a = steer.pending(w.store, p["id"])
        pm.answer(w.store, a["id"], False, now=w.t)
        assert pm.get(w.store, p["id"])["to_n"] == 40
        for t in list(w.gates):
            await w.back(t, "Done.")
    drive(go())


# ---- a mission of your own that feeds a goal

def own(w, name="morning-prices"):
    from agentos import flows
    flows.save(w.store, {"name": name, "description": "Prices every morning.", "mission": "Read the prices.", "roster": [{"subagent": "researcher"}], "enabled": True})
    return name


def test_your_own_mission_joins_a_goal_and_the_goal_hears_each_run(w):
    p, f = start(w), own(w)
    with pytest.raises(pm.PursuitError):
        goalmission.join(w.store, p["flow"], p["goal_id"], w.t)
    goalmission.join(w.store, f, p["goal_id"], w.t)
    assert goalmission.heading(w.store, f).startswith("What you hand back also feeds this goal: Fill the pottery classes")
    pm._set(w.store, p["id"], next_look=w.t + DAY)
    goalmission.handed(w.store, f, True, "Clay went up by 4.", w.t)
    q = pm.get(w.store, p["id"])
    assert q["next_look"] <= w.t and q["tainted"], "it looks now, and what it read may be anybody's words"
    assert "Clay went up by 4." in pm.next_prompt(w.store, q, w.t) and "you can't start or stop them" in pm.next_prompt(w.store, q, w.t)
    assert goalmission.handed(w.store, "nobody", True, "x", w.t) == ""


def test_a_goal_lets_go_of_your_mission_and_never_switches_it_off(w):
    async def go():
        p, f = await begun(w), own(w)
        goalmission.join(w.store, f, p["goal_id"], w.t)
        w.answers["turn"] = {**TURN, "risks": [], "missions": [{"id": "@" + f, "do": "stop", "how": "Prices don't matter now"}]}
        change(w, p, to_n=60)
        await w.engine.tick()
        a = steer.pending(w.store, p["id"])
        pm.answer(w.store, a["id"], True, now=w.t)
        assert not goalmission.joined(w.store, f) and w.store.get_flow(f)["enabled"] and w.store.get_flow(f)["mission"] == "Read the prices."
        for t in list(w.gates):
            await w.back(t, "Done.")
    drive(go())


def test_deleting_the_goal_keeps_your_own_mission(w):
    p, f = start(w), own(w)
    goalmission.join(w.store, f, p["goal_id"], w.t)
    gm.remove(w.store, p["goal_id"])
    assert not pm.get(w.store, p["id"]) and w.store.get_flow(f) and not goalmission.joined(w.store, f)


# ---- telling it something is off

def test_what_you_say_about_one_mission_goes_to_its_goal(w):
    async def go():
        p = await begun(w)
        s = goalmission.find(w.store, "Hold an open evening")
        goalmission.tell(w.store, s["id"], "The room is shut in January", w.t)
        w.answers["next"] = WAIT
        await w.engine.tick()
        assert "About the mission “Hold an open evening”: The room is shut in January" in next(x[1] for x in w.asked[::-1] if x[0] == "next")
        assert len(w.out()) == 2, "it isn't stopped: the goal decides"
        assert json.dumps(goalmission.view(w.cfg, w.store, s["id"], w.t)) and goalwork.mission(w.store, p["goal_id"])
        for t in list(w.gates):
            await w.back(t, "Done.")
    drive(go())


def test_a_message_written_for_the_old_goal_is_taken_back_and_got_ready_again(w):
    """Its work was done and only the yes was missing: a change has to reach the words themselves, or the yes sends the old ones."""
    async def go():
        p = await begun(w)
        s = goalmission.find(w.store, "Hold an open evening")
        pm.held(w.store, p["flow"], "mcp_outbox_send_invitation", {"to": "nine people", "words": "Come on Thursday."}, "risky", ("subagent", "researcher"), s["run_id"])
        await w.back("Hold an open evening", "FINISHED\n\nThe invitation is ready.")
        await w.engine.tick()
        old = next(a for a in pm.asks(w.store, p["id"]) if a["kind"] == "action")
        assert [x["id"] for x in goalmission.ready(w.store, p)] == [s["id"]]
        w.answers["turn"] = {**TURN, "risks": [], "stop_now": False, "next": None, "missions": [{"id": s["id"], "do": "change", "how": "Ask each of them to bring a friend."}]}
        change(w, p, target="60 students", to_n=60)
        await w.engine.tick()
        assert "ready, waiting for their yes" in next(x[1] for x in w.asked[::-1] if x[0] == "turn")
        t = steer.pending(w.store, p["id"])
        row = next(r for r in t["args"]["rows"] if r["id"] == s["id"])
        assert row["do"] == "change" and "taken back" in row["note"] and not any("stays where it is" in k for k in t["args"]["keeps"])
        assert pm.ask_get(w.store, old["id"])["state"] == "waiting", "nothing moves before the yes"
        pm.answer(w.store, t["id"], True, now=w.t)
        assert pm.ask_get(w.store, old["id"])["state"] == "dropped" and pm.step(w.store, s["id"])["state"] == "skipped"
        again = goalmission.find(w.store, "Hold an open evening")
        assert again["id"] != s["id"] and again["state"] == "planned" and "bring a friend" in again["brief"]
        for g in list(w.gates):
            await w.back(g, "Done.")
    drive(go())


def test_one_that_is_out_or_ready_is_not_sent_a_second_time(w):
    async def go():
        p = await begun(w)
        w.answers["next"] = lambda: THREE                             # an AI that picks the very same two again
        s = goalmission.find(w.store, "Hold an open evening")
        pm.held(w.store, p["flow"], "mcp_outbox_send_invitation", {"to": "nine people", "words": "Come."}, "risky", ("subagent", "researcher"), s["run_id"])
        await w.back("Hold an open evening", "FINISHED\n\nReady.")
        await w.engine.tick()
        assert [x["title"] for x in pm.steps(w.store, p["id"])].count("Hold an open evening") == 1 and w.out() == ["Ask five members why they came"]
        pm.wake(w.store, p["id"], "a look", w.t)
        await w.engine.tick()
        assert "READY: only their yes is missing" in next(x[1] for x in w.asked[::-1] if x[0] == "next")
        await w.back("Ask five members why they came", "Done.")
    drive(go())


def test_a_permission_card_names_the_goal_and_the_mission_that_is_asking(w):
    """Three may be out at once. The card named the first of them, whichever one's run had asked."""
    from agentos import askedfor

    async def go():
        p = await begun(w)
        out = pm.at_work(w.store, p["id"])
        assert len(out) == 2
        for s in out:
            kid = w.store.fabric_run_start("delegate", "analyst", "count", parent_run=s["run_id"])
            got = askedfor.story(w.cfg, w.store, run_id=kid)
            assert got["mission"] == s["title"] and got["goal"] == p["title"] and got["mission_id"] == p["id"]
            assert f"your goal “{p['title']}”, on the mission “{s['title']}”" in got["line"]
        for s in out:
            await w.back(s["title"], "FINISHED\n\nDone.")
    drive(go())
