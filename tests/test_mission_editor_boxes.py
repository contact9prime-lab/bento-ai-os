"""A mission's Edit form sets what before only a recipe or a mission file could: the sites it
works on in the signed-in browser, the recordings it may replay, the tools its orchestrator
uses itself and a daily run limit.

Asked for after "the mission has to have its own executors, where are those?" and "attach my
Suno recording to suno-song-maker": the Edit form had no box for any of them.
"""
import os
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))
os.environ.setdefault("AGENTOS_HOME", tempfile.mkdtemp(prefix="agentos-test-home-"))
os.environ.setdefault("AGENTOS_VAULT_KEYRING", "0")

from agentos import flows                                            # noqa: E402
from agentos.memory import Store                                     # noqa: E402

ROOT = Path(__file__).parent.parent
JS = (ROOT / "agentos" / "ui" / "src" / "js" / "13-fabric.js").read_text()


def test_the_form_has_the_four_boxes_and_sends_them():
    for box in ("flw-sites", "flw-recs", "flw-own", "flw-runs"):
        assert f'id="{box}"' in JS, box
    collect = JS[JS.index("function flwCollect()"):JS.index("function flwCollect()") + 3000]
    for key in ("permissions.sites", "permissions.recordings", "permissions.own"):
        assert key in collect, key
    assert "fetch('/api/recordings')" in JS, "the recordings it can name are listed"


def test_site_lines_read_as_the_server_cleans_them():
    # the page's words: a bare site acts and asks before posting; "read" reads; "auto" posts on its own
    assert 'how!==\'read\'' in JS and "how==='auto'?'auto':'ask'" in JS
    got = flows.clean_sites([{"site": "suno.com", "act": True, "publish": "ask"},
                             {"site": "https://www.news.example/x", "act": False, "publish": "auto"},
                             {"site": "shop.example", "act": True, "publish": "auto"}])
    assert got == [{"site": "suno.com", "act": True, "publish": "ask"},
                   {"site": "news.example", "act": False, "publish": "ask"},
                   {"site": "shop.example", "act": True, "publish": "auto"}]


def test_a_saved_mission_keeps_its_sites_tools_and_limit_and_grants_from_them(tmp_path):
    store = Store(tmp_path / "t.db")
    store.save_subagent({"name": "producer", "soul": "makes songs", "tools": ["browser_open", "browser_click"]})
    body = {"name": "song-maker", "mission": "make a song a day", "roster": [{"subagent": "producer"}],
            "permissions": {"memory": "read-space",
                            "sites": [{"site": "suno.com", "act": True, "publish": "ask"}],
                            "own": {"tools": ["run_python", "notify"], "runs_per_day": 3}},
            "triggers": [], "sinks": [{"kind": "origin"}], "enabled": 0}
    flow, _ = flows.save(store, body)
    p = flow["permissions"]
    assert p["sites"] == [{"site": "suno.com", "act": True, "publish": "ask"}]
    assert p["own"] == {"tools": ["run_python", "notify"], "runs_per_day": 3}
    words = " ".join(str(g) for g in flows.declared_grants(flow))
    assert "site:suno.com" in words, "the consent names the site"
    assert "browser.commit" not in words, "asks before posting unless the mission says auto"


def test_a_recording_nobody_kept_is_refused_at_save(tmp_path):
    store = Store(tmp_path / "t.db")
    body = {"name": "song-maker", "mission": "m", "roster": [],
            "permissions": {"memory": "read-space", "recordings": [{"name": "Make a Suno song"}],
                            "own": {"tools": ["notify"]}},
            "triggers": [], "sinks": [{"kind": "origin"}], "enabled": 0}
    try:
        flows.save(store, body)
        raise AssertionError("saved a recording that isn't kept")
    except ValueError as e:
        assert "no recording called 'Make a Suno song'" in str(e)
