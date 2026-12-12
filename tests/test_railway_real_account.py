"""What the first run on a real Railway account showed, each pinned against the stand-in.

Reported with screenshots from a real account (2026-12-11):
- the deploy made a project and stopped on "User does not have access to the repo": Railway
  builds from GitHub only when the Railway account is linked to a GitHub account that can see
  the repository, public or not;
- Remove answered "Not Authorized": a sign-in that asked for `workspace:member` may make a
  project and may not delete it;
- the sign-in always came back to http://127.0.0.1, so a browser on another device landed on
  a page that doesn't load. Measured on Railway: a plain-http return address is refused
  unless it is loopback, and an https one on any host is registered;
- signed out, the card offered nothing that worked, and signing out said nothing about the
  Bento left running there.
The stand-in now refuses what the real one refused, in its words.
"""
import importlib.util
import sys
from pathlib import Path

import httpx
import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from agentos import railway as rw  # noqa: E402

PORT = 8321
PW = "correct-horse-battery-staple-railway"
TS = "https://bento.tail1234.ts.net"


def _fake(**kw):
    spec = importlib.util.spec_from_file_location("fake_railway", ROOT / "packaging/dev/railway/fake_railway.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod.FakeRailway(0, **kw).start()


@pytest.fixture()
def railway(monkeypatch):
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


def _sign_in(home, origin=""):
    st = rw.start(PORT, home=home, origin=origin)
    r = httpx.get(st["url"], follow_redirects=False)
    assert r.status_code == 302, r.text
    return st, r.headers["location"], rw.finish_pasted(r.headers["location"], home=home)


def _ops(fake):
    return [e[1] for e in fake.log if e[0] == "GQL"]


# ---- coming back from the sign-in ---------------------------------------------------------

def test_only_an_https_address_is_one_railway_returns_to():
    assert rw.https_origin(TS) == TS
    assert rw.https_origin(TS + ":443") == TS and rw.https_origin(TS + ":8443") == TS + ":8443"
    for bad in ("http://192.168.1.4:8321", "http://100.109.126.107:8321", "https://x.ts.net/path",
                "https://user@x.ts.net", "https://x.ts.net?a=1", "javascript:alert(1)", "", "https://"):
        assert rw.https_origin(bad) == "", bad
    assert rw.redirect_uri(PORT, "http://192.168.1.4:8321") == f"http://127.0.0.1:{PORT}{rw.CALLBACK}"
    assert rw.redirect_uri(PORT, TS) == TS + rw.CALLBACK


def test_the_stand_in_refuses_a_plain_http_address_off_loopback_as_railway_does(railway):
    f = railway()
    r = httpx.post(f.base + "/oauth/register", json={"token_endpoint_auth_method": "none",
                                                      "redirect_uris": ["http://192.168.1.4:8321/cb"]})
    assert r.status_code == 400 and "loopback" in r.json()["error_description"]


def test_a_browser_on_https_comes_back_to_where_it_started(railway, tmp_path):
    f = railway()
    st, back, who = _sign_in(tmp_path, origin=TS)
    assert st["returns"] is True and back.startswith(TS + rw.CALLBACK)
    assert who["email"] and rw.signed_in(tmp_path)["email"]
    # one client per address: the machine's own browser keeps its loopback one beside it
    rw.client_id(PORT, home=tmp_path)
    regs = [e[2]["redirect_uris"] for e in f.log if e[0] == "POST" and e[1] == "/oauth/register"]
    assert [TS + rw.CALLBACK] in regs and [f"http://127.0.0.1:{PORT}{rw.CALLBACK}"] in regs
    assert len(rw.load(tmp_path)["clients"]) == 2


def test_signing_out_takes_every_client_off_railway(railway, tmp_path):
    f = railway()
    _sign_in(tmp_path, origin=TS)
    rw.client_id(PORT, home=tmp_path)
    assert len(f.clients) == 2
    rw.sign_out(tmp_path)
    assert not f.clients and not rw.load(tmp_path).get("clients")


def test_the_callback_page_says_what_is_next_and_links_back(railway, monkeypatch):
    from fastapi.testclient import TestClient
    from agentos import server
    railway()
    with TestClient(server.app) as c:
        url = c.post("/api/cloud/railway/start").json()["url"]
        back = httpx.URL(httpx.get(url, follow_redirects=False).headers["location"])
        r = c.get(back.path, params=dict(back.params))
    assert r.status_code == 200 and "Set it up on Railway" in r.text
    assert 'href="/?railway=signedin"' in r.text and "Back to Bento" in r.text


def test_the_start_route_returns_to_an_https_origin_the_machine_answers_to(railway):
    from fastapi.testclient import TestClient
    from agentos import server
    railway()
    with TestClient(server.app, base_url="https://bento.tail1234.ts.net") as c:
        d = c.post("/api/cloud/railway/start", headers={"Origin": TS}).json()
        assert d["returns"] is True and d["redirect"] == TS + rw.CALLBACK
    with TestClient(server.app) as c:
        d = c.post("/api/cloud/railway/start").json()
        assert d["returns"] is False and d["redirect"].startswith("http://127.0.0.1:")


# ---- the repository, and Try again --------------------------------------------------------

def test_no_github_link_says_what_to_do_and_try_again_reuses_what_was_made(railway, tmp_path, monkeypatch):
    f = railway(repo_access=False)
    _sign_in(tmp_path)
    monkeypatch.setattr(rw, "_answers", lambda url: True)
    with pytest.raises(rw.RailwayError, match="connect GitHub"):
        rw.deploy({}, PW, standby=False, home=tmp_path, sleep=lambda s: None)
    st = rw.status_of(tmp_path, live=False)
    assert st["deploy"]["stage"] == "failed" and "Try again" in st["deploy"]["error"] and st["retry"] is True
    # linked now: Try again connects the same service, and makes no second project
    f.repo_access = True
    got = rw.retry({}, home=tmp_path, sleep=lambda s: None)
    assert got["deploy"]["stage"] == "up"
    assert _ops(f).count("projectCreate") == 1 and _ops(f).count("serviceCreate") == 1
    assert _ops(f).count("serviceConnect") == 2
    assert rw.can_retry(tmp_path) is False


def test_try_again_for_a_standby_puts_a_fresh_pairing_code_on_the_service(railway, tmp_path, monkeypatch):
    from agentos import standby as sbmod
    f = railway(repo_access=False)
    _sign_in(tmp_path)
    monkeypatch.setattr(rw, "_answers", lambda url: True)
    monkeypatch.setattr(sbmod, "pair", lambda *a, **k: (_ for _ in ()).throw(sbmod.StandbyError("not here")))
    with pytest.raises(rw.RailwayError):
        rw.deploy({}, PW, standby=True, home=tmp_path, sleep=lambda s: None)
    f.repo_access = True
    rw.retry({}, home=tmp_path, sleep=lambda s: None)
    ups = [e[2]["input"] for e in f.log if e[0] == "GQL" and e[1] == "variableUpsert"]
    assert ups and ups[0]["name"] == rw.STANDBY_ENV and len(ups[0]["value"]) >= sbmod.GIVEN_LEN
    assert ups[0]["skipDeploys"] is True


def test_nothing_to_try_again_is_said(railway, tmp_path):
    railway()
    _sign_in(tmp_path)
    with pytest.raises(rw.RailwayError, match="nothing to try again"):
        rw.retry({}, home=tmp_path)


# ---- Remove -------------------------------------------------------------------------------

def test_a_member_sign_in_is_told_how_to_remove_and_a_project_deleted_there_is_forgotten(railway, tmp_path, monkeypatch):
    f = railway()
    monkeypatch.setattr(rw, "SCOPES", "openid email profile offline_access workspace:member")
    _, _, who = _sign_in(tmp_path)
    assert who["may_remove"] is False
    monkeypatch.setattr(rw, "_answers", lambda url: True)
    rw.deploy({}, PW, standby=False, home=tmp_path, sleep=lambda s: None)
    with pytest.raises(rw.RailwayError, match="Delete project"):
        rw.remove(tmp_path)
    # deleted on Railway's own page: Remove here clears what is left of it
    pid = rw.load(tmp_path)["deploy"]["project_id"]
    f.projects[pid]["deleted"] = True
    assert rw.remove(tmp_path)["stage"] == "removed"


def test_an_admin_sign_in_removes_what_it_made(railway, tmp_path, monkeypatch):
    railway()
    _, _, who = _sign_in(tmp_path)
    assert who["may_remove"] is True
    monkeypatch.setattr(rw, "_answers", lambda url: True)
    rw.deploy({}, PW, standby=False, home=tmp_path, sleep=lambda s: None)
    assert rw.remove(tmp_path)["stage"] == "removed"


# ---- the image road -----------------------------------------------------------------------

def test_a_public_image_is_used_when_anybody_can_pull_it(monkeypatch):
    seen = []

    def answer(req):
        seen.append(str(req.url))
        if req.url.path == "/token":
            return httpx.Response(200, json={"token": "anon"})
        if req.url.path.endswith("/manifests/latest"):
            return httpx.Response(200 if req.headers.get("authorization") == "Bearer anon" else 401)
        return httpx.Response(404)
    monkeypatch.setattr(rw, "_IMAGE_TRANSPORT", httpx.MockTransport(answer))
    rw._IMAGE_SEEN.clear()
    assert rw.public_image("Acme/Bento-AI") == "ghcr.io/acme/bento-ai:latest"
    assert "scope=repository%3Aacme%2Fbento-ai%3Apull" in seen[0]
    # asked once, kept: the card asks on every paint
    assert rw.public_image("acme/bento-ai") == "ghcr.io/acme/bento-ai:latest" and len(seen) == 2
    # a private package, a bad name: the repository is the road
    monkeypatch.setattr(rw, "_IMAGE_TRANSPORT", httpx.MockTransport(lambda r: httpx.Response(403)))
    rw._IMAGE_SEEN.clear()
    assert rw.public_image("acme/bento-ai") == "" and rw.public_image("not a repo") == ""


def test_the_source_prefers_the_image_only_for_master_and_never_in_the_stand_in(monkeypatch):
    monkeypatch.setattr(rw, "public_image", lambda repo: "ghcr.io/acme/bento:latest")
    monkeypatch.setattr(rw, "standin", lambda: False)
    src = rw.source({"updates": {"repo": "acme/bento"}})
    assert src["image"] == "ghcr.io/acme/bento:latest"
    assert "image" not in rw.source({"updates": {"repo": "acme/bento", "branch": "dev"}})
    monkeypatch.setattr(rw, "standin", lambda: True)
    assert "image" not in rw.source({"updates": {"repo": "acme/bento"}})


def test_the_image_workflow_publishes_where_the_probe_looks():
    wf = (ROOT / ".github/workflows/image.yml").read_text()
    assert "ghcr.io/${GITHUB_REPOSITORY,,}" in wf and ":latest" in wf and "packages: write" in wf
    assert rw.IMAGE_HOST == "ghcr.io"


# ---- the card -----------------------------------------------------------------------------

def test_the_card_asks_before_signing_out_and_offers_the_sign_in_when_signed_out():
    js = (ROOT / "agentos/ui/src/js/11i-clouddeploy.js").read_text()
    out = js[js.index("async function cloudRailwaySignOut"):]
    assert "Delete it and sign out" in out and "Sign out only" in out and "'remove'" in out
    assert "Sign in again to" in js and "cloudRailwayRetry" in js
    assert "railway=signedin" in js or "get('railway')" in js
    assert "altText" in (ROOT / "agentos/ui/src/js/04-motion.js").read_text()


def test_a_deploy_stopped_on_older_code_reads_in_words_and_offers_the_sign_in(tmp_path):
    """The owner's machine: stopped with Railway's own sentence from before REPO_WORDS existed,
    and signed out, so Remove was refused. The card must offer the sign-in, in plain words."""
    rw._update(tmp_path, deploy={"stage": "failed", "project_id": "p1", "service_id": "s1",
                                 "error": "Railway said: User does not have access to the repo.",
                                 "words": "Railway said: User does not have access to the repo."})
    s = rw.status_of(tmp_path, live=False)
    assert not s["signed_in"]
    assert "connect GitHub" in s["deploy"]["error"] and "Railway said" not in s["deploy"]["error"]
    js = (ROOT / "agentos/ui/src/js/11i-clouddeploy.js").read_text()
    stopped = js[js.index("if(dep.stage==='failed')"):js.index("if(!rw.signed_in)return")]
    assert "dep.project_id?again" in stopped          # signed out with a project: Continue with Railway
    assert "rw.signed_in&&dep.project_id" in stopped  # Remove only while signed in


def test_a_change_to_the_image_is_built_on_the_pull_request_and_never_published_there():
    import yaml
    wf = yaml.safe_load((ROOT / ".github/workflows/image.yml").read_text())
    on = wf.get("on", wf.get(True))
    assert "Dockerfile" in on["pull_request"]["paths"] and ".python-version" in on["pull_request"]["paths"]
    steps = wf["jobs"]["image"]["steps"]
    build = next(s for s in steps if "build-push-action" in s.get("uses", ""))
    login = next(s for s in steps if "login-action" in s.get("uses", ""))
    assert "pull_request" in str(build["with"]["push"]) and "pull_request" in login.get("if", "")
