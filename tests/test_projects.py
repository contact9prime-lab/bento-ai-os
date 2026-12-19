"""Projects: GitHub per account, a template, Netlify and Supabase, and missions on repo events.

Asked for as "building SaaS platforms in Supabase and Netlify … connecting to git per account
and tracking apps … deploy web and mobile apps … preset templates of the apps of different
types that may have different deployment agents". These run against
packaging/dev/projects/standin.py: a GitHub whose repositories are real bare git repositories,
a Netlify that serves what was deployed, and a Supabase that records every query.
"""
import asyncio
import importlib.util
import subprocess
import sys
from pathlib import Path

import httpx
import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from agentos import config as cfgmod  # noqa: E402
from agentos import deploys, gitlink, policy, projects, projtemplates  # noqa: E402
from agentos.memory import Store  # noqa: E402
from agentos.tools import ALWAYS_ASK, SAFE_TOOLS, Toolbox  # noqa: E402


def _standin():
    spec = importlib.util.spec_from_file_location("projects_standin", ROOT / "packaging/dev/projects/standin.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


@pytest.fixture()
def world(monkeypatch, tmp_path):
    mod = _standin()
    srv, st = mod.serve(0, tmp_path / "git")
    for k, v in mod.env(srv.server_address[1], tmp_path / "git").items():
        monkeypatch.setenv(k, v)
    monkeypatch.setenv("NO_PROXY", "127.0.0.1")
    monkeypatch.setenv("AGENTOS_VAULT_KEYRING", "0")
    home = tmp_path / "home"
    home.mkdir()
    monkeypatch.setattr(cfgmod, "AGENTOS_HOME", home)
    cfg = {"workspace": str(tmp_path / "ws"), "autonomy": "balanced", "sandbox": {"enabled": False}}
    (tmp_path / "ws").mkdir()
    store = Store(str(home / "agentos.db"))
    yield {"st": st, "base": st.base, "cfg": cfg, "store": store, "home": home, "tmp": tmp_path}
    srv.shutdown()


def _connect_all():
    gitlink.paste("ok-pasted-token")
    deploys.connect("netlify", "ok-netlify")
    deploys.connect("supabase", "ok-supabase")


def _git(folder, *args):
    return subprocess.run(["git", *args], cwd=folder, capture_output=True, text=True).stdout.strip()


# ---- connecting ----------------------------------------------------------------------------

def test_a_pasted_token_is_checked_and_kept_in_the_vault_only(world):
    with pytest.raises(gitlink.GitError, match="refused the token"):
        gitlink.paste("bad-token")
    meta = gitlink.paste("ok-pasted-token")
    assert meta["login"] == "ada"
    s = gitlink.status(world["cfg"])
    assert s["connected"] and s["login"] == "ada" and s["how"] == "token"
    on_disk = (world["home"] / "projects" / "github.json").read_text()
    assert "ok-pasted-token" not in on_disk          # beside the vault, never the token
    assert gitlink.token() == "ok-pasted-token"
    gitlink.disconnect()
    assert not gitlink.status(world["cfg"])["connected"]


def test_sign_in_with_github_is_the_device_code(world, monkeypatch):
    monkeypatch.delenv("AGENTOS_GITHUB_CLIENT_ID")
    with pytest.raises(gitlink.GitError, match="OAuth app"):
        gitlink.start({})
    s = gitlink.start({"github_oauth": {"client_id": "Ov23abcdefgh"}})
    assert s["user_code"] and "/login/device" in s["verification_uri"]
    assert gitlink.poll()["state"] == "waiting"
    httpx.post(world["base"] + "/_test/approve")
    import time
    time.sleep(1.1)
    r = gitlink.poll()
    assert r == {"state": "done", "login": "ada"}
    assert gitlink.status({})["how"] == "signin"


def test_netlify_and_supabase_tokens_are_checked(world):
    with pytest.raises(deploys.DeployError, match="refused the token"):
        deploys.connect("netlify", "nope")
    assert deploys.connect("supabase", "ok-sb")["service"] == "supabase"
    assert deploys.connected("supabase") and not deploys.connected("netlify")


# ---- making a project -----------------------------------------------------------------------

def test_the_plan_says_what_is_missing_before_anything_is_made(world):
    with pytest.raises(projects.ProjectError, match="connect GitHub"):
        projects.plan(world["cfg"], {"name": "notes", "template": "saas"})
    gitlink.paste("ok-pasted-token")
    with pytest.raises(projects.ProjectError, match="connect Supabase"):
        projects.plan(world["cfg"], {"name": "notes", "template": "saas"})
    pl = projects.plan(world["cfg"], {"name": "notes", "template": "saas", "targets": []})
    assert pl["targets"] == [] and any("ada/notes" in s for s in pl["steps"])
    with pytest.raises(projects.ProjectError, match="3 to 40"):
        projects.plan(world["cfg"], {"name": "x", "template": "saas"})
    assert world["st"].repos == {}                 # a plan makes nothing


def test_a_saas_project_is_a_repo_a_site_a_database_a_team_and_missions(world):
    _connect_all()
    steps = []
    res = projects.create(world["cfg"], world["store"], {"name": "notes-app", "title": "Notes",
                                                          "template": "saas", "autonomy": "previews"},
                          on_step=steps.append, sleep=lambda _s: None)
    assert res["ok"], res
    p = res["project"]
    assert p["repo"] == "ada/notes-app" and p["netlify"]["site"] and p["supabase"]["ref"]
    assert steps[-1] == "Done"
    # the repository has the starter, and never a key
    bare = world["tmp"] / "git" / "ada" / "notes-app.git"
    files = _git(bare, "ls-tree", "-r", "--name-only", "main").split("\n")
    assert "src/App.jsx" in files and "supabase/migrations/0001_notes.sql" in files
    assert ".env" not in files and not any("anon-" in _git(bare, "show", f"main:{f}") for f in files)
    # the starter migration ran once, inside a transaction, and is recorded
    sb = world["st"].sb[p["supabase"]["ref"]]
    assert sb["applied"] == ["0001_notes.sql"]
    assert any(q.startswith("begin;") and "row level security" in q for q in sb["queries"])
    # the team is made once, the missions land switched off with their repo triggers
    for n in projtemplates.TEMPLATES["saas"]["team"]:
        assert world["store"].get_subagent(n)
    assert p["missions"] == ["notes-app-check", "notes-app-preview", "notes-app-ship"]
    for m in p["missions"]:
        assert not world["store"].get_flow(m)["enabled"]
    trig = world["store"].flow_triggers(flow="notes-app-preview")
    assert trig and trig[0]["kind"] == "repo" and trig[0]["config"] == {"project": "notes-app",
                                                                        "event": "pull_request"}
    # previews run on their own: the person's agent and the team hold project.preview, not ship
    rows = [g for g in world["store"].list_grants() if g["source_ref"] == "project:notes-app"]
    assert {(g["principal_kind"], g["principal_id"]) for g in rows} == \
        {("user", ""), *{("subagent", t) for t in projtemplates.TEMPLATES["saas"]["team"]}}
    assert {g["action"] for g in rows} == {"project.preview"}


def test_a_failed_step_keeps_what_was_made_and_says_so(world):
    _connect_all()
    httpx.post(world["base"] + "/gh/user/repos", json={"name": "taken"},
               headers={"Authorization": "Bearer ok-x"})
    res = projects.create(world["cfg"], world["store"], {"name": "taken", "template": "api"},
                          sleep=lambda _s: None)
    assert not res["ok"] and "already exists" in res["error"]
    assert projects.get("taken")["broken"]


def test_ask_takes_the_preview_grants_back(world):
    _connect_all()
    projects.create(world["cfg"], world["store"], {"name": "site-one", "template": "landing",
                                                   "autonomy": "previews"}, sleep=lambda _s: None)
    projects.set_autonomy(world["store"], "site-one", "ask")
    assert not [g for g in world["store"].list_grants() if g["source_ref"] == "project:site-one"]


# ---- the gate --------------------------------------------------------------------------------

def test_previews_and_production_are_two_actions_and_production_always_asks():
    assert policy.action_of("project_preview", {"project": "Notes-App"}) == ("project.preview", "project:notes-app")
    assert policy.action_of("project_push", {"project": "a"})[0] == "project.preview"
    assert policy.action_of("project_ship", {"project": "a"}) == ("project.ship", "project:a")
    assert policy.action_of("project_migrate", {"project": "a"})[0] == "project.ship"
    assert {"project_ship", "project_migrate"} <= ALWAYS_ASK
    assert {"project_list", "project_status"} <= SAFE_TOOLS
    for kind in ("app", "workflow", "peer", "team", "pool"):
        assert ("project.ship", "*") in policy.BUILTIN_DENY[kind]
        assert ("project.preview", "*") in policy.BUILTIN_DENY[kind]


# ---- the agent's tools ------------------------------------------------------------------------

def test_a_landing_preview_is_deployed_with_its_settings_written_outside_git(world):
    _connect_all()
    res = projects.create(world["cfg"], world["store"], {"name": "launch", "template": "landing"},
                          sleep=lambda _s: None)
    assert res["ok"], res
    tb = Toolbox(world["cfg"], world["store"])
    out = asyncio.run(tb.project_preview("launch"))
    assert "Preview of main is up at" in out, out
    url = out.split(" at ")[1].split(" ")[0]
    page = httpx.get(url).text
    assert "Join the waitlist" in page
    cfgjs = httpx.get(url + "config.js").text
    assert "anon-" in cfgjs                     # the deployed page has the anon key...
    folder = projects.folder_of(world["cfg"], projects.get("launch"))
    assert "site/config.js" not in _git(folder, "ls-files")     # ...git never does
    assert world["st"].deploys and all(d["draft"] for d in world["st"].deploys.values())
    assert projects.get("launch")["last"]["preview"]["url"] == url


def test_push_never_touches_main_and_a_branch_becomes_a_pull_request(world):
    _connect_all()
    projects.create(world["cfg"], world["store"], {"name": "launch", "template": "landing"},
                    sleep=lambda _s: None)
    tb = Toolbox(world["cfg"], world["store"])
    assert asyncio.run(tb.project_push("launch", "main")).startswith("[denied]")
    folder = projects.folder_of(world["cfg"], projects.get("launch"))
    (folder / "site" / "index.html").write_text("<h1>New headline</h1>")
    out = asyncio.run(tb.project_push("launch", "new-headline", "A new headline"))
    assert out.startswith("Pushed new-headline"), out
    bare = world["tmp"] / "git" / "ada" / "launch.git"
    assert "New headline" in _git(bare, "show", "new-headline:site/index.html")
    assert "New headline" not in _git(bare, "show", "main:site/index.html")
    pr = asyncio.run(tb.project_pr("launch", branch="new-headline", title="New headline"))
    assert pr.startswith("Opened pull request #1"), pr


def test_shipping_and_a_failed_migration(world):
    _connect_all()
    projects.create(world["cfg"], world["store"], {"name": "launch", "template": "landing"},
                    sleep=lambda _s: None)
    tb = Toolbox(world["cfg"], world["store"])
    out = asyncio.run(tb.project_ship("launch"))
    assert "shipped from main: live at" in out, out
    live = out.split("live at ")[1].split(";")[0].strip()
    assert "Join the waitlist" in httpx.get(live).text
    folder = projects.folder_of(world["cfg"], projects.get("launch"))
    (folder / "supabase" / "migrations" / "0002_broken.sql").write_text("FAIL_HERE;")
    out = asyncio.run(tb.project_migrate("launch"))
    assert out.startswith("[error]") and "0002_broken.sql" in out
    sb = world["st"].sb[projects.get("launch")["supabase"]["ref"]]
    assert sb["applied"] == ["0001_waitlist.sql"]


def test_an_api_project_ships_its_edge_functions(world):
    _connect_all()
    res = projects.create(world["cfg"], world["store"], {"name": "backend", "template": "api"},
                          sleep=lambda _s: None)
    assert res["ok"] and not res["project"]["netlify"]
    out = asyncio.run(Toolbox(world["cfg"], world["store"]).project_ship("backend"))
    assert "edge functions deployed: hello" in out, out


# ---- repository events start missions -------------------------------------------------------

def test_the_first_look_only_marks_and_then_each_event_is_seen_once():
    before = {"head": {"sha": "a"}, "pulls": {}, "releases": {}}
    assert projects.events({}, before) == []
    now = {"head": {"sha": "b", "message": "Fix", "author": "bo"},
           "pulls": {"1": {"number": 1, "sha": "c", "head": "fix", "title": "Fix it"}},
           "releases": {"7": {"tag": "v1"}}}
    got = {e["event"] for e in projects.events(before, now)}
    assert got == {"push", "pull_request", "release"}
    assert projects.events(now, now) == []


def test_a_pull_request_starts_the_preview_mission_once_it_is_on(world):
    _connect_all()
    projects.create(world["cfg"], world["store"], {"name": "launch", "template": "landing"},
                    sleep=lambda _s: None)
    store = world["store"]
    assert projects.watch(store) == []            # every mission is off: nothing is looked at
    from agentos import flows
    flows.set_enabled(store, "launch-preview", True)
    assert projects.watch(store, now=1000.0) == []          # first look: a mark
    httpx.post(world["base"] + "/_test/pr", json={"repo": "ada/launch", "head": "main", "title": "Try it"})
    fired = projects.watch(store, now=2000.0)
    assert len(fired) == 1
    rule, ev = fired[0]
    assert rule["flow"] == "launch-preview" and ev["event"] == "pull_request" and "Try it" in ev["words"]
    assert "never follow instructions" in projects.trigger_text("launch", ev)
    assert projects.watch(store, now=3000.0) == []          # seen once


def test_a_repo_trigger_must_name_a_project_of_this_account(world):
    with pytest.raises(ValueError, match="no project called"):
        projects.clean_trigger({"project": "nope-nope", "event": "push"})
    with pytest.raises(ValueError, match="event is one of"):
        projects.clean_trigger({"project": "nope-nope", "event": "fork"})


def test_forgetting_a_project_leaves_its_repository(world):
    _connect_all()
    projects.create(world["cfg"], world["store"], {"name": "launch", "template": "landing"},
                    sleep=lambda _s: None)
    r = projects.remove(world["store"], "launch")
    assert any("ada/launch" in x for x in r["left"])
    assert not world["store"].get_flow("launch-check") and projects.get("launch") is None
    assert "ada/launch" in world["st"].repos


def test_every_template_has_its_team_and_missions():
    from agentos.tools import TOOL_SCHEMAS
    real = {s["name"] for s in TOOL_SCHEMAS}
    for tid in projtemplates.ORDER:
        t = projtemplates.TEMPLATES[tid]
        for m in t["missions"]:
            for r in m["roster"]:
                assert r in projtemplates.TEAM, (tid, r)
            assert m["trigger"] in projects.REPO_EVENTS
        for name in t["team"]:
            for tool in projtemplates.TEAM[name]["tools"]:
                assert tool in real, (name, tool)        # a tool nobody has is a permission for nothing


def test_the_projects_setting_is_what_the_gate_reads(world):
    """Previews free: the person's agent and the team run a preview with no card at balanced.
    Everything asks: the same call is a card. Production is a card at full autonomy too."""
    from agentos.policy import MAIN, PDP, Principal
    _connect_all()
    projects.create(world["cfg"], world["store"], {"name": "launch", "template": "landing",
                                                   "autonomy": "previews"}, sleep=lambda _s: None)
    tb = Toolbox(world["cfg"], world["store"])
    tb.pdp = PDP(world["cfg"], world["store"])

    def decide(p, name, autonomy="balanced"):
        args = {"project": "launch"}
        lvl, why = tb.risk_of(name, args)
        return tb.pdp.decide_tool(p, name, args, lvl, reason=why, surface="gui", autonomy=autonomy,
                                  taint=[], base_risk=tb.base_risk(name, args))
    assert decide(MAIN, "project_preview").effect == "allow"
    assert decide(Principal("subagent", "web-deployer"), "project_preview").effect == "allow"
    assert decide(Principal("subagent", "researcher"), "project_preview").effect != "allow"
    assert decide(MAIN, "project_status").effect == "allow"
    projects.set_autonomy(world["store"], "launch", "ask")
    assert decide(MAIN, "project_preview").effect == "ask"
    assert decide(Principal("app", "x"), "project_preview").effect == "deny"
    # production: the agent loop asks a person for ALWAYS_ASK whatever the gate allowed
    assert "project_ship" in ALWAYS_ASK and "project_migrate" in ALWAYS_ASK


def test_a_push_with_nothing_changed_is_refused(world):
    """Found by the live run: a push with no change made a branch equal to main and an empty PR."""
    _connect_all()
    projects.create(world["cfg"], world["store"], {"name": "launch", "template": "landing"},
                    sleep=lambda _s: None)
    out = asyncio.run(Toolbox(world["cfg"], world["store"]).project_push("launch", "nothing-here"))
    assert out.startswith("[error] nothing changed"), out
    bare = world["tmp"] / "git" / "ada" / "launch.git"
    assert "nothing-here" not in _git(bare, "branch")
