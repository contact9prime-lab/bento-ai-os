"""A scheduled job on an agent CLI can deliver what it found.

Reported with a trace: "give me Nifty insights every 5 minutes" on a machine whose brain is
Codex. The schedule was saved and approved, and nothing ever arrived. A scheduled prompt was
forwarded to the CLI with none of Bento's tools: it could not call INDmoney (a connected
server) and could not call telegram_send, which its own job text tells it to use. The chat
said "delivery: Telegram" the whole time. Now a job gets the schedule door: delivery, reading,
and the person's connected services, each step through the gate with the scheduler's own
approver, and never a hand-over.
"""
import asyncio
import os
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))
os.environ.setdefault("AGENTOS_HOME", tempfile.mkdtemp(prefix="agentos-test-home-"))

from agentos import executors, mcpbridge                           # noqa: E402
from agentos.memory import Store                                   # noqa: E402
from agentos.policy import PDP                                     # noqa: E402
from agentos.scheduler import Scheduler                            # noqa: E402
from agentos.tools import Toolbox                                  # noqa: E402


def _world(tmp_path):
    c = {"agent_name": "Bento", "autonomy": "balanced", "max_steps": 6, "default_model": "",
         "workspace": str(tmp_path), "providers": {}, "port": 8321, "engine": "codex",
         "memory": {"inject_facts": 0, "inject_user": 0}}
    store = Store(tmp_path / "t.db")
    store.save_subagent({"name": "researcher", "soul": "You research."})
    tb = Toolbox(c, store)
    tb.pdp = PDP(c, store)

    async def broadcast(ev):
        pass
    return c, store, tb, Scheduler(c, store, tb, broadcast)


def test_a_scheduled_job_on_a_cli_gets_a_door_to_deliver(tmp_path, monkeypatch):
    c, store, tb, sched = _world(tmp_path)
    monkeypatch.setattr(executors, "resolve_engine", lambda cfg: "codex")
    seen = {}

    async def fake_cli(text, env, sink, run):
        seen["context"] = env.context
        token = env.team_mcp[1]
        _, listed = await mcpbridge.handle(token, {"jsonrpc": "2.0", "id": 1, "method": "tools/list"})
        seen["tools"] = sorted(t["name"] for t in listed["result"]["tools"])
        _, out = await mcpbridge.handle(token, {"jsonrpc": "2.0", "id": 2, "method": "tools/call", "params": {
            "name": "notify", "arguments": {"title": "Nifty", "message": "25,640 and rising"}}})
        seen["notify"] = out["result"]["content"][0]["text"]
        _, bad = await mcpbridge.handle(token, {"jsonrpc": "2.0", "id": 3, "method": "tools/call", "params": {
            "name": "delegate", "arguments": {"subagent": "researcher", "task": "look"}}})
        seen["delegate"] = bad["result"]["content"][0]["text"]
        _, mcp = await mcpbridge.handle(token, {"jsonrpc": "2.0", "id": 4, "method": "tools/call", "params": {
            "name": mcpbridge.CONNECTED, "arguments": {"tool": "mcp_IndMoney_get_quote", "arguments": {}}}})
        seen["mcp"] = mcp["result"]["content"][0]["text"]
        seen["token"] = token
        await sink({"type": "text_delta", "text": "Sent the 5-minute update."})
        return run
    monkeypatch.setattr(executors, "run_task", fake_cli)

    cid, said = asyncio.run(sched.run_prompt("Send the Nifty update to my Telegram.", space_id=""))
    assert said == "Sent the 5-minute update."
    want = {t for t in executors.SCHEDULE_DOOR_TOOLS if t not in ("telegram_send", "whatsapp_send")}
    assert want <= set(seen["tools"]) and mcpbridge.CONNECTED in seen["tools"], seen["tools"]
    assert "delegate" not in seen["tools"] and "run_command" not in seen["tools"]
    assert "[denied]" not in seen["notify"], seen["notify"]
    assert "[denied] no tool called 'delegate'" in seen["delegate"], "never a hand-over from a job"
    assert "no connected tool called" in seen["mcp"], "a connected server is reached through the door"
    assert mcpbridge.get(seen["token"]) is None, "closed when the job ends"
    # the job's step is the gate's: a ledger row on the task surface
    rows = store.db.execute("SELECT action, resource, surface FROM audit WHERE resource LIKE '%notify%'").fetchall()
    assert rows and rows[-1][2] == "task", rows
    # and it still reads what the person told the machine
    assert "DOOR" in seen["context"] or "mcp__bento__" in seen["context"]


def test_a_job_for_an_app_keeps_the_app_door(tmp_path, monkeypatch):
    c, store, tb, sched = _world(tmp_path)
    monkeypatch.setattr(executors, "resolve_engine", lambda cfg: "codex")
    got = {}

    async def fake_forward(engine, text, cfg, ws, **k):
        got.update(k)
        return "ok", None
    monkeypatch.setattr(executors, "forward", fake_forward)
    aid = store.save_app("Tides", "🌊", "", "<html><title>Tides</title></html>")
    asyncio.run(sched.run_prompt("refresh", app_id=aid))
    assert got["app"]["app_id"] == aid and got["team"] is None
    asyncio.run(sched.run_prompt("refresh"))
    assert got["app"] is None and got["team"]["only"] == executors.SCHEDULE_DOOR_TOOLS
    assert got["team"]["surface"] == "task", "a job is never a person's turn"


def test_a_jobs_door_is_narrow():
    door = set(executors.SCHEDULE_DOOR_TOOLS)
    assert not door & {"delegate", "huddle", "department_task", "run_command", "run_python",
                       "write_file", "schedule_task", "create_flow", "remember", "install_mcp_server"}
    assert {"telegram_send", "notify", "save_report"} <= door
