"""The lead hands work to the team, whatever its brain.

Reported with two screenshots: a toolsmith built for exactly this, and "build me a
tool" answered by Claude Code doing it itself (Bash, Write, build.py) while the
toolsmith sat idle. Three causes, each pinned here:

- a chat turn forwarded to an executor knew nothing of the team — its context even
  said it could not use this OS's tools — and had no way to hand over. It now gets a
  TEAM DOOR: one MCP server (the run bridge, bound to the turn) offering exactly
  `delegate` and `huddle`, each call through `Agent.call_tool` — this OS's gate and
  ledger — and a note naming who does what;
- the executor branch was checked BEFORE `@mention`, huddles and message triggers, so
  even `@toolsmith build …` went to Claude Code;
- the built-in lead knew `delegate` existed but not whom it could delegate to.

And the other half of the report: an agent's look can be changed from its own card.
"""
import asyncio
import os
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))
os.environ.setdefault("AGENTOS_HOME", tempfile.mkdtemp(prefix="agentos-test-home-"))

from agentos import executors, fabric, mcpbridge                    # noqa: E402
from agentos.agent import Agent                                    # noqa: E402
from agentos.memory import Store                                   # noqa: E402
from agentos.policy import PDP                                     # noqa: E402
from agentos.tools import ALWAYS_ASK, Toolbox                                  # noqa: E402

ROOT = Path(__file__).parent.parent
JS = ROOT / "agentos/ui/src/js"
TOOLSMITH = ("You are the toolsmith: you build new tools for this machine. Given a need, "
             "you pick the lightest form that solves it.")


def _world(tmp_path):
    c = {"agent_name": "Arie", "autonomy": "balanced", "max_steps": 6, "default_model": "",
         "workspace": str(tmp_path), "providers": {}, "port": 8321,
         "memory": {"inject_facts": 0, "inject_user": 0}}
    store = Store(tmp_path / "t.db")
    store.save_subagent({"name": "toolsmith", "soul": TOOLSMITH})
    tb = Toolbox(c, store)
    tb.pdp = PDP(c, store)

    async def broadcast(ev):
        pass
    tb.fabric = fabric.ControlPlane(c, store, tb, broadcast)
    return c, store, tb


def test_a_forwarded_turn_hands_over_through_the_gate(tmp_path, monkeypatch):
    c, store, tb = _world(tmp_path)
    handed = []

    async def fake_subagent(defn, task, conversation_id="", **k):
        handed.append((defn["name"], task, conversation_id))
        return {"status": "ok", "model": "test", "content": "made tools/vcp.py", "fault": "", "steps": []}
    monkeypatch.setattr(tb.fabric, "run_subagent", fake_subagent)
    seen = {}

    async def fake_cli(text, env, sink, run):
        # what the executor was told and given
        seen["context"], seen["argv"] = env.context, executors.build_command(text, env)
        token = env.team_mcp[1]
        _, listed = await mcpbridge.handle(token, {"jsonrpc": "2.0", "id": 1, "method": "tools/list"})
        seen["tools"] = sorted(t["name"] for t in listed["result"]["tools"])
        _, out = await mcpbridge.handle(token, {"jsonrpc": "2.0", "id": 2, "method": "tools/call", "params": {
            "name": "delegate", "arguments": {"subagent": "toolsmith", "task": "build a VCP scanner"}}})
        seen["out"] = out["result"]["content"][0]["text"]
        _, bad = await mcpbridge.handle(token, {"jsonrpc": "2.0", "id": 3, "method": "tools/call", "params": {
            "name": "run_command", "arguments": {"command": "id"}}})
        seen["bad"] = bad["result"]["content"][0]["text"]
        seen["token"] = token
        await sink({"type": "text_delta", "text": "The toolsmith built it."})
        return run
    monkeypatch.setattr(executors, "run_task", fake_cli)

    async def approver(*a, **k):
        return True
    said, _ = asyncio.run(executors.forward("claude-code", "build me a tool for VCP", c, str(tmp_path),
                                            team={"toolbox": tb, "store": store, "approver": approver,
                                                  "conversation_id": "c1", "surface": "telegram"}))
    assert said == "The toolsmith built it."
    assert "YOU LEAD A TEAM" in seen["context"] and "toolsmith: You are the toolsmith" in seen["context"]
    assert "hand that part over" in seen["context"] and "who did what" in seen["context"]
    # pool_task and community_recall exist only where there is a community (Toolbox.schemas)
    community = {"pool_task", "community_recall"}
    # and code of the lead's own is not offered while the work is somebody's on the team (dispatch.firm)
    assert seen["tools"] == sorted(set(executors.DOOR_TOOLS) - community - {"run_python"} | {mcpbridge.CONNECTED}), \
        ("the door offers the team, missions, schedules, the person's live windows and "
         "finding and connecting tools, and nothing else")
    assert "run_command" not in executors.DOOR_TOOLS and "write_file" not in executors.DOOR_TOOLS
    assert handed == [("toolsmith", "build a VCP scanner", "c1")] and "made tools/vcp.py" in seen["out"]
    assert "[denied] no tool called 'run_command'" in seen["bad"]
    argv = seen["argv"]
    assert "--allowedTools" in argv and "mcp__bento" in argv and "--mcp-config" in argv
    assert "--strict-mcp-config" in argv, "a chat acts only through Bento's servers (claudeconn)"
    assert mcpbridge.get(seen["token"]) is None, "closed when the turn ends"
    # the hand-over is in the ledger, as any built-in delegate would be
    rows = store.db.execute("SELECT action, resource FROM audit ORDER BY id DESC LIMIT 20").fetchall()
    assert any("toolsmith" in str(r[1]) for r in rows), rows


def test_standing_work_is_a_mission_even_with_no_team(tmp_path):
    # "watch my Downloads folder" was answered with a launchd plist and a shell loop that
    # this OS could not see, stop or show — the door offers missions, team or no team
    c, store, tb = _world(tmp_path)
    store.db.execute("DELETE FROM subagents")
    store.db.commit()
    env = executors.Envelope(workspace=str(tmp_path))

    async def approver(*a, **k):
        return True
    token = executors.open_team_door(env, c, tb, store, None, approver)
    assert token and "--mcp-config" in executors.build_command("hi", env)
    _, listed = asyncio.run(mcpbridge.handle(token, {"jsonrpc": "2.0", "id": 1, "method": "tools/list"}))
    names = {t["name"] for t in listed["result"]["tools"]}
    assert {"create_flow", "list_flows"} <= names, "it may draft a mission"
    # and switching one on is the person's grant: asked every time, on a card that says what it may do
    assert "enable_flow" in names and "enable_flow" in ALWAYS_ASK
    assert "MISSIONS." in env.context and "NEVER set it up yourself" in env.context
    assert "file_change" in env.context and "~/Downloads" in env.context
    assert "YOU LEAD A TEAM" not in env.context, "no team is claimed where there is none"
    mcpbridge.close_session(token)
    status, _ = asyncio.run(mcpbridge.handle(token, {"jsonrpc": "2.0", "id": 2, "method": "tools/list"}))
    assert status == 401, "a closed door answers nothing"


def test_create_flow_points_at_missions_not_a_removed_app():
    from agentos.tools import TOOL_SCHEMAS
    cf = next(t for t in TOOL_SCHEMAS if t["name"] == "create_flow")
    assert "point them at Missions, where they turn it on" in cf["description"] and "launchd" in cf["description"]
    assert "file_change" in cf["parameters"]["properties"]["triggers"]["description"]
    import pathlib
    for f in pathlib.Path(ROOT / "agentos").glob("*.py"):
        assert "Workflows → Flows" not in f.read_text(), f"{f.name} sends people to an app that is gone"


def test_the_built_in_lead_knows_its_team(tmp_path):
    c, store, tb = _world(tmp_path)

    async def emit(ev):
        pass

    async def approver(*a, **k):
        return True
    lead = Agent(c, tb, "ollama/x", emit, approver)
    system = asyncio.run(lead._system("build me a tool"))
    assert "toolsmith: You are the toolsmith" in system and "call delegate with" in system
    from agentos import toolscope
    assert {"delegate", "huddle"} <= toolscope.CORE, "a narrowed tool set keeps the team"


def test_an_address_wins_over_the_brain():
    src = (ROOT / "agentos/server.py").read_text()
    assert ('if model in execmod.ENGINES and model != "aria" and not (mention or huddle_hit or flow_hit or dept_hit):'
            in src), "a department addressed by name is not forwarded either"
    assert "execmod.open_team_door(" in src
    assert 'startswith(f"mcp__{execmod.BRIDGE_SERVER}__")' in src, "one card per hand-over"
    for f in ("telegram.py", "whatsapp.py"):
        assert "phoneturn.answer(" in (ROOT / "agentos" / f).read_text(), f"{f} opens the door too"
    assert 'team={"toolbox": toolbox' in (ROOT / "agentos/phoneturn.py").read_text()
    assert "fabricmod.parse_mention(store, text, cfg)" in (ROOT / "agentos/phoneturn.py").read_text()


def test_an_agents_look_is_changed_from_its_card():
    hands = (JS / "11e-hands.js").read_text()
    assert "class=\"ag-face\" onclick=\"avatarEdit(" in hands and "avatarDesignAsk(" in hands
    assert "avatarEdit('@agent')" in (JS / "11-settings.js").read_text(), "the lead too"
    assert "function avatarDesignAsk(" in (JS / "00e-avatars.js").read_text()


def test_a_downloads_watch_lands_in_missions_switched_off(tmp_path):
    c, store, tb = _world(tmp_path)
    env = executors.Envelope(workspace=str(tmp_path))

    async def approver(*a, **k):
        return True
    token = executors.open_team_door(env, c, tb, store, None, approver)
    _, out = asyncio.run(mcpbridge.handle(token, {"jsonrpc": "2.0", "id": 1, "method": "tools/call", "params": {
        "name": "create_flow", "arguments": {
            "name": "downloads-watch", "mission": "Tell the person what just landed in Downloads.",
            "roster": [{"subagent": "toolsmith", "why": "reads the new file's name and size"}],
            "triggers": [{"kind": "os_event", "config": {"event": "file_change", "path": "~/Downloads"}}]}}}))
    text = out["result"]["content"][0]["text"]
    assert not out["result"]["isError"], text
    f = store.get_flow("downloads-watch")
    assert f and not f["enabled"], "it lands switched off: turning it on is the person's grant"
    trig = store.flow_triggers("downloads-watch")
    assert trig and trig[0]["config"]["event"] == "file_change" and trig[0]["config"]["path"] == "~/Downloads"
    mcpbridge.close_session(token)
