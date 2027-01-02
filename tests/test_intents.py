"""Start from what you want (agentos/intents.py). Asked for as "it all starts with the intent … we have
built the building blocks, now integrate them based on the user's intent", and "nothing underlying
should be compromised; they can only get better"."""
import copy
import os
import subprocess
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from agentos import company, goals, industries as ind, intents                      # noqa: E402
from agentos.memory import Store                                                    # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
ALL = {"mail": True, "calendar": True}
MARKETER = "I'm a freelance marketer and I want less time on reports"


def _tools():
    from agentos import tools
    return [t["name"] for t in tools.TOOL_SCHEMAS]


def _fresh(tmp_path):
    return {"agent_name": "Bento"}, Store(tmp_path / "a.db")


def test_there_is_one_template_for_each_pack_and_nothing_else():
    assert set(intents.T) == set(ind.ORDER)


@pytest.mark.parametrize("tid", ind.ORDER)
def test_a_template_only_names_things_that_exist(tid):
    """Every part is read by a reader Bento already has, so a template can't promise what isn't made."""
    t, pack = intents.T[tid], ind.PACKS[tid]
    depts = {d["name"] for d in pack["departments"]}
    assert 1 <= len(t["asks"]) <= intents.MAX_ASKS and t["role"] in intents.ROLES
    for q in t["asks"]:
        assert q["default"] in {o[0] for o in q["options"]} and 2 <= len(q["options"]) <= 4
    assert "" in t["goals"], "a goal for when no answer picks another"
    ids = {q["id"]: {o[0] for o in q["options"]} for q in t["asks"]}
    for key, g in t["goals"].items():
        if key:
            q, v = key.split("=")
            assert v in ids[q], f"{key} is no answer to a question of this template"
        steps, dropped = goals.clean_plan([dict(s) for s in g["steps"]])
        assert dropped == [] and len(steps) == len(g["steps"])
        seen = []
        for s in g["steps"]:
            if s["kind"] == "work":
                assert s["by"] in depts, f"{s['by']} is no department of the {tid} pack"
            assert all(n in seen for n in s.get("needs") or []), f"{s['title']} waits for a step that isn't before it"
            seen.append(s["title"])
        assert g["steps"][0]["kind"] == "step", "the first step is the person's: Bento needs something to go on"
    known = set(company.KIT_MCP) | set(intents.ACCOUNTS)
    for sid in list(t.get("services") or ()) + [m for v in (t.get("when") or {}).values() for m in v]:
        assert sid in known, sid
    rules = company.clean_principles(list(t.get("rules") or ()))
    assert rules == list(t.get("rules") or ()) and len(rules) <= company.PRINCIPLES_MAX


# what somebody might type -> the template, or '' when Bento must not guess
SAID = [
    ("I'm a freelance marketing consultant and want more clients", "marketer"),
    ("I run ads for clients", "marketer"),
    ("I manage social media for three small businesses", "marketer"),
    ("I run a shop and want to track my stock and get a website", "ecommerce"),
    ("I want to open an online store", "ecommerce"),
    ("start a d2c skincare brand", "d2c"),
    ("I run a restaurant", "restaurant"),
    ("I am a real estate consultant", "realestate"),
    ("I own a small factory", "manufacturing"),
    ("I run a dental clinic", "healthcare"),
    ("we are building a saas product for developers", "saas"),
    # controls: ordinary sentences that must match nothing
    ("I want to lose weight", ""),
    ("share this file with the team", ""),
    ("what's in stock for dinner", ""),
    ("consultant", ""),
    ("help me write a post", ""),
    ("I have food allergies", ""),
    ("I have a product question", ""),
    ("I run every morning", ""),
    ("", ""),
]


@pytest.mark.parametrize("text,want", SAID)
def test_words_pick_a_template_or_nothing(text, want):
    got = intents.choose(text)
    assert (got["template"] or (got["close"][0]["id"] if got["close"] else "")) == want, got["matches"]


def test_how_somebody_stands_in_the_work_is_read_from_their_words():
    assert intents.role_of("I'm a freelance designer") == "consultant"
    assert intents.role_of("I run a shop") == "owner"
    assert intents.role_of("I lead a team of five") == "lead"
    assert intents.role_of("I just moved into digital marketing") == "learner"
    assert intents.role_of("marketing", "consultant") == "consultant"


def test_an_answer_is_one_of_its_questions_own_or_the_default():
    a = intents.clean_answers("marketer", {"first": "clients", "channels": "rm -rf", "made": "up"})
    assert a == {"channels": "all", "clients": "few", "first": "clients"}
    assert intents.clean_answers("marketer", "nonsense")["first"] == "time"


def test_the_card_is_what_a_yes_makes_and_a_yes_permits_nothing(tmp_path):
    cfg, store = _fresh(tmp_path)
    mine, _ = company.normalize(company.template_plan(["sales"], "Ada's Studio", "Pottery"), _tools())
    company.apply(cfg, store, mine, ALL, talk=False)
    grants = store.db.execute("SELECT COUNT(*) FROM grants").fetchone()[0]
    p = intents.plan(cfg, store, MARKETER, answers={"channels": "ads"}, accounts=ALL, tools=_tools())
    assert p["template"]["id"] == "marketer" and p["fits"] and p["role"] == "consultant"
    assert "company" not in cfg or cfg["company"]["name"] == "Ada's Studio", "the card writes nothing"
    made = intents.start(cfg, store, MARKETER, answers={"channels": "ads"}, accounts=ALL, tools=_tools())
    # the company on the card, and the one you had parked whole
    assert made["company"]["name"] == p["company"]["name"] == "My marketing practice"
    assert [c["name"] for c in company.companies(cfg) if not c["active"]] == ["Ada's Studio"]
    assert {x["name"] for d in p["departments"] for x in d["people"]} <= {s["name"] for s in store.list_subagents()}
    assert made["company"]["missions"] == len(p["missions"]) == 6
    # the goal on the card, with its steps in order, each with whoever the card said
    g = goals.get(store, made["goal"]["id"])
    rows = goals.steps(store, g["id"])
    assert g["title"] == p["goal"]["title"] and g["why"] == MARKETER and g["company"] == cfg["company"]["id"]
    assert [s["title"] for s in rows] == [s["title"] for s in p["goal"]["steps"]]
    assert [s["owner"] for s in rows if s["kind"] == "work"] == ["department:Campaigns"] * 3
    assert rows[0]["kind"] == "step" and all(s["needs"] not in ("", "[]") for s in rows[1:]), "Bento's part waits for the person's"
    # its rules are the company's principles, and the person's own words are its objective
    assert company.principles(cfg["company"]) == p["rules"] and cfg["company"]["objective"] == MARKETER
    assert intents.view(cfg) == {**intents.view(cfg), "template": "marketer", "role": "consultant",
                                 "answers": {"channels": "ads", "clients": "few", "first": "time"}}
    # nothing switched on, nothing permitted, and it is in the ledger
    new = [f for f in store.list_flows() if f["name"] != "sales-desk"]
    assert new and not any(f["enabled"] for f in new)
    assert store.db.execute("SELECT COUNT(*) FROM grants").fetchone()[0] == grants
    assert store.db.execute("SELECT COUNT(*) FROM audit WHERE action='company.intent'").fetchone()[0] == 1


def test_the_answers_change_the_goal_and_the_services(tmp_path):
    cfg, store = _fresh(tmp_path)
    a = intents.plan(cfg, store, MARKETER, answers={"first": "clients", "channels": "social"}, accounts=ALL, tools=_tools())
    b = intents.plan(cfg, store, MARKETER, answers={"first": "time", "channels": "ads"}, accounts=ALL, tools=_tools())
    assert a["goal"]["title"] == "Sign the next client" and b["goal"]["title"] == "Every client report out by Friday noon"
    ids = lambda p: [s["id"] for s in p["services"]]                                 # noqa: E731
    assert "higgsfield" in ids(a) and "meta-ads" not in ids(a) and "meta-ads" in ids(b)
    assert not any(s["ready"] for s in a["services"] if s["id"] not in ("mail", "calendar")), "nothing is connected on a new machine"
    assert next(s for s in a["services"] if s["id"] == "mail")["ready"]


def test_a_service_reads_as_ready_only_when_one_is_set_up(tmp_path):
    cfg, store = _fresh(tmp_path)
    cfg["mcp_servers"] = {"canva": {"transport": "http", "url": "https://mcp.canva.com/mcp"}}
    p = intents.plan(cfg, store, MARKETER, accounts={"mail": False, "calendar": False}, tools=_tools())
    state = {s["id"]: s["ready"] for s in p["services"]}
    assert state["canva"] and not state["mail"] and not state["google-files"]


def test_the_same_goal_twice_is_said_before_anything_is_made(tmp_path):
    cfg, store = _fresh(tmp_path)
    intents.start(cfg, store, MARKETER, accounts=ALL, tools=_tools())
    p = intents.plan(cfg, store, MARKETER, name="Second practice", accounts=ALL, tools=_tools())
    assert not p["fits"] and "already one of your goals" in p["notes"][-1]
    before = copy.deepcopy(cfg)
    with pytest.raises(ValueError, match="already one of your goals"):
        intents.start(cfg, store, MARKETER, name="Second practice", accounts=ALL, tools=_tools())
    assert cfg == before


def test_words_that_fit_nothing_make_no_plan(tmp_path):
    cfg, store = _fresh(tmp_path)
    with pytest.raises(ValueError, match="no ready setup fits"):
        intents.plan(cfg, store, "teach me chess")
    with pytest.raises(ValueError, match="no template called 'bakery'"):
        intents.plan(cfg, store, "anything", template="bakery")


def test_no_agent_can_start_one():
    """A person's door. A page an agent read must never be able to set a company up."""
    from agentos import parts, tools
    names = [t["name"] for t in tools.TOOL_SCHEMAS] + [t for f in parts.FAMILIES.values() for k in ("read", "make", "change") for t in f[k]]
    assert not [n for n in names if "intent" in n]
    src = (ROOT / "agentos" / "intents.py").read_text()
    for banned in ("add_grant", "set_enabled", "import asyncio", "httpx", "ask_fenced", "ask_brain", "providers"):
        assert banned not in src, banned


def test_from_the_desktop_the_card_and_the_yes():
    from fastapi.testclient import TestClient

    from agentos import server as servermod
    with TestClient(servermod.app) as c:
        cfg, st = servermod.state["cfg"], servermod.state["store"]
        kept = {k: copy.deepcopy(cfg.get(k)) for k in ("company", "office", "companies", "spaces")}
        agents_before = {s["name"] for s in st.list_subagents()}
        flows_before = {fl["name"] for fl in st.list_flows()}
        goals_before = {g["id"] for g in goals.listing(st)}
        try:
            for k in ("company", "office", "companies"):
                cfg.pop(k, None)
            lst = c.get("/api/intents").json()
            assert [t["id"] for t in lst["templates"]] == list(ind.ORDER) and lst["current"] == {}
            none = c.post("/api/intents/preview", json={"text": "teach me chess"}).json()
            assert none["ok"] and none["plan"] is None and len(none["templates"]) == len(ind.ORDER)
            pv = c.post("/api/intents/preview", json={"text": MARKETER, "answers": {"first": "clients"}}).json()["plan"]
            assert pv["goal"]["title"] == "Sign the next client" and pv["fits"] and "company" not in cfg
            bad = c.post("/api/intents/preview", json={"text": "x", "template": "bakery"})
            assert bad.status_code == 400 and "no template called" in bad.json()["error"]
            r = c.post("/api/intents/start", json={"text": MARKETER, "answers": {"first": "clients"},
                                                   "goal": {"title": "Something the page made up"}}).json()
            assert r["ok"] and r["goal"]["title"] == "Sign the next client", "re-derived, never taken from the page"
            assert cfg["company"]["intent"]["template"] == "marketer"
            assert c.get("/api/intents").json()["current"]["label"] == "Freelance marketer"
        finally:
            for g in goals.listing(st):
                if g["id"] not in goals_before:
                    goals.remove(st, g["id"])
            for s in st.list_subagents():
                if s["name"] not in agents_before:
                    st.delete_subagent(s["id"])
            for fl in st.list_flows():
                if fl["name"] not in flows_before:
                    st.delete_flow(fl["id"])
            for k, v in kept.items():
                if v is None:
                    cfg.pop(k, None)
                else:
                    cfg[k] = v


def test_from_a_terminal_with_the_server_down(tmp_path):
    env = {**os.environ, "AGENTOS_HOME": str(tmp_path / "home"), "AGENTOS_VAULT_KEYRING": "0", "AGENTOS_PORT": "8997"}
    run = lambda *a: subprocess.run([sys.executable, "-m", "agentos", "intent", *a], cwd=ROOT, env=env,  # noqa: E731
                                    capture_output=True, text=True, timeout=120)
    out = run("list")
    assert out.returncode == 0 and all(tid in out.stdout for tid in ind.ORDER)
    out = run("I run ads for a few clients", "--answer", "first=clients", "--yes")
    assert out.returncode == 0, out.stdout + out.stderr
    assert "Sign the next client" in out.stdout and "switched off" in out.stdout and "My marketing practice is open" in out.stdout
    out = run("show")
    assert "Freelance marketer: I work for clients" in out.stdout
    out = run("teach me chess")
    assert out.returncode == 1 and "No ready setup fits" in out.stdout


def test_what_the_sentence_already_answered_is_the_answer_chosen_to_begin_with():
    """Found by running it: "I want more clients" was asked what would help most, and Enter meant reports."""
    assert intents.heard("marketer", "I'm a freelance marketer and I want more clients") == {"first": "clients"}
    assert intents.heard("marketer", "I do email marketing, reports take too long") == {"channels": "email", "first": "time"}
    # a word of an answer is not the answer: working for clients isn't wanting more of them
    assert intents.heard("marketer", "I run paid ads for clients as a marketing consultant") == {"channels": "ads"}
    assert intents.heard("marketer", "I'm a freelance marketer") == {}
    q = {x["id"]: x for x in intents.questions("marketer", "I'm a freelance marketer and I want more clients")}
    assert q["first"]["default"] == "clients" and q["first"]["heard"] and not q["channels"]["heard"]
    # what they tap still wins over what was heard
    assert intents.clean_answers("marketer", {"first": "results"}, "I want more clients")["first"] == "results"


def test_the_people_who_work_with_a_service_hold_it_and_that_permits_nothing(tmp_path):
    """Found by the test run with real Claude Code: Supermetrics was connected, and Campaigns answered that
    nobody had been given its tool. The card named services and put them in nobody's hands."""
    cfg, store = _fresh(tmp_path)
    grants = store.db.execute("SELECT COUNT(*) FROM grants").fetchone()[0]
    p = intents.plan(cfg, store, MARKETER, answers={"channels": "ads"}, accounts=ALL, tools=_tools())
    who = {s["id"]: s["who"] for s in p["services"]}
    assert who["supermetrics"] == ["Campaigns"] and who["mail"] == [], "the card says who works with it"
    made = intents.start(cfg, store, MARKETER, answers={"channels": "ads"}, accounts=ALL, tools=_tools())
    by = {d["name"]: d["members"] for d in cfg["office"]["departments"]}
    for m in by["Campaigns"]:
        assert "mcp:supermetrics" in store.get_subagent(m)["tools"], m
    for m in by["Money"]:
        assert "mcp:supermetrics" not in store.get_subagent(m)["tools"], "only the people who work with it"
        assert "mcp:google-files" not in store.get_subagent(m)["tools"], "an account is not a tool server"
    assert {x["department"] for x in made["lent"]} >= {"Campaigns"}
    assert store.db.execute("SELECT COUNT(*) FROM grants").fetchone()[0] == grants, "sight, never a permission"
    # it turns into tools only while that server is connected, and then only that server's
    from agentos import flows
    held = store.get_subagent(by["Campaigns"][0])["tools"]
    live = [{"name": "mcp_supermetrics_ad_results"}, {"name": "mcp_other_thing"}]
    assert "mcp_supermetrics_ad_results" not in flows.expand_mcp(held, [], cfg)
    got = flows.expand_mcp(held, live, {**cfg, "mcp_servers": {"supermetrics": {}}})
    assert "mcp_supermetrics_ad_results" in got and "mcp_other_thing" not in got


def test_setup_asks_what_kind_of_work_and_what_to_make_first(tmp_path):
    """Reported as "the setting of the company should start asking questions … what would you like to be done for websites and
    other things": a sentence no ready setup fitted went to a drafted company with nothing asked."""
    cfg, store = _fresh(tmp_path)
    p = intents.plan(cfg, store, "Run everything for my consultancy", "agency", accounts=ALL, tools=_tools())
    assert p["site"]["title"].startswith("A website for ") and "landing page project" in p["site"]["say"]
    assert "Run everything for my consultancy" in p["site"]["say"]
    js = (Path(intents.__file__).parent / "ui/src/js/14k-intent.js").read_text()
    assert "What kind of work is this?" in js and "What should Bento make first?" in js and "o.other" in js
    assert "made.site_now.say" in js                      # a ticked website is the person's own message in Chat, nothing more
    ob = (Path(intents.__file__).parent / "ui/src/js/14b-onboarding.js").read_text()
    assert "st.kind==='company')&&st.text.trim()" in ob   # a company always asks first
