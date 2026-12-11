"""`bento service here` makes the port run THIS copy, and `bento service status` says which.

Reported as "the bento CLI is updating, but the port of the service is another Bento": the
`bento` on the PATH ran from one checkout and updated it, while the service ran a second
checkout (a drop-in setting its folder, or a server started by hand). Each copy was right
about itself, and nothing could say which one the port belonged to, or make it this one.

Run against a stand-in `systemctl` that reads the real unit file and its drop-ins and starts
a real listening process in the folder the unit names, so the port is read the way the
product reads it: from the process that holds it.
"""
import json
import os
import signal
import socket
import subprocess
import sys
import textwrap
from pathlib import Path

import pytest

from agentos import __main__ as cli
from agentos import config as cfgmod
from agentos import desktop

MINE = Path(desktop.__file__).resolve().parent.parent

LISTENER = textwrap.dedent("""
    import sys, http.server
    class H(http.server.BaseHTTPRequestHandler):
        def do_GET(self):
            self.send_response(200); self.send_header('X-Bento-Home', sys.argv[1]); self.end_headers()
            self.wfile.write(b'{}')
        def log_message(self, *a): pass
    http.server.HTTPServer(('127.0.0.1', int(sys.argv[2])), H).serve_forever()
""")

# A systemctl that knows one unit: it reads the unit file and its drop-ins as systemd would
# (the last ExecStart and WorkingDirectory win), and `restart` starts the listener in the
# folder `python -m agentos` would import from.
FAKE = textwrap.dedent("""
    #!{py}
    import json, os, re, signal, subprocess, sys, time
    from pathlib import Path
    unit, state, port, home, listener = (os.environ["FAKE_UNIT"], os.environ["FAKE_STATE"],
                                         os.environ["FAKE_PORT"], os.environ["FAKE_HOME"],
                                         os.environ["FAKE_LISTENER"])
    args = [a for a in sys.argv[1:] if a != "--user"]
    st = json.loads(Path(state).read_text()) if Path(state).exists() else {{}}
    open(os.environ["FAKE_LOG"], "a").write(" ".join(args) + "\\n")
    def read():
        files = [Path(unit)] + sorted(Path(unit + ".d").glob("*.conf"))
        ex, wd = "", ""
        for f in files:
            if not f.exists():
                continue
            for ln in f.read_text().splitlines():
                if ln.startswith("ExecStart="): ex = ln.split("=", 1)[1]
                if ln.startswith("WorkingDirectory="): wd = ln.split("=", 1)[1]
        return ex, wd, [str(f) for f in files[1:]]
    def alive(pid):
        try:
            if int(pid or 0) <= 0: return False
            os.kill(int(pid), 0); return True
        except Exception:
            return False
    if args[0] == "show" and "--value" in args:
        prop = next(a.split("=", 1)[1] for a in args if a.startswith("--property="))
        if prop == "MainPID":
            print(st.get("pid") if alive(st.get("pid", 0)) else 0)
    elif args[0] == "show":
        ex, wd, drops = read()
        py = ex.split()[0] if ex else ""
        print("ExecStart={{ path=" + py + " ; argv[]=" + ex + " ; ignore_errors=no }}")
        print(f"WorkingDirectory={{wd}}")
        print(f"DropInPaths={{' '.join(drops)}}")
        print(f"MainPID={{st.get('pid') if alive(st.get('pid', 0)) else 0}}")
    elif args[0] == "is-active":
        print("active" if alive(st.get("pid", 0)) else "inactive")
        sys.exit(0 if alive(st.get("pid", 0)) else 3)
    elif args[0] == "is-enabled":
        print("enabled")
    elif args[0] in ("restart", "start"):
        if alive(st.get("pid", 0)):
            os.kill(int(st["pid"]), signal.SIGTERM); time.sleep(0.3)
        ex, wd, _ = read()
        py = ex.split()[0]
        # as systemd does: a user unit with no WorkingDirectory starts in the home folder,
        # and the process is started through the unit's own interpreter path (a venv link)
        cwd = wd or os.environ["FAKE_USERHOME"]
        p = subprocess.Popen([py, "-c", open(listener).read(), home, port], cwd=cwd,
                             start_new_session=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        st["pid"] = p.pid
        Path(state).write_text(json.dumps(st))
""").lstrip()


def _free_port() -> int:
    s = socket.socket()
    s.bind(("127.0.0.1", 0))
    port = s.getsockname()[1]
    s.close()
    return port


def _other_copy(tmp: Path) -> Path:
    root = tmp / "Documents" / "agentic-os"
    (root / "agentos").mkdir(parents=True)
    (root / "agentos" / "__init__.py").write_text("")
    (root / "agentos" / "VERSION").write_text("0.100.67\n")
    git = lambda *a: subprocess.run(["git", "-C", str(root), "-c", "user.name=t", "-c", "user.email=t@example.com",
                                     "-c", "commit.gpgsign=false", *a], check=True, capture_output=True)
    git("init", "-q")
    git("add", "-A")
    git("commit", "-q", "-m", "old")
    return root.resolve()


@pytest.fixture
def machine(tmp_path, monkeypatch):
    if not desktop.shutil.which("lsof") and not desktop.shutil.which("ss"):
        pytest.skip("neither lsof nor ss can name the process holding a port here")
    if not Path("/proc/self/cwd").exists():
        pytest.skip("no /proc here")
    port = _free_port()
    unit = tmp_path / "systemd" / "agentos.service"
    unit.parent.mkdir(parents=True)
    bin_ = tmp_path / "bin"
    bin_.mkdir()
    (bin_ / "systemctl").write_text(FAKE.format(py=sys.executable))
    (bin_ / "systemctl").chmod(0o755)
    (tmp_path / "listener.py").write_text(LISTENER)
    env = {"FAKE_UNIT": str(unit), "FAKE_STATE": str(tmp_path / "state.json"), "FAKE_PORT": str(port),
           "FAKE_HOME": cfgmod.home_id(), "FAKE_LISTENER": str(tmp_path / "listener.py"),
           "FAKE_LOG": str(tmp_path / "systemctl.log"), "FAKE_USERHOME": str(tmp_path / "userhome")}
    (tmp_path / "userhome").mkdir()
    for k, v in env.items():
        monkeypatch.setenv(k, v)
    monkeypatch.setenv("PATH", f"{bin_}:{os.environ['PATH']}")
    monkeypatch.setattr(desktop, "SERVICE_FILE", unit)
    monkeypatch.setattr(desktop, "_systemd_ok", lambda: True)
    monkeypatch.setattr(desktop, "_port", lambda: port)
    monkeypatch.setattr(desktop, "_start_wait", lambda: 10.0)
    m = {"port": port, "unit": unit, "tmp": tmp_path, "other": _other_copy(tmp_path), "env": env}
    yield m
    pids = []
    try:
        pids.append(json.loads(Path(env["FAKE_STATE"]).read_text()).get("pid"))
    except Exception:
        pass
    pids += m.get("extra", [])
    for pid in pids:
        try:
            os.kill(int(pid), signal.SIGKILL)
        except Exception:
            pass


def _calls(m) -> list:
    p = Path(m["env"]["FAKE_LOG"])
    return p.read_text().splitlines() if p.exists() else []


def test_a_drop_in_that_points_the_service_elsewhere_is_moved_aside_and_the_port_runs_this_copy(machine, capsys):
    m = machine
    desktop._write_unit(sys.executable, m["port"])
    drop = Path(str(m["unit"]) + ".d") / "dev.conf"
    drop.parent.mkdir()
    drop.write_text(f"[Service]\nWorkingDirectory={m['other']}\n")
    subprocess.run(["systemctl", "--user", "restart", "agentos.service"], check=True)
    assert desktop._wait_for(lambda: desktop.server_process(m["port"]).get("root") == m["other"], 10)

    runs = desktop.service_runs()
    assert runs["root"] == m["other"], "a drop-in's folder decides what `python -m agentos` imports"
    assert runs["dropins"] == [{"path": str(drop), "keys": ["WorkingDirectory"]}]

    # status names both copies and the way out
    assert cli._service_cli(type("A", (), {"action": "status"})()) == 0
    out = capsys.readouterr().out
    assert f"service runs: {m['other']} (0.100.67" in out and f"port runs:    {m['other']}" in out
    assert str(drop) in out and "bento service here" in out
    # and so does `bento version`
    assert "bento service here" in "\n".join(desktop.running_words(desktop.running_state(m["port"])))

    plan = desktop.here_plan()
    kinds = [k for k, *_ in plan["steps"]]
    assert kinds == ["aside", "start"], plan["steps"]

    ok, msg = desktop.serve_here(plan, say=lambda *_: None)
    assert ok, msg
    assert desktop.server_process(m["port"])["root"] == MINE
    assert not drop.exists(), "moved aside"
    aside = list(drop.parent.glob("dev.conf.off-*"))
    assert len(aside) == 1 and str(m["other"]) in aside[0].read_text(), "renamed, never deleted"
    assert desktop.here_plan()["steps"] == [], "nothing left to do"
    assert desktop.serve_here(say=lambda *_: None) == (True, f"port {m['port']} already runs this copy ({MINE})")


def test_a_unit_written_by_the_other_copy_is_pointed_at_this_one(machine):
    m = machine
    venv = m["other"] / ".venv" / "bin"
    venv.mkdir(parents=True)
    (venv / "python").symlink_to(sys.executable)
    desktop._write_unit(str(venv / "python"), m["port"])
    subprocess.run(["systemctl", "--user", "restart", "agentos.service"], check=True)
    assert desktop._wait_for(lambda: desktop.server_process(m["port"]).get("root") == m["other"], 10)
    assert desktop.service_runs()["root"] == m["other"]

    plan = desktop.here_plan()
    assert [k for k, *_ in plan["steps"]] == ["unit", "start"]
    ok, msg = desktop.serve_here(plan, say=lambda *_: None)
    assert ok, msg
    assert f"ExecStart={sys.executable} -m agentos serve" in m["unit"].read_text()
    assert desktop.server_process(m["port"])["root"] == MINE


def test_a_server_started_by_hand_is_stopped_so_the_service_can_take_the_port(machine):
    m = machine
    desktop._write_unit(sys.executable, m["port"])
    stray = subprocess.Popen([sys.executable, "-c", LISTENER, cfgmod.home_id(), str(m["port"])],
                             cwd=str(m["other"]), start_new_session=True)
    m["extra"] = [stray.pid]
    assert desktop._wait_for(lambda: desktop.server_process(m["port"]).get("root") == m["other"], 10)

    plan = desktop.here_plan()
    kinds = [k for k, *_ in plan["steps"]]
    assert kinds == ["stop", "start"], plan["steps"]
    assert f"pid {stray.pid}" in plan["steps"][0][2] and "did not start" in plan["steps"][0][2]
    ok, msg = desktop.serve_here(plan, say=lambda *_: None)
    assert ok, msg
    stray.wait(timeout=10)
    assert desktop.server_process(m["port"])["root"] == MINE


def test_the_command_shows_the_plan_and_changes_nothing_without_a_yes(machine, capsys, monkeypatch):
    m = machine
    desktop._write_unit(sys.executable, m["port"])
    drop = Path(str(m["unit"]) + ".d") / "dev.conf"
    drop.parent.mkdir()
    drop.write_text(f"[Service]\nWorkingDirectory={m['other']}\n")
    subprocess.run(["systemctl", "--user", "restart", "agentos.service"], check=True)
    assert desktop._wait_for(lambda: desktop.server_process(m["port"]).get("root") == m["other"], 10)
    before = _calls(m)

    monkeypatch.setattr(sys.stdin, "isatty", lambda: True)
    monkeypatch.setattr("builtins.input", lambda *_: "n")
    args = type("A", (), {"action": "here", "yes": False})()
    assert cli._service_cli(args) == 1
    out = capsys.readouterr().out
    assert f"move aside {drop}" in out and "Nothing changed." in out
    assert drop.exists() and not [c for c in _calls(m)[len(before):] if c.startswith("restart")]

    args.yes = True
    assert cli._service_cli(args) == 0
    assert "runs this copy" in capsys.readouterr().out
    assert desktop.server_process(m["port"])["root"] == MINE


def test_a_reinstall_restarts_a_unit_that_was_already_running():
    """`systemctl enable --now` leaves a running unit alone, so a reinstall from another
    copy kept serving the old one until the next reboot."""
    src = Path(desktop.__file__).read_text()
    body = src[src.index("def _install_linux"):src.index("def install(")]
    assert "was_active" in body and '"restart"' in body
    assert body.index("_write_unit(python, port)") < body.index('"enable", "--now"')


def test_here_is_listed_and_documented():
    src = Path(cli.__file__).read_text()
    assert '"here"' in src[src.index('p_svc = verb("service"'):src.index('p_restart = verb("restart"')]
    doc = (MINE / "docs" / "installation.md").read_text()
    assert "bento service here" in doc


def test_service_logs_never_pages():
    """journalctl's pager cut every line at the screen's edge ("python[11282]: Secu>")."""
    src = Path(desktop.__file__).read_text()
    body = src[src.index("def service_logs"):src.index("# launchd and the unsupervised path")]
    assert '"--no-pager"' in body
