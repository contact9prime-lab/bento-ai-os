"""Flows have a place of their own in Missions (Missions · Flows · History · Edit · Shortcuts).

Reported with a screenshot as "why is flow at the bottom of the mission?": the Flows section
(fixed steps a mission can play) was appended under the list of missions and the scheduled
agent, so it read as an afterthought. It is its own tab now, and each flow says which missions
play it, with a door to each one.
"""
import os
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))
os.environ.setdefault("AGENTOS_HOME", tempfile.mkdtemp(prefix="agentos-test-home-"))

ROOT = Path(__file__).resolve().parents[1]
JS = ROOT / "agentos/ui/src/js"


def test_flows_is_a_tab_and_not_under_the_list():
    jobs = (JS / "14a-jobs.js").read_text()
    assert "['Missions','Flows','History','Edit','Shortcuts']" in jobs
    assert "flows:'Steps that run the same way every time" in jobs
    lst = jobs[jobs.index("const rows=jobGroups(JOBS.installed);"):jobs.index("function jobNewView(")]
    assert "job-flows" not in lst and "jobFlows(" not in lst, "the list of missions no longer ends on Flows"


def test_the_flows_tab_says_what_a_flow_is_once():
    rec = (JS / "04h-recordings.js").read_text()
    fn = rec[rec.index("async function jobFlows(box)"):]
    fn = fn[:fn.index("\n}\n")]
    assert "Steps that run the same way" not in fn, "the tab's line says it; the section does not repeat it"
    assert "＋ New flow" in fn


def test_a_flow_says_which_missions_play_it(tmp_path, monkeypatch):
    from fastapi.testclient import TestClient
    from agentos import server
    from agentos import recordings as recs
    home = tmp_path / "rh"
    home.mkdir()
    monkeypatch.setattr(server, "_rec_home", lambda: home)
    r, _, why = recs.save(home, {"name": "Check prices", "steps": [{"kind": "key", "key": "Tab"}]})
    assert r, why
    with TestClient(server.app) as c:
        store = server.state["store"]
        store.save_flow({"name": "price-watch-t", "mission": "x", "roster": [],
                         "permissions": {"recordings": [{"id": r["id"], "name": r["name"]}]}, "sinks": [],
                         "enabled": 0})
        try:
            got = c.get("/api/recordings").json()["recordings"]
            row = next(x for x in got if x["id"] == r["id"])
            assert row["missions"] == ["price-watch-t"]
        finally:
            store.delete_flow("price-watch-t")
    rec = (JS / "04h-recordings.js").read_text()
    assert "Played by " in rec and "jobStudio(m)" in rec


def test_the_launchers_find_the_flows_tab():
    places = (JS / "05b-places.js").read_text()
    assert "['Flows','jobs','Missions → Flows'" in places and "placeMissions('flows')" in places
