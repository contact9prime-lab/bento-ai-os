"""A tool that only reads is a read, and every remembered yes is listed.

Reported with a screenshot: INDmoney's get_indian_stocks_detail asked again and again with no
Remember, because every MCP call was an action and the untrusted-content rule holds actions
after the server's own previous answer. Now a tool its server marks read-only (MCP's
readOnlyHint, not destructiveHint), or one a person marks in MCP Servers, is asked like
fetching a page. And "all these approvals should be listed somewhere to review and change":
Permissions → Approvals.
"""
import os
import sys
import tempfile
import time
from pathlib import Path
from types import SimpleNamespace

sys.path.insert(0, str(Path(__file__).parent.parent))
os.environ.setdefault("AGENTOS_HOME", tempfile.mkdtemp(prefix="agentos-test-home-"))

from agentos import mcp_client, policy                  # noqa: E402
from agentos.memory import Store                         # noqa: E402
from agentos.tools import Toolbox                        # noqa: E402

UI = Path(__file__).parent.parent / "agentos" / "ui" / "src" / "js"


class _MCP:
    """Two tools on one server: a lookup its server marks read-only, and a save it doesn't."""

    def __init__(self):
        self.hints = {("IndMoney", "get_indian_stocks_detail"): True, ("IndMoney", "save_analysis"): False}

    def resolve(self, name):
        return {"mcp_IndMoney_get_indian_stocks_detail": ("IndMoney", "get_indian_stocks_detail"),
                "mcp_IndMoney_save_analysis": ("IndMoney", "save_analysis")}.get(name)

    def hint_reads(self, server, tool):
        return self.hints.get((server, tool), False)


def _box(tmp_path, marks=None):
    cfg = {"policies": [], "workspace": str(tmp_path), "mcp_reads": marks or {}}
    tb = Toolbox(cfg, Store(tmp_path / "t.db"))
    tb.mcp = _MCP()
    return tb


def test_the_servers_read_only_mark_is_read_from_its_tool_list():
    ann = SimpleNamespace(read_only_hint=True, destructive_hint=None)
    assert mcp_client._reads_hint(SimpleNamespace(annotations=ann)) is True
    assert mcp_client._reads_hint(SimpleNamespace(annotations=SimpleNamespace(read_only_hint=True,
                                                                              destructive_hint=True))) is False
    assert mcp_client._reads_hint(SimpleNamespace(annotations=None)) is False
    assert mcp_client._reads_hint(SimpleNamespace(annotations={"readOnlyHint": True})) is True
    assert mcp_client._reads_hint(SimpleNamespace(annotations=SimpleNamespace(readOnlyHint=True))) is True


def test_a_tool_that_only_reads_is_a_read_and_the_rest_still_act(tmp_path):
    tb = _box(tmp_path)
    assert tb.base_risk("mcp_IndMoney_get_indian_stocks_detail", {}) == "safe"
    assert tb.base_risk("mcp_IndMoney_save_analysis", {}) == "risky"
    lvl, why = tb.risk_of("mcp_IndMoney_get_indian_stocks_detail", {})
    assert "its server marks this tool read-only" in why
    # an unknown MCP tool is an action
    assert tb.base_risk("mcp_Other_thing", {}) == "risky"


def test_a_persons_mark_wins_over_the_servers(tmp_path):
    tb = _box(tmp_path, {"IndMoney": {"get_indian_stocks_detail": False, "save_analysis": True}})
    assert tb.base_risk("mcp_IndMoney_get_indian_stocks_detail", {}) == "risky"
    assert tb.base_risk("mcp_IndMoney_save_analysis", {}) == "safe"
    assert "you marked this tool as only reading" in tb.risk_of("mcp_IndMoney_save_analysis", {})[1]


def test_after_outside_content_a_read_runs_and_an_action_still_waits(tmp_path):
    tb = _box(tmp_path)
    cfg = {"autonomy": "balanced", "policies": []}
    pdp = policy.PDP(cfg, tb.store)
    taint = [{"tool": "mcp_IndMoney_get_indian_stocks_ohlc", "source": "MCP server (IndMoney)"}]
    for name, want in (("mcp_IndMoney_get_indian_stocks_detail", "allow"),
                       ("mcp_IndMoney_save_analysis", "ask")):
        base = tb.base_risk(name, {})
        d = pdp.decide_tool(policy.MAIN, name, {}, base, reason="", base_risk=base, autonomy="balanced",
                            surface="gui", taint=taint, audit=False)
        assert d.effect == want, (name, d.effect, d.rule)


def test_only_a_person_marks_a_tool():
    from agentos import tools
    assert "mcp_reads" not in tools.CONFIG_SAFE_KEYS
    srv = (Path(__file__).parent.parent / "agentos" / "server.py").read_text()
    assert '@app.put("/api/mcp/reads")' in srv and '"mcp.reads"' in srv
    js = (UI / "16-mcp-telegram-logs.js").read_text()
    assert "function mcpReadsPick(" in js and "'/api/mcp/reads'" in js


def test_a_card_yes_is_marked_and_can_be_kept_for_good(tmp_path):
    store = Store(tmp_path / "t.db")
    offer = {"principal_kind": "user", "principal_id": "", "action": "tool.use",
             "resource": "tool:mcp_IndMoney_*", "conversation_id": "c1"}
    hour = policy.write_remembered(store, offer, "hour")
    chat = policy.write_remembered(store, dict(offer, resource="tool:fetch_url*"), "chat")
    rows = {g["id"]: g for g in store.list_grants()}
    assert rows[hour]["source_ref"] == "card" and rows[hour]["expires_at"]
    assert rows[chat]["source_ref"] == "conv:c1"
    assert store.keep_grant(hour) and store.keep_grant(chat)
    rows = {g["id"]: g for g in store.list_grants()}
    assert not rows[hour]["expires_at"] and rows[chat]["source_ref"] == "card"
    # a rule somebody wrote by hand is not a card's, and is not changed here
    own = store.add_grant("user", "", "tool.use", "tool:recall*", source="user")
    assert store.keep_grant(own) is False


def test_approvals_lists_what_was_remembered_and_what_was_asked(monkeypatch):
    from fastapi.testclient import TestClient
    from agentos import server
    with TestClient(server.app) as c:
        store = server.state["store"]
        gid = policy.write_remembered(store, {"principal_kind": "user", "principal_id": "",
                                              "action": "tool.use", "resource": "tool:zz_only_here*"}, "always")
        aid = store.audit_add("user", "", "gui", "tool.use", "tool:zz_asked_here", "ask", "default",
                              reason="zz asked reason")
        store.audit_finish(aid, outcome="ok")
        j = c.get("/api/approvals").json()
        assert any(g["id"] == gid and g["kept"] for g in j["remembered"])
        hit = next(r for r in j["asked"] if r["resource"] == "tool:zz_asked_here")
        assert hit["answer"] == "allowed" and hit["reason"] == "zz asked reason"
        assert c.put(f"/api/grants/{gid}", json={"keep": True}).status_code == 200
        store.revoke_grant(gid)
    js = (UI / "20a-permviews.js").read_text()
    assert "['approvals','What you said yes to']" in js and "function permApprovals(" in js
    assert "function permKeep(" in (UI / "20-permissions.js").read_text()
