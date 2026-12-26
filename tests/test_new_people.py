"""What tripped people sitting at a fresh Bento for the first time (packaging/dev/new-people/seat.py), so it can't
come back: each test names what somebody saw."""
import json
import re
import shutil
import subprocess
import time
from pathlib import Path

import pytest

from agentos import nextup, selfcheck
from agentos.memory import Store

ROOT = Path(__file__).resolve().parent.parent
JS = ROOT / "agentos/ui/src/js"
CSS = ROOT / "agentos/ui/src/css"


def js(name):
    return (JS / name).read_text(encoding="utf-8")


def fn(src, name):
    i = src.index(f"function {name}(")
    return src[i:src.index("\n}", i) + 2]


def node(code):
    exe = shutil.which("node")
    if not exe:
        pytest.skip("no node")
    return json.loads(subprocess.run([exe, "-e", code], capture_output=True, text=True, check=True, timeout=30).stdout)


def test_a_step_you_refused_is_not_a_failure():
    """A red box marked failed, holding instructions meant for the agent, after pressing Deny."""
    code = fn(js("09-websocket.js"), "toolNotRun") + """
console.log(JSON.stringify([
 toolNotRun({ok:false,output:'[denied] The user said no to this step. Do not try it another way.'}),
 toolNotRun({ok:false,output:'[not run] It needs a sandbox.'}), toolNotRun({ok:false,output:'boom'}), toolNotRun({ok:true,output:'x'})]))"""
    no, held, broke, fine = node(code)
    assert no["st"] == "you said no" and "another way" not in no["out"]
    assert held == {"st": "not run", "out": "It needs a sandbox."}
    assert broke is None and fine is None
    assert "toolNotRun(ev)" in js("04a-copilot.js"), "an agent panel says it the same way"


def test_a_sentence_goes_to_bento_before_seven_settings():
    code = fn(js("28a-omnibar.js"), "omniTalks") + """
console.log(JSON.stringify(['what should I cook','plan my week with the kids','settings','app studio','ready?'].map(omniTalks)))"""
    assert node(code) == [True, True, False, False, True]


def test_a_new_browser_with_a_goal_lands_on_the_goal():
    """The first screen after planning a goal was an island with a bright Play button."""
    src = js("01b-immersive.js")
    code = """var IMMERSIVE={chosen:false,scene:'island'};var immersiveSceneKey=()=>'',deviceHub=()=>false,zeroScreen=()=>false,G=true;var goalDesk=()=>G;
""" + fn(src, "immersiveSceneOf") + """
const a=[1,2,3].map(immersiveSceneOf);IMMERSIVE.chosen=true;const b=[1,2].map(immersiveSceneOf);G=false;IMMERSIVE.chosen=false;
console.log(JSON.stringify([a,b,[1,2].map(immersiveSceneOf)]))"""
    fresh, chose, none = node(code)
    assert fresh == ["goals", "island", "island"] and chose == ["island", "goals"] and none == ["island", "island"]


def test_the_strip_down_the_right_stays_and_windows_make_room():
    """46 pixels of App Studio, Chat and a dozen others were under it."""
    src = js("04g-menubar-fit.js")
    assert "MBFIT.need" in src and "MBFIT.w!==innerWidth" in src
    room = fn(src, "menubarRailRoom")
    assert "x.max||x.snap||x.fs" in room and "style.width" in room


def test_the_builders_tools_are_folded_and_still_found():
    deck = js("06a-deck.js")
    row = next(ln for ln in deck.splitlines() if "['Under the hood'" in ln)
    for app in ("logs", "tokens", "train", "mission", "terminal", "devices"):
        assert f"'{app}'" in row
    css = (CSS / "14-omnibar.css").read_text()
    assert "#deck:not(.filtering) .deck-group.hood .deck-tiles{display:none}" in css, "a search opens them"
    assert not re.search(r"\.deck-tile span\{", css), "a label's rule took the icon's own centring away"


def test_bento_checking_itself_is_not_somebodys_work(tmp_path):
    """The Timeline told a newcomer their agents had finished one piece of work: Bento's own test prompt."""
    st = Store(tmp_path / "a.db")
    for kind in ("selfcheck", "subagent"):
        st.fabric_run_finish(st.fabric_run_start(kind, "researcher", "x"), "ok", "done")
    assert [e["title"] for e in st.timeline()] == ["researcher (subagent) — ok"]


def test_the_first_self_check_waits_until_somebody_has_settled_in(tmp_path):
    """It spent money and raised an alarm within minutes of the first sign-in."""
    st, now = Store(tmp_path / "a.db"), time.mktime(time.strptime("2026-12-16 12:00", "%Y-%m-%d %H:%M"))
    cfg = {"selfcheck": {"on": True, "at": "03:30"}}
    assert not selfcheck.due(cfg, st, now), "nobody has said anything yet"
    st.db.execute("INSERT INTO conversations (id, title, created_at, updated_at) VALUES ('c','x',?,?)", (now, now))
    assert not selfcheck.due(cfg, st, now)
    assert selfcheck.due(cfg, st, now + nextup.SETTLED_S + 86400)


def test_what_a_build_cost_is_added_up_and_counted():
    """The figure went from $1.51 down to $0.75 while it worked, and Usage never heard of it."""
    src = (ROOT / "agentos/server.py").read_text()
    stage = src[src.index("async def stage(label: str, task: str)"):]
    stage = stage[:stage.index("# 1. SPEC")]
    assert "usagemod.record(" in stage and 'surface="studio"' in stage and "spent += run.cost_usd" in stage
    assert stage.index("spent +=") < stage.index("run.cost_usd, run.tokens_in, run.tokens_out = 0.0, 0, 0")
    assert "(${spent:.2f})" in src and "Built with Claude Code (${run.cost_usd" not in src


def test_a_look_at_the_game_leaves_nothing():
    """One press of Play and Done put a second island on the desktop for good."""
    leave = js("24te-townplay.js").split("async function tgLeave(", 1)[1][:900]
    assert "G.items.length<=TGU.had" in leave and "keep=false" in leave


def test_keys_pressed_over_setup_never_land_in_the_bar_behind_it():
    js = (ROOT / "agentos/ui/src/js/28a-omnibar.js").read_text()
    body = js[js.index("type-anywhere: printable"):]
    assert body.index("#ob-wiz") < body.index("omniSummon(true)"), "a name typed at once went into the ask bar"


def test_a_goal_that_asks_who_reads_as_two_sentences():
    from agentos import goalbox
    assert " ".join(goalbox._stop(x) for x in ("Who should do this?", "36 days to go")) == "Who should do this? 36 days to go."
