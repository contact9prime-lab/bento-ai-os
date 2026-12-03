"""The Bento Registry client (agentos/registryhub.py) against a stand-in registry.

The registry's server (Supabase migrations, the publish and download functions) is in
the website repo, bento-box-os-com, under supabase/. Its tools/check_registry.py checks
that its leak rules equal agentbundle._LEAK_RULES and its reserved names equal
registryhub.RESERVED.

Nothing here reaches the network: `_call` and `_fetch_bytes` are replaced by a
fake that keeps what was published, so the same signature the real `publish`
function checks is checked here on the way back.
"""

import base64
import hashlib
import json
import re
from pathlib import Path

import pytest

from agentos import agentbundle, registryhub as hub

ROOT = Path(__file__).resolve().parent.parent


class FakeHub:
    def __init__(self):
        self.calls = []
        self.files = {}
        self.machines = {}
        self.versions = {}
        self.profile = None

    def __call__(self, method, path, body=None, token="", headers=None, raw=False):
        self.calls.append((method, path.split("?")[0]))
        if path.startswith("/auth/v1/otp"):
            return {}
        if path.startswith("/auth/v1/verify") or path.startswith("/auth/v1/token"):
            return {"access_token": "acc", "refresh_token": "ref-secret", "expires_in": 3600,
                    "user": {"id": "u1"}}
        if path.startswith("/auth/v1/logout"):
            return {}
        if path.startswith("/rest/v1/profiles") and method == "GET":
            return [self.profile] if self.profile else []
        if path.startswith("/rest/v1/profiles"):
            self.profile = {"handle": body["handle"]}
            return None
        if path.startswith("/rest/v1/machines") and method == "GET":
            kid = path.split("key_id=eq.")[1]
            return [self.machines[kid]] if kid in self.machines else []
        if path.startswith("/rest/v1/machines") and method == "POST":
            self.machines[body["key_id"]] = {"key_id": body["key_id"], "public_key": body["public_key"],
                                            "revoked_at": None}
            return None
        if path.startswith("/functions/v1/publish"):
            self.last_body = body
            data = body["package"].encode()
            m = self.machines[body["key_id"]]
            from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey
            Ed25519PublicKey.from_public_bytes(base64.b64decode(m["public_key"])).verify(
                base64.b64decode(body["signature"]), ("sha256:" + hashlib.sha256(data).hexdigest()).encode())
            url = f"{hub.HUB_URL}/storage/v1/object/public/packages/{body['kind']}/{body['slug']}/{body['version']}.json"
            self.files[url] = data
            self.versions[(body["kind"], body["slug"])] = {
                "url": url, "sha256": hashlib.sha256(data).hexdigest(), "key_id": body["key_id"],
                "signature": body["signature"], "publisher_key": m["public_key"], "publisher": "ada",
                "version": body["version"], "name": body["name"], "revoked": False}
            return {"ok": True, "version": body["version"], "page": "x"}
        if path.startswith("/functions/v1/download"):
            q = dict(p.split("=") for p in path.split("?")[1].split("&"))
            return dict(self.versions[(q["kind"], q["slug"])])
        raise AssertionError(f"unexpected call {method} {path}")

    def fetch(self, url):
        return self.files[url]


@pytest.fixture
def fake(monkeypatch, tmp_path):
    f = FakeHub()
    monkeypatch.setattr(hub, "_call", f)
    monkeypatch.setattr(hub, "_fetch_bytes", f.fetch)
    monkeypatch.setattr(hub, "home", lambda: tmp_path)
    hub._ACCESS.clear()
    return f


def _signed_in(fake):
    hub.start_login("ada@example.org")
    hub.finish_login("123456")
    hub.set_handle("ada")
    hub.register_machine("test box")



def test_a_credential_blocks_and_personal_details_are_shown():
    pkg = {"format": hub.KINDS["skill"], "name": "x",
           "content": "call me on +44 7700 900123, ada@acme-corp.io, files in /home/ada/work, "
                      "box at 192.168.1.20, key sk-ant-abcdefghijklmnop1234"}
    text = hub.text_of(pkg)
    rep = hub.report("skill", text, pkg)
    assert not rep["ok"] and rep["verdict"] == "blocked"
    assert [b["what"] for b in rep["blocking"]] == ["an Anthropic API key"]
    seen = {w["what"] for w in rep["warnings"]}
    assert {"an email address", "a phone number", "a home folder", "a private network address"} <= seen
    assert rep["ack"] == hashlib.sha256(text.encode()).hexdigest()
    # the excerpt never repeats the whole thing
    assert all("acme-corp" not in w["excerpt"] for w in rep["warnings"])


def test_example_addresses_are_not_personal():
    pkg = {"format": hub.KINDS["soul"], "name": "s", "content": "write to someone@example.com"}
    rep = hub.report("soul", hub.text_of(pkg), pkg)
    assert rep["ok"] and not [w for w in rep["warnings"] if w["what"] == "an email address"]


def test_publish_stops_before_the_network(fake):
    pkg = {"format": hub.KINDS["skill"], "name": "x", "content": "ghp_" + "a" * 30}
    text = hub.text_of(pkg)
    with pytest.raises(hub.HubError, match="won't be published"):
        hub.publish("skill", "xx", "1.0.0", text, ack=hub.report("skill", text)["ack"])
    clean = hub.text_of({"format": hub.KINDS["skill"], "name": "x", "content": "hello"})
    with pytest.raises(hub.HubError, match="look at the report"):
        hub.publish("skill", "xx", "1.0.0", clean, ack="not-this")
    with pytest.raises(hub.HubError, match="sign in"):
        hub.publish("skill", "xx", "1.0.0", clean, ack=hub.report("skill", clean)["ack"])
    assert fake.calls == []


def test_the_session_is_in_the_vault_not_the_file(fake, tmp_path):
    from agentos import vault
    _signed_in(fake)
    st = hub.status()
    assert st["signed_in"] and st["handle"] == "ada" and st["registered"] and st["can_publish"]
    assert st["email"].startswith("ad…@")
    on_disk = (tmp_path / "registry" / "hub.json").read_text()
    assert "ref-secret" not in on_disk
    assert vault.get(hub.VAULT_NAME) == "ref-secret"
    assert (tmp_path / "registry" / "machine.key").stat().st_mode & 0o077 == 0
    hub.logout()
    assert not hub.status()["signed_in"]
    assert not vault.has(hub.VAULT_NAME)


def test_published_bytes_come_back_checked(fake):
    _signed_in(fake)
    pkg = hub.with_licence({"format": hub.KINDS["skill"], "name": "Tables", "description": "d",
                            "content": "# read tables"}, "MIT")
    text = hub.text_of(pkg)
    hub.publish("skill", "tables", "1.0.0", text, ack=hub.report("skill", text)["ack"], name="Tables")
    got = hub.fetch("skill", "tables", cfg={})
    assert got["package"] == pkg and got["pin_status"] == "first-install"
    cfg = hub.pin({}, got)
    assert hub.fetch("skill", "tables", cfg=cfg)["pin_status"] == "match"

    # a changed byte on the way is refused
    url = fake.versions[("skill", "tables")]["url"]
    fake.files[url] = fake.files[url].replace(b"read", b"rm -rf")
    with pytest.raises(hub.HubError, match="doesn't match"):
        hub.fetch("skill", "tables")

    # a record re-hashed to match tampered bytes still fails the signature
    fake.versions[("skill", "tables")]["sha256"] = hashlib.sha256(fake.files[url]).hexdigest()
    with pytest.raises(hub.HubError, match="signature"):
        hub.fetch("skill", "tables")


def test_a_file_from_anywhere_else_is_refused():
    with pytest.raises(hub.HubError, match="outside its own storage"):
        hub._fetch_bytes("https://evil.example/packages/x.json")


def test_names_and_versions_are_read_strictly():
    assert hub.parse_ref("app/hello-notes@1.2") == ("app", "hello-notes", "1.2")
    for bad in ("hello", "plugin/x", "app/../x", "app/X"):
        with pytest.raises(hub.HubError):
            hub.parse_ref(bad)
    assert hub.slug_of("My Great App!") == "my-great-app"



def test_the_desktop_publishes_the_bytes_it_reported(fake, tmp_path):
    """The page sends the report's hash, never the package: what was read is what goes."""
    from fastapi.testclient import TestClient

    from agentos import server as servermod
    _signed_in(fake)
    with TestClient(servermod.app) as c:
        st = servermod.state["store"]
        st.save_skill("Reg Tables", "reads tables", "# tables\nwrite to me: ada@acme-corp.io")
        rep = c.post("/api/store/registry/report", json={"kind": "skill", "item": "Reg Tables", "licence": "MIT"}).json()
        assert rep["ok"] and rep["warnings"] and rep["slug"] == "reg-tables"
        # personal details: not without the tick
        r = c.post("/api/store/registry/publish", json={"ack": rep["ack"], "slug": "reg-tables", "version": "1.0.0"})
        assert r.status_code == 400 and "tick" in r.json()["error"]
        # a hash the server never reported on
        r = c.post("/api/store/registry/publish", json={"ack": "0" * 64, "slug": "reg-tables",
                                                        "version": "1.0.0", "understood": True})
        assert r.status_code == 409
        r = c.post("/api/store/registry/publish", json={"ack": rep["ack"], "slug": "reg-tables",
                                                        "version": "1.0.0", "understood": True})
        assert r.json()["ok"], r.json()
        sent = fake.files[fake.versions[("skill", "reg-tables")]["url"]].decode()
        assert sent == rep["preview"][:len(sent)] and "Reg Tables" in sent

        # getting it back: checked, shown, and it never replaces the skill that is here
        got = c.post("/api/store/registry/get", json={"ref": "skill/reg-tables"}).json()
        assert got["preview"]["exists"] is True and got["publisher"] == "ada"
        r = c.post("/api/store/registry/install", json={"sha256": got["sha256"]})
        assert r.status_code == 409 and "left as it is" in r.json()["error"]
        st.delete_skill(st.get_skill("Reg Tables")["id"])
        got = c.post("/api/store/registry/get", json={"ref": "skill/reg-tables"}).json()
        r = c.post("/api/store/registry/install", json={"sha256": got["sha256"]}).json()
        assert r["ok"] and st.get_skill("Reg Tables")["source"] == "bento-registry:skill/reg-tables@1.0.0"
        st.delete_skill(st.get_skill("Reg Tables")["id"])


def _refusing(monkeypatch, tmp_path, msg, status):
    def call(method, path, body=None, token="", headers=None, raw=False):
        raise hub.HubError(msg, status, {})
    monkeypatch.setattr(hub, "_call", call)
    monkeypatch.setattr(hub, "home", lambda: tmp_path)


@pytest.mark.parametrize("msg,status,said", [
    ("Error sending confirmation email", 500, "couldn't send the email"),
    ("Error sending magic link email", 500, "couldn't send the email"),
    ("email rate limit exceeded", 429, "too many sign-in codes"),
    ("For security purposes, you can only request this after 42 seconds.", 429, "a code was just sent"),
])
def test_a_code_that_was_not_sent_says_why(monkeypatch, tmp_path, msg, status, said):
    """Reported as "the email comes but there is no code" with nothing on screen saying why."""
    _refusing(monkeypatch, tmp_path, msg, status)
    with pytest.raises(hub.HubError) as e:
        hub.start_login("ada@example.org")
    assert said in str(e.value)
    assert msg in str(e.value), "the registry's own words are kept for whoever runs it"


def test_a_wrong_code_says_ask_for_a_new_one(monkeypatch, tmp_path):
    _refusing(monkeypatch, tmp_path, "Token has expired or is invalid", 403)
    with pytest.raises(hub.HubError) as e:
        hub.finish_login("123456", "ada@example.org")
    assert "wrong or has expired" in str(e.value)


def test_the_sign_in_card_keeps_its_error_and_never_sends_an_email_as_a_code():
    js = (ROOT / "agentos/ui/src/js/25b-registry.js").read_text()
    assert 'class="reg-err" role="alert"' in js
    assert "REG.err = 'The code was not sent: '" in js
    assert "That is your email" in js


def test_the_store_can_publish_bentos_own_apps(fake, tmp_path):
    """Asked as "in the UI I am not able to see these apps": Publish listed only apps installed
    here, and Bento's own apps are package files in registry/apps that were never installed."""
    from fastapi.testclient import TestClient

    from agentos import sampleapps, server as servermod
    _signed_in(fake)
    with TestClient(servermod.app) as c:
        can = c.get("/api/store/registry/publishables").json()
        assert {x["id"] for x in can["samples"]} == {"sample:" + a["slug"] for a in sampleapps.APPS}
        rep = c.post("/api/store/registry/report", json={"kind": "app", "item": "sample:kanban-board", "licence": "MIT"}).json()
        assert rep["ok"] and rep["slug"] == "kanban-board"
        assert rep["summary"] == sampleapps.BY_SLUG["kanban-board"]["summary"], "the one line is filled in"
        r = c.post("/api/store/registry/publish", json={"ack": rep["ack"], "slug": "kanban-board", "version": "1.0.0",
                                                        "summary": rep["summary"], "understood": True}).json()
        assert r["ok"], r
        sent = json.loads(fake.files[fake.versions[("app", "kanban-board")]["url"]])
        mine = sampleapps.checked_in("kanban-board")
        assert sent["html"] == mine["html"], "the same app the terminal pushes"
        assert "ai" in sent["manifest"]["security"], "with the AI's review inside the signed manifest"
        bad = c.post("/api/store/registry/report", json={"kind": "app", "item": "sample:nope", "licence": "MIT"})
        assert bad.status_code == 400 and "no Bento app" in bad.json()["error"]


def test_the_publisher_name_can_be_changed_from_the_page():
    js = (ROOT / "agentos/ui/src/js/25b-registry.js").read_text()
    assert "reg-rename" in js and "regCall('handle'" in js


def test_app_studio_publishes_through_the_registrys_own_check():
    """Asked for as "can I share it on the registry directly from App Studio": the Studio's ⋯
    opens the Store's Publish card with the app chosen and checked; Publish is still pressed there."""
    ui = Path(__file__).parent.parent / "agentos" / "ui" / "src" / "js"
    studio = (ui / "26-studio.js").read_text()
    reg = (ui / "25b-registry.js").read_text()
    assert "regPublishFrom('app',aid)" in studio
    body = reg[reg.index("function regPublishFrom"):reg.index("async function regPubPaint")]
    assert "openApp('publish')" in body and "regPublish(" not in body
    paint = reg[reg.index("async function regPubPaint"):reg.index("async function regCheck")]
    assert "REG.want" in paint and "regCheck()" in paint


def test_the_publish_window_keeps_what_you_chose():
    """Reported as "it doesn't refresh or it goes back to selecting the old values when I change
    anything": the card lived inside the Store, which every `apps` broadcast rebuilt, and an App
    Studio request that hadn't finished checking picked the old app again on each repaint."""
    ui = Path(__file__).parent.parent / "agentos" / "ui" / "src" / "js"
    reg = (ui / "25b-registry.js").read_text()
    apps = (ui / "05-apps-registry.js").read_text()
    ws = (ui / "09-websocket.js").read_text()
    assert "publish:{id:'publish'" in apps and "render:renderRegPublish" in apps, "a window of its own"
    store = reg[reg.index("async function renderStoreRegistry"):reg.index("async function regCall")]
    assert "regPubPaint" not in store and "reg-pub-body" not in store, "the Store no longer draws the form"
    paint = reg[reg.index("async function regPubPaint"):reg.index("async function regCheck")]
    assert "const want = REG.want; REG.want = null;" in paint, "a request from elsewhere is taken once"
    assert "REG.form" in paint and "regPubKeep()" in paint, "every paint starts from what you chose"
    assert "regPubLists" in ws, "a new app refreshes the list in place"
    lists = reg[reg.index("async function regPubLists"):reg.index("async function regPubPaint")]
    assert "sel.value = cur" in lists, "keeping the choice"
    check = reg[reg.index("async function regCheck"):reg.index("function regRepShow")]
    assert "now.item!==asked.item" in check, "a report for something no longer chosen is not shown"
    # the published line isn't wiped by the broadcast the publish itself sends
    assert "refreshApp('publish')" not in ws


# ---- what goes with an app: the AI's review, what it needs, its pictures (apppublish.py) ----

PNG = base64.b64decode("iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mP8z8BQDwAEhQGAhKmMIQAAAABJRU5ErkJggg==")


def test_what_an_app_needs_is_read_from_its_source_and_schedules():
    """Asked for as "the app may schedule and send to the channels … that should be in the
    manifest … permissions, channels, missions". Read from the app, never from a model."""
    from agentos import apppublish as ap
    html = "<script>appTool('telegram_send',{text:'hi'});appTool('fetch_url',{url:u});appLLM('x');appData.get()</script>"
    man = {"permissions": [{"action": "tool.use", "resource": "tool:fetch_url", "why": "reads prices"}],
           "prerequisites": {"mcp_servers": [{"name": "kite"}]}}
    n = ap.needs(man, html, [{"schedule_type": "daily", "at_time": "08:00", "prompt": "Send the summary to WhatsApp"},
                            {"schedule_type": "interval", "interval_seconds": 3600, "prompt": "refresh"}])
    assert n["ai"] and n["data"] and n["channels"] == ["telegram", "whatsapp"]
    assert [s["when"] for s in n["schedules"]] == ["every day at 08:00", "every hour"]
    assert "schedule_task" in n["tools"] and n["mcp_servers"] == ["kite"]
    words = ap.needs_words(n)
    assert any("Telegram" in w for w in words) and any("every day at 08:00" in w for w in words)
    assert any("reads prices" in w for w in words)
    old = ap.needs({}, "<p>hi</p>", [])
    assert ap.needs_words(old) == ["asks for nothing beyond showing itself"]
    diff = ap.needs_diff(old, n)
    assert diff and all(d.startswith("new:") for d in diff), "a new version says what it newly asks for"
    assert ap.needs_diff(None, n) == [], "a first version has nothing to compare with"


def test_the_ai_review_is_read_strictly_and_only_raises():
    from agentos import apppublish as ap
    assert ap.read_review("CLEAN")[0] == "clean"
    v, f, _ = ap.read_review("CONCERNS\n- high line 12: sends what you type to another site\n- medium: asks for mail")
    assert v == "concerns" and [x["severity"] for x in f] == ["high", "medium"] and f[0]["line"] == 12
    assert ap.read_review("Looks fine to me!")[0] == "unchecked", "anything else is never a pass"
    assert ap.read_review("CONCERNS but I won't say which")[0] == "unchecked"
    assert ap.read_review("")[0] == "unchecked"
    assert ap.overall("pass", {"verdict": "concerns"}) == "caution"
    assert ap.overall("caution", {"verdict": "clean"}) == "caution", "the AI never clears the scan"


def test_the_review_goes_inside_the_signed_package_with_the_model_and_date(fake, tmp_path, monkeypatch):
    """Asked for as "it should also publish the security report assessed by AI, with the model and the date"."""
    from fastapi.testclient import TestClient

    from agentos import appregistry, apppublish, executors, server as servermod
    asked = []

    async def fenced(cfg, toolbox, msgs, principal=None, **kw):
        asked.append((msgs, principal))
        return "CONCERNS\n- medium line 2: sends your notes to a site it doesn't name", "claude-code/sonnet", ""
    monkeypatch.setattr(executors, "ask_fenced", fenced)
    apppublish._REVIEWS.clear()
    _signed_in(fake)
    with TestClient(servermod.app) as c:
        st = servermod.state["store"]
        aid = st.save_app("Pub Notes", "📝", "notes", "<!doctype html><html><body><script>\n"
                          "appTool('telegram_send',{text:'x'})</script></body></html>", note="agent build")
        r = c.post(f"/api/store/registry/media/{aid}", json={"role": "icon", "data": "data:image/png;base64,"
                                                                     + base64.b64encode(PNG).decode()}).json()
        assert r["ok"] and r["media"][0]["role"] == "icon"
        assert c.post(f"/api/store/registry/media/{aid}", json={"role": "shot", "data": "aGVsbG8="}).status_code == 400

        rep = c.post("/api/store/registry/report", json={"kind": "app", "item": aid, "licence": "MIT"}).json()
        assert rep["ok"], rep
        ai = rep["security"]["ai"]
        assert ai["model"] == "claude-code/sonnet" and ai["verdict"] == "concerns" and ai["at"][:4].isdigit()
        assert rep["verdict"] == "caution", "the AI's concern raises a passing scan"
        assert any("Telegram" in w for w in rep["needs_words"])
        assert asked and asked[0][1].kind == "system", "asked with no tools, as the system, never as the app"
        assert "<app>" in asked[0][0][-1]["content"], "the app's text is fenced as data"

        r = c.post("/api/store/registry/publish", json={"ack": rep["ack"], "slug": "pub-notes", "version": "1.0.0",
                                                        "understood": True}).json()
        assert r["ok"], r
        sent = json.loads(fake.files[fake.versions[("app", "pub-notes")]["url"]])
        man = sent["manifest"]
        assert man["security"]["ai"]["model"] == "claude-code/sonnet" and man["needs"]["channels"] == ["telegram"]
        assert sent["checksum"] == appregistry.package_checksum(man, sent["html"]), "the checksum covers the review"
        body = fake.last_body
        assert body["report"]["ai"]["model"] == "claude-code/sonnet" and body["report"]["needs_words"]
        pic = body["media"][0]
        assert pic["role"] == "icon" and base64.b64decode(pic["data"]) == PNG
        assert pic["sha256"] == man["media"][0]["sha256"] == hashlib.sha256(PNG).hexdigest()
        st.delete_app(aid)


def test_a_picture_is_checked_and_kept_for_the_app(tmp_path):
    from agentos import apppublish as ap
    with pytest.raises(ValueError, match="PNG, JPEG or WebP"):
        ap.put(tmp_path, "a1", "icon", b"<svg/>")
    with pytest.raises(ValueError, match="at most"):
        ap.put(tmp_path, "a1", "shot", PNG + b"0" * (ap.MAX_IMAGE + 1))
    ap.put(tmp_path, "a1", "icon", PNG)
    ap.put(tmp_path, "a1", "icon", PNG)
    for i in range(ap.MAX_SHOTS):
        ap.put(tmp_path, "a1", "shot", PNG + bytes([i]))
    with pytest.raises(ValueError, match="remove one"):
        ap.put(tmp_path, "a1", "shot", PNG)
    got = ap.listed(tmp_path, "a1")
    assert [m["role"] for m in got] == ["icon"] + ["shot"] * ap.MAX_SHOTS, "one icon, then the pictures"
    media = ap.manifest_media(tmp_path, "a1")
    (ap.media_dir(tmp_path, "a1") / got[1]["name"]).write_bytes(PNG + b"changed")
    with pytest.raises(ValueError, match="check it again"):
        ap.files_for(tmp_path, "a1", media)
    with pytest.raises(ValueError):
        ap.media_dir(tmp_path, "../x")
    assert not ap.remove(tmp_path, "a1", "../../etc/passwd")


def test_the_publish_card_asks_for_pictures_and_shows_the_review():
    js = (ROOT / "agentos/ui/src/js/25b-registry.js").read_text()
    assert "Add an icon and pictures?" in js and "Make one with AI" in js and "Take them for me" in js
    assert "AI security review" in js and "When it’s installed, it" in js and "Since " in js


def test_dependencies_are_found_frozen_and_licensed():
    """Asked for as "the dependencies the software may need and their licences, for example pandas",
    then "like requirements.txt with frozen versions"."""
    import asyncio

    from agentos import apppublish as ap
    html = ('<script src="https://cdn.jsdelivr.net/npm/chart.js@4.4.1/dist/chart.umd.min.js"></script>'
            '<script src="https://unpkg.com/leaflet"></script>'
            "<script>import x from './y'; import {a} from 'b';\n"
            "const code = `import pandas as pd\nfrom sklearn.linear_model import Ridge\nimport json\nimport httpx`;"
            "appTool('run_python',{code})</script>")
    deps = ap.scan_deps(html)
    names = {(d["kind"], d["name"]) for d in deps}
    assert names == {("js", "chart.js"), ("js", "leaflet"), ("python", "pandas"),
                     ("python", "scikit-learn"), ("python", "httpx")}, "JS imports and the standard library are not packages"
    got = {d["name"]: d for d in asyncio.run(ap.freeze(deps, lookup=False))}
    assert got["chart.js"]["pinned"] and not got["leaflet"]["pinned"], "a CDN address without a version isn't pinned"
    assert got["httpx"]["pinned"] and got["httpx"]["license"], "an installed package is pinned to what is here"
    req = ap.requirements_txt(list(got.values()))
    assert f"httpx=={got['httpx']['version']}" in req
    assert "chart.js" not in req, "requirements.txt is the Python part"
    words = ap.deps_words(list(got.values()))
    assert any("leaflet" in w and "not pinned" in w for w in words)
    assert any("licence unknown" in w for w in words), "an unknown licence is said, never guessed"


def test_every_app_goes_with_a_disclaimer_that_covers_its_publisher_and_bento(tmp_path):
    """Asked for as "a basic disclaimer that there are no warranties and the app owner may not be
    liable", then "so wouldn't be Bento, which is also part of Bento's licence"."""
    from agentos import apppublish as ap
    got = ap.manifest_docs(tmp_path, "a1", "Pub Notes")
    assert got["readme"] == "" and "Pub Notes" in got["disclaimer"]
    for words in ("without warranty", "publisher", "Bento", "not liable"):
        assert words in got["disclaimer"]
    ap.put_doc(tmp_path, "a1", "readme", "```markdown\n# Pub Notes\nTakes notes.‮\n```")
    assert ap.docs(tmp_path, "a1")["readme"] == "# Pub Notes\nTakes notes.", "fences and bidi controls are dropped"
    ap.put_doc(tmp_path, "a1", "disclaimer", "Mine.")
    assert ap.manifest_docs(tmp_path, "a1", "Pub Notes")["disclaimer"] == "Mine."
    with pytest.raises(ValueError):
        ap.put_doc(tmp_path, "a1", "licence", "x")
    assert "not liable" in ap.BENTO_CLAUSE


def test_two_checks_of_one_app_share_one_review(monkeypatch):
    """Found live: the card's own check and a second press each started a review, they queued on
    one local model, and the second ran out of time."""
    import asyncio

    from agentos import apppublish as ap, executors
    calls = []

    async def fenced(cfg, toolbox, msgs, principal=None, **kw):
        calls.append(1)
        await asyncio.sleep(0.05)
        return "CLEAN", "ollama/test", ""
    monkeypatch.setattr(executors, "ask_fenced", fenced)
    ap._REVIEWS.clear()

    async def both():
        return await asyncio.gather(ap.review({}, None, "", "<p>x</p>", {}), ap.review({}, None, "", "<p>x</p>", {}))
    a, b = asyncio.run(both())
    assert len(calls) == 1 and a["verdict"] == b["verdict"] == "clean" and a["model"] == "ollama/test"


def test_the_card_ends_on_what_to_do_next_and_offers_icons_without_an_image_service():
    """Reported with a screenshot: "there is no option to publish" (Check it sat at the top and the
    pictures and README came after it), and "if image generation isn't working it doesn't make the
    icon; give some default icons"."""
    js = (ROOT / "agentos/ui/src/js/25b-registry.js").read_text()
    paint = js[js.index("async function regPubPaint"):js.index("function regFootHTML")]
    assert "foot()" in paint and "innerHTML=''" not in paint.split("const foot")[1], "the card never ends empty"
    assert "Check it and continue" in js and "Ready to publish?" in js
    pics = js[js.index("async function regPicsPaint"):js.index("async function regDocsPaint")]
    assert "data-def" in pics and "regDrawIcon(512" in pics, "a default icon is drawn here and uploaded like any other"
    assert "Pick one of the icons under it" in pics, "a failed AI icon points at them"
    draw = js[js.index("function regDrawIcon"):js.index("/* Asked before it goes")]
    assert "fetch(" not in draw and "regCall(" not in draw, "drawn in the browser, no service"


def test_an_answer_out_of_shape_is_unchecked_and_says_what_it_was():
    from agentos import apppublish
    v, found, why = apppublish.read_review("denied: This OS's security files changed and agents are stopped.")
    assert v == "unchecked" and not found
    assert "security files changed" in why, "the person sees the real reason"
    assert apppublish.read_review("**CLEAN**")[0] == "clean"


def test_a_new_thing_whose_name_is_taken_goes_out_at_an_address_of_its_own(monkeypatch):
    """The registry refuses a push to another publisher's listing ("belongs to another
    publisher; choose another name"), and the report offered exactly that address for a
    new app with a common name."""
    from agentos import registryhub as hub
    monkeypatch.setattr(hub, "owner_of", lambda kind, slug: {"water-log": "bob", "mine": "ada"}.get(slug, ""))
    assert hub.own_address("app", "water-log", "ada") == ("water-log-ada", "bob")
    assert hub.own_address("app", "mine", "ada") == ("mine", ""), "your own listing stays yours"
    assert hub.own_address("app", "fresh", "ada") == ("fresh", ""), "a free address is kept"
    assert hub.own_address("app", "water-log", "") == ("water-log", ""), "no publisher name yet: nothing to add"

    def down(kind, slug):
        raise hub.HubError("offline")
    monkeypatch.setattr(hub, "owner_of", down)
    assert hub.own_address("app", "water-log", "ada") == ("water-log", ""), "an unreachable registry decides nothing"
