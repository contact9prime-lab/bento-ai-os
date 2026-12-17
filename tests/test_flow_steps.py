"""A flow's work steps: code, a question for an agent, an app's action, a message
(recordings.WORK_KINDS, docs/design/blocks.md → Flows).

Asked for as "a flow may call an app, or chat, or execute code along the browser; under the hood a
flow may use AI agents, and those have permissions based on their executors". So a person adds a
step between the recorded ones, each runs through the gate as the agent replaying it, {last} hands
one step's answer to the next, a flow with no browser step starts no browser, and a step the gate
refuses stops the flow in words.
"""
import asyncio
import os
import sys
import tempfile
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).parent.parent))
os.environ.setdefault("AGENTOS_HOME", tempfile.mkdtemp(prefix="agentos-test-home-"))

from agentos import cdpbrowser, recordings                       # noqa: E402

ROOT = Path(__file__).resolve().parents[1]


def test_each_work_step_is_read_field_by_field():
    ok = [{"kind": "code", "code": "print(1)\n"}, {"kind": "ask", "agent": "analyst", "task": "what moved?"},
          {"kind": "app", "app": "My Day", "service": "summary", "input": "{last}"},
          {"kind": "send", "to": "telegram", "text": "Today: {last}"}]
    for s in ok:
        st, why = recordings.clean_step(s)
        assert st and not why and st["kind"] == s["kind"]
    bad = [({"kind": "code", "code": "  "}, "no code"), ({"kind": "ask", "agent": "a b", "task": "x"}, "names no agent"),
           ({"kind": "ask", "agent": "analyst"}, "no question"), ({"kind": "app", "service": "x"}, "names no app"),
           ({"kind": "app", "app": "x", "service": "rm -rf"}, "plain name"),
           ({"kind": "send", "to": "email", "text": "x"}, "can't send")]
    for s, words in bad:
        st, why = recordings.clean_step(s)
        assert st is None and words in why


def test_steps_say_what_they_do():
    say = [recordings.step_words(recordings.clean_step(s)[0]) for s in (
        {"kind": "code", "code": "import json\nprint(2)"}, {"kind": "ask", "agent": "analyst", "task": "Why?"},
        {"kind": "app", "app": "My Day", "service": "summary"}, {"kind": "send", "to": "whatsapp", "text": "hi"})]
    assert say == ["Run code (2 lines): import json", "Ask analyst: Why?",
                   "Ask the app My Day (summary)", "Send to WhatsApp: hi"]


def test_a_person_adds_only_work_steps_and_can_take_them_out():
    rec = {"id": "r_0123456789", "name": "x", "steps": [{"kind": "open", "url": "https://a.example/"}]}
    new, why = recordings.insert_step(rec, 0, {"kind": "click", "target": {"name": "Pay"}})
    assert new is None and "only code, ask, app and send" in why
    new, why = recordings.insert_step(rec, 5, {"kind": "send", "to": "notify", "text": "done"})
    assert new and new["steps"][-1]["kind"] == "send"
    less, why = recordings.remove_step(new, 1)
    assert less and len(less["steps"]) == 1
    empty, _why = recordings.remove_step(less, 0)               # a flow may be left empty and refilled
    assert empty is not None and empty["steps"] == []


def _door():
    calls = []

    async def call(tool, args):
        calls.append((tool, dict(args)))
        if tool == "ask_app":
            return "My Day (summary) answered:\nthree meetings", True
        if tool == "run_python" and "forbidden" in args.get("code", ""):
            return "[denied] this mission may not run code", False
        return f"{tool} ok", True
    return call, calls


def test_a_flow_of_only_work_steps_runs_with_no_browser_and_hands_each_answer_on():
    call, calls = _door()
    steps = [recordings.clean_step(s)[0] for s in (
        {"kind": "app", "app": "My Day", "service": "summary", "input": "today"},
        {"kind": "ask", "agent": "analyst", "task": "Make three lines of: {last}"},
        {"kind": "send", "to": "telegram", "text": "{last}"})]
    assert not recordings.has_browser(steps)
    res = asyncio.run(cdpbrowser.replay(None, "day ahead", steps, call))
    assert res["ok"] and res["done"] == 3 and res["url"] == ""
    assert calls[0] == ("ask_app", {"app": "My Day", "service": "summary", "input": "today"})
    assert calls[1][0] == "delegate" and "three meetings" in calls[1][1]["task"]
    assert calls[2] == ("telegram_send", {"message": "delegate ok"}) and res["said"] == "telegram_send ok"


def test_a_refused_step_stops_the_flow_in_words():
    call, calls = _door()
    steps = [recordings.clean_step(s)[0] for s in (
        {"kind": "code", "code": "forbidden()"}, {"kind": "send", "to": "notify", "text": "never"})]
    res = asyncio.run(cdpbrowser.replay(None, "x", steps, call))
    assert not res["ok"] and res["stopped"]["step"] == 0
    assert res["stopped"]["why"] == "this mission may not run code" and len(calls) == 1


def test_a_browser_step_without_a_browser_stops():
    call, _ = _door()
    res = asyncio.run(cdpbrowser.replay(None, "x", [{"kind": "open", "url": "https://a.example/"}], call))
    assert not res["ok"] and "needs the browser" in res["stopped"]["why"]


def test_the_routes_add_a_step_and_a_replay_goes_through_the_gate(monkeypatch):
    from fastapi.testclient import TestClient
    from agentos import server, users
    shown = []

    async def notify(title, message=""):
        shown.append(message)
        return "shown"
    with TestClient(server.app) as c:
        monkeypatch.setattr(server.state["toolbox"], "notify", notify)
        home = users.home_for(users.current() or "")
        rec, _d, why = recordings.save(home, {"name": "flow steps test", "steps": [
            {"kind": "send", "to": "notify", "text": "first"}]})
        assert rec, why
        r = c.post(f"/api/recordings/{rec['id']}/steps", json={"at": 0, "step": {"kind": "click", "target": {"name": "Pay"}}})
        assert r.status_code == 400
        r = c.post(f"/api/recordings/{rec['id']}/steps", json={"at": 1, "step": {"kind": "send", "to": "notify", "text": "{last}"}})
        assert r.status_code == 200 and r.json()["recording"]["work"] == [0, 1]
        rows = [a for a in server.state["store"].audit_list(limit=40, action="recording.save")
                if a.get("resource") == f"recording:{rec['id']}"]
        assert rows and "added" in rows[0]["reason"]
        out = c.post(f"/api/recordings/{rec['id']}/run", json={"wait": True}).json()
        assert out["ok"], out
        assert shown == ["first", "shown"]                          # {last} carried the answer on
        gate = [a for a in server.state["store"].audit_list(limit=40) if a.get("resource", "").startswith("tool:notify")]
        assert len(gate) >= 2                                      # each step was the gate's decision
        assert c.delete(f"/api/recordings/{rec['id']}/steps/1").status_code == 200
        c.delete(f"/api/recordings/{rec['id']}")


def test_the_window_adds_and_takes_out_steps_with_text_nodes():
    js = (ROOT / "agentos/ui/src/js/04h-recordings.js").read_text()
    body = js[js.index("function rcdAddStep("):js.index("async function rcdDropStep(")]
    assert "RCD_STEP_KINDS" in js and "/steps'" in body and ".innerHTML=" not in body.replace("fields.innerHTML=''", "")


def test_code_gets_the_last_answer_as_data_never_as_code():
    """Found by the live run: a code step was handed '{last}' as written, so it never saw the
    answer. It goes in as a Python string literal (and as the variable `last`), so text from an
    earlier step, quotes and newlines included, is data and can't run."""
    import contextlib
    import io
    nasty = "12'\n); import os; os.system('echo pwned') #\""
    for code in ("print({last})", "print('{last}')", 'print("{last}")', "print(last)"):
        tool, args = recordings.work_call({"kind": "code", "code": code}, nasty)
        assert tool == "run_python"
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            exec(compile(args["code"], "<step>", "exec"), {})      # noqa: S102 (our own literal)
        assert out.getvalue() == nasty.strip() + "\n"
