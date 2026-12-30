"""/goals, /missions and /projects in every chat, and the room a mission is worked in (slash.py, workroom.py)."""
import asyncio
import re
import time
from pathlib import Path
from types import SimpleNamespace

import pytest

from agentos import bigscene, goalnews, goals as gm, pursuit as pm, pursuitgrow as grow, slash, workroom
from agentos.memory import Store

UI = Path(slash.__file__).parent / "ui"


@pytest.fixture
def box(tmp_path):
    store, cfg = Store(tmp_path / "agentos.db"), {"workspace": str(tmp_path / "w")}
    (tmp_path / "w").mkdir()
    gm.ensure(store)
    pm.ensure(store)
    store.save_subagent({"name": "ivy", "soul": "You fill classes.", "tools": ["recall"]})
    ctx = SimpleNamespace(cfg=cfg, store=store, toolbox=SimpleNamespace(store=store, cfg=cfg, fabric=None), said=[])
    return ctx


def mission(ctx, **more):
    d = {"title": "Fill the Tuesday class", "target": "40 students", "measure": "Names on the list", "unit": "students", "from_n": 19, "to_n": 40, "company": "none", "people": ["ivy"], **more}
    return pm.create(ctx.cfg, ctx.store, d)


def go(ctx, text, where="telegram"):
    return asyncio.run(slash.run(ctx, text, where))


def test_only_these_words_are_commands():
    assert slash.parse("/goals@my_bot 2 did") == ("goals", "2 did") and slash.parse("/Project") == ("projects", "")
    assert slash.parse("/goalsetting") is None and slash.parse("goals") is None and slash.parse("/new thing") is None


def test_nothing_yet_says_how_to_start(box):
    for c, word in (("/goals", "/goals new"), ("/missions", "/missions new")):
        r = go(box, c)
        assert word in r["text"] and not r["buttons"]
    r = go(box, "/goals new run 10 km by June")
    assert r["say"] == "Set this up as a goal of mine: run 10 km by June" and not r["text"]
    assert "Write it after" in go(box, "/missions new")["text"]


def test_a_goal_is_listed_opened_and_its_step_done(box):
    day = gm.today(time.time())
    gid = gm.create(box.cfg, box.store, "Run 10 km", due="2027-06-01", plan=[{"title": "Buy shoes", "due": day, "who": "me"}, {"title": "Run 2 km", "due": day, "who": "me"}])["goal"]["id"]
    r = go(box, "/goals")
    assert "1. **Run 10 km**" in r["text"] and r["buttons"][0]["cmd"] == f"/goals #{gid}"
    for said in ("/goals 1", f"/goals #{gid}", "/goals run 10", "/goal Run 10 km"):
        one = go(box, said)
        assert "Buy shoes" in one["text"], said
    done = go(box, r["buttons"][0]["cmd"] + " did")
    assert "✓ Done: Buy shoes" in done["text"] and "Run 2 km" in done["text"]
    assert "paused" in go(box, "/goals 1 pause")["text"]
    assert go(box, "/goals 1 how do I warm up?")["say"].endswith("how do I warm up?")
    assert "no goal like" in go(box, "/goals 9")["text"]


def test_a_goal_bento_works_on_is_paused_and_shown_and_an_old_button_still_works(box):
    p = mission(box)
    ref = f"/goals #{p['goal_id']}"
    assert "Fill the Tuesday class" in go(box, "/goals")["text"]
    assert go(box, ref + " pause")["buttons"][0]["cmd"] == ref + " resume"
    assert pm.get(box.store, p["id"])["state"] == "paused"
    go(box, f"/missions #{p['id']} resume")                                     # a message from before the thinking moved
    assert pm.get(box.store, p["id"])["state"] == "active"
    assert go(box, ref + " No ads please")["say"].endswith("No ads please"), "words about a goal are the agent's to hear: it may change the goal"
    assert go(box, ref + " show")["picture"] == {"kind": "mission", "id": p["id"]}


def test_a_goals_mission_is_seen_told_and_stopped(box):
    p = mission(box)
    s = pm.order(box.store, p, "Ask five members why they came", "Write to five and count what they say.", "Nobody knows yet", now=time.time())
    r = go(box, "/missions")
    assert "Ask five members" in r["text"] and "For “Fill the Tuesday class”" in r["text"]
    assert "Its missions" in go(box, f"/goals #{p['goal_id']}")["text"]
    ref = f"/missions #{s['id']}"
    one = go(box, ref)
    assert "Write to five and count" in one["text"] and [b["cmd"] for b in one["buttons"]] == [f"/goals #{p['goal_id']}", ref + " stop"]
    assert "Told its goal" in go(box, ref + " Not on Sundays")["text"]
    assert any("Not on Sundays" in str(m) for m in pm.log(box.store, p["id"], 9))
    assert "Stopped" in go(box, ref + " stop")["text"] and pm.step(box.store, s["id"])["state"] == "skipped"
    assert "Stopped" in go(box, ref)["text"], "one that is over can still be read"


def test_a_question_waiting_is_answered_from_the_answer(box):
    p = mission(box)
    pm.add_ask(box.store, p["id"], "question", "Which evening is quiet?", args='{"choices": ["Tuesday", "Thursday"]}')
    r = go(box, "/goals 1")
    assert "It asks you" in r["text"] and [b["label"] for b in r["buttons"]][:2] == ["Tuesday", "Thursday"]
    assert all(b["brief"][1] == "decide" for b in r["buttons"] if "brief" in b) and "brief" in r["buttons"][0]      # the answers first, then what can be looked into
    assert "1. Tuesday" in slash.as_text(r) and slash.as_text(r).endswith("Reply with a number.")


def test_turning_one_on_is_not_done_from_a_chat():
    src = Path(slash.__file__).read_text()
    assert "set_enabled(store, r[\"name\"], False)" in src and not re.search(r"set_enabled\([^)]*True", src)


def test_the_room_holds_what_the_record_holds(box):
    p = mission(box)
    d = workroom.read(box.store, box.cfg, "mission", p["id"])
    assert d["title"] == "Fill the Tuesday class" and d["now"] == "19 students" and d["ends"].startswith("40") and not d["cards"] and not d["road"]
    assert [c["shot"] for c in workroom.chapters(d)] == ["room", "count"]
    first = workroom.sig(d)
    grow.keep(box.store, p["id"], {"road": grow.read_road([{"title": "Find out why people join", "done_when": "Five have said why"}, {"title": "Fill two evenings", "done_when": "Ten people each"}]),
                                   "learned": grow.read_learned([{"text": "12 of 19 heard of it from a friend.", "from": "classes.csv"}])})
    d = workroom.read(box.store, box.cfg, "mission", p["id"])
    assert d["cards"][0] == {"q": "", "a": "12 of 19 heard of it from a friend.", "src": "classes.csv"} and d["road"][0]["s"] == "now"
    assert workroom.sig(d) != first                      # what changed is drawn again
    ch = {c["shot"]: c for c in workroom.chapters(d)}
    assert ch["plan"]["say"] == "Find out why people join" and ch["plan"]["line"] == "Done when: Five have said why"
    with pytest.raises(ValueError):
        workroom.read(box.store, box.cfg, "mission", "nope")


def test_the_words_of_a_page_it_made_are_read_and_nothing_else(tmp_path):
    cfg = {"workspace": str(tmp_path)}
    (tmp_path / "a.md").write_text("# Invitation\n\nCome and make **one** bowl.\n\n- Bring a friend\n")
    (tmp_path / "secret.env").write_text("KEY=1")
    (tmp_path / "link.md").symlink_to(tmp_path / "secret.env")
    assert workroom._lines(cfg, "a.md") == ["Come and make one bowl.", "Bring a friend"]
    assert workroom._lines(cfg, "secret.env") == [] and workroom._lines(cfg, "link.md") == []


def test_a_question_is_put_on_its_card_short():
    q = "Which channel is this about? Its name, topic and language are not given. Look on this computer for a link."
    assert workroom._question(q) == "Which channel is this about?"


def test_the_drawing_is_locked_in_like_any_other(box):
    p = mission(box, title="Fill it </script><script>alert(1)</script>")
    d = workroom.read(box.store, box.cfg, "mission", p["id"])
    html = workroom.page(d)
    assert "<script>alert(1)" not in html
    for f in ("things.js", "world.js", "workroom.js"):
        code = (UI / "assets/stage" / f).read_text()
        assert not re.search(r"\b(fetch|XMLHttpRequest|document|localStorage|import)\b\s*[(.]", re.sub(r"/\*.*?\*/|//[^\n]*", "", code, flags=re.S)), f
    assert "box.js" and bigscene.CSP
    js = (UI / "src/js/24zn-workroom.js").read_text()
    assert "innerHTML" not in js and "allow-same-origin" not in js and "e.source!==f.contentWindow" in js


def test_its_pictures_are_named_strictly_and_never_backed_up(box):
    from agentos import backup
    assert workroom.PICTURES in backup.SKIP_NAMES
    assert workroom.picture(box.store, "../x", "wide", False) is None and workroom.picture(box.store, "a" * 20, "wide", False, "../../x") is None


def test_a_missions_news_says_whose_room_to_show(box):
    p = mission(box)
    now = time.time()
    pm.note(box.store, p["id"], "result", "Eleven people came to the first evening.", now)
    pm.note(box.store, p["id"], "plan", "The plan: try-out evenings, then a list of regulars.", now)
    pm.note(box.store, p["id"], "plan", "It studied: 4 of 4 questions answered.", now)
    box.store.db.execute("INSERT INTO phone_news (ident, channel, at, how) VALUES ('since','telegram',?,'since')", (now - 60,)) if goalnews.ensure(box.store) is None else None
    texts = [n["text"] for n in goalnews._log(box.store, now + 1)]
    assert any(t.startswith("Its plan is ready. try-out evenings") or t.startswith("Its plan is ready.") for t in texts) and not any("It studied" in t for t in texts)
    g = [n for n in goalnews._log(box.store, now + 1) if n["kind"] == "done"]
    assert goalnews._look(box.store, g) == {"kind": "mission", "id": p["id"], "shot": "room"}
    assert goalnews._look(box.store, [{"kind": "step", "refs": ["goal:x"]}]) is None


def test_a_page_of_a_project_reads_only_its_own_folder(tmp_path):
    from agentos import projpic
    (tmp_path / "site").mkdir()
    (tmp_path / "site/index.html").write_text("hi")
    (tmp_path / "out.txt").write_text("no")
    (tmp_path / "site/l.txt").symlink_to(tmp_path / "out.txt")
    f = lambda u: projpic._file(tmp_path / "site", projpic.HOME + u)  # noqa: E731
    assert f("") and not f("../out.txt") and not f("l.txt") and not f("%2e%2e/out.txt") and not f(".git/config")


def test_telegram_draws_the_buttons_and_only_the_owner_presses_them(box, monkeypatch):
    from agentos.telegram import TelegramBridge
    p = mission(box)
    s = pm.order(box.store, p, "Ask five members", "Write to five.", "Nobody knows yet", now=time.time())
    sent = []
    b = TelegramBridge(box.cfg, box.store, box.toolbox, None)
    monkeypatch.setattr(TelegramBridge, "_t", lambda self: {"owner_chat_id": 7, "bot_token": "x"})

    async def api(self, method, **kw):
        sent.append((method, kw))
        return {}
    monkeypatch.setattr(TelegramBridge, "_api", api)
    asyncio.run(b.slash(7, "/missions"))
    kb = sent[-1][1]["reply_markup"]["inline_keyboard"]
    assert kb[0][0]["callback_data"] == f"sl:/missions #{s['id']}" and all(len(x["callback_data"].encode()) <= 64 for r in kb for x in r)


def test_every_door_knows_the_commands():
    from agentos import clitui, telegram_admin
    assert {"/goals", "/missions", "/projects"} <= {c[0] for c in telegram_admin.COMMANDS}
    assert "/projects" in clitui.HELP
    more = (UI / "src/js/10i-chatmore.js").read_text()
    assert all(f"{{c:'{c}'" in more for c in ("goals", "missions", "projects"))
    assert "self._slash(" in Path(slash.__file__).with_name("whatsapp.py").read_text()


def test_pictures_on_the_phone_are_the_persons_to_switch_off(tmp_path):
    from agentos import goalnews as gn
    from agentos.memory import Store
    cfg, store = {}, Store(tmp_path / "a.db")
    assert gn.conf(cfg)["pics"] is True, "on until somebody says otherwise"
    said, patch = gn.command(cfg, store, "/mute pictures")
    assert patch == {"pics": False} and "Words only" in said and gn.conf(cfg)["pics"] is False
    assert gn.conf(cfg)["on"], "the messages themselves still come"
    assert "Words only" in gn.words(cfg)
    gn.command(cfg, store, "/unmute pictures")
    assert gn.view(cfg)["pics"] is True


def test_a_numbered_list_is_said_once_where_there_are_no_buttons():
    from agentos import slash
    r = {"text": "**Your missions**\n\n1. **Fill the class**\n   On track\n\n2. **Sort the photos**\n   Paused",
         "buttons": [{"label": "1. Fill the class", "cmd": "/missions #a"}, {"label": "2. Sort the photos", "cmd": "/missions #b"}]}
    assert slash.as_text(r).count("Fill the class") == 1 and slash.as_text(r).endswith("Reply with a number.")
    r = {"text": "**Fill the class**\nOn track", "buttons": [{"label": "Show me", "cmd": "x"}, {"label": "Pause", "cmd": "y"}]}
    assert "1. Show me\n2. Pause\n\nReply with a number." in slash.as_text(r)


def test_a_screen_that_breaks_never_stops_a_mission_from_starting(box, monkeypatch):
    from agentos import workroom
    def broken(_p):
        raise KeyError("store")
    monkeypatch.setattr(pm, "STARTED", [broken])
    monkeypatch.setattr(pm, "LIVE_OF", [broken])
    p = mission(box)
    assert p["id"] and workroom.read(box.store, box.cfg, "mission", p["id"])["title"] == p["title"]


def test_what_needs_an_answer_is_never_behind_the_room():
    css = "\n".join(p.read_text() for p in sorted((Path(workroom.__file__).parent / "ui/src/css").glob("*.css")))
    room = int(re.search(r"\.wr\{[^}]*z-index:(\d+)", css)[1])
    for what in (r"body\.wr-on #pops,body\.wr-on \.approval\.ap-float", r"body\.wr-on \.dlg-scrim"):
        assert int(re.search(what + r"\{z-index:(\d+)", css)[1]) > room


def test_the_paper_wall_has_the_plan_too(box):
    p = mission(box)
    v = workroom.view(box.store, box.cfg, "mission", p["id"])
    assert v["wall"]["road"] == workroom.read(box.store, box.cfg, "mission", p["id"])["road"]


def test_a_room_stands_in_the_world_its_subject_has_and_the_person_may_change_it(box):
    from agentos import storyroom
    assert set(workroom.WORLDS) == {*storyroom.LOOKS, "studio"}
    p = mission(box)
    first = workroom.read(box.store, box.cfg, "mission", p["id"])
    assert first["look"] == storyroom.look_of({"title": p["title"], "caption": p["target"], "items": [{"text": p["why"]}]}) and not first["chosen"]
    assert workroom._look(box.store, "goal:x", "Turn $200 into $1,000 with US shares", "")["look"] == "night"
    assert workroom._look(box.store, "goal:x", "Send a small satellite up", "")["look"] == "space"
    assert workroom._look(box.store, "goal:x", "Forty new customers", "40 by June")["look"] == "studio"
    # one word in the reasons under it isn't the subject
    assert workroom._look(box.store, "goal:x", "Forty new customers", "40 by June", "The data says spring is best")["look"] == "studio"
    assert workroom.set_look(box.store, box.cfg, "mission", p["id"], "sea") == "sea"
    d = workroom.read(box.store, box.cfg, "mission", p["id"])
    v = workroom.view(box.store, box.cfg, "mission", p["id"])
    assert d["look"] == "sea" and v["chosen"] and v["wall"]["look"] == "sea" and v["sig"] != workroom.sig(first)
    with pytest.raises(ValueError):
        workroom.set_look(box.store, box.cfg, "mission", p["id"], "../lava")
    workroom.set_look(box.store, box.cfg, "mission", p["id"], "")
    assert workroom.read(box.store, box.cfg, "mission", p["id"])["look"] == first["look"]


def test_every_world_is_drawn_and_has_its_own_plain_wall():
    world, room = ((bigscene._ENGINE / f).read_text() for f in ("world.js", "workroom.js"))
    css = (UI / "src/css/55c-workroom.css").read_text()
    for k in workroom.WORLDS:
        assert k == "paper" or f"LOOK === '{k}'" in world, k
        assert k == "paper" or f".w-{k}" in css, k
    assert "const wall = room()" in room and "bench()" in room and "innerHTML" not in room


def test_the_moon_gets_the_earth_and_nobody_else_carries_it(box):
    p = mission(box)
    assert '"earth"' not in workroom.page(workroom.read(box.store, box.cfg, "mission", p["id"]))
    workroom.set_look(box.store, box.cfg, "mission", p["id"], "space")
    assert '"earth"' in workroom.page(workroom.read(box.store, box.cfg, "mission", p["id"]))


def test_the_same_picture_moves_over_when_the_page_is_drawn_again():
    js = (UI / "src/js/24zn-workroom.js").read_text()
    # moved when it stands nowhere else, else a copy that paints in the same frame: moved always, it left the other place empty
    assert "return put(e,roomPicOpen(key,src));return put(e,had.b)" in js and "i.decoding='sync'" in js
    assert "roomPic('goal',g.id" in (UI / "src/js/27f-goals.js").read_text()
