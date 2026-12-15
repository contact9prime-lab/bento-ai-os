"""Bento's Railway template: one description of the machine, deployed in one call.

Asked for as "rather than doing step by step in Railway, is there a better and faster way like
a deployment template". A Railway template is the image, its variables, its disk, its address
and its health check saved as one thing. Railway's own CLI deploys one with `templateDeployV2`
into a project, filling each variable's value (read from its source, railwayapp/cli
src/commands/deploy.rs); the schema was read from Railway's API. This runs against the stand-in.

What has to hold:
- the template is deployed only when a code is set, the deploy is from the ready image, and the
  template found under the code is Bento's: one service, the published image, the variables
  Bento knows, its disk at /data, an address. Anything else is the step-by-step, said why;
- the password and the pairing code are filled in as values, as Railway's CLI does, and the
  password is still kept nowhere here;
- a template Railway refuses before making anything falls back to the steps in the same project;
- what the template made is found again (service, address) and the deploy carries on to the
  health check and the pairing, with no second connect.
"""
import importlib.util
import json
import sys
from pathlib import Path

import httpx
import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from agentos import clouddeploy  # noqa: E402
from agentos import railway as rw  # noqa: E402

PW = "amber-fjord-quartz-willow-31"
PORT = 8321
IMAGE = "ghcr.io/example/bento:latest"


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
        monkeypatch.setenv("BENTO_CLOUD_IMAGE", IMAGE)
        return f
    rw._forget_secrets()
    rw._TEMPLATE_SEEN.clear()
    yield make
    rw._forget_secrets()
    rw._TEMPLATE_SEEN.clear()
    for f in made:
        f.stop()


def _sign_in(home):
    st = rw.start(PORT, home=home)
    r = httpx.get(st["url"], follow_redirects=False)
    assert r.status_code == 302, r.text
    return rw.finish_pasted(r.headers["location"], home=home)


def _ops(fake):
    return [e[1] for e in fake.log if e[0] == "GQL"]


def _vars(fake, op):
    return next(e[2] for e in fake.log if e[0] == "GQL" and e[1] == op)


def _published(config=None):
    return {"bento1": ("tpl_bento", config or rw.template_config(IMAGE))}


def test_the_template_is_deployed_in_one_call_with_the_password_filled_in(railway, tmp_path, monkeypatch):
    f = railway(templates=_published())
    monkeypatch.setenv(rw.TEMPLATE_ENV, "bento1")
    _sign_in(tmp_path)
    monkeypatch.setattr(rw, "_answers", lambda url: True)
    plan = rw.plan({}, standby=False, home=tmp_path)
    assert plan["template"] == "bento1" and "in one go" in " ".join(plan["steps"])
    dep = rw.deploy({}, PW, standby=False, home=tmp_path, sleep=lambda s: None)["deploy"]
    ops = _ops(f)
    assert "templateDeployV2" in ops
    for one_by_one in ("serviceCreate", "volumeCreate", "serviceDomainCreate", "serviceConnect"):
        assert one_by_one not in ops, one_by_one
    sent = _vars(f, "templateDeployV2")["input"]
    assert sent["templateId"] == "tpl_bento" and sent["projectId"] == dep["project_id"]
    (svc,) = sent["serializedConfig"]["services"].values()
    assert svc["variables"][clouddeploy.PASSPHRASE_ENV]["value"] == PW
    assert svc["source"] == {"image": IMAGE}
    assert dep["stage"] == "up" and dep["by_template"] == "bento1" and dep["url"].startswith("https://")
    assert PW not in "".join(p.read_text() for p in (tmp_path / rw.DIR).glob("*"))
    (proj,) = f.projects.values()
    assert proj["volumes"][0]["mount"] == rw.MOUNT


def test_the_pairing_code_rides_the_template_too(railway, tmp_path, monkeypatch):
    seen = {}
    f = railway(templates=_published(), on_start=lambda v: seen.update(v))
    monkeypatch.setenv(rw.TEMPLATE_ENV, "bento1")
    _sign_in(tmp_path)
    monkeypatch.setattr(rw, "_answers", lambda url: True)
    from agentos import standby as sb

    def pair(url, code, home=None, plain_ok=False):
        return {"ok": True}
    monkeypatch.setattr(sb, "pair", pair)
    rw.deploy({}, PW, standby=True, home=tmp_path, sleep=lambda s: None)
    assert len(seen[rw.STANDBY_ENV]) == sb.GIVEN_LEN and seen[clouddeploy.PASSPHRASE_ENV] == PW
    assert _vars(f, "variableDelete")["input"]["name"] == rw.STANDBY_ENV


@pytest.mark.parametrize("change, why", [
    (lambda c: c["services"]["bento"]["source"].update(image="ghcr.io/someone/else:latest"), "published image"),
    (lambda c: c["services"]["bento"]["variables"].update(EXTRA_THING={"defaultValue": "x"}), "EXTRA_THING"),
    (lambda c: c["services"].update(more={"name": "db", "source": {"image": "postgres"}}), "more than one"),
    (lambda c: c["services"]["bento"]["volumeMounts"]["bento"].update(mountPath="/tmp"), "disk"),
    (lambda c: c["services"]["bento"].update(networking={}), "no address"),
    (lambda c: c["services"]["bento"]["variables"].pop(clouddeploy.PASSPHRASE_ENV), "password"),
])
def test_a_template_that_is_not_bentos_is_not_deployed_and_the_steps_are(railway, tmp_path, monkeypatch,
                                                                         change, why):
    config = rw.template_config(IMAGE)
    change(config)
    f = railway(templates=_published(config))
    monkeypatch.setenv(rw.TEMPLATE_ENV, "bento1")
    _sign_in(tmp_path)
    monkeypatch.setattr(rw, "_answers", lambda url: True)
    plan = rw.plan({}, standby=False, home=tmp_path)
    assert plan["template"] == "" and why in plan["template_why"]
    dep = rw.deploy({}, PW, standby=False, home=tmp_path, sleep=lambda s: None)["deploy"]
    ops = _ops(f)
    assert "templateDeployV2" not in ops and "serviceCreate" in ops
    assert dep["stage"] == "up" and why in dep["template_note"]


def test_no_code_or_a_build_from_the_repository_never_asks_for_a_template(railway, tmp_path, monkeypatch):
    f = railway(templates=_published())
    _sign_in(tmp_path)
    monkeypatch.setattr(rw, "_answers", lambda url: True)
    monkeypatch.setattr(rw, "TEMPLATE_CODE", "")
    assert "no template" in rw.plan({}, standby=False, home=tmp_path)["template_why"]
    monkeypatch.setenv(rw.TEMPLATE_ENV, "bento1")
    monkeypatch.delenv("BENTO_CLOUD_IMAGE")
    assert "repository" in rw.plan({}, standby=False, home=tmp_path)["template_why"]
    assert "template" not in _ops(f)


def test_a_template_railway_refuses_falls_back_to_the_steps_in_the_same_project(railway, tmp_path, monkeypatch):
    f = railway(templates=_published(), template_refuses=True)
    monkeypatch.setenv(rw.TEMPLATE_ENV, "bento1")
    _sign_in(tmp_path)
    monkeypatch.setattr(rw, "_answers", lambda url: True)
    dep = rw.deploy({}, PW, standby=False, home=tmp_path, sleep=lambda s: None)["deploy"]
    ops = _ops(f)
    assert ops.count("projectCreate") == 1 and "templateDeployV2" in ops and "serviceCreate" in ops
    assert dep["stage"] == "up" and "Problem processing request" in dep["template_note"]


def test_a_code_that_names_no_template_is_said_and_not_kept_when_signed_out(railway, tmp_path, monkeypatch):
    railway(templates={})
    monkeypatch.setenv(rw.TEMPLATE_ENV, "nope")
    # signed out: Railway can't be asked, and that is not remembered as "no template"
    assert "didn't find" in rw.template_for({"image": IMAGE}, home=tmp_path)["why"]
    assert "nope" not in rw._TEMPLATE_SEEN
    _sign_in(tmp_path)
    assert "didn't find" in rw.template_for({"image": IMAGE}, home=tmp_path)["why"]
    monkeypatch.setenv(rw.TEMPLATE_ENV, "not a code!")
    assert rw.template_code() == ""


def test_the_template_holds_what_the_steps_make():
    """One description: the template and the step-by-step make the same machine."""
    (svc,) = rw.template_config(IMAGE)["services"].values()
    assert svc["name"] == rw.SERVICE and svc["source"] == {"image": IMAGE}
    assert svc["deploy"]["healthcheckPath"] == clouddeploy.HEALTH_PATH
    assert [m["mountPath"] for m in svc["volumeMounts"].values()] == [rw.MOUNT]
    assert set(svc["variables"]) == {clouddeploy.PASSPHRASE_ENV, rw.STANDBY_ENV}
    assert svc["variables"][clouddeploy.PASSPHRASE_ENV]["isOptional"] is False
    assert not any("defaultValue" in v for v in svc["variables"].values()), "no password ships in a template"
    assert rw.template_problem(rw.template_config(IMAGE), IMAGE) == ""
    json.dumps(rw.template_config(IMAGE))


def test_the_publishing_steps_name_the_values_bento_checks_and_the_button_needs_a_code(monkeypatch):
    monkeypatch.setattr(rw, "TEMPLATE_CODE", "")
    monkeypatch.delenv(rw.TEMPLATE_ENV, raising=False)
    monkeypatch.setattr(rw, "public_image", lambda repo: IMAGE)
    words = rw.template_text({})
    for must in (IMAGE, clouddeploy.PASSPHRASE_ENV, rw.STANDBY_ENV, clouddeploy.HEALTH_PATH, rw.MOUNT, "Publish"):
        assert must in words, must
    assert "railway.com/button.svg" not in words                 # no button before there is a template
    monkeypatch.setenv(rw.TEMPLATE_ENV, "Ab12Cd")
    assert "https://railway.com/new/template/Ab12Cd?" in rw.template_text({})
