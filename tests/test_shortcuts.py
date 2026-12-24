"""Keyboard shortcuts: one table, the switcher in full screen, minimise all, the wall
over windows, and the Shortcuts app.

Reported as: "when in full screen the control tab doesn't work", "when we open the
drawer it is opened at the back", "there should be an option of minimize all", and
"there should be many shortcuts from a mac / windows and linux perspective; the
shortcuts should be an app".
"""
from __future__ import annotations

import json
import re
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
JS = ROOT / "agentos" / "ui" / "src" / "js"
CSS = ROOT / "agentos" / "ui" / "src" / "css"


def _js(name: str) -> str:
    return (JS / name).read_text()


def _css(name: str) -> str:
    return (CSS / name).read_text()


def _table() -> dict[str, str]:
    """name -> the row's source text, from SC_DEFAULTS"""
    src = _js("29-keyboard-palette.js")
    body = src.split("const SC_DEFAULTS={", 1)[1].split("\n};", 1)[0]
    # each name's text up to the next name, so a row over two lines is whole
    names = re.findall(r"^\s*'([\w.]+)':\s*\{", body, re.M)
    parts = re.split(r"^\s*'[\w.]+':\s*\{", body, flags=re.M)[1:]
    return dict(zip(names, parts))


# ---------- one table ----------

def test_every_bindable_row_has_an_action_and_a_group():
    src = _js("29-keyboard-palette.js")
    actions = set(re.findall(r"^\s*'([\w.]+)':", src.split("const SC_ACTIONS={", 1)[1].split("\n};", 1)[0], re.M))
    groups = re.search(r"const SC_GROUPS=\[([^\]]*)\]", src).group(1)
    table = _table()
    assert len(table) >= 40
    for name, row in table.items():
        g = re.search(r"group:'([^']+)'", row).group(1)
        assert f"'{g}'" in groups, f"{name} is in group {g}, which the app does not draw"
        if "fixed:true" in row:
            continue
        assert name in actions, f"{name} has keys and no action: a row in the app that does nothing"


def test_the_handler_the_app_and_settings_read_the_same_table():
    pal = _js("29-keyboard-palette.js")
    handler = pal.split("document.addEventListener('keydown'", 1)[1]
    assert "for(const name in SHORTCUTS)" in handler and "sc.fixed" in handler
    # the switcher keys come from the table too, not a hardcoded Ctrl+Tab
    assert "scKeys('switcher')" in handler and "scKeys('switcher.alt')" in handler
    app = _js("29b-shortcuts-app.js")
    assert "SHORTCUTS" in app and "SC_GROUPS" in app and "scCaps(" in app
    st = _js("11-settings.js")
    assert "scBindable()" in st and "Object.keys(SHORTCUTS).map" not in st
    # the overlay that was a second, hand-written list is gone
    assert "KEYMAP_LIVE" not in pal and "keyshelp" not in (ROOT / "agentos/ui/src/shell.html").read_text()


def test_the_old_ctrl_tab_default_moves_on():
    """Settings saves every row, so the old 'Ctrl+Tab' sits in every saved config. On a
    Mac Ctrl means ⌘ and ⌘Tab is the Mac's own switcher: the page never sees it."""
    pal = _js("29-keyboard-palette.js")
    assert "'switcher':        {group:'Windows',keys:'Control+Tab'" in pal
    assert re.search(r"SC_OLD=\{'switcher':\['Ctrl\+Tab'\]\}", pal)


# ---------- the keys, per computer (run in Node) ----------

def _node(script: str):
    node = shutil.which("node")
    if not node:
        pytest.skip("node is not installed")
    pal = _js("29-keyboard-palette.js")
    part = pal[pal.index("const SC_DEFAULTS={"):pal.index("const SC_ACTIONS={")]
    prog = ("var cfg={shortcuts:{switcher:'Ctrl+Tab','window.close':'Ctrl+Q'}};"
            "Object.defineProperty(globalThis,'navigator',{value:{platform:'MacIntel',userAgent:''},configurable:true});\n" + part + "\nscLoad();\n" + script)
    out = subprocess.run([node, "-e", prog], capture_output=True, text=True, timeout=30)
    assert out.returncode == 0, out.stderr
    return json.loads(out.stdout)


def test_keys_are_drawn_the_way_each_computer_labels_them():
    got = _node("""
      const r=n=>SHORTCUTS[n];
      console.log(JSON.stringify({
        mac:scCaps(r('switcher'),'mac'), win:scCaps(r('switcher'),'win'), linux:scCaps(r('switcher'),'linux'),
        closeMac:scCaps(r('window.close'),'mac'), minall:scLabel('desktop.show','win'),
        osMac:scCaps(r('os.apps'),'mac'), osWin:scCaps(r('os.desktop'),'win'), osLinux:scCaps(r('os.lock'),'linux'),
        words:scCaps(r('f.type'),'mac'), plat:scPlatform(),
        noteMac:scNote(r('omnibar.focus'),'mac'), noteWin:scNote(r('omnibar.focus'),'win'),
        bindable:scBindable().includes('f.type')}));
    """)
    assert got["mac"] == ["⌃", "⇥"] and got["win"] == ["Ctrl", "Tab"] and got["linux"] == ["Ctrl", "Tab"]
    assert got["closeMac"] == ["⌘", "Q"]           # a key somebody changed is the one shown
    assert got["minall"] == "Ctrl+Shift+H"
    assert got["osMac"] == ["⌘", "⇥"] and got["osWin"] == ["Win", "D"] and got["osLinux"] == ["Super", "L"]
    assert got["words"] == ["any key"] and got["plat"] == "mac"
    assert "Spotlight" in got["noteMac"] and got["noteWin"] == ""
    assert got["bindable"] is False


def test_control_means_the_control_key_and_ctrl_means_either():
    got = _node("""
      const ev=(o)=>Object.assign({ctrlKey:false,metaKey:false,altKey:false,shiftKey:false,key:'',code:''},o);
      console.log(JSON.stringify({
        ctrlTab:scMatch(ev({ctrlKey:true,key:'Tab',code:'Tab'}),'Control+Tab',{anyShift:true}),
        cmdTab:scMatch(ev({metaKey:true,key:'Tab',code:'Tab'}),'Control+Tab',{anyShift:true}),
        shiftBack:scMatch(ev({ctrlKey:true,shiftKey:true,key:'Tab',code:'Tab'}),'Control+Tab',{anyShift:true}),
        grave:scMatch(ev({ctrlKey:true,key:'´',code:'Backquote'}),'Control+`'),
        cmdH:scMatch(ev({metaKey:true,shiftKey:true,key:'H',code:'KeyH'}),'Ctrl+Shift+H'),
        snap:scMatch(ev({altKey:true,shiftKey:true,key:'ArrowLeft',code:'ArrowLeft'}),'Alt+Shift+Left')}));
    """)
    assert got == {"ctrlTab": True, "cmdTab": False, "shiftBack": True, "grave": True, "cmdH": True, "snap": True}


# ---------- the switcher in full screen ----------

def test_full_screen_belongs_to_the_window_in_front():
    css = _css("13-motion.css")
    assert ".win.fullwin.active{z-index:9450!important}" in css
    rule = css.split(".win.fullwin{", 1)[1].split("}", 1)[0]
    assert "z-index" not in rule, "an inactive full-screen window kept 9450 and hid the window Ctrl+Tab picked"
    wm = _js("04-wm.js")
    focus = wm.split("function focusWin(w){", 1)[1].split("\n}", 1)[0]
    assert "fullwinSync()" in focus
    sync = wm.split("function fullwinSync(){", 1)[1].split("\n}", 1)[0]
    assert "o.fs" in sync and "deskVisible(o)" in sync and "'active'" in sync
    # Esc and F act on the full-screen window in front, and Esc closes the switcher first
    pal = _js("29-keyboard-palette.js")
    handler = pal.split("document.addEventListener('keydown'", 1)[1]
    assert handler.index("e.key==='Escape'&&SW.open") < handler.index("const fsw=")
    assert "w.fs&&!w.min&&deskVisible(w)&&w.el.classList.contains('active')" in handler


def test_full_screen_keeps_the_tab_key_for_the_page():
    src = _js("02-themes-shells.js")
    fn = src.split("function toggleFullscreen(){", 1)[1].split("\n}", 1)[0]
    assert "navigator.keyboard.lock(['Tab','KeyW','Backquote'])" in fn
    assert "Escape" not in fn            # one Esc still leaves full screen


# ---------- the wall and the chat drawer over windows ----------

def test_the_app_wall_opens_over_every_window():
    css = _css("14-omnibar.css")
    z = int(re.search(r"body\.deck-full #deck\{[^}]*?z-index:(\d+)", css).group(1))
    renumber = float(re.search(r"if\(WM\.z>([\d.e]+)\)", _js("04-wm.js")).group(1))
    assert z > renumber + 1000, "a window's z-index climbs to the renumbering point; the wall must be above it"
    bar = int(re.search(r"body\.deck-full #omnibar\{z-index:(\d+)\}", css).group(1))
    assert bar > z
    # approval cards and dialogs stay above: they live outside #desktop
    assert "popsAdd(" in _js("09-websocket.js") and "document.body.appendChild(" in _js("00m-pops.js")


def test_the_chat_drawer_is_opaque():
    css = _css("20-immersive.css")
    rule = re.search(r"body\.immersive \.chatwrap\.drawer \.cside\{([^}]*)\}", css).group(1)
    assert "background:var(--bg2)" in rule and "backdrop-filter:none" in rule


# ---------- minimise all ----------

def test_minimise_all_is_one_action_reached_from_everywhere():
    wm = _js("04-wm.js")
    fn = wm.split("function minimiseAll(){", 1)[1].split("\nfunction ", 1)[0]
    assert "deskVisible" in wm.split("function minimiseAllState(){", 1)[1].split("\n}", 1)[0]
    assert "restoreWin" in fn and "minimizeWin(w,true)" in fn
    assert "showDesktop()" in fn, "native windows are hidden by the host's show-desktop"
    assert "function toggleShowDesktop(){return minimiseAll()}" in _js("15b-hotcorners.js")
    pal = _js("29-keyboard-palette.js")
    assert "'desktop.show':()=>minimiseAll()" in pal
    assert "run:()=>minimiseAll()" in pal and "'minimise all'" in pal       # the prompt bar
    assert "minimiseAll()" in _js("04b-appmenu.js")                        # the Window menu
    layout = _js("06-icon-layout.js")
    assert "x==='minall')minimiseAll()" in layout                          # the desktop's menu
    dock = layout.split("function dockCtxMenu", 1)[1].split("\n}", 1)[0]
    assert "minimiseAll()" in dock                                         # the dock's menu
    assert "x==='showdesk')showDesktop()" not in layout, "a browser has no native windows to hide"


def test_minimising_hands_focus_only_within_this_desktop():
    wm = _js("04-wm.js")
    top = wm.split("function topWinHere(but){", 1)[1].split("\n}", 1)[0]
    assert "deskVisible(o)" in top
    restore = wm.split("function restoreWin(w){", 1)[1].split("\n}", 1)[0]
    assert "deskVisible(w)?'':'none'" in restore


# ---------- the app ----------

def test_the_shortcuts_app_is_a_built_in_app_people_can_find():
    assert re.search(r"^\s{2}shortcuts:\{id:'shortcuts',title:'Shortcuts'", _js("05-apps-registry.js"), re.M)
    assert re.search(r"^\s{2}shortcuts:\['#", _js("01-app-icons.js"), re.M)
    words = re.search(r"^\s{2}shortcuts:\[([^\]]*)\]", _js("05b-places.js"), re.M).group(1)
    for w in ("keyboard", "keys", "hotkeys", "shortcuts"):
        assert f"'{w}'" in words
    assert "'shortcuts'" in re.search(r"\['Make it yours',\[([^\]]*)\]\]", _js("06a-deck.js")).group(1)
    pal = _js("29-keyboard-palette.js")
    assert "openApp('shortcuts')" in pal.split("function keysHelp(on){", 1)[1].split("\n}", 1)[0]
    app = _js("29b-shortcuts-app.js")
    assert "Keyboard shortcuts need a keyboard" in app        # said on a phone, not pretended
    assert "['mac','win','linux']" in app


def test_bento_help_keys_lists_the_terminal_keys():
    out = subprocess.run([sys.executable, "-m", "agentos", "help", "keys"], capture_output=True,
                         text=True, cwd=ROOT, timeout=60)
    assert out.returncode == 0, out.stderr
    assert "Ctrl+C or Ctrl+Q" in out.stdout and "Office" in out.stdout and "Shortcuts app" in out.stdout
