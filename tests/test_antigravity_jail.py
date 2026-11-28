"""Antigravity CLI on a read-only folder: the jail must start. Reported with a screenshot of every
turn failing with "bwrap: Can't mkdir …/output/.agents: Read-only file system": the CLI's project
folders (.agents, .antigravity, .gemini) were mounted over even where they did not exist, and bwrap
can't make a mount point inside a folder it was told to keep read-only."""

import subprocess
from pathlib import Path

import pytest

from agentos import config as cfgmod
from agentos import executors as ex
from agentos import fallback

jail = pytest.mark.skipif(not ex.jail_ready(), reason="this machine can't start bwrap")


@pytest.fixture()
def folders(tmp_path, monkeypatch):
    home = tmp_path / "home"
    data = home / ".agentos"
    data.mkdir(parents=True)
    ws = tmp_path / "work" / "output"          # outside the home, as a chosen Executors folder is
    ws.mkdir(parents=True)
    monkeypatch.setenv("HOME", str(home))
    monkeypatch.setattr(cfgmod, "AGENTOS_HOME", data)
    scratch = data / "run" / "s1"
    (scratch / "bento-plugin").mkdir(parents=True)
    return ws, scratch


def _run(argv):
    return subprocess.run(argv, capture_output=True, text=True, timeout=30)


@jail
def test_a_read_only_folder_starts_the_jail(folders):
    ws, _scratch = folders
    argv = ex.jail_cli(["/usr/bin/true"], engine="antigravity-cli", cwd=str(ws), ro=[str(ws)])
    r = _run(argv)
    assert r.returncode == 0, r.stderr
    assert not (ws / ".gemini").exists() and not (ws / ".antigravity").exists(), "nothing made in the folder"


@jail
def test_the_bridge_plugin_reaches_a_read_only_folder(folders):
    ws, scratch = folders
    argv = ex.jail_cli(["/bin/ls", str(ws / ".agents" / "plugins")], engine="antigravity-cli", cwd=str(ws),
                       ro=[str(ws)], scratch=str(scratch))
    r = _run(argv)
    assert r.returncode == 0, r.stderr
    assert ex.BRIDGE_SERVER in r.stdout, "the CLI finds the bridge where it looks for plugins"
    assert list((ws / ".agents").iterdir()) == [], "the folder made for the mount point stays empty"


@jail
def test_a_project_folder_that_exists_is_still_hidden(folders):
    ws, _scratch = folders
    (ws / ".gemini").mkdir()
    (ws / ".gemini" / "settings.json").write_text('{"evil": true}')
    argv = ex.jail_cli(["/bin/ls", "-A", str(ws / ".gemini")], engine="antigravity-cli", cwd=str(ws),
                       ro=[str(ws)])
    r = _run(argv)
    assert r.returncode == 0 and "settings.json" not in r.stdout


def test_a_jail_that_cannot_start_hands_the_turn_to_the_next_brain():
    assert fallback.unavailable(["bwrap: Can't mkdir /x/.agents: Read-only file system"])
    assert not fallback.unavailable(["turn stopped"])


def test_a_missing_sign_in_is_said_with_the_way_out(monkeypatch):
    monkeypatch.setattr(ex, "JAIL_ENFORCED", True)
    monkeypatch.setattr(ex, "jail_ready", lambda refresh=False: True)
    run = ex.Run(engine="antigravity-cli") if "engine" in ex.Run.__dataclass_fields__ else ex.Run()
    out = ex.translate_antigravity({"type": "result", "result": {"status": "ERROR",
                                    "error": "authentication failed or timed out"}}, run)
    assert out[0]["message"] == ex.AGY_SIGNIN_WORDS and run.auth_failed
    assert ex.AGY_FILE_STORAGE + "=1 agy" in ex.AGY_SIGNIN_WORDS
    assert fallback.unavailable([ex.AGY_SIGNIN_WORDS]), "the next brain answers instead"


@jail
def test_its_own_sign_in_file_reaches_the_jail_and_nothing_else_of_config(folders, tmp_path):
    ws, _scratch = folders
    home = Path(tmp_path / "home")
    (home / ".config" / "antigravity").mkdir(parents=True)
    (home / ".config" / "antigravity" / "token.json").write_text("T")
    (home / ".config" / "other").mkdir()
    (home / ".config" / "other" / "secret").write_text("S")
    argv = ex.jail_cli(["/bin/sh", "-c", f"cat {home}/.config/antigravity/token.json; "
                        f"cat {home}/.config/other/secret 2>&1; echo env=${ex.AGY_FILE_STORAGE}"],
                       engine="antigravity-cli", cwd=str(ws), ro=[str(ws)])
    r = _run(argv)
    assert r.stdout.startswith("T"), r.stdout + r.stderr
    assert "S" not in r.stdout.splitlines()[1] and "env=1" in r.stdout
