"""What a mission names opens from where it is named, and a switched-off mission says so.

Asked with a screenshot of the Mission Studio as "I should be able to click things from here like
flows, mission or app or agent". The same screenshot showed a run whose app calls were refused 8
times with "add India Stock Picks to the apps it may call", for a mission that listed that app and
was switched off: a mission that is off holds none of its permissions, and the refusal gave the
wrong fix.
"""
import os
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))
os.environ.setdefault("AGENTOS_HOME", tempfile.mkdtemp(prefix="agentos-test-home-"))

from agentos import flows, missionview                         # noqa: E402
from agentos.memory import Store                               # noqa: E402
from agentos.policy import PDP, Principal                      # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
JS = ROOT / "agentos/ui/src/js"


def _world(tmp_path):
    c = {"agent_name": "Aria", "autonomy": "balanced", "workspace": str(tmp_path), "providers": {}}
    store = Store(tmp_path / "t.db")
    store.save_subagent({"name": "analyst", "soul": "You read numbers.", "tools": ["recall"]})
    return c, store


def test_each_permission_names_what_it_opens(tmp_path):
    _, store = _world(tmp_path)
    aid = store.save_app("India Stock Picks", "📈", "picks", "<html></html>")
    flows.save(store, {"name": "m1", "mission": "x", "roster": ["analyst"],
                       "permissions": {"apps": ["India Stock Picks"]}, "sinks": []})
    d = missionview.detail(store, {}, "m1")
    links = {g["link"]["kind"]: g["link"] for g in d["grants"] if g.get("link")}
    assert links["agent"] == {"kind": "agent", "name": "analyst", "label": "@analyst"}
    assert links["app"]["id"] == (aid if isinstance(aid, str) else aid["id"]) and links["app"]["label"] == "India Stock Picks"
    # the label is in the words, so the page can make just that part the link
    for g in d["grants"]:
        if g.get("link"):
            assert g["link"]["label"] in g["say"], (g["say"], g["link"])
    # a thing that is gone gets no door
    store.delete_subagent(store.get_subagent("analyst")["id"])
    d = missionview.detail(store, {}, "m1")
    assert not any((g.get("link") or {}).get("kind") == "agent" for g in d["grants"])


def test_a_switched_off_mission_is_told_so_not_to_add_an_app_it_lists(tmp_path):
    c, store = _world(tmp_path)
    flows.save(store, {"name": "m1", "mission": "x", "roster": ["analyst"],
                       "permissions": {"apps": ["India Stock Picks"]}, "sinks": [], "enabled": 0})

    def dec(who, app="India Stock Picks"):
        return PDP(c, store).decide_tool(who, "ask_app", {"app": app}, "risky", autonomy="balanced",
                                         surface="task", flow="m1", audit=False)
    off = dec(Principal("flow", "m1"))
    assert off.rule == "flow-off" and "switched off" in off.reason and "add" not in off.reason.split("off")[0]
    assert dec(Principal("subagent", "analyst")).rule == "flow-off"
    # an app it does not list is still "add it"
    assert dec(Principal("flow", "m1"), "Other").rule == "app-undeclared"
    flows.set_enabled(store, "m1", True)
    assert dec(Principal("flow", "m1")).effect == "allow"
    # turned off in its executor: said as that
    key = next(g for g in flows.declared_grants(store.get_flow("m1"))
               if g["principal_kind"] == "flow" and g["action"] == "app.call")
    f = store.get_flow("m1")
    flows.save(store, {**f, "permissions": {**f["permissions"], "off": [flows.grant_key(key)]}})
    d = dec(Principal("flow", "m1"))
    assert d.rule == "turned-off" and "turned off in this mission's executor" in d.reason


def test_the_studio_makes_names_doors_with_text_nodes():
    js = (JS / "14d-missionstudio.js").read_text()
    for kind in ("agent", "app", "mission", "flow"):
        assert f"l.kind==='{kind}'" in js
    assert "agentEdit(l.name)" in js and "openApp('ua_'+l.id)" in js and "jobStudio(l.name)" in js
    assert "x.link?msLinked(said,x.link)" in js, "a permission's row links what it names"
    assert "Open @'+m.name" in js, "the agent's inspector opens the agent"
    assert js.count("innerHTML") == 3, "still only the faces and the app's own tab bar"


def test_run_now_on_a_switched_off_mission_offers_to_turn_it_on():
    js = (JS / "14a-jobs.js").read_text()
    fn = js[js.index("async function jobRunNow(name)"):]
    fn = fn[:fn.index("\n}\n")]
    assert "is switched off" in fn and "Turn it on and run" in fn and "enableFlow(name,true)" in fn
