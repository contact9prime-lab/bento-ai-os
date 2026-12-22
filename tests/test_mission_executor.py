"""A mission's own executor (flows.clean_own, docs/design/blocks.md).

Asked for as "the mission may have its own set of executors that it can invoke … not necessarily
via the agents", "a mission can call apps, and that permission has to also be defined", and "the
quotas of execution just say it may not be executed beyond this much". So a mission may use tools
itself (no roster needed), may call only the apps it declared, can run at most N times a day, and a
person can turn any one of its permissions off; each block uses only its own executor.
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


def _mission(store, name="nifty-update", roster=(), own=None, apps=(), **over):
    perms = {"tools": [], "memory": "read-space"}
    if own is not None:
        perms["own"] = own
    if apps:
        perms["apps"] = list(apps)
    body = {"name": name, "mission": "Every five minutes, tell me how Nifty is doing.",
            "roster": list(roster), "permissions": perms, "sinks": [], **over}
    return flows.save(store, body)[0]


def _script(turns):
    state = {"i": 0, "seen": []}

    def chat(cfg, model, messages, tools, options=None):
        state["seen"].append({"system": " ".join(str(m.get("content") or "") for m in messages
                                                 if m.get("role") == "system"),
                              "tools": [t["name"] for t in (tools or [])]})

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


# ---- the definition -----------------------------------------------------------------------------

def test_its_own_tools_and_apps_are_read_field_by_field():
    got = flows.clean_own({"tools": ["notify", "run_python", "mcp:IndMoney", "Bad Name", "delegate", "notify"],
                           "runs_per_day": "80", "extra": 1})
    assert got == {"tools": ["notify", "run_python", "mcp:IndMoney"], "runs_per_day": 80}
    assert flows.clean_own({"runs_per_day": -3})["runs_per_day"] == 0
    assert flows.clean_own({"runs_per_day": 10 ** 9})["runs_per_day"] == flows.RUNS_MAX
    assert flows.clean_apps(["Trade Desk", "trade desk", "", "  My   Day "]) == ["Trade Desk", "My Day"]


def test_a_mission_needs_a_roster_or_tools_of_its_own(tmp_path):
    _, store, _, _ = _world(tmp_path)
    with pytest.raises(ValueError, match="tools of its own"):
        _mission(store)
    f = _mission(store, own={"tools": ["notify"], "runs_per_day": 80})
    assert f["roster"] == [] and f["permissions"]["own"]["tools"] == ["notify"]


def test_its_executor_is_grants_for_the_mission_itself(tmp_path):
    flow = {"name": "m", "roster": [{"subagent": "analyst"}], "enabled": 1,
            "permissions": {"own": {"tools": ["run_python", "mcp:IndMoney"]}, "apps": ["Trade Desk"]}}
    rows = {(g["principal_kind"], g["principal_id"], g["action"], g["resource"]) for g in flows.declared_grants(flow)}
    assert ("flow", "m", "tool.use", "tool:run_python*") in rows
    assert ("flow", "m", "mcp.use", "mcp:IndMoney/*") in rows
    assert ("flow", "m", "app.call", "app:trade desk") in rows
    assert ("subagent", "analyst", "app.call", "app:trade desk") in rows
    words = " ".join(flows.own_words(flows.clean_own(flow["permissions"]["own"]), ["trade desk"]))
    assert "run_python" in words and "IndMoney (all its tools)" in words and "trade desk" in words


# ---- the chain rule ----------------------------------------------------------------------------

def test_a_mission_calls_only_the_apps_it_declared(tmp_path):
    _, store, _, tb = _world(tmp_path)
    _mission(store, own={"tools": ["notify"]}, apps=["Trade Desk"])
    pdp = tb.pdp
    me = Principal("flow", "nifty-update")
    ok = pdp.decide_tool(me, "ask_app", {"app": "Trade Desk"}, "safe", flow="nifty-update", audit=False)
    assert ok.effect == "allow"
    no = pdp.decide_tool(me, "ask_app", {"app": "Bank"}, "safe", flow="nifty-update", audit=False)
    assert no.effect == "deny" and no.rule == "app-undeclared"
    # a specialist working inside that mission: the same rule
    sub = pdp.decide_tool(Principal("subagent", "analyst"), "ask_app", {"app": "Bank"}, "safe",
                          flow="nifty-update", audit=False)
    assert sub.effect == "deny"
    # in a chat your agent and its people may ask your apps as before
    chat = pdp.decide_tool(Principal("subagent", "analyst"), "ask_app", {"app": "Bank"}, "safe", audit=False)
    assert chat.effect == "allow"


# ---- turning one permission off ---------------------------------------------------------------

def test_a_person_turns_one_permission_off_and_on(tmp_path):
    _, store, _, tb = _world(tmp_path)
    _mission(store, own={"tools": ["notify", "run_python"]})
    d = missionview.detail(store, {}, "nifty-update")
    code = next(g for g in d["grants"] if g["resource"] == "tool:run_python*")
    assert code["on"] is True and code["key"].startswith("flow:nifty-update|tool.use|")
    flows.set_permission(store, "nifty-update", code["key"], False)
    d = missionview.detail(store, {}, "nifty-update")
    assert next(g for g in d["grants"] if g["key"] == code["key"])["on"] is False
    me = Principal("flow", "nifty-update")
    off = tb.pdp.decide_tool(me, "run_python", {"code": "print(1)"}, "risky", flow="nifty-update", audit=False)
    assert off.effect != "allow"
    revoked = store.db.execute("SELECT COUNT(*) FROM audit WHERE action='grant.revoke' AND resource LIKE '%run_python%'").fetchone()[0]
    assert revoked >= 1
    flows.set_permission(store, "nifty-update", code["key"], True)
    on = tb.pdp.decide_tool(me, "run_python", {"code": "print(1)"}, "risky", flow="nifty-update", audit=False)
    assert on.effect == "allow"
    with pytest.raises(ValueError):
        flows.set_permission(store, "nifty-update", "flow:nifty-update|fs.write|fs:/etc/*", False)


# ---- running it --------------------------------------------------------------------------------

def test_a_mission_with_no_roster_does_the_work_itself(tmp_path, monkeypatch):
    _, store, cp, tb = _world(tmp_path)
    flow = _mission(store, own={"tools": ["notify"]})
    sent = []

    async def notify(title, message=""):
        sent.append((title, message))
        return "shown"
    tb.notify = notify
    chat, state = _script([
        [_call("notify", {"title": "Nifty", "message": "25,640, flat"})],
        [_call("finish", {"summary": "Told you: Nifty 25,640, flat."}, cid="c2")],
        [{"type": "text", "text": ""}],
    ])
    monkeypatch.setattr(providers, "chat", chat)
    res = asyncio.run(cp.run_flow(flow, "", origin={"surface": "task"}))
    assert res["status"] == "ok", res
    first = state["seen"][0]
    assert "notify" in first["tools"] and "This mission's own executor" in first["system"]
    assert sent == [("Nifty", "25,640, flat")]
    row = store.db.execute("SELECT effect, rule FROM audit WHERE principal_kind='flow' AND "
                           "principal_id='nifty-update' AND resource LIKE 'tool:notify%'").fetchone()
    assert row and row[0] == "allow" and len(row[1]) == 12        # its own grant said yes


def test_the_run_limit_caps_runs_and_says_so(tmp_path, monkeypatch):
    _, store, cp, tb = _world(tmp_path)
    flow = _mission(store, own={"tools": ["notify"], "runs_per_day": 1})
    chat, _ = _script([[_call("finish", {"summary": "done"})], [{"type": "text", "text": ""}]])
    monkeypatch.setattr(providers, "chat", chat)
    assert asyncio.run(cp.run_flow(flow, "", origin={"surface": "task"}))["status"] == "ok"
    second = asyncio.run(cp.run_flow(flow, "", origin={"surface": "task"}))
    assert second["status"] == "skipped" and "1 times today" in second["fault"]
    d = missionview.detail(store, {}, "nifty-update")
    assert d["own"]["runs_per_day"] == 1 and d["own"]["runs_today"] == 1


def test_the_page_and_the_route_show_and_switch_it():
    js = (ROOT / "agentos/ui/src/js/14d-missionstudio.js").read_text()
    assert "msExecSet(d.name,x.key" in js and "label:'Executor'" in js
    srv = (ROOT / "agentos/server.py").read_text()
    assert '@app.put("/api/missions/{name}/executor")' in srv and "flowsmod.set_permission" in srv
