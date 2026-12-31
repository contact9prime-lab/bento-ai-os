"""An incognito chat (incognito.py): nothing personal is read, nothing is learned, and it is chosen before the first message."""
import asyncio
from pathlib import Path

from agentos import gaps, incognito, knowledge, lately, phonesessions, turncontext as tc
from tests.test_turncontext import home, told      # noqa: F401  the same lived-in home

ROOT = Path(incognito.__file__).parent


def test_it_is_told_nothing_personal_and_offered_no_way_to_it(home):      # noqa: F811
    cfg, st = home
    cid = st.create_conversation("x")
    q = "Should I open a second pottery studio?"
    before, names = told(cfg, st, q, cid)
    assert "Sunday" in before.context and "remember" in names
    assert incognito.choose(st, cid, True) == ""
    env, names = told(cfg, st, q, cid)
    for x in ("Sunday", "Maya", "Fill the pottery", "weekly-numbers", "Your soul", "=== ", "principles"):
        assert x not in env.context, x
    assert incognito.NOTE in env.context and not names & incognito.PERSONAL
    assert {"show_scene", "browser_open", "make_document"} <= names, "what isn't personal still works"
    assert env.told["memories"] == env.told["skills"] == 0 and tc.in_words(env.told).startswith("Incognito")


def test_the_built_in_brain_is_told_the_same(home):      # noqa: F811
    from agentos.agent import Agent
    from agentos.tools import Toolbox
    cfg, st = home
    cid = st.create_conversation("x")
    incognito.mark(st, cid)

    async def quiet(_e):
        pass
    a = Agent(cfg, Toolbox(cfg, st), "x/y", quiet, None, conversation_id=cid, surface="gui")
    a._route("Should I open a second studio?")
    text = asyncio.run(a._system("Should I open a second studio?"))
    assert "Sunday" not in text and "Maya" not in text and incognito.NOTE in text and a._dispatch is None
    assert not {t["name"] for t in a._tools_offered()} & incognito.PERSONAL
    out = asyncio.run(a.call_tool("recall", {"query": "Sunday"}))
    assert "incognito" in str(out[0]) and "Sunday" not in str(out[0]).replace("Sunday\"", "")


def test_it_teaches_nothing_and_isnt_looked_up(home, monkeypatch):      # noqa: F811
    cfg, st = home
    cid = st.create_conversation("Selling the studio")
    incognito.mark(st, cid)
    st.add_message(cid, "user", "I might sell the studio next year, what is it worth?")
    st.add_message(cid, "assistant", "It depends.")
    asked = []
    monkeypatch.setattr(knowledge, "_ask", lambda *a, **k: asked.append(a), raising=False)
    n = len(st.search_memories("", limit=500))
    asyncio.run(knowledge.extract_from_turn(cfg, st, cid, "I might sell the studio", "It depends."))
    assert not asked and len(st.search_memories("", limit=500)) == n
    assert "sell the studio" not in lately.words(cfg, st, 14, "", "", "")[0]
    assert not [g for g in (gaps.scan(st) or {}).get("gaps", []) if g.get("cid") == cid]


def test_it_is_chosen_before_the_first_message(home):      # noqa: F811
    _, st = home
    cid = st.create_conversation("x")
    st.add_message(cid, "user", "hello")
    assert incognito.choose(st, cid, True) == incognito.LATE and not incognito.on(st, cid)
    assert incognito.choose(st, "nope", True) == "no such conversation" and not incognito.on(None, cid)


def test_a_phone_has_it_and_no_tool_does(home):      # noqa: F811
    _, st = home
    got = phonesessions.handle(st, "telegram", "55", "Ada", "", "/incognito")
    assert incognito.on(st, got["cid"]) and "Learns nothing" in got["say"].capitalize() or "learns nothing" in got["say"]
    again = phonesessions.handle(st, "telegram", "55", "Ada", got["cid"], "/new later")
    assert not incognito.on(st, again["cid"])
    for f in ("tools.py", "parts.py"):
        assert "incognito" not in (ROOT / f).read_text()


def test_the_page_says_it_and_asks_the_server():
    js = (ROOT / "ui/src/js/10q-incognito.js").read_text()
    assert "innerHTML" not in js and "INCOG_WORDS" in js
    assert "incognito:incogTake()" in (ROOT / "ui/src/js/10-chat.js").read_text()
    assert "min-height:44px" in (ROOT / "ui/src/css/56b-incognito.css").read_text()
