"""What one chat turn is told (turncontext.py): what it knows arrives, before the rules, and the rules have a ceiling."""
import asyncio
import os
import time

import pytest

from agentos import companypack, executors as ex, goals, industries, pursuit as pm, stage, turncontext as tc
from agentos.memory import Store
from agentos.tools import Toolbox


@pytest.fixture
def home(tmp_path):
    """A lived-in home: a company, a goal, seventy memories, facts and forty skills."""
    cfg = {"workspace": str(tmp_path / "work"), "engine": "claude-code", "agent_name": "Bento", "autonomy": "balanced", "stage": {"big": True}}
    os.makedirs(cfg["workspace"])
    st = Store(tmp_path / "a.db")
    companypack.install(cfg, st, industries.package(list(industries.PACKS)[0]))
    st.add_memory("Maya teaches wheel basics on Mondays, for beginners.")
    st.add_memory("Never book anything on a Sunday.", pinned=1)
    for i in range(70):
        st.add_memory(f"Note {i}: batch {i} of the glaze came out {'well' if i % 2 else 'dull'}.")
    st.kg_add("Maya", "teaches", "Wheel basics")
    for i in range(40):
        st.save_skill(f"glaze-card-{i}", "A glaze card.", "1. Do it.")
    st.save_skill("weekly-numbers", "The studio's numbers for the week, in the shape the owner reads.", "1. Seats.\n2. Best class.")
    for i in range(12):
        st.save_skill(f"kiln-note-{i}", "A kiln note.", "1. Do it.")
    goals.create(cfg, st, "Fill the pottery classes", target="40 students")
    return cfg, st


def told(cfg, st, q, cid=None):
    tb = Toolbox(cfg, st)
    cid = cid or st.create_conversation("x")
    env = ex.envelope_from(cfg, cfg["workspace"], "claude-code")
    env.context = ex.context_for("")
    mind = asyncio.run(ex.mind_parts(cfg, tb, st, "", cid, q))
    tok = ex.open_team_door(env, cfg, tb, st, None, None, conversation_id=cid, text=q, mind=mind)
    assert tok
    from agentos import mcpbridge
    s = mcpbridge.get(tok) if hasattr(mcpbridge, "get") else mcpbridge._SESSIONS.get(tok)
    names = {t["name"] for t in s.schemas}
    mcpbridge.close_session(tok)
    return env, names


def test_everything_it_knows_arrives_and_before_the_rules(home):
    cfg, st = home
    env, _ = told(cfg, st, "Write a note to my students about Monday's wheel class")
    sent = env.sanitized().context
    assert sent.strip() == env.context.strip(), "nothing is cut off the end any more"
    for x in ("Maya teaches wheel basics", "Never book anything on a Sunday", "Maya —teaches→ Wheel basics"):
        assert x in sent, x
    order = [p["key"] for p in env.told["parts"]]
    assert order.index("knows") < order.index("who") < order.index("reply") < order.index("stage") < order.index("company") and order[:2] == ["base", "you"]
    assert env.told["memories"] == 24 and env.told["facts"] >= 1 and env.told["skills"] == 30 and not env.told["left_out"]
    assert "24 memories" in tc.in_words(env.told)


def test_the_rules_keep_to_their_size(home):
    """Each feature added a paragraph in front of the memory until none of it arrived. A new one has to make room."""
    cfg, st = home
    env, _ = told(cfg, st, "How are the classes going?")
    rules = sum(p["chars"] for p in env.told["parts"] if p["key"] not in ("base", "you", "request", "knows", "skills", "services", "apps"))
    assert rules <= tc.RULES_LIMIT, {p["key"]: p["chars"] for p in env.told["parts"]}


def test_a_skill_named_in_the_request_is_said_first(home):
    cfg, st = home
    assert tc.skill_that_fits(st, "give me the weekly numbers")["name"] == "weekly-numbers"
    assert tc.skill_that_fits(st, "what did we do this week") is None and tc.skill_that_fits(st, "") is None
    env, _ = told(cfg, st, "Give me this week's weekly numbers: 31 of 40 seats")
    assert "A SKILL IS KEPT FOR THIS: weekly-numbers" in env.context and "- weekly-numbers" in env.context, "and it is in the list, past thirty of them"


def test_over_the_limit_whole_parts_go_and_never_what_it_knows():
    parts = [("base", "b" * 50), ("knows", "=== User memory\n- one\n- two"), ("who", "w" * 50), ("windows", "x" * 300), ("company", "c" * 200), ("stage", "s" * 400)]
    text, d = tc.compose(parts, limit=420)
    assert "- one\n- two" in text and "x" * 10 not in text and "s" * 10 not in text and "c" * 200 in text
    assert d["left_out"] == ["Your windows", "Files and the Stage"] and d["memories"] == 2
    assert "there was no room" in tc.in_words(d)


def test_what_is_relevant_beats_what_is_new():
    rows = ["Maya teaches wheel basics on Mondays", "The rent is due on the 5th", "Glaze notes", "A monday market"]
    assert tc.relevant(rows, "Who teaches on Monday?", 2) == [rows[0], rows[3]] and tc.relevant(rows, "hello", 3) == []
    assert tc.stem("invoices") == tc.stem("invoice") and tc.stem("Monday's") == tc.stem("mondays")


def test_how_to_make_a_blueprint_is_said_only_when_it_is_wanted():
    cfg = {"stage": {"big": False}}
    plain, bp, model = (stage.note(cfg, text=t) for t in ("When is rent due?", "What's inside a jet engine?", "Imagine a castle on a hill in 3D"))
    assert stage.BP_LINE not in plain and stage.MODEL_LINE not in plain and "how: \"blueprint\"" in plain
    assert stage.BP_LINE in bp and stage.MODEL_LINE in model and stage.BP_LINE not in model
    assert stage.BP_LINE in stage.note(cfg, text="Make it bigger", shown={"blueprint"}), "changing one needs what making one did"
    assert stage.BP_LINE in stage.note(cfg) and len(plain) < 6000, "asked for no question it says it all"


def test_the_tool_answers_how(home):
    cfg, st = home
    tb = Toolbox(cfg, st)
    got = asyncio.run(tb.show_scene(kind="blueprint", title="x", _conv="c", how="blueprint"))
    assert got.startswith(stage.BP_LINE[:40]) and stage.MODEL_LINE[:40] in got


def test_what_they_say_later_reaches_the_goals_thinking(home):
    cfg, st = home
    p = pm.create(cfg, st, {"title": "Fill the pottery classes", "target": "40 students", "to_n": 40, "from_n": 12, "unit": "students"})
    assert "never book anything on a sunday" in pm.state_text(st, p, time.time()).lower()
    assert "Omar" not in pm.next_prompt(st, p, time.time())
    st.add_memory("Omar looks after the pottery classes when students cancel.")
    for prompt in (pm.next_prompt(st, p, time.time()), pm.state_text(st, p, time.time())):
        assert "Omar looks after the pottery classes" in prompt


def test_an_x_ray_says_what_it_was_told(home):
    from agentos import xray
    cfg, st = home
    cid = st.create_conversation("x")
    q = st.add_message(cid, "user", "Who teaches on Monday?")
    env, _ = told(cfg, st, "Who teaches on Monday?", cid)
    st.add_message(cid, "assistant", "Maya.", {"engine": "claude-code", "told": env.told})
    sc = xray.turn(st, cfg, cid, q)
    part = next(p for p in sc["parts"] if p["name"] == "What it was told")
    assert "24 memories" in part["role"] and any(x["name"] == "What it knows" for x in part["parts"])
