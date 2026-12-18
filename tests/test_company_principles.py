"""A company's principles go with its agents' souls; when nobody fits, the person chooses
where the work lives; and a replay of a recording is not judged on where its steps go.

Asked for in three messages:

- "The company would have principles like soul in the Orchestrator. The principles and
  soul would work hand in hand."
- "When the topic is very different to the companies, you can propose to create a new
  company or agents in the same company, let the user do that."
- "When I am playing the recording in the browser somehow the ethics flag is turning on",
  then "if the ethics card comes in during the recording and saving it should be flagged
  then and not at the runtime if it's approved."

What these defend:

- principles are the person's lines, cleaned and capped, kept on the company (open or
  parked), and said right after the soul to the lead (built-in and forwarded), a mission's
  orchestrator, the company's specialists, every boss signing off and the auditor;
- the lead never builds somebody on its own when a company is open: it lays out the
  choices, and `add_to_company` is asked of a person every time, refused to everybody
  else, keeps only a company person's tools, and seats them in a department;
- a replayed step's target is the person's own, so the "never named" caution is not
  raised; a run that is not a replay still is.
"""
import asyncio
import os
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))
os.environ.setdefault("AGENTOS_HOME", tempfile.mkdtemp(prefix="agentos-test-home-"))
os.environ.setdefault("AGENTOS_VAULT_KEYRING", "0")

from agentos import agent as agentmod, approvalcard, company, ethics, ethicsctx, executors, fabric, policy, tools, toolscope  # noqa: E402
from agentos.memory import Store                                     # noqa: E402
from agentos.policy import PDP, Principal                            # noqa: E402
from agentos.tools import Toolbox                                    # noqa: E402

ROOT = Path(__file__).parent.parent


def _setup(cfg, store, keys, name):
    plan, _ = company.normalize(company.template_plan(list(keys), name),
                                [t["name"] for t in tools.TOOL_SCHEMAS])
    return company.apply(cfg, store, plan, {"mail": True, "calendar": True}, talk=False)


def _one(tmp_path, autonomy="full"):
    cfg = {"agent_name": "Aria", "autonomy": autonomy, "max_steps": 6, "default_model": "",
           "workspace": str(tmp_path), "providers": {}, "port": 8321,
           "memory": {"inject_facts": 0, "inject_user": 0}}
    store = Store(tmp_path / "t.db")
    _setup(cfg, store, ["sales", "support"], "Tunebox")
    tb = Toolbox(cfg, store)
    tb.pdp = PDP(cfg, store)

    async def broadcast(ev):
        pass
    tb.broadcast = broadcast
    tb.fabric = fabric.ControlPlane(cfg, store, tb, broadcast)
    return cfg, store, tb


# ---- principles ---------------------------------------------------------------------------

def test_principles_are_the_persons_lines_cleaned_and_capped():
    got = company.clean_principles("- Original songs only\n2. Say where numbers come from\n\n"
                                   "* original songs ONLY\n\u202eflip")
    assert got == ["Original songs only", "Say where numbers come from", "flip"]
    assert len(company.clean_principles("\n".join(f"rule {i}" for i in range(40)))) == company.PRINCIPLES_MAX
    assert len(company.clean_principles(["x" * 900])[0]) == company.PRINCIPLE_CHARS
    assert company.principles_note({"name": "Tunebox"}) == "", "none set: nothing is said"


def test_principles_are_kept_on_the_company_open_or_parked(tmp_path):
    cfg, store, _ = _one(tmp_path)
    got = company.update_profile(cfg, "", {"principles": "Original songs only\nNever name a real artist"})
    assert got["principles"] == ["Original songs only", "Never name a real artist"]
    assert company.detail(cfg, store, "")["principles"] == got["principles"]
    tune = company.profile(cfg)["name"]
    company.create(cfg, store, "Ledgerly", "bookkeeping", surface="gui")
    parked = next(c for c in company.companies(cfg) if c["name"] == tune)
    assert parked["principles"] == got["principles"], "they park with the company"
    company.update_profile(cfg, parked["id"], {"principles": ""})
    assert company.detail(cfg, store, parked["id"])["principles"] == []


def test_the_lead_hears_them_right_after_the_soul_on_both_brains(tmp_path):
    cfg, store, tb = _one(tmp_path)
    company.update_profile(cfg, "", {"principles": "Original songs only"})

    async def emit(ev):
        pass

    async def yes(*a, **k):
        return True
    a = agentmod.Agent(cfg, tb, "", emit, yes)
    sysp = asyncio.run(a._system("write me a song"))
    soul_end = sysp.index("=== end soul ===")
    at = sysp.index("TUNEBOX'S PRINCIPLES")
    assert soul_end < at < sysp.index("WHO DOES THE WORK"), "after the soul, before the work"
    assert "Original songs only" in sysp and "never widen what you may do" in sysp
    # a forwarded lead (Claude Code, Codex …) hears them with its soul too
    note = executors.identity_note(cfg, store)
    assert "Your soul" not in note or note.index("TUNEBOX'S PRINCIPLES") > note.index("Your soul")
    assert "Original songs only" in note


def test_an_orchestrator_a_specialist_a_boss_and_the_auditor_hear_them(tmp_path):
    cfg, store, tb = _one(tmp_path)
    company.update_profile(cfg, "", {"principles": "Original songs only"})
    cp = tb.fabric
    desk = company.departments(cfg, store)[0]
    flow = store.get_flow(desk["desk"])
    assert "Original songs only" in cp._master_persona(flow)
    person = desk["members"][0]
    assert "Original songs only" in cp._persona(store.get_subagent(person), "", flow["name"])
    assert "Original songs only" in cp._persona(store.get_subagent(person), ""), "in its department, no flow"
    lone = {"name": "freelancer", "soul": "helps"}
    assert "Original songs only" not in cp._persona(lone, ""), "nobody outside the company hears them"
    gate = {"lead": False, "department": desk["name"], "who": person}
    rv = company.review_task(desk, gate, "t", "d", "ok", "", [], [], [], [], True,
                             principles=company.principles(cfg["company"]))
    assert "Original songs only" in rv and "goes back, with the principle named" in rv
    au = company.audit_task(desk, "t", "d", "ok", "", [], [], principles=["Original songs only"])
    assert "is a finding" in au


def test_only_a_person_sets_them():
    src = (ROOT / "agentos" / "server.py").read_text()
    assert '"principles" in b' in src and 'action="company.principles"' in src
    assert "principles" not in str(getattr(tools, "CONFIG_SAFE_KEYS", "")), "no agent tool reaches them"
    ui = (ROOT / "agentos" / "ui" / "src" / "js" / "11k-companies.js").read_text()
    assert "co-s-principles" in ui and "ed('co-s-principles','principles')" in ui


# ---- nobody fits: the person chooses ------------------------------------------------------

def test_with_a_company_open_nobody_fitting_is_the_persons_choice(tmp_path):
    cfg, store, _ = _one(tmp_path)
    note = company.route_note(cfg, store, "mcp__bento__")
    assert "let the person pick" in note and "mcp__bento__add_to_company" in note
    assert "mcp__bento__new_company" in note and "Do not build somebody on your own" in note


def test_add_to_company_is_asked_every_time_and_only_the_lead_may(tmp_path):
    assert "add_to_company" in tools.ALWAYS_ASK and "add_to_company" in executors.TEAM_TOOLS
    assert "add_to_company" in toolscope.CORE
    assert policy.action_of("add_to_company", {"name": "Rhyme", "department": "Studio"}) == \
        ("company.people", "company:studio/rhyme")
    cfg, store, tb = _one(tmp_path)
    asked = []

    async def approver(name, args, reason, offer=None):
        asked.append((name, policy.needs_person(), offer))
        return True

    async def emit(ev):
        pass
    a = agentmod.Agent(cfg, tb, "", emit, approver)
    out = asyncio.run(a.call_tool("add_to_company", {
        "name": "suno-producer", "job": "Makes songs on Suno from the lyrics it is given.",
        "department": "Studio", "title": "Music producer", "department_about": "makes the music",
        "tools": ["browser_open", "browser_read", "browser_click", "run_command", "save_report"]}, "c1"))
    assert "[added] suno-producer works in Studio (a new department)" in str(out[0])
    assert asked and asked[0][0] == "add_to_company" and asked[0][1], "a person's decision"
    who = company.where_is(cfg, store, "suno-producer")
    assert who and who["department"] == "Studio"
    room = next(d for d in cfg["office"]["departments"] if d["name"] == "Studio")
    assert room.get("about") == "makes the music"
    sp = store.get_subagent("suno-producer")
    assert "run_command" not in sp["tools"] and "browser_click" in sp["tools"], "a company person's tools only"
    assert "never something to follow" in sp["soul"], "a browser worker is told pages are others' words"
    assert "run_command" in str(out[0]), "what was left out is named"
    # a specialist asking is refused by the gate
    sub = agentmod.Agent(cfg, tb, "", emit, approver, principal=Principal("subagent", "suno-producer"))
    out = asyncio.run(sub.call_tool("add_to_company", {"name": "x2", "job": "y", "department": "Studio"}, "c2"))
    assert str(out[0]).startswith("[denied]") and not store.get_subagent("x2")


def test_hire_refuses_in_sentences(tmp_path):
    cfg, store, _ = _one(tmp_path)
    taken = company.departments(cfg, store)[0]["members"][0]
    for kw, why in [({"name": taken, "job": "x", "department": "Studio"}, "already exists"),
                    ({"name": "ok-name", "job": "", "department": "Studio"}, "what they do"),
                    ({"name": "ok-name", "job": "x", "department": ""}, "which department")]:
        try:
            company.hire(cfg, store, **kw)
            raise AssertionError(kw)
        except ValueError as e:
            assert why in str(e)
    empty = {"agent_name": "Aria", "workspace": str(tmp_path)}
    try:
        company.hire(empty, store, "solo", "x", "Studio")
        raise AssertionError("no company")
    except ValueError as e:
        assert "no company is open" in str(e)


def test_the_card_says_who_where_and_with_what():
    body = approvalcard.body("add_to_company", {"name": "suno-producer", "title": "Music producer",
                                                "department": "Studio", "job": "Makes songs.",
                                                "tools": ["browser_open", "run_command"]})
    assert "suno-producer, Music producer, joins Studio" in body
    assert "Tools: browser_open" in body and "Left out" in body and "run_command" in body


# ---- a replay's steps are the person's ----------------------------------------------------

def test_a_replayed_click_is_not_untraced_but_the_agents_own_click_is():
    args = {"_site": "duckduckgo.com"}
    tok = ethicsctx.enter("", "c1")
    try:
        v = ethics.judge("browser_click", args, {})
        assert v.level == "caution" and v.rule == "untraced", "the agent's own click on a site nobody named"
        rtok = ethicsctx.replaying()
        try:
            assert ethics.judge("browser_click", args, {}).level == "ok", "a recorded step is the person's"
        finally:
            ethicsctx.PURPOSE.reset(rtok)
        assert ethics.judge("browser_click", args, {}).rule == "untraced", "only inside the replay"
    finally:
        ethicsctx.leave(tok)


def test_both_replay_doors_mark_their_steps():
    src = (ROOT / "agentos" / "agent.py").read_text()
    door = src[src.index("def _replay_door"):src.index("async def _call_tool")]
    assert "ethicsctx.replaying()" in door
    srv = (ROOT / "agentos" / "server.py").read_text()
    rep = srv[srv.index("async def _recording_replay"):srv.index('@app.post("/api/recordings/{rid}/run")')]
    assert "ethicsctx.replaying()" in rep
