"""Reels, what one is made with: the band, the ways a thing moves, the richer shots, looking facts up first, lengths and series,
music and pictures made by a connected service after a yes, and styles of the person's own that a registry can carry."""
import asyncio
import json
import re
import shutil
import subprocess
from pathlib import Path

import pytest

from agentos import reel as rm, reelfilm, reelmake, reelroom, reelstyle as rs

ROOT = Path(__file__).resolve().parents[1]
UI = ROOT / "agentos/ui/assets/reel"
JPG = b"\xff\xd8\xff" + b"0" * 40
WAV = b"RIFF\x00\x00\x00\x00WAVEfmt " + b"0" * 40
MP4 = b"\x00\x00\x00\x18ftypisom" + b"0" * 40


class Store:
    def __init__(self, at):
        self.path = str(at / "agentos.db")
        self.rows = {}

    def log(self, *a, **k):
        pass

    def asset_get(self, aid):
        return self.rows.get(aid)


def shots(*says, **more):
    return {"title": "T", "shots": [{"say": s} for s in says], **more}


def names(js, what):
    m = re.search(what + r"\s*=\s*\{(.*?)\n\};", js, re.S)
    return re.findall(r"^  (\w+): ", m[1], re.M)


# ---- the closed sets are one set, in Python and in the engine ----

def test_every_list_is_the_same_on_both_sides():
    music, reel, more = ((UI / f"{n}.js").read_text(encoding="utf-8") for n in ("music", "reel", "more"))
    assert tuple(names(music, "TRACKS")) == rm.TRACKS == tuple(rs.TRACKS) == tuple(rs.TRACK_WORDS)
    cuts = set(names(reel, "const MOVE") + names(reel, "const OPEN")) | set(re.findall(r"(\w+): \[-?\d", re.search(r"const PUSH = \{(.*?)\};", reel)[1]))
    assert set(rs.CUTS) <= cuts, set(rs.CUTS) - cuts
    looks = (UI / "looks.js").read_text(encoding="utf-8")
    for used in re.findall(r"cuts: \[([^\]]+)\]", looks):
        assert set(re.findall(r"'(\w+)'", used)) <= cuts
    assert {k for k in rs.GRADES if k} <= set(re.findall(r"(\w+): \(g, W, H", reel))
    assert {k for k in rs.FRAMES if k} <= set(re.findall(r"^  (\w+): \(g, W, H", reel, re.M))
    act = (UI / "act.js").read_text(encoding="utf-8")
    assert {k for k in rs.MARKS if k} <= set(re.findall(r"kind === '(\w+)'", act))
    assert {k for k in rm.DATA if k not in ("bars", "list", "num")} == set(re.findall(r"'(\w+)'", re.search(r"export const MORE = \[(.*?)\]", more)[1]))
    moving = set(" ".join(re.findall(r"\.\.\.W\('\w+', '([^']+)'\)", act)).split())
    assert moving <= set(rm.things()), moving - set(rm.things())
    assert len(moving) > 80, "most objects have a way of moving of their own"
    assert set(rs.FACES) == set(re.findall(r"(\w+): 'Reel", (UI / "base.js").read_text(encoding="utf-8")))


def test_the_band_has_every_instrument_a_tune_asks_for():
    book = json.loads((UI / "band.json").read_text(encoding="utf-8"))
    t = (UI / "music.js").read_text(encoding="utf-8") + (UI / "sound.js").read_text(encoding="utf-8") + (UI / "act.js").read_text(encoding="utf-8")
    asked = set(re.findall(r"\bi: '(\w+)'", t)) | set(re.findall(r"add\([^,]+, '(\w+)'", t))
    assert asked and asked <= set(book), asked - set(book)
    assert (UI / "band.mp3").stat().st_size < 2_600_000
    said = (ROOT / "THIRD_PARTY_NOTICES.md").read_text(encoding="utf-8")
    assert "MuseScore_General" in said and "Sonic Pi" in said


@pytest.mark.skipif(not shutil.which("node"), reason="node plays the check")
def test_a_tune_is_written_for_the_reel_it_is_under(tmp_path):
    for f in UI.glob("*.js"):
        shutil.copy(f, tmp_path)
    (tmp_path / "package.json").write_text('{"type":"module"}')
    (tmp_path / "t.mjs").write_text(r"""
const M = await import('./music.js'), A = await import('./act.js'), out = {};
const book = JSON.parse((await import('node:fs')).readFileSync(process.argv[2] + '/band.json', 'utf8'));
for (const track of Object.keys(M.TRACKS)) for (const seed of [0, 1, 2]) {
  const bpm = M.TRACKS[track].bpm, o = { track, seed, bpm, beats: 48, turn: 24, cuts: [0, 6, 12, 18, 24, 30, 36, 42], dur: 48 * 60 / bpm }, E = M.compose(o), again = M.compose(o);
  const T = 24 * 60 / bpm, loud = (a, b) => E.filter(e => e.t >= a && e.t < b).reduce((n, e) => n + e.v, 0);
  out[track + seed] = { ok: E.length > 60 && E.every(e => Number.isFinite(e.t) && Number.isFinite(e.v) && e.t >= 0 && e.t < o.dur + .2 && book[e.i]), same: JSON.stringify(E) === JSON.stringify(again), lifts: loud(T, T * 1.5) > loud(0, T * .5) * 1.25, first: E.some(e => e.t < .05), all: JSON.stringify(E) };
}
const T = Object.keys(M.TRACKS); out.differ = T.every(t => out[t + 0].all !== out[t + 1].all); for (const k of Object.keys(out)) if (out[k].all) delete out[k].all;
// everything that is drawn over a shot can be drawn: each mark, what comes off each thing, each frame, light and richer shot
const g = new Proxy({ canvas: { width: 8, height: 8 } }, { get: (t, k) => k in t ? t[k] : k === 'measureText' ? s => ({ width: String(s).length * 9 }) : () => g, set: (t, k, v) => (t[k] = v, true) });
globalThis.document = { createElement: () => ({ width: 0, height: 0, getContext: () => g }) };
const V = { W: 1080, H: 1920, accent: '#149a4b', tall: true }, R = await import('./reel.js'), More = await import('./more.js'), drawn = [];
Object.assign(A.ON, { beat: .5, u: 1, V });
const Lw = { words: [{ key: true, x: 100, y: 500, w: 400, size: 200, at: .2 }] };
for (const k of ['brush', 'bar', 'burst', 'ring', 'stars', 'box', 'sweep']) { A.mark(g, Lw, .9, k, {}); A.mark(g, { words: [] }, .9, k, { word: 'x', wat: .1 }); drawn.push(k) }
for (const n of Object.keys(A.WAYS)) for (const d of [.1, 1.1]) for (const back of [true, false]) A.aura(g, A.act(n, d, 0), d, 0, 0, 300, 300, back);
for (const k of Object.keys(R.GRADE)) R.GRADE[k](g, 1080, 1920, '#149a4b', {}); for (const k of Object.keys(R.FRAME)) R.FRAME[k](g, 1080, 1920, '#149a4b');
const o = { color: '#111111', accent: '#149a4b' }, B = { x: 0, y: 0, w: 900, h: 700 };
More.land(JSON.parse((await import('node:fs')).readFileSync(process.argv[2] + '/../world-110m.json', 'utf8')));
for (const s of [{ points: [{ label: 'a', value: 1, text: '1m' }, { label: 'b', value: 3, text: '3m' }, { label: 'c', value: 2, text: '2m' }] }, { versus: [{ label: 'a', value: '1' }, { label: 'b', value: '2' }] }, { times: [{ when: '1', label: 'a' }, { when: '2', label: 'b' }] },
  { share: { value: 40, label: 'x' } }, { map: { route: true, places: [{ name: 'A', lat: 45, lon: 12 }, { name: 'B', lat: 13, lon: 43 }] } }, { chat: [{ text: 'a b c' }, { text: 'b', me: true }] }, { quote: { text: 'a b c d', by: 'x' } }]) for (const u of [0, .6, 3]) for (const b of [B, { ...B, w: 500, h: 900 }]) if (!More.more(g, s, b, u, o)) throw new Error('not drawn: ' + JSON.stringify(s));
out.drawn = drawn.length === 7; out.acts = Object.keys(A.WAYS).every(n => [0, .2, .7, 1.4, 3].every(d => { const m = A.act(n, d, 0); return [m.dx, m.dy, m.turn, m.sx, m.sy].every(Number.isFinite) }));
out.still = JSON.stringify(A.act('clock', 1.23, 0)) === JSON.stringify(A.act('clock', 1.23, 0));
console.log(JSON.stringify(out));
""", encoding="utf-8")
    p = subprocess.run(["node", str(tmp_path / "t.mjs"), str(UI)], capture_output=True, text=True, timeout=60)
    assert p.returncode == 0, p.stderr[-900:]
    out = json.loads(p.stdout)
    assert out.pop("differ") and out.pop("acts") and out.pop("still") and out.pop("drawn")
    bad = {k: v for k, v in out.items() if not (v["ok"] and v["same"] and v["lifts"] and v["first"])}
    assert not bad, bad


# ---- the richer shots, read field by field ----

def test_each_kind_of_shot_is_read_and_a_broken_one_is_left_as_words():
    good = {"points": [{"label": str(y), "value": v, "text": f"{v}m"} for y, v in ((1900, 1), (1950, 2), (2000, 7))], "versus": [{"label": "a", "value": "$5"}, {"label": "b", "value": "$1"}],
            "times": [{"when": "1816", "label": "one"}, {"when": "1921", "label": "two"}], "share": {"value": "83%", "label": "x"}, "map": {"route": True, "places": [{"name": "Venice", "lat": 45.4, "lon": 12.3}, {"name": "Mocha", "lat": 13.3, "lon": 43.2}]},
            "chat": [{"text": "hi"}, {"text": "yes", "me": True}], "quote": {"text": "Even bad coffee is better than none.", "by": "Somebody"}}
    bad = {"points": [{"value": 1}], "versus": [{"value": "1"}], "times": [{"when": "1816"}], "share": {"value": 140}, "map": {"places": [{"name": "Nowhere", "lat": 400, "lon": 1}]}, "chat": [{"text": ""}], "quote": {"text": "Hm."}}
    x, said = rm.clean({"shots": [{"say": f"Line {k}.", k: v} for k, v in good.items()]})
    assert not said and [next(k for k in rm.DATA if k in s) for s in x["shots"]] == list(good) and x["shots"][3]["share"]["value"] == 83
    y, _ = rm.clean({"shots": [{"say": f"Line {k}.", k: v} for k, v in bad.items()]})
    assert all(not any(k in s for k in rm.DATA) for s in y["shots"])
    z, said = rm.clean({"shots": [{"say": "One.", "things": ["tea", "croissant", "zzgloop"], "many": True}, {"say": "Two."}], "turn": 1, "openings": ["Another way in.", "One.", "x " * 40]})
    assert z["shots"][0]["things"] == ["tea", "croissant"] and z["shots"][0]["many"] and "zzgloop" in said[0] and z["turn"] == 1 and z["openings"] == ["Another way in."]


def test_words_that_are_cut_never_end_in_the_middle_of_a_phrase():
    assert rm._s("60-kilogram bags, forecast for 2026/27", 34) == "60-kilogram bags, forecast" and rm._s("bags of the", 34) == "bags of the" and rm._s("a b", 2) == "a"


def test_numbers_and_quotes_that_were_not_given_are_dropped():
    x, _ = rm.clean({"turn": 2, "openings": ["Only 12 did it.", "Nobody did it."], "shots": [
        {"say": "It grew.", "points": [{"label": "a", "value": 1}, {"label": "b", "value": 2}, {"label": "c", "value": 77}]}, {"say": "Most of them.", "share": {"value": 83}}, {"say": "It turned here."},
        {"say": "She said it.", "quote": {"text": "I never slept again.", "by": "Ada"}}, {"say": "He said it.", "quote": {"text": "I slept, then I knew!", "by": "Bo"}}, {"say": "Then this.", "times": [{"when": "1816", "label": "a"}, {"when": "1999", "label": "b"}]}]})
    y, said = rm.unknown(x, "83% of them, in 1816. Bo wrote: “I slept, then I knew.”")
    assert [s["say"] for s in y["shots"]] == ["Most of them.", "It turned here.", "He said it."] and y["turn"] == 1 and y["openings"] == ["Nobody did it."]
    assert len(said) == 3 and any("nobody says it" in s for s in said)


def test_an_answers_own_map_dates_and_line_become_those_shots():
    raw = rm.from_story([{"kind": "map", "title": "Where", "say": "It went by ship.", "route": True, "points": [{"label": "Mocha", "lat": 13.3, "lon": 43.2}, {"label": "Venice", "lat": 45.4, "lon": 12.3}]},
                         {"kind": "timeline", "title": "When", "events": [{"when": "1475", "label": "Istanbul"}, {"when": "1645", "label": "Venice"}]},
                         {"kind": "chart", "chart_type": "line", "title": "How much", "series": [{"name": "t", "points": [[1900, 1], [1950, 2], [1980, 5], [2000, 7]]}]}], "How did coffee travel?")
    x, _ = rm.clean(raw)
    kinds = [next((k for k in rm.DATA if k in s), "") for s in x["shots"]]
    assert "map" in kinds and "times" in kinds and "points" in kinds and len(x["shots"]) <= rm.FIRST_CUT and next(s for s in x["shots"] if "map" in s)["map"]["route"]


# ---- how long, looked up first, and as a series ----

def test_the_length_asked_for_is_the_length_written():
    for secs, (lo, hi) in rm.LENGTHS.items():
        t = rm.prompt("x", seconds=secs)[0]["content"]
        assert f"{lo} to {hi} of them, about {secs} seconds" in t and "{" + "things}" not in t and "{tracks}" not in t and "lofi (" in t


def test_facts_are_kept_with_who_says_them_and_an_unread_one_is_left_out():
    got = rm.clean_facts({"facts": [{"say": "It has three hearts and one stops.", "from": "A museum, 2020", "url": "https://museum.example/a"}, {"say": "I remember this one.", "url": ""}, {"say": "And this too.", "url": "file:///etc/passwd"}, "x"]})
    assert len(got) == 1 and "A museum, 2020" in rm.facts_text(got)
    x, _ = rm.clean({"shots": [{"say": "Most did.", "share": {"value": 83}}, {"say": "In 1816 it began."}, {"say": "It cost 12 dollars.", "num": {"value": "12 dollars"}, "src": "made up"}]})
    y = rm.sourced(x, [{"say": "In 1816 a thing began.", "from": "Nobody", "url": "https://n.example"}, {"say": "83 of a hundred did.", "from": "A lab, 2021", "url": "https://lab.example/1"}])
    assert [s.get("src") for s in y["shots"]] == ["A lab, 2021", None, None], "each number names who says that number, and never what the AI wrote there"
    assert "Each one you READ" in rm.FIND and "they are not for you" in rm.FIND and "they are not for you" in rm.PARTS


def _brain(monkeypatch, answers, seen):
    from agentos import executors

    async def ask(cfg, tb, messages, principal=None, **kw):
        seen.append(messages)
        return answers.pop(0), "fake", ""

    async def forward(engine, text, cfg, ws, emit=None, tools=None, **kw):
        seen.append({"web": text, "tools": tools})
        await emit({"type": "tool_start", "name": "WebSearch"})
        return json.dumps({"facts": [{"say": f"Fact number {i} is that 4{i} of them slept.", "from": "A lab, 2021", "url": f"https://lab.example/{i}"} for i in range(4)]}), None
    monkeypatch.setattr(executors, "ask_fenced", ask)
    monkeypatch.setattr(executors, "forward", forward)
    monkeypatch.setattr(executors, "resolve_engine", lambda cfg: "claude-code")
    monkeypatch.setattr(executors, "drives", lambda e: True)


def test_it_is_looked_up_first_and_only_with_the_web(tmp_path, monkeypatch):
    from agentos import executors
    st, seen, told = Store(tmp_path), [], []
    _brain(monkeypatch, [json.dumps(shots("41 of them slept.", "Then they knew.", "It took 999 years.", look="loud"))], seen)
    r = rm.new(st, {"title": "Sleep", "tag": "", "look": "cutout", "accent": "", "source": "", "caption": "", "hashtags": [], "shots": []}, material="Sleep", seconds=60)

    async def tell(ev):
        told.append(ev.get("busy") or {})
    reelroom.BUSY[("", r["id"])] = {"what": "find", "t0": 0}
    got = asyncio.run(reelroom.write({}, None, st, r, "Sleep", find=True, tell=tell))
    reelroom.BUSY.clear()
    assert seen[0]["tools"] == executors.WEB_ALLOW and "<topic>\nSleep" in seen[0]["web"]
    assert "Fact number 1" in seen[1][1]["content"] and "about 60 seconds" in seen[1][0]["content"]
    assert [s["say"] for s in got["reel"]["shots"]] == ["41 of them slept.", "Then they knew."] and len(got["facts"]) == 4 and "999" in " ".join(got["said"])
    assert rm.view(st, got)["facts"][0]["url"] == "https://lab.example/0" and [b.get("what") for b in told][-1] == "write"


def test_a_series_is_planned_once_and_each_part_written(tmp_path, monkeypatch):
    st, seen = Store(tmp_path), []
    _brain(monkeypatch, [json.dumps({"title": "Better sleep", "parts": [{"title": "One", "about": "why"}, {"title": "Two", "about": "how"}]}), json.dumps(shots("First thing.", "Second thing.")), json.dumps(shots("Third thing.", "Fourth thing."))], seen)
    r = rm.new(st, {"title": "Sleep", "tag": "", "look": "cutout", "accent": "", "source": "", "caption": "", "hashtags": [], "shots": []}, material="Sleep")
    got = asyncio.run(reelroom.series({}, None, st, r, "Sleep and how to do it", "studio", 2, False))
    assert [x["series"]["part"] for x in got] == [1, 2] and got[0]["id"] == r["id"] and got[0]["series"]["id"] == got[1]["series"]["id"] and got[1]["reel"]["look"] == "studio"
    assert "part 2 of 2" in seen[2][1]["content"] and [x["id"] for x in rm.listing(st)][:2] == [got[0]["id"], got[1]["id"]]
    with pytest.raises(ValueError):
        rm.clean_parts({"parts": [{"title": "only one"}]}, 3)


# ---- songs and clips ----

def test_a_song_or_a_clip_is_what_its_bytes_say(tmp_path):
    st = Store(tmp_path)
    r = rm.new(st, rm.clean(shots("One.", "Two."))[0])
    song, clip = rm.keep_media(st, r["id"], WAV), rm.keep_media(st, r["id"], MP4)
    assert song.startswith("song-") and song.endswith(".wav") and clip.startswith("clip-") and clip.endswith(".mp4")
    assert rm.keep_media(st, r["id"], b"<html>" + b"0" * 40) == "" and rm.keep_media(st, r["id"], JPG) == "" and rm.held(st, r["id"]) == {song, clip}
    assert rm.pic_path(st, r["id"], song) and not rm.pic_path(st, r["id"], "../reel.json")
    r = reelroom.use(st, r, song)
    r = reelroom.use(st, r, clip, 1, "Mine")
    assert r["reel"]["music"]["song"] == song and r["reel"]["shots"][1]["clip"] == clip
    a = rm.sig(r["reel"], "loud", "tall", False)
    x, _ = rm.clean({**r["reel"], "music": {"song": "song-0000000000000000.mp3"}}, rm.held(st, r["id"]))
    assert "music" not in x and rm.sig(x, "loud", "tall", False) != a, "a song that isn't kept here is never named, and another tune is another film"
    y, _ = rm.clean({**r["reel"], "music": {"song": song, "bpm": 100.2, "at": .1}}, rm.held(st, r["id"]))
    assert y["music"]["bpm"] == 100.2 and rm._music({"song": song, "bpm": 9000}, {song}) == {"song": song, "song_name": ""}
    html = reelfilm.page({**y, "look": "loud"}, {}, None, "tall", 720, song=WAV, clips={clip: [JPG]})
    assert "data:image/jpeg;base64" in html and '"song"' in html


# ---- made by a service that is connected ----

HF = [{"name": n, "description": d, "reads": n.startswith(("estimate", "jobs", "models"))} for n, d in (
    ("generate_audio", "Generate speech, music or sound effects."), ("generate_video", "Generate a video."), ("generate_image", "Generate an image"), ("generate_image_batch", "x"),
    ("estimate_audio_cost", "price"), ("create_website", "Create a website with images"), ("voice_change", "Change a voice"), ("jobs_wait", "wait"))]


def test_what_a_service_can_make_is_read_from_its_own_tools():
    assert reelmake.can(HF) == {"music": "generate_audio", "voice": "generate_audio", "clip": "generate_video", "pic": "generate_image"}
    assert reelmake.can([{"name": "text_to_video", "description": "x"}, {"name": "text_to_image", "description": "x"}]) == {"clip": "text_to_video", "pic": "text_to_image"}
    assert reelmake.can([{"name": "compose_music", "description": ""}, {"name": "text_to_speech", "description": "speech"}, {"name": "create_voice", "description": ""}]) == {"music": "compose_music", "voice": "text_to_speech"}
    assert set(reelmake.can([{"name": "create_predictions", "description": "Run a model"}])) == set(reelmake.KINDS)
    for t in ("create_issue", "Create an issue with an image"), ("create_playlist", "Create a playlist of songs"), ("generate_report", "Generate a report"), ("list_videos", "List your videos"):
        assert reelmake.can([{"name": t[0], "description": t[1]}]) == {}, t
    live = [{"name": "higgsfield", "status": "connected", "enabled": True, "tools": HF}, {"name": "runway", "status": "error", "enabled": True, "tools": HF}]
    assert reelmake.makers(live) == [{"server": "higgsfield", "name": "Higgsfield", "makes": ["music", "voice", "clip", "pic"], "prices": True}] and reelmake.makers(None) == []


def test_the_file_is_the_one_the_service_gave_never_one_the_ai_says():
    out = ['{"status":"done","url":"https:\\/\\/cdn.example\\/a.mp3?x=1\\u0026y=2"}', "ok https://help.example/docs."]
    assert reelmake.pick(out, "Ready: https://cdn.example/a.mp3?x=1&y=2") == ("url", "https://cdn.example/a.mp3?x=1&y=2")
    assert reelmake.pick(out, "https://evil.example/a.mp3") == ("url", "https://cdn.example/a.mp3?x=1&y=2") and reelmake.pick(["done"], "https://evil.example/a.mp3") == ("", "")
    assert reelmake.pick(["[audio saved as asset ab12cd · audio/wav]"], "") == ("asset", "ab12cd")


class Control:
    def __init__(self, outs, said):
        self.outs, self.said, self.asked = outs, said, None

    async def run_subagent(self, defn, task, **kw):
        self.asked = (defn, task, kw)
        for o in self.outs:
            await kw["ui_emit"]({"type": "tool_end", "output": o})
        return {"status": "ok", "content": self.said}


def test_one_agent_with_one_service_makes_one_thing(tmp_path):
    st = Store(tmp_path)
    f = tmp_path / "a.wav"
    f.write_bytes(WAV)
    st.rows["ab12cd"] = {"path": str(f)}
    r = rm.new(st, rm.clean(shots("One.", "Two."))[0])
    c = Control(["[audio saved as asset ab12cd]"], "Ready.")
    got = asyncio.run(reelroom.made({}, None, c, st, "", r["id"], "music", "higgsfield", "warm", None, 24, 96))
    defn, task, kw = c.asked
    assert defn["tools"] == ["mcp:higgsfield"] and kw["kind"] == "make" and kw["escalate"] is True and "ONCE" in defn["soul"] and "costs" in defn["soul"]
    assert "warm" in task and "96 beats a minute" in task and got["reel"]["music"]["song"].startswith("song-")
    with pytest.raises(RuntimeError, match="approved"):
        asyncio.run(reelroom.made({}, None, Control(["[denied] The user said no to this step"], "They said no."), st, "", r["id"], "clip", "higgsfield", "", 1))
    st.rows["ab12cd"]["path"] = str(f)
    with pytest.raises(RuntimeError, match="isn't"):
        asyncio.run(reelroom.made({}, None, Control(["[audio saved as asset ab12cd]"], "Ready."), st, "", r["id"], "clip", "higgsfield", "", 1))


def test_that_agent_has_no_other_tool_and_the_gate_asks():
    src = (ROOT / "agentos/fabric.py").read_text(encoding="utf-8")
    i = src.index('if kind == "make":')
    assert "tools = [t for t in tools if t.startswith(\"mcp_\")]" in src[i:i + 260] and '"lookup", "make"' in src
    srv = (ROOT / "agentos/server.py").read_text(encoding="utf-8")
    i = srv.index('elif act == "make":')
    assert "reelmake.makers(_mcp_live())" in srv[i:i + 700] and 'b.get("yes") is not True' in srv[i:i + 1500], "their own key is spent on their own yes"
    assert "higgsfield" not in (ROOT / "agentos/ui/src/js/24zq-reelkit.js").read_text(encoding="utf-8").lower()


# ---- styles ----

def test_a_style_is_read_off_the_lists_and_kept(tmp_path):
    st = Store(tmp_path)
    s, said = rs.clean({"name": "Harbour", "base": "Scrapbook", "accent": "#0F8F86", "ground": "#111111", "faces": {"key": "hand", "text": "wingdings"}, "cuts": ["iris", "explode"], "mark": "burst", "grade": "fade", "frame": "gold",
                        "motion": "calm", "track": "jazz", "sign": "Paper & Co", "code": "alert(1)"})
    assert s["base"] == "scrap" and s["accent"] == "#0f8f86" and s["ground"] == "" and s["faces"] == {"key": "hand"} and s["cuts"] == ["iris"] and s["frame"] == "" and "code" not in s
    assert len(said) == 4 and any("light colour" in x for x in said) and any("code" in x for x in said)
    a, _ = rs.save(st, s)
    b, _ = rs.save(st, s)
    assert (a["name"], b["name"]) == ("Harbour", "Harbour 2") and rs.ID.match(a["id"]) and rs.of(st, "harbour") == (a["id"], rs.load(st, a["id"])) and rs.of(st, "Loud") == ("loud", None) and rs.of(st, "nope") == ("", None)
    r = rm.new(st, {**rm.clean(shots("One.", "Two."))[0], "look": a["id"]})
    x, _ = rm.clean({**r["reel"]})
    assert x["look"] == a["id"] and rm.sig(x, a["id"], "tall", False, a) != rm.sig(x, a["id"], "tall", False, {**a, "grade": "warm"}) and rm.sig(x, a["id"], "tall", False, a) == rm.sig(x, a["id"], "tall", False, {**a, "name": "Other"})
    assert rs.drop(st, a["id"]) and not rs.load(st, a["id"]) and not rs.drop(st, "../../etc")


def test_every_look_can_be_a_base_and_every_choice_has_words():
    for base in rm.LOOKS:
        s, said = rs.clean({"base": base, "mark": "", "ground": "#fbeed3"})
        assert s["base"] == base and s["mark"] == "" and (s["ground"] != "") == (base in rs.GROUNDED) and rs.words(s)[0].startswith("Built on ")
    p = rs.prompt("like a brand")[0]["content"]
    assert all(k in p for t in (rs.CUTS, rs.TRACKS, rm.FITS) for k in t) and "Never use them as the name" in p


def test_asked_in_words_with_or_without_an_ai(tmp_path, monkeypatch):
    from agentos import executors
    st, ans = Store(tmp_path), [json.dumps({"name": "Night Shift", "base": "studio", "accent": "#2456e6", "track": "lofi"}), "", "no json here"]

    async def ask(*a, **k):
        return ans.pop(0), "x", ""
    monkeypatch.setattr(executors, "ask_fenced", ask)
    a, said = asyncio.run(reelroom.style({}, None, st, "dark and quiet"))
    assert a["name"] == "Night Shift" and not said
    b, said = asyncio.run(reelroom.style({}, None, st, "a warm faded film look in teal with jazz, calm"))
    assert (b["accent"], b["grade"], b["frame"], b["track"], b["motion"]) == ("#0f8f86", "warm", "film", "jazz", "calm") and "closest match" in said[0]
    c, _ = asyncio.run(reelroom.style({}, None, st, "make it trap", a["id"]))
    assert c["id"] == a["id"] and c["track"] == "trap" and c["base"] == "studio" and len(rs.listing(st)) == 2
    with pytest.raises(ValueError):
        asyncio.run(reelroom.style({}, None, st, "  "))


def test_a_registry_carries_the_style_and_its_lines_and_nothing_of_theirs(tmp_path):
    from agentos import registryhub as hub
    st, other = Store(tmp_path / "a"), Store(tmp_path / "b")
    (tmp_path / "a").mkdir()
    (tmp_path / "b").mkdir()
    s, _ = rs.save(st, {"name": "Harbour", "line": "Sunny.", "base": "scrap", "accent": "#0f8f86", "sign": "Ada Harbour", "track": "acoustic"})
    r = rm.new(st, {**rm.clean({**shots("One.", "Two."), "look": s["id"]})[0]}, directed=True)
    pic, song = rm.keep_pic(st, r["id"], JPG), rm.keep_media(st, r["id"], WAV)
    r = reelroom.use(st, reelroom.use(st, r, pic, 0, "Ada's camera"), song)
    pkg = hub.package("reel", st, {}, name="Harbour")
    text = json.dumps(pkg)
    assert pkg["format"] == hub.KINDS["reel"] == rs.FORMAT and pic not in text and song not in text and "Ada" not in text and len(pkg["example"]["shots"]) == 2
    rep = hub.report("reel", json.dumps({**pkg, "licence": {"id": "MIT"}}))
    assert not rep["blocking"], rep["blocking"]
    assert any("Built on Scrapbook" in w for w in rep["reel_words"])
    assert hub.report("reel", json.dumps({**pkg, "style": {**pkg["style"], "cuts": ["explode"]}}))["blocking"], "what wouldn't arrive whole isn't published"
    rs.save(other, {"name": "Harbour", "base": "loud"})
    pv = rs.preview(other, pkg)
    made = rs.install(other, {**pkg, "slug": "harbour"})
    assert pv["renamed"] and made["style"]["name"] == pv["name"] == "Harbour 2" and rm.load(other, made["reel"]["id"])["reel"]["look"] == made["style"]["id"]
    assert [x["name"] for x in rs.publishable(other)] == ["Harbour"], "somebody else's style isn't yours to publish"
    new = rs.install(other, {**pkg, "style": {**pkg["style"], "track": "jazz"}, "slug": "harbour"}, made["style"]["id"])
    assert new["style"]["id"] == made["style"]["id"] and new["style"]["name"] == "Harbour 2" and new["style"]["track"] == "jazz" and "reel" not in new and len(rs.listing(other)) == 2


def test_the_agent_makes_a_style_and_music_only_from_a_service_that_is_there(tmp_path, monkeypatch):
    from agentos import config as cfgmod, executors, tools
    from agentos.memory import Store as Real
    st = Real(str(tmp_path / "agentos.db"))

    async def ask(*a, **k):
        return json.dumps({"name": "Harbour", "base": "scrap", "track": "jazz"}), "x", ""
    monkeypatch.setattr(executors, "ask_fenced", ask)
    tb = tools.Toolbox({**cfgmod.DEFAULTS, "workspace": str(tmp_path / "ws")}, st)
    said = asyncio.run(tb.stage_file("reel_style", about="a harbour"))
    assert "Harbour" in said and "Jazz music" in said and rs.listing(st)[0]["name"] == "Harbour"
    assert asyncio.run(tb.stage_file("reel", about="It has three hearts.", music_by="Runway")).startswith("[error] Runway isn't connected")
    assert "reel_style" in (ROOT / "agentos/stage.py").read_text(encoding="utf-8")
