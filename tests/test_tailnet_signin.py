"""A sign-in reached over Tailscale on plain http comes back through the tailnet's https name.

Reported as "I use Tailscale and that IP is different than the return IP": Railway (and an MCP
server) can only send a browser back to https or to loopback, so from http://100.x.y.z:8321 the
sign-in ended on 127.0.0.1 on the person's own laptop."""
import asyncio
import json
import shutil
import subprocess
from pathlib import Path

import pytest

from agentos import tunnel

ROOT = Path(__file__).resolve().parent.parent


def _fake(monkeypatch, status: dict, serve):
    async def run(argv, timeout=25):
        if argv[1:3] == ["status", "--json"]:
            return 0, json.dumps(status)
        if argv[1:4] == ["serve", "status", "--json"]:
            return 0, json.dumps(serve) if serve is not None else "null"
        return 1, "unexpected"
    monkeypatch.setattr(tunnel, "_run", run)
    monkeypatch.setattr(tunnel, "_which", lambda n: "/usr/bin/tailscale")


RUNNING = {"BackendState": "Running", "Self": {"DNSName": "box.tail1234.ts.net.", "TailscaleIPs": ["100.80.1.2"]},
           "CertDomains": ["box.tail1234.ts.net"]}
LOCKED = {"port": 8321, "remote": {"enabled": True, "pass_hash": "x"}}


def test_a_published_port_is_its_https_address(monkeypatch):
    _fake(monkeypatch, RUNNING, {"Web": {"box.tail1234.ts.net:443": {"Handlers": {"/": {"Proxy": "http://127.0.0.1:8321"}}}}})
    got = asyncio.run(tunnel.tailnet_https(LOCKED))
    assert got["url"] == "https://box.tail1234.ts.net"


def test_another_port_published_is_not_this_machine(monkeypatch):
    _fake(monkeypatch, RUNNING, {"Web": {"box.tail1234.ts.net:443": {"Handlers": {"/": {"Proxy": "http://127.0.0.1:3000"}}}}})
    got = asyncio.run(tunnel.tailnet_https(LOCKED))
    assert got["url"] == "" and got["can"] is True and got["host"] == "box.tail1234.ts.net"


def test_no_certificates_says_the_one_time_switch(monkeypatch):
    _fake(monkeypatch, {**RUNNING, "CertDomains": []}, None)
    got = asyncio.run(tunnel.tailnet_https(LOCKED))
    assert not got["can"] and "login.tailscale.com/admin/dns" in got["why"]


def test_tailscale_not_running_says_so(monkeypatch):
    _fake(monkeypatch, {"BackendState": "Stopped"}, None)
    got = asyncio.run(tunnel.tailnet_https(LOCKED))
    assert not got["can"] and "tailscale up" in got["why"]


def test_the_tunnel_takes_either_lock(monkeypatch):
    from agentos import remote
    monkeypatch.setattr(remote, "accounts_lock", lambda: True)
    assert tunnel.gate({"remote": {"enabled": True}}) == ""            # accounts, no passphrase
    monkeypatch.setattr(remote, "accounts_lock", lambda: False)
    assert "passphrase or add an account" in tunnel.gate({"remote": {"enabled": True}})


@pytest.mark.skipif(not shutil.which("node"), reason="needs node")
def test_the_page_knows_a_tailscale_page():
    src = (ROOT / "agentos/ui/src/js/11i-clouddeploy.js").read_text()
    fn = src[src.index("function tailHttpPage(){"):]
    fn = fn[:fn.index("\n}\n") + 3]
    js = "var location;" + fn + """
const cases=[['http:','100.80.1.2',1],['http:','100.63.0.1',0],['http:','100.128.0.1',0],['https:','100.80.1.2',0],
 ['http:','box.tail1234.ts.net',1],['http:','[fd7a:115c:a1e0::1]',1],['http:','192.168.1.5',0],['http:','127.0.0.1',0]];
for(const [p,h,want] of cases){location={protocol:p,hostname:h};if(!!tailHttpPage()!==!!want){console.log('bad',p,h);process.exit(1)}}
console.log('ok');"""
    out = subprocess.run(["node", "-e", js], capture_output=True, text=True, timeout=30)
    assert out.stdout.strip() == "ok", out.stdout + out.stderr


def test_both_sign_ins_offer_it():
    cd = (ROOT / "agentos/ui/src/js/11i-clouddeploy.js").read_text()
    mcp = (ROOT / "agentos/ui/src/js/16-mcp-telegram-logs.js").read_text()
    assert "tailHttpsHTML('/?railway=open','Railway')" in cd
    # read before the button it replaces
    assert cd.count("${cloudRailwayTail()}<div class=\"cd-rw-row\"><button class=\"${tailHttpPage()?'endbtn':'save'} cd-go\"") == 2
    assert "tailHttpsGo('/?mcp=open')" in mcp and "get('mcp')" in mcp
    assert '@app.get("/api/tunnel/https")' in (ROOT / "agentos/server.py").read_text()


def test_not_the_operator_says_the_one_command(monkeypatch):
    async def run(argv, timeout=25):
        if argv[1:3] == ["status", "--json"]:
            return 0, json.dumps(RUNNING)
        return 1, "Access denied: serve config denied"
    monkeypatch.setattr(tunnel, "_run", run)
    monkeypatch.setattr(tunnel, "_which", lambda n: "/usr/bin/tailscale")
    ok, msg, url = asyncio.run(tunnel.start(LOCKED, "tailscale"))
    assert not ok and "sudo tailscale set --operator=" in msg
