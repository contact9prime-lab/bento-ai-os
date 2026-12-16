"""A kind of work that needs an account: the lead asks which service the person has.

Asked for as "if I say I would like to trade in the stock with AI … find the list of MCP and
ask: do you have these accounts, Kite, INDmoney or Dhan, because you are in India. That
intuitiveness should be there. Similarly make a video using a character, so it gives the
option of Runway, Higgsfield". What these defend:

- a kind is named by whole words and written-out patterns, so ordinary sentences aren't one;
- the services are the person's country's first, each a probed catalogue entry or said to
  have none, and where the person is comes from the machine and is said;
- nothing is asked twice: a recorded way, a connected service and a named service each
  change the line, and the page's buttons are drawn only for a question that was asked;
- both leads read it first, find_tools says the same, and it connects nothing.
"""
import asyncio
import inspect
import re
from pathlib import Path

import pytest

from agentos import mcp_catalog, needs, ways
from agentos.memory import Store

ROOT = Path(__file__).resolve().parent.parent
IN = {"locale": {"country": "IN"}, "mcp_servers": {}, "providers": {"google": {}}}


@pytest.fixture
def store(tmp_path):
    return Store(str(tmp_path / "a.db"))


def test_the_requests_it_was_asked_for_are_read_as_their_kind():
    for text, kind in [("I would like to trade in the stock with AI", "trading"),
                       ("invest in stocks for me", "trading"), ("open a demat account", "trading"),
                       ("how is my portfolio doing", "trading"), ("what's the nifty at", "trading"),
                       ("make a video using my character", "video"), ("generate a reel for the launch", "video"),
                       ("create a logo for my bakery", "image"), ("design a flyer for the sale", "design"),
                       ("how did my ad spend do last week", "marketing")]:
        k = needs.kind_of(text)
        assert k and k["id"] == kind, (text, k and k["id"])


def test_ordinary_sentences_are_not_a_kind_of_work():
    for text in ["share this file with ada", "is it in stock?", "give me the options", "what's the weather",
                 "buy milk and sell the old sofa", "trade places with me", "film at eleven",
                 "make the table sortable", "create a folder for the sale", "what is the capital of India",
                 "design the database schema", ""]:
        assert needs.kind_of(text) is None, text


def test_the_persons_country_comes_first_and_another_countrys_broker_is_not_offered():
    d = needs.decide(IN, None, "I would like to trade in the stock with AI")
    names = [s["name"] for s in d["services"]]
    assert names[:3] == ["Zerodha Kite", "INDmoney", "Upstox"] and {"Dhan", "Groww"} <= set(names)
    assert "Alpaca" not in names, "a broker for the US is not offered in India"
    assert d["ask"] and d["where"] == {"country": "IN", "name": "India", "how": "their region setting"}
    us = needs.decide({"locale": {"country": "US"}, "providers": {}}, None, "help me trade stocks")
    assert [s["name"] for s in us["services"]] == ["Alpaca", "Interactive Brokers"]


def test_where_the_person_is_says_how_it_is_known(monkeypatch):
    from agentos import localeinfo
    monkeypatch.setattr(localeinfo, "detect", lambda: {"language": "", "country": "IN", "timezone": "Asia/Kolkata",
                                                       "city": "Kolkata", "units": "metric", "clock": "12h"})
    assert needs.where({})["how"] == "this machine's time zone"
    assert needs.where({"locale": {"country": "IN"}})["how"] == "their region setting"
    monkeypatch.setattr(localeinfo, "detect", lambda: {"language": "", "country": "", "timezone": "",
                                                       "city": "", "units": "", "clock": ""})
    d = needs.decide({"providers": {}}, None, "I want to trade stocks")
    assert "doesn't know which country" in needs.line(d)


def test_every_service_with_a_key_is_a_catalogue_entry_and_every_kind_is_a_row():
    kinds = {k["id"] for k in needs.KINDS}
    for key, row in needs.CATALOG_KINDS.items():
        assert mcp_catalog.get(key), f"{key} is not in the catalogue"
        assert set(row["kinds"]) <= kinds and row["aliases"]
    for k in needs.KINDS:
        assert needs.services(k["id"], "IN"), f"{k['id']} names no service"
        for p in k["strong"]:
            re.compile(p)
    # the three added with this, each probed before it went in (the catalogue's rule)
    for key in ("indmoney", "upstox", "runway"):
        e = mcp_catalog.get(key)
        assert e["remote_url"].startswith("https://mcp.") and e["auth"] == "oauth"
    src = (ROOT / "agentos" / "mcp_catalog.py").read_text()
    assert src.count("Probed live 2026-12-16") == 3


def test_the_line_asks_names_them_in_order_and_says_how_each_is_connected():
    d = needs.decide(IN, None, "I would like to trade in the stock with AI")
    ln = needs.line(d, "mcp__bento__")
    assert ln.lstrip().startswith("THIS KIND OF WORK NEEDS AN ACCOUNT")
    assert "ask the person in this reply which of these they have an account with" in ln
    assert ln.index("Zerodha Kite") < ln.index("INDmoney") < ln.index("Upstox") < ln.index("Dhan")
    assert "(they are in India, by their region setting)" in ln
    assert 'INDmoney "com.indmoney/indmoney"' in ln and "mcp__bento__install_mcp_server" in ln
    assert "For Dhan, Groww or Interactive Brokers Bento has no checked connector" in ln
    assert "mcp__bento__discover_mcp_servers" in ln and "mcp__bento__remember_way" in ln
    assert "Never place, change or cancel one they did not ask for" in ln, "an order is the person's money"
    assert "https://" not in ln, "no address is ever in the line"
    assert len(ln) < 2000
    assert needs.offer(d) == needs.OFFER and needs.offer(None) == frozenset()


def test_a_connected_service_is_used_and_nobody_is_asked():
    cfg = {**IN, "mcp_servers": {"indmoney": {"url": "x"}}}
    d = needs.decide(cfg, None, "I would like to trade in the stock with AI", live={"indmoney": "connected"})
    ln = needs.line(d)
    assert not d["ask"] and d["connected"] == ["INDmoney"]
    assert "INDmoney is connected here: use its tools (mcp_indmoney_*)." in ln and "Don't ask which" in ln
    # set up but waiting for a sign-in is not "connected", and the line says where it waits
    d = needs.decide(cfg, None, "I want to trade stocks", live={"indmoney": "authorizing"})
    assert d["ask"] and "waiting for the person" in needs.line(d)
    assert needs.decide(cfg, None, "I want to trade stocks", live={})["ask"], "set up and not started"
    off = {**IN, "mcp_servers": {"indmoney": {"url": "x", "enabled": False}}}
    assert needs.decide(off, None, "I want to trade stocks")["ask"]
    # a terminal has no running servers: set up is all it can say, and it says that
    assert "INDmoney              set up here" in needs.text(cfg)
    assert not needs.decide(cfg, None, "I want to trade stocks")["ask"]


def test_the_persons_answer_is_read_as_the_answer_only_where_it_was_asked(store):
    cid = store.create_conversation("Trading")
    store.add_message(cid, "user", "I would like to trade in the stock with AI")
    store.add_message(cid, "assistant", "Which of these do you have an account with?",
                      {"needs": {"kind": "trading", "options": []}})
    assert needs.was_asked(store, cid) == "trading"
    d = needs.decide(IN, store, "I have an account with INDmoney. Connect it.", conversation_id=cid)
    assert d["kind"] == "trading" and d["named"]["name"] == "INDmoney" and not d["ask"]
    ln = needs.line(d)
    assert "The person named INDmoney" in ln and "Connect it now" in ln and "com.indmoney/indmoney" in ln
    d = needs.decide(IN, store, "I use dhan", conversation_id=cid)
    assert d["named"]["name"] == "Dhan" and "no checked connector" in needs.line(d)
    assert needs.decide(IN, store, "I don't have an account with any of these.", conversation_id=cid) is None
    # "kite", "runway" and "replicate" are ordinary words in every other chat
    other = store.create_conversation("Weekend")
    store.add_message(other, "assistant", "What shall we plan?")
    for text in ("kite flying is fun", "the runway was wet", "can you replicate the bug", "I have INDmoney"):
        assert needs.decide(IN, store, text, conversation_id=other) is None, text
        assert needs.decide(IN, None, text) is None, text
    # with the kind's own words beside it, a name is read anywhere
    d = needs.decide(IN, None, "show my portfolio from indmoney")
    assert d["named"]["name"] == "INDmoney"
    # once they answered and the lead said something else, the question is over
    store.add_message(cid, "assistant", "INDmoney is connected.")
    assert needs.decide(IN, store, "kite", conversation_id=cid) is None


def test_a_recorded_way_speaks_and_this_stays_quiet(store):
    assert needs.decide(IN, store, "I would like to trade in the stock with AI")["ask"]
    ways.set_way(store, "stock trading", "mcp:zerodha-kite", said="the person chose")
    assert needs.decide(IN, store, "I would like to do some stock trading") is None


def test_bentos_own_tool_is_started_and_the_services_are_only_mentioned():
    d = needs.decide(IN, None, "create a logo for my bakery")
    ln = needs.line(d)
    assert not d["ask"] and d["native"] == {"tool": "generate_image", "ready": True, "why": ""}
    assert "You can do it here with generate_image" in ln and "Start it here" in ln and "Canva" in ln
    # video has a tool of its own that needs a key: without it, the services are asked about
    d = needs.decide(IN, None, "make a video using my character")
    assert d["ask"] and d["native"]["ready"] is False
    ln = needs.line(d)
    assert "Higgsfield, Runway, Replicate or fal" in ln and "generate_video isn't set up" in ln
    ready = {**IN, "providers": {"google": {"api_key": "k"}}}
    d = needs.decide(ready, None, "make a video using my character")
    assert not d["ask"] and "You can do it here with generate_video" in needs.line(d)


def test_buttons_are_only_for_a_question_that_was_asked():
    d = needs.decide(IN, None, "I would like to trade in the stock with AI")
    asked = "Which of these do you have an account with? Zerodha Kite, INDmoney, or Dhan?"
    opts = needs.asked_in(asked, d)
    assert [o["name"] for o in opts] == ["Zerodha Kite", "INDmoney", "Dhan"]
    pub = needs.public(d, opts)
    assert pub["kind"] == "trading" and pub["country"] == "India"
    assert pub["options"][0] == {"name": "Zerodha Kite", "catalog": True,
                                 "note": "reads your account and prices; its hosted connector can't place orders"}
    assert pub["options"][2]["catalog"] is False
    assert "registry" not in str(pub) and "http" not in str(pub), "no address reaches the page"
    assert needs.asked_in("A mutual fund pools money from many investors.", d) == []
    assert needs.asked_in("You could use Zerodha Kite.", d) == [], "one name is not the question"
    con = needs.decide({**IN, "mcp_servers": {"indmoney": {"url": "x"}}}, None, "how is my portfolio doing")
    assert needs.asked_in(asked, con) == [], "nothing to ask when one is connected"


def test_both_leads_read_it_first_and_find_tools_says_the_same():
    agent = (ROOT / "agentos" / "agent.py").read_text()
    assert "_needs.line(getattr(self, \"_needs\", None)) + lead" in agent, "before who does the work"
    assert "self._pinned_tools |= _needs.offer(self._needs)" in agent
    route = agent[agent.index("    def _route("):agent.index("    async def _system(")]
    assert "self._needs = None" in route and "PERSON_SURFACES" in route, "only the person's own lead"
    door = (ROOT / "agentos" / "executors.py").read_text()
    a, b = door.index("def open_team_door("), door.index("def _pool_note(")
    body = door[a:b]
    assert body.index("_needs.line(") < body.index("route = _ways.line("), "a recorded way goes in front of it"
    assert '"delegate" in door and not only and text' in body, "never a linked team's or a Zero's task"
    tools = (ROOT / "agentos" / "tools.py").read_text()
    ft = tools[tools.index("    async def find_tools("):tools.index("    async def discover_skills(")]
    assert "_needs.tool_text(kind)" in ft and "cands = [] if kind else" in ft
    src = inspect.getsource(needs)
    for word in ("import httpx", "import requests", "import urllib", "import asyncio", ".install_mcp_server("):
        assert word not in src, f"needs.py reads; it never does ({word})"


def test_find_tools_answers_with_the_services(tmp_path, monkeypatch):
    from agentos import tools as toolsmod
    st = Store(str(tmp_path / "t.db"))
    tb = toolsmod.Toolbox(dict(IN, workspace=str(tmp_path), providers={"google": {}}), st)
    out = asyncio.run(tb.find_tools("trade in the stock market"))
    assert "This is trading and investing, which needs an account with a broker." in out
    assert "The person is in India" in out
    assert 'Zerodha Kite (for their country): one step to connect: install_mcp_server "trade.kite/zerodha-kite"' in out
    assert "Dhan (for their country): no checked connector: look with discover_mcp_servers" in out
    assert "Ask the person which of these they have an account with" in out
    assert out.count("trade.kite/zerodha-kite") == 1, "not listed a second time by the word match"


def test_the_reply_that_asked_carries_the_buttons_and_the_page_draws_them():
    srv = (ROOT / "agentos" / "server.py").read_text()
    assert '_needsmod.asked_in(result.get("content") or "", _nd)' in srv
    assert '**({"needs": needs_pub} if needs_pub else {})' in srv
    assert srv.index('await evsend({"type": "needs", **needs_pub})') < srv.index("# the slot is free: whatever the user queued")
    js = (ROOT / "agentos" / "ui" / "src" / "js" / "10g-needs.js").read_text()
    assert "innerHTML" not in js, "a service's name is drawn as text"
    assert "input.value=text;send()" in js, "a button only types the answer and sends it"
    assert "fetch(" not in js and "api(" not in js, "the page connects nothing"
    ws = (ROOT / "agentos" / "ui" / "src" / "js" / "09-websocket.js").read_text()
    assert "case 'needs':" in ws and "needsLive(ev,_cid,_cur)" in ws
    chat = (ROOT / "agentos" / "ui" / "src" / "js" / "10-chat.js").read_text()
    assert "needsRestore(cid,d.messages)" in chat
    css = (ROOT / "agentos" / "ui" / "src" / "css" / "47e-needs.css").read_text()
    assert "min-height:var(--tap" in css, "a button is a fingertip tall"
    built = (ROOT / "agentos" / "ui" / "index.html").read_text()
    assert "function needsRow(" in built and ".needs-row{" in built


def test_the_terminal_reads_the_same_table():
    out = needs.text(IN)
    assert out.startswith("Services by kind of work, for India (from your region setting).")
    assert "INDmoney              one step to connect" in out and "Dhan                  looked for when you ask" in out
    assert "Bento itself          ready" in out
    assert needs.text(IN, "video").count("\n") < out.count("\n")
    main = (ROOT / "agentos" / "__main__.py").read_text()
    assert 'verb("services"' in main and '_services_cli(args)' in main


def test_the_card_for_a_checked_service_says_what_it_is(tmp_path):
    """The card said "downloads and runs external code" over a body that said nothing runs on
    this machine. A server on Bento's own list is an address the person signs in to."""
    from agentos import tools as toolsmod
    tb = toolsmod.Toolbox(dict(IN, workspace=str(tmp_path)), Store(str(tmp_path / "r.db")))
    risk, why = tb.risk_of("install_mcp_server", {"registry_name": "com.indmoney/indmoney"})
    assert risk == "risky" and "checked list" in why and "sign in" in why and "runs external code" not in why
    risk, why = tb.risk_of("install_mcp_server", {"registry_name": "io.somebody/unknown"})
    assert risk == "risky" and "runs external code" in why
    assert "install_mcp_server" in toolsmod.ALWAYS_ASK, "connecting is the person's, every time"
