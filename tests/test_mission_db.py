"""A mission's own database: declared in the mission, kept between runs, reached only by that
mission's own run.

Asked for as "the flow … is like an app with permissions so to say and may have a db and may
look into the db to innerself and execution and may come back with result and work on it like
a loop".

What these defend:
- the tables are a closed set read at the save; a wrong one is refused there in a sentence;
- the file is the mission's own (appdb's sandbox): rows only, no schema change, nothing of
  Bento's and no other mission's;
- WHICH mission is the agent loop's, never the model's: a forged name is dropped;
- the tools exist only inside a mission that declares a database, and its agents are told
  the tables and to read what earlier runs left;
- a second run reads what the first wrote, which is the loop;
- deleting the mission takes its database with it.
"""

import asyncio
import json
import os
import sys
import tempfile
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).parent.parent))
os.environ.setdefault("AGENTOS_HOME", tempfile.mkdtemp(prefix="agentos-test-home-"))

from agentos import appdb, fabric, flows, providers            # noqa: E402
from agentos import tools as tools_mod                         # noqa: E402
from agentos.memory import Store                               # noqa: E402
from agentos.policy import PDP                                 # noqa: E402
from agentos.tools import Toolbox                              # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
DB = {"tables": {"songs": {"day": "date", "title": "text", "plays": "integer"}}}


def _script(turns):
    state = {"i": 0, "seen": []}

    def chat(cfg, model, messages, tools, options=None):
        state["seen"].append({"system": " ".join(str(m.get("content") or "") for m in messages if m.get("role") == "system"),
                              "tools": [t["name"] for t in (tools or [])]})

        async def gen():
            i = min(state["i"], len(turns) - 1)
            state["i"] += 1
            for ev in turns[i]:
                yield ev
            yield {"type": "finish", "reason": "stop"}
        return gen()
    return chat, state


def _call(name, args, cid="c1"):
    return {"type": "tool_call", "id": cid, "name": name, "args": args}


def _world(tmp_path):
    c = {"agent_name": "Aria", "autonomy": "full", "max_steps": 8, "default_model": "ollama/x",
         "workspace": str(tmp_path), "providers": {}, "memory": {"inject_facts": 0, "inject_user": 0}}
    store = Store(tmp_path / "t.db")
    tb = Toolbox(c, store)
    tb.pdp = PDP(c, store)
    events = []

    async def broadcast(ev):
        events.append(ev)
    cp = fabric.ControlPlane(c, store, tb, broadcast)
    tb.fabric = cp
    store.save_subagent({"name": "maker", "soul": "You make one song a day.", "tools": ["recall"]})
    return c, store, cp, tb


def _flow(store, name="daily-song", db=DB, **over):
    body = {"name": name, "mission": "Make today's song and record it.", "roster": ["maker"],
            "permissions": {"tools": [], "memory": "read-space", **({"db": db} if db else {})}, "sinks": []}
    body.update(over)
    return flows.save(store, body)[0]


# ---- the declaration ---------------------------------------------------------------------------

def test_the_tables_are_read_at_the_save_and_a_wrong_one_is_refused_in_a_sentence(tmp_path):
    _c, store, _cp, _tb = _world(tmp_path)
    flow = _flow(store)
    assert flow["permissions"]["db"] == DB
    for bad, says in (({"tables": {"Songs!": {"title": "text"}}}, "lower-case word"),
                      ({"tables": {"songs": {"title": "blob"}}}, "the type is one of"),
                      ({"tables": {"_bento_x": {"title": "text"}}}, "lower-case word"),
                      ({"tables": {"songs": {"id": "integer"}}}, "has an id already")):
        with pytest.raises(ValueError) as e:
            _flow(store, name="bad", db=bad)
        assert "the mission's database" in str(e.value) and says in str(e.value)
    # written by hand, one table a line, and said without the wrapper
    assert flows.clean_db("songs: day date, title, plays integer") == \
        {"tables": {"songs": {"day": "date", "title": "text", "plays": "integer"}}}
    assert flows.clean_db({"songs": {"title": "text"}}) == {"tables": {"songs": {"title": "text"}}}
    assert flows.clean_db({}) == {} and flows.clean_db({"tables": {}}) == {}
    # a mission that declares none carries no empty key
    assert "db" not in _flow(store, name="plain", db=None)["permissions"]


def test_the_consent_names_the_tables_and_the_grants_are_the_two_tools(tmp_path):
    _c, store, _cp, _tb = _world(tmp_path)
    flow = _flow(store)
    rows = [g for g in flows.declared_grants(flow) if g["resource"].startswith("tool:mission_db_")]
    assert {g["resource"] for g in rows} == {"tool:mission_db_query", "tool:mission_db_run"}
    assert all(g["effect"] == "allow" and "keeps a database of its own" in (g.get("note") or g.get("reason") or "")
               for g in rows)
    assert "songs (day, title, plays)" in flows.db_words(DB)
    assert not [g for g in flows.declared_grants(_flow(store, name="plain", db=None))
                if "mission_db" in g["resource"]]


# ---- who reaches it ----------------------------------------------------------------------------

def test_only_a_missions_own_run_has_it_and_the_mission_is_the_loops(tmp_path):
    from agentos.agent import Agent, strip_forged
    c, store, _cp, tb = _world(tmp_path)
    _flow(store)
    _flow(store, name="other", db={"tables": {"notes": {"body": "text"}}})
    assert "_flow" not in strip_forged("mission_db_run", {"sql": "x", "_flow": "other"}, source="test")
    # outside a mission: the tool is not offered, and called anyway it says why
    out = asyncio.run(tb.mission_db_query("SELECT 1"))
    assert out.startswith("[error]") and "inside a mission" in out
    lead = Agent(c, tb, "ollama/x", lambda ev: None, None)
    assert not [t for t in lead._tools() if t["name"].startswith("mission_db_")]
    # a mission that declares none
    _flow(store, name="plain", db=None)
    assert "declares no database" in asyncio.run(tb.mission_db_query("SELECT 1", _flow="plain"))
    # the loop puts the run's own mission on the call, whatever the model sent
    src = (ROOT / "agentos" / "agent.py").read_text()
    block = src[src.index('elif name in ("mission_db_query", "mission_db_run"):'):][:500]
    assert '"_flow": self.flow or ""' in block and 'if k != "_flow"' in block
    keep = (ROOT / "agentos" / "tools.py").read_text()
    assert '{"_flow"} if name in ("mission_db_query", "mission_db_run")' in keep


def test_rows_only_its_own_tables_and_nothing_of_bentos(tmp_path):
    _c, store, _cp, tb = _world(tmp_path)
    _flow(store)
    _flow(store, name="other", db={"tables": {"notes": {"body": "text"}}})
    run = lambda sql, p=None, f="daily-song": asyncio.run(tb.mission_db_run(sql, p, _flow=f))      # noqa: E731
    ask = lambda sql, p=None, f="daily-song": asyncio.run(tb.mission_db_query(sql, p, _flow=f))    # noqa: E731
    got = json.loads(run("INSERT INTO songs(day,title,plays) VALUES(?,?,?)", ["2026-12-16", "Harbour lights", 0]))
    assert got["changes"] == 1 and got["id"] == 1
    assert json.loads(ask("SELECT title, plays FROM songs"))["rows"] == [{"title": "Harbour lights", "plays": 0}]
    for sql in ("CREATE TABLE x(a)", "DROP TABLE songs", "ALTER TABLE songs ADD COLUMN z", "PRAGMA table_info(songs)",
                "ATTACH DATABASE '/tmp/x.db' AS y", "INSERT INTO _bento_schema VALUES(1)"):
        assert run(sql).startswith("[error]"), sql
    assert ask("SELECT * FROM notes").startswith("[error]"), "another mission's table is not here"
    assert ask("INSERT INTO songs(title) VALUES('x')").startswith("[error]"), "a query does not write"
    # the other mission has its own file, and neither is Bento's database
    run("INSERT INTO notes(body) VALUES(?)", ["hello"], f="other")
    home = appdb.home_of_store(store)
    a, b = appdb.path(home, flows.db_id("daily-song")), appdb.path(home, flows.db_id("other"))
    assert a.exists() and b.exists() and a != b and Path(store.path) not in (a, b)
    assert json.loads(ask("SELECT COUNT(*) AS n FROM songs"))["rows"] == [{"n": 1}]


def test_a_new_table_is_added_on_the_next_use_and_nothing_is_dropped(tmp_path):
    _c, store, _cp, tb = _world(tmp_path)
    _flow(store)
    asyncio.run(tb.mission_db_run("INSERT INTO songs(title) VALUES('one')", None, _flow="daily-song"))
    _flow(store, db={"tables": {"songs": {"day": "date", "title": "text", "plays": "integer", "link": "text"},
                                "ideas": {"body": "text"}}})
    out = asyncio.run(tb.mission_db_run("INSERT INTO ideas(body) VALUES('a waltz')", None, _flow="daily-song"))
    assert json.loads(out)["changes"] == 1
    rows = json.loads(asyncio.run(tb.mission_db_query("SELECT title, link FROM songs", None, _flow="daily-song")))["rows"]
    assert rows == [{"title": "one", "link": None}]
    info = flows.db_info(store, "daily-song")
    assert info["rows"] == {"songs": 1, "ideas": 1} and info["exists"] and "songs" in info["words"]


# ---- inside a real run: the loop ------------------------------------------------------------------

def test_a_second_run_reads_what_the_first_one_left(tmp_path, monkeypatch):
    _c, store, cp, _tb = _world(tmp_path)
    flow = _flow(store)

    def turns(title):
        return [
            [_call("mission_db_query", {"sql": "SELECT title FROM songs ORDER BY id"})],     # the master looks first
            [_call("delegate", {"subagent": "maker", "task": f"Make '{title}' and record it in songs."}, cid="c2")],
            [_call("mission_db_run", {"sql": "INSERT INTO songs(day,title,plays) VALUES(?,?,0)",
                                      "params": ["2026-12-16", title], "_flow": "some-other-mission"}, cid="c3")],
            [{"type": "text", "text": f"Made and recorded '{title}'."}],
            [_call("finish", {"summary": f"Today's song: {title}."}, cid="c4")],
            [{"type": "text", "text": ""}],
        ]
    chat, state = _script(turns("Harbour lights"))
    monkeypatch.setattr(providers, "chat", chat)
    res = asyncio.run(cp.run_flow(flow, "", origin={"surface": "api"}))
    assert res["status"] == "ok", res
    # the master and the specialist were both told the tables, and both were offered the tools
    master, maker = state["seen"][0], state["seen"][2]
    for who in (master, maker):
        assert "keeps a database of its own between runs" in who["system"] and "songs(day date" in who["system"]
        assert {"mission_db_query", "mission_db_run"} <= set(who["tools"])
    # the forged mission name went nowhere: the row is in THIS mission's file
    assert flows.db_info(store, "daily-song")["rows"] == {"songs": 1}
    assert not appdb.exists(appdb.home_of_store(store), flows.db_id("some-other-mission"))

    chat, state = _script(turns("Cedar and rain"))
    monkeypatch.setattr(providers, "chat", chat)
    res = asyncio.run(cp.run_flow(flow, "", origin={"surface": "api"}))
    assert res["status"] == "ok", res
    rows = store.db.execute("SELECT action, resource, effect FROM audit WHERE resource LIKE 'tool:mission_db_%'").fetchall()
    assert {r[0] for r in rows} == {"tool.use"} and all(r[2] == "allow" for r in rows)
    got = asyncio.run(Toolbox({"workspace": str(tmp_path)}, store).mission_db_query(
        "SELECT title FROM songs ORDER BY id", None, _flow="daily-song"))
    assert [r["title"] for r in json.loads(got)["rows"]] == ["Harbour lights", "Cedar and rain"]


def test_deleting_the_mission_takes_its_database(tmp_path):
    _c, store, _cp, tb = _world(tmp_path)
    _flow(store)
    asyncio.run(tb.mission_db_run("INSERT INTO songs(title) VALUES('one')", None, _flow="daily-song"))
    home = appdb.home_of_store(store)
    assert appdb.exists(home, flows.db_id("daily-song"))
    flows.delete(store, "daily-song")
    assert not appdb.exists(home, flows.db_id("daily-song"))


def test_the_two_tools_are_safe_and_placed():
    from agentos import policy
    assert {"mission_db_query", "mission_db_run"} <= set(tools_mod.SAFE_TOOLS)
    assert {"mission_db_query", "mission_db_run"} <= {t["name"] for t in tools_mod.TOOL_SCHEMAS}
    # paranoid mode asks for everything but reading, and a write to the mission's tables is a write
    assert "mission_db_run" not in policy.PARANOID_FREE
