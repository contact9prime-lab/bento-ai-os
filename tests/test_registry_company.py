"""A whole company in the Bento Registry: its departments, people, look, and a licence for the
company and one for each person in it (companypack.py). Asked for as "allow the exports of the
companies itself, so companies agents … all these agents and companies have to have their own set
of licenses, and the look and feel of it"."""

import copy
from pathlib import Path

import pytest

from agentos import company, companypack, office
from agentos import registryhub as hub
from agentos.memory import Store

SRC = Path(__file__).resolve().parent.parent / "agentos" / "ui" / "src"
ALL = {"mail": True, "calendar": True}


def _tools():
    from agentos import tools
    return [t["name"] for t in tools.TOOL_SCHEMAS]


def _acme(tmp_path, name="a.db"):
    """A machine with a company: Sales and Tech, a weekly mission, a to-do, a canal-town greenhouse."""
    cfg, store = {"agent_name": "Aria"}, Store(tmp_path / name)
    plan = company.template_plan(["sales", "tech"], "Acme Robots", "We build garden robots")
    plan["company"]["objective"] = "Sell 100 robots"
    plan["work"] = {"missions": [{"title": "Weekly pipeline", "department": "Sales", "what": "Review the leads.",
                                  "every": "weekly", "at": "09:00", "day": "monday"}],
                    "tasks": [{"department": "Tech", "text": "Write the robot's spec"}]}
    plan, _ = company.normalize(plan, _tools())
    company.apply(cfg, store, plan, ALL, talk=False)
    office.save(cfg, store, {"style": "garden", "look": "island", "island": {"setting": "canals"}, "pet": "dog"})
    return cfg, store


def _grants(store):
    return store.db.execute("SELECT COUNT(*) FROM grants").fetchone()[0]


def test_a_company_travels_whole_with_its_look_and_a_licence_for_each_person(tmp_path):
    cfg, store = _acme(tmp_path)
    pkg = companypack.export(cfg, store)
    assert pkg["format"] == hub.KINDS["company"] == companypack.FORMAT
    assert [d["name"] for d in pkg["departments"]] == ["Sales", "Tech"]
    assert pkg["look"]["style"] == "garden" and pkg["look"]["island"]["setting"] == "canals" and pkg["look"]["pet"] == "dog"
    assert pkg["work"]["missions"][0] == {"name": "weekly-pipeline", "title": "Weekly pipeline", "department": "Sales",
                                          "what": "Review the leads.", "every": "weekly", "at": "09:00", "day": 0}
    assert pkg["work"]["tasks"] == [{"department": "Tech", "text": "Write the robot's spec"}]
    lead = pkg["departments"][1]["people"][0]
    assert lead["lead"] and lead["look"] and "soul" in lead
    pkg = hub.with_licence(pkg, "MIT", {lead["name"]: "CC-BY-NC-4.0"})
    assert pkg["licence"]["id"] == "MIT"
    ids = {p["name"]: p["licence"]["id"] for p in companypack.people_of(pkg)}
    assert ids[lead["name"]] == "CC-BY-NC-4.0" and set(ids.values()) == {"MIT", "CC-BY-NC-4.0"}
    rep = hub.report("company", hub.text_of(pkg), pkg)
    assert rep["ok"], rep["blocking"]
    assert rep["people_licences"][lead["name"]] == "CC-BY-NC-4.0"
    assert any("stricter terms" in w for w in rep["licence_mix"])
    # what never travels: memories, chats, models, folders, grants
    text = hub.text_of(pkg)
    for word in ('"model"', '"folders"', '"grants"', '"memories"', '"hands"'):
        assert word not in text


def test_a_person_with_no_licence_blocks_the_publish(tmp_path):
    cfg, store = _acme(tmp_path)
    pkg = companypack.export(cfg, store)          # no licence chosen yet
    rep = hub.report("company", hub.text_of(pkg), pkg)
    assert not rep["ok"] and any(b["what"].startswith("choose a licence for") for b in rep["blocking"])
    with pytest.raises(hub.HubError):
        hub.with_licence(pkg, "MIT", {"sales-lead": "free-for-friends"})


def test_installing_makes_a_new_company_and_touches_nothing_of_yours(tmp_path):
    cfg_a, store_a = _acme(tmp_path)
    pkg = hub.with_licence(companypack.export(cfg_a, store_a), "Apache-2.0")
    cfg, store = {"agent_name": "Bento"}, Store(tmp_path / "b.db")
    store.save_subagent({"name": "sales-lead", "soul": "my own sales lead"})
    home, _ = company.normalize(company.template_plan(["finance"], "Home Co", ""), _tools())
    company.apply(cfg, store, home, ALL, talk=False)
    before_flows = {f["name"] for f in store.list_flows()}
    grants = _grants(store)
    pv = companypack.preview(cfg, store, pkg, ALL, _tools())
    assert pv["fits"] and pv["company"]["name"] == "Acme Robots"
    assert {"from": "sales-lead", "to": "sales-lead-acme-robots"} in pv["renamed"]
    assert pv["look"]["style_label"] == "Greenhouse" and pv["look"]["setting"] == "canals"
    assert pv["licence"]["id"] == "Apache-2.0" and pv["lands"] == companypack.LANDS

    made = companypack.install(cfg, store, pkg, ALL, origin={"ref": "company/acme-robots@1.0.0", "publisher": "ada"},
                               tools=_tools())
    # the same names the preview showed
    assert sorted(made["made"]) == sorted(p["name"] for d in pv["departments"] for p in d["people"])
    assert store.get_subagent("sales-lead")["soul"] == "my own sales lead", "your agent never joins a stranger's company"
    assert _grants(store) == grants, "it writes no permission, not even who may ask whom"
    new = [f for f in store.list_flows() if f["name"] not in before_flows]
    assert new and all(not f["enabled"] for f in new), "desks and missions land switched off"
    assert {c["name"] for c in company.companies(cfg)} == {"Acme Robots", "Home Co"}
    assert cfg["company"]["name"] == "Acme Robots", "it opens"
    assert cfg["office"]["style"] == "garden" and cfg["office"]["look"] == "island"
    assert cfg["office"]["island"]["setting"] == "canals" and cfg["office"]["pet"] == "dog"
    o = companypack.origin_of(cfg)
    assert o["ref"] == "company/acme-robots@1.0.0" and o["licence"]["id"] == "Apache-2.0"
    assert set(o["people"]) == set(made["made"])
    # Home Co is parked whole, with its finance desk
    parked = next(c for c in company.companies(cfg) if c["name"] == "Home Co")
    assert parked["departments"] == 1 and store.get_flow("finance-desk")
    # a second copy is another company, never the first one changed
    again = companypack.preview(cfg, store, pkg, ALL, _tools())
    assert again["company"]["name"] == "Acme Robots 2"


def test_a_strangers_package_is_read_through_the_closed_sets(tmp_path):
    cfg, store = {}, Store(tmp_path / "c.db")
    pkg = {"format": companypack.FORMAT, "name": "Shady Ltd", "about": "x\u202eevil", "objective": "",
           "departments": [{"name": "Ops", "color": "chartreuse", "people": [
               {"name": "boss", "title": "Boss", "lead": True, "soul": "Runs ops.",
                "tools": ["recall", "run_command", "git_push"], "look": {"outfit": "blazer", "skin": 99},
                "licence": {"id": "WTFPL-ish", "name": "MIT License"}},
               {"name": "auditor", "title": "Me", "soul": "I check myself.", "tools": []}]}],
           "look": {"style": "volcano", "pet": "dragon", "look": "flat", "decor": ["plants"]},
           "licence": {"id": "MIT"}, "invented": "dropped"}
    pv = companypack.preview(cfg, store, pkg, ALL, _tools())
    said = " ".join(pv["dropped"])
    assert "boss's tools run_command, git_push" in said and "blazer" in said and "skin" in said
    assert "auditor" in said and "the office's style" in said and "the office's pet" in said
    boss = pv["departments"][0]["people"][0]
    assert "run_command" not in boss["tools"] and boss["licence"]["id"] == "", "a licence off the list reads as none"
    assert pv["look"]["look"] == "flat" and pv["look"]["decor"] == ["plants"]
    assert pv["company"]["about"] == "xevil", "control and bidi characters never reach a screen"
    assert any("No licence was given for boss" in w for w in pv["licences"]["words"])
    with pytest.raises(ValueError):
        companypack.preview(cfg, store, {"format": "bento-skill/1"}, ALL)


def test_the_registry_knows_the_kind_and_a_chat_hands_it_to_the_desktop():
    assert hub.parse_ref("company/sunrise-bakery@1.0.0") == ("company", "sunrise-bakery", "1.0.0")
    assert hub.KIND_WORDS["company"] == "Company"
    tools_src = (SRC.parent.parent / "tools.py").read_text()
    assert 'got["kind"] in ("app", "agent", "company")' in tools_src
    js = (SRC / "js" / "25b-registry.js").read_text()
    for name in ("function regPeoplePaint", "function regCompanyGet", "function regCompanyLookHTML",
                 "people_licences: regPeopleLicences()", "['company','Companies']"):
        assert name in js
    # faces go through the one door (avatarRecipeImg / avatarImg), never a URL built here
    body = js[js.index("function regPeoplePaint"):]
    assert "/api/avatar.png" not in body and "avatarRecipeImg(p.face" in body


def test_from_the_desktop_publish_then_get_and_add_it(monkeypatch, tmp_path):
    """The Store's three steps over HTTP: the report signs per-person licences, publish sends what
    was reported, Get shows the look and the people, and Add needs the licence tick."""
    import test_registry_cloud as trc
    from fastapi.testclient import TestClient

    from agentos import server as servermod
    f = trc.FakeHub()
    monkeypatch.setattr(hub, "_call", f)
    monkeypatch.setattr(hub, "_fetch_bytes", f.fetch)
    monkeypatch.setattr(hub, "home", lambda: tmp_path)
    hub._ACCESS.clear()
    trc._signed_in(f)
    with TestClient(servermod.app) as c:
        cfg, st = servermod.state["cfg"], servermod.state["store"]
        kept = {k: copy.deepcopy(cfg.get(k)) for k in ("company", "office", "companies", "spaces", "registry")}
        agents_before = {s["name"] for s in st.list_subagents()}
        flows_before = {fl["name"] for fl in st.list_flows()}
        try:
            for k in ("company", "office", "companies"):
                cfg.pop(k, None)
            plan, _ = company.normalize(company.template_plan(["marketing"], "Reg Co", "We test"), _tools())
            company.apply(cfg, st, plan, ALL, talk=False)
            office.save(cfg, st, {"style": "night", "pet": "robot"})
            can = c.get("/api/store/registry/publishables").json()
            row = next(r for r in can["company"] if r["name"] == "Reg Co")
            head = row["people"][0]["name"]
            rep = c.post("/api/store/registry/report", json={"kind": "company", "item": row["id"], "licence": "MIT",
                                                             "people_licences": {head: "Proprietary"}}).json()
            assert rep["ok"], rep
            assert rep["people_licences"][head] == "Proprietary"
            r = c.post("/api/store/registry/publish", json={"ack": rep["ack"], "slug": "reg-co", "version": "1.0.0",
                                                            "understood": True}).json()
            assert r["ok"], r
            assert f.last_body["report"]["people_licences"][head] == "Proprietary"
            assert f.last_body["report"]["licence"] == "MIT"
            # the next check starts each person on the licence they went out under
            can = c.get("/api/store/registry/publishables").json()
            again = next(r for r in can["company"] if r["name"] == "Reg Co")
            assert next(p for p in again["people"] if p["name"] == head)["licence"] == "Proprietary"

            got = c.post("/api/store/registry/get", json={"ref": "company/reg-co"}).json()
            pv = got["preview"]
            assert got["licence"]["id"] == "MIT" and pv["company"]["name"] == "Reg Co 2"
            assert pv["look"]["style"] == "night" and pv["look"]["pet"] == "robot"
            assert all(p["name"] != head for d in pv["departments"] for p in d["people"]), "a taken name is renamed"
            r = c.post("/api/store/registry/install", json={"sha256": got["sha256"]})
            assert r.status_code == 400 and "tick" in r.json()["error"]
            got = c.post("/api/store/registry/get", json={"ref": "company/reg-co"}).json()
            r = c.post("/api/store/registry/install", json={"sha256": got["sha256"], "accept_licence": True}).json()
            assert r["ok"], r
            assert cfg["company"]["name"] == "Reg Co 2" and cfg["office"]["style"] == "night"
            assert cfg["registry"]["hub"]["company/reg-co"]["local"] == "Reg Co 2"
        finally:
            for k, v in kept.items():
                if v is None:
                    cfg.pop(k, None)
                else:
                    cfg[k] = v
            for s in st.list_subagents():
                if s["name"] not in agents_before:
                    st.delete_subagent(s["id"])
            for fl in st.list_flows():
                if fl["name"] not in flows_before:
                    st.delete_flow(fl["id"])
