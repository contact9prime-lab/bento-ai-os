"""On a small screen the town is what you see: names hidden, one button for the rest (24tk-townquiet.js)."""
import json
import shutil
import subprocess
from pathlib import Path

import pytest

SRC = Path(__file__).resolve().parents[1] / "agentos/ui/src"
JS = (SRC / "js/24tk-townquiet.js").read_text()
CSS = (SRC / "css/37e-townquiet.css").read_text()


def _node(body):
    if not shutil.which("node"):
        pytest.skip("node is not installed")
    head = """var kept={},localStorage={getItem:k=>k in kept?kept[k]:null,setItem:(k,v)=>{kept[k]=v}},OF3_SLAB=0;
var OF3={cw:390,ui:null,island:true,T:{Vector3:function(x,y,z){this.x=x;this.y=y;this.z=z}}},OFFICE={L:{rooms:[]}},ISL={shells:[]};
var of3W=(x,y,h)=>({x,y:-h,z:y}),of3Project=p=>({x:p.x,y:(p.z||0)+p.y*10});
"""
    r = subprocess.run(["node", "-e", head + JS + "\nconsole.log(JSON.stringify((()=>{" + body + "})()))"], capture_output=True, text=True, timeout=30)
    assert r.returncode == 0, r.stderr
    return json.loads(r.stdout)


def test_labels_start_hidden_on_a_phone_and_the_choice_is_kept():
    assert _node("const a=tqLabels();OF3.cw=1440;const b=tqLabels();tqSetLabels(false);const c=tqLabels();OF3.cw=390;tqSetLabels(true);return [a,b,c,tqLabels()]") == [False, True, False, True]


def test_a_closed_building_is_the_door_and_the_nearest_one_wins():
    rooms = "OFFICE.L.rooms=[{kind:'dept',name:'Far',x:100,y:100,w:80,h:40},{kind:'dept',name:'Near',x:100,y:130,w:80,h:40}];ISL.shells=[{key:'dept:Far',t:0,H:2},{key:'dept:Near',t:0,H:2}];"
    assert _node(rooms + "const a=tqBuildingAt(140,135),b=tqBuildingAt(140,80),c=tqBuildingAt(300,300);ISL.shells[1].t=1;return [a,b,c,tqBuildingAt(140,165)]") == ["Near", "Far", "", ""]


def test_what_waits_for_the_person_is_never_hidden():
    assert ".of3-card:not(.wait)" in CSS and "x.wait||x.held?' wait':''" in (SRC / "js/24k-office3d.js").read_text()
