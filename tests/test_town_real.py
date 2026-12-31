"""The Town drawn like a photograph (24to-townreal.js), and what a department brings to a town (office.brings, 24tp-towngrow.js)."""
import json
import re
import shutil
import subprocess
from pathlib import Path

import pytest

from agentos import office, townkit

ROOT = Path(__file__).resolve().parents[1]
JS = ROOT / "agentos/ui/src/js"
REAL, GROW, BUILD = ((JS / n).read_text() for n in ("24to-townreal.js", "24tp-towngrow.js", "24td-townbuild.js"))


def test_a_department_brings_what_its_work_is_about():
    first = {n: office.brings(n, 2)[0] for n in ("Design", "Sales", "Research", "Support", "Engineering", "Marketing", "Finance", "Operations", "People")}
    assert first == {"Design": "sculptures", "Sales": "market", "Research": "dome", "Support": "post", "Engineering": "mill", "Marketing": "stand",
                     "Finance": "bank", "Operations": "crane", "People": "school"}
    assert [len(office.brings("Design", n)) for n in (0, 1, 2, 3, 5, 9)] == [1, 2, 2, 3, 4, 4], "more people, more things"
    odd = office.brings("Zzyzx <b>", 3)
    assert odd == office.brings("Zzyzx <b>", 3) and set(odd) <= set(office.THINGS), "a name that says nothing is the same every time, from the same set"
    assert office.brings("Partner art", 1)[0] == "sculptures" and office.brings("Laboratory", 1)[0] == "dome"


def test_the_town_grows_with_every_department():
    n = [len(office.grows(k)) for k in range(12)]
    assert n[:2] == [0, 0] and all(b - a == (1 if 2 <= k <= 10 else 0) for k, (a, b) in enumerate(zip(n, n[1:]), 1))
    assert office.things(["dome", "school", "bench"]) == "an observatory, a school and a bench" and office.things([]) == ""


def test_everything_named_has_a_painter_and_a_size():
    drawn = set(re.findall(r"^  (\w+):(?:P|\(P,c\))=>", BUILD, re.M)) | set(re.findall(r"^  (\w+):(?:P|\(P,c\))=>", GROW, re.M))
    sizes = set(re.findall(r"(\w+):[\d.]+", GROW[GROW.index("var GW_SIZE={"):].split("};")[0]))
    named = {t for _, k in office.KINDS for t in k} | {t for _, t in office.GROWS}
    assert named <= set(office.THINGS) and named <= drawn and named <= sizes, (named - drawn, named - sizes)


def test_the_office_says_what_each_brought(tmp_path):
    from agentos.memory import Store
    cfg, st = {}, Store(str(tmp_path / "a.db"))
    office.save(cfg, st, {"departments": [{"name": "Research", "color": "sky", "members": []}, {"name": "Sales", "color": "amber", "members": []}]})
    v = office.view(cfg, st)
    r = next(x for x in v["rooms"] if x["name"] == "Research")
    assert r["brings"] == ["dome"] and r["brings_words"] == "an observatory" and v["grows"] == ["fountain"]


def test_highstair_is_on_the_shelf():
    t = townkit.read(townkit.starters()["highstair"])
    t = t[0] if isinstance(t, tuple) else t
    assert t["place"]["look"]["view"] == "peak" and "peak" in office.LOOK_PARTS["view"]
    assert "peak:{" in (JS / "24tl-townviews.js").read_text()


def test_only_a_view_that_says_so_is_drawn_this_way():
    assert "if(typeof trOn==='function'&&trOn()&&TR.u)trRender(now);else OF3.r.render(OF3.scene,OF3.cam);" in (JS / "24k-office3d.js").read_text()
    assert "return !!(OF3.hq&&OF3.island&&" in REAL and "GR.view.real" in REAL, "no graphics card: the plain picture"
    assert len(re.findall(r"\breal:1", (JS / "24tl-townviews.js").read_text())) == 1


def _node(body):
    if not shutil.which("node"):
        pytest.skip("no Node here")
    pre = f"""import * as THREE from {json.dumps(str(ROOT / 'agentos/ui/assets/three.module.min.js'))};
import vm from 'node:vm';import fs from 'node:fs';
const g=vm.createContext({{console,Math,Float32Array,Uint16Array,Uint8Array,Uint32Array,Map,Set,performance,OF3:{{T:THREE,hq:true,island:true}},ISL:{{sea:-2.1,sh:{{}}}},GR:{{view:{{real:1,peak:47}}}},GW_DRAW:{{}},
 TG_F:[.7071,.7071],TG_RT:[.7071,-.7071],ISL_K:{{}},islSmooth:(a,b,x)=>{{const t=Math.max(0,Math.min(1,(x-a)/(b-a)));return t*t*(3-2*t)}},
 of3Rand:s=>()=>{{s=(s*16807+11)%2147483647;return s/2147483647}}}});
vm.runInContext("function islHash(x,y){{const s=Math.sin(x*127.1+y*311.7)*43758.5453;return s-Math.floor(s)}};function islNoise(x,y){{const i=Math.floor(x),j=Math.floor(y);let u=x-i,v=y-j;u=u*u*(3-2*u);v=v*v*(3-2*v);const a=islHash(i,j),b=islHash(i+1,j),c=islHash(i,j+1),d=islHash(i+1,j+1);return a+(b-a)*u+(c-a)*v+(a-b-c+d)*u*v}}",g);
vm.runInContext(fs.readFileSync({json.dumps(str(JS / '24to-townreal.js'))},'utf8'),g);
const run=s=>vm.runInContext(s,g);
"""
    p = subprocess.run(["node", "--input-type=module", "-e", pre + body], capture_output=True, text=True, timeout=60)
    assert p.returncode == 0, p.stderr[-1500:]
    return json.loads(p.stdout.strip().splitlines()[-1])


def test_the_hill_is_settled_by_what_its_neighbours_allow():
    r = _node("""console.log(run(`(()=>{const cells=[];for(let j=0;j<14;j++)for(let i=0;i<22;i++)cells.push({i,j});const got=trCollapse(cells,of3Rand(411)),at=(i,j)=>got[j*22+i];
      let bad=0,kinds=new Set();for(let j=0;j<14;j++)for(let i=0;i<22;i++){const t=at(i,j);kinds.add(t.r+t.h);if(i<21&&!trFits(t,at(i+1,j),0))bad++;if(j<13&&!trFits(t,at(i,j+1),1))bad++}
      return JSON.stringify({bad,kinds:kinds.size,same:JSON.stringify(got)===JSON.stringify(trCollapse(cells,of3Rand(411)))})})()`))""")
    assert r["bad"] == 0 and r["kinds"] >= 9 and r["same"], r


def test_the_sky_is_worked_out_from_the_suns_height():
    r = _node("""console.log(run(`(()=>{const at=(L,i,j)=>[0,1,2].map(q=>L.d[(j*L.W+i)*3+q]),noon=trSky(40),dusk=trSky(-4),low=trSunAt(3600,-.8),high=trSunAt(300,40);
      return JSON.stringify({noon:at(noon,20,35),horizon:at(dusk,1,1),back:at(dusk,39,30),low,high,dark:trSky(-14).mean,bright:noon.mean,el:[trEl(12),trEl(17.2),trEl(17.62),trEl(22)]})})()`))""")
    assert r["noon"][2] > r["noon"][1] > r["noon"][0], "blue overhead at noon"
    assert r["horizon"][0] > r["horizon"][2] and r["back"][2] > r["back"][0], "warm where it set, blue away from it"
    assert r["low"][0] > r["low"][2] * 3 and r["high"][0] < r["high"][2] * 1.5, "the last light on the peaks is red, the noon light is not"
    assert r["dark"][2] < r["bright"][2] / 1000 and r["el"][0] > 35 and abs(r["el"][1]) < 1e-9 and -6 < r["el"][2] < -3 and r["el"][3] < -40


def test_the_river_goes_round_its_rocks():
    r = _node("""console.log(run(`(()=>{TR.f0=12;TR.rw=4.1;const u=3,f=trRiverF(3),rock=[[u,f,.6]],s=trFlow(u,f,[]),e=trFlow(u,trRiverF(u)+4.05,[]);
      const front=trFlow(u-.75,trRiverF(u-.75),rock),beside=trFlow(u,f+1.1,rock),behind=trFlow(u+1.2,f,rock);return JSON.stringify({mid:s,edge:e,front,beside,behind})})()`))""")
    assert r["mid"][0] > .8 and abs(r["edge"][0]) < .1, "quick in the middle, still at the bank"
    assert r["front"][0] < r["mid"][0] * .4 < r["beside"][0] and r["beside"][0] > r["mid"][0], "it slows before the rock and hurries past it"
    assert r["behind"][2] > .5 > r["mid"][2], "and there is foam behind it"


def test_the_flags_keep_their_length_in_the_wind():
    r = _node("""console.log(run(`(()=>{const S={add(){}};trCloth(S,[{a:[0,5,0],b:[10,5.5,2],n:20,s:.4}],['#ff0000','#00ff00']);let far=0,moved=0;const f=TR.cloth.F[0],p0=f.fl[3].g[24].p.clone();
      for(let i=0;i<400;i++)trClothStep(1/60);f.fl.forEach(q=>{for(let y=1;y<4;y++)for(let x=0;x<4;x++)far=Math.max(far,q.g[y*5+x].p.distanceTo(q.g[y*5+x+1].p)/q.dx)});moved=f.fl[3].g[24].p.distanceTo(p0);
      return JSON.stringify({far,moved,ends:f.P[0].p.toArray().concat(f.P[20].p.toArray()),ok:f.fl.every(q=>q.g.every(n=>isFinite(n.p.x)&&n.p.y<7))})})()`))""")
    assert r["ok"] and r["far"] < 1.6 and r["moved"] > .005 and r["ends"] == [0, 5, 0, 10, 5.5, 2], r


def test_a_tree_asked_for_elsewhere_does_not_grow_in_the_square():
    r = _node("""console.log(run(`(()=>{globalThis.islBag=()=>({pos:[],nrm:[],col:[],k:[]});globalThis.islAdd=(b,g)=>{b.pos.push(1);b.col.push(new Float32Array(200000))};
      TR.tree=islBag();TR.land=islBag();const other=islBag();trFir(other,of3Rand(3),0,0,0,1);const a=TR.tree.pos.length;trFir(TR.land,of3Rand(3),4,0,2,1);return JSON.stringify([other.pos.length,a,TR.tree.pos.length,TR.land.pos.length])})()`))""")
    assert r == [2, 0, 2, 0], "a piece of the game keeps its own tree; the town's land has its trees apart"


def test_names_go_round_each_other_and_never_hide_one_that_waits():
    r = _node("""console.log(run(`(()=>{globalThis.grOn=()=>true;GR.low=1;const el={},mk=(k,y,c)=>{const cls=new Set(c?[c]:[]);el[k]={_t:'translate(100px,'+y+'px)',_seen:1,offsetWidth:120,offsetHeight:36,classList:{contains:x=>cls.has(x)},style:{setProperty(){}}}};
      for(let i=0;i<8;i++)mk('card:'+i,300-i,i===7?'wait':'');OF3.el=el;globalThis.OFFICE={L:{rooms:[...Array(8)].map((_,i)=>({name:'R'+i}))}};trApart();
      const on=Object.values(el).filter(e=>!e._off),y=on.map(e=>+/,(-?[0-9]+)px/.exec(e._t)[1]).sort((a,b)=>a-b),gap=Math.min(...y.slice(1).map((v,i)=>v-y[i]));
      const shown=on.length,wait=!el['card:7']._off,lift=300-y[0];OF3.focus='R1';trApart();return JSON.stringify({shown,wait,gap,lift,back:Object.values(el).every(e=>!e._off&&e.style.visibility!=='hidden')})})()`))""")
    assert r["gap"] >= 40 and 2 < r["shown"] < 8 and r["lift"] <= 140, r
    assert r["wait"] and r["back"], "the one waiting for you is always there, and all are back once you are inside a room"


def test_a_tree_among_one_sided_walls_has_both_sides():
    r = _node("""console.log(run(`(()=>{const a=trFirGeo(of3Rand(5),6,5),b=trFirGeo(of3Rand(5),6,5,1,true);return JSON.stringify([a.attributes.position.count,b.attributes.position.count,b.userData.c.length])})()`))""")
    assert r[1] == 2 * r[0] and r[2] == 3 * r[1]
