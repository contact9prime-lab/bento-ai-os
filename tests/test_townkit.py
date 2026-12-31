"""Towns you keep, open and pass on (townkit.py, 24th-towns.js) and how a town looks (office.clean_look).

What holds: a file is read through the closed sets and carries nothing of anybody's company; a town
with no look is drawn as before; every ready-made town obeys the game's own rule for what fits; opening
one leaves the people where they are and keeps an exact way back; no agent can open one."""
import copy
import json
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

from agentos import office, town, townkit

ROOT = Path(__file__).resolve().parents[1]
JS = ROOT / "agentos" / "ui" / "src" / "js"
ISLAND, SHEET = (JS / "24t-island.js").read_text(), (JS / "24th-towns.js").read_text()
DEPTS = [{"name": "Secret Lab", "color": "sky", "members": []}]


class Store:
    def __init__(self, folder):
        self.path = str(folder / "agentos.db")

    def list_subagents(self, *a, **k):
        return []

    def list_apps(self, *a, **k):
        return []


def _new(folder):
    folder.mkdir(exist_ok=True)
    return folder


@pytest.fixture
def here(tmp_path, monkeypatch):
    monkeypatch.setattr(office, "agents", lambda store: [])
    return {"company": {"id": "aa"}, "office": {"name": "Acme HQ", "departments": DEPTS,
                                                "island": {"houses": {"Secret Lab": 5}, "trees": "lots"}}}, Store(tmp_path)


def _node(script, *args):
    node = shutil.which("node")
    if not node:
        pytest.skip("node is not installed here")
    r = subprocess.run([node, "-e", script, *map(str, args)], capture_output=True, text=True, timeout=60)
    assert r.returncode == 0, r.stderr[-1500:]
    return json.loads(r.stdout)


# ---- how a town looks ----------------------------------------------------------------

def test_the_look_is_a_closed_set():
    good = {"house": "cube", "mark": "keep", "roof": "#AABBCC", "wall": ""}
    assert office.clean_look(good) == ({"house": "cube", "mark": "keep", "roof": "#aabbcc"}, [])
    for bad in ({"house": "igloo"}, {"roof": "red"}, {"roof": "#fff;x:url(//e)"}, {"sky": "#ffffff"}, "blue"):
        with pytest.raises(ValueError):
            office.clean_look(bad)
    kept, lost = office.clean_look({"house": "igloo", "roof": "#aabbcc", "wall": ["x"]}, strict=False)
    assert kept == {"roof": "#aabbcc"} and lost == ["house", "wall"]
    assert "look" not in office.current({})["island"]                     # a town nobody dressed says nothing


def test_undo_takes_a_look_away_again(here):
    cfg, st = here
    before = office.current_of({"office": office.current(cfg)})
    office.save(cfg, st, {"island": {"look": {"roof": "#aabbcc"}}})
    assert office.current(cfg)["island"]["look"] == {"roof": "#aabbcc"}
    assert office.current(cfg)["island"]["houses"] == {"Secret Lab": 5}
    office.save(cfg, st, before)
    assert "look" not in office.current(cfg)["island"]


def test_words_and_the_designer_can_dress_a_town():
    got = office.from_words("a desert outpost")
    assert got["island"]["setting"] == "island" and got["island"]["look"]["house"] == "cube"
    assert office.from_words("a snowy castle")["island"]["setting"] == "castle"      # the place named, in that look
    patch, dropped = office.read_design('{"island": {"look": {"roof": "#112233", "house": "igloo"}}}', [])
    assert patch["island"] == {"look": {"roof": "#112233"}} and dropped == ["town house"]
    assert office.read_design('{"island": {"look": {}}}', [])[0]["island"] == {"look": {}}
    assert '"look": {"house": one of cottage|cube' in office.design_prompt("x", {"agents": [], "office": office.current({})})[1]


def test_the_page_draws_every_part_and_nothing_changes_without_a_look():
    cut = ISLAND[ISLAND.index("var ISL_SETS={"):ISLAND.index("/* The hour the town is lit for")]
    got = _node(cut + ";const p=JSON.parse(process.argv[1]),o={};"
                "o.same=Object.keys(ISL_SETS).every(s=>islSetOf({setting:s})===ISL_SETS[s]&&islSetOf({setting:s,look:{}})===ISL_SETS[s]);"
                "o.house=Object.keys(p.house).every(h=>{const S=islSetOf({setting:'canals',look:{house:h}});return S.house===h&&S.shell&&S.carrier==='gondola'});"
                "o.mark=Object.keys(p.mark).every(m=>islSetOf({look:{mark:m}}).mark===m);o.tree=Object.keys(p.tree).every(t=>islSetOf({look:{tree:t}}).tree===t);"
                "const S=islSetOf({look:{ground:'#e8eef3',path:'#a3abb8',water:'#8fc3d6',roof:'x\"><img>',wall:'#ffffff'}});"
                "o.hex=['grass','path','cliff'].flatMap(k=>S[k]).concat(S.sand,S.bed,S.deep,S.shallow,S.nDeep,S.nShallow,S.stone).every(c=>/^#[0-9a-f]{6}$/.test(c));"
                "o.bad=S.roof===undefined;o.clean=ISL_SETS.island.wall===undefined;console.log(JSON.stringify(o))", json.dumps(office.LOOK_PARTS))
    assert all(got.values()), got
    # one row is read by everything in the picture: no painter goes back to the setting's own
    for f in ("24t-island.js", "24tb-townlook.js", "24td-townbuild.js", "24tj-towngrand.js", "24tl-townviews.js"):
        assert "ISL_SETS[ISL.set]" not in (JS / f).read_text().replace("return ISL.SET||ISL_SETS[ISL.set]", "")


def test_a_view_is_a_place_to_stand_and_only_who_asks_gets_one():
    """`look.view`: the same names in Python and in the page, any of them with any setting, and a
    town that never chose one is not grand, whatever else it wears."""
    views = (JS / "24tl-townviews.js").read_text()
    cut = (ISLAND[ISLAND.index("var ISL_SETS={"):ISLAND.index("/* The hour the town is lit for")]
           + views[views.index("var GV={"):views.index("function gvCyl")])
    got = _node(cut + ";const v=JSON.parse(process.argv[1]),o={};"
                "o.names=JSON.stringify(Object.keys(GV).filter(k=>k!=='ember').sort())===JSON.stringify(v.slice().sort());"
                "o.any=v.every(w=>Object.keys(ISL_SETS).every(s=>{const S=islSetOf({setting:s,look:{view:w}});return S.grand===1&&S.view===w&&S.own.hour===GV[w].hour&&S.house}));"
                "o.hours=new Set(v.map(w=>GV[w].hour)).size===v.length;"
                "o.worn=(S=>S.roof==='#112233'&&S.house==='cube')(islSetOf({setting:'islands',look:{view:'bay',roof:'#112233',house:'cube'}}));"
                "o.plain=Object.keys(ISL_SETS).filter(s=>s!=='citadel').every(s=>!islSetOf({setting:s,look:{roof:'#112233',house:'cube'}}).grand);"
                "o.junk=!islSetOf({setting:'islands',look:{view:'__proto__'}}).grand;console.log(JSON.stringify(o))", json.dumps(list(office.LOOK_PARTS["view"])))
    assert all(got.values()), got
    worn = {k: t["look"].get("view") for k, t in office.THEMES.items()}
    assert worn.pop("emberwick") is None and sorted(worn.values()) == sorted(office.LOOK_PARTS["view"])      # one each


# ---- the file ------------------------------------------------------------------------

def test_only_the_place_travels(here):
    cfg, st = here
    town.save(cfg, st, {"items": [{"t": "hall", "x": 0, "z": 0, "a": 1, "hp": 9}, {"t": "well", "x": 1, "z": 1, "a": 0}],
                        "paths": [[0, 0, .3, 0], [1, 1, .3, 1]], "rooms": {"dept:Secret Lab": [5, 5]},
                        "game": {"age": 2, "stock": {"gold": 777}, "day": 41}}, start=True)
    pkg, left = townkit.export(cfg, st)
    text = json.dumps(pkg)
    for private in ("Secret Lab", "Acme", "777", "41", '"hp"', "rooms", "houses", "company"):
        assert private not in text
    assert [i["t"] for i in pkg["town"]["items"]] == ["hall"] and len(pkg["town"]["paths"]) == 1 and pkg["age"] == 2
    assert "2 pieces that stood among somebody's departments" in left[0]


def test_a_file_is_read_field_by_field(here):
    _, st = here
    row, left = townkit.add(st, json.dumps({
        "format": townkit.FORMAT, "name": "  <b>Bay</b>\n", "blurb": 5, "age": True, "seed": "x", "run": "rm -rf",
        "place": {"setting": "moon", "trees": "lots", "look": {"roof": "url(x)", "mark": "keep"}, "houses": {"X": 3}},
        "town": {"items": [{"t": "rocket", "x": 0, "z": 0, "a": 1}, {"t": "tree", "x": 0, "z": 0, "a": 1, "note": "hi"}]}}))
    pkg = row["pkg"]
    assert pkg["place"] == {"setting": "island", "trees": "lots", "train": True, "look": {"mark": "keep"}}
    assert set(pkg) == {"format", "name", "blurb", "place", "town", "age", "seed"} and pkg["age"] == 1
    assert pkg["town"]["items"] == [{"t": "tree", "x": 0.0, "z": 0.0, "r": 0.0, "a": 1}]
    assert "its setting" in left and "its roof" in left and any("1 piece " in x for x in left)
    for bad in ("nonsense", "[1]", {"format": "bento-scene/1", "name": "x"}, {"format": townkit.FORMAT}, "x" * (townkit.MAX_BYTES + 1), "[" * 200000):
        with pytest.raises(ValueError):
            townkit.read(bad)


def test_the_shelf_has_an_end_and_what_ships_stays(here):
    cfg, st = here
    pkg = townkit.starters()["frostlight"]
    a, _ = townkit.add(st, pkg)
    b, _ = townkit.add(st, pkg)
    assert (a["pkg"]["name"], b["pkg"]["name"]) == ("Frostlight 2", "Frostlight 3")
    with pytest.raises(ValueError, match="ships with Bento"):
        townkit.remove(st, "Frostlight")
    assert townkit.remove(st, a["id"]) == "Frostlight 2"
    for _ in range(townkit.MAX_TOWNS - 1):
        townkit.add(st, pkg)
    with pytest.raises(ValueError, match="Remove one first"):
        townkit.add(st, pkg)


# ---- opening one ---------------------------------------------------------------------

def test_opening_one_moves_the_office_and_the_way_back_is_exact(here):
    cfg, st = here
    town.save(cfg, st, {"items": [{"t": "well", "x": 1, "z": 1, "a": 0}], "rooms": {"dept:Secret Lab": [5, 5]},
                        "game": {"age": 3, "stock": {"gold": 7}}}, start=True)
    was, stood = office.current(cfg), {k: town.load(cfg, st)[k] for k in town.blank()}
    assert townkit.unkept(cfg, st)
    townkit.use(cfg, st, "Rosewall")
    now, t = office.current(cfg), town.load(cfg, st)
    assert now["look"] == "island" and now["island"]["setting"] == "castle" and now["island"]["look"]["wall"] == "#e2b0a4"
    assert now["departments"] == was["departments"] and now["island"]["houses"] == {"Secret Lab": 5}
    assert t["rooms"] == stood["rooms"] and t["game"]["age"] == 2 and not townkit.unkept(cfg, st)
    townkit.use(cfg, st, "Frostlight")                                # looking through the shelf keeps the FIRST way back
    assert townkit.undo(cfg, st) and office.current(cfg) == was
    assert {k: town.load(cfg, st)[k] for k in town.blank()} == stood
    assert townkit.undo(cfg, st) and office.current(cfg)["island"]["setting"] == "forest"      # and it swaps


def test_a_town_built_on_since_becomes_the_way_back(here):
    cfg, st = here
    townkit.use(cfg, st, "Rosewall")
    town.save(cfg, st, {"items": [{"t": "tree", "x": 0, "z": 0, "a": 1}]}, force=True)
    assert townkit.unkept(cfg, st)
    townkit.keep(cfg, st, "Mine")
    assert not townkit.unkept(cfg, st)
    townkit.use(cfg, st, "Frostlight")
    townkit.undo(cfg, st)
    assert [i["t"] for i in town.load(cfg, st)["items"]] == ["tree"]
    other = {**cfg, "company": {"id": "bb"}}
    assert not townkit.view(other, st)["undo"]                        # each company has its own way back


def test_every_ready_made_town_fits_by_the_games_own_rule():
    towns = {k: townkit.read(p) for k, p in townkit.starters().items()}
    assert all(not left for _, left in towns.values())
    out = _node("""const fs=require('fs'),vm=require('vm');const a=JSON.parse(fs.readFileSync(0,'utf8')),c={console,Math};vm.createContext(c);
      vm.runInContext(fs.readFileSync(process.argv[1],'utf8'),c);c.TG_T=a.table;const L=JSON.parse(process.argv[2]),bad=[];
      for(const [k,t] of Object.entries(a.towns)){const [w,d]=L[t.age],s=.70711,W={dist:(x,z)=>{const p=Math.abs(s*(x-z)),q=Math.abs(s*(x+z)-(d-L[0][1]));
          const e=Math.hypot(Math.max(0,p-w+1),Math.max(0,q-d+1))-1;return e}},G={items:[]};
        for(const i of t.town.items){const why=c.tgFits(G,W,i.t,i.x,i.z,i.r);if(why)bad.push([k,i.t,i.x,i.z,why]);G.items.push(i)}}
      console.log(JSON.stringify(bad))""".replace("fs.readFileSync(0,'utf8')", "process.argv[3]"),
                JS / "24tc-towngame.js", re.search(r"var TG_LAND=(\[\[.*?\]\]);", (JS / "24td-townbuild.js").read_text())[1],
                json.dumps({"table": town.table(), "towns": {k: v[0] for k, v in towns.items()}}))
    assert out == []
    # the castle is a place to put your own town in: opening it keeps what somebody built
    assert [k for k, (p, _) in towns.items() if townkit.is_look(p)] == ["emberwick", "highstair"]
    for k, (p, _) in towns.items():
        if townkit.is_look(p):
            continue
        kinds = [i["t"] for i in p["town"]["items"]]
        assert kinds[0] == "hall" and kinds.count("house") >= 10, k


# ---- the doors -----------------------------------------------------------------------

def test_the_terminal_does_all_of_it(tmp_path):
    env = {**os.environ, "AGENTOS_HOME": str(tmp_path), "NO_COLOR": "1", "AGENTOS_VAULT_KEYRING": "0"}

    def run(*a):
        return subprocess.run([sys.executable, "-m", "agentos", "office", *a], cwd=ROOT, env=env, capture_output=True, text=True, timeout=60)
    (tmp_path / "config.json").write_text("{}")
    f = tmp_path / "t.json"
    assert "Lantern Bay" in run("towns").stdout
    assert run("towns", "use", "lantern", "bay").returncode == 0
    assert run("towns", "export", "now", str(f)).returncode == 0 and json.loads(f.read_text())["format"] == townkit.FORMAT
    assert run("towns", "export", "now", str(f)).returncode != 0                       # never over a file
    r = run("towns", "add", str(f))
    assert "My town is on the shelf" in r.stdout, r.stderr
    r = run("island", "look", "roof", "#112233")
    assert "roof #112233" in r.stdout, r.stderr
    assert run("island", "look", "roof", "red").returncode != 0
    assert run("towns", "undo").returncode == 0


def test_no_agent_opens_a_town_and_names_are_only_text():
    assert "townkit" not in (ROOT / "agentos/tools.py").read_text()
    # the one innerHTML in the sheet is the little picture, which takes the place and never a name
    assert SHEET.count("innerHTML") == 1 and "pic.innerHTML=twPic(t.place)" in SHEET
    pic = SHEET[SHEET.index("function twPic("):SHEET.index("function twCard(")]
    assert ".name" not in pic and ".blurb" not in pic


def test_the_agents_tool_names_every_part_and_colour():
    # the catalogue has a budget (test_toolscope_usage), so the choices are in the tool's own answer
    from agentos.tools import TOOL_SCHEMAS
    said = next(t for t in TOOL_SCHEMAS if t["name"] == "set_office")["parameters"]["properties"]["island"]["properties"]["look"]["description"]
    assert all(w in said for w in (*office.LOOK_PARTS, *office.LOOK_COLORS))
    assert "of.LOOK_PARTS.items()" in (ROOT / "agentos/tools.py").read_text()


def _built(cfg, store):
    from agentos import town
    t = town.blank()
    t["items"] = copy.deepcopy(townkit.starters()["rosewall"]["town"]["items"][:9])
    town.save(cfg, store, t, start=True, force=True)
    return town.load(cfg, store)["items"]


def test_a_look_changes_how_it_looks_and_keeps_what_is_built(tmp_path):
    from agentos import town
    cfg, store = {"office": {"look": "island"}}, Store(tmp_path)
    items = _built(cfg, store)
    first = copy.deepcopy(office.current(cfg)["island"])
    townkit.use(cfg, store, "frostlight", look=True)
    assert town.load(cfg, store)["items"] == items
    assert office.current(cfg)["island"]["look"] == townkit.starters()["frostlight"]["place"]["look"]
    # what is built after a look stays when the look is undone
    t = town.load(cfg, store)
    town.save(cfg, store, {**{k: t[k] for k in town.blank()}, "items": t["items"][:5]}, start=True, force=True)
    assert townkit.undo(cfg, store) and office.current(cfg)["island"] == first
    assert len(town.load(cfg, store)["items"]) == 5
    # a look and then a whole town: the way back still has what was built
    townkit.use(cfg, store, "frostlight", look=True)
    townkit.use(cfg, store, "rosewall")
    assert len(town.load(cfg, store)["items"]) > 5
    assert townkit.undo(cfg, store) and len(town.load(cfg, store)["items"]) == 5


def test_a_kept_look_has_nothing_built_in_it_and_says_so(tmp_path):
    cfg, store = {"office": {"look": "island"}}, Store(tmp_path)
    _built(cfg, store)
    office.save(cfg, store, {"island": {"look": {"roof": "#4fb79a"}}})
    row, _ = townkit.keep(cfg, store, "Mint", look=True)
    assert townkit.is_look(row["pkg"]) and townkit.card(row)["skin"] and not row["pkg"]["town"]["items"]
    assert townkit.unkept(cfg, store), "keeping the look has not kept what is built"
    assert "keeps everything you built" in townkit.words(row["pkg"])[0]


def test_a_town_and_a_look_travel_through_the_registry(tmp_path):
    from agentos import appupdates, registryhub as hub
    cfg, store = {"office": {"look": "island"}, "agent_name": "zz-secret-name"}, Store(tmp_path)
    _built(cfg, store)
    with pytest.raises(hub.HubError, match="ships with Bento"):
        hub.package("town", store, cfg, name="rosewall")
    mine, _ = townkit.keep(cfg, store, "Our yard", "Nine houses")
    pkg = hub.package("town", store, cfg, name="Our yard")
    assert pkg["format"] == hub.KINDS["town"] == townkit.FORMAT and pkg["description"] == "Nine houses"
    assert "zz-secret-name" not in hub.text_of(pkg)
    assert [r["id"] for r in townkit.publishable(store)] == [mine["id"]]
    rep = hub.report("town", hub.text_of(pkg))
    assert rep["town_words"] and not [b for b in rep["blocking"] if "town can't" in b["what"]]
    assert hub.report("town", hub.text_of({**pkg, "place": {"setting": "atlantis"}}))["blocking"]
    # the other machine
    (tmp_path / "b").mkdir()
    cfg2, there = {}, Store(_new(tmp_path / "b"))
    got = {"kind": "town", "slug": "our-yard", "version": "1.0.0", "package": pkg, "name": "Our yard", "sha256": "a" * 64,
           "key_id": "k", "publisher": "ada"}
    pv = townkit.preview(there, pkg)
    out = hub.install_checked(got, there, cfg2)
    assert out["town"]["name"] == pv["name"] == "Our yard" and out["town"]["from"] == "registry"
    assert "island" not in str(cfg2), "getting one opens nothing"
    assert townkit.publishable(there) == [] and pytest.raises(hub.HubError, hub.package, "town", there, cfg2, name="Our yard")
    assert [r["kind"] for r in appupdates.installed(cfg2, there)] == ["town"]
    assert townkit.preview(there, pkg)["renamed"]
    newer = {**pkg, "blurb": "Ten now", "name": "Renamed by them"}
    up = hub.install_checked({**got, "version": "1.1.0", "package": newer}, there, cfg2, update=True)
    assert up["town"]["name"] == "Our yard" and up["town"]["blurb"] == "Ten now" and up["town"]["id"] == out["town"]["id"]
    townkit.remove(there, out["town"]["id"])
    assert appupdates.installed(cfg2, there) == []
