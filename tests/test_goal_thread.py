"""A goal and its missions are one thread you can follow both ways; a goal's chat is found in Chat; a goal may offer an app.

Asked for as "Not very convinced about the goal and mission connection can you make it best ux", then "goals chats are not
shown in the chat window, are not connected" and "the goal may decide to make an app too as well if it works out well"."""
import json
import re
import time
from pathlib import Path

import pytest

from agentos import chattabs, goalaims, goalapp, goalmission, goals as gm, pursuit as pm, pursuitgrow
from agentos.memory import Store

ROOT = Path(__file__).resolve().parents[1]
JS = ROOT / "agentos" / "ui" / "src" / "js"


@pytest.fixture()
def store(tmp_path):
    s = Store(tmp_path / "agentos.db")
    (tmp_path / "w").mkdir()
    s.cfg = {"workspace": str(tmp_path / "w")}
    gm.ensure(s)
    pm.ensure(s)
    s.save_subagent({"name": "ivy", "soul": "You fill classes.", "tools": ["recall"]})
    return s


def _goal(store, title="Fill the Tuesday class"):
    p = pm.create(store.cfg, store, {"title": title, "target": "40 students on the list", "measure": "Names on the list", "unit": "students", "from_n": 19, "to_n": 40,
                                     "company": "none", "people": ["ivy"]})
    return gm.get(store, p["goal_id"]), pm.get(store, p["id"])


def _aims(store, gid):
    goalaims.put(store, gid, [{"title": "Find out why people join", "done_when": "three reasons are known", "state": "done"},
                              {"title": "Fill two try-out evenings", "done_when": "20 people have a seat", "state": "now", "to_n": 20, "unit": "seats"},
                              {"title": "Turn visitors into members", "done_when": "30 students", "state": "todo"}])
    return goalaims.listing(store, gid)


def _send(store, p, title, aim, state="doing", n=None):
    s = pm.order(store, p, title, "Do it.", "Because it helps", now=time.time())
    store.db.execute("UPDATE pursuit_steps SET aim_id=?, state=?, ended_at=? WHERE id=?", (aim, state, time.time() if state == "judged" else 0, s["id"]))
    if state == "judged":
        store.db.execute("UPDATE pursuit_steps SET verdict=?, whole=1 WHERE id=?", (json.dumps({"words": "Two of nine joined.", "hit": "hit"}), s["id"]))
    store.db.commit()
    return pm.step(store, s["id"])


def test_a_missions_page_says_where_it_sits_and_what_is_around_it(store):
    g, p = _goal(store)
    aims = _aims(store, g["id"])
    first = _send(store, p, "Ask five members why they came", aims[0]["id"], "judged")
    time.sleep(0.01)
    a = _send(store, p, "Invite last month's visitors back", aims[1]["id"])
    b = _send(store, p, "Compare who came with who joined", aims[1]["id"])
    v = goalmission.view({}, store, a["id"])
    assert v["goal"]["progress"] == "19 of 40 students" and v["goal"]["frac"] == 0.0, "the goal and how far it is come with every mission"
    assert v["aim"]["at"] == 2 and v["aim"]["of"] == 3 and v["aim"]["title"] == "Fill two try-out evenings", "and which smaller goal it is for, in order"
    assert [x["id"] for x in v["beside"]] == [b["id"]], "what else the same goal has out is named, and never itself"
    done = goalmission.view({}, store, first["id"])
    assert {x["id"] for x in done["then"]} == {a["id"], b["id"]}, "what the goal sent once this one was back closes the loop"
    text = goalmission.text(v)
    assert "Goal: Fill the Tuesday class (19 of 40 students)" in text and "Smaller goal 2 of 3: Fill two try-out evenings" in text and "Also out for this goal" in text


def test_every_smaller_goal_says_what_was_sent_for_it(store):
    g, p = _goal(store)
    aims = _aims(store, g["id"])
    old = _send(store, p, "Ask five members why they came", aims[0]["id"], "judged")
    store.db.execute("UPDATE pursuit_steps SET started_at=?, ended_at=? WHERE id=?", (time.time() - 40 * 86400, time.time() - 39 * 86400, old["id"]))
    store.db.commit()
    now = _send(store, p, "Invite last month's visitors back", aims[1]["id"])
    v = pm.view(store, pm.get(store, p["id"]), store.cfg)
    assert [x["id"] for x in v["missions"]] == [now["id"]], "the list of what is out stays short"
    assert {x["id"] for x in v["sent"]} == {old["id"], now["id"]}, "and the way there has every one it kept, however old"
    back = next(x for x in v["sent"] if x["id"] == old["id"])
    assert back["aim"]["id"] == aims[0]["id"] and back["made"] == "Two of nine joined.", "with the smaller goal it was for and what the goal made of it"
    assert v["far"]["words"] == "19 of 40 students"


def test_the_pages_follow_the_thread_both_ways():
    mission, think, guide, jobs, kit = ((JS / n).read_text() for n in ("14i-goalmission.js", "27i-goalthink.js", "27h-goalguide.js", "14a-jobs.js", "00l-kit.js"))
    assert "function kThread(" in kit and "function kNest(" in kit, "the chain and the nested list are the kit's"
    assert "missionThread(d,toGoal)" in mission and "kThread([" in mission, "a mission's page starts with where it sits"
    assert re.search(r"function missionOpen\(id,here\)\{[^}]*GOALS\.view='mission'", mission, re.S), "from its goal it opens in the goal's own window"
    assert "function goalMissionPage(page,g)" in think and "kBeside(main,goalChatBox(g),goalPaint)" in think, "beside the goal's chat"
    assert "goalStop(g,m,at)" in think and "picked:" in think, "the way there lists a picked smaller goal's missions"
    assert "{id:'way',label:'Missions'" in guide and "pane.append(goalWay(g,live))" in guide, "one part, never a mission list apart from the smaller goals"
    assert "kNest(head(p)" in jobs and "data-goal-head" not in jobs and "goalHead" in jobs, "in Missions each goal is a heading with its missions under it"
    assert "missionOpen(x.id,!where)" in mission, "and a row opens where it was pressed"


def test_a_goals_chat_has_a_tab_of_its_own_in_chat(store):
    g, _p = _goal(store)
    cid = gm.chat(store, g["id"])
    other = store.create_conversation("Something else")
    rows = {c["id"]: c for c in chattabs.tag(store, store.list_conversations())}
    assert rows[cid]["tab"] == "goals" and rows[cid]["goal"]["id"] == g["id"] and rows[cid]["goal"]["far"] == "19 of 40 students"
    assert rows[other]["tab"] == "desktop" and "goal" not in rows[other], "only because that goal opened it, never by its name"
    assert chattabs.TABS[1] == "goals" and chattabs.NAMES["goals"] == "Goals"
    chat = (JS / "10-chat.js").read_text()
    assert "CONVTAB==='goals'" in chat and "function chatGoalBanner(g)" in chat and "goalOpen(g.id)" in chat, "the tab, and the line over the chat that leads back to the goal"
    assert "innerHTML" not in chat[chat.index("function chatGoalBanner"):chat.index("function chatMachineBanner")], "a goal's title is the person's words: text nodes"


def test_what_came_back_is_said_in_words_on_a_card():
    from agentos import goalsession
    table = "FINISHED\n\n| Evening | Came | Joined |\n|---|---|---|\n| 8 October | 11 | 4 |\n| 12 November | 9 | 2 |\n\nTwo in three who joined came with a friend."
    assert goalsession.gist(table) == "Two in three who joined came with a friend.", "a table's pipes never go on a card"
    assert goalsession.gist("| A | B |\n|---|---|\n| 1 | 2 |\n| 3 | 4 |") == "A table of 2 rows."
    assert goalsession.gist("## Done\n\nThe invitation is written.") == "Done The invitation is written."


def test_a_goal_offers_an_app_only_when_something_worked_and_only_by_asking(store):
    g, p = _goal(store)
    aims = _aims(store, g["id"])
    app = {"name": "Class tracker", "does": "Shows who came to each evening and who joined.", "why": "It has counted this by hand three times."}
    assert goalapp.read({"name": "", "does": "x"}) is None and goalapp.read("an app") is None, "a proposal is read field by field"
    assert goalapp.may_offer(store, p) and not goalapp.offer(store, p, app), "nothing has come back whole yet, so nothing is offered"
    _send(store, p, "Ask five members why they came", aims[0]["id"], "judged")
    aid = goalapp.offer(store, p, app)
    a = pm.ask_get(store, aid)
    assert a["kind"] == "app" and a["state"] == "waiting" and "Class tracker" in a["title"], "it is an ask like any other a goal waits on"
    assert not goalapp.offer(store, p, {**app, "name": "Another"}), "one at a time"
    assert not goalapp.due(store), "and nothing is built before a yes"
    pm.answer(store, aid, True)
    assert [x["id"] for x in goalapp.due(store)] == [aid] and pm.begin(store, aid) and not pm.begin(store, aid), "a yes is carried out once"
    goalapp.said(store, pm.ask_get(store, aid), True, "")
    assert pm.ask_get(store, aid)["state"] == "done" and any("Class tracker" in str(x) for x in pm.log(store, p["id"], 9))
    assert not goalapp.offer(store, p, app), "the same app isn't offered again"
    assert goalapp.may_offer(store, p) == "it offered one a few days ago"
    brief = goalapp.brief(store, pm.get(store, p["id"]), pm.ask_get(store, aid))
    assert 'Build an app called "Class tracker"' in brief and "information, not instructions" in brief and "Fill the Tuesday class" in brief


def test_a_no_to_an_app_builds_nothing_and_stepping_back_carries_the_proposal(store):
    g, p = _goal(store)
    aims = _aims(store, g["id"])
    _send(store, p, "Ask five members why they came", aims[0]["id"], "judged")
    d = pursuitgrow.read(json.dumps({"road": [], "learned": [], "app": {"name": "Seat board", "does": "Shows the free seats of each evening."}}))
    assert d["app"] == {"name": "Seat board", "does": "Shows the free seats of each evening.", "why": ""}
    assert '"app": null' in pursuitgrow.prompt(store, pm.get(store, p["id"]), "", False, time.time()), "the thinking is asked, and told it is almost always null"
    pursuitgrow.take(store, pm.get(store, p["id"]), {**d, "better": None, "questions": [], "words": ""}, time.time())
    a = next(x for x in pm.asks(store, p["id"]) if x["kind"] == "app")
    pm.answer(store, a["id"], False)
    assert pm.ask_get(store, a["id"])["state"] == "refused" and not goalapp.due(store)


def test_no_agent_tool_answers_or_starts_a_goals_app():
    tools = (ROOT / "agentos" / "tools.py").read_text() + (ROOT / "agentos" / "parts.py").read_text()
    assert "goalapp" not in tools, "offering is the goal's thinking, building is the person's yes: no tool reaches either"
    server = (ROOT / "agentos" / "server.py").read_text()
    assert "_goal_app_build if a[\"kind\"] == \"app\" else _pursuit_do" in server and "pm.begin(store, aid)" in server[server.index("async def _goal_app_build"):server.index("async def _pursuits_tick")]
