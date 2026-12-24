"""The phone layout (06c-phone.js, 48-phone.css) and installing Bento on a phone
(06d-phoneinstall.js, /manifest.webmanifest, /sw.js, /offline.html).

Asked for as "the mobile experience of Bento in case of remote … apps should be having apps
space, it becomes a safe space for agents and apps … some stub installation which works for
iOS and android as well". What these defend:

- it is a layout over the same page, on for a phone that has not asked for the desktop one,
  never on a kiosk, and every rule of it is scoped so no other screen is restyled;
- nothing a file earlier in the bundle calls can throw before 06c has run;
- back is one guarded history entry: it is pushed when there is something to undo, taken
  off when there is not, and never counted;
- the app's sheet says what an app may reach from the gate's own rows;
- the install is a manifest, a worker that keeps only the "can't reach it" screen, and that
  screen; the worker and the screen are served without a session, the page never is.
"""
import json
import re
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).parent.parent))

ROOT = Path(__file__).parent.parent
UI = ROOT / "agentos/ui"
JS = UI / "src/js"
CSS = (UI / "src/css/48-phone.css").read_text()
PHONE = (JS / "06c-phone.js").read_text()
INSTALL = (JS / "06d-phoneinstall.js").read_text()
DEVICE = (JS / "00a-device.js").read_text()
SHELL = (UI / "src/shell.html").read_text()
SW = (UI / "sw.js").read_text()
OFFLINE = (UI / "offline.html").read_text()


def _fn(src: str, name: str) -> str:
    m = re.search(r"(?:async )?function %s\(" % re.escape(name), src)
    assert m, name
    depth, j = 0, src.index("{", m.end())
    for k in range(j, len(src)):
        depth += {"{": 1, "}": -1}.get(src[k], 0)
        if depth == 0:
            return src[m.start():k + 1]
    raise AssertionError(name)


def _node(script: str):
    node = shutil.which("node")
    if not node:
        pytest.skip("node is not installed")
    r = subprocess.run([node, "-e", script], capture_output=True, text=True, timeout=30)
    assert r.returncode == 0, r.stderr[-800:]
    return json.loads(r.stdout.strip().splitlines()[-1])


# ---------------------------------------------------------------- when it is on

def _wanted(device, kiosk=False, hash_="", stored=None, sui=False):
    return _node("""
      var DEVICE=%s;
      function suiActive(){return SUI_ON}
      var document={body:{classList:{contains:c=>c==='kiosk'&&%s}}};
      var location={hash:%s};
      var localStorage={getItem:k=>k==='phone.shell'?%s:null};
      %s
      console.log(JSON.stringify(phoneWanted()));
    """.replace("SUI_ON", json.dumps(sui)) % (json.dumps(device), json.dumps(kiosk), json.dumps(hash_),
                                                json.dumps(stored), _fn(DEVICE, "phoneWanted")))


def test_a_phone_gets_the_phone_layout_and_nothing_else_does():
    assert _wanted("mobile") is True
    assert _wanted("tablet") is False
    assert _wanted("desktop") is False


def test_the_desktop_layout_is_a_choice_that_is_kept():
    assert _wanted("mobile", stored="0") is False
    assert _wanted("mobile", stored="1") is True


def test_a_small_kiosk_screen_is_never_the_phone_layout():
    # a 480px Pi screen is `dev-mobile` and the scene IS that screen
    assert _wanted("mobile", kiosk=True) is False
    assert _wanted("mobile", hash_="#kiosk") is False
    for name in ("kioskStart", "kioskStop"):
        body = _fn((JS / "24h-kiosk.js").read_text(), name)
        assert "applyDevice()" in body and "phoneApply" in body, name


def test_the_machines_own_session_screen_is_never_the_phone_layout():
    # SUI reserves the menu bar and dock with the compositor, and native windows sit above the page
    assert _wanted("mobile", sui=True) is False


def test_there_is_a_way_back_from_each_layout():
    more = _fn(PHONE, "phoneMorePaint")
    assert "ph-desk" in more and "phoneLayout(" in more
    # and from the desktop layout on a phone: the power menu
    assert 'id="pm-phone"' in SHELL and "phoneLayout(true)" in SHELL
    assert "pm-phone" in _fn(PHONE, "phoneApply")


# ---------------------------------------------------------------- it restyles nothing else

def _selectors(css: str):
    css = re.sub(r"/\*.*?\*/", "", css, flags=re.S)
    out, depth, start = [], 0, 0
    for i, ch in enumerate(css):
        if ch == "{":
            if depth == 0:
                out.append(css[start:i].strip())
            depth += 1
        elif ch == "}":
            depth -= 1
            if depth == 0:
                start = i + 1
    return out


def test_every_rule_is_scoped_to_the_phone_layout():
    own = ("#phone", "#ptabs", "#ph-", ".ph-", ".phs-", ".pt-")
    bad = []
    for block in _selectors(CSS):
        if block.startswith("@"):
            continue
        for sel in block.split(","):
            sel = sel.strip()
            if not sel:
                continue
            # scoped by the body class, or about one of the layout's own elements
            if sel.startswith("body.phone") or any(o in sel for o in own):
                continue
            bad.append(sel)
    assert not bad, bad


def test_media_rules_inside_are_scoped_too():
    css = re.sub(r"/\*.*?\*/", "", CSS, flags=re.S)
    for m in re.finditer(r"@media[^{]*\{((?:[^{}]*\{[^{}]*\})*)\s*\}", css):
        for block in _selectors(m.group(1)):
            for sel in block.split(","):
                sel = sel.strip()
                assert sel.startswith("body.phone") or any(
                    o in sel for o in ("#phone", "#ptabs", "#ph-", ".ph-", ".phs-", ".pt-")), sel


def test_the_desktop_chrome_is_hidden_and_the_shell_has_its_own():
    for part in ("#menubar", "#taskbar", "#deck"):
        assert re.search(r"body\.phone %s\b[^{]*\{[^}]*display:none" % re.escape(part), CSS), part
    for el in ('id="ptabs"', 'id="phone"', 'id="ph-home"', 'id="ph-apps"', 'id="ph-more"', 'id="ph-sheet"'):
        assert el in SHELL, el
    # hidden until the layout is on, so the desktop never shows them
    assert re.search(r'<nav id="ptabs" hidden', SHELL) and re.search(r'<div id="phone" hidden', SHELL)


# ---------------------------------------------------------------- nothing throws early

def test_what_earlier_files_call_is_guarded_until_the_layout_exists():
    """01b, 04c, 06a and 09 call into 06c, some of them before it has run. An early call once
    read PHONE.newsT of undefined at the top level and stopped the whole bundle."""
    ready = _fn(PHONE, "phoneReady")
    assert "typeof PHONE==='object'" in ready and "phoneOn()" in ready
    for name in ("phoneSync", "phoneNews", "phoneHomePaint", "phoneAppsPaint", "phoneGuard"):
        body = _fn(PHONE, name)
        first = body[body.index("{") + 1:][:160]
        assert "phoneReady()" in first, name
    assert "phoneReady" in _fn(INSTALL, "phoneInstallRepaint")
    callers = {"01b-immersive.js": "phoneNews", "04c-lifecycle.js": "phoneSync",
               "06a-deck.js": "phoneReady", "09-websocket.js": "phoneNews", "30-init.js": "phoneApply"}
    for f, name in callers.items():
        src = (JS / f).read_text()
        assert re.search(r"typeof %s==='function'" % name, src), (f, name)


def test_the_phone_state_is_var_so_an_early_caller_sees_undefined_not_a_dead_zone():
    for src, name in ((PHONE, "PHONE"), (PHONE, "PHONE_TABS"), (INSTALL, "PHINST"), (DEVICE, "PHONE_ON")):
        assert re.search(r"^var %s=" % name, src, flags=re.M), name
        assert not re.search(r"^(let|const) %s\b" % name, src, flags=re.M), name


# ---------------------------------------------------------------- back

BACK = """
var pushes=0, backs=0;
var history={pushState(){pushes++}, back(){backs++}};
var PHONE={tab:'home',guard:false,pending:false,sheet:''};
var top_=null;
function phoneReady(){return true}
function phoneTop(){return top_}
var document={querySelector(){return null}};
%s
%s
function out(){return {pushes,backs,guard:PHONE.guard,pending:PHONE.pending}}
""" % (_fn(PHONE, "phoneUndoable"), _fn(PHONE, "phoneGuard"))


def test_back_is_one_guard_entry_however_many_things_are_open():
    """A history entry per step was tried first: pushes and rewinds raced, the count drifted and
    the next back left the page."""
    got = _node(BACK + """
      PHONE.tab='apps';phoneGuard();          // something to undo: one entry
      top_={id:1};phoneGuard();               // an app on top of it: still one
      PHONE.sheet='x';phoneGuard();           // and a sheet: still one
      console.log(JSON.stringify(out()));
    """)
    assert got == {"pushes": 1, "backs": 0, "guard": True, "pending": False}


def test_the_guard_comes_off_when_nothing_is_left_to_undo():
    got = _node(BACK + """
      PHONE.tab='apps';phoneGuard();
      PHONE.tab='home';phoneGuard();          // back at Home with nothing open
      const mid=out();
      phoneGuard();phoneGuard();              // while our own back is in flight: nothing more
      console.log(JSON.stringify([mid,out()]));
    """)
    assert got[0] == {"pushes": 1, "backs": 1, "guard": False, "pending": True}
    assert got[1] == got[0]


def test_home_with_nothing_open_has_no_guard_so_back_leaves_the_app():
    got = _node(BACK + "phoneGuard();console.log(JSON.stringify(out()));")
    assert got == {"pushes": 0, "backs": 0, "guard": False, "pending": False}


def test_back_undoes_the_top_thing_first_and_minimises_never_closes():
    step = _fn(PHONE, "phoneBackStep")
    order = [step.index(s) for s in ("PHONE.sheet", "#notifpanel", ".tp-back", "minimizeWin(top)", "phoneShow('home')")]
    assert order == sorted(order)
    assert "closeWin" not in step
    # the title bar's close is the back arrow here, caught before the window's own handler
    assert re.search(r"document\.addEventListener\('click',.*?\.win \.tbtns \.cls.*?phoneBack\(\).*?\},true\)", PHONE, flags=re.S)
    assert re.search(r"addEventListener\('popstate'", PHONE)


def test_the_window_manager_tells_the_phone_layout():
    life = (JS / "04c-lifecycle.js").read_text()
    body = _fn(life, "applyWindowActivity")
    assert "phoneSync()" in body
    assert "phoneGuard()" in _fn(PHONE, "phoneSync")


# ---------------------------------------------------------------- Home, Apps, the sheet

def test_the_tab_bar_is_five_tabs_and_chat_and_brief_open_their_apps():
    tabs = re.search(r"var PHONE_TABS=(\[\[.*?\]\]);", PHONE, flags=re.S).group(1)
    ids = re.findall(r"\['(\w+)','(\w+)'", tabs)
    assert [i for i, _ in ids] == ["home", "apps", "chat", "brief", "more"]
    tab = _fn(PHONE, "phoneTab")
    assert "openApp(" in tab


def test_what_waits_is_read_from_the_same_places_the_desktop_reads():
    w = _fn(PHONE, "phoneWaiting")
    assert "APPROVALS" in w and "BRIEF" in w
    news = _fn(PHONE, "phoneNews")
    # a step waiting for a yes is Home's; what a mission filed is the Brief's
    assert 'data-t="home"' in news and 'data-t="brief"' in news


def test_apps_are_the_decks_groups_with_the_persons_own_first():
    groups = _fn(PHONE, "phoneGroups")
    assert "USERAPPS" in groups or "ua_" in groups
    assert "DECK" in groups
    paint = _fn(PHONE, "phoneAppsPaint")
    assert "sandbox" in paint


def test_the_sheet_says_what_an_app_may_reach_from_the_gates_own_rows():
    sheet = _fn(PHONE, "phoneAppSheet")
    assert "/manifest" in sheet and "grants" in sheet
    assert "pmSay" in sheet                       # the Permissions app's sentence, never a second wording
    assert "effect==='deny'" in sheet or "effect!=='deny'" in sheet
    assert "openApp('permissions'" in sheet or "permGo" in sheet or "'permissions'" in sheet


def test_names_from_apps_and_grants_are_escaped():
    for name in ("phoneTile", "phoneAppSheet", "phoneOpenStrip", "phoneMorePaint"):
        body = _fn(PHONE, name)
        for raw in re.findall(r"\$\{(a\.title|a\.desc|w\.title|g\.resource|say\(g\))\}", body):
            raise AssertionError(f"{name} writes {raw} without esc()")


# ---------------------------------------------------------------- a fingertip

def _px(rule: str, prop: str):
    m = re.search(r"(?<![-\w])%s:(\d+)px" % prop, rule)
    return int(m.group(1)) if m else None


def _rule(sel: str) -> str:
    m = re.search(r"(?:^|[},])\s*%s(?:,[^{]*)?\{([^}]*)\}" % re.escape(sel), CSS, flags=re.M)
    assert m, sel
    return m.group(1)


def test_every_phone_control_is_a_real_fingertip():
    floor = 44
    assert _px(_rule(".ph-row"), "min-height") >= floor
    assert _px(_rule(".ph-chip"), "min-height") >= floor
    assert _px(_rule(".ph-app"), "min-height") >= floor
    assert _px(_rule(".ph-agent"), "min-height") >= floor
    assert _px(_rule(".ph-search"), "min-height") >= floor
    assert _px(_rule(".ph-openb"), "min-height") >= floor
    bell = _rule(".ph-bell")
    assert _px(bell, "width") >= floor and _px(bell, "height") >= floor
    assert re.search(r"--ptab:(\d+)px", CSS) and int(re.search(r"--ptab:(\d+)px", CSS).group(1)) >= 48
    # measured with touch emulation: the look's 36px button kit out-ranked a bare class here
    assert re.search(r"body\.phone \.ph-inst-b button\{[^}]*min-height:4[4-9]px", CSS)
    assert re.search(r"body\.phone \.phs-btns button\{[^}]*min-height:4[4-9]px", CSS)
    mic = re.search(r"body\.phone #omnibar #omni-mic,[^{]*\{([^}]*)\}", CSS).group(1)
    assert _px(mic, "width") >= floor and _px(mic, "height") >= floor
    back = re.search(r"body\.phone \.win \.ttl \.tbtns \.cls,[^{]*\{([^}]*)\}", CSS).group(1)
    assert _px(back, "width") >= floor and _px(back, "height") >= floor


def test_a_field_never_makes_ios_zoom_the_page():
    """iOS zooms the whole page when a field under 16px takes focus, and never zooms back."""
    m = re.search(r"body\.phone input:not\(\[type=checkbox\]\)[^{]*\{([^}]*)\}", CSS)
    assert m and "font-size:16px" in m.group(1)
    # App Studio's editor has to match the highlighted text under it to the pixel
    assert ":not(.ide-ta)" in CSS and ":not(.xterm-helper-textarea)" in CSS


def test_the_tabs_get_out_of_the_way_of_the_keyboard():
    assert re.search(r"body\.phone\.ph-kb #ptabs[^{]*\{[^}]*display:none", CSS)
    kb = _fn(PHONE, "phoneKeyboard")
    assert "visualViewport" in kb and "activeElement" in kb


def test_the_approval_card_sits_above_the_tabs_and_above_homes_ask_bar():
    # it stands in the one column of pop-ups, which is measured clear of the tabs and the ask bar
    pops = (ROOT / "agentos/ui/src/js/00m-pops.js").read_text() if "ROOT" in globals() else (JS / "00m-pops.js").read_text()
    assert "'#ptabs'" in pops and "'#omnibar'" in pops


def test_chats_composer_is_one_row_on_a_phone():
    """Reported with the phone's Chat picture: "the bottom part of the chat is very silly". Measured:
    the image button on a second row, the mic and send hung 4px over the text box's bottom edge,
    88px of the box kept clear for buttons that were not on its row, 130px tall for one line."""
    box = re.search(r"body\.phone #combox,[^{]*\{([^}]*)\}", CSS).group(1)
    assert "display:flex" in box and "align-items:flex-end" in box
    order = {i: int(re.search(r"body\.phone #%s\{order:(\d)" % i, CSS).group(1))
             for i in ("attach-btn", "input", "mic", "send")}
    assert order["attach-btn"] < order["input"] < order["mic"] < order["send"]
    btns = re.search(r"body\.phone #attach-btn,body\.phone #mic,body\.phone #send\{([^}]*)\}", CSS).group(1)
    assert "position:static" in btns          # in the row, never hung over the text
    assert _px(btns, "width") >= 44 and _px(btns, "height") >= 44
    field = re.search(r"body\.phone #input\{([^}]*)\}", CSS).group(1)
    assert "flex:1" in field and "88px" not in field


def test_chats_header_is_one_row_on_a_phone():
    # the look's 130px floor per picker is 4px more than a 390px phone holds beside two buttons
    assert re.search(r"body\.phone #topbar:not\(\.more\)\{flex-wrap:nowrap\}", CSS)
    pick = re.search(r"body\.phone #topbar>select\.modelchip,[^{]*\{([^}]*)\}", CSS).group(1)
    assert "min-width:0" in pick and "flex:1 1 0" in pick and _px(pick, "min-height") >= 44
    # opened, the pickers keep their row and what was hidden wraps under them
    assert re.search(r"body\.phone #topbar\.more>select\.modelchip,[^{]*\{flex:1 1 34%\}", CSS)


def test_the_composer_has_one_focus_ring_not_a_box_in_a_box():
    chat = (UI / "src/css/09-chat-team-docs.css").read_text()
    m = re.search(r"#input:focus,#input:focus-visible\{([^}]*)\}", chat)
    assert m and "outline:none" in m.group(1) and "box-shadow:none" in m.group(1)
    assert "#combox:focus-within" in chat     # the box around it carries the ring


# ---------------------------------------------------------------- installing it

@pytest.fixture()
def http():
    from fastapi.testclient import TestClient
    from agentos import server
    with TestClient(server.app) as c:
        yield c, server


def test_the_manifest_is_an_app_people_can_install(http):
    c, _ = http
    m = c.get("/manifest.webmanifest").json()
    assert m["name"] == "Bento Box AI" and m["short_name"] == "Bento"
    assert m["display"] == "standalone" and m["start_url"].startswith("/") and m["id"] == "/"
    assert m["scope"] == "/"
    sizes = {i["sizes"] for i in m["icons"]}
    assert {"192x192", "512x512"} <= sizes
    assert any("maskable" in (i.get("purpose") or "") for i in m["icons"])
    # the colours are Porcelain's, so the splash is not a dark flash before a light app
    assert m["background_color"] == m["theme_color"] == "#f5f4f0"
    urls = {s["url"] for s in m["shortcuts"]}
    assert urls == {"/?open=chat", "/?open=brief", "/?open=apps"}
    for i in m["icons"]:
        assert c.get(i["src"]).status_code == 200, i["src"]


def test_a_shortcut_opens_only_one_of_three_places():
    body = _fn(INSTALL, "phoneOpenParam")
    assert "['chat','brief']" in body and "want==='apps'" in body
    assert "openApp(want)" in body       # only after the name was checked against those
    assert "replaceState" in body        # so a reload doesn't open it again


def test_the_worker_and_the_offline_screen_are_served(http):
    c, _ = http
    r = c.get("/sw.js")
    assert r.status_code == 200 and "javascript" in r.headers["content-type"]
    assert r.headers.get("service-worker-allowed") == "/"
    assert "no-cache" in r.headers.get("cache-control", "")   # an update must reach an installed app
    r = c.get("/offline.html")
    assert r.status_code == 200 and "Can't reach your Bento" in r.text


def test_they_open_without_a_session_and_the_page_never_does(http):
    _, server = http
    assert server._open_path("/sw.js") and server._open_path("/offline.html")
    assert not server._open_path("/") and not server._open_path("/index.html")
    assert not server._open_path("/sw.js/anything")


def test_the_worker_keeps_only_the_offline_screen():
    """The page is behind the sign-in and changes with every update. A cached copy would be an
    old page talking to a new server, and somebody's desktop kept on a phone."""
    code = re.sub(r"/\*.*?\*/", "", SW, flags=re.S)
    code = re.sub(r"//[^\n]*", "", code)
    files = re.search(r"const FILES=\[(.*?)\]", code).group(1)
    assert sorted(re.findall(r"'([^']+)'", files)) == ["/assets/icon-192.png", "/offline.html"]
    assert ".put(" not in code and "cache.add(" not in code
    assert "/api" not in code and "index.html" not in code
    # only a page being opened is touched; every other request goes straight to the network
    assert "r.mode!=='navigate'" in code and "r.method!=='GET'" in code
    # notices are words shown once, never kept (tests/test_web_push.py has the rest)
    assert "indexedDB" not in code and code.count("caches.open(") == 1


def test_the_offline_screen_needs_nothing_from_the_network():
    assert "<script src" not in OFFLINE and '<link rel="stylesheet"' not in OFFLINE
    assert not re.search(r"https?://", OFFLINE)
    # it keeps trying, and asks a path that answers without a session
    assert "/login" in OFFLINE and "location.replace" in OFFLINE


def test_the_worker_is_registered_only_where_a_browser_allows_one():
    body = _fn(INSTALL, "phoneWorker")
    assert "isSecureContext" in body and "serviceWorker" in body
    assert "kiosk" in body
    card = _fn(INSTALL, "phoneInstallCard")
    # on plain http there is no install, and the card says so instead of offering a dead button
    assert "isSecureContext" in card and "plain HTTP" in card


def test_the_install_card_can_be_put_away_and_is_gone_once_installed():
    card = _fn(INSTALL, "phoneInstallCard")
    assert "phoneStandalone()" in card and "phoneInstallDismissed()" in card
    assert "phone.install" in INSTALL
    assert "beforeinstallprompt" in INSTALL and "appinstalled" in INSTALL


def test_the_bundle_carries_the_phone_layout():
    html = (UI / "index.html").read_text()
    for name in ("function phoneApply(", "function phoneInstallCard(", "body.phone #menubar", 'id="ptabs"'):
        assert name in html, name
