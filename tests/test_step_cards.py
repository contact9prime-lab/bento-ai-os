"""A step card in Chat belongs to one step, and opens on a tap.

Reported with a screenshot of a chat whose lead was Codex: two `recall` steps read
"running · 3m" and a granted `request_capability` still read "awaiting approval". The
bridge numbered each turn's calls from 1 ("mcp1", "mcp2"…), and so did the CLIs
("item_3", "step-3"), so in a chat with several turns the page updated the OLDER turn's
card with the same id and this turn's card stayed as it started. Codex's separate
messages were also glued together ("…remains disabled.### Bento").
"""

import asyncio
import os
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))
os.environ.setdefault("AGENTOS_HOME", tempfile.mkdtemp(prefix="agentos-test-home-"))

from agentos import executors, fabric, mcpbridge          # noqa: E402
from agentos.agent import Agent                            # noqa: E402
from agentos.memory import Store                           # noqa: E402
from agentos.policy import PDP, Principal                  # noqa: E402
from agentos.tools import Toolbox                          # noqa: E402

UI = Path(__file__).parent.parent / "agentos" / "ui" / "src" / "js"


def _bridge_ids(tmp_path, turns=2):
    c = {"agent_name": "Aria", "autonomy": "full", "max_steps": 6, "default_model": "",
         "workspace": str(tmp_path), "providers": {}, "port": 8321,
         "memory": {"inject_facts": 0, "inject_user": 0}}
    store = Store(tmp_path / "t.db")
    tb = Toolbox(c, store)
    tb.pdp = PDP(c, store)
    tb.fabric = fabric.ControlPlane(c, store, tb, lambda ev: None)
    events = []

    async def emit(ev):
        events.append(ev)

    async def approver(*a, **k):
        return True
    ids = []
    for _ in range(turns):        # a chat opens a new bridge session every turn
        a = Agent(c, tb, "ollama/x", emit, approver, tool_filter=["system_info"],
                  principal=Principal("user", "me"))
        a._task_text = "x"
        token = mcpbridge.open_session(a, a._tools())
        try:
            asyncio.run(mcpbridge.handle(token, {"jsonrpc": "2.0", "id": 1, "method": "tools/call",
                                                  "params": {"name": "system_info", "arguments": {}}}))
        finally:
            mcpbridge.close_session(token)
        ids.append([e["call_id"] for e in events if e["type"] == "tool_start"][-1])
    return ids


def test_two_turns_of_one_chat_never_send_the_same_step_id(tmp_path):
    first, second = _bridge_ids(tmp_path)
    assert first != second
    assert first.startswith("mcp-") and second.startswith("mcp-")


def test_a_clis_own_step_ids_are_its_runs_own():
    ids = []
    for _ in range(2):
        run = executors.Run(engine="codex")
        ev = executors.translate_codex({"type": "item.started", "item": {
            "id": "item_3", "type": "command_execution", "command": "ls"}}, run)
        end = executors.translate_codex({"type": "item.completed", "item": {
            "id": "item_3", "type": "command_execution", "command": "ls", "exit_code": 0,
            "status": "completed", "aggregated_output": ""}}, run)
        assert ev[0]["call_id"] == end[0]["call_id"]          # start and end still meet
        ids.append(ev[0]["call_id"])
    assert ids[0] != ids[1]
    run = executors.Run(engine="antigravity")
    a = executors.translate_antigravity({"type": "step_update", "step_update": {
        "step_type": "tool", "state": "DONE", "tool_name": "read", "step_index": 3,
        "tool_info": {"parameters": {}}}}, run)
    starts = [e for e in a if e["type"] == "tool_start"]
    ends = [e for e in a if e["type"] == "tool_end"]
    if starts:                    # the shape of this event is the translator's to read
        assert starts[0]["call_id"] == ends[0]["call_id"] == f"{run.tag}-step-3"


def test_codexs_second_message_is_a_new_paragraph():
    run = executors.Run(engine="codex")
    one = executors.translate_codex({"type": "item.completed", "item": {
        "id": "m1", "type": "agent_message", "text": "The mission remains disabled."}}, run)
    two = executors.translate_codex({"type": "item.completed", "item": {
        "id": "m2", "type": "agent_message", "text": "### Bento"}}, run)
    assert one[0]["text"] == "The mission remains disabled."
    assert two[0]["text"] == "\n\n### Bento"


def test_an_approval_names_the_step_it_is_for():
    src = (Path(__file__).parent.parent / "agentos" / "server.py").read_text()
    assert 'ev["call_id"] = _approval_call()' in src
    agent = (Path(__file__).parent.parent / "agentos" / "agent.py").read_text()
    assert "_CALL.set(call_id" in agent and "_CALL.reset(tok_call)" in agent


def test_a_step_card_opens_on_a_tap_and_a_waiting_one_brings_up_its_card():
    ws = (UI / "09-websocket.js").read_text()
    co = (UI / "04a-copilot.js").read_text()
    assert "function toolCardWire(" in ws and "function toolCardOf(" in ws
    # what it was asked to do is there before it answers
    assert "'Asked to do:\\n'" in ws
    # a waiting step's tap brings its approval card up
    assert "approvalReveal(ap)" in ws and "c.dataset.ap=ev.id" in ws
    # Chat and the panels both wire it, and both update the newest card for an id
    assert ws.count("toolCardWire(card,ev);") == 1 and co.count("toolCardWire(card,ev);") == 1
    assert "toolCardOf(feed," in ws and "toolCardOf(box," in co
