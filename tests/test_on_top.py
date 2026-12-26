"""Bento on top of the AI apps: work nobody is watching carries on with the next one when one runs out."""
import asyncio
import datetime as dt

import pytest

from agentos import executors, fallback, nextup


@pytest.fixture(autouse=True)
def clean():
    fallback.OUT.clear()
    was = fallback.TELL[0]
    yield
    fallback.OUT.clear()
    fallback.TELL[0] = was


@pytest.fixture
def two(monkeypatch):
    """Claude Code is the brain, Codex is here too."""
    monkeypatch.setattr(executors, "resolve_engine", lambda cfg=None: (cfg or {}).get("engine") or "aria")
    monkeypatch.setattr(executors, "probe", lambda e, *a, **k: {"installed": e in ("claude-code", "codex")})
    monkeypatch.setattr(executors, "switched_off", lambda cfg, e: False)
    monkeypatch.setattr(executors, "fenced", lambda e: e in ("claude-code", "codex"))
    monkeypatch.setattr(executors, "runs_missions", lambda e: e in ("claude-code", "codex"))
    return {"engine": "claude-code", "brain_fallbacks": [{"executor": "codex", "model": ""}], "team": {}}


def test_when_it_says_it_is_back():
    noon = dt.datetime(2026, 12, 26, 12, 0).timestamp()
    at = lambda t: dt.datetime.fromtimestamp(fallback.back_at(t, noon)).strftime("%H:%M")  # noqa: E731
    assert at("You've hit your limit · resets 3pm") == "15:00"
    assert at("usage limit reached, resets at 14:30") == "14:30"
    assert at("resets 9am") == "12:20"             # twenty-one hours off: looked at again sooner
    assert at("overloaded, try again in 5 minutes") == "12:20"


def test_a_limit_hands_background_work_on_and_gives_it_back(two):
    said = []
    fallback.TELL[0] = lambda *a: said.append(a[:2])
    assert fallback.cover(two) is two
    assert fallback.failed(two, "claude-code", "", ["You've hit your limit"], now=1000)
    assert fallback.failed(two, "claude-code", "", ["You've hit your limit"], now=1010)
    assert said == [("Claude Code", "Codex CLI")]     # said once
    assert fallback.cover(two, now=1100)["engine"] == "codex"
    assert fallback.cover(two, now=1010 + fallback.OUT_S + 1)["engine"] == "claude-code"
    assert two["engine"] == "claude-code"         # the person's choice is never changed


def test_a_refusal_or_nobody_else_changes_nothing(two):
    assert not fallback.failed(two, "claude-code", "", ["denied by the person"], now=1)
    assert not fallback.failed({**two, "brain_fallbacks": []}, "claude-code", "", ["usage limit"], now=1)
    assert not fallback.OUT


def test_thinking_goes_to_the_next_one_in_the_same_breath(two, monkeypatch, tmp_path):
    from types import SimpleNamespace

    from agentos.memory import Store
    asked = []

    async def bridge(prompt, system, url, token, relay, engine="", **kw):
        asked.append(engine)
        await relay({"type": "error", "message": "You've hit your limit"} if engine == "claude-code" else {"type": "text_delta", "text": "Here."})
    monkeypatch.setattr(executors, "run_on_bridge", bridge)
    tb = SimpleNamespace(store=Store(tmp_path / "a.db"), cfg=two, mcp=None)
    got = asyncio.run(executors.ask_fenced(two, tb, [{"role": "user", "content": "Plan it"}]))
    assert got[0] == "Here." and not got[2] and asked == ["claude-code", "codex"]
    asyncio.run(executors.ask_fenced(two, tb, [{"role": "user", "content": "And now?"}]))
    assert asked[-1] == "codex" and len(asked) == 3      # straight to it while the first is out


def test_a_missions_people_follow(two):
    from agentos import fabric
    assert fabric.agent_brain(two, {"name": "ivy"})["engine"] == "claude-code"
    fallback.failed(two, "claude-code", "", ["usage limit"])
    b = fabric.agent_brain(two, {"name": "ivy"})
    assert b["engine"] == "codex" and "Codex" in b["provider_name"]


def test_it_is_offered_once_there_are_two_and_nobody_was_asked(two, tmp_path):
    assert fallback.offer(two) is None
    o = fallback.offer({**two, "brain_fallbacks": []})
    assert o["executor"] == "codex" and o["main"] == "Claude Code"
    rows = nextup._machine({**two, "brain_fallbacks": []}, None, True, True, {"brain": True, "phone": True})
    assert [r["key"] for r in rows] == ["machine:backup-brain"]
    assert not nextup._machine({**two, "brain_fallbacks": []}, None, True, False, {"brain": True, "phone": True})
