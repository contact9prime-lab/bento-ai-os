"""Every setting findable by its words, from the prompt bar, the wall and Chat, as far as you may use it.

Asked for as "in Bento's chat and search all the keywords should be indexed: sometimes I would want to say
remote, or jail … based on the permissions, so admin can jail and do other things while others may not".
Pinned here:
- the index is built from Settings itself (`05c-placeindex.js`), so a new setting needs no new entry;
- System Settings' and Oversight's own tabs are places ("remote" is Remote access, "jail" is Exposure);
- what is the machine's is left out for somebody who isn't an admin on a machine with accounts;
- Chat's composer and every agent panel autocomplete from it: your own line first (Enter sends it), the places
  it names under it (↓ then Enter, Tab or a tap opens one, and nothing is sent);
- the agent opens a place on the person's screen with `open_place`, which the page answers from the same index.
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
    assert "textContent=p.label" in chat and "p.go()" in chat


def test_chat_autocomplete_puts_your_own_line_first_and_enter_still_sends_it():
    chat = _js("10f-placesuggest.js")
    assert chat.index("pgoRow('pgo-me',0)") < chat.index("PGO.items.forEach"), "your text is the first row"
    assert "mn.textContent=el.value.trim()" in chat, "drawn as text, never markup"
    # the field's own Enter (Chat's send) runs unless a place below your line was picked
    enter = chat[chat.index("if(e.key==='Enter'&&!e.shiftKey){"):]
    assert "if(PGO.sel>0){e.preventDefault();e.stopImmediatePropagation();pgoChoose(PGO.sel);return}" in enter
    assert "pgoClose();" in enter.split("}", 2)[1], "on your own line the list closes and the line is sent"
    assert "document.addEventListener('keydown',e=>{\n  if(!PGO.box||e.target!==PGO.el)return;" in chat
    assert "},true);" in chat[chat.index("if(e.key==='Enter'&&!e.shiftKey){"):], "capture, ahead of the field's send"


@pytest.mark.skipif(not shutil.which("node"), reason="needs node")
def test_the_words_around_a_place_are_read_past_and_the_agent_opens_only_what_you_may_use():
    got = _run("""
      var document={addEventListener(){}}; function addEventListener(){}
      function palScore(q,t){q=q.toLowerCase();t=String(t).toLowerCase();return t.startsWith(q)?3:t.includes(q)?2:0}
      """ + _js("10f-placesuggest.js") + """
      PLACEIDX.at=Date.now();
      let opened=[];
      PLACEIDX.rows=[{label:'Folder jail',app:'settings',hint:'Settings → Executors',words:['folder jail','jail'],adm:true,auto:true,go(){opened.push('Folder jail')}}];
      PLACES.forEach(p=>{const g=p.go;p.go=()=>opened.push(p.label)});
      const q={};
      for(const s of ['open the remote access settings','Where is the jail?','show me wake word','remote',
                      'write me a poem about the sea and remote islands far away please','@sales remote','x'])q[s]=pgoQuery(s);
      (async()=>{
        const out={q};
        out.admin=await placeOpen('open remote access');
        USERS.me={multiuser:true,admin:false};
        try{await placeOpen('folder jail')}catch(e){out.person=String(e)}
        try{await placeOpen('zzqx')}catch(e){out.none=String(e)}
        out.opened=opened;
        console.log(JSON.stringify(out));
      })();""")
    q = got["q"]
    assert q["open the remote access settings"] == "remote access" and q["Where is the jail?"] == "jail"
    assert q["show me wake word"] == "wake word" and q["remote"] == "remote"
    assert q["write me a poem about the sea and remote islands far away please"] == "", "a sentence isn't a place"
    assert q["@sales remote"] == "" and q["x"] == ""
    assert got["admin"].startswith("opened Remote access") and got["opened"] == ["Remote access"]
    assert "only an admin" in got["person"], "a non-admin is told why, and nothing opened"
    assert got["none"].startswith('nothing in Bento matches "zzqx"')


def test_the_apps_own_tabs_open_on_that_tab():
    src = _js("05b-places.js")
    assert "function placeSys(i)" in src and "SYS.tab=i" in src and "OVERSIGHT.tab=tab" in src
    sys_tabs = _js("23-syssettings.js")
    for i, name in enumerate(["Network", "Remote access", "Bluetooth", "Displays"]):
        assert f"'{name}'" in sys_tabs
    assert "placeSys(1),1]" in src and "'Remote access','syssettings'" in src


def test_open_place_asks_the_persons_page_and_is_offered_to_every_brain():
    import asyncio
    from agentos import executors, hands
    from agentos.tools import SAFE_TOOLS, TOOL_SCHEMAS, Toolbox
    tb = Toolbox.__new__(Toolbox)
    tb.shell = None
    assert "not supported on this platform" in asyncio.run(tb.open_place("remote access"))
    asked = []

    async def shell(action, args, timeout=8.0):
        asked.append((action, args))
        return True, "opened Remote access (System Settings → Remote access) on the person's screen"
    tb.shell = shell
    assert asyncio.run(tb.open_place("  open   remote access  ")).startswith("opened Remote access")
    assert asked == [("open_place", {"target": "open remote access"})]

    async def refused(action, args, timeout=8.0):
        return False, "Remote access is a setting only an admin of this machine can use, so it was not opened"
    tb.shell = refused
    assert asyncio.run(tb.open_place("remote")).startswith("[error] Remote access is a setting only an admin")
    assert asyncio.run(tb.open_place("   ")).startswith("[error] say what to open")
    # it opens a pane and changes nothing, so it is safe, on the Desktop hands, and on the team door
    # (a forwarded brain like Claude Code has no control_desktop)
    assert "open_place" in SAFE_TOOLS and "open_place" in hands.GROUPS["Desktop"]
    assert "open_place" in executors.DOOR_TOOLS
    assert any(s["name"] == "open_place" for s in TOOL_SCHEMAS)
    assert "case 'open_place':{" in _js("09-websocket.js") and "await placeOpen(target)" in _js("09-websocket.js")
