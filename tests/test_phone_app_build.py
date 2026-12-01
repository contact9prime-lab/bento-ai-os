"""An app asked for from a phone goes to App Studio with its chat, as one asked for at the desk.

Reported with a trace from Telegram: "Can you build a new application that provides news and
refreshes" on Claude Code wrote the HTML into a scratch folder, invented an `app-installer`
specialist to call create_app, was refused reading the file four times ("belongs to another
account"), pasted the whole app inline, and saved an app with no chat behind it. "Shouldn't this
be linked to the app builder?" The desk's chat turn had the answer (a file to write the app in,
saved after the turn as a version that records the chat); the phone's had none of it. Both now
use agentos/chatapp.py.
"""
import asyncio
import os
import re
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))
os.environ.setdefault("AGENTOS_HOME", tempfile.mkdtemp(prefix="agentos-test-home-"))

from agentos import chatapp, executors as execmod, phoneturn  # noqa: E402
from agentos.memory import Store                               # noqa: E402

#: as the owner has it: Settings → Executors lets Claude Code write files
WRITES = {"executors": {"claude_code": {"tools": ["Read", "Glob", "Grep", "Write", "Edit"]}}}
APP = "<!doctype html><html><head><title>{}</title></head><body>{}</body></html>"


def _cli_that_writes(html: str, seen: list):
    """A stand-in CLI turn: reads the file the note names, as Claude Code does, and writes it."""
    async def run_task(text, env, sink, run):
        seen.append(env.context)
        paths = re.findall(r"(/\S+?\.html)", env.context)
        target = next(p for p in paths if Path(p).name == "app.html")
        Path(target).write_text(html)
        await sink({"type": "text_delta", "text": "Built it."})
    return run_task


def test_a_phone_turn_builds_into_app_studio_with_its_chat(tmp_path, monkeypatch):
    store = Store(tmp_path / "a.db")
    cid = store.create_conversation("Telegram · PC")
    ws = tmp_path / "ws"
    ws.mkdir()
    seen: list = []
    monkeypatch.setattr(execmod, "default_workspace", lambda cfg: str(ws))
    monkeypatch.setattr(execmod, "drives", lambda e: True)
    monkeypatch.setattr(execmod, "run_task", _cli_that_writes(APP.format("News", "headlines"), seen))
    events: list = []

    async def sink(ev):
        events.append(ev)
    out = asyncio.run(phoneturn._on_cli(store, WRITES, None, "claude-code", "", cid,
                                        "Can you build a new application that provides news and refreshes",
                                        "telegram", sink, None, [], (), None, False))
    assert "you were asked to build" in seen[0].lower() or "app.html" in seen[0], "the turn was told where"
    apps = store.list_apps()
    assert [a["name"] for a in apps] == ["News"], "named from its <title>, never a second copy"
    assert store.app_for_conversation(cid)["id"] == apps[0]["id"], "App Studio's Builder finds this chat"
    assert {v["conversation_id"] for v in store.app_versions(apps[0]["id"])} == {cid}
    assert "News is in App Studio" in out["said"] and "Built it." in out["said"]
    assert any(e.get("type") == "app_saved" and e["new"] and e["conversation_id"] == cid for e in events)
    assert any(e.get("type") == "apps" for e in events), "App Studio and the desktop repaint"
    assert not [a for a in store.list_subagents() if a["name"] == "app-installer"]


def test_a_follow_up_from_the_phone_is_the_same_apps_next_version(tmp_path, monkeypatch):
    store = Store(tmp_path / "a.db")
    cid = store.create_conversation("Telegram · PC")
    aid = store.save_app("News", "", "", APP.format("News", "v1"), conversation_id=cid)
    ws = tmp_path / "ws"
    ws.mkdir()
    seen: list = []
    monkeypatch.setattr(execmod, "default_workspace", lambda cfg: str(ws))
    monkeypatch.setattr(execmod, "drives", lambda e: True)

    async def run_task(text, env, sink, run):
        seen.append(env.context)
        mine = next(p for p in re.findall(r"(/\S+?\.html)", env.context) if f"/{aid}/" in p)
        Path(mine).write_text(APP.format("News", "refreshes every 5 minutes"))
    monkeypatch.setattr(execmod, "run_task", run_task)

    async def sink(ev):
        pass
    out = asyncio.run(phoneturn._on_cli(store, WRITES, None, "claude-code", "", cid, "make it refresh every 5 minutes",
                                        "telegram", sink, None, [], (), None, False))
    assert "Earlier in this chat you built" in seen[0]
    assert [v["version"] for v in store.app_versions(aid)] == [2, 1] and len(store.list_apps()) == 1
    assert "as its next version" in out["said"]


def test_a_turn_that_builds_nothing_installs_nothing_and_says_nothing(tmp_path, monkeypatch):
    store = Store(tmp_path / "a.db")
    cid = store.create_conversation("Telegram · PC")
    monkeypatch.setattr(execmod, "default_workspace", lambda cfg: str(tmp_path))
    monkeypatch.setattr(execmod, "drives", lambda e: True)

    async def run_task(text, env, sink, run):
        await sink({"type": "text_delta", "text": "It's 21°C."})
    monkeypatch.setattr(execmod, "run_task", run_task)

    async def sink(ev):
        pass
    out = asyncio.run(phoneturn._on_cli(store, WRITES, None, "claude-code", "", cid, "what's the weather",
                                        "telegram", sink, None, [], (), None, False))
    assert out["said"] == "It's 21°C." and store.list_apps() == []


def test_the_name_drops_the_ask():
    assert chatapp.name_for("Can you build a new application that provides news and refreshes") \
        == "Provides News And Refreshes"
    assert chatapp.name_for("build an application that tracks prices") == "Tracks Prices"


def test_the_desk_keeps_a_clis_error_when_it_said_nothing():
    server = (Path(__file__).parent.parent / "agentos/server.py").read_text()
    i = server.index("def _exec_result() -> dict:")
    assert 'said = "[error] " + "; ".join(dict.fromkeys(cli_errors))' in server[i:i + 800]
    assert "cli_errors.append(" in server


def test_a_turn_that_cannot_write_is_told_before_it_builds(tmp_path):
    store = Store(tmp_path / "a.db")
    cid = store.create_conversation("Telegram · PC")
    env = execmod.Envelope(workspace=str(tmp_path), tools=("Read", "Glob", "Grep", "WebSearch"))
    env.context = ""
    assert chatapp.prepare(store, env, cid, "build me an app") == []
    assert "Settings → Executors" in env.context and "terminal" in env.context


def test_a_phone_reply_keeps_a_break_between_what_it_said_around_a_step(tmp_path, monkeypatch):
    """Seen on the live run: "Installing it now.I installed the PDF tables skill"."""
    monkeypatch.setattr(execmod, "drives", lambda e: True)

    async def run_task(text, env, sink, run):
        await sink({"type": "text_delta", "text": "Installing it now."})
        await sink({"type": "tool_start", "name": "mcp__bento__registry_install"})
        await sink({"type": "text_delta", "text": "I installed it."})
    monkeypatch.setattr(execmod, "run_task", run_task)
    said, _ = asyncio.run(execmod.forward("claude-code", "x", {}, str(tmp_path)))
    assert said == "Installing it now.\n\nI installed it."


def test_a_follow_up_edits_the_file_the_session_remembers(tmp_path, monkeypatch):
    """Found on the live run: turn 2 resumed Claude Code's session, which edited the file it had
    BUILT the app in, while the app was checked out to another file. The stopwatch it added was lost.
    Now the chat's app is checked out into that same file."""
    store = Store(tmp_path / "a.db")
    cid = store.create_conversation("Telegram · PC")
    ws = tmp_path / "ws"
    ws.mkdir()
    monkeypatch.setattr(execmod, "default_workspace", lambda cfg: str(ws))
    monkeypatch.setattr(execmod, "drives", lambda e: True)
    first: list = []

    async def build(text, env, sink, run):
        path = next(p for p in re.findall(r"(/\S+?\.html)", env.context) if "/builds/" in p)
        first.append(path)
        Path(path).write_text(APP.format("Big Clock", "clock"))
    monkeypatch.setattr(execmod, "run_task", build)

    async def sink(ev):
        pass
    asyncio.run(phoneturn._on_cli(store, WRITES, None, "claude-code", "", cid, "build a big clock app",
                                  "telegram", sink, None, [], (), None, False))
    aid = store.app_for_conversation(cid)["id"]

    async def resume(text, env, sink, run):      # it edits the file it remembers from turn 1
        Path(first[0]).write_text(APP.format("Big Clock", "clock and a stopwatch"))
    monkeypatch.setattr(execmod, "run_task", resume)
    out = asyncio.run(phoneturn._on_cli(store, WRITES, None, "claude-code", "", cid, "add a stopwatch tab",
                                        "telegram", sink, None, [], (), None, False))
    assert [v["version"] for v in store.app_versions(aid)] == [2, 1], out["said"]
    assert "stopwatch" in store.get_app(aid)["html"] and len(store.list_apps()) == 1


def test_build_my_own_after_an_offer_lands_in_the_file_the_session_was_given(tmp_path, monkeypatch):
    """Found on the live run: turn 1 offered a registry app and wrote nothing; turn 2 ("build my
    own") resumed the session and built into turn 1's file, and turn 2's own file stayed empty,
    so nothing was saved. A chat keeps its unsaved new-app folder from turn to turn."""
    store = Store(tmp_path / "a.db")
    cid = store.create_conversation("Telegram · PC")
    ws = tmp_path / "ws"
    ws.mkdir()
    monkeypatch.setattr(execmod, "default_workspace", lambda cfg: str(ws))
    monkeypatch.setattr(execmod, "drives", lambda e: True)
    first: list = []

    async def offer(text, env, sink, run):
        first.append(next(p for p in re.findall(r"(/\S+?\.html)", env.context) if "/builds/" in p))
        await sink({"type": "text_delta", "text": "Water Log is in the registry, free. Get it, or build your own?"})
    monkeypatch.setattr(execmod, "run_task", offer)

    async def sink(ev):
        pass
    asyncio.run(phoneturn._on_cli(store, WRITES, None, "claude-code", "", cid, "build a water tracker app",
                                  "telegram", sink, None, [], (), None, False))
    assert not store.list_apps(), "an offer builds nothing"

    async def build(text, env, sink, run):       # it writes where it was told in turn 1
        assert first[0] in env.context, "turn 2 is handed the same file"
        Path(first[0]).write_text(APP.format("Water Tracker", "water"))
    monkeypatch.setattr(execmod, "run_task", build)
    out = asyncio.run(phoneturn._on_cli(store, WRITES, None, "claude-code", "", cid, "no thanks, build my own",
                                        "telegram", sink, None, [], (), None, False))
    assert [a["name"] for a in store.list_apps()] == ["Water Tracker"], out["said"]
    assert "App Studio" in out["said"]
