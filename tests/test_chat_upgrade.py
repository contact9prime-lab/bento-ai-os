"""Chat: Edit and Try again keep versions, files attach, connectors are found in order.

Asked for as "how can we make the chat more intuitive so it beats Claude … it needs to also
search MCP and order this". memory.rewind/switch_version, chatfiles.py, mcprank.py."""

import asyncio
import os

import pytest

from agentos import chatfiles, mcprank, memory


@pytest.fixture()
def store(tmp_path):
    return memory.Store(tmp_path / "a.db")


def _thread(store, *pairs):
    cid = store.create_conversation("t")
    for q, a in pairs:
        store.add_message(cid, "user", q)
        store.add_message(cid, "assistant", a)
    return cid


def test_try_again_keeps_the_answer_it_replaces(store):
    cid = _thread(store, ("one", "first"), ("two", "second"))
    store.db.execute("UPDATE conversations SET exec_session='s1' WHERE id=?", (cid,))
    msgs = store.get_messages(cid)
    got = store.rewind(cid, msgs[3]["id"])           # an answer: its question comes back
    assert got["text"] == "two" and got["position"] == 2 and got["next"] == 2
    assert [m["content"] for m in store.get_messages(cid)] == ["one", "first"]
    # the CLI's session saw the turn that was taken out, so it goes
    assert store.get_conversation(cid)["exec_session"] in ("", None)
    assert store.version_here(cid) == 2
    store.add_message(cid, "user", "two again", {"version": 2})
    store.add_message(cid, "assistant", "second, better")
    v = store.versions(cid)[2]
    assert [x["n"] for x in v] == [1]
    back = store.switch_version(cid, v[0]["id"])
    assert back == {"position": 2, "n": 1}
    assert [m["content"] for m in store.get_messages(cid)] == ["one", "first", "two", "second"]
    # and the one it replaced is kept now, as version 2
    assert [x["n"] for x in store.versions(cid)[2]] == [2]


def test_message_ids_survive_a_switch(store):
    cid = _thread(store, ("q", "a"))
    ids = [m["id"] for m in store.get_messages(cid)]
    store.rewind(cid, ids[0])
    store.add_message(cid, "user", "q2", {"version": 2})
    vid = store.versions(cid)[0][0]["id"]
    store.switch_version(cid, vid)
    assert [m["id"] for m in store.get_messages(cid)] == ids


def test_versions_deeper_down_go_with_their_branch(store):
    cid = _thread(store, ("a", "1"), ("b", "2"))
    m = store.get_messages(cid)
    store.rewind(cid, m[3]["id"])                    # try again on b
    store.add_message(cid, "user", "b", {"version": 2})
    store.add_message(cid, "assistant", "2b")
    assert 2 in store.versions(cid)
    store.rewind(cid, store.get_messages(cid)[0]["id"])   # edit a: b's versions go with it
    assert set(store.versions(cid)) == {0}
    store.add_message(cid, "user", "a-edited", {"version": 2})
    store.switch_version(cid, store.versions(cid)[0][0]["id"])
    assert [x["content"] for x in store.get_messages(cid)] == ["a", "1", "b", "2b"]
    assert [x["n"] for x in store.versions(cid)[2]] == [1]


def test_an_answer_with_no_question_cannot_be_asked_again(store):
    cid = store.create_conversation("t")
    mid = store.add_message(cid, "assistant", "hello")
    with pytest.raises(ValueError):
        store.rewind(cid, mid)
    with pytest.raises(KeyError):
        store.rewind(cid, "nope")


def test_clearing_a_chat_drops_its_versions(store):
    cid = _thread(store, ("q", "a"))
    store.rewind(cid, store.get_messages(cid)[1]["id"])
    store.clear_messages(cid)
    assert store.versions(cid) == {}


def _cfg(tmp_path):
    return {"executors": {"claude_code": {"workspace": str(tmp_path / "ws")}}}


def test_a_file_lands_in_the_workspace_with_a_safe_name(tmp_path, monkeypatch):
    from agentos import executors
    monkeypatch.setattr(executors, "default_workspace", lambda cfg: str(tmp_path / "ws"))
    got = chatfiles.save({}, "../../etc/passwd", b"x")
    assert got["path"].startswith(str(tmp_path / "ws" / "uploads"))
    assert "/" not in got["name"] and not got["name"].startswith(".")
    again = chatfiles.save({}, "../../etc/passwd", b"y")
    assert again["path"] != got["path"]
    with pytest.raises(ValueError):
        chatfiles.save({}, "a.txt", b"")


def test_only_files_in_uploads_are_named_to_the_brain(tmp_path, monkeypatch):
    from agentos import executors
    monkeypatch.setattr(executors, "default_workspace", lambda cfg: str(tmp_path / "ws"))
    ok = chatfiles.save({}, "report.pdf", b"%PDF")
    outside = tmp_path / "secret.txt"
    outside.write_text("no")
    link = tmp_path / "ws" / "uploads" / "link.txt"
    os.symlink(outside, link)
    got = chatfiles.check({}, [ok["path"], str(outside), str(link), "/etc/passwd"])
    assert [f["path"] for f in got] == [ok["path"]]
    words = chatfiles.words(got)
    assert ok["path"] in words and "PDF" in words


def _cand(key, **kw):
    return {"key": key, "registry_name": kw.pop("rn", key), "title": kw.pop("title", key),
            "description": kw.pop("description", ""), **kw}


def test_connectors_are_ranked_by_tier_then_use_then_fit():
    rows = [
        {"key": "x", "registry_name": "x", "title": "zeta", "rank": 5, "uses": 0, "fit": 0},
        {"key": "y", "registry_name": "y", "title": "beta", "rank": 3, "uses": 0, "fit": 2},
        {"key": "z", "registry_name": "z", "title": "alpha", "rank": 3, "uses": 4, "fit": 2},
        {"key": "w", "registry_name": "w", "title": "conn", "rank": 0, "uses": 0, "fit": 4},
        {"key": "v", "registry_name": "v", "title": "noise", "rank": 6, "uses": 0, "fit": 4},
    ]
    assert [r["key"] for r in mcprank.order(rows)] == ["w", "z", "y", "x"]


def test_fit_reads_the_name_before_the_words():
    assert mcprank.fit("github", _cand("github")) == 0
    assert mcprank.fit("git", _cand("github")) == 1
    assert mcprank.fit("hub", _cand("github")) == 2
    assert mcprank.fit("pull requests", _cand("gh", description="pull requests and issues")) == 3
    assert mcprank.fit("canva", _cand("figma")) == 4


def test_uses_are_read_from_the_ledger(store):
    for _ in range(3):
        store.db.execute("INSERT INTO audit (ts, action, resource, effect) VALUES (strftime('%s','now'),"
                         " 'mcp.use', 'mcp:github/list_issues', 'allow')")
    store.db.execute("INSERT INTO audit (ts, action, resource, effect) VALUES (strftime('%s','now'),"
                     " 'mcp.use', 'mcp:canva/x', 'deny')")
    assert mcprank.uses(store) == {"github": 3}


def test_a_server_set_up_here_comes_first(store, monkeypatch):
    from agentos import mcp_store

    async def none(*a, **k):
        return [_cand("github-community", rn="io.example/github", description="GitHub")]
    monkeypatch.setattr(mcp_store, "search_any", none)
    monkeypatch.setattr(mcp_store, "search_deep", none)
    cfg = {"mcp_servers": {"github": {"url": "https://example.invalid/mcp"}}}
    got = asyncio.run(mcprank.find(cfg, store, "github", {"github": "connected"}))
    assert got["rows"][0]["key"] == "github" and got["rows"][0]["tier"] == "connected"
    assert got["rows"][0]["action"] == "use"
    assert "here" in got["looked"]
    assert "Connected" in mcprank.text(got)


def test_a_server_switched_off_here_is_opened_not_signed_into(store, monkeypatch):
    from agentos import mcp_store

    async def none(*a, **k):
        return []
    monkeypatch.setattr(mcp_store, "search_any", none)
    monkeypatch.setattr(mcp_store, "search_deep", none)
    cfg = {"mcp_servers": {"github": {"url": "https://example.invalid/mcp", "enabled": False}}}
    row = asyncio.run(mcprank.find(cfg, store, "github", {}))["rows"][0]
    assert row["action"] == "open" and "switched off" in row["notes"]
    # the heading already names the tier, so the row's own line doesn't repeat it
    assert mcprank.TIER[row["tier"]] not in row["notes"]


def test_the_chat_bundle_has_the_new_parts():
    from pathlib import Path
    html = (Path(__file__).resolve().parents[1] / "agentos/ui/index.html").read_text()
    for name in ("function chatMoreInit", "function chatSlashRun", "function chatRetry", "function chatConnect",
                 "/api/chat/upload", "/api/mcp/find", "/rewind"):
        assert name in html, name
    # nothing a person typed or a server said is written as markup in the new parts
    src = (Path(__file__).resolve().parents[1] / "agentos/ui/src/js/10i-chatmore.js").read_text()
    assert "innerHTML" not in src
