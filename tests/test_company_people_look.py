"""Adding an agent to a company from anywhere, and a scene and a theme a company owns.

Asked for as "I should be able to add the agents to the company and when I change the company
in gui or sui the looks should change and the scene may be setup per company too, so I can
have a company with the scene of the mind but another one with the scene of Office".

What these defend:
- an agent is seated in a department of ANY company the person keeps, open or parked, and
  the department's desk gets them on its roster (it used to be written once, so somebody
  dragged into a room afterwards was never handed work);
- people belong to one company: somebody who works in another is refused with its name, and
  moved only when the person says so;
- a company's scene and theme are a closed set, park and come back with it, and '' means the
  desktop's own, which is what every company said before;
- the page asks the company first and the desktop second, and no agent tool sets any of it.
"""

import os
import re
import sys
import tempfile
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).parent.parent))
os.environ.setdefault("AGENTOS_HOME", tempfile.mkdtemp(prefix="agentos-test-home-"))

from agentos import company, fabric                                 # noqa: E402
from agentos.memory import Store                                     # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "agentos" / "ui" / "src"


def _tools():
    from agentos import tools
    return [t["name"] for t in tools.TOOL_SCHEMAS]


def _setup(cfg, store, ids, name):
    raw = company.from_words(name, ids)
    raw["company"].update(name=name)
    plan, _ = company.normalize(raw, _tools())
    return company.apply(cfg, store, plan, {"mail": True, "calendar": True}, talk=False)


@pytest.fixture()
def two(tmp_path):
    """Brightdesk (parked, with Sales and Finance) and Forgeline (open, with Production)."""
    cfg, store = {"agent_name": "Aria"}, Store(tmp_path / "a.db")
    _setup(cfg, store, ["sales", "finance"], "Brightdesk")
    company.create(cfg, store, "Forgeline", "a metal parts maker", surface="gui")
    _setup(cfg, store, ["production"], "Forgeline")
    store.save_subagent({"name": "nia", "soul": "You write clearly.", "tools": ["recall"]})
    rows = {c["name"]: c for c in company.companies(cfg)}
    return cfg, store, rows["Brightdesk"]["id"], rows["Forgeline"]["id"]


def _members(cfg, store, cid, dept):
    return next(d for d in company.departments_of(cfg, store, cid) if d["name"] == dept)["members"]


def _roster(store, desk):
    return [r["subagent"] for r in store.get_flow(desk)["roster"]]


# ---- people ------------------------------------------------------------------------------------

def test_an_agent_joins_a_department_of_the_open_company_and_its_desk(two):
    cfg, store, bright, forge = two
    got = company.add_person(cfg, store, "", "@Nia", "Production", title="Writes the reports")
    assert got["agent"] == "nia" and got["department"] == "Production" and got["on_desk"]
    assert "nia" in _members(cfg, store, forge, "Production")
    assert "nia" in _roster(store, got["desk"])
    d = next(d for d in company.departments(cfg, store) if d["name"] == "Production")
    assert d["titles"]["nia"] == "Writes the reports"
    assert company.where_is(cfg, store, "nia") == {"id": forge, "name": "Forgeline",
                                                  "department": "Production", "active": True}


def test_a_parked_company_takes_somebody_without_being_opened(two):
    cfg, store, bright, forge = two
    got = company.add_person(cfg, store, bright, "nia", "Sales")
    assert got["company"] == "Brightdesk" and "nia" in _members(cfg, store, bright, "Sales")
    assert "nia" in _roster(store, "sales-desk")
    assert company.profile(cfg)["name"] == "Forgeline", "the open company is still the open one"
    assert "nia" not in {m for d in company.departments(cfg, store) for m in d["members"]}


def test_somebody_from_another_company_is_refused_by_name_and_moved_only_when_said(two):
    cfg, store, bright, forge = two
    with pytest.raises(company.WorksElsewhere) as e:
        company.add_person(cfg, store, forge, "sales-lead", "Production")
    assert e.value.company == "Brightdesk" and "works in Brightdesk" in str(e.value)
    assert "sales-lead" in _members(cfg, store, bright, "Sales"), "nothing moved"
    got = company.add_person(cfg, store, forge, "sales-lead", "Production", move=True)
    assert got["moved"] and "left Brightdesk" in got["moved"][0]
    assert "sales-lead" not in _members(cfg, store, bright, "Sales")
    assert "sales-lead" in _members(cfg, store, forge, "Production")
    assert "sales-lead" in _roster(store, got["desk"])


def test_moving_between_rooms_of_one_company_moves_the_desk_too(two):
    cfg, store, bright, forge = two
    company.add_person(cfg, store, bright, "nia", "Sales")
    company.add_person(cfg, store, bright, "nia", "Finance")
    assert "nia" not in _members(cfg, store, bright, "Sales") and "nia" in _members(cfg, store, bright, "Finance")
    assert "nia" not in _roster(store, "sales-desk") and "nia" in _roster(store, "finance-desk")


def test_a_new_department_is_made_and_a_wrong_name_is_a_sentence(two):
    cfg, store, bright, forge = two
    got = company.add_person(cfg, store, forge, "nia", "Writing")
    assert got["department"] == "Writing" and got["desk"] == "forgeline-writing-desk" and got["on_desk"], "a department without a desk can't be given work"
    assert not store.get_flow("forgeline-writing-desk")["enabled"]
    with pytest.raises(ValueError) as e:
        company.add_person(cfg, store, forge, "nobody-here", "Writing")
    assert "no agent called" in str(e.value)
    with pytest.raises(ValueError):
        company.add_person(cfg, store, forge, company.AUDITOR, "Writing")
    with pytest.raises(ValueError):
        company.add_person(cfg, store, forge, "nia", "")
    with pytest.raises(KeyError):
        company.add_person(cfg, store, "c_nope0000", "nia", "Writing")


def test_leaving_takes_them_off_the_desk_and_a_desk_is_never_left_empty(two):
    cfg, store, bright, forge = two
    company.add_person(cfg, store, bright, "nia", "Sales")
    out = company.remove_person(cfg, store, bright, "nia")
    assert out["department"] == "Sales" and not out["desk"]
    assert "nia" not in _members(cfg, store, bright, "Sales") and "nia" not in _roster(store, "sales-desk")
    assert store.get_subagent("nia"), "they are still an agent, in no company"
    assert company.where_is(cfg, store, "nia") is None
    # the last one on a desk leaves the room and stays on the roster, and that is said
    for name in list(_roster(store, "sales-desk"))[1:]:
        company.remove_person(cfg, store, bright, name)
    last = _roster(store, "sales-desk")[0]
    out = company.remove_person(cfg, store, bright, last)
    assert "nobody" in out["desk"] and _roster(store, "sales-desk") == [last]
    with pytest.raises(ValueError):
        company.remove_person(cfg, store, bright, "nia")


def test_a_desk_that_is_on_gives_the_new_person_its_permissions(two):
    from agentos import flows
    cfg, store, bright, forge = two
    flows.set_enabled(store, "sales-desk", True)
    company.add_person(cfg, store, bright, "nia", "Sales")
    rows = store.db.execute("SELECT principal_id FROM grants WHERE source_ref='flow:sales-desk' "
                            "AND revoked_at IS NULL").fetchall()
    assert any("nia" in str(r[0]) for r in rows), "the desk's consent covers who is on it now"
    company.remove_person(cfg, store, bright, "nia")
    rows = store.db.execute("SELECT principal_id FROM grants WHERE source_ref='flow:sales-desk' "
                            "AND revoked_at IS NULL").fetchall()
    assert not any("nia" in str(r[0]) for r in rows)


# ---- the company's own desktop -----------------------------------------------------------------

def test_a_company_owns_a_scene_and_a_theme_and_they_park_with_it(two):
    cfg, store, bright, forge = two
    assert not any(c["scene"] for c in company.companies(cfg)), "no scene for every desktop until one is asked for"
    company.set_desktop(cfg, forge, {"scene": "Mind", "theme": "nova"})
    company.set_desktop(cfg, bright, {"scene": "office"})
    rows = {c["name"]: c for c in company.companies(cfg)}
    assert (rows["Forgeline"]["scene"], rows["Forgeline"]["theme"]) == ("mind", "nova")
    assert (rows["Brightdesk"]["scene"], rows["Brightdesk"]["theme"]) == ("office", "")
    company.switch(cfg, store, bright)
    rows = {c["name"]: c for c in company.companies(cfg)}
    assert rows["Brightdesk"]["active"] and rows["Brightdesk"]["scene"] == "office"
    assert rows["Forgeline"]["scene"] == "mind" and rows["Forgeline"]["theme"] == "nova"
    # handed back to the desktop
    got = company.set_desktop(cfg, bright, {"scene": "desktop"})
    assert got["scene"] == "" and cfg["company"]["desktop"] == {"kept": True}, "chosen, so it is never given a look again"


def test_a_scene_is_a_closed_set_and_a_stored_wrong_one_reads_as_none(two):
    cfg, store, bright, forge = two
    with pytest.raises(ValueError) as e:
        company.set_desktop(cfg, forge, {"scene": "volcano"})
    assert "Town" in str(e.value) and "Mind" in str(e.value)
    with pytest.raises(ValueError):
        company.set_desktop(cfg, forge, {"theme": "<script>"})
    with pytest.raises(KeyError):
        company.set_desktop(cfg, "c_nope0000", {"scene": "mind"})
    assert company.desktop_of({"desktop": {"scene": "volcano", "theme": "x" * 80}}) == company.desktop_of({})
    assert company.desktop_of({"desktop": "mind"}) == {"scene": "", "theme": "", "world": "", "scenes": {}, "kept": False}
    assert company.desktop_of({"desktop": {"scenes": {"1": "mind", "2": "volcano", "x": "hq", "12": "hq"}}})["scenes"] == {"1": "mind"}
    with pytest.raises(ValueError):
        company.set_desktop(cfg, forge, {"scene": "mind", "desk": "12"})


def test_the_scenes_are_the_pages_own_list():
    js = (SRC / "js" / "01b-immersive.js").read_text()
    m = re.search(r"var IMMERSIVE_SCENES=\[([^\]]+)\]", js)
    page = re.findall(r"'([a-z]+)'", m.group(1))
    assert tuple(page) == company.SCENES
    names = dict(re.findall(r"(\w+):'([^']+)'", re.search(r"var IMMERSIVE_NAMES=\{([^}]+)\}", js).group(1)))
    assert names == company.SCENE_NAMES


def test_no_agent_tool_sets_a_companys_desktop_or_seats_people_in_another_company():
    from agentos import tools
    src = (ROOT / "agentos" / "tools.py").read_text()
    assert "set_desktop" not in src and "add_person" not in src and "remove_person" not in src
    assert "company" not in tools.CONFIG_SAFE_KEYS


# ---- the page ----------------------------------------------------------------------------------

def _node(script: str) -> str:
    import subprocess
    r = subprocess.run(["node", "-e", script], capture_output=True, text=True, timeout=60)
    assert r.returncode == 0, r.stderr
    return r.stdout.strip()


def test_the_open_companys_scene_comes_before_the_desktops_and_a_pick_is_the_companys():
    """The page's own functions, run in Node with a stand-in browser."""
    js = (SRC / "js" / "01b-immersive.js").read_text()
    start, end = js.index("var COLOOK="), js.index("function immersiveSceneKey(n){")
    block = js[start:end]
    script = r"""
const store={'immersive.scene':'island'};
const localStorage={getItem:k=>k in store?store[k]:null,setItem:(k,v)=>{store[k]=String(v)},removeItem:k=>{delete store[k]}};
const IMMERSIVE_SCENES=['aurora','movement','crew','office','hq','world','mind','island','devices','apps'];
const IMMERSIVE={on:true,scene:'island',chosen:true};
let applied=0,puts=[];
function deskNow(){return 1}
function applyImmersive(){applied++}
function immersiveSceneNow(){const co=companyScene();return co||IMMERSIVE.scene}
async function fetch(url,o){puts.push([url,JSON.parse(o.body)]);return {ok:true,json:async()=>({ok:true})}}
""" + block + r"""
const out=[];
out.push(immersiveSceneNow());                      // no company scene: the desktop's own
companyLookSet({id:'c_1',name:'Forgeline',scene:'mind',theme:''});
out.push(immersiveSceneNow(),applied,companyOwns('scene'),companyOwns('theme'));
companyLookSet({id:'c_2',name:'Brightdesk',scene:'volcano',theme:''});   // a scene this page has not got
out.push(immersiveSceneNow(),companyOwns('scene'));
companyLookSet({id:'c_2',name:'Brightdesk',scene:'',theme:''});
out.push(immersiveSceneNow(),JSON.parse(store['company.look']).name);
companyLookSet(null);
out.push(store['company.look']);
companyLookSet({id:'c_3',name:'Clay Room',scenes:{1:'mind',2:'hq'},theme:'nova'},true);     // kept as it was left
const left=[immersiveSceneNow(),companyKeeps(),companyOwns('scene')];
companyLookSet({id:'c_3',name:'Clay Room',scenes:{2:'hq'}},false);left.push(immersiveSceneNow(),companyKeeps());
(async()=>{COLOOK={id:'c_1',name:'Forgeline',scene:'mind',theme:''};await companyDesktopPut({scene:'office'});
  out.push(puts[0],left);console.log(JSON.stringify(out))})();
"""
    import json
    got = json.loads(_node(script))
    assert got[0] == "island"
    assert got[1:5] == ["mind", 1, True, False]
    assert got[5:7] == ["island", False], "an unknown scene reads as none, never as a blank desktop"
    assert got[7:9] == ["island", "Brightdesk"]
    assert got[9] == "{}"
    assert got[10] == ["/api/companies/desktop", {"id": "c_1", "scene": "office"}]
    assert got[11] == ["mind", True, True, "island", False], "each desktop's own scene; with one company a pick is the desktop's"
    # and the real function asks the company first
    now = js[js.index("function immersiveSceneNow(){"):js.index("/* Another desktop came to the front")]
    assert "const co=companyScene();if(co)s=co;" in now
    assert now.index("companyScene()") < now.index("phoneOn()"), "a phone and a small screen still have the last word"
    pick = js[js.index("function setImmersiveScene(scene){"):js.index("function immersiveWinChange")]
    assert "if(companyScene()||companyKeeps()){" in pick and "companyDesktopPut(all?{scene}:{scene,desk:String(n)})" in pick


def test_the_faces_are_there_and_names_are_drawn_as_text():
    sp = (SRC / "js" / "12a-spaces.js").read_text()
    dlg = sp[sp.index("function spcoPeople("):sp.index("async function spcoOpen(")]
    assert "/api/companies/person" in dlg and "/api/companies/person/remove" in dlg and "move:true" in dlg
    # the only markup written is the one painter's face; every name and title is a text node
    assert dlg.count("innerHTML") == 1 and "face.innerHTML=spcoFace(name)" in dlg
    co = (SRC / "js" / "11k-companies.js").read_text()
    assert 'id="co-s-scene"' in co and 'id="co-s-theme"' in co and "/api/companies/desktop" in co
    dk = (SRC / "js" / "03-virtual-desktops.js").read_text()
    assert "Keep this scene for" in dk and "const keep={scene:cb.checked?now:''}" in dk and "companyDesktopPut(keep)" in dk
    ws = (SRC / "js" / "09-websocket.js").read_text()
    assert ws.count("companyLookLoad()") >= 2


def test_the_routes_seat_move_and_set_the_desktop(tmp_path):
    from fastapi.testclient import TestClient
    from agentos import server as servermod
    with TestClient(servermod.app) as c:
        st = servermod.state
        cfg, store = st["cfg"], st["store"]
        keep = {k: cfg.get(k) for k in ("company", "office", "companies", "spaces")}
        agents0 = {a["name"] for a in store.list_subagents()}
        flows0 = {f["name"] for f in store.list_flows()}
        try:
            for k in keep:
                cfg.pop(k, None)
            fabric.seed_builtins({}, store)
            _setup(cfg, store, ["sales"], "Lookco")
            store.save_subagent({"name": "nia-look", "soul": "You write clearly.", "tools": ["recall"]})
            r = c.put("/api/companies/person", json={"agent": "nia-look", "department": "Sales"})
            assert r.status_code == 200 and r.json()["department"] == "Sales", r.text
            assert c.put("/api/companies/person", json={"agent": "nobody-here", "department": "Sales"}).status_code == 400
            assert c.put("/api/companies/person", json={"id": "c_nope0000", "agent": "nia-look", "department": "Sales"}).status_code == 404
            r = c.put("/api/companies/desktop", json={"scene": "Mind"})
            assert r.status_code == 200 and r.json()["company"]["scene"] == "mind"
            rows = c.get("/api/companies").json()["companies"]
            assert rows[0]["scene"] == "mind" and rows[0]["active"]
            assert c.put("/api/companies/desktop", json={"scene": "volcano"}).status_code == 400
            assert c.put("/api/companies/desktop", json={}).status_code == 400
            r = c.post("/api/companies/person/remove", json={"agent": "nia-look"})
            assert r.status_code == 200
            acts = {x[0] for x in store.db.execute(
                "SELECT action FROM audit WHERE action IN ('company.people','company.desktop')").fetchall()}
            assert acts == {"company.people", "company.desktop"}
        finally:
            # the suite shares this server's home: leave it as it was found
            for f in store.list_flows():
                if f["name"] not in flows0:
                    store.delete_flow(f["id"])
            for a in store.list_subagents():
                if a["name"] not in agents0:
                    store.delete_subagent(a["id"])
            for k, v in keep.items():
                if v is None:
                    cfg.pop(k, None)
                else:
                    cfg[k] = v
            servermod.cfgmod.save_config(cfg)
