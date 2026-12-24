"""What a mission that works by itself finds out before it acts (pursuitstudy.py).

Reported with a screenshot: a trading goal with an eleven-step plan in Goals was given to a mission at 22:04. It
said "Nothing counted yet" and slept until the market opened, having studied nothing and read nothing of the plan.
"""
import asyncio
import datetime as dt

import pytest

from agentos import goals
from agentos import pursuit as pm
from agentos import pursuitstudy as study
from tests.test_pursuit import NOW, World, nxt, plan, start

NIGHT = dt.datetime(2026, 12, 24, 22, 4).timestamp()            # a Thursday, long after the market closed
HOURS = {"from": "09:15", "to": "15:30", "days": [0, 1, 2, 3, 4]}
QS = {"questions": [{"q": "What did option buyers with small accounts earn over 20 days?", "why": "Whether it can be reached", "where": "web"},
                    {"q": "What is the best tested strategy in tradebot/output?", "why": "Where to start", "where": "here"},
                    {"q": "What does one round trip cost?", "why": "It eats a small account", "where": "web"}]}


class Night(World):
    def __init__(self, tmp_path):
        super().__init__(tmp_path)
        self.t = NIGHT
        self.answers["study"] = QS
        self.pages = []
        self.engine.look_up = self.look_up

    def open(self):
        super().open()
        self.engine.look_up = getattr(self, "look_up", None)
        return self

    async def look_up(self, p, system, prompt):
        self.pages.append(prompt)
        return ("9 in 10 lost money. Sources: example.org/study", "") if "option buyers" in prompt else ("", "the page didn't open")


@pytest.fixture()
def w(tmp_path):
    return Night(tmp_path)


def trading(w, **kw):
    d = {"title": "Grow the trading account", "target": "The trading account is worth 80 lakh", "unit": "", "from_n": None, "to_n": None, "due": "2027-01-14", "hours": HOURS, **kw}
    return start(w, **d)


def tick(w):
    return asyncio.run(w.engine.tick())


def view(w, p):
    return pm.view(w.store, pm.get(w.store, p["id"]), w.cfg, w.t, full=True)


def test_it_studies_at_once_whatever_the_hour(w):
    p = trading(w)
    tick(w)
    v = view(w, p)
    assert pm.get(w.store, p["id"])["prepared_at"], "it studied and planned at 22:04, with the market closed"
    q = v["study"]["questions"]
    assert [x["state"] for x in q] == ["done", "done", "none"] and "9 in 10" in q[0]["answer"] and "the page didn't open" in q[2]["answer"]
    assert len(w.pages) == 2 and "class list" in q[1]["answer"], "the web's questions on the web, the other by its people"
    asked = next(x[1] for x in w.asked if x[0] == "plan")
    assert "9 in 10 lost money" in asked and "couldn’t be found out" in asked, "the plan is made from all of it, what's missing too"
    paper = (w.engine.cfg["workspace"] + f"/missions/{p['flow']}/00-what-is-known.md")
    t = open(paper).read()
    assert "9 in 10 lost money" in t and "not found" in t and v["study"]["file"] == paper
    assert pm.get(w.store, p["id"])["tainted"], "a page's words are somebody else's"


def test_the_page_says_what_it_is_doing_and_never_nothing_counted_yet(w):
    p = trading(w)
    seen = []

    def during(_p, brief, rid):
        v = pm.view(w.store, pm.get(w.store, p["id"]), w.cfg, w.t, full=True, live=w.engine.live.get(p["id"]))
        seen.append((v["say"], {x["id"]: x["state"] for x in v["loop"]}, [q["state"] for q in v["study"]["questions"]]))
    w.on_run = during
    assert "Getting ready" in view(w, p)["say"]
    tick(w)
    say, loop, _qs = seen[0]
    assert say.startswith("Studying before it starts:") and "of 3 questions answered" in say
    assert loop["prepare"] == "now" and loop["next"] == "" and loop["goal"] == "done"
    v = view(w, p)
    assert "Nothing counted" not in v["say"] and [x["label"] for x in v["loop"]] == ["Goal", "Measure", "Limits", "Prepare", "What's next", "Act", "Sleep", "Look back"]
    assert "2 of 3" not in str(v["loop"][3]) and v["loop"][3]["sub"] == "3 of 3 questions answered"
    t = pm.text(v)
    assert "It studied:" in t and "Prepare" in t


def test_it_starts_from_the_plan_the_goal_has_already(w):
    g = goals.create(w.cfg, w.store, "Turn 5,000 into 80 lakh on the trading account", target="Trading account worth 80 lakh", due="",
                     plan=[{"kind": "do", "title": "Read the maths before placing any trade", "detail": "It means about 60% every trading day."},
                            {"kind": "do", "title": "Check whether any tested strategy came close"}])
    g = g["goal"]
    s = goals.steps(w.store, g["id"])[0]
    w.store.db.execute("UPDATE goal_steps SET state='done', result='The best 20-day return in any test was 11%.' WHERE id=?", (s["id"],))
    w.store.db.commit()
    p = trading(w)
    tick(w)
    asked = next(x[1] for x in w.asked if x[0] == "study")
    assert "Read the maths before placing any trade" in asked and "best 20-day return in any test was 11%" in asked and "Check whether any tested strategy" in asked
    v = view(w, p)
    assert v["study"]["goals"] == [{"id": g["id"], "title": g["title"]}] and "in Goals" in v["study"]["known"][0]


def test_a_goal_that_cannot_be_reached_is_said_first_and_plainly(w):
    p = trading(w)
    w.answers["plan"] = lambda: plan(reachable=False, reach_why="5,000 to 80 lakh in 15 trading days needs about 60% every day.", now=None)
    w.answers["next"] = lambda: nxt(pick="wait", reachable=False)
    w.go(2)
    v = view(w, p)
    assert "60% every day" in v["reach"] and "OUT OF REACH" in pm.text(v)
    qs = [a for a in v["waiting"] if a["kind"] == "question"]
    assert len(qs) == 1 and "rather aim for" in qs[0]["title"] and "60% every day" in qs[0]["sub"], "asked once"
    assert next(x["state"] for x in v["loop"] if x["id"] == "prepare") == "done"


def test_no_number_to_go_by_is_proposed_and_confirmed(w):
    p = trading(w)
    w.answers["plan"] = lambda: plan(count={"measure": "Account value, read from the broker each evening", "unit": "rupees", "to_n": 8000000}, now={"n": 5000, "source": "the broker"})
    tick(w)
    a = next(a for a in pm.asks(w.store, p["id"]) if a["kind"] == "measure")
    assert a["title"].startswith("Count it like this? Account value") and pm.get(w.store, p["id"])["to_n"] is None
    pm.answer(w.store, a["id"], True, now=w.t)
    q = pm.get(w.store, p["id"])
    assert q["to_n"] == 8000000 and q["unit"] == "rupees" and q["measure"].startswith("Account value")


def test_a_stop_in_the_middle_goes_on_from_there(w):
    p = trading(w)

    def cut(_p, brief, rid):
        raise asyncio.CancelledError
    w.on_run = cut
    with pytest.raises(asyncio.CancelledError):
        tick(w)
    w.on_run = None
    asked = len([x for x in w.asked if x[0] == "study"])
    w.t += 120
    w.open()
    tick(w)
    assert len([x for x in w.asked if x[0] == "study"]) == asked == 1, "its questions are kept"
    assert pm.get(w.store, p["id"])["prepared_at"] and len(study.rows(w.store, p["id"])) == 3


def test_one_that_was_waiting_for_the_market_studies_after_the_update(w):
    """0.116.0 left them asleep until the opening."""
    p = trading(w)
    pm._set(w.store, p["id"], next_look=NIGHT + 40000, look_why="Outside its hours")
    w.open()
    tick(w)
    assert pm.get(w.store, p["id"])["prepared_at"]


def test_without_a_web_search_its_people_answer_everything(w):
    p = trading(w)
    w.engine.look_up = None
    tick(w)
    assert not w.pages and len([b for b, _t in w.runs if b.startswith("Study for this goal")]) == 1
    assert "no web search on this computer" in next(x[1] for x in w.asked if x[0] == "study")
    assert all(q["where"] == "Its agents, here" for q in view(w, p)["study"]["questions"])


def test_a_later_step_can_look_something_up_first(w):
    p = trading(w, hours={})
    o = nxt()["options"]
    w.answers["next"] = lambda: nxt(options=[{**o[0], "look_up": ["What do option buyers pay in tax?", "x" * 900, "", "c", "d"]}])
    tick(w)
    brief = w.runs[-1][0]
    assert "Looked up on the web for this step" in brief and "9 in 10 lost money" in brief and "<found>" in brief and "00-what-is-known.md" in brief
    rows = [r for r in study.rows(w.store, p["id"]) if r["step_id"]]
    assert len(rows) == 2 and all(len(r["q"]) <= 301 for r in rows)
    w.go(0.01)
    assert view(w, p)["study"]["questions"][-1]["later"]


def test_answers_are_read_by_their_number():
    t = "Here it is.\n\n**Q2.** Eleven percent.\nFrom out.csv\n\nQ1: Nine in ten.\n\nQ9 nothing"
    assert study.split_answers(t, 3) == ["Nine in ten.", "Eleven percent.\nFrom out.csv", ""]
    assert study.split_answers("One answer for all.", 2) == ["One answer for all.", "Answered with the first question."]
    assert study.split_answers("", 2) == ["", ""]


def test_questions_are_read_field_by_field():
    q = study.read_questions('{"questions":[{"q":"A?","where":"WEB "},{"q":""},"x",{"q":"B?","where":"the moon","why":5}]}')
    assert q == [{"q": "A?", "why": "", "place": "web"}, {"q": "B?", "why": "5", "place": "here"}]
    assert study.read_questions('{"questions":[]}') is None and study.read_questions("no") is None


def test_the_paper_never_goes_through_a_link(w, tmp_path):
    p = trading(w)
    out = tmp_path / "elsewhere"
    out.mkdir()
    (tmp_path / "missions").mkdir()
    (tmp_path / "missions" / p["flow"]).symlink_to(out)
    assert study.paper(w.cfg, w.store, p, []) == "" and not list(out.iterdir())
    assert NOW
