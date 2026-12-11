"""An update that cannot fetch over SSH fetches the same repository over HTTPS, and says why.

Reported with a phone still on the old layout: the folder the server ran from fetched over SSH
with a key file that did not exist, so every update of it stopped at the download, four
versions back, while the terminal's copy (HTTPS) kept updating. The error said "no network, or
the branch is gone", and `bento update` reported the stuck copy as "current too".

Real repositories on disk. The HTTPS side is a folder (`HTTPS_BASE` is pointed at it), and SSH
is made to fail at once, so nothing here touches the network.
"""
import subprocess
from pathlib import Path

import pytest

from agentos import __main__ as cli
from agentos import desktop
from agentos import updates as upd

ROOT = Path(__file__).resolve().parent.parent


def git(cwd, *a):
    return subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@example.com",
                           "-c", "commit.gpgsign=false", "-c", "protocol.file.allow=always", *a],
                          cwd=str(cwd), check=True, capture_output=True, text=True).stdout.strip()


@pytest.fixture
def world(tmp_path, monkeypatch):
    """A published repository (acme/widget), a checkout of it whose origin is the SSH address,
    and one commit the checkout has not got yet."""
    # this machine's own git settings stay out of it: a global `insteadOf` (a build machine's
    # proxy has one) rewrites the SSH address before anything here sees it
    monkeypatch.setenv("GIT_CONFIG_GLOBAL", "/dev/null")
    monkeypatch.setenv("GIT_CONFIG_NOSYSTEM", "1")
    monkeypatch.delenv("GIT_CONFIG_COUNT", raising=False)
    hub = tmp_path / "hub" / "acme"
    hub.mkdir(parents=True)
    git(hub, "init", "-q", "--bare", "-b", "master", "widget.git")
    seed = tmp_path / "seed"
    git(tmp_path, "clone", "-q", str(hub / "widget.git"), str(seed))
    (seed / "a.txt").write_text("one\n")
    git(seed, "add", "-A"); git(seed, "commit", "-q", "-m", "one"); git(seed, "push", "-q", "origin", "HEAD:master")
    copy = tmp_path / "copy"
    git(tmp_path, "clone", "-q", str(hub / "widget.git"), str(copy))
    (seed / "a.txt").write_text("two\n")
    git(seed, "commit", "-q", "-am", "two"); git(seed, "push", "-q", "origin", "HEAD:master")
    git(copy, "remote", "set-url", "origin", "git@github.com:acme/widget.git")
    monkeypatch.setenv("GIT_SSH_COMMAND", "false")          # SSH fails at once, like a missing key
    monkeypatch.setenv("GIT_ALLOW_PROTOCOL", "file:ssh:https")
    monkeypatch.setattr(upd, "HTTPS_BASE", f"file://{tmp_path}/hub/")
    return {"copy": copy, "seed": seed, "cfg": {"updates": {"repo": "acme/widget", "branch": "master"}},
            "tip": git(seed, "rev-parse", "HEAD")}


def test_a_fetch_refused_over_ssh_is_made_over_https(world):
    copy, cfg = world["copy"], world["cfg"]
    assert git(copy, "rev-parse", "origin/master") != world["tip"]
    ok, words, env = upd.fetch_env(cfg, copy, "origin", "master")
    assert ok and "HTTPS" in words and "SSH was refused" in words
    assert git(copy, "rev-parse", "origin/master") == world["tip"], "the tracking branch moved, as a plain fetch moves it"
    # nothing in the checkout was rewritten: origin is still what the install came from
    assert git(copy, "remote", "get-url", "origin") == "git@github.com:acme/widget.git"
    assert "insteadof" not in git(copy, "config", "--local", "--list").lower()
    # and a child updater of that checkout fetches the same way with what came back
    assert env["GIT_TERMINAL_PROMPT"] == "0" and env["GIT_CONFIG_COUNT"] == str(len(upd.SSH_PREFIXES))
    assert all(env[f"GIT_CONFIG_VALUE_{i}"] == p for i, p in enumerate(upd.SSH_PREFIXES))


def test_settings_already_handed_to_git_this_way_are_kept(monkeypatch):
    monkeypatch.setenv("GIT_CONFIG_COUNT", "2")
    env = upd.https_env()
    assert env["GIT_CONFIG_COUNT"] == str(2 + len(upd.SSH_PREFIXES))
    assert "GIT_CONFIG_KEY_0" not in env and "GIT_CONFIG_KEY_1" not in env and "GIT_CONFIG_KEY_2" in env


def test_the_state_of_a_checkout_is_read_through_the_same_road(world, monkeypatch):
    monkeypatch.setattr(upd, "install_dir", lambda: world["copy"])
    monkeypatch.setattr(upd, "remote_name", lambda cfg: "origin")
    st = upd.git_state(world["cfg"])
    assert st["error"] == "" and st["behind"] == 1


def test_another_repository_is_never_swapped_in(world):
    """HTTPS is the same source by another road, never a different source."""
    copy = world["copy"]
    git(copy, "remote", "set-url", "origin", "git@github.com:someone/else.git")
    ok, words, env = upd.fetch_env(world["cfg"], copy, "origin", "master")
    assert not ok and env == {} and "HTTPS" not in words
    assert git(copy, "rev-parse", "origin/master") != world["tip"]
    # and a remote that is HTTPS already is not tried twice
    git(copy, "remote", "set-url", "origin", f"file://{copy.parent}/nowhere/acme/widget.git")
    ok, words, env = upd.fetch_env(world["cfg"], copy, "origin", "master")
    assert not ok and env == {} and "over HTTPS" not in words


def test_both_roads_closed_says_both_reasons(world, monkeypatch):
    monkeypatch.setattr(upd, "HTTPS_BASE", f"file://{world['copy'].parent}/nowhere/")
    ok, words, env = upd.fetch_env(world["cfg"], world["copy"], "origin", "master")
    assert not ok and env == {} and "over HTTPS:" in words


def test_the_reason_is_gits_own_line():
    said = ("no such identity: /home/x/.ssh/id_ed25119: No such file or directory\n"
            "git@github.com: Permission denied (publickey).\n"
            "fatal: Could not read from remote repository.\n\n"
            "Please make sure you have the correct access rights\nand the repository exists.")
    assert upd.git_reason(said).startswith("no such identity: /home/x/.ssh/id_ed25119")
    assert upd.git_reason("fatal: couldn't find remote ref nope") == "fatal: couldn't find remote ref nope"
    assert upd.git_reason("") == "git gave no reason"
    src = (ROOT / "agentos/updates.py").read_text()
    assert "no network, or the branch is gone" not in src.split("def git_state(")[1].split("\ndef ")[0]


def test_a_copy_that_could_not_be_checked_is_never_called_current(world, monkeypatch, capsys):
    """`bento update` on the terminal's copy, with the server running from another folder."""
    copy = world["copy"]
    (copy / "agentos").mkdir()
    (copy / "agentos" / "VERSION").write_text("0.1.0\n")
    monkeypatch.setattr(desktop, "running_state", lambda port=None: {"root": copy, "other": True, "stale": False})
    from agentos import config as cfgmod
    monkeypatch.setattr(cfgmod, "load_config", lambda: world["cfg"])
    # both roads closed: said, with git's reason, and never vouched for
    monkeypatch.setattr(upd, "HTTPS_BASE", f"file://{copy.parent}/nowhere/")
    cli._served_behind("origin/master")
    out = capsys.readouterr().out
    assert "could not be checked for updates" in out and "current too" not in out
    assert str(copy) in out and "0.1.0" in out and "bento update --apply" in out
    # the HTTPS road open: it is counted, by this copy's own code
    monkeypatch.setattr(upd, "HTTPS_BASE", f"file://{copy.parent}/hub/")
    cli._served_behind("origin/master")
    out = capsys.readouterr().out
    assert "1 commit(s) behind origin/master" in out and "current too" not in out


def test_the_served_copy_is_handed_the_road_that_worked():
    src = (ROOT / "agentos/__main__.py").read_text()
    up = src[src.index("def _update_cli("):src.index("def _update_news(")]
    part = up[up.index("updating that one too"):up.index("moved = moved or head() != before")]
    assert "upd.fetch_env(cfg, other" in part and "env={**os.environ, **road} if road else None" in part
