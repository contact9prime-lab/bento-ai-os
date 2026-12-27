"""An ordinary answer on the Stage: each in a world that fits it, a city's places on its own streets (storyroom.py,
stageplace.py, assets/stage/story.js, 24zo-story.js).

Asked for as "the stage isn't showing the new look on basic chats like show me the best cafés in Bangalore", then "why is
it looking like medieval earth everywhere … you showed that futuristic moon shots", over a first cut that put every
answer in one room of paper and wood."""
import asyncio
import re
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from agentos import backup, big, memory, stage, stageplace, storyroom, tools  # noqa: E402

UI = ROOT / "agentos" / "ui"
STORY = (UI / "assets" / "stage" / "story.js").read_text(encoding="utf-8")
WORLD = (UI / "assets" / "stage" / "world.js").read_text(encoding="utf-8")
PAGE = (UI / "src" / "js" / "24zo-story.js").read_text(encoding="utf-8")
CAFES = [{"lat": 12.9698, "lon": 77.6412, "label": "Corner Cup", "note": "Flat whites"}, {"lat": 12.9719, "lon": 77.6400, "label": "Clay Room"},
         {"lat": 12.9352, "lon": 77.6146, "label": "Open Air"}]


def scene(**kw):
    return stage.clean(kw)[0]


@pytest.fixture
def store(tmp_path, monkeypatch):
    monkeypatch.setattr(storyroom, "_ONE", asyncio.Semaphore(1))      # each asyncio.run is a loop of its own
    s = memory.Store(tmp_path / "agentos.db")
    yield s
    s.db.close()


# ---------------------------------------------------------------- the world it stands in

@pytest.mark.parametrize("title,world", [
    ("How far each Moon mission went", "space"), ("The market value of the AI chip makers", "night"),
    ("What the ocean gives us", "sea"), ("A short history of the Mughal empire", "paper"), ("How to bake sourdough", "paper"),
    ("Where the money goes each month", "night"), ("A week at the counter", "studio"), ("The six tallest towers", "studio"),
    ("How much people sleep", "studio")])
def test_the_world_fits_the_subject(title, world):
    assert storyroom.look_of(scene(kind="numbers", title=title, source="x", items=[{"label": "a", "value": "1"}])) == world


def test_one_word_in_the_small_print_is_not_the_subject():
    sc = scene(kind="steps", title="A quiet Sunday", items=[{"title": "Get up late", "text": "Look at the sea"}, {"title": "Go out", "text": "By foot"}])
    assert storyroom.look_of(sc) == "studio"


def test_the_agent_may_name_the_world_and_the_thing_and_nothing_else():
    sc, dropped = stage.clean({"kind": "chart", "title": "Sleep", "source": "x", "look": "Space", "series": [{"name": "a", "points": [[1, 2], [2, 3]]}]})
    assert sc["look"] == "space" and not dropped and storyroom.look_of(sc) == "space"
    sc, dropped = stage.clean({"kind": "map", "title": "Where to go", "points": CAFES, "look": "lava", "thing": "bowl"})
    assert "look" not in sc and any("lava" in d for d in dropped) and storyroom.thing_of(sc) == "bowl"
    sc, dropped = stage.clean({"kind": "numbers", "title": "n", "source": "x", "items": [{"label": "a", "value": "1"}], "thing": "cup"})
    assert "thing" not in sc and dropped
    film, dropped = stage.clean({"kind": "film", "title": "f", "look": "dusk", "shots": [{"subject": "city", "camera": "orbit", "text": "a"}, {"subject": "road", "camera": "fly", "text": "b"}]})
    assert film["look"] == "dusk", "a film's light is its own word"


def test_the_closed_sets_are_one_list():
    assert set(stage.WORLDS) == {*storyroom.LOOKS, "studio"} and set(stage.PLACE_THINGS) == set(storyroom.THINGS)
    schema = next(t for t in tools.STAGE_TOOL_SCHEMAS if t["name"] == "show_scene")["parameters"]["properties"]
    assert set(stage.WORLDS) <= set(schema["look"]["enum"]) and all(t in schema["thing"]["description"] for t in stage.PLACE_THINGS)
    stand = STORY[STORY.index("const STAND = {"):]
    for t in stage.PLACE_THINGS:
        assert re.search(rf"\b{t}[(:]", stand), f"nothing stands for {t}"
    for w in stage.WORLDS:
        assert f"LOOK === '{w}'" in WORLD, f"no world is built for {w}"
    css = (UI / "src" / "css" / "55d-story.css").read_text(encoding="utf-8")
    for w in (*stage.WORLDS, "city", "orbit"):
        assert f"sy-w-{w}" in css, f"the page has no colours for {w}"


# ---------------------------------------------------------------- a city, or the world

def test_places_in_one_city_stand_on_its_streets_and_the_rest_are_seen_from_orbit():
    city, world = scene(kind="map", title="The best cafés", points=CAFES), scene(kind="map", title="Capitals", points=[{"lat": 51.5, "lon": -.1, "label": "London"}, {"lat": 28.6, "lon": 77.2, "label": "Delhi"}])
    assert storyroom.in_city(city) and storyroom.thing_of(city) == "cup" and not storyroom.in_city(world)
    assert storyroom.look_of(world) == "orbit"
    assert not storyroom.in_city(scene(kind="map", title="x", source="y", regions=[{"country": "India", "value": 2}]))


@pytest.mark.parametrize("title,thing", [("Ramen worth the queue", "bowl"), ("Museums in Paris", "temple"), ("Where to sleep: hotels", "bed"), ("Rooftop bars", "glass"), ("Three addresses", "beacon")])
def test_what_stands_on_each_place(title, thing):
    assert storyroom.thing_of({"title": title, "points": []}) == thing


def test_a_station_beside_the_cafes_is_a_signpost_and_not_a_cafe():
    at = [{"label": n, "lat": 12.9 + i / 500, "lon": 77.5} for i, n in enumerate(["Garden Room", "Hill Road Metro", "Station Café", "Old Mill"])]
    assert storyroom.signposts({"title": "Cafés near the metro", "points": at}) == [1]


def test_a_city_is_drawn_right_through_with_its_real_distances():
    """Asked with a picture of cafés standing in fog: "why is there so much cloud". Nothing is pulled together now."""
    assert stageplace._discs([(0, 0), (900, 400), (-1500, 200)]) == [[0.0, 0.0, pytest.approx(1513.27 + 450, abs=1)]], "close together: every building between them"
    apart = stageplace._discs([(0, 0), (60, 40), (9000, 0), (-9000, 0)])
    assert [q[:2] for q in apart] == [[0, 0], [9000, 0], [-9000, 0]], "one round of streets does for two next door, and nobody is moved nearer"
    z, reach = stageplace._wide(9700, 2440)
    assert z < 14 and reach > 9700 * 2, "the city all round is read from a wider map"
    js = (UI / "assets" / "stage" / "story.js").read_text(encoding="utf-8")
    town = js[js.index("async function city()"):js.index("/* ---- what stands on a place")]
    assert "mist" not in town.lower() and "shortened" not in town
    assert "p.ox - p.x" in town, "two that would touch stand apart and point at their own spot"


def test_the_way_there_is_the_persons_own_map_app():
    names = [{"n": "Hill Park", "c": "suburb", "p": [200, 0]}, {"n": "Old Town", "c": "city", "p": [9000, 0]}, {"n": "Far Off", "c": "suburb", "p": [8000, 0]}]
    assert stageplace.area((0, 0), names) == "Hill Park, Old Town"
    said = stageplace.links(CAFES)
    assert said[0]["go"].endswith("&travelmode=") and "destination=12.9" in said[0]["go"], "the bare position until the map says where that is"
    known = {"where": [[p["lat"] + .001, p["lon"]] for p in CAFES], "areas": ["Hill Park, Old Town"] * len(CAFES)}
    ln = stageplace.links([{**CAFES[0], "label": "Tea & Co/../x?y=1"}, *CAFES[1:]], known)
    for q in ln:
        assert all(u.startswith("https://www.google.com/maps/") for u in q.values())
    assert "destination=Tea%20%26%20Co%2F..%2Fx%3Fy%3D1%2C%20Hill%20Park%2C%20Old%20Town&" in ln[0]["go"], "a name can't add to the address"
    assert f"{CAFES[0]['lat'] + .001:.5f}" in ln[0]["map"], "where the map has it, not where it was said to be"
    trip = stageplace.round_trip(CAFES, known)
    assert trip.count("%7C") == len(CAFES) - 2 and stageplace.round_trip(CAFES[:1]) == "" == stageplace.round_trip(CAFES * 5)


def test_the_page_offers_the_way_and_sends_nobodys_position(store):
    d = storyroom.view(store, {}, scene(kind="map", title="Cafés", points=CAFES), "wide", False)
    assert len(d["ways"]["places"]) == len(CAFES) and set(d["ways"]["modes"]) == {"driving", "walking", "transit", "bicycling"}
    assert "ways" not in storyroom.view(store, {}, scene(kind="numbers", title="x", source="y", items=[{"label": "a", "value": "1"}]), "wide", False)
    assert "noopener noreferrer" in PAGE and "geolocation" not in PAGE and "innerHTML" not in PAGE
    assert "d.shots.find(q=>q.shot!=='all'&&q.name===m.tap)" in PAGE, "a tap on a name goes only to a place of this scene"


def test_the_places_are_walked_and_a_name_is_said_with_its_note(store):
    sc = scene(kind="map", title="Cafés", caption="Three of them.", points=CAFES)
    s = storyroom.shots(sc)
    assert [x["name"] for x in s] == ["All of it", "Corner Cup", "Clay Room", "Open Air"] and s[1]["text"] == "Flat whites"
    ranked = storyroom.shots(scene(kind="map", title="Wet", source="x", unit="mm", points=[{"lat": 5, "lon": -77, "label": "B", "value": 10}, {"lat": 25, "lon": 91, "label": "A", "value": 1200}]))
    assert [x["name"] for x in ranked[1:]] == ["A", "B"] and ranked[1]["text"] == "1,200 mm."


def test_no_map_is_the_country_seen_from_orbit_and_never_an_error(store, monkeypatch):
    async def none(points, get=None):
        raise OSError("no network")
    monkeypatch.setattr(stageplace, "city", none)
    storyroom._CITY.clear()
    d = asyncio.run(storyroom.read({}, store, scene(kind="map", title="Cafés", points=CAFES)))
    assert "city" not in d["scene"] and d["sources"] == {}


# ---------------------------------------------------------------- the picture

def test_what_the_box_is_handed(store, monkeypatch):
    async def town(points, get=None):
        return {"r": 700, "reach": 7000, "at": [[0, 0, True, "Hill Park"]] * len(points), "discs": [[0, 0, 700]], "wide": {}, "where": [[1, 2]] * len(points), "map": {"B": [], "radius": 700}, "credit": "© OpenStreetMap contributors"}
    monkeypatch.setattr(stageplace, "city", town)
    storyroom._CITY.clear()
    d = asyncio.run(storyroom.read({}, store, scene(kind="map", title="The best cafés", points=CAFES)))
    assert d["scene"]["thing"] == "cup" and "OpenStreetMap" in d["credit"] and d["assets"]["town"].startswith("data:application/json;base64,")
    html = storyroom.page(d, True, [70, 0, 200, 0])
    assert "Content-Security-Policy" in html or "BIG" in html
    moon = asyncio.run(storyroom.read({}, store, scene(kind="numbers", title="The Moon", source="x", items=[{"label": "a", "value": "1"}])))
    assert moon["scene"]["look"] == "space" and len(moon["scene"]["earth"]) > 100, "the Earth over it is made of its real coasts"


def test_a_change_of_words_keeps_the_picture_and_a_change_of_fact_takes_another():
    a = scene(kind="map", title="Cafés", caption="one", points=CAFES)
    assert storyroom.sig(a) == storyroom.sig({**a, "caption": "two", "say": "x"}) != storyroom.sig({**a, "thing": "bowl"})


def test_a_picture_is_named_by_a_closed_set(store):
    for bad in ("../x", "p1/../..", "ALL", ""):
        assert storyroom.picture(store, "0" * 20, "wide", False, bad) is None
    assert storyroom.picture(store, "0" * 19 + "/", "wide", False) is None and storyroom.picture(store, "0" * 20, "square", False) is None
    assert storyroom.PICTURES in backup.SKIP_NAMES


def test_the_first_picture_of_what_you_look_at_goes_before_the_close_ups_of_another(store, monkeypatch):
    """Found on the page: the eight cafés' close-ups were all taken before the next scene had anything to show."""
    from agentos import bigshoot
    order, began = [], asyncio.Event()

    class Eye:
        def __init__(self, cfg=None):
            pass

        async def __aenter__(self):
            return self

        async def __aexit__(self, *a):
            return False

        async def shoot(self, html, size, shots, samples, dpr, bare=False, each=None):
            for n in shots:
                order.append((html, n))
                began.set()
                await asyncio.sleep(.05)
                await each({"name": n, "jpeg": b"\xff\xd8x", "report": {}})
    monkeypatch.setattr(bigshoot, "Eye", Eye)
    monkeypatch.setattr(storyroom, "cant", lambda cfg: "")
    monkeypatch.setattr(storyroom, "page", lambda d, *a, **k: d["scene"]["kind"])
    monkeypatch.setattr(storyroom, "in_city", lambda sc: False)
    a, b = scene(kind="map", title="Cafés", points=CAFES), scene(kind="numbers", title="n", source="x", items=[{"label": "a", "value": "1"}])

    async def both():
        t = asyncio.create_task(storyroom.draw({}, store, a, "wide"))
        await began.wait()
        await storyroom.draw({}, store, b, "wide")
        assert await t
    asyncio.run(both())
    assert order.index(("numbers", "all")) <= 2 and len([o for o in order if o[0] == "map"]) == 4, order
    assert storyroom.taken(store, a, "wide", False) == ["all", "p0", "p1", "p2"]


def test_a_window_made_bigger_does_not_wait_for_the_small_ones_pictures(store, monkeypatch):
    from agentos import bigshoot
    order, began = [], asyncio.Event()

    class Eye:
        def __init__(self, cfg=None):
            pass

        async def __aenter__(self):
            return self

        async def __aexit__(self, *a):
            return False

        async def shoot(self, html, size, shots, samples, dpr, bare=False, each=None):
            for n in shots:
                order.append((size, n))
                began.set()
                await asyncio.sleep(.05)
                await each({"name": n, "jpeg": b"\xff\xd8x", "report": {}})
    monkeypatch.setattr(bigshoot, "Eye", Eye)
    monkeypatch.setattr(storyroom, "cant", lambda cfg: "")
    monkeypatch.setattr(storyroom, "page", lambda d, *a, **k: "")
    monkeypatch.setattr(storyroom, "in_city", lambda sc: False)
    a = scene(kind="map", title="Cafés", points=CAFES)

    async def both():
        t = asyncio.create_task(storyroom.draw({}, store, a, "mid"))
        await began.wait()
        assert await storyroom.draw({}, store, a, "wide")
        assert not await t
    asyncio.run(both())
    assert len([o for o in order if o[0] == storyroom.SIZES["mid"]]) <= 2 and not storyroom._BUSY and not storyroom._FIRST


def test_a_phone_gets_the_same_places_and_does_not_wait_for_ever(store, monkeypatch):
    async def one(cfg, st, sc, shot="all"):
        return b"\xff\xd8new" if sc["kind"] == "map" else None
    monkeypatch.setattr(storyroom, "for_phone", one)
    m, v = scene(kind="map", title="Cafés", points=CAFES), scene(kind="video", title="v", url="https://youtu.be/aqz-KE-bpKQ")
    assert asyncio.run(storyroom.dress({}, store, [(m, None), (v, None)], [b"old", b"video"])) == [b"\xff\xd8new", b"video"]
    monkeypatch.setattr(storyroom, "PHONE_S", -1)
    assert asyncio.run(storyroom.dress({}, store, [(m, None)], [b"old"])) == [b"old"]
    for f in ("telegram.py", "whatsapp.py"):
        s = (ROOT / "agentos" / f).read_text(encoding="utf-8")
        assert "storyroom.dress(" in s and "in_city(sc)" in s


# ---------------------------------------------------------------- the page, the routes and what the agent is told

def test_the_routes(monkeypatch):
    from starlette.testclient import TestClient
    from agentos import server
    with TestClient(server.app) as c:
        _routes(c, server.state["store"], monkeypatch)


def _routes(c, st, monkeypatch):
    cid = st.create_conversation("Cafés", origin="user")
    st.add_message(cid, "user", "Show me the best cafés")
    r = stage.add(st, cid, scene(kind="map", title="The best cafés", points=CAFES))
    sid = r["id"] if isinstance(r, dict) else r
    d = c.get(f"/api/stage/room/{sid}?shape=mid").json()
    assert d["look"] == "city" and len(d["shots"]) == 4 and d["taken"] == [] and "OpenStreetMap" in d["credit"]
    assert c.get("/api/stage/room/none").status_code == 404
    assert c.get("/api/stage/room/still/" + "0" * 20 + "/wide/day/all").status_code == 404
    monkeypatch.setattr(storyroom, "cant", lambda cfg: "There is no browser here to draw it.")
    assert c.post(f"/api/stage/room/{sid}/draw", json={"shape": "wide"}).status_code == 409


def test_the_page_draws_with_text_nodes_and_hears_only_its_own_frame():
    assert "innerHTML" not in PAGE and "e.source!==f.contentWindow" in PAGE
    assert "setAttribute('sandbox','allow-scripts')" in PAGE and "allow-same-origin" not in PAGE
    assert "'steps','timeline','table'" in PAGE and storyroom.READ == ("steps", "timeline", "table")


def test_the_agent_is_told_to_show_at_once_and_offers_big_after():
    on, off = stage.note({}), stage.note({"stage": {"big": False}})
    assert "call show_scene with the answer itself" in on and on.index("show_scene") < on.index("show_big")
    assert "exact name, lat, lon" in on and "Pass now: true only when they said BIG" in on
    # off, the same words without the two invitations. Every replacement has to have found its sentence.
    for a, b in stage.OFFER_ASKED:
        assert a in stage.OFFER_LINE and a not in off and b in off
    assert "When they ask to see it BIG, call show_big" in off


def test_an_answer_on_the_stage_can_be_made_big(store):
    cid = store.create_conversation("c", origin="user")
    q = store.add_message(cid, "user", "Show me the best cafés")
    stage.add(store, cid, scene(kind="map", title="The best cafés", points=CAFES))
    store.add_message(cid, "assistant", "Start at Corner Cup.")
    ans = stage.stories(store, cid)[-1]["answer_to"]
    r = big.from_answer(store, cid, ans)
    assert r["answer_to"] == ans and "cafés" in r["question"] and q
    facts = big.scene_facts([scene(kind="map", title="x", points=CAFES)])
    assert facts[0]["label"] == "Corner Cup" and facts[0]["value"] == "Flat whites"
    with pytest.raises(ValueError):
        big.from_answer(store, cid, "gone")
