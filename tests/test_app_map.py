"""App Studio's Map: everything an app reaches, asked for, granted, and done (agentos/appmap.py).

Asked for as "in the app builder can I see the complete map of what are the things it calls".
The map reads the records that exist (the source, the app's grants, its ledger rows, its
schedules, the chats that built it) and decides nothing.
"""
import os
import sys
import tempfile
import time
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).parent.parent))
os.environ.setdefault("AGENTOS_HOME", tempfile.mkdtemp(prefix="agentos-test-home-"))

from agentos import appmap                                          # noqa: E402
from agentos.memory import Store                                    # noqa: E402

UI = Path(__file__).parent.parent / "agentos" / "ui" / "src"

HTML = """<!doctype html><html><head><title>Prices</title>
<script type="application/json" id="bento-db">{"tables":{"quotes":{"symbol":"text","price":"real"}}}</script>
</head><body><script>
appTool('fetch_url',{url:'https://example.com'});
appTool('remember',{text:'x'});
appTool('mcp_kite_get_quotes',{});
appLLM('summarise these');
appData.set('last',{a:1});
appDB.query('SELECT * FROM quotes');
appServe('price', 'the price of a symbol', async a=>1);
</script></body></html>"""


@pytest.fixture()
def store(tmp_path):
    s = Store(str(tmp_path / "a.db"))
    yield s


def _app(store):
    cid = store.create_conversation("build a price tracker", origin="telegram")
    aid = store.save_app("Prices", "▲", "", HTML, note="built", conversation_id=cid)
    return aid, cid


def _group(m, gid):
    return next((g for g in m["groups"] if g["id"] == gid), None)


def _item(m, iid):
    return next((i for g in m["groups"] for i in g["items"] if i["id"] == iid), None)


def test_the_map_names_everything_the_source_reaches(store):
    aid, _ = _app(store)
    m = appmap.gather(store, aid, {"mcp_servers": {}})
    ids = {g["id"] for g in m["groups"]}
    assert {"tools", "ai", "mcp", "store", "serves", "made"} <= ids
    assert _item(m, "tool:fetch_url")["state"] == "allowed"          # a free door for apps
    assert _item(m, "tool:remember")["state"] == "not granted"
    kite = _item(m, "mcp:kite")
    assert kite and kite["connected"] is False and "not connected" in kite["why"]
    assert _item(m, "ai")["label"] == "The AI model"
    assert _item(m, "db:quotes")["state"] == "not made yet"          # made only on consent
    assert _item(m, "svc:price")["why"] == "the price of a symbol"
    assert m["counts"]["not_granted"] >= 2


def test_a_grant_and_a_deny_are_what_the_map_says(store):
    aid, _ = _app(store)
    store.add_grant("app", aid, "memory.write", "*", "allow")
    store.add_grant("app", aid, "tool.use", "tool:llm_generate*", "deny")
    m = appmap.gather(store, aid, {})
    assert _item(m, "tool:remember")["state"] == "allowed"
    assert _item(m, "ai")["state"] == "blocked"


def test_the_ledger_counts_what_it_did_and_keeps_what_the_source_dropped(store):
    aid, _ = _app(store)
    for _ in range(3):
        store.audit_add("app", aid, "gui", "net.fetch", "net:https://example.com", "allow")
    store.audit_add("app", aid, "gui", "memory.write", "memory:user", "deny")
    store.audit_add("app", aid, "gui", "fs.write", "fs:/tmp/x", "deny")        # not in the source now
    store.audit_add("app", "someone-else", "gui", "net.fetch", "net:x", "allow")
    m = appmap.gather(store, aid, {})
    fetch = _item(m, "tool:fetch_url")
    assert fetch["used"] == 3 and fetch["last"] > 0
    assert _item(m, "tool:remember")["refused"] == 1
    seen = _group(m, "seen")
    assert seen and any(i["label"].startswith("fs.write") and i["state"] == "blocked" for i in seen["items"])
    assert m["counts"]["used"] == 3


def test_old_ledger_rows_are_left_out(store):
    aid, _ = _app(store)
    rid = store.audit_add("app", aid, "gui", "net.fetch", "net:https://example.com", "allow")
    m = appmap.gather(store, aid, {}, now=time.time() + (appmap.DAYS + 1) * 86400)
    assert _item(m, "tool:fetch_url")["used"] == 0 and rid


def test_a_schedule_for_the_app_is_on_the_map_with_where_it_tells_you(store):
    aid, _ = _app(store)
    store.add_task("check prices; if a drop, telegram_send me", "interval", 600, None, time.time() + 600,
                   app_id=aid)
    store.add_task("something else", "interval", 600, None, time.time() + 600)
    m = appmap.gather(store, aid, {})
    s = _group(m, "sched")
    assert s and len(s["items"]) == 1
    assert "Telegram" in s["items"][0]["why"]


def test_the_chat_that_built_it_is_named_by_where_it_was(store):
    aid, cid = _app(store)
    made = _group(appmap.gather(store, aid, {}), "made")
    assert made and made["items"][0]["conversation_id"] == cid
    assert made["items"][0]["state"] == "Telegram"


def test_an_app_that_reaches_nothing_says_so(store):
    aid = store.save_app("Plain", "", "", "<!doctype html><html><body>hi</body></html>")
    m = appmap.gather(store, aid, {})
    assert m["groups"] == []
    assert "calls nothing outside itself" in appmap.text(m)
    assert appmap.gather(store, "nope", {}) is None


def test_the_terminal_map_lists_every_item(store):
    aid, _ = _app(store)
    out = appmap.text(appmap.gather(store, aid, {}))
    for word in ("Bento tools", "fetch_url", "Connected services", "kite", "table quotes", "Built in"):
        assert word in out


def test_the_studio_has_a_map_tab_drawn_by_the_shared_map():
    js = (UI / "js" / "26e-studio-map.js").read_text()
    studio = (UI / "js" / "26-studio.js").read_text()
    assert "zmMount(" in js and "/api/apps/'+aid+'/map" in js
    assert "studioTab('map')" in studio and "studioMap()" in studio


def test_the_route_answers_for_the_account(tmp_path):
    from fastapi.testclient import TestClient
    from agentos import server as servermod
    with TestClient(servermod.app) as c:
        s = servermod.state["store"]
        aid = s.save_app("Map route test", "", "", HTML)
        r = c.get(f"/api/apps/{aid}/map", headers={"host": "testserver"})
        assert r.status_code == 200 and r.json()["app"]["id"] == aid
        assert c.get("/api/apps/nope/map").status_code == 404
        s.delete_app(aid)
