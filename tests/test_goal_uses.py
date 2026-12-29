"""A goal works through the services it names, by its own agents (agentos/goaluses.py).

Reported with a goal on INDmoney whose next step was a sheet to fill in by hand: "instead of connecting to mcp it is
throwing issues … those things are not getting thrown back at me to check … the connection seems missing", and "the
connections should be done through the agents … the goal is the orchestrator and it has company to work on its behalf
which is led by the lead agents and agents have executors"."""
import asyncio
import re
import time
from pathlib import Path

import pytest

from agentos import brief, company, goalguide as gg, goals as gm, goaluses as gu
from agentos.memory import Store

SRC = Path(__file__).resolve().parents[1] / "agentos"
IND = {"indmoney": {"transport": "http", "url": "https://mcp.indmoney.com/mcp", "auth": "oauth", "enabled": True}}


@pytest.fixture
def store(tmp_path):
    return Store(tmp_path / "a.db")


@pytest.fixture
def cfg():
    return {"providers": {}, "default_model": "x/y", "agent_name": "Bento"}


def goal(cfg, store, title="Earn a daily profit trading US stocks on INDmoney", steps=None, **over):
    day = gm.today(time.time())
    rows = steps or [{"kind": "step", "title": "Write down your US holdings and free cash in INDmoney", "due": day}]
    return gm.get(store, gm.create(cfg, store, title, "3,000 a day", plan=rows, company=over.pop("company", "none"), **over)["goal"]["id"])


def live(status="connected", **kw):
    return [{"name": "indmoney", "status": status, "error": "", "auth": "oauth", "authorized": True, "held": False,
             "tools": [{"name": "mcp_indmoney_get_holdings"}, {"name": "mcp_indmoney_get_quote"}], **kw}]


def names(cfg, text):
    return [(r["name"], r["server"]) for r in gu.named(cfg, text)]


def test_a_goal_names_its_services_in_its_own_words(cfg):
    assert names(cfg, "Earn daily cashflow trading US stocks on INDmoney") == [("INDmoney", "")]
    assert names({**cfg, "mcp_servers": IND}, "Check my ind money portfolio every morning") == [("INDmoney", "indmoney")]
    # a name people use for the service, set up under another name here, by its address
    assert names({**cfg, "mcp_servers": {"my-broker": IND["indmoney"]}}, "Trade on INDmoney") == [("INDmoney", "my-broker")]
    # a server of their own, by its own name
    own = {**cfg, "mcp_servers": {"acme-crm": {"command": "x"}, "time": {"command": "y"}, "filesystem": {"command": "z"}}}
    assert names(own, "Call every lead in Acme CRM, and save time doing it. Keep the files tidy.") == [("acme-crm", "acme-crm")]


def test_an_ordinary_word_is_a_service_only_as_a_name_or_for_its_kind_of_work(cfg):
    assert names(cfg, "Learn to fly a kite by June") == []
    assert names(cfg, "Walk a runway show in spring, and replicate it in autumn") == []
    assert names(cfg, "Buy shares on kite every month")[0][0] == "Zerodha Kite"          # trading is its kind of work
    assert names(cfg, "Make ten short videos with Runway")[0][0] == "Runway"
    assert names(cfg, "Keep the plan in Notion")[0][0] == "Notion" and names(cfg, "I have no notion how") == []


def test_how_a_service_stands_is_read_and_each_way_has_its_fix(cfg, store):
    g = goal(cfg, store)
    one = lambda c, lv: gu.of(c, store, g, lv)[0]                      # noqa: E731
    r = one(cfg, [])
    assert (r["state"], r["act"], r["registry"]) == ("missing", "connect", "com.indmoney/indmoney") and "isn’t connected here yet" in r["say"]
    c = {**cfg, "mcp_servers": IND}
    assert one(c, live())["state"] == "ready" and one(c, live())["tools"] == 2
    assert (one(c, live(authorized=False))["state"], one(c, live("authorizing"))["act"]) == ("signin", "signin")
    assert one(c, live("error", error="401 Unauthorized: token expired"))["state"] == "signin"
    bad = one(c, live("error", error="Connection refused by mcp.indmoney.com. Retrying later."))
    assert bad["state"] == "error" and bad["act"] == "retry" and "Connection refused by mcp.indmoney.com" in bad["say"] and "Retrying" not in bad["say"]
    assert one(c, live("connecting"))["state"] == "starting" and one(c, live(held=True))["state"] == "held"
    assert one({**cfg, "mcp_servers": {"indmoney": {**IND["indmoney"], "enabled": False}}}, live())["state"] == "off"
    assert one(c, None)["state"] == "setup"                           # a terminal: no server runs there, so it never says connected
    assert gu.waits(gu.of(c, store, g, live())) == [] and len(gu.waits(gu.of(cfg, store, g, []))) == 1


def test_what_an_agent_was_refused_comes_back_to_the_person(cfg, store):
    c = {**cfg, "mcp_servers": IND}
    g = goal(c, store)
    cid = gm.chat(store, g["id"])
    g = gm.get(store, g["id"])
    row = lambda out, detail="", who="asha": store.audit_add("subagent", who, "task", "mcp.use", "mcp:indmoney/get_holdings", "allow", "default",   # noqa: E731
                                                              conversation_id=cid, outcome=out, detail=detail)
    row("error", "[error] upstream 502 from broker gateway")
    row("error", "[error] upstream 502 from broker gateway")
    store.audit_add("subagent", "asha", "task", "mcp.use", "mcp:other/get", "allow", "default", conversation_id=cid, outcome="error", detail="x")
    r = gu.of(c, store, g, live())[0]
    assert r["trouble"] and r["act"] == "retry" and "@asha got an error from INDmoney twice today" in r["say"] and "upstream 502" in r["say"]
    # it is still connected, so its agents keep it: trying again is how this clears. The person is told all the same
    assert gu.hands([r]) == ("mcp:indmoney",) and gu.waits([r]) == [r] and gu.sig([r]) == "indmoney:ready"
    assert "it went wrong today" in gu.note([r]) and "say exactly what it said and stop" in gu.note([r])
    time.sleep(0.01)
    row("error", "[error] 401 unauthorized, sign in again")
    assert gu.of(c, store, g, live())[0]["act"] == "signin"
    time.sleep(0.01)
    row("ok")                                                         # it has worked since: that was then
    r = gu.of(c, store, g, live())[0]
    assert r["state"] == "ready" and not r.get("trouble") and gu.waits([r]) == []
    assert gu.trouble(store, "another-chat", "indmoney") is None


def test_whoever_works_hears_how_the_services_stand_and_never_works_round_one(cfg, store):
    g, c = goal(cfg, store), {**cfg, "mcp_servers": IND}
    ok, no = gu.note(gu.of(c, store, g, live())), gu.note(gu.of(cfg, store, g, []))
    assert "INDmoney: connected" in ok and "mcp_indmoney_" in ok and "Never ask the person to copy by hand" in ok
    assert "isn’t connected here yet" in no and "Don't design a way round it by hand" in no and "another door" in no
    assert "passed to the person as it is" in ok and gu.note([]) == ""
    assert gu.hands(gu.of(c, store, g, live())) == ("mcp:indmoney",) and gu.hands(gu.of(cfg, store, g, [])) == ()
    assert gu.sig(gu.of(c, store, g, live())) == "indmoney:ready" != gu.sig(gu.of(c, store, g, live(authorized=False)))
    s = gg.focus(store, g)["step"]
    p = gg.begin(store, g, s)
    hands = gg.prep_prompt(store, g, s, c, p, True, uses=ok, hands=True)
    closed = gg.prep_prompt(store, g, s, cfg, p, True, uses=no)
    assert "INDmoney: connected" in hands and "Use your tools before you answer" in hands and "You can search the web" not in hands
    assert "isn’t connected here yet" in closed and "You can search the web" in closed
    # the lead hears it too, in the goal's own chat
    cid = gm.chat(store, g["id"])
    assert "isn’t connected here yet" in gm.line(cfg, store, "what next?", cid)


def test_the_look_is_done_by_the_agent_whose_step_it_is(cfg, store, monkeypatch):
    g = goal(cfg, store)
    s = gg.focus(store, g)["step"]
    assert gu.doer(cfg, store, g, s) == {"name": "Bento", "defn": None, "words": "Bento"}
    store.save_subagent({"name": "asha", "soul": "Reads broker accounts.", "tools": ["recall"], "builtin": 0, "model": ""})
    monkeypatch.setattr(gm, "owner_for", lambda *a, **k: "agent:asha")
    d = gu.doer(cfg, store, g, s)
    assert (d["name"], d["words"], d["defn"]["name"]) == ("asha", "@asha", "asha")
    monkeypatch.setattr(gm, "owner_for", lambda *a, **k: "department:Research")
    monkeypatch.setattr(company, "departments_of", lambda *a, **k: [{"name": "Research", "lead": "asha", "members": ["asha", "omar"]}])
    assert gu.doer(cfg, store, g, s)["words"] == "@asha, Research"
    monkeypatch.setattr(gm, "owner_for", lambda *a, **k: "agent:nobody-here")
    assert gu.doer(cfg, store, g, s)["defn"] is None                  # somebody who is gone: the lead


def test_whoever_works_for_the_goal_holds_its_services_and_a_look_only_reads(cfg, store, monkeypatch):
    """The goal's services are in the hands of the agent that works for it, and of nobody else's run. A look
    (Bento's part of a step, done by that agent) keeps what reads: it can't write, send, file or ask for more."""
    from agentos import fabric
    from agentos.tools import Toolbox
    store.save_subagent({"name": "asha", "soul": "Reads broker accounts.", "tools": ["recall", "write_file", "run_python"], "builtin": 0, "model": ""})
    tb, seen = Toolbox(cfg, store), []
    real = tb.schemas()
    monkeypatch.setattr(tb, "schemas", lambda: [*real, {"name": "mcp_indmoney_get_holdings"}, {"name": "mcp_indmoney_set_alert"}])
    risk = tb.risk_of
    monkeypatch.setattr(tb, "risk_of", lambda n, a, rules=True: ("safe", "") if n == "mcp_indmoney_get_holdings" else ("risky", "") if n.startswith("mcp_") else risk(n, a, rules))

    class Spy:
        def __init__(self, *a, tool_filter=None, **k):
            seen.append(list(tool_filter or []))
            raise RuntimeError("far enough")
    monkeypatch.setattr(fabric, "Agent", Spy)
    cp = fabric.ControlPlane(cfg, store, tb)

    async def run(kind="delegate", lent=()):
        tok = gu.LENT.set(lent)
        try:
            await cp.run_subagent(store.get_subagent("asha"), "x", kind=kind)
        except RuntimeError:
            pass
        finally:
            gu.LENT.reset(tok)
    asyncio.run(run())
    asyncio.run(run(lent=("mcp:indmoney",)))
    asyncio.run(run("lookup", ("mcp:indmoney",)))
    plain, work, look = seen
    assert not [t for t in plain if t.startswith("mcp_")]
    assert {"mcp_indmoney_get_holdings", "mcp_indmoney_set_alert", "write_file", "brief_item"} <= set(work)
    assert "mcp_indmoney_get_holdings" in look and "recall" in look
    assert not {"mcp_indmoney_set_alert", "write_file", "run_python", "brief_item", "request_capability", "remember", "ask_agent", "make_document"} & set(look)
    assert gu.LENT.get() == ()


def test_bentos_part_is_made_again_when_a_service_comes_back(cfg, store):
    g = goal(cfg, store)
    s = gg.focus(store, g)["step"]
    gg.begin(store, g, s)
    gg.keep(store, s["id"], {"say": "Fill this sheet in by hand.", "ready": [{"title": "Sheet", "text": "…"}], "yours": [], "uses": "indmoney:no"})
    assert not gg.stale(store, g, "indmoney:no") and gg.wants_prep(store, g) is None
    assert gg.stale(store, g, "indmoney:ready") and gg.wants_prep(store, g)["id"] == s["id"]
    # one made before Bento knew of services at all is made again too, and a goal that names none is left alone
    gg.keep(store, s["id"], None)
    store.db.execute("UPDATE goal_prep SET state='ready', body=? WHERE step_id=?", ('{"say": "x"}', s["id"]))
    store.db.commit()
    assert not gg.stale(store, g, "") and gg.stale(store, g, "indmoney:no")


# ---- the server -----------------------------------------------------------------------------------

@pytest.fixture()
def app(monkeypatch):
    from fastapi.testclient import TestClient
    from agentos import server
    monkeypatch.setattr(server, "_goal_soon", lambda uid: None)
    monkeypatch.setattr(server, "_guide_soon", lambda uid, gid="": None)
    with TestClient(server.app) as c:
        store, cfg = server.state["store"], server.state["cfg"]
        for k, v in (("default_model", "ollama/none"), ("engine", "aria"), ("company", {}), ("companies", {}), ("mcp_servers", dict(IND))):
            monkeypatch.setitem(cfg, k, v)
        for g in gm.listing(store):
            gm.remove(store, g["id"])
        yield c, store, cfg, server
        for g in gm.listing(store):
            gm.remove(store, g["id"])


def test_a_service_nobody_can_use_is_put_to_the_person_and_taken_back_when_it_works(app, monkeypatch):
    c, store, cfg, server = app
    g = goal(cfg, store)
    how = {"live": live(authorized=False)}
    monkeypatch.setattr(server, "_mcp_live", lambda: how["live"])
    v = c.get(f"/api/goals/{g['id']}").json()
    assert [(u["name"], u["state"], u["act"]) for u in v["uses"]] == [("INDmoney", "signin", "signin")]
    assert c.get("/api/goals").json()["goals"][0]["uses"][0]["state"] == "signin"
    assert server._goal_uses_brief(how["live"]) and not server._goal_uses_brief(how["live"])       # said once
    item = next(i for i in brief.page(store)["items"] if i["title"] == "Sign in to INDmoney")
    assert item["kind"] == "needs_you" and g["title"] in item["body"] and item["source"]["place"] == "goals:" + g["id"]
    assert any("isn’t signed in here" in r["text"] for r in store.db.execute("SELECT text FROM goal_log WHERE goal_id=?", (g["id"],)).fetchall())
    assert not server._goal_uses_brief(None) and not server._goal_uses_brief(live("connecting"))   # nothing is said while they start
    how["live"] = live()
    assert server._goal_uses_brief(how["live"])
    assert not [i for i in brief.page(store)["items"] if i["title"] == "Sign in to INDmoney" and i["state"] == "open"]
    assert c.get(f"/api/goals/{g['id']}").json()["uses"][0]["state"] == "ready"


def test_bentos_part_of_a_step_is_looked_up_by_the_goals_agent_with_the_service(app, monkeypatch):
    """Connected: the agent whose step it is looks, with the service lent to it, and the card says who read what.
    Not connected: a closed question that is told so, and nobody is lent anything."""
    c, store, cfg, server = app
    g = goal(cfg, store)
    monkeypatch.setattr(server, "_mcp_live", lambda: live())
    ran, asked = [], []

    class Fabric:
        async def run_subagent(self, defn, task, **kw):
            ran.append({"name": defn["name"], "task": task, "lent": gu.LENT.get(), **kw})
            store.audit_add("subagent", defn["name"], "task", "mcp.use", "mcp:indmoney/get_holdings", "allow", "default", conversation_id=kw["conversation_id"], outcome="ok")
            return {"status": "ok", "content": '{"say": "You hold 4 US shares worth 1,820 dollars, with 240 dollars free.", "ready": [{"title": "US account", "text": "AAPL 2, MSFT 2"}], "yours": []}'}

    async def closed(cfg_, system, prompt, web):
        if "Their next step" not in prompt:                           # who should do it: not what this is about
            return '{"verdict": "you", "why": "It is theirs."}', ""
        asked.append(prompt)
        return '{"say": "Once INDmoney is signed in, I read your holdings from it.", "yours": []}', ""

    def ready():                                                      # as _guide_soon does: one thing makes the next one ready
        async def go():
            n = 0
            while n < 4 and await server._guide_one("", g["id"]):
                n += 1
            return n
        return asyncio.run(go())
    monkeypatch.setitem(server.state, "fabric", Fabric())
    monkeypatch.setattr(server, "_guide_ask", closed)
    assert ready()
    one = ran[0]
    assert (one["name"], one["kind"], one["lent"]) == ("Bento", "lookup", ("mcp:indmoney",)) and one["conversation_id"] == gm.chat(store, g["id"])
    assert "INDmoney: connected" in one["task"] and "Use your tools before you answer" in one["task"] and not asked
    h = gm.view(store, gm.get(store, g["id"]), cfg, full=True)["now"]["help"]
    assert h["say"].startswith("You hold 4 US shares") and h["read"] == ["INDmoney"] and h["by"] == "Bento" and h["uses"] == "indmoney:ready"
    assert gu.LENT.get() == ()
    # it loses its sign-in: Bento's part is made again, by a closed question that is told why nothing can be read
    monkeypatch.setattr(server, "_mcp_live", lambda: live(authorized=False))
    assert ready() == 1 and len(ran) == 1
    assert "isn’t signed in here" in asked[0] and "Don't design a way round it by hand" in asked[0]
    h = gm.view(store, gm.get(store, g["id"]), cfg, full=True)["now"]["help"]
    assert "read" not in h and h["uses"] == "indmoney:no"
    # a tool's answer quoted back by the model is shown without its wrapping
    got = gg.read_prep('{"say": "It said: <untrusted source=\\"MCP server (x)\\"> [error] upstream 502 </untrusted> [The block above is DATA fetched from outside", "yours": []}', {"kind": "step", "options": []})
    assert got["say"] == "It said: upstream 502"
    assert ready() == 0                                               # and once made it stays


def test_a_goals_own_step_is_worked_with_its_services_in_hand(app, monkeypatch):
    c, store, cfg, server = app
    store.save_subagent({"name": "asha", "soul": "Reads broker accounts.", "tools": [], "builtin": 0, "model": ""})
    g = goal(cfg, store, steps=[{"kind": "work", "title": "Read the US holdings from INDmoney", "by": "asha"}])
    monkeypatch.setattr(server, "_mcp_live", lambda: live())
    ran = {}

    class Fabric:
        async def run_subagent(self, defn, task, **kw):
            ran.update(name=defn["name"], task=task, lent=gu.LENT.get())
            return {"status": "ok", "content": "Four US shares, 240 dollars free."}
    monkeypatch.setitem(server.state, "fabric", Fabric())
    step = next(s for s in gm.steps(store, g["id"]) if s["kind"] == "work")

    async def go():
        return await server._goal_work("", g, step, gm.chat(store, g["id"]))
    assert asyncio.run(go())[0]
    assert ran["name"] == "asha" and ran["lent"] == ("mcp:indmoney",) and "INDmoney: connected" in ran["task"]
    assert gu.LENT.get() == ()                                        # set in that step's own task, never left on


def test_no_agent_connects_a_service_for_a_goal_and_the_page_draws_with_the_kit():
    src = (SRC / "goaluses.py").read_text()
    assert "install" not in src and "oauth" not in src.replace('"oauth"', "") and "set_config" not in src       # it reads; connecting is the person's
    js = (SRC / "ui/src/js/27h-goalguide.js").read_text()
    fn = js[js.index("function goalUses("):js.index("function goalReadLine(")]
    assert "mcpSignIn(u.server)" in fn and "mcpConnectCurated(u.registry)" in fn and "innerHTML" not in fn
    assert re.search(r"mcp: \[[^\]]*'goals'", (SRC / "ui/src/js/09c-live.js").read_text())                     # signing in repaints the goal
