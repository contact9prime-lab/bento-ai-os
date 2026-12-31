"""Turning the Town, moving over it and walking in it (24tm-townturn.js, 24tn-townwalk.js).

Reported as "I am not able to rotate on the town and the experience of the town is a bit slow",
"water in the town is still" and "I am not able to move in the city like free move". What holds: it
opens from the front exactly as it did; walls stop you and you slide along them; a walk is a way of
looking that starts no work; and what is still is not drawn again for nothing. The live run is
packaging/dev/towns/walk.py."""
import json
import re
import shutil
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
JS = ROOT / "agentos" / "ui" / "src" / "js"
TURN, WALK, LOOK, GRAND, OFFICE3D, PLAY = ((JS / n).read_text() for n in (
    "24tm-townturn.js", "24tn-townwalk.js", "24tb-townlook.js", "24tj-towngrand.js", "24k-office3d.js", "24te-townplay.js"))
CSS = (ROOT / "agentos/ui/src/css/37g-townwalk.css").read_text()


def _node(script):
    node = shutil.which("node")
    if not node:
        pytest.skip("node is not installed here")
    r = subprocess.run([node, "-e", script], capture_output=True, text=True, timeout=60, cwd=ROOT)
    assert r.returncode == 0, r.stderr[-1500:]
    return json.loads(r.stdout)


def _fn(src, name):
    """One top-level function out of a file, by its braces."""
    i = src.index(f"function {name}(")
    j, depth = src.index("{", i), 0
    for k in range(j, len(src)):
        depth += (src[k] == "{") - (src[k] == "}")
        if not depth:
            return src[i:k + 1]
    raise AssertionError(name)


# a street with a wall across it, a pillar and a pond, in the walk's own grid
STREET = "const ISL={sea:-.22,top:.175,height:(x,z)=>.175};var GR={};" + "\n".join(
    [re.search(r"var WK_BIN.*?\n", WALK)[0], re.search(r"var WK_EYE.*?\n", WALK)[0]]
    + [_fn(WALK, n) for n in ("wkLand", "wkCell", "wkShut", "wkOpen", "wkStep")]) + """
const n=Math.ceil(WK_FAR*2/WK_CELL),wall=new Uint8Array(n*n),floor=new Float32Array(n*n).fill(.175),top=floor.slice();
var WK={x:0,z:0,lift:0,side:1,grid:{n,wall,floor,top}};
const block=(x0,z0,x1,z1)=>{for(let j=0;j<n;j++)for(let i=0;i<n;i++){const x=(i+.5)*WK_CELL-WK_FAR,z=(j+.5)*WK_CELL-WK_FAR;if(x>=x0&&x<=x1&&z>=z0&&z<=z1)wall[j*n+i]=1}};
"""


def test_a_wall_stops_you_and_you_slide_along_it():
    r = _node(STREET + """
block(-6,-5,2,-4.8);WK.x=-3;WK.z=-3;let through=0,min=9;
for(let i=0;i<900;i++){wkStep(.02,-.03);if(wkShut(WK.x,WK.z))through++;if(WK.x<1.9)min=Math.min(min,WK.z)}
const end=[WK.x,WK.z];WK.lift=2;WK.x=-3;WK.z=-3;for(let i=0;i<200;i++)wkStep(0,-.03);
console.log(JSON.stringify({through,min,end,over:WK.z}))""")
    assert r["through"] == 0 and r["min"] > -4.8, "never into the wall"
    assert r["end"][1] < -5.2, f"round its end and on: {r['end']}"
    assert r["over"] < -8, "over the roofs nothing is in the way"


def test_straight_at_the_fountain_goes_round_it():
    r = _node(STREET + """
const out=[];for(let k=0;k<24;k++){const a=k*Math.PI/12;WK.x=Math.cos(a)*3;WK.z=Math.sin(a)*3;WK.side=1;let near=9;
  for(let i=0;i<400;i++){wkStep(-Math.cos(a)*.03,-Math.sin(a)*.03);near=Math.min(near,Math.hypot(WK.x,WK.z))}out.push([near,-(WK.x*Math.cos(a)+WK.z*Math.sin(a))])}
console.log(JSON.stringify(out))""")
    assert all(near > 1.15 for near, _ in r), "nobody walks into the water of the fountain"
    assert all(far > 2 for _, far in r), f"and nobody is stuck in front of it: {r}"


def test_you_are_set_down_where_somebody_can_stand():
    r = _node(STREET + "block(3,3,5,5);const o=wkOpen(4,4);console.log(JSON.stringify([wkShut(4,4),wkShut(o.x,o.z),Math.hypot(o.x-4,o.z-4)]))")
    assert r[0] and not r[1] and r[2] < 2.2
    assert "WK.lift<.46&&WK.air&&wkShut" in WALK, "coming down on a roof or over water puts you beside it"
    assert _node(STREET + "for(let i=0;i<9;i++)wkStep(9,0);console.log(JSON.stringify(Math.hypot(WK.x,WK.z)))") < 13, "the edge holds"


def test_it_opens_from_the_front_as_it_always_did():
    """"I dont want the town to change": with no turn and no tilt the way of looking is untouched, and so is the eye."""
    r = _node("const OF3={yaw:0,tilt:0,island:true};" + re.search(r"var TU_LOW.*?\n", TURN)[0] + _fn(TURN, "tuSpin")
              + "const islSmooth=(a,b,x)=>{const t=Math.max(0,Math.min(1,(x-a)/(b-a)));return t*t*(3-2*t)};const grOn=()=>true;" + _fn(TURN, "tuSide") + _fn(TURN, "tuDir")
              + "const a=tuDir([1,.45,1]),s0=tuSide();OF3.yaw=Math.PI;const b=tuDir([1,.45,1]);console.log(JSON.stringify([a,s0,b,tuSide()]))")
    assert r[0] == [1, .45, 1] and r[1] == 0
    assert r[2][0] == pytest.approx(-1) and r[2][2] == pytest.approx(-1) and r[2][1] > .45 and r[3] == 1, "from behind a little higher, to see over the castle"
    assert "close=GR.view&&GR.view.near||GR_NEAR;if(s&&D>close)" in GRAND, "and in front of the hills, which stood where the eye would have been"
    assert "tuHome()" in OFFICE3D and "TU.free=false" in _fn(TURN, "tuHome"), "the whole-town button is the front again, and the next drag turns"


def test_a_small_pinch_or_scroll_counts_once_the_town_is_turned():
    """The whole town takes more room from the side than from the front, so each small step in was undone by the next."""
    z = _fn(TURN, "tuZoom")
    assert "Math.max(OF3.fit?OF3.fit.h:8,fit.h)" in z and "h>=full*.97&&f>=1" in z


def test_the_water_moves_and_a_still_town_is_not_drawn_twice():
    f = _fn(LOOK, "islWaterF")
    assert "*uNight*.16*" in f and "-t*1.05" in f, "at night the long waves carry light, or dark water reads as still"
    assert "needsUpdate" in _fn(TURN, "tuShadow"), "shadows are drawn again when something moved"
    assert "OFFICE.static" in TURN + WALK, "Reduce motion keeps it still"


def test_a_walk_is_a_way_of_looking():
    """No work, no agent, no route, nothing saved, and no markup from anybody's words."""
    for src in (TURN, WALK):
        code = re.sub(r"/\*.*?\*/|//[^\n]*", "", src, flags=re.S)
        for word in ("officeWork(", "scenePulse", "fetch(", "apiJSON", "innerHTML", "outerHTML", "localStorage", "setInterval"):
            assert word not in code, word
    assert "tgE('button','tg-go','Walk'" in PLAY.replace('"', "'") or "'Walk'" in PLAY
    assert ("Walk in the town" in (JS / "05b-places.js").read_text()), "the launcher finds it"


def test_it_goes_when_the_town_goes_and_approvals_stay_above():
    assert "wkClose(true)" in _fn(TURN, "tuReset")
    for off in ("removeEventListener('keydown',wkKey,true)", "removeEventListener('keyup',wkKeyUp,true)", "wkSkyOff()", "WK.el.remove()"):
        assert off in _fn(WALK, "wkClose"), off
    assert int(re.search(r"\.twk\.full\{position:fixed;z-index:(\d+)", CSS)[1]) < 12000, "under dialogs and approval cards"
    assert "body.has-win .twk.full" in CSS and ".ap-float" in _fn(WALK, "wkKey"), "a window or a card takes the keys back"
    assert "--tt:44px" in CSS, "a fingertip's size on a phone"


def test_the_guide_shows_it():
    guide = (ROOT / "docs/island.md").read_text()
    for f in ("town-turned.jpg", "town-street.jpg", "town-inside.jpg", "town-walk-phone.jpg"):
        assert f in guide and (ROOT / "docs/screenshots" / f).exists(), f
