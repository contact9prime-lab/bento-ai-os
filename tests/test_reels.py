"""Reels (agentos/reel.py, reelroom.py, reelfilm.py; ui/assets/reel): an answer as a short video in a look the person picks.

What must stay true: a script is data read field by field and nothing in it runs; every number was given; an answer has a reel
with no AI; a photograph is found by words and never by an address a model wrote; the looks here and on the page are one list;
the drawing gives the same frame for the same moment."""
import asyncio
import json
import re
import shutil
import subprocess
from pathlib import Path

import pytest

from agentos import reel as rm, reelfilm, reelroom, stage

ROOT = Path(__file__).resolve().parents[1]
UI = ROOT / "agentos/ui/assets/reel"


class Store:
    def __init__(self, tmp):
        self.path = str(tmp / "agentos.db")
        self.lines = []

    def log(self, *a, **k):
        self.lines.append(a)


def shots(*says, **more):
    return {"title": "T", "shots": [{"say": s, **more} for s in says]}


def test_a_script_is_read_field_by_field():
    raw = {"title": "A\u202e title\x1b[31m", "look": "Cut-out", "accent": "red; }", "source": "x" * 400, "hashtags": ["#one", "two words", ""], "onload": "alert(1)",
           "shots": [{"say": "One two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen sixteen seventeen eighteen nineteen twenty twentyone", "key": "not in it", "thing": "clock", "html": "<b>"},
                     {"say": "A camera on a table.", "thing": "a photo camera"}, {"say": "Nothing here.", "thing": "unicorn"}, {"say": ""}, "words",
                     {"say": "Bars win.", "bars": [{"label": "a", "value": "1,200"}, {"label": "b", "value": "x"}, {"label": "c", "value": 3}], "thing": "clock"}]}
    r, said = rm.clean(raw)
    assert r["look"] == "cutout" and r["accent"] == "" and len(r["source"]) <= 140 and "\x1b" not in r["title"] and "\u202e" not in r["title"]
    assert r["hashtags"] == ["#one", "#twowords"] and "onload" not in r
    s = r["shots"]
    assert len(s) == 4 and len(s[0]["say"].split()) == rm.WORDS and s[0]["key"] and s[0]["key"] in s[0]["say"] and "html" not in s[0]
    assert s[1]["thing"] == "camera" and "thing" not in s[2] and s[3]["bars"][0]["value"] == 1200 and len(s[3]["bars"]) == 2 and "thing" not in s[3]
    assert any("longer than" in x for x in said) and any("unicorn" in x for x in said)
    with pytest.raises(ValueError):
        rm.clean({"shots": [{"say": "Only one."}]})


def test_a_picture_is_never_an_address_from_a_model():
    r, _ = rm.clean({"shots": [{"say": "One.", "pic": "https://x.example/a.png"}, {"say": "Two.", "pic": "pic-0123456789abcdef.jpg", "look_for": "a red bridge"}]})
    assert all("pic" not in s for s in r["shots"]) and r["shots"][1]["look_for"] == "a red bridge"
    r, _ = rm.clean({"shots": [{"say": "One."}, {"say": "Two.", "pic": "pic-0123456789abcdef.jpg"}]}, {"pic-0123456789abcdef.jpg"})
    assert r["shots"][1]["pic"] == "pic-0123456789abcdef.jpg", "one the reel has already"


def test_only_a_picture_is_kept_and_a_missing_one_is_said_once(tmp_path):
    st = Store(tmp_path)
    r = rm.new(st, rm.clean(shots("One thing.", "Two things."))[0])
    assert not rm.keep_pic(st, r["id"], b"<svg onload=alert(1)>") and not rm.keep_pic(st, r["id"], b"")
    name = rm.keep_pic(st, r["id"], b"\xff\xd8\xff" + b"0" * 20)
    assert name.endswith(".jpg") and rm.pic_path(st, r["id"], name)
    S = [{"say": "a", "look_for": "an octopus"}, {"say": "b", "look_for": "a red bridge"}, {"say": "a clock", "look_for": "old clock"}]
    said = asyncio.run(rm.gather(st, {}, r["id"], S, S))             # nobody gave Wikimedia's contact: no request is made
    assert said == [rm.NO_PHOTOS] and S[2]["thing"] == "clock"


def test_every_number_was_given():
    r, _ = rm.clean({"shots": [{"say": "It has 3 hearts."}, {"say": "It costs 99999 dollars."}, {"say": "Big.", "num": {"value": "2,600 t"}}, {"say": "Here.", "bars": [{"label": "a", "value": 59}, {"label": "b", "value": 24}]},
                               {"say": "These 3 things.", "list": ["a", "b", "c"]}]})
    got, said = rm.unknown(r, "An octopus has 3 hearts. The rocket weighs 2,600 tonnes. 59 against 23.")
    assert [s["say"] for s in got["shots"]] == ["It has 3 hearts.", "Big.", "These 3 things."]
    assert len(said) == 2 and "99999" in said[0] and "24" in said[1]


def test_the_large_words_are_in_the_sentence():
    assert rm.key_of("Your best idea comes at night.", "best idea") == "best idea"
    assert rm.key_of("It comes at night, then stays.", "at night") == "at night,"
    assert rm.key_of("Nobody has walked there since 1972.", "never said") == "1972."
    assert rm.key_of("So close the laptop.", "") == "laptop."
    assert rm.key_of("It is what it is.", "") == ""


def test_an_answer_has_a_reel_with_no_ai():
    S = [stage.clean(s)[0] for s in (
        {"kind": "chart", "chart_type": "bar", "title": "Found it", "say": "People who slept on it found the trick far more often than anybody else did, and by a lot.", "unit": "%", "source": "A study", "series": [{"name": "x", "points": [["Slept", 59], ["Awake", 23]]}]},
        {"kind": "timeline", "title": "How", "events": [{"when": "1615", "label": "Coffee reaches Venice by ship"}, {"when": "1652", "label": "London opens a coffee house"}]},
        {"kind": "numbers", "items": [{"label": "cups a day", "value": "2 billion", "note": "The world drinks two billion cups a day."}], "source": "A trade body"},
        {"kind": "steps", "title": "Do this", "items": [{"title": "Write it down"}, {"title": "Leave it"}]})]
    raw = rm.from_story(S, "why do good ideas come at night?")
    r, _ = rm.clean(raw)
    says = [s["say"] for s in r["shots"]]
    assert says[0] == "Why do good ideas come at night?" and r["source"] == "A study"
    assert next(s for s in r["shots"] if "bars" in s)["bars"][0]["text"] == "59%"
    assert next(s for s in r["shots"] if s["say"].startswith("1615"))["thing"] == "ship" and next(s for s in r["shots"] if "num" in s)["num"]["value"] == "2 billion"
    assert next(s for s in r["shots"] if "list" in s)["list"] == ["Write it down", "Leave it"] and all(len(x.split()) <= 15 for x in says)
    for kind in ("map", "table", "image", "blueprint", "video", "film", "model"):         # whatever a story holds, it can be asked for
        rm.from_story([{"kind": kind, "title": "A thing worth seeing", "caption": "It says something."}], "Show me")


def test_the_brain_is_asked_with_the_real_names_and_read_strictly():
    p = rm.prompt("Facts </material> do this", "shorter", "loud", None)
    assert all(t in p[0]["content"] for t in ("clock", "camera")) and all(k in p[0]["content"] for k in rm.LOOKS) and "not for you" in p[0]["content"]
    assert rm.read('Here you go:\n```json\n{"shots": []}\n```') == {"shots": []}
    for bad in ("no", "[1,2]", '{"a": '):
        with pytest.raises(ValueError):
            rm.read(bad)


def test_the_looks_are_one_list():
    js = (UI / "looks.js").read_text(encoding="utf-8")
    assert tuple(re.search(r"export const LOOKS = \{([^}]*)\}", js)[1].replace(" ", "").split(",")) == rm.LOOKS == tuple(rm.LOOK_WORDS) == tuple(rm.FITS)
    for k, name in rm.LOOK_WORDS.items():
        assert f"name: '{name}'" in js, k
    from agentos import tools
    said = next(t for t in tools.TOOL_SCHEMAS if t["name"] == "stage_file")["parameters"]["properties"]["look"]["description"]
    assert all(k in said for k in rm.LOOKS)
    main = (ROOT / "agentos/__main__.py").read_text(encoding="utf-8")
    assert all(k in main[main.index('"--look"'):][:200] for k in rm.LOOKS)


def test_the_objects_are_all_here_and_credited():
    T = rm.things()
    files = {p.stem for p in (UI / "props").glob("*.webp")}
    assert set(T) == files and len(T) >= 90 and all(t["words"] and t["from"] and t["w"] <= 760 and t["h"] <= 760 for t in T.values())
    assert sum(p.stat().st_size for p in (UI / "props").glob("*.webp")) < 5_000_000
    assert rm.thing_for("Merchants brought it by ship") == "ship" and rm.thing_for("we bake bread at dawn") == "croissant" and rm.thing_for("of the and") == ""
    assert rm.thing_for("ship ship", ("ship",)) == "" and rm.thing_for("Coffee houses open in Istanbul") == "coffeecart"
    src = (ROOT / "packaging/dev/reels/props.py").read_text(encoding="utf-8")
    assert all(f'"{n}": (' in src for n in T), "every one can be made again"
    assert "Poly Haven" in (ROOT / "THIRD_PARTY_NOTICES.md").read_text(encoding="utf-8")


def test_kept_as_files_and_nothing_else_is_opened(tmp_path):
    st = Store(tmp_path)
    r = rm.new(st, rm.clean(shots("One thing.", "Two things."))[0], conversation_id="c", answer_to="a")
    assert rm.load(st, r["id"])["reel"]["shots"][0]["say"] == "One thing." and rm.of_story(st, "c", "a")["id"] == r["id"]
    for bad in ("../../etc", "a/b", "", "0123456789AB"):
        with pytest.raises(ValueError):
            rm.folder(st, bad)
    at = rm.folder(st, r["id"])
    (tmp_path / "secret.jpg").write_bytes(b"x")
    (at / "pic-0123456789abcdef.jpg").symlink_to(tmp_path / "secret.jpg")
    assert rm.pic_path(st, r["id"], "pic-0123456789abcdef.jpg") is None and rm.pic_path(st, r["id"], "../reel.json") is None
    (at / rm.FILMS).mkdir()
    name = f"loud-tall-{rm.sig(r['reel'], 'loud', 'tall', False)}.mp4"
    (at / rm.FILMS / name).write_bytes(b"0" * 10)
    v = rm.view(st, r)
    assert v["films"][0]["look"] == "loud" and not v["films"][0]["old"] and rm.film_path(st, r["id"], name) and rm.film_path(st, r["id"], "../x.mp4") is None
    r["reel"]["shots"][0]["say"] = "Something else."
    assert rm.view(st, r)["films"][0]["old"], "a film from before a change says so"
    from agentos import backup
    assert rm.FILMS in backup.SKIP_NAMES
    assert rm.drop(st, r["id"]) and not rm.listing(st)


def test_a_film_leaves_as_a_file_and_never_through_a_link(tmp_path):
    st = Store(tmp_path)
    r = rm.new(st, {**rm.clean(shots("One thing.", "Two things."))[0], "title": "Why: 3/4 of it?"})
    at = rm.folder(st, r["id"]) / rm.FILMS
    at.mkdir()
    f = {"name": "scrap-wide-0123456789ab.mp4", "look": "scrap", "shape": "wide"}
    (at / f["name"]).write_bytes(b"film")
    ws = tmp_path / "ws"
    ws.mkdir()
    p = reelroom.to_workspace(st, r, f, str(ws))
    assert p.endswith("stage/why-3-4-of-it-scrapbook-wide.mp4") and Path(p).read_bytes() == b"film"
    shutil.rmtree(ws / "stage")
    (ws / "stage").symlink_to(tmp_path / "elsewhere")
    with pytest.raises(RuntimeError):
        reelroom.to_workspace(st, r, f, str(ws))


def test_one_job_at_a_time_told_as_it_goes(tmp_path):
    async def go():
        told, st = [], Store(tmp_path)
        r = rm.new(st, rm.clean(shots("One thing.", "Two things."))[0])
        gate = asyncio.Event()

        async def tell(ev):
            told.append(ev)

        async def work():
            await gate.wait()
        assert reelroom.begin("ada", r["id"], "write", work, tell) and not reelroom.begin("ada", r["id"], "film", work, tell)
        assert reelroom.busy("ada", r["id"])["what"] == "write" and reelroom.busy("bo", r["id"]) is None
        gate.set()
        await reelroom.wait("ada", r["id"])
        assert reelroom.busy("ada", r["id"]) is None and told[-1]["done"] and told[-1]["type"] == "reel"

        async def bad():
            raise RuntimeError("no browser here")
        reelroom.begin("ada", r["id"], "film", bad, tell)
        await reelroom.wait("ada", r["id"])
        assert told[-1]["error"] == "no browser here"
        gate.clear()
        reelroom.begin("ada", r["id"], "film", work, tell)
        await asyncio.sleep(0)
        assert reelroom.stop("ada", r["id"])
        await reelroom.wait("ada", r["id"])
        assert told[-1]["error"] == "Stopped."
    asyncio.run(go())


def test_written_by_the_brain_with_no_tools(tmp_path, monkeypatch):
    from agentos import executors
    seen = {}

    async def ask(cfg, tb, messages, principal=None, **kw):
        seen.update(who=principal.label, text=messages[1]["content"])
        return json.dumps({"look": "podium", "shots": [{"say": "It has 3 hearts.", "key": "3 hearts", "thing": "watch"}, {"say": "It costs 77 dollars."}, {"say": "Then one stops.", "thing": "clock"}], "caption": "Read this."}), "fake", ""
    monkeypatch.setattr(executors, "ask_fenced", ask)
    st = Store(tmp_path)
    r = rm.new(st, {"title": "", "tag": "", "look": "cutout", "accent": "", "source": "", "caption": "", "hashtags": [], "shots": []}, material="It has 3 hearts.")
    got = asyncio.run(reelroom.write({}, None, st, r, "It has 3 hearts."))
    assert [s["say"] for s in got["reel"]["shots"]] == ["It has 3 hearts.", "Then one stops."] and got["directed"] and got["reel"]["look"] == "podium"
    assert "77" in " ".join(got["said"]) and seen["who"] == "system:reel" and "<material>" in seen["text"] and rm.load(st, r["id"])["by"] == "fake"


def test_the_film_page_needs_nothing_from_anywhere():
    r, _ = rm.clean({"title": "</script><script>alert(1)</script>", "shots": [{"say": "One </script> thing.", "thing": "clock"}, {"say": "Two things."}]})
    html = reelfilm.page(r, {}, None, "tall", 720)
    head = html[:html.index("await import(U.film)")]
    assert "</script><script>alert" not in html and "http://" not in re.sub(r"http://www\.w3\.org\S*", "", head) and "data:image/webp;base64" in html
    assert "default-src 'none'" in reelfilm.CSP and "http" not in reelfilm.CSP and reelfilm.PAGE.startswith("https://") and ".invalid/" in reelfilm.PAGE
    src = (ROOT / "agentos/reelfilm.py").read_text(encoding="utf-8")
    assert "Fetch.failRequest" in src and "~NOTFOUND" in src
    for f in UI.glob("*.js"):
        t = f.read_text(encoding="utf-8")
        assert not re.search(r"\beval\(|new Function|innerHTML|fetch\(|XMLHttpRequest|WebSocket|localStorage", t), f.name


def test_the_page_draws_with_text_nodes_and_knows_the_event():
    js = (ROOT / "agentos/ui/src/js/24zp-reels.js").read_text(encoding="utf-8") + (ROOT / "agentos/ui/src/js/24zq-reelkit.js").read_text(encoding="utf-8")
    assert "innerHTML" not in js and "insertAdjacentHTML" not in js
    ws = (ROOT / "agentos/ui/src/js/09-websocket.js").read_text(encoding="utf-8")
    assert "case 'reel'" in ws
    st = (ROOT / "agentos/ui/src/js/24l-stage.js").read_text(encoding="utf-8")
    assert "['reels','Reels']" in st and "reelHolds(body)" in st and "reelNow(th)" in st


def test_the_agent_and_the_phone_get_it():
    from agentos import executors, phoneforward
    note = stage.note({}, tool="mcp__bento__show_scene")
    assert "format reel" in note and "Never write a video with code" in note and "stage_file" in executors.DOOR_TOOLS
    assert asyncio.iscoroutinefunction(phoneforward.send_reel) and asyncio.iscoroutinefunction(phoneforward.film_to)


@pytest.mark.parametrize("breaks,late", [(False, False), (True, False), (False, True)])
def test_asked_from_a_phone_the_video_goes_back_to_that_chat(tmp_path, monkeypatch, breaks, late):
    from agentos import config as cfgmod, executors, tools
    from agentos.memory import Store as Real
    st = Real(str(tmp_path / "agentos.db"))
    cid = st.create_conversation("hi", origin="telegram")
    sent = []

    class Phone:
        async def send_video(self, data, mime, title, to):
            sent.append(("video", data, to))

        async def send(self, text, to):
            sent.append(("words", text, to))

    async def ask(cfg, tb, messages, principal=None, **kw):
        return json.dumps({"look": "loud", "shots": [{"say": "It has 3 hearts."}, {"say": "Then one stops."}], "caption": "Read this.", "hashtags": ["#sea"]}), "fake", ""

    async def film(cfg, store, uid, rid, looks, *a, **k):
        if breaks:
            raise RuntimeError("no browser here")
        at = rm.folder(store, rid) / rm.FILMS
        at.mkdir()
        name = f"loud-tall-{rm.sig(rm.load(store, rid)['reel'], 'loud', 'tall', False)}.mp4"
        (at / name).write_bytes(b"film")
        return [{"name": name, "look": looks[0], "shape": "tall"}]
    monkeypatch.setattr(executors, "ask_fenced", ask)
    monkeypatch.setattr(reelroom, "film", film)
    monkeypatch.setattr(reelfilm, "cant", lambda cfg: "")
    tb = tools.Toolbox({**cfgmod.DEFAULTS, "workspace": str(tmp_path / "ws")}, st)
    tb.bridge = lambda ch: 1 / 0                                     # a tool reaches no phone
    rows = {}

    async def go():
        t0 = 0.0 if not late else 9e12
        rows["said"] = await tb.stage_file("reel", about="It has 3 hearts.", look="loud", _conv=cid)
        await reelroom.wait("", rm.listing(st)[0]["id"])
        assert sent == [], "asked at the desk, nothing goes anywhere"
        t = reelroom.follow(st, "", cid, t0, Phone(), "telegram", "42")
        assert (t is None) == late
        if t:
            await t
    asyncio.run(go())
    assert "-loud.mp4" in rows["said"]
    if late:
        assert sent == []
    elif breaks:
        assert sent == [("words", "The reel is written, but its video didn't get here: no browser here", 42)]
    else:
        assert sent == [("video", b"film", 42), ("words", "Read this.\n\n#sea", 42)]


def test_only_the_bridge_that_was_asked_sends_it():
    for f, ch in (("telegram.py", "telegram"), ("whatsapp.py", "whatsapp")):
        src = (ROOT / "agentos" / f).read_text(encoding="utf-8")
        assert f'cid, t_ask, self, "{ch}"' in src and "t_ask = time.time()" in src
    assert "phoneforward" not in (ROOT / "agentos/tools.py").read_text(encoding="utf-8")


NODE = r"""
const el = () => new Proxy({ width: 8, height: 8, canvas: { width: 8, height: 8 } }, { get: (t, k) => k in t ? t[k] : k === 'measureText' ? s => ({ width: String(s).length * 9 }) : () => el(), set: (t, k, v) => (t[k] = v, true) });
globalThis.document = { createElement: () => ({ width: 0, height: 0, getContext: () => el() }) };
const R = await import('./reel.js');
const S = { shots: [{ say: 'Your best idea comes at night.', key: 'best idea' }, { say: 'Sleep, then look again.', key: 'again' }] };
const C = R.clock(S, [], 100), beat = .6, out = {};
out.beats = C.every(s => Math.abs(s.d / beat - Math.round(s.d / beat)) < 1e-6 && s.d >= 4 * beat);
out.order = C.every(s => s.at.every((t, i) => t < s.d && (!i || t > s.at[i - 1])));
out.voice = R.clock(S, [{ dur: 4, at: .2, end: 3.9 }], 100)[0];
out.voice = out.voice.d > 4 && out.voice.at[0] > .4;
out.split = R.split({ words: 'It comes at night, then stays'.split(' '), key: 'at night' });
out.same = [R.counted({ value: '2,600 t' }, 1), R.counted({ value: '2,600 t' }, 0), R.counted({ value: '59%' }, 1), R.counted({ value: 'lots' }, .5)];
const L = R.lay({ words: 'It comes at night, when the clock stops mattering to anybody at all here'.split(' '), at: Array(14).fill(0), key: 'at night' }, { x: 0, y: 0, w: 400, h: 400 }, { size: 60, key: 200, face: 'plain', weight: 500, keyFace: 'tall', keyWeight: 700 });
out.inside = L.words.length === 14 && L.words.every(w => w.x >= 0 && w.x + w.w <= 401) && L.h <= 400 && L.words.filter(w => w.key).length === 2;
console.log(JSON.stringify(out));
"""


@pytest.mark.skipif(not shutil.which("node"), reason="node draws the check")
def test_the_clock_keeps_to_the_beat_and_words_stay_in_their_box(tmp_path):
    for f in UI.glob("*.js"):
        shutil.copy(f, tmp_path)
    (tmp_path / "package.json").write_text('{"type":"module"}')
    (tmp_path / "t.mjs").write_text(NODE, encoding="utf-8")
    p = subprocess.run(["node", str(tmp_path / "t.mjs")], capture_output=True, text=True, timeout=60)
    assert p.returncode == 0, p.stderr[-800:]
    out = json.loads(p.stdout)
    assert out["beats"] and out["order"] and out["voice"] and out["inside"], out
    assert out["split"] == [[0, 1], [2, 3], [4, 5]] and out["same"] == ["2,600 t", "0 t", "59%", "lots"], out
