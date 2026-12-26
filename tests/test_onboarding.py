"""Onboarding: the arc, and the three rules that keep it honest.

The claim this defends is that setup can be re-run on day 300 and tell the truth.
That only works if every step is PROBED — so most of these tests are about a step
going green because the thing exists, and going back to todo when it stops existing.
"""

import os
import sys
import tempfile
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).parent.parent))
os.environ.setdefault("AGENTOS_HOME", tempfile.mkdtemp(prefix="agentos-test-home-"))

from agentos import fabric as fabricmod                            # noqa: E402
from agentos import flows as flowsmod                              # noqa: E402
from agentos import onboarding as ob                               # noqa: E402
from agentos.memory import Store                                   # noqa: E402


@pytest.fixture()
def store(tmp_path):
    return Store(tmp_path / "ob.db")


def by_id(st):
    # a step this setup leaves out (`more`) is still probed: its status is real
    return {**{m["id"]: m for m in st.get("more", [])}, **{s["id"]: s for s in st["steps"]}}


# ---------------------------------------------------------------------------
# The shape of the arc
# ---------------------------------------------------------------------------

def test_every_step_says_what_it_will_produce():
    """The line that turns 'fill in a field' into 'here is what you will have'.
    A step without one is a step nobody has a reason to complete."""
    for s in ob.STEPS:
        assert s.produces.strip(), s.id
        assert s.blurb.strip(), s.id


def test_the_account_step_is_first_and_the_first_account_is_an_admin():
    """The owner's call (2026-12): the machine knows who it belongs to before it is asked
    anything else, and everything set up after it is that person's."""
    assert ob.STEPS[0].id == "account"
    assert "admin" in ob.BY_ID["account"].produces


def test_every_new_setup_starts_with_an_account(monkeypatch):
    """It is first, and can't be skipped."""
    monkeypatch.delenv("AGENTOS_NO_ACCOUNT_STEP", raising=False)
    assert not ob.BY_ID["account"].optional
    assert ob.CORE[0] == "account"
    assert ob.plan({}) == ["account", "model", "outcome"], "who you are, a brain, what you came for"
    cfg: dict = {}
    with pytest.raises(ValueError):
        ob.skip(cfg, "account")


def test_an_account_ticks_the_step_and_removing_it_unticks_it(store, tmp_path,
                                                              monkeypatch):
    from agentos import config as cfgmod
    from agentos import users as usersmod
    monkeypatch.setattr(cfgmod, "AGENTOS_HOME", tmp_path / "m")
    monkeypatch.setattr(cfgmod, "CONFIG_PATH", tmp_path / "m" / "config.json")
    usersmod.reset_caches()
    assert by_id(ob.state({}, store))["account"]["status"] == "todo"
    u = usersmod.create("ada", "hunter2hunter")
    assert by_id(ob.state({}, store))["account"]["status"] == "done"
    usersmod.registry_path().unlink()
    assert by_id(ob.state({}, store))["account"]["status"] == "todo"
    usersmod.reset_caches()


def test_the_steps_the_machine_cannot_work_without_are_not_skippable():
    assert ob.BY_ID["name"].optional, "it is Bento until somebody names it"
    assert not ob.BY_ID["model"].optional
    assert all(s.optional for s in ob.STEPS if s.id not in ("shape", "outcome", "model", "account"))


def test_prerequisites_point_at_steps_that_exist():
    for s in ob.STEPS:
        for n in s.needs:
            assert n in ob.BY_ID, f"{s.id} needs unknown step {n!r}"


def test_a_step_whose_prerequisite_is_missing_is_not_offered(store):
    st = ob.state({"setup_complete": True}, store)
    assert by_id(st)["flow"]["blocked"] == ["agent"]
    assert st["next"] == "account", "the next thing to do is never a blocked step"


# ---------------------------------------------------------------------------
# Probed, never remembered
# ---------------------------------------------------------------------------

def test_a_fresh_machine_has_nothing_done(store):
    st = ob.state({}, store)
    assert st["done"] == 0
    assert not st["finished"]
    assert all(s["status"] == "todo" for s in st["steps"])


def test_the_shipped_default_name_is_not_evidence_anybody_chose_it(store):
    assert by_id(ob.state({"agent_name": "Bento"}, store))["name"]["status"] == "todo"
    assert by_id(ob.state({"agent_name": "Aria"}, store))["name"]["status"] == "done"


def test_the_seeded_agents_and_flow_do_not_tick_their_steps(store):
    """A step ticked by something the installer put there teaches nothing and skips
    the one moment that explains what a specialist or a flow is."""
    fabricmod.seed_builtins({}, store)
    flowsmod.seed_builtin(store)
    st = by_id(ob.state({}, store))
    assert st["agent"]["status"] == "todo", "researcher/writer are shipped, not chosen"
    assert st["flow"]["status"] == "todo", "daily-briefing is shipped, not chosen"


def test_building_an_agent_ticks_the_step(store):
    store.save_subagent({"name": "mine", "soul": "x"})
    assert by_id(ob.state({}, store))["agent"]["status"] == "done"


def test_deleting_the_thing_untick_the_step(store):
    """The whole reason for probing: a stored flag would still say done, and setup
    would lie to the next person who opened it."""
    sid = store.save_subagent({"name": "mine", "soul": "x"})
    assert by_id(ob.state({}, store))["agent"]["status"] == "done"
    store.delete_subagent(sid)
    assert by_id(ob.state({}, store))["agent"]["status"] == "todo"


def test_a_scheduled_task_ticks_the_schedule_step(store):
    import time
    assert by_id(ob.state({}, store))["schedule"]["status"] == "todo"
    store.add_task("do it", "daily", None, "08:00", time.time() + 60)
    assert by_id(ob.state({}, store))["schedule"]["status"] == "done"


@pytest.mark.parametrize("cfg,expect", [
    ({}, "todo"),
    ({"telegram": {"enabled": True, "bot_token": "t"}}, "todo"),          # nobody paired
    ({"telegram": {"enabled": True, "bot_token": "t", "owner_chat_id": 1}}, "done"),
])
def test_a_channel_counts_only_when_it_would_reach_somebody(store, cfg, expect):
    """Configured and working are different things, and the step is about the second:
    a bot token with no paired chat reaches no one."""
    assert by_id(ob.state(cfg, store))["channel"]["status"] == expect


def test_the_model_step_accepts_a_provider_without_a_default_model(store):
    """Half-configured is still progress, and saying so beats sending somebody back
    to a step they already did."""
    cfg = {"providers": {"anthropic": {"enabled": True, "api_key": "sk-x"}}}
    s = by_id(ob.state(cfg, store))["model"]
    assert s["status"] == "done" and "no default model" in s["detail"]


def test_an_ai_app_chosen_as_the_brain_finishes_the_model_step(store, monkeypatch):
    """Reported as "when I select Antigravity CLI in the setup it doesn't go to next": "Use it"
    set the engine, and the step looked only at default_model, which a fresh machine has none of."""
    from agentos import executors
    monkeypatch.setattr(executors, "probe", lambda e: {"installed": True})
    cfg = {"engine": "antigravity-cli"}
    s = by_id(ob.state(cfg, store))["model"]
    assert s["status"] == "done" and "Antigravity" in s["detail"]
    monkeypatch.setattr(executors, "probe", lambda e: {"installed": False})
    assert by_id(ob.state(cfg, store))["model"]["status"] != "done"    # gone: it is not a brain


# ---------------------------------------------------------------------------
# Skipping is a decision, and it is the one thing that IS remembered
# ---------------------------------------------------------------------------

def test_skipping_is_stored_because_it_cannot_be_probed(store):
    """An unpaired channel and a channel somebody decided against look identical
    from the machine's point of view."""
    cfg: dict = {}
    ob.skip(cfg, "channel")
    st = by_id(ob.state(cfg, store))
    assert st["channel"]["status"] == "skipped"
    assert cfg["onboarding"]["skipped"] == ["channel"]


def test_a_skipped_step_does_not_show_a_tick(store):
    """Pretending it was completed is how somebody ends up hunting for a channel
    they never set up."""
    cfg: dict = {}
    ob.skip(cfg, "channel")
    st = ob.state(cfg, store)
    assert st["done"] == 0
    assert st["finished"] is False or by_id(st)["channel"]["status"] == "skipped"


def test_a_required_step_cannot_be_skipped(store):
    with pytest.raises(ValueError) as e:
        ob.skip({}, "model")
    assert "cannot work without" in str(e.value)


def test_unskipping_offers_it_again(store):
    cfg: dict = {}
    ob.skip(cfg, "look")
    ob.unskip(cfg, "look")
    assert by_id(ob.state(cfg, store))["look"]["status"] == "todo"


def test_everything_answered_counts_as_finished(store, monkeypatch):
    cfg = {"agent_name": "Juno", "default_model": "ollama/x",
           "telegram": {"enabled": True, "bot_token": "t", "owner_chat_id": 1},
           "desktop": {"theme": "bento"},
           # the crew step: an office somebody created (its characters come with it)
           "office": {"style": "space", "name": "Orbit HQ"},
           # the screen step: the desktop is a decision, written down like the kiosk
           "face": {"kiosk": False}}
    # a new setup ends with an account (it can't be skipped): somebody made theirs
    monkeypatch.setattr("agentos.users.list_users", lambda: [{"name": "ada", "role": "admin"}])
    # Same shape: a machine that built everything itself never forked anybody's
    # agent, and that is a finished life for the step, said deliberately.
    ob.skip(cfg, "fork")
    # and a desktop with no microphone passes over the wake word on purpose
    ob.skip(cfg, "voice")
    # and somebody who keeps no copy elsewhere has said so (offsite.py says it again in Settings)
    ob.skip(cfg, "copy")
    # and somebody who will never publish passes over the registry (browsing needs no account)
    ob.skip(cfg, "registry")
    # and somebody who came to use the machine, not to make something, passes over a project
    ob.set_outcome(cfg, "look")
    # one agent, on a machine with its own screen: every step it keeps is answered
    ob.set_shape(cfg, "one", "everyone", screen=True)
    store.create_conversation("hi")
    store.save_app("Scratchpad", "", "notes that stay", "<p>notes</p>")
    store.save_subagent({"name": "mine"})
    flowsmod.save(store, {"name": "f", "mission": "m", "roster": ["mine"],
                          "permissions": {}})
    import time
    store.add_task("x", "daily", None, "08:00", time.time() + 60)
    assert ob.state(cfg, store)["finished"] is True


# ---------------------------------------------------------------------------
# Re-running
# ---------------------------------------------------------------------------

def test_restarting_setup_does_not_wipe_anything(store):
    """'Run setup again' almost always means 'I want to change something and cannot
    remember where it lives'. Answering that by deleting their memory would be a
    catastrophe with a friendly button."""
    store.save_subagent({"name": "mine"})
    store.create_conversation("keep me")
    cfg = {"agent_name": "Bento", "setup_complete": True}
    ob.restart(cfg)
    assert cfg["setup_complete"] is False
    assert store.list_subagents(), "agents must survive"
    assert store.list_conversations(), "conversations must survive"
    # and the steps already satisfied still read as done
    assert by_id(ob.state(cfg, store))["agent"]["status"] == "done"


def test_restarting_offers_previously_skipped_steps_again(store):
    cfg: dict = {}
    ob.skip(cfg, "channel")
    ob.restart(cfg)
    assert by_id(ob.state(cfg, store))["channel"]["status"] == "todo"


def test_every_optional_step_says_where_it_lives_afterwards_or_is_self_contained():
    """A wizard that is the only way to reach a setting is a wizard people are
    afraid to leave. Steps with no panel create a thing (an agent, a flow, a job)
    that has its own app."""
    homeless = [s.id for s in ob.STEPS if not s.panel]
    # `shape` is the question that shapes setup itself; running setup again asks it
    assert set(homeless) <= {"shape", "agent", "flow", "schedule"}, homeless


# ---------------------------------------------------------------------------
# What the steps create
# ---------------------------------------------------------------------------

def test_the_starter_agent_does_not_overwrite_one_you_already_have(store):
    a = ob.starter_agent(store)
    store.save_subagent(a)
    b = ob.starter_agent(store)
    assert b["name"] != a["name"], "running setup twice must not silently overwrite"


def test_the_starter_flow_is_rostered_with_the_agent_that_was_just_made(store):
    store.save_subagent({"name": "researcher-plus", "soul": "x"})
    f = ob.starter_flow(store, ["researcher-plus"])
    assert f["roster"][0]["subagent"] == "researcher-plus"
    flow, report = flowsmod.save(store, f)
    assert flow["enabled"] and report["grants"]["added"] > 0


def test_the_starter_flow_only_asks_for_what_it_uses(store):
    """The first flow somebody sees is also the first permission screen somebody
    reads. It should not be asking for the machine."""
    perms = ob.STARTER_FLOW["permissions"]
    assert "run_command" not in perms["tools"]
    assert not perms.get("fs_write")
    assert perms["memory"] == "read-space"


# ---------------------------------------------------------------------------
# The HTTP surface
# ---------------------------------------------------------------------------

@pytest.fixture()
def api():
    from fastapi.testclient import TestClient

    from agentos import server as servermod
    with TestClient(servermod.app) as c:
        s = servermod.state["store"]
        for t in ("subagents", "flows", "conversations", "tasks", "grants"):
            s.db.execute(f"DELETE FROM {t}")
        s.db.commit()
        yield c, servermod.state


def test_the_state_route_answers_with_the_whole_arc(api):
    c, _ = api
    d = c.get("/api/onboarding?all=1").json()
    assert {s["id"] for s in d["steps"]} == {s.id for s in ob.STEPS}
    d = c.get("/api/onboarding").json()
    assert [s["id"] for s in d["steps"]] == ["account", "model", "outcome"] and d["next"] == "account"
    d = c.post("/api/onboarding/outcome", json={"text": "I want to run a half marathon in March"}).json()
    assert d["outcome"]["kind"] == "goal" and "goal" in [s["id"] for s in d["steps"]]
    assert c.post("/api/onboarding/outcome", json={"guess": True, "text": "a website for my bakery"}).json() == {"kind": "project"}
    assert c.get("/api/onboarding").json()["outcome"]["kind"] == "goal", "a guess writes nothing"
    assert c.post("/api/onboarding/outcome", json={"kind": "holiday"}).status_code == 400
    assert c.post("/api/onboarding/shape", json={"shape": "army"}).status_code == 400


def test_skipping_over_http_comes_back_with_fresh_state(api):
    c, _ = api
    d = c.post("/api/onboarding/skip", json={"step": "channel"}).json()
    assert by_id(d)["channel"]["status"] == "skipped"


def test_skipping_a_required_step_over_http_is_a_400(api):
    c, _ = api
    assert c.post("/api/onboarding/skip", json={"step": "model"}).status_code == 400


def test_creating_the_agent_over_http_makes_a_real_one(api):
    c, st = api
    d = c.post("/api/onboarding/agent", json={}).json()
    assert d["ok"] and st["store"].get_subagent(d["agent"]["name"])


def test_creating_a_flow_before_an_agent_refuses_with_the_reason(api):
    c, st = api
    for s in st["store"].list_subagents():
        st["store"].delete_subagent(s["id"])
    r = c.post("/api/onboarding/flow", json={})
    assert r.status_code == 400 and "build an agent first" in r.json()["error"]


def test_the_flow_route_rosters_the_agent_that_exists(api):
    c, st = api
    c.post("/api/onboarding/agent", json={})
    d = c.post("/api/onboarding/flow", json={}).json()
    assert d["ok"] and d["flow"]["roster"]


def test_a_config_written_before_setup_finishes_does_not_skip_onboarding():
    """`is_first_run()` reads the RAW file, so anything calling save_config() early
    used to leave a config with no key at all — which the grandfather clause reads
    as 'an old install, already set up'. Seeding it in DEFAULTS says so out loud."""
    from agentos import config as cfgmod
    assert cfgmod.DEFAULTS.get("setup_complete") is False


def test_a_machine_that_is_not_set_up_says_so_when_the_server_starts(monkeypatch, capsys):
    """The browser wizard opens itself; the headless half had nothing.

    On a machine nobody is sitting in front of, "it is set up when you open it" is
    not true — there is no browser to open it in, and the arc's terminal entry point
    (`bento setup`) was named only in the last lines of the installer, minutes of log
    scroll earlier. It belongs next to the URL, on every start, until it is done.
    """
    from agentos import __main__ as cli
    from agentos import config as cfgmod

    monkeypatch.setattr(cli, "_bind_problem", lambda h, p: ("free", ""))
    monkeypatch.setattr(cli, "_run_server", lambda *a, **k: None)

    monkeypatch.setattr(cfgmod, "is_first_run", lambda: True)
    monkeypatch.setenv("AGENTOS_BOUND_PORT", "8399")         # serve() sets it; this puts it back for whatever runs next
    cli.serve("127.0.0.1", 8399, False, "fail")
    assert "bento setup" in capsys.readouterr().out

    monkeypatch.setattr(cfgmod, "is_first_run", lambda: False)
    cli.serve("127.0.0.1", 8399, False, "fail")
    assert "bento setup" not in capsys.readouterr().out, (
        "a machine that has been set up is still being told to set itself up")


# ---------------------------------------------------------------------------
# Three questions, then the one step that does what somebody came for
# ---------------------------------------------------------------------------

def test_a_new_machine_is_asked_three_things(store):
    """Measured on the setup this replaces (packaging/dev/first-run): eleven steps on a rail and
    fourteen presses before anything was made."""
    st = ob.state({}, store)
    assert [s["id"] for s in st["steps"]] == ["account", "model", "outcome"] and st["next"] == "account"
    assert len(st["more"]) == len(ob.STEPS) - 3, "nothing is gone: the rest is in the Setup app"


def test_a_machine_that_finished_setup_sees_every_step_in_the_setup_app(store):
    st = ob.state({"setup_complete": True}, store)
    assert [s["id"] for s in st["steps"]] == [s.id for s in ob.STEPS]
    assert st["more"] == []
    every = ob.state({}, store, show_all=True)
    assert {s["id"] for s in every["steps"]} == {s.id for s in ob.STEPS}
    assert by_id(every)["agent"]["extra"] is True
    assert every["total"] == 3, "the count is this setup's, whatever is shown"


def test_a_company_is_a_door_like_the_others(store):
    from agentos import company
    cfg: dict = {"agent_name": "Bento"}
    ob.set_outcome(cfg, "company", "run a small design studio")
    ids = [s["id"] for s in ob.state(cfg, store)["steps"]]
    assert ids == ["account", "model", "outcome", "company"]
    raw = company.from_words("a design studio", ["sales"])
    plan, _ = company.normalize(raw, ["fetch_url", "save_report", "recall"])
    company.apply(cfg, store, plan, {})
    assert by_id(ob.state(cfg, store))["company"]["status"] == "done"
    # somebody who had already said "a company" to the older question isn't asked again
    older: dict = {}
    ob.set_shape(older, "company", "founder")
    assert "company" in ob.plan(older) and older["persona"] == "founder"


def test_a_screen_of_its_own_adds_the_kiosk_steps(store):
    cfg: dict = {}
    ob.set_shape(cfg, "one", screen=True)
    ids = [s["id"] for s in ob.state(cfg, store)["steps"]]
    assert set(ob.SCREEN_STEPS) <= set(ids)
    assert not set(ob.SCREEN_STEPS) & set(ob.plan({}))


def test_an_older_answer_is_checked_and_starting_over_asks_again(store):
    cfg: dict = {}
    with pytest.raises(ValueError):
        ob.set_shape(cfg, "a franchise")
    with pytest.raises(ValueError):
        ob.set_shape(cfg, "one", "astronaut")
    ob.set_outcome(cfg, "company", "x")
    ob.restart(cfg)
    assert ob.shape_of(cfg) == {} and ob.plan(cfg) == ["account", "model", "outcome"]


def test_every_plan_names_real_steps_and_the_terminal_can_walk_them():
    from agentos import setup_tui
    for steps in (ob.CORE, ob.SCREEN_STEPS, [k for k in ob.OUTCOMES if ob.OUTCOMES[k]]):
        assert set(steps) <= set(ob.BY_ID)
    assert set(ob.BY_ID) <= set(setup_tui.HANDLERS)


def test_setup_is_not_done_until_the_account_is_made(tmp_path, monkeypatch):
    """`needs_account` is the one answer: the wizard, `bento setup`, `bento update` and the
    server's mark-complete all ask it. It asks a machine that finished setup before the
    account was required too, and never a Zero or a machine set up from a hub."""
    from agentos import config as cfgmod, users as usersmod
    monkeypatch.delenv("AGENTOS_NO_ACCOUNT_STEP", raising=False)
    monkeypatch.setattr(cfgmod, "AGENTOS_HOME", tmp_path / "m")
    monkeypatch.setattr(cfgmod, "CONFIG_PATH", tmp_path / "m" / "config.json")
    usersmod.reset_caches()
    try:
        assert ob.needs_account({}) is True, "a new machine starts with the account"
        assert ob.needs_account({"setup_complete": True}) is True, "an older finished setup is asked"
        assert ob.plan({"setup_complete": True}) == ["account"], "and sees only that step"
        assert ob.plan({"setup_complete": True, "onboarding": {"shape": "one"}}) == ["account"], (
            "whatever it answered before")
        assert ob.needs_account({"zero": {"hub": "home", "execution": "hub"}}) is False
        assert ob.plan({"zero": {"hub": "home", "execution": "hub"}}) == ["model", "outcome"]
        usersmod.create("ada", "hunter2hunter")
        assert ob.needs_account({}) is False
        assert usersmod.list_users()[0]["role"] == "admin", "the first account is an admin"
        assert ob.plan({"setup_complete": True}) == [s.id for s in ob.STEPS]
    finally:
        usersmod.reset_caches()


def test_until_the_account_exists_every_other_step_waits_on_it(store, tmp_path, monkeypatch):
    from agentos import config as cfgmod, users as usersmod
    monkeypatch.delenv("AGENTOS_NO_ACCOUNT_STEP", raising=False)
    monkeypatch.setattr(cfgmod, "AGENTOS_HOME", tmp_path / "m")
    monkeypatch.setattr(cfgmod, "CONFIG_PATH", tmp_path / "m" / "config.json")
    usersmod.reset_caches()
    try:
        cfg: dict = {}
        ob.set_outcome(cfg, "company", "a studio")
        st = ob.state(cfg, store)
        assert st["needs_account"] and st["next"] == "account"
        assert all("account" in s["blocked"] for s in st["steps"] if s["id"] != "account")
        usersmod.create("ada", "hunter2hunter")
        st = ob.state(cfg, store)
        assert not st["needs_account"]
        assert not any("account" in s["blocked"] for s in st["steps"])
    finally:
        usersmod.reset_caches()


def test_the_faces_refuse_to_finish_without_the_account():
    from pathlib import Path
    root = Path(__file__).resolve().parents[1]
    server = (root / "agentos/server.py").read_text()
    i = server.index('@app.post("/api/setup")')
    assert "needs_account" in server[i:i + 900]
    i = server.index('@app.get("/api/setup")')
    assert "needs_account" in server[i:i + 900], "an older machine with no account opens the wizard"
    tui = (root / "agentos/setup_tui.py").read_text()
    assert "ob.needs_account(cfg)" in tui
    assert tui.index("ob.needs_account(cfg)") < tui.index("steps = ob.news(cfg, store)"), (
        "`bento update` asks for the account before anything new")
    js = (root / "agentos/ui/src/js/14b-onboarding.js").read_text()
    assert "Make your account first" in js
    first = (root / "agentos/ui/src/js/14h-firstrun.js").read_text()
    assert "S.needs_account" in js and "S.needs_account?null:" in first, "no Finish later until the account exists"


@pytest.mark.parametrize("said,kind", [
    ("I want to run a half marathon in March", "goal"), ("ten paying customers by the end of March", "goal"),
    ("get fit", "goal"), ("write a book", "goal"), ("learn Spanish", "goal"),
    ("a website for my bakery", "project"), ("Build me an online shop for candles", "project"), ("I want a landing page", "project"),
    ("an app to track my runs", "app"), ("something that tracks what I spend", "app"), ("a tool that converts currencies", "app"),
    ("run a small recruitment agency", "company"), ("start a design studio", "company"),
    ("hello there", ""), ("hi", "")])
def test_what_somebody_says_picks_the_step_that_does_it(said, kind):
    assert ob.guess_outcome(said) == kind


@pytest.mark.parametrize("said,kind,name", [
    ("a website for my bakery", "landing", "Bakery"), ("a landing page for Harbour Yoga", "landing", "Harbour Yoga")])
def test_the_sentence_fills_the_project_in(said, kind, name):
    got = ob.guess_project(said)
    assert (got["kind"], got["name"]) == (kind, name)


def test_the_first_run_is_a_frame_of_its_own_and_starts_the_work():
    """The sentence typed in setup never reached App Studio's new start page: the box there was empty."""
    from pathlib import Path
    js = Path(__file__).resolve().parents[1] / "agentos/ui/src/js"
    first = (js / "14h-firstrun.js").read_text()
    assert "OB1_LABELS=['You','Its brain','What you came for']" in first
    assert "'Make me a small app: '+text" in first and "type:'chat'" in first, "Start makes it, with those words, in one pass in Chat"
    assert "homeMade" in (js / "01j-home.js").read_text(), "and it opens by itself when it's there"
    news = (js / "14-docs-setup.js").read_text()
    news = news[news.index("async function setupNews"):news.index("const WIZ_SAY_FALLBACK")]
    assert "toast(" in news and "    obShow({step:s.id});" not in news, "something new is said, never opened over the desktop"


def test_the_outcome_opens_one_door_and_leaves_the_others_a_tap_away(store):
    """Asked for as "a step in onboarding, outcome based: project, app, goals, what does the user intend to do"."""
    cfg: dict = {}
    ob.set_shape(cfg, "one")
    doors = {"goal", "project", "app", "company"}
    for kind in ("goal", "project", "app", "company", "look"):
        ob.set_outcome(cfg, kind, "something")
        ids = {s["id"] for s in ob.state(cfg, store)["steps"]}
        assert ids & doors == ({kind} if kind != "look" else set())
        assert doors - ids <= {m["id"] for m in ob.state(cfg, store)["more"]}
    ob.set_outcome(cfg, "goal")
    ob.skip(cfg, "goal")
    ob.set_outcome(cfg, "goal")
    assert by_id(ob.state(cfg, store))["goal"]["status"] == "todo", "choosing it again offers it again"
    ob.restart(cfg)
    assert ob.outcome_of(cfg) == {}


def test_a_goal_ticks_its_step_and_deleting_it_unticks(store):
    from agentos import goals
    cfg: dict = {}
    ob.set_shape(cfg, "one")
    ob.set_outcome(cfg, "goal", "learn to swim")
    assert by_id(ob.state(cfg, store))["goal"]["status"] == "todo"
    g = goals.create(cfg, store, "Learn to swim", company="none")["goal"]
    assert by_id(ob.state(cfg, store))["goal"]["status"] == "done"
    goals.remove(store, g["id"])
    assert by_id(ob.state(cfg, store))["goal"]["status"] == "todo"


def test_an_ordinary_sentence_is_an_answer(tmp_path):
    """Setup said "say it in a sentence" and turned "three easy dinners for this week" away: none of the cards
    fits the commonest thing anybody asks. It is asked, in chat, and nothing is set up."""
    cfg = {}
    assert ob.set_outcome(cfg, "", "Three easy dinners for this week with a shopping list") == {
        "kind": "ask", "text": "Three easy dinners for this week with a shopping list"}
    assert ob.OUTCOMES["ask"] == ""
    from agentos.memory import Store
    for kind in ob.OUTCOMES:                 # every answer is one the arc can say back: the first live press was a 500
        c = {}
        ob.set_outcome(c, kind, "hello there")
        assert next(x for x in ob.state(c, Store(tmp_path / "a.db"), show_all=True)["steps"] if x["id"] == "outcome")["status"] == "done"
    with pytest.raises(ValueError):
        ob.set_outcome({}, "", "")
    js = (Path(__file__).parent.parent / "agentos/ui/src/js/14b-onboarding.js").read_text()
    assert "obAskFirst(st.text.trim())" in js and "value:'ask'" in js
