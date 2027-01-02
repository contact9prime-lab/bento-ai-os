"""Home (home.py), work somebody can watch (works.py) and what's next (nextup.py). Three small
modules with no HTTP: what waits, what is being made and how far it is, and the next important
thing with a plan ready. Asked for as "it needs that intuitiveness to guess the next important
thing and start planning"."""
import re
import sys
import time
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from agentos import home, nextup, users, works                         # noqa: E402
from agentos.memory import Store                                       # noqa: E402

JS = ROOT / "agentos" / "ui" / "src" / "js"


@pytest.fixture()
def store(tmp_path, monkeypatch):
    monkeypatch.setattr(users, "home_for", lambda uid: tmp_path)
    works._LIVE.clear()
    monkeypatch.setattr(works, "SERVING", [True])
    yield Store(tmp_path / "agentos.db")
    works._LIVE.clear()


# ---- work you can watch ----------------------------------------------------------------------

def _build():
    works.observe({"type": "build_start", "conversation_id": "c1"}, "u")


def test_a_build_shows_its_stage_its_parts_and_the_part_in_hand(store):
    _build()
    works.observe({"type": "build_status", "message": "building"}, "u")
    got = works.set_plan("u", "c1", {"title": "Spending", "parts": [
        {"name": "Quick add", "does": "one line", "state": "in_progress"}, {"name": "This month"}, {"name": "quick add"}]})
    assert got["ok"] and [p["state"] for p in got["plan"]["parts"]] == ["doing", "todo"], "a repeat is one part"
    w = works.live(store, "u")[0]
    assert (w["title"], w["now"], w["done"], w["total"]) == ("Spending", "Quick add", 0, 2)
    assert w["stages"][w["stage"]] == "Build"
    # an update of one part keeps the others
    p = works.set_plan("u", "c1", {"parts": [{"name": "Quick add", "state": "done"}]})["plan"]["parts"]
    assert [(x["name"], x["state"], x["does"]) for x in p] == [("Quick add", "done", "one line"), ("This month", "todo", "")]


def test_what_is_left_out_of_a_plan_is_named():
    plan, dropped = works.clean_plan({"parts": [{"name": ""}] + [{"name": f"p{i}"} for i in range(works.MAX_PARTS + 1)]})
    assert len(plan["parts"]) == works.MAX_PARTS and len(dropped) == 2


def test_a_finished_build_says_ready_and_a_checked_part_counts_as_done(store):
    _build()
    works.set_plan("u", "c1", {"title": "Spending", "parts": ["Quick add", "This month"]})
    for s in ("building", "reviewing"):
        works.observe({"type": "build_status", "message": s}, "u")
    end = works.observe({"type": "build_done", "app_id": "a1", "name": "Spending"}, "u")
    assert end["phase"] == "end" and end["ok"] and end["done"] == 2 and end["app_id"] == "a1"
    assert not works.live(store, "u") and works.news(store, "u")[0]["title"] == "Spending"
    works.seen("u", "build", end["ended"])
    assert not works.news(store, "u"), "put away is put away"


def test_work_cut_off_by_a_restart_says_so_instead_of_disappearing(store):
    _build()
    works.set_plan("u", "c1", {"title": "Spending", "parts": ["Quick add", "This month"]})
    works._LIVE.clear()                                    # the process that was doing it is gone
    w = works.finished("u")[0]
    assert w["ok"] is False and "Bento stopped" in w["why"]


def test_the_plan_being_told_is_not_a_step_and_steps_are_plain_words(store):
    _build()
    works.observe({"type": "build_tool", "name": "work_plan", "detail": "Spending"}, "u")
    works.observe({"type": "build_status", "message": "work_plan · step 1 · 0m 10s"}, "u")
    w = works.live(store, "u")[0]
    assert not w["lines"] and "step" not in w["now"]
    works.observe({"type": "build_tool", "name": "Write", "detail": "app.html"}, "u")
    assert works.live(store, "u")[0]["now"] == "Writing the app"


def test_a_step_reads_as_words_and_a_chat_that_made_an_app_is_named_for_it(store):
    """The first thing a new person saw Bento do was "app_list", in a card called "something that tracks what I spend"."""
    for line, says in (("• registry_search · app", "Looking for one already made"), ("• Read · APP_BRIEF.md", "Reading how apps are made here"),
                       ("• work_plan · A tracker", ""), ("✗ registry_search didn't go through", "Looking for one already made: that didn't work, so it goes on without it"),
                       ("• web_search · phones", "Searching the web for phones"), ("▦ To Sales", "▦ To Sales")):
        assert works.plain_step(line) == says
    works.observe({"type": "turn_start", "conversation_id": "c9"}, "u")
    works.observe({"type": "made", "conversation_id": "c9", "items": [{"kind": "app", "id": "a9", "name": "My Spending"}]}, "u")
    end = works.observe({"type": "turn_end", "conversation_id": "c9"}, "u")
    assert end["app_id"] == "a9" and works.news(store, "u")[0]["title"] == "My Spending"


def test_one_account_never_sees_another_accounts_work(store):
    _build()
    assert works.live(store, "u") and not works.live(store, "someone-else")


# ---- what's next -----------------------------------------------------------------------------

def test_the_heaviest_thing_comes_first_and_not_now_puts_it_away(store, tmp_path):
    rows = nextup.candidates({}, store, [{"id": "build", "app_id": "a1", "ended": 5, "title": "Spending"}],
                             extra={"brain": False, "phone": False, "offsite": False})
    assert [r["key"] for r in rows] == ["machine:brain", "machine:phone"], "backups aren't raised in the first two days"
    store.create_conversation("an old chat")
    store.db.execute("UPDATE conversations SET created_at=0")
    rows = nextup.candidates({}, store, [{"id": "build", "app_id": "a1", "ended": 5, "title": "Spending"}],
                             extra={"brain": False, "phone": False, "offsite": False})
    assert [r["key"] for r in rows] == ["machine:brain", "machine:phone", "machine:copy"]
    nextup.put_away(tmp_path, "machine:brain")
    nextup.put_away(tmp_path, "machine:phone", never=True)
    again = {"brain": False, "phone": False}
    news = [{"id": "x", "ended": 5}]
    assert not nextup.candidates({}, store, news, extra=again)
    later = time.time() + nextup.LATER_S + 60
    assert [r["key"] for r in nextup.candidates({}, store, news, extra=again, now=later)] == ["machine:brain"], "never is never"


def test_a_new_machine_is_not_asked_for_things_it_has_no_use_for_yet(store):
    assert not nextup.candidates({}, store, [], extra={"brain": True, "phone": False, "offsite": False})


def test_a_drafted_plan_is_read_strictly():
    good = ('{"title":"Add last month to compare","why":"So you see if it is getting better","steps":[{"what":"Keep each month",'
            '"who":"bento"},{"what":"Say which months matter","who":"you"}],"ask":"Add last month.","matters":5}')
    p = nextup.read_plan("Here you go: " + good)
    assert p["strong"] and [s["who"] for s in p["steps"]] == ["bento", "you"]
    for bad in ("no", "[1]", good.replace("Add last month to compare", "Turn off the sandbox"),
                good.replace("Add last month.", "Give me the password."), good.replace(',{"what":"Say which months matter","who":"you"}', "")):
        assert nextup.read_plan(bad) is None, bad[:60]


def test_thinking_ahead_is_capped_and_can_be_switched_off(tmp_path):
    assert nextup.may_think({}, tmp_path, "k")
    assert not nextup.may_think({"next": {"think": False}}, tmp_path, "k")
    d = nextup.load(tmp_path)
    d["asked"] = [time.time()] * nextup.PER_DAY
    nextup._save(tmp_path, d)
    assert not nextup.may_think({}, tmp_path, "k")


def test_a_finished_thing_brings_its_next_step(store, tmp_path):
    w = {"id": "build", "app_id": "a1", "ended": 7.0, "title": "Spending", "cid": "c1"}
    d = nextup.load(tmp_path)
    d["plans"][nextup.work_key(w)] = {"title": "Compare with last month", "why": "x", "steps": [{"what": "a", "who": "bento"}],
                                      "ask": "Compare it.", "strong": True, "at": 1}
    nextup._save(tmp_path, d)
    r = nextup.candidates({}, store, [w], extra={"brain": True, "phone": True})[0]
    assert r["title"] == "Compare with last month" and r["by"] == "ai" and r["about"] == {
        "kind": "app", "id": "a1", "name": "Spending", "cid": "c1"}


# ---- Home ------------------------------------------------------------------------------------

def test_home_is_one_answer_for_the_page_the_phone_and_the_terminal(store):
    _build()
    works.set_plan("u", "c1", {"title": "Spending", "parts": ["Quick add"]})
    v = home.view({}, store, "u", [{"id": "a", "title": "Fetch a web page", "sub": "Bento", "at": 1}], extra={"brain": True})
    assert v["waiting"][0]["title"] == "Fetch a web page" and v["working"][0]["title"] == "Spending"
    said = home.words(v)
    assert "Waiting    Fetch a web page" in said and "Working    Spending  0 of 1 parts" in said


def test_an_approval_on_home_is_in_words_and_everything_on_it_can_be_pressed():
    srv = (ROOT / "agentos" / "server.py").read_text()
    hv = srv[srv.index("def _home_asks("):][:900]
    assert '.get("goal") or e.get("name"' in hv, "the tool's own name is the last resort"
    js = (JS / "01j-home.js").read_text()
    assert "innerHTML" not in js and "kBtn(" in js


def test_the_first_account_takes_the_page_with_it():
    """The first app asked for in setup was filed under no account, because the page's live
    connection was opened before the account existed; Home stayed empty while it was made."""
    srv = (ROOT / "agentos" / "server.py").read_text()
    made = srv[srv.index("async def api_users_create("):][:3200]
    assert "_drop_ownerless_sockets()" in made
    fn = srv[srv.index("def _drop_ownerless_sockets("):][:1200]
    assert "if not uid]" in fn and "ws.close(" in fn
    js = (JS / "14h-firstrun.js").read_text()
    assert js.index("connectAgain()") < js.index("obRefresh(true)")


def test_the_lead_is_told_to_show_its_plan_and_a_build_is_never_a_blueprint():
    from agentos import executors, stage
    assert "work_plan" in executors.WORK_DOOR_TOOLS and set(executors.WORK_DOOR_TOOLS) <= set(executors.DOOR_TOOLS)
    assert re.search(r"being made|making|build", stage.BP_LINE)


def test_planning_ahead_is_a_switch_somebody_can_find():
    st = (JS / "11-settings.js").read_text()
    assert "pRow('Plans ahead',pSwitch('s-next'" in st and "nextSay({do:'think'" in st
    assert "next" in users.USER_KEYS


def test_an_offer_that_only_opens_a_page_stays_until_the_thing_is_made():
    """Reported with a picture: "Set it up" pressed, then "that isn't next any more" three times. The first press put the
    offer away and opened the page to finish; the card was still there, and every press after it was refused."""
    import inspect
    from agentos import server
    assert set(nextup.STAYS) == {"mission-new", "goal-start"}
    src = inspect.getsource(server.api_next)
    assert 'row["go"] not in nextup.STAYS' in src and src.index("nextup.STAYS") < src.index('ab = row["about"]')
