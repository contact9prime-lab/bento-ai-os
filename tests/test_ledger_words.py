"""The ledger in words. Asked as "grant.write app something, what is the name of the app? what is via
unknown? what chat invoked it and when was it given, what was the context"."""
from pathlib import Path

from agentos import ledgerwords
from agentos.memory import Store


def test_ids_become_names_and_a_row_knows_its_chat_and_question(tmp_path):
    st = Store(tmp_path / "a.db")
    aid = st.save_app("Tea prices", "", "", "<html></html>")
    cid = st.create_conversation("Prices this week")
    st.add_message(cid, "user", "  check the tea prices\nand tell me ")
    rows = [{"principal_kind": "app", "principal_id": aid, "surface": "", "resource": f"app:{aid} tool.use tool:fetch_url",
             "reason": "", "conversation_id": cid, "ts": 9e12, "action": "tool.use"},
            {"principal_kind": "system", "principal_id": "card", "surface": "gui", "action": "grant.write",
             "resource": "subagent:analyst tool.use tool:x", "detail": f"source=card ref=conv:{cid}", "ts": 9e12},
            {"principal_kind": "user", "principal_id": "", "surface": "telegram", "action": "tool.use", "ts": 1}]
    ledgerwords.annotate(st, rows)
    a, b, c = (r["said"] for r in rows)
    assert a["who"] == "Tea prices (app)" and a["where"] == "Bento itself"
    assert "app:Tea prices" in a["resource"]
    assert a["chat"]["title"] == "Prices this week" and a["chat"]["asked"].startswith("check the tea prices")
    assert b["who"] == "an approval card" and b["for"] == "one chat only" and b["chat"]["id"] == cid
    assert c["who"] == "you" and c["where"] == "Telegram" and "chat" not in c


def test_the_page_draws_the_words_and_never_says_via_unknown():
    js = (Path(__file__).resolve().parents[1] / "agentos/ui/src/js/19a-audit.js").read_text()
    assert "via ${esc(a.surface||'unknown')}" not in js
    assert "sd.who" in js and "function audChat" in js and "chat.title" in js and "chat.asked" in js
    src = (Path(__file__).resolve().parents[1] / "agentos/server.py").read_text()
    assert "ledgerwords.annotate(state[\"store\"], rows)" in src
