"""Oversight sees the doors: the ports Bento listens on, the firewall, what agents reach on the disk,
somebody walking the API without a sign-in, and a sign-in from a place never used before.

Asked for as "does oversight show the system level firewall, does it report things coming from the
outside traffic which is anomalous", then "show the ports Bento is listening on, also the set of the
folders Bento has access and deny to all, this is strict jailboxing".
"""
from __future__ import annotations

import json
import os
import shutil
import socket
import subprocess
import time

import pytest

from agentos import config as cfgmod, exposure, oversight, secevents, signins, tools
from agentos import users as usersmod, vault
from agentos.memory import Store

PW = "a-long-password-1"


@pytest.fixture()
def home(tmp_path, monkeypatch):
    monkeypatch.setattr(cfgmod, "AGENTOS_HOME", tmp_path)
    monkeypatch.setattr(cfgmod, "CONFIG_PATH", tmp_path / "config.json")
    usersmod.reset_caches()
    usersmod.set_current("")
    vault.forget_held()
    oversight._pause_cache.clear()
    secevents.forget_for_tests()
    tools._strict_cache.update(path="", mtime=-1, on=False)
    yield tmp_path
    tools._strict_cache.update(path="", mtime=-1, on=False)
    secevents.forget_for_tests()
    usersmod.reset_caches()
    usersmod.set_current("")


def _cfg(home, **sandbox):
    cfg = cfgmod.load_config()
    ws = home / "ws"
    ws.mkdir(exist_ok=True)
    cfg["workspace"] = str(ws)
    cfg["sandbox"] = {"enabled": True, "root": "", "folders": [], **sandbox}
    return cfg


# ---------------------------------------------------------------- ports, measured

def test_the_ports_are_read_from_this_process_own_sockets():
    mine = socket.socket()
    mine.bind(("127.0.0.1", 0))
    mine.listen()
    wide = socket.socket()
    wide.bind(("0.0.0.0", 0))
    wide.listen()
    try:
        p1, p2 = mine.getsockname()[1], wide.getsockname()[1]
        got = exposure.listening({("tcp", p2): "the test's wide one"})
        if not got["known"]:
            pytest.skip(got["why"])
        rows = {(r["proto"], r["port"]): r for r in got["ports"]}
        assert rows[("tcp", p1)]["scope"] == "this computer"
        assert rows[("tcp", p2)]["scope"] == "network" and rows[("tcp", p2)]["name"] == "the test's wide one"
        # a network row reads first, and says who can reach it in words
        assert got["ports"][0]["scope"] == "network"
        assert "every network" in exposure.port_words(rows[("tcp", p2)])
    finally:
        mine.close()
        wide.close()


def test_a_closed_socket_is_not_listed_and_a_client_socket_never_is():
    s = socket.socket()
    s.bind(("127.0.0.1", 0))
    port = s.getsockname()[1]
    got = exposure.listening()
    if not got["known"]:
        pytest.skip(got["why"])
    assert ("tcp", port) not in {(r["proto"], r["port"]) for r in got["ports"]}   # bound, not listening
    s.close()


def test_the_firewall_is_on_off_or_unknown_and_never_switched_on_for_you():
    fw = exposure.firewall()
    assert fw["state"] in ("on", "off", "unknown") and fw["words"]
    cmds = exposure.firewall_commands({"state": "off"})
    if cmds and shutil.which("ufw"):
        assert cmds[0] == "sudo ufw allow OpenSSH"      # SSH first, or enabling locks the person out
    assert exposure.firewall_commands({"state": "on"}) == []


# ---------------------------------------------------------------- reach, and the strict jail

def test_reach_lists_the_folders_allowed_and_what_is_never_shown(home):
    cfg = _cfg(home)
    cfg["sandbox"]["folders"] = [{"path": str(home / "ws"), "mode": "rw", "users": []}]
    shared = home / "reports"
    shared.mkdir()
    cfg["sandbox"]["folders"].append({"path": str(shared), "mode": "ro", "users": []})
    r = exposure.reach(cfg)
    paths = {a["path"]: a["mode"] for a in r["allowed"]}
    assert paths[os.path.realpath(home / "ws")] == "rw"
    assert paths[str(shared)] == "ro"
    hidden = {h["path"] for h in r["hidden"]}
    assert {"/home", "/tmp", "/run"} <= hidden and str(home) in hidden
    assert r["strict"] is False and "Open:" in r["shell"] or not r["mechanism"]


def test_strict_is_the_machine_s_and_read_from_its_file(home):
    cfg = _cfg(home)
    assert tools.strict_jail() is False
    (home / "config.json").write_text(json.dumps({"sandbox": {"enabled": True, "strict": True}}))
    assert tools.strict_jail() is True
    assert tools.strict_jail({"sandbox": {"strict": False}}) is False      # a cfg that says wins
    base = tools.jail_base(True)
    assert "--ro-bind" in base and "/" not in [base[i + 1] for i, a in enumerate(base) if a == "--ro-bind"]
    assert tools.jail_base(False) == ["--ro-bind", "/", "/"]
    r = exposure.reach(cfg | {"sandbox": {**cfg["sandbox"], "strict": True}})
    assert r["strict"] and (r["system"] or not r["mechanism"])


@pytest.mark.skipif(tools.sandbox_mechanism() != "bwrap", reason="needs bubblewrap")
def test_a_strict_jail_runs_programs_and_hides_the_rest_of_the_disk(home):
    ws = home / "ws"
    ws.mkdir()
    probe = "/opt" if os.path.isdir("/opt") else "/var"
    for strict, seen in ((False, True), (True, False)):
        (home / "config.json").write_text(json.dumps({"sandbox": {"enabled": True, "strict": strict}}))
        argv = tools.bwrap_argv(str(ws), ["/bin/bash", "-lc",
                                          f"test -e {probe} && echo SEEN; python3 -c 'print(6*7)'; echo ok > f; cat f"])
        r = subprocess.run(argv, capture_output=True, text=True, timeout=60)
        assert r.returncode == 0, r.stderr
        assert "42" in r.stdout and "ok" in r.stdout
        assert ("SEEN" in r.stdout) is seen, (strict, r.stdout)


def test_a_cli_jail_is_strict_too(monkeypatch):
    monkeypatch.setattr(tools, "strict_jail", lambda cfg=None: True)
    from agentos import executors
    argv = executors._bwrap([])
    pairs = [(argv[i], argv[i + 1]) for i in range(len(argv) - 1)]
    assert ("--ro-bind", "/") not in pairs and ("--ro-bind", "/usr") in pairs


# ---------------------------------------------------------------- Oversight carries all of it

def test_oversight_has_a_firewall_row_a_listening_row_and_an_exposure_tab(home):
    cfg = _cfg(home)
    store = Store(home / "agentos.db")
    live = {"services": [], "ports": {"known": True, "why": "", "ports": [
        {"proto": "tcp", "addr": "0.0.0.0", "port": 8321, "scope": "network", "name": "Bento's page and API"},
        {"proto": "udp", "addr": "127.0.0.1", "port": 9, "scope": "this computer", "name": "x"}]}}
    snap = oversight.snapshot(cfg, store, live, "")
    by = {s["id"]: s for s in snap["systems"]}
    assert by["firewall"]["group"] == "Doors" and by["firewall"]["door"] == "oversight:exposure"
    assert by["ports"]["state"] == "note" and "TCP 8321" in by["ports"]["line"]
    ex = snap["exposure"]
    assert ex["ports"]["ports"] and ex["firewall"]["state"] in ("on", "off", "unknown") and ex["reach"]
    text = oversight.text(snap, "exposure")
    assert "What the network sees" in text and "What agents reach on this disk" in text
    if by["firewall"]["state"] == "warn":
        assert "doors:nofirewall" in {f["id"] for f in snap["findings"]}


def test_an_open_jail_is_a_finding_with_the_switch_as_its_fix(home):
    if tools.sandbox_mechanism() != "bwrap":
        pytest.skip("needs bubblewrap")
    cfg = _cfg(home)
    snap = oversight.snapshot(cfg, Store(home / "agentos.db"), None, "")
    f = {x["id"]: x for x in snap["findings"]}.get("reach:open")
    assert f and f["fix"] == {"do": "strict"}
    cfg["sandbox"]["strict"] = True
    snap = oversight.snapshot(cfg, Store(home / "agentos.db"), None, "")
    assert "reach:open" not in {x["id"] for x in snap["findings"]}


def test_the_page_draws_the_exposure_tab_from_text_it_escapes():
    from pathlib import Path
    js = (Path(__file__).resolve().parent.parent / "agentos/ui/src/js/27c-oversight.js").read_text()
    body = js.split("function ovExposure(d){", 1)[1].split("\n}\n", 1)[0]
    assert "p.name" in body and "a.path" in body and "fw.words" in body and "innerHTML" not in body, "every word is text"
    assert "'/api/oversight/strict'" in js


# ---------------------------------------------------------------- traffic from outside

def test_requests_with_no_sign_in_from_the_network_are_counted_and_an_expired_cookie_is_not(home):
    from fastapi.testclient import TestClient
    from agentos import server as servermod
    # "testclient" counts as loopback (remote.is_loopback), so this one comes from the network
    with TestClient(servermod.app, client=("203.0.113.5", 50000)) as c:
        for _ in range(secevents.KINDS["api.unauthed"][1]):
            assert c.get("/api/oversight").status_code == 401
        alerts = [e for e in secevents.recent(50) if e["kind"] == "api.unauthed"]
        assert alerts and any(e.get("alert") for e in alerts)
        secevents.forget_for_tests()
        c.cookies.set("agentos_session", "expired.cookie")
        for _ in range(40):
            c.get("/api/oversight")
        assert not [e for e in secevents.recent(50) if e["kind"] == "api.unauthed" and e.get("alert")
                    and e["at"] > alerts[0]["at"]]


def test_a_sign_in_from_a_new_place_is_news_and_the_first_one_is_not(home):
    a = signins.note("u1", "203.0.113.7", "Mozilla/5.0 (X11; Linux x86_64) Chrome/141.0")
    assert a["first"] and not a["new"]
    b = signins.note("u1", "203.0.113.99", "Mozilla/5.0 (X11; Linux x86_64) Chrome/142.0")
    assert not b["new"]                                       # same /24, same browser family: same place
    c = signins.note("u1", "198.51.100.4", "Mozilla/5.0 (iPhone; CPU iPhone OS 18_0) Safari/604.1")
    assert c["new"] and c["device"] == "Safari on iPhone" and c["network"] == "198.51.100.0/24"
    d = signins.note("u1", "127.0.0.1", "curl/8")
    assert not d["new"] and d["local"]
    assert "new place" in signins.words(c, "ada")
    rows = signins.places("u1")
    assert all("." not in r["network"] or r["network"].endswith("/24") or r["network"] == "this computer"
               for r in rows)
    signins.note("", "203.0.113.7", "curl/8")
    assert oct((home / "signins.json").stat().st_mode & 0o777) == "0o600"


def test_the_login_route_records_where_it_came_from_and_flags_a_new_place(home):
    from fastapi.testclient import TestClient
    from agentos import server as servermod
    usersmod.create("ada", PW, role="admin")
    with TestClient(servermod.app) as c:
        h = {"user-agent": "Mozilla/5.0 (X11; Linux x86_64) Chrome/141.0"}
        assert c.post("/api/users/login", json={"name": "ada", "password": PW}, headers=h).status_code == 200
        c.cookies.clear()
        h = {"user-agent": "Mozilla/5.0 (iPhone; CPU iPhone OS 18_0) Safari/604.1"}
        assert c.post("/api/users/login", json={"name": "ada", "password": PW}, headers=h).status_code == 200
        # the note is written just after the answer, so a busy machine gets a moment to write it
        for _ in range(100):
            if any(e["kind"] == "login.new_place" for e in secevents.recent(50)):
                break
            time.sleep(0.05)
    u = usersmod.by_name("ada")
    devices = {r["device"] for r in signins.places(u["id"])}
    assert devices == {"Chrome on Linux", "Safari on iPhone"}
    assert any(e["kind"] == "login.new_place" and e.get("alert") for e in secevents.recent(50))
    assert "login.new_place" in oversight._ALERT_LEVEL and "api.unauthed" in oversight._ALERT_LEVEL
