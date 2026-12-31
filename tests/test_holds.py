"""A permission on hold is one question for the person (holds.py), asked wherever its goal asks, and the yes takes away why it asked."""
import json
import re
from pathlib import Path

import pytest

from agentos import brief, goalnews, holds, policy, pursuit as pm, pursuitfree as pf, tools
from agentos.policy import PDP, PERM_HOLD_N, Principal
from tests.test_pursuit import World, start

ANA, BO = Principal("subagent", "researcher"), Principal("subagent", "bo")
WEB = [{"tool": "fetch_url", "source": "https://news.example"}]
SUM = "print(sum([1, 2, 3]))"


@pytest.fixture()
def w(tmp_path, monkeypatch):
    w = World(tmp_path)
    w.cfg["sandbox"] = {"enabled": False}
    w.tb = tools.Toolbox(w.cfg, w.store)
    w.tb.pdp = PDP(w.cfg, w.store)
    monkeypatch.setattr(pf, "gap", lambda cfg: "")
    monkeypatch.setattr(tools, "sealed_gap", lambda cfg: "")
    return w


def step(w, p, who=ANA, tool="run_python", taint=WEB, action="tool.use", res=None, **ctx):
    return w.tb.pdp.decide(who, action, res or f"tool:{tool}", {"tool": tool, "args": {"code": SUM}, "risk": "risky", "base_risk": "risky", "flow": p["flow"], "taint": taint, **ctx})


def stuck(w, p, who=ANA, **kw):
    for _ in range(PERM_HOLD_N):
        d = step(w, p, who, **kw)
    return d


def waiting(w, p):
    return [a for a in pm.asks(w.store, p["id"]) if a["kind"] == "hold"]


def test_code_on_hold_is_one_question_and_the_yes_lets_the_goal_run_it(w):
    p = start(w)
    pf.off(w.store, p["flow"])
    d = stuck(w, p)
    assert d.rule == "quarantined" and "Quarantine" not in d.reason and "they get a button for that" in d.reason, "the agent isn't told to send them to a settings page"
    stuck(w, p, BO)
    assert len(holds.ask(w.cfg, w.store)) == 1 and holds.ask(w.cfg, w.store) == [], "two agents held for one thing is one question, asked once"
    a = waiting(w, p)[0]
    assert a["title"] == "Let this goal run code?" and ("Bo and researcher" in a["body"] or "Researcher and bo" in a["body"]), a["body"]
    assert "10 times in ten minutes" in a["body"] and "no internet" in a["body"] and "missions come back unfinished" in a["body"] and len(a["body"]) < 220, a["body"]
    assert "without asking" in a["args"]["terms"], "exactly what it covers is one press away"
    pm.answer(w.store, a["id"], True)
    assert w.store.quarantine_list() == [], "both are let go"
    for who in (ANA, BO):
        assert step(w, p, who).rule == "sealed", "and what they asked for runs, sealed, without a card"
    assert holds.ask(w.cfg, w.store) == []
    assert any("You said yes: Let this goal run code?" in x["text"] for x in pm.log(w.store, p["id"], 50)), "its thinking reads it"


def test_a_no_keeps_it_on_hold_and_isnt_asked_again_today(w):
    p = start(w)
    pf.off(w.store, p["flow"])
    stuck(w, p)
    holds.ask(w.cfg, w.store)
    pm.answer(w.store, waiting(w, p)[0]["id"], False)
    assert step(w, p).rule == "quarantined" and holds.ask(w.cfg, w.store) == []
    import time
    assert len(holds.ask(w.cfg, w.store, time.time() + holds.DAY_S + 60)) == 1, "tomorrow it may ask once more"


def test_code_that_still_asks_says_so(w, monkeypatch):
    p = start(w)
    assert pf.state(w.cfg, w.store, p["flow"])["on"]
    bad = {"args": {"code": "import shutil; shutil.rmtree('/data')"}}
    for _ in range(PERM_HOLD_N):
        w.tb.pdp.decide(ANA, "tool.use", "tool:run_python", {"tool": "run_python", "risk": "risky", "base_risk": "risky", "flow": p["flow"], "taint": WEB, **bad})
    q = holds.question(w.cfg, w.store, holds.of_goal(w.store, p))
    assert q["once"] and not q["free"] and "each one asks you again" in q["body"]
    holds.ask(w.cfg, w.store)
    pm.answer(w.store, waiting(w, p)[0]["id"], True)
    assert step(w, p, **{}).rule == "sealed"
    d = w.tb.pdp.decide(ANA, "tool.use", "tool:run_python", {"tool": "run_python", "risk": "risky", "base_risk": "risky", "flow": p["flow"], "taint": WEB, **bad})
    assert d.effect == "ask", "asked again, and not held again by the ten that came before the yes"


def test_a_tool_keeps_the_remember_its_card_offered(w):
    p = start(w)
    for _ in range(PERM_HOLD_N):
        d = w.tb.pdp.decide(ANA, "mcp.use", "mcp:mcp_acme_place_note", {"tool": "mcp_acme_place_note", "args": {}, "risk": "risky", "base_risk": "risky", "flow": p["flow"], "surface": "task"})
    h = holds.of_goal(w.store, p)[0]
    assert d.rule == "quarantined" and h["offer"] and not h["code"]
    holds.ask(w.cfg, w.store)
    a = waiting(w, p)[0]
    assert a["title"] == "Let researcher use acme place note?" and "without asking" in a["body"] and "Permissions" in a["body"]
    pm.answer(w.store, a["id"], True)
    assert w.tb.pdp.decide(ANA, "mcp.use", "mcp:mcp_acme_place_note", {"tool": "mcp_acme_place_note", "risk": "risky", "base_risk": "risky", "flow": p["flow"], "surface": "task", "audit": False}).effect == "allow"


def test_a_yes_for_one_agent_isnt_one_for_another_held_since(w):
    p = start(w)
    ctx = {"tool": "mcp_acme_place_note", "args": {}, "risk": "risky", "base_risk": "risky", "flow": p["flow"], "surface": "task"}
    ten = lambda who: [w.tb.pdp.decide(who, "mcp.use", "mcp:mcp_acme_place_note", dict(ctx)) for _ in range(PERM_HOLD_N)]     # noqa: E731
    ten(ANA)
    holds.ask(w.cfg, w.store)
    ten(BO)
    pm.answer(w.store, waiting(w, p)[0]["id"], True)
    assert [h["who"] for h in holds.held(w.store)] == ["bo"] and w.tb.pdp.decide(BO, "mcp.use", "mcp:mcp_acme_place_note", dict(ctx)).rule == "quarantined", "the card named researcher"
    assert len(holds.ask(w.cfg, w.store)) == 1 and waiting(w, p)[0]["title"].startswith("Let bo "), "bo is a question of their own"


def test_what_a_rule_refuses_isnt_asked_about(w):
    p = start(w)
    w.store.add_grant("subagent", "researcher", "mcp.use", "mcp:mcp_acme_buy", effect="deny", source="user")
    for _ in range(PERM_HOLD_N):
        w.tb.pdp.decide(ANA, "mcp.use", "mcp:mcp_acme_buy", {"tool": "mcp_acme_buy", "risk": "risky", "base_risk": "risky", "flow": p["flow"]})
    assert w.store.quarantine_list() and holds.ask(w.cfg, w.store) == [], "a yes would change nothing"


def test_a_hold_from_before_this_is_asked_about_and_a_persons_own_isnt(w):
    p = start(w)
    pf.off(w.store, p["flow"])
    rid = w.store.fabric_run_create("flow", p["flow"], flow=p["flow"]) if hasattr(w.store, "fabric_run_create") else ""
    kid = _run(w, "delegate", "researcher", rid, "")
    root = _run(w, "flow", p["flow"], "", p["flow"], kid)
    key = policy.perm_key(ANA, "tool.use", "tool:run_python")
    w.store.quarantine_add(policy.PERM_KIND, key, "asked for or refused 10 times in 10 minutes", kind="permission", evidence={"count": 10, "tool": "run_python", "run_id": kid})
    w.store.quarantine_add("subagent", "bo", "you held it", kind="person", evidence={"flow": p["flow"]})
    assert root and len(holds.ask(w.cfg, w.store)) == 1
    assert [h["who"] for h in holds.of_goal(w.store, p)] == ["researcher"]


def _run(w, kind, ref, parent, flow, child=""):
    import time
    import uuid
    rid = uuid.uuid4().hex[:12]
    w.store.db.execute("INSERT INTO fabric_runs (id, kind, ref, parent_run, flow, status, started_at) VALUES (?,?,?,?,?,?,?)", (rid, kind, ref, parent, flow, "ok", time.time()))
    if child:
        w.store.db.execute("UPDATE fabric_runs SET parent_run=? WHERE id=?", (rid, child))
    w.store.db.commit()
    return rid


def test_the_same_question_is_on_the_brief_and_a_phone_and_settles_everywhere(w):
    p = start(w)
    pf.off(w.store, p["flow"])
    stuck(w, p)
    holds.ask(w.cfg, w.store)
    a = waiting(w, p)[0]
    item = next(i for i in w.store.brief_items(limit=50) if i["key"] == "mission:" + a["id"])
    assert item["options"] == [holds.YES, holds.NO]
    n = next(x for x in goalnews.news(w.store) if x["item"] == item["id"])
    assert n["kind"] == "ask" and [o[0] for o in n["opts"]] == [holds.YES, holds.NO], "Telegram's buttons and WhatsApp's numbers"
    brief.act(w.store, item["id"], "decide", holds.YES)
    pm.brief_acted(w.store, w.store.brief_get(item["id"]), "decide", holds.YES)
    assert not w.store.quarantine_list() and pf.state(w.cfg, w.store, p["flow"])["on"]


def test_let_go_somewhere_else_the_question_goes(w):
    p = start(w)
    pf.off(w.store, p["flow"])
    stuck(w, p)
    holds.ask(w.cfg, w.store)
    assert holds.drop_settled(w.store) == 0
    w.store.quarantine_release(w.store.quarantine_list()[0]["id"], "once")
    assert holds.drop_settled(w.store) == 1 and not waiting(w, p)
    from agentos import goalsession
    assert goalsession.ended(pm.asks(w.store, p["id"], "dropped")[0]) == "No longer needed."


def test_let_go_from_a_terminal_is_seen_at_once(w):
    from agentos.memory import Store
    p = start(w)
    pf.off(w.store, p["flow"])
    assert stuck(w, p).rule == "quarantined"
    other = Store(w.path)
    other.quarantine_release(other.quarantine_list()[0]["id"], "once")
    assert step(w, p).effect == "ask", "another process let it go"


def test_no_agent_can_answer_one():
    root = Path(__file__).resolve().parent.parent / "agentos"
    assert not re.search(r"holds\.(settle|answered)|quarantine_release", (root / "tools.py").read_text() + (root / "parts.py").read_text())
