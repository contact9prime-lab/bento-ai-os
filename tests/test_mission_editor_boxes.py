"""A mission's executor is laid out as an app's and an agent's are: each permission in words with
its switch and what the ledger says it was used for, and its sites, recordings, own tools and run
limit are added and taken out there, not in the Edit form.

Asked for after "the mission has to have its own executors, where are those?", "attach my Suno
recording to suno-song-maker" and then "the executors of the mission should be the same way as
the app and agents, with the permission list and what has been permitted to execute. It's too
crowded in the mission for now."
"""
import os
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))
os.environ.setdefault("AGENTOS_HOME", tempfile.mkdtemp(prefix="agentos-test-home-"))
os.environ.setdefault("AGENTOS_VAULT_KEYRING", "0")

from agentos import flows, missionview                              # noqa: E402
from agentos.memory import Store                                     # noqa: E402

ROOT = Path(__file__).parent.parent
EDIT = (ROOT / "agentos" / "ui" / "src" / "js" / "13-fabric.js").read_text()
JOBS = (ROOT / "agentos" / "ui" / "src" / "js" / "14a-jobs.js").read_text()
STUDIO = (ROOT / "agentos" / "ui" / "src" / "js" / "14d-missionstudio.js").read_text()


def _mission(tmp_path, **perms):
    store = Store(tmp_path / "t.db")
    store.save_subagent({"name": "producer", "soul": "makes songs", "tools": ["browser_open", "browser_click"]})
    body = {"name": "song-maker", "mission": "make a song a day", "roster": [{"subagent": "producer"}],
            "permissions": {"memory": "read-space", **perms},
            "triggers": [], "sinks": [{"kind": "origin"}], "enabled": 0}
    flows.save(store, body)
    return store


def test_the_edit_form_stays_short_and_points_to_the_executor():
    for box in ("flw-sites", "flw-recs", "flw-own", "flw-runs"):
        assert f'id="{box}"' not in EDIT, f"{box} is the executor's, not the form's"
    assert "Missions → Open → Executor" in EDIT
    collect = EDIT[EDIT.index("function flwCollect()"):EDIT.index("function flwCollect()") + 2500]
    assert "permissions.sites" not in collect, "saving the form never touches what the executor holds"


def test_the_executor_panel_lists_uses_and_adds():
    # the Mission Studio's Executor tab (14d): each permission with what it was used for and its
    # switch, what was refused, and the box that adds sites, recordings, tools and a run limit
    ex = STUDIO[STUDIO.index("function msExecutor("):STUDIO.index("async function msExecParts(")]
    row = STUDIO[STUDIO.index("function msGrantRow("):STUDIO.index("function msGrantList(")]
    for needle in ("Refused, not in its executor", "Sites it works on", "Recordings it may replay",
                   "Tools it uses itself", "Runs a day at most"):
        assert needle in STUDIO, needle
    assert "msAddBox(d)" in ex
    assert "'Used '+" in row and "Not used yet" in row and "msExecSet(d.name,x.key" in row
    assert "/executor/parts" in STUDIO and "async function msExecParts" in STUDIO
    srv = (ROOT / "agentos" / "server.py").read_text()
    assert '@app.put("/api/missions/{name}/executor/parts")' in srv and "flowsmod.set_parts" in srv


def test_set_parts_changes_only_what_it_is_given_and_the_grants_follow(tmp_path):
    store = _mission(tmp_path, own={"tools": ["notify"], "runs_per_day": 0})
    flow, _ = flows.set_parts(store, "song-maker", {"sites": [{"site": "https://www.suno.com/create", "mode": "ask"},
                                                            {"site": "news.example", "mode": "read"},
                                                            {"site": "shop.example", "mode": "auto"}]})
    p = flow["permissions"]
    assert p["sites"] == [{"site": "suno.com", "act": True, "publish": "ask"},
                          {"site": "news.example", "act": False, "publish": "ask"},
                          {"site": "shop.example", "act": True, "publish": "auto"}]
    assert p["own"] == {"tools": ["notify"], "runs_per_day": 0}, "untouched"
    flow, _ = flows.set_parts(store, "song-maker", {"runs_per_day": 2, "tools": ["notify", "run_python"]})
    assert flow["permissions"]["own"] == {"tools": ["notify", "run_python"], "runs_per_day": 2}
    assert len(flow["permissions"]["sites"]) == 3, "untouched"
    words = " ".join(f"{g['action']} {g['resource']}" for g in flows.declared_grants(flow))
    assert "browser.act site:suno.com" in words and "browser.commit site:shop.example" in words
    assert "browser.commit site:suno.com" not in words, "asks before posting unless auto"
    flow, _ = flows.set_parts(store, "song-maker", {"sites": []})
    assert "sites" not in flow["permissions"], "taking the last one out leaves none"


def test_a_recording_nobody_kept_is_refused(tmp_path):
    store = _mission(tmp_path)
    try:
        flows.set_parts(store, "song-maker", {"recordings": ["Make a Suno song"]})
        raise AssertionError("saved a recording that isn't kept")
    except ValueError as e:
        assert "no recording called 'Make a Suno song'" in str(e)


def test_what_each_permission_was_used_for_comes_from_the_ledger(tmp_path):
    store = _mission(tmp_path, sites=[{"site": "suno.com", "act": True, "publish": "ask"}])
    run = store.fabric_run_start("flow", "song-maker", "go", flow="song-maker")
    child = store.fabric_run_start("delegate", "producer", "make it", parent_run=run)
    for _ in range(3):
        store.audit_add(principal_kind="subagent", principal_id="producer", action="browser.act",
                        resource="site:suno.com", effect="allow", run_id=child)
    store.audit_add(principal_kind="subagent", principal_id="producer", action="browser.act",
                    resource="site:other.example", effect="deny", run_id=child)
    store.audit_add(principal_kind="subagent", principal_id="producer", action="browser.act",
                    resource="site:suno.com", effect="allow", run_id="someone-elses-run")
    d = missionview.detail(store, {}, "song-maker")
    key = next(g["key"] for g in d["grants"] if g["action"] == "browser.act" and g["resource"] == "site:suno.com")
    assert d["usage"]["by_key"][key]["used"] == 3, "only this mission's runs count"
    assert d["usage"]["by_key"][key]["last"] > 0
    assert d["usage"]["refused"] and d["usage"]["refused"][0]["resource"] == "site:other.example"
    assert d["parts"]["sites"] == [{"site": "suno.com", "mode": "ask"}]


def test_each_permission_is_said_in_words_and_once(tmp_path):
    store = _mission(tmp_path, sites=[{"site": "suno.com", "act": True, "publish": "ask"},
                                      {"site": "shop.example", "act": True, "publish": "auto"}])
    d = missionview.detail(store, {}, "song-maker")
    says = [g["say"] for g in d["grants"]]
    assert "@producer: read suno.com in your browser" in says
    assert "@producer: click and type on suno.com" in says
    assert "@producer: post, send or pay on shop.example without asking" in says
    keys = [(g["who"], g["action"], g["resource"], g["effect"]) for g in d["grants"]]
    assert len(keys) == len(set(keys)), "one grant, one row"
    assert not any("browser." in s for s in says), "no rule text where words go"
