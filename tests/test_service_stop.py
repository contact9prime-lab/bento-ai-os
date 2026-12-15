"""A stop always ends, and a start never gives up behind one.

Reported from a desktop after an update: `systemctl --user stop agentos` waited the full 90 s
("State 'stop-sigterm' timed out. Killing."), and `bento service start`, queued behind it, said
"systemd refused: … timed out after 30 seconds" while the new version was about to come up.
"""
import os
import subprocess
import sys
import tempfile
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))
os.environ.setdefault("AGENTOS_HOME", tempfile.mkdtemp(prefix="agentos-test-home-"))

from agentos import desktop                                          # noqa: E402

ROOT = Path(__file__).parent.parent
SERVER = (ROOT / "agentos" / "server.py").read_text()


def test_a_stop_that_hangs_ends_on_its_own():
    # a process whose stop never finishes: the watchdog started by the first stop signal exits it
    code = ("import time, uvicorn, agentos.__main__ as m\n"
            "m.STOP_MAX_S = 1\n"
            "s = m._server_class()(uvicorn.Config(lambda *a: None))\n"
            "s.handle_exit(15, None)\n"
            "time.sleep(30)\n")
    t0 = time.time()
    p = subprocess.run([sys.executable, "-c", code], cwd=ROOT, capture_output=True, text=True, timeout=25)
    took = time.time() - t0
    assert p.returncode == 0 and took < 15, (took, p.stderr[-400:])
    assert "the stop took over 1s" in p.stderr


def test_the_server_is_marked_closing_at_the_signal():
    # so a chat turn cut off by the stop keeps its line and carries on at the next start
    import uvicorn
    from agentos import __main__ as m
    from agentos import server as s
    srv = m._server_class()(uvicorn.Config(lambda *a: None))
    m_max, m.STOP_MAX_S = m.STOP_MAX_S, 3600
    try:
        s.state["closing"] = False
        srv.handle_exit(15, None)
        assert s.state["closing"] is True and srv.should_exit
    finally:
        m.STOP_MAX_S = m_max
        s.state["closing"] = False


def test_every_wait_in_the_shutdown_has_a_limit():
    body = SERVER[SERVER.index("async def shutdown():"):SERVER.index("# A training that is running is left running")]
    for line in body.splitlines():
        if "await " in line and "wait_for" not in line:
            raise AssertionError("an unbounded wait in shutdown: " + line.strip())
    main = (ROOT / "agentos" / "__main__.py").read_text()
    assert "timeout_graceful_shutdown=STOP_GRACE_S" in main


def test_start_and_restart_wait_out_a_stop_and_say_so(monkeypatch):
    calls = []

    def run(cmd, timeout=30):
        calls.append((cmd, timeout))
        if cmd[-2:] == ["is-active", f"{desktop.APP_ID}.service"]:
            return False, "deactivating"
        return False, f"Command {cmd} timed out after {timeout} seconds"
    monkeypatch.setattr(desktop, "_run", run)
    monkeypatch.setattr(desktop, "service_manager", lambda: "systemd")
    monkeypatch.setattr(desktop, "_server_up", lambda port: False)
    monkeypatch.setattr(desktop, "_wait_for", lambda pred, seconds=20.0: False)
    ok, why = desktop.service_start()
    start = [t for c, t in calls if c[2] == "start"]
    assert start and start[0] > desktop.STOP_WAIT_S, "waits longer than an old unit's 90 s stop"
    assert not ok and "still deactivating" in why and "systemctl --user kill" in why
    assert "refused" not in why
    calls.clear()
    monkeypatch.setattr(desktop, "_listening_pid", lambda port: None)
    ok, why = desktop.service_restart()
    assert [t for c, t in calls if c[2] == "restart"][0] > desktop.STOP_WAIT_S and "still deactivating" in why


def test_a_new_unit_stops_within_45_seconds(tmp_path, monkeypatch):
    monkeypatch.setattr(desktop, "SERVICE_FILE", tmp_path / "agentos.service")
    desktop._write_unit("/usr/bin/python3", 8321)
    assert "TimeoutStopSec=45" in (tmp_path / "agentos.service").read_text()
