"""The lead's other self (agentos/twin.py): the same soul on another agent CLI, reached by name,
handed work, asked for a second opinion with @both, and first in line when the lead's brain is
down. Asked for as "one lead running on both Claude Code and Codex CLI"; the owner chose all four."""
import os
import sys
import tempfile
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).parent.parent))
os.environ.setdefault("AGENTOS_HOME", tempfile.mkdtemp(prefix="agentos-test-home-"))

from agentos import executors, fabric, fallback, twin               # noqa: E402
from agentos.memory import Store                                       # noqa: E402


@pytest.fixture()
def installed(monkeypatch):
    real = executors.probe
    monkeypatch.setattr(executors, "probe", lambda e, refresh=False:
                        {"installed": True} if e in ("codex", "claude-code") else real(e))


def _cfg(**kw):
    return {"agent_name": "Bento", "engine": "claude-code", "default_model": "", **kw}


def test_it_is_chosen_from_the_clis_bento_drives_and_never_the_leads_own(installed):
    cfg = _cfg()
    assert "own brain" in twin.problem(cfg, "claude-code")
    assert "drives" in twin.problem(cfg, "ollama")
    assert "isn't one of the models" in twin.problem(cfg, "codex", "gpt-9")
    with pytest.raises(ValueError):
        twin.set_twin(cfg, "claude-code")
    t = twin.set_twin(cfg, "codex", "gpt-6.3-astra")
    assert t == {"engine": "codex", "model": "gpt-6.3-astra", "name": "", "opinion": "asked", "fallback": True,
                 "backups": [], "more": []}
    assert twin.name(cfg) == "Bento-Codex" and twin.is_name(cfg, "@bento-codex")
    assert twin.set_twin(cfg, "") == {} and "twin" not in cfg


def test_its_soul_is_the_leads_and_its_brain_is_its_own_cli_whatever_the_team_switch(installed, monkeypatch):
    from agentos import config as cfgmod
    monkeypatch.setattr(cfgmod, "load_soul", lambda: "Calm, careful, and plain about risk.")
    cfg = _cfg(team={"own_brains": False})
    twin.set_twin(cfg, "codex")
    d = twin.defn(cfg)
    assert d["name"] == "Bento-Codex" and d["model"] == "codex/default" and d["twin"]
    assert "Calm, careful" in d["soul"] and "Bento's other self" in d["soul"]
    b = fabric.agent_brain(cfg, d)
    assert b["engine"] == "codex" and b["own"], b
    # an ordinary specialist pinned the same way still follows the switch
    assert not fabric.agent_brain(cfg, {"name": "x", "model": "codex/default"})["own"]


def test_it_is_reached_by_name_and_by_a_hand_over(installed, tmp_path):
    store = Store(str(tmp_path / "a.db"))
    cfg = _cfg()
    twin.set_twin(cfg, "codex")
    hit = fabric.parse_mention(store, "@Bento-Codex check this plan", cfg)
    assert hit and hit[0]["name"] == "Bento-Codex" and hit[1] == "check this plan"
    assert fabric.parse_mention(store, "@Bento-Codex check this plan") is None   # no cfg, no twin
    from agentos import company
    assert company.addresses(cfg, store)["agents"][0]["name"] == "Bento-Codex"
    note = twin.lead_note(cfg, prefix="mcp__bento__")
    assert 'mcp__bento__delegate(subagent="Bento-Codex"' in note


def test_at_both_asks_the_lead_to_hand_it_the_same_question(installed):
    cfg = _cfg()
    assert twin.wants_opinion(cfg, "@both is this safe?") == (False, "@both is this safe?")   # no twin
    twin.set_twin(cfg, "codex")
    assert twin.wants_opinion(cfg, "@both is this safe?") == (True, "is this safe?")
    assert twin.wants_opinion(cfg, "is this safe?") == (False, "is this safe?")
    twin.set_twin(cfg, "codex", opinion="always")
    assert twin.wants_opinion(cfg, "is this safe?")[0]
    assert not twin.wants_opinion(cfg, "@researcher look it up")[0]     # addressed to somebody
    note = twin.opinion_note(cfg)
    assert 'delegate(subagent="Bento-Codex"' in note and "Where we agree and differ" in note


def test_it_stands_first_when_the_leads_brain_is_down_and_only_if_allowed(installed):
    cfg = _cfg(brain_fallbacks=[{"executor": "aria", "model": "ollama/qwen3.5:9b"}])
    twin.set_twin(cfg, "codex", "gpt-6.3-astra")
    assert fallback.chain(cfg)[0] == {"executor": "codex", "model": "gpt-6.3-astra"}
    nxt = fallback.after(cfg, [], "claude-code", "", ["usage limit reached"], "")
    assert nxt == {"executor": "codex", "model": "gpt-6.3-astra"}
    twin.set_twin(cfg, "codex", "gpt-6.3-astra", fallback=False)
    assert fallback.chain(cfg)[0]["executor"] == "aria"


def test_delegate_finds_it_and_runs_it_as_a_specialist(installed, tmp_path):
    import asyncio
    from agentos.tools import Toolbox
    store = Store(str(tmp_path / "a.db"))
    cfg = _cfg(workspace=str(tmp_path))
    twin.set_twin(cfg, "codex")
    tb = Toolbox(cfg, store)
    got = {}

    class Fab:
        async def run_subagent(self, defn, task, **kw):
            got.update(defn=defn, task=task)
            return {"status": "ok", "model": defn["model"], "content": "My answer.", "fault": ""}
    tb.fabric = Fab()
    out = asyncio.run(tb.delegate("Bento-Codex", "Is this plan sound?"))
    assert got["defn"]["twin"] and got["task"] == "Is this plan sound?"
    assert "[subagent Bento-Codex · ok · model codex/default]" in out and "My answer." in out
