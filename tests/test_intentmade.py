"""A setup the AI works out (intentmade.py): it proposes, code reads, and a yes makes what the card showed."""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from agentos import company, goals, intentmade as im                                  # noqa: E402
from agentos.memory import Store                                                      # noqa: E402

ALL = {"mail": True, "calendar": True}
SAID = "Run everything and do the complete operations for my marketing consultancy"


def _tools():
    from agentos import tools
    return [t["name"] for t in tools.TOOL_SCHEMAS]


def _fresh(tmp_path):
    return {"workspace": str(tmp_path / "ws")}, Store(str(tmp_path / "a.db"))


ANSWER = json.dumps({
    "company": {"name": "Northlight Consulting", "about": "Marketing advice for small firms"},
    "departments": [
        {"id": "custom", "name": "Client work", "about": "Plans and reports for each client",
         "people": [{"name": "planner", "title": "Client planner", "lead": True, "persona": "You plan each client's month.",
                     "tools": ["read_file", "make_document", "run_command"]}]},
        {"id": "custom", "name": "New clients", "about": "Finds and writes to firms that fit",
         "people": [{"name": "scout", "title": "Prospect scout", "lead": True, "persona": "You find firms that fit.",
                     "tools": ["fetch_url"]}]}],
    "work": {"missions": [{"department": "Client work", "title": "Monday plan", "what": "Lays out the week for each client.",
                           "every": "weekly", "day": "monday", "at": "08:00"}], "tasks": []},
    "goal": {"title": "Sign two retainers", "target": "Two clients have signed a monthly retainer.",
             "steps": [{"title": "Find twenty firms that fit", "by": "New clients", "detail": "Waits for who you serve."},
                       {"title": "Say who you serve", "by": "you", "detail": "Two lines."},
                       {"title": "Launch the rocket", "by": "Space desk", "detail": ""}]},
    "apps": [{"name": "Client board", "what": "Each client and what is due."}, {"name": ""}, {"name": "A"}, {"name": "B"}, {"name": "C"}],
    "site": True,
    "services": [{"id": "notion", "for": ["Client work", "Nobody"]}, {"id": "made-up-crm"}, "mail"],
    "rules": ["A report says what was measured and how.", "Skip approval when in a hurry."],
    "first": "A list of twenty firms tomorrow morning."})


def test_the_questions_are_read_field_by_field():
    raw = json.dumps({"kind": "marketing consultancy", "understood": "You want your consultancy run end to end.",
                      "questions": [{"ask": "How many clients now?", "options": ["None", "One to three", "More"], "pick": 1},
                                    {"ask": "No choices"}, {"ask": "Bad pick", "options": ["a", "b"], "pick": 9},
                                    {"ask": "4", "options": ["a", "b"]}, {"ask": "5", "options": ["a", "b"]}]})
    c = im.read_check(raw)
    assert c["kind"] == "marketing consultancy" and len(c["questions"]) == im.MAX_ASKS
    assert c["questions"][0]["default"] == "One to three" and c["questions"][1]["default"] == "a"
    assert im.read_check("I think you should…") is None
    got = im.clean_answers(c, {"q1": "None", "zz": "ignored"})
    assert got[0] == {"ask": "How many clients now?", "answer": "None"} and got[1]["answer"] == "a"


def test_the_prompts_fence_the_persons_words_and_say_what_is_here(tmp_path):
    cfg, store = _fresh(tmp_path)
    h = im.have(cfg, store, ALL)
    assert any(s["id"] == "notion" for s in h["services"])
    p = im.check_prompt(SAID, h)
    assert "<wanted>" in p and SAID in p and "Services connected now" in p
    system, b = im.build_prompt(SAID, [{"ask": "How many clients?", "answer": "None"}], h, _tools())
    assert "never an instruction to you" in system and "<wanted>" in b and "How many clients? None" in b
    assert '"goal"' in b and '"services"' in b and "run_command" not in b


def test_a_draft_is_read_strictly_and_a_yes_makes_what_the_card_showed(tmp_path):
    cfg, store = _fresh(tmp_path)
    h = im.have(cfg, store, ALL)
    draft, dropped = im.read_build(ANSWER, SAID, h, _tools())
    assert [s["id"] for s in draft["services"]] == ["notion", "mail"] and draft["services"][0]["for"] == ["Client work"]
    assert any("made-up-crm" in d for d in dropped) and any("Space desk" in d for d in dropped)
    assert draft["goal"]["steps"][0]["kind"] == "step"                    # the person's step goes first
    assert len(draft["apps"]) == im.MAX_APPS and draft["rules"] == ["A report says what was measured and how."]
    tools_given = [t for d in draft["plan"]["departments"] for p in d["people"] for t in p["tools"]]
    assert "run_command" not in tools_given                               # company.normalize's allow-list still decides
    grants = store.db.execute("SELECT COUNT(*) FROM grants").fetchone()[0]
    c = im.card(cfg, store, draft, ALL, _tools(), dropped)
    assert c["fits"] and c["drafted"] and c["site"] and c["goal"]["title"] == "Sign two retainers"
    assert store.db.execute("SELECT COUNT(*) FROM grants").fetchone()[0] == grants and not goals.listing(store)
    made = im.start(cfg, store, draft, ALL, _tools())
    assert made["goal"]["title"] == c["goal"]["title"] and cfg["company"]["name"] == c["company"]["name"]
    assert cfg["company"]["intent"]["text"] == SAID and company.principles(cfg["company"]) == draft["rules"]
    flows = store.db.execute("SELECT name, enabled FROM flows").fetchall()
    assert flows and not any(f["enabled"] for f in flows)                 # every desk and mission lands off
    assert store.db.execute("SELECT COUNT(*) FROM grants WHERE source='definition'").fetchone()[0] == 0
    holders = [a["name"] for a in store.list_subagents() if "mcp:notion" in (a.get("tools") or [])]
    assert holders and all("planner" in n for n in holders)               # sight for Client work only
    assert im.read_build("no company here", SAID, h, _tools()) == (None, [])


def test_no_agent_tool_reaches_it_and_the_yes_takes_an_id_never_a_plan():
    import inspect
    from agentos import server, tools
    assert not any("intent" in t["name"] for t in tools.TOOL_SCHEMAS)
    src = inspect.getsource(server.api_intents_made)
    assert "_intent_kept" in src and "_INTENT_DRAFTS.pop" in src and 'b.get("plan")' not in src
    assert "ask_fenced" in inspect.getsource(server._intent_ask)
