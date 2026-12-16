"""A message sent while a turn works reaches whoever is working, now.

Reported with a screenshot: the lead on Codex had handed work to a department, two specialists were
talking, and "use INDmoney for the datasource" sat under UP NEXT as "queued". "I should also be able
to immediately send my message to the agent loop as well with additional information as that may be
important." Before: the built-in lead decided at its next step, Claude Code read it between steps,
every other CLI left it queued until the turn was over, and the specialists a hand-over started
never heard it at all.
"""

import asyncio
import os
import tempfile
from pathlib import Path

os.environ.setdefault("AGENTOS_HOME", tempfile.mkdtemp(prefix="agentos-test-home-"))

import pytest                                    # noqa: E402

from agentos import asides, mcpbridge, providers  # noqa: E402
from agentos import server                       # noqa: E402
from agentos.agent import Agent                  # noqa: E402
from agentos.memory import Store                 # noqa: E402
from agentos.policy import MAIN, PDP, Principal  # noqa: E402
from agentos.tools import Toolbox                # noqa: E402


@pytest.fixture(autouse=True)
def clean():
    hook = asides._HOOK[0]
    asides.reset_for_tests()
    yield
    asides.reset_for_tests()
    asides.bind(told=hook)          # the server's own, bound at import


def _agent(tmp_path, events, principal=None, cid="c1", tools=None):
    cfg = {"agent_name": "Aria", "autonomy": "full", "max_steps": 6, "workspace": str(tmp_path),
           "providers": {}, "memory": {"inject_facts": 0, "inject_user": 0}}
    store = Store(tmp_path / "t.db")
    tb = Toolbox(cfg, store)
    tb.pdp = PDP(cfg, store)

    async def emit(ev):
        events.append(ev)

    async def approver(*a, **k):
        return True
    return Agent(cfg, tb, "ollama/x", emit, approver, principal=principal or Principal("subagent", "analyst"),
                 conversation_id=cid, tool_filter=tools)


def _two_steps(calls, between=None):
    def fake_chat(cfg, model, messages, tools, options=None):
        calls.append(list(messages))

        async def gen():
            if len(calls) == 1:
                yield {"type": "tool_call", "id": "c1", "name": "list_dir", "args": {"path": "."}}
                yield {"type": "finish", "reason": "tool_calls"}
                if between:
                    between()
            else:
                yield {"type": "text", "text": "done"}
                yield {"type": "finish", "reason": "stop"}
        return gen()
    return fake_chat


# ---- the notes themselves ------------------------------------------------------------------

def test_a_note_is_read_once_by_each_reader_and_only_by_who_it_is_for():
    asides.add("", "c1", "q1", "use INDmoney for the data", to="lead")
    spec, lead = set(), set()
    assert asides.take("", "c1", spec, lead=False) == [], "a specialist read a note meant for the lead"
    got = asides.take("", "c1", lead, lead=True)
    assert [n["text"] for n in got] == ["use INDmoney for the data"]
    assert asides.take("", "c1", lead, lead=True) == [], "read twice by the same reader"
    # Send now widens the same note: the specialists read it, the lead doesn't read it again
    asides.add("", "c1", "q1", "use INDmoney for the data", to="all")
    assert [n["id"] for n in asides.take("", "c1", spec, lead=False)] == ["q1"]
    assert asides.take("", "c1", lead, lead=True) == []
    # another chat and another account hear nothing
    assert asides.take("", "c2", set(), lead=True) == []
    assert asides.take("ada", "c1", set(), lead=True) == []


def test_the_first_reader_is_told_to_the_server_once():
    heard = []

    async def told(uid, cid, note, who):
        heard.append((cid, note["id"], who))
    asides.bind(told=told)
    asides.add("", "c1", "q1", "narrow it to NIFTY", to="all")

    async def go():
        a, b = set(), set()
        await asides.told("", "c1", asides.take("", "c1", a, False), "@analyst")
        await asides.told("", "c1", asides.take("", "c1", b, False), "@checker")
    asyncio.run(go())
    assert heard == [("c1", "q1", "@analyst")]
    assert asides.waiting("", "c1")[0]["read_by"] == ["@analyst", "@checker"]


def test_a_note_is_bounded_cleaned_and_ends_with_the_turn():
    assert asides.add("", "c1", "q0", "   ") is None and asides.add("", "", "q0", "x") is None
    n = asides.add("", "c1", "q1", "go\x1b[2J on\x00 then\nnext line " + "x" * 9000)
    assert "\x1b" not in n["text"] and "\x00" not in n["text"] and "\n" in n["text"]
    assert len(n["text"]) <= asides.MAX_CHARS
    for i in range(20):
        asides.add("", "c1", f"n{i}", f"note {i}")
    assert len(asides.waiting("", "c1")) == asides.MAX_PER_CHAT
    asides.drop("", "c1", "n19")
    assert "n19" not in [x["id"] for x in asides.waiting("", "c1")]
    asides.end("c1")
    assert asides.waiting("", "c1") == []


# ---- the built-in loop ---------------------------------------------------------------------

def test_a_specialist_at_work_reads_what_the_person_sent_now(tmp_path, monkeypatch):
    calls, events, heard = [], [], []

    async def told(uid, cid, note, who):
        heard.append(who)
    asides.bind(told=told)
    # sent while its first step runs, as the person would
    monkeypatch.setattr(providers, "chat", _two_steps(
        calls, between=lambda: asides.add("", "c1", "q1", "use INDmoney for the datasource", to="all")))
    ag = _agent(tmp_path, events, tools=["list_dir"])
    res = asyncio.run(ag.run([{"role": "user", "content": "survey the market"}]))
    got = [m for m in calls[-1] if m.get("role") == "user" and "INDmoney" in (m.get("content") or "")]
    assert got, "the note never reached the specialist's next step"
    assert got[0]["content"].startswith(asides.PREFACE)
    # after the tool's result, never between a call and its result
    roles = [m.get("role") for m in calls[-1]]
    assert roles.index("tool") < len(roles) - 1 and calls[-1][-1] is got[0]
    assert heard == ["@analyst"]
    assert any(s.get("type") == "steer" for s in res["steps"])


def test_a_specialist_never_reads_a_note_that_was_only_for_the_lead(tmp_path, monkeypatch):
    calls, events = [], []
    asides.add("", "c1", "q1", "also, what is the weather tomorrow", to="lead")
    monkeypatch.setattr(providers, "chat", _two_steps(calls))
    asyncio.run(_agent(tmp_path, events, tools=["list_dir"]).run([{"role": "user", "content": "survey"}]))
    assert not [m for c in calls for m in c
                if m.get("role") == "user" and "weather" in str(m.get("content") or "")]


def test_a_note_that_arrives_as_the_agent_is_finishing_keeps_it_going(tmp_path, monkeypatch):
    calls, events = [], []

    def fake_chat(cfg, model, messages, tools, options=None):
        calls.append(list(messages))

        async def gen():
            if len(calls) == 1:
                asides.add("", "c1", "q1", "add the risk cap", to="all")
                yield {"type": "text", "text": "here is the survey"}
            else:
                yield {"type": "text", "text": "survey with the risk cap"}
            yield {"type": "finish", "reason": "stop"}
        return gen()
    monkeypatch.setattr(providers, "chat", fake_chat)
    res = asyncio.run(_agent(tmp_path, events, tools=["list_dir"]).run([{"role": "user", "content": "survey"}]))
    assert len(calls) == 2 and "risk cap" in calls[1][-1]["content"]
    assert calls[1][-2] == {"role": "assistant", "content": "here is the survey"}
    assert "risk cap" in res["content"]


def test_send_now_skips_the_question_of_whether_it_belongs(tmp_path, monkeypatch):
    """The chat's own built-in lead: a forced message is folded in without asking a model."""
    calls, events, decided = [], [], []
    monkeypatch.setattr(providers, "chat", _two_steps(calls))

    async def never(*a, **k):
        raise AssertionError("it asked whether the message belongs after the person said send now")
    monkeypatch.setattr(providers, "complete", never)
    ag = _agent(tmp_path, events, principal=MAIN)

    async def hook(item, mode, reason):
        decided.append(mode)
    ag.on_steer_decision = hook
    ag.inbox.append({"id": "q1", "text": "also, what's the weather tomorrow?", "images": [], "force": True})
    # the lead reads its inbox, never the notes: the same message must not arrive twice
    asides.add("", "c1", "q1", "also, what's the weather tomorrow?", to="all")
    asyncio.run(ag.run([{"role": "user", "content": "write me a report"}]))
    assert decided == ["now"]
    seen = [m for m in calls[-1] if m.get("role") == "user" and "weather" in (m.get("content") or "")]
    assert len(seen) == 1, "the lead read it from its inbox and from the notes"


# ---- an agent on a CLI: with the answer to its next Bento tool call --------------------------

async def _call(token, name, args=None):
    code, body = await mcpbridge.handle(token, {"jsonrpc": "2.0", "id": 1, "method": "tools/call",
                                                "params": {"name": name, "arguments": args or {}}})
    return body["result"]["content"][0]["text"]


def test_a_lead_on_a_cli_hears_it_with_its_next_tool_answer(tmp_path):
    events, heard = [], []

    async def told(uid, cid, note, who):
        heard.append((note["id"], who))
    asides.bind(told=told)
    door = _agent(tmp_path, events, principal=MAIN, tools=["list_dir"])
    door._task_text = "x"
    token = mcpbridge.open_session(door, door._tools(), label="team door")
    try:
        first = asyncio.run(_call(token, "list_dir", {"path": "."}))
        assert "While you were working" not in first
        asides.add("", "c1", "q1", "use INDmoney for the datasource", to="lead")
        second = asyncio.run(_call(token, "list_dir", {"path": "."}))
        assert second.endswith("use INDmoney for the datasource") and asides.AFTER_RESULT.strip() in second
        third = asyncio.run(_call(token, "list_dir", {"path": "."}))
        assert "INDmoney" not in third, "the same note was handed over twice"
        assert heard == [("q1", "your agent")]
    finally:
        mcpbridge.close_session(token)


def test_a_specialist_on_a_cli_hears_only_what_was_sent_now(tmp_path):
    events = []
    spec = _agent(tmp_path, events, tools=["list_dir"])
    spec._task_text = "x"
    token = mcpbridge.open_session(spec, spec._tools())
    try:
        asides.add("", "c1", "q1", "weather tomorrow?", to="lead")
        assert "weather" not in asyncio.run(_call(token, "list_dir", {"path": "."}))
        asides.add("", "c1", "q1", "weather tomorrow?", to="all")
        assert "weather tomorrow?" in asyncio.run(_call(token, "list_dir", {"path": "."}))
    finally:
        mcpbridge.close_session(token)


# ---- the server: one message, filed once ----------------------------------------------------

def test_the_message_is_filed_once_however_many_read_it(monkeypatch):
    from fastapi.testclient import TestClient
    with TestClient(server.app):
        st = server.state["store"]
        cid = st.create_conversation("survey")
        item = server._queue_add(cid, {"text": "use INDmoney for the datasource"})
        server.state["turns"][cid] = {"agent": None, "task": None, "model": "", "uid": ""}
        sent = []

        async def bc(ev, uid=""):
            sent.append(ev)
        monkeypatch.setitem(server.state, "broadcast_user", bc)
        try:
            server._send_now(cid, item, "")
            assert item["force"] and item["status"] == "sending"
            assert asides.waiting("", cid)[0]["to"] == "all"

            async def go():
                await server._aside_told("", cid, {"id": item["id"], "text": item["text"]}, "@analyst")
                await server._aside_told("", cid, {"id": item["id"], "text": item["text"]}, "@checker")
                # and the lead reaching its own step afterwards changes nothing
                await server._steer_hook(cid)(item, "now", "you sent it into the run")
                await server._steer_hook(cid)(item, "later", "a separate errand")
            asyncio.run(go())
            said = [m for m in st.get_messages(cid) if m["role"] == "user"]
            assert [m["content"] for m in said] == ["use INDmoney for the datasource"]
            assert not server.state["queues"].get(cid), "it stayed on the waiting list after being read"
            steers = [e for e in sent if e.get("type") == "steer"]
            assert [e["who"] for e in steers] == ["@analyst", "@checker"] and steers[0]["mode"] == "now"
        finally:
            server.state["turns"].pop(cid, None)
            server.state["queues"].pop(cid, None)


def test_the_socket_takes_send_now_and_only_from_the_chats_owner():
    src = Path("agentos/server.py").read_text()
    branch = src.split('elif t == "queue_now":')[1].split('elif t == "queue_remove":')[0]
    assert "_queue_mine(cid, ws_uid)" in branch and "_turn_mine(" in branch and "ws.foreign_turn" in branch
    assert "_send_now(cid, item" in branch
    # a message sent with `now` is never asked about, and a CLI lead that reads one prompt gets a note
    chat = src.split('item = _queue_add(cid, data)\n                    ag = turns[cid].get("agent")')[1][:2400]
    assert chat.index('if data.get("now")') < chat.index("ag.offer(item)")
    assert 'asides.add(owner, cid, item["id"], item["text"], to="lead")' in chat
    # stop means stop, and a turn's end hands unread notes back to the queue
    assert "asides.end(cid)" in src.split("async def _queue_flush")[1][:500]
    assert src.count("asides.end(cid)") >= 2


def test_no_agent_can_put_words_in_the_persons_mouth():
    """Only the server writes a note, from the chat owner's own message."""
    for f in Path("agentos").glob("*.py"):
        if f.name in ("asides.py", "server.py"):
            continue
        assert "asides.add(" not in f.read_text(), f"{f.name} writes a note"
    tools = Path("agentos/tools.py").read_text()
    assert "asides" not in tools


def test_the_page_offers_send_now_where_the_message_waits():
    chat = Path("agentos/ui/src/js/10-chat.js").read_text()
    assert "type:'queue_now'" in chat and "Send now" in chat and "going in at the next step" in chat
    assert "if(running&&(e.ctrlKey||e.metaKey))sendNow();else send()" in chat
    assert "now:!!(SEND_NOW&&wasRunning)" in chat
    ws = Path("agentos/ui/src/js/09-websocket.js").read_text()
    assert "STEER_SEEN[ev.id]" in ws
    phone = Path("agentos/ui/src/css/48-phone.css").read_text()
    assert "body.phone #queue .qnow{min-height:44px" in phone
