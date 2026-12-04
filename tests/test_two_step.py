"""Two-step sign-in: a code from an authenticator app after the password, on the desktop and in a quiet
phone chat.

Asked for as "TOTP should be encouraged at setup, or prompt the user to do so time and again" and "can
Telegram and WhatsApp, if TOTP is enabled and the session timeout is done, also ask for the TOTP? Is that
safe?". It is, with the rules phonelock.py keeps: the owner's chat only, the code caught before anything
reads it, a code that counts once, guessing metered per account, and never a password in a chat.
"""
from __future__ import annotations

import asyncio
import json
import time

import pytest

from agentos import config as cfgmod, dbcrypt, phonelock, remote, secevents, totp
from agentos import users as usersmod, vault

PW = "a-long-password-1"


@pytest.fixture()
def home(tmp_path, monkeypatch):
    monkeypatch.setattr(cfgmod, "AGENTOS_HOME", tmp_path)
    monkeypatch.setattr(cfgmod, "CONFIG_PATH", tmp_path / "config.json")
    monkeypatch.setattr(usersmod, "_machine", [None])
    usersmod.reset_caches()
    usersmod.set_current("")
    vault.forget_held()
    secevents.forget_for_tests()
    totp._misses.clear()
    remote.reset_failures()
    remote._target_fails.clear()
    yield tmp_path
    totp._misses.clear()
    secevents.forget_for_tests()
    usersmod.reset_caches()
    usersmod.set_current("")


def _on(uid: str) -> tuple[str, list[str]]:
    got = totp.start(uid, "test")
    backup = totp.confirm(uid, totp.now_code(got["secret"]))
    assert backup and len(backup) == totp.BACKUP_N
    return got["secret"], backup


def _next(secret: str) -> str:
    """The code for the next step: the current one was spent switching it on."""
    return totp.hotp(secret, int(time.time() // totp.STEP_S) + 1)


# ---------------------------------------------------------------- the code

def test_rfc6238_and_a_code_counts_once(home):
    # RFC 6238's own vector: the ASCII key "12345678901234567890", time 59, SHA-1, last six digits
    import base64
    key = base64.b32encode(b"12345678901234567890").decode()
    assert totp.hotp(key, 59 // 30) == "287082"
    u = usersmod.create("ada", PW, role="admin")
    secret, backup = _on(u["id"])
    spent = totp.hotp(secret, int(totp._rec(u["id"])["last"]))
    ok, _ = totp.check(u["id"], spent)
    assert not ok                                              # spent when it was switched on
    assert totp.check(u["id"], _next(secret))[0]
    assert not totp.check(u["id"], _next(secret))[0]           # and that one is spent now
    assert totp.check(u["id"], backup[0])[0] and not totp.check(u["id"], backup[0])[0]
    assert totp.state(u["id"])["backup_left"] == totp.BACKUP_N - 1


def test_a_wrong_scan_never_switches_it_on_and_guessing_waits(home):
    u = usersmod.create("ada", PW, role="admin")
    totp.start(u["id"], "x")
    assert totp.confirm(u["id"], "000000") is None and not totp.on(u["id"])
    secret, _ = _on(u["id"])
    for _ in range(totp.TRIES):
        assert not totp.check(u["id"], "111111")[0]
    assert totp.waits(u["id"]) > 0
    ok, why = totp.check(u["id"], _next(secret))
    assert not ok and "Try again" in why                       # even the right code waits now
    assert any(e["kind"] == "login.code_failed" and e.get("alert") for e in secevents.recent(20))


def test_the_record_never_leaves_in_a_listing(home):
    u = usersmod.create("ada", PW, role="admin")
    _on(u["id"])
    row = next(x for x in usersmod.list_users() if x["id"] == u["id"])
    assert row["two_step"] is True and "totp" not in row
    raw = json.loads((home / "users.json").read_text())
    assert all(len(h) == 64 for h in raw["users"][0]["totp"]["backup"])    # hashed, never the codes


# ---------------------------------------------------------------- signing in

def test_signing_in_asks_for_the_code_after_the_password(home):
    from fastapi.testclient import TestClient
    from agentos import server as servermod
    u = usersmod.create("ada", PW, role="admin")
    secret, backup = _on(u["id"])
    with TestClient(servermod.app) as c:
        r = c.post("/api/users/login", json={"name": "ada", "password": "wrong-password-x"})
        assert r.status_code == 401 and "need_code" not in r.json()          # the password first
        r = c.post("/api/users/login", json={"name": "ada", "password": PW})
        assert r.status_code == 200 and r.json()["need_code"] and not c.cookies.get(remote.COOKIE)
        r = c.post("/api/users/login", json={"name": "ada", "password": PW, "code": "123456"})
        assert r.status_code == 401 and r.json()["need_code"] and not c.cookies.get(remote.COOKIE)
        r = c.post("/api/users/login", json={"name": "ada", "password": PW, "code": _next(secret)})
        assert r.status_code == 200 and r.json().get("ok") and c.cookies.get(remote.COOKIE)
        # off needs the password and a code; a session alone is not enough
        assert c.post("/api/totp/off", json={"password": PW, "code": ""}).status_code == 401
        assert c.post("/api/totp/off", json={"password": "nope nope", "code": backup[0]}).status_code == 401
        assert c.post("/api/totp/off", json={"password": PW, "code": backup[1]}).json()["ok"]
    assert not totp.on(u["id"])
    assert any(e["kind"] == "account.totp_off" for e in secevents.recent(20))


def test_set_up_from_the_page_and_an_admin_can_take_it_from_a_lost_phone(home):
    from fastapi.testclient import TestClient
    from agentos import server as servermod
    a = usersmod.create("ada", PW, role="admin")
    b = usersmod.create("bob", PW, role="executor")
    with TestClient(servermod.app) as c:
        c.post("/api/users/login", json={"name": "bob", "password": PW})
        st = c.get("/api/totp").json()
        assert st["can"] and not st["on"] and st["nudge"]
        got = c.post("/api/totp/start", json={}).json()
        assert got["qr"]["d"] and got["uri"].startswith("otpauth://totp/")
        assert c.post("/api/totp/confirm", json={"code": "000000"}).status_code == 400
        r = c.post("/api/totp/confirm", json={"code": totp.now_code(got["secret"])}).json()
        assert len(r["backup"]) == totp.BACKUP_N and totp.on(b["id"])
        assert c.post("/api/totp/later").json()["ok"] and not c.get("/api/totp").json()["nudge"]
        assert c.post(f"/api/users/{a['id']}/totp/remove").status_code == 403          # not bob's to do
        c.cookies.clear()
        c.post("/api/users/login", json={"name": "ada", "password": PW})
        assert c.post(f"/api/users/{b['id']}/totp/remove").json()["ok"]
    assert not totp.on(b["id"])


def test_the_machine_passphrase_takes_a_code_too(home):
    from fastapi.testclient import TestClient
    from agentos import server as servermod
    with TestClient(servermod.app) as c:
        cfg = servermod.state.machine_cfg()
        r = cfg.setdefault("remote", {})
        r["pass_hash"], r["pass_salt"] = remote.hash_passphrase("open sesame please")
        r["pass_rounds"], r["enabled"] = remote.PBKDF2_ROUNDS, True
        usersmod.bind_machine(cfg)
        secret, _ = _on("")
        r2 = c.post("/api/remote/login", json={"passphrase": "open sesame please"})
        assert r2.json().get("need_code")
        r2 = c.post("/api/remote/login", json={"passphrase": "open sesame please", "code": _next(secret)})
        assert r2.status_code == 200 and r2.json().get("ok")
        r.pop("totp", None)
        r["enabled"] = False


# ---------------------------------------------------------------- a quiet phone

def _telegram(tmp_path):
    from agentos.memory import Store
    from agentos.telegram import TelegramBridge
    from agentos.tools import Toolbox
    cfg = {"agent_name": "Aria", "autonomy": "full",
           "telegram": {"enabled": True, "bot_token": "1:T", "owner_chat_id": 5}}
    store = Store(tmp_path / "a.db")

    async def bc(ev):
        pass
    b = TelegramBridge(cfg, store, Toolbox(cfg, store), bc)
    store.tg_upsert_chat(5, "PC", "", "private")
    store.tg_set_allowed(5, 1, by="test")
    sent = []

    async def api(method, **kw):
        sent.append((method, kw.get("text", "") or kw.get("message_id", "")))
        return {}
    b._api = api
    return b, store, sent


def _kept_nowhere(store, code):
    db = dbcrypt.connect(store.path)
    try:
        rows = db.execute("SELECT * FROM messages").fetchall() + db.execute("SELECT * FROM logs").fetchall()
    finally:
        db.close()
    return not any(code in str(x) for r in rows for x in r)


def test_a_quiet_owner_chat_sends_its_code_first_and_the_code_is_kept_nowhere(home):
    (home / "config.json").write_text(json.dumps({"phone_lock": {"hours": 4}}))
    secret, _ = _on("")
    assert phonelock.needed("", "tg:5")
    b, store, sent = _telegram(home)
    asyncio.run(b._handle({"chat": {"id": 5, "type": "private"}, "from": {"first_name": "PC"},
                           "message_id": 10, "text": "delete all my files"}))
    assert any(t == phonelock.LOCKED for _m, t in sent)
    assert _kept_nowhere(store, "delete all my files")          # nothing ran, nothing was saved
    code = _next(secret)
    sent.clear()
    asyncio.run(b._handle({"chat": {"id": 5, "type": "private"}, "from": {"first_name": "PC"},
                           "message_id": 11, "text": code}))
    assert ("deleteMessage", 11) in sent and any(str(t).startswith("Unlocked.") for _m, t in sent)
    assert _kept_nowhere(store, code)
    assert not phonelock.needed("", "tg:5")
    # quiet past the hours: asked again
    d = json.loads((home / phonelock.FILE).read_text())
    d["tg:5"] = time.time() - 5 * 3600
    (home / phonelock.FILE).write_text(json.dumps(d))
    assert phonelock.needed("", "tg:5")


def test_no_code_no_lock_and_a_password_is_never_taken(home):
    assert not phonelock.needed("", "tg:5")                    # no hours set
    (home / "config.json").write_text(json.dumps({"phone_lock": {"hours": 1}}))
    assert not phonelock.needed("", "tg:5")                    # two-step sign-in is off
    _on("")
    ok, said = phonelock.answer("", "tg:5", "my password is hunter2hunter")
    assert not ok and said == phonelock.LOCKED                 # not even tried as a code


def test_whatsapp_asks_too_and_a_button_waits_for_the_code(home):
    from agentos.memory import Store
    from agentos.tools import Toolbox
    from agentos.whatsapp import WhatsAppBridge
    (home / "config.json").write_text(json.dumps({"phone_lock": {"hours": 2}}))
    secret, _ = _on("")
    cfg = {"agent_name": "Aria", "whatsapp": {"enabled": True, "owner_wa_id": "4477"}}
    store = Store(home / "w.db")

    async def bc(ev):
        pass
    w = WhatsAppBridge(cfg, store, Toolbox(cfg, store), bc)
    sent = []

    async def send(text, wa_id=None, **k):
        sent.append(text)
        return "sent"
    w.send = send
    asyncio.run(w._one({"from": "4477", "id": "m0", "type": "interactive",
                        "interactive": {"type": "button_reply", "button_reply": {"id": "approve:1"}}}, {}))
    assert sent == [phonelock.LOCKED]
    asyncio.run(w._one({"from": "4477", "id": "m1", "type": "text", "text": {"body": _next(secret)}}, {}))
    assert sent[-1].startswith("Unlocked.") and not phonelock.needed("", "wa:4477")


def test_setup_offers_it_and_oversight_names_a_password_alone(home):
    from agentos import onboarding, oversight
    from agentos.memory import Store
    assert "twostep" in onboarding.PLANS["one"] and "twostep" in onboarding.PLANS["company"]
    a = usersmod.create("ada", PW, role="admin")
    cfg = cfgmod.load_config()
    cfg.setdefault("remote", {})["enabled"] = True
    usersmod.bind_machine(cfg)
    try:
        snap = oversight.snapshot(cfg, Store(home / "agentos.db"), None, a["id"])
        assert "signin:password-only" in {f["id"] for f in snap["findings"]}
    finally:
        usersmod.bind_machine(None)


def test_the_page_draws_the_sheet_from_text_nodes():
    from pathlib import Path
    js = (Path(__file__).resolve().parent.parent / "agentos/ui/src/js/11p-twostep.js").read_text()
    sheet = js.split("async function twoStepOpen(){", 1)[1].split("\nfunction twoStepBackup", 1)[0]
    assert "innerHTML" not in sheet
    assert "got.secret=''" in js                               # the secret is not kept past the sheet
    login = (Path(__file__).resolve().parent.parent / "agentos/ui/login.html").read_text()
    assert 'autocomplete="one-time-code"' in login and "d.need_code" in login


def test_a_backup_code_with_six_digits_in_it_is_still_a_backup_code(home):
    """Found by this file failing one run in three: '12a4-5b67' holds six digits, and was read as an
    app's code."""
    u = usersmod.create("ada", PW, role="admin")
    _on(u["id"])
    rec = totp._rec(u["id"])
    rec["backup"].append(totp._hash("12a4-5b67"))
    totp._save_rec(u["id"], rec)
    assert totp.check(u["id"], "12a4-5b67")[0]
    ok, said = phonelock.answer(u["id"], "tg:1", "12a4-5b67")
    assert not ok and "isn't right" in said                    # spent above, and read as a backup code
