"""Asked for an app or a reel, Bento makes one, where the person looks for it (agentos/making.py).

Reported as "when I tell bento to build an app it builds an html app rather than an App Studio app and when I ask it to build a reel it
should make a reel on the stage". Measured with real Claude Code (packaging/dev/making/run.py)."""
import os
import time

import pytest

os.environ.setdefault("AGENTOS_VAULT_KEYRING", "0")

from agentos import making, chatapp, chatmade, dispatch, needs, office, reel  # noqa: E402
from agentos.memory import Store  # noqa: E402

APP = ["build me an app to track my trades", "build a web app to track my trades", "make a desktop app that shows the weather", "I want an app that splits bills",
       "can you build a trading journal app with charts", "create an application for expense tracking", "develop an app for my notes", "build a stock screener", "make a game of snake",
       "app bana do for expenses", "turn my spreadsheet into an app", "build a page where I can log my weight", "create a simple tool to track water", "build me an app that makes reels",
       "make an app for tracking videos I watch", "write me an app that emails me a report", "make a tip calculator"]
REEL = ["build a reel on black holes", "create an Instagram reel on the Nifty this week", "make a short video explaining inflation", "build me a video about Kyoto", "make a youtube short on coffee",
        "can you make a tiktok about our new menu", "reel on monsoon", "turn this into a reel", "I want a reel for my pottery class", "make a promo video for my shop", "make a reel about my app",
        "make a reel with higgsfield about tea"]
NEITHER = ["make the app blue", "Fix the app", "write a script for a reel", "give me 5 reel ideas", "create a landing page for my app", "write a post about my app", "how do I make a reel?",
           "make the reel shorter", "design a poster for my app", "make a plan for my game night", "I want the app to show red", "make sure the video plays", "Build a mobile app for my gym",
           "make me something for dinner", "make a cinematic video of a dragon", "animate this photo into a video", "build an app where my customers can sign up and pay",
           "don't build an app, just tell me", "write a report on calculators", "make a website for my bakery", "did you make the reel?", "I need the Kite app connected", "make a trailer from my footage"]


@pytest.mark.parametrize("want,said", [("app", s) for s in APP] + [("reel", s) for s in REEL] + [("", s) for s in NEITHER])
def test_the_first_thing_named_is_what_is_made(want, said):
    assert making.thing(said) == want


@pytest.fixture()
def team(tmp_path, monkeypatch):
    monkeypatch.setenv("AGENTOS_HOME", str(tmp_path))
    st, cfg = Store(str(tmp_path / "a.db")), {"workspace": str(tmp_path / "w"), "company": {"name": "Tradebook"}}
    for n, soul, tools in (("paper-trader", "Trades on paper and keeps the trading log and journal.", ["run_python"]), ("video-producer", "Makes videos, reels and posts for Instagram.", ["web_search"])):
        st.save_subagent({"name": n, "soul": soul, "tools": tools, "builtin": 0, "model": ""})
    office.save(cfg, st, {"departments": [{"name": "Trading", "members": ["paper-trader"], "lead": "paper-trader"}, {"name": "Content", "members": ["video-producer"], "lead": "video-producer"}]})
    return cfg, st


def test_the_lead_keeps_an_app_and_a_reel_whoever_s_words_they_are(team):
    cfg, st = team
    d = dispatch.decide(cfg, st, "Can you build a trading journal app with charts")
    assert d["shape"] == "app" and not dispatch.firm(d) and "App Studio" in dispatch.line(d) and dispatch.offer(d) >= {"create_app"}
    d = dispatch.decide(cfg, st, "Make an Instagram reel about our week")
    line = dispatch.line(d, "mcp__bento__")
    assert d["shape"] == "reel" and not dispatch.firm(d) and "mcp__bento__stage_file" in line and "hand-over" in line and "stage_file" in dispatch.offer(d)
    d = dispatch.decide(cfg, st, "reel on monsoon")
    assert d["shape"] == "reel" and d["kind"] == "work"                         # three words, and still work
    d = dispatch.decide(cfg, st, "Ask Content to make a reel about our week")
    assert d["asked"] == "Content" and "ask them first" in dispatch.line(d) and "department_task" in dispatch.offer(d)
    assert dispatch.shape_of("Make a reel every Monday on the Nifty") == "standing"          # a schedule makes it each time
    assert dispatch.firm(dispatch.decide(cfg, st, "Backtest the breakout rule on paper and log the trades"))   # other work is still handed over


def test_a_reel_needs_no_outside_account_and_a_generated_film_does(team):
    cfg, st = team
    for t in ("Create an Instagram reel for my pottery class", "Make a short video explaining inflation"):
        assert needs.decide(cfg, st, t) is None, t
    assert needs.decide(cfg, st, "Make a cinematic video of a dragon with a character I keep")["kind"] == "video"


PAGE = "<!doctype html><html><head><title>Trades</title>{css}</head><body><p>hi</p>{js}</body></html>"


def _co(tmp_path):
    at = tmp_path / "w" / "builds" / "New"
    at.mkdir(parents=True)
    (at / "app.html").write_text("")
    return {"app_id": "", "name": "New", "path": str(at / "app.html"), "dir": str(at), "before": ""}


def test_a_page_written_somewhere_else_becomes_the_app(tmp_path):
    co, w = _co(tmp_path), tmp_path / "w"
    (w / "trades").mkdir()
    (w / "trades" / "index.html").write_text(PAGE.format(css='<link rel="stylesheet" href="s.css">', js='<script src="a.js"></script>'))
    (w / "trades" / "s.css").write_text("p{color:red}")
    (w / "trades" / "a.js").write_text("let a=1")
    ask, said, t0 = "build a web app to track my trades", "I made it: trades/index.html", time.time() - 5
    assert chatapp.bring_in([co], str(w), "what is a trade?", said, t0) == ""                      # nobody asked for an app
    assert chatapp.bring_in([co], str(w), ask, "Done.", t0) == ""                                  # and it isn't guessed when the reply names no file
    assert chatapp.bring_in([co], str(w), ask, said, t0) == "index.html"
    got = open(co["path"]).read()
    assert "p{color:red}" in got and "let a=1" in got and "s.css" not in got and (w / "trades" / "index.html").exists()


@pytest.mark.parametrize("why", ["missing", "old", "two", "outside", "written"])
def test_a_page_it_can_t_be_sure_of_is_left_alone(tmp_path, why):
    co, w = _co(tmp_path), tmp_path / "w"
    page = w / "index.html"
    page.write_text(PAGE.format(css="", js='<script src="gone.js"></script>' if why == "missing" else "<script>1</script>"))
    if why == "old":
        os.utime(page, (1, 1))
    if why == "two":
        (w / "b").mkdir()
        (w / "b" / "index.html").write_text(page.read_text())
    if why == "outside":
        page.unlink()
        (tmp_path / "index.html").write_text("x")
        page.symlink_to(tmp_path / "index.html")
    if why == "written":
        open(co["path"], "w").write("<html>mine</html>")
    assert chatapp.bring_in([co], str(w), "build an app", "see index.html", time.time() - 5) == ""


def test_a_reel_is_a_card_under_the_answer(tmp_path, monkeypatch):
    monkeypatch.setenv("AGENTOS_HOME", str(tmp_path))
    st = Store(str(tmp_path / "a.db"))
    t0 = time.time()
    r = reel.new(st, {"title": "Why the sky is blue", "look": "popup", "shots": []}, conversation_id="c1", seconds=30)
    reel.new(st, {"title": "Another chat's", "look": "popup", "shots": []}, conversation_id="c2")
    got = chatmade.made(st, "c1", t0)
    assert got == [{"kind": "reel", "id": r["id"], "name": "Why the sky is blue"}]
    now = chatmade.state(st, got, [])[0]
    assert now["name"] == "Why the sky is blue" and not now["waiting"] and "on the Stage" in chatmade.words([now])
    assert chatmade.state(st, [{"kind": "reel", "id": "../../x"}], [])[0]["gone"]
