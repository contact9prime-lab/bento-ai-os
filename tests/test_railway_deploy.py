"""Bento on Railway by signing in (agentos/railway.py).

Asked for as "deploy it on a cloud and make it easy like simply sso … something that works
well and seamless … for free". These run against packaging/dev/railway/fake_railway.py, a
stand-in written from Railway's docs and schema that holds a caller to what Railway holds it
to: a registered public client, PKCE, single-use codes, rotated refresh tokens, a bearer
token on every call, one project on a free workspace.
"""
import importlib.util
import json
import sys
from pathlib import Path

import httpx
import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from agentos import backup, clouddeploy, protected, remote  # noqa: E402
from agentos import railway as rw  # noqa: E402
from agentos import standby as sb  # noqa: E402

PW = "amber-fjord-quartz-willow-31"
PORT = 8321


def _fake(**kw):
    spec = importlib.util.spec_from_file_location("fake_railway", ROOT / "packaging/dev/railway/fake_railway.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod.FakeRailway(0, **kw).start()


@pytest.fixture()
def railway(monkeypatch, tmp_path):
    made = []

    def make(**kw):
        f = _fake(**kw)
        made.append(f)
        monkeypatch.setenv("AGENTOS_RAILWAY_BASE", f.base)
        monkeypatch.setenv("NO_PROXY", "127.0.0.1")
        return f
    rw._forget_secrets()
    yield make
    rw._forget_secrets()
    for f in made:
        f.stop()


def _sign_in(home, deny=False):
    st = rw.start(PORT, home=home)
    r = httpx.get(st["url"] + ("&deny=1" if deny else ""), follow_redirects=False)
    assert r.status_code == 302, r.text
    return rw.finish_pasted(r.headers["location"], home=home)


def _ops(fake):
    return [e[1] for e in fake.log if e[0] == "GQL"]


def _vars(fake, op):
    return next(e[2] for e in fake.log if e[0] == "GQL" and e[1] == op)


# ---- signing in ---------------------------------------------------------------------

def test_this_machine_registers_its_own_public_client_once(railway, tmp_path):
    f = railway()
    a = rw.client_id(PORT, home=tmp_path)
    b = rw.client_id(PORT, home=tmp_path)
    assert a == b and len(f.clients) == 1                     # asked once, then remembered
    body = next(e[2] for e in f.log if e[1] == "/oauth/register")
    assert body["token_endpoint_auth_method"] == "none"       # no secret exists to share
    assert body["redirect_uris"] == [f"http://127.0.0.1:{PORT}/api/cloud/railway/callback"]
    assert "authorization_code" in body["grant_types"]
    # another address is another client: Railway matches the redirect exactly
    assert rw.client_id(PORT + 1, home=tmp_path) != a


def test_sign_in_keeps_the_tokens_in_the_vault_and_only_there(railway, tmp_path):
    railway()
    who = _sign_in(tmp_path)
    assert who["email"] == "ada@example.com"
    assert rw.signed_in(home=tmp_path)["email"] == "ada@example.com"
    tok = rw.token(home=tmp_path)
    assert tok
    on_disk = "".join(p.read_text() for p in (tmp_path / rw.DIR).glob("*"))
    assert tok not in on_disk                                  # the state file names who, never a token
    assert not (tmp_path / rw.DIR / rw.PENDING).exists()       # what was waiting is gone once finished
    assert (tmp_path / rw.DIR).stat().st_mode & 0o777 == 0o700


def test_the_request_asks_for_what_a_deploy_needs_and_for_consent(railway, tmp_path):
    railway()
    st = rw.start(PORT, home=tmp_path)
    q = dict(httpx.URL(st["url"]).params)
    assert q["code_challenge_method"] == "S256" and q["code_challenge"]
    assert q["prompt"] == "consent"                            # Railway gives a refresh token only then
    # admin, never member: a member may make a project and not delete it (measured on a real account)
    assert "workspace:member" not in q["scope"].split()
    for scope in ("openid", "email", "profile", "offline_access", "workspace:admin"):
        assert scope in q["scope"].split()                     # email+profile: workspaces come back empty without


def test_a_code_works_once_and_a_wrong_state_is_refused(railway, tmp_path):
    railway()
    st = rw.start(PORT, home=tmp_path)
    back = httpx.get(st["url"], follow_redirects=False).headers["location"]
    with pytest.raises(rw.RailwayError, match="Nothing was waiting"):
        rw.finish("not-the-state", "x", home=tmp_path)
    # the refused attempt spent what was waiting: a stolen redirect can't be replayed
    with pytest.raises(rw.RailwayError, match="Nothing was waiting"):
        rw.finish_pasted(back, home=tmp_path)
    assert not rw.signed_in(home=tmp_path)


def test_a_refused_sign_in_and_a_wrong_paste_are_said_in_words(railway, tmp_path):
    railway()
    with pytest.raises(rw.RailwayError, match="did not sign you in"):
        _sign_in(tmp_path, deny=True)
    rw.start(PORT, home=tmp_path)
    with pytest.raises(rw.RailwayError, match="not the address Railway sent you to"):
        rw.finish_pasted("https://railway.com/dashboard", home=tmp_path)


def test_a_refresh_token_is_used_once_and_the_new_one_is_kept(railway, tmp_path):
    f = railway(access_ttl=30)                                 # inside the margin: every call refreshes
    _sign_in(tmp_path)
    seen = {rw.token(home=tmp_path) for _ in range(4)}
    assert len(seen) == 4 and not f.revoked                    # an old one presented would revoke it all
    assert rw.workspaces(home=tmp_path) == [{"id": "ws_standin", "name": "Ada's workspace"}]


def test_signing_out_forgets_the_tokens_and_takes_the_client_off_railway(railway, tmp_path):
    f = railway()
    _sign_in(tmp_path)
    rw.sign_out(home=tmp_path)
    assert not f.clients and not rw.signed_in(home=tmp_path)
    with pytest.raises(rw.RailwayError, match="Not signed in"):
        rw.token(home=tmp_path)


# ---- the plan is the deploy ------------------------------------------------------------

def test_the_plan_names_what_is_made_and_never_a_value(railway, tmp_path):
    railway()
    p = rw.plan({}, standby=True, home=tmp_path)
    assert p["variables"] == [clouddeploy.PASSPHRASE_ENV, rw.STANDBY_ENV]
    assert p["disk"] == {"mount": "/data", "gb": 0.5} and p["health"] == "/login"
    assert p["source"]["repo"] == clouddeploy.repo({}) and p["source"]["branch"]
    assert "no card" in p["costs"] and "Claude Code" in p["limits"] and "trial" in p["limits"]
    assert not p["problems"]
    assert rw.plan({}, standby=False, home=tmp_path)["variables"] == [clouddeploy.PASSPHRASE_ENV]


def test_a_deploy_makes_exactly_what_the_plan_said(railway, tmp_path, monkeypatch):
    f = railway()
    _sign_in(tmp_path)
    monkeypatch.setattr(rw, "_answers", lambda url: True)
    said = []
    p = rw.plan({}, standby=False, home=tmp_path)
    got = rw.deploy({}, PW, standby=False, home=tmp_path, sleep=lambda s: None,
                    on_step=lambda stage, words: said.append(stage))
    ops = _ops(f)
    order = [o for o in ops if o not in ("me", "deployments")]
    assert order == ["projectCreate", "serviceCreate", "volumeCreate", "serviceInstanceUpdate",
                     "serviceDomainCreate", "serviceConnect"]
    assert _vars(f, "projectCreate")["input"]["workspaceId"] == "ws_standin"
    assert list(_vars(f, "serviceCreate")["input"]["variables"]) == p["variables"]
    assert _vars(f, "volumeCreate")["input"]["mountPath"] == p["disk"]["mount"]
    assert _vars(f, "serviceInstanceUpdate")["input"]["healthcheckPath"] == p["health"]
    assert _vars(f, "serviceConnect")["input"] == p["source"]
    dep = got["deploy"]
    assert dep["stage"] == "up" and dep["url"].startswith("https://") and dep["url"].endswith(".up.railway.app")
    assert said[0] == "project" and said[-1] == "up" and "build" in said
    assert "variableDelete" not in ops                         # nothing to take away without a standby


def test_the_password_goes_to_railway_and_is_kept_nowhere_here(railway, tmp_path, monkeypatch):
    f = railway()
    _sign_in(tmp_path)
    monkeypatch.setattr(rw, "_answers", lambda url: True)
    rw.deploy({}, PW, standby=False, home=tmp_path, sleep=lambda s: None)
    assert _vars(f, "serviceCreate")["input"]["variables"][clouddeploy.PASSPHRASE_ENV] == PW
    assert PW not in "".join(p.read_text() for p in (tmp_path / rw.DIR).glob("*"))
    assert PW not in json.dumps(rw._secrets())
    with pytest.raises(rw.RailwayError, match="at least"):
        rw.deploy({}, "short", standby=False, home=tmp_path)


def test_an_image_is_used_when_one_is_named(railway, tmp_path, monkeypatch):
    f = railway()
    _sign_in(tmp_path)
    monkeypatch.setattr(rw, "_answers", lambda url: True)
    monkeypatch.setenv("BENTO_CLOUD_IMAGE", "ghcr.io/example/bento:1")
    rw.deploy({}, PW, standby=False, home=tmp_path, sleep=lambda s: None)
    assert _vars(f, "serviceConnect")["input"] == {"image": "ghcr.io/example/bento:1"}


# ---- the new machine pairs itself --------------------------------------------------------

def test_the_new_machine_is_handed_a_code_pairs_and_the_code_comes_off(railway, tmp_path, monkeypatch):
    cloud = tmp_path / "cloud"
    cloud.mkdir()
    here = tmp_path / "here"
    here.mkdir()
    handed = {}

    def machine_starts(variables):                   # what the container's entrypoint does
        handed.update(variables)
        assert sb.offer_given(variables[rw.STANDBY_ENV], home=cloud)
    f = railway(on_start=machine_starts)
    _sign_in(here)
    monkeypatch.setattr(rw, "_answers", lambda url: True)
    paired = {}

    def pair(url, code, home=None, plain_ok=False):  # the wire is standby's own; the code is the point
        paired["url"] = url
        return sb.accept({"code": code, "token": "t" * 40, "secret": "s" * 40, "host": "here"}, home=cloud)
    monkeypatch.setattr(sb, "pair", pair)
    got = rw.deploy({}, PW, standby=True, home=here, sleep=lambda s: None)
    assert got["deploy"]["paired"] is True and "standby" in got["deploy"]["words"]
    assert sb.load(cloud)["role"] == "standby" and paired["url"] == got["deploy"]["url"]
    assert len(handed[rw.STANDBY_ENV]) == sb.GIVEN_LEN
    gone = _vars(f, "variableDelete")["input"]
    assert gone["name"] == rw.STANDBY_ENV                      # the code is taken off the machine again
    assert handed[rw.STANDBY_ENV] not in "".join(p.read_text() for p in (here / rw.DIR).glob("*"))


def test_a_pairing_that_does_not_finish_is_said_and_the_machine_stays_up(railway, tmp_path, monkeypatch):
    f = railway()
    _sign_in(tmp_path)
    monkeypatch.setattr(rw, "_answers", lambda url: True)

    def pair(url, code, home=None, plain_ok=False):
        raise sb.StandbyError("That code is not right.")
    monkeypatch.setattr(sb, "pair", pair)
    dep = rw.deploy({}, PW, standby=True, home=tmp_path, sleep=lambda s: None)["deploy"]
    assert dep["stage"] == "up" and dep["paired"] is False
    assert "pairing did not finish" in dep["pair_note"] and "not right" in dep["pair_note"]
    assert "variableDelete" in _ops(f)


def test_a_handed_code_is_long_single_use_and_never_for_a_paired_machine(tmp_path):
    code = sb.given_code()
    assert len(code) == sb.GIVEN_LEN and code != sb.given_code()
    assert not sb.offer_given("ABCD-EFGH", home=tmp_path)      # a code a person could type is not one of these
    assert not sb.offer_given("", home=tmp_path)
    assert sb.offer_given(code, home=tmp_path)
    body = {"code": code, "token": "t" * 40, "secret": "s" * 40}
    with pytest.raises(sb.StandbyError, match="not right"):
        sb.accept({**body, "code": sb.given_code()}, home=tmp_path)
    assert sb.accept(body, home=tmp_path)["ok"]
    with pytest.raises(sb.StandbyError):
        sb.accept(body, home=tmp_path)                         # once
    assert not sb.offer_given(sb.given_code(), home=tmp_path)  # a paired machine waits for nobody


# ---- when it goes wrong ------------------------------------------------------------------

def test_a_build_that_fails_keeps_what_it_made_and_says_where(railway, tmp_path, monkeypatch):
    f = railway(fail=True)
    _sign_in(tmp_path)
    with pytest.raises(rw.RailwayError, match="could not start it.*still in your Railway account"):
        rw.deploy({}, PW, standby=False, home=tmp_path, sleep=lambda s: None)
    dep = rw.load(tmp_path)["deploy"]
    assert dep["stage"] == "failed" and dep["project_id"] and dep["error"]
    assert "projectDelete" not in _ops(f)                      # nothing is deleted for the person
    # a second one is refused while the first is there, in the plan and in the deploy
    assert "already on Railway" in rw.plan({}, standby=False, home=tmp_path)["problems"][0]
    with pytest.raises(rw.RailwayError, match="already on Railway"):
        rw.deploy({}, PW, standby=False, home=tmp_path)
    rw.remove(home=tmp_path)
    assert "projectDelete" in _ops(f) and rw.load(tmp_path)["deploy"]["stage"] == "removed"
    assert not rw.plan({}, standby=False, home=tmp_path)["problems"]


def test_railways_own_refusal_reaches_the_person(railway, tmp_path, monkeypatch):
    f = railway()
    _sign_in(tmp_path)
    f.projects["p0"] = {"id": "p0", "name": "another", "env": "e", "services": {}, "volumes": []}
    with pytest.raises(rw.RailwayError, match="limited to 1 project"):
        rw.deploy({}, PW, standby=False, home=tmp_path, sleep=lambda s: None)
    assert rw.load(tmp_path)["deploy"]["stage"] == "failed"


def test_a_deploy_cut_short_by_a_restart_stops_reading_as_running(railway, tmp_path):
    railway()
    rw._update(tmp_path, deploy={"stage": "build", "words": "Building Bento", "at": 1.0, "project_id": "p"})
    assert rw.stale(home=tmp_path) and rw.status_of(home=tmp_path, live=False)["busy"]
    rw.mark_stopped(home=tmp_path)
    s = rw.status_of(home=tmp_path, live=False)
    assert s["deploy"]["stage"] == "failed" and "interrupted" in s["deploy"]["error"] and not s["busy"]


def test_not_signed_in_and_a_stand_in_are_said(railway, tmp_path):
    railway()
    s = rw.status_of(home=tmp_path)
    assert s["signed_in"] is False and s["standin"] is True
    assert "Not signed in" in rw.text(home=tmp_path) and "stand-in" in rw.text(home=tmp_path)
    with pytest.raises(rw.RailwayError, match="Not signed in"):
        rw.deploy({}, PW, standby=False, home=tmp_path)


# ---- the rest of the machine knows about it ----------------------------------------------

def test_its_folder_never_travels_and_no_agent_reads_it():
    assert rw.DIR in backup.PRIVATE                            # a copy sent to the cloud never carries the tie
    assert rw.DIR in protected.SECRET_DIRS


def test_railways_name_for_the_machine_is_a_known_host(monkeypatch):
    monkeypatch.setenv("RAILWAY_PUBLIC_DOMAIN", "Bento-Production-1a2b.up.railway.app")
    assert "bento-production-1a2b.up.railway.app" in remote.declared_hosts({})


def test_the_container_waits_for_a_handed_code_before_it_serves():
    sh = (ROOT / "packaging/docker-entrypoint.sh").read_text()
    assert sh.index("standby wait --given") < sh.index('exec "$PY" -m agentos serve')
    assert "$BENTO_STANDBY_CODE" not in sh.replace("${BENTO_STANDBY_CODE:-}", "")   # never echoed or passed as an argument


# ---- through the server -------------------------------------------------------------------

@pytest.fixture()
def desk(railway, monkeypatch):
    from fastapi.testclient import TestClient
    from agentos import server
    fake = railway()
    monkeypatch.setattr(rw, "_answers", lambda url: True)
    monkeypatch.setattr(rw, "POLL_S", 0.01)
    with TestClient(server.app) as c:
        yield c, fake, server


def _actions(server):
    return [r["action"] for r in server.state["store"].audit_list(limit=40)]


def _signed_in_at_the_desk(c):
    url = c.post("/api/cloud/railway/start").json()["url"]
    back = httpx.URL(httpx.get(url, follow_redirects=False).headers["location"])
    return c.get(back.path, params=dict(back.params))


def test_the_card_reads_one_answer_and_the_browser_comes_back_signed_in(desk):
    c, fake, server = desk
    s = c.get("/api/cloud/railway").json()
    assert s["signed_in"] is False and s["plan"]["steps"] and len(s["passphrase"]) > 20
    r = _signed_in_at_the_desk(c)
    assert r.status_code == 200 and "Signed in to Railway" in r.text and "ada@example.com" in r.text
    s = c.get("/api/cloud/railway").json()
    assert s["signed_in"] is True and s["who"]["email"] == "ada@example.com"
    assert "cloud.signin" in _actions(server)
    # a second visit to the same address finds nothing waiting, and says so
    again = c.get("/api/cloud/railway/callback", params={"state": "x", "code": "y"})
    assert again.status_code == 400 and "did not finish" in again.text


def test_a_pasted_address_finishes_the_sign_in_from_another_device(desk):
    c, fake, server = desk
    c.post("/api/cloud/railway/start")
    assert c.post("/api/cloud/railway/finish", json={"pasted": "https://example.com/"}).status_code == 400
    url = c.post("/api/cloud/railway/start").json()["url"]
    back = httpx.get(url, follow_redirects=False).headers["location"]
    assert c.post("/api/cloud/railway/finish", json={"pasted": back}).json()["who"]["email"] == "ada@example.com"


def test_deploy_answers_at_once_and_the_steps_are_written_down(desk):
    import time as _t
    c, fake, server = desk
    assert c.post("/api/cloud/railway/deploy", json={"passphrase": PW, "standby": False}).status_code == 400  # not signed in
    _signed_in_at_the_desk(c)
    assert c.post("/api/cloud/railway/deploy", json={"passphrase": "short"}).status_code == 400
    r = c.post("/api/cloud/railway/deploy", json={"passphrase": PW, "standby": False})
    assert r.status_code == 200 and r.json()["plan"]["variables"] == [clouddeploy.PASSPHRASE_ENV]
    for _ in range(400):
        s = c.get("/api/cloud/railway").json()
        if not s["busy"]:
            break
        _t.sleep(0.05)
    assert s["deploy"]["stage"] == "up" and s["deploy"]["url"].endswith(".up.railway.app")
    assert s["now"]["status"] == "SUCCESS" and s["dashboard"].endswith(s["deploy"]["project_id"])
    acts = _actions(server)
    assert "cloud.deploy" in acts and "cloud.deployed" in acts
    assert PW not in json.dumps(s)                             # the answer never carries the password
    # one at a time, and one machine per Bento
    assert c.post("/api/cloud/railway/deploy", json={"passphrase": PW, "standby": False}).status_code == 409
    # removing is typed
    assert c.post("/api/cloud/railway/remove", json={}).status_code == 409
    assert c.post("/api/cloud/railway/remove", json={"confirm": "remove"}).json()["stage"] == "removed"
    assert "cloud.remove" in _actions(server)
    assert c.post("/api/cloud/railway/signout").json()["ok"] and not fake.clients


def test_the_family_is_the_machines_and_no_agent_tool_reaches_it():
    from agentos import machineroutes as mr
    for m, path in (("GET", "/api/cloud/railway"), ("POST", "/api/cloud/railway/deploy"),
                    ("POST", "/api/cloud/railway/remove"), ("GET", "/api/cloud/railway/callback")):
        assert mr.machine_only(m, path), path
    tools = (ROOT / "agentos/tools.py").read_text()
    assert "railway" not in tools.lower()                      # a page an agent read can't ask for a deploy
    assert "cloud" not in " ".join(__import__("agentos.tools", fromlist=["x"]).CONFIG_SAFE_KEYS)


def test_the_card_draws_every_state_from_that_answer():
    js = (ROOT / "agentos/ui/src/js/11i-clouddeploy.js").read_text()
    for needle in ("/api/cloud/railway", "Continue with Railway", "Set it up on Railway", "cd-rw-words",
                   "won\\u2019t open on this device", "cloudRailwayRemove", "cloudRailwayRetry", "Bento doesn"):
        assert needle in js, needle
    assert "case 'cloud':" in (ROOT / "agentos/ui/src/js/09-websocket.js").read_text()
    # a link opens where the person is: the host's browser at the machine, this one from a phone
    assert "cloudDeployOpen(d.url)" in js
