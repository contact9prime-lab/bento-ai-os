"""The licence a publisher chooses for what they share (agentos/licences.py).

Asked for as "the tools, apps and data and everything else, the user should be able to define
licenses for the same". Every kind published to the Bento Registry carries a licence chosen from
one closed list, inside the signed bytes, and every installer is shown it before installing.
"""

import json
from pathlib import Path

import pytest

from agentos import licences, ocplugins, registryhub as hub

from test_registry_cloud import FakeHub, _signed_in  # noqa: F401

ROOT = Path(__file__).resolve().parent.parent


@pytest.fixture
def fake(monkeypatch, tmp_path):
    f = FakeHub()
    monkeypatch.setattr(hub, "_call", f)
    monkeypatch.setattr(hub, "_fetch_bytes", f.fetch)
    monkeypatch.setattr(hub, "home", lambda: tmp_path)
    hub._ACCESS.clear()
    return f


def test_the_list_is_closed_and_agrees_with_the_plugin_classifier():
    assert list(licences.ORDER) == list(licences.LICENCES)
    for lid, lic in licences.LICENCES.items():
        assert lic["words"].endswith(".") and len(lic["words"]) < 140, lid
        said = ocplugins.classify_licence(lid)
        if said != "unknown" and lic["kind"] in ("permissive", "weak-copyleft", "copyleft"):
            assert said == lic["kind"], f"{lid} reads as {lic['kind']} here and {said} for plugins"
    assert licences.find("mit") == "MIT" and licences.find("MIT-ish") == ""
    with pytest.raises(ValueError):
        licences.stamp("free for friends")


def test_a_package_says_its_licence_strictly():
    assert licences.of({"licence": {"id": "GPL-3.0", "name": "x"}})["name"] == "GNU GPL 3.0", \
        "the name comes from the list, never from the package"
    odd = licences.of({"licence": {"id": "Totally-Free", "name": "Totally free"}})
    assert odd["id"] == "" and odd["given"] and "nobody but the publisher" in odd["words"]
    assert licences.of({})["words"] == licences.NONE_WORDS


def test_publishing_needs_a_licence_and_it_travels_inside_the_signed_bytes(fake):
    _signed_in(fake)
    bare = hub.text_of({"format": hub.KINDS["skill"], "name": "Tables", "content": "# read tables"})
    with pytest.raises(hub.HubError, match="licence"):
        hub.publish("skill", "tables", "1.0.0", bare, ack=hub.report("skill", bare)["ack"])
    pkg = hub.with_licence({"format": hub.KINDS["skill"], "name": "Tables", "content": "# read tables"}, "CC-BY-4.0")
    text = hub.text_of(pkg)
    hub.publish("skill", "tables", "1.0.0", text, ack=hub.report("skill", text)["ack"])
    sent = fake.last_body
    assert json.loads(sent["package"])["licence"] == {"id": "CC-BY-4.0", "name": "Creative Commons Attribution 4.0"}
    assert sent["report"]["licence"] == "CC-BY-4.0"
    got = hub.fetch("skill", "tables", cfg={})
    assert got["licence"]["id"] == "CC-BY-4.0" and "credit" in got["licence"]["words"]


def test_the_desktop_remembers_the_licence_for_the_next_version(fake):
    from fastapi.testclient import TestClient

    from agentos import server as servermod
    _signed_in(fake)
    with TestClient(servermod.app) as c:
        servermod.state["store"].save_skill("Lic Tables", "d", "# read tables")
        rep = c.post("/api/store/registry/report", json={"kind": "skill", "item": "Lic Tables", "licence": "Apache-2.0"}).json()
        assert rep["licence"]["id"] == "Apache-2.0" and "patents" in rep["licence"]["words"]
        can = c.get("/api/store/registry/publishables").json()
        assert next(s for s in can["skill"] if s["id"] == "Lic Tables")["licence"] == "Apache-2.0"
        assert [x["id"] for x in can["licences"]] == list(licences.ORDER)
        bad = c.post("/api/store/registry/report", json={"kind": "skill", "item": "Lic Tables", "licence": "nope"})
        assert "choose a licence" in bad.json()["error"]
        st = servermod.state["store"]
        st.delete_skill(st.get_skill("Lic Tables")["id"])


def test_every_face_shows_it():
    js = (ROOT / "agentos/ui/src/js/25b-registry.js").read_text()
    assert 'id="rp-lic"' in js and "regCall('report',{kind, item, licence})" in js
    assert "regLicenceHTML(d.licence" in js, "the installer sees it before installing"
    main = (ROOT / "agentos/__main__.py").read_text()
    assert '"--licence", "--license"' in main and "say what licence it's shared under" in main


def test_a_dataset_goes_under_the_data_licence_of_its_claims(fake, tmp_path):
    """A dataset chooses its licence with its claims (datapublish), so it never needs the
    picker's, and the registry's page is told the claims' licence."""
    import test_registry_datasets as rd
    _signed_in(fake)
    base, home, meta = rd._dataset(tmp_path)
    rd.dp.keep(home, meta["id"], {"claims": rd.GOOD})
    pkg = rd.dp.package(base, home, meta["id"])
    assert "licence" not in pkg
    text = hub.text_of(pkg)
    rep = hub.report("dataset", text, pkg)
    hub.publish("dataset", "notes", "1.0.0", text, ack=rep["ack"])
    assert fake.last_body["report"]["licence"] == "CC-BY-4.0"
    assert fake.last_body["report"]["claims"]["licence"] == "CC-BY-4.0"
