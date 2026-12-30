"""The Goals scene: what you're after, counted, in a lacquer box.

Asked for after the Stage: "you have made stage so well everything else is looking bland", and then "Goal can be
the scene and it shows that, which will be different to town". The live run with pictures is
packaging/dev/goals-scene/run.py.
"""
import asyncio
import datetime as dt
import json
import re
import shutil
import subprocess
import sys
import time
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from agentos import bigscene, bigshoot, goalbox as gb, goals, home, livetopics, pursuit  # noqa: E402
from agentos.memory import Store  # noqa: E402
from agentos.tools import TOOL_SCHEMAS, Toolbox  # noqa: E402

UI = ROOT / "agentos" / "ui"
SCENE = (UI / "src/js/01k-goalscene.js").read_text()
BOX = (UI / "assets/stage/things.js").read_text() + (UI / "assets/stage/box.js").read_text()


def day(n):
    return (dt.date.today() + dt.timedelta(days=n)).isoformat()


@pytest.fixture()
def w(tmp_path):
    cfg = {"workspace": str(tmp_path), "autonomy": "balanced", "agent_name": "Bento", "sandbox": {"enabled": False}}
    return cfg, Store(str(tmp_path / "a.db"))


def goal(cfg, store, title, n=None, of=None, unit="", plan=(), due=60):
    g = goals.create(cfg, store, title, due=day(due), unit=unit, from_n=0 if of else None, to_n=of, plan=list(plan), company="none")["goal"]
    if n is not None:
        goals.set_progress(store, g["id"], n)
    return g


# ---- what is counted ----------------------------------------------------------------------------

def test_a_thing_stands_for_something_said():
    assert gb.marks(5, 21.1) == {"done": 5, "total": 21, "each": 1}
    assert gb.marks(1150, 3000)["each"] == 100 and gb.marks(1150, 3000)["done"] == 11, "eleven whole hundreds, never twelve"
    for total in (3, 47, 48, 49, 260, 9000, 1_000_000):
        for share in (0, .001, .5, .999, 1):
            m = gb.marks(total * share, total)
            assert m["total"] <= gb.MARKS and m["done"] <= m["total"], (total, share, m)
            assert share >= 1 or m["done"] < m["total"], "all of them are done only when it is reached"
    assert gb.marks(12, 10)["done"] == 10 and gb.marks(-3, 10)["done"] == 0


def test_the_box_says_what_the_pages_say(w):
    cfg, store = w
    run = goal(cfg, store, "Run a half marathon", 5, 21.1, "km", [{"title": "Run 4 km, easy", "due": day(0)}])
    goal(cfg, store, "Ten paying customers", 2, 10, "customers")
    v = gb.view(store, cfg, [{"title": "Can 40 boxes go out by Friday?", "kind": "needs_you"}], [])
    first, second, mail = v["cells"]
    assert first["ref"] == "goal:" + run["id"] and first["point"] == "Run 4 km, easy." and first["step"], "today's step is first and is the point"
    assert (first["thing"], first["marks"], first["of"]) == ("stones", 5, 21)
    assert second["thing"] == "parcels" and second["point"] == "Two of ten customers." and not second["step"]
    assert mail["kind"] == "mail" and mail["point"] == "One needs you." and mail["sub"].startswith("Can 40")
    assert goals.view(store, goals.get(store, run["id"]), cfg)["progress_words"].startswith("5 of 21.1"), "the same count as its own page"
    assert "Run a half marathon" in gb.words(v) and "●●●●●" in gb.words(v)


def test_an_empty_box_asks(w):
    cfg, store = w
    v = gb.view(store, cfg)
    assert [c["kind"] for c in v["cells"]] == ["new"] and v["cells"][0]["of"] == 0 and v["cells"][0]["point"].endswith("?")
    v = gb.view(store, cfg, [{"title": "A letter"}], [])
    assert [c["kind"] for c in v["cells"]] == ["new", "mail"], "what waits is still said"
    goal(cfg, store, "Read more")
    assert "new" not in [c["kind"] for c in gb.view(store, cfg)["cells"]]


def test_six_compartments_at_most_and_the_rest_is_said(w):
    cfg, store = w
    for i in range(8):
        goal(cfg, store, f"Goal number {i}", due=30 + i)
    v = gb.view(store, cfg, [{"title": "x"}], [])
    assert len(v["cells"]) == gb.CELLS and v["more"] == 3 and v["cells"][-1]["kind"] == "mail"
    assert "3 more" in gb.words(v)


def test_a_mission_has_a_place_once(w):
    cfg, store = w
    store.save_subagent({"name": "researcher", "soul": "Finds things out.", "tools": [], "builtin": 0, "model": ""})
    m = pursuit.create(cfg, store, {"title": "Fill the pottery class", "unit": "places", "from_n": 0, "to_n": 40, "due": day(30)})
    cells = gb.view(store, cfg)["cells"]
    assert [c["ref"] for c in cells] == ["goal:" + m["goal_id"]] and cells[0]["thing"] == "bowls", "a mission is in Goals too, and stands there once"
    store.db.execute("UPDATE pursuits SET goal_id='' WHERE id=?", (m["id"],))
    store.db.execute("DELETE FROM goals")
    store.db.commit()
    assert [c["ref"] for c in gb.view(store, cfg)["cells"]] == ["mission:" + m["id"]], "its goal let go, it stands for itself"


@pytest.mark.parametrize("shape", ["_WIDE", "_TALL"])
def test_the_compartments_fill_the_box_and_never_overlap(shape):
    for n, slots in getattr(gb, shape).items():
        assert len(slots) == n and abs(sum((b - a) * (e - c) for a, b, c, e in slots) - 1) < 1e-6, (shape, n)
        for i, (a, b, c, e) in enumerate(slots):
            for (a2, b2, c2, e2) in slots[i + 1:]:
                assert min(b, b2) - max(a, a2) < 1e-9 or min(e, e2) - max(c, c2) < 1e-9, (shape, n)


def test_every_row_gets_a_place_whatever_stands_in_the_box():
    kinds = ["goal", "mission", "work", "mail", "goal", "new"]
    for n in range(1, 7):
        for first in range(6):
            rows = [{"kind": k, "ref": str(i)} for i, k in enumerate((kinds[first:] + kinds[:first])[:n])]
            for shape in ("wide", "tall"):
                got = gb.place(rows, shape)
                assert [r["ref"] for r in got] == [r["ref"] for r in rows] and len({r["at"] for r in got}) == n


# ---- what stands for a goal ----------------------------------------------------------------------

def test_plain_words_pick_the_thing():
    for title, thing in (("Run a half marathon", "stones"), ("Get ten customers", "parcels"), ("Save for a car", "coins"), ("Read 24 books", "books"),
                         ("Write my novel", "pages"), ("Lose weight", "plants"), ("Renovate the kitchen", "blocks"), ("Find a new job", "letters"),
                         ("Twenty guests for the dinner", "bowls"), ("Something else", "stones"), ("", "stones")):
        assert gb.guess(title) == thing, title


def test_a_persons_pick_is_only_theirs_to_change(w):
    cfg, store = w
    ref = "goal:" + goal(cfg, store, "Ten paying customers", 2, 10)["id"]
    at = lambda: gb.view(store, cfg)["cells"][0]["thing"]          # noqa: E731
    sig = gb.view(store, cfg)["sig"]
    gb.pick(store, ref, "plants", who="lead")
    assert at() == "plants" and gb.view(store, cfg)["sig"] != sig, "another picture"
    gb.pick(store, ref, "bowls")
    gb.pick(store, ref, "coins", who="lead")
    assert at() == "bowls"
    gb.pick(store, ref, "")
    assert at() == "parcels", "taken back, it's Bento's guess again"
    for bad in (("goal:../x", "bowls"), ("mail", "bowls"), (ref, "swords")):
        with pytest.raises(gb.BoxError):
            gb.pick(store, *bad)


def test_the_lead_may_say_what_stands_for_a_goal_and_a_wrong_word_loses_nothing(w):
    cfg, store = w
    tb = Toolbox(cfg, store)
    for word, thing in (("coins", "coins"), ("dragons", "stones")):
        got = asyncio.run(tb.goal_save(title=f"Climb the hill {word}", steps=[{"title": "Go"}], company="none", shown_as=word))
        assert got.startswith("Kept")
        g = next(g for g in goals.listing(store) if word in g["title"])
        assert next(c for c in gb.view(store, cfg)["cells"] if c["id"] == g["id"])["thing"] == thing
    schema = next(t for t in TOOL_SCHEMAS if t["name"] == "goal_save")
    assert schema["parameters"]["properties"]["shown_as"]["enum"] == list(gb.THINGS)


def test_the_things_are_one_closed_set_in_all_three_places():
    page = re.search(r"var GB_THINGS=\{(.*?)\};", SCENE).group(1)
    assert re.findall(r"(\w+):'", page) == list(gb.THINGS)
    draw = BOX.split("const DRAW = {")[1].split("\n};")[0]
    assert set(re.findall(r"^  (\w+)\(c, q", draw, re.M)) == set(gb.THINGS)
    css = (UI / "src/css/55-goalscene.css").read_text()
    for t in set(gb.THINGS) - {"stones"}:
        assert f".gb-pc.t-{t}" in css, f"{t} has a plain compartment"


def test_a_page_never_shows_an_empty_place_before_its_picture():
    """The Brief opened on a blank navy block: its letters were drawn as outlines of a colour nobody could see,
    a done mark used a colour only the scene has, and a slow picture left its place bare."""
    css = (UI / "src/css/55-goalscene.css").read_text()
    assert re.search(r"\.gb-pic\{--lac:", css), "a page is outside .gb, where the box's red is set"
    assert not re.search(r"\.gb-pic \.gb-pc\{[^}]*--off", css), "the light marks on a dark ground keep their own colour"
    assert "c.kind==='mail'?'on'" in SCENE, "a letter that waits is there"
    paint = SCENE.split("function gbPicPaint(e){")[1].split("\nfunction ")[0]
    assert paint.index("gbPicPlain(e,c)") < paint.index("gbEl('img')")


# ---- the picture ----------------------------------------------------------------------------------

def test_the_page_is_bentos_own_locked_page_and_carries_no_words_of_the_persons(w):
    cfg, store = w
    goal(cfg, store, "Zebra crossing secret", 2, 10, "customers", [{"title": "Whisper to Dana", "due": day(0)}])
    html = gb.page(gb.view(store, cfg), True, [54, 40, 150, 40])
    assert "Zebra" not in html and "Whisper" not in html, "the words are the desktop's, laid over it"
    assert "sandbox allow-scripts;" in bigscene.CSP and "http" not in bigscene.CSP and "'self'" not in bigscene.CSP.split("frame-ancestors")[0], "it can reach nothing"
    assert '"night": true' in html or '"night":true' in html
    assert gb.page(gb.view(store, cfg), False, [9e9, -5])                       # a pad is held to sense


def test_only_a_picture_by_its_own_name_is_served(w):
    cfg, store = w
    d = gb.folder(store)
    d.mkdir()
    (d / ("a" * 20 + "-wide-day.jpg")).write_bytes(b"x")
    assert gb.picture(store, "a" * 20, "wide", False)
    for bad in (("../a", "wide", ""), ("a" * 20, "deep", ""), ("a" * 20, "wide", "../../config.json"), ("a" * 20, "wide", "goal:zz")):
        assert gb.picture(store, bad[0], bad[1], False, bad[2]) is None


class Eye:
    """A photographer that takes notes: what it was asked for, and one compartment it can't see."""
    asked: list = []
    fail = ""

    def __init__(self, cfg):
        pass

    async def __aenter__(self):
        return self

    async def __aexit__(self, *a):
        return False

    async def shoot(self, html, size, shots, samples, dpr, each=None):
        out = []
        for n in shots:
            Eye.asked.append(n)
            g = {"name": n, "jpeg": b"" if n == Eye.fail else b"jpg-" + n.encode(), "report": {"errors": [], "spots": {"goal:x": {"x": 0, "y": 0, "w": 1, "h": 1}}}}
            out.append(g)
            if each:
                await each(g)
        return out


def test_one_state_of_the_box_is_drawn_once_and_a_stop_carries_on(w, monkeypatch):
    cfg, store = w
    monkeypatch.setattr(bigshoot, "Eye", Eye)
    Eye.asked, Eye.fail, told = [], "", []
    a, b = goal(cfg, store, "Run", 5, 21), goal(cfg, store, "Read", 1, 9)
    v = gb.view(store, cfg)

    async def tell(sig):
        told.append(sig)
    draw = lambda v, shape="wide": asyncio.run(gb.draw(cfg, store, v, shape, False, tell))          # noqa: E731
    assert draw(v) and Eye.asked == ["box", "goal:" + a["id"], "goal:" + b["id"]] and len(told) == 3, "each is there as it is taken"
    got = gb.ready(store, v["sig"], "wide", False)
    assert got["ready"] and got["whole"] and len(got["shots"]) == 2
    assert gb.picture(store, v["sig"], "wide", False, "goal:" + a["id"]).read_bytes().startswith(b"jpg-goal")
    assert not draw(v) and len(Eye.asked) == 3, "the same counts are never drawn twice"
    # the server stopped after the first one
    note = gb.folder(store) / f"{v['sig']}-wide-day.json"
    note.write_text(json.dumps({"spots": got["spots"], "shots": ["goal:" + a["id"]]}))
    Eye.asked = []
    assert draw(v) and Eye.asked == ["goal:" + b["id"]]
    Eye.asked = []
    assert draw(v, "tall") and Eye.asked == ["box"], "a phone goes to the goal's own page"
    goals.set_progress(store, a["id"], 6)
    assert gb.view(store, cfg)["sig"] != v["sig"]
    assert oct(gb.folder(store).stat().st_mode & 0o777) == "0o700"


def test_a_picture_that_failed_is_said_and_tried_again_later(w, monkeypatch):
    cfg, store = w
    monkeypatch.setattr(bigshoot, "Eye", Eye)
    Eye.asked, Eye.fail = [], "box"
    goal(cfg, store, "Run", 5, 21)
    v = gb.view(store, cfg)
    with pytest.raises(RuntimeError):
        asyncio.run(gb.draw(cfg, store, v, "wide", False))
    assert gb.ready(store, v["sig"], "wide", False)["failed"] and not gb.busy(store, v["sig"], "wide", False)
    Eye.fail = ""
    assert not asyncio.run(gb.draw(cfg, store, v, "wide", False)), "not over and over"
    note = gb.folder(store) / f"{v['sig']}-wide-day.json"
    note.write_text(json.dumps({"failed": "x", "at": time.time() - gb.RETRY_S - 1}))
    assert asyncio.run(gb.draw(cfg, store, v, "wide", False))


def test_only_the_newest_states_keep_their_pictures(w, monkeypatch):
    cfg, store = w
    monkeypatch.setattr(bigshoot, "Eye", Eye)
    Eye.fail = ""
    g = goal(cfg, store, "Run", 1, 21)
    for n in range(2, 9):
        goals.set_progress(store, g["id"], n)
        asyncio.run(gb.draw(cfg, store, gb.view(store, cfg), "wide", False))
    left = {f.name[:20] for f in gb.folder(store).iterdir()}
    assert len(left) == gb.KEEP and gb.view(store, cfg)["sig"] in left
    from agentos import backup
    assert gb.PICTURES in backup.SKIP_NAMES, "drawn again from the goals, so no backup carries them"


# ---- the server -----------------------------------------------------------------------------------

def test_the_routes(monkeypatch):
    from fastapi.testclient import TestClient
    from agentos import server
    drew = []

    async def draw(cfg, store, v, shape, night, tell=None):
        drew.append((shape, night))
        return True
    monkeypatch.setattr(gb, "draw", draw)
    monkeypatch.setattr(gb, "can_draw", lambda cfg: "")
    with TestClient(server.app) as c:
        store, cfg = server.state["store"], server.state["cfg"]
        for g in goals.listing(store):
            goals.remove(store, g["id"])
        g = goal(cfg, store, "Ten paying customers", 2, 10, "customers")
        try:
            d = c.get("/api/box?shape=tall&night=1").json()
            cell = next(x for x in d["cells"] if x["id"] == g["id"])
            assert cell["point"] == "Two of ten customers." and d["picture"]["ready"] is False
            assert c.post("/api/box/draw", json={"shape": "tall", "night": True}).status_code == 200
            for _ in range(50):
                if drew:
                    break
                time.sleep(.02)
            assert drew == [("tall", True)]
            assert c.put("/api/box/thing", json={"ref": cell["ref"], "thing": "coins"}).status_code == 200
            assert c.put("/api/box/thing", json={"ref": cell["ref"], "thing": "swords"}).status_code == 400
            assert next(x for x in c.get("/api/box").json()["cells"] if x["id"] == g["id"])["thing"] == "coins"
            p = c.get("/api/box/page?night=0&pad=54,40,150,40&level=full")
            assert p.status_code == 200 and "sandbox allow-scripts" in p.headers["content-security-policy"]
            assert c.get("/api/box/still/zz/wide/day").status_code == 404
        finally:
            goals.remove(store, g["id"])
    assert livetopics.topics_for("POST", "/api/box/draw", 200) == (), "it says itself when the picture is there"


# ---- the page -------------------------------------------------------------------------------------

def test_goals_is_a_scene_like_the_others():
    imm, desk, settings = ((UI / "src/js" / n).read_text() for n in ("01b-immersive.js", "03-virtual-desktops.js", "11-settings.js"))
    assert "goals:'Goals'" in imm and "'imm-goals'" in imm and "gbStart()" in imm and "gbStop()" in imm
    assert re.search(r"var LITE_SCENES=\{[^}]*goals:1", imm), "a small screen may show it: with no graphics card it's a finished picture or plain"
    assert "goals:'⚑'" in desk and "['goals','Goals']" in settings
    ws = (UI / "src/js/09-websocket.js").read_text()
    assert "case 'box'" in ws and "gbNews(ms)" in (UI / "src/js/01j-home.js").read_text()


def test_the_scene_takes_only_its_own_frames_word_and_draws_text():
    assert "innerHTML" not in SCENE and "insertAdjacentHTML" not in SCENE
    assert "setAttribute('sandbox','allow-scripts')" in SCENE and "allow-same-origin" not in SCENE
    hear = SCENE.split("addEventListener('message'")[1].split("\n});")[0]
    assert "e.source===GB.next.contentWindow" in hear and "m.big!==1" in hear
    for name in ("goalStep(", "briefAct(", "goalOpen(", "pursuitOpen(", "workOpen("):
        assert name in SCENE, "its taps are the ones that were there already"


NODE = r"""
const src=require('fs').readFileSync(process.argv[1],'utf8');
const pick=n=>{const i=src.indexOf('function '+n+'(');let d=0,j=src.indexOf('{',i);const s=j;for(;;j++){if(src[j]==='{')d++;if(src[j]==='}'&&!--d)break}return src.slice(i,j+1)};
eval(pick('gbFit')+pick('gbSpots'));
const p={size:[1960,1060],spots:{a:{x:.13,y:.12,w:.3,h:.68,l:.02,r:0,ink:'dark'},b:{x:.43,y:.12,w:.44,h:.68,l:0,r:.01,ink:'light'}}},out=[];
for(const [W,H] of [[1440,900],[1920,1080],[1180,720],[2560,1080],[900,1200]]){
  const pad=[54,30,150,30],f=gbFit(p,W,H,pad),s=Object.values(f.spots),x0=Math.min(...s.map(q=>q.x))*W,x1=Math.max(...s.map(q=>q.x+q.w))*W,y0=Math.min(...s.map(q=>q.y))*H,y1=Math.max(...s.map(q=>q.y+q.h))*H;
  out.push(x0>=pad[3]-1&&x1<=W-pad[1]+1&&y0>=pad[0]-1&&y1<=H-pad[2]+1&&Math.abs((x0+x1)/2-W/2)<2);
}
const odd=gbSpots({a:{x:'<b>',y:9e9,w:NaN,h:null,ink:'url(x)'}}).a;
console.log(JSON.stringify([out,odd]));
"""


@pytest.mark.skipif(not shutil.which("node"), reason="needs node")
def test_the_box_stands_clear_of_the_bars_on_every_screen():
    got = subprocess.run(["node", "-e", NODE, str(UI / "src/js/01k-goalscene.js")], capture_output=True, text=True, timeout=60)
    assert got.returncode == 0, got.stderr
    fits, odd = json.loads(got.stdout)
    assert all(fits), fits
    assert odd == {"x": 0, "y": 3, "w": 0, "h": 0, "l": 0, "r": 0, "ink": "dark"}, "what a frame says is read as numbers, held to sense"


def test_the_terminal_has_it(w, capsys):
    cfg, store = w
    goal(cfg, store, "Ten paying customers", 2, 10, "customers")
    out = gb.words(gb.view(store, cfg, home.waiting(store, [])))
    assert "Ten paying customers\n  Two of ten customers." in out and "●●○○○○○○○○" in out
    main = (ROOT / "agentos/__main__.py").read_text()
    assert '"box"])' in main and "goalbox.words(goalbox.view(store, cfg, homemod.waiting(store, [], cfg)))" in main


def test_the_box_is_the_open_companys_and_the_rest_is_named(w, monkeypatch):
    """Reported with a picture: one company was open and the box held another company's goals."""
    from agentos import company, home
    cfg, store = w
    a = company.create(cfg, store, "Clay Room")["id"]
    b = company.create(cfg, store, "Open Air")["id"]
    for title, co in (("Fill the pottery class", a), ("Sell fifty kites", b), ("Read twelve books", "none"), ("Find two shops", a)):
        g = goals.create(cfg, store, title, unit="things", from_n=0, to_n=10, plan=[], company="none")["goal"]
        store.db.execute("UPDATE goals SET company=? WHERE id=?", ("" if co == "none" else co, g["id"]))
    names = lambda v: [c["name"] for c in v["cells"] if c["kind"] == "goal"]     # noqa: E731
    v = gb.view(store, cfg)
    assert names(v) == ["Sell fifty kites", "Read twelve books"] and v["elsewhere"] == [{"id": a, "name": "Clay Room", "n": 2}]
    assert "In your other companies: 2 in Clay Room" in gb.words(v)
    company.switch(cfg, store, a)
    v2 = gb.view(store, cfg)
    assert names(v2)[-1] == "Read twelve books" and set(names(v2)) == {"Fill the pottery class", "Find two shops", "Read twelve books"} and v2["sig"] != v["sig"]
    # the letters too: another company's wait in that company, nobody's wait everywhere
    wait = [{"title": "x", "company": b}, {"title": "y", "company": a}, {"title": "z"}]
    mail = next(c for c in gb.view(store, cfg, wait)["cells"] if c["kind"] == "mail")
    assert mail["waiting"] == 2 and "Two need you" in mail["point"]
    # one company, or none: there is nobody to mix it up with
    monkeypatch.setattr(company, "companies", lambda c: [{"id": a, "name": "Clay Room", "active": True}])
    v3 = gb.view(store, cfg, wait)
    assert v3["elsewhere"] == [] and len(names(v3)) == 4
    assert home.waiting(store, []) == home.waiting(store, [], cfg)


def test_what_waits_says_whose_it_is(w):
    """The right side of Chat showed one company's page copy under another company's name."""
    from agentos import company
    cfg, store = w
    a, b = (company.create(cfg, store, n)["id"] for n in ("Paper & Co", "Tradebook"))
    store.save_subagent({"name": "omar", "soul": "Trades on paper.", "tools": ["web_search"], "builtin": 0, "model": ""})
    p = pursuit.create(cfg, store, {"title": "Practise trading", "target": "Twenty days", "unit": "days", "from_n": 0, "to_n": 20, "company": "none", "people": ["omar"]})
    store.db.execute("UPDATE pursuits SET company=? WHERE id=?", (a, p["id"]))
    pursuit.add_ask(store, p["id"], "question", "Which hours suit you?", "")
    row = next(x for x in home.waiting(store, [], cfg) if "Which hours" in x["title"])
    assert (row["company"], row["company_name"]) == (a, "Paper & Co") and b != a
