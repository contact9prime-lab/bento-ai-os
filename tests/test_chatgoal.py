"""Which goal a chat is about, how it stands and what waits there, worked out by code (chatgoal.py)."""
import asyncio
import re
import time
from pathlib import Path

import pytest

from agentos import brief, chatgoal as cg, chatside, chattabs, goalnews, goals, goalwork, holds, phoneturn, policy, pursuit as pm, pursuitfree as pf, tools
from agentos.policy import PDP, PERM_HOLD_N, Principal
from tests.test_pursuit import World

ANA = Principal("subagent", "researcher")
ROOT = Path(__file__).resolve().parent.parent


@pytest.fixture()
def w(tmp_path, monkeypatch):
    w = World(tmp_path)
    w.cfg["sandbox"] = {"enabled": False}
    w.tb = tools.Toolbox(w.cfg, w.store)
    w.tb.pdp = PDP(w.cfg, w.store)
    monkeypatch.setattr(pf, "gap", lambda cfg: "")
    monkeypatch.setattr(tools, "sealed_gap", lambda cfg: "")
    return w


def goal(w, title="Fill the pottery classes", target="40 students on the class list", **kw):
    return goals.create(w.cfg, w.store, title, target=target, **kw)["goal"]


def working(w, **kw):
    g = goal(w, **kw)
    p = pm.create(w.cfg, w.store, {"title": g["title"], "target": g["target"], "limits": {}, "risks": [], "goal_id": g["id"]})
    return g, pm.get(w.store, p["id"])


def held(w, p, cid=""):
    pf.off(w.store, p["flow"]) if p else None
    for _ in range(PERM_HOLD_N):
        w.tb.pdp.decide(ANA, "tool.use", "tool:run_python", {"tool": "run_python", "args": {"code": "print(1)"}, "risk": "risky", "base_risk": "risky",
                                                             "flow": p["flow"] if p else "", "conversation_id": cid, "taint": [{"tool": "fetch_url"}]})


def say(w, cid, text, steps=None):
    """A turn as the server runs one: the person's message, what is heard, the answer, what its card is."""
    w.store.add_message(cid, "user", text)
    heard = cg.hear(w.cfg, w.store, cid, text)
    keep = cg.after(w.cfg, w.store, cid, text, steps)
    w.store.add_message(cid, "assistant", "…", {"goal": keep} if keep else None)
    return heard, keep


def test_the_reported_chat_ends_with_the_button_that_answers_it(w):
    g, p = working(w)
    held(w, p)
    cid = w.store.create_conversation("Hi")
    _, keep = say(w, cid, "how is the pottery classes goal going?")
    assert keep == {"id": g["id"]}, "only the id is kept: how it stands is read when it is drawn"
    c = cg.show(w.cfg, w.store, cid, keep)["goal"]
    assert c["title"] == g["title"] and c["now"] and c["waits"][0]["ask"]["kind"] == "hold" and c["waits"][0]["ask"]["title"] == "Let this goal run code?"
    assert say(w, cid, "where is the holdup in this case?")[1] == {"id": g["id"]}, "said without its name: the chat is about it now"
    line = goals.line(w.cfg, w.store, "where is the holdup?", cid)
    assert "WAITING FOR THEM: 1 thing, one of them a permission on hold" in line and "NEVER send them to Settings" in line and g["title"] in line
    pm.answer(w.store, c["waits"][0]["ask"]["id"], True)
    assert cg.show(w.cfg, w.store, cid, keep)["goal"]["waits"] == [], "answered: the same card asks nothing"
    assert w.store.quarantine_list() == [] and "WAITING FOR THEM" not in goals.line(w.cfg, w.store, "and now?", cid)


def test_a_chat_moves_to_the_goal_it_is_about(w):
    a, b = goal(w), goal(w, "Open a second studio", "keys in hand")
    cid = w.store.create_conversation("Hi")
    assert cg.of(w.store, cid) is None
    say(w, cid, "what's the weather like?")
    assert cg.of(w.store, cid) is None and cg.banner(w.cfg, w.store, cid) is None
    say(w, cid, "how far are the pottery classes?")
    assert cg.of(w.store, cid)["id"] == a["id"]
    n = cg.banner(w.cfg, w.store, cid)
    assert n["title"] == a["title"] and not n["own"]
    assert "Fill the pottery classes" in goals.line(w.cfg, w.store, "ok, and what about tomorrow?", cid), "whoever answers has its plan, with nothing named"
    say(w, cid, "and the second studio, where is that?")
    assert cg.of(w.store, cid)["id"] == b["id"], "naming another moves it"
    assert chatside.about(w.store, cid)["id"] == b["id"]
    row = next(c for c in chattabs.tag(w.store, w.store.list_conversations()) if c["id"] == cid)
    assert "goals" in row["tabs"] and row["about_goal"]["title"] == b["title"]


def test_the_agent_looking_a_goal_up_ties_the_chat(w):
    g, p = working(w)
    cid = w.store.create_conversation("Hi")
    _, keep = say(w, cid, "anything new?", [{"type": "tool", "name": "mcp__bento__goal_status", "args": {"goal": g["title"]}, "ok": True}])
    assert keep == {"id": g["id"]} and cg.of(w.store, cid)["id"] == g["id"]
    b = goal(w, "Open a second studio")
    other = w.store.create_conversation("Hi")
    both = [{"name": "goal_status", "args": {"goal": x["title"]}} for x in (g, b)]
    assert say(w, other, "give me everything", both)[1] is None and cg.of(w.store, other) is None, "two goals read is about neither"


def test_untied_by_the_person_it_stays_untied(w):
    g = goal(w)
    cid = w.store.create_conversation("Hi")
    say(w, cid, "how are the pottery classes?")
    assert cg.untie(w.store, cid) and cg.of(w.store, cid) is None
    say(w, cid, "the pottery classes again, how are they?")
    assert cg.of(w.store, cid) is None
    assert cg.tie(w.cfg, w.store, cid, g["id"], by_person=True) and cg.of(w.store, cid)["id"] == g["id"]


def test_a_goals_own_chat_is_never_moved(w):
    a, b = goal(w), goal(w, "Open a second studio")
    cid = goals.chat(w.store, a["id"])
    say(w, cid, "how is the second studio going?")
    assert cg.of(w.store, cid)["id"] == a["id"] and cg.banner(w.cfg, w.store, cid)["own"]


def test_a_wish_that_is_already_a_goal_is_asked_about_first(w):
    g = goal(w)
    cid = w.store.create_conversation("Hi")
    wish = "I want to get 40 students into my pottery classes by the end of February"
    assert goals.looks_like_goal(wish)
    heard, keep = say(w, cid, wish)
    assert heard["twin"]["id"] == g["id"] and keep == {"id": g["id"], "twin": True} and cg.show(w.cfg, w.store, cid, keep)["twin"]
    cid2 = w.store.create_conversation("Hi")
    w.store.add_message(cid2, "user", wish)
    cg.hear(w.cfg, w.store, cid2, wish)
    line = goals.line(w.cfg, w.store, wish, cid2)
    assert "THEY MAY ALREADY KEEP THIS GOAL" in line and "goal_save" not in line
    out = asyncio.run(w.tb.goal_save("Fill my pottery classes", target="40 students", _conv=cid2))
    assert out.startswith("[ask them first]") and len(goals.listing(w.store)) == 1, "no second one is made before they answer"
    w.store.add_message(cid2, "user", cg.OTHER)
    cg.hear(w.cfg, w.store, cid2, cg.OTHER)
    out = asyncio.run(w.tb.goal_save("Fill my evening pottery classes", target="40 students", _conv=cid2))
    assert out.startswith("Kept") and len(goals.listing(w.store)) == 2, "their word decides"
    assert cg.of(w.store, cid2)["title"] == "Fill my evening pottery classes"


def test_carry_on_with_that_one_ties_the_chat(w):
    g = goal(w)
    cid = w.store.create_conversation("Hi")
    say(w, cid, "I want to get 40 students into my pottery classes by the end of February")
    say(w, cid, "carry on with that one")
    assert cg.of(w.store, cid)["id"] == g["id"]
    assert not cg.show(w.cfg, w.store, cid, {"id": g["id"], "twin": True})["twin"], "the question is gone from the card"


def test_a_new_wish_with_nothing_like_it_is_made_as_before(w):
    goal(w)
    cid = w.store.create_conversation("Hi")
    wish = "I want to run a marathon by October"
    assert say(w, cid, wish)[1] is None and "THIS IS A GOAL" in goals.line(w.cfg, w.store, wish, cid)
    assert asyncio.run(w.tb.goal_save("Run a marathon", target="finish in October", _conv=cid)).startswith("Kept")


def test_a_company_that_isnt_open_isnt_opened_by_asking(w, monkeypatch):
    from agentos import company
    g = goal(w)
    w.store.db.execute("UPDATE goals SET space_id='sp1' WHERE id=?", (g["id"],))
    for active, want in ((False, ""), (True, "sp1")):
        monkeypatch.setattr(company, "of_space", lambda cfg, sid, a=active: {"id": "x", "active": a})
        cid = w.store.create_conversation("Hi")
        cg.tie(w.cfg, w.store, cid, g["id"])
        assert (w.store.get_conversation(cid)["space_id"] or "") == want


def test_a_chats_own_hold_is_asked_there(w, monkeypatch):
    monkeypatch.setattr(tools, "sealed_gap", lambda cfg: "no sandbox here")      # where it works, a chat's code simply runs sealed
    cid, other = w.store.create_conversation("Hi"), w.store.create_conversation("Hi")
    held(w, None, cid)
    keep = say(w, cid, "work out the total")[1]
    h = cg.show(w.cfg, w.store, cid, keep)["holds"][0]
    assert h["title"] == "Let researcher run code?" and "Settings" not in h["body"]
    assert say(w, other, "work out the total")[1] is None and cg.show(w.cfg, w.store, other, keep)["holds"] == [], "nobody else's chat shows it"
    holds.settle(w.store, holds.held(w.store))
    assert cg.show(w.cfg, w.store, cid, keep)["holds"] == []


def test_a_phone_gets_the_question_again_with_its_buttons(w):
    g, p = working(w)
    held(w, p)
    cid = w.store.create_conversation("Telegram")
    _, keep = say(w, cid, "what's the holdup with the pottery classes?")
    m = phoneturn.waits(w.store, w.cfg, "telegram", "7", cid, {"goal": keep})
    assert "Let this goal run code?" in m["text"] and [r[0]["text"] for r in m["rows"]][:2] == [holds.YES, holds.NO]
    m = phoneturn.waits(w.store, w.cfg, "whatsapp", "49", cid, {"goal": keep})
    assert "1" in m["text"] and holds.YES in m["text"]
    pick = goalnews.by_number(w.store, "whatsapp", "49", "1")
    assert pick["choice"] == holds.YES
    brief.act(w.store, pick["item"], pick["action"], pick["choice"])
    goals.brief_acted(w.cfg, w.store, w.store.brief_get(pick["item"]), pick["action"], pick["choice"])
    assert w.store.quarantine_list() == [] and phoneturn.waits(w.store, w.cfg, "telegram", "7", cid, {"goal": keep}) is None


def test_a_step_nobody_was_there_for_waits_too(w):
    g, p = working(w)
    brief.add(w.store, mission=p["flow"], run_id="r", kind="decide", title="It asked to write a file and nobody answered", options=["Do it now", "Not this time"], key="approval:write_file:x")
    assert cg.card(w.cfg, w.store, g["id"])["waits"][0]["brief"]["options"] == ["Do it now", "Not this time"]


def test_a_deleted_chat_takes_its_tie_with_it(w):
    g = goal(w)
    cid = w.store.create_conversation("Hi")
    cg.tie(w.cfg, w.store, cid, g["id"])
    w.store.delete_conversation(cid)
    assert cg.tied_index(w.store) == {}


def test_no_agent_can_answer_what_waits():
    for f in ("tools.py", "parts.py", "mcpbridge.py"):
        assert not re.search(r"holds\.(settle|answered)|chatgoal\.(tie|untie|show)", (ROOT / "agentos" / f).read_text()), f


def test_the_agent_saying_yes_for_them_releases_nothing(w):
    from agentos import parts
    g, p = working(w)
    held(w, p)
    holds.ask(w.cfg, w.store)
    for a in ({"action": "yes"}, {"say": "yes, let it run code"}):
        asyncio.run(parts.mission_tell(w.tb, g["title"], **a))
    assert w.store.quarantine_list() and [x["kind"] for x in pm.asks(w.store, p["id"])] == ["hold"]
