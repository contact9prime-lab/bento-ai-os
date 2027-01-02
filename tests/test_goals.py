"""Goals: what the person wants to reach, by when, and what happens next.

Asked for after a walk with one goal: Bento made an excellent plan, kept it in five places, and on
the morning of its first step every screen said nothing was waiting. "Build Goals. Goals must be
updated from time to time, there can be goals added to it, and goals must be tied to the lead
agent, which can decide the company and agents automatically."
"""
import asyncio
import datetime as dt
import json
import sys
import time
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from agentos import approvalcard, brief, chatmade, dispatch, executors, goals, policy  # noqa: E402
from agentos.agent import Agent  # noqa: E402
from agentos.memory import Store  # noqa: E402
from agentos.policy import MAIN  # noqa: E402
from agentos.tools import TOOL_SCHEMAS, Toolbox  # noqa: E402

NOW = dt.datetime(2026, 12, 22, 9, 0).timestamp()          # a Tuesday
DAY = 86400
PLAN = [
    {"title": "Run 4 km, easy", "due": "2026-12-24", "detail": "Slow enough to talk"},
    {"title": "Run 6 km", "due": "2026-12-27"},
    {"title": "Find three races on 14 March", "by": "researcher", "due": "2026-12-23"},
    {"kind": "checkpoint", "title": "Can you run 11 km comfortably?", "due": "2027-01-31"},
    {"kind": "question", "title": "Any injury to plan around?"},
]


@pytest.fixture()
def w(tmp_path):
    cfg = {"workspace": str(tmp_path), "autonomy": "balanced", "agent_name": "Bento", "sandbox": {"enabled": False}}
    store = Store(str(tmp_path / "a.db"))
    store.save_subagent({"name": "researcher", "soul": "Finds things out on the web and compares them.",
                         "tools": ["fetch_url"], "builtin": 0, "model": ""})
    return cfg, store


def _keep(w, plan=PLAN, **kw):
    kw = {"target": "21.1 km", "due": "2027-03-14", "start": "5 km", "now": NOW, **kw}
    return goals.create(*w, kw.pop("title", "Run a half marathon"), plan=plan, **kw)


def _step(store, gid, title):
    return next(s for s in goals.steps(store, gid) if title in s["title"])


def _brief(store):
    return {i["key"].split(":")[0] + ":" + i["title"]: i for i in store.brief_items(limit=100)}


# ---- a plan is read field by field -------------------------------------------------------------

def test_a_plan_is_a_closed_set_and_what_is_dropped_is_named(w):
    rows, dropped = goals.clean_plan([
        "Stretch", {"title": "Ask Nora", "by": "you"}, {"title": "Write the plan", "by": "lead"},
        {"title": "Weird", "kind": "party", "due": "next week"}, {"detail": "no title"}, 7,
        {"title": "x\x1b]0;evil\x07y"}])
    assert [r["kind"] for r in rows] == ["step", "step", "work", "step", "step"]
    said = " ".join(dropped)
    assert "no kind 'party'" in said and "'next week' isn't a date" in said and "no title" in said and "not a step" in said
    assert "\x1b" not in rows[-1]["title"] and "\x07" not in rows[-1]["title"]
    got = _keep(w, plan=[{"title": f"s{i}"} for i in range(200)])
    assert len(goals.steps(w[1], got["goal"]["id"])) == goals.MAX_STEPS and "is the most" in " ".join(got["dropped"])


def test_a_goal_needs_a_name_a_real_date_and_is_kept_once(w):
    with pytest.raises(goals.GoalError):
        goals.create(*w, "  ")
    with pytest.raises(goals.GoalError, match="isn't a date"):
        goals.create(*w, "Learn Spanish", due="summer")
    _keep(w)
    with pytest.raises(goals.GoalError, match="already one of your goals"):
        _keep(w, title="run a half marathon")


# ---- the Brief is how a step reaches the person -------------------------------------------------

def test_todays_step_is_in_the_brief_and_one_tap_there_records_it(w):
    cfg, store = w
    gid = _keep(w)["goal"]["id"]
    goals.file_due(store, NOW)                       # Tuesday: only the question, nothing is due
    assert set(_brief(store)) == {"goalq:Any injury to plan around?"}
    assert goals.next_up(goals.steps(store, gid), NOW)["title"] == "Run 4 km, easy"
    thu = NOW + 2 * DAY
    assert goals.file_due(store, thu) == 1 and goals.file_due(store, thu) == 0      # filed once
    item = _brief(store)["goal:Run 4 km, easy"]
    assert item["kind"] == "needs_you" and "80 days to go" in item["body"] and "Run a half marathon" in item["body"]
    # a phone gets it with the buttons the Brief already has
    rows = brief.telegram_rows(store.brief_items())
    assert any(b["callback_data"] == f"br:{item['id']}:done" for r in rows for b in r)
    brief.act(store, item["id"], "done")
    goals.brief_acted(cfg, store, store.brief_get(item["id"]), "done")
    s = _step(store, gid, "4 km")
    assert s["state"] == "done"
    assert goals.next_up(goals.steps(store, gid), thu)["title"] == "Run 6 km"
    assert goals.file_due(store, thu) == 0


def test_not_today_moves_it_a_day_and_it_comes_back_tomorrow(w):
    cfg, store = w
    gid = _keep(w)["goal"]["id"]
    thu = NOW + 2 * DAY
    goals.file_due(store, thu)
    s = _step(store, gid, "4 km")
    goals.set_step(store, s["id"], "move", due="2026-12-25", now=thu)
    assert _brief(store)["goal:Run 4 km, easy"]["state"] == "done"          # gone from today
    goals.file_due(store, thu + DAY)
    assert _brief(store)["goal:Run 4 km, easy"]["state"] == "open"          # and there on the day it moved to
    assert _step(store, gid, "4 km")["moved"] == 1


def test_done_on_the_goal_page_leaves_the_brief_too(w):
    cfg, store = w
    gid = _keep(w)["goal"]["id"]
    goals.file_due(store, NOW + 2 * DAY)
    goals.set_step(store, _step(store, gid, "4 km")["id"], "done", "4 km, felt fine")
    assert _brief(store)["goal:Run 4 km, easy"]["state"] == "done"
    assert any("felt fine" in r["text"] for r in goals.log(store, gid))
    # and deleting the goal takes what it filed with it
    goals.remove(store, gid)
    assert not [i for i in store.brief_items(open_only=True) if i["state"] in ("open", "later")]


def test_a_checkpoint_is_yes_or_not_yet_and_not_yet_asks_for_a_new_plan(w):
    cfg, store = w
    gid = _keep(w)["goal"]["id"]
    late = dt.datetime(2027, 1, 31, 9).timestamp()
    for s in goals.steps(store, gid):
        if s["kind"] == "step":
            goals.set_step(store, s["id"], "done", now=late)
    goals.file_due(store, late)
    item = _brief(store)["goal:Can you run 11 km comfortably?"]
    store.db.execute("UPDATE goal_steps SET due=? WHERE id=?", (goals.today(), item["source"]["ref"]))      # the answer below is given on its day
    assert item["kind"] == "decide" and item["options"] == ["Yes", "Not yet"]
    brief.act(store, item["id"], "decide", "Not yet")
    hit = goals.brief_acted(cfg, store, store.brief_get(item["id"]), "decide", "Not yet")
    assert hit["look"] and _step(store, gid, "11 km")["state"] == "missed"
    got = goals.due_reviews(store, late)
    assert [g["goal"]["id"] for g in got] == [gid] and "wasn't reached" in got[0]["why"]
    assert goals.due_reviews(store, late) == []                              # claimed: once


def test_a_question_waits_until_it_is_answered_and_the_answer_reaches_the_plan(w):
    cfg, store = w
    gid = _keep(w)["goal"]["id"]
    goals.file_due(store, NOW)
    goals.file_due(store, NOW + 5 * DAY)
    q = _step(store, gid, "injury")
    assert _brief(store)["goalq:Any injury to plan around?"]["state"] == "open"
    assert brief.expects(_brief(store)["goalq:Any injury to plan around?"])
    with pytest.raises(goals.GoalError):
        goals.set_step(store, q["id"], "answer", "")
    assert "left knee" in goals.set_step(store, q["id"], "answer", "My left knee, sometimes")["look"]
    v = goals.view(store, goals.get(store, gid), cfg, NOW, full=True)
    assert not v["questions"] and "left knee" in goals.text(v)
    work = _step(store, gid, "three races")
    assert "left knee" in goals.work_prompt(store, goals.get(store, gid), work, cfg, NOW)


def test_the_date_passing_asks_whether_they_got_there(w):
    cfg, store = w
    gid = _keep(w)["goal"]["id"]
    after = dt.datetime(2027, 3, 15, 9).timestamp()
    goals.file_due(store, after)
    item = next(i for i in store.brief_items(limit=100) if i["key"].startswith("goaldate:"))
    assert goals.standing(goals.get(store, gid), goals.steps(store, gid), after)["state"] == "date"
    goals.brief_acted(cfg, store, item, "decide", "Yes, I did")
    assert goals.get(store, gid)["state"] == "reached"


# ---- how it is going is arithmetic, and nobody is blamed ------------------------------------------

def test_standing_is_counted_from_the_rows(w):
    cfg, store = w
    gid = _keep(w)["goal"]["id"]

    def st(now):
        return goals.standing(goals.get(store, gid), goals.steps(store, gid), now)
    assert st(NOW)["state"] == "new" and st(NOW)["days_left"] == 82
    goals.set_step(store, _step(store, gid, "4 km")["id"], "done", now=NOW)
    assert st(NOW)["state"] == "on"
    goals.add_steps(cfg, store, gid, [{"title": "Run 5 km", "due": "2026-12-26"}], now=NOW)
    assert st(NOW + 5 * DAY)["state"] == "on"                                # one a day late is nothing
    assert st(NOW + 8 * DAY)["state"] == "slipping"                          # two of them, two days on
    due = goals.due_reviews(store, NOW + 8 * DAY)
    assert due and "slipped" in due[0]["why"]
    words = json.dumps(goals.view(store, goals.get(store, gid), cfg, NOW + 8 * DAY, full=True)).lower()
    for w_ in ("streak", "missed 2", "you failed", "behind schedule", "overdue"):
        assert w_ not in words


def test_a_goal_that_counts_shows_the_number(w):
    cfg, store = w
    gid = goals.create(*w, "Get ten customers", unit="customers", from_n=2, to_n=10, company="none", now=NOW)["goal"]["id"]
    g = goals.set_progress(store, gid, 4, "two from the fair")
    v = goals.view(store, g, cfg, NOW)
    assert v["progress_words"] == "4 of 10 customers" and v["standing"]["progress"] == 0.4
    with pytest.raises(goals.GoalError):
        goals.set_progress(store, gid, "lots")


def test_it_is_looked_at_every_week_and_never_more_than_once(w):
    cfg, store = w
    gid = _keep(w, plan=[{"title": "Think", "due": "2027-02-01"}])["goal"]["id"]
    assert goals.due_reviews(store, NOW + 3600) == []
    sunday = dt.datetime(2026, 12, 27, 18, 5).timestamp()
    assert goals.due_reviews(store, sunday - 600) == []
    assert [x["why"] for x in goals.due_reviews(store, sunday)] == ["the regular look"]
    assert goals.due_reviews(store, sunday + 3600) == []
    assert goals.due_reviews(store, sunday + 7 * DAY)
    goals.edit(*w, gid, {"look": "off"})
    assert goals.due_reviews(store, sunday + 21 * DAY) == []
    assert "doesn't look" in goals.look_words(goals.get(store, gid))


def test_a_look_is_told_the_finish_is_the_persons(w):
    cfg, store = w
    g = _keep(w)["goal"]
    p = goals.review_prompt(store, g, cfg, "the regular look", NOW, prefix="mcp__bento__")
    assert "mcp__bento__goal_update" in p and g["id"] in p and "never change them" in p and "with no blame" in p


# ---- the lead chooses the company and the people --------------------------------------------------

def _companies(tmp_path):
    from agentos import company as cm, industries
    store = Store(str(tmp_path / "c.db"))
    cfg = {"agent_name": "Bento", "workspace": str(tmp_path)}
    cfg.update({"company": {"name": "Harbour Bakes", "about": "A bakery that sells sourdough bread to cafes", "id": "harbour"}})
    from agentos import companypack
    companypack.install(cfg, store, industries.package("saas"))
    return cfg, store, cm


def test_a_goal_goes_to_the_company_whose_words_fit_and_a_personal_one_to_none(tmp_path):
    cfg, store, cm = _companies(tmp_path)
    names = {c["name"]: c["id"] for c in cm.companies(cfg)}
    assert goals.company_for(cfg, store, "Sell sourdough bread to ten more cafes")["name"] == "Harbour Bakes"
    assert goals.company_for(cfg, store, "Run a half marathon") is None
    assert goals.company_for(cfg, store, "anything", "harbour bakes")["id"] == names["Harbour Bakes"]
    got = goals.create(cfg, store, "Sell sourdough bread to ten more cafes")
    assert got["company"] == "Harbour Bakes"
    assert goals.create(cfg, store, "Sell sourdough bread at home", company="none")["company"] == ""


def test_bentos_steps_go_to_the_department_that_fits_or_the_lead(tmp_path):
    cfg, store, cm = _companies(tmp_path)
    saas = next(c for c in cm.companies(cfg) if c["name"] != "Harbour Bakes")
    depts = {d["name"] for d in cm.departments_of(cfg, store, saas["id"]) if d["members"]}
    dept = sorted(depts)[0]
    got = goals.create(cfg, store, "Launch dark mode", company=saas["name"], plan=[
        {"title": f"The {dept} part", "by": dept}, {"title": "Something else", "by": "nobody-here"},
        {"title": "Draft a short launch post for our new dark mode feature", "kind": "work"}])
    rows = goals.steps(store, got["goal"]["id"])
    assert rows[0]["owner"] == f"department:{dept}"
    assert "nobody here is called nobody-here" in " ".join(got["dropped"])
    # with no name on it, dispatch ranks the company's own departments
    assert rows[2]["owner"].startswith("department:") and rows[2]["owner"].split(":")[1] in depts
    # moving the goal out of the company takes the work off its departments
    goals.edit(cfg, store, got["goal"]["id"], {"company": "none"})
    assert not any(s["owner"].startswith("department:") for s in goals.steps(store, got["goal"]["id"]))


def test_bentos_own_step_starts_on_its_day_when_nobody_said_what_it_waits_for_and_once(w):
    cfg, store = w
    gid = _keep(w)["goal"]["id"]
    assert _step(store, gid, "three races")["owner"] == "agent:researcher"
    assert goals.due_work(store, NOW) == []
    got = goals.due_work(store, NOW + DAY)
    assert [x["step"]["title"] for x in got] == ["Find three races on 14 March"]
    assert goals.due_work(store, NOW + DAY) == []                            # claimed
    assert goals.unstick(store) == 1 and goals.due_work(store, NOW + DAY)    # a stop in the middle: again
    # the person's own steps are never Bento's to do
    assert all(x["step"]["kind"] == "work" for x in goals.due_work(store, NOW + 60 * DAY))


# ---- the lead: it keeps the goal, and hears it when it matters --------------------------------------

def test_it_knows_a_goal_from_a_job(w):
    for t in ("I want to run a half marathon on 14 March. I can run 5 km today. Get me there.",
              "Help me lose 5 kg by June", "We need to reach 100 customers by the end of the year",
              "Set me a goal: finish my thesis by May", "I want to learn Spanish in 6 months",
              "my goal is to save 10,000 before next summer"):
        assert goals.looks_like_goal(t), t
    for t in ("I want to see the logs", "Find me a flight to Paris by 6 pm", "What's on today?", "Write a launch post",
              "Every Monday send me the numbers", "Fix the login bug before the demo", "Help me write an email",
              "Remind me on 3 March to call Bo", "Who won the match on 14 March?"):
        assert not goals.looks_like_goal(t), t


def test_the_lead_is_told_to_keep_it_and_not_to_scatter_it(w):
    cfg, store = w
    said = goals.line(cfg, store, "I want to run a half marathon in March, help me get there", prefix="mcp__bento__")
    assert "mcp__bento__goal_save" in said and "Do not make a schedule" in said
    assert goals.line(cfg, store, "hello") == ""
    _keep(w)
    # what they did, in any chat, brings the plan with its ids
    said = goals.line(cfg, store, "I ran 4 km today, easy one")
    assert "goal_update" in said and "#" + _step(store, goals.listing(store)[0]["id"], "4 km")["id"] in said
    # anything else: one line, so it can speak of it
    said = goals.line(cfg, store, "What's the weather?")
    assert "Run a half marathon" in said and len(said) < 600


def test_both_leads_hear_it_before_who_does_the_work(w, tmp_path):
    cfg, store = w
    tb = Toolbox(cfg, store)

    async def emit(_ev):
        pass
    text = "I want to run a half marathon by March. Get me there."
    a = Agent(cfg, tb, "", emit, None, conversation_id="c1", surface="gui")
    a._task_text = text
    a._route(text)
    sysp = asyncio.run(a._system(text))
    assert "THIS IS A GOAL" in sysp and sysp.index("THIS IS A GOAL") < sysp.index("YOU LEAD A TEAM")
    assert {"goal_save", "goal_update"} <= {t["name"] for t in a._tools()} | a._pinned_tools
    env = executors.Envelope(workspace=str(tmp_path), tools=executors.CHAT_TOOLS)
    tok = executors.open_team_door(env, cfg, tb, store, emit, None, conversation_id="c2", surface="gui", text=text)
    from agentos import mcpbridge
    mcpbridge.close_session(tok)
    assert "THIS IS A GOAL" in env.context and "mcp__bento__goal_save" in env.context
    assert env.context.index("THIS IS A GOAL") < env.context.index("FINISH THE JOB")
    dispatch._WATCH.clear()


def test_a_goal_never_loses_the_lead_its_tools_or_builds_a_specialist(tmp_path):
    cfg, store, cm = _companies(tmp_path)
    d = dispatch.decide(cfg, store, "We want to reach 100 customers for our new feature by June")
    assert d["shape"] == "goal" and not dispatch.firm(d) and "create_subagent" not in dispatch.line(d)
    assert "goal_save" in dispatch.offer({**d, "kind": "work"})


def test_the_tools_keep_change_and_read_it(w):
    cfg, store = w
    tb = Toolbox(cfg, store)
    out = asyncio.run(tb.execute("goal_save", {"title": "Run a half marathon", "due": "2027-03-14", "steps": PLAN, "_conv": "c9"}))
    assert "Kept “Run a half marathon”" in out and "@researcher" in out and "don't set a schedule" in out
    g = goals.listing(store)[0]
    assert g["conversation_id"] == "c9"
    out = asyncio.run(tb.execute("goal_update", {"goal": "half marathon", "done": [{"step": "Run 4 km, easy", "note": "felt fine"}],
                                                 "move": [{"step": "Run 6 km", "due": "2026-12-28"}, {"step": "nonsense"}],
                                                 "add": [{"title": "Buy shoes", "due": "2026-12-26"}], "ask": "Which shoes do you have?"}))
    assert "done: “Run 4 km, easy”" in out and "added 1 step" in out and "no step like “nonsense”" in out
    assert _step(store, g["id"], "6 km")["due"] == "2026-12-28" and _step(store, g["id"], "shoes do you")["kind"] == "question"
    assert "felt fine" in asyncio.run(tb.execute("goal_status", {"goal": "half marathon"}))
    assert asyncio.run(tb.execute("goal_update", {"goal": "write a novel", "note": "x"})).startswith("[error] which goal?")
    # a second goal kept in the same chat gets a chat of its own
    asyncio.run(tb.execute("goal_save", {"title": "Learn Spanish", "steps": [], "_conv": "c9"}))
    assert goals.find(store, "Learn Spanish")["conversation_id"] == ""


def test_only_the_persons_own_agent_keeps_goals_and_a_plan_bento_works_on_is_shown_first(w):
    cfg, store = w
    names = {t["name"] for t in TOOL_SCHEMAS}
    assert set(goals.TOOLS) <= names and set(goals.TOOLS) <= set(executors.DOOR_TOOLS)
    tb = Toolbox(cfg, store)
    assert tb.risk_of("goal_save", {"title": "x", "steps": [{"title": "Run"}]})[0] == "safe"
    risk, why = tb.risk_of("goal_save", {"title": "x", "steps": PLAN})
    assert risk == "risky" and "1 of its steps itself" in why
    card = approvalcard.body("goal_save", {"title": "Run a half marathon", "steps": PLAN})
    assert "Bento does these" in card and "Find three races" in card and "You do these" in card
    assert policy.action_of("goal_save", {"title": "Run"}) == ("goal.write", "goal:run")
    for kind in ("app", "subagent", "workflow", "flow", "peer", "team", "pool"):
        assert ("goal.write", "*") in policy.BUILTIN_DENY[kind], kind
    # what a page said can't be written into a plan without a person seeing it
    assert {"goal_save", "goal_update"} <= policy.TAINT_WATCH
    pdp = policy.PDP(cfg, store)
    assert pdp.decide(MAIN, "goal.write", "goal:run", {"surface": "gui", "risk": "safe"}).effect == "allow"


def test_the_answer_ends_with_a_door_to_the_goal(w):
    cfg, store = w
    cid = store.create_conversation("x")
    t0 = time.time() - 1
    g = _keep(w, conversation_id=cid, now=time.time())["goal"]
    store.audit_add(principal_kind="user", principal_id="", surface="gui", action="goal.write", resource="goal:run a half marathon",
                    effect="allow", conversation_id=cid)
    got = chatmade.made(store, cid, t0)
    assert got == [{"kind": "goal", "id": g["id"], "name": g["title"], "new": True}]
    row = chatmade.state(store, got, [])[0]
    assert row["next"] and not row["waiting"]
    assert "goal: Run a half marathon" in chatmade.words([row])


# ---- a plan from a sentence ------------------------------------------------------------------------

def test_a_draft_is_read_strictly_and_shows_what_keeping_it_makes(w):
    cfg, store = w
    p = goals.draft_prompt(cfg, store, "run a half marathon", "5 km", "2027-03-14", NOW)
    assert "Today is 2026-12-22 (Tuesday)" in p and "agent researcher" in p and "never put on the person what an agent could do" in p
    assert goals.read_draft("I can't help with that") is None and goals.read_draft('{"steps": []}') is None
    d = goals.read_draft('Sure!\n```json\n' + json.dumps({"title": "Run a half marathon", "due": "2027-03-14", "company": "Nope", "steps": PLAN}) + "\n```", NOW)
    v = goals.preview(cfg, store, d, NOW)
    kept = goals.create(cfg, store, v["title"], due=v["due"], plan=v["plan"], company=v["company"], now=NOW)
    assert [(s["title"], s["owner"]) for s in sorted(goals.steps(store, kept["goal"]["id"]), key=lambda s: s["pos"])] \
        == [(s["title"], s["owner"]) for s in v["plan"]]
    # with no brain, their own words are the goal, and nothing is made up
    f = goals.from_words("I want to finish my thesis. It's about bees.", due="2027-05-01")
    assert f["title"] == "Finish my thesis" and f["plan"] == [] and f["due"] == "2027-05-01"


# ---- the server, end to end ------------------------------------------------------------------------

@pytest.fixture()
def app(monkeypatch):
    from fastapi.testclient import TestClient
    from agentos import server
    monkeypatch.setattr(server, "_goal_soon", lambda uid: None)          # each test runs the tick itself
    with TestClient(server.app) as c:
        store, cfg = server.state["store"], server.state["cfg"]
        store.save_subagent({"name": "researcher", "soul": "Finds things out.", "tools": [], "builtin": 0, "model": ""})
        for k, v in (("default_model", "ollama/none"), ("engine", "aria"), ("company", {}), ("companies", {})):
            monkeypatch.setitem(cfg, k, v)
        server._GOAL_BUSY.clear()
        for g in goals.listing(store):
            goals.remove(store, g["id"])
        yield c, store, server, []
        for g in goals.listing(store):
            goals.remove(store, g["id"])


def test_the_routes_and_bentos_part_done_by_a_specialist(app, monkeypatch):
    c, store, server, seen = app
    d = c.post("/api/goals", json={"title": "Run a half marathon", "due": "2099-03-14", "plan": [
        {"title": "Stretch", "due": goals.today()}, {"title": "Find three races", "by": "researcher"}]}).json()
    gid = d["goal"]["id"]
    assert d["goal"]["conversation_id"] and store.get_conversation(d["goal"]["conversation_id"])
    got = c.get("/api/goals").json()
    assert got["due"][0]["next"]["title"] == "Stretch" and got["starters"][0] == "I did it: Stretch"
    ran = {}

    class Fabric:
        async def run_subagent(self, defn, task, **kw):
            ran.update(name=defn["name"], task=task, **kw)
            return {"status": "ok", "content": "Three races: A, B, C.", "steps": []}
    monkeypatch.setitem(server.state, "fabric", Fabric())

    async def go():
        await server._goals_tick("")
        while server._GOAL_TASKS:
            await asyncio.gather(*list(server._GOAL_TASKS))
    asyncio.run(go())
    assert ran["name"] == "researcher" and "one step towards a goal: Run a half marathon" in ran["task"] and ran["escalate"]
    s = _step(store, gid, "three races")
    assert s["state"] == "done" and s["result"] == "Three races: A, B, C."
    assert any(i["kind"] == "done" and "Three races" in i["body"] for i in store.brief_items(limit=50))
    assert store.get_messages(d["goal"]["conversation_id"])[-1]["meta"]["speaker"] == "researcher"
    # the Brief's own route records a step, and starts no turn for it
    item = next(i for i in store.brief_items(limit=50) if i["title"] == "Stretch")
    out = c.post(f"/api/brief/{item['id']}/act", json={"action": "done"}).json()
    assert out["goal"] == gid and _step(store, gid, "Stretch")["state"] == "done"
    # reading the finished item away changes nothing about the goal
    fin = next(i for i in store.brief_items(limit=50) if i["kind"] == "done")
    c.post(f"/api/brief/{fin['id']}/act", json={"action": "done"})
    assert goals.get(store, gid)["state"] == "active"
    assert c.put(f"/api/goals/{gid}", json={"due": "nonsense"}).status_code == 400
    assert c.delete(f"/api/goals/{gid}").json()["ok"] and c.get(f"/api/goals/{gid}").status_code == 404


def test_a_step_of_bentos_that_fails_is_tried_once_more_then_said(app, monkeypatch):
    c, store, server, seen = app
    gid = c.post("/api/goals", json={"title": "Get fit", "plan": [{"title": "Find a gym", "by": "researcher"}]}).json()["goal"]["id"]

    class Fabric:
        async def run_subagent(self, *a, **kw):
            return {"status": "error", "content": "", "fault": "no network", "steps": []}
    monkeypatch.setitem(server.state, "fabric", Fabric())

    async def go():
        await server._goals_tick("")
        while server._GOAL_TASKS:
            await asyncio.gather(*list(server._GOAL_TASKS))
    asyncio.run(go())
    s = _step(store, gid, "gym")
    assert s["state"] == "todo" and s["moved"] == 1 and s["due"] > goals.today()
    store.db.execute("UPDATE goal_steps SET due='' WHERE id=?", (s["id"],))
    asyncio.run(go())
    assert _step(store, gid, "gym")["state"] == "missed"
    assert any("couldn't do this" in i["title"] for i in store.brief_items(limit=50))


def test_a_draft_with_no_brain_says_so_and_keeps_their_words(app, monkeypatch):
    c, store, server, seen = app

    async def none(*a, **k):
        return "", "", "no brain is set up"
    monkeypatch.setattr(executors, "ask_brain", none)
    d = c.post("/api/goals/draft", json={"text": "I want to finish my thesis by May", "due": "2099-05-01"}).json()
    assert d["title"].startswith("Finish my thesis") and d["no_plan"] == "no brain is set up" and d["due"] == "2099-05-01"
    assert goals.listing(store) == []


def test_a_step_is_found_by_the_id_as_it_is_shown(w):
    """The lead reads `#id` in the plan and writes it back that way; its first real look at a plan
    changed nothing because of the `#`."""
    cfg, store = w
    g = goals.create(cfg, store, "Run a half marathon", company="none", plan=[{"title": "Run 3 km"}])["goal"]
    s = goals.steps(store, g["id"])[0]
    for ref in ("#" + s["id"], f'"{s["id"]}"', s["id"]):
        assert goals.find_step(store, g["id"], ref)["id"] == s["id"]


def test_claude_code_waits_for_a_long_hand_over():
    """Newer Claude Code moves a tool call past two minutes to the background and ends its turn, so a
    department came back "nothing is finished yet"."""
    from agentos import executors
    assert executors.child_env("claude-code")["CLAUDE_CODE_MCP_AUTO_BACKGROUND_MS"] == "0"
    assert "CLAUDE_CODE_MCP_AUTO_BACKGROUND_MS" not in executors.child_env("codex")


def test_a_goal_kept_from_the_app_has_a_first_message_in_its_chat(w):
    cfg, store = w
    g = goals.create(cfg, store, "Run a half marathon", due="2027-03-14", company="none",
                     plan=[{"title": "Run 3 km"}, {"title": "Find a race", "by": "lead"}, {"kind": "question", "title": "Any injury?"}])["goal"]
    goals.hello(store, g["id"])
    goals.hello(store, g["id"])
    msgs = store.get_messages(goals.get(store, g["id"])["conversation_id"])
    assert len(msgs) == 1 and msgs[0]["role"] == "assistant"
    assert "Run 3 km" in msgs[0]["content"] and "Find a race" in msgs[0]["content"] and "Any injury?" in msgs[0]["content"]


def test_a_step_the_person_agreed_to_is_marked_and_one_bento_adds_is_not(w):
    cfg, store = w
    g = goals.create(cfg, store, "Ten customers", company="none", plan=[{"title": "Find a race", "by": "researcher"}])["goal"]
    goals.add_steps(cfg, store, g["id"], [{"title": "Draft a page", "by": "researcher"}], who="Bento")
    goals.add_steps(cfg, store, g["id"], [{"title": "Draft a letter", "by": "researcher"}])
    got = {s["title"]: s["agreed"] for s in goals.steps(store, g["id"])}
    assert got == {"Find a race": 1, "Draft a page": 0, "Draft a letter": 1}
    sid = goals.steps(store, g["id"])[0]["id"]
    goals.edit_step(cfg, store, sid, {"title": "Find a race and pay for it"}, who="Bento")
    assert goals.steps(store, g["id"])[0]["agreed"] == 0, "new words are not what they agreed to"


def test_an_agreed_step_goes_to_the_departments_own_people_without_a_second_yes():
    """Live, a department given a step at 08:00 waited for a yes to its own hand-over, with nobody
    there, and handed back "nothing is finished yet"."""
    from agentos import fabric
    from agentos.policy import _NEEDS_PERSON
    asked = []

    class Bud:
        def pause(self): pass
        def resume(self): pass

    async def approvals(run_id, name, args, reason, offer, origin):
        asked.append((name, args))
        return False
    cp = fabric.ControlPlane.__new__(fabric.ControlPlane)
    cp.approvals, cp.instances = approvals, {}

    async def emit(*a, **k):
        return None
    cp._emit = emit

    async def go(origin, name, args, person=False):
        tok = _NEEDS_PERSON.set(person)
        try:
            return await cp._approver("r", "ref", origin, Bud(), "balanced")(name, args, "", None)
        finally:
            _NEEDS_PERSON.reset(tok)
    agreed = {"surface": "chat", "agreed": ["copywriter"]}
    assert asyncio.run(go(agreed, "delegate", {"subagent": "copywriter"})) is True and not asked
    assert not asyncio.run(go(agreed, "delegate", {"subagent": "accountant"})), "somebody else's is asked"
    assert not asyncio.run(go(agreed, "run_command", {"command": "ls"})), "what they then do is asked as always"
    assert not asyncio.run(go(agreed, "delegate", {"subagent": "copywriter"}, person=True)), "a person's decision stays one"
    assert not asyncio.run(go({"surface": "chat"}, "delegate", {"subagent": "copywriter"}))
    assert len(asked) == 4


def test_with_no_screen_and_no_phone_a_goals_step_is_told_no_at_once(monkeypatch):
    """Live: a colleague checking a draft at 08:01 asked to run code, and the step stood still for a
    quarter of an hour in front of nobody."""
    from agentos import policy, server
    seen, asks = {}, []

    async def card(*a, **k):
        asks.append(a)
        return True
    monkeypatch.setattr(server, "request_approval", card)
    monkeypatch.setattr(server, "_approval_phones", lambda cid: [])
    monkeypatch.setitem(server.state, "clients", [])
    goal, other = {"surface": "chat", "agreed": []}, {"surface": "chat"}

    async def go(origin):
        d = {}
        tok = policy._ASKED.set(d)
        try:
            return await server._flow_approval("no-such-run", "run_python", {"code": "1"}, "", None, origin), d
        finally:
            policy._ASKED.reset(tok)
    ok, seen = asyncio.run(go(goal))
    assert ok is False and seen["how"] == "nobody" and not asks
    ok, _ = asyncio.run(go(other))
    assert ok and len(asks) == 1, "anything that isn't a goal's step asks as before"
    monkeypatch.setattr(server, "_approval_phones", lambda cid: [("telegram", "1")])
    ok, _ = asyncio.run(go(goal))
    assert ok and len(asks) == 2, "a paired phone is somebody to ask"


def test_work_that_says_it_is_not_finished_is_not_the_finished_step():
    """Found with real Claude Code: a desk handed back "This step isn't done: I have no checked prospects",
    the run ended well, the step was ticked and the plan moved on."""
    from agentos import goals
    assert goals.unfinished("**This step isn't done: I have no checked prospects for you.** The network blocked every site.")
    assert goals.unfinished("Here are eight cafes.\n\nNOT FINISHED: two of the ten are missing") == "two of the ten are missing"
    assert goals.unfinished("I couldn't finish this: the folder is empty.")
    # finished work, and work that only mentions the words, is left alone
    assert goals.unfinished("Ten cafes with links.\n\nFINISHED") == ""
    assert goals.unfinished("Ten cafes with links, each checked today.") == ""
    assert goals.unfinished("The first draft wasn't finished last week, so I rewrote it. Here it is.") == ""
    assert goals.unfinished("") == ""
    assert goals.without_mark("Ten cafes.\n\nFINISHED") == "Ten cafes."
    assert goals.without_mark("Ten cafes.") == "Ten cafes."
    assert "NOT FINISHED" in goals.work_prompt.__doc__ or "NOT FINISHED" in open(goals.__file__).read()
