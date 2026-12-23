"""A first run on Antigravity CLI, from the owner's Telegram trace (2026-12-03).

Reported as "the start experience was 3/10": "Hi" failed on a model the free account didn't have,
"remember" kept nothing, a deck came back as text because file writing was off, and the CLI never
used one of Bento's tools. Each piece was measured on agy 1.5.21 against a live bridge."""
import asyncio
import json
from pathlib import Path

from agentos import executors as ex
from agentos import knowledge


def _settings(cmd: list) -> dict:
    return json.loads(Path(cmd[cmd.index("--settings") + 1]).read_text())


def test_the_chat_door_admits_the_name_antigravity_gives_the_server(tmp_path):
    """`mcp(bento/*)` matched nothing: agy names a plugin's server `<plugin>_<server>`, and in a
    headless run a call no rule admits is auto-denied. Every Bento tool was refused."""
    env = ex.envelope_from({}, str(tmp_path), "antigravity-cli")
    env.scratch = str(tmp_path / "scratch")
    Path(env.scratch).mkdir()
    env.team_mcp = ("http://127.0.0.1:1/api/mcp/run/t", "t")
    allow = _settings(ex.build_command("x", env))["permissions"]["allow"]
    assert f"mcp({ex.BRIDGE_SERVER}_{ex.BRIDGE_SERVER}/*)" in allow
    argv, _env = ex.bridge_parts("antigravity-cli", "http://127.0.0.1:1/x", "t",
                                 scratch=str(tmp_path / "scratch"), fence=True, cwd=str(tmp_path))
    assert f"mcp({ex.BRIDGE_SERVER}_{ex.BRIDGE_SERVER}/*)" in _settings(argv)["permissions"]["allow"]


def test_antigravity_is_told_its_own_names_for_bentos_tools(tmp_path):
    """Told "mcp__bento__remember", agy looked for that name and said none of Bento's tools were
    connected. Its model sees them as bento_bento:<tool> behind call_mcp_tool."""
    env = ex.Envelope(workspace=str(tmp_path), engine="antigravity-cli",
                      context="Save it with mcp__bento__remember; a deck is mcp__bento__stage_file.",
                      team_mcp=("http://127.0.0.1:1/x", "t"))
    words = ex.prompt_of("hi", env)
    assert "mcp__bento__" not in words
    assert "bento_bento:remember" in words and "call_mcp_tool" in words
    # Claude Code keeps its own names
    cc = ex.Envelope(workspace=str(tmp_path), engine="claude-code",
                     context="Save it with mcp__bento__remember.", team_mcp=("http://127.0.0.1:1/x", "t"))
    assert "bento_bento" not in ex.prompt_of("hi", cc)
    # a mission's rules, written into the plugin, are rewritten the same way
    ex.bridge_parts("antigravity-cli", "http://127.0.0.1:1/x", "t", scratch=str(tmp_path / "s"),
                    system="Hand over with mcp__bento__delegate.", fence=True)
    rules = (tmp_path / "s" / "bento-plugin" / "rules" / "AGENTS.md").read_text()
    assert "bento_bento:delegate" in rules and "mcp__bento__" not in rules


def test_a_default_model_the_account_lacks_is_retried_on_one_it_has(tmp_path, monkeypatch):
    """A free account's "Hi" came back "[error] invalid model selection (--model
    gemini-3.8-flash-medium …)". The refusal is held back and the turn runs on a listed model."""
    monkeypatch.setattr(ex, "agy_models", lambda: ["gemini-4-neon-high", "gemini-4-neon-medium"])
    seen = []

    async def fake_drive(cmd, cwd, emit, run, extra_env=None, first=None, prompt=None):
        model = cmd[cmd.index("--model") + 1] if "--model" in cmd else ""
        seen.append(model)
        if not model:
            await emit({"type": "error", "message": 'invalid model selection (--model "gemini-3.8-flash-medium" '
                                                    '--effort ""): model gemini-3.8-flash-medium is not recognized'})
            run.reported_error = True
        else:
            run.saw_text = True
            await emit({"type": "text_delta", "text": "Hello!"})
        return run

    monkeypatch.setattr(ex, "_drive", fake_drive)
    monkeypatch.setattr(ex, "_jailed", lambda cmd, env: cmd)
    events = []

    async def emit(ev):
        events.append(ev)

    env = ex.Envelope(workspace=str(tmp_path), engine="antigravity-cli")
    asyncio.run(ex.run_task("Hi", env, emit))
    assert seen == ["", "gemini-4-neon-medium"]
    assert not [e for e in events if e.get("type") == "error"]
    assert any(e.get("type") == "text_delta" for e in events)


def test_the_door_keeps_skills_and_says_noted_is_not_kept():
    assert "save_skill" in ex.DOOR_TOOLS
    rule = ex.mind_rule()
    assert "mcp__bento__save_skill" in rule and "mcp__bento__use_skill" in rule
    assert "keeps nothing" in rule


def test_auto_learn_asks_the_cli_brain_when_there_is_no_provider_model(monkeypatch, tmp_path):
    """The owner's machine had a CLI brain and a default model on an Ollama it couldn't reach:
    auto-learn did nothing and memory never grew."""
    from agentos.memory import Store
    store = Store(str(tmp_path / "a.db"))
    cid = store.create_conversation("t")
    monkeypatch.setattr(knowledge, "CLI_LEARN", True)
    monkeypatch.setattr(ex, "resolve_engine", lambda cfg, requested="": "antigravity-cli")
    asked = []

    async def ask_brain(cfg, system, prompt, timeout=180, model=""):
        asked.append(prompt)
        return json.dumps({"user_memories": ["Their favourite colour is teal."]}), "antigravity-cli", ""

    monkeypatch.setattr(ex, "ask_brain", ask_brain)
    monkeypatch.setattr(knowledge, "backfill_embeddings", lambda *a, **k: asyncio.sleep(0))
    asyncio.run(knowledge.extract_from_turn({"engine": "antigravity-cli"}, store, cid,
                                            "remember my favourite colour is teal", "Noted."))
    assert asked
    assert any("teal" in m["content"] for m in store.search_memories("", limit=10, scope="user"))


def test_the_plugin_is_found_without_the_jail_too(tmp_path):
    """agy reads plugins from `<workspace dir>/.agents/plugins`. Only the jail put Bento's there,
    so a machine whose CLI ran unjailed (no bubblewrap, or a server inside a jail) had no tools."""
    env = ex.envelope_from({}, str(tmp_path / "ws"), "antigravity-cli")
    env.scratch = str(tmp_path / "scratch")
    Path(env.scratch).mkdir()
    env.team_mcp = ("http://127.0.0.1:1/api/mcp/run/t", "t")
    cmd = ex.build_command("x", env)
    root = ex.agy_plugin_root(env.scratch)
    assert str(root) in [cmd[i + 1] for i, a in enumerate(cmd) if a == "--add-dir"]
    cfg = json.loads((root / ".agents" / "plugins" / ex.BRIDGE_SERVER / "mcp_config.json").read_text())
    assert cfg["mcpServers"][ex.BRIDGE_SERVER]["serverUrl"] == "http://127.0.0.1:1/api/mcp/run/t"
    argv, _ = ex.bridge_parts("antigravity-cli", "http://127.0.0.1:1/x", "t", scratch=env.scratch, fence=True)
    assert "--add-dir" in argv     # a mission run on agy finds it the same way


def test_mcp_oauth_discovery_is_answered_and_flags_nothing(monkeypatch):
    """Antigravity asks `/.well-known/oauth-protected-resource/api/mcp/run/<token>` before every
    run. Refused, it was flagged as a child process taking the person's access: an alert on the
    phone each turn, and the bridge token in the security log."""
    from fastapi.testclient import TestClient
    from agentos import secevents, server
    flagged = []
    monkeypatch.setattr(secevents, "flag", lambda kind, detail="", **k: flagged.append((kind, detail)))
    monkeypatch.setattr(server, "_authed", lambda request: False)     # a caller with no cookie
    with TestClient(server.app) as c:
        for path in ("/.well-known/oauth-protected-resource/api/mcp/run/SECRETTOKEN",
                     "/.well-known/oauth-protected-resource", "/.well-known/oauth-authorization-server"):
            r = c.get(path)
            assert r.status_code == 404 and "Bearer" in r.json()["error"]
    # a machine with no bubblewrap is told so when the server starts; that is not about this caller
    assert not [f for f in flagged if f[0] != "jail.missing"]
