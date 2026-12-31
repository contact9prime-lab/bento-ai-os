"""A mission that acts within amounts (pursuitallow.py), is woken by what it watches (pursuitwatch.py) and
practises on paper first: part A3 of docs/design/missions-that-work-by-themselves.md.

A yes given in advance covers one exact kind of call. Everything here tries to get something past it.
"""
import asyncio
import json
import os
import time
from types import SimpleNamespace

import pytest

from agentos import policy, pursuit as pm, pursuitallow as pa, pursuitwatch as pw
from agentos.policy import PDP, Principal
from agentos.tools import Toolbox
from tests.test_pursuit import DAY, HOUR, MIN, World, nxt, start

ORDER = {"symbol": "ACME", "side": "buy", "quantity": 2, "limit_price": 10.5, "account": "main"}
TOOL = "mcp_broker_place_order"
WHO = ("subagent", "researcher")


@pytest.fixture()
def w(tmp_path, monkeypatch):
    w = World(tmp_path)
    monkeypatch.setattr(pm, "time", SimpleNamespace(time=lambda: w.t))
    w.went = []

    async def carry(aid):
        a = pm.ask_get(w.store, aid)
        assert pm.begin(w.store, aid, w.t)
        w.went.append(a["args"])
        pm.finish(w.store, aid, True, "filled", w.t)
        return "filled"
    monkeypatch.setitem(pm.CARRY, 0, carry) if isinstance(pm.CARRY, dict) else monkeypatch.setattr(pm, "CARRY", [carry])
    return w


def money(w, **kw):
    p = start(w, title="Grow a small account", target="500", unit="dollars", from_n=100, to_n=500, risks=["money"], paper=False, **kw)
    pm.start_step(w.store, p, pm.read_next(json.dumps(nxt())), w.t)
    return p


def call(w, p, args=None, tool=TOOL, level="risky", **kw):
    """What the agent loop does with one call. The words the agent hears."""
    r = pm.held(w.store, p["flow"], tool, dict(ORDER if args is None else args), level, WHO, **kw)
    return asyncio.run(pm.CARRY[0](r[len(pm.GO):])) if r.startswith(pm.GO) else r


def allow(w, p, args=None, tool=TOOL, **spec):
    call(w, p, args, tool)
    a = pm.asks(w.store, p["id"])[-1]
    got = pa.make(w.store, a["id"], {"amount": ["quantity", "limit_price"], "change": ["symbol"], "each": 30, "day": 60, "times": 5, **spec}, w.t)
    pm.answer(w.store, a["id"], False, now=w.t)                       # the one on the card isn't what is tested
    return got


# ---- what a call is made of

def test_a_call_is_read_into_parts_and_an_amount():
    s = pa.suggest(TOOL, ORDER, "money")
    assert s["amount"] == ["quantity", "limit_price"] and s["now"] == 21 and not s["change"]
    s = pa.suggest("mcp_ads_create_campaign", {"campaign": {"name": "Spring", "budget": "250", "text": "Come by"}}, "money")
    assert s["amount"] == ["campaign.budget"] and s["now"] == 250 and s["change"] == ["campaign.text"]
    s = pa.suggest(TOOL, {"symbol": "ACME", "quantity": 2, "order_type": "market"}, "money")
    assert s["amount"] == [] and s["now"] is None, "a market order says no price, so nobody can say what it costs"


@pytest.mark.parametrize("v", ["2 shares", "1e999", "-3", 0, "nan", None, True, [2], "2,000"])
def test_an_amount_that_isnt_plainly_a_number_cant_be_read(v):
    assert pa.amount_of({**ORDER, "quantity": v}, ["quantity", "limit_price"]) is None


# ---- inside the amounts it goes, once, and is counted

def test_inside_the_amounts_it_is_done_without_asking(w):
    p = money(w)
    a = allow(w, p)
    assert call(w, p) == "filled" and call(w, p, {**ORDER, "symbol": "BOLT"}) == "filled"
    assert len(w.went) == 2 and not pm.asks(w.store, p["id"])
    assert pa.used(w.store, a["id"]) == (42.0, 2)
    v = pm.view(w.store, pm.get(w.store, p["id"]), w.cfg, w.t, full=True)["allows"][0]
    assert "42 of 60 used today" in v["today"] and "30 each" in v["words"] and "account main" in v["words"]


@pytest.mark.parametrize("args, why", [
    ({"account": "savings"}, "account is savings, and you allowed main"),
    ({"side": "sell"}, "side is sell"),
    ({"quantity": 3}, "over your 30 for one"),
    ({"quantity": "two"}, "can't read what it costs"),
    ({"leverage": 5}, "a part you haven't seen: leverage"),
])
def test_anything_else_asks_and_says_why(w, args, why):
    p = money(w)
    allow(w, p)
    assert call(w, p, {**ORDER, **args}).startswith("[held]") and not w.went
    assert why in pm.asks(w.store, p["id"])[-1]["body"]


def test_why_it_asks_after_all_is_said_beside_its_yes(w):
    from agentos import goalmission as gm
    p = money(w)
    allow(w, p)
    call(w, p, {**ORDER, "quantity": 3})
    s = pm.step(w.store, pm.asks(w.store, p["id"])[-1]["step_id"])
    assert "over your 30 for one" in gm.brief(w.store, pm.get(w.store, p["id"]), s, w.t)["line"]


def test_a_kept_part_left_out_asks(w):
    p = money(w)
    allow(w, p)
    assert call(w, p, {k: v for k, v in ORDER.items() if k != "account"}).startswith("[held]") and not w.went


def test_the_day_and_the_total_and_the_times_are_ceilings(w):
    p = money(w)
    allow(w, p, day=50, total=70, times=3)
    assert call(w, p) == "filled" and call(w, p, {**ORDER, "symbol": "BOLT"}) == "filled"
    assert "50 a day" in _why(w, p, "CORE")                                       # 63 would pass 50
    w.t += DAY
    pm.start_step(w.store, p, pm.read_next(json.dumps(nxt())), w.t)
    assert call(w, p, {**ORDER, "symbol": "DELL"}) == "filled"                    # a new day
    assert "70 in all" in _why(w, p, "EAST")
    q = allow(w, p, tool="mcp_broker_pay_fee", times=1)
    assert call(w, p, tool="mcp_broker_pay_fee") == "filled" and "1 times today" in _why(w, p, "FOLD", "mcp_broker_pay_fee") and q["times_day"] == 1


def _why(w, p, symbol, tool=TOOL):
    assert call(w, p, {**ORDER, "symbol": symbol}, tool).startswith("[held]")
    return pm.asks(w.store, p["id"])[-1]["body"]


def test_two_at_once_cannot_both_fit_under_one_ceiling(w):
    """The amount is counted as the call is kept, not when it comes back."""
    p = money(w)
    allow(w, p, day=30)
    first = pm.held(w.store, p["flow"], TOOL, dict(ORDER), "risky", WHO)
    assert first.startswith(pm.GO)
    assert pm.held(w.store, p["flow"], TOOL, {**ORDER, "symbol": "BOLT"}, "risky", WHO).startswith("[held]")


def test_the_same_order_twice_in_one_step_is_one(w):
    p = money(w)
    allow(w, p)
    assert call(w, p) == "filled" and "isn't done twice" in call(w, p) and len(w.went) == 1


def test_posts_a_day_still_holds_over_a_standing_yes(w):
    p = start(w, risks=["post"], limits={"sends_day": 1})
    post = {"channel": "studio", "text": "Come by on Thursday"}
    allow(w, p, post, "mcp_social_post", amount=[], change=["text"], times=9)
    w.store.db.execute("DELETE FROM pursuit_asks")
    assert call(w, p, post, "mcp_social_post") == "filled"
    assert "limit is at most 1" in call(w, p, {**post, "text": "Again"}, "mcp_social_post") and len(w.went) == 1


# ---- what can never be allowed in advance

def test_what_bento_always_asks_cant_be_allowed(w):
    p = start(w, risks=["message"])
    for tool, args in (("mail_send", {"to": "bo@example.org", "body": "hi"}), ("device_set", {"machine": "pi", "item": "gpio.17", "value": "on"})):
        assert not pa.can(tool, "message") and call(w, p, args, tool).startswith("[held]")
        a = pm.asks(w.store, p["id"])[-1]
        assert "allow" not in pm.ask_view(p, a, w.t)
        with pytest.raises(pm.PursuitError, match="asks about this every time"):
            pa.make(w.store, a["id"], {}, w.t)


def test_money_without_an_amount_cant_be_allowed(w):
    p = money(w)
    call(w, p)
    a = pm.asks(w.store, p["id"])[0]
    for spec, why in (({}, "what it costs"), ({"amount": ["symbol"]}, "what it costs"), ({"amount": ["quantity", "limit_price"]}, "the most one may cost"),
                      ({"amount": ["quantity", "limit_price"], "each": 30, "day": 20}, "can't be less")):
        with pytest.raises(pm.PursuitError, match=why):
            pa.make(w.store, a["id"], spec, w.t)
    assert not pa.listing(w.store, p["id"])


def test_a_step_that_needs_typed_words_is_never_covered(w):
    p = money(w)
    allow(w, p)
    assert call(w, p, typed=True).startswith("[held]") and not w.went


def test_another_mission_gets_nothing_from_it(w):
    p = money(w)
    allow(w, p)
    q = start(w, title="Another account", risks=["money"], paper=False)
    assert call(w, q).startswith("[held]") and not w.went


def test_taken_back_it_asks_again(w):
    p = money(w)
    a = allow(w, p)
    assert pa.off(w.store, p["id"], a["id"], now=w.t) and not pa.off(w.store, p["id"], a["id"], now=w.t)
    assert call(w, p).startswith("[held]")
    assert "You took back" in pm.log(w.store, p["id"], 9, "you")[0]["text"]


def test_no_agent_tool_touches_any_of_this():
    from agentos import parts
    src = open(parts.__file__).read()
    assert "pursuitallow" not in src and "set_paper" not in src and "set_floor" not in src


def test_a_stop_before_it_went_means_it_didnt_and_after_is_asked(w):
    p = money(w)
    allow(w, p)
    kept = pm.held(w.store, p["flow"], TOOL, dict(ORDER), "risky", WHO)[len(pm.GO):]
    going = pm.held(w.store, p["flow"], TOOL, {**ORDER, "symbol": "BOLT"}, "risky", WHO)[len(pm.GO):]
    pm.begin(w.store, going, w.t)
    assert not pm.approved(w.store), "one allowed in advance is never picked up by the minute's look"
    w.open().engine.boot()
    assert pm.ask_get(w.store, kept)["state"] == "expired" and pm.ask_get(w.store, going)["state"] == "unsure"
    assert pa.used(w.store, pa.listing(w.store, p["id"])[0]["id"]) == (21.0, 1), "one nobody knows about still counts"


# ---- the stop on a balance

def _balance(w, p, n, at=None):
    pw.saw(w.store, p["flow"], "mcp_broker_account", {"account": "main"}, json.dumps({"data": {"equity": n, "id": 9}}), WHO, w.t if at is None else at)
    return pw.reads(w.store, p["id"])[0]


def test_at_the_stop_every_money_yes_is_taken_back(w):
    p = money(w)
    allow(w, p)
    r = _balance(w, p, 98)
    assert list(r["numbers"]) == ["data.equity"], "an id is not a balance"
    pa.set_floor(w.store, p["id"], r["id"], "data.equity", 80, w.t)
    p = pm.get(w.store, p["id"])

    async def read(_r):
        return {"data.equity": w.equity}, ""
    w.equity = 95
    assert asyncio.run(pa.floor_ok(w.store, p, read, w.t)) == ""
    w.equity = 79
    assert asyncio.run(pa.floor_ok(w.store, p, read, w.t)) == "", "read a moment ago"
    w.t += 6 * MIN
    assert "at your stop of 80" in asyncio.run(pa.floor_ok(w.store, p, read, w.t))
    assert not pa.listing(w.store, p["id"]) and "at your stop of 80" in pm.log(w.store, p["id"], 9, "limit")[0]["text"]


def test_a_balance_that_cant_be_read_asks_the_person(w):
    p = money(w)
    allow(w, p)
    r = _balance(w, p, 98)
    pa.set_floor(w.store, p["id"], r["id"], "data.equity", 80, w.t)
    w.t += 6 * MIN

    async def broken(_r):
        return None, "the broker didn't answer"
    why = asyncio.run(pa.floor_ok(w.store, pm.get(w.store, p["id"]), broken, w.t))
    aid = pm.held(w.store, p["flow"], TOOL, dict(ORDER), "risky", WHO)[len(pm.GO):]
    assert "couldn't read your balance" in why and pm.to_person(w.store, aid, why, w.t).startswith("[held]")
    a = pm.asks(w.store, p["id"])[-1]
    assert a["id"] == aid and "the broker didn't answer" in a["body"] and pa.listing(w.store, p["id"]), "nothing is taken back for a read that failed"


# ---- on paper

def test_money_starts_on_paper_and_nothing_leaves(w):
    p = start(w, title="Grow a small account", unit="dollars", from_n=100, to_n=500, risks=["money"])
    assert p["paper"] and not start(w)["paper"]
    s = pm.start_step(w.store, p, pm.read_next(json.dumps(nxt())), w.t)
    said = call(w, p)
    assert said.startswith("[on paper]") and "NOT sent" in said and not w.went and not pm.asks(w.store, p["id"])
    assert pm.step(w.store, s["id"])["paper"] == 1 and "1 order on paper" in pa.paper_words(w.store, p["id"])
    assert "MONEY IS ON PAPER" in pm.state_text(w.store, pm.get(w.store, p["id"]), w.t)
    assert call(w, p, {"to": "bo", "text": "hi"}, "mcp_chat_send_message").startswith("[held]"), "only money is practised"


def test_paper_and_real_numbers_are_never_in_one_line(w):
    p = start(w, title="Grow a small account", unit="dollars", from_n=100, to_n=500, risks=["money"])
    pm.measured(w.store, p, 510, "practice book", w.t)
    p = pm.get(w.store, p["id"])
    assert "510 of 500 dollars on paper" in pm.standing(p, [], w.t)["words"]
    p = pa.set_paper(w.store, p["id"], False, w.t)
    assert p["now_n"] == 100 and [x["n"] for x in pm.points(w.store, p["id"])] == [100] and "on paper" not in pm.standing(p, [], w.t)["words"]
    p = pa.set_paper(w.store, p["id"], True, w.t)
    assert p["now_n"] == 510


def test_reached_on_paper_asks_and_isnt_reached(w):
    p = start(w, title="Grow a small account", unit="dollars", from_n=100, to_n=500, risks=["money"])
    pm.measured(w.store, p, 510, "practice book", w.t)
    pm._set(w.store, p["id"], prepared_at=w.t)
    asyncio.run(w.engine.look(p["id"]))
    p = pm.get(w.store, p["id"])
    a, = pm.asks(w.store, p["id"])
    assert p["state"] == "active" and a["kind"] == "real" and "Each real order asks you first" in a["body"]
    pm.answer(w.store, a["id"], False, now=w.t)
    pa.ask_real(w.store, p, w.t + HOUR)
    assert pm.get(w.store, p["id"])["paper"] and not pm.asks(w.store, p["id"]), "a no isn't asked again the same week"
    pa.ask_real(w.store, p, w.t + 8 * DAY)
    pm.answer(w.store, pm.asks(w.store, p["id"])[0]["id"], True, now=w.t + 8 * DAY)
    p = pm.get(w.store, p["id"])
    assert not p["paper"] and p["now_n"] == 100 and call(w, p).startswith("[held]"), "real money still asks for each"


def test_a_practice_result_never_reaches_the_goal(w):
    from agentos import goals as gm
    g = gm.create(w.cfg, w.store, "Grow it", target="500", due="", unit="dollars", from_n=100, to_n=500, plan=[{"title": "Read prices", "by": "bento"}])["goal"]
    p = start(w, title="Grow a small account", unit="dollars", from_n=100, to_n=500, risks=["money"], goal_id=g["id"])
    pm.measured(w.store, p, 300, "practice book", w.t)
    assert gm.get(w.store, g["id"])["now_n"] in (None, 100)


# ---- what wakes it

class Hands:
    def __init__(self, **kw):
        self.n, self.words, self.uid, self.why = 100, "Open at nine", "", ""
        self.__dict__.update(kw)

    async def read(self, r):
        return (None, self.why) if self.why else ({"data.equity": self.n}, "")

    async def page(self, url):
        return ("", self.why) if self.why else (self.words, "")

    async def mail(self, who):
        return self.uid, self.why


def _asleep(w, **kw):
    p = money(w)
    pm._set(w.store, p["id"], next_look=w.t + 5 * DAY, prepared_at=w.t)
    return pm.get(w.store, p["id"])


def _watch(w, h):
    n = asyncio.run(w.engine.watch(h))
    w.t += 20 * MIN
    return n


def test_only_a_closed_set_can_be_watched(w):
    p = _asleep(w)
    r = _balance(w, p, 100)
    got = pw.clean(w.cfg, w.store, p, [
        {"kind": "number", "number": f"{r['id']}:data.equity", "when": "below", "than": 90, "why": "It is losing"},
        {"kind": "number", "number": "nope:x", "when": "below", "than": 90}, {"kind": "number", "number": f"{r['id']}:data.equity", "when": "near", "than": 90},
        {"kind": "shell", "cmd": "ls"}, {"kind": "file", "path": "../../etc/passwd"}, {"kind": "file", "path": ".ssh/id"}, {"kind": "file", "path": "/etc/hosts"},
        {"kind": "page", "url": "http://10.0.0.1/"}, {"kind": "page", "url": "file:///etc/hosts"}, {"kind": "job", "name": p["flow"]}, {"kind": "mail", "from": "anybody at all"},
        {"kind": "file", "path": "sheets/names.csv"}, {"kind": "mail", "from": "Dana@example.org"}, "x", None])
    assert [(x["kind"], list(x["spec"].values())[0]) for x in got] == [("number", r["id"]), ("file", "sheets/names.csv"), ("mail", "dana@example.org")]
    assert pw.words_of(got[0]) == "data equity main in Broker going below 90"


def test_a_number_crossing_its_line_wakes_it_once(w):
    p = _asleep(w)
    r = _balance(w, p, 100)
    pw.replace(w.store, p["id"], pw.clean(w.cfg, w.store, p, [{"kind": "number", "number": f"{r['id']}:data.equity", "when": "below", "than": 90}]), w.t)
    h = Hands(n=100)
    assert _watch(w, h) == 0
    h.n = 95
    assert _watch(w, h) == 0
    h.n = 88
    assert _watch(w, h) == 1
    p = pm.get(w.store, p["id"])
    assert p["next_look"] <= w.t and "is 88, below 90" in p["look_why"] and not pw.listing(w.store, p["id"])
    assert len(w.asked) == 0, "no AI was asked to watch"


def test_a_file_a_page_a_job_and_a_mail_wake_it(w, tmp_path):
    (tmp_path / "names.csv").write_text("a\n")
    w.store.save_flow({"name": "weekly-count", "mission": "x", "roster": [], "enabled": 1})
    h = Hands()
    for spec, change in (({"kind": "file", "path": "names.csv"}, lambda: (tmp_path / "names.csv").write_text("a\nb\n")),
                         ({"kind": "page", "url": "https://example.org/hours"}, lambda: setattr(h, "words", "Open at ten")),
                         ({"kind": "job", "name": "weekly-count"}, lambda: w.store.fabric_run_finish(w.store.fabric_run_start("flow", "weekly-count", "x", flow="weekly-count"), "ok", output="done")),
                         ({"kind": "mail", "from": "dana@example.org"}, lambda: setattr(h, "uid", "77"))):
        p = _asleep(w)
        rows = pw.clean(w.cfg, w.store, p, [spec])
        assert rows, spec
        pw.replace(w.store, p["id"], rows, w.t)
        assert _watch(w, h) == 0 and _watch(w, h) == 0, f"{spec}: nothing changed"
        change()
        assert _watch(w, h) == 1, spec
        pm.set_state(w.store, p["id"], "ended")


def test_what_cant_be_watched_is_said_and_it_still_wakes_by_itself(w):
    p = _asleep(w)
    r = _balance(w, p, 100)
    pw.replace(w.store, p["id"], pw.clean(w.cfg, w.store, p, [{"kind": "number", "number": f"{r['id']}:data.equity", "when": "below", "than": 90}]), w.t)
    at = p["next_look"]
    for _ in range(pw.GIVE_UP + 2):
        _watch(w, Hands(why="signed out"))
    lines = pm.log(w.store, p["id"], 50, "limit")
    assert len(lines) == 1 and "can't watch" in lines[0]["text"] and "signed out" in lines[0]["text"] and pm.get(w.store, p["id"])["next_look"] == at


def test_it_chooses_what_wakes_it_when_it_decides_and_the_page_says_so(w, tmp_path):
    p = start(w)
    w.answers["next"] = lambda: nxt(wake_if=[{"kind": "file", "path": "names.csv", "why": "Dana updates it"}])
    asyncio.run(w.engine.tick())
    v = pm.view(w.store, pm.get(w.store, p["id"]), w.cfg, w.t, full=True)
    assert "Names.csv changing" in v["wakes"]
    assert '"wake_if"' in [x[1] for x in w.asked if x[0] == "next"][0]


# ---- one step never uses up the day

def test_a_step_past_its_share_is_told_once_to_finish(w):
    p = start(w)
    s = pm.start_step(w.store, p, pm.read_next(json.dumps(nxt())), w.t)
    rid = w.store.fabric_run_start("flow", p["flow"], "x", flow=p["flow"])
    kid = w.store.fabric_run_start("delegate", "researcher", "x", parent_run=rid)
    pm.step_set(w.store, s["id"], run_id=rid)
    assert pm.heavy(w.store, p, w.t) is None
    w.store.fabric_run_finish(kid, "ok", output="x", tokens_in=700_000, tokens_out=10)
    assert pm.heavy(w.store, p, w.t)["id"] == s["id"] and pm.heavy(w.store, p, w.t) is None
    assert "its share for one step" in pm.log(w.store, p["id"], 9, "limit")[0]["text"]


# ---- the one folder

def test_after_reading_the_web_a_mission_still_saves_its_notes_and_nothing_else(w, tmp_path):
    """Three agents waited minutes for a yes to save notes in the folder the person had given them."""
    from agentos import pursuitfree
    p = start(w)
    pursuitfree.off(w.store, p["flow"])                                # where the sandbox works a goal starts with that yes: here is what holds without it
    pdp = PDP(w.cfg, w.store)
    tb = Toolbox(w.cfg, w.store)
    taint = [{"tool": "fetch_url", "source": "https://example.org"}]

    def ask(path, flow=p["flow"], tool="write_file", who=Principal("subagent", "researcher")):
        return pdp.decide_tool(who, tool, {"path": path, "content": "x"}, "risky", base_risk=tb.base_risk(tool, {"path": path, "content": "x"}), surface="task", taint=taint, flow=flow)
    good = f"missions/{p['flow']}/notes.md"
    assert ask(good).effect == "allow" and ask(str(tmp_path / good)).effect == "allow"
    for bad in ("notes.md", f"missions/{p['flow']}/../other/notes.md", f"missions/{p['flow']}/.hidden/a.md", f"missions/{p['flow']}/run.sh", f"missions/{p['flow']}/page.htmlx", "missions/another/notes.md"):
        d = ask(bad)
        assert d.effect == "ask" and d.rule == "taint", bad
    assert ask(good, flow="").rule == "taint" and ask(good, flow="another").rule == "taint"
    os.makedirs(tmp_path / "missions" / p["flow"], exist_ok=True)
    os.symlink(tmp_path, tmp_path / "missions" / p["flow"] / "out")
    assert ask(f"missions/{p['flow']}/out/notes.md").rule == "taint", "a link out of the folder is out of the folder"
    # with the yes to run its own code, saving a script in its own folder is part of it, and still nothing outside that folder
    script = f"missions/{p['flow']}/run.sh"
    pursuitfree.on(w.store, p["flow"])
    assert ask(script).effect == "allow"
    for bad in ("run.sh", f"missions/{p['flow']}/../other/run.sh", f"missions/{p['flow']}/.hidden/run.sh", f"missions/{p['flow']}/out/run.sh", f"missions/{p['flow']}/page.htmlx", "missions/another/run.sh"):
        assert ask(bad).rule == "taint", bad
    assert ask(script, flow="").rule == "taint" and ask(script, flow="another").rule == "taint"
    w.cfg["security"] = {"taint": "strict"}
    assert ask(good).effect == "deny" and ask(script).effect == "deny", "strict still refuses, whatever was said yes to"
    w.cfg["security"] = {}
    pm.set_state(w.store, p["id"], "paused")
    assert ask(good).rule == "taint"


# ---- through the real agent, gate and server code

class Broker:
    """A connected service: one tool that reads, one that spends."""

    def __init__(self):
        self.orders, self.equity, self.broken = [], 100, False

    def resolve(self, name):
        return {"mcp_broker_account": ("broker", "account"), TOOL: ("broker", "place_order")}.get(name)

    def hint_reads(self, server, tool):
        return tool == "account"

    async def call(self, server, tool, args, context=None):
        if tool == "account":
            return "[error] signed out" if self.broken else json.dumps({"data": {"equity": self.equity}})
        self.orders.append(dict(args))
        return json.dumps({"status": "filled", "order": len(self.orders)})


@pytest.fixture()
def live(tmp_path, monkeypatch):
    from agentos import server
    from agentos.agent import Agent
    w = World(tmp_path)
    w.t = time.time()
    tb = Toolbox(w.cfg, w.store)
    tb.mcp = w.broker = Broker()
    tb.pdp = PDP(w.cfg, w.store)
    told = []

    async def tell(ev, uid=""):
        told.append(ev)
    monkeypatch.setattr(server, "state", {"store": w.store, "cfg": w.cfg, "toolbox": tb, "broadcast_user": tell})
    monkeypatch.setattr(pm, "CARRY", [server._pursuit_carry])
    w.p = money(w)

    def agent(taint=()):
        async def nobody(*a, **k):
            raise AssertionError("nobody was to be asked by a card")

        async def quiet(ev):
            return None
        ag = Agent(w.cfg, tb, "x", quiet, nobody, principal=Principal(*WHO), surface="task", flow=w.p["flow"])
        ag.taint.extend(taint)
        return ag
    w.agent = agent
    w.do = lambda name, args, taint=(): asyncio.run(agent(taint).call_tool(name, dict(args), offered=True))[:2]
    return w


def test_the_whole_way_an_order_goes(live):
    w = live
    web = [{"tool": "fetch_url", "source": "https://example.org"}]
    out, _ = w.do("mcp_broker_account", {})
    assert "100" in out and pw.reads(w.store, w.p["id"])[0]["numbers"] == {"data.equity": 100}
    out, ok = w.do(TOOL, ORDER, web)
    assert out.startswith("[held]") and not w.broker.orders
    a, = pm.asks(w.store, w.p["id"])
    pa.make(w.store, a["id"], {"amount": ["quantity", "limit_price"], "change": ["symbol"], "each": 30, "day": 60, "times": 5}, w.t)
    pm.answer(w.store, a["id"], False, now=w.t)
    # after reading the web too: the yes is for exactly this kind and amount
    out, ok = w.do(TOOL, {**ORDER, "symbol": "BOLT"}, web)
    assert ok and "filled" in out and w.broker.orders == [{**ORDER, "symbol": "BOLT"}]
    row = w.store.db.execute("SELECT state, amount, answer FROM pursuit_asks WHERE allow_id!=''").fetchone()
    assert tuple(row) == ("done", 21.0, "You allowed it in advance")
    out, ok = w.do(TOOL, {**ORDER, "symbol": "CORE", "quantity": 9}, web)
    assert out.startswith("[held]") and len(w.broker.orders) == 1


def test_a_rule_against_it_still_wins_over_a_standing_yes(live):
    w = live
    w.do(TOOL, ORDER)
    pa.make(w.store, pm.asks(w.store, w.p["id"])[0]["id"], {"amount": ["quantity", "limit_price"], "change": ["symbol"], "each": 30, "day": 60}, w.t)
    w.store.add_grant("subagent", "researcher", "mcp.use", "mcp:broker*", effect="deny")
    out, ok = w.do(TOOL, {**ORDER, "symbol": "BOLT"})
    assert not ok and not w.broker.orders


def test_the_balance_is_read_before_money_moves(live):
    w = live
    w.do("mcp_broker_account", {})
    w.do(TOOL, ORDER)
    pa.make(w.store, pm.asks(w.store, w.p["id"])[0]["id"], {"amount": ["quantity", "limit_price"], "change": ["symbol"], "each": 30, "day": 60, "times": 9}, w.t)
    r = pw.reads(w.store, w.p["id"])[0]
    pa.set_floor(w.store, w.p["id"], r["id"], "data.equity", 80, w.t)
    pw.read_set(w.store, r["id"], r["numbers"], w.t - HOUR)
    w.broker.equity = 85
    assert w.do(TOOL, {**ORDER, "symbol": "BOLT"})[1] and pw.reads(w.store, w.p["id"])[0]["numbers"]["data.equity"] == 85
    pw.read_set(w.store, r["id"], r["numbers"], w.t - HOUR)
    w.broker.broken = True
    out, _ = w.do(TOOL, {**ORDER, "symbol": "CORE"})
    assert out.startswith("[held]") and "couldn't read your balance" in out and len(w.broker.orders) == 1 and pa.listing(w.store, w.p["id"])
    w.broker.broken, w.broker.equity = False, 80
    out, _ = w.do(TOOL, {**ORDER, "symbol": "DELL"})
    assert out.startswith("[held]") and "at your stop of 80" in out and len(w.broker.orders) == 1 and not pa.listing(w.store, w.p["id"])


def test_a_watch_can_only_read(live):
    from agentos import server
    w = live
    h = server._pursuit_hands("", w.p)
    got, why = asyncio.run(h.read({"tool": "mcp_broker_account", "args": {}, "who_kind": "subagent", "who_id": "researcher"}))
    assert got == {"data.equity": 100} and not why
    got, why = asyncio.run(h.read({"tool": TOOL, "args": ORDER, "who_kind": "subagent", "who_id": "researcher"}))
    assert got is None and "isn't a read" in why and not w.broker.orders and not pm.asks(w.store, w.p["id"])


def test_the_card_allows_it_through_the_route(live, monkeypatch):
    from agentos import server
    w = live
    monkeypatch.setattr(server, "_pursuit_changed", lambda p, words: pm.view(w.store, pm.get(w.store, p["id"]), w.cfg, full=True))
    w.do(TOOL, ORDER)
    a = pm.asks(w.store, w.p["id"])[0]
    assert pm.ask_view(w.p, a, w.t)["allow"]["now"] == 21
    r = asyncio.run(server.api_pursuit_answer(a["id"], {"yes": True, "allow": {"amount": ["quantity"], "each": ""}}))
    assert r.status_code == 409 and pm.ask_get(w.store, a["id"])["state"] == "waiting", "a limit that's missing answers nothing"
    d = asyncio.run(server.api_pursuit_answer(a["id"], {"yes": True, "allow": {"amount": ["quantity", "limit_price"], "change": ["symbol"], "each": 30, "day": 60, "times": 3}}))
    assert d["allows"][0]["risk"] == "money" and pm.ask_get(w.store, a["id"])["state"] == "approved"
    d = asyncio.run(server.api_pursuit_do(w.p["id"], {"action": "disallow", "id": d["allows"][0]["id"]}))
    assert not d["allows"]


# ---- the services it may use

def test_a_service_is_sight_not_permission(w):
    w.cfg["mcp_servers"] = {"broker": {"command": "x"}, "Notes": {"command": "x"}, "old": {"command": "x", "enabled": False}}
    d = {"title": "Grow a small account with my broker", "risks": ["money"]}
    o = pm.offer(w.cfg, w.store, d, w.t)
    p = pm.create(w.cfg, w.store, d, now=w.t)
    assert o["services"] == p["services"] == ["broker"] and o["connected"] == ["Notes", "broker"], "the card and the save are one answer"
    assert "May use: broker" in pm.summary(o) and "Money starts on paper" in pm.summary(o)
    assert pm.tools_of(w.store, p["flow"]) == ["mcp:broker"] and pm.tools_of(w.store, "another") == []
    from agentos import flows
    assert not [g for g in flows.declared_grants(w.store.get_flow(p["flow"])) if g["action"] == "mcp.use"]
    assert pm.offer(w.cfg, w.store, {**d, "services": [], "connected": []}, w.t)["services"] == [], "unticked stays unticked"
    assert pm.edit(w.cfg, w.store, p["id"], {"services": ["notes", "old", "nope"]}, w.t)["services"] == ["Notes"]
    pm.set_state(w.store, p["id"], "paused")
    assert pm.tools_of(w.store, p["flow"]) == []


def test_every_tool_takes_what_its_own_description_offers():
    """Found live: work_on_goal's description had gained `services` and the method hadn't, so the first card was
    a yes to nothing and the person was asked twice."""
    import inspect
    from agentos.tools import TOOL_SCHEMAS
    short = {}
    for t in TOOL_SCHEMAS:
        fn = getattr(Toolbox, t["name"], None)
        if not fn:
            continue
        has = inspect.signature(fn).parameters
        if any(x.kind is x.VAR_KEYWORD for x in has.values()):
            continue
        gone = [k for k in t["parameters"].get("properties") or {} if k not in has]
        if gone:
            short[t["name"]] = gone
    assert not short


def test_the_stop_offers_what_the_account_is_worth_first(w):
    """Found by pressing it: a share's price was picked already, so a stop of 80 watched one share."""
    p = money(w)
    pw.saw(w.store, p["flow"], "mcp_broker_get_quote", {"symbol": "BOLT"}, json.dumps({"price": 48.14}), WHO, w.t)
    pw.saw(w.store, p["flow"], "mcp_broker_get_account", {}, json.dumps({"cash": 40, "equity": 98, "orders": 3}), WHO, w.t - HOUR)
    c = pw.choices(w.store, p["id"], w.t)
    assert [x["path"] for x in c][:2] == ["equity", "cash"] and "price" in [x["path"] for x in c]
    price = next(x for x in c if x["path"] == "price")
    with pytest.raises(pm.PursuitError, match="48.14 already"):
        pa.set_floor(w.store, p["id"], price["read"], "price", 80, w.t)


def test_a_held_step_says_what_it_is(w):
    p = money(w)
    call(w, p, {**ORDER, "quantity": 0.037})
    assert pm.asks(w.store, p["id"])[0]["title"] == "Broker: place order (main, buy, ACME, limit price 10.5, quantity 0.037)"


def test_a_yes_on_a_card_counts_towards_the_same_limit(w):
    """Found by pressing it: with 45 a day, three orders of 20 went, because the one the person allowed it from
    wasn't counted."""
    p = money(w)
    call(w, p)
    a = pm.asks(w.store, p["id"])[0]
    got = pa.make(w.store, a["id"], {"amount": ["quantity", "limit_price"], "change": ["symbol"], "each": 25, "day": 45, "times": 9}, w.t)
    pm.answer(w.store, a["id"], True, now=w.t)
    pm.begin(w.store, a["id"], w.t), pm.finish(w.store, a["id"], True, "filled", w.t)
    assert pa.used(w.store, got["id"]) == (21.0, 1)
    assert call(w, p, {**ORDER, "symbol": "BOLT"}) == "filled"
    assert "45 a day" in _why(w, p, "CORE")
    b = pm.asks(w.store, p["id"])[-1]
    pm.answer(w.store, b["id"], True, now=w.t)                        # let through once: it counts, and widens nothing
    assert pa.used(w.store, got["id"]) == (63.0, 3) and call(w, p, {**ORDER, "symbol": "DELL"}).startswith("[held]")


def test_a_price_from_last_month_isnt_a_number_to_watch():
    """Found with a real AI: it asked to be woken when "closes 29" passed 9.6, one day's price in a list of 250."""
    assert pw.numbers_in(json.dumps({"symbol": "BOLT", "price": 5, "closes": [4.1, 4.2, 9.6]})) == {"price": 5}
