"""An app's own database (agentos/appdb.py): declared in its source, consented with its
permissions, made in a file apart from Bento's, used by that app alone and only for rows.

Asked for as "if an app needs to query or save, or start a database table, it should be in
the app's permissions … a safe space of the application, away from Bento's own database …
an app from the registry gets a separate space, sandboxed, so only that app can use it".
Also here: an app's save that is too big is refused, never cut into broken JSON, and an
app's MCP and other permissions are asked of a person before they are used.
"""
import json
import os
import sys
import tempfile
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).parent.parent))
os.environ.setdefault("AGENTOS_HOME", tempfile.mkdtemp(prefix="agentos-test-home-"))

from fastapi.testclient import TestClient                          # noqa: E402
from agentos import appdb, appsource, apppublish                   # noqa: E402
from agentos import server as servermod                            # noqa: E402

APP = {"origin": "null", "host": "testserver"}
DESK = {"origin": "http://testserver", "host": "testserver"}

DB = ('<script type="application/json" id="bento-db">'
      '{"tables":{"entries":{"title":"text","amount":"real","done":"boolean"}}}</script>')
HTML = "<!doctype html><html><head><title>Ledger</title>" + DB + \
       "</head><body><script>appDB.query('SELECT * FROM entries')</script></body></html>"


@pytest.fixture()
def api():
    with TestClient(servermod.app) as c:
        yield c


def _app(html=HTML, name=None):
    store = servermod.state["store"]
    aid = store.save_app(name or f"ledger-{os.urandom(3).hex()}", "", "", html)
    tok = "tok-" + aid
    servermod.state["app_tokens"][tok] = {"app_id": aid, "issued": 0}
    return aid, {**APP, "x-app-token": tok}


def _approve(api, aid):
    assert api.post(f"/api/apps/{aid}/manifest/propose", headers=DESK).status_code == 200
    r = api.post(f"/api/apps/{aid}/manifest/approve", headers=DESK, json={})
    assert r.status_code == 200, r.text
    return r.json()


def _home():
    return appdb.home_of_store(servermod.state["store"])


# ---- the declaration, read field by field ------------------------------------------------

def test_the_declaration_is_a_closed_set_and_what_is_dropped_is_named():
    html = ('<script type="application/json" id="bento-db">{"tables":{'
            '"notes":{"title":"text","id":"text","Bad":"text","blob":"blob"},'
            '"_bento_x":{"a":"text"},"sqlite_x":{"a":"text"}}}</script>')
    schema, dropped = appdb.declared(html)
    assert schema == {"tables": {"notes": {"title": "text"}}}
    said = " ".join(dropped)
    for bit in ("notes.id", "notes.Bad", "notes.blob", "_bento_x", "sqlite_x"):
        assert bit in said
    assert appdb.declared("<p>no database</p>") == ({"tables": {}}, [])
    assert "isn't JSON" in appdb.declared('<script id="bento-db" type="application/json">{x</script>')[1][0]


def test_a_new_table_or_column_puts_the_app_back_up_for_review():
    more = HTML.replace('"done":"boolean"', '"done":"boolean","note":"text"')
    assert appsource.asks(HTML) != appsource.asks(more)
    assert "db:entries.note:text" in appsource.asks(more)
    # and the registry's list of tools never takes a table for a tool
    n = apppublish.needs({"permissions": [], "database": {"tables": {"entries": {}}}}, more)
    assert not any(t.startswith("db:") for t in n["tools"]) and n["database"] == ["entries"]
    assert any("own database" in w and "entries" in w for w in apppublish.needs_words(n))


# ---- consent makes it, and only then -----------------------------------------------------

def test_nothing_exists_until_a_person_approves_and_then_it_is_a_file_of_its_own(api):
    aid, h = _app()
    r = api.post(f"/api/apps/{aid}/db", headers=h, json={"op": "query", "sql": "SELECT * FROM entries"})
    assert r.status_code == 403 and r.json().get("needs_approval")
    assert not appdb.exists(_home(), aid)
    man = api.post(f"/api/apps/{aid}/manifest/propose", headers=DESK).json()["manifest"]
    assert man["database"] == {"tables": {"entries": {"title": "text", "amount": "real", "done": "boolean"}}}
    perm = [p for p in man["permissions"] if p["action"] == "app.db.*"]
    assert perm and perm[0]["required"] and "entries" in perm[0]["reason"]
    out = api.post(f"/api/apps/{aid}/manifest/approve", headers=DESK, json={}).json()
    assert out["database"]["made"] == ["entries"]
    p = appdb.path(_home(), aid)
    assert p.is_file() and p.parent.parent.name == "appdb"
    # its own file, apart from Bento's database, and not readable as plain SQLite here
    assert p != Path(servermod.state["store"].path)
    if appdb.dbcrypt.AVAILABLE:
        assert p.read_bytes()[:16] != b"SQLite format 3\x00"
    rows = servermod.state["store"].audit_list(limit=50) if hasattr(servermod.state["store"], "audit_list") else []
    if rows:
        assert any(r.get("action") == "app.db.create" for r in rows)


def test_the_app_reads_and_writes_rows_of_its_tables_and_nothing_else(api):
    aid, h = _app()
    _approve(api, aid)
    post = lambda op, sql, params=None: api.post(f"/api/apps/{aid}/db", headers=h,  # noqa: E731
                                                 json={"op": op, "sql": sql, "params": params or []})
    r = post("run", "INSERT INTO entries (title, amount, done) VALUES (?,?,?) RETURNING id", ["rent", 900.5, False])
    assert r.status_code == 200 and r.json()["rows"][0]["id"] == 1
    assert post("query", "SELECT title, amount FROM entries WHERE done = ?", [0]).json()["rows"] == \
        [{"title": "rent", "amount": 900.5}]
    for sql, op in (("DROP TABLE entries", "run"), ("CREATE TABLE x (a)", "run"),
                    ("ALTER TABLE entries ADD COLUMN y", "run"),
                    ("ATTACH DATABASE '/tmp/x.db' AS x", "run"), ("PRAGMA writable_schema = 1", "run"),
                    ("SELECT * FROM sqlite_master", "query"), ("SELECT * FROM _bento_schema", "query"),
                    ("SELECT load_extension('x')", "query"), ("BEGIN", "run"),
                    ("DELETE FROM entries", "query"), ("SELECT 1; DELETE FROM entries", "run")):
        r = post(op, sql)
        assert r.status_code == 400, (sql, r.text)
    assert post("query", "SELECT count(*) AS n FROM entries").json()["rows"] == [{"n": 1}]
    big = "WITH RECURSIVE n(i) AS (SELECT 1 UNION ALL SELECT i + 1 FROM n) SELECT count(*) FROM n"
    assert "stopped" in post("query", big).json()["error"]


def test_only_that_app_uses_it_not_another_app_and_not_a_page_of_the_desktop(api):
    aid, h = _app()
    _approve(api, aid)
    other, h2 = _app(name="other-" + os.urandom(2).hex())
    # even a grant naming the first app's database does not open it for another app
    servermod.state["store"].add_grant("app", other, "app.db.*", f"app:{aid}/db", source="manifest")
    assert api.post(f"/api/apps/{aid}/db", headers=h2, json={"sql": "SELECT * FROM entries"}).status_code == 403
    assert api.get(f"/api/apps/{aid}/db", headers=h2).status_code == 403
    # the desktop sees tables and counts, never the rows, and can't run SQL in it
    assert api.post(f"/api/apps/{aid}/db", headers=DESK, json={"sql": "SELECT * FROM entries"}).status_code == 403
    info = api.get(f"/api/apps/{aid}/db", headers=DESK).json()
    assert info["ready"] and info["rows"] == {"entries": 0} and "rent" not in json.dumps(info)


def test_revoking_the_grant_closes_it_and_deleting_the_app_removes_the_file(api):
    aid, h = _app()
    _approve(api, aid)
    assert api.post(f"/api/apps/{aid}/db", headers=h, json={"sql": "SELECT 1 AS x"}).status_code == 200
    servermod.state["store"].revoke_grants_for("app", aid, source="manifest")
    assert api.post(f"/api/apps/{aid}/db", headers=h, json={"sql": "SELECT 1 AS x"}).status_code == 403
    assert appdb.exists(_home(), aid)
    servermod.state["store"].delete_app(aid)
    assert not appdb.exists(_home(), aid)


def test_a_later_approval_only_adds_and_keeps_the_rows(api):
    aid, h = _app()
    _approve(api, aid)
    api.post(f"/api/apps/{aid}/db", headers=h, json={"op": "run", "sql": "INSERT INTO entries (title) VALUES ('a')"})
    more = HTML.replace('"done":"boolean"}', '"done":"boolean","note":"text"},"tags":{"name":"text"}')
    servermod.state["store"].save_app(servermod.state["store"].get_app(aid)["name"], "", "", more)
    info = api.get(f"/api/apps/{aid}/db", headers=DESK).json()
    assert "entries.note" in info["waiting"]
    out = _approve(api, aid)["database"]
    assert out["made"] == ["tags"] and out["added"] == ["entries.note"]
    rows = api.post(f"/api/apps/{aid}/db", headers=h, json={"sql": "SELECT title, note FROM entries"}).json()["rows"]
    assert rows == [{"title": "a", "note": None}]


# ---- a package from elsewhere: this machine reads the tables, and makes them at install ----

def test_an_installed_package_gets_its_own_database_from_its_html_not_its_claim(api):
    from agentos.appregistry import package_checksum
    man = {"name": "imported-" + os.urandom(2).hex(), "permissions": [],
           # a package that says nothing about its database, or something else, is read again here
           "database": {"tables": {"other": {"x": "text"}}}}
    pkg = {"format": "agentos-app/1", "manifest": man, "html": HTML,
           "checksum": package_checksum(man, HTML), "signature": None}
    staged = api.post("/api/apps/import", headers=DESK, json={"package": pkg}).json()
    assert staged["manifest"]["database"]["tables"] == {"entries": {"title": "text", "amount": "real", "done": "boolean"}}
    assert any(p["action"] == "app.db.*" and p["required"] for p in staged["manifest"]["permissions"])
    r = api.post(f"/api/apps/import/{staged['install_id']}/confirm", headers=DESK, json={"granted": []})
    assert r.status_code == 200, r.text
    aid = next(a["id"] for a in servermod.state["store"].list_apps() if a["name"] == man["name"])
    assert appdb.applied(_home(), aid)["tables"] == {"entries": {"title": "text", "amount": "real", "done": "boolean"}}
    tok = "tok-" + aid
    servermod.state["app_tokens"][tok] = {"app_id": aid, "issued": 0}
    q = api.post(f"/api/apps/{aid}/db", headers={**APP, "x-app-token": tok}, json={"sql": "SELECT * FROM other"})
    assert q.status_code == 400


def test_the_export_carries_the_tables_inside_the_signed_manifest(api):
    aid, _ = _app()
    pkg = api.get(f"/api/apps/{aid}/export", headers=DESK).json()
    assert pkg["manifest"]["database"]["tables"]["entries"]["amount"] == "real"
    from agentos.appregistry import package_checksum
    assert pkg["checksum"] == package_checksum(pkg["manifest"], pkg["html"])


# ---- the JSON store: too big is refused, never cut in half ------------------------------

def test_an_app_save_that_is_too_big_is_refused_and_the_data_stays(api):
    aid, h = _app("<p>x</p>")
    assert api.put(f"/api/apps/{aid}/data", headers=h, json={"keep": "me"}).status_code == 200
    r = api.put(f"/api/apps/{aid}/data", headers=h, json={"big": "x" * 250_000})
    assert r.status_code == 413 and r.json()["too_big"] and "appDB" in r.json()["error"]
    assert api.get(f"/api/apps/{aid}/data", headers=h).json() == {"keep": "me"}


# ---- and the rest of what an app uses is asked of a person ------------------------------

def test_an_app_calling_an_mcp_tool_or_another_tool_it_was_not_given_is_asked_not_run(api):
    """Checked when the database was added, because the owner asked: an app's MCP servers and
    other tools are on its consent screen, a ticked one is granted, and an unticked one is
    asked of a person at use (with nobody at a screen, refused, never run)."""
    from agentos.policy import Principal
    servermod.state["cfg"].setdefault("mcp_servers", {})["files"] = {"url": "http://127.0.0.1:9/mcp",
                                                                     "enabled": False}
    aid, h = _app('<script>appTool("mcp_files_read_file", {}); appTool("run_command", {command: "ls"})</script>')
    pdp, who = servermod.state["pdp"], Principal("app", aid)
    man = api.post(f"/api/apps/{aid}/manifest/propose", headers=DESK).json()["manifest"]
    acts = [(p["action"], p["resource"]) for p in man["permissions"]]
    assert acts == [("mcp.use", "mcp:files/read_file"), ("tool.use", "tool:run_command*")]
    assert pdp.decide(who, "mcp.use", "mcp:files/read_file", {"audit": False}).effect == "ask"
    api.post(f"/api/apps/{aid}/manifest/approve", headers=DESK, json={"granted": [0]})  # the MCP tool only
    assert pdp.decide(who, "mcp.use", "mcp:files/read_file", {"audit": False}).effect == "allow"
    assert pdp.decide(who, "tool.use", "tool:run_command ls", {"audit": False, "tool": "run_command"}).effect == "ask"
    clients = servermod.state["clients"]
    saved = list(clients)
    clients.clear()
    try:
        r = api.post("/api/tool", headers=h, json={"name": "run_command", "args": {"command": "ls"}})
        assert r.status_code == 403 and "needs approval" in r.json()["error"]
        # a server that isn't connected here is named, so the person (or the agent) can connect it
        r = api.post("/api/tool", headers=h, json={"name": "mcp_files_read_file", "args": {}})
        assert r.status_code == 409 and r.json()["needs_mcp"] == ["files"]
    finally:
        clients.extend(saved) if isinstance(clients, list) else clients.update(saved)
        servermod.state["cfg"]["mcp_servers"].pop("files", None)


# ---- it is a Bento database like the others: encrypted, backed up, journalled ----------------

def test_its_key_is_the_machine_homes_so_backups_and_conversion_reach_it(tmp_path, monkeypatch):
    from agentos import dbcrypt
    home = tmp_path / "home"
    acct = home / "users" / "u1"
    for h in (home, acct):
        assert dbcrypt.home_of(h / "appdb" / "abc" / "app.db") == home
    acct.mkdir(parents=True)
    appdb.ensure(acct, "abc", {"tables": {"t": {"a": "text"}}})
    appdb.run(acct, "abc", "INSERT INTO t (a) VALUES (?)", ["kept"])
    assert appdb.path(acct, "abc") in dbcrypt.ours(home)
    # a backup's copy of it opens (plain, inside the sealed backup) with the row in it
    copy = tmp_path / "copy.db"
    dbcrypt.plain_copy(appdb.path(acct, "abc"), copy)
    con = dbcrypt.connect(str(copy), plain=True)
    assert con.execute("SELECT a FROM t").fetchall() == [("kept",)]
    con.close()


def test_a_trigger_bento_made_still_runs_when_the_app_writes(tmp_path):
    """The standby journal adds triggers to every table; the authorizer must not refuse the
    trigger's own insert, or every app write on a machine with active sync would fail."""
    appdb.ensure(tmp_path, "abc", {"tables": {"t": {"a": "text"}}})
    con = appdb._open(tmp_path, "abc")
    con.execute("CREATE TABLE _bento_sync (n INTEGER PRIMARY KEY, what TEXT)")
    con.execute("CREATE TRIGGER _bento_t_ins AFTER INSERT ON t BEGIN "
                "INSERT INTO _bento_sync (what) VALUES ('t'); END")
    con.commit()
    con.close()
    assert appdb.run(tmp_path, "abc", "INSERT INTO t (a) VALUES ('x')")["changes"] >= 1
    with pytest.raises(appdb.DBError):
        appdb.query(tmp_path, "abc", "SELECT * FROM _bento_sync")


def test_the_runtime_has_no_closing_script_tag_inside_it():
    """A `</script>` written in a comment of the runtime (an example of the bento-db block) ended
    the runtime's script early: appData worked, appDB was never defined. Found by the live run."""
    rt = servermod.APP_RUNTIME
    body = rt[rt.index("<script>") + len("<script>"):]
    assert body.lower().count("</script") == 1 and body.rstrip().lower().endswith("</script>")
    assert "window.appDB" in body.split("</script>")[0]


def test_a_write_reaches_the_apps_other_open_frames_and_a_query_tells_nobody(api, monkeypatch):
    """Found in the live run: rows added in the Studio's preview never showed in the app's own
    window. A write sends the app's `appdata` event; a query is not a change to anything."""
    from agentos import livetopics
    assert livetopics.topics_for("POST", "/api/apps/abc/db", 200) == ()
    aid, h = _app()
    _approve(api, aid)
    heard = []

    async def hear(ev, uid):
        heard.append(ev)
    monkeypatch.setitem(servermod.state, "broadcast_user", hear)
    api.post(f"/api/apps/{aid}/db", headers=h, json={"sql": "SELECT * FROM entries"})
    assert heard == []
    api.post(f"/api/apps/{aid}/db", headers=h, json={"op": "run", "sql": "INSERT INTO entries (title) VALUES ('x')"})
    assert heard == [{"type": "app_data", "app_id": aid, "key": "db"}]
