"""HTTPS for remote access on a home network, with this machine's own CA (lantls.py).

Asked for as "how can we handle plain HTTP over LAN?". With it on, this computer keeps plain HTTP on loopback
and every other machine reaches an HTTPS port; a phone trusts the CA once, checking its fingerprint.
"""
from __future__ import annotations

import json
import socket
import ssl
import threading

import pytest

from agentos import config as cfgmod, lantls, remote
from agentos import users as usersmod


@pytest.fixture()
def home(tmp_path, monkeypatch):
    monkeypatch.setattr(cfgmod, "AGENTOS_HOME", tmp_path)
    monkeypatch.setattr(cfgmod, "CONFIG_PATH", tmp_path / "config.json")
    usersmod.reset_caches()
    usersmod.set_current("")
    yield tmp_path
    usersmod.reset_caches()


def _cfg(**r):
    h, s = remote.hash_passphrase("open sesame please")
    return {"port": 8321, "remote": {"enabled": True, "pass_hash": h, "pass_salt": s,
                                     "pass_rounds": remote.PBKDF2_ROUNDS, **r}}


def _handshake(crt: str, key: str, cafile: str, name: str) -> str:
    """A real TLS server on loopback with the certificate, and a client trusting only `cafile`."""
    srv_ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
    srv_ctx.load_cert_chain(crt, key)
    lsock = socket.socket()
    lsock.bind(("127.0.0.1", 0))
    lsock.listen(1)
    port = lsock.getsockname()[1]
    err = []

    def serve():
        try:
            c, _ = lsock.accept()
            with srv_ctx.wrap_socket(c, server_side=True) as s:
                s.recv(1)
        except Exception as e:  # noqa: BLE001
            err.append(e)
    t = threading.Thread(target=serve, daemon=True)
    t.start()
    cli = ssl.create_default_context(cafile=cafile)
    try:
        with socket.create_connection(("127.0.0.1", port), timeout=5) as raw, \
                cli.wrap_socket(raw, server_hostname=name) as s:
            s.sendall(b"x")
            return "ok"
    except ssl.SSLError as e:
        return type(e).__name__
    finally:
        lsock.close()
        t.join(2)


def test_the_certificate_is_signed_by_this_machine_and_names_how_it_is_reached(home):
    cfg = _cfg(allowed_hosts=["bento.example.com"])
    got = lantls.ensure_cert(cfg)
    ca = lantls.ensure_ca()
    assert "localhost" in got["names"] and "bento.example.com" in got["names"]
    assert "127.0.0.1" in got["ips"]
    assert oct((home / "pki" / "web.key").stat().st_mode & 0o777) == "0o600"
    assert oct((home / "pki" / "web-ca.key").stat().st_mode & 0o777) == "0o600"
    # a client that trusts this machine's CA completes the handshake, by name and by address
    assert _handshake(got["crt"], got["key"], ca["crt"], "localhost") == "ok"
    assert _handshake(got["crt"], got["key"], ca["crt"], "127.0.0.1") == "ok"
    assert _handshake(got["crt"], got["key"], ca["crt"], "bento.example.com") == "ok"
    # a name the certificate doesn't carry is refused
    assert _handshake(got["crt"], got["key"], ca["crt"], "not-this-machine.example") != "ok"


def test_a_stranger_ca_is_refused(home, tmp_path_factory):
    got = lantls.ensure_cert(_cfg())
    elsewhere = tmp_path_factory.mktemp("elsewhere")
    import agentos.config as c
    keep = c.AGENTOS_HOME
    c.AGENTOS_HOME = elsewhere
    try:
        foreign = lantls.ensure_ca()["crt"]
    finally:
        c.AGENTOS_HOME = keep
    assert _handshake(got["crt"], got["key"], foreign, "localhost") != "ok"


def test_made_once_and_again_only_when_the_names_change(home):
    a = lantls.ensure_cert(_cfg())
    first = (home / "pki" / "web.crt").read_text()
    lantls.ensure_cert(_cfg())
    assert (home / "pki" / "web.crt").read_text() == first
    lantls.ensure_cert(_cfg(allowed_hosts=["new.example.com"]))
    assert (home / "pki" / "web.crt").read_text() != first
    ca1 = lantls.ensure_ca()["fp"]
    assert lantls.ensure_ca()["fp"] == ca1 and len(ca1.split(":")) == 32       # the CA is never re-made
    assert a["until"] > 0


def test_plain_http_stays_on_this_computer_once_https_is_on(home):
    cfg = _cfg()
    assert remote.bind_host(cfg) == "0.0.0.0"
    cfg["remote"]["https"] = True
    assert remote.bind_host(cfg) == "127.0.0.1"
    st = remote.status(cfg)
    assert st["https"]["on"] and st["https"]["port"] == lantls.DEFAULT_PORT
    assert all(a.startswith("https://") for a in st["addresses"])


def test_the_ca_is_downloadable_without_a_sign_in_only_while_https_is_on(home):
    from fastapi.testclient import TestClient
    from agentos import server as servermod
    with TestClient(servermod.app, base_url="http://localhost", client=("192.168.1.30", 5000)) as c:
        m = servermod.state.machine_cfg()
        m.setdefault("remote", {}).update(_cfg()["remote"])
        assert c.get("/bento-ca.crt").status_code == 404
        m["remote"]["https"] = True
        r = c.get("/bento-ca.crt")
        assert r.status_code == 200 and b"BEGIN CERTIFICATE" in r.content
        assert "PRIVATE" not in r.text
        m["remote"]["enabled"] = False
        m["remote"]["https"] = False


def test_oversight_names_plain_http_on_the_network(home):
    from agentos import oversight
    from agentos.memory import Store
    cfg = cfgmod.load_config()
    cfg["remote"] = _cfg()["remote"]
    snap = oversight.snapshot(cfg, Store(home / "agentos.db"), None, "")
    assert "doors:plain-http" in {f["id"] for f in snap["findings"]}
    cfg["remote"]["https"] = True
    snap = oversight.snapshot(cfg, Store(home / "agentos.db"), None, "")
    assert "doors:plain-http" not in {f["id"] for f in snap["findings"]}
