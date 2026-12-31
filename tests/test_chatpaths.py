"""A chat as a tree of paths (chatpaths.py): any answer can be gone back to, the app follows, and two ways are held side by side."""
import re
from pathlib import Path

import pytest

from agentos import chatpaths as cp
from agentos.memory import Store

PAGE = "<!doctype html>\n<title>Tracker</title>\n<h1>Tracker</h1>\n<p>one</p>\n<p>two</p>\n<p>three</p>\n<p>four</p>\n<p>five</p>\n<footer>end</footer>\n</html>"


@pytest.fixture()
def w(tmp_path):
    s = Store(str(tmp_path / "a.db"))
    s.cid = s.create_conversation("Build it")
    return s


CLOCK = [1000.0]


@pytest.fixture(autouse=True)
def clock(monkeypatch):
    CLOCK[0] = 1000.0
    monkeypatch.setattr("agentos.memory.time.time", lambda: CLOCK.__setitem__(0, CLOCK[0] + 1) or CLOCK[0])


def turn(s, q, a="Done.", html="", seconds=2):
    """One turn as the server runs it: the question, the work, the answer."""
    s.add_message(s.cid, "user", q, {"version": s.version_here(s.cid)} if s.version_here(s.cid) else None)
    mid = s.get_messages(s.cid)[-1]["id"]
    if html:
        s.save_app("Tracker", "T", "", html, note=q, conversation_id=s.cid)
    s.add_message(s.cid, "assistant", a, {"seconds": seconds})
    return mid


def app(s):
    return s.get_app(s.list_apps()[0]["id"])["html"]


def names(v):
    return [p["name"] for p in v["paths"]]


def test_a_chat_that_never_forked_is_one_path(w):
    turn(w, "Make a tracker")
    turn(w, "Make it blue")
    v = cp.view(w, w.cid)
    assert names(v) == ["The first way"] and v["lanes"] == 1 and [t["q"] for t in v["turns"]] == ["Make a tracker", "Make it blue"] and all(t["on"] for t in v["turns"])


def test_going_back_takes_another_way_and_keeps_the_first(w):
    a = turn(w, "Make a tracker", html=PAGE)
    turn(w, "Make it blue", html=PAGE.replace("one", "blue"))
    turn(w, "Add a chart", html=PAGE.replace("one", "blue").replace("two", "chart"))
    cp.go(w, w.cid, a)
    v = cp.view(w, w.cid)
    assert names(v) == ["A new way from here", "The first way"] and v["paths"][0]["on"] and [m["content"] for m in w.get_messages(w.cid)] == ["Make a tracker", "Done."]
    got = cp.settle(w, w.cid)
    assert got["version"] == 1 and got["was"] == 3 and app(w) == PAGE, "the app is as it was there"
    assert cp.settle(w, w.cid) is None, "it is there already"
    turn(w, "Make it a game", html=PAGE.replace("one", "game"))
    v = cp.view(w, w.cid)
    assert names(v) == ["The first way", "Make it a game"] and v["on"] == v["paths"][1]["key"] and v["lanes"] == 2
    assert [(t["q"], t["lane"], t["on"], (t["app"] or {}).get("version")) for t in v["turns"]] == [
        ("Make a tracker", 0, True, 1), ("Make it blue", 0, False, 2), ("Add a chart", 0, False, 3), ("Make it a game", 1, True, 5)]
    # and back: nothing was lost, the drawing hasn't moved
    first = v["paths"][0]
    cp.switch(w, w.cid, first["end"])
    cp.settle(w, w.cid)
    v2 = cp.view(w, w.cid)
    assert "chart" in app(w) and names(v2) == names(v) and [p["key"] for p in v2["paths"]] == [p["key"] for p in v["paths"]] and v2["on"] == first["key"]
    assert [t["lane"] for t in v2["turns"]] == [t["lane"] for t in v["turns"]]


def test_forks_inside_forks_are_all_there_and_all_reachable(w):
    a = turn(w, "one")
    b = turn(w, "two")
    turn(w, "three")
    cp.go(w, w.cid, b)
    turn(w, "three again")
    cp.go(w, w.cid, a)
    turn(w, "two again")
    v = cp.view(w, w.cid)
    assert names(v) == ["The first way", "three again", "two again"] and sorted(t["q"] for t in v["turns"]) == sorted(["one", "two", "three", "three again", "two again"])
    for p, want in zip(v["paths"], (["one", "two", "three"], ["one", "two", "three again"], ["one", "two again"])):
        cp.switch(w, w.cid, p["end"])
        assert [m["content"] for m in w.get_messages(w.cid) if m["role"] == "user"] == want
        assert len(cp.view(w, w.cid)["turns"]) == 5, "never one lost"


def test_try_again_is_a_fork_too(w):
    turn(w, "Name it")
    mid = w.get_messages(w.cid)[-1]["id"]
    w.rewind(w.cid, mid)
    turn(w, "Name it", "Another name.")
    v = cp.view(w, w.cid)
    assert v["many"] == 2 and [t["a"] for t in v["turns"]] == ["Done.", "Another name."] and [t["lane"] for t in v["turns"]] == [0, 1]


def test_a_change_made_elsewhere_is_never_taken_back(w):
    a = turn(w, "Make a tracker", html=PAGE)
    turn(w, "Make it blue", html=PAGE.replace("one", "blue"))
    w.save_app("Tracker", "T", "", PAGE.replace("one", "mine"), note="by hand in App Studio")
    cp.go(w, w.cid, a)
    got = cp.settle(w, w.cid)
    assert got["stays"] and "mine" in app(w)


def test_looking_around_leaves_one_copy_behind(w):
    a = turn(w, "Make a tracker", html=PAGE)
    turn(w, "Make it blue", html=PAGE.replace("one", "blue"))
    b = turn(w, "Add a chart", html=PAGE.replace("two", "chart"))
    for t in (a, b, a, b, a):
        (cp.switch if t == b else cp.go)(w, w.cid, t)
        cp.settle(w, w.cid)
    aid = w.list_apps()[0]["id"]
    assert app(w) == PAGE and [v["note"] for v in w.app_versions(aid)][1:] == ["Add a chart", "Make it blue", "Make a tracker"]


def test_a_way_with_no_app_builds_a_new_one(w):
    a = turn(w, "What could I make?")
    assert cp.app_here(w, w.cid) is None
    turn(w, "Make a tracker", html=PAGE)
    assert cp.app_here(w, w.cid)["name"] == "Tracker"
    cp.go(w, w.cid, a)
    assert cp.app_here(w, w.cid) is None and cp.settle(w, w.cid) is None and app(w) == PAGE, "the app made the other way is kept"
    w.save_app("Diary", "D", "", PAGE + "d", conversation_id="another")
    turn(w, "Make a diary instead")
    c = cp.compare(w, w.cid, *[p["end"] for p in cp.view(w, w.cid)["paths"]])
    assert c["a"]["app"]["name"] == "Tracker" and not c["b"]["app"] and not c["can_combine"]


def test_the_summary_of_what_was_taken_out_goes_with_it(w):
    a = turn(w, "one")
    turn(w, "two")
    w.set_summary(w.cid, "They agreed on two.", w.get_messages(w.cid)[-1]["id"], 4)
    cp.go(w, w.cid, a)
    assert not w.get_conversation(w.cid)["summary"]


def test_the_picture_of_a_version_is_its_own(tmp_path):
    from agentos import apppic
    apppic.keep(tmp_path, "abc", "now", b"1")
    apppic.keep(tmp_path, apppic.named("abc", 3), "then", b"2")
    apppic.keep(tmp_path, "abc", "later", b"3")
    assert apppic.path(tmp_path, "abc_v3", "then").read_bytes() == b"2" and not apppic.path(tmp_path, "abc", "now").exists()
    apppic.forget(tmp_path, "abc")
    assert not list(tmp_path.rglob("*.webp"))


def test_a_path_keeps_the_name_it_was_given(w):
    a = turn(w, "one")
    turn(w, "two")
    cp.go(w, w.cid, a)
    turn(w, "two again")
    k = cp.view(w, w.cid)["paths"][1]["key"]
    cp.name(w, w.cid, k, "The dark one\n")
    cp.switch(w, w.cid, cp.view(w, w.cid)["paths"][0]["end"])
    assert names(cp.view(w, w.cid)) == ["The first way", "The dark one"]
    with pytest.raises(cp.PathError):
        cp.name(w, w.cid, "nope", "x")


def fork(w):
    a = turn(w, "Make a tracker", html=PAGE)
    turn(w, "Make the title big", "It is big.", html=PAGE.replace("<h1>Tracker", "<h1 class=big>Tracker"))
    cp.go(w, w.cid, a)
    cp.settle(w, w.cid)
    turn(w, "Say who made it", html=PAGE.replace("end", "by ada"))
    return cp.view(w, w.cid)["paths"]


def test_two_ways_side_by_side(w):
    first, second = fork(w)
    c = cp.compare(w, w.cid, first["end"], second["end"])
    assert c["fork"]["q"] == "Make a tracker" and c["a"]["asked"] == ["Make the title big"] and c["b"]["asked"] == ["Say who made it"]
    assert c["a"]["app"]["version"] == 2 and c["b"]["app"]["version"] == 4 and c["a"]["changed"] == c["b"]["changed"] == 1 and c["same_app"] and c["can_combine"]
    assert c["a"]["path"] == "The first way" and c["a"]["answer"] == "It is big." and "by ada" in cp.say_prompt(c, "", app(w))


def test_combining_is_a_merge_from_where_they_parted(w):
    first, _ = fork(w)
    got = cp.combine(w, w.cid, first["end"])
    assert got["version"] == 5 and "class=big" in app(w) and "by ada" in app(w), "both changes are in it"
    v = cp.view(w, w.cid)
    assert v["turns"][-1]["by_bento"] and v["turns"][-1]["app"]["version"] == 5 and v["turns"][-1]["on"], "and it is a point on this path"


def test_a_clash_changes_nothing(w):
    a = turn(w, "Make a tracker", html=PAGE)
    turn(w, "Red", html=PAGE.replace("one", "red"))
    cp.go(w, w.cid, a)
    cp.settle(w, w.cid)
    turn(w, "Green", html=PAGE.replace("one", "green"))
    n = len(w.get_messages(w.cid))
    got = cp.combine(w, w.cid, cp.view(w, w.cid)["paths"][0]["end"])
    assert got["clashes"] == 1 and "green" in app(w) and "red" not in app(w) and len(w.get_messages(w.cid)) == n


def test_an_answer_that_is_gone_is_said(w):
    turn(w, "one")
    for f in (cp.go, cp.switch):
        with pytest.raises(cp.PathError):
            f(w, w.cid, "nope")


def test_no_agent_moves_a_chat():
    root = Path(__file__).resolve().parent.parent / "agentos"
    for f in ("tools.py", "parts.py", "mcpbridge.py", "executors.py"):
        assert not re.search(r"chatpaths", (root / f).read_text()), f


def test_in_a_terminal(w):
    fork(w)
    t = cp.text(w, w.cid)
    assert t.startswith("2 paths in this chat") and "| * Say who made it  [Tracker v4]  <- Say who made it" in t


def test_a_version_belongs_to_its_own_question_however_fast_the_next_one_came(w, monkeypatch):
    monkeypatch.setattr("agentos.memory.time.time", lambda: CLOCK.__setitem__(0, CLOCK[0] + .05) or CLOCK[0])
    a = turn(w, "Make a tracker", html=PAGE)
    turn(w, "Make it blue", html=PAGE.replace("one", "blue"))
    cp.go(w, w.cid, a)
    assert cp.settle(w, w.cid)["version"] == 1 and app(w) == PAGE
