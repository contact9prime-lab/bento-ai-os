"""What ordinary jobs found (packaging/dev/success/run.py): twelve things people ask, given to Bento and to plain Claude Code.

Each test here is a job Bento lost or slowed down, and the rule that came out of it."""
import asyncio
import json
import os
import time

import pytest

from agentos import dispatch, fabric, lately, memory, saidso, tidyup
from agentos.maker import doc


@pytest.fixture
def store(tmp_path):
    s = memory.Store(tmp_path / "agentos.db")
    fabric.seed_builtins({"workspace": str(tmp_path)}, s)
    return s


# ---- a machine with only Bento's own helpers has no team

CFG = {"company": {}, "autonomy": "balanced"}


def test_with_nobody_but_the_stock_helpers_the_lead_does_the_work(store):
    for said in ("Invoice Paper & Co for 3 days of design at 12,000 rupees a day, plus 18% GST.",
                 "Where is my money going and what should I change?", "I have an interview on Monday. Get me ready."):
        d = dispatch.decide(CFG, store, said)
        assert d["solo"] and not d["owner"] and not dispatch.firm(d), said
        assert "it is yours" in dispatch.line(d) and "delegate" not in dispatch.offer(d)


def test_somebody_the_person_made_is_a_team_again(store):
    store.save_subagent({"name": "toolsmith", "soul": "You build tools and scripts for the workshop.", "tools": ["run_python"], "enabled": 1})
    d = dispatch.decide(CFG, store, "Build a script that renames the workshop photos")
    assert not d["solo"] and d["team"] > 1 and dispatch.firm(d)


def test_both_leads_hear_the_same_about_the_helpers(store):
    from agentos import company, executors
    note = executors.team_note(store.list_subagents())
    assert "HELPERS" in note and "YOU LEAD A TEAM" not in note and "SCHEDULES" in note
    assert "You work alone on this machine" in company.route_note(CFG, store)
    store.save_subagent({"name": "toolsmith", "soul": "You build tools.", "enabled": 1})
    assert "YOU LEAD A TEAM" in executors.team_note(store.list_subagents())


@pytest.mark.parametrize("said,shape", [
    ("Every weekday at 8 in the morning, tell me if I need an umbrella in Bengaluru.", "standing"),
    ("Make me something to track whether I drank enough water each day.", "app"),
    ("I'm vegetarian and allergic to nuts. Keep that in mind from now on.", ""),
    ("From now on send me the sales numbers every Monday", "standing"),
    ("make me something to read at the wedding", ""),
])
def test_what_kind_of_job_the_words_are(said, shape):
    assert dispatch.shape_of(said) == shape


def test_code_is_on_the_door_and_off_it_when_the_work_is_the_teams():
    from agentos import executors
    assert {"run_python", "tidy_folder", "share_folder", "past_chats"} <= set(executors.DOOR_TOOLS)
    src = open(executors.__file__).read()
    assert 'door = tuple(t for t in door if t != "run_python")' in src


# ---- a schedule asked for in so many words is not asked again

@pytest.mark.parametrize("said,args,ok", [
    ("Every weekday at 8 in the morning, tell me if I need an umbrella", {"schedule_type": "weekdays", "at_time": "08:00"}, True),
    ("Every weekday at 8 in the morning, tell me if I need an umbrella", {"schedule_type": "daily", "at_time": "08:00"}, False),
    ("Every weekday at 8 in the morning, tell me if I need an umbrella", {"schedule_type": "weekdays", "at_time": "20:00"}, False),
    ("remind me every day at 9pm to stretch", {"schedule_type": "daily", "at_time": "21:00"}, True),
    ("every monday at 9:30 send me the numbers", {"schedule_type": "weekly", "at_time": "09:30", "weekday": 0}, True),
    ("every monday at 9:30 send me the numbers", {"schedule_type": "weekly", "at_time": "09:30", "weekday": 1}, False),
    ("check the page every 30 minutes", {"schedule_type": "interval", "interval_minutes": 30}, True),
    ("check the page every 30 minutes", {"schedule_type": "interval", "interval_minutes": 10}, False),
    ("check the page every minute", {"schedule_type": "interval", "interval_minutes": 1}, False),
    ("my landlord ignores me, sort it out", {"schedule_type": "once", "delay_minutes": 60}, False),
    ("pay 800 rupees every day", {"schedule_type": "daily", "at_time": "08:00"}, False),
])
def test_only_the_schedule_the_words_ask_for(said, args, ok):
    assert saidso.schedule(said, args) is ok


class _Box:
    def __init__(self, store):
        self.store = store


class _Asker:
    def __init__(self, store, cid, **k):
        from agentos.policy import MAIN
        self.cfg, self.toolbox, self.conversation_id = dict(CFG), _Box(store), cid
        self.principal, self.surface, self.flow, self.taint = MAIN, "gui", "", []
        self._task_text = "every day at 9 in the morning tell me the news"
        self.__dict__.update(k)


class _Dec:
    rule = "default"


def test_who_and_when_a_yes_in_the_words_counts(store):
    cid = store.create_conversation("x")
    cid = cid if isinstance(cid, str) else cid["id"]
    args = {"schedule_type": "daily", "at_time": "09:00", "prompt": "news"}
    a = _Asker(store, cid)
    assert saidso.yes(a, "schedule_task", args, _Dec, "") and not saidso.yes(a, "schedule_task", args, _Dec, ""), "once a turn"
    assert not saidso.yes(_Asker(store, cid, taint=[{"tool": "fetch_url"}]), "schedule_task", args, _Dec, ""), "after outside content a person is asked"
    assert not saidso.yes(_Asker(store, cid, flow="x"), "schedule_task", args, _Dec, "")
    for away in ("task", "telegram", "whatsapp", "kiosk"):
        assert not saidso.yes(_Asker(store, cid, surface=away), "schedule_task", args, _Dec, ""), f"{away}: a group's member could be the one writing"
    assert not saidso.yes(_Asker(store, cid), "create_app", args, _Dec, "")
    assert not saidso.yes(_Asker(store, cid), "schedule_task", args, _Dec, "after untrusted content")
    assert not saidso.yes(_Asker(store, cid, cfg={"autonomy": "paranoid"}), "schedule_task", args, _Dec, ""), "Ask means ask"


# ---- a folder tidied, and put back

@pytest.fixture
def mess(tmp_path):
    d = tmp_path / "work" / "Downloads"
    d.mkdir(parents=True)
    for n in ("a.pdf", "b.jpg", "c.jpg", "song.mp3", "odd"):
        (d / n).write_bytes(n.encode() * 40)
    (d / "a (1).pdf").write_bytes((d / "a.pdf").read_bytes())
    (d / ".hidden").write_text("x")
    (d / "Pictures").mkdir()
    (d / "Pictures" / "b.jpg").write_text("another b, already there")
    return d


def every(d):
    return sorted((str(p.relative_to(d)), p.read_bytes()) for p in d.rglob("*") if p.is_file())


def test_a_look_says_what_is_there_and_what_is_a_copy(mess):
    x = tidyup.look(str(mess))
    assert [f["name"] for f in x["files"]] == ["a (1).pdf", "a.pdf", "b.jpg", "c.jpg", "odd", "song.mp3"]
    assert {f["name"]: f.get("copy_of") for f in x["files"] if f.get("copy_of")} == {"a (1).pdf": "a.pdf"}
    assert x["folders"] == ["Pictures"] and "exact copy of a.pdf" in tidyup.look_words(x)


def test_sorting_loses_nothing_overwrites_nothing_and_goes_back(mess, tmp_path):
    before = every(mess)
    p = tidyup.plan(str(mess), {"Pictures": ["*.jpg"], "Documents/Work": ["a.pdf"], "Copies": ["a (1).pdf"], "Music": ["nope.mp3"]})
    assert p["unknown"] == ["nope.mp3"] and p["left"] == ["odd", "song.mp3"]
    out = tidyup.move(tmp_path, p)
    assert out["moved"] == 4 and not out["failed"]
    assert sorted(b for _n, b in every(mess)) == sorted(b for _n, b in before), "every byte is still there"
    assert (mess / "Pictures" / "b.jpg").read_text() == "another b, already there" and (mess / "Pictures" / "b (2).jpg").exists()
    assert (mess / ".hidden").exists()
    back = tidyup.undo(tmp_path, tidyup.last(tmp_path, str(mess)))
    assert back == {"back": 4, "failed": []} and every(mess) == before
    assert not (mess / "Documents").exists() and (mess / "Pictures").is_dir(), "only the folders the sort made go"
    assert tidyup.last(tmp_path, str(mess)) is None


def test_it_stays_inside_the_folder_and_follows_no_link(mess, tmp_path):
    out = tmp_path / "elsewhere"
    out.mkdir()
    os.symlink(out, mess / "Link")
    os.symlink(tmp_path / "agentos.db", mess / "key.pdf")
    assert "key.pdf" not in [f["name"] for f in tidyup.look(str(mess))["files"]]
    for bad in ("../elsewhere", "/etc", ".ssh", "a/b/c/d", ""):
        with pytest.raises(tidyup.TidyError):
            tidyup.plan(str(mess), {bad: ["a.pdf"]})
    r = tidyup.move(tmp_path, tidyup.plan(str(mess), {"Link": ["a.pdf"]}))
    assert r["moved"] == 0 and "plain folder" in r["failed"][0] and not list(out.iterdir()) and (mess / "a.pdf").exists()


def test_a_project_is_left_alone(mess):
    (mess / ".git").mkdir()
    with pytest.raises(tidyup.TidyError, match="project"):
        tidyup.look(str(mess))


def test_the_gate_decides_the_folder_and_a_rule_deeper_down_still_holds(mess, tmp_path, monkeypatch):
    from agentos import tools
    from agentos.policy import PDP, MAIN, action_of
    cfg = {"workspace": str(tmp_path / "work"), "autonomy": "balanced"}
    s = memory.Store(tmp_path / "agentos.db")
    tb = tools.Toolbox(cfg, s)
    place = tb.tidy_place("Downloads")
    assert place == os.path.realpath(mess)
    assert action_of("tidy_folder", {"folder": "Downloads", "_place": place}) == ("fs.read", f"fs:{place}")
    assert action_of("tidy_folder", {"folder": "x", "_place": place, "into": {"A": ["a.pdf"]}}) == ("fs.write", f"fs:{place}/*")
    assert tb.risk_of("tidy_folder", {"folder": "Downloads"})[0] == "safe" and tb.risk_of("tidy_folder", {"into": {"A": ["b"]}})[0] == "risky"
    assert asyncio.run(tb.tidy_folder("Downloads")).startswith("[denied]"), "nobody but an agent's own loop may call it"
    s.add_grant("user", MAIN.id, "fs.write", f"fs:{place}/Private/*", effect="deny")
    pdp = PDP(cfg, s)
    tok = tools.fs_probe.set(lambda p, write: pdp.decide(MAIN, "fs.write", f"fs:{p}", {"audit": False}).effect == "deny")
    try:
        said = asyncio.run(tb.tidy_folder("Downloads", {"Private": ["a.pdf"], "Pictures": ["c.jpg"]}, _place=place))
    finally:
        tools.fs_probe.reset(tok)
    assert "Moved 1 files" in said and "Kept where they are by a rule: a.pdf" in said and (mess / "a.pdf").exists()


def test_the_card_shows_the_real_sort(mess):
    from agentos import approvalcard
    c = approvalcard.card("tidy_folder", {"folder": "Downloads", "_place": str(mess), "into": {"Pictures": ["*.jpg"]}})
    assert "Pictures (2): b.jpg, c.jpg" in c["body"] and "can all be put back" in c["body"] and c["goal"].startswith("Sort the files")


# ---- what did I ask you for lately

def test_every_chat_they_started_with_how_it_ended(store):
    def chat(title, asked, said, origin="user", meta=None):
        c = store.create_conversation(title, origin=origin)
        c = c if isinstance(c, str) else c["id"]
        store.add_message(c, "user", asked)
        store.add_message(c, "assistant", said, meta=meta or {})
        return c
    a = chat("Invoice", "Invoice Paper & Co", "Looking.\n\nThe invoice is ready: 42,480.", meta={"answer_at": len("Looking.\n\n")})
    chat("Phone", "Which phone?", "Buy the T5x.", meta={"steps": [{"name": "WebSearch"}]})
    chat("scan", "every five minutes", "nothing", origin="schedule")
    now = chat("this one", "What did I ask you?", "…")
    said, outside = lately.words(CFG, store, 14, "", "", now)
    assert "asked: Invoice Paper & Co" in said and "how it ended: The invoice is ready: 42,480." in said and "Looking" not in said
    assert "Which phone?" in said and "five minutes" not in said and "What did I ask you?" not in said and outside
    said, outside = lately.words(CFG, store, 14, "Paper", "", now)
    assert "Which phone?" not in said and not outside
    assert a


def test_their_chats_are_their_own_agents_to_read():
    from agentos.policy import BUILTIN_DENY, action_of
    assert action_of("past_chats", {})[0] == "chat.read"
    for kind in ("app", "subagent", "flow", "team", "peer", "client", "pool"):
        assert ("chat.read", "*") in BUILTIN_DENY[kind], kind


# ---- a search that found nothing brought nobody's words in

def test_an_empty_registry_search_marks_nothing():
    from agentos import agent, tools
    assert "registry_search" in agent.TAINT_CARRIERS and "registry_search" not in agent.UNTRUSTED_TOOLS

    class T(tools.Toolbox):
        def __init__(self, items):
            self.items = items

        async def _registry_door(self, kind, q):
            return {"items": self.items}
    assert not asyncio.run(T([]).registry_search("water")).startswith(tools.TAINTED_REPLY)
    assert asyncio.run(T([{"kind": "app", "slug": "w", "name": "Water"}]).registry_search("water")).startswith(tools.TAINTED_REPLY)


# ---- a tax invoice

def test_a_rupee_invoice_with_gst_is_a_tax_invoice():
    said = []
    kind, body = doc.invoice({"from": ["Asha Rao Design"], "to": ["Paper & Co"], "currency": "₹", "items": [{"item": "Design", "qty": 3, "price": 12000}],
                              "taxes": [{"name": "GST", "percent": 18}]}, said)
    whole = json.dumps(body, ensure_ascii=False)
    assert kind == "Tax Invoice" and body[1]["columns"] == ["Item", "SAC", "Qty", "Price", "Amount"]
    for x in ("₹42,480.00", "forty-two thousand four hundred and eighty only", "Place of supply", "[your GSTIN]", "[the client's GSTIN]", "IFSC"):
        assert x in whole, x
    assert "CGST" in said[0] and body[-1]["k"] == "sign"
    kind, body = doc.invoice({"from": ["A"], "to": ["B"], "currency": "$", "items": [{"item": "Design", "qty": 1, "price": 10}], "tax_percent": 5}, [])
    assert kind == "Invoice" and body[1]["columns"] == ["Item", "Qty", "Price", "Amount"] and "GSTIN" not in json.dumps(body)


def test_a_file_named_by_its_name_alone_is_found(tmp_path):
    from agentos import outputs
    (tmp_path / "documents").mkdir()
    (tmp_path / "documents" / "Plan.pdf").write_text("x")
    assert [f["name"] for f in outputs.mentioned("It's in **Plan.pdf**.", [tmp_path])] == ["Plan.pdf"]


# ---- with a company open, a person's own small jobs stay with their agent; the company's work goes to its team ----
MINE = ["Here's my bank statement for June (attached). Where did my money go? How much went on eating out?",
        "I'm vegetarian and allergic to nuts. Keep that in mind from now on.",
        "Write a letter to my landlord asking them to fix the kitchen tap.",
        "Every weekday at 8 in the morning, tell me if I need an umbrella."]
THEIRS = ["Write next week's email to customers about the new candle", "Why did returns go up last month?", "Run ads for the candle"]


def test_a_persons_own_jobs_are_not_the_companys(tmp_path):
    from test_dispatch import _co
    cfg, st = _co(tmp_path, "d2c")
    for x in MINE:
        r = dispatch.decide(cfg, st, x)
        assert not r["owner"] and (r["shape"] == "standing" or not dispatch.firm(r)), f"their own agent can do this at once: {x}"
    for x in THEIRS:
        r = dispatch.decide(cfg, st, x)
        assert dispatch.firm(r) and r["owner"], f"the company has people for this: {x}"
    # no word of anybody's in it: the lead, who knows the departments, says whose it is
    assert "give it to them" in dispatch.line(dispatch.decide(cfg, st, "Plan the spring launch"))


# ---- a folder shared from chat is shared with whoever asked ----
def test_my_downloads_is_shared_with_me(tmp_path, monkeypatch):
    from agentos import config as cfgmod
    from agentos import tools as T
    from agentos import users as usersmod
    monkeypatch.setattr(cfgmod, "save_config", lambda c: None)
    monkeypatch.setattr(usersmod, "enabled", lambda: True)
    monkeypatch.setattr(usersmod, "current", lambda: "u1")
    monkeypatch.setattr(usersmod, "get", lambda u: {"name": {"u1": "Ada", "u2": "Bo"}.get(u, u)})
    monkeypatch.setattr(T, "check_safe_folder", lambda p: (os.path.realpath(p), ""))
    box = T.Toolbox({"sandbox": {"folders": []}}, None)
    monkeypatch.setattr(type(box), "_admin_only", lambda self, what: "")
    d, e = tmp_path / "Downloads", tmp_path / "Photos"
    d.mkdir(); e.mkdir()
    share = lambda *a, **k: asyncio.run(box.share_folder(*a, **k))                                    # noqa: E731
    who = lambda p: next(x["users"] for x in box.cfg["sandbox"]["folders"] if x["path"] == str(p))     # noqa: E731
    assert "with you" in share(str(d), "rw") and who(d) == ["u1"]
    assert "every account" in share(str(e), "ro", "everyone") and who(e) == []
    share(str(e), "rw")
    assert who(e) == [], "asking for it again never takes it away from the people who had it"
    share(str(d), "ro", "u2")
    share(str(d), "rw")
    assert who(d) == ["u2", "u1"]
