"""The helping hand on a goal (agentos/goalguide.py): one next thing, Bento's part of it first."""
import json
import time

import pytest

from agentos import brief, company, goalguide as gg, goals as gm
from agentos.memory import Store


@pytest.fixture
def store(tmp_path):
    return Store(tmp_path / "a.db")


@pytest.fixture
def cfg():
    return {"providers": {}, "default_model": "x/y"}


def plan(cfg, store, steps, **over):
    day = lambda n: gm.today(time.time() + n * 86400)
    rows = [{**{k: v for k, v in s.items() if k != "in_days"}, "due": day(s["in_days"])} for s in steps]
    return gm.create(cfg, store, "Grow a channel about the sea", "1,000 people follow it", unit="followers", from_n=0, to_n=1000, plan=rows, company="none", **over)["goal"]


STEPS = [{"kind": "step", "title": "Open the channel", "in_days": 0},
         {"kind": "work", "title": "Write three scripts", "in_days": 1, "by": "bento"},
         {"kind": "step", "title": "Record the first one", "in_days": 3}]


def test_the_front_thing_is_the_persons_and_the_rest_is_what_comes_after(cfg, store):
    g = plan(cfg, store, STEPS)
    f = gg.focus(store, g)
    assert f["kind"] == "step" and f["step"]["title"] == "Open the channel"
    assert [(a["who"], a["title"]) for a in f["after"]] == [("bento", "Write three scripts"), ("you", "Record the first one")]


def test_a_name_is_offered_chosen_and_the_rest_made_with_it(cfg, store):
    g = plan(cfg, store, STEPS)
    s = gg.wants_prep(store, g)
    assert s["title"] == "Open the channel"
    gg.begin(store, g, s)
    assert gg.wants_prep(store, g) is None                       # it is being made: nobody starts a second one
    got = gg.read_prep(json.dumps({"say": "Five names, checked.", "choose": {"ask": "Which name?", "pick": 1, "because": "Easy to say.",
                       "options": [{"title": "Tide Notes", "why": "Calm"}, {"title": "Low Water", "why": "Short"}, {"title": "Low Water", "why": "twice"}]},
                       "ready": [], "yours": []}), s)
    assert [o["title"] for o in got["choose"]["options"]] == ["Tide Notes", "Low Water"]
    gg.keep(store, s["id"], got)
    assert gg.focus(store, g)["help"]["state"] == "choose"
    p = gg.chose(store, g["id"], s["id"], "")                    # you choose
    assert p["choice"] == "Low Water" and p["state"] == "asked" and gg.wants_prep(store, g)["id"] == s["id"]
    assert gg.pending(store, g, s) and gg.pending(store, g, s) is None and gg.wants_prep(store, g) is None
    assert "They chose: Low Water" in gg.prep_prompt(store, g, s, cfg, p)
    gg.keep(store, s["id"], gg.read_prep(json.dumps({"say": "All ready.", "choose": None, "minutes": 10,
            "ready": [{"title": "Description", "text": "Stories from the shore."}],
            "yours": [{"text": "Open the page and sign in", "link": "https://www.youtube.com/create_channel"}, {"text": "x", "link": "javascript:alert(1)"}]}), s))
    h = gg.focus(store, g)["help"]
    assert h["state"] == "ready" and h["choice"] == "Low Water" and h["yours"][0]["link"].startswith("https://") and h["yours"][1]["link"] == ""
    assert any("Bento's pick" in x["text"] for x in gm.log(store, g["id"]))


def test_others_are_asked_for_with_what_was_said(cfg, store):
    g = plan(cfg, store, STEPS)
    s = gg.wants_prep(store, g)
    gg.begin(store, g, s)
    gg.keep(store, s["id"], {"say": "", "choose": {"ask": "Which?", "options": [{"title": "Aa", "why": ""}, {"title": "Bb", "why": ""}], "pick": 0, "because": ""}})
    p = gg.again(store, g["id"], s["id"], "Shorter please")
    assert "Shorter please" in p["words"] and "Not these: Aa, Bb" in p["words"]


def test_a_question_gets_a_recommendation_from_its_own_answers(cfg, store):
    s = {"kind": "question", "options": ["Hindi", "English", "Both"]}
    assert gg.read_prep('{"advice":"english","because":"Most of it is watched in English."}', s)["advice"] == "English"
    assert gg.read_prep('{"advice":"Tamil","because":""}', s) is None
    assert gg.read_prep("no idea", s) is None


def test_it_fails_quietly_and_tries_once_more(cfg, store):
    g, now = plan(cfg, store, STEPS), time.time()
    s = gg.wants_prep(store, g)
    gg.begin(store, g, s, now=now)
    gg.keep(store, s["id"], None, now)
    assert gg.focus(store, g)["help"] is None and gg.wants_prep(store, g, now + 5) is None
    assert gg.wants_prep(store, g, now + gg.RETRY_S + 5)
    gg.begin(store, g, s, now=now + 1000)
    gg.keep(store, s["id"], None, now + 1000)
    assert gg.wants_prep(store, g, now + 1000 + 2 * gg.RETRY_S) is None


def test_the_brief_offers_the_same_choice_and_takes_it(cfg, store):
    g = plan(cfg, store, STEPS)
    gm.file_due(store)
    s = gg.wants_prep(store, g)
    gg.begin(store, g, s)
    gg.keep(store, s["id"], {"say": "", "choose": {"ask": "Which name?", "options": [{"title": "Tide Notes", "why": "Calm"}, {"title": "Low Water", "why": ""}], "pick": 0, "because": "Calm."}})
    assert gg.to_brief(store, g, s["id"])
    it = next(i for i in store.brief_items(open_only=True) if i["key"] == "goal:" + s["id"])
    assert it["options"] == ["Tide Notes", "Low Water"] and "Bento would take Tide Notes" in it["body"]
    n = len(store.brief_items(open_only=True))
    gm.file_due(store)
    assert len(store.brief_items(open_only=True)) == n
    it = brief.act(store, it["id"], "decide", "Low Water")
    assert gm.brief_acted(cfg, store, it, "decide", "Low Water")["look"] == "prep"
    assert gg.preps(store, g["id"])[s["id"]]["choice"] == "Low Water"
    assert next(x for x in gm.steps(store, g["id"]) if x["id"] == s["id"])["state"] == "todo"      # choosing a name isn't opening the channel


def _company(cfg, store, name):
    company.create(cfg, store, name, "Letters for small shops", "", surface="gui")
    return cfg["company"]["id"]


def test_who_does_it_is_checked_against_what_is_here_and_settled_by_the_person(cfg, store):
    _company(cfg, store, "Paper & Co")
    assert gg.read_fit(cfg, {"verdict": "can", "company": "Nobody Ltd", "why": "x"}) is None
    f = gg.read_fit(cfg, {"verdict": "add", "company": "paper & co", "why": "They write, nobody films.",
                          "missing": [{"title": "Video editor", "does": "Cuts and captions each video.", "department": "Studio"}]})
    assert f["verdict"] == "add" and "video editor" in f["say"]
    g = plan(cfg, store, STEPS)
    gg.keep_fit(store, g["id"], f)
    assert gg.focus(store, gm.get(store, g["id"]))["kind"] == "fit"
    got = gg.settle(cfg, store, g["id"], "add")
    assert "video-editor" in got["said"] and store.get_subagent("video-editor")
    assert gm.get(store, g["id"])["company"] == cfg["company"]["id"]
    assert gg.focus(store, gm.get(store, g["id"]))["kind"] == "step"


def test_a_company_of_its_own_is_made_only_on_a_yes(cfg, store):
    old = _company(cfg, store, "Paper & Co")
    f = gg.read_fit(cfg, {"verdict": "new", "why": "None films.", "name": "Tide Studio", "about": "Makes videos about the sea",
                          "missing": [{"title": "Script writer", "does": "Writes each script.", "department": "Writing"}]})
    g = plan(cfg, store, STEPS)
    gg.keep_fit(store, g["id"], f)
    assert len(company.companies(cfg)) == 1
    got = gg.settle(cfg, store, g["id"], "new")
    assert cfg["company"]["name"] == "Tide Studio" and got["opened"] == cfg["company"]["id"] != old
    assert gm.get(store, g["id"])["company"] == got["opened"] and store.get_subagent("script-writer")


def test_use_this_one_is_an_answer(cfg, store):
    cid = _company(cfg, store, "Paper & Co")
    g = plan(cfg, store, STEPS)
    gg.keep_fit(store, g["id"], gg.read_fit(cfg, {"verdict": "add", "company": "Paper & Co", "why": "",
                                                  "missing": [{"title": "Editor", "does": "Cuts it.", "department": ""}]}))
    gg.settle(cfg, store, g["id"], "keep")
    assert gm.get(store, g["id"])["company"] == cid and not store.get_subagent("editor")
    with pytest.raises(gm.GoalError):
        gg.settle(cfg, store, g["id"], "sell")


def test_a_wish_is_narrowed_down_with_a_recommendation():
    c = gg.read_clear(json.dumps({"open": True, "ask": [{"q": "How much is there?", "why": "It decides the way", "choices": ["Under 1,000", "More"], "pick": 7, "because": "Only you know"},
                                                        {"q": ""}, "x"]}))
    assert c["open"] and len(c["ask"]) == 1 and c["ask"][0]["pick"] == -1
    w = gg.read_ways(json.dumps({"ways": [{"title": "Save a set part each month", "how": "It goes out on payday."}, {"title": "A side job", "how": "Two evenings."}, {"title": "no how"}],
                                 "pick": 1, "because": "You have evenings.", "honest": ""}))
    assert len(w["ways"]) == 2 and w["pick"] == 1
    assert gg.read_ways('{"ways":[{"title":"One","how":"x"}]}') is None
    t = gg.said_so_far("Grow my money", "", "", [{"q": "How much?", "a": "500"}, {"q": "Risk?", "a": ""}], "Save each month")
    assert "How much? 500" in t and "left it to you" in t and "Save each month" in t


def test_work_cut_off_by_a_stop_is_done_again(cfg, store):
    g = plan(cfg, store, STEPS)
    gg.begin(store, g, gg.wants_prep(store, g))
    assert gg.wants_prep(store, g) is None and gg.unstick(store) == 1 and gg.wants_prep(store, g)


def test_removing_a_goal_takes_its_preparations(cfg, store):
    g = plan(cfg, store, STEPS)
    gg.begin(store, g, gg.wants_prep(store, g))
    gm.remove(store, g["id"])
    assert not gg.preps(store, g["id"])


def test_the_terminal_shows_what_is_ready_and_takes_a_pick(tmp_path, capsys, monkeypatch):
    from types import SimpleNamespace as NS

    from agentos import __main__ as cli, goalguide as gg, goals as gm
    from agentos.memory import Store
    s = Store(tmp_path / "t.db")
    g = gm.create({}, s, "A calm channel", company="none", plan=[{"title": "Pick a name", "due": gm.today()}])["goal"]
    sid = gm.steps(s, g["id"])[0]["id"]
    gg.begin(s, gm.get(s, g["id"]), gm.steps(s, g["id"])[0])
    gg.keep(s, sid, {"choose": {"ask": "Which name do you want?", "pick": 0, "options": [{"title": "Quiet Orbit", "why": "short"}, {"title": "Pale Dot", "why": ""}]}})
    monkeypatch.setattr(cli, "_open_store", lambda u="": ({}, s))
    base = dict(user="", day="", target="", step=None, note="", yes=True)
    cli._goals_cli(NS(action="today", rest=[], **base))
    out = capsys.readouterr().out
    assert "Which name do you want?" in out and "Bento would take this one" in out and "bento goals pick" in out
    cli._goals_cli(NS(action="pick", rest=["calm", "2"], **base))
    assert "Pale Dot" in capsys.readouterr().out
    assert gg.preps(s, g["id"])[sid]["state"] == "asked"


def test_the_lead_is_told_to_help_and_not_to_hand_out_tasks(tmp_path):
    from agentos import goals as gm
    from agentos.memory import Store
    s = Store(tmp_path / "t.db")
    assert "YOUR job to find the ways" in gm.line({}, s, "I want to grow my money over the next year")
    g = gm.create({}, s, "A calm channel", company="none", plan=[{"title": "Pick a name", "due": gm.today()}])["goal"]
    said = gm.line({}, s, "which language?", gm.chat(s, g["id"]))
    assert "HELP, don't assign" in said and "Pick a name" in said


def test_a_hand_over_that_failed_is_not_done():
    import asyncio

    from agentos.tools import Toolbox

    class F:
        async def run_subagent(self, *a, **k):
            return {"status": "error", "content": "", "fault": "it could not connect", "model": "codex/default", "run_id": "r"}

    class St:
        def get_subagent(self, n):
            return {"name": n}
    t = Toolbox.__new__(Toolbox)
    t.fabric, t.store, t.cfg, t.broadcast = F(), St(), {}, None
    out = asyncio.run(t.delegate("nora", "which language?"))
    assert out.startswith("[error] nora didn't answer: it could not connect") and "yourself now" in out
