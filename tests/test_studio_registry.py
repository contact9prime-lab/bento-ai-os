"""App Studio and the app builder look in the Bento Registry before building a new app.

Asked for as "App Studio and the app builder should see if there are apps available, free, or
build, and App Studio should have an option to open and search the registry". The registry is
asked by the words of the request (registryhub.keywords/similar), the Studio offers what it has
before a NEW build, and a chat's agent is told to do the same (registryhub.REGISTRY_FIRST).
"""
import asyncio
import re
import urllib.parse
from pathlib import Path

from agentos import executors, registryhub as hub, tools

ROOT = Path(__file__).resolve().parents[1]
JS = ROOT / "agentos/ui/src/js"

ROWS = [
    {"kind": "app", "slug": "water-log", "name": "Water Log", "summary": "Track your daily water intake",
     "downloads": 40, "publisher": "bob", "latest": "1.2.0"},
    {"kind": "app", "slug": "pomodoro-plus", "name": "Pomodoro Plus", "summary": "A focus timer with breaks",
     "downloads": 900, "publisher": "bentoboxos", "latest": "2.0.0"},
    {"kind": "app", "slug": "rain-gauge", "name": "Rain Gauge", "summary": "How much water fell today",
     "downloads": 5, "publisher": "eve", "latest": "0.1.0"},
]


def _fake(asked):
    def call(method, path, *a, **kw):
        asked.append(urllib.parse.unquote(path))
        return [dict(r) for r in ROWS]
    return call


def test_the_words_of_a_request_are_what_the_registry_is_asked_for():
    assert hub.keywords("Can you build a small app that tracks my water intake every day?") == \
        ["intake", "track", "water", "day"]
    assert hub.keywords("a pomodoro timer") == ["pomodoro", "timer"]
    assert hub.keywords("US stock market analysis dashboard with status") == \
        ["dashboard", "analysis", "market", "status", "stock"], "analysis and status keep their s"
    assert hub.keywords("build me an app please") == [], "a request that names nothing asks nothing"


def test_a_listing_must_name_enough_of_the_request_and_the_best_comes_first(monkeypatch):
    asked = []
    monkeypatch.setattr(hub, "_call", _fake(asked))
    got = hub.similar("an app that tracks my water intake")
    assert [r["slug"] for r in got] == ["water-log"], \
        "Rain Gauge names only 'water': two words asked about need two named"
    assert set(got[0]["matched"]) == {"water", "intake", "track"}
    q = asked[0]
    assert "kind=eq.app" in q and "name.ilike.*water*" in q and "summary.ilike.*intake*" in q, q
    assert [r["slug"] for r in hub.similar("a pomodoro")] == ["pomodoro-plus"], "one word needs one"
    asked.clear()
    assert hub.similar("build me an app") == [] and not asked, "nothing to ask about is no call"


def test_the_route_and_the_chat_tool_answer_from_the_same_ranking(monkeypatch):
    from fastapi.testclient import TestClient

    from agentos import server as servermod
    monkeypatch.setattr(hub, "_call", _fake([]))
    with TestClient(servermod.app) as c:
        d = c.get("/api/store/registry/similar", params={"q": "a focus timer like pomodoro"}).json()
        assert [r["slug"] for r in d["items"]][:1] == ["pomodoro-plus"] and "pomodoro" in d["words"]
        # a sentence matches no listing whole; the tool ranks the listings that name its words instead
        monkeypatch.setattr(hub, "search", lambda q, kind="", limit=50: [])
        tb = tools.Toolbox(servermod.state["cfg"], servermod.state["store"])
        out = asyncio.run(tb.registry_search("track my water intake", kind="app"))
        assert "app/water-log" in out and "rain-gauge" not in out, out


def test_a_chat_asked_for_a_new_app_looks_in_the_registry_first():
    create = next(s for s in tools.TOOL_SCHEMAS if s["name"] == "create_app")["description"]
    assert hub.REGISTRY_FIRST in create, "the built-in agent hears it where it builds"
    note = executors.new_app_note({"path": "/w/builds/x/app.html", "dir": "/w/builds/x"})
    assert "mcp__bento__registry_search" in note and "mcp__bento__registry_install" in note, \
        "a CLI hears it in the names its tools arrive by"
    assert "registry_search" in executors.REGISTRY_DOOR_TOOLS and "registry_install" in executors.REGISTRY_DOOR_TOOLS
    assert "Build straight away when nothing fits" in hub.REGISTRY_FIRST, "never a dead end"


def test_app_studio_offers_the_registry_and_asks_it_before_a_new_build():
    studio = (JS / "26-studio.js").read_text()
    reg = (JS / "26c-studio-registry.js").read_text()
    assert 'onclick="studioRegistry()"' in studio, "the header's Registry button"
    prev = studio[studio.index("function studioShowPreview()"):][:600]
    assert "STUDIO.preview.innerHTML=studioRegHTML();studioRegWire();" in prev, \
        "with nothing built yet, the Preview pane lists ready-made apps"
    assert 'onclick="studioRegFind()"' in studio, "the New app screen points there"
    build = studio[studio.index("async function studioBuild()"):]
    build = build[:build.index("const msg={type:'build'")]
    assert re.search(r"!STUDIO\.sel&&prompt&&!STUDIO\._anyway&&STUDIO\._offered!==prompt&&await studioRegFirst\(prompt\)\)return", build), \
        "a NEW build asks the registry first, before anything is sent"
    assert "STUDIO._anyway=true; studioBuild()" in reg and "STUDIO._offered=prompt" in reg, \
        "Build my own, or Build again on the same words, goes ahead"
    assert "setTimeout(()=>r(null),6000)" in reg, "an unreachable registry never holds a build up"
    assert "regGet(it,'','',{out, done:" in reg, "Get is the Store's own check and consent"
    store = (JS / "25b-registry.js").read_text()
    assert "async function regGet(it, version, into, opts)" in store and "if(opts.done) opts.done(dd||{})" in store
    assert "REG.kind='app'" in reg and "STORE_TAB='registry'" in reg
