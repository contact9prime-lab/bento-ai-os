"""Gemini CLI and Codex as brains, beside Claude Code.

Asked for as "what about the Gemini CLI or OpenAI CLI access like Claude Code". Each is
one catalogue entry, one command builder and one stream reader; the turn, the context,
the envelope and every surface stay the ones Claude Code already had. Found on the way:
choosing Hermes or OpenClaw as the brain ran CLAUDE CODE under their name, because the
command builder only knew one CLI — a detected agent this OS cannot drive is now refused
in a sentence and never offered as a brain.
"""

import asyncio
import json
import os
import stat
import sys
import tempfile
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).parent.parent))
os.environ.setdefault("AGENTOS_HOME", tempfile.mkdtemp(prefix="agentos-test-home-"))

from agentos import components as comps                            # noqa: E402
from agentos import config as cfgmod                               # noqa: E402
from agentos import executors as execmod                           # noqa: E402

ROOT = Path(__file__).parent.parent


def env(engine, tools=execmod.DEFAULT_TOOLS, **kw):
    return execmod.Envelope(workspace="/tmp/ws", tools=tuple(tools), engine=engine, **kw).sanitized()


# ------------------------------------------------------------------ the catalogue

def test_both_are_offered_with_a_licence_and_the_real_command():
    by_id = {c["id"]: c for c in comps.catalog()}
    agy_spec = execmod.EXECUTORS_BY_ID["antigravity-cli"]
    assert agy_spec["licence"] == "proprietary (Google)"
    assert agy_spec["install_cmd"] == execmod.ANTIGRAVITY_INSTALL_CMD
    assert agy_spec["signin_cmd"] == "agy"
    assert agy_spec["bins"] == ("agy",)
    assert "antigravity-cli" in by_id and by_id["antigravity-cli"]["licence"] == "proprietary (Google)"
    agy_cmd = by_id["antigravity-cli"]["command"]
    if agy_cmd:
        assert not agy_cmd.startswith("sudo ") and "antigravity.google/cli/install.sh" in agy_cmd

    codex_spec = execmod.EXECUTORS_BY_ID["codex"]
    assert codex_spec["licence"] == "Apache-2.0"
    assert codex_spec["install_cmd"] == "npm install --global --prefix ~/.local @openai/codex"
    assert codex_spec["signin_cmd"]
    assert "codex" in by_id and by_id["codex"]["licence"] == "Apache-2.0"
    codex_cmd = by_id["codex"]["command"]
    if codex_cmd:                                 # npm present: the argv shown is the argv run
        assert not codex_cmd.startswith("sudo ") and codex_cmd.endswith("@openai/codex") and "--prefix" in codex_cmd


def test_the_engine_lists_agree_with_the_catalogue(monkeypatch):
    from agentos import netfence
    monkeypatch.setattr(netfence, "ready", lambda refresh=False: False)   # a machine that can't wall Codex off
    ids = tuple(e["id"] for e in execmod.EXECUTOR_CATALOGUE)
    assert set(execmod.ENGINES) == set(ids)
    assert tuple(cfgmod.ENGINE_NAMES) == execmod.ENGINES
    assert set(execmod.DRIVEN) == {"claude-code", "antigravity-cli", "codex"}
    # every driven CLI can be handed this OS's tools over the bridge...
    assert execmod.MCP_ENGINES == ("claude-code", "antigravity-cli", "codex")
    # ...but a mission runs only where the CLI's OWN tools can all be switched off:
    # Codex keeps `unified_exec` whatever it is told (measured on 0.157)
    assert execmod.FENCED_ENGINES == ("claude-code", "antigravity-cli"), \
        "a mission promises what every step can reach"
    assert not execmod.runs_missions("codex") and execmod.runs_missions("antigravity-cli")


def test_the_page_names_every_driven_executor():
    js = (ROOT / "agentos/ui/src/js/10-chat.js").read_text()
    line = js[js.index("var EXEC_TITLES="):].split("\n", 1)[0]
    for eid in execmod.DRIVEN:
        assert f"'{eid}'" in line, f"a {eid} reply would be labelled as the built-in agent"


def test_each_offers_its_own_models_and_the_honest_default():
    for eid in ("antigravity-cli", "codex"):
        ids = [m for m, _ in execmod.AGENT_MODELS[eid]]
        assert ids[0] == "", "whatever it is signed in to use"
        assert "opus" not in ids


# ------------------------------------------------------------------ the envelope as flags

def test_antigravity_is_read_only_unless_the_envelope_widens_it():
    e1 = env("antigravity-cli")
    cmd = execmod.build_command("look at my notes", e1)
    assert Path(cmd[0]).name == "agy"
    assert cmd[cmd.index("--input-format") + 1] == "stream-json"
    assert cmd[cmd.index("--output-format") + 1] == "stream-json"
    assert "--disable-slash-commands" in cmd
    assert "--dangerously-skip-permissions" not in cmd
    s1 = json.loads(Path(cmd[cmd.index("--settings") + 1]).read_text())
    assert s1["agentMode"] == "" and s1["toolPermission"] == "request-review"
    assert "write_file(*)" in s1["permissions"]["deny"] and "command(*)" in s1["permissions"]["deny"]
    execmod._drop_scratch(e1.scratch)

    e2 = env("antigravity-cli", ("Read", "Write"))
    cmd = execmod.build_command("x", e2)
    assert cmd[cmd.index("--mode") + 1] == "accept-edits"
    s2 = json.loads(Path(cmd[cmd.index("--settings") + 1]).read_text())
    assert "command(*)" in s2["permissions"]["deny"] and "write_file(*)" not in s2["permissions"]["deny"]
    execmod._drop_scratch(e2.scratch)

    e3 = env("antigravity-cli", ("Read", "Bash"), model="gemini-4-neon-high")
    cmd = execmod.build_command("x", e3)
    assert "--dangerously-skip-permissions" in cmd
    assert cmd[cmd.index("--model") + 1] == "gemini-4-neon-high"
    execmod._drop_scratch(e3.scratch)


def test_codex_is_sandboxed_to_the_workspace():
    cmd = execmod.build_command("tidy this", env("codex"))
    assert Path(cmd[0]).name == "codex" and cmd[1] == "exec" and "--json" in cmd
    assert cmd[cmd.index("--sandbox") + 1] == "read-only"
    assert cmd[cmd.index("--cd") + 1] == "/tmp/ws"
    assert "--skip-git-repo-check" in cmd
    cmd = execmod.build_command("tidy this", env("codex", ("Read", "Edit")))
    assert cmd[cmd.index("--sandbox") + 1] == "workspace-write"
    assert "danger-full-access" not in " ".join(cmd)
    assert cmd[-1] == "-" and "tidy this" not in cmd, "the prompt is on stdin"


def test_context_and_conversation_travel_in_the_prompt():
    """Neither takes a system prompt flag, and this OS does not resume their sessions —
    so the context and the conversation so far are IN the prompt, labelled."""
    e = env("antigravity-cli", context="The person is looking at Notes.",
            transcript="Person: what is 2+2\nYou: 4")
    prompt = execmod.prompt_of("and times three?", e)
    assert "CONTEXT" in prompt and "Notes" in prompt
    assert "THE CONVERSATION SO FAR" in prompt and "You: 4" in prompt
    assert prompt.index("THE CONVERSATION") < prompt.index("and times three?")


def test_only_claude_code_is_promised_a_spend_ceiling():
    assert "up to $" in env("claude-code").describe()
    for eid in ("antigravity-cli", "codex"):
        d = env(eid).describe()
        assert "up to $" not in d and "no spend ceiling" in d
        assert execmod.EXECUTORS_BY_ID[eid]["title"] in d


# ------------------------------------------------------------------ reading their streams

def test_an_antigravity_stream_becomes_the_same_turn_events():
    run = execmod.Run(engine="antigravity-cli")
    lines = [
        {"event": "init", "conversation_id": "c1",
         "init": {"cwd": "/tmp/ws", "tools": ["read_file", "run_command"],
                  "permission_mode": "request-review", "model": "gemini-4-neon-high"}},
        {"event": "step_update", "step_update": {
            "conversation_id": "c1", "step_index": 0, "state": "DONE", "step_type": "user_input"}},
        {"event": "step_update", "step_update": {
            "conversation_id": "c1", "step_index": 1, "state": "ACTIVE", "step_type": "tool",
            "tool_name": "read_file",
            "tool_info": {"name": "read_file", "parameters": {"Path": "/tmp/ws/a.txt"}}}},
        {"event": "step_update", "step_update": {
            "conversation_id": "c1", "step_index": 1, "state": "DONE", "step_type": "tool",
            "tool_name": "read_file",
            "tool_info": {"name": "read_file", "parameters": {"Path": "/tmp/ws/a.txt"}, "output": "hello"}}},
        {"event": "step_update", "step_update": {
            "conversation_id": "c1", "step_index": 2, "state": "DONE", "step_type": "agent_response",
            "text_delta": "It says hello."}},
        {"event": "result", "result": {
            "conversation_id": "c1", "status": "SUCCESS", "response": "It says hello.",
            "num_turns": 1, "usage": {"input_tokens": 12, "output_tokens": 4, "total_tokens": 16}}},
    ]
    out = [e for ev in lines for e in execmod.translate_antigravity(ev, run)]
    kinds = [e["type"] for e in out]
    assert kinds == ["engine_info", "status", "tool_start", "tool_end", "text_delta"]
    assert out[0]["engine"] == "antigravity-cli" and out[0]["model"] == "gemini-4-neon-high"
    assert out[2]["detail"] == "a.txt"
    assert out[3]["name"] == "read_file" and out[3]["ok"] and out[3]["output"] == "hello"
    assert out[4]["text"] == "It says hello."
    assert run.session_id == "c1" and (run.tokens_in, run.tokens_out) == (12, 4)


def test_a_failed_antigravity_run_says_why_once():
    run = execmod.Run(engine="antigravity-cli")
    out = execmod.translate_antigravity({"event": "error", "message": "not signed in"}, run)
    out += execmod.translate_antigravity({"event": "result", "result": {"status": "ERROR", "error": "boom"}}, run)
    assert [e["type"] for e in out] == ["error"] and run.reported_error


def test_a_codex_stream_becomes_the_same_turn_events():
    run = execmod.Run(engine="codex")
    lines = [
        {"type": "thread.started", "thread_id": "th1"},
        {"type": "turn.started"},
        {"type": "item.completed", "item": {"id": "i0", "type": "reasoning", "text": "look first"}},
        {"type": "item.started", "item": {"id": "i1", "type": "command_execution",
                                          "command": "ls -la", "status": "in_progress"}},
        {"type": "item.completed", "item": {"id": "i1", "type": "command_execution",
                                            "command": "ls -la", "aggregated_output": "a.txt\n",
                                            "exit_code": 0, "status": "completed"}},
        {"type": "item.completed", "item": {"id": "i2", "type": "file_change", "status": "completed",
                                            "changes": [{"path": "notes.md", "kind": "add"}]}},
        {"type": "item.completed", "item": {"id": "i3", "type": "agent_message", "text": "Done."}},
        {"type": "turn.completed", "usage": {"input_tokens": 30, "cached_input_tokens": 5,
                                             "output_tokens": 7}},
    ]
    out = [e for ev in lines for e in execmod.translate_codex(ev, run)]
    kinds = [e["type"] for e in out]
    assert kinds == ["engine_info", "status", "thinking_delta", "tool_start", "tool_end",
                     "tool_start", "tool_end", "text_delta"]
    assert out[3]["name"] == "shell" and out[3]["detail"] == "ls -la"
    assert out[4]["ok"] and out[4]["output"] == "a.txt\n"
    assert out[5]["name"] == "edit" and out[5]["detail"] == "notes.md"
    assert out[-1]["text"] == "Done."
    assert run.session_id == "th1" and (run.tokens_in, run.tokens_out) == (30, 7)


def test_a_failed_codex_command_is_a_failed_step_and_a_failed_turn_is_said():
    run = execmod.Run(engine="codex")
    execmod.translate_codex({"type": "item.started", "item": {
        "id": "c", "type": "command_execution", "command": "rm x"}}, run)
    end = execmod.translate_codex({"type": "item.completed", "item": {
        "id": "c", "type": "command_execution", "command": "rm x", "exit_code": 1,
        "status": "failed", "aggregated_output": "denied"}}, run)
    assert end[0]["ok"] is False
    err = execmod.translate_codex({"type": "turn.failed", "error": {"message": "401"}}, run)
    assert err == [{"type": "error", "message": "401"}] and run.reported_error


# ------------------------------------------------------------------ a whole turn

FAKE_AGY = r"""#!/usr/bin/env python3
import json, sys
args = sys.argv[1:]
line = sys.stdin.readline()
msg = json.loads(line)
assert msg["event"] == "user"
prompt = msg["message"]["content"]
with open(sys.argv[0] + ".log", "a") as f:
    f.write(json.dumps(args) + "\n")
for ev in ({"event": "init", "conversation_id": "a1", "init": {"model": "gemini-3.8-flash-medium"}},
           {"event": "step_update", "step_update": {
               "conversation_id": "a1", "step_index": 1, "state": "ACTIVE",
               "step_type": "agent_response", "text_delta": "agy heard: "}},
           {"event": "step_update", "step_update": {
               "conversation_id": "a1", "step_index": 1, "state": "DONE",
               "step_type": "agent_response", "text_delta": prompt.splitlines()[-1]}},
           {"event": "result", "result": {
               "conversation_id": "a1", "status": "SUCCESS",
               "response": "agy heard: " + prompt.splitlines()[-1],
               "num_turns": 1, "usage": {"input_tokens": 3, "output_tokens": 2}}}):
    print(json.dumps(ev), flush=True)
"""


@pytest.fixture()
def fake_agy(tmp_path, monkeypatch):
    exe = tmp_path / "agy"
    exe.write_text(FAKE_AGY)
    exe.chmod(exe.stat().st_mode | stat.S_IEXEC)
    real = execmod._find_bin
    monkeypatch.setattr(execmod, "_find_bin",
                        lambda names: str(exe) if "agy" in names else real(names))
    return exe


def test_a_turn_is_forwarded_to_antigravity_end_to_end(fake_agy, tmp_path):
    cfg = {"executors": {"antigravity_cli": {"model": "gemini-3.8-flash-medium"}}}
    reply, run = asyncio.run(execmod.forward("antigravity-cli", "what is in my inbox", cfg,
                                             str(tmp_path / "ws")))
    assert reply == "agy heard: what is in my inbox"
    assert run.engine == "antigravity-cli" and run.model == "gemini-3.8-flash-medium"
    args = json.loads(Path(str(fake_agy) + ".log").read_text().splitlines()[-1])
    assert args[args.index("--model") + 1] == "gemini-3.8-flash-medium", "its OWN model, not claude's"


def test_drafting_a_mission_works_on_antigravity(fake_agy, tmp_path, monkeypatch):
    """ask_brain goes through forward, so the drafts that broke on an executor brain
    work on these too — the designer's answer comes back from the CLI."""
    monkeypatch.setattr(execmod, "resolve_engine", lambda cfg, requested="": "antigravity-cli")
    text, who, why = asyncio.run(execmod.ask_brain({}, "You design.", "a mission please"))
    assert who == "antigravity-cli" and not why and "a mission please" in text


def test_a_team_without_a_door_is_still_named(tmp_path):
    """An executor with no MCP door gets no door, but is told who the specialists are
    and to send the person to `@name`, rather than doing the toolsmith's job in
    silence. (Every driven CLI has a door now; this is the rule for the next one.)"""
    class Store:
        def list_subagents(self):
            return [{"name": "toolsmith", "soul": "You build tools. Carefully."}]
    e = env("antigravity-cli")
    e.engine = "openclaw"
    token = execmod.open_team_door(e, {}, object(), Store(), None, None)
    assert token == "" and not e.team_mcp
    assert "toolsmith: You build tools." in e.context and "@name" in e.context
    assert "NEVER set it up yourself as a cron job" in e.context


# ------------------------------------------------------------------ the ones it cannot drive

def test_a_detected_agent_this_os_cannot_drive_is_refused_not_impersonated(monkeypatch):
    started = []

    async def never(*a, **k):
        started.append(a)
        raise AssertionError("no process may start")
    monkeypatch.setattr(execmod, "run_task", never)
    reply, run = asyncio.run(execmod.forward("hermes", "hi", {}, "/tmp/ws"))
    assert reply.startswith("[error] Hermes is installed, but AgentOS cannot run a turn on it")
    assert run is None and not started


def test_it_is_not_offered_as_a_brain_either(monkeypatch):
    monkeypatch.setattr(execmod, "probe", lambda eid, refresh=False: {
        "installed": True, "title": execmod.EXECUTORS_BY_ID[eid]["title"], "why_not": ""})
    st = execmod.brains({}, [])
    by = {e["id"]: e for e in st["executors"]}
    assert by["antigravity-cli"]["available"] and by["codex"]["available"]
    assert not by["hermes"]["available"] and "cannot run a turn" in by["hermes"]["reason"]
    ok, why = execmod.set_brain({}, "openclaw", "", [])
    assert not ok and "cannot run a turn" in why
    ok, why = execmod.set_brain(c := {}, "codex", "gpt-6.3-astra", [])
    assert ok and c["engine"] == "codex" and c["executors"]["codex"]["model"] == "gpt-6.3-astra"


def test_codex_offers_the_models_its_own_list_ships():
    # read from Codex 0.177.4's built-in model list and OpenAI's GPT-6.3 Astra page (2026-12-15)
    ids = [m for m, _ in execmod.AGENT_MODELS["codex"]]
    assert ids[0] == "" and "gpt-6.3-astra" in ids
    assert "gpt-5-codex" not in ids and "gpt-5" not in ids
    ok, why = execmod.set_brain({}, "codex", "gpt-5-codex", [])
    assert not ok, "a model Codex no longer lists is refused at the write"
