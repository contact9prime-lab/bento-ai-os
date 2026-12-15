"""`bento version` says what the SERVER is on, and an update loads code that was never loaded.

Reported with a phone still showing the page from before the phone layout while
`bento version` on the machine said 0.100.71: the command reads the copy it runs from and
said nothing about the server, which is what a browser gets. A server that started before
its checkout last moved still runs the code from before; one that runs from another
checkout is on whatever that checkout is on. Both are read from the process and from git,
so a server of any age can be asked.
"""
import os
import subprocess
import sys
import time
from pathlib import Path

import pytest

from agentos import __main__ as cli
from agentos import config as cfgmod
from agentos import desktop

ROOT = Path(__file__).resolve().parent.parent
MINE = Path(desktop.__file__).resolve().parent.parent


def _checkout(tmp: Path, version="0.1.0") -> Path:
    root = tmp / "copy"
    (root / "agentos").mkdir(parents=True)
    (root / "agentos" / "__init__.py").write_text("")
    (root / "agentos" / "VERSION").write_text(version + "\n")
    git = lambda *a: subprocess.run(["git", "-C", str(root), "-c", "user.name=t", "-c", "user.email=t@example.com",
                                     "-c", "commit.gpgsign=false", *a], check=True, capture_output=True)
    git("init", "-q")
    git("add", "-A")
    git("commit", "-q", "-m", "one")
    return root


def test_when_a_process_started_and_when_a_checkout_moved_are_read_for_real(tmp_path):
    now = time.time()
    mine = desktop._started_at(os.getpid())
    if not Path("/proc/stat").exists():
        pytest.skip("no /proc here")
    assert now - 6 * 3600 < mine <= now + 1, "this test process started a moment ago, by the clock"
    assert desktop._started_at(999999999) == 0.0
    root = _checkout(tmp_path)
    assert abs(desktop._code_moved_at(root) - now) < 30
    assert desktop._code_moved_at(tmp_path) == 0.0, "a folder that is no checkout has no answer"


def test_the_server_is_found_by_the_process_that_holds_the_port(tmp_path):
    """A real process, listening, started in a checkout that is not this one."""
    root = _checkout(tmp_path, "0.9.9")
    code = ("import sys,http.server\n"
            "class H(http.server.BaseHTTPRequestHandler):\n"
            "    def do_GET(self):\n"
            "        self.send_response(200); self.send_header('X-Bento-Home', sys.argv[1]); self.end_headers(); self.wfile.write(b'{}')\n"
            "    def log_message(self,*a): pass\n"
            "s=http.server.HTTPServer(('127.0.0.1',0),H); print(s.server_address[1],flush=True); s.serve_forever()\n")
    proc = subprocess.Popen([sys.executable, "-c", code, cfgmod.home_id()], cwd=str(root),
                            stdout=subprocess.PIPE, text=True)
    try:
        port = int(proc.stdout.readline())
        if not desktop._listening_pid(port):
            pytest.skip("neither lsof nor ss can name the process here")
        st = desktop.running_state(port)
        assert st["root"] == root.resolve() and st["other"] is True and st["pid"] == str(proc.pid)
        assert st["label"].startswith("0.9.9") and st["stale"] is False
        assert desktop.served_root(port) == root.resolve()
        words = "\n".join(desktop.running_words(st))
        assert str(root.resolve()) in words and "0.9.9" in words and words.startswith("!")
    finally:
        proc.kill()
    # a server that says it serves another home is never read
    proc = subprocess.Popen([sys.executable, "-c", code, "0123456789abcdef"], cwd=str(root),
                            stdout=subprocess.PIPE, text=True)
    try:
        assert desktop.running_state(int(proc.stdout.readline())) == {}
    finally:
        proc.kill()


def test_a_server_older_than_its_code_is_said_with_the_command_that_loads_it(tmp_path, monkeypatch):
    root = _checkout(tmp_path)
    moved = desktop._code_moved_at(root)
    proc = {"pid": "41", "root": MINE, "port": 8321, "started": moved - 3600}
    monkeypatch.setattr(desktop, "server_process", lambda port=None: dict(proc))
    monkeypatch.setattr(desktop, "_code_moved_at", lambda r: moved)
    st = desktop.running_state()
    assert st["stale"] is True and st["other"] is False
    lines = desktop.running_words(st)
    assert lines[0].startswith("! ") and "still runs the code from before" in lines[0]
    assert "bento restart" in lines[-1]
    # started after the code arrived: one quiet line, nothing to do
    proc["started"] = moved + 60
    st = desktop.running_state()
    assert st["stale"] is False
    (line,) = desktop.running_words(st)
    assert line.startswith("  ") and "runs this version" in line
    # nothing answers: nothing is said
    monkeypatch.setattr(desktop, "server_process", lambda port=None: {})
    assert desktop.running_state() == {} and desktop.running_words({}) == []


def test_bento_version_names_what_the_server_is_on(monkeypatch, capsys):
    class A:
        action, arg, to = None, None, None
    monkeypatch.setattr(desktop, "running_state", lambda port=None: {"x": 1})
    monkeypatch.setattr(desktop, "running_words", lambda st: ["! The server on port 8321 still runs the code from before."])
    assert cli._version_cli(A()) == 0
    out = capsys.readouterr().out.splitlines()
    assert out[0].startswith("Bento Box AI ") and "still runs the code from before" in out[1]
    # the number is printed even when the server cannot be asked
    monkeypatch.setattr(desktop, "running_state", lambda port=None: 1 / 0)
    assert cli._version_cli(A()) == 0
    assert capsys.readouterr().out.startswith("Bento Box AI ")


def test_an_update_with_nothing_new_still_loads_code_the_server_never_loaded():
    src = (ROOT / "agentos/__main__.py").read_text()
    up = src[src.index("def _update_cli("):src.index("def _update_news(")]
    unchanged = up[up.index('if result.get("unchanged"):'):][:700]
    assert 'not st.get("other") and not st.get("stale")' in unchanged, \
        "an unchanged copy returns early only when the server is on it and loaded it"
    gate = up[up.index("moved = moved or head() != before"):]
    gate = gate[:gate.index("started, msg = desktop.service_restart()")]
    assert 'running_state().get("stale")' in gate and gate.index("stale") < gate.index("if not moved:\n        if other_failed")
    behind = src[src.index("def _served_behind("):src.index("def _update_cli(")]
    assert 'st.get("stale")' in behind and "running_words" in behind


def test_a_restart_that_left_the_old_server_on_the_port_is_a_failure(monkeypatch):
    """The unit restarts, but a server started by hand keeps the port and the old code."""
    monkeypatch.setattr(desktop, "service_manager", lambda: "systemd")
    monkeypatch.setattr(desktop, "_port", lambda: 8321)
    monkeypatch.setattr(desktop, "_run", lambda cmd, *a: (True, ""))
    monkeypatch.setattr(desktop, "_server_up", lambda port: True)
    monkeypatch.setattr(desktop, "_start_wait", lambda: 1)
    pids = iter(["500", "500"])
    monkeypatch.setattr(desktop, "_listening_pid", lambda port: next(pids))
    ok, why = desktop.service_restart()
    assert ok is False and "pid 500" in why and "did not start" in why
    pids = iter(["500", "731"])
    ok, why = desktop.service_restart()
    assert ok is True and why.startswith("restarted")
