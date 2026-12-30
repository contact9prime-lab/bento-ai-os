"""The right side of a chat (agentos/chatside.py, 10m-chatside.js): what the chat is about and its controls."""
import re
import time
from pathlib import Path

import pytest

from agentos import chatside, goals, projects
from agentos.memory import Store

ROOT = Path(__file__).resolve().parents[1]
JS = ROOT / "agentos/ui/src/js"
SIDE = (JS / "10m-chatside.js").read_text(encoding="utf-8")


@pytest.fixture()
def w(tmp_path, monkeypatch):
    monkeypatch.setenv("AGENTOS_HOME", str(tmp_path))
    return {"workspace": str(tmp_path), "autonomy": "balanced", "sandbox": {"enabled": False}, "mcp_servers": {"rain": {"url": "https://rain.example.org/mcp", "title": "Rain"}}}, Store(str(tmp_path / "a.db"))


def say(store, cid, made):
    store.add_message(cid, "assistant", "There.", {"made": made})


def test_what_a_chat_is_about(w, monkeypatch):
    cfg, store = w
    g = goals.create(cfg, store, "Fill the pottery class", unit="places", from_n=0, to_n=40, plan=[], company="none")["goal"]
    cid, plain = store.create_conversation("Fill the pottery class"), store.create_conversation("Names")
    store.db.execute("UPDATE goals SET conversation_id=? WHERE id=?", (cid, g["id"]))
    v = chatside.view(store, cfg, cid)
    assert v["about"]["kind"] == "goal" and v["about"]["id"] == g["id"]
    v = chatside.view(store, cfg, plain)
    assert v["about"]["kind"] == "" and v["about"]["title"] == "Names" and v["made"] == [] == v["services"] == v["working"]
    monkeypatch.setattr(projects, "chat_index", lambda: {plain: {"name": "clay-room", "title": "Clay Room"}})
    assert chatside.view(store, cfg, plain)["about"] == {"kind": "project", "id": "clay-room", "title": "Names"}
    assert chatside.view(store, cfg, "gone")["about"]["gone"] is True


def test_what_it_made_once_each_and_only_what_is_still_there(w):
    cfg, store = w
    cid = store.create_conversation("Names")
    g = goals.create(cfg, store, "Read twelve books", plan=[], company="none")["goal"]
    say(store, cid, [{"kind": "goal", "id": g["id"]}, {"kind": "app", "id": "0123456789"}])
    time.sleep(.01)
    say(store, cid, [{"kind": "goal", "id": g["id"]}])
    got = chatside.view(store, cfg, cid)["made"]
    assert [(m["kind"], m["name"]) for m in got] == [("goal", "Read twelve books")], "the app that is gone isn't listed, the goal is there once"
    store.db.execute("UPDATE goals SET conversation_id=? WHERE id=?", (cid, g["id"]))
    assert chatside.view(store, cfg, cid)["made"] == [], "and a goal's own chat doesn't list the goal it is"


def test_the_services_are_this_chats_own(w):
    cfg, store = w
    a, b = store.create_conversation("A"), store.create_conversation("B")
    for cid, res, effect in ((a, "mcp:rain/today", "allow"), (a, "mcp:rain/week", "allow"), (a, "mcp:gone/x", "allow"), (a, "mcp:rain/week", "deny"), (b, "mcp:rain/today", "allow")):
        store.audit_add(action="mcp.use", resource=res, effect=effect, conversation_id=cid) if hasattr(store, "audit_add") else store.db.execute(
            "INSERT INTO audit (id, ts, action, resource, effect, conversation_id) VALUES (?,?,?,?,?,?)", (f"{cid}{res}{effect}", time.time(), "mcp.use", res, effect, cid))
    assert chatside.services(store, cfg, a) == [{"name": "rain", "title": "Rain", "n": 2}]


def test_a_control_names_what_it_acts_on():
    """Another goal may be open in the Goals window while this one's side is pressed: nothing here may act on "the one selected"."""
    for call in re.findall(r"pursuitDo\((.*?)\),\{size", SIDE):
        assert call.count("m.id") == 1, call
    assert "pursuitTake(" not in SIDE and "GOALS.id=" not in SIDE and "GOALS.one" not in SIDE and "PURSUIT.sel" not in SIDE
    assert "Couldn\\u2019t read" in SIDE, "a side that can't be read says so"


def test_every_function_it_calls_is_there():
    """A control that calls a name nothing has is a dead button (the page swallows it)."""
    every = "\n".join(p.read_text(encoding="utf-8") for p in JS.glob("*.js"))
    have = set(re.findall(r"(?:^|\n)\s*(?:async )?function (\w+)\(", every))
    code = re.sub(r"'(?:[^'\\]|\\.)*'|/\*.*?\*/|//[^\n]*", "''", SIDE, flags=re.S)
    local = {"open", "chat", "big", "row", "then"}
    known = {"if", "for", "while", "catch", "return", "switch", "setTimeout", "encodeURIComponent", "function", "async", "keep", "to"}
    missing = {n for n in re.findall(r"(?<![.\w])([a-zA-Z_]\w*)\(", code)} - have - local - known
    assert not {m for m in missing if m[0].islower()}, missing


def test_the_server_answers_it(w, monkeypatch):
    from fastapi.testclient import TestClient
    from agentos import server
    cfg, store = w
    cid = store.create_conversation("Names")
    with TestClient(server.app) as c:
        monkeypatch.setitem(server.state, "store", store)
        assert c.get("/api/chat/side/nothing").json()["about"]["gone"] is True
        assert c.get("/api/chat/side/" + cid).json()["about"]["title"] == "Names"
        monkeypatch.undo()


def test_a_page_and_its_chat_swap_and_the_choice_is_kept():
    """Asked for as "Chat on the centre and actions on the right, this can be done for the goals, missions and everything else"."""
    kit = (JS / "00l-kit.js").read_text(encoding="utf-8")
    assert "function kBeside(main,chat,redo,o)" in kit and "localStorage.setItem('page.lay'" in kit
    for name, fn in (("27f-goals.js", "goalOne"), ("27i-goalthink.js", "goalMissionPage"), ("27e-projects.js", "projOne")):
        src = (JS / name).read_text(encoding="utf-8")
        body = src[src.index(f"function {fn}("):]
        assert "kBeside(main," in body[:body.index("\nfunction ")], f"{fn} keeps its chat beside it, or in the middle"


def test_the_chat_beside_a_page_is_never_moved_by_a_redraw():
    """Reported as "the chat on the right doesn't allow me to scroll": a goal at work redrew its page every few seconds, and each
    time the chat was taken out and put back. Live: packaging/dev/chat-side/goalpage.py turns a real wheel under it."""
    kit = (JS / "00l-kit.js").read_text(encoding="utf-8")
    show = kit[kit.index("function kShow("):kit.index("function kDuoFit(")]
    assert "p.replaceChildren(...now.firstElementChild.childNodes)" in show and show.index("return true") < show.index("root.replaceChildren(page)"), "only the page's own column is written again"
    assert "now._chat===was._chat" in show, "and only for the same chat"
    for f in ("27f-goals.js", "27e-projects.js"):
        src = (JS / f).read_text(encoding="utf-8")
        assert "kShow(root,page," in src and "root.replaceChildren(page)" not in src, f


def test_a_goals_round_opens_one_part_at_a_time():
    """"I am not able to click on study and see what has happened" and "there is too much happening here"."""
    guide = (JS / "27h-goalguide.js").read_text(encoding="utf-8")
    parts = guide[guide.index("function goalParts("):guide.index("async function goalSeen(")]
    for t in ("now", "study", "think", "way", "came", "files", "more"):
        assert f"{{id:'{t}'" in parts, t
    assert "pursuitStudy(m)" in parts and "pursuitThinks(m)" in parts and "goalThought(pane,g)" in parts
    one = (JS / "27f-goals.js").read_text(encoding="utf-8")
    one = one[one.index("function goalOne("):one.index("/* ---- letting Bento work on it by itself")]
    assert "goalThought(" not in one and "goalBelief(" not in one, "nothing of it stands above the parts any more"


def test_a_chat_beside_a_page_goes_back_to_its_first_message():
    """It stopped at the last twelve, which read as a chat that can't be scrolled."""
    src = (JS / "04a-copilot.js").read_text(encoding="utf-8")
    assert "const earlier=()=>{" in src and "if(from&&feedEl.scrollTop<40)earlier()" in src
    assert "feedEl.scrollTop=top+feedEl.scrollHeight-h" in src, "what you were reading stays where it was"
    assert "STICK.get(feedEl)!==false)stickDown(feedEl)}).observe(feedEl)" in src, "a panel that gets its height later still opens at the newest"
