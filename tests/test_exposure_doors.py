"""Oversight → Exposure can move Bento's own doors to this computer only, and back. Asked as "in the
oversight I should be able to reinstall the services to bind to 127.0.0.1 for the ports, just in case,
but that option should be there to fix and use"."""
from __future__ import annotations

import pytest

from agentos import config as cfgmod, exposure
from agentos import users as usersmod


@pytest.fixture()
def home(tmp_path, monkeypatch):
    monkeypatch.setattr(cfgmod, "AGENTOS_HOME", tmp_path)
    monkeypatch.setattr(cfgmod, "CONFIG_PATH", tmp_path / "config.json")
    usersmod.reset_caches()
    usersmod.set_current("")
    yield tmp_path
    usersmod.reset_caches()


def row(proto, port, scope="network", addr="0.0.0.0"):
    return {"proto": proto, "port": port, "scope": scope, "addr": addr}


def test_each_door_says_what_can_be_done_about_it():
    from agentos import provision, teamlink
    cfg = {"remote": {"enabled": True}}
    web = exposure.fix_for(cfg, row("tcp", 8321), 8321)
    assert web["kind"] == "web" and web["to"] == "local" and "tunnel" in web["words"]
    # once it is on this computer only, the way back is offered, and only because Bento put it there
    back = exposure.fix_for({"remote": {"enabled": True, "bind": "127.0.0.1"}},
                            row("tcp", 8321, "this computer", "127.0.0.1"), 8321)
    assert back["to"] == "network"
    assert exposure.fix_for({}, row("tcp", 8321, "this computer", "127.0.0.1"), 8321) is None
    team = exposure.fix_for({}, row("tcp", teamlink.team_port({})), 8321)
    assert team["kind"] == "team" and team["to"] == "local"
    for port in (provision.udp_port(), 5353):
        d = exposure.fix_for({}, row("udp", port), 8321)
        assert d["kind"] == "discovery" and d["to"] == "off"
    assert exposure.fix_for({}, row("tcp", 9999), 8321) is None


def test_the_route_moves_the_team_door_and_stops_discovery(home):
    from fastapi.testclient import TestClient
    from agentos import provision, server as servermod
    with TestClient(servermod.app, base_url="http://localhost") as c:
        mcfg = servermod.state.machine_cfg()
        before = dict(mcfg.get("team") or {})
        try:
            assert c.put("/api/oversight/exposure", json={"kind": "nope", "to": "local"}).status_code == 400
            r = c.put("/api/oversight/exposure", json={"kind": "team", "to": "local"})
            assert r.status_code == 200, r.text
            assert servermod.state.machine_cfg()["team"]["bind"] == "127.0.0.1"
            r = c.put("/api/oversight/exposure", json={"kind": "team", "to": "network"})
            assert "bind" not in servermod.state.machine_cfg()["team"]
            r = c.put("/api/oversight/exposure", json={"kind": "discovery", "to": "off"})
            assert r.status_code == 200 and provision.load()["watch"] is False
            c.put("/api/oversight/exposure", json={"kind": "discovery", "to": "on"})
            assert provision.load()["watch"] is None
        finally:
            mcfg["team"] = before


def test_the_page_port_is_changed_only_by_somebody_at_this_computer(home, monkeypatch):
    from fastapi.testclient import TestClient
    from agentos import desktop, server as servermod
    restarted = []
    monkeypatch.setattr(desktop, "restart_service", lambda: restarted.append(1) or "ok")
    monkeypatch.setenv("AGENTOS_BOUND_HOST", "0.0.0.0")
    with TestClient(servermod.app, base_url="http://localhost", client=("203.0.113.5", 5000)) as c:
        mcfg = servermod.state.machine_cfg()
        before = dict(mcfg.get("remote") or {})
        r = c.put("/api/oversight/exposure", json={"kind": "web", "to": "local"})
        assert r.status_code in (401, 403)
        assert (servermod.state.machine_cfg().get("remote") or {}).get("bind") != "127.0.0.1"
    try:
        with TestClient(servermod.app, base_url="http://localhost") as c:
            r = c.put("/api/oversight/exposure", json={"kind": "web", "to": "local"})
            assert r.status_code == 200 and r.json()["restarting"]
            assert servermod.state.machine_cfg()["remote"]["bind"] == "127.0.0.1"
    finally:
        servermod.state.machine_cfg()["remote"] = before


def test_the_terminal_and_the_page_offer_it():
    from pathlib import Path
    root = Path(__file__).resolve().parents[1]
    js = (root / "agentos/ui/src/js/27c-oversight.js").read_text()
    assert "ovDoorMove(p.fix)" in js and "/api/oversight/exposure" in js
    main = (root / "agentos/__main__.py").read_text()
    assert 'if act == "doors":' in main
