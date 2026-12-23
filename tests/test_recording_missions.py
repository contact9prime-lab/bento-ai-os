"""A recording as a mission, a recording's password kept in the vault, and a vault a
person can manage.

Asked for as "we should be able to play the flow as a mission or standalone … the password
storage for repeat can be stored in the vault. User vault should be manageable so it's
easier to see what's there but not read the tokens but revoke and reinstate".

What these defend:
- a mission names the recordings its roster may replay, and its consent is for those STEPS:
  a recording changed afterwards is refused inside the mission until it is saved again;
- a recording it cannot replay is refused at the save, in a sentence with what is kept;
- pressing what posts is a person's yes unless the mission says otherwise;
- a kept password is in the vault and nowhere else: not in the recording's file, not in a
  call's arguments, not in what a page read says, not in a picture of the page;
- a revoked secret answers nobody and comes back whole when reinstated; a replay that finds
  it revoked asks the person, as if it had never been kept;
- nothing lists a value: the vault's listing has no field for one.
"""

import asyncio
import json
import os
import sys
import tempfile
import threading
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).parent.parent))
os.environ.setdefault("AGENTOS_HOME", tempfile.mkdtemp(prefix="agentos-test-home-"))
os.environ["AGENTOS_VAULT_KEYRING"] = "0"

from agentos import cdpbrowser, config as cfgmod, flows, jobs, recordings, users, vault   # noqa: E402
from agentos import fabric as fabricmod                                                   # noqa: E402
from agentos import tools as tools_mod                                                    # noqa: E402
from agentos.memory import Store                                                          # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "agentos" / "ui" / "src"
SECRET = "wren-tulip-harbour-41"


@pytest.fixture()
def home(tmp_path, monkeypatch):
    monkeypatch.setattr(cfgmod, "AGENTOS_HOME", tmp_path)
    monkeypatch.setattr(users, "home_for", lambda uid="": tmp_path)
    return tmp_path


@pytest.fixture()
def store(tmp_path):
    s = Store(tmp_path / "t.db")
    fabricmod.seed_builtins({}, s)
    return s


def _portal(base="https://portal.example.com", **kw):
    return {"name": "Fetch the statement", "steps": [
        {"kind": "open", "url": base + "/portal"},
        {"kind": "type", "target": {"tag": "input", "name": "Email", "attr": "email"}, "value": "ada@example.com"},
        {"kind": "type", "target": {"tag": "input", "type": "password", "name": "Password", "attr": "pw"}, "secret": True},
        {"kind": "click", "target": {"tag": "button", "name": "Log in"}, "nav": True},
        {"kind": "click", "target": {"tag": "a", "name": "Download statement", "href": "/statement"}, "nav": True}], **kw}


def _posting():
    return {"name": "Post the update", "steps": [
        {"kind": "open", "url": "https://social.example.com/new"},
        {"kind": "type", "target": {"tag": "textarea", "name": "What is new"}, "value": "Hello"},
        {"kind": "click", "target": {"tag": "button", "name": "Publish"}}]}


# ---- a mission names its recordings -----------------------------------------------------------

def test_a_mission_cannot_name_a_recording_that_is_not_kept_here(home):
    recordings.save(home, _portal())
    with pytest.raises(ValueError) as e:
        flows.clean_recordings([{"name": "Pay the rent"}])
    assert "Pay the rent" in str(e.value) and "Fetch the statement" in str(e.value)


def test_what_the_consent_is_for_is_read_off_the_recording_never_the_caller(home):
    rec, _, _ = recordings.save(home, _portal())
    got = flows.clean_recordings([{"name": "Fetch the statement", "pin": "0" * 16, "sites": ["evil.example"],
                                   "steps": 1, "publish": "auto"}])
    assert got == [{"id": rec["id"], "name": "Fetch the statement", "pin": recordings.digest(rec),
                    "sites": ["portal.example.com"], "steps": 5, "posts": [], "asks": 1, "values": [],
                    "kept": 0, "publish": "ask"}]          # nothing it presses posts, so there is nothing to automate
    # named twice is one
    assert len(flows.clean_recordings(["Fetch the statement", {"id": rec["id"]}])) == 1
    # a password kept for it is typed with nobody there, and the consent says so
    recordings.keep_secret(home, rec["id"], 2, SECRET)
    got = flows.clean_recordings(["Fetch the statement"])[0]
    assert got["kept"] == 1 and got["asks"] == 0
    words = flows.recording_words(got)
    assert "types 1 password or code your vault keeps for it, with nobody there" in words and SECRET not in words


def _defn(store, recs):
    return flows.validate({"name": "nightly", "mission": "Replay it and say what changed.",
                           "roster": ["runner"], "permissions": {"recordings": recs}}, store)


def test_the_grants_are_the_recording_its_sites_and_no_posting_unless_said(home, store):
    jobs.ensure_roster({}, store)
    recordings.save(home, _portal())
    post, _, _ = recordings.save(home, _posting())
    d = _defn(store, [{"name": "Fetch the statement"}, {"name": "Post the update"}])
    rows = {(g["action"], g["resource"]) for g in flows.declared_grants(d) if g["effect"] == "allow"}
    assert ("recording.replay", f"recording:{post['id']}") in rows
    assert ("browser.act", "site:portal.example.com") in rows and ("browser.read", "site:social.example.com") in rows
    assert not [r for r in rows if r[0] == "browser.commit"]          # pressing Publish is a person's yes
    d = _defn(store, [{"name": "Post the update", "publish": "auto"}])
    rows = {(g["action"], g["resource"]) for g in flows.declared_grants(d) if g["effect"] == "allow"}
    assert ("browser.commit", "site:social.example.com") in rows
    words = flows.recording_words(d["permissions"]["recordings"][0])
    assert "Post the update" in words and "Publish" in words


def test_a_rename_or_a_kept_password_is_the_same_recording_and_a_changed_step_is_not(home):
    rec, _, _ = recordings.save(home, _portal())
    pin = recordings.digest(rec)
    got, why = recordings.keep_secret(home, rec["id"], 2, SECRET)
    assert got and not why and recordings.digest(got) == pin
    assert recordings.digest({**got, "name": "Another name"}) == pin
    changed = json.loads(json.dumps(got))
    changed["steps"][4]["target"]["name"] = "Delete everything"
    assert recordings.digest(changed) != pin


def test_inside_a_mission_a_recording_changed_since_the_consent_is_refused(home):
    rec, _, _ = recordings.save(home, _portal())

    class Box:
        replay_recording = tools_mod.Toolbox.replay_recording
    out = asyncio.run(Box().replay_recording("Fetch the statement", _rec=rec["id"], _pin="0" * 16))
    assert out.startswith("[refused]") and "changed after this mission was set up" in out
    # the right pin gets as far as the door (there is none here), so the pin was not what stopped it
    out = asyncio.run(Box().replay_recording("Fetch the statement", _rec=rec["id"], _pin=recordings.digest(rec)))
    assert not out.startswith("[refused]")


def test_the_pin_is_the_loops_and_a_models_own_is_dropped():
    from agentos.agent import strip_forged
    assert "_pin" not in strip_forged("replay_recording", {"name": "x", "_pin": "abc"}, source="test")
    src = (ROOT / "agentos" / "agent.py").read_text()
    block = src[src.index('if name == "replay_recording":'):][:1800]
    assert 'args.pop("_pin", None)' in block and "self.flow" in block and '"recordings"' in block
    # a flow whose definition cannot be read pins to something no recording matches
    assert 'args["_pin"] = "?"' in block


def test_the_recipe_previews_and_installs_what_it_says(home, store):
    recordings.save(home, _posting())
    a = {"recording": "Post the update", "then": "Tell me how many people liked the last one.", "publish": "ask",
         "at": "07:30", "deliver": "report"}
    p = jobs.preview({}, store, "replay-recording", a)
    assert p["recordings"] and p["recordings"][0]["name"] == "Post the update"
    assert any(g["action"] == "recording.replay" for g in p["grants"])
    res = jobs.install({}, store, "replay-recording", a)
    assert res["ok"]
    f = store.get_flow(res["flow"]["name"])
    assert f["name"].startswith("replay-post-the-update") and "liked the last one" in f["mission"]
    assert f["permissions"]["recordings"][0]["publish"] == "ask"
    runner = store.get_subagent("runner")
    assert {"replay_recording", "list_recordings", "browser_read"} <= set(runner["tools"])
    # and with no recording kept, it is refused at the save in a sentence
    with pytest.raises(ValueError) as e:
        jobs.build({}, store, "replay-recording", {**a, "recording": "Nothing by this name"})
    assert "Nothing by this name" in str(e.value)


# ---- a recording's password, kept in the vault ------------------------------------------------

def test_a_kept_password_is_in_the_vault_and_nowhere_in_the_recording(home):
    rec, _, _ = recordings.save(home, _portal())
    assert recordings.needs(rec)["secret"] == 1
    got, why = recordings.keep_secret(home, rec["id"], 2, SECRET)
    assert got and not why
    name = recordings.kept_name(rec["id"], 2)
    assert got["steps"][2]["kept"] == name and "value" not in got["steps"][2]
    blob = b"".join(p.read_bytes() for p in home.rglob("*") if p.is_file())
    assert SECRET.encode() not in blob                       # not in the recording, not in the vault's file
    assert vault.get(name, "test") == SECRET
    assert recordings.needs(got)["secret"] == 0              # a replay no longer stops for it
    sm = recordings.summary(got)
    assert sm["secrets"] == [{"step": 2, "field": "Password", "kept": True}]
    assert "vault keeps" in recordings.step_words(got["steps"][2])
    assert SECRET not in json.dumps(sm)


def test_only_a_secret_step_can_be_kept_and_a_caller_cannot_point_one_elsewhere(home):
    rec, _, _ = recordings.save(home, _portal())
    assert recordings.keep_secret(home, rec["id"], 1, SECRET)[0] is None        # an ordinary field
    assert recordings.keep_secret(home, rec["id"], 9, SECRET)[0] is None
    assert recordings.keep_secret(home, rec["id"], 2, "")[0] is None
    # a recording that arrives saying a step is kept under somebody else's name: the mark is dropped
    step, _ = recordings.clean_step({"kind": "type", "secret": True, "kept": "mail.password",
                                     "target": {"tag": "input", "type": "password", "name": "Password"}})
    assert "kept" not in step
    step, _ = recordings.clean_step({"kind": "type", "kept": "rec.r_0123456789.2", "value": "x",
                                     "target": {"tag": "input", "name": "Customer"}})
    assert "kept" not in step                                # and only on a secret step


def test_forgetting_one_and_removing_the_recording_both_empty_the_vault(home):
    rec, _, _ = recordings.save(home, _portal())
    recordings.keep_secret(home, rec["id"], 2, SECRET)
    name = recordings.kept_name(rec["id"], 2)
    got, _ = recordings.drop_secret(home, rec["id"], 2)
    assert "kept" not in got["steps"][2] and not vault.has(name)
    recordings.keep_secret(home, rec["id"], 2, SECRET)
    assert vault.has(name)
    recordings.delete(home, rec["id"])
    assert not vault.has(name)


def test_only_a_replay_types_from_the_vault(home):
    class Box:
        cfg = {}
        browser_type = tools_mod.Toolbox.browser_type
    out = asyncio.run(Box().browser_type(text="", ref=1, from_vault=True))
    assert out == "[error] only a replay types from the vault"
    schema = next(t for t in tools_mod.TOOL_SCHEMAS if t["name"] == "browser_type")
    assert "from_vault" not in json.dumps(schema)            # no model is told it exists


# ---- a vault a person can manage ---------------------------------------------------------------

def test_revoked_answers_nobody_and_reinstated_is_whole(home):
    vault.put("mail.password", SECRET)
    assert vault.revoke("mail.password") and vault.get("mail.password", "test") == ""
    raw = json.loads((home / "vault.json").read_text())
    assert raw["items"]["mail.password"].get("off") and raw["items"]["mail.password"].get("c")   # kept
    assert vault.reinstate("vault:mail.password") and vault.get("mail.password", "test") == SECRET
    assert not vault.revoke("no.such") and not vault.reinstate("no.such")


def test_the_listing_has_names_and_what_each_is_for_and_no_place_for_a_value(home):
    vault.put("mail.password", SECRET)
    rec, _, _ = recordings.save(home, _portal())
    recordings.keep_secret(home, rec["id"], 2, SECRET + "-2")
    vault.revoke("mail.password")
    rows = vault.listing()
    assert {tuple(sorted(r)) for r in rows} == {("at", "label", "name", "revoked", "revoked_at")}
    by = {r["name"]: r for r in rows}
    assert by["mail.password"]["revoked"] and by["mail.password"]["revoked_at"]
    kept = by[recordings.kept_name(rec["id"], 2)]
    assert kept["label"] == "Recording “Fetch the statement”: Password" and not kept["revoked"]
    assert SECRET not in json.dumps(rows)
    # what one is for outlives a new value
    vault.put(recordings.kept_name(rec["id"], 2), "another")
    assert {r["name"]: r for r in vault.listing()}[kept["name"]]["label"] == kept["label"]


def test_the_routes_list_revoke_and_keep_without_ever_answering_a_value(home):
    from fastapi.testclient import TestClient
    from agentos import server as servermod
    rec, _, _ = recordings.save(home, _portal())
    with TestClient(servermod.app) as c:
        r = c.put(f"/api/recordings/{rec['id']}/secret", json={"step": 2, "value": SECRET})
        assert r.status_code == 200 and SECRET not in r.text
        assert r.json()["recording"]["secrets"][0]["kept"] is True
        assert c.put(f"/api/recordings/{rec['id']}/secret", json={"step": 1, "value": "x"}).status_code == 400
        lst = c.get("/api/vault")
        assert lst.status_code == 200 and SECRET not in lst.text
        name = recordings.kept_name(rec["id"], 2)
        assert [i for i in lst.json()["items"] if i["name"] == name]
        off = c.put("/api/vault/item", json={"name": name, "on": False})
        assert off.status_code == 200 and SECRET not in off.text
        assert vault.get(name, "test") == ""
        assert c.put("/api/vault/item", json={"name": name, "on": True}).status_code == 200
        assert vault.get(name, "test") == SECRET
        assert c.put("/api/vault/item", json={"name": "no.such", "on": False}).status_code == 404
        assert c.delete(f"/api/recordings/{rec['id']}/secret/2").status_code == 200
        assert not vault.has(name)
        rows = servermod.state["store"].db.execute(
            "SELECT action, resource, reason FROM audit WHERE action IN ('recording.secret','vault.revoke','vault.reinstate')").fetchall()
        assert {r[0] for r in rows} == {"recording.secret", "vault.revoke", "vault.reinstate"}
        assert SECRET not in json.dumps([list(r) for r in rows])


def test_no_agent_tool_reaches_the_vault_or_keeps_a_password():
    names = {t["name"] for t in tools_mod.TOOL_SCHEMAS}
    assert not [n for n in names if "vault" in n or "secret" in n]
    src = (ROOT / "agentos" / "tools.py").read_text()
    assert "keep_secret" not in src and "vault.revoke" not in src and "vault.reinstate" not in src


def test_the_pages_parts_are_there_and_the_box_is_not_a_password_field():
    js = (SRC / "js" / "04h-recordings.js").read_text()
    tab = (SRC / "js" / "14f-flows.js").read_text()
    row = tab[tab.index("function flowSecrets("):]
    assert "kSecret(" in row and "'/secret'" in row
    # the kit's secret box is text drawn as dots, never a login form's field
    kit = (SRC / "js" / "00l-kit.js").read_text()
    box = kit[kit.index("function kSecret("):][:420]
    assert "k-secret" in box and "data-1p-ignore" in box and "'password'" not in box
    seal = (SRC / "js" / "11o-seal.js").read_text()
    assert "/api/vault/item" in seal and "Reinstate" in seal and "Revoke" in seal
    # the list is drawn with text nodes: a label may carry a recording's name, which is the person's words
    lst = seal[seal.index("What your vault keeps"):seal.index("box.replaceChildren(g);")]
    assert "innerHTML" not in lst
    sched = js[js.index("function rcdSchedule"):js.index("function rcdSaveCard")]
    assert "replay-recording" in sched and "JOBS.want" in sched


# ---- in a real browser --------------------------------------------------------------------------

def _site():
    import http.server
    import importlib.util
    spec = importlib.util.spec_from_file_location("rcd_site_m", ROOT / "packaging" / "dev" / "recordings" / "site.py")
    mod = importlib.util.module_from_spec(spec)
    old = sys.argv
    sys.argv = ["site.py", "0", "0.05"]
    try:
        spec.loader.exec_module(mod)
    finally:
        sys.argv = old
    srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), mod.H)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    return srv, mod


@pytest.fixture
def browser_or_skip():
    if not cdpbrowser.binary():
        pytest.skip("no Chromium on this machine")


def test_a_replay_types_the_kept_password_and_nobody_but_the_page_sees_it(home, browser_or_skip):
    srv, site = _site()
    base = f"http://127.0.0.1:{srv.server_address[1]}"
    token = "tok-" + SECRET

    async def main():
        b = cdpbrowser.Browser("", {"workspace": str(home)}, home)
        await b.start()
        try:
            rec, _, _ = recordings.save(home, {"name": "Sign in to the portal", "steps": [
                {"kind": "open", "url": base + "/portal", "mine": True},
                {"kind": "type", "target": {"tag": "input", "name": "Email", "attr": "email"}, "value": "ada@example.com"},
                {"kind": "type", "target": {"tag": "input", "type": "password", "name": "Password", "attr": "pw"}, "secret": True},
                {"kind": "type", "target": {"tag": "input", "name": "Access token", "attr": "token"}, "secret": True},
                {"kind": "click", "target": {"tag": "button", "name": "Log in"}, "nav": True}]})
            recordings.keep_secret(home, rec["id"], 2, SECRET)
            rec, _ = recordings.keep_secret(home, rec["id"], 3, token)
            calls, told, reads = [], [], []
            orig_tell = b._tell

            async def tell(ev):
                told.append(ev)
                return await orig_tell(ev)
            b._tell = tell
            class Box:
                cfg = {}
                browser_type = tools_mod.Toolbox.browser_type

                async def _browser_do(self, fn):
                    return await fn(cdpbrowser, b)
            box = Box()

            async def door(name, args):
                calls.append((name, dict(args)))
                if name == "browser_open":
                    return await cdpbrowser.tool_open(b, args["url"]), True
                if name == "browser_click":
                    return await cdpbrowser.tool_click(b, ref=args.get("ref")), True
                if name == "browser_type":
                    out = await box.browser_type(**args)
                    if args.get("from_vault") and len(reads) < 2:
                        reads.append(await b.read())           # what a model would read next
                        reads.append((await b._eval(
                            "getComputedStyle(document.activeElement).webkitTextSecurity")) or "")
                    return out, not out.startswith("[")
                if name == "browser_wait_for_person":
                    return "[nobody here]", True
                return "[error] " + name, False
            res = await cdpbrowser.replay(b, rec["name"], rec["steps"], door)
            assert res["ok"], res
            # the site got both, typed for the person
            assert site.TOOK == [{"email": "ada@example.com", "pw": SECRET, "token": token}]
            # and nobody else did: not a call's arguments, not what the windows were told,
            # not what a page read says while it sits in the field, not the answer of the tool
            seen = json.dumps([calls, told, reads], default=str)
            assert SECRET not in seen and token not in seen
            assert "••••••" in json.dumps(told, ensure_ascii=False)
            kinds = [c[0] for c in calls]
            assert kinds == ["browser_open", "browser_type", "browser_type", "browser_type", "browser_click"]
            assert calls[2][1] == {"text": "", "ref": "replay", "from_vault": True, "submit": False}
            # the plain text box that holds the token is drawn as dots, so a picture shows no token
            assert reads[1] == "disc" or reads[3] == "disc"
            # revoked: the replay asks the person at that step, as if it had never been kept
            site.TOOK.clear()
            calls.clear()
            vault.revoke(recordings.kept_name(rec["id"], 2))
            res = await cdpbrowser.replay(b, rec["name"], rec["steps"], door)
            assert not res["ok"] and res["stopped"]["step"] == 2, res
            assert [c[0] for c in calls][-2:] == ["browser_click", "browser_wait_for_person"]
            assert site.TOOK == []
        finally:
            await b.stop()
    try:
        asyncio.run(main())
    finally:
        srv.shutdown()


def test_stop_ends_a_replay_that_is_waiting_for_the_person(home, browser_or_skip, monkeypatch):
    """Found by the live run: Stop only set a flag the wait never read, so a replay asking for
    a password went on asking for five minutes after it was stopped."""
    srv, site = _site()
    base = f"http://127.0.0.1:{srv.server_address[1]}"

    async def main():
        b = cdpbrowser.Browser("", {"workspace": str(home)}, home)
        await b.start()
        try:
            await cdpbrowser.tool_open(b, base + "/portal")
            b.replaying = {"name": "x", "i": 0, "n": 1}
            waiting = asyncio.ensure_future(cdpbrowser._wait_for_person(b, "Type the password", 300, {}))
            await asyncio.sleep(.5)
            assert not waiting.done() and b.attention
            b.replaying["stop"] = True
            out = await asyncio.wait_for(waiting, 6)
            assert out.startswith("[stopped]") and b.attention is None
            assert cdpbrowser._why(out) == "The replay was stopped while it waited for you."
            assert cdpbrowser._why("[nobody here]") == "nobody here"       # a bare tag is still a reason
        finally:
            b.replaying = None
            await b.stop()
    try:
        asyncio.run(main())
    finally:
        srv.shutdown()
