"""Who reads a reel aloud: the narrator and its voices, another voice for a line, a recording cut into its lines, and the natural
voices, which speak in a process of their own (a stand-in for the library here, the real worker)."""
import asyncio
import io
import json
import re
import shutil
import subprocess
import wave
from pathlib import Path

import pytest

from agentos import naturalvoice as nv, reel as rm, reelfilm, reelmake, reelroom, reelstyle, reelvoice, speech

ROOT = Path(__file__).resolve().parents[1]
UI = ROOT / "agentos/ui/assets/reel"
WAV = b"RIFF\x00\x00\x00\x00WAVEfmt " + b"0" * 40
FAKE = '''
class _C:
    def __init__(self, **k): self.__dict__.update(k)
OfflineTtsKokoroModelConfig = OfflineTtsModelConfig = OfflineTtsConfig = _C
class OfflineTts:
    def __init__(self, c): self.lang = c.model.kokoro.lang
    def generate(self, text, sid=0, speed=1.0):
        if text == "stop here": import os; os._exit(3)
        if text == "too odd": raise ValueError("no such sound")
        return _C(samples=[0.5, -2.0] * (100 * len(text) + sid), sample_rate=24000)
'''


class Store:
    def __init__(self, at):
        self.path = str(at / "agentos.db")

    def log(self, *a, **k):
        pass


@pytest.fixture
def voices(tmp_path, monkeypatch):
    at = tmp_path / "voices"
    (at / "lib/sherpa_onnx").mkdir(parents=True)
    (at / "lib/sherpa_onnx/__init__.py").write_text(FAKE)
    (at / nv.MODEL).mkdir()
    for f in nv.FILES:
        (at / nv.MODEL / f).write_text("x")
    monkeypatch.setenv("AGENTOS_NATURAL_VOICE_DIR", str(at))
    yield at
    nv.stop()


@pytest.fixture
def none(tmp_path, monkeypatch):
    monkeypatch.setenv("AGENTOS_NATURAL_VOICE_DIR", str(tmp_path / "nothing"))
    monkeypatch.setattr(speech, "system_tool", lambda: ("", "nothing here speaks"))


def a_reel(store, *says, **more):
    return rm.new(store, rm.clean({"title": "T", "shots": [{"say": s} for s in says or ("One line here.", "And a second.")], **more})[0])


# ---- the natural voices ----

def test_there_are_different_voices_women_and_men_in_several_languages():
    V = nv.voices()
    assert len(V) == len({v["id"] for v in V}) == len({x["sid"] for x in nv.VOICES.values()}) == 38
    assert {v["accent"] for v in V} == set(nv.ACCENTS) and all({v["who"] for v in V if v["accent"] == a} >= {"woman", "man"} for a in nv.ACCENTS if a != "French")
    assert nv.VOICES["af_heart"]["sid"] == 3 and nv.VOICES["bm_george"]["sid"] == 26 and nv.VOICES["hf_alpha"]["sid"] == 31
    assert nv.pick_for("hi-IN") == "hf_alpha" and nv.pick_for("en-GB") == "bf_emma" and nv.pick_for("") == nv.pick_for("xx") == "af_heart"
    from agentos import components
    c = components.CATALOG["natural-voice"]
    assert c["unlocks"].startswith("38 voices") and "GPL-3.0" in c["licence"] and "350 MB" in c["unlocks"]
    s = components._natural_script()
    assert nv.MODEL_SHA in s and '"sherpa-onnx>=1.12,<2"' in s and "__" not in re.sub(r"__pycache__", "", s)


def test_one_speaks_in_a_process_of_its_own_and_says_why_when_it_cannot(voices):
    b = nv.speak("Hello there.", "af_heart")
    with wave.open(io.BytesIO(b)) as w:
        assert w.getframerate() == 24000 and w.getnframes() == 2 * (1200 + 3)
    one = nv._AT["proc"]
    nv.speak("Again.", "bm_george")
    assert nv._AT["proc"] is one, "the same process says the next line"
    with pytest.raises(RuntimeError, match="no such sound"):
        nv.speak("too odd", "bm_george")
    with pytest.raises(RuntimeError, match="stopped"):
        nv.speak("stop here", "bm_george")
    assert nv.speak("Back again.", "bf_emma"), "and it starts again after one that broke"
    with pytest.raises(RuntimeError, match="no natural voice"):
        nv.speak("x", "../../etc/passwd")
    src = (ROOT / "agentos/naturalvoice_worker.py").read_text()
    assert "agentos" not in src.split('"""')[2] and "sys.argv[1], sys.argv[2]" in src, "the words are never an argument"


def test_a_king_is_said_as_a_person_says_him():
    for a, b in (("King Charles II ordered it.", "King Charles the 2nd ordered it."), ("Louis XIV met Henry VIII.", "Louis the 14th met Henry the 8th."), ("World War II ended.", "World War 2 ended."),
                 ("Peter I think so.", "Peter I think so."), ("Vitamin C, Plan B, IV drip.", "Vitamin C, Plan B, IV drip."), ("I came.", "I came.")):
        assert nv.aloud(a) == b


def test_an_idle_voice_gives_its_memory_back(voices, monkeypatch):
    import time
    monkeypatch.setattr(nv, "IDLE_S", .2)
    nv.speak("Hello.", "af_heart")
    p = nv._AT["proc"]
    for _ in range(60):
        if p.poll() is not None:
            break
        time.sleep(.05)
    assert p.poll() is not None and nv._AT["proc"] is None


def test_it_is_an_engine_like_the_others(voices, tmp_path, monkeypatch):
    monkeypatch.setattr(speech, "_cache_dir", lambda: tmp_path / "cache")
    cfg = {"speech": {"engine": "natural"}}
    assert "natural" in speech.ENGINES and speech.status(cfg)["engines"]["natural"]["ok"]
    b, mime, who = asyncio.run(speech.speak(cfg, "Hello.", lead=True))
    assert mime == "audio/wav" and who["voice"] == "af_heart" and b[:4] == b"RIFF"
    assert asyncio.run(speech.speak(cfg, "Hello.", lead=True))[2]["cached"]
    _b, _m, other = asyncio.run(speech.speak(cfg, "Hello.", agent="maya"))
    assert other["voice"] != "af_heart" and nv.VOICES[other["voice"]]["lang"].startswith("en"), "each agent has a voice of its own, in the person's language"


# ---- who reads it ----

def test_nobody_reads_until_somebody_can(none):
    assert reelvoice.default({}) is None and reelvoice.narrator({}, {"shots": []}) is None
    c = reelvoice.choices({})
    assert c[0]["by"] == "natural" and c[0]["component"] == "natural-voice" and not any(x["ok"] for x in c) and all(x["why"] for x in c)
    with pytest.raises(ValueError, match="Narrator card"):
        asyncio.run(reelvoice.find({}, "Emma"))
    assert asyncio.run(reelvoice.find({}, "off")) == {"by": "off"}


def test_the_narrator_is_the_persons_then_settings_then_a_natural_voice(voices):
    assert reelvoice.default({}) == {"by": "natural", "voice": "af_heart", "name": "Heart"}
    assert reelvoice.default({"speech": {"engine": "openai", "openai": {"voice": "nova"}}})["by"] == "openai"
    assert reelvoice.narrator({}, {"voice": {"by": "off"}}) is None
    find = lambda q: asyncio.run(reelvoice.find({}, q))                # noqa: E731
    assert find("Emma")["voice"] == "bf_emma" and find("a British man")["voice"] == "bm_george" and find("a hindi woman")["voice"] == "hf_alpha" and find("no narrator") == {"by": "off"}
    with pytest.raises(ValueError, match="no voice called"):
        find("Zebedee")


def test_the_choice_is_read_field_by_field_and_changes_the_film(tmp_path):
    st = Store(tmp_path)
    r = a_reel(st)
    take = rm.keep_media(st, r["id"], WAV)
    have = rm.held(st, r["id"])
    c = lambda v, shot=False: rm._voice(v, have, shot)                 # noqa: E731
    assert c({"by": "natural", "voice": "bm_george\x1b", "name": "George", "key": "x"}) == {"by": "natural", "voice": "bm_george", "name": "George"}
    assert c({"by": "nobody"}) == {} == c("off") and c({"by": "off", "voice": "x"}) == {"by": "off"}
    assert c({"by": "take", "take": "song-0000000000000000.wav"}) == {} and c({"by": "take", "take": take}, True) == {}
    assert c({"by": "take", "take": take, "cuts": [3, 1], "of": "zz"}) == {"by": "take", "name": "", "take": take}
    x, _ = rm.clean({**r["reel"], "voice": {"by": "natural", "voice": "bm_george"}, "shots": [{"say": "One line here.", "voice": {"by": "natural", "voice": "bf_emma", "name": "Emma"}}, {"say": "And a second."}]}, have)
    assert x["shots"][0]["voice"]["name"] == "Emma" and len({rm.sig(y, "loud", "tall", True) for y in (r["reel"], x, {**x, "voice": {"by": "off"}})}) == 3
    assert "voice" not in json.dumps(reelstyle.export(st, reelstyle.save(st, {"name": "Mine", "base": "loud"})[0]["id"], rm.save(st, {**r, "reel": x})["id"]).get("example")), "whose voice it was stays with them"


def test_a_changed_line_is_never_spoken_with_the_old_words(tmp_path, none):
    st = Store(tmp_path)
    r = a_reel(st)
    r = reelroom.use(st, r, rm.keep_media(st, r["id"], WAV), None, "Read with Tuneroom", True)
    assert r["reel"]["voice"]["by"] == "take" and "music" not in r["reel"] and not reelvoice.stale(r["reel"]) and not rm.view(st, r)["voice_old"]
    x, _ = rm.clean({**r["reel"], "shots": [{"say": "One line changed."}, {"say": "And a second."}]}, rm.held(st, r["id"]))
    r = rm.save(st, {**r, "reel": x})
    assert reelvoice.stale(r["reel"]) and rm.view(st, r)["voice_old"], "the record of what it reads isn't moved along with an edit"
    src = (ROOT / "agentos/reelfilm.py").read_text()
    assert src.index("reelvoice.stale(script)") < src.index("await reelvoice.lines(")


def test_each_line_is_said_by_its_own_voice(voices, monkeypatch):
    said = []

    async def speak(cfg, text, agent="", lead=False, engine=None, voice=None):
        said.append((text, engine, voice))
        if voice == "broken":
            raise RuntimeError("it is out of words")
        return b"RIFF" + text.encode(), "audio/wav", {}
    monkeypatch.setattr(speech, "speak", speak)
    E = {"by": "natural", "voice": "bf_emma"}
    reel = {"voice": {"by": "natural", "voice": "bm_george"}, "shots": [{"say": "a"}, {"say": "b", "voice": E}, {"say": "c", "voice": {"by": "off"}}]}
    assert asyncio.run(reelvoice.lines({}, reel)) == [b"RIFFa", b"RIFFb", b""] and [v for _t, _e, v in said] == ["bm_george", "bf_emma"]
    assert asyncio.run(reelvoice.lines({}, {**reel, "voice": {"by": "off"}})) == [b"", b"RIFFb", b""]
    assert asyncio.run(reelvoice.lines({}, {**reel, "voice": {"by": "take", "take": "x"}})) == [b"", b"RIFFb", b""], "a recording is cut in the page; only the others are read here"
    assert asyncio.run(reelvoice.lines({}, {"voice": {"by": "off"}, "shots": [{"say": "a"}]})) is None
    with pytest.raises(RuntimeError, match="couldn't read it: it is out of words"):
        asyncio.run(reelvoice.lines({}, {"voice": {"by": "natural", "voice": "broken"}, "shots": [{"say": "a"}]}))


def test_the_writer_never_chooses_the_voice_and_keeps_the_persons(tmp_path, monkeypatch, none):
    from agentos import executors
    st = Store(tmp_path)

    async def ask(*a, **k):
        return json.dumps({"voice": {"by": "elevenlabs", "voice": "x"}, "shots": [{"say": "And a second.", "voice": {"by": "openai"}}, {"say": "A new line."}]}), "fake", ""
    monkeypatch.setattr(executors, "ask_fenced", ask)
    E = {"by": "natural", "voice": "bf_emma", "name": "Emma"}
    r = a_reel(st)
    r = rm.save(st, {**r, "reel": rm.clean({**r["reel"], "voice": {"by": "off"}, "shots": [{"say": "One line here."}, {"say": "And a second.", "voice": E}]})[0]})
    got = asyncio.run(reelroom.write({}, None, st, r, "x", "shorter", "", True))["reel"]
    assert got["voice"] == {"by": "off"} and [s.get("voice") for s in got["shots"]] == [E, None]


# ---- a recording of all the lines ----

def test_a_service_that_reads_is_told_from_one_that_plays():
    t = lambda n, d="": reelmake.can([{"name": n, "description": d}])   # noqa: E731
    assert t("text_to_speech", "Convert text to speech") == {"voice": "text_to_speech"} and t("generate_speech") == {"voice": "generate_speech"}
    assert t("generate_audio", "Generate speech, music or sound effects.") == {"music": "generate_audio", "voice": "generate_audio"}
    assert t("generate_audio", "Generate spoken audio from text") == {"voice": "generate_audio"} and t("generate_audio", "Generate a song") == {"music": "generate_audio"}
    for n in ("create_voice", "voice_clone", "voice_change", "speech_to_text", "generate_audio_batch", "create_agent_voice_call", "text_to_voice_design"):
        assert "voice" not in t(n, "Voices and speech"), n
    b = reelmake.brief("voice", {"reel": {"title": "T", "shots": [{"say": "One."}, {"say": "Two."}]}}, None, "calm", 9, 100)
    assert "One.\n\nTwo." in b and "calm" in b and "nothing else" in b and "full second" in b


@pytest.mark.skipif(not shutil.which("node"), reason="node cuts the recording")
def test_one_recording_is_cut_into_its_lines(tmp_path):
    for f in UI.glob("*.js"):
        shutil.copy(f, tmp_path)
    (tmp_path / "package.json").write_text('{"type":"module"}')
    (tmp_path / "t.mjs").write_text(r"""
globalThis.AudioBuffer = class { constructor(o) { Object.assign(this, o); this.duration = o.length / o.sampleRate; this.d = new Float32Array(o.length) } getChannelData() { return this.d } };
const { takes } = await import('./sound.js'), S = 8000;
// each line a tone of its own, words apart by .15 s inside a line and lines apart by `gap`
const make = (secs, gap, inner = []) => { const L = [], ends = []; const add = (n, f) => { for (let i = 0; i < n * S; i++) L.push(f ? Math.sin(i * f) * .5 : 0) }; add(.5, 0); secs.forEach((s, i) => { if (inner[i]) { add(s / 2, .1 * (i + 1)); add(inner[i], 0); add(s / 2, .1 * (i + 1)) } else add(s, .1 * (i + 1)); ends.push(L.length / S); add(gap, 0) }); const b = new AudioBuffer({ length: L.length, numberOfChannels: 1, sampleRate: S }); b.d.set(L); return [b, ends] };
const says = ['A line of some length here.', 'Short.', 'Then one that goes on for rather longer than the others do.', 'And the end.'], secs = [1.6, .5, 3.4, .8], out = {};
const len = V => V.map(v => +(v.end - v.at).toFixed(2));
let [b] = make(secs, .9); out.even = len(takes(b, says));
[b] = make(secs, .5, [0, 0, .3, 0]); out.pause = len(takes(b, says));
const [c, ends] = make([1.6, 3, .5, .8], .4, [0, .7, 0, 0]); out.taps = len(takes(c, says, ends.slice(0, 3).map(e => e + .25)));
[b] = make([6], .1); out.none = takes(b, says).length; out.one = takes(b, ['One.']).length; console.log(JSON.stringify(out));
""", encoding="utf-8")
    p = subprocess.run(["node", str(tmp_path / "t.mjs")], capture_output=True, text=True, timeout=60)
    assert p.returncode == 0, p.stderr[-900:]
    out = json.loads(p.stdout)
    near = lambda got, want: all(abs(a - b) < .08 for a, b in zip(got, want))  # noqa: E731
    assert near(out["even"], [1.6, .5, 3.4, .8]) and near(out["pause"], [1.6, .5, 3.7, .8]), out
    assert near(out["taps"], [1.6, 3.7, .5, .8]) and out["none"] == 4 and out["one"] == 1, out


def test_the_film_and_the_page_and_the_doors_know_it():
    r, _ = rm.clean({"title": "T", "shots": [{"say": "One."}, {"say": "Two."}]})
    html = reelfilm.page(r, {}, None, "tall", 720, take=WAV)
    assert '"take"' in html and '"take"' not in reelfilm.page(r, {}, None, "tall", 720)
    js = (ROOT / "agentos/ui/src/js/24zr-reelvoice.js").read_text(encoding="utf-8")
    assert "innerHTML" not in js and "sw.setAttribute('role','switch')" in js and "now-last<400" in js
    from agentos import tools
    s = next(t for t in tools.TOOL_SCHEMAS if t["name"] == "stage_file")["parameters"]["properties"]
    assert "voice" in s and "_conv" not in s
