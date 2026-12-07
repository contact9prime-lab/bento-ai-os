"""Industry packs: a ready company for one kind of business (agentos/industries.py). Asked for as
"start building use cases across different industries packed into bento itself"."""

import asyncio
import copy
import os
import subprocess
import sys
from pathlib import Path

import pytest

from agentos import company, companypack, industries as ind, office
from agentos.memory import Store

ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT / "agentos" / "ui" / "src"
ALL = {"mail": True, "calendar": True}


def _tools():
    from agentos import tools
    return [t["name"] for t in tools.TOOL_SCHEMAS]


def _grants(store):
    return store.db.execute("SELECT COUNT(*) FROM grants").fetchone()[0]


@pytest.mark.parametrize("pid", ind.ORDER)
def test_every_pack_passes_the_company_reader_with_nothing_dropped(pid):
    """A pack is a plan like any other, so the closed sets that read a brain's draft read it too:
    a tool off the allow-list, a mission for a department that isn't there, a look field the office
    doesn't take, would each be dropped here, and a pack must never lose anything on the way in."""
    p = ind.PACKS[pid]
    plan, dropped = company.normalize(ind.plan(pid), _tools())
    assert dropped == []
    assert len(plan["departments"]) == len(p["departments"]) <= company.MAX_DEPTS
    assert len(plan["work"]["missions"]) == len(p["missions"]) <= company.MAX_MISSIONS
    assert len(plan["work"]["tasks"]) == len(p["tasks"]) <= company.MAX_TODO
    people = [x for d in plan["departments"] for x in d["people"]]
    assert len(people) <= company.MAX_TOTAL
    for d in plan["departments"]:
        assert len(d["people"]) <= company.MAX_PEOPLE and sum(x["lead"] for x in d["people"]) == 1
        assert d["color"] in office.COLORS
        for x in d["people"]:
            assert set(x["tools"]) <= set(company.ALLOWED_TOOLS)
            assert company._HONEST in x["soul"]
    got, ld = companypack._look(p["look"])
    assert ld == [] and set(got) == set(p["look"])
    assert p["tint"] in office.COLORS and p["line"] and p["name"] and p["about"] and p["objective"] and len(p["asks"]) >= 2
    assert set(ind.ORDER) == set(ind.PACKS)


def test_a_pack_names_nobody_twice_and_says_what_each_mission_does():
    for pid in ind.ORDER:
        names = [x["name"] for d in ind.PACKS[pid]["departments"] for x in d["people"]]
        assert len(names) == len(set(names)), pid
        for m in ind.PACKS[pid]["missions"]:
            assert m["every"] in ("daily", "weekly") and len(m["what"]) <= company.MISSION_TEXT_MAX


def test_what_a_card_promises_is_the_missions_it_makes(tmp_path):
    """The use cases on the card are read from the missions, so the promise and the work can't
    come apart: the preview's missions are the card's, in order, with the same schedule words."""
    cfg, store = {"agent_name": "Aria"}, Store(tmp_path / "a.db")
    for pid in ("d2c", "restaurant"):
        pv = ind.preview(cfg, store, pid, accounts=ALL, tools=_tools())
        assert [(u["title"], u["department"], u["when"]) for u in pv["uses"]] == \
            [(m["title"], m["department"], m["when"]) for m in pv["work"]["missions"]]
        assert pv["fits"] and pv["dropped"] == [] and pv["licence"]["id"] == "MIT"
        assert pv["uses"] == next(c for c in ind.catalogue() if c["id"] == pid)["uses"]


def test_adding_a_pack_makes_what_the_preview_showed_switched_off_and_beside_your_company(tmp_path):
    cfg, store = {"agent_name": "Aria"}, Store(tmp_path / "a.db")
    mine, _ = company.normalize(company.template_plan(["sales"], "Ada's Studio", "Pottery"), _tools())
    company.apply(cfg, store, mine, ALL, talk=False)
    before = copy.deepcopy(cfg["company"])
    pv = ind.preview(cfg, store, "healthcare", "Maple Street Clinic", accounts=ALL, tools=_tools())
    grants = _grants(store)
    made = ind.install(cfg, store, "healthcare", "Maple Street Clinic", accounts=ALL, tools=_tools())
    assert made["company"]["name"] == pv["company"]["name"] == "Maple Street Clinic"
    assert made["company"]["active"] and cfg["company"]["name"] == "Maple Street Clinic"
    # the company you had is parked whole
    parked = [c for c in company.companies(cfg) if not c["active"]]
    assert [c["name"] for c in parked] == ["Ada's Studio"]
    assert any(v["company"]["name"] == before["name"] for v in cfg["companies"].values())
    # exactly the people and missions the preview showed
    shown = {x["name"] for d in pv["departments"] for x in d["people"]}
    assert shown <= {s["name"] for s in store.list_subagents()}
    assert made["company"]["people"] == pv["people"] and made["company"]["missions"] == pv["missions"]
    # nothing switched on, and no permission written by adding it
    flows = [f for f in store.list_flows() if f["name"] != "sales-desk"]
    assert flows and not any(f["enabled"] for f in flows)
    assert _grants(store) == grants
    assert cfg["company"]["origin"]["ref"] == "industry/healthcare"
    assert cfg["company"]["origin"]["publisher"] == ind.PUBLISHER
    # the souls are introduced with the name the person gave
    soul = store.get_subagent("reception")["soul"]
    assert "Maple Street Clinic" in soul and "never give medical advice" in soul


def test_a_name_already_used_here_gets_the_companys_and_the_asks_reach_a_department(tmp_path):
    cfg, store = {"agent_name": "Aria"}, Store(tmp_path / "a.db")
    ind.install(cfg, store, "saas", accounts=ALL, tools=_tools())
    made = ind.install(cfg, store, "ecommerce", "Lumen Shop", accounts=ALL, tools=_tools())
    assert made["renamed"] == []            # no two packs share a person's name
    # an ask from the card is addressed to a real department of the open company
    for ask in ind.PACKS["ecommerce"]["asks"]:
        hit = company.parse_department(cfg, store, ask)
        assert hit, ask
    # a person's name that two packs share would be renamed, never joined
    ind.PACKS["ecommerce"]["departments"][0]["people"].append(
        ind._p("tech-lead", "Borrowed", "You help.", ["read_file"]))
    try:
        pv = ind.preview(cfg, store, "ecommerce", "Another Shop", accounts=ALL, tools=_tools())
        hit = [r for r in pv["renamed"] if r["from"] == "tech-lead"]
        assert hit and hit[0]["to"].startswith("tech-lead-another")
        assert all(x["name"] != "tech-lead" for d in pv["departments"] for x in d["people"])
    finally:
        ind.PACKS["ecommerce"]["departments"][0]["people"].pop()


def test_an_unknown_pack_is_refused_in_words(tmp_path):
    cfg, store = {"agent_name": "Aria"}, Store(tmp_path / "a.db")
    with pytest.raises(ValueError, match="no industry pack called 'bakery'"):
        ind.preview(cfg, store, "bakery")


def test_the_lead_can_start_a_company_from_a_pack_and_it_asks_first(tmp_path):
    from agentos import tools
    schema = next(t for t in tools.TOOL_SCHEMAS if t["name"] == "new_company")
    assert schema["parameters"]["properties"]["industry"]["enum"] == list(ind.ORDER)
    assert "new_company" in tools.ALWAYS_ASK
    cfg, store = {"agent_name": "Aria"}, Store(tmp_path / "a.db")
    tb = tools.Toolbox(cfg, store)
    out = asyncio.run(tb.new_company("Corner Bistro", objective="Open a second site by summer", industry="restaurant"))
    assert out.startswith("[started] Corner Bistro") and "switched off" in out
    assert cfg["company"]["name"] == "Corner Bistro"
    assert cfg["company"]["objective"] == "Open a second site by summer", "the person's objective wins"
    assert {"head-chef", "host", "bookkeeper"} <= {s["name"] for s in store.list_subagents()}
    bad = asyncio.run(tb.new_company("X", industry="bakery"))
    assert bad.startswith("[error]")


def test_from_the_desktop_list_preview_and_add():
    from fastapi.testclient import TestClient

    from agentos import server as servermod
    with TestClient(servermod.app) as c:
        cfg, st = servermod.state["cfg"], servermod.state["store"]
        kept = {k: copy.deepcopy(cfg.get(k)) for k in ("company", "office", "companies", "spaces")}
        agents_before = {s["name"] for s in st.list_subagents()}
        flows_before = {fl["name"] for fl in st.list_flows()}
        try:
            for k in ("company", "office", "companies"):
                cfg.pop(k, None)
            lst = c.get("/api/companies/industries").json()
            assert [p["id"] for p in lst["packs"]] == list(ind.ORDER) and lst["licence"] == "MIT"
            assert all(d["hex"].startswith("#") for p in lst["packs"] for d in p["departments"])
            pv = c.post("/api/companies/industries/agency/preview", json={"name": "Field & Co"}).json()
            assert pv["ok"] and pv["preview"]["company"]["name"] == "Field & Co"
            assert cfg.get("company") in (None, {}), "a preview writes nothing"
            bad = c.post("/api/companies/industries/bakery/preview", json={})
            assert bad.status_code == 400 and "no industry pack" in bad.json()["error"]
            r = c.post("/api/companies/industries/agency", json={"name": "Field & Co"}).json()
            assert r["ok"] and r["company"]["name"] == "Field & Co" and r["asks"]
            assert cfg["company"]["name"] == "Field & Co"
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


def test_from_a_terminal_with_the_server_down(tmp_path):
    env = {**os.environ, "AGENTOS_HOME": str(tmp_path / "home"), "AGENTOS_VAULT_KEYRING": "0",
           "AGENTOS_PORT": "8996"}
    run = lambda *a: subprocess.run([sys.executable, "-m", "agentos", "company", *a], cwd=ROOT, env=env,  # noqa: E731
                                    capture_output=True, text=True, timeout=120)
    out = run("industries")
    assert out.returncode == 0 and all(pid in out.stdout for pid in ind.ORDER)
    out = run("industry", "manufacturing", "Ironleaf", "--yes")
    assert out.returncode == 0, out.stderr
    assert "What it does for you" in out.stdout and "Production plan" in out.stdout
    assert "✓ Ironleaf is open" in out.stdout
    out = run("industry", "bakery", "--yes")
    assert out.returncode == 1 and "no industry pack" in out.stdout


def test_the_gallery_is_one_painter_in_three_places():
    js = (SRC / "js" / "24z-industries.js").read_text()
    for host, f in (("set", "11k-companies.js"), ("office", "24g-company.js"), ("ob", "14b-onboarding.js")):
        assert f'data-ind-host="{host}"' in (SRC / "js" / f).read_text(), f
    # the box is found again after the add, never the one captured before the await
    add = js.split("async function industryAdd", 1)[1].split("\nfunction ", 1)[0]
    assert "industryBox(host)" in add.split("await apiJSON", 1)[1]
    # a suggested question is put in Chat for the person to send, never sent for them
    tryit = js.split("function industryTry", 1)[1]
    assert "fetch(" not in tryit and "/api/chat" not in tryit
    assert "innerHTML" not in js.split("function industryTry", 1)[1]


def test_every_pack_has_a_drawn_icon_and_no_emoji():
    """The cards draw each trade from the shell's own stroke icon set, on a tile in the pack's
    colour. An emoji renders in whatever font the platform has, which is what read as amateur."""
    icons = (Path(__file__).resolve().parents[1] / "agentos/ui/src/js/00d-icons.js").read_text()
    for c in ind.catalogue():
        assert f"  ind_{c['id']}:'" in icons, c["id"]
        assert c["tint"].startswith("#") and c["icon"] == c["id"]
    assert all(ord(ch) < 0x2000 for ch in ind.text_list()), "the terminal list carries no emoji"
