"""Changing company changes the desktop: the look it was left in, with an animation, said when the chat did it.

Asked for as "when I change the company it should change the scene and the look and the feel it is tied to … how it
was saved … with animation in the desktop. Also if the chat changes that then say loading space / company"."""
import asyncio
import json
import os
import re
import subprocess
import sys
import tempfile
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).parent.parent))
os.environ.setdefault("AGENTOS_HOME", tempfile.mkdtemp(prefix="agentos-test-home-"))

from agentos import company                                          # noqa: E402
from agentos.memory import Store                                     # noqa: E402

SRC = Path(__file__).resolve().parents[1] / "agentos" / "ui" / "src"
BOX = (SRC / "js" / "01l-companybox.js").read_text()


@pytest.fixture()
def w(tmp_path):
    cfg, store = {"agent_name": "Bento"}, Store(tmp_path / "a.db")
    company._OPENED.clear()
    company.create(cfg, store, "Paper & Co", "makes notebooks")
    company.create(cfg, store, "Clay Room", "a pottery studio")
    company._OPENED.clear()
    ids = {c["name"]: c["id"] for c in company.companies(cfg)}
    return cfg, store, ids["Paper & Co"], ids["Clay Room"]


def look(cfg, cid):
    return next(c for c in company.companies(cfg) if c["id"] == cid)


def test_two_companies_never_look_the_same_and_each_comes_back_as_it_was_left(w):
    cfg, store, paper, clay = w
    a, b = look(cfg, paper), look(cfg, clay)
    assert a["theme"] == "" and a["scenes"] == {} and a["kept"], "their first company keeps the desktop they have"
    assert b["theme"] and b["scenes"], "the second one is told apart"
    company.set_desktop(cfg, clay, {"scene": "goals", "desk": "2"})
    company.set_desktop(cfg, clay, {"theme": "field"})
    company.switch(cfg, store, paper)
    assert (look(cfg, paper)["theme"], look(cfg, paper)["scenes"]) == (a["theme"], a["scenes"]), "as it was"
    company.switch(cfg, store, clay)
    got = look(cfg, clay)
    assert got["theme"] == "field" and got["scenes"] == {**b["scenes"], "2": "goals"}


def test_one_that_had_no_look_gets_one_once_and_the_one_you_leave_keeps_yours(tmp_path):
    """Companies from before this: the open one looks like the person's own desktop, and goes on doing so."""
    cfg, store = {"agent_name": "Bento"}, Store(tmp_path / "a.db")
    company.create(cfg, store, "Paper & Co")
    company.create(cfg, store, "Clay Room")
    cfg["company"].pop("desktop")
    pid = next(iter(cfg["companies"]))
    cfg["companies"][pid]["company"].pop("desktop")
    cid = cfg["company"]["id"]
    company._OPENED.clear()
    company.switch(cfg, store, pid)
    ev = company.take_opened(cfg, "chat")
    assert ev["first"] and ev["company"]["theme"] and ev["company"]["scenes"]
    assert look(cfg, cid)["theme"] == "" and look(cfg, cid)["scenes"] == {} and look(cfg, cid)["kept"]
    company.switch(cfg, store, cid)
    ev = company.take_opened(cfg)
    assert not ev["first"] and ev["company"]["theme"] == "", "back to the person's own desktop"
    # "keep the one I had" is final
    company.set_desktop(cfg, pid, {"scene": "", "theme": ""})
    company.switch(cfg, store, pid)
    assert not company.take_opened(cfg)["first"] and look(cfg, pid)["theme"] == ""


def test_the_screens_hear_of_a_change_once_with_who_asked(w):
    cfg, store, paper, clay = w
    assert company.take_opened(cfg) is None
    company.switch(cfg, store, paper)
    ev = company.take_opened(cfg, "telegram")
    assert ev["type"] == "company_open" and ev["company"]["name"] == "Paper & Co" and ev["by"] == "telegram" and ev["many"]
    assert company.take_opened(cfg) is None, "once"
    company.switch(cfg, store, clay)
    company.switch(cfg, store, paper)
    assert company.take_opened(cfg) is None, "there and back again is no change"


def test_the_leads_switch_tells_only_that_accounts_screens(w):
    from agentos import tools
    cfg, store, paper, clay = w
    tb = tools.Toolbox(cfg, store)
    mine, all_ = [], []

    async def to(ev, uid):
        mine.append(ev)

    async def everyone(ev):
        all_.append(ev["type"])
    tb.broadcast_user, tb.broadcast = to, everyone
    company.switch(cfg, store, paper)
    asyncio.run(tb._company_moved("gui"))
    assert [e["type"] for e in mine] == ["company_open"] and mine[0]["by"] == "chat"
    assert "company_open" not in all_ and "office" in all_


def test_the_box_says_loading_when_you_did_not_press_it():
    words = BOX[BOX.index("function cbWords("):BOX.index("/* The scene has drawn itself")]
    out = subprocess.run(["node", "-e", words + "console.log(JSON.stringify(['you','chat','telegram','cli'].map(b=>cbWords('Clay Room',b))))"],
                         capture_output=True, text=True, timeout=30)
    assert json.loads(out.stdout) == ["Opening Clay Room", "Loading Clay Room…", "Loading Clay Room, from Telegram…", "Loading Clay Room…"]


def test_the_box_never_holds_anybody_up_and_draws_names_as_text():
    assert "innerHTML" not in BOX and "CB_MAX" in BOX and "e.key==='Escape'" in BOX
    assert "document.hidden" in BOX and "prefers-reduced-motion" in BOX
    css = (SRC / "css" / "59-companybox.css").read_text()
    z = int(re.search(r"\.cbox\{.*?z-index:(\d+)", css, re.S).group(1))
    assert z < 12000, "an approval, a dialog and a toast stay above it"
    assert "filter" not in css, "only transforms and opacity move"
    ws = (SRC / "js" / "09-websocket.js").read_text()
    assert "case 'company_open': if(typeof companyArrives==='function')companyArrives(ev); break;" in ws


def test_the_desktop_follows_what_the_route_opened():
    from fastapi.testclient import TestClient
    from agentos import server
    with TestClient(server.app) as c:
        with c.websocket_connect("/ws") as ws:
            r = c.post("/api/companies", json={"name": "Night Bakery"})
            assert r.status_code == 200, r.text
            got = []
            for _ in range(40):
                got.append(ws.receive_json())
                if got[-1]["type"] == "company_open":
                    break
            ev = got[-1]
            assert ev["type"] == "company_open" and ev["company"]["name"] == "Night Bakery" and ev["by"] == "you"
            r = c.put("/api/companies/desktop", json={"scene": "Mind", "desk": "2"})
            assert r.status_code == 200 and r.json()["company"]["scenes"]["2"] == "mind"
            assert c.put("/api/companies/desktop", json={"desk": "2"}).status_code == 400


def test_a_company_is_only_given_a_theme_whose_buttons_can_be_read():
    js = (SRC / "js" / "02-themes-shells.js").read_text()
    themes = js[js.index("const THEMES={"):js.index("const CUSTOM_THEMES")]
    out = subprocess.run(["node", "-", json.dumps(company.FIRST_THEMES)], capture_output=True, text=True, timeout=30, input=themes + """
const L=h=>{h=h.slice(1);if(h.length==3)h=[...h].map(x=>x+x).join('');const c=[0,2,4].map(k=>parseInt(h.substr(k,2),16)/255).map(v=>v<=.03928?v/12.92:((v+.055)/1.055)**2.4);return .2126*c[0]+.7152*c[1]+.0722*c[2]};
const R=(a,b)=>{a=L(a);b=L(b);return (Math.max(a,b)+.05)/(Math.min(a,b)+.05)};
console.log(JSON.stringify(JSON.parse(process.argv[2]).map(k=>{const v=THEMES[k].v;return [k,R(v.acc,v['on-acc']||'#04211c'),R(v.txt,v.bg2),R(v.dim,v.bg2)]})))""")
    assert out.returncode == 0, out.stderr[-500:]
    for name, button, text, dim in json.loads(out.stdout):
        assert button >= (3.8 if name == "nova" else 4.5) and text >= 7 and dim >= 4.5, (name, button, text, dim)


def test_a_page_shows_the_open_companys_things_and_names_what_waits_elsewhere():
    js = (SRC / "js" / "01m-companyscope.js").read_text()
    out = subprocess.run(["node"], capture_output=True, text=True, timeout=30, input="""
let COLOOK={id:'a',name:'Clay Room',many:true};const seen=[];
const kStack=(...k)=>k.flat(),kSeg=(i,v,on)=>({seg:i.map(x=>x.label),v,on}),kList=r=>r,kRow=r=>r,kMark=()=>0,kBtn=(l,on)=>({l,on}),kCount=(n,a,b)=>n+' '+(n===1?a:b);
""" + js + """
const rows=[{t:1,c:'Clay Room'},{t:2,c:'Paper & Co',w:1},{t:3,c:''}],go=()=>coScope('jobs',rows,r=>r.c,r=>r.w,()=>seen.push(1));
let g=go();const a=g.rows.map(r=>r.t),b=g.bar[0].seg,w=g.bar.flat(9)[1].title;g.bar[0].on('all');g=go();const all=g.rows.length;
COLOOK={id:'a',name:'Clay Room',many:false};const one=go();
console.log(JSON.stringify([a,b,w,all,seen.length,one.rows.length,one.bar]))""")
    assert out.returncode == 0, out.stderr[-500:]
    mine, seg, waits, every, paints, alone, bar = json.loads(out.stdout)
    assert mine == [1, 3] and seg == ["Clay Room", "All companies"] and waits == "Paper & Co waits for you"
    assert (every, paints) == (3, 1) and alone == 3 and bar is None        # one company: no switch, everything


def test_a_page_of_another_company_goes_back_to_its_list():
    look = (SRC / "js" / "01b-immersive.js").read_text()
    assert "if(moved&&typeof companyWindows==='function')" in look
    for f, words in (("14a-jobs.js", "coScope('jobs'"), ("27f-goals.js", "coScope('goals'"), ("27e-projects.js", "coScope('projects'")):
        assert words in (SRC / "js" / f).read_text()
