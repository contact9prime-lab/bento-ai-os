"""Ways: how the person wants a kind of work done, asked once and remembered (agentos/ways.py)."""
import asyncio
from pathlib import Path

import pytest

from agentos import ways
from agentos.memory import Store

ROOT = Path(__file__).resolve().parent.parent


@pytest.fixture
def store(tmp_path):
    s = Store(str(tmp_path / "a.db"))
    s.save_subagent({"name": "writer", "description": "writes", "soul": "", "tools": ["recall"]})
    return s


def test_a_way_is_kept_and_said_when_the_request_names_that_work(store):
    ways.set_way(store, "product videos", "mcp:higgsfield", space_id="")
    cfg = {"mcp_servers": {"higgsfield": {"transport": "http", "url": "https://x"}}}
    said = ways.line(cfg, store, "make a launch video for the new shoes")
    assert "product videos" in said and "higgsfield tool server" in said
    assert "mcp_higgsfield_*" in said and "without asking again" in said
    assert ways.line(cfg, store, "draft an email to the bank") == ""
    assert ways.listing(store)[0]["uses"] == 1


def test_a_server_that_isnt_connected_is_said_and_never_quietly_replaced(store):
    ways.set_way(store, "product videos", "mcp:higgsfield")
    said = ways.line({"mcp_servers": {}}, store, "a video of the product")
    assert "isn't connected" in said and "Don't quietly do it another way" in said


def test_saying_it_again_replaces_it_and_ask_forgets_it(store):
    ways.set_way(store, "pitch decks", "self")
    ways.set_way(store, "pitch decks", "skill:deck")
    rows = ways.listing(store)
    assert len(rows) == 1 and rows[0]["choice"] == "skill:deck"
    assert ways.set_way(store, "pitch decks", "ask") == {}
    assert ways.listing(store) == []


def test_closer_wins_agent_then_company_then_everywhere(store):
    sp = store.create_space("Acme")
    sp = sp["id"] if isinstance(sp, dict) else sp
    ways.set_way(store, "videos", "self")
    ways.set_way(store, "videos", "mcp:higgsfield", space_id=sp)
    ways.set_way(store, "videos", "agent:writer", space_id=sp, agent="writer")
    assert ways.match(store, "a video", "", "")[0]["choice"] == "self"
    assert ways.match(store, "a video", sp, "")[0]["choice"] == "mcp:higgsfield"
    assert ways.match(store, "a video", sp, "writer")[0]["choice"] == "agent:writer"
    # another company sees only the everywhere way
    assert ways.match(store, "a video", "other", "")[0]["choice"] == "self"


def test_a_choice_is_a_closed_set(store):
    for bad in ("shell:rm", "mcp:", "agent:../x", "whatever"):
        with pytest.raises(ValueError):
            ways.set_way(store, "videos", bad)
    with pytest.raises(ValueError):
        ways.set_way(store, "do it", "self")      # no kind of work in it


def test_the_tool_records_in_the_turns_space_and_checks_the_agent(store, tmp_path):
    from agentos.tools import Toolbox
    tb = Toolbox({"mcp_servers": {}}, store)
    out = asyncio.run(tb.remember_way("product videos", "mcp:higgsfield", space_id="sp1"))
    assert "remembered" in out and "isn't connected yet" in out
    assert ways.listing(store)[0]["space_id"] == "sp1"
    assert asyncio.run(tb.remember_way("videos", "self", agent="nobody")).startswith("[error]")
    out = asyncio.run(tb.remember_way("product videos", "ask", space_id="sp1"))
    assert out.startswith("forgotten")


def test_the_gate_sees_it_as_a_memory_write_and_holds_it_after_untrusted_content():
    from agentos import policy, tools
    assert policy.action_of("remember_way", {})[0] == "memory.write"
    assert "remember_way" in policy.TAINT_WATCH
    assert "remember_way" in tools.SAFE_TOOLS and "remember_way" in tools.SPACE_SCOPED_TOOLS
    from agentos.executors import MIND_DOOR_TOOLS
    assert "remember_way" in MIND_DOOR_TOOLS


def test_both_leads_and_specialists_hear_it():
    agent = (ROOT / "agentos/agent.py").read_text()
    ex = (ROOT / "agentos/executors.py").read_text()
    fab = (ROOT / "agentos/fabric.py").read_text()
    assert "_ways.line(self.cfg, store" in agent and "_ways.ask_note()" in agent
    assert '_ways.line(cfg, store, text, space_id, prefix="mcp__bento__")' in ex and "_ways_ask(prefix)" in ex
    assert "_ways.line(self.cfg, self.store, task, space_id, defn[\"name\"])" in fab


def test_the_faces():
    page = (ROOT / "agentos/ui/src/js/11k-companies.js").read_text()
    assert "coWaysPaint" in page and "/api/ways" in page
    main = (ROOT / "agentos/__main__.py").read_text()
    assert 'verb("ways"' in main and "_ways_cli(args)" in main
    srv = (ROOT / "agentos/server.py").read_text()
    for r in ('@app.get("/api/ways")', '@app.post("/api/ways")', '@app.delete("/api/ways")'):
        assert r in srv


def test_the_routes_round_trip():
    from fastapi.testclient import TestClient
    from agentos import server
    with TestClient(server.app) as c:
        r = c.post("/api/ways", json={"topic": "quarterly reports", "choice": "self", "everywhere": True})
        assert r.status_code == 200, r.text
        rows = c.get("/api/ways").json()["ways"]
        mine = [w for w in rows if w["topic"] == "quarterly reports"]
        assert mine and mine[0]["label"].startswith("do it here")
        assert c.post("/api/ways", json={"topic": "x reports", "choice": "shell:rm"}).status_code == 400
        assert c.delete(f"/api/ways?id={mine[0]['id']}").json()["forgot"] == 1
        rows = server.state["store"].audit_recent(20) if hasattr(server.state["store"], "audit_recent") else []
