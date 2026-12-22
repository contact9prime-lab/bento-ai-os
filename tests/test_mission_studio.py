"""A mission opened as App Studio opens an app: its flow part by part, every permission sitting
with the part that holds it, and a few sentences that say what the whole thing does.

Asked for as "the mission doesn't have the layout that shows the executors for the mission like
in App Studio … so the mission can also have the permissions, the execution and what it does. So
it's clear: today it is very vague in terms of the flow". The page is 14d-missionstudio.js; the
data is missionview.detail (also `bento job show`).
"""
import os
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))
os.environ.setdefault("AGENTOS_HOME", tempfile.mkdtemp(prefix="agentos-test-home-"))

from agentos import jobs, missionview                       # noqa: E402
from agentos.memory import Store                             # noqa: E402

ROOT = Path(__file__).parent.parent
UI = ROOT / "agentos" / "ui" / "src"
STUDIO = (UI / "js" / "14d-missionstudio.js").read_text()
KIT = (UI / "css" / "52-kit.css").read_text()


def _mission(tmp_path):
    cfg = {"agent_name": "Bento", "workspace": str(tmp_path), "providers": {}, "default_model": ""}
    store = Store(tmp_path / "m.db")
    out = jobs.install(cfg, store, "page-watch", {"url": "https://example.com", "deliver": "report"})
    return cfg, store, out["flow"]["name"]


def test_every_permission_sits_with_the_part_that_holds_it(tmp_path):
    cfg, store, name = _mission(tmp_path)
    d = missionview.detail(store, cfg, name)
    keys = {g["key"]: g for g in d["grants"]}
    master = set(d["master"]["grants"])
    agent = set(d["roster"][0]["grants"])
    # each key is held by exactly one part, and together they are the whole list
    assert master.isdisjoint(agent) and master | agent == set(keys)
    # the orchestrator holds its hand-over to the watcher; the watcher holds its own tools
    assert any(keys[k]["action"] == "agent.invoke" for k in master)
    assert all(keys[k]["who"] == "subagent:watcher" for k in agent) and agent


def test_the_summary_says_the_whole_flow_from_the_same_record(tmp_path):
    cfg, store, name = _mission(tmp_path)
    d = missionview.detail(store, cfg, name)
    s = d["summary"]
    assert s.startswith("It starts every 60 minutes.")
    assert "hands work to watcher" in s
    allow = [g for g in d["grants"] if g.get("effect") != "deny"]
    assert f"It may use {len(allow)} permission" in s and "asks you about anything else" in s
    assert s.endswith("Its result: left in Reports.")
    # a switched-off mission says so, and a part turned off is counted as off
    off = missionview.summary(name, d["starts"], d["roster"], [{**allow[0], "on": False}] + allow[1:],
                              d["delivers"], False)
    assert "It is switched off" in off and "(1 turned off)" in off
    # with nobody on the team the orchestrator does the work itself
    assert "does the work itself" in missionview.summary(name, d["starts"], [], [], d["delivers"], True)
    # and the terminal reads the same sentences
    assert s in missionview.text(d)


def test_permissions_and_refusals_are_said_in_words():
    from agentos.missionview import grant_words
    assert grant_words({"action": "net.fetch", "resource": "net:https://example.com/pricing*",
                        "principal_kind": "subagent", "principal_id": "watcher"}, "m") == \
        "@watcher: fetch pages from example.com/pricing"
    assert "the mission itself: write files in /srv/out" == grant_words(
        {"action": "fs.write", "resource": "fs:/srv/out", "principal_kind": "flow"}, "m")


def test_the_studio_is_one_place_with_a_flow_an_executor_and_runs():
    for part in ("'starts'", "'told'", "'master'", "'own'", "'delivers'", "'agent:'+m.name"):
        assert part in STUDIO, part
    for tab in ("{id:'flow',label:'What it does'}", "{id:'exec',label:'Executor'}", "{id:'runs',label:'Runs'}"):
        assert tab in STUDIO, tab
    # the executor groups permissions by who holds them, from the parts' own keys
    ex = STUDIO[STUDIO.index("function msExecutor("):STUDIO.index("function msAddBox(")]
    assert "(d.master||{}).grants" in ex and "m.grants" in ex
    # runs are the History rows for this mission, and can be downloaded
    assert "/api/missions/history?mission=" in STUDIO and "jobHistDoors(r)" in STUDIO
    assert "(x.runs||[])" in STUDIO          # runlog.history answers {"runs": …}
    # its switch, Run now, Edit and the X-ray are the ones the list already uses
    for fn in ("enableFlow(d.name", "jobRunNow(d.name)", "jobEdit(d.name)", "stageXray({mission:d.name}"):
        assert fn in STUDIO, fn


def test_the_studio_keeps_the_page_rules():
    # state is var (14a calls in before this file has run) and no top-level let/const
    for line in STUDIO.splitlines():
        assert not line.startswith(("let ", "const ")), line
    assert "var MSTUDIO=" in STUDIO
    # drawn from the kit alone: other missions beside it only where there's room, and the part you
    # tap opens over the page where there's no column for it
    assert "@container k (max-width:1180px)" in KIT and "kSide(JOBS.installed" in STUDIO
    assert "function msBeside(" in STUDIO and "msSheet(d)" in STUDIO
    # a switch keeps the page where it was and the sheet open
    assert "replaceChildren(...kids.body)" in STUDIO


def test_what_only_the_old_edit_tab_had_is_on_the_missions_page():
    """Edit listed the same missions a second time. Its run with something to work on, the web
    address that starts one, what the AI assumed in a draft, and deleting are here now."""
    for words in ("Something for this run (optional)", "Copy the address", "It assumed: ", "Delete this mission",
                  "Discard this draft"):
        assert words in STUDIO, words
    srv = (ROOT / "agentos/server.py").read_text()
    assert 'd["hook"] = flowsmod.hook_url(' in srv
    fab = (UI / "js" / "13-fabric.js").read_text()
    for gone in ("function renderFabric(", "function flowDetail(", "function renderFabRuns("):
        assert gone not in fab, gone
