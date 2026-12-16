"""A kind of work that needs an account: the agent searches for the services, then asks.

Asked for as "if I say I would like to trade in the stock with AI … find the list of MCP and
ask: do you have these accounts, Kite, INDmoney or Dhan, because you are in India. That
intuitiveness should be there. Similarly make a video using a character, so it gives the
option of Runway, Higgsfield", and then, of a first cut that answered from a typed table,
"the idea is not to say these are a fixed catalogue which are there, but they should be able
to search". What these defend:

- a kind is named by whole words and written-out patterns, so ordinary sentences aren't one;
- the list of services comes from a search (find_services): the names the agent gives plus
  the ones Bento already checked, each looked for in the catalogue, the registry, npm and
  GitHub, and a hit has to name the service, not merely contain its letters;
- each hit says whose it is (checked, the service's own, somebody else's, a repository),
  and anything from outside holds the turn like any outside read;
- nothing is asked twice: a recorded way, a connected service and a named service each
  change the line, and the page's buttons are drawn only for a question that was asked;
- both leads read it first, any kind of work is covered by a standing rule, and it connects
  nothing.
"""
import asyncio
import inspect
import re
from pathlib import Path

import pytest

from agentos import mcp_catalog, mcp_store, needs, servicefind, ways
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
    assert "doesn't know their country: ask that too" in needs.line(d)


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


def test_the_line_says_to_search_first_and_then_ask():
    d = needs.decide(IN, None, "I would like to trade in the stock with AI")
    ln = needs.line(d, "mcp__bento__")
    assert ln.lstrip().startswith("THIS KIND OF WORK NEEDS AN ACCOUNT")
    assert "First call mcp__bento__find_services" in ln and 'work="trading and investing"' in ln
    assert "people in India (where they are, by their region setting)" in ln
    assert "up to ten" in ln and "add the others you know" in ln, "the head start is never the whole list"
    assert "Bento has a checked connector for Zerodha Kite, INDmoney and Upstox" in ln
    assert "searches Bento's checked list, the public MCP registry, npm and GitHub" in ln
    assert ln.index("find_services") < ln.index("ask the person which of them they have an account with")
    assert "written by somebody else or when nothing was found" in ln
    assert "mcp__bento__remember_way" in ln
    assert "Never place, change or cancel one they did not ask for" in ln, "an order is the person's money"
    assert "https://" not in ln and "registry_name" not in ln, "how to connect comes from the search"
    assert len(ln) < 1700
    assert "find_services" in needs.offer(d) and needs.offer(None) == frozenset()


def test_any_other_kind_of_work_is_covered_by_a_standing_rule():
    assert needs.decide(IN, None, "send this month's invoices from my accounting software") is None
    note = needs.general_note("mcp__bento__")
    assert "mcp__bento__find_services" in note and "people in their country use" in note
    assert "don't build a replacement" in note and "connect only the one they name" in note
    assert len(note) < 700


def test_a_connected_service_is_used_and_nobody_is_asked():
    cfg = {**IN, "mcp_servers": {"indmoney": {"url": "x"}}}
    d = needs.decide(cfg, None, "I would like to trade in the stock with AI", live={"indmoney": "connected"})
    ln = needs.line(d)
    assert not d["ask"] and d["connected"] == ["INDmoney"]
    assert "INDmoney is connected here: use its tools (mcp_indmoney_*)." in ln and "Don't ask which" in ln
    # set up but waiting for a sign-in is not "connected": the search is asked for, and says so
    d = needs.decide(cfg, None, "I want to trade stocks", live={"indmoney": "authorizing"})
    assert d["ask"] and "find_services" in needs.line(d)
    assert needs.decide(cfg, None, "I want to trade stocks", live={})["ask"], "set up and not started"
    off = {**IN, "mcp_servers": {"indmoney": {"url": "x", "enabled": False}}}
    assert needs.decide(off, None, "I want to trade stocks")["ask"]
    # a terminal has no running servers: set up is all it can say, and it says that
    assert "INDmoney              set up here" in needs.text(cfg)
    assert not needs.decide(cfg, None, "I want to trade stocks")["ask"]


ASKED = {"kind": "trading", "label": "trading and investing", "country": "India", "options": [
    {"name": "INDmoney", "catalog": True, "kind": "checked", "how": "com.indmoney/indmoney", "note": ""},
    {"name": "Dhan", "catalog": False, "kind": "github", "how": "github:somebody/dhan-mcp-server", "note": ""},
    {"name": "Angel One", "catalog": False, "kind": "npm", "how": "npm:angel-one-mcp", "note": ""},
    {"name": "5paisa", "catalog": False, "kind": "none", "how": "", "note": "no connector found"}]}


def test_the_persons_answer_is_read_from_what_the_search_found_and_only_where_it_was_asked(store):
    cid = store.create_conversation("Trading")
    store.add_message(cid, "user", "I would like to trade in the stock with AI")
    store.add_message(cid, "assistant", "Which of these do you have an account with?", {"needs": ASKED})
    assert needs.was_asked(store, cid)["kind"] == "trading"
    d = needs.decide(IN, store, "I have an account with INDmoney. Connect it.", conversation_id=cid)
    assert d["kind"] == "trading" and d["named"]["name"] == "INDmoney" and not d["ask"]
    ln = needs.line(d)
    assert "The person named INDmoney" in ln and "Connect it now" in ln
    assert 'install_mcp_server with registry_name "com.indmoney/indmoney" (Bento checked this one)' in ln
    # a service the agent thought of, found as somebody else's package: said as that
    ln = needs.line(needs.decide(IN, store, "angel one", conversation_id=cid))
    assert 'registry_name "npm:angel-one-mcp"' in ln and "somebody else wrote this one and it runs on this machine" in ln
    ln = needs.line(needs.decide(IN, store, "I use dhan", conversation_id=cid))
    assert "GitHub repository (github:somebody/dhan-mcp-server)" in ln and "add_mcp_server on their yes" in ln
    ln = needs.line(needs.decide(IN, store, "5paisa", conversation_id=cid))
    assert "No connector is known for it yet" in ln and "find_services" in ln
    assert needs.decide(IN, store, "I don't have an account with any of these.", conversation_id=cid) is None
    # "kite", "runway" and "replicate" are ordinary words in every other chat
    other = store.create_conversation("Weekend")
    store.add_message(other, "assistant", "What shall we plan?")
    for text in ("kite flying is fun", "the runway was wet", "can you replicate the bug", "I have INDmoney"):
        assert needs.decide(IN, store, text, conversation_id=other) is None, text
        assert needs.decide(IN, None, text) is None, text
    # with the kind's own words beside it, a name Bento knows is read anywhere
    assert needs.decide(IN, None, "show my portfolio from indmoney")["named"]["name"] == "INDmoney"
    # once they answered and the lead said something else, the question is over
    store.add_message(cid, "assistant", "INDmoney is connected.")
    assert needs.decide(IN, store, "dhan", conversation_id=cid) is None


def test_a_recorded_way_speaks_and_this_stays_quiet(store):
    assert needs.decide(IN, store, "I would like to trade in the stock with AI")["ask"]
    ways.set_way(store, "stock trading", "mcp:zerodha-kite", said="the person chose")
    assert needs.decide(IN, store, "I would like to do some stock trading") is None


def test_bentos_own_tool_is_started_and_the_services_are_only_mentioned():
    d = needs.decide(IN, None, "create a logo for my bakery")
    ln = needs.line(d)
    assert not d["ask"] and d["native"] == {"tool": "generate_image", "ready": True, "why": ""}
    assert "You can do it here with generate_image: start it here" in ln and "Canva" in ln
    assert "find_services looks for others" in ln
    # video has a tool of its own that needs a key: without it, the search is asked for
    d = needs.decide(IN, None, "make a video using my character")
    assert d["ask"] and d["native"]["ready"] is False
    ln = needs.line(d)
    assert "find_services" in ln and "Higgsfield, Runway, Replicate and fal" in ln
    assert "generate_video isn't set up" in ln
    ready = {**IN, "providers": {"google": {"api_key": "k"}}}
    d = needs.decide(ready, None, "make a video using my character")
    assert not d["ask"] and "You can do it here with generate_video" in needs.line(d)


def test_buttons_are_for_the_services_the_search_found_and_the_reply_named():
    d = needs.decide(IN, None, "I would like to trade in the stock with AI")
    asked = "Which of these do you have an account with? INDmoney, Dhan, Angel One, or 5paisa?"
    opts = needs.asked_in(asked, d, ASKED)
    assert [o["name"] for o in opts] == ["INDmoney", "Dhan", "Angel One", "5paisa"], \
        "Angel One and 5paisa came from the search, not from any table"
    pub = needs.public("trading", "trading and investing", "India", opts)
    assert pub["options"][0] == {"name": "INDmoney", "catalog": True, "kind": "checked",
                                 "how": "com.indmoney/indmoney", "note": ""}
    assert pub["options"][3]["kind"] == "none"
    assert "http" not in str(pub), "a registry name, never an address"
    assert needs.asked_in("A mutual fund pools money from many investors.", d, ASKED) == []
    assert needs.asked_in("You could use INDmoney.", d, ASKED) == [], "one name is not the question"
    # with no search in this turn, the names Bento already knew are read from the reply
    opts = needs.asked_in("Zerodha Kite, INDmoney or Dhan: which do you have?", d)
    assert [o["name"] for o in opts] == ["Zerodha Kite", "INDmoney", "Dhan"] and opts[0]["catalog"] is True
    con = needs.decide({**IN, "mcp_servers": {"indmoney": {"url": "x"}}}, None, "how is my portfolio doing")
    assert needs.asked_in("Zerodha Kite, INDmoney or Dhan?", con) == [], "nothing to ask when one is set up"


def test_what_a_search_found_is_kept_for_its_chat_for_a_while():
    res = {"kind": "trading", "label": "trading and investing", "where": {"name": "India"},
           "services": [{"name": "INDmoney", "note": "", "local": True,
                         "hits": [{"kind": "checked", "registry_name": "com.indmoney/indmoney", "remote": True,
                                   "needs": []}]},
                        {"name": "5paisa", "note": "", "local": False, "hits": []}]}
    needs.remember_found("ada", "c1", res, now=1000.0)
    got = needs.found("ada", "c1", now=1100.0)
    assert [o["name"] for o in got["options"]] == ["INDmoney", "5paisa"] and got["country"] == "India"
    assert got["options"][0]["catalog"] is True and got["options"][1]["kind"] == "none"
    assert needs.found("ada", "c1", since=1001.0, now=1100.0) is None, "an earlier turn's search draws no buttons"
    assert needs.found("ada", "c1", now=1000.0 + needs.FOUND_TTL + 1) is None
    assert needs.found("grace", "c1", now=1100.0) is None, "another account's chat"
    needs.remember_found("ada", "", res)
    assert ("ada", "") not in needs._FOUND, "no chat, nothing kept"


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
    assert "_needs.general_note(prefix)" in door and "+ _needs.general_note()" in agent, "any kind of work"
    assert "find_services" in door[door.index("CAPABILITY_DOOR_TOOLS ="):door.index("CAPABILITY_DOOR_TOOLS =") + 200]
    assert '"delegate" in door and not only and text' in body, "never a linked team's or a Zero's task"
    tools = (ROOT / "agentos" / "tools.py").read_text()
    ft = tools[tools.index("    async def find_tools("):tools.index("    async def discover_skills(")]
    assert "_needs.tool_text(kind)" in ft and "cands = [] if kind else" in ft
    assert "find_services searches the" in ft, "the head start points at the search"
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
    assert '_needsmod.asked_in(result.get("content") or "", _nd, _fd)' in srv
    assert "_needsmod.found(owner, cid, since=_turn_t0)" in srv, "only a search made in this turn"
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
    assert "servicefind.search(cfg, store, words, names)" in main and '"--names"' in main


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


# ---- the search (servicefind.py), with the registry, npm and GitHub stood in ----------------

def _cand(rn, desc="", remote=True, env=(), **more):
    return {"key": rn.split("/")[-1].replace("npm:", "").replace("github:", ""), "registry_name": rn,
            "description": desc, "remote_url": "https://x" if remote else "", "env": list(env),
            "homepage": more.pop("homepage", ""), **more}


REGISTRY = {
    "dhan": [_cand("com.dhanvrit/dhanvrit", "Dhanvrit wealth notes")],
    "angel one": [_cand("com.oroboros-design.angel/base-token-audit", "Audit a token on Base")],
    "upstoxx": [],
    "zoho books": [_cand("co.lumman/books", "Bookkeeping for small shops")],
    "acme": [_cand("com.acme/acme", "Acme's own server"), _cand("io.github.somebody/acme-tools", "Tools for Acme")],
    "stock trading": [_cand("ai.alphabazaar/arena", "Paper-trading arena for AI agents")],
}
DEEP = {
    "dhan": [_cand("github:somebody/dhan-mcp-server", "MCP server for Dhan", remote=False, agentic=True,
                   homepage="https://github.com/somebody/dhan-mcp-server"),
             _cand("npm:@mseep/turtlestack-lite", "Brokers: Kite, Groww, Dhan", remote=False)],
    "angel one": [_cand("npm:angel-one-mcp", "MCP server for Angel One SmartAPI", remote=False)],
    "razorpay": [_cand("npm:@razorpay/blade-mcp", "MCP server for Blade", remote=False),
                 _cand("github:razorpay/razorpay-mcp-server", "Razorpay's MCP server", remote=False, agentic=True)],
}


@pytest.fixture
def fake_search(monkeypatch):
    asked = {"any": [], "deep": []}

    async def search_any(query, limit=30, store=None):
        asked["any"].append(query)
        return list(REGISTRY.get(query.lower(), []))

    async def search_deep(query, limit=12, exclude=None):
        asked["deep"].append(query)
        return [c for c in DEEP.get(query.lower(), []) if c["registry_name"] not in (exclude or set())]

    monkeypatch.setattr(mcp_store, "search_any", search_any)
    monkeypatch.setattr(mcp_store, "search_deep", search_deep)
    return asked


def _find(work, names, cfg=IN, live=None):
    return asyncio.run(servicefind.search(cfg, None, work, names, live))


def test_a_hit_has_to_name_the_service_not_contain_its_letters(fake_search):
    res = _find("stock trading", "Dhan, Angel One, 5paisa")
    by = {r["name"]: r for r in res["services"]}
    dhan = [h["registry_name"] for h in by["Dhan"]["hits"]]
    assert "com.dhanvrit/dhanvrit" not in dhan, "'dhanvrit' is not Dhan"
    assert dhan[0] == "github:somebody/dhan-mcp-server", "named for it beats one that only mentions it"
    assert "npm:@mseep/turtlestack-lite" in dhan
    assert [h["registry_name"] for h in by["Angel One"]["hits"]] == ["npm:angel-one-mcp"], \
        "a server under a sub-domain called 'angel' is not Angel One"
    assert by["5paisa"]["hits"] == []
    out = servicefind.text(res)
    assert "5paisa: no connector found anywhere" in out
    assert "a GitHub repository somebody else wrote: read its README first" in out
    assert "an npm package written by somebody else; it would run on this machine" in out


def test_what_bento_already_checked_goes_into_every_search_for_its_kind(fake_search):
    res = _find("stock trading", "Dhan")          # the agent named one; the checked three still appear
    names = [r["name"] for r in res["services"]]
    assert names[:3] == ["Zerodha Kite", "INDmoney", "Upstox"] and "Dhan" in names
    kite = res["services"][0]["hits"][0]
    assert kite["kind"] == "checked" and kite["registry_name"] == "trade.kite/zerodha-kite"
    assert "zerodha" not in " ".join(fake_search["any"]).lower(), "a checked one costs no network call"
    assert _find("stock trading", "kite, zerodha")["services"][0]["name"] == "Zerodha Kite", "aliases are one service"
    us = _find("stock trading", "", {"locale": {"country": "US"}, "providers": {}})
    assert "Zerodha Kite" not in [r["name"] for r in us["services"]], "another country's broker is not added"


def test_who_published_it_is_read_from_the_namespace_exactly(fake_search):
    res = _find("billing", "Acme, Razorpay, Zoho Books")
    by = {r["name"]: r for r in res["services"]}
    assert by["Acme"]["hits"][0]["kind"] == "vendor" and by["Acme"]["hits"][0]["registry_name"] == "com.acme/acme"
    assert by["Acme"]["hits"][1]["kind"] == "registry", "io.github.somebody is somebody"
    rz = by["Razorpay"]["hits"]
    assert rz[0]["official"] and rz[0]["kind"] == "npm"
    assert "an npm package from the service itself" in servicefind.text(res)
    assert by["Zoho Books"]["hits"] == [], "'books' alone is not Zoho Books"
    for rn, own in [("com.upstox/upstox", "upstox"), ("io.github.ada/x", "ada"),
                    ("com.example-design.angel/tool", "example-design"), ("github:zerodha/kite-mcp", "zerodha"),
                    ("npm:@razorpay/blade-mcp", "razorpay"), ("npm:mcp-uber", "")]:
        assert servicefind._owner({"registry_name": rn}) == own, rn


def test_a_kind_of_work_nobody_typed_into_a_table_is_searched_all_the_same(fake_search):
    res = _find("book a cab", "Uber; Ola and Rapido")
    assert res["kind"] == "" and [r["name"] for r in res["services"]] == ["Uber", "Ola", "Rapido"]
    assert set(fake_search["any"]) >= {"Uber", "Ola", "Rapido", "book a cab"}
    assert "Looked for services for 'book a cab', for someone in India" in servicefind.text(res)
    res = _find("stock trading", "")
    assert [h["registry_name"] for h in res["others"]] == ["ai.alphabazaar/arena"]
    assert "nobody named these" in servicefind.text(res)
    assert len(_find("x", ", ".join(f"Service{i}" for i in range(30)))["services"]) == servicefind.MAX_NAMES


def test_connected_and_waiting_are_said_and_a_slow_source_never_raises(fake_search, monkeypatch):
    cfg = {**IN, "mcp_servers": {"indmoney": {"url": "x"}}}
    res = _find("stock trading", "", cfg, {"indmoney": "connected"})
    ind = next(r for r in res["services"] if r["name"] == "INDmoney")
    assert ind["hits"][0]["kind"] == "connected"
    out = servicefind.text(res)
    assert "INDmoney is connected: use it and don't ask which service." in out
    res = _find("stock trading", "", cfg, {"indmoney": "authorizing"})
    assert next(r for r in res["services"] if r["name"] == "INDmoney")["hits"][0]["kind"] == "waiting"
    # a terminal has no running servers: "set up here" is all it can say, and it says that
    res = _find("stock trading", "Dhan, 5paisa", cfg, None)
    rep = servicefind.report(res)
    assert rep.startswith("Services for 'stock trading', for India (from your region setting).")
    assert "INDmoney            set up here" in rep and "5paisa              nothing found" in rep
    assert "a GitHub repository by somebody else; read before adding   github:somebody/dhan-mcp-server" in rep
    assert "Say so plainly" not in rep and "the person" not in rep, "this one is read by the person"

    async def boom(*a, **k):
        raise RuntimeError("the registry is down")
    monkeypatch.setattr(mcp_store, "search_any", boom)
    monkeypatch.setattr(mcp_store, "search_deep", boom)
    res = _find("stock trading", "Dhan")
    assert next(r for r in res["services"] if r["name"] == "Dhan")["hits"] == []
    assert res["services"][0]["hits"][0]["kind"] == "checked", "the checked list needs no network"


def test_the_tool_keeps_what_it_found_for_the_chat_and_holds_the_turn_for_outside_words(fake_search, tmp_path):
    from agentos import agent as agentmod, executors, policy, toolscope
    from agentos import tools as toolsmod
    tb = toolsmod.Toolbox(dict(IN, workspace=str(tmp_path)), Store(str(tmp_path / "t.db")))
    out = asyncio.run(tb.find_services("stock trading", "Dhan, Angel One", _conv="chat1"))
    assert out.startswith(toolsmod.TAINTED_REPLY), "a registry entry is whatever its publisher wrote"
    assert "ask the person, in your reply, which of these they have an account with" in out
    got = needs.found("", "chat1")
    assert [o["name"] for o in got["options"]][:3] == ["Zerodha Kite", "INDmoney", "Upstox"]
    assert {o["name"]: o["kind"] for o in got["options"]}["Angel One"] == "npm"
    only_checked = asyncio.run(tb.find_services("stock trading", "Zerodha Kite"))
    assert not only_checked.startswith(toolsmod.TAINTED_REPLY) or "alphabazaar" in only_checked
    assert asyncio.run(tb.find_services("")).startswith("[error]")
    # it is a read, offered everywhere the lead looks for a capability, and never a way to connect
    assert "find_services" in toolsmod.SAFE_TOOLS and "find_services" in agentmod.TAINT_CARRIERS
    assert "find_services" in executors.CAPABILITY_DOOR_TOOLS and "find_services" in toolscope.CORE
    assert "find_services" in policy.PARANOID_FREE
    assert any(t["name"] == "find_services" for t in toolsmod.TOOL_SCHEMAS)
    assert {"install_mcp_server", "add_mcp_server"} <= set(toolsmod.ALWAYS_ASK)
    src = inspect.getsource(servicefind)
    for word in ("install_mcp_server(", "add_mcp_server(", "to_conf(", "save_config"):
        assert word not in src, f"servicefind.py reads; it never connects ({word})"
