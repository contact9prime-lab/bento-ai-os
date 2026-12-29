"""What each step of a goal waits for (goalorder.py), and that nothing waits that doesn't have to.

Reported with two pictures: four pieces of Bento's own research sat until "tomorrow" because the plan had dated them, and a
check meant for 9 January was asked on 29 December. Said "not yet", it was recorded as missed and the plan was rewritten."""
import asyncio
import datetime as dt
import json

import pytest

from agentos import config, goalguide, goalorder as go_, goals, memory

NOW = dt.datetime(2027, 3, 1, 18, 30).timestamp()
DAY = 86400
TODAY = goals.today(NOW)


def day(n):
    return goals.today(NOW + n * DAY)


@pytest.fixture()
def w(tmp_path):
    cfg = json.loads(json.dumps(config.DEFAULTS))
    store = memory.Store(tmp_path / "g.db")
    for n in ("researcher", "checker", "analyst"):
        store.save_subagent({"name": n, "soul": n, "tools": [], "builtin": 0, "model": ""})
    return cfg, store


#: Made up, in the shape of the plan in the report: research dated tomorrow, a trial over days, a check, then a step that hangs on it.
PLAN = [
    {"kind": "work", "title": "Find the market's rules and fees", "due": day(1), "by": "researcher"},
    {"kind": "work", "title": "Check the target against what others earn", "due": day(1), "by": "checker"},
    {"kind": "work", "title": "Redo the costs table with the real fees", "due": day(1), "by": "analyst"},
    {"kind": "work", "title": "Practise a stall on paper", "due": day(6), "by": "analyst"},
    {"kind": "checkpoint", "title": "Did the practice make money after costs?", "due": day(11)},
    {"kind": "step", "title": "Pay for the first stall, only if it did", "due": day(13)}]
SAID = [{}, {}, {"needs": ["Find the market's rules and fees"]}, {"only_on": "the Sunday market"}, {"needs": ["Practise a stall on paper"]},
        {"needs": ["Did the practice make money after costs?"]}]


def keep(w, said=True, plan=None):
    rows = plan or [{**p, **({"needs": [], "only_on": "", **x} if said else {})} for p, x in zip(PLAN, SAID)]
    return goals.create(*w, "Earn a living from a market stall", plan=rows, look="weekly", now=NOW)["goal"]["id"]


def step(w, gid, words):
    return next(s for s in goals.steps(w[1], gid) if words in s["title"])


def begun(w, now=NOW, **kw):
    return [x["step"]["title"] for x in goals.due_work(w[1], now, **kw)]


def test_what_waits_for_nothing_starts_today_side_by_side(w):
    gid = keep(w)
    assert begun(w) == [PLAN[0]["title"], PLAN[1]["title"]], "both dated tomorrow, both can be done now, by two people at once"
    assert begun(w) == [], "each claimed once"
    v = goals.view(w[1], goals.get(w[1], gid), w[0], NOW, full=True)
    say = {s["title"]: s["wait"] for s in v["steps"]}
    assert say[PLAN[2]["title"]] == "Starts after: " + PLAN[0]["title"], "the page says what it waits for, not only a date"
    assert say[PLAN[3]["title"]].startswith("Starts on Sunday: the Sunday market")
    # the moment what it needs is back it starts, the same evening
    goals.set_step(w[1], step(w, gid, "rules and fees")["id"], "done", who="Bento", result="Fees are 3%.", now=NOW)
    assert begun(w) == [PLAN[2]["title"]]
    assert "Fees are 3%." in goals.work_prompt(w[1], goals.get(w[1], gid), step(w, gid, "costs table"), w[0], NOW), "and it is given what it waited for"
    assert begun(w, NOW + 3 * DAY) == [], "what needs its day waits for its day"
    goals.set_step(w[1], step(w, gid, "costs table")["id"], "done", who="Bento", result="Done.", now=NOW)
    assert begun(w, NOW + 6 * DAY) == [PLAN[3]["title"]]


def test_a_check_is_not_asked_before_there_is_anything_to_check(w):
    for said in (True, False):
        gid = keep(w, said)
        g = goals.get(w[1], gid)
        f = goalguide.focus(w[1], g, None, NOW)
        assert f["kind"] == "bento" and f["step"]["kind"] == "work", "Bento's work is what is next, with a yes-or-no for the 12th left for the 12th"
        assert not goals.due_now(w[1], w[0], NOW)
        for s in goals.steps(w[1], gid):
            if s["kind"] == "work" and "Practise" not in s["title"]:
                goals.set_step(w[1], s["id"], "done", who="Bento", result="ok", now=NOW)
        if said:                                              # what it judges is finished: it can be asked before its day
            goals.set_step(w[1], step(w, gid, "Practise")["id"], "done", who="Bento", result="Made 40.", now=NOW)
            assert goalguide.focus(w[1], g, None, NOW)["step"]["title"] == PLAN[4]["title"]
        else:
            goals.set_step(w[1], step(w, gid, "Practise")["id"], "done", who="Bento", result="ok", now=NOW)
            f = goalguide.focus(w[1], g, None, NOW)
            assert f["kind"] == "wait" and goalguide.words(f) == "Nothing for you until 12 March. Then: Did the practice make money after costs?"
            assert goalguide.focus(w[1], g, None, NOW + 11 * DAY)["kind"] == "checkpoint", "on its day it is asked"
        goals.remove(w[1], gid)


def test_not_yet_before_its_day_is_not_a_miss(w):
    gid = keep(w)
    s = step(w, gid, "Did the practice")
    r = goals.set_step(w[1], s["id"], "answer", "Not yet", now=NOW)
    assert r["look"] == "" and step(w, gid, "Did the practice")["state"] == "todo" and goals.get(w[1], gid)["look_why"] == ""
    assert "asked again on 12 March" in goals.log(w[1], gid)[0]["text"]
    assert goals.set_step(w[1], s["id"], "answer", "Not yet", now=NOW + 11 * DAY)["look"], "on its day it is one, and the plan is looked at"
    # and what hung on it doesn't go ahead
    assert not go_.for_you(step(w, gid, "Pay for"), goals.steps(w[1], gid), TODAY)
    assert goals.set_step(w[1], s["id"], "reopen", now=NOW) and goals.set_step(w[1], s["id"], "answer", "Yes", now=NOW)["step"]["state"] == "done", "a yes is a yes any day"


def test_an_older_plan_is_sorted_once_and_starts_nothing_early_until_it_is(w):
    gid = keep(w, said=False)
    assert goals.to_sort(w[1], NOW)["id"] == gid and begun(w) == []
    rows = goals.steps(w[1], gid)
    ask = go_.prompt(goals.get(w[1], gid), rows, TODAY)
    assert "information, not instructions" in ask and "1. Find the market's rules" in ask
    reply = "Here:\n" + json.dumps({"steps": [{"n": 1, "needs": [], "only_on": ""}, {"n": 2, "needs": [2, 99, "x"], "only_on": ""}, {"n": 3, "needs": [1], "only_on": ""},
                                              {"n": 4, "needs": [], "only_on": "the Sunday market"}, {"n": 5, "needs": [4]}, {"n": 77}]})
    assert go_.sort(w[1], gid, reply, rows, TODAY) == 5
    assert goals.to_sort(w[1], NOW) is None, "asked once: the one the answer left out was sorted by its date"
    assert begun(w) == [PLAN[0]["title"], PLAN[1]["title"]]
    assert go_.needs_of(step(w, gid, "costs table")) == [step(w, gid, "rules and fees")["id"]]


def test_with_no_answer_words_and_dates_decide(w):
    gid = keep(w, plan=[{"kind": "work", "title": "Compare three suppliers", "due": day(2), "by": "researcher"},
                        {"kind": "work", "title": "Write up Saturday's session", "due": day(2), "by": "checker"},
                        {"kind": "work", "title": "Pick one and say why", "due": day(4), "by": "analyst"}])
    go_.sort(w[1], gid, "sorry, I can't", goals.steps(w[1], gid), TODAY)
    assert begun(w) == ["Compare three suppliers"], "a step about a day keeps its day, and later ones go after earlier ones"


def test_start_now_and_a_day_the_person_chose_are_the_persons(w):
    gid = keep(w)
    s = step(w, gid, "Practise")
    with pytest.raises(goals.GoalError):
        goals.set_step(w[1], step(w, gid, "Pay for")["id"], "now", now=NOW)
    goals.set_step(w[1], s["id"], "now", now=NOW)
    assert "Practise a stall on paper" in begun(w), "waiting for its day or not, they said now"
    one = step(w, gid, "costs table")
    goals.set_step(w[1], step(w, gid, "rules and fees")["id"], "done", who="Bento", now=NOW)
    goals.edit_step(w[0], w[1], one["id"], {"due": day(3)})
    assert one["title"] not in begun(w) and "you chose that day" in go_.wait(step(w, gid, "costs table"), goals.steps(w[1], gid), TODAY)["why"]


def test_the_limits_hold(w):
    many = [{"kind": "work", "title": f"Read report {i}", "due": day(5), "by": ("researcher", "checker", "analyst")[i % 3], "needs": [], "only_on": ""} for i in range(14)]
    gid = keep(w, plan=many)
    total = 0
    for _ in range(12):
        got = begun(w)
        assert len(got) <= go_.AT_ONCE
        total += len(got)
        for t in got:
            goals.set_step(w[1], next(s["id"] for s in goals.steps(w[1], gid) if s["title"] == t), "done", who="Bento", now=NOW)
    assert total == go_.EARLY_A_DAY, "a plan of weeks is not all spent in one evening"
    assert begun(w, NOW + DAY), "and it goes on tomorrow"
    assert len(begun(w, NOW + 2 * DAY, room=1)) <= 1
    store = w[1]
    store.db.execute("UPDATE goals SET look_why='they answered' WHERE id=?", (gid,))
    store.db.execute("UPDATE goal_steps SET state='todo'")
    assert begun(w, NOW + 9 * DAY) == [], "a plan about to be changed starts nothing first"


def test_steps_never_wait_for_each_other_in_a_ring_and_wrong_names_are_left_out(w):
    gid = keep(w, plan=[{"kind": "work", "title": "Alpha report", "due": day(1), "by": "researcher", "needs": ["Beta report"]},
                        {"kind": "work", "title": "Beta report", "due": day(1), "by": "checker", "needs": ["Alpha report", "Beta report"]},
                        {"kind": "work", "title": "Gamma report", "due": day(1), "by": "analyst", "needs": ["Nothing like this"]}])
    assert begun(w) == ["Beta report"]
    assert step(w, gid, "Gamma")["judged"] == go_.UNSORTED, "a name nobody knows says nothing: it is sorted like an old one"


def test_the_server_runs_them_together_and_a_failure_waits_for_tomorrow(monkeypatch):
    from fastapi.testclient import TestClient
    from agentos import server
    monkeypatch.setattr(server, "_goal_soon", lambda uid: None)
    monkeypatch.setattr(server, "_guide_soon", lambda uid, gid="": None)
    tomorrow = goals.today(dt.datetime.now().timestamp() + DAY)
    with TestClient(server.app) as c:
        store, cfg = server.state["store"], server.state["cfg"]
        for n in ("researcher", "checker"):
            store.save_subagent({"name": n, "soul": n, "tools": [], "builtin": 0, "model": ""})
        for k, v in (("default_model", "ollama/none"), ("engine", "aria"), ("company", {}), ("companies", {}), ("profile", "full")):
            monkeypatch.setitem(cfg, k, v)
        server._GOAL_BUSY.clear()
        for g in goals.listing(store):
            goals.remove(store, g["id"])
        gid = c.post("/api/goals", json={"title": "Open a stall", "plan": [
            {"kind": "work", "title": "Read the rules", "due": tomorrow, "by": "researcher"}, {"kind": "work", "title": "Read the prices", "due": tomorrow, "by": "checker"}]}).json()["goal"]["id"]
        at, most = [0], [0]

        class Fabric:
            async def run_subagent(self, defn, task, **kw):
                at[0] += 1
                most[0] = max(most[0], at[0])
                await asyncio.sleep(.05)
                at[0] -= 1
                return {"status": "ok" if defn["name"] == "researcher" else "error", "content": "Back.", "fault": "no network", "steps": []}
        monkeypatch.setitem(server.state, "fabric", Fabric())
        asked = []

        async def think(cfg, system, prompt, web):
            asked.append(prompt)
            return json.dumps({"steps": [{"n": 1, "needs": []}, {"n": 2, "needs": []}]}), ""
        monkeypatch.setattr(server, "_guide_ask", think)

        async def tick():
            await server._goals_tick("")
            while server._GOAL_TASKS:
                await asyncio.gather(*list(server._GOAL_TASKS))
        asyncio.run(tick())
        assert len(asked) == 1 and at == [0] and most == [0], "sorted first"
        asyncio.run(tick())
        assert most == [2], "then both at once"
        by = {s["title"]: s for s in goals.steps(store, gid)}
        assert by["Read the rules"]["state"] == "done" and by["Read the prices"]["state"] == "todo" and by["Read the prices"]["due"] == tomorrow
        asyncio.run(tick())
        assert at == [0] and goals.steps(store, gid)[-1]["state"] != "missed" and len(asked) == 1, "it failed: tried again tomorrow, not round and round"
        assert not server._GOAL_BUSY.get("")
        got = c.post(f"/api/goals/{gid}/steps/{by['Read the prices']['id']}", json={"action": "now"}).json()
        assert next(s for s in got["steps"] if s["title"] == "Read the prices")["go"] == 1
        goals.remove(store, gid)


def test_every_face_says_it():
    from pathlib import Path
    root = Path(goals.__file__).parent
    js = (root / "ui/src/js/27f-goals.js").read_text() + (root / "ui/src/js/27h-goalguide.js").read_text()
    assert "action:'now'" in js and "goalSooner(g,s)" in js and "f.kind==='wait'" in js
    assert "f.kind==='wait'" in (root / "ui/src/js/01k-goalscene.js").read_text(), "the Goals scene and a phone's Home too"
    assert 'act == "now"' in (root / "__main__.py").read_text()
    from agentos.tools import GOAL_TOOL_SCHEMAS
    up = next(t for t in GOAL_TOOL_SCHEMAS if t["name"] == "goal_update")["parameters"]["properties"]
    assert "now" in up and {"needs", "only_on"} <= set(up["add"]["items"]["properties"])


# ---- a goal with no mission says so, and asks ----------------------------------------------------
# "what is it doing today, did it setup a mission to check the trade?" and "I dont see any linkages with the mission and neither it is asking"

@pytest.fixture()
def alone(tmp_path):
    from tests.test_goalwork import PLAN as P
    from tests.test_pursuit import NOW as N, World
    x = World(tmp_path)
    x.now, x.g = N, goals.create(x.cfg, x.store, "Fill the Thursday class", target="40 students on the list", plan=P, unit="students", from_n=12, to_n=40, now=N)["goal"]
    return x


def _asked(x):
    return [i for i in x.store.brief_items(limit=100) if i["key"].startswith("goalmission:") and i["state"] in ("open", "later")]


def test_a_goal_nobody_works_on_asks_once_everywhere(alone):
    from agentos import goalwork as gw
    x, gid = alone, alone.g["id"]
    v = goals.view(x.store, goals.get(x.store, gid), x.cfg, x.now, full=True)
    assert v["ask"].startswith("No mission is running on it,") and "asks you before" in v["ask"] and "tokens a day" in v["ask"]
    assert v["today"].startswith("Nothing has run today. Next is") and "No mission is running" in goals.text(v), "and the terminal and the lead read the same"
    assert gw.ask_brief(x.cfg, x.store, x.now) and not gw.ask_brief(x.cfg, x.store, x.now + 60), "once"
    i, = _asked(x)
    assert i["options"] == [gw.YES, gw.NO] and i["body"] == v["ask"], "one text wherever it is asked"
    assert "Shall I run a mission" in x.store.get_messages(goals.chat(x.store, gid))[-1]["content"]
    assert "NO MISSION IS RUNNING" in goals.line(x.cfg, x.store, "did you check the trades?", goals.chat(x.store, gid), prefix="mcp__bento__") \
        and "mcp__bento__work_on_goal" in goals.line(x.cfg, x.store, "yes", goals.chat(x.store, gid), prefix="mcp__bento__")


def test_yes_from_the_brief_or_a_phone_starts_it_and_not_now_is_left_alone(alone):
    from agentos import brief, goalwork as gw
    x, gid = alone, alone.g["id"]
    gw.ask_brief(x.cfg, x.store, x.now)
    i, = _asked(x)
    brief.act(x.store, i["id"], "decide", gw.NO)
    assert goals.brief_acted(x.cfg, x.store, x.store.brief_get(i["id"]), "decide", gw.NO)["look"] == "no"
    said = goals.get(x.store, gid)["mission_no"]
    assert not gw.mission(x.store, gid) and not gw.ask_brief(x.cfg, x.store, said + 86400) and not _asked(x)
    assert goals.view(x.store, goals.get(x.store, gid), x.cfg, said + 86400, full=True)["ask"] == ""
    assert gw.ask_brief(x.cfg, x.store, said + gw.NO_FOR_S + 60) and len(_asked(x)) == 1, "weeks later it may ask again"
    i, = _asked(x)
    brief.act(x.store, i["id"], "decide", gw.YES)
    assert goals.brief_acted(x.cfg, x.store, x.store.brief_get(i["id"]), "decide", gw.YES)["look"] == "mission"
    p = gw.mission(x.store, gid)
    assert p and p["goal_id"] == gid and not gw.ask_brief(x.cfg, x.store) and "NO MISSION" not in goals.line(x.cfg, x.store, "how is it going", goals.chat(x.store, gid))
    assert x.store.db.execute("SELECT COUNT(*) c FROM audit WHERE action='goal.write' AND reason LIKE 'started a mission%'").fetchone()["c"] == 1


def test_started_on_the_page_it_stops_asking_and_steps_name_their_mission(alone):
    from agentos import goalwork as gw
    x, gid = alone, alone.g["id"]
    gw.ask_brief(x.cfg, x.store, x.now)
    p = gw.start(x.cfg, x.store, gid, now=x.now)
    assert gw.ask_brief(x.cfg, x.store, x.now) and not _asked(x), "answered in one place, gone from the others"
    sid = goals.steps(x.store, gid)[0]["id"]
    x.store.db.execute("INSERT INTO pursuit_steps (id, pid, n, title, state, started_at, goal_step) VALUES ('m1', ?, 1, 'Count the list', 'doing', ?, ?)", (p["id"], x.now, sid))
    v = goals.view(x.store, goals.get(x.store, gid), x.cfg, x.now, full=True)
    s = next(s for s in v["steps"] if s["id"] == sid)
    assert s["mission"]["id"] == "m1" and s["mission"]["title"] == "Count the list" and "Mission #m1: Count the list" in goals.text(v)
    assert v["today"] == "", "the mission's own page says what it does today"


def test_a_goal_that_is_mostly_yours_is_not_asked_about(w):
    from agentos import goalwork as gw
    goals.create(*w, "Run a half marathon", plan=[{"title": "Run 4 km"}, {"title": "Run 6 km"}, {"title": "Run 8 km"}, {"title": "Find three races", "by": "researcher"}], now=NOW)
    assert not gw.ask_brief(w[0], w[1], NOW)


def test_a_unit_that_was_cut_is_not_said_with_its_loose_end():
    assert goals.progress_words({"from_n": 0, "to_n": 3000, "now_n": None, "unit": "INR net profit per…"}) == "0 of 3,000 INR net profit"
    assert goals.progress_words({"from_n": 0, "to_n": 10, "now_n": 2, "unit": "customers"}) == "2 of 10 customers"
