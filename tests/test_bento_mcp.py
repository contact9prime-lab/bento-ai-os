"""Bento as an MCP server for an AI app the person connected (agentos/bentomcp.py).

Asked for as "make sure that any tool made has an MCP to it like goal, projects, companies, mission,
agents". Its key is the whole identity: these check what it can't do as much as what it can.
"""
import asyncio
import json
import sys
import time
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from agentos import bentomcp, goals, ledgerwords, parts, policy, protected  # noqa: E402
from agentos import config as cfgmod  # noqa: E402
from agentos import server as servermod  # noqa: E402
from agentos import users as usersmod  # noqa: E402
from agentos.memory import Store  # noqa: E402
from agentos.policy import MAIN, PDP, Principal  # noqa: E402
from agentos.tools import Toolbox  # noqa: E402


@pytest.fixture()
def w(tmp_path, monkeypatch):
    (tmp_path / "home").mkdir()
    (tmp_path / "work").mkdir()
    monkeypatch.setattr(cfgmod, "AGENTOS_HOME", tmp_path / "home")
    monkeypatch.setattr(cfgmod, "save_config", lambda *a, **k: None)
    bentomcp._hits.clear()
    bentomcp._work.clear()
    cfg = {"workspace": str(tmp_path / "work"), "autonomy": "full", "agent_name": "Bento", "sandbox": {"enabled": False}}
    store = Store(str(tmp_path / "home" / "agentos.db"))
    tb = Toolbox(cfg, store)
    tb.pdp = PDP(cfg, store)
    return cfg, store, tb


def _call(w, key, name, args=None, yes=True, cards=None):
    cfg, store, tb = w
    uid, row, why = bentomcp.owner_of(key)
    assert not why, why

    async def approve(n, a, reason, offer=None):
        if cards is not None:
            cards.append((n, reason, offer))
        return yes

    async def go():
        return await bentomcp.handle(cfg, tb, row, {"jsonrpc": "2.0", "id": 1, "method": "tools/call",
                                                    "params": {"name": name, "arguments": args or {}}}, approve, uid or "")
    r = asyncio.run(go())["result"]
    return r["content"][0]["text"], not r["isError"]


def _names(w, key):
    _uid, row, _ = bentomcp.owner_of(key)
    r = asyncio.run(bentomcp.handle(w[0], w[2], row, {"jsonrpc": "2.0", "id": 1, "method": "tools/list"}, None))
    return {t["name"]: t for t in r["result"]["tools"]}


def test_the_key_is_shown_once_and_only_its_hash_is_kept(w):
    cfg, store, _ = w
    key, row = bentomcp.mint(store, "Claude Desktop", ["goals", "projects"])
    p = Path(cfgmod.AGENTOS_HOME) / bentomcp.FILE
    assert key not in p.read_text() and (p.stat().st_mode & 0o777) == 0o600
    assert "hash" not in row and row["parts"] == ["goals", "projects"]
    assert protected.secret(p) if hasattr(protected, "secret") else True
    assert bentomcp.owner_of(key)[1]["id"] == row["id"]
    assert bentomcp.owner_of(key + "x")[1] is None and bentomcp.owner_of("")[1] is None
    with pytest.raises(bentomcp.ClientError):
        bentomcp.mint(store, "claude desktop")                 # one name, one key
    with pytest.raises(bentomcp.ClientError):
        bentomcp.mint(store, "Other", ["files"])
    with pytest.raises(bentomcp.ClientError):
        bentomcp.mint(store, "  ")


def test_it_has_the_tools_of_the_parts_it_was_given_and_nothing_else(w):
    cfg, store, _ = w
    key, row = bentomcp.mint(store, "Desk", ["goals"])
    assert set(_names(w, key)) == {"goal_status", "goal_save", "goal_update", "bento_result"}
    assert _names(w, key)["goal_status"]["annotations"]["readOnlyHint"] is True
    assert _names(w, key)["goal_save"]["annotations"]["readOnlyHint"] is False
    every, _ = bentomcp.mint(store, "All")
    have = set(_names(w, every))
    assert have == {t for p in parts.FAMILIES for t in parts.tools_of(p)} | {"bento_result"}
    assert not have & {"run_command", "write_file", "read_file", "remember", "recall", "mail_read", "configure_agentos"}
    for t in ("run_command", "remember", "project_list", ""):
        said, ok = _call(w, key, t, {"command": "id"})
        assert not ok and said.startswith("[denied]"), t


def test_reading_is_free_and_every_change_is_a_card_whatever_the_autonomy(w):
    cfg, store, tb = w
    key, _ = bentomcp.mint(store, "Desk", ["goals"])
    cards = []
    said, ok = _call(w, key, "goal_status", cards=cards)
    assert ok and not cards
    said, ok = _call(w, key, "goal_save", {"title": "Run a half marathon", "steps": []}, cards=cards)
    assert ok, said
    assert [c[0] for c in cards] == ["goal_save"] and cards[0][2] is None      # autonomy is full here, and nothing to remember
    assert [g["title"] for g in goals.listing(store)] == ["Run a half marathon"]
    said, ok = _call(w, key, "goal_save", {"title": "Buy a boat"}, yes=False)
    assert not ok and len(goals.listing(store)) == 1
    # a tool the gate would call safe is asked too: this came from outside
    assert tb.risk_of("goal_save", {"title": "x"})[0] == "safe"


def test_a_read_only_key_cannot_ask(w):
    cfg, store, _ = w
    key, _ = bentomcp.mint(store, "Desk", ["goals"], changes=False)
    assert set(_names(w, key)) == {"goal_status", "bento_result"}
    cards = []
    assert not _call(w, key, "goal_save", {"title": "x"}, cards=cards)[1] and not cards


def test_revoking_the_key_or_the_grant_ends_it(w):
    cfg, store, _ = w
    key, row = bentomcp.mint(store, "Desk", ["goals", "projects"])
    g = next(g for g in store.list_grants("client") if g["resource"] == "part:goals" and g["action"] == bentomcp.READ)
    store.revoke_grant(g["id"])                                # in Permissions, one part's reading
    assert "goal_status" not in _names(w, key) and "project_list" in _names(w, key)
    bentomcp.revoke(store, "desk")
    assert "disconnected" in bentomcp.owner_of(key)[2]
    assert not [g for g in store.list_grants("client") if not g.get("revoked_at")]
    assert bentomcp.listing() == [] and bentomcp.listing(all_=True)[0]["state"] == "disconnected"
    old, _ = bentomcp.mint(store, "Desk", days=1)
    rows = bentomcp._read()
    rows[-1]["expires_at"] = time.time() - 5
    bentomcp._write(rows)
    assert "expired" in bentomcp.owner_of(old)[2]


def test_no_grant_makes_it_more_than_it_is(w):
    cfg, store, tb = w
    store.add_grant("client", "x", "*", "*", source="user")
    for action, res in (("tool.use", "tool:run_command id"), ("model.use", "model:any"), ("agent.invoke", "agent:main"),
                        ("goal.write", "goal:x"), ("project.create", "project:x"), ("company.switch", "company:x"),
                        ("agent.write", "agent:subagent/x"), ("flow.enable", "flow:x")):
        assert tb.pdp.decide(Principal("client", "x"), action, res, {"risk": "risky", "autonomy": "full"}).effect == "deny", action
    d = tb.pdp.decide(Principal("client", "y"), "memory.read", "memory:*", {"risk": "safe", "autonomy": "full"})
    assert d.effect == "deny" and d.rule == "client-default"
    assert "client" in policy.HOLDABLE_KINDS                  # and Oversight can hold one


def test_a_long_step_answers_working_and_says_how_it_ended(w, monkeypatch):
    cfg, store, tb = w
    monkeypatch.setattr(bentomcp, "HOLD_S", 0.05)
    key, _ = bentomcp.mint(store, "Desk", ["goals"])
    other, _ = bentomcp.mint(store, "Other", ["goals"])
    _u, row, _ = bentomcp.owner_of(key)

    async def slow_yes(*a, **k):
        await asyncio.sleep(0.2)
        return True

    async def go():
        said, ok = await bentomcp.call(cfg, tb, row, "goal_save", {"title": "Learn to sail"}, slow_yes)
        assert ok and said.startswith("[working]")
        wid = said.split("with id ")[1].split(" ")[0]
        assert "nothing is waiting" in (await bentomcp.call(cfg, tb, bentomcp.owner_of(other)[1], "bento_result", {"id": wid}, slow_yes))[0]
        await asyncio.sleep(0.3)
        said, ok = await bentomcp.call(cfg, tb, row, "bento_result", {"id": wid}, slow_yes)
        assert ok and "Learn to sail" in said
        assert not (await bentomcp.call(cfg, tb, row, "bento_result", {"id": wid}, slow_yes))[1]
    asyncio.run(go())


def test_the_ledger_says_who_asked(w):
    cfg, store, _ = w
    key, row = bentomcp.mint(store, "Claude Desktop", ["goals"])
    _call(w, key, "goal_save", {"title": "Run"})
    rows = [dict(r) for r in store.db.execute("SELECT * FROM audit ORDER BY ts").fetchall()]
    mine = [r for r in rows if r["principal_kind"] == "client"]
    assert mine and mine[-1]["action"] == bentomcp.CHANGE and mine[-1]["surface"] == "mcp"
    assert ledgerwords.annotate(store, mine)[-1]["said"]["who"] == "claude desktop (an AI app you connected)"
    assert any(r["action"] == "client.connect" and "Claude Desktop" in r["detail"] for r in rows)
    assert not any(key in json.dumps(r, default=str) for r in rows)


def test_a_mission_still_arrives_switched_off_and_turning_it_on_is_a_yes(w):
    cfg, store, tb = w
    store.save_subagent({"name": "bo", "soul": "helps", "tools": ["recall"], "model": ""})
    key, _ = bentomcp.mint(store, "Desk", ["missions"])
    cards = []
    said, ok = _call(w, key, "create_flow", {"name": "check", "mission": "look", "roster": [{"subagent": "bo"}]}, cards=cards)
    assert ok and store.get_flow("check") and not store.get_flow("check")["enabled"], said
    _call(w, key, "enable_flow", {"name": "check", "enabled": True}, yes=False)
    assert not store.get_flow("check")["enabled"]


# ---- the door itself -----------------------------------------------------------------------------------

@pytest.fixture()
def web():
    usersmod.reset_caches()
    bentomcp._hits.clear()
    with TestClient(servermod.app) as cl:
        yield cl
    usersmod.reset_caches()


def _rpc(cl, key, method, **params):
    return cl.post(bentomcp.PATH, json={"jsonrpc": "2.0", "id": 7, "method": method, "params": params},
                   headers={"Authorization": f"Bearer {key}"} if key else {})


def test_the_door_takes_a_key_and_no_cookie(web):
    assert _rpc(web, "", "tools/list").status_code == 401
    assert _rpc(web, "bento_wrong", "tools/list").status_code == 401
    r = web.post("/api/mcp/clients", json={"name": "Door test", "parts": ["goals"], "changes": False})
    assert r.status_code == 200, r.text
    got = r.json()
    try:
        init = _rpc(web, got["key"], "initialize").json()["result"]
        assert init["serverInfo"]["name"] == "bento" and "reads only" in init["instructions"]
        assert [t["name"] for t in _rpc(web, got["key"], "tools/list").json()["result"]["tools"]] == ["goal_status", "bento_result"]
        assert web.post(bentomcp.PATH, json={"jsonrpc": "2.0", "method": "notifications/initialized"},
                        headers={"Authorization": f"Bearer {got['key']}"}).status_code == 202
        assert not _rpc(web, got["key"], "tools/call", name="goal_status", arguments={}).json()["result"]["isError"]
        assert all(got["key"] in s["text"] for s in got["setup"])
        assert got["key"] not in web.get("/api/mcp/clients").text
    finally:
        assert web.delete("/api/mcp/clients/" + got["client"]["id"]).status_code == 200
    assert _rpc(web, got["key"], "tools/list").status_code == 401


def test_a_key_reaches_its_own_account_only(web):
    usersmod.create("ada", "ada-password-1", role="admin")
    usersmod.create("bob", "bob-password-1")
    cl = {}
    for n in ("ada", "bob"):
        cl[n] = TestClient(servermod.app)
        assert cl[n].post("/api/users/login", json={"name": n, "password": f"{n}-password-1"}).status_code == 200
    key = cl["bob"].post("/api/mcp/clients", json={"name": "Bobs app"}).json()["key"]
    assert cl["ada"].get("/api/mcp/clients").json()["clients"] == []
    assert cl["ada"].post("/api/goals", json={"title": "Adas secret plan", "plan": []}).status_code == 200
    out = _rpc(TestClient(servermod.app), key, "tools/call", name="goal_status", arguments={}).json()["result"]["content"][0]["text"]
    assert "Adas" not in out
    assert bentomcp.owner_of(key)[0] == next(u["id"] for u in usersmod.list_users() if u["name"] == "bob")


def test_too_many_wrong_keys_and_calls_are_refused():
    bentomcp._hits.clear()
    assert not any(bentomcp.too_many("a", (3, 60)) for _ in range(3)) and bentomcp.too_many("a", (3, 60))
    assert not bentomcp.too_many("b", (3, 60))


def test_no_agent_tool_makes_a_key():
    src = "".join((ROOT / "agentos" / f).read_text() for f in ("tools.py", "parts.py", "executors.py"))
    assert "bentomcp" not in src.replace("(bentomcp.py)", "")
    js = (ROOT / "agentos/ui/src/js/11p-aiapps.js").read_text()
    assert "innerHTML" not in js and "aiAppsPaint" in (ROOT / "agentos/ui/src/js/11-settings.js").read_text()


def test_the_program_an_app_starts_is_the_same_door(web, monkeypatch):
    import httpx

    class Client:
        def __init__(self, **k): pass
        def __enter__(self): return self
        def __exit__(self, *a): return False
        def post(self, url, content, headers):
            return web.post(bentomcp.PATH, content=content, headers=headers)
    monkeypatch.setattr(httpx, "Client", Client)
    got = web.post("/api/mcp/clients", json={"name": "Stdio test", "parts": ["apps"]}).json()
    out = []
    try:
        bentomcp.stdio("http://x", got["key"], ['{"jsonrpc":"2.0","id":1,"method":"ping"}\n', '{"jsonrpc":"2.0","method":"notifications/initialized"}\n'], out.append)
        bentomcp.stdio("http://x", "bento_no", ['{"jsonrpc":"2.0","id":2,"method":"ping"}\n'], out.append)
    finally:
        web.delete("/api/mcp/clients/" + got["client"]["id"])
    assert len(out) == 2 and json.loads(out[0])["result"] == {} and "isn't one of this machine's" in json.loads(out[1])["error"]["message"]
    assert MAIN
