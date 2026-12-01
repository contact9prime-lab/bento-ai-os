"""App Studio builds on the brain the menu bar shows.

Reported with a screenshot: the brain chip said Antigravity CLI, and App Studio's build said "Claude
Code is changing it". The Studio kept its own pick per browser, and the executor build path knew only
Claude Code."""
import inspect
from pathlib import Path

from agentos import executors, server

ROOT = Path(__file__).resolve().parents[1]


def test_every_driven_cli_can_build_as_a_file():
    src = inspect.getsource(server._run_build)
    assert "if model in execmod.DRIVEN:" in src
    assert 'if model == "claude-code":\n            from . import executors' not in src
    path = src.split("if model in execmod.DRIVEN:", 1)[1]
    # the envelope is the chosen CLI's, and the words name it
    assert "envelope_from(cfg, execmod.default_workspace(cfg), engine=model)" in path
    assert "{who} is {'changing' if existing else 'building'}" in path
    # only Claude Code has a spend ceiling, so only it promises one
    assert 'if model == "claude-code" else ""' in path
    assert "antigravity-cli" in executors.DRIVEN


def test_the_envelope_carries_the_engine():
    env = executors.envelope_from({}, "/tmp/x", engine="antigravity-cli")
    assert env.engine == "antigravity-cli"


def test_the_picker_follows_the_brain_and_lets_go_of_an_old_cli_pick():
    js = (ROOT / "agentos/ui/src/js/26-studio.js").read_text()
    assert "Same as my brain" in js
    assert "studioModelBrain" in js
    # a pick made under another brain, or an old CLI pick that isn't the brain, goes back to auto
    assert "pickedUnder!==brain" in js and "isCli&&cur!==brain" in js
    # only CLIs this OS drives are offered to build
    assert "e.drives!==false" in js
    assert '"drives": r["id"] in execmod.DRIVEN' in (ROOT / "agentos/server.py").read_text()
