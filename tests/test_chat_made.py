"""What a chat turn made is kept with its answer, with a door to each thing and the approve step
where one waits.

Asked for as "when an application or a mission gets created in the chat, ask the user with a
click to approve the executor, as the app doesn't work; and the app link and the artifact link
should be in the final result". agentos/chatmade.py reads the turn's own records; the page is
10j-chatmade.js.
"""
import json
import os
import sys
import tempfile
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))
os.environ.setdefault("AGENTOS_HOME", tempfile.mkdtemp(prefix="agentos-test-home-"))

from agentos import chatmade, flows                         # noqa: E402
from agentos.memory import Store                             # noqa: E402

ROOT = Path(__file__).parent.parent
JS = (ROOT / "agentos/ui/src/js/10j-chatmade.js").read_text()
HTML = "<!doctype html><html><head><title>Tip</title></head><body><p>tip</p></body></html>"


def _setup(tmp_path):
    store = Store(tmp_path / "m.db")
    work = tmp_path / "work"
    work.mkdir()
    return store, work


def test_a_turn_lists_the_app_the_mission_and_the_file_it_made(tmp_path):
    store, work = _setup(tmp_path)
    t0 = time.time()
    # older work in the same chat is not this turn's
    old = store.save_app("Old one", "", "", HTML, conversation_id="c1")
    store.db.execute("UPDATE app_versions SET created_at=? WHERE app_id=?", (t0 - 600, old))
    aid = store.save_app("Tip calculator", "", "", HTML, conversation_id="c1")
    store.save_app("Somebody else's", "", "", HTML, conversation_id="c2")
    flows.save(store, {"name": "morning-news", "description": "News at 8", "mission": "Read the news.",
                       "roster": [], "permissions": {"own": {"tools": ["notify"]}}, "enabled": 0})
    store.audit_add("user", "", "gui", "flow.write", "flow:morning-news", "allow", conversation_id="c1")
    store.audit_add("user", "", "gui", "flow.write", "flow:never-saved", "allow", conversation_id="c1")
    store.audit_add("user", "", "gui", "flow.write", "flow:other", "deny", conversation_id="c1")
    deck = work / "deck.md"
    deck.write_text("# Deck")
    store.audit_add("user", "", "gui", "fs.write", f"fs:{deck}", "allow", conversation_id="c1")
    store.audit_add("user", "", "gui", "fs.write", "fs:/etc/passwd", "allow", conversation_id="c1")
    got = chatmade.made(store, "c1", t0, "", [work])
    assert [(x["kind"], x.get("name")) for x in got] == [
        ("app", "Tip calculator"), ("mission", "morning-news"), ("file", "deck.md")]
    assert got[0]["id"] == aid and got[0]["new"] is True
    # a file the reply names that changed in this turn counts too; one that did not, does not
    named = work / "report.csv"
    named.write_text("a,b")
    stale = work / "old.csv"
    stale.write_text("x")
    os.utime(stale, (t0 - 900, t0 - 900))
    got = chatmade.made(store, "c1", t0, "Saved `report.csv` next to `old.csv`.", [work])
    assert [x["name"] for x in got if x["kind"] == "file"] == ["deck.md", "report.csv"]
    assert chatmade.made(store, "", t0) == []
    # the same app asked for again saves no version; the ledger's create_app call still names it
    t1 = time.time()
    store.audit_add("user", "", "gui", "tool.use",
                    'tool:create_app {"name": "Tip calculator", "html": "<!doctype html>', "allow",
                    conversation_id="c3")
    again = chatmade.made(store, "c3", t1, "", [work])
    assert [(x["kind"], x["id"], x["new"]) for x in again] == [("app", aid, False)]


def test_how_each_stands_is_read_again_and_only_from_ids(tmp_path):
    store, work = _setup(tmp_path)
    aid = store.save_app("Tip calculator", "", "", HTML, conversation_id="c1")
    man = {"permissions": [{"action": "app.call", "resource": "tool:llm_generate", "reason": "AI tips"}]}
    store.set_app_manifest(aid, json.dumps(man), "proposed")
    flows.save(store, {"name": "morning-news", "description": "News at 8", "mission": "Read the news.",
                       "roster": [], "permissions": {"own": {"tools": ["notify"]}}, "enabled": 0})
    deck = work / "deck.md"
    deck.write_text("# Deck")
    items = [{"kind": "app", "id": aid, "name": "anything the page says"},
             {"kind": "mission", "name": "morning-news"},
             {"kind": "file", "path": str(deck)},
             {"kind": "file", "path": "/etc/passwd"},
             {"kind": "grant", "id": "x"}]
    st = chatmade.state(store, items, [work], app_manifest=lambda a: json.loads(a.get("manifest") or "{}"))
    assert st[0]["name"] == "Tip calculator" and st[0]["waiting"] and st[0]["asks"] == 1
    assert st[1]["waiting"] and st[1]["enabled"] is False and st[1]["title"] == "News at 8"
    assert st[2]["name"] == "deck.md" and st[2]["size"] == 6
    assert st[3].get("gone"), "a path outside this person's folders is never described"
    assert len(st) == 4, "an unknown kind is dropped"
    # approved and switched on: nothing waits any more
    store.set_app_manifest(aid, json.dumps(man), "approved")
    store.db.execute("UPDATE flows SET enabled=1 WHERE name='morning-news'")
    st = chatmade.state(store, items[:2], [work], app_manifest=lambda a: json.loads(a.get("manifest") or "{}"))
    assert not st[0]["waiting"] and not st[1]["waiting"]
    assert "switched off" not in chatmade.words(st)


def test_the_answer_keeps_it_and_the_page_draws_it():
    srv = (ROOT / "agentos/server.py").read_text()
    assert '**({"made": made_items} if made_items else {})' in srv
    assert '"type": "made", "items": made_items' in srv
    assert '@app.post("/api/chat/made")' in srv
    ws = (ROOT / "agentos/ui/src/js/09-websocket.js").read_text()
    assert "case 'made':" in ws and "madeLive(ev,_cid,_cur)" in ws
    assert "madeRestore()" in (ROOT / "agentos/ui/src/js/10-chat.js").read_text()
    # approving is the consent screen everyone else uses, and switching on is Missions' own
    assert "showConsent(r.manifest" in JS and "/manifest/approve" in JS and "enableFlow(it.name,true)" in JS
    assert "openApp('ua_'+it.id)" in JS and "jobStudio(it.name)" in JS and "fileOpen(it.path,it.ext)" in JS
    assert "innerHTML" not in JS, "drawn with text nodes"


def test_what_was_made_comes_right_under_the_answer():
    """An invoice was there, below the time, Copy, Try again and the X-ray, and off the bottom of the window."""
    from pathlib import Path
    js = Path(__file__).resolve().parents[1] / "agentos/ui/src/js"
    made = (js / "10j-chatmade.js").read_text()
    assert "e.matches('.mused,.mbar,.xray-btn')" in made and "msgEl.insertBefore(row,after)" in made and "stickDown(chatEl)" in made
    assert "xrayPut(" in (js / "24v-blueprint.js").read_text(), "the X-ray stands in the row with Copy"


def test_a_chat_is_named_with_whole_words():
    from agentos.chattabs import title
    t = title("Invoice Paper & Co for 3 days of design at 12,000 rupees a day, plus 18% GST. I'm Asha Rao Design.")
    assert t == "Invoice Paper & Co for 3 days of design at 12,000 rupees a…"
    assert title("something that tracks what I spend") == "Something that tracks what I spend"
    assert title("iPhone or Pixel?") == "iPhone or Pixel?" and title("") == ""
