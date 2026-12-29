"""A goal or a mission can tell its news in a chat of its own (agentos/goalnews.py, `places`).

Asked for as "for different goals we should be able to assign different groups on the channels to avoid flooding
the place". Before, everything a person's goals and missions said went to their one chat on each channel."""
import json
import re
from pathlib import Path

import pytest

from agentos import goalnews as gn, goals, pursuit as pm
from agentos.tools import TOOL_SCHEMAS
from tests.test_goalnews import CHAT, goal, mission, world  # noqa: F401

SRC = Path(__file__).resolve().parents[1] / "agentos"
GROUP, OTHER, PERSON = "-100200300", "-100200301", "4915550001"
CHATS = {CHAT: {"kind": "you", "name": "Your Telegram", "ready": True},
         GROUP: {"kind": "group", "name": "Pottery", "ready": True},
         OTHER: {"kind": "group", "name": "Running", "ready": True},
         PERSON: {"kind": "person", "name": "Dana", "ready": True}}


def due(w, ch="telegram", chats=CHATS, **kw):
    return gn.due(w.cfg, w.store, ch, CHAT, w.clock["t"], chats=chats, **kw)


def place(w, ref, chat, title="", ch="telegram", name=""):
    return gn.change(w.cfg, {"ref": ref, "title": title, "channel": ch, "chat": chat, "name": name or (CHATS.get(chat) or {}).get("name", "")})


def ask(w, p, title="A second class?", choices=("Yes, on Mondays", "No")):
    pm.add_ask(w.store, p["id"], "question", title, args=json.dumps({"choices": list(choices)}))


def test_a_goals_news_goes_to_its_own_chat_and_the_rest_to_yours(world):
    a, b = mission(world, "Fill the class"), mission(world, "Find a second room")
    said = place(world, "mission:" + a["flow"], GROUP, "Fill the class")
    assert "“Pottery”" in said and "Telegram" in said and gn.PLACE_WORDS in said
    ask(world, a)
    ask(world, b, "Which street?", ("North", "South"))
    got = {m["to"]: m for m in due(world)}
    assert set(got) == {GROUP, CHAT} and "Fill the class" in got[GROUP]["text"] and "Find a second room" in got[CHAT]["text"]
    assert not got[GROUP]["own"] and got[CHAT]["own"]
    assert due(world) == [], "each is told once, wherever it went"
    assert {r["chat"] for r in world.store.db.execute("SELECT chat FROM phone_news WHERE how='sent'")} == {GROUP, CHAT}


def test_a_mission_follows_its_goal_unless_it_has_a_chat_of_its_own(world):
    g = goal(world)
    p = mission(world)
    world.store.db.execute("UPDATE pursuits SET goal_id=? WHERE id=?", (g["id"], p["id"]))
    world.store.db.commit()
    place(world, "goal:" + g["id"], GROUP, g["title"])
    ask(world, p)
    m, = due(world)
    assert m["to"] == GROUP, "what a goal's mission asks is the goal's news"
    place(world, "mission:" + p["flow"], OTHER, "Fill the class")
    world.clock["t"] += 60
    ask(world, p, "And a third?")
    m, = due(world)
    assert m["to"] == OTHER, "the closest wins: a mission's own chat before its goal's"
    c = gn.conf(world.cfg)
    assert gn.place_of(c, ["mission:" + p["flow"], "goal:" + g["id"]], "telegram")["chat"] == OTHER
    assert gn.place_of(c, ["goal:" + g["id"]], "whatsapp") is None, "a chat is one channel's"


def test_the_mornings_steps_are_one_message_in_each_chat(world):
    a, b, c = goal(world, "Run a 5k race"), goal(world, "Learn the piano"), goal(world, "Read twelve books")
    place(world, "goal:" + a["id"], GROUP, a["title"])
    goals.file_due(world.store, world.clock["t"])
    got = {m["to"]: m["text"] for m in due(world)}
    assert set(got) == {GROUP, CHAT}
    assert "Run a 5k race" in got[GROUP] and "Learn the piano" not in got[GROUP]
    assert "Learn the piano" in got[CHAT] and "Read twelve books" in got[CHAT] and "Run a 5k race" not in got[CHAT]


def test_only_the_owner_answers_in_a_chat_other_people_read(world):
    p = mission(world)
    place(world, "mission:" + p["flow"], GROUP, "Fill the class")
    ask(world, p)
    m, = due(world)
    assert gn.ONLY_OWNER in m["text"] and "your own words" not in m["text"]
    assert m["rows"] and m["rows"][0][0]["callback_data"].startswith("br:"), "in a Telegram group the buttons stay: they are the owner's"
    # WhatsApp, and a person's private chat on Telegram: no number and no button means anything there
    place(world, "mission:" + p["flow"], PERSON, "Fill the class", ch="whatsapp")
    m, = due(world, "whatsapp", {PERSON: CHATS[PERSON], CHAT: CHATS[CHAT]})
    assert m["to"] == PERSON and m["opts"] == [] and "Reply with a number" not in m["text"] and gn.ONLY_OWNER in m["text"]
    assert gn.by_number(world.store, "whatsapp", PERSON, "1", world.clock["t"]) is None, "a typed 1 in somebody else's chat is not a yes"
    assert gn.last_asked(world.store, "whatsapp", PERSON) == 0
    place(world, "mission:" + p["flow"], PERSON, "Fill the class")
    world.clock["t"] += 60
    ask(world, p, "And a third?")
    m, = due(world)
    assert m["to"] == PERSON and m["rows"] == [], "the owner isn't in that chat, so a button there would be dead"


def test_a_chat_that_is_gone_or_cannot_be_written_to_falls_back_to_your_own(world):
    p = mission(world)
    place(world, "mission:" + p["flow"], GROUP, "Fill the class")
    ask(world, p)
    for chats in (None, {}, {CHAT: CHATS[CHAT]}, {**CHATS, GROUP: {**CHATS[GROUP], "ready": False}}):
        w2 = [m["to"] for m in gn.due(world.cfg, world.store, "telegram", CHAT, world.clock["t"], chats=chats)]
        assert w2 in ([CHAT], []), f"never to a chat the account can't use: {chats}"
        world.store.db.execute("DELETE FROM phone_news WHERE ident<>'since'")
        world.store.db.commit()
    m, = due(world)
    assert m["to"] == GROUP and gn.conf(world.cfg)["places"], "the choice is kept, and used again when the chat is back"


def test_a_busy_goal_in_its_group_does_not_use_up_your_own_chats_hour(world):
    loud, quiet = mission(world, "Fill the class"), mission(world, "Find a second room")
    place(world, "mission:" + loud["flow"], GROUP, "Fill the class")
    sent = 0
    for n in range(gn.HOUR_MAX + 4):
        ask(world, loud, f"Question {n}?")
        sent += len(due(world))
        world.clock["t"] += 20
    assert sent == gn.HOUR_MAX, "a chat's own hour holds"
    ask(world, quiet, "Which street?")
    m, = due(world)
    assert m["to"] == CHAT, "and the person's own chat still hears its own"


def test_the_setting_is_read_field_by_field_and_changed_only_by_a_person(world):
    p = mission(world)
    ref = "mission:" + p["flow"]
    for bad in ({"ref": "nothing:x", "channel": "telegram", "chat": GROUP}, {"ref": ref, "channel": "signal", "chat": GROUP},
                {"ref": ref, "channel": "telegram", "chat": "the group; DROP"}, {"ref": "mission:", "channel": "telegram", "chat": GROUP}):
        with pytest.raises(ValueError):
            gn.change(world.cfg, bad)
    world.cfg["phone_news"] = {"places": [{"ref": ref, "channel": "telegram", "chat": GROUP, "name": "Pottery\x1b[2J" + "x" * 200}, {"ref": ref, "channel": "telegram", "chat": OTHER},
                                          {"ref": ref, "channel": "fax", "chat": GROUP}, {"ref": ref, "channel": "whatsapp", "chat": "abc"}, "junk"]}
    got = gn.conf(world.cfg)["places"]
    assert len(got) == 1 and got[0]["chat"] == GROUP and len(got[0]["name"]) <= 80, "one chat for one thing on one channel, the rest dropped"
    assert "your own Telegram chat again" in place(world, ref, "", "Fill the class") and gn.conf(world.cfg)["places"] == []
    for tool in TOOL_SCHEMAS:
        fn = tool.get("function") or tool
        assert "phone_news" not in json.dumps(fn) and "places" not in set((fn.get("parameters") or {}).get("properties") or {}), fn.get("name")
    from agentos.tools import CONFIG_SAFE_KEYS
    assert "phone_news" not in CONFIG_SAFE_KEYS, "no agent moves where a goal talks"


def test_here_is_said_in_the_chat_it_is_about(world):
    p = mission(world)
    assert gn.here(world.cfg, world.store, "what is here", "telegram", GROUP) is None
    said, patch = gn.here(world.cfg, world.store, "/here", "telegram", GROUP, "Pottery")
    assert not patch and "Nothing has this chat" in said
    said, patch = gn.here(world.cfg, world.store, "/here@bento_bot fill the class", "telegram", GROUP, "Pottery")
    refs = ["mission:" + p["flow"], "goal:" + p["goal_id"]]
    assert patch["chat"] == GROUP and patch["ref"] == refs[1], "a goal and its own mission of the same name are one thing: the goal"
    assert "“Pottery”" in said and gn.place_of(gn.conf(world.cfg), refs, "telegram")["name"] == "Pottery"
    said, patch = gn.here(world.cfg, world.store, "/here", "telegram", GROUP)
    assert "“Fill the class”" in said and not patch
    assert "In a chat of their own" in gn.words(world.cfg) and "Pottery" in gn.words(world.cfg)
    said, patch = gn.here(world.cfg, world.store, "/here not fill the class", "telegram", GROUP)
    assert patch["chat"] == "" and "your own Telegram chat again" in said and not gn.conf(world.cfg)["places"]
    said, patch = gn.here(world.cfg, world.store, "/here the moon", "telegram", GROUP)
    assert not patch and "can’t tell" in said
    place(world, "goal:" + p["goal_id"], GROUP, "Fill the class")
    said, patch = gn.here(world.cfg, world.store, "/here fill the class", "telegram", CHAT, own=True)
    assert patch["chat"] == "" and not gn.conf(world.cfg)["places"], "said in their own chat, it comes back to them"


def test_the_chats_a_terminal_offers_are_the_accounts_own(world):
    world.cfg["telegram"] = {"owner_chat_id": 777, "groups": True}
    for cid, title, typ, ok in ((777, "Me", "private", 1), (-100200300, "Pottery", "supergroup", 1), (-5, "Strangers", "group", 0), (42, "Dana", "private", 1)):
        world.store.tg_upsert_chat(cid, title, "", typ)
        world.store.tg_set_allowed(cid, ok, "test")
    got = {c["chat"]: c for c in gn.chats_known(world.cfg, world.store)}
    assert set(got) == {"-100200300", "42"} and got["-100200300"]["kind"] == "group" and got["42"]["kind"] == "person"
    world.cfg["telegram"]["groups"] = False
    assert set(c["chat"] for c in gn.chats_known(world.cfg, world.store)) == {"42"}, "group chats switched off: no group is offered"


def test_the_bridges_and_the_server_keep_it_the_owners():
    tg, wa, srv, turn = ((SRC / f).read_text() for f in ("telegram.py", "whatsapp.py", "server.py", "phoneturn.py"))
    here = tg[tg.index('== "/here"'):tg.index("telegram_admin.is_command(text) and await self._console.handle")]
    assert 'frm.get("id") != owner' in here and here.index('frm.get("id") != owner') < here.index("goalnews.here("), "who says it decides, before anything is read"
    assert re.search(r"mine=ctype == \"private\" and chat_id == .*or frm\.get\(\"id\"\) ==", tg), "only the owner's words answer what a goal said in a group"
    assert "mine=wa_id == (self._c().get(\"owner_wa_id\")" in wa
    assert "_news.heard(store, cid, surface) if mine else \"\"" in turn
    cb = tg[tg.index("async def _handle_callback"):]
    gate = cb[cb.index('if cq.get("from", {}).get("id") != (self._t().get("owner_chat_id") or 0):'):]
    assert gate.index("return") < gate.index("data = cq.get"), "somebody else's tap on a goal's button changes nothing"
    put = srv[srv.index("async def api_phone_news_set"):srv.index("@app.put(\"/api/channels/{channel_id}\")")]
    assert "_news_chats().get(ch)" in put and 'got["kind"] == "you"' in put and 'patch["name"] = got["name"]' in put, "the chat and its name are looked up, never taken from the page"
    assert '"chat" in patch and theirs' in put, "an admin can't move where somebody else's goal talks"
    send = srv[srv.index("async def _news_phones"):srv.index("async def _pursuit_turn")]
    assert "chats=_news_chats()[ch[\"id\"]]" in send and 'm.get("to") or ch["to"]' in send
