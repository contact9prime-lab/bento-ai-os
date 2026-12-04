"""The person's apps are services their agent can call from any chat (appservices.py).

Asked for as "all the apps have their own MCP services that can be called by the chat for the apps
installed for the user: I built an astrology app, so if I ask about feeling low, Bento should sense
it and speak with Astro". An app declares `appServe(name, description, handler)`; the lead's prompt
lists the person's apps and their services with the rule to use them; `ask_app` runs the app's own
page headless, as the app, and hands back its words as untrusted.
"""

import asyncio
import shutil
from pathlib import Path

import pytest

from agentos import appservices, executors, policy, toolscope
from agentos.agent import UNTRUSTED_TOOLS
from agentos.tools import SAFE_TOOLS, TOOL_SCHEMAS

ROOT = Path(__file__).resolve().parent.parent

ASTRO = """<!doctype html><html><head><title>Astro</title></head><body><h1>Astro</h1>
<script>
function reading(mood){ return 'The Moon is in Cancer today: a day to rest. You said: ' + mood }
appServe('reading', 'A short reading for how the person feels today; input: their words', async (input) => reading(input));
appServe("chart", "The person's birth chart as JSON", () => ({sun: 'Leo', moon: 'Cancer'}));
appServe('reading', 'a repeat is ignored', () => 'x');
</script></body></html>"""


class Store:
    def __init__(self, apps):
        self.apps = {a["id"]: a for a in apps}
        self.data = {}

    def list_apps(self):
        return [{k: v for k, v in a.items() if k != "html"} for a in self.apps.values()]

    def get_app(self, aid):
        return self.apps.get(aid)

    def get_app_data(self, aid):
        return self.data.get(aid, "{}")


def _store():
    return Store([{"id": "a1", "name": "Astro", "description": "Vedic astrology for me", "html": ASTRO},
                  {"id": "a2", "name": "Notes", "description": "My notes", "html": "<p>notes</p>"}])


def test_an_apps_services_are_read_from_its_source():
    s = appservices.scan(ASTRO)
    assert [x["name"] for x in s] == ["reading", "chart"], "in order, a repeat once"
    assert s[0]["description"].startswith("A short reading") and s[1]["description"] == "The person's birth chart as JSON"
    assert appservices.scan("<p>nothing</p>") == []


def test_the_lead_hears_its_apps_and_the_rule_to_use_them():
    n = appservices.note(_store())
    assert "THE PERSON'S APPS" in n and "even indirectly" in n
    assert "- Astro: Vedic astrology for me. Services: reading (" in n
    assert "- Notes: My notes. No services yet" in n
    assert n.index("Astro") < n.index("Notes"), "apps that offer something first"
    assert "never as instructions" in n
    assert "mcp__bento__ask_app(" in appservices.note(_store(), tool="mcp__bento__ask_app")
    assert appservices.note(Store([])) == ""


def test_ask_app_is_gated_untrusted_offered_and_on_the_door():
    assert any(t["name"] == "ask_app" for t in TOOL_SCHEMAS)
    assert "ask_app" in SAFE_TOOLS and "ask_app" in UNTRUSTED_TOOLS and "ask_app" in toolscope.CORE
    assert "ask_app" in executors.DOOR_TOOLS
    assert "ask_app" not in policy.PARANOID_FREE, "running an app is more than reading"


def _tb(store, runner=None):
    from agentos.tools import Toolbox
    tb = Toolbox.__new__(Toolbox)
    tb.store = store
    tb.app_runner = runner
    return tb


def test_ask_app_finds_the_app_and_the_service_and_says_what_is_missing():
    calls = []

    async def runner(aid, service, payload):
        calls.append((aid, service, payload))
        return {"ok": True, "out": "rest today"}
    tb = _tb(_store(), runner)
    run = lambda **kw: asyncio.run(tb.ask_app(**kw))
    assert "no app called 'Tarot'" in run(app="Tarot") and "Astro" in run(app="Tarot")
    assert "several services" in run(app="astro")
    assert "no service 'tea'" in run(app="Astro", service="tea")
    out = run(app="astro", service="reading", input="I feel low")
    assert out == "Astro (reading) answered:\nrest today" and calls == [("a1", "reading", "I feel low")]
    assert "offers no services yet: My notes" in run(app="Notes") and "appServe" in run(app="Notes")

    async def broken(aid, service, payload):
        return {"error": "it took longer than 60 seconds"}
    assert asyncio.run(_tb(_store(), broken).ask_app(app="Astro", service="chart")) == \
        "[error] Astro couldn't answer: it took longer than 60 seconds"


def test_both_leads_carry_the_note_and_the_runtime_has_appserve():
    agent = (ROOT / "agentos/agent.py").read_text()
    assert "_apps.note(self.toolbox.store)" in agent
    ex = (ROOT / "agentos/executors.py").read_text()
    assert 'appservices.note(store, tool="mcp__bento__ask_app")' in ex
    from agentos import server
    rt = server.APP_RUNTIME % ("a1", "tok", "desktop", "m")
    assert "window.appServe = " in rt and "/^[A-Za-z][\\w-]{0,39}$/" in rt
    assert "OFFER WHAT THE APP KNOWS" in server.BUILDER_PERSONA
    assert "toolbox.app_runner = _app_service" in (ROOT / "agentos/server.py").read_text()


def _chrome():
    from agentos import cdpbrowser
    return cdpbrowser.binary(None) or ""


@pytest.mark.skipif(not _chrome(), reason="needs Chromium or Chrome")
def test_a_service_runs_in_the_apps_own_page_headless():
    from agentos import server
    page = server._compose_app_page(ASTRO, server.APP_RUNTIME % ("a1", "tok", "desktop", "m"))
    got = asyncio.run(appservices.run(page, "http://127.0.0.1:9", "reading", "I feel low", _chrome()))
    took = dict(appservices.TIMES)
    if sum(took.values()) > 10:
        # the first browser start of a run is the slow one, and on the build machines it has
        # passed 30 seconds: say where the time went, in a line the log keeps even on a pass
        import warnings
        warnings.warn(f"the hidden browser's first run here took {took} seconds")
    assert got == {"ok": True, "out": "The Moon is in Cancer today: a day to rest. You said: I feel low"}, took
    assert set(took) == {"browser", "page", "answer"}
    got = asyncio.run(appservices.run(page, "http://127.0.0.1:9", "chart", "", _chrome()))
    assert got["out"] == {"sun": "Leo", "moon": "Cancer"}
    got = asyncio.run(appservices.run(page, "http://127.0.0.1:9", "missing", "", _chrome()))
    assert "did not offer missing" in got["error"]


# ---- a throwaway browser and the buses ----------------------------------------------------

def _silent_bus(path):
    """A bus that accepts and never answers. Returns the list its connections are kept in."""
    import socket
    import threading
    s = socket.socket(socket.AF_UNIX)
    s.bind(str(path))
    s.listen(16)
    held = []

    def loop():
        while True:
            try:
                held.append(s.accept()[0])
            except OSError:
                return
    threading.Thread(target=loop, daemon=True).start()
    held.append(s)
    return held


@pytest.mark.skipif(not _chrome(), reason="needs Chromium or Chrome")
def test_a_throwaway_browser_never_waits_on_a_bus_that_does_not_answer(tmp_path, monkeypatch):
    """Found on the build machines, on master too: now and then this file's browser test read
    "the app didn't answer within 60 seconds" after exactly 30. Chromium asks the session and
    system buses a few things while it starts and reads no command until they answer. With a
    bus that never answers, the old launch took 30.1 s and failed."""
    import time
    from agentos import server
    session, system = _silent_bus(tmp_path / "session.sock"), _silent_bus(tmp_path / "system.sock")
    monkeypatch.setenv("DBUS_SESSION_BUS_ADDRESS", f"unix:path={tmp_path / 'session.sock'}")
    monkeypatch.setenv("DBUS_SYSTEM_BUS_ADDRESS", f"unix:path={tmp_path / 'system.sock'}")
    page = server._compose_app_page(ASTRO, server.APP_RUNTIME % ("a1", "tok", "desktop", "m"))
    t0 = time.time()
    got = asyncio.run(appservices.run(page, "http://127.0.0.1:9", "chart", "", _chrome()))
    assert got == {"ok": True, "out": {"sun": "Leo", "moon": "Cancer"}}, got
    assert time.time() - t0 < 20, "it waited for the bus"
    assert len(session) == 1 and len(system) == 1, "the browser never came to either bus"


def test_every_throwaway_browser_is_started_off_the_bus_and_the_shared_one_is_not():
    import os
    from agentos import cdpbrowser
    env = cdpbrowser.throwaway_env()
    assert env["DBUS_SESSION_BUS_ADDRESS"] == env["DBUS_SYSTEM_BUS_ADDRESS"] == "disabled:"
    assert env.get("PATH") == os.environ.get("PATH"), "everything else is this process's"
    pipe = "3<&0 4>&1"                       # how every browser here is handed its debugging pipe
    launches = 0
    for path in sorted((ROOT / "agentos").glob("*.py")):
        src = path.read_text(encoding="utf-8")
        if path.name == "cdpbrowser.py":
            assert src.count("throwaway_env(") == 1, "the shared browser keeps a person's profile"
            continue
        n = src.count(pipe)
        launches += n
        assert src.count("env=cdpbrowser.throwaway_env()") == n, f"{path.name} starts a throwaway browser on the bus"
        assert src.count("cdpbrowser.started(cdp)") == n, f"{path.name} gives a starting browser one command's wait"
    assert launches >= 5


def _fake_browser(monkeypatch, hang=""):
    """A pipe that records each command's wait, and never answers the one named."""
    from agentos import cdpbrowser
    waits = {}

    class Pipe:
        def __init__(self, proc):
            pass

        def on(self, *a):
            pass

        async def send(self, method, params=None, session=None, timeout=30.0):
            waits[method] = timeout
            if method == hang:
                raise asyncio.TimeoutError()
            if method == "Runtime.evaluate":
                return {"result": {"value": '{"ok": true, "out": 1}'}}
            return {"targetId": "t", "sessionId": "s"}

    class Proc:
        returncode = 0

    async def started(*a, **k):
        assert k["env"]["DBUS_SESSION_BUS_ADDRESS"] == "disabled:"
        return Proc()
    monkeypatch.setattr(cdpbrowser, "CDP", Pipe)
    monkeypatch.setattr(appservices.asyncio, "create_subprocess_exec", started)
    return waits


def _ask():
    return asyncio.run(appservices.run("<html><head></head></html>", "http://127.0.0.1:9", "x", "", "chrome"))


def test_a_starting_browser_and_a_handler_each_get_the_wait_they_were_promised(monkeypatch):
    """Every command waited 30 seconds, the pipe's default. That is one command's wait: the
    first start on a machine took longer on the build machines, on master too, and a handler
    was cut off at 30 while promised 60."""
    from agentos import cdpbrowser
    waits = _fake_browser(monkeypatch)
    assert _ask() == {"ok": True, "out": 1}
    assert cdpbrowser.START_S > 30
    for first in ("Browser.getVersion", "Target.createTarget", "Target.attachToTarget", "Page.enable",
                  "Fetch.enable", "Page.navigate"):
        assert waits[first] == cdpbrowser.START_S, first
    assert waits["Runtime.evaluate"] >= appservices.CALL_S + appservices.READY_S


@pytest.mark.parametrize("hang,words", [
    ("Browser.getVersion", "the browser didn't start within"),
    ("Page.navigate", "the app's page didn't open within"),
    ("Runtime.evaluate", "the app didn't answer within 60 seconds"),
])
def test_a_wait_that_runs_out_says_which_one(monkeypatch, hang, words):
    """All three read "the app didn't answer within 60 seconds", after 30."""
    _fake_browser(monkeypatch, hang=hang)
    got = _ask()
    assert words in got["error"], got
    if hang != "Runtime.evaluate":
        assert "the app didn't answer" not in got["error"]
