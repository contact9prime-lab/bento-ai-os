"""Several other selves, each with backups, and a leadership vote. Asked as "in the alter-ego I don't
have other options to add fallback, and I should be able to add multiple folks so it would work like a
democracy at the leadership"."""
from pathlib import Path

import pytest

from agentos import executors, fabric, twin


@pytest.fixture()
def clis(monkeypatch):
    monkeypatch.setattr(executors, "probe", lambda e, **k: {"installed": True})
    monkeypatch.setattr(executors, "switched_off", lambda cfg, e: False)
    monkeypatch.setattr(executors, "resolve_engine", lambda cfg: "aria")
    monkeypatch.setattr(fabric, "_cli_pin_refused", lambda cli: "")


def test_several_selves_each_with_backups(clis):
    cfg = {"agent_name": "Bento", "providers": {"openai": {"api_key": "x"}}}
    twin.set_twin(cfg, "codex", backups=["openai/gpt-x"],
                  more=[{"engine": "claude-code", "backups": ["codex/default"]}])
    ss = twin.selves(cfg)
    assert [s["name"] for s in ss] == ["Bento-Codex", "Bento-Claude"]
    assert ss[0]["backups"] == ["openai/gpt-x"] and ss[1]["backups"] == ["codex/default"]
    d = twin.defn(cfg, None, "@bento-claude")
    assert d["name"] == "Bento-Claude" and d["model"].startswith("claude-code/") and d["backups"] == ["codex/default"]
    assert twin.is_name(cfg, "Bento-Claude") and twin.is_name(cfg, "bento-codex")
    # a later save that names neither keeps both
    twin.set_twin(cfg, "codex", opinion="always")
    assert len(twin.selves(cfg)) == 2 and twin.conf(cfg)["backups"] == ["openai/gpt-x"]


def test_two_selves_on_one_cli_and_a_bad_backup_are_refused(clis):
    cfg = {"agent_name": "Bento", "providers": {}}
    with pytest.raises(ValueError, match="already runs on that CLI"):
        twin.set_twin(cfg, "codex", more=[{"engine": "codex"}])
    with pytest.raises(ValueError, match="provider"):
        twin.set_twin(cfg, "codex", backups=["nowhere/model"])
    # three selves at most: every one asked is a whole model turn
    twin.set_twin(cfg, "codex", more=[{"engine": "claude-code"}, {"engine": "antigravity-cli"}])
    assert len(twin.selves(cfg)) == twin.MAX_SELVES


def test_everyone_answers_and_a_choice_is_a_vote_that_is_only_advice(clis):
    cfg = {"agent_name": "Bento", "providers": {}}
    twin.set_twin(cfg, "codex", more=[{"engine": "claude-code"}])
    note = twin.opinion_note(cfg, "mcp__bento__")
    assert 'delegate(subagent="Bento-Codex"' in note and 'delegate(subagent="Bento-Claude"' in note
    assert "count who picks what" in note and "the decision is the person's" in note
    assert "Bento-Codex on" in twin.lead_note(cfg) and "Bento-Claude on" in twin.lead_note(cfg)
    assert "each with an opinion" in twin.words(cfg)
    # one self keeps the words it always had
    one = {"agent_name": "Bento", "providers": {}}
    twin.set_twin(one, "codex")
    assert "Where we agree and differ" in twin.opinion_note(one) and "count" not in twin.opinion_note(one)


def test_the_brain_walks_a_selfs_backups_when_its_cli_cannot_run(clis, monkeypatch):
    cfg = {"agent_name": "Bento", "providers": {"openai": {"api_key": "x", "enabled": True}}}
    twin.set_twin(cfg, "codex", backups=["openai/gpt-x"])
    d = twin.defn(cfg)
    monkeypatch.setattr(executors, "probe", lambda e, **k: {"installed": False})
    b = fabric.agent_brain(cfg, d)
    assert b["model"] == "openai/gpt-x" and b["backup"] == 1


def test_the_settings_card_adds_selves_and_backups():
    js = (Path(__file__).resolve().parents[1] / "agentos/ui/src/js/11-settings.js").read_text()
    assert "Add another self" in js and "If it can't run here" in js and "twin-drop" in js
