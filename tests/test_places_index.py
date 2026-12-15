"""Every setting findable by its words, from the prompt bar, the wall and Chat, as far as you may use it.

Asked for as "in Bento's chat and search all the keywords should be indexed: sometimes I would want to say
remote, or jail … based on the permissions, so admin can jail and do other things while others may not".
Pinned here:
- the index is built from Settings itself (`05c-placeindex.js`), so a new setting needs no new entry;
- System Settings' and Oversight's own tabs are places ("remote" is Remote access, "jail" is Exposure);
- what is the machine's is left out for somebody who isn't an admin on a machine with accounts;
- Chat's composer and every agent panel offer the doors while a short phrase names a place, and never send.
"""
from __future__ import annotations

import json
import shutil
import subprocess
from pathlib import Path

import pytest

JS = Path(__file__).resolve().parents[1] / "agentos" / "ui" / "src" / "js"


def _js(name: str) -> str:
    return (JS / name).read_text()


def _run(script: str) -> dict:
    """05b and 05c in Node, with the little of the page they touch stood in."""
    stub = """
      var window={setTimeout:()=>0}, document={}; var APPS={settings:{},syssettings:{},oversight:{},jobs:{},office:{},profile:{},permissions:{}};
      function openApp(){}; function refreshApp(){}; function watchNote(){}; var USERS={me:null};
    """
    out = subprocess.run(["node", "-e", stub + _js("05b-places.js") + _js("05c-placeindex.js") + script],
                         capture_output=True, text=True, check=True).stdout
    return json.loads(out)


@pytest.mark.skipif(not shutil.which("node"), reason="needs node")
def test_remote_and_jail_find_their_place_and_an_admins_places_are_an_admins():
    got = _run("""
      PLACEIDX.at=Date.now();                 // no build here: the hand-written places alone
      PLACEIDX.rows=[{label:'Folder jail',app:'settings',hint:'Settings → Executors',words:['folder jail','jail','sandbox'],adm:true,auto:true,go(){}},
                     {label:'Autonomy',app:'settings',hint:'Settings → Permissions',words:['autonomy'],adm:false,auto:true,go(){}}];
      const find=q=>placesFind(q,6).map(p=>p.label);
      const admin={remote:find('remote'),jail:find('jail'),wifi:find('wifi')};
      USERS.me={multiuser:true,admin:false};
      const person={remote:find('remote'),jail:find('jail'),autonomy:find('autonomy')};
      USERS.me={multiuser:false,admin:false};   // a machine with no accounts: nobody to refuse
      const alone={jail:find('jail')};
      console.log(JSON.stringify({admin,person,alone}));""")
    assert got["admin"]["remote"][0] == "Remote access" and "Exposure" in got["admin"]["jail"]
    assert "Folder jail" in got["admin"]["jail"] and got["admin"]["wifi"][0] == "Network and Wi-Fi"
    assert "Remote access" not in got["person"]["remote"], "the machine's door isn't offered to a non-admin"
    assert not {"Exposure", "Folder jail"} & set(got["person"]["jail"])
    assert "Autonomy" in got["person"]["autonomy"], "what everybody may use stays"
    assert "Folder jail" in got["alone"]["jail"]


def test_the_index_is_built_from_settings_itself_and_never_on_a_keystroke():
    src = _js("05c-placeindex.js")
    assert "setTab(host,true)" in src and "window.setTimeout=function(){return 0}" in src
    assert "window.setTimeout=st" in src, "the page's own timers come back whatever happened"
    assert "getAttribute('data-f')" in src and "SETSUBS" in src and "placeIsAdmin(t,card,section)" in src
    assert "PLACEIDX_TTL" in src and "placesIndexSoon()" in src
    assert "scrollIntoView(" not in src, "the pane scrolls, never the page"


def test_every_launcher_and_chat_read_one_list_that_knows_who_is_asking():
    assert "placesAll().map(" in _js("05b-places.js")
    for f in ("29-keyboard-palette.js", "06a-deck.js", "15a-automations.js", "10f-placesuggest.js"):
        assert "placesAll()" in _js(f), f
    chat = _js("10f-placesuggest.js")
    assert "var PGO_FIELDS='#input,.cp-in'" in chat and "innerHTML=" not in chat.replace("ic.innerHTML=appIcon", "")
    assert "textContent=p.label" in chat and "if(p)p.go()" in chat
    assert "/[?\\n]/" in chat, "a question goes to the agent, not to a door"


def test_the_apps_own_tabs_open_on_that_tab():
    src = _js("05b-places.js")
    assert "function placeSys(i)" in src and "SYS.tab=i" in src and "OVERSIGHT.tab=tab" in src
    sys_tabs = _js("23-syssettings.js")
    for i, name in enumerate(["Network", "Remote access", "Bluetooth", "Displays"]):
        assert f"'{name}'" in sys_tabs
    assert "placeSys(1),1]" in src and "'Remote access','syssettings'" in src
