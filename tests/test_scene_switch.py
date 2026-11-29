"""Changing the desktop scene draws the new one where it belongs (24k-office3d.js of3Pads/of3Where,
24d-office.js officeSceneStop, 01b-immersive.js immersiveBareAgain). Reported from a MacBook as "if
I am changing the desktop scene it is not loading properly". Measured in Chrome at 1440x900 and
1512x982 with a pixel ratio of 2: every scene started and stopped cleanly, but a scene chosen while a
window was open (Settings → Appearance is one) was laid out round the prompt bar where it stands
behind a window. The Town and Office HQ were framed into the left third of the screen and stayed
there; the Office band, chosen a second time, sat at the stylesheet's 42% over the home screen."""
import json
import shutil
import subprocess
from pathlib import Path

import pytest

JS = Path(__file__).parent.parent / "agentos/ui/src/js"


def _fn(path, name):
    src = (JS / path).read_text()
    head = f"function {name}("
    body = src.split(head, 1)[1]
    return head + body.split("\n}\n", 1)[0] + "\n}\n"


def _node(js):
    if not shutil.which("node"):
        pytest.skip("node is not installed")
    out = subprocess.run(["node", "-e", js], capture_output=True, text=True, check=True).stdout
    return json.loads(out.strip().splitlines()[-1])


def test_the_town_keeps_the_column_the_bar_has_on_the_bare_desktop_while_a_window_is_open():
    src = (JS / "24k-office3d.js").read_text()
    col = src.split("var OF3_COL=", 1)[1].split(";", 1)[0]
    js = f"""
var OF3_COL={col};var innerWidth=1512,cls=new Set(['immersive','imm-hq']);
var document={{body:{{classList:{{contains:c=>cls.has(c)}}}},getElementById:id=>els[id]}};
var bar={{offsetParent:1,getBoundingClientRect:()=>BAR}},dock={{offsetParent:1,getBoundingClientRect:()=>({{top:900}})}};
var els={{omnibar:bar,taskbar:dock}},BAR=null;
var OF3={{cv:{{getBoundingClientRect:()=>({{top:-20,right:1542}})}},ch:982}};
function of3HQ(){{return true}}
{_fn('24k-office3d.js', 'of3Docked')}{_fn('24k-office3d.js', 'of3BarAway')}{_fn('24k-office3d.js', 'of3Pads')}
BAR={{left:1056,top:74,bottom:130}};const bare=of3Pads();
cls.add('has-win');BAR={{left:476,top:858,bottom:906}};const win=of3Pads();
console.log(JSON.stringify({{bare,win}}));
"""
    out = _node(js)
    assert out["bare"] == out["win"], "a window moving the bar must not move the office"
    assert 480 < out["bare"]["r"] < 520, out["bare"]


def test_a_narrow_town_reads_the_top_bar_only_where_the_bare_desktop_puts_it():
    js = f"""
var innerWidth=800,cls=new Set(['immersive','imm-hq']);
var document={{body:{{classList:{{contains:c=>cls.has(c)}}}},getElementById:id=>els[id]}};
var bar={{offsetParent:1,getBoundingClientRect:()=>BAR}},els={{omnibar:bar,taskbar:null}},BAR=null;
var OF3={{cv:{{getBoundingClientRect:()=>({{top:0,right:800}})}},ch:600}};
function of3HQ(){{return true}}
{_fn('24k-office3d.js', 'of3Docked')}{_fn('24k-office3d.js', 'of3BarAway')}{_fn('24k-office3d.js', 'of3Pads')}
BAR={{bottom:110}};const bare=of3Pads();
cls.add('has-win');BAR={{bottom:560}};const win=of3Pads();
console.log(JSON.stringify({{bare,win}}));
"""
    out = _node(js)
    assert out["bare"]["t"] == out["win"]["t"] == 128


def test_the_town_frames_itself_again_when_the_room_for_the_bar_and_dock_moves():
    where = _fn("24k-office3d.js", "of3Where")
    assert "of3PadSig()" in where and ">24" in where, "the parallax's few pixels are not a move"
    assert "OF3.userMoved" in where, "a person's own zoom is kept"
    assert "OF3.padSig=of3PadSig();" in _fn("24k-office3d.js", "of3Fit")


def test_the_office_band_measures_its_top_again_on_every_start():
    stop = _fn("24d-office.js", "officeSceneStop")
    js = """
var removed=0,OFFICE={w:null},innerHeight=982;
var OFFICE_SCENE={on:true,host:{remove(){removed++}},top:412,wake:0};
function removeEventListener(){};function officeSceneResize(){};function officeKick(){};var document={removeEventListener(){},body:{classList:{contains:()=>false}},getElementById:()=>null};
""" + stop + _fn("24d-office.js", "officeSceneFit") + """
officeSceneStop();
// the next start: a new host with no top of its own
const host={style:{}};OFFICE_SCENE.on=true;OFFICE_SCENE.host=host;
officeSceneFit();
console.log(JSON.stringify({top:host.style.top||'',removed}));
"""
    out = _node(js)
    assert out["removed"] == 1
    assert out["top"] == "412px", "the new host is placed, never left at the stylesheet's 42%"


def test_the_scenes_measure_again_once_the_last_window_closes():
    js = """
var calls=[],timers=[],cls=new Set(['has-win']);
var document={body:{classList:{contains:c=>cls.has(c)}}};
function setTimeout(f){timers.push(f);return timers.length}function clearTimeout(){}
var IMMERSIVE={on:true},OFFICE_SCENE={on:true},MIND={on:true};
function officeSceneResize(){calls.push('office')}function mindResize(){calls.push('mind')}
""" + _fn("01b-immersive.js", "immersiveBareAgain") + """
immersiveBareAgain();                       // a window is open: nothing to do
cls.delete('has-win');immersiveBareAgain(); // it closed
immersiveBareAgain();                       // nothing changed since: once is enough
timers.forEach(f=>f());
console.log(JSON.stringify(calls));
"""
    assert _node(js) == ["office", "mind"]
    assert "immersiveBareAgain();" in _fn("01b-immersive.js", "immersiveWinChange")


def test_the_column_the_town_keeps_is_the_one_the_stylesheet_draws():
    css = (JS.parent / "css/23-office.css").read_text()
    src = (JS / "24k-office3d.js").read_text()
    assert "var OF3_COL={right:16,max:440,vw:.34};" in src
    assert "#omnibar{top:44px;bottom:auto;left:auto;right:16px;\n    transform:none;width:min(440px,34vw)}" in css
