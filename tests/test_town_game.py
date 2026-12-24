"""The Town's game and its editor (town.py, 24tc to 24tf) and its off-duty agents (24tg).

What holds: whatever you leave is what is kept and drawn; a town is read field by field and belongs
to one company; the rules are plain code that a bot can play to the end; the game reaches no agent
and no work; and an agent out for a stroll is still at its desk as far as the Office is concerned."""
import json
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

from agentos import town

ROOT = Path(__file__).resolve().parents[1]
JS = ROOT / "agentos" / "ui" / "src" / "js"
RULES, BUILD, PLAY, HUD, STROLL = ((JS / n).read_text() for n in (
    "24tc-towngame.js", "24td-townbuild.js", "24te-townplay.js", "24tf-townhud.js", "24tg-townstroll.js"))
CSS = (ROOT / "agentos/ui/src/css/37b-townplay.css").read_text()


class Store:
    def __init__(self, folder):
        self.path = str(folder / "agentos.db")


def _node(script, *args):
    node = shutil.which("node")
    if not node:
        pytest.skip("node is not installed here")
    r = subprocess.run([node, "-e", script, *map(str, args)], capture_output=True, text=True, timeout=90, cwd=ROOT,
                       env={**os.environ, "BENTO_PY": sys.executable})
    assert r.returncode == 0, r.stderr[-1500:]
    return json.loads(r.stdout)


# ---- what is kept -------------------------------------------------------------------

def test_a_town_is_read_field_by_field():
    got, lost = town.clean({
        "items": [{"t": "hall", "x": 1, "z": 2, "r": .5, "a": 1}, {"t": "hall", "x": 3, "z": 3}, {"t": "rocket", "x": 0, "z": 0},
                  {"t": "house", "x": "here", "z": 0}, {"t": "house", "x": 1e9, "z": 0, "hp": 5, "p": .4, "note": "<img onerror=1>"}],
        "land": [[1, 1, .5, 1, 1], [1, 1, .5, 1, -1], [1]], "paths": [[0, 0, .3, 0]], "clear": "all",
        "rooms": {"dept:Sales": [10, -20], "../x": [0, 0], "dept:Y": ["a", 1]},
        "game": {"age": 99, "stock": {"food": -5, "gold": 10 ** 9}, "folk": {"food": 5000}, "guards": 500, "done": ["wood", "DROP TABLE"]}})
    assert [i["t"] for i in got["items"]] == ["hall", "house"]            # one hall, no rockets, no words for a place
    assert got["items"][1] == {"t": "house", "x": town.REACH, "z": 0.0, "r": 0.0, "a": 0, "hp": 5, "p": .4}
    assert [d[4] for d in got["land"]] == [1, -1] and len(got["paths"]) == 1 and got["clear"] == []
    assert got["rooms"] == {"dept:Sales": [10, -20]} and lost == 6
    g = got["game"]
    assert g["age"] == len(town.AGES) - 1 and g["stock"]["food"] == 0 and g["stock"]["gold"] == town.MAX_STOCK
    assert sum(g["folk"].values()) <= town.MAX_FOLK and g["guards"] == town.MAX_GUARDS and g["done"] == ["wood"]
    with pytest.raises(ValueError):
        town.clean([1, 2])
    many = {"items": [{"t": "tree", "x": 0, "z": 0}] * (town.MAX_ITEMS + 40)}
    assert len(town.clean(many)[0]["items"]) == town.MAX_ITEMS


def test_a_town_is_kept_per_company_and_the_one_before_comes_back(tmp_path):
    st, cfg = Store(tmp_path), {"company": {"id": "aa"}, "companies": {"bb": {}}}
    assert town.empty(town.load(cfg, st)) and town.load(cfg, st)["rev"] == 0
    one, _ = town.save(cfg, st, {"items": [{"t": "house", "x": 1, "z": 1}]}, base=0, start=True)
    assert one["rev"] == 1 and town.load(cfg, st)["company"] == "aa"
    with pytest.raises(town.Moved):                                      # another window saved meanwhile
        town.save(cfg, st, {"items": []}, base=0)
    town.save(cfg, st, {"items": [{"t": "house", "x": 1, "z": 1}, {"t": "well", "x": 3, "z": 1}]}, base=1, start=True)
    assert [i["t"] for i in town.restore(cfg, st)["items"]] == ["house"]
    assert len(town.restore(cfg, st)["items"]) == 2                       # asked again, it swaps back
    # played in one company, saved after the person opened another: it goes where it was built
    town.save({"company": {"id": "bb"}, "companies": {"aa": {}}}, st, {"items": [{"t": "tree", "x": 0, "z": 0}]}, force=True, company="aa")
    assert [i["t"] for i in town.load(cfg, st)["items"]] == ["tree"]
    assert town.empty(town.load({"company": {"id": "bb"}}, st))
    with pytest.raises(ValueError):
        town.save(cfg, st, {}, company="zz")
    (tmp_path / town.FILE).write_text("{not json")
    assert town.empty(town.load(cfg, st))                                 # a broken file is a town nobody built


def test_the_routes_keep_it_and_an_ending_is_one_ledger_row():
    from fastapi.testclient import TestClient
    from agentos import server
    h = {"origin": "http://localhost"}
    with TestClient(server.app, base_url="http://localhost") as c:
        v = c.get("/api/office").json()
        assert set(v["town_table"]["types"]) == set(town.TYPES) and "items" in v["town"]
        rows = lambda: [r for r in server.state["store"].audit_list(limit=60) if "town" in json.dumps(r)]       # noqa: E731
        n, base = len(rows()), v["town"]["rev"]
        t = {"items": [{"t": "house", "x": 1, "z": 1}, {"t": "nope", "x": 0, "z": 0}]}
        r = c.put("/api/office/town", json={"town": t, "base": base, "start": True}, headers=h).json()
        assert r["rev"] == base + 1 and r["dropped"] == 1 and len(rows()) == n      # every few seconds: no ledger row
        late = c.put("/api/office/town", json={"town": t, "base": base}, headers=h)
        assert late.status_code == 409 and late.json()["moved"]
        assert c.put("/api/office/town", json={"town": t, "base": base + 1, "final": True}, headers=h).status_code == 200
        assert len(rows()) == n + 1
        assert c.put("/api/office/town", json={"town": "x"}, headers=h).status_code == 400
        assert c.post("/api/office/town/undo", headers=h).json()["ok"]
        # an app's page has a null origin, and the town is the person's
        assert c.put("/api/office/town", json={"town": t}, headers={"origin": "null"}).status_code == 403


def test_no_agent_can_play_or_change_the_town():
    from agentos import tools
    names = json.dumps(tools.TOOL_SCHEMAS)
    assert "office/town" not in names and not re.search(r'"name": "[a-z_]*town', names)
    for m in ("tools.py", "agent.py", "fabric.py", "scheduler.py"):
        src = (ROOT / "agentos" / m).read_text()
        assert "import town" not in src and "town.save" not in src, m


# ---- the rules ----------------------------------------------------------------------

def test_a_bot_plays_a_camp_into_a_city():
    out = _node("""const b=require(process.argv[1]);const a=b.play(11),p=b.play(222,{peace:true});
      console.log(JSON.stringify([a,p]))""", ROOT / "packaging/dev/town-game/bot.js")
    war, peace = out
    for g in out:
        assert [x[0] for x in g["ages"]] == ["Village", "Town", "City"] and g["won"]
        assert 5 < g["won"] < 20, "a game to have in a coffee break"
        # what it hands over to be kept is a town this module takes whole
        assert town._game(g["saved"]) == {**g["saved"], "clock": town._n(g["saved"]["clock"], 0, 24, 1), "raid_in": town._game(g["saved"])["raid_in"]}
    assert war["raids"] >= 1 and peace["raids"] == 0 and not peace["ev"].get("raid")


def test_every_piece_has_a_drawing_and_the_rules_never_touch_the_page():
    draw = BUILD[BUILD.index("var TG_DRAW"):]
    for t in town.TYPES:
        assert re.search(rf"(^|[\s{{,]){t}(\(|:)", draw), f"{t} has no drawing"
    assert "document" not in RULES and "fetch(" not in RULES and "OFFICE" not in RULES and "OF3" not in RULES
    # only what a person built, in words of our own
    for word in ("Empires", "Dark Age", "Feudal", "Castle Age", "Imperial", "Town Center"):
        assert all(word not in s for s in (RULES, BUILD, PLAY, HUD, json.dumps(town.table()))), word


def test_the_game_starts_no_work_and_ends_by_keeping_what_stands():
    for src in (RULES, BUILD, PLAY, HUD):
        for m in re.findall(r"fetch\('([^']+)'", src):
            assert m in {"/api/office/town", "/api/office"}, m
        assert "officeWork(" not in src and "scenePulse(" not in src and "innerHTML" not in src
    leave = PLAY[PLAY.index("async function tgLeave"):PLAY.index("function tgHalt")]
    assert "tgPack()" in leave and "OFFICE.view.town=" in leave and "force:true" in leave
    assert "if(typeof tgHalt==='function')tgHalt()" in (JS / "24k-office3d.js").read_text()     # another scene: kept too
    moved = PLAY[PLAY.index("async function tgMoved"):PLAY.index("async function tgQuiet")]
    assert moved.index("if(!TG.on)return") < moved.index("tgPut(")                             # answered after leaving: nothing is saved over it
    # approvals, messages and dialogs are above it, and a window pauses it
    hidden = re.search(r"body\.tg-on :is\(([^)]*)\)", CSS).group(1)
    assert not {"#toasts", "#pops", ".ap-float", ".approval"} & {x.strip() for x in hidden.split(",")}
    assert "has-win" in PLAY[PLAY.index("function tgCovered"):][:400]


def test_the_game_is_drawn_at_the_games_rate():
    # the wait between frames has to use the rate the frame was judged by, or a game runs at the
    # sea's fifteen a second
    office = (JS / "24d-office.js").read_text()
    frame = office[office.index("function officeFrame("):office.index("function officeStep(")]
    assert "due=play?(OF3.hq?1/75:1/30)" in frame and "if(dt<due)" in frame and "(due-dt)*1000" in frame


def test_the_controls_fit_a_finger_and_a_window():
    assert "--tt:max(36px,var(--tap,36px))" in CSS and "container:town/size" in CSS
    assert re.search(r"\.tg-b\{min-height:var\(--tt\)", CSS) and re.search(r"\.tg-b\.ic\{width:var\(--tt\)", CSS)
    for f in ("openApp", "of3Door"):
        assert f"{f}(" not in RULES
    places = (JS / "05b-places.js").read_text()
    assert "tgOpen('play')" in places and "tgOpen('edit')" in places
    assert "tg-play" in (JS / "06-icon-layout.js").read_text()


def test_a_press_is_never_lost_to_a_redraw():
    # found by the live run: the stores change several times a second and each change redrew the buttons
    for f in ("tgHudPaint", "tgBarPaint", "tgSelPaint"):
        assert "TGU.held)return" in HUD[HUD.index(f"function {f}("):][:260], f
    for cls in ("'.tg-folk'",):
        assert f"tgFill(el.querySelector({cls})" in HUD
    assert "tgHold(el)" in HUD and "tagName==='SELECT'" in HUD


# ---- off duty -----------------------------------------------------------------------

_STROLL = """
const fs=require('fs'),vm=require('vm');let now=0,seed=5;const M=Object.create(Math);M.random=()=>{seed=(seed*16807)%2147483647;return seed/2147483647};
const c={console,Math:M,performance:{now:()=>now},OF3:{island:true,dirty:false,T:{Vector3:function(x,y,z){this.x=x;this.y=y;this.z=z}}},OF3_SLAB:.1,of3W:(x,y,z)=>({x:x/100,y:z,z:y/100}),
  of3Basis:()=>({d:{x:.5,y:.7,z:.5}}),OFFICE:{people:{}},ISL:{top:.1,houses:[{room:'dept:Sales',x:3,z:3,yaw:0},{room:'dept:Sales',x:4,z:3,yaw:0}],
  walk:{dist:(x,z)=>Math.hypot(x-3.5,z-3)-3,offRail:()=>true,solid:[{x:3.5,z:2.2,r:.4},{rect:{cx:1.2,cz:3,hx:.6,hz:.6}}]}}};
vm.createContext(c);vm.runInContext(fs.readFileSync(process.argv[1],'utf8'),c);
const room={kind:'dept',name:'Sales'},P=k=>c.OFFICE.people[k]={key:k,room,mode:'seat',x:900,y:900,label:k};
"""


def test_an_idle_agent_strolls_by_its_own_house_and_the_office_never_notices():
    out = _node(_STROLL + """
      P('bo');P('nora');P('ada').room={kind:'lounge',name:'Lounge'};let far=0,inside=0,ran=0,seen=0;
      const run=(s)=>{for(let i=0;i<s*20;i++){now+=50;c.islStroll(now,.05);for(const p of Object.values(c.OFFICE.people)){if(p.x!==900||p.y!==900)throw Error('the desk moved');
        const q=p.off;if(!q)continue;seen++;far=Math.max(far,Math.hypot(q.x-3.5,q.z-3));if(Math.hypot(q.x-3.5,q.z-2.2)<.4)inside++;if(q.move===2)ran++}}};
      run(90);const o=c.OFFICE.people,a=[!!o.bo.off,!!o.nora.off,!!o.ada.off],still=ran;
      o.bo.busy=now;run(2);const b=[!!o.bo.off,!!o.nora.off];o.bo.busy=0;run(3);const soon=!!o.bo.off;run(14);
      console.log(JSON.stringify({a,b,soon,later:!!o.bo.off,far,inside,still,ran,seen}))""", JS / "24tg-townstroll.js")
    assert out["a"] == [True, True, False]                # nobody without a house strolls
    assert out["b"] == [False, True] and out["ran"] > 0 and out["still"] == 0       # work comes: home at a run, within two seconds
    assert out["soon"] is False and out["later"] is True  # quiet for a while first, then out again
    assert out["far"] < 2.6 and out["inside"] == 0 and out["seen"] > 1000


def test_a_stroll_stops_for_reduced_motion_and_never_opens_a_building():
    out = _node(_STROLL + """
      c.OFFICE.static=true;P('bo');let moved=0;for(let i=0;i<1200;i++){now+=50;const q=c.OFFICE.people.bo.off,x=q&&q.x;c.islStroll(now,.05);if(q&&c.OFFICE.people.bo.off.x!==x)moved++}
      console.log(JSON.stringify({out:!!c.OFFICE.people.bo.off,moved}))""", JS / "24tg-townstroll.js")
    assert out == {"out": True, "moved": 0}
    want = (JS / "24t-island.js").read_text()
    want = want[want.index("function islShellWant"):want.index("function islShells(")]
    assert ".off" not in want
    assert "p.x=" not in STROLL and "p.y=" not in STROLL and "officeWork" not in STROLL
    assert "off duty" in STROLL
