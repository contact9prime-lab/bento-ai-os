"""A build in App Studio belongs to the app it started on.

Reported with a screenshot: a build of Vedic Kundali ran while Break Kart was open, its steps
were written into Break Kart's Builder, and "Can you give a feature of multiplayer" typed on
Break Kart was queued into the Vedic Kundali build's chat. Now each build has a key (its app or
'new') and a log of its own that stays alive while another app is open; a request on another
app waits and then builds THAT app; and a build that ends elsewhere does not move the person.
"""

import json
import shutil
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
JS = (ROOT / "agentos/ui/src/js/26-studio.js").read_text()


def _fn(name):
    i = JS.index(f"function {name}(")
    j = JS.index("\nfunction ", i + 1) if "\nfunction " in JS[i + 1:] else len(JS)
    k = JS.find("\nasync function ", i + 1)
    return JS[i:min(j, k) if k > 0 else j]


def test_the_box_on_another_app_never_queues_into_the_running_build():
    b = _fn("studioBuild")
    assert "STUDIO.building&&studioHere()" in b, "only the build's own app queues into its chat"
    assert "STUDIO.next" in b and "studioRequest()" in b
    assert "!studioHere()" in _fn("studioBuildLabel")


def test_build_events_go_into_the_builds_own_log():
    ev = _fn("studioBuildEvent")
    assert "studioInBuildLog(" in ev and "studioRunNext()" in ev
    assert "STUDIO.logs[k]=STUDIO.buildLog.innerHTML" in ev
    assert "STUDIO.log.replaceWith(STUDIO.buildLog)" in JS, "coming back shows the live log"


def test_a_build_that_ends_elsewhere_leaves_the_person_where_they_are():
    done = JS[JS.index("case 'build_done':"):JS.index("async function studioDel")]
    away = done[:done.index("}else if(ev.app_id){")]
    assert "(STUDIO._logKey||'new')!==key" in away and "STUDIO.sel=" not in away


def test_a_reattached_build_names_its_app():
    ws = (ROOT / "agentos/ui/src/js/09-websocket.js").read_text()
    assert "studioReattach(ev.build_app||'')" in ws and "ev.build_mine" in ws
    srv = (ROOT / "agentos/server.py").read_text()
    assert '"build_app": (str(build.get("app_id", "")' in srv


@pytest.mark.skipif(not shutil.which("node"), reason="needs node")
def test_steps_land_in_the_building_apps_log_while_another_app_is_open():
    """Run the real functions in Node over a tiny DOM stand-in."""
    names = ["studioHere", "studioHeld", "studioAppName", "studioLogFor", "studioInBuildLog",
             "studioLog", "studioEndSay", "studioSay"]
    code = "\n".join(_fn(n) for n in names)
    script = r"""
class El{constructor(){this.children=[];this.parent=null;this.innerHTML='';this.isConnected=false;this.className='';this.style={};this.scrollTop=0;this.scrollHeight=0}
  appendChild(c){if(c.parent){c.parent.children=c.parent.children.filter(x=>x!==c)}c.parent=this;c.isConnected=this.isConnected;this.children.push(c);return c}
  contains(c){while(c){if(c===this)return true;c=c.parent}return false}
  get text(){return this.children.map(c=>c.innerHTML).join('|')}}
global.document={createElement:()=>new El()};
global.esc=s=>s;global.md=s=>s;global.chatWho=(a,b)=>b;global.agentName=()=>'Aria';
global.STUDIO={apps:[{id:'veda',name:'Vedic Kundali'},{id:'kart',name:'Break Kart'}],logs:{}};
""" + code + r"""
const shown=new El();shown.isConnected=true;
STUDIO.building=true;STUDIO.buildKey='veda';STUDIO._logKey='kart';STUDIO.log=shown;
STUDIO.buildLog=studioLogFor('veda');
studioInBuildLog(()=>studioLog('Audited the ephemeris'));
console.log(JSON.stringify({here:studioHere(),shown:shown.text,build:STUDIO.buildLog.text,back:STUDIO.log===shown}));
"""
    out = subprocess.run(["node", "-e", script], capture_output=True, text=True, timeout=30)
    assert out.returncode == 0, out.stderr
    r = json.loads(out.stdout.strip().splitlines()[-1])
    assert r == {"here": False, "shown": "", "build": "Audited the ephemeris", "back": True}
