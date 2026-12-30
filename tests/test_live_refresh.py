"""Every open window that shows what changed repaints.

Reported as "when I run something or build a new app and the registry was already open, it doesn't
refresh: A is updated, B doesn't update, and I have to refresh". livetopics.py names a change as topics
(a write that worked, or an agent's tool that worked); 09c-live.js knows which apps show each topic.
"""
import asyncio
import re
from pathlib import Path

from agentos import livetopics as lt

ROOT = Path(__file__).resolve().parents[1]
JS = ROOT / "agentos/ui/src/js"


def test_a_write_names_what_it_changed_and_a_read_names_nothing():
    assert lt.topics_for("POST", "/api/apps/new", 200) == ("apps",)
    assert "apps" in lt.topics_for("POST", "/api/store/registry/install", 200), \
        "an install from the registry repaints the Store, App Studio and the rest"
    assert lt.topics_for("DELETE", "/api/skills/3", 204) == ("skills",)
    assert lt.topics_for("PUT", "/api/config", 200) == ("settings",)
    for m, p in [("GET", "/api/apps"), ("POST", "/api/store/registry/get"), ("POST", "/api/store/registry/similar"),
                 ("POST", "/api/flows/draft"), ("POST", "/api/jobs/preview"), ("POST", "/api/speech/say"),
                 ("POST", "/api/mcp/run/tok"), ("POST", "/api/tool"), ("POST", "/api/chat"),
                 ("POST", "/api/world/beat"), ("POST", "/api/config/anything")]:
        assert lt.topics_for(m, p, 200) == (), (m, p)
    assert lt.topics_for("POST", "/api/apps/new", 400) == (), "a refusal changed nothing"


def test_changes_for_one_account_are_sent_once_together():
    sent = []

    async def send(ev, uid):
        sent.append((ev, uid))

    async def go():
        was = lt.SEND                      # the server's own binding comes back after: the next test needs it
        lt.SEND = send
        try:
            lt.changed(("apps",), "ada")
            lt.changed(("skills", "apps"), "ada")
            lt.changed(("brief",), "bob")
            await asyncio.sleep(lt.GAP_S + 0.2)
        finally:
            lt.SEND = was
    asyncio.run(go())
    assert sorted((tuple(e["topics"]), u) for e, u in sent) == [(("apps", "skills"), "ada"), (("brief",), "bob")]
    assert all(e["type"] == "changed" for e, _ in sent)


def test_a_real_write_through_the_server_sends_what_it_changed():
    """A real request through the middleware: what it hands the account's sender. Read off the
    sender, never by waiting on a socket: in the full suite an earlier test can leave the socket's
    account elsewhere, and receive_json() then waits for ever."""
    import time

    from fastapi.testclient import TestClient

    from agentos import server as servermod
    with TestClient(servermod.app) as c:
        sent = []
        was = lt.SEND

        async def grab(ev, uid=""):
            sent.append(ev)
        lt.SEND = grab
        try:
            r = c.post("/api/apps/new", json={"name": "Live Refresh Probe"})
            assert r.status_code == 200, r.text
            for _ in range(30):
                if any(e.get("type") == "changed" for e in sent):
                    break
                time.sleep(0.1)
            got = [e for e in sent if e.get("type") == "changed"]
            assert got and "apps" in got[0]["topics"], sent
        finally:
            lt.SEND = was
            servermod.state["store"].delete_app(r.json()["id"])


def test_an_agent_tool_that_worked_says_what_it_changed():
    src = (ROOT / "agentos/agent.py").read_text()
    i = src.index("_lt.tool_done(name)")
    assert "if ok:" in src[i - 300:i], "only a tool that worked"
    for name in ("create_app", "install_skill", "create_flow", "remember", "registry_install"):
        assert name in lt.TOOLS


def test_the_page_repaints_the_apps_that_show_a_topic_and_never_loops():
    live = (JS / "09c-live.js").read_text()
    reg = (JS / "05-apps-registry.js").read_text()
    apps = set(re.findall(r"^\s*([a-z0-9_]+)\s*:\s*\{", reg, re.M))
    folded = set(re.findall(r"\b([a-z]+)\s*:\s*\{\s*host\s*:", (JS / "04-wm.js").read_text()))
    table = dict(re.findall(r"^\s*([a-z]+): \[([^\]]*)\]", live[live.index("var LIVE_APPS"):live.index("var LIVE_EVENTS")], re.M))
    named = {a.strip().strip("'") for v in table.values() for a in v.split(",") if a.strip()}
    assert named <= apps | folded, f"not an app: {named - apps - folded}"
    topics = {t for v in list(lt.ROUTES.values()) + list(lt.TOOLS.values()) for t in v}
    assert topics <= set(table), f"a topic no app shows: {topics - set(table)}"
    ws = (JS / "09-websocket.js").read_text()
    assert "if(ev.type==='changed'){try{liveChanged(ev.topics)}" in ws and "LIVE_EVENTS[ev.type]" in ws
    assert "LIVE_OWN_MS" in live and "focusout" in live and "liveKeepScroll" in live
    assert "function liveGuard" in live and "LIVE_MAX" in live, "a render that writes cannot repaint for ever"


def test_a_conversation_follows_new_text_only_while_you_are_at_its_end():
    """Reported as "when the chat is going on and I scroll up, it doesn't let me": every streamed
    word and the working timer's tick set the scroll to the bottom."""
    core = (JS / "00-core.js").read_text()
    assert "function scrollDown(force){ stickDown(chatEl, force) }" in core
    stick = core[core.index("function stickDown("):][:400]
    assert "if(force || STICK.get(el) !== false)" in stick and "stickPill(el, true)" in stick
    track = core[core.index("function stickTrack("):][:600]
    assert "el.scrollTop < (el._stickAt||0) - 4" in track, "only a scroll UP is the person leaving the end"
    chat = (JS / "10-chat.js").read_text()
    assert "showWorking();scrollDown(true);setRunning(true);" in chat, "your own message goes to the end"
    assert "loadConvs();scrollDown(true);" in chat, "a conversation opens at its end"
    tick = chat[chat.index("w.style.opacity=(0.999"):][:80]
    assert "scrollDown();" in tick, "the working timer follows only at the end"
    panel = (JS / "04a-copilot.js").read_text()
    assert "const scroll=()=>stickDown(opts.scrollEl||box);" in panel, "the agent panels follow the same rule"
    assert "feedEl.scrollTop=feedEl.scrollHeight" not in panel


def test_a_message_sent_while_an_app_builds_in_that_chat_waits_and_runs_after(monkeypatch):
    """Reported with a screenshot: "if the chat is going on and I send another image it is not
    queuing" (the page said "An app is being built in this chat. Send this when it is done")."""
    from fastapi.testclient import TestClient

    from agentos import server as servermod
    ran = []

    async def fake_run_chat(cid, data):
        ran.append((cid, data["text"], len(data["images"])))
        servermod.state["turns"].pop(cid, None)
    monkeypatch.setattr(servermod, "run_chat", fake_run_chat)
    png = "data:image/png;base64,iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mP8z8BQDwAEhQGAhKmMIQAAAABJRU5ErkJggg=="
    with TestClient(servermod.app) as c:
        st = servermod.state
        cid = st["store"].create_conversation("build: Solar")
        class _Running:                       # a build still running, as far as the chat branch can tell
            def done(self):
                return False
        st["build"].update(cid=cid, live=True, uid="", task=_Running())
        try:
            with c.websocket_connect("/ws") as ws:
                ws.send_json({"type": "chat", "text": "fix these too", "images": [png], "conversation_id": cid})
                got = None
                for _ in range(40):
                    ev = ws.receive_json()
                    if ev.get("type") == "queue_update" and ev.get("conversation_id") == cid:
                        got = ev
                        break
                assert got and got["queue"][0]["images"] == 1 and got["queue"][0]["reason"] == "after the build"
                assert cid not in st["turns"] and not ran, "nothing runs beside the build"
            import asyncio as _a
            st["build"]["live"] = False
            _a.run(servermod._queue_flush(cid))
            assert ran == [(cid, "fix these too", 1)], ran
        finally:
            st["build"].update(cid="", live=False, task=None)
            st["queues"].pop(cid, None)
            st["turns"].pop(cid, None)
            st["store"].delete_conversation(cid)


def test_the_page_queues_during_a_build_and_never_cancels_what_was_typed():
    chat = (JS / "10-chat.js").read_text()
    here = chat[chat.index("function chatBuildHere()"):][:400]
    assert "toast(" not in here and "return false;" in here, "a message during a build is sent, not refused"
    studio = (JS / "26-studio.js").read_text()
    b = studio[studio.index("async function studioBuild()"):][:600]
    assert b.index("if(studioQueueNext())return;") < b.index("build_abort"), \
        "words or pictures in the box queue; only an empty box cancels"
    assert "onChange:()=>studioBuildLabel()" in studio
    run_build = (ROOT / "agentos/server.py").read_text()
    t = run_build[run_build.index("    async def terminal(ev: dict):"):][:700]
    assert "_queue_flush(_bcid)" in t, "the build's end runs what waited"


def test_my_default_model_builds_with_the_brain_when_it_is_an_agent_cli():
    """Found on the live run: with Claude Code as the brain and no provider, App Studio's "My default
    model" ran the built-in builder with no model. Then with Antigravity CLI as the brain it built
    on something else: every CLI this OS drives builds with the brain now."""
    src = (ROOT / "agentos/server.py").read_text()
    rb = src[src.index("async def run_build(data: dict):"):]
    i = rb.index('model = "" if req_model.lower() in ("", "auto") else req_model')
    after = rb[i:i + 900]
    assert "_ex.resolve_engine(cfg)) in _ex.DRIVEN" in after and "model = eng" in after



def test_a_build_that_ended_without_saying_so_never_holds_a_chat():
    """`live` is cleared by run_build's terminal(); the chat branch also asks the build's task, so a
    build that ended any other way (stopped, crashed, a stub in a test) never queues a chat for ever."""
    src = (ROOT / "agentos/server.py").read_text()
    i = src.index('cid == build.get("cid") and build.get("live")')
    assert 'build.get("task") is not None and not build["task"].done()' in src[i:i + 300]


def test_a_mark_left_by_a_loop_that_went_away_never_holds_updates_back():
    """Found when the full suite hung: a flush scheduled on a loop that stopped left the account
    marked pending, and nothing was ever sent to it again."""
    import asyncio
    dead = asyncio.new_event_loop()
    dead.close()
    lt._PENDING["ada"] = (dead, {"apps"})
    sent = []

    async def grab(ev, uid=""):
        sent.append((uid, ev))

    async def go():
        was = lt.SEND
        lt.SEND = grab
        try:
            lt.changed(("skills",), "ada")
            await asyncio.sleep(lt.GAP_S + 0.2)
        finally:
            lt.SEND = was
    asyncio.run(go())
    assert sent == [("ada", {"type": "changed", "topics": ["skills"]})]


def test_a_window_that_rested_through_a_burst_repaints_once_when_the_rest_ends(tmp_path):
    """Found live: three saves in twelve seconds, the MCP Servers window stopped listening (the loop
    guard), and it stayed on "waiting for your answer" for a server that had since been ended. News
    that arrives during the rest is owed: one repaint when it ends, never a loop."""
    import shutil
    import subprocess
    node = shutil.which("node")
    if not node:
        import pytest
        pytest.skip("needs node")
    script = tmp_path / "t.js"
    script.write_text((JS / "09c-live.js").read_text() + r"""
;LIVE_REST_MS = 120; LIVE_SPAN_MS = 5000; LIVE_OWN_MS = 0;
var renders = 0;
var el = {isConnected: true, querySelector: () => body, contains: () => false, id: 'w1'};
var body = {querySelectorAll: () => [], scrollTop: 0};
globalThis.document = {activeElement: null, addEventListener(){}};
var w = {el, app: {render(){ renders++ }}};
(async () => {
  for(let i = 0; i < 12; i++){ liveRepaint(w); await null }
  await new Promise(r => setTimeout(r, 20));
  const during = renders;
  await new Promise(r => setTimeout(r, 400));
  const after = renders;
  await new Promise(r => setTimeout(r, 400));
  const later = renders, card = {childElementCount: 1};               // a card somebody is reading holds the repaint until it is closed
  LIVE_HOLD_MS = 40; body.querySelectorAll = s => s === '[data-hold]' ? [card] : [];
  LIVE.seen.set(el, []); liveRepaint(w); await new Promise(r => setTimeout(r, 150));
  const reading = renders; card.childElementCount = 0; await new Promise(r => setTimeout(r, 150));
  console.log(JSON.stringify({during, after, later, reading: reading - later, closed: renders - later}));
})();
""")
    out = subprocess.run([node, str(script)], capture_output=True, text=True, timeout=30)
    got = __import__("json").loads(out.stdout.strip().splitlines()[-1])
    assert got["during"] == 6, got                 # LIVE_MAX, then it rests
    assert got["after"] == 7, "the news that arrived during the rest was never shown"
    assert got["reading"] == 0 and got["closed"] == 1, got
    assert got["later"] == 7, "it went on repainting after the one it owed"
