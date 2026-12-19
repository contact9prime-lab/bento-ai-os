"""A mission taken apart: how it starts, what it is told, who works on it, what it may reach,
where it delivers, and what its last run did.

Asked for as "the mission shows what is being executed, but I don't get the details, like
what the flow of the mission is, what are the things inside it". One function
(missionview.detail) for the Details panel, the route and `bento job show`.
"""
import os
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))
os.environ.setdefault("AGENTOS_HOME", tempfile.mkdtemp(prefix="agentos-test-home-"))

from agentos import jobs, missionview                       # noqa: E402
from agentos.memory import Store                             # noqa: E402

UI = Path(__file__).parent.parent / "agentos" / "ui" / "src" / "js"


def _mission(tmp_path):
    cfg = {"agent_name": "Bento", "workspace": str(tmp_path), "providers": {}, "default_model": ""}
    store = Store(tmp_path / "m.db")
    out = jobs.install(cfg, store, "page-watch", {"url": "https://example.com", "deliver": "report"})
    return cfg, store, out["flow"]["name"]


def test_a_mission_is_told_in_the_order_it_happens(tmp_path):
    cfg, store, name = _mission(tmp_path)
    d = missionview.detail(store, cfg, name)
    assert d["starts"][0]["words"] == "every 60 minutes" and d["starts"][0]["armed"]
    assert "https://example.com" in d["told"]
    assert [m["name"] for m in d["roster"]] == ["watcher"]
    assert "fetch_url" in d["tools"] and d["net"] == ["https://example.com"]
    assert d["delivers"][0]["words"] == "left in Reports"
    # the permissions are the ones the save writes, read from the same computation
    assert any(g["action"] == "agent.invoke" and g["resource"] == "agent:subagent/watcher"
               for g in d["grants"])
    assert d["last"] is None
    assert missionview.detail(store, cfg, "nothing-by-this-name") is None


def test_its_last_run_is_who_did_what_in_order(tmp_path):
    cfg, store, name = _mission(tmp_path)
    rid = store.fabric_run_start("flow", name, "go", flow=name)
    store.fabric_event(rid, "node_add", {"node_id": "d1", "agent": "watcher", "task": "Fetch the page"})
    child = store.fabric_run_start("delegate", "watcher", "Fetch the page", parent_run=rid, flow=name)
    store.fabric_event(child, "step", {"tool": "fetch_url", "status": "start", "detail": "example.com"})
    store.fabric_event(rid, "approval", {"state": "asked", "tool": "save_report", "reason": "writes a report"})
    store.fabric_event(rid, "approval", {"state": "allowed", "tool": "save_report"})
    store.fabric_event(rid, "artifact", {"agent": "watcher", "status": "ok", "bytes": 120,
                                         "preview": "No change since last time."})
    store.fabric_event(rid, "flow_end", {"status": "ok", "preview": "no change"})
    store.fabric_run_finish(rid, "ok", output="no change")
    last = missionview.detail(store, cfg, name)["last"]
    words = [s["text"] for s in last["steps"]]
    assert words[0] == "hands “Fetch the page” to watcher"
    assert "uses fetch_url: example.com" in words
    assert any(w.startswith("asks you before save_report") for w in words)
    assert "you allowed it" in words
    assert any("No change since last time." in w for w in words)
    assert words[-1].startswith("finished: ok")
    # a specialist's own step is named for the specialist
    assert next(s for s in last["steps"] if s["text"].startswith("uses"))["who"] == "watcher"


def test_the_terminal_says_the_same(tmp_path):
    cfg, store, name = _mission(tmp_path)
    t = missionview.text(missionview.detail(store, cfg, name))
    for line in ("1. Starts", "2. What it is told", "3. Who works on it", "4. Its executor",
                 "5. Delivers: left in Reports", "6. Last run: none yet"):
        assert line in t


def test_the_page_opens_it_and_says_what_each_tab_is():
    js = (UI / "14a-jobs.js").read_text()
    st = (UI / "14d-missionstudio.js").read_text()
    # Open on a mission row opens the Mission Studio, which reads the detail route
    assert "onclick=\"jobStudio(" in js and "if(JOBS.view==='studio')return msRender(body)" in js
    assert "'/api/missions/'+encodeURIComponent(name)+'/detail'" in st
    for fn in ("function msFlow(", "function msExecutor(", "function msRunsPane(", "function msInspector("):
        assert fn in st, fn
    # text nodes only: the one innerHTML is a face (avatarImg) and the app's own tab bar
    assert "innerHTML" not in st.replace("s.innerHTML=avatarImg(", "").replace("tabs.innerHTML=jobTabs()", "")
    for tab in ("run", "history", "build", "routines"):
        assert f"{tab}:" in js[js.index("var JOB_TAB_WORDS="):js.index("function jobTabs(")]
    srv = (Path(__file__).parent.parent / "agentos" / "server.py").read_text()
    assert '@app.get("/api/missions/{name}/detail")' in srv
