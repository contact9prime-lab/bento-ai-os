"""Codex runs missions walled off by the jail (agentos/netfence.py), and an update is never older.

Codex keeps tools of its own that no flag removes on every version, so for a mission it runs in
the strict jail with a network of its own whose only ways out are its model's hosts and Bento's
bridge. The live run is packaging/dev/codex-fence/run.py (the real CLI, a stand-in model).
"""
import asyncio
import os
import shutil
import subprocess
from pathlib import Path

import pytest

from agentos import executors, jobs, netfence, updates as up


# ---------------------------------------------------------------- who runs missions

def test_codex_runs_missions_only_where_it_can_be_walled_off(monkeypatch):
    monkeypatch.setattr(executors, "jail_ready", lambda refresh=False: True)
    monkeypatch.setattr(netfence, "ready", lambda refresh=False: True)
    assert executors.runs_missions("codex") and executors.fenced("codex")
    monkeypatch.setattr(netfence, "ready", lambda refresh=False: False)
    assert not executors.runs_missions("codex")
    monkeypatch.setattr(netfence, "ready", lambda refresh=False: True)
    monkeypatch.setattr(executors, "jail_ready", lambda refresh=False: False)
    assert not executors.runs_missions("codex")
    # the others never needed the jail for it
    assert executors.runs_missions("claude-code") and executors.runs_missions("antigravity-cli")


def _codex_machine(monkeypatch, walled: bool):
    monkeypatch.setattr(executors, "resolve_engine", lambda cfg, requested="": "codex")
    monkeypatch.setattr(executors, "jail_ready", lambda refresh=False: True)
    monkeypatch.setattr(netfence, "ready", lambda refresh=False: walled)
    return {"engine": "codex", "default_model": "ollama/qwen3.5:9b",
            "providers": {"ollama": {"enabled": True}}}


def test_the_missions_line_names_the_brain_that_runs_them(monkeypatch):
    cfg = _codex_machine(monkeypatch, walled=True)
    r = jobs.readiness(cfg)
    assert r["ok"] and r["engine"] == "codex"
    assert r["note"].startswith("Missions run on Codex CLI, walled off")
    assert "qwen" not in r["note"]
    cfg = _codex_machine(monkeypatch, walled=False)
    r = jobs.readiness(cfg)
    assert r["ok"] and "qwen3.5:9b" in r["note"] and "can't be walled off here" in r["note"]
    for line in (jobs.readiness(_codex_machine(monkeypatch, True))["note"], r["note"]):
        assert "—" not in line, "one plain line, no dash clauses"


# ---------------------------------------------------------------- how it is started

def test_codex_is_told_to_switch_its_own_tools_off_on_the_bridge():
    tok = "s3cr3t-run-key-1234"
    argv, env = executors.bridge_parts("codex", f"http://127.0.0.1:8321/api/mcp/run/{tok}", tok,
                                       scratch="/tmp", fence=True)
    for feat in executors.CODEX_OFF:
        assert argv[argv.index(feat) - 1] == "--disable"
    assert 'web_search="disabled"' in " ".join(argv)
    assert env["BENTO_RUN_TOKEN"] == tok and tok not in " ".join(argv), "the token never on argv"


def test_the_walled_jail_is_strict_has_no_network_and_starts_the_relay_first(tmp_path):
    cwd = tmp_path / "cwd"
    cwd.mkdir()
    relay = ["/usr/bin/python3", "-I", "/tmp/x/relay.py", "18080", "/tmp/x/net.sock", "--"]
    argv = executors.jail_cli(["/usr/bin/true", "exec"], engine="codex", cwd=str(cwd),
                              rw=(str(cwd),), strict=True, net=False, prefix=relay)
    assert "--unshare-net" in argv
    joined = " ".join(argv)
    assert "--ro-bind / /" not in joined, "strict: only the system's own folders"
    i = argv.index(relay[0])
    assert argv[i:i + len(relay)] == relay and argv[i + len(relay)] == "/usr/bin/true"
    plain = executors.jail_cli(["/usr/bin/true"], engine="codex", cwd=str(cwd), rw=(str(cwd),))
    assert "--unshare-net" not in plain, "a chat's jail keeps the network as before"


def test_the_codex_gateway_is_its_provider_and_reached_through_the_fence(monkeypatch):
    monkeypatch.setenv(netfence.CODEX_BASE, "http://127.0.0.1:47222/v1")
    extra = executors.codex_provider()
    assert "model_provider=bento_base" in extra
    assert netfence.loopback_ports("codex", "http://127.0.0.1:8321/api/mcp/run/t") == [8321, 47222]
    assert netfence.hosts_for("codex") == netfence.HOSTS["codex"], "a loopback gateway is a port, not a host"
    monkeypatch.setenv(netfence.CODEX_BASE, "https://gw.example.org/v1")
    assert "gw.example.org" in netfence.hosts_for("codex")
    monkeypatch.delenv(netfence.CODEX_BASE)
    assert executors.codex_provider() == []


# ---------------------------------------------------------------- the proxy

async def _ask(sock: str, line: str) -> bytes:
    r, w = await asyncio.open_unix_connection(sock)
    w.write(line.encode())
    await w.drain()
    got = await asyncio.wait_for(r.read(200), 5)
    w.close()
    return got


def test_the_fence_lets_through_its_hosts_and_nothing_else(monkeypatch):
    async def go():
        # a stand-in for the machine's own proxy: says yes to everything and echoes
        seen = []

        async def upstream(r, w):
            head = await r.readuntil(b"\r\n\r\n")
            seen.append(head.split(b"\r\n", 1)[0].decode())
            w.write(b"HTTP/1.1 200 OK\r\n\r\n")
            await w.drain()
            data = await r.read(100)
            w.write(b"echo:" + data)
            await w.drain()
            w.close()
        srv = await asyncio.start_server(upstream, "127.0.0.1", 0)
        port = srv.sockets[0].getsockname()[1]
        monkeypatch.setenv("HTTPS_PROXY", f"http://127.0.0.1:{port}")
        monkeypatch.delenv("NO_PROXY", raising=False)
        monkeypatch.delenv("no_proxy", raising=False)
        f = await netfence.Fence(("api.openai.com",), []).open()
        try:
            got = await _ask(f.proxy_sock, "CONNECT example.com:443 HTTP/1.1\r\nHost: example.com\r\n\r\n")
            assert b"403" in got
            got = await _ask(f.proxy_sock, "CONNECT api.openai.com:80 HTTP/1.1\r\n\r\n")
            assert b"403" in got, "443 only"
            got = await _ask(f.proxy_sock, "GET http://api.openai.com/ HTTP/1.1\r\n\r\n")
            assert b"403" in got, "a plain request is not a tunnel"
            r, w = await asyncio.open_unix_connection(f.proxy_sock)
            w.write(b"CONNECT api.openai.com:443 HTTP/1.1\r\n\r\n")
            await w.drain()
            assert b"200" in await asyncio.wait_for(r.readuntil(b"\r\n\r\n"), 5)
            w.write(b"hello")
            await w.drain()
            assert await asyncio.wait_for(r.read(100), 5) == b"echo:hello"
            w.close()
            assert seen == ["CONNECT api.openai.com:443 HTTP/1.1"]
            assert set(f.refused) >= {"example.com:443", "api.openai.com:80"}
            assert f.let == ["api.openai.com"]
        finally:
            await f.close()
            srv.close()
        assert not f.folder.exists(), "its folder goes with it"
    asyncio.run(go())


@pytest.mark.skipif(not (netfence.ready() and executors.jail_ready() and shutil.which("curl")),
                    reason="needs bubblewrap with a network of its own, and curl")
def test_inside_the_wall_there_are_no_files_and_only_the_bridge(tmp_path):
    """The real jail: what a shell inside it can read and reach."""
    import http.server
    import threading

    class H(http.server.BaseHTTPRequestHandler):
        def do_GET(self):
            self.send_response(200)
            self.end_headers()
            self.wfile.write(b"bridge")

        def log_message(self, *a):
            pass
    srv = http.server.HTTPServer(("127.0.0.1", 0), H)
    port = srv.server_address[1]
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    home_file = Path.home() / ".bento-fence-test"

    async def go():
        home_file.write_text("private")
        cwd = tmp_path / "cwd"
        cwd.mkdir()
        f = await netfence.Fence(netfence.hosts_for("codex"), [port]).open()
        try:
            inner = ["/bin/sh", "-c",
                     f"cat ~/.bento-fence-test 2>/dev/null || echo NOFILE; "
                     f"curl -s --noproxy '*' http://127.0.0.1:{port}/; echo; "
                     f"curl -s -m 5 -o /dev/null -w 'web=%{{http_code}}' https://example.com/; echo; "
                     f"curl -s -m 5 --noproxy '*' -o /dev/null -w 'direct=%{{http_code}}' https://1.1.1.1/"]
            cmd = executors.jail_cli(inner, engine="codex", cwd=str(cwd), rw=(str(cwd),),
                                     ro=(str(f.folder),), strict=True, net=False,
                                     prefix=f.argv([], netfence.python_inside()))
            p = await asyncio.create_subprocess_exec(*cmd, env={**executors.child_env("codex"),
                                                                **netfence.Fence.env()},
                                                     stdout=-1, stderr=-1)
            out, _ = await asyncio.wait_for(p.communicate(), 60)
            return out.decode(), list(f.refused)
        finally:
            await f.close()
            home_file.unlink(missing_ok=True)
    out, refused = asyncio.run(go())
    srv.shutdown()
    assert "NOFILE" in out and "private" not in out
    assert "bridge" in out
    assert "web=000" in out and "direct=000" in out
    assert "example.com:443" in refused


# ---------------------------------------------------------------- updates never go back

class _Resp:
    def __init__(self, status, text):
        self.status_code, self.text = status, text

    def raise_for_status(self):
        if self.status_code >= 400:
            raise RuntimeError(self.status_code)


def _http(text):
    class C:
        def __init__(self, *a, **k):
            pass

        async def __aenter__(self):
            return self

        async def __aexit__(self, *a):
            return False

        async def get(self, url, **k):
            return _Resp(200, text) if url.endswith("/agentos/VERSION") else _Resp(404, "")
    return C


def test_a_branch_older_than_this_copy_is_never_an_update(monkeypatch):
    """Reported on 0.100.96 as "0.100.77 available": updates followed a test branch that master
    had moved past, and its own commits counted as waiting."""
    monkeypatch.setattr(up, "current", lambda: "0.100.96")
    monkeypatch.setattr(up, "git_state", lambda cfg, t=20: {
        "root": "/x", "on_branch": "master", "tracks": "try-it", "behind": 3, "ahead": 40,
        "commits": [{"hash": "abc", "title": "an old change"}], "error": ""})
    monkeypatch.setattr(up.httpx, "AsyncClient", _http("0.100.77\n"))
    res = asyncio.run(up.check({"updates": {"branch": "try-it"}}))
    assert res["older"] is True and res["update_available"] is False
    monkeypatch.setattr(up.httpx, "AsyncClient", _http("0.100.97\n"))
    res = asyncio.run(up.check({"updates": {"branch": "try-it"}}))
    assert res["older"] is False and res["update_available"] is True


def test_the_page_never_calls_an_older_version_available():
    src = Path(__file__).resolve().parents[1] / "agentos" / "ui" / "src" / "js"
    about = (src / "28-terminal-about.js").read_text()
    assert "verNewer(u.latest,u.current)" in about and "updOlderHTML" in about
    settings = (src / "11-settings.js").read_text()
    assert "verNewer(d.latest,d.current)" in settings and "updOlderHTML(d)" in settings


def test_where_codex_is_walled_off_a_mission_and_a_company_keep_it_on_codex(monkeypatch):
    """Reported as specialists and the other self answering on qwen while the brain was Codex:
    every hand-over fell back to the provider model because Codex could not be fenced."""
    from agentos import fabric
    monkeypatch.setattr(executors, "probe", lambda eid, refresh=False: {
        "installed": True, "title": executors.EXECUTORS_BY_ID[eid]["title"], "why_not": ""})
    monkeypatch.setattr(executors, "jail_ready", lambda refresh=False: True)
    monkeypatch.setattr(netfence, "ready", lambda refresh=False: True)
    b = fabric.agent_brain({}, {"name": "x", "model": "codex/gpt-6.3-astra"})
    assert b["engine"] == "codex" and b["fenced"] is True
    monkeypatch.setattr(executors, "resolve_engine", lambda cfg, requested="": "codex")
    b = fabric.agent_brain({"engine": "codex", "default_model": "ollama/qwen3.5:9b"}, {"name": "y"})
    assert b["engine"] == "codex" and "qwen" not in b["model"], "an unpinned agent rides Codex, not the old model"
