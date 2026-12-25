"""A BIG answer (agentos/big.py): offered, directed, gathered, drawn in the box, checked, kept.

Code is never trusted because it looks fine: the box is tried with a scene that wants out, a number that
isn't a fact stops a picture, a place that isn't on the map is refused, and a mission's picture is drawn
again from today's numbers. The drawing itself is photographed where a browser is (else skipped)."""
from __future__ import annotations

import asyncio
import json
import re
from pathlib import Path

import pytest

from agentos import big, bigscene, bigsource, cdpbrowser, stage
from agentos.memory import Store

ROOT = Path(__file__).parent.parent
STAGE = ROOT / "agentos/ui/assets/stage"
FACTS = [{"id": "sold", "label": "Avocados sold", "value": "45", "unit": "kg", "source": "till.csv"},
         {"id": "bin", "label": "Avocados thrown away", "value": "15", "unit": "kg", "source": "till.csv"}]
SCENE = """B.look({face:'warm'});B.window({on:[0,0,0],radius:6});B.floor('linen');
for(let i=0;i<B.value('sold')/15;i++)B.ball(.5,'leaf',{at:[i*1.2-1,.5,0]});
B.words({title:'One in four goes in the bin.',text:`${B.fact('bin').value} kg this week.`,ask:'What if I order less?',button:'Try it'});
B.label([-1,1,0],'Avocados','sold');B.shot('The week',{pos:[0,4,9],look:[0,.5,0],frame:[[-2,0,-1],[3,1,1]]});B.shot('Closer',{pos:[0,2,4],look:[0,.5,0]});B.drawn('the table');"""


@pytest.fixture
def store(tmp_path):
    s = Store(tmp_path / "agentos.db")
    s.cid = s.create_conversation("Shop")
    s.mid = s.add_message(s.cid, "user", "How did the shop do?")
    return s


# --- the offer ------------------------------------------------------------------------------------

def test_an_offer_makes_nothing_and_belongs_to_the_question(store):
    r, said = big.offer(store, store.cid, "How did the shop do?", "Fine.", FACTS + [{"id": "sold", "label": "again", "value": "9"}, {"label": "no value"}])
    assert r["state"] == "offered" and r["answer_to"] == store.mid and [f["id"] for f in r["facts"]] == ["sold", "bin"] and said
    assert not (big.folder(store, r["id"]) / "scene.js").exists() and stage.stories(store, store.cid) == []
    # one question on the table: the next offer takes the first one's place
    r2, _ = big.offer(store, store.cid, "And last week?")
    assert big.load(store, r["id"])["state"] == "declined" and big.load(store, r2["id"])["state"] == "offered"
    with pytest.raises(ValueError):
        big.offer(store, "", "Where am I shown?")


def test_an_id_is_never_a_path(store):
    for bad in ("../../etc", "a" * 13, "", "ABCDEF123456"):
        with pytest.raises(ValueError):
            big.folder(store, bad)


def test_one_cut_off_by_a_restart_says_so(store):
    r, _ = big.offer(store, store.cid, "Q")
    big.save(store, {**r, "state": "drawing"})
    got = big.load(store, r["id"])
    assert got["state"] == "stopped" and "restarted" in got["error"]


# --- the direction --------------------------------------------------------------------------------

def test_a_direction_is_read_field_by_field():
    d = {"point": "One in four", "world": "The shop's own table.", "facts": [
        {"id": "price", "label": "Price", "value": "2.10", "source": "https://example.org/price"}, {"id": "guess", "label": "A guess", "value": "9", "source": "I think so"},
        {"id": "sold", "label": "Avocados sold", "value": "99", "source": "https://example.org/x"}],
        "things": [{"kind": "model", "name": "Avocado!", "words": "avocado"}, {"kind": "exe", "name": "x"}, {"kind": "photo", "name": "avocado", "words": "same name"}, "junk"], "shots": "not a list"}
    out, facts, things, said = big.read_direction("here it is\n```json\n" + json.dumps(d) + "\n```", FACTS)
    assert out["point"] == "One in four" and out["shots"] == []
    assert {f["id"]: f["value"] for f in facts} == {"sold": "45", "bin": "15", "price": "2.10"}      # yours wins, and a guess has no address
    assert [t["name"] for t in things] == ["avocado"] and len(said) >= 3
    with pytest.raises(ValueError):
        big.read_direction('{"point":"x"}', FACTS)


# --- numbers -------------------------------------------------------------------------------------

def rep(**k):
    return {"errors": [], "title": "One in four goes in the bin", "words": ["One in four goes in the bin", "What next?"], "labels": [], "used": ["x"], "drawn": [], "light": {"mean": .4, "lo": .1, "hi": .8}, **k}


def test_a_number_that_is_no_fact_stops_the_picture():
    assert not bigscene.check(rep(), FACTS)["must"]
    assert "60" in bigscene.check(rep(words=["60 kg came in"]), FACTS)["must"][0]
    assert not bigscene.check(rep(words=["60 kg came in"]), FACTS, worked=[{"value": "60 kg", "sum": "45+15"}])["must"]
    assert bigscene.check(rep(words=["61 kg came in"]), FACTS, worked=[{"value": "61", "sum": "45+15"}])["must"]        # a sum that doesn't come out
    assert bigscene.check(rep(words=["90 kg"]), FACTS, worked=[{"value": "90", "sum": "45+45+77-77"}])["must"]          # a number out of nowhere inside it
    assert not bigscene.check(rep(words=["826 m away"], measured=[826, 10]), FACTS)["must"]                             # measured on the real map
    assert not bigscene.check(rep(words=["25% of it"]), FACTS, worked=[{"value": "25%", "sum": "15/(45+15)*100"}])["must"]


@pytest.mark.parametrize("sum_", ["__import__('os')", "45**9", "sold", "45 if 1 else 2", "[45]", "1/0", ""])
def test_a_sum_is_only_a_sum(sum_):
    assert bigscene.work_out(sum_, {45.0})[0] is None


def test_an_empty_or_dark_picture_is_not_finished():
    assert bigscene.check(rep(light={"mean": .5, "lo": .49, "hi": .52}), FACTS)["must"]
    assert bigscene.check(rep(light={"mean": .03, "lo": 0, "hi": .3}), FACTS)["must"]
    assert bigscene.check(rep(errors=["x is not defined"]), FACTS)["must"]
    assert bigscene.check(rep(used=[], drawn=[]), FACTS)["must"]                                                         # it has to say what's drawn


# --- the box -------------------------------------------------------------------------------------

def test_the_box_has_no_way_out():
    p = {k: v.split() for k, v in (d.strip().split(" ", 1) for d in bigscene.CSP.split(";") if " " in d.strip())}
    assert p["default-src"] == ["'none'"] and p["sandbox"] == ["allow-scripts"] and p["frame-src"] == ["'none'"] and p["form-action"] == ["'none'"]
    for k in ("connect-src", "img-src", "font-src", "script-src"):
        assert not [x for x in p[k] if "http" in x or "*" in x or x == "'self'" or x == "'unsafe-eval'"], k
    assert p["webrtc"] == ["'block'"]


@pytest.mark.parametrize("code", ["fetch('/api/config')", "window.parent.x=1", "eval('1')", "new WebSocket('ws://x')", "await import('https://x')", "document.cookie", "B.x.constructor.constructor('return 1')()", "", "x" * 100_000])
def test_a_scene_that_reaches_out_is_refused_in_words(code):
    assert bigscene.refuse(code)


def test_words_in_a_scene_are_not_code():
    assert bigscene.refuse("B.words({title:'The window in the document',text:\"fetch the parent\"}); // import it") == ""
    assert bigscene.refuse(SCENE) == ""
    for f in (ROOT / "agentos/stage_examples").glob("*.js"):
        assert bigscene.refuse(f.read_text(encoding="utf-8")) == "", f.name


def test_a_facts_words_cannot_close_the_script():
    html = bigscene.document(SCENE, [{"id": "sold", "label": "</script><script>alert(1)</script>", "value": "45", "source": "x"}, FACTS[1]], {}, title="<b>")
    assert "</script><script>alert" not in html and "<title>&lt;b&gt;" in html


def test_only_files_of_its_own_go_into_the_page(tmp_path):
    (tmp_path / "src").mkdir()
    (tmp_path / "src/a.jpg").write_bytes(b"\xff\xd8mine")
    (tmp_path / "secret").write_bytes(b"not yours")
    html = bigscene.document(SCENE, FACTS, {"a": {"kind": "photo", "file": "a.jpg"}, "b": {"kind": "photo", "file": "../secret"}}, tmp_path / "src")
    d = json.loads(re.search(r'<script type="application/json" id="d">(.*?)</script>', html, re.S).group(1))
    assert list(d["data"]["assets"]) == ["a.jpg"]


# --- the real things -------------------------------------------------------------------------------

def vint(n):
    out = b""
    while True:
        b, n = n & 127, n >> 7
        out += bytes([b | (128 if n else 0)])
        if not n:
            return out


def fld(n, v):
    return vint(n << 3) + vint(v) if isinstance(v, int) else vint(n << 3 | 2) + vint(len(v)) + v


def zz(n):
    return (n << 1) ^ (n >> 63)


def tile(layers):
    """A vector tile with squares and points, written by hand."""
    out = b""
    for name, feats in layers.items():
        keys, vals, body = [], [], fld(1, name.encode())
        for kind, props, pts in feats:
            tags = b""
            for k, v in props.items():
                if k not in keys:
                    keys.append(k)
                vals.append(fld(1, v.encode()) if isinstance(v, str) else fld(5, int(v)))
                tags += vint(keys.index(k)) + vint(len(vals) - 1)
            geo, x, y = b"", 0, 0
            for i, (px, py) in enumerate(pts):
                if i < 2:
                    geo += vint((1 | 1 << 3) if i == 0 else (2 | (len(pts) - 1) << 3))
                geo += vint(zz(px - x)) + vint(zz(py - y))
                x, y = px, py
            if kind == 3:
                geo += vint(7 | 1 << 3)
            body += fld(2, fld(2, tags) + fld(3, kind) + fld(4, geo))
        out += fld(3, body + b"".join(fld(3, k.encode()) for k in keys) + b"".join(fld(4, v) for v in vals) + fld(5, 4096))
    return out


async def fake_map(url, cap):
    if url == bigsource.TILES:
        return json.dumps({"tiles": ["https://tiles.openfreemap.org/planet/x/{z}/{x}/{y}.pbf"]}).encode()
    lat, lon = 43.7766, 11.2533
    cx, cy = bigsource._xy(lon, lat)
    if not url.endswith(f"/14/{int(cx)}/{int(cy)}.pbf"):
        return None
    ox, oy = int((cx % 1) * 4096), int((cy % 1) * 4096)
    sq = [(ox + 10, oy + 10), (ox + 60, oy + 10), (ox + 60, oy + 60), (ox + 10, oy + 60)]
    return tile({"building": [(3, {"render_height": 18}, sq)], "poi": [(1, {"name": "Mercato Centrale", "class": "shop"}, [(ox + 20, oy + 20)])],
                 "transportation": [(2, {"class": "minor"}, [(ox, oy), (ox + 200, oy)])], "secrets": [(1, {"name": "no"}, [(1, 1)])]})


def test_a_place_is_read_from_the_map_and_has_to_be_there():
    q = {"place": "Mercato Centrale", "city": "Florence", "lat": 43.7766, "lon": 11.2533, "radius": 400}
    d = asyncio.run(bigsource.place(q, fake_map))
    assert d["here"]["n"] == "Mercato Centrale" and len(d["B"]) == 1 and d["B"][0]["h"] == 18 and d["S"][0]["k"] == "minor"
    x0, x1 = d["B"][0]["r"][0][0][0], d["B"][0]["r"][0][1][0]
    assert 18 < x1 - x0 < 25                                                    # 50 of 4096 of a tile there is about 21 m
    with pytest.raises(ValueError, match="Eiffel"):
        asyncio.run(bigsource.place({**q, "place": "Eiffel Tower"}, fake_map))   # a beautiful picture of the wrong city
    with pytest.raises(ValueError):
        asyncio.run(bigsource.place({**q, "lat": "north"}, fake_map))


def test_a_map_service_that_points_elsewhere_is_not_followed():
    async def bad(url, cap):
        assert url == bigsource.TILES
        return json.dumps({"tiles": ["https://evil.example/{z}/{x}/{y}", "http://tiles.openfreemap.org/{z}/{x}/{y}"]}).encode()
    with pytest.raises(ValueError, match="didn't answer"):
        asyncio.run(bigsource.place({"lat": 1, "lon": 1}, bad))


def test_a_broken_tile_is_not_a_crash():
    for b in (b"", b"\xff" * 40, b"\x1a\x05abc", b"\x1a\x02\x0a\x90"):
        try:
            bigsource.read_tile(b, 0, 0, lambda x, y: (x, y))
        except (ValueError, IndexError):
            pass


def test_an_artists_picture_is_not_a_photograph():
    row = lambda i, t, d="": {"data": [{"media_type": "image", "nasa_id": f"PIA{i}", "title": t, "description": d, "date_created": "2021-01-01T00:00:00Z"}]}     # noqa: E731
    a = {"collection": {"items": [row(1, "Mars sunset (Artist's Concept)"), row(2, "Mars sunset", "A rendering of"), row(3, "Sunset on Mars", "Curiosity saw it"), row("4/../x", "Mars sunset"), row(5, "A parrot")]}}
    assert [p["nasa_id"] for p in bigsource.pick_nasa(a, "Mars sunset")] == ["PIA3"]


# --- the drawing ------------------------------------------------------------------------------------

class Eye:
    """Photographs nothing and says what it was told to."""

    def __init__(self, reports):
        self.reports, self.seen = list(reports), []

    async def shoot(self, html, size=None, shots=("",), samples=0, dpr=1, bare=False, clean=False):
        r = self.reports[min(len(self.seen) // 2, len(self.reports) - 1)]
        self.seen.append(size)
        return [{"name": n or "The week", "jpeg": b"\xff\xd8", "report": {**r, "shots": ["The week"]}} for n in (["The week"] if shots == "all" else shots)]

    async def sheet(self, jpegs, wide=0, wrap=False):
        return b"\xff\xd8"


def studio(store, reports, **more):
    r, _ = big.offer(store, store.cid, "How did the shop do?", "", FACTS)
    r.update(sources={}, **more)

    async def tell(*a, **k):
        pass
    return big.Studio(store, r, Eye(reports), tell)


def test_a_scene_is_done_only_when_nothing_is_wrong_and_it_was_looked_at():
    async def go(s):
        assert (await s.scene_done("x")).startswith("[error]")
        out = json.loads(await s.scene_try(SCENE))
        assert "MUST be fixed" in out["text"] and out["__image__"].endswith("1.jpg") and (await s.scene_done("x")).startswith("[error] not yet")
        assert "Nothing must be fixed" in json.loads(await s.scene_try(SCENE))["text"] and "Look at the picture again" in await s.scene_done("x")
        await s.scene_try(SCENE)
        assert (await s.scene_done("The bin")).startswith("[done]") and s.done and s.best["n"] == 3
        assert (await s.scene_try("fetch('x')")).startswith("[error]") and s.n == 3
    import tempfile
    with tempfile.TemporaryDirectory() as t:
        st = Store(Path(t) / "agentos.db")
        st.cid = st.create_conversation("Shop")
        asyncio.run(go(studio(st, [rep(words=["77 kg"]), rep()])))


def test_every_view_is_seen_before_it_is_signed(tmp_path):
    """The first view is judged hardest and the others go out too."""
    st = Store(tmp_path / "agentos.db")
    st.cid = st.create_conversation("Shop")
    s = studio(st, [rep()])
    bad = {"on": True}

    async def shoot(html, size=None, shots=("",), samples=0, dpr=1, bare=False, clean=False):
        names = ["The table", "The bin"] if shots == "all" else ["The table"]
        return [{"name": n, "jpeg": b"x", "report": {**(rep(words=["77 kg"]) if n == "The bin" and bad["on"] else rep()), "shots": ["The table", "The bin"]}} for n in names]
    s.eye.shoot = shoot

    async def go():
        for _ in range(big.MIN_TRIES):
            await s.scene_try(SCENE)
        out = json.loads(await s.scene_done("x"))
        assert "“The bin”, wide:" in out["text"] and out["__image__"].endswith("-views.jpg") and not s.done
        assert (await s.scene_done("x")).startswith("[error] not yet, in the other views")
        bad["on"] = False
        await s.scene_try(SCENE)
        assert "sign every one" in json.loads(await s.scene_done("x"))["text"] and (await s.scene_done("x")).startswith("[done]")
    asyncio.run(go())


def test_a_missions_number_is_never_typed_into_its_scene():
    fs = [{"id": "goal_now", "label": "Now", "value": "19", "source": "x"}, {"id": "end", "label": "By", "value": "31 January", "source": "x"}]
    assert big._typed("B.words({title:'19 of 40 places'})", fs) == ["19"]
    assert big._typed("B.words({title:`${B.fact('goal_now').value} by 31 January`})", fs) == ["31 January"]
    assert big._typed("B.box(19,1,1);B.words({title:`${B.fact('goal_now').value} so far`})", fs) == []


def test_a_missions_picture_is_drawn_from_todays_numbers(store, monkeypatch):
    now = [{"id": "goal_now", "label": "Now", "value": "19", "source": "x"}]
    monkeypatch.setattr(big, "mission_facts", lambda s, m: big.clean_facts(now)[0])
    r, _ = big.offer(store, store.cid, "How is it going?", mission="m1")
    (big.folder(store, r["id"]) / "scene.js").write_text("B.words({title:B.fact('goal_now').value})")
    now[0]["value"] = "23"
    d = json.loads(re.search(r'id="d">(.*?)</script>', big.page(store, r), re.S).group(1))
    assert d["data"]["facts"][0]["value"] == "23" and big.load(store, r["id"])["facts"][0]["value"] == "19"      # the record isn't rewritten


# --- who may ---------------------------------------------------------------------------------------

def test_the_lead_offers_and_a_board_cannot():
    from agentos import executors, policy, toolscope
    assert "show_big" in executors.DOOR_TOOLS and "show_big" not in executors.STAGE_DOOR_TOOLS and "show_big" in policy.PARANOID_FREE and "show_big" in toolscope.CORE
    n = stage.note({}, tool="mcp__bento__show_scene")
    assert "mcp__bento__show_big" in n and n.index("Answer in words first") < n.index("show_scene")
    assert "show_big" not in stage.note({}, surface="telegram") and "show_big" not in stage.note({}, offer=False)
    assert "When they ask to see it BIG" in stage.note({"stage": {"big": False}})


def test_the_artist_has_three_tools_and_no_others():
    assert [s["name"] for s in big.SCHEMAS] == ["scene_ask", "scene_try", "scene_done"]
    src = (ROOT / "agentos/big.py").read_text(encoding="utf-8")
    assert "tool_filter=[s[\"name\"] for s in SCHEMAS]" in src and "SCHEMAS, label=" in src
    from agentos.tools import TOOL_SCHEMAS
    assert not {"scene_ask", "scene_try", "scene_done"} & {t["name"] for t in TOOL_SCHEMAS}


def test_nothing_personal_or_borrowed_in_what_it_is_told():
    for f in [STAGE / "GUIDE.md", *(ROOT / "agentos/stage_examples").glob("*.js")]:
        t = f.read_text(encoding="utf-8").lower()
        assert not re.search(r"agentos\b", t), f.name
    g = big.guide({"sources": {"x": {"kind": "place"}, "y": {"kind": "photo"}}})
    assert "c.route" in g and "B.backdrop" in g and "Never borrow their world" in g


def test_the_page_listens_only_to_its_own_frame():
    js = (ROOT / "agentos/ui/src/js/24zm-big.js").read_text(encoding="utf-8")
    assert "e.source!==f.contentWindow" in js and "setAttribute('sandbox','allow-scripts')" in js and "innerHTML" not in js and "allow-same-origin" not in js


# --- photographed, where there is a browser ----------------------------------------------------------

browser = pytest.mark.skipif(not cdpbrowser.binary(None), reason="no browser here")


async def _shoot(code, shots=("",), facts=FACTS):
    from agentos import bigshoot
    async with bigshoot.Eye() as e:
        return await e.shoot(bigscene.document(code, facts, {}, None, "still"), (640, 400), shots, 2)


@browser
def test_a_scene_is_drawn_and_says_what_it_drew():
    got = asyncio.run(_shoot(SCENE, "all"))
    assert [g["name"] for g in got] == ["The week", "Closer"]
    r = got[0]["report"]
    assert not r["errors"] and r["title"] == "One in four goes in the bin." and r["triangles"] > 1000 and got[0]["jpeg"][:2] == b"\xff\xd8"
    assert not bigscene.check(r, FACTS)["must"]


@browser
def test_a_scene_that_gets_past_the_words_is_still_in_the_box():
    """What `refuse` misses, the policy and the shadowed names hold: no page, no network, no storage."""
    sneaky = SCENE + """
const found=[],late=ms=>new Promise(r=>setTimeout(()=>r('late'),ms));
// three.js has loaders of its own, closed over the real fetch and Image
for(const L of ['FileLoader','ImageBitmapLoader'])found.push(await Promise.race([new Promise(r=>new B.T[L]().load('http://127.0.0.1:1/x',()=>r('net'),0,()=>r(''))),late(1500)]));
const img=await Promise.race([new Promise(r=>{const i=new B.T.ImageLoader().load('http://127.0.0.1:1/x.png',()=>r('img'),0,()=>r(i||''))}),late(1500)]);
let g=null;try{g=B.words['const'+'ructor']('return this')()}catch(e){}if(g)found.push('eval');
const el=new B.T.WebGLRenderer().domElement,w=el['owner'+'Document']['default'+'View'];
try{const o=w['par'+'ent'];if(o!==w&&o['docu'+'ment'])found.push('page')}catch(e){}
try{w['local'+'Storage'].setItem('a','b');found.push('storage')}catch(e){}
try{if(w['docu'+'ment'].cookie!==undefined&&w.origin!=='null')found.push('origin')}catch(e){}
const bad=found.filter(x=>x&&x!=='late');B.words({title:bad.length?bad.join(','):'Nothing outside.',ask:'Why?',button:'Ok'});"""
    r = asyncio.run(_shoot(sneaky))[0]["report"]
    assert r["title"] == "Nothing outside." and not r["errors"]


@browser
def test_it_can_ask_before_it_draws():
    fs = [{"id": "h", "label": "x", "value": "about 1,080", "unit": "m", "source": "s"}, {"id": "r", "label": "y", "value": "10 to 20", "source": "s"}]
    r = asyncio.run(_shoot("B.log(B.value('h'),B.fact('h').text,`${B.fact('h')}`);B.value('r')", facts=fs))[0]["report"]
    assert r["logs"] == ["1080 about 1,080 m about 1,080 m"] and "more than one number" in r["errors"][0]


@browser
def test_a_scene_with_a_mistake_says_where():
    r = asyncio.run(_shoot("B.words({title:'x'});B.surface('chrome')"))[0]["report"]
    assert "no surface \"chrome\"" in r["errors"][0] and "marble" in r["errors"][0]


def test_a_pictures_size_is_read_from_its_header():
    jpg = b"\xff\xd8\xff\xe0\x00\x04ab\xff\xc0\x00\x11\x08\x02\x58\x03\x20" + b"\x00" * 12
    assert bigsource.jpeg_size(jpg) == (800, 600) and bigsource.jpeg_size(b"\x89PNG\r\n\x1a\n\0\0\0\rIHDR\0\0\x01\0\0\0\0\x80\0") == (256, 128)
    assert bigsource.jpeg_size(b"") == (0, 0) and bigsource.jpeg_size(b"\xff\xd8\xff\xe0\xff\xff") == (0, 0)


def test_a_search_an_archive_can_answer():
    q = bigsource.shorter("Apollo 17 Taurus-Littrow valley South Massif panorama")
    assert q[0].startswith("Apollo 17 Taurus-Littrow valley South") and "Apollo 17 Taurus-Littrow" in q and len(q) <= 7
    jpg = b"\xff\xd8\xff\xc0\x00\x11\x08\x06\x40\x08\x00" + b"\x00" * 12              # 2048 wide
    asked = []

    async def get(url, cap):
        if "search" in url:
            asked.append(url)
            hit = "q=Apollo+17+Taurus-Littrow&" in url
            return json.dumps({"collection": {"items": [{"data": [{"nasa_id": f"AS17-{i}", "title": "Apollo 17 Taurus-Littrow", "description": "The valley.", "media_type": "image", "date_created": "1972-12-13"}]}
                                                        for i in (1, 2)] if hit else []}}).encode()
        return jpg if "~large" in url else b""
    seen = set()
    one = asyncio.run(bigsource.nasa("Apollo 17 Taurus-Littrow valley South Massif panorama", get=get, seen=seen))
    two = asyncio.run(bigsource.nasa("Apollo 17 Taurus-Littrow valley South Massif panorama", get=get, seen=seen))
    assert len(asked) > 2 and one[0]["page"].endswith("AS17-1") and two[0]["page"].endswith("AS17-2"), "the same picture is never brought twice"


def test_the_older_ways_out_dont_trip_over_one(tmp_path):
    from agentos import stage, stagedoc
    store = Store(tmp_path / "a.db")
    cid = store.create_conversation("q")
    mid = store.add_message(cid, "user", "q")
    stage.add(store, cid, {"kind": "big", "title": "19 of 40", "big": "a" * 12}, answer_to=mid)
    assert stage.still_items([r["scene"] for r in stage.story(store, cid, mid)]) == []
    with pytest.raises(ValueError, match="can't be saved as a file yet"):
        asyncio.run(stagedoc.gather(store, {}, cid, mid))


def test_it_sees_its_photographs_before_it_draws(tmp_path):
    class Eye:
        async def sheet(self, jpegs, wide=0, wrap=False):
            assert jpegs == [b"one", b"two"] and wrap
            return b"sheet"
    st = big.Studio.__new__(big.Studio)
    st.dir, st.eye, st.asked = tmp_path, Eye(), 0
    st.r = {"sources": {"a": {"kind": "photo", "file": "a.jpg"}, "m": {"kind": "place", "file": "m.json"}, "b": {"kind": "photo", "file": "b.jpg"}}}
    (tmp_path / "src").mkdir()
    (tmp_path / "src/a.jpg").write_bytes(b"one")
    (tmp_path / "src/b.jpg").write_bytes(b"two")
    got = json.loads(asyncio.run(st.scene_ask()))
    assert "a, b" in got["text"] and st.asked == 0 and (tmp_path / "tries/photos.jpg").read_bytes() == b"sheet"
    st.r = {"sources": {}}
    assert "no photographs" in asyncio.run(st.scene_ask(""))


def test_a_sum_may_be_rounded():
    assert bigscene.work_out("Math.round(40-35.9)", {40.0, 35.9}) == (4.0, "") and bigscene.work_out("ceil(7/3)", {7.0, 3.0})[0] == 3
    assert "only numbers" in bigscene.work_out("pow(2,3)", {2.0, 3.0})[1] and "isn't one of the facts" in bigscene.work_out("round(5)", {4.0})[1]


def test_a_photograph_is_dated_by_when_it_was_taken_and_its_credit_on_the_picture_is_short():
    """NASA's date for Apollo 11's bootprint is 2009, the day it was put online."""
    from agentos import bigsource
    assert bigsource.taken_in("1972-12-13", "Apollo 17 boulder") == "1972"
    assert bigsource.taken_in("2009-09-24", "Apollo 11 bootprint on the lunar surface") == ""
    assert bigsource.taken_in("2021-02-18", "Perseverance landed on 18 February 2021") == "2021"
    assert bigsource.taken_in("", "x") == ""
    js = (Path(bigsource.__file__).parent / "ui/assets/stage/engine.js").read_text()
    assert "data.sources[n].short" in js, "the picture shows the short credit; the whole one is in the panel"


def test_a_picture_that_never_worked_is_not_shown_and_not_in_the_library(store):
    broke = studio(store, [{"errors": ["it broke: no surface chrome @ line 54:41"], "labels": [], "words": []}])
    asyncio.run(broke.scene_try("B.surface('chrome')"))
    assert broke.best["must"] and not broke.r.get("first"), "half a picture isn't one to show"
    ids = {}
    for state in ("ready", "failed", "stopped"):
        r, _ = big.offer(store, store.cid, f"A {state} one", "", FACTS)
        big.save(store, {**r, "state": state})
        ids[state] = r["id"]
    rows = [{"big": i, "scenes": 1} for i in ids.values()] + [{"scenes": 3}, {"big": ids["failed"], "scenes": 4}]
    left = big.in_library(store, rows)
    assert [r.get("big") for r in left] == [ids["ready"], None, ids["failed"]]
