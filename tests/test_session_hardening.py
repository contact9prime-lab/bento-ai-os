"""Sign-ins: hashed at OWASP's rounds, as long as the person says, and only where they were made.

Asked for as "how good is the API authentication and session?", then "session expiry can be set by the
user", "map the cookie to the host or which is calling it to prevent from outside" and "can the cookie
be shared?". A cookie is a bearer token and can be copied; these make a copy stop working anywhere it
wasn't signed in, and make an idle one end.
"""
from __future__ import annotations

import hashlib
import json
import time

import pytest

from agentos import config as cfgmod, remote, secevents, signins
from agentos import users as usersmod, vault

PW = "a-long-password-1"
CHROME = "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 Chrome/141.0 Safari/537.36"
SAFARI = "Mozilla/5.0 (iPhone; CPU iPhone OS 18_0 like Mac OS X) Safari/604.1"


@pytest.fixture()
def home(tmp_path, monkeypatch):
    monkeypatch.setattr(cfgmod, "AGENTOS_HOME", tmp_path)
    monkeypatch.setattr(cfgmod, "CONFIG_PATH", tmp_path / "config.json")
    usersmod.reset_caches()
    usersmod.set_current("")
    vault.forget_held()
    secevents.forget_for_tests()
    remote._seen.update(ids=None, dirty=0.0, wrote=0.0)
    remote.reset_failures()
    yield tmp_path
    remote._seen.update(ids=None, dirty=0.0, wrote=0.0)
    secevents.forget_for_tests()
    usersmod.reset_caches()
    usersmod.set_current("")


def _remote_on(servermod, on):
    """Remote access on, saved as the machine's admin would, so every account's view hears it."""
    cfg = servermod.state.machine_cfg()
    cfg.setdefault("remote", {})["enabled"] = on
    with usersmod.as_user(""):
        cfgmod.save_config(cfg)


# ---------------------------------------------------------------- hashing

def test_new_passwords_use_600k_rounds_and_an_old_hash_moves_up_at_the_next_sign_in(home):
    u = usersmod.create("ada", PW, role="admin")
    raw = json.loads((home / "users.json").read_text())
    me = next(x for x in raw["users"] if x["id"] == u["id"])
    assert me["rounds"] == usersmod.PW_ROUNDS == 600_000
    # an account made before: 200k and no rounds field
    me["pass_hash"] = hashlib.pbkdf2_hmac("sha256", PW.encode(), me["salt"].encode(), 200_000).hex()
    me.pop("rounds")
    gen = int(me.get("sgen") or 0)
    (home / "users.json").write_text(json.dumps(raw))
    usersmod.reset_caches()
    assert usersmod.verify_login("ada", "wrong password!") is None
    assert usersmod.verify_login("ada", PW)
    after = next(x for x in json.loads((home / "users.json").read_text())["users"] if x["id"] == u["id"])
    assert after["rounds"] == 600_000 and int(after.get("sgen") or 0) == gen     # nobody signed out
    assert usersmod.verify_login("ada", PW)
    assert "rounds" not in usersmod.get_safe(u["id"]) if hasattr(usersmod, "get_safe") else True
    assert all("rounds" not in x for x in usersmod.list_users())


def test_a_passphrase_is_checked_with_the_rounds_it_was_made_with():
    old_hash, salt = remote.hash_passphrase("open sesame now", rounds=remote.OLD_ROUNDS)
    assert remote.check_passphrase({"remote": {"pass_hash": old_hash, "pass_salt": salt}}, "open sesame now")
    new_hash, salt2 = remote.hash_passphrase("open sesame now")
    cfg = {"remote": {"pass_hash": new_hash, "pass_salt": salt2, "pass_rounds": remote.PBKDF2_ROUNDS}}
    assert remote.check_passphrase(cfg, "open sesame now") and not remote.check_passphrase(cfg, "nope nope nope")
    assert remote.PBKDF2_ROUNDS == 600_000


# ---------------------------------------------------------------- how long

def test_the_machine_sets_the_ceiling_and_an_account_may_only_choose_shorter(home, monkeypatch):
    cfg = {"remote": {"session_days": 14, "idle_minutes": 60}}
    assert remote.policy(cfg) == {"days": 14, "idle": 60, "network": False}
    monkeypatch.setattr(usersmod, "cfg_for", lambda uid, **k: {"session": {"days": 90, "idle_minutes": 15,
                                                                          "bind_network": True}})
    assert remote.policy(cfg, "u1") == {"days": 14, "idle": 15, "network": True}
    monkeypatch.setattr(usersmod, "cfg_for", lambda uid, **k: {"session": {"days": 3, "idle_minutes": 0}})
    assert remote.policy(cfg, "u1")["days"] == 3 and remote.policy(cfg, "u1")["idle"] == 60
    assert remote.policy({"remote": {"session_days": 99999, "idle_minutes": -5}})["days"] == remote.MAX_SESSION_DAYS


def test_an_idle_sign_in_ends_and_activity_keeps_it(home, monkeypatch):
    cfg = {"remote": {"session_days": 30, "idle_minutes": 10}}
    w = remote.where_of("192.168.1.20", CHROME, "bento.local:8321")
    tok = remote.WHERE.set(w)
    try:
        real = time.time
        monkeypatch.setattr(remote.time, "time", lambda: real() - 3600)       # signed in an hour ago
        cookie = remote.issue_session(cfg)
        monkeypatch.setattr(remote.time, "time", real)
        assert remote.why_refused(cfg, cookie) == "idle"
        claims = remote._verify(cfg, cookie) and json.loads(__import__("base64").urlsafe_b64decode(
            cookie.rpartition(".")[0] + "=="))
        remote.touch(claims)
        assert remote.why_refused(cfg, cookie) == ""
    finally:
        remote.WHERE.reset(tok)
    # with nobody to compare against (a background check), the idle clock is not read
    assert remote.why_refused(cfg, cookie) == ""


# ---------------------------------------------------------------- where

def test_a_cookie_stops_in_another_browser_at_another_name_or_on_the_internet():
    made = remote.where_of("192.168.1.20", CHROME, "bento.local:8321")
    claims = {"d": remote._short(made["device"]), "w": made["kind"], "h": remote._short(made["host"])}
    assert remote.moved(claims, made) == ""
    assert remote.moved(claims, remote.where_of("192.168.1.77", CHROME, "bento.local")) == ""   # another IP, same LAN
    assert remote.moved(claims, remote.where_of("192.168.1.20", SAFARI, "bento.local")) == "another browser"
    assert remote.moved(claims, remote.where_of("192.168.1.20", CHROME, "192.168.1.5")) == "another address"
    assert "internet" in remote.moved(claims, remote.where_of("93.184.216.34", CHROME, "bento.local"))
    strict = dict(claims, n=remote._short(made["net"]))
    assert remote.moved(strict, remote.where_of("192.168.7.20", CHROME, "bento.local")) == "another network"
    assert remote.moved({}, made) == ""                     # a cookie from before keeps working
    assert remote.place_kind("100.101.1.2") == "lan"        # a tailnet is yours
    assert remote.place_kind("127.0.0.1") == "local" and remote.place_kind("8.8.8.8") == "net"


def test_a_program_is_one_device_whatever_library_it_uses():
    assert signins.device("python-httpx/0.28") == signins.device("Python/3.13 websockets/16.0") == "a program"


def test_the_gate_refuses_a_moved_cookie_in_words_and_flags_it(home):
    from fastapi.testclient import TestClient
    from agentos import server as servermod
    usersmod.create("ada", PW, role="admin")
    with TestClient(servermod.app, client=("192.168.1.20", 50000)) as lan:
        _remote_on(servermod, True)
        r = lan.post("/api/users/login", json={"name": "ada", "password": PW}, headers={"user-agent": CHROME})
        assert r.status_code == 200
        cookie = lan.cookies.get(remote.COOKIE)
        assert lan.get("/api/session/policy", headers={"user-agent": CHROME}).status_code == 200
        r = lan.get("/api/session/policy", headers={"user-agent": SAFARI})
        assert r.status_code == 401 and "another browser" in r.json()["error"]
    with TestClient(servermod.app, client=("93.184.216.34", 50000)) as net:
        net.cookies.set(remote.COOKIE, cookie)
        r = net.get("/api/session/policy", headers={"user-agent": CHROME})
        assert r.status_code == 401
    assert any(e["kind"] == "session.moved" and e.get("alert") for e in secevents.recent(50))


def test_only_a_person_doing_something_moves_the_idle_clock(home):
    from fastapi.testclient import TestClient
    from agentos import server as servermod
    usersmod.create("ada", PW, role="admin")
    with TestClient(servermod.app, client=("192.168.1.20", 50000)) as c:
        _remote_on(servermod, True)              # the network gets nothing otherwise
        h = {"user-agent": CHROME}
        assert c.post("/api/users/login", json={"name": "ada", "password": PW}, headers=h).status_code == 200
        remote._seen["ids"] = {}
        c.get("/api/session/policy", headers=h)
        assert remote._seen["ids"] == {}                       # a page polling is not somebody
        r = c.post("/api/session/alive", json={}, headers=h)
        assert r.status_code == 200, r.text
        assert len(remote._seen["ids"]) == 1
        r = c.put("/api/session/policy", json={"days": 2, "idle_minutes": 30}, headers=h)
        assert r.status_code == 200 and r.json()["effective"]["days"] == 2 and r.json()["effective"]["idle"] == 30
        pol = c.get("/api/session/policy", headers=h).json()
        assert pol.get("mine", {}).get("days") == 2 and pol["effective"]["idle"] == 30, pol
        _remote_on(servermod, False)


def test_the_page_goes_to_sign_in_with_the_reason_and_pings_only_on_input():
    from pathlib import Path
    root = Path(__file__).resolve().parent.parent / "agentos/ui"
    js = (root / "src/js/09d-session.js").read_text()
    assert "'/api/session/alive'" in js and "keydown" in js and "pointerdown" in js
    assert "location.replace('/login'" in js and "encodeURIComponent(why)" in js
    assert "sessionGoneCheck" in (root / "src/js/09-websocket.js").read_text()
    login = (root / "login.html").read_text()
    assert "get('why')" in login and "err.textContent=why" in login
