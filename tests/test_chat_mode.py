"""A chat's mode: Ask, Auto or Don't ask (policy.CHAT_MODES, docs/design/blocks.md).

Asked for as "the approval process is so tiresome, every time it needs to execute Python code it
needs an approval … the mode of the chat should define how much permission do I need to ask, like
Claude's auto, ask for everything and ask for nothing", then "Auto can be the default mode" and
"if you are trying to execute something as part of the mission, the mode doesn't come into the
picture". So: a mode per chat over the account's own, Auto by default, code in Auto runs sealed
without asking, a mission has none, the hard lines and the outside-content rule stay in every mode,
and every change is a ledger row.
"""
import asyncio
import os
import sys
import tempfile
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).parent.parent))
os.environ.setdefault("AGENTOS_HOME", tempfile.mkdtemp(prefix="agentos-test-home-"))

from agentos import policy, tools                                      # noqa: E402
from agentos.memory import Store                                         # noqa: E402
from agentos.policy import MAIN, PDP, Principal                          # noqa: E402

ROOT = Path(__file__).parent.parent
SPEC = Principal("subagent", "analyst")
SEALS = not tools.sealed_gap({"workspace": "/tmp"})


def _gate(tmp_path, autonomy="balanced"):
    store = Store(str(tmp_path / "a.db"))
    work = tmp_path / "work"
    work.mkdir(exist_ok=True)
    store.create_conversation(cid="chat")
    return PDP({"autonomy": autonomy, "workspace": str(work)}, store), store


def _code(pdp, who=MAIN, cid="chat", **kw):
    return pdp.decide_tool(who, "run_python", {"code": "print(1)"}, "risky",
                           conversation_id=cid, audit=False, **kw)


def test_the_account_default_is_its_autonomy_read_as_a_mode(tmp_path):
    assert policy.account_mode({}) == "auto"
    assert [policy.account_mode({"autonomy": a}) for a in ("paranoid", "balanced", "full")] == \
        ["ask", "auto", "dont"]
    pdp, store = _gate(tmp_path)
    assert policy.chat_mode(pdp.cfg, store, "chat") == ("auto", "account")
    store.set_conversation_mode("chat", "dont")
    assert policy.chat_mode(pdp.cfg, store, "chat") == ("dont", "chat")
    assert policy.chat_mode(pdp.cfg, store, "nope") == ("auto", "account")


@pytest.mark.skipif(not SEALS, reason="needs bubblewrap")
def test_auto_runs_code_sealed_without_asking(tmp_path):
    pdp, store = _gate(tmp_path)
    d = _code(pdp)
    assert d.effect == "allow" and d.rule == "sealed"
    # the people your agent hands to work in the same chat
    assert _code(pdp, SPEC).rule == "sealed"


@pytest.mark.skipif(not SEALS, reason="needs bubblewrap")
def test_auto_still_asks_for_code_that_reads_as_destructive(tmp_path):
    pdp, _ = _gate(tmp_path)
    d = pdp.decide_tool(MAIN, "run_python", {"code": "import shutil; shutil.rmtree('/home')"}, "risky",
                        conversation_id="chat", audit=False)
    assert d.effect == "ask"


def test_auto_asks_for_what_isnt_sandboxed_code(tmp_path):
    pdp, _ = _gate(tmp_path)
    d = pdp.decide_tool(MAIN, "write_file", {"path": "/etc/x", "content": "y"}, "risky",
                        conversation_id="chat", audit=False)
    assert d.effect in ("ask", "deny")


def test_ask_asks_for_code_and_dont_ask_runs_it(tmp_path):
    pdp, store = _gate(tmp_path)
    store.set_conversation_mode("chat", "ask")
    assert _code(pdp).effect == "ask"
    store.set_conversation_mode("chat", "dont")
    d = _code(pdp)
    assert d.effect == "allow" and d.rule != "sealed"     # Don't ask: it runs, as full autonomy did


def test_a_chats_mode_overrides_the_accounts_both_ways(tmp_path):
    pdp, store = _gate(tmp_path, autonomy="paranoid")
    assert _code(pdp).effect == "ask"
    store.set_conversation_mode("chat", "dont")
    assert _code(pdp).effect == "allow"
    pdp2, store2 = _gate(tmp_path / "b", autonomy="full")
    store2.set_conversation_mode("chat", "ask")
    assert _code(pdp2).effect == "ask"


def test_dont_ask_never_lifts_the_outside_content_rule(tmp_path):
    pdp, store = _gate(tmp_path)
    store.set_conversation_mode("chat", "dont")
    d = pdp.decide_tool(MAIN, "write_file", {"path": "notes.txt", "content": "y"}, "risky",
                        conversation_id="chat", taint=[{"tool": "fetch_url", "detail": "https://x.example"}],
                        audit=False)
    assert d.effect == "ask" and d.rule == "taint"


def test_a_mission_has_no_mode(tmp_path):
    """A mission running on its own does what it was set up to do: its chat's mode never reaches it."""
    pdp, store = _gate(tmp_path)
    store.set_conversation_mode("chat", "dont")
    d = pdp.decide_tool(SPEC, "run_python", {"code": "print(1)"}, "risky", conversation_id="chat",
                        flow="nightly", audit=False)
    assert d.effect != "allow" or d.rule not in ("default", "sealed")
    d = pdp.decide_tool(Principal("flow", "nightly"), "run_python", {"code": "print(1)"}, "risky",
                        conversation_id="chat", audit=False)
    assert d.rule not in ("sealed",) and not (d.effect == "allow" and d.rule == "default")


def test_an_app_has_no_mode(tmp_path):
    pdp, store = _gate(tmp_path)
    store.set_conversation_mode("chat", "dont")
    d = pdp.decide_tool(Principal("app", "a1"), "run_python", {"code": "print(1)"}, "risky",
                        conversation_id="chat", audit=False)
    assert d.effect == "ask"


def test_the_route_changes_one_chat_and_writes_a_ledger_row():
    from fastapi.testclient import TestClient
    from agentos import server
    with TestClient(server.app) as c:
        store = server.state["store"]
        cid = store.create_conversation(title="mode test")
        d = c.get(f"/api/conversations/{cid}/mode").json()
        assert d["from"] == "account"
        assert c.put(f"/api/conversations/{cid}/mode", json={"mode": "sometimes"}).status_code == 400
        assert c.put("/api/conversations/nope/mode", json={"mode": "ask"}).status_code == 404
        r = c.put(f"/api/conversations/{cid}/mode", json={"mode": "ask"}).json()
        assert r["mode"] == "ask" and r["from"] == "chat"
        rows = [a for a in store.audit_list(limit=50, action="chat.mode") if a.get("resource") == f"conv:{cid}"]
        assert rows and "Ask" in rows[0]["reason"]
        r = c.put(f"/api/conversations/{cid}/mode", json={"mode": ""}).json()
        assert r["from"] == "account"


def test_no_agent_tool_sets_a_mode():
    src = (ROOT / "agentos/tools.py").read_text()
    assert "set_conversation_mode" not in src
    from agentos.tools import CONFIG_SAFE_KEYS
    assert "autonomy" not in CONFIG_SAFE_KEYS


def test_the_header_select_and_the_terminal_verb_exist():
    js = (ROOT / "agentos/ui/src/js/10h-chatmode.js").read_text()
    assert "/mode" in js and "CHATMODE.pending" in js
    chat = (ROOT / "agentos/ui/src/js/10-chat.js").read_text()
    assert 'id="modesel"' in chat and 'id="autosel"' not in chat
    main = (ROOT / "agentos/__main__.py").read_text()
    assert 'verb("mode"' in main and '"chat.mode"' in main
