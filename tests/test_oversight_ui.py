"""Oversight's page (agentos/ui/src/js/27c-oversight.js): registered, its doors real, its words escaped.

The page draws what agentos/oversight.py reads. Three things about it can rot without any
other test noticing:

- a door. oversight.py names where each row leads as a string ("settings:system:Backup"),
  by the word on screen. The page turns that into the tab id it really uses. A door the
  page can't place is a button that opens nothing.
- an escape. Every name, line and reason there is somebody's words: an app's publisher, a
  linked team, another machine. The page is run here in Node with hostile ones.
- the registration: an app is five lists in five files.
"""
import json
import re
import shutil
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
JS = ROOT / "agentos" / "ui" / "src" / "js"
CSS = ROOT / "agentos" / "ui" / "src" / "css"


def _js(name: str) -> str:
    return (JS / name).read_text()


def _table(src: str, name: str) -> dict:
    """A flat `var NAME={k:'v','k k':'v'}` object literal of strings, as a dict."""
    body = src[src.index(f"var {name}={{") + len(f"var {name}={{"):]
    body = body[:body.index("}")]
    return {(a or b): v for a, b, v in re.findall(r"(?:'([^']+)'|([A-Za-z_]\w*)):'([^']*)'", body)}


def _doors() -> set[str]:
    """Every door oversight.py hands the page, and the ones the server adds for its services."""
    pat = re.compile(r'"((?:app|settings|oversight):[^"{}/]*)"')
    found = set(pat.findall((ROOT / "agentos" / "oversight.py").read_text()))
    server = (ROOT / "agentos" / "server.py").read_text()
    live = server[server.index("def _oversight_live("):]
    live = live[:live.index("\ndef ", 10)]
    found |= set(pat.findall(live))
    assert len(found) >= 10, "the doors did not parse"
    return found


def test_the_app_is_registered_everywhere_an_app_has_to_be():
    reg = _js("05-apps-registry.js")
    assert "oversight:{id:'oversight',title:'Oversight'" in reg and "render:renderOversight" in reg
    assert "'oversight'" in reg.split("const DESKTOP_APPS=")[1].split("]")[0]
    assert re.search(r"(?m)^async function renderOversight\(", _js("27c-oversight.js"))
    deck = _js("06a-deck.js").split("const DECK_DEFAULTS=")[1].split("\n];")[0]
    system = next(line for line in deck.splitlines() if "['System'" in line)
    assert "'permissions','oversight'" in system, "it sits beside Permissions"
    assert re.search(r"(?m)^  oversight:\['#", _js("01-app-icons.js")), "its own tile, not a monogram"
    words = _js("05b-places.js")
    line = next(ln for ln in words.splitlines() if ln.strip().startswith("oversight:["))
    for w in ("security", "monitor", "who has access", "quarantine", "pause", "report", "compliance"):
        assert f"'{w}'" in line, w


def test_a_zero_has_no_oversight():
    zero = _js("00k-zeroface.js")
    apps = zero.split("var ZERO_APPS=")[1].split("]")[0]
    assert "oversight" not in apps, "a Zero's access is decided on its hub"


def test_the_socket_and_the_live_table_reach_it():
    ws = _js("09-websocket.js")
    assert "case 'oversight': if(typeof oversightPulse==='function')oversightPulse(ev); break;" in ws
    live = _js("09c-live.js")
    table = dict(re.findall(r"^\s*([a-z]+): \[([^\]]*)\]", live[live.index("var LIVE_APPS"):live.index("var LIVE_EVENTS")], re.M))
    assert "'oversight'" in table["oversight"]
    assert "'oversight'" in table["permissions"], "a grant written anywhere changes who can reach what"
    from agentos import livetopics as lt
    assert "oversight" in lt.topics_for("POST", "/api/oversight/hold", 200)


def test_every_door_oversight_names_goes_somewhere_real():
    src = _js("27c-oversight.js")
    apps, perm = _table(src, "OV_APPS"), _table(src, "OV_PERM_TABS")
    tabs, subs = _table(src, "OV_SETTINGS"), _table(src, "OV_SUBS")
    elsewhere = set(re.findall(r"'([^']+)':\(\)=>", src[src.index("var OV_ELSEWHERE={"):src.index("var OV_NAMES=")]))

    registry = _js("05-apps-registry.js")
    settings = _js("11-settings.js")
    real_tabs = set(re.findall(r"^\s*\['([a-z]+)','", settings[settings.index("const SETTINGS_TABS=["):settings.index("var SETTAB_ALIAS")], re.M))
    setsubs = _js("11l-setsubs.js")
    perm_tabs = _js("20a-permviews.js")
    perm_tabs = perm_tabs[perm_tabs.index("var PERM_VIEWS="):perm_tabs.index("function permBox(")]
    sys_tabs = _js("23-syssettings.js").split("const SYS_TABS=")[1].split("]")[0]

    for door in sorted(_doors()):
        kind, _, rest = door.partition(":")
        a, _, b = rest.partition(":")
        if kind == "oversight":
            assert a in ("pause", "exposure", "connections"), door
            if a == "exposure":
                assert "exposure:ovExposure" in _js("27c-oversight.js"), "the page draws no Exposure tab"
            if a == "connections":
                assert "connections:ovConnections" in _js("27c-oversight.js"), "the page draws no Connections tab"
            continue
        if kind == "app":
            assert a in apps, f"{door}: the page has no app for '{a}'"
            at = re.search(rf"\b{apps[a]}:\{{host:'(\w+)'", _js("04-wm.js"))         # folded into another app's tab: openApp still lands there
            at = at[1] if at else apps[a]
            assert re.search(rf"(?m)^  {at}:\{{id:'{at}'", registry), f"{door}: '{at}' is not an app"
            if b:
                assert apps[a] == "permissions" and b in perm, f"{door}: no such tab"
                assert re.search(rf"\b{perm[b]}:", perm_tabs), f"{door}: Permissions draws no '{perm[b]}' tab"
            continue
        assert kind == "settings", door
        key = a + (":" + b if b else "")
        if key in elsewhere:
            assert b and f"'{b}'" in sys_tabs, f"{door}: System Settings has no '{b}'"
            continue
        assert a in tabs, f"{door}: the page has no Settings tab for '{a}'"
        assert tabs[a] in real_tabs, f"{door}: Settings has no '{tabs[a]}' tab"
        if b:
            label = subs.get(key, b)
            row = re.search(rf"(?m)^  {tabs[a]}:\[(.*)\],?$", setsubs)
            assert row and f"['{label}'," in row.group(1), f"{door}: Settings → {tabs[a]} has no section '{label}'"


def test_a_door_that_names_nothing_is_refused_not_guessed():
    src = _js("27c-oversight.js")
    go = src[src.index("function ovGo(door){"):src.index("function ovWin(")]
    assert go.count("return false") >= 4, "an unknown app, tab or pane goes nowhere"
    assert "if(!ovGo(door))toast(" in src and "if(!ovGo(r.door))toast(" in src, "and the person is told"
    # a fix that revokes rules has no route: it is a door into Permissions, never a call
    assert "fix.do==='revoke'" in src and "/api/oversight/revoke" not in src and "/api/grants" not in src


def test_the_file_keeps_the_bundle_rules():
    src = _js("27c-oversight.js")
    assert not re.search(r"(?m)^(let|const)\s", src), "top-level state is var: 09-websocket.js calls in here"
    assert re.search(r"(?m)^var OVERSIGHT=\{", src)
    assert "setInterval(" not in src and "winTick(w,ovLoad,60000" in src, "the refresh sleeps with the window"
    assert 'onclick="' not in src and "onchange=\"" not in src, "clicks are read from data-*, nothing of the server's is in a handler"
    assert "apiJSON(" in src and ".json()" not in src, "a 404 from an older server is a sentence"
    css = (CSS / "47-oversight.css").read_text()
    assert not re.search(r"#[0-9a-fA-F]{6}\b(?![^{}]*\))", re.sub(r"var\(--[a-z0-9-]+,#[0-9a-fA-F]{3,6}\)", "", css)), \
        "colours are the theme's tokens"


def test_agents_paused_is_said_on_the_desktop_without_a_poll():
    src = _js("27c-oversight.js") + _js("27ca-pausepill.js")
    pill = src[src.index("function ovPill("):src.index("async function ovResume(")]
    assert "textContent='Agents are paused'" in pill and "textContent='Resume'" in pill
    pulse = src[src.index("function oversightPulse("):src.index("async function renderOversight(")]
    assert "'paused' in ev" in pulse and "OVERSIGHT.told[f.id]" in pulse, "the event sets it, and a finding is said once"
    # /api/platform may carry it at start; a server that leaves the field out changes nothing
    assert "'agents_paused' in PLATFORM" in _js("22-quicksettings.js")
    assert "fetch(" not in pill and "setTimeout(ovLoad" not in pill
    css = (CSS / "47-oversight.css").read_text()
    assert "#ov-paused{position:fixed" in css and "body:has(.win.active [data-oversight]) #ov-paused{display:none}" in css


HOSTILE = '<img src=x onerror=alert(1)>"\'</script><b>'


def _snapshot() -> dict:
    h = HOSTILE
    row = {"key": "app:a1", "kind": "app", "id": "a1", "what": h, "name": h, "reach": [{"family": h, "allow": 1, "deny": 1, "wide": 0},
           {"family": h, "allow": 1, "deny": 0, "wide": 1}], "words": h, "allow": 2, "deny": 1, "wide": 1, "in_missions": 2,
           "tools": [h], "hands": h, "autonomy": h, "last": 1.0, "n7": 3, "denied7": 1, "denied_hour": 0, "denied_burst": 0,
           "held": {"id": h, "reason": h, "at": 1.0, "how": "manual"}, "holdable": True, "door": h, "extra": {},
           "owner": h, "owner_name": h}
    free = dict(row, key="subagent:s1", kind="subagent", id=h, held=None)
    fix = [{"do": "hold", "kind": "app", "id": h}, {"do": "release", "qid": h}, {"do": "open", "door": h}, {"do": "revoke", "grants": [h]}, {}]
    return {"at": 1.0, "state": "attention", "line": h, "counts": {"critical": 1, "high": 1, "medium": 0, "low": 0, "info": 0},
            "machine": True, "working": 1, "scope": "everyone", "can_everyone": True, "can_machine": True, "holdable": ["app"],
            "systems": [{"id": h, "name": h, "group": g, "state": "bad", "line": h, "door": h, "fix": h}
                        for g in ("Protection", "Data", "Doors", "Services")],
            "principals": [row, free],
            "exposures": [{"kind": h, "name": h, "words": h, "door": h, "owner": h, "owner_name": h}],
            "findings": [{"id": h, "level": lv, "title": h, "words": h, "subject": subj, "fix": fx, "door": h,
                          "ack": ack, "owner": h, "owner_name": h}
                         for lv, subj, fx, ack in (("critical", "app:a1", fix[0], None), ("high", "x:" + h, fix[1], None),
                                                   ("medium", h, fix[2], None), ("low", "app:" + h, fix[3], None),
                                                   ("info", "", fix[4], {"at": 1.0, "note": h, "by": h}))],
            "activity": {"day": {"allowed": 1, "asked": 1, "denied": 1, "changes": 1}, "week": {"allowed": 2, "asked": 0, "denied": 3, "changes": 0},
                         "series": [{"day": h, "allowed": 3, "asked": 1, "denied": 2}, {"day": "03 Dec", "allowed": 0, "asked": 0, "denied": 0}],
                         "top": [{"who": h, "n": 3, "denied": 1}, {"who": "app:a1", "n": 1, "denied": 0}],
                         "refused": [{"resource": h, "action": h, "n": 2}]},
            "paused": {"on": True, "by": h, "at": 1.0, "reason": h, "scope": "machine"},
            "settings": {"report": "weekly", "hour": 8, "weekday": 0, "notify": "high", "auto_hold": True}}


# A page with no browser: an element keeps its words as words, and there is no way to give it markup.
DOM = """
  class Node{constructor(t){this.tag=t;this.kids=[];this.attrs={};this.dataset={};this.own='';this.style={setProperty(){}};
      this.classList={add(){},contains(){return false}}}
    append(...x){x.forEach(k=>this.kids.push(k))} appendChild(k){this.kids.push(k);return k} replaceChildren(...x){this.kids=x}
    set textContent(v){this.kids=[];this.own=String(v)} get textContent(){return this.own+this.kids.map(k=>k instanceof Node?k.textContent:String(k)).join(' ')}
    setAttribute(k,v){this.attrs[k]=v} addEventListener(){} querySelector(){return null} querySelectorAll(){return []} remove(){} focus(){}
    get childNodes(){return this.kids} get isConnected(){return false}
    set innerHTML(v){if(!/^<svg/.test(v)&&v!=='')throw new Error('markup: '+v);} }
  const document={createElement:t=>new Node(t),createElementNS:(n,t)=>new Node(t),createTextNode:t=>{const n=new Node('#');n.own=String(t);return n},body:new Node('body')};
  const localStorage={getItem(){return null}};function requestAnimationFrame(){}
  const SHEETS=document.body.kids;
"""


def _draw(expr: str, d: dict, extra: dict | None = None) -> dict:
    node = shutil.which("node")
    if not node:
        pytest.skip("node is not installed")
    core = _js("00-core.js")
    esc = core[core.index("var ESC_MAP="):core.index("function jsq(")]
    prog = DOM + esc + _js("00d-icons.js") + _js("00l-kit.js") + _js("20c-permmap.js") + _js("27c-oversight.js") + _js("27d-netwatch.js") + """
      var USERS={me:{id:''}},PERM={opts:{},apps:[]};function agentName(){return 'Bento'}function avatarSrc(k){return '/face'}
      const d=JSON.parse(process.argv[1]),x=JSON.parse(process.argv[2]);OVERSIGHT.d=d;OVERSIGHT.scope=d.scope;
      const every=n=>n instanceof Node?[n,...n.kids.flatMap(every)]:Array.isArray(n)?n.flatMap(every):[];
      const text=n=>every(n).filter(e=>e.own).map(e=>e.own).join('\\n');
    """ + expr
    r = subprocess.run([node, "-", json.dumps(d), json.dumps(extra or {})], input="process.argv.splice(1,1);" + prog, capture_output=True, text=True, timeout=30)
    assert r.returncode == 0, r.stderr[-900:]
    return json.loads(r.stdout)


def test_nothing_the_server_says_becomes_markup():
    """Every page and every sheet, drawn from a snapshot whose every string is an attack."""
    h = HOSTILE
    report = {"name": h, "at": 1.0, "line": h, "counts": {"critical": 1},
              "changes": {"first": False, "since": 1.0,
                          "new_findings": [{"id": "sys:x", "level": "high", "title": h, "words": h}], "resolved": [{"level": h, "title": h, "words": h}],
                          "new_principals": [{"what": h, "name": h, "words": h, "key": h}], "gone_principals": [{"kind": h, "key": h}],
                          "systems": [{"name": h, "was": h, "now": "ok", "line": h}]}}
    snap = _snapshot()
    snap["connections"] = {"mode": "ask", "words": h, "limits": h, "watching": True, "modes": [{"id": "ask", "words": h}], "asks": [h], "waiting": 1,
                           "counted": [{"words": h, "n": 2}],
                           "connections": [{"id": h, "state": "shown", "name": h, "ip": h, "who": h, "where": h, "port": 443, "proto": "tcp", "for": h,
                                            "program": h, "comm": h, "rule": h, "times": 2, "first": 1, "kind": "cli", "scopes": [{"id": h, "label": h}]}]}
    out = _draw("""
      OVERSIGHT.reports=[{name:d.line,at:1,state:d.line,line:d.line,how:d.line,new:1,resolved:1}];
      const pages=[ovPausedAsk(d),ovOverview(d),ovOverview({...d,paused:null,scope:'mine'}),ovAccess(d),ovActivity(d),ovReports(d),ovConnections(d)];
      OVERSIGHT.rep=x;pages.push(ovReports(d));
      d.principals.forEach(r=>ovWho(r,true));ovHoldAsk('app:a1',d.line,d.line);ovAckAsk(d.findings[0],d.line);nwMore(d.connections.connections[0]);
      const all=every([pages,SHEETS]);
      console.log(JSON.stringify({text:text([pages,SHEETS]),tags:[...new Set(all.map(e=>e.tag))],refs:all.filter(e=>e.href&&/report|export/.test(e.href)).map(e=>e.href),sheets:SHEETS.length}));
    """, snap, report)
    assert out["text"].count(h) > 40, "the words are shown, as words"
    assert out["sheets"] == 5 and "img" in out["tags"] and "script" not in out["tags"] and "b>" not in out["tags"]
    for ref in out["refs"]:
        assert ref.startswith("/api/oversight/") and "<" not in ref and '"' not in ref


def test_what_needs_you_comes_first_and_each_thing_can_be_acted_on():
    d = _snapshot()
    out = _draw("""
      const p=ovOverview({...d,paused:null});const f=every(p).filter(e=>e.dataset.finding!==undefined);
      const btn=n=>every(n).filter(e=>e.tag==='button').map(e=>e.textContent.trim());
      console.log(JSON.stringify({title:every(p).find(e=>e.tag==='h1').own,acts:f.map(btn),all:text(p),pause:btn(p).slice(0,2)}));
    """, d | {"line": "2 things need you now."})
    assert out["title"] == "2 things need you now." and out["pause"][0] == "Pause every agent"
    acts = out["acts"]
    assert "Hold it" in acts[0] and "Release it" in acts[1], "the thing to do is on the finding itself"
    assert "Everything Bento watches" in out["all"]


def test_a_group_that_is_fine_is_one_line():
    sysrow = lambda n, st: {"id": n, "name": n, "group": "Protection", "state": st, "line": "x", "door": "", "fix": ""}  # noqa: E731
    out = _draw("""
      const say=rows=>text(ovGroup('Protection','shield',rows));
      console.log(JSON.stringify([say(x.fine),say(x.look),ovGroup('Protection','shield',[])]));
    """, _snapshot(), {"fine": [sysrow("Ledger", "ok"), sysrow("Sandbox", "ok")], "look": [sysrow("Ledger", "ok"), sysrow("Sandbox", "bad"), sysrow("Disk", "note")]})
    assert "Ledger and Sandbox are fine." in out[0] and "Fine" in out[0]
    assert "Sandbox needs a look. Ledger is fine. Worth knowing: Disk." in out[1] and "Needs a look" in out[1]
    assert out[2] is None


def test_a_state_and_a_level_are_never_colour_alone():
    src = _js("27c-oversight.js")
    for fn, table in (("ovState", "OV_STATE"), ("ovLevel", "OV_LEVEL")):
        body = src[src.index(f"function {fn}("):]
        assert f"kChip({table}[k]," in body[:body.index("\n")], f"{fn}: the word is in it"
    for word in ("OK", "Warning", "Problem", "Off", "Unknown", "Critical", "High", "Medium", "Low", "Info"):
        assert f"'{word}'" in src
    # the chart: a legend in words, each day's numbers to a pointer, a finger and a keyboard, and a list of them
    kit = _js("00l-kit.js")
    chart = kit[kit.index("function kDayBars("):]
    chart = chart[:chart.index("\n}\n")]
    assert "k-dbar-k" in chart and "c.onmouseenter=c.onfocus=c.onclick" in chart and "setAttribute('aria-label',say(d))" in chart
    assert "The same numbers as a list" in chart and "parts:['Allowed','Asked you','Refused']" in src


def test_the_shipped_bundle_carries_it():
    html = (ROOT / "agentos" / "ui" / "index.html").read_text()
    for needle in ("function oversightPulse(", "function ovGo(", "#ov-paused{position:fixed", "function kDayBars("):
        assert needle in html, needle
