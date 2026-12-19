"""A mission or a flow, X-rayed from its definition (xray.mission / xray.recording), and the two chat
tools built on them (mission_xray, flow_add_step).

Asked for as "from mission and flow pov I should be able to see the flow chart, what executes
where (like blueprint / X-ray)" and "these should be having their own MCP tools which chat can build
upon". The X-ray says where each part runs and how the last run went; chat can read it and can add a
work step to a flow, on a card that shows the step.
"""
import asyncio
from pathlib import Path

from agentos import approvalcard, executors, flows, policy, recordings, xray
from agentos.agent import UNTRUSTED_TOOLS
from agentos.memory import Store
from agentos.tools import ALWAYS_ASK, SAFE_TOOLS, TOOL_SCHEMAS, Toolbox

ROOT = Path(__file__).resolve().parent.parent


def _mission(store, **own):
    flows.save(store, {"name": "orders-digest", "description": "Orders, daily",
                       "mission": "Count today's orders.", "roster": [], "sinks": [],
                       "permissions": {"tools": [], "memory": "read-space",
                                       "own": {"tools": ["run_python", "save_report", "mcp:Shop"],
                                               "runs_per_day": 1, **own},
                                       "apps": ["My Day"]}})


def _all(sc):
    out = []

    def walk(ps):
        for p in ps or []:
            out.append(p)
            walk(p.get("parts"))
    walk(sc["parts"])
    return {p["name"]: p for p in out}


def test_a_missions_xray_says_where_each_part_runs_and_what_is_off(tmp_path):
    store = Store(tmp_path / "a.db")
    _mission(store)
    key = next(g["key"] for g in (flows.declared_grants(store.get_flow("orders-digest"), with_off=True))
               for g in [dict(g, key=flows.grant_key(g))] if g["resource"] == "tool:run_python*")
    flows.set_permission(store, "orders-digest", key, False)
    rid = store.fabric_run_start("flow", "orders-digest", "x", flow="orders-digest")
    store.fabric_run_finish(rid, "skipped", fault="it has run 1 times today, its limit")
    sc = xray.mission(store, {"agent_name": "Bento"}, "orders-digest", tmp_path)
    parts = _all(sc)
    assert sc["kind"] == "blueprint" and sc["xray"]["mission"] == "orders-digest"
    assert parts["run_python"]["role"] == "runs on this machine, in the sandbox"
    assert parts["run_python"]["status"] == "stopped"          # turned off in its executor
    assert parts["Shop"]["role"] == "runs on the server Shop, through the gate"
    assert "the app's own executor" in parts["the app My Day"]["role"]
    assert "does the work itself" in parts["Its master"]["role"]
    assert all(p.get("detail") or len(p.get("facts") or []) >= 2 for p in parts.values()), "a known part says so"
    assert "its limit" in parts["Its last run"]["role"]
    words = xray.words(sc)
    assert "run_python [stopped]" in words and "the app My Day" in words


def test_a_flows_xray_is_its_steps_in_order_with_where_and_the_last_replay(tmp_path):
    rec, _n, why = recordings.save(tmp_path, {"name": "Orders count", "steps": [
        {"kind": "open", "url": "https://shop.example/orders"},
        {"kind": "code", "code": "print(12)"},
        {"kind": "send", "to": "telegram", "text": "Orders: {last}"}]})
    assert rec, why
    recordings.note_run(tmp_path, rec["id"], {"ok": False, "done": 2, "total": 3, "stopped": {"why": "no chat"}})
    sc = xray.recording(tmp_path, rec["id"])
    ps = sc["parts"][:3]
    assert sc["parts"][-1]["name"] == "What it answers" and sc["parts"][-1]["status"] == "failed"
    assert [p["role"] for p in ps] == ["runs on the shared browser on this machine",
                                       "runs on this machine, in the sandbox", "runs on your Telegram"]
    assert [p["status"] for p in ps] == ["ok", "ok", "failed"]
    assert "no chat" in ps[2]["detail"] and "step before it" in ps[2]["detail"]
    assert "stopped at step 3" in sc["caption"]


def test_the_route_draws_a_mission_and_a_flow():
    from fastapi.testclient import TestClient
    from agentos import server
    with TestClient(server.app) as c:
        st = server.state["store"]
        _mission(st)
        try:
            r = c.get("/api/stage/xray?mission=orders-digest").json()
            assert r["scene"]["title"].startswith("X-ray: ")
            home = server._rec_home()
            rec, _n, _w = recordings.save(home, {"name": "xray route flow", "steps": [{"kind": "code", "code": "print(1)"}]})
            r = c.get(f"/api/stage/xray?recording={rec['id']}").json()
            assert "scene" in r, r
            assert r["scene"]["parts"][0]["role"] == "runs on this machine, in the sandbox"
            assert c.get("/api/stage/xray?mission=nope").status_code == 404
            recordings.delete(home, rec["id"])
        finally:
            flows.delete(st, "orders-digest")


def test_chat_can_read_an_xray_freely_and_adding_a_step_is_the_persons_card():
    names = {t["name"] for t in TOOL_SCHEMAS}
    assert {"mission_xray", "flow_add_step"} <= names
    assert "mission_xray" in SAFE_TOOLS and "mission_xray" in policy.PARANOID_FREE
    assert "mission_xray" in UNTRUSTED_TOOLS                 # a flow's steps carry a page's words
    assert "flow_add_step" in ALWAYS_ASK and "flow_add_step" in policy.TAINT_WATCH
    assert policy.action_of("flow_add_step", {"flow": "Orders count"}) == ("recording.write", "recording:Orders count")
    # both reach a CLI brain through the bridge, as MCP tools
    assert {"mission_xray", "flow_add_step"} <= set(executors.WORKSPACE_DOOR_TOOLS)
    body = approvalcard.body("flow_add_step", {"flow": "Orders count", "kind": "code", "code": "print(last)"})
    # no flow by that name here: the card says it makes one (test_flow_builder has the other case)
    assert "Makes a new flow “Orders count” at the end" in body and "print(last)" in body


def test_the_tools_read_and_add(tmp_path, monkeypatch):
    from agentos import users as usersmod
    monkeypatch.setattr(usersmod, "home_for", lambda uid="": tmp_path)
    store = Store(tmp_path / "t.db")
    tb = Toolbox({"agent_name": "Bento", "workspace": str(tmp_path)}, store)
    _mission(store)
    rec, _n, _w = recordings.save(tmp_path, {"name": "Orders count", "steps": [{"kind": "code", "code": "print(12)"}]})
    out = asyncio.run(tb.mission_xray(mission="orders-digest"))
    assert "run_python" in out and "this machine, in the sandbox" in out
    out = asyncio.run(tb.flow_add_step(flow="Orders count", kind="send", to="notify", text="Orders: {last}"))
    assert "now has 2 steps" in out and "Send to this screen" in out
    assert recordings.get(tmp_path, rec["id"])["steps"][-1]["kind"] == "send"
    out = asyncio.run(tb.flow_add_step(flow="Orders count", kind="click", target={"name": "Pay"}))
    assert out.startswith("[error]")                         # browser steps come only from the recorder
    assert asyncio.run(tb.mission_xray(mission="nope")).startswith("[error]")


def test_the_pages_open_the_xray():
    jobs = (ROOT / "agentos/ui/src/js/14d-missionstudio.js").read_text()   # the Mission Studio
    recs = (ROOT / "agentos/ui/src/js/04h-recordings.js").read_text()
    assert "stageXray({mission:d.name}" in jobs
    assert "stageXray({recording:r.id}" in recs
