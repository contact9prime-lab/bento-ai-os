"""A blanket goal is narrowed down before anybody works on it (pursuitclear.py).

Asked for as "when I give a blanket goal like convert this 200 to 1,000 it should ask and narrow down further if the
company doesn't know or the user has not clarified. Based on that the mission may need more agents and more tools
and permission, only once it's clarified, and it should know what to maintain and how to do it."
"""
import asyncio
import json
import time
from types import SimpleNamespace

import pytest

from agentos import pursuit as pm, pursuitclear as pc
from tests.test_pursuit import World, brief, clear, start

ASK = [{"about": "loss", "q": "How much of the 200 can you afford to lose?", "why": "It decides how bold it can be", "choices": ["None", "50", "All of it"]},
       {"about": "style", "q": "Hold for months, or trade often?", "why": "They need different work", "choices": ["Hold", "Trade often"]}]
BRIEF = brief(way="Test three slow rules on past prices, then practise the best one.", ways=[
    {"title": "A slow trend rule", "for": "It can be tested here", "against": "It may lose to holding", "chosen": True}, {"title": "Day trading", "for": "Fast", "against": "Most people lose"}],
    people=[{"name": "researcher", "new": False, "job": "Reads prices"}, {"name": "Backtester", "new": True, "job": "Tests a rule on past prices and says what it would have made.", "tools": ["read_file", "run_command", "save_report"]}],
    code=True, services=[{"name": "broker", "for": "prices and orders"}, {"name": "newswire", "for": "news"}],
    keeps=[{"table": "Trades", "what": "each order, on paper or real", "columns": {"day": "date", "symbol": "text", "price": "number", "id": "text", "why now": "words"}, "when": "after each order", "who": "backtester"}],
    rules=["Never more than 20 in one share"], stops="At 150 left it stops.", odds="Unlikely within a year.")


@pytest.fixture()
def w(tmp_path, monkeypatch):
    w = World(tmp_path)
    monkeypatch.setattr(pm, "time", SimpleNamespace(time=lambda: w.t))
    w.cfg["mcp_servers"] = {"broker": {"command": "x"}}
    return w


def blanket(w, **kw):
    w.answers["clear"] = lambda: clear(blanket=True, settled=[], ask=ASK if not w.said else [])
    w.said = False
    return start(w, title="Turn 200 into 1,000", target="1,000 dollars", unit="dollars", from_n=200, to_n=1000, due="", risks=["money"], **kw)


def look(w, p):
    asyncio.run(w.engine.look(p["id"]))
    return pm.get(w.store, p["id"])


def test_nobody_works_on_it_before_it_is_clear(w):
    p = look(w, blanket(w))
    qs = pm.asks(w.store, p["id"])
    assert [k for k, *_ in w.asked] == ["study", "clear"] and len(w.runs) == 1 and "Change nothing and send nothing" in w.runs[0][0], "it looked, and did nothing else"
    assert "on the class list" in next(x for k, x, _ in w.asked if k == "clear"), "and asks knowing what it found"
    assert "How much of the 200 can you afford to lose?" in [a["title"] for a in qs] and len(qs) <= pc.MAX_ASK + 1
    v = pm.view(w.store, p, w.cfg, w.t, full=True)
    assert "before it starts" in v["say"] and v["waiting"][0]["first"] and v["loop"][3]["sub"] == "Waiting for your answers"
    assert v["loop"][6]["sub"] == v["doing"]["title"] == "Waiting for you" and v["next"]["title"] == "Starts once you answer"
    w.go(30)
    assert len(w.runs) == 1 and [k for k, *_ in w.asked] == ["study", "clear"], "it waits, and spends nothing while it does"


AHEAD = [{"title": "Compare what 200 did in ten funds", "brief": "Read the last three years of ten index funds and hand back a sheet.", "why": "Every answer needs it"},
         {"title": "Draft the rules for a paper test", "brief": "Write the page, with the open parts marked.", "why": "Only the numbers in it change"}, {"title": "A third", "brief": "no"}]


def test_while_it_waits_it_does_what_is_useful_whatever_they_answer(w):
    """Reported as "it kind of delays the work till tomorrow or is not enough ready": two minutes after the goal was given everything stopped
    until its questions were answered."""
    p = blanket(w)
    w.answers["clear"] = lambda: clear(blanket=True, settled=[], ask=ASK, meanwhile=AHEAD)
    p = look(w, p)
    ran = [b for b, *_ in w.runs[1:]]
    assert len(ran) == pc.MEANWHILE and "ten index funds" in ran[0] and "How much of the 200 can you afford to lose?" in ran[0], "each knows what is still open"
    assert not p["cleared_at"] and not p["prepared_at"] and pc.waiting(w.store, p["id"]), "the questions still wait"
    assert not w.store.list_grants("*") or not [g for g in w.store.list_grants("*") if g["action"] == "code.sealed"], "and nothing was added or allowed for it"
    v = pm.view(w.store, p, w.cfg, w.t, full=True)
    assert {m["title"] for m in v["missions"]} == {x["title"] for x in AHEAD[:2]} and "tomorrow" not in v["next"]["sub"] + v["doing"]["sub"]
    assert v["status"]["also"].startswith("Done meanwhile: ") and AHEAD[0]["title"] in v["status"]["also"]
    w.go(30)
    assert len(w.runs) == 1 + pc.MEANWHILE, "once for each time it asks, never a loop of its own"


def test_it_works_while_the_brief_waits_too_with_who_is_here(w):
    p = _ready(w, b={**BRIEF, "meanwhile": AHEAD})
    ran = [b for b, *_ in w.runs if "ten index funds" in b]
    assert len(ran) == 1 and "use none of those yet" in ran[0] and not p["brief_at"] and not w.store.get_subagent("backtester")
    a = next(a for a in pm.asks(w.store, p["id"]) if a["kind"] == "brief")
    n = len(w.runs)
    w.go(3)
    assert len(w.runs) == n, "and then it waits, without going round"
    pm.answer(w.store, a["id"], True, "", w.t)
    w.go(0.02)
    assert pm.get(w.store, p["id"])["brief_at"] and w.store.get_subagent("backtester")


def test_nothing_goes_ahead_when_nothing_is_asked(w):
    p = blanket(w, services=["broker"])
    w.answers["clear"] = lambda: clear(settled=[{"about": "loss", "is": "50", "from": "company"}, {"about": "time", "is": "a year", "from": "goal"}], ask=[], meanwhile=AHEAD)
    p = look(w, p)
    assert p["cleared_at"] and AHEAD[0]["title"] not in [s["title"] for s in pm.steps(w.store, p["id"], 10)]


def test_what_a_money_goal_must_settle_is_asked_whatever_the_ai_forgot(w):
    p = blanket(w)
    w.answers["clear"] = lambda: clear(settled=[], ask=[])
    p = look(w, p)
    assert {a["args"]["clear"] for a in pm.asks(w.store, p["id"])} == {"loss", "time", "where"}


def test_what_is_known_already_is_not_asked(w):
    p = blanket(w, services=["broker"], )
    w.answers["clear"] = lambda: clear(settled=[{"about": "loss", "is": "at most 50, in the company's principles", "from": "company"}, {"about": "time", "is": "a year", "from": "goal"}])
    p = look(w, p)
    assert not pc.asked(w.store, p["id"]) and p["cleared_at"] and w.runs
    s = pc.view(w.cfg, w.store, p)["settled"]
    assert s[0]["from"] == "from the company" and "at most 50" in pm.state_text(w.store, p, w.t)


def test_the_answers_come_first_in_everything_after(w):
    p = look(w, blanket(w))
    said = {a["id"]: {"loss": "50", "style": "Hold"}.get(a["args"]["clear"], "") for a in pm.asks(w.store, p["id"])}
    w.said = True
    assert pc.answers(w.store, p["id"], said, w.t) == len(said)
    w.go(0.02)
    p = pm.get(w.store, p["id"])
    plan = next(x for k, x, _ in w.asked if k == "plan")
    assert p["cleared_at"] and "They said: 50" in plan and "They left that to you" in plan
    assert [k for k, *_ in w.asked][:5] == ["study", "clear", "clear", "dig", "plan"]


def test_it_never_asks_more_than_twice(w):
    p = blanket(w)
    n = [0]

    def more():
        n[0] += 1
        return clear(blanket=True, settled=[], ask=[{"about": f"q{n[0]}{i}", "q": f"Question {n[0]}{i}?", "choices": []} for i in range(6)])
    w.answers["clear"] = more
    for _ in range(4):
        p = look(w, p)
        pc.answers(w.store, p["id"], {a["id"]: "yes" for a in pm.asks(w.store, p["id"]) if a["args"].get("clear")}, w.t)
    assert len(pc.asked(w.store, p["id"])) <= pc.MAX_ASK + 1 + pc.MAX_MORE and p["cleared_at"]
    more = [a for a in pm.asks(w.store, p["id"]) if not a["args"].get("clear")]
    assert more and p["prepared_at"], "what it asks the second time is asked beside the work, and doesn't hold it up"


def test_writing_to_it_answers_too(w):
    p = look(w, blanket(w))
    w.said = True
    pm.say(w.store, p["id"], "I can lose 50, hold for a year, the broker is the account", w.t)
    assert not pc.waiting(w.store, p["id"])
    p = look(w, p)
    assert p["cleared_at"] and "I can lose 50" in pc.settled_text(w.store, p)


def _ready(w, b=BRIEF, speak=None, **kw):
    p = look(w, blanket(w, **kw))
    w.said, w.answers["brief"] = True, b
    w.engine.speak = speak
    pc.answers(w.store, p["id"], {a["id"]: "50" for a in pm.asks(w.store, p["id"])}, w.t)
    return look(w, p)


def test_new_people_and_tools_are_one_yes_and_nothing_exists_before_it(w):
    p = _ready(w)
    a, = pm.asks(w.store, p["id"])
    v = pm.view(w.store, p, w.cfg, w.t, full=True)["clear"]["brief"]
    assert a["kind"] == "brief" and not v["agreed"] and [x["name"] for x in v["connect"]] == ["newswire"]
    assert any(x.startswith("Add backtester:") for x in v["needs"]) and any("broker" in x for x in v["needs"]) and any("calculations" in x for x in v["needs"])
    assert not w.store.get_subagent("backtester") and not p["services"] and not w.store.get_flow(p["flow"])["permissions"].get("db")
    assert not [r for r in w.runs if "This step of the goal" in r[0]], "no step before the yes"
    pm.answer(w.store, a["id"], True, now=w.t)
    p = look(w, p)
    s, f = w.store.get_subagent("backtester"), w.store.get_flow(p["flow"])
    assert s["tools"] == ["read_file", "save_report", "run_python"], "a shell is never handed out by a brief"
    assert p["services"] == ["broker"] and "backtester" in [r["subagent"] for r in f["roster"]]
    assert f["permissions"]["db"]["tables"] == {"trades": {"day": "date", "symbol": "text", "price": "real", "why_now": "text"}}
    assert [r for r in w.runs if "This step of the goal" in r[0]] and "Never more than 20 in one share" in w.asked[-1][1]


def test_a_new_name_keeps_its_tables(w):
    p = _ready(w, brief(keeps=BRIEF["keeps"]))
    pm.edit(w.cfg, w.store, p["id"], {"title": "Turn 200 into 900"}, w.t)
    assert w.store.get_flow(p["flow"])["permissions"]["db"]["tables"]["trades"]


def test_a_no_starts_with_what_is_there(w):
    p = _ready(w)
    pm.answer(w.store, pm.asks(w.store, p["id"])[0]["id"], False, now=w.t)
    p = look(w, p)
    assert p["brief_at"] and not w.store.get_subagent("backtester") and not p["services"] and w.store.get_flow(p["flow"])["permissions"]["db"]


def test_writing_while_the_brief_waits_has_it_thought_again(w):
    p = _ready(w)
    pm.say(w.store, p["id"], "No new people, and only index funds", w.t)
    w.answers["brief"] = brief(way="Hold one index fund.")
    p = look(w, p)
    assert p["brief"]["way"] == "Hold one index fund." and p["brief_at"] and "only index funds" in [x for k, x, _ in w.asked if k == "brief"][-1]


def test_a_brief_that_needs_nothing_new_is_used_at_once(w):
    p = _ready(w, brief())
    assert p["brief_at"] and not pm.asks(w.store, p["id"])


def test_its_people_argue_over_the_ways_first(w):
    w.store.save_subagent({"name": "sceptic", "soul": "Finds holes.", "tools": [], "builtin": 0, "model": ""})
    said = []

    async def speak(p, who, prompt):
        said.append((who, prompt))
        return f"{who} says hold" if "Propose ONE way" in prompt else f"{who} doubts"
    p = _ready(w, speak=speak)
    assert len(said) == 4 and "50" in said[0][1], "each proposes from what is settled and found, then doubts the others"
    assert "sceptic proposed: sceptic says hold" in p["talk"] and "researcher doubts" in p["talk"]
    assert "sceptic says hold" in next(x for k, x, _ in w.asked if k == "plan") and "sceptic says hold" in next(x for k, x, _ in w.asked if k == "brief")


def test_a_stop_while_it_waits_asks_nothing_twice(w):
    p = look(w, blanket(w))
    n = len(pc.asked(w.store, p["id"]))
    w.open().engine.boot()
    look(w, p)
    assert len(pc.asked(w.store, p["id"])) == n and [k for k, *_ in w.asked] == ["study", "clear"] and len(w.runs) == 1


def test_a_clear_goal_starts_without_a_question(w):
    p = look(w, start(w))
    assert p["prepared_at"] and p["brief_at"] and not pc.asked(w.store, p["id"]) and not p["talk"]


def test_one_from_before_this_goes_on_as_it_was(w):
    p = start(w)
    pm._set(w.store, p["id"], prepared_at=w.t)
    look(w, p)
    assert "clear" not in [k for k, *_ in w.asked] and "brief" not in [k for k, *_ in w.asked]


def test_sealed_code_is_that_missions_and_ends_with_it(w, monkeypatch):
    from agentos import policy, tools
    monkeypatch.setattr(tools, "sealed_gap", lambda cfg: "")
    p = _ready(w)
    pdp = policy.PDP(w.cfg, w.store)
    who, code = policy.Principal("subagent", "backtester"), {"code": "print(sum(range(9)))"}
    ask = lambda flow, c=code: pdp.decide_tool(who, "run_python", c, "risky", base_risk="risky", surface="task", taint=[{"tool": "fetch_url", "source": "x"}], flow=flow)  # noqa: E731
    from agentos import pursuitfree
    pursuitfree.off(w.store, p["flow"])                              # the wider yes has its own test (test_pursuit_free.py)
    assert ask(p["flow"]).effect == "ask"
    pm.answer(w.store, pm.asks(w.store, p["id"])[0]["id"], True, now=w.t)
    p = look(w, p)
    d = ask(p["flow"])
    assert d.effect == "allow" and d.rule == "sealed" and ask("another").effect == "ask" and ask("").effect == "ask"
    assert ask(p["flow"], {"code": "import shutil; shutil.rmtree('/')"}).effect != "allow"
    pm.set_state(w.store, p["id"], "ended")
    assert ask(p["flow"]).effect == "ask"


def test_it_can_ask_one_thing_later_too(w):
    p = start(w)
    from tests.test_pursuit import nxt
    w.answers["next"] = nxt(ask={"q": "Mondays or Thursdays?", "why": "It books the room", "choices": ["Mondays", "Thursdays"]})
    look(w, p)
    a = pm.view(w.store, pm.get(w.store, p["id"]), w.cfg, w.t)["waiting"][0]
    assert a["title"] == "Mondays or Thursdays?" and a["choices"] == ["Mondays", "Thursdays"] and not a.get("first")


def test_asked_for_in_chat_it_looks_first_and_asks_back_in_that_chat(w, monkeypatch):
    from agentos import server
    from agentos.tools import Toolbox
    w.answers["clear"], w.said = (lambda: clear(blanket=True, settled=[], ask=ASK, learned=[{"text": "Most who tried lost half within a year.", "from": "two broker studies"}])), False
    cid = w.store.create_conversation("Money")
    out = asyncio.run(Toolbox(w.cfg, w.store).work_on_goal(title="Turn 200 into 1,000", target="1,000 dollars", measure="the account", from_n=200, to_n=1000, risks=["money"], _conv=cid))
    p = pm.listing(w.store)[0]
    assert "looking into it right now" in out and "Ask them nothing now" in out and p["conversation_id"] == cid
    p, sent = look(w, p), []

    async def cast(ev, uid):
        sent.append(ev["type"])
    monkeypatch.setattr(server, "state", {"store": w.store, "cfg": w.cfg, "broadcast_user": cast})
    asyncio.run(server._pursuit_in_chat("", p, pm.asks(w.store, p["id"])))
    m = w.store.get_messages(cid)[-1]
    assert m["role"] == "assistant" and "Most who tried lost half within a year." in m["content"] and "How much of the 200 can you afford to lose?" in m["content"] and "- 50" in m["content"]
    assert sent == ["chat_news"]
    w.store.db.execute("UPDATE conversations SET channel_ref='tg:7' WHERE id=?", (cid,))
    n = len(w.store.get_messages(cid))
    asyncio.run(server._pursuit_in_chat("", p, pm.asks(w.store, p["id"])))
    assert len(w.store.get_messages(cid)) == n, "a chat on a phone is told by the phone's own news"


def test_the_form_answers_all_of_it_at_once(w, monkeypatch):
    from agentos import server
    p = look(w, blanket(w))
    monkeypatch.setattr(server, "state", {"store": w.store, "cfg": w.cfg})
    monkeypatch.setattr(server, "_pursuit_changed", lambda p, words: {"ok": words})
    ids = [a["id"] for a in pm.asks(w.store, p["id"])]
    assert asyncio.run(server.api_pursuit_clear(p["id"], {"answers": {ids[0]: "50"}}))["ok"] and pc.waiting(w.store, p["id"]) == len(ids) - 1
    asyncio.run(server.api_pursuit_clear(p["id"], {"answers": {i: "" for i in ids}}))
    assert not pc.waiting(w.store, p["id"]) and asyncio.run(server.api_pursuit_clear(p["id"], {"answers": {ids[0]: "x"}})).status_code == 409


def test_what_it_says_reads_like_a_sentence():
    assert pm.inside("FNDX may be below its average.") == "FNDX may be below its average" and pm.inside("People join later.") == "people join later"
    assert pm.tool_words("mission_db_query") == "Read its records"


def test_when_everybody_works_in_a_company_the_open_one_does_it(w):
    from agentos import company
    company.create(w.cfg, w.store, "Clay Room", "Pottery", "")
    for a in w.store.list_subagents():
        company.add_person(w.cfg, w.store, w.cfg["company"]["id"], a["name"], "Work")
    p = pm.create(w.cfg, w.store, {"title": "Turn 200 into 1,000", "target": "1,000 dollars"}, now=w.t)
    assert p["company"] == w.cfg["company"]["id"]


def test_a_brief_is_read_field_by_field():
    b = pc.read_brief(json.dumps({"way": "x", "people": [{"name": "auditor", "new": True, "job": "x"}, {"name": "A B!", "new": True, "tools": ["run_command", "git_push", "mail_send", "fetch_url"]}, 3],
                                  "keeps": [{"table": "1bad", "columns": {"a": "text"}}, {"table": "ok", "columns": {"n": "blob", "2x": "text"}}, {"table": "empty", "columns": {}}], "code": "yes", "rules": 4, "services": "x", "extra": 1}))
    assert [(x["name"], x["tools"]) for x in b["people"]] == [("a-b", ["fetch_url"])] and [(k["table"], k["columns"]) for k in b["keeps"]] == [("ok", {"n": "text"})]
    assert b["code"] is False and "extra" not in b and pc.read_brief("no") is None and time
