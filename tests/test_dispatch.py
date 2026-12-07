"""Who does this? Worked out from the team, said to the lead first, checked after, and learned
(agentos/dispatch.py). Reported as "when I am giving work to the agent it is actually hands off
sometimes and sometimes not … with permissions, ethics and everything in place it still has to lead
to hand over and evolve and build those connections better internally"."""

import asyncio

import pytest

from agentos import dispatch, executors, industries as ind
from agentos.agent import MAIN, Agent
from agentos.memory import Store
from agentos.tools import TOOL_SCHEMAS, Toolbox

ALL = {"mail": True, "calendar": True}


def _tools():
    return [t["name"] for t in TOOL_SCHEMAS]


def _co(tmp_path, pack="saas", name="a.db"):
    cfg, store = {"agent_name": "Aria", "workspace": str(tmp_path)}, Store(tmp_path / name)
    ind.install(cfg, store, pack, accounts=ALL, tools=_tools())
    return cfg, store


def _grants(store):
    return store.db.execute("SELECT COUNT(*) FROM grants").fetchone()[0]


def test_talk_is_the_leads_and_work_has_an_owner_with_reasons(tmp_path):
    cfg, store = _co(tmp_path)
    for t in ("Hi! How's your day going?", "What is 17 times 23?", "Thanks!",
              "Who is on my team, and what can each department do?"):
        d = dispatch.decide(cfg, store, t)
        assert d["kind"] == "talk" and not dispatch.firm(d), t
        assert "Answer it yourself" in dispatch.line(d)
    d = dispatch.decide(cfg, store, "Draft a short launch post for our new dark mode feature, for LinkedIn.")
    assert d["kind"] == "work" and d["owner"]["name"] == "Growth" and d["confident"]
    assert {"launch", "post"} <= set(d["why"])
    assert dispatch.firm(d)
    ln = dispatch.line(d, "mcp__bento__")
    assert ln.lstrip().startswith("FOR THIS REQUEST") and "mcp__bento__department_task" in ln
    assert "Growth" in ln and "off for this request" in ln
    # the same words, the same answer
    assert dispatch.decide(cfg, store, "Draft a short launch post for our new dark mode feature, for LinkedIn.") == d


def test_a_question_with_no_verb_is_still_a_departments_work(tmp_path):
    cfg, store = _co(tmp_path, "d2c")
    d = dispatch.decide(cfg, store, "Which products will sell out first?")
    assert d["kind"] == "work" and d["owner"]["name"] == "Operations"
    cfg2, store2 = _co(tmp_path, "restaurant", "b.db")
    d2 = dispatch.decide(cfg2, store2, "Cost the lamb dish from the latest supplier prices")
    assert d2["owner"]["name"] == "Kitchen" and d2["confident"]


def test_yourself_keeps_it_with_the_lead_and_unsure_still_goes_to_the_team(tmp_path):
    cfg, store = _co(tmp_path)
    d = dispatch.decide(cfg, store, "Draft a launch post for dark mode yourself, don't hand it over")
    assert d["self"] and not dispatch.firm(d) and "yourself" in dispatch.line(d)
    # not sure WHO: the lead chooses among them, and still not itself
    d = dispatch.decide(cfg, store, "Research the three most popular open-source vector databases")
    assert d["kind"] == "work" and not d["confident"] and dispatch.firm(d)
    ln = dispatch.line(d)
    assert "Decide who fits best" in ln and "off for this request" in ln
    # nobody fits: the lead's, or a specialist it builds
    cfg2, store2 = {"agent_name": "Aria"}, Store(tmp_path / "solo.db")
    store2.save_subagent({"name": "poet", "soul": "Writes short poems.", "tools": []})
    d2 = dispatch.decide(cfg2, store2, "Reconcile the quarterly VAT ledger against bank statements")
    assert d2["kind"] == "work" and not d2["owner"] and not dispatch.firm(d2)
    assert "create_subagent" in dispatch.line(d2)


def test_standing_work_is_a_mission_and_asking_for_a_tool_is_find_tools(tmp_path):
    cfg, store = _co(tmp_path, "d2c")
    d = dispatch.decide(cfg, store, "Every Monday send me the products that will sell out")
    assert d["shape"] == "standing" and d["owner"]["name"] == "Operations" and dispatch.firm(d)
    assert "create_flow" in dispatch.line(d)
    d = dispatch.decide(cfg, store, "Find a tool that can turn PDFs into text and get it ready to use")
    assert d["shape"] == "tooling" and dispatch.firm(d)      # the lead's step is find_tools, not its own web
    ln = dispatch.line(d)
    assert "find_tools" in ln and "says yes" in ln and "Don't build a replacement" in ln
    # "the weekly stock report" is a report, not a schedule
    assert dispatch.decide(cfg, store, "Write the weekly stock report for the warehouse")["shape"] == ""


def test_off_says_nothing_and_advise_keeps_the_tools(tmp_path):
    cfg, store = _co(tmp_path)
    text = "Draft a short launch post for our new dark mode feature"
    cfg["company"]["handoff"] = "advise"
    d = dispatch.decide(cfg, store, text)
    assert d["confident"] and not dispatch.firm(d) and "Hand it to Growth" in dispatch.line(d)
    cfg["company"]["handoff"] = "off"
    assert dispatch.line(dispatch.decide(cfg, store, text)) == ""
    cfg["company"]["handoff"] = "nonsense"
    assert dispatch.handoff_mode(cfg) == "firm"


def test_alone_there_is_nothing_to_route(tmp_path):
    cfg, store = {"agent_name": "Aria"}, Store(tmp_path / "a.db")
    d = dispatch.decide(cfg, store, "Draft a launch post")
    assert d["team"] == 0 and dispatch.line(d) == "" and not dispatch.firm(d)


def test_the_built_in_lead_hears_it_first_and_loses_its_own_work_tools(tmp_path):
    cfg, store = _co(tmp_path)
    tb = Toolbox(cfg, store)

    async def emit(ev):
        pass
    a = Agent(cfg, tb, "", emit, None, conversation_id="c1", surface="gui")
    a._route("Draft a short launch post for our new dark mode feature")
    names = {t["name"] for t in a._tools()}
    assert "department_task" in names and not (names & dispatch.OWN_WORK)
    sysp = asyncio.run(a._system("launch post"))
    assert sysp.index("FOR THIS REQUEST") < sysp.index("WHO DOES THE WORK")
    # told to make a mission or find a tool, it is offered those, however the catalogue was narrowed
    a._route("Every Monday send me a summary of what users asked for")
    assert "create_flow" in a._pinned_tools
    a._route("Find a tool that turns PDFs into text and set it up")
    assert {"find_tools", "install_mcp_server"} <= a._pinned_tools
    # talk keeps every tool
    a._route("Hi there!")
    assert {"run_command", "fetch_url"} <= {t["name"] for t in a._tools()}
    # a schedule is never routed: nobody is there to see a hand-over through
    s = Agent(cfg, tb, "", emit, None, conversation_id="c2", surface="task")
    s._route("Draft a short launch post for our new dark mode feature")
    assert s._dispatch is None and not s._withheld
    dispatch._WATCH.clear()


def test_a_forwarded_lead_reads_it_first_and_its_cli_tools_narrow(tmp_path):
    cfg, store = _co(tmp_path)
    tb = Toolbox(cfg, store)
    env = executors.Envelope(workspace=str(tmp_path), tools=executors.CHAT_TOOLS + ("Bash",))

    async def emit(ev):
        pass
    from agentos import mcpbridge
    token = executors.open_team_door(env, cfg, tb, store, emit, None, conversation_id="c3", surface="gui",
                                     text="Draft a short launch post for our new dark mode feature")
    mcpbridge.close_session(token)
    ctx = env.context
    assert "FOR THIS REQUEST" in ctx and ctx.index("FOR THIS REQUEST") < ctx.index("WHO DOES THE WORK")
    assert set(env.tools) <= set(dispatch.LOOK_CLI) | {"Read"} and "Bash" not in env.tools
    # a linked team's task keeps its narrow door as it is, and its tools
    env2 = executors.Envelope(workspace=str(tmp_path), tools=executors.CHAT_TOOLS)
    t2 = executors.open_team_door(env2, cfg, tb, store, emit, None, conversation_id="c4", surface="team",
                                  text="Draft a short launch post", only=("delegate",),
                                  taint=[{"tool": "linked team"}])
    mcpbridge.close_session(t2)
    assert "FOR THIS REQUEST" not in env2.context and "Write" in env2.tools
    dispatch._WATCH.clear()


def test_a_turn_is_filed_and_a_hand_over_that_came_back_is_learned(tmp_path):
    cfg, store = _co(tmp_path)
    grants = _grants(store)
    text = "Review this function for bugs and tell me how to fix them"
    d = dispatch.decide(cfg, store, text)
    assert d["owner"]["name"] == "Engineering" and not d["confident"]
    dispatch.begin("", "c5", text, d)
    dispatch.observe("", {"type": "tool_start", "conversation_id": "c5", "call_id": "k1",
                          "name": "mcp__bento__department_task", "args": {"department": "Engineering", "task": "x"}})
    dispatch.observe("", {"type": "tool_end", "conversation_id": "c5", "call_id": "k1", "ok": True, "output": "done"})
    assert dispatch.observe("", {"type": "turn_end", "conversation_id": "c5"}) is True
    row = dispatch.settle(cfg, store, "", "c5")
    assert row["did"] == "handed" and row["to"] == "Engineering" and row["ok"] == 1
    assert {"bug", "function"} <= set(row["learned"])            # "bugs" is learned as "bug"
    assert not {"review", "fix", "tell"} & set(row["learned"]), "generic words teach nothing"
    again = dispatch.decide(cfg, store, text)
    assert again["owner"]["name"] == "Engineering" and again["owner"]["score"] > d["owner"]["score"]
    rec = dispatch.recent(store, 5)[0]
    assert rec["did"] == "handed" and rec["handed_to"] == "Engineering" and rec["decided"] == "Engineering"
    assert _grants(store) == grants, "nothing learned is ever a permission"


def test_work_kept_by_the_lead_is_filed_and_teaches_nothing(tmp_path):
    cfg, store = _co(tmp_path)
    text = "Draft a short launch post for our new dark mode feature"
    dispatch.begin("", "c6", text, dispatch.decide(cfg, store, text))
    dispatch.observe("", {"type": "tool_start", "conversation_id": "c6", "name": "Write", "args": {}})
    dispatch.observe("", {"type": "turn_end", "conversation_id": "c6"})
    row = dispatch.settle(cfg, store, "", "c6")
    assert row["did"] == "kept" and row["learned"] == []
    assert dispatch.routes(store) == []
    sm = dispatch.summary(store)
    assert sm["work"] == 1 and sm["handed"] == 0 and sm["kept_when_clear"] == 1
    # a refused hand-over is not one that came back
    dispatch.begin("", "c7", text, dispatch.decide(cfg, store, text))
    dispatch.observe("", {"type": "tool_start", "conversation_id": "c7", "call_id": "k", "name": "department_task",
                          "args": {"department": "Growth"}})
    dispatch.observe("", {"type": "tool_end", "conversation_id": "c7", "call_id": "k", "ok": True,
                          "output": "[denied] not allowed"})
    row = dispatch.settle(cfg, store, "", "c7")
    assert row["did"] == "handed" and row["ok"] == 0 and row["learned"] == []
    # a turn nobody began is nobody's
    assert dispatch.observe("", {"type": "turn_end", "conversation_id": "nope"}) is False
    assert dispatch.settle(cfg, store, "", "nope") is None


def test_the_person_naming_a_department_is_learned_and_routes_can_be_forgotten(tmp_path):
    cfg, store = _co(tmp_path)
    assert {"churn", "dashboard"} <= set(dispatch.person_named(store, "build the churn dashboard", "Product"))
    d = dispatch.decide(cfg, store, "Update the churn dashboard with this week's numbers")
    assert d["owner"]["name"] == "Product"
    learned = dispatch.learn(store, dispatch.words("the databases are slow"), "Engineering", text="the databases are slow")
    assert "databas" in learned
    assert next(r for r in dispatch.routes(store) if r["word"] == "databas")["said"] == "databases"
    assert dispatch.forget(store, "Product", "dashboard") == 1
    left = {r["word"] for r in dispatch.routes(store)}
    assert "churn" in left and "dashboard" not in left
    assert dispatch.forget(store) == len(left) and dispatch.routes(store) == []


def test_only_distinctive_words_are_learned(tmp_path):
    store = Store(tmp_path / "a.db")
    got = dispatch.learn(store, dispatch.words("A user wrote: please fix this week's invoice twice"), "Billing")
    assert set(got) == {"user", "invoice"} and not any("'" in w for w in got)


def test_learning_has_a_ceiling_and_unlearns_to_nothing(tmp_path):
    store = Store(tmp_path / "a.db")
    for _ in range(20):
        dispatch.learn(store, ["backtest"], "Research")
    assert dispatch.routes(store)[0]["weight"] == dispatch.LEARN_MAX
    dispatch.learn(store, ["backtest"], "Research", step=-100)
    assert dispatch.routes(store) == []


def test_from_the_desktop_and_no_agent_can_change_it(tmp_path):
    from fastapi.testclient import TestClient

    from agentos import server as servermod, tools
    assert "company" not in tools.CONFIG_SAFE_KEYS, "the mode is the person's"
    with TestClient(servermod.app) as c:
        cfg = servermod.state["cfg"]
        kept = dict(cfg.get("company") or {})
        try:
            r = c.put("/api/company/handoff", json={"mode": "sideways"})
            assert r.status_code == 400
            assert c.put("/api/company/handoff", json={"mode": "advise"}).json()["mode"] == "advise"
            assert cfg["company"]["handoff"] == "advise"
            h = c.get("/api/company/handoffs").json()
            assert h["mode"] == "advise" and set(h["modes"]) == set(dispatch.MODES) and "summary" in h
            chk = c.post("/api/company/handoffs/check", json={"text": "Hello!"}).json()
            assert chk["decision"]["kind"] == "talk" and chk["firm"] is False
            assert c.delete("/api/company/routes").json()["ok"]
        finally:
            cfg["company"] = kept


def test_the_broadcast_files_a_turn_for_the_account_that_ran_it():
    from fastapi.testclient import TestClient

    from agentos import server as servermod
    with TestClient(servermod.app):
        st, cfg = servermod.state["store"], servermod.state["cfg"]
        dispatch.begin("", "bc-1", "Draft a launch post", {"kind": "work", "mode": "firm", "owner": None,
                                                           "confident": False})
        bu = servermod.state["broadcast_user"]
        asyncio.run(bu({"type": "tool_start", "conversation_id": "bc-1", "name": "Write"}, ""))
        asyncio.run(bu({"type": "turn_end", "conversation_id": "bc-1"}, ""))
        rows = [r for r in dispatch.recent(st, 50) if r["conversation_id"] == "bc-1"]
        assert rows and rows[0]["did"] == "kept"
        st.db.execute("DELETE FROM handoffs WHERE conversation_id='bc-1'")
        st.db.commit()
        assert cfg is not None


@pytest.mark.parametrize("pid", ind.ORDER)
def test_every_packs_own_asks_go_to_a_department(tmp_path, pid):
    """The things a pack's card says to ask are each a department's work by the dispatcher too,
    so the first thing a new company is asked is handed over."""
    cfg, store = _co(tmp_path, pid)
    names = {d["name"] for d in ind.PACKS[pid]["departments"]}
    for ask in ind.PACKS[pid]["asks"]:
        dept = next(n for n in names if ask.startswith("@" + n))
        d = dispatch.decide(cfg, store, ask[1:])          # the same words, without the @
        assert d["kind"] == "work" and d["owner"]["name"] == dept, (pid, ask, dispatch.explain(d))
