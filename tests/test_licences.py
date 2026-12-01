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
    assert 'id="rp-lic"' in js and "regCall('report',{kind, item, licence, people_licences: regPeopleLicences()})" in js
    assert "regLicenceHTML(d.licence" in js, "the installer sees it before installing"
    main = (ROOT / "agentos/__main__.py").read_text()
    assert '"--licence", "--license"' in main and "goes out under the suggestion" in main
    assert "regLicenceListsHTML(l)" in js and "regLicenceTableHTML(can.licences" in js, "what each one means"
    assert "regLicenceNotesHTML(rep)" in js, "cautions and an unlicensed live version are said"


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



def test_every_licence_says_what_it_lets_people_do_in_words():
    """Asked for as "we need a greater understanding of the licenses": each one says what anyone
    may do, what they must do in return, what it doesn't give and when to choose it."""
    assert set(licences.DETAIL) == set(licences.LICENCES)
    for lid in licences.ORDER:
        d = licences.explain(lid)
        assert d["can"] and d["cannot"] and d["pick"].endswith("."), lid
        for part in ("can", "must", "cannot"):
            assert all(isinstance(w, str) and w for w in d[part]), (lid, part)
    g = {k: licences.explain(k)["at_a_glance"] for k in licences.ORDER}
    assert g["MIT"] == {"money": True, "credit": True, "alike": False, "patent": False}
    assert g["GPL-3.0"]["alike"] and g["AGPL-3.0"]["alike"] and g["MPL-2.0"]["alike"] and g["LGPL-3.0"]["alike"]
    assert not g["CC-BY-NC-4.0"]["money"] and not g["Proprietary"]["money"]
    assert g["Apache-2.0"]["patent"] and not g["CC0-1.0"]["patent"]
    assert "share the source with people who use a changed copy over a network" in licences.explain("AGPL-3.0")["must"]
    assert licences.of({"licence": "MIT"})["must"] == licences.explain("MIT")["must"], "one answer everywhere"
    assert "not legal advice" in licences.NOT_ADVICE


def test_an_apps_dependencies_are_weighed_against_its_licence():
    deps = [{"name": "chart.js", "license": "MIT", "license_class": "permissive"},
            {"name": "gpl-thing", "license": "GPL-3.0", "license_class": "copyleft"},
            {"name": "mpl-thing", "license": "MPL-2.0", "license_class": "weak-copyleft"},
            {"name": "mystery", "license": "", "license_class": "unknown"}]
    said = licences.cautions("MIT", deps)
    assert not any("chart.js" in s for s in said), "a permissive library needs no note"
    assert any(s.startswith("gpl-thing is under GPL-3.0") and "may ask" in s for s in said)
    assert any(s.startswith("mpl-thing") for s in said) and any(s.startswith("mystery's licence") for s in said)
    assert not any("gpl-thing" in s for s in licences.cautions("GPL-3.0", deps)), "the same terms is fine"


def test_bentos_own_apps_are_mit_with_a_licence_file(tmp_path):
    from agentos import appregistry, sampleapps
    assert sampleapps.stale() == []
    lic = (ROOT / "LICENSE").read_text()
    for slug in [*sampleapps.BY_SLUG, "hello-notes"]:
        folder = ROOT / "registry/apps" / slug
        pkg = json.loads((folder / f"{slug}.agentapp.json").read_text())
        assert licences.of(pkg)["id"] == "MIT", slug
        assert (folder / "LICENSE").read_text() == lic, slug
        assert appregistry.verify_package(pkg)[0] != "checksum-mismatch", slug
    index = json.loads((ROOT / "registry/index.json").read_text())
    assert {a["licence"] for a in index["apps"]} == {"MIT"}


def test_something_never_licensed_is_offered_the_permissive_suggestion(fake, monkeypatch):
    from fastapi.testclient import TestClient

    from agentos import server as servermod
    _signed_in(fake)
    # an older listing: its live version went out before licences
    monkeypatch.setattr(hub, "versions", lambda kind, slug: [{"version": "1.0.0", "report": {}}])
    with TestClient(servermod.app) as c:
        st = servermod.state["store"]
        st.save_skill("Old Tables", "d", "# read tables")
        try:
            can = c.get("/api/store/registry/publishables").json()
            row = next(s for s in can["skill"] if s["id"] == "Old Tables")
            assert row["licence"] == licences.DEFAULT == "MIT" and row["licence_suggested"]
            assert can["licence_default"]["id"] == "MIT" and "not legal advice" in can["licence_note"]
            assert all("at_a_glance" in x and x["can"] for x in can["licences"])
            assert not any(r.get("licence_suggested") for r in can["dataset"]), \
                "a dataset's licence is chosen with its claims"
            rep = c.post("/api/store/registry/report", json={"kind": "skill", "item": "Old Tables",
                                                            "licence": "MIT"}).json()
            assert rep["live_unlicensed"] and rep["latest"] == "1.0.0"
            assert rep["licence"]["can"] and rep["licence_notes"] == []
        finally:
            st.delete_skill(st.get_skill("Old Tables")["id"])


def test_the_terminal_explains_a_licence_and_push_uses_the_suggestion(capsys):
    from agentos import __main__ as cli
    cli._licences_cli("agpl-3.0")
    out = capsys.readouterr().out
    assert "GNU Affero GPL 3.0" in out and "in return they must:" in out and "network" in out
    cli._licences_cli("")
    out = capsys.readouterr().out
    assert out.splitlines()[0].startswith("MIT") and "(suggested)" in out
    with pytest.raises(SystemExit):
        cli._licences_cli("free-for-friends")
