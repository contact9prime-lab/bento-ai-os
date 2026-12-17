"""The Missions tab is the one list of every flow: a recipe's mission, a company's desk and
one written by hand, each with its kind and its company. Asked as "how is this different from
Edit": Edit listed every flow and Missions only the recipes."""
from pathlib import Path

from agentos import fabric as fabricmod, flows as flowsmod, jobs
from agentos.memory import Store

UI = Path(__file__).resolve().parents[1] / "agentos" / "ui" / "src" / "js"
CFG: dict = {}


def _store(tmp_path):
    s = Store(tmp_path / "a.db")
    fabricmod.seed_builtins({}, s)
    return s


def test_every_flow_is_listed_with_its_kind_and_company(tmp_path):
    store = _store(tmp_path)
    flowsmod.save(store, {"name": "by-hand", "mission": "x", "roster": ["researcher"], "permissions": {}})
    flowsmod.save(store, {"name": "sales-desk", "mission": "sales work", "roster": ["researcher"],
                          "permissions": {}})
    jobs.install(CFG, store, "morning-brief", {"topics": "rust"})
    cfg = {**CFG, "company": {"id": "c1", "name": "Acme"},
           "office": {"departments": [{"name": "Sales", "desk": "sales-desk", "members": []}]}}
    rows = {r["name"]: r for r in jobs.installed(store, every=True, cfg=cfg)}
    assert rows["by-hand"]["kind"] == "flow" and rows["by-hand"]["company"] == ""
    assert rows["sales-desk"]["kind"] == "desk" and rows["sales-desk"]["company"] == "Acme"
    assert rows["sales-desk"]["company_open"] is True
    brief = next(r for r in rows.values() if r["recipe"] == "morning-brief")
    assert brief["kind"] == "mission"
    # the summary counts what the list shows
    assert jobs.summary(store, every=True)["missions"] == 3
    # and the recipe-only answer is unchanged for `bento job list`
    assert [r["recipe"] for r in jobs.installed(store)] == ["morning-brief"]


def test_the_page_groups_by_company_and_edit_loads_the_mission_first():
    js = (UI / "14a-jobs.js").read_text()
    assert "const rows=jobGroups(JOBS.installed)" in js
    body = js[js.index("async function jobEdit"):]
    body = body[:body.index("\n}")]
    assert "apiJSON('/api/flows')" in body and "openFLW(name)" in body
    fab = (UI / "13-fabric.js").read_text()
    assert "['Missions','Agents','Runs']" in fab and "['Flows','Agents','Runs']" not in fab
