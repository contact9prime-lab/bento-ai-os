"""`bento update` — the terminal door onto machinery that already existed.

`agentos/updates.py` has done the real work for a long time: the version check, the
safety gate (`can_apply`), the fast-forward, the dependency sync, the test gate and the
rollback. It was reachable from the Settings panel and from a background watcher, and
from nowhere else — so on a headless box, which is exactly where a standing install
quietly falls behind, "update it" meant reading the source to find out what the panel
would have called. That is the gap CLAUDE.md's own rule names: a server capability
needs a way in without a pointer.

Nothing here re-implements any of that. These tests are about the two decisions the
CLI itself makes, and both are about not doing more than was asked:

  · a bare `bento update` CHECKS. It must never pull.
  · `--apply` finishes the job — including the restart, because files on disk that
    the running process has not loaded is a half-state nothing on screen explains.
"""

import argparse
import sys

import pytest

from agentos import __main__ as m


def _args(**kw):
    return argparse.Namespace(apply=kw.get("apply", False),
                              no_tests=kw.get("no_tests", False), tests=kw.get("tests", ""),
                              no_restart=kw.get("no_restart", False))


@pytest.fixture()
def upd(monkeypatch):
    """A fake `updates` module wired into the CLI, recording what got called."""
    from agentos import updates as real

    calls = {"check": 0, "apply": 0, "restart": 0}
    state = {"current": "0.2.0", "latest": "0.2.0", "update_available": False,
             "notes": "", "error": ""}
    gate = {"ok": True, "why": ""}
    outcome = {"ok": True, "from": "aaaaaaa", "to": "bbbbbbb", "files": 3,
               "version": "0.3.0", "unchanged": False}

    async def fake_check(cfg, force=False):
        calls["check"] += 1
        return dict(state)

    async def fake_apply(cfg, run_tests=True, log=None):
        calls["apply"] += 1
        calls["run_tests"] = run_tests
        return dict(outcome)

    monkeypatch.setattr(real, "check", fake_check)
    monkeypatch.setattr(real, "apply", fake_apply)
    monkeypatch.setattr(real, "can_apply", lambda cfg: (gate["ok"], gate["why"]))
    monkeypatch.setattr(real, "current", lambda: state["current"])
    monkeypatch.setattr(real, "install_dir", lambda: "/tmp/checkout")

    from agentos import desktop

    def fake_restart():
        calls["restart"] += 1
        return True, "restarted"

    monkeypatch.setattr(desktop, "service_restart", fake_restart)
    return calls, state, gate, outcome


# ------------------------------------------------------------------ nothing to do

def test_up_to_date_says_so_and_does_nothing(upd, capsys):
    calls, *_ = upd
    assert m._update_cli(_args()) == 0
    assert "up to date" in capsys.readouterr().out
    assert calls["apply"] == 0


def test_a_check_failure_is_reported_not_swallowed(upd, capsys):
    calls, state, *_ = upd
    state["error"] = "could not reach the update server (ConnectError)"
    assert m._update_cli(_args()) == 1
    assert "could not reach" in capsys.readouterr().out
    assert calls["apply"] == 0


# ------------------------------------------------------- an update is available

def test_a_bare_update_never_pulls(upd, capsys):
    """The load-bearing one. `bento update` rewriting the code that answers the
    user's turns, because they typed a verb, is not a thing this should ever do."""
    calls, state, *_ = upd
    state.update(latest="0.3.0", update_available=True)
    assert m._update_cli(_args()) == 0
    out = capsys.readouterr().out
    assert "0.3.0 is available" in out
    assert "bento update --apply" in out, "it does not say how to install it"
    assert calls["apply"] == 0, "a bare check pulled"


def test_it_says_upfront_when_this_machine_could_not_install_it(upd, capsys):
    """A checkout with local edits will refuse at --apply. Finding that out now beats
    finding it out halfway through an upgrade somebody scheduled overnight."""
    calls, state, gate, _ = upd
    state.update(latest="0.3.0", update_available=True)
    gate.update(ok=False, why="There are 4 uncommitted change(s) to tracked files")
    assert m._update_cli(_args()) == 1
    assert "uncommitted change" in capsys.readouterr().out
    assert calls["apply"] == 0


def test_apply_refuses_too_when_the_gate_is_shut(upd):
    calls, state, gate, _ = upd
    state.update(latest="0.3.0", update_available=True)
    gate.update(ok=False, why="not a git checkout")
    assert m._update_cli(_args(apply=True)) == 1
    assert calls["apply"] == 0


# --------------------------------------------------------------------- applying

def test_apply_pulls_and_restarts(upd, capsys):
    calls, state, *_ = upd
    state.update(latest="0.3.0", update_available=True)
    assert m._update_cli(_args(apply=True)) == 0
    assert calls["apply"] == 1
    assert calls["restart"] == 1, (
        "the files changed but the running process never loaded them — a half-state "
        "with nothing on screen to explain which version you are talking to")
    assert "aaaaaaa" in capsys.readouterr().out


def test_the_test_gate_is_on_unless_switched_off(upd):
    calls, state, *_ = upd
    state.update(latest="0.3.0", update_available=True)
    m._update_cli(_args(apply=True))
    assert calls["run_tests"] == "quick", "an update checks itself, in seconds, unless told otherwise"
    m._update_cli(_args(apply=True, tests="full"))
    assert calls["run_tests"] == "full"
    m._update_cli(_args(apply=True, no_tests=True))
    assert calls["run_tests"] == "none"


def test_no_restart_leaves_it_to_the_user_but_says_so(upd, capsys):
    calls, state, *_ = upd
    state.update(latest="0.3.0", update_available=True)
    assert m._update_cli(_args(apply=True, no_restart=True)) == 0
    assert calls["restart"] == 0
    assert "bento service restart" in capsys.readouterr().out


def test_a_failed_apply_is_an_error_and_nothing_is_restarted(upd, capsys):
    calls, state, _, outcome = upd
    state.update(latest="0.3.0", update_available=True)
    outcome.update(ok=False, error="the new version fails its own tests — rolled back")
    assert m._update_cli(_args(apply=True)) == 1
    assert calls["restart"] == 0, "a rolled-back update restarted the service anyway"
    assert "rolled back" in capsys.readouterr().out


def test_an_already_current_checkout_is_not_reported_as_an_update(upd, capsys):
    """`unchanged` — the published version moved but this checkout was already at that
    commit. Restarting for nothing is noise."""
    calls, state, _, outcome = upd
    state.update(latest="0.3.0", update_available=True)
    outcome.update(unchanged=True)
    assert m._update_cli(_args(apply=True)) == 0
    assert calls["restart"] == 0
    assert "nothing changed" in capsys.readouterr().out


# ------------------------------------------------------------------ the CLI wiring

def test_update_is_a_registered_subcommand():
    seen = {}
    real = argparse.ArgumentParser.parse_args

    def capture(self, *a, **k):
        seen["p"] = self
        raise SystemExit(0)

    argparse.ArgumentParser.parse_args = capture
    try:
        with pytest.raises(SystemExit):
            m.main()
    finally:
        argparse.ArgumentParser.parse_args = real
    sub = next(x for x in seen["p"]._actions
               if isinstance(x, argparse._SubParsersAction))
    assert "update" in sub.choices
    dests = {x.dest for x in sub.choices["update"]._actions}
    assert {"apply", "no_tests", "no_restart"} <= dests


def test_apply_defaults_to_off():
    """argparse's default IS the safety property tested above, stated once more where
    somebody changing the flag will see it."""
    seen = {}
    real = argparse.ArgumentParser.parse_args

    def capture(self, *a, **k):
        seen["p"] = self
        raise SystemExit(0)

    argparse.ArgumentParser.parse_args = capture
    try:
        with pytest.raises(SystemExit):
            m.main()
    finally:
        argparse.ArgumentParser.parse_args = real
    sub = next(x for x in seen["p"]._actions
               if isinstance(x, argparse._SubParsersAction))
    ap = next(x for x in sub.choices["update"]._actions if x.dest == "apply")
    assert ap.default is False


# ------------------------------------------------- the copy the server runs from

class _Ran:
    def __init__(self, rc=0, out=""):
        self.returncode, self.stdout, self.stderr = rc, out, ""


@pytest.fixture()
def served(upd, monkeypatch, tmp_path):
    """The server runs from another folder than this command. Nothing real is run: the other
    copy's updater and its git are recorded."""
    from agentos import desktop
    from agentos import updates as real
    other = tmp_path / "served"
    other.mkdir()
    box = {"state": {"root": other, "other": True, "stale": False}, "ran": [], "heads": iter(["aaa", "bbb"]),
           "behind": 0}

    real_run = m.subprocess.run     # the module is shared, so everything else still really runs

    def fake_run(cmd, **kw):
        if list(cmd[:3]) == ["git", "rev-parse", "HEAD"] and kw.get("cwd") == str(other):
            return _Ran(0, next(box["heads"], "bbb"))
        if "agentos" in cmd and "update" in cmd and "--help" in cmd:
            return _Ran(0, box.get("help", ""))          # which flags that copy's update knows
        if "agentos" in cmd and "update" in cmd:
            box["ran"].append((list(cmd), kw.get("cwd")))
            return _Ran(box.get("rc", 0))
        return real_run(cmd, **kw)

    monkeypatch.setattr(m.subprocess, "run", fake_run)
    monkeypatch.setattr(desktop, "running_state", lambda port=None: dict(box["state"]))
    monkeypatch.setattr(desktop, "served_root", lambda port=None: box["state"]["root"] if box["state"]["other"] else None)
    monkeypatch.setattr(real, "fetch_env", lambda *a, **k: (True, "", {}))
    monkeypatch.setattr(m, "_update_news", lambda other: None)
    monkeypatch.setattr(m, "_served_behind", lambda tracked: box.__setitem__("behind", box["behind"] + 1))
    return box, other


def test_apply_goes_on_to_the_servers_copy_when_this_one_is_current(upd, served, capsys):
    """Reported from a terminal: `bento update --apply` printed "up to date" and then
    "update that copy too: bento update --apply", which was the command just run. The folder
    the server ran from stayed four versions back."""
    calls, *_ = upd
    box, other = served
    assert m._update_cli(_args(apply=True, no_tests=True)) == 0
    out = capsys.readouterr().out
    (cmd, cwd), = box["ran"]
    assert cmd[1:] == ["-m", "agentos", "update", "--apply", "--no-restart", "--no-tests"] and cwd == str(other)
    assert "updating that one too" in out and "update that copy too" not in out
    assert calls["restart"] == 1 and calls["apply"] == 0, "this copy had nothing to take; the server's did, once"


def test_a_served_copy_that_knows_the_levels_gets_the_one_asked_for(upd, served):
    box, other = served
    box["help"] = "  --tests {none,quick,full}"
    assert m._update_cli(_args(apply=True)) == 0
    (cmd, _cwd), = box["ran"]
    assert cmd[-2:] == ["--tests", "quick"], "an old copy only knew --no-tests; this one is told the level"


def test_apply_loads_code_the_server_never_restarted_into(upd, served, capsys):
    calls, *_ = upd
    box, _ = served
    box["state"] = {"root": None, "other": False, "stale": True}
    assert m._update_cli(_args(apply=True)) == 0
    assert box["ran"] == [] and calls["restart"] == 1
    assert "still runs the code from before" in capsys.readouterr().out


def test_apply_with_everything_current_does_nothing(upd, served, capsys):
    calls, *_ = upd
    box, _ = served
    box["state"] = {"root": None, "other": False, "stale": False}
    assert m._update_cli(_args(apply=True)) == 0
    assert box["ran"] == [] and calls["restart"] == 0 and "up to date" in capsys.readouterr().out


def test_a_bare_check_still_only_says_so(upd, served, capsys):
    calls, *_ = upd
    box, _ = served
    assert m._update_cli(_args()) == 0
    assert box["ran"] == [] and calls["restart"] == 0 and box["behind"] == 1


def test_a_served_copy_that_fails_is_the_last_line_and_a_failure(upd, served, capsys):
    calls, *_ = upd
    box, other = served
    box["rc"] = 1
    box["heads"] = iter(["aaa", "aaa"])
    assert m._update_cli(_args(apply=True)) == 1
    out = capsys.readouterr().out
    assert "could not be updated" in out and out.strip().splitlines()[-1].startswith("✗") and calls["restart"] == 0


def test_what_is_new_after_an_update_asks_whose_on_a_machine_with_accounts(monkeypatch, capsys):
    """Reported from a machine with three accounts: the update ended on "this machine has
    accounts, so a command has to say whose", because it ran `setup --news` with nobody named."""
    from agentos import users as usersmod
    ran = []
    monkeypatch.setattr(m.subprocess, "run", lambda cmd, **k: ran.append(cmd))
    monkeypatch.setattr(sys.stdin, "isatty", lambda: True)
    monkeypatch.setattr(sys.stdout, "isatty", lambda: True)
    monkeypatch.setattr(usersmod, "enabled", lambda: True)
    monkeypatch.setattr(usersmod, "list_users", lambda: [{"name": "admin"}, {"name": "ada"}, {"name": "demo"}])
    monkeypatch.delenv("AGENTOS_USER", raising=False)
    m._update_news(None)
    out = capsys.readouterr().out
    assert ran == [] and "bento setup --news --user NAME" in out and "admin, ada, demo" in out
    # named, it runs for that person
    monkeypatch.setenv("AGENTOS_USER", "ada")
    m._update_news(None)
    assert ran and ran[0][-2:] == ["--user", "ada"]
    # one account, or none, runs as before
    ran.clear()
    monkeypatch.delenv("AGENTOS_USER")
    monkeypatch.setattr(usersmod, "list_users", lambda: [{"name": "admin"}])
    m._update_news(None)
    assert ran and ran[0][-1] == "--news"
