"""A mission may start other missions and its company's departments (permissions.calls).

Asked as "double check that the missions can also call the companies or their department or
agents or the apps or the flows and has its own executors". Agents (the roster), apps and its own
tools were there; starting a department or another flow was refused by the roster rule even when
the mission listed run_flow as its own tool, because `tool.use tool:run_flow` is not the
`agent.invoke agent:flow/<name>` the gate decides. Now a mission names what it may start, each
name is one grant, and a chain that would loop is refused.
"""
import asyncio
import os
import sys
import tempfile
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).parent.parent))
os.environ.setdefault("AGENTOS_HOME", tempfile.mkdtemp(prefix="agentos-test-home-"))

from agentos import fabric, flows, missionview, providers       # noqa: E402
from agentos.memory import Store                               # noqa: E402
from agentos.policy import PDP, Principal                      # noqa: E402
from agentos.tools import Toolbox                              # noqa: E402

ROOT = Path(__file__).resolve().parents[1]


def _world(tmp_path):
    c = {"agent_name": "Aria", "autonomy": "balanced", "max_steps": 8, "default_model": "ollama/x",
         "workspace": str(tmp_path), "providers": {}, "memory": {"inject_facts": 0, "inject_user": 0}}
    store = Store(tmp_path / "t.db")
    tb = Toolbox(c, store)
    tb.pdp = PDP(c, store)

    async def broadcast(ev):
        pass
    cp = fabric.ControlPlane(c, store, tb, broadcast)
    tb.fabric = cp
    store.save_subagent({"name": "analyst", "soul": "You read numbers.", "tools": ["recall"]})
    return c, store, cp, tb


def _flow(store, name, calls=(), own=("notify",), desc=""):
    perms = {"tools": [], "own": {"tools": list(own)}}
    if calls:
        perms["calls"] = list(calls)
    return flows.save(store, {"name": name, "mission": f"{name} work", "description": desc,
                              "roster": [], "permissions": perms, "sinks": []})[0]


def _script(turns):
    state = {"i": 0, "seen": []}

    def chat(cfg, model, messages, tools, options=None):
        state["seen"].append({"system": " ".join(str(m.get("content") or "") for m in messages
                                                 if m.get("role") == "system"),
                              "tools": [t["name"] for t in (tools or [])],
                              "last": str((messages[-1] or {}).get("content") or "")})

        async def gen():
            i = min(state["i"], len(turns) - 1)
            state["i"] += 1
            for ev in turns[i]:
                yield ev
            yield {"type": "finish", "reason": "stop"}
        return gen()
    return chat, state


def _call(name, args, cid="c1"):
    return {"type": "tool_call", "id": cid, "name": name, "args": args}


def test_what_it_may_start_is_read_and_checked_at_the_save(tmp_path):
    _, store, _, _ = _world(tmp_path)
    _flow(store, "sales-desk", desc="Sales: finds customers")
    assert flows.clean_calls(["sales-desk", "Sales-Desk", "bad name!", ""]) == ["sales-desk"]
    # starting a flow is never an own tool: with no name it would be every flow
    assert flows.clean_own({"tools": ["run_flow", "department_task", "notify"]})["tools"] == ["notify"]
    with pytest.raises(ValueError, match="no mission or department desk called 'nowhere'"):
        _flow(store, "m1", calls=["nowhere"])
    with pytest.raises(ValueError, match="cannot start itself"):
        _flow(store, "m1", calls=["m1"])
    # a mission that only starts a department is a mission
    f = flows.save(store, {"name": "m2", "mission": "x", "roster": [],
                           "permissions": {"calls": ["sales-desk"]}, "sinks": []})[0]
    assert f["permissions"]["calls"] == ["sales-desk"]
    assert flows.calls_words(store, ["sales-desk", "m2"]) == ["the Sales department", "the m2 mission"]


def test_each_name_is_one_grant_and_the_gate_refuses_the_rest(tmp_path):
    c, store, _, _ = _world(tmp_path)
    _flow(store, "sales-desk", desc="Sales: finds customers")
    _flow(store, "weekly")
    _flow(store, "other")
    _flow(store, "m1", calls=["sales-desk", "weekly"])
    rows = [(g["action"], g["resource"]) for g in flows.declared_grants(store.get_flow("m1"))
            if g["principal_kind"] == "flow"]
    assert ("agent.invoke", "agent:flow/sales-desk") in rows and ("agent.invoke", "agent:flow/weekly") in rows
    pdp = PDP(c, store)
    m = Principal("flow", "m1")

    def dec(tool, args, flow="m1"):
        return pdp.decide_tool(m, tool, args, "risky", autonomy="balanced", surface="task",
                               flow=flow, audit=False)
    assert dec("run_flow", {"flow": "weekly"}).effect == "allow"
    assert dec("department_task", {"department": "Sales", "_desk": "sales-desk"}).effect == "allow"
    assert dec("run_flow", {"flow": "other"}).rule == "roster"
    # the grant is this mission's: another mission's orchestrator may not start it
    assert pdp.decide_tool(Principal("flow", "other"), "run_flow", {"flow": "weekly"}, "risky",
                           autonomy="balanced", surface="task", flow="other", audit=False).rule == "roster"
    # a specialist on a roster still may not start anything (the tree stays two deep)
    assert pdp.decide_tool(Principal("subagent", "analyst"), "run_flow", {"flow": "weekly"}, "risky",
                           autonomy="full", surface="task", flow="m1", audit=False).effect == "deny"


def test_a_mission_starts_a_department_and_hears_its_answer(tmp_path, monkeypatch):
    _, store, cp, tb = _world(tmp_path)
    _flow(store, "sales-desk", desc="Sales: finds customers")
    outer = _flow(store, "morning", calls=["sales-desk"])
    sent = []

    async def notify(title, message=""):
        sent.append(title)
        return "shown"
    tb.notify = notify
    chat, state = _script([
        [_call("run_flow", {"flow": "sales-desk", "input": "Find three leads"})],     # morning
        [_call("notify", {"title": "leads", "message": "three"}, cid="d1")],          # the desk
        [_call("finish", {"summary": "Three leads: A, B, C."}, cid="d2")],
        [_call("finish", {"summary": "Sales found A, B, C."}, cid="c2")],             # morning again
        [{"type": "text", "text": ""}],
    ])
    monkeypatch.setattr(providers, "chat", chat)
    res = asyncio.run(cp.run_flow(outer, "", origin={"surface": "task"}))
    assert res["status"] == "ok", res
    first = state["seen"][0]
    assert "run_flow" in first["tools"] and "the Sales department" in first["system"]
    assert sent == ["leads"]
    runs = store.db.execute("SELECT ref, origin_surface, origin_ref, status FROM fabric_runs "
                            "WHERE kind='flow' ORDER BY started_at").fetchall()
    assert ("sales-desk", "mission", "morning", "ok") in [tuple(r) for r in runs]
    from agentos import runlog
    desk = [r for r in runlog.history(store, mission="sales-desk")["runs"] if r.get("kind") == "mission"]
    assert desk and desk[0]["started_by"] == "started by the morning mission"
    # the desk's answer came back to the mission that started it
    assert any("Three leads" in s["last"] for s in state["seen"][3:])
    # the studio's last run says what it started, and what came back
    lr = " / ".join(x["text"] for x in missionview.last_run(store, "morning")["steps"])
    assert "starts the Sales department" in lr and "Three leads" in lr, lr
    # the chain is empty again once it ended
    assert fabric.FLOW_CHAIN.get() == ()


def test_a_chain_that_would_loop_is_refused(tmp_path, monkeypatch):
    _, store, cp, tb = _world(tmp_path)
    _flow(store, "a")
    _flow(store, "b", calls=["a"])
    a = flows.save(store, {**store.get_flow("a"), "permissions": {
        **store.get_flow("a")["permissions"], "calls": ["b"]}})[0]
    chat, state = _script([
        [_call("run_flow", {"flow": "b"})],                       # a
        [_call("run_flow", {"flow": "a"}, cid="b1")],             # b tries to start a again
        [_call("finish", {"summary": "b done"}, cid="b2")],
        [_call("finish", {"summary": "a done"}, cid="a2")],
        [{"type": "text", "text": ""}],
    ])
    monkeypatch.setattr(providers, "chat", chat)
    res = asyncio.run(cp.run_flow(a, "", origin={"surface": "task"}))
    assert res["status"] == "ok", res
    told = state["seen"][2]["last"]
    assert "already running" in told and "loop" in told
    n = store.db.execute("SELECT COUNT(*) FROM fabric_runs WHERE kind='flow' AND ref='a'").fetchone()[0]
    assert n == 1


def test_the_studio_the_route_and_the_cli_show_it(tmp_path):
    _, store, _, _ = _world(tmp_path)
    _flow(store, "sales-desk", desc="Sales: finds customers")
    _flow(store, "m1", calls=["sales-desk"])
    d = missionview.detail(store, {}, "m1")
    assert d["calls"] == [{"name": "sales-desk", "words": "the Sales department", "kind": "department",
                           "missing": False}]
    assert d["parts"]["calls"] == ["sales-desk"]
    assert "It may start the Sales department" in d["summary"]
    assert any(g["say"] == "the mission itself: start the Sales department" for g in d["grants"])
    assert "May start the Sales department" in missionview.text(d)
    # a person takes it out from the executor
    flows.set_parts(store, "m1", {"calls": []})
    assert "calls" not in store.get_flow("m1")["permissions"]
    js = (ROOT / "agentos/ui/src/js/14d-missionstudio.js").read_text()
    assert "Missions and departments it may start" in js and "calls:[...P.calls" in js
    srv = (ROOT / "agentos/server.py").read_text()
    assert '"runs_per_day", "calls") if k in b' in srv
    cli = (ROOT / "agentos/__main__.py").read_text()
    assert '"--may-start"' in cli
