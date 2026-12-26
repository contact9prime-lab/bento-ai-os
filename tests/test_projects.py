"""Projects: an intention with a team, its own knowledge, a git repository and extensions.

Asked for as "projects are user intentions and use cases Bento could be built upon … spin up the
set of agents and company, or use the existing one … Git, Supabase and others the way agents use
them … the project should have its own KB, context and memory". GitHub runs against
packaging/dev/projects/standin.py, a GitHub whose repositories are real bare git repositories.
Supabase, Netlify, Render and the rest are MCP servers the team uses through the gate, so nothing
here talks to them.
"""
import asyncio
import importlib.util
import subprocess
import time
import sys
from pathlib import Path

import httpx
import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from agentos import company as companymod  # noqa: E402
from agentos import config as cfgmod  # noqa: E402
from agentos import flows, gitlink, policy, projects, projtemplates  # noqa: E402
from agentos.memory import Store  # noqa: E402
from agentos.tools import ALWAYS_ASK, TOOL_SCHEMAS, Toolbox  # noqa: E402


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


def _git(folder, *args):
    return subprocess.run(["git", *args], cwd=folder, capture_output=True, text=True).stdout.strip()


def _agent(world, name):
    world["store"].save_subagent({"name": name, "soul": "helps", "tools": ["read_file"], "builtin": 0, "model": ""})
    return name


def _company(world, name="Acme"):
    companymod.create(world["cfg"], world["store"], name, "makes things")
    companymod.add_person(world["cfg"], world["store"], "", _agent(world, "maya"), "Ops")
    return next(c for c in companymod.companies(world["cfg"]) if c["name"] == name)


# ---- GitHub, per account, and the machine's sign-in app -------------------------------------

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
    with pytest.raises(gitlink.GitError, match="no GitHub app yet"):
        gitlink.start({})
    s = gitlink.start({"github_oauth": {"client_id": "Ov23abcdefgh"}})
    assert s["user_code"] and "/login/device" in s["verification_uri"]
    assert gitlink.poll()["state"] == "waiting"
    httpx.post(world["base"] + "/_test/approve")
    import time
    time.sleep(1.1)
    assert gitlink.poll() == {"state": "done", "login": "ada", "pick": False}
    assert gitlink.status({})["how"] == "signin"


def test_the_machines_github_app_lives_in_the_machines_vault(world, monkeypatch):
    """Asked for as "the vault of the user or the system, depending on how it's used": every
    account signs in through the machine's app, so its id is the machine's, kept in its vault."""
    monkeypatch.delenv("AGENTOS_GITHUB_CLIENT_ID")
    cfg = {}
    gitlink.set_client_id(cfg, "Ov23machine123")
    assert cfg["github_oauth"]["client_id"] == "vault:" + gitlink.CLIENT_ITEM
    assert gitlink.client_id(cfg) == "Ov23machine123"
    gitlink.set_client_id(cfg, "")
    assert gitlink.client_id(cfg) == ""


# ---- the kinds ------------------------------------------------------------------------------

def test_every_kind_is_a_company_plan_nothing_drops():
    """Every person's tools pass company.normalize; their work tools and every extension exist."""
    real = {s["name"] for s in TOOL_SCHEMAS}
    for kid in projtemplates.ORDER:
        k = projtemplates.KINDS[kid]
        plan, dropped = companymod.normalize(projects._plan_for(kid, "Test", "about", "goal"))
        assert not dropped, (kid, dropped)
        assert [d["name"] for d in plan["departments"]] == [d["name"] for d in k["departments"]]
        depts = {d["name"] for d in k["departments"]}
        for m in k["missions"]:
            assert m["department"] in depts, (kid, m["key"])
            assert ("repo" in m["trigger"] and m["trigger"]["repo"] in projects.REPO_EVENTS) or \
                m["trigger"].get("every") in ("daily", "weekly"), (kid, m)
        for person in projtemplates.people_of(kid):
            for t in person["work"]:
                assert t in real, (kid, person["name"], t)       # a tool nobody has is a permission for nothing
            for e in person["mcp"]:
                assert e in k["extensions"], (kid, person["name"], e)
        assert set(k["extensions"]) <= set(companymod.KIT_MCP), kid
    assert {"saas", "landing", "mobile", "api", "social", "ads", "custom"} == set(projtemplates.ORDER)


def test_a_saas_is_three_tiers_with_render_for_the_backend():
    k = projtemplates.KINDS["saas"]
    assert {"supabase", "netlify", "render"} <= set(k["extensions"])
    files = projtemplates.files_for("saas", "notes-app", "Notes")
    assert "render.yaml" in files and "server/index.js" in files and "web/src/App.jsx" in files
    assert "supabase/migrations/0001_notes.sql" in files
    assert "notes-app-api" in files["render.yaml"]
    for body in files.values():                       # no key in a repository, public or not
        assert "anon-" not in body and "service_role" not in body


# ---- making a project -----------------------------------------------------------------------

def test_the_plan_says_what_it_will_do_and_makes_nothing(world):
    pl = projects.plan(world["cfg"], {"name": "notes", "kind": "saas"})
    assert pl["github"] == "none"                     # not signed in: the repository stays here
    assert any("company for it" in s for s in pl["steps"])
    assert any("Supabase" in s and "Render" in s for s in pl["steps"])
    with pytest.raises(projects.ProjectError, match="sign in to GitHub"):
        projects.plan(world["cfg"], {"name": "notes", "kind": "saas", "github": "new"})
    with pytest.raises(projects.ProjectError, match="3 to 40"):
        projects.plan(world["cfg"], {"name": "x", "kind": "saas"})
    with pytest.raises(projects.ProjectError, match="one of your companies"):
        projects.plan(world["cfg"], {"name": "notes", "kind": "saas", "team": {"mode": "existing", "company": "nope"}})
    assert world["st"].repos == {} and projects.load_all() == []


def test_a_project_spins_up_its_own_company_and_the_open_one_stays_open(world):
    acme = _company(world)
    steps = []
    res = projects.create(world["cfg"], world["store"],
                          {"name": "notes-app", "title": "Notes", "kind": "saas", "brief": {"goal": "Notes for teams"}},
                          on_step=steps.append)
    assert res["ok"], res
    p = res["project"]
    assert p["company"]["made"] and p["company"]["name"] == "Notes"
    open_now = next(c for c in companymod.companies(world["cfg"]) if c["active"])
    assert open_now["id"] == acme["id"]                            # making a project never moves your desktop
    co = companymod.find(world["cfg"], p["company"]["id"])
    assert co and co["space_id"] == p["space_id"]                  # the company made for it shares its space
    assert set(p["people"]) == {"app-builder", "api-builder", "db-keeper", "release-manager"}
    rel = world["store"].get_subagent("release-manager")
    assert {"mcp:netlify", "mcp:render", "mcp:supabase"} <= set(rel["tools"])
    assert "write_file" in world["store"].get_subagent("app-builder")["tools"]
    for m in p["missions"]:
        f = world["store"].get_flow(m)
        assert f["space_id"] == p["space_id"] and not f["enabled"]
    folder = projects.folder_of(world["cfg"], p)
    assert (folder / ".git").is_dir() and "Start Notes with Bento" in _git(folder, "log", "--format=%s")
    assert steps[-1] == "Done"


def test_a_project_in_a_company_you_have_adds_the_team_there_with_a_space_of_its_own(world):
    acme = _company(world)
    res = projects.create(world["cfg"], world["store"],
                          {"name": "buzz", "kind": "social", "team": {"mode": "existing", "company": acme["id"]}})
    assert res["ok"], res
    p = res["project"]
    assert not p["company"]["made"] and p["company"]["id"] == acme["id"]
    assert p["space_id"] and p["space_id"] != acme["space_id"]     # its own knowledge
    assert companymod.of_space(world["cfg"], p["space_id"])["id"] == acme["id"]   # and still Acme's work
    depts = {d["name"]: d["members"] for d in companymod.departments_of(world["cfg"], world["store"], acme["id"])}
    assert "content-lead" in depts.get("Content", []) and "audience-analyst" in depts.get("Growth", [])
    roster = [r["subagent"] for r in world["store"].get_flow("buzz-report")["roster"]]
    assert roster == ["audience-analyst"]


def test_a_project_can_use_a_companys_own_people_and_add_nobody(world):
    acme = _company(world)
    res = projects.create(world["cfg"], world["store"],
                          {"name": "idea", "kind": "custom",
                           "team": {"mode": "existing", "company": acme["id"], "add_people": False}})
    assert res["ok"], res
    assert res["project"]["people"] == ["maya"]
    assert world["store"].get_subagent("maya")["tools"] == ["read_file"]   # their kit is theirs, untouched
    assert not world["store"].get_subagent("idea-planner")


def test_with_github_the_repository_is_made_and_pushed(world):
    gitlink.paste("ok-pasted-token")
    res = projects.create(world["cfg"], world["store"], {"name": "launch", "kind": "landing"})
    assert res["ok"], res
    assert res["project"]["repo"] == "ada/launch" and "ada/launch" in world["st"].repos
    bare = world["tmp"] / "git" / "ada" / "launch.git"
    assert "main" in _git(bare, "branch")


# ---- what agents working on it hear, and what it knows --------------------------------------

def test_the_brief_is_heard_in_the_projects_space_and_nowhere_else(world):
    from agentos.agent import memory_text
    res = projects.create(world["cfg"], world["store"], {"name": "launch", "kind": "landing",
                                                         "brief": {"goal": "Fill the waitlist", "audience": "bakers"}})
    sid = res["project"]["space_id"]
    txt, _ = asyncio.run(memory_text(world["cfg"], world["store"], sid))
    assert "Fill the waitlist" in txt and "bakers" in txt and 'project="launch"' in txt
    assert "Netlify" in txt and "asks the person" in txt
    out, _ = asyncio.run(memory_text(world["cfg"], world["store"], ""))
    assert "Fill the waitlist" not in out
    projects.set_brief(world["store"], "launch", {"notes": "Never promise a date"})
    txt, _ = asyncio.run(memory_text(world["cfg"], world["store"], sid))
    assert "Never promise a date" in txt and "Fill the waitlist" in txt


def test_what_it_knows_is_filed_in_its_own_space(world):
    res = projects.create(world["cfg"], world["store"], {"name": "launch", "kind": "landing"})
    projects.add_knowledge(world["store"], "launch", "The launch is on a Tuesday")
    k = projects.knowledge(world["store"], res["project"])
    assert k["memories"] == 1 and k["recent"][0]["text"] == "The launch is on a Tuesday"
    sid = res["project"]["space_id"]
    assert world["store"].search_memories("", scope="user", space=sid)[0]["space_id"] == sid
    with pytest.raises(projects.ProjectError):
        projects.add_knowledge(world["store"], "launch", "   ")
    cid = projects.chat(world["store"], "launch")
    assert world["store"].get_conversation(cid)["space_id"] == sid


def test_a_project_has_one_chat_that_every_door_opens_and_it_is_under_chats_projects_tab(world):
    """The wizard's end, Chat about it and Chat's Projects tab all open the same conversation;
    another one is only started when asked for, and every one is listed under its project."""
    from agentos import chattabs
    projects.create(world["cfg"], world["store"], {"name": "launch", "kind": "landing", "title": "Launch"})
    first = projects.chat(world["store"], "launch")
    assert projects.chat(world["store"], "launch") == first          # the same one, every door
    second = projects.chat(world["store"], "launch", new=True)
    assert second != first and projects.chat(world["store"], "launch") == first
    other = world["store"].create_conversation("Groceries", origin="user")
    tagged = {c["id"]: c for c in chattabs.tag(world["store"], world["store"].list_conversations())}
    for cid in (first, second):
        assert tagged[cid]["tab"] == "projects"
        assert tagged[cid]["project"]["name"] == "launch" and tagged[cid]["project"]["title"] == "Launch"
        assert tagged[cid]["project"]["kind"] == "Landing page"
    assert tagged[other]["tab"] == "desktop" and "project" not in tagged[other]
    assert chattabs.counts(list(tagged.values()))["projects"] == 2
    assert chattabs.NAMES["projects"] == "Projects"
    # a chat that was deleted is made again rather than opened
    world["store"].delete_conversation(first)
    again = projects.chat(world["store"], "launch")
    assert again != first and world["store"].get_conversation(again)


def test_the_team_asks_before_it_builds_and_the_brief_tells_it_so(world):
    """The project's first chat opens with the kind's questions (pictures always among them), and
    every agent in its space is told to build from the answers, not hand the template back."""
    projects.create(world["cfg"], world["store"], {"name": "emerkai", "kind": "landing", "title": "Emerkai",
                                                   "brief": {"goal": "A site for a watch brand"}})
    cid = projects.chat(world["store"], "emerkai")
    msgs = world["store"].get_messages(cid)
    assert len(msgs) == 1 and msgs[0]["role"] == "assistant"
    text = msgs[0]["content"]
    assert text.startswith("Before we build Emerkai, a few questions")
    assert "Attach them here" in text and "Higgsfield or Canva" in text and "go ahead" in text
    for q in projtemplates.questions_for("landing"):
        assert q in text
    assert projects.get("emerkai")["intake"] == "asked"
    # asked once: another chat, or the same one opened again, adds no second set
    projects.chat(world["store"], "emerkai")
    other = projects.chat(world["store"], "emerkai", new=True)
    assert len(world["store"].get_messages(cid)) == 1 and world["store"].get_messages(other) == []
    note = projects.note(projects.get("emerkai")["space_id"])
    assert "Build from their answers" in note and "never hand the starting template back" in note
    # every kind asks something, and the ones that make a page can make pictures
    for k in projtemplates.ORDER:
        assert len(projtemplates.questions_for(k)) >= 4
    for k in ("saas", "landing", "mobile"):
        assert "higgsfield" in projtemplates.KINDS[k]["extensions"]


def test_the_built_page_is_reached_through_a_ticket_with_no_cookie(world, monkeypatch):
    """A sandboxed frame sends no cookie for what the page loads after itself, so its stylesheet was
    refused on a machine with accounts and the page drew unstyled. It is served under a ticket in
    the address, issued by the server, for one project, files only, until it ends."""
    from fastapi.testclient import TestClient
    from agentos import server
    res = projects.create(world["cfg"], world["store"], {"name": "launch", "kind": "landing"})
    p = res["project"]
    folder = projects.folder_of(world["cfg"], p)
    (folder / "secret.txt").write_text("not for the page")
    monkeypatch.setattr(projects, "get", lambda n: p if n == "launch" else None)
    monkeypatch.setattr(projects, "site_folder", lambda cfg, pp: folder / "site")
    tok = "t" * 32
    monkeypatch.setitem(server.state, "site_tickets",
                        {tok: {"name": "launch", "uid": "", "sid": "", "exp": time.time() + 60}})
    with TestClient(server.app) as c:
        r = c.get(f"/api/site/{tok}/")
        assert r.status_code == 200 and "waitlist" in r.text.lower()
        assert r.headers["content-security-policy"] == "sandbox allow-scripts allow-forms"
        assert c.get(f"/api/site/{tok}/style.css").headers["content-type"].startswith("text/css")
        assert c.get(f"/api/site/{tok}/%2e%2e/secret.txt").status_code == 404
        assert c.get("/api/site/" + "u" * 32 + "/").status_code == 404        # a ticket nobody issued
        assert c.post(f"/api/site/{tok}/").status_code in (404, 405)         # files only
        server.state["site_tickets"][tok]["exp"] = time.time() - 1
        assert c.get(f"/api/site/{tok}/").status_code == 404                  # an ended one
    # the gate admits only a live ticket's GET, never anything else under /api/site
    class R:
        def __init__(self, path, method="GET"):
            self.url = type("U", (), {"path": path})()
            self.method = method
    server.state["site_tickets"][tok]["exp"] = time.time() + 60
    assert server._site_ticket_entry(R(f"/api/site/{tok}/x.css"))
    assert not server._site_ticket_entry(R(f"/api/site/{tok}/x.css", "POST"))
    assert not server._site_ticket_entry(R("/api/projects/launch/site/"))
    assert not server._site_ticket_entry(R("/api/config"))


def test_the_new_project_page_is_a_wizard_that_ends_in_the_chat():
    js = (ROOT / "agentos" / "ui" / "src" / "js" / "27e-projects.js").read_text()
    assert "PROJ_STEPS=['What','Name and goal','Who works on it','Its files','Make it']" in js
    assert "kStepper(PROJ_STEPS" in js
    assert "projStep(1)" in js                    # picking a kind moves on by itself
    assert "if(ev.ok)projChat(ev.name,'')" in js       # made: open its chat, where the team asks first
    assert "convTab('projects')" in js
    assert "if(!gh){f.ghAsked=true;page.append(projGitHub(true))}" in js   # GitHub is connected in the wizard
    chat = (ROOT / "agentos" / "ui" / "src" / "js" / "10-chat.js").read_text()
    assert "CONVTAB==='projects'" in chat and "projOpen(k)" in chat


# ---- extensions: MCP servers, seen by the agents that use them, decided at the gate ---------

def test_an_extension_in_a_kit_is_that_servers_tools_as_set_up_here():
    schemas = [{"name": "mcp_supabase_prod_apply_migration"}, {"name": "mcp_supabase_prod_list_tables"},
               {"name": "mcp_netlify_deploy"}, {"name": "read_file"}]
    cfg = {"mcp_servers": {"supabase-prod": {}, "netlify": {}}}
    assert companymod.kit_server(cfg, "supabase") == "supabase-prod"
    assert companymod.kit_server(cfg, "render") == ""
    got = flows.expand_mcp(["read_file", "mcp:supabase", "mcp:render", "mcp:netlify"], schemas, cfg)
    assert got == ["read_file", "mcp_supabase_prod_apply_migration", "mcp_supabase_prod_list_tables",
                   "mcp_netlify_deploy"]


def test_the_page_says_which_extensions_are_set_up(world):
    world["cfg"]["mcp_servers"] = {"supabase": {}}
    res = projects.create(world["cfg"], world["store"], {"name": "launch", "kind": "landing"})
    ex = {e["id"]: e for e in projects.extensions(world["cfg"], res["project"])}
    assert ex["supabase"]["added"] and ex["supabase"]["server"] == "supabase"
    assert not ex["netlify"]["added"] and ex["netlify"]["search"] == "netlify"


# ---- the gate -------------------------------------------------------------------------------

def test_a_branch_and_a_pull_request_are_the_projects_one_action():
    assert policy.action_of("project_push", {"project": "Notes-App"}) == ("project.preview", "project:notes-app")
    assert policy.action_of("project_pr", {"project": "a"})[0] == "project.preview"
    names = {s["name"] for s in TOOL_SCHEMAS}
    assert not {"project_preview", "project_ship", "project_migrate"} & names   # deploys are the extensions'
    assert not {"project_ship", "project_migrate"} & ALWAYS_ASK


def test_the_projects_setting_is_what_the_gate_reads(world):
    from agentos.policy import MAIN, PDP, Principal
    projects.create(world["cfg"], world["store"], {"name": "launch", "kind": "landing", "autonomy": "previews"})
    tb = Toolbox(world["cfg"], world["store"])
    tb.pdp = PDP(world["cfg"], world["store"])

    def decide(p, name, autonomy="balanced"):
        args = {"project": "launch"}
        lvl, why = tb.risk_of(name, args)
        return tb.pdp.decide_tool(p, name, args, lvl, reason=why, surface="gui", autonomy=autonomy,
                                  taint=[], base_risk=tb.base_risk(name, args))
    assert decide(MAIN, "project_push").effect == "allow"
    assert decide(Principal("subagent", "site-builder"), "project_push").effect == "allow"
    assert decide(Principal("subagent", "researcher"), "project_push").effect != "allow"
    assert decide(MAIN, "project_status").effect == "allow"
    projects.set_autonomy(world["store"], "launch", "ask")
    assert decide(MAIN, "project_push").effect == "ask"
    assert decide(Principal("app", "x"), "project_push").effect == "deny"


# ---- git ------------------------------------------------------------------------------------

def test_push_never_touches_main_and_a_branch_becomes_a_pull_request(world):
    gitlink.paste("ok-pasted-token")
    res = projects.create(world["cfg"], world["store"], {"name": "launch", "kind": "landing"})
    folder = projects.folder_of(world["cfg"], res["project"])
    tb = Toolbox(world["cfg"], world["store"])
    assert asyncio.run(tb.project_push("launch", "main")).startswith("[denied]")
    (folder / "site" / "index.html").write_text("<h1>New</h1>")
    out = asyncio.run(tb.project_push("launch", "new-headline", "A new headline"))
    assert out.startswith("Pushed new-headline"), out
    pr = asyncio.run(tb.project_pr("launch", "new-headline", "A new headline"))
    assert pr.startswith("Opened pull request #"), pr


def test_a_push_with_nothing_changed_is_refused(world):
    gitlink.paste("ok-pasted-token")
    projects.create(world["cfg"], world["store"], {"name": "launch", "kind": "landing"})
    out = asyncio.run(Toolbox(world["cfg"], world["store"]).project_push("launch", "nothing-here"))
    assert out.startswith("[error] nothing changed"), out


def test_a_project_on_this_computer_only_commits_a_branch_and_has_no_pull_requests(world):
    res = projects.create(world["cfg"], world["store"], {"name": "idea", "kind": "custom"})
    folder = projects.folder_of(world["cfg"], res["project"])
    tb = Toolbox(world["cfg"], world["store"])
    (folder / "plan.md").write_text("# Plan\n\nStep one")
    out = asyncio.run(tb.project_push("idea", "first-plan"))
    assert out.startswith("Committed first-plan") and "isn't on GitHub" in out
    assert "first-plan" in _git(folder, "branch")
    assert asyncio.run(tb.project_pr("idea", "first-plan")).startswith("[error] idea isn't on GitHub")


# ---- the repository's events start missions --------------------------------------------------

def test_the_first_look_only_marks_and_then_each_event_is_seen_once():
    before = {"head": {"sha": "a"}, "pulls": {}, "releases": {}}
    assert projects.events({}, before) == []
    now = {"head": {"sha": "b", "message": "Fix", "author": "bo"},
           "pulls": {"1": {"number": 1, "sha": "c", "head": "fix", "title": "Fix it"}},
           "releases": {"7": {"tag": "v1"}}}
    assert {e["event"] for e in projects.events(before, now)} == {"push", "pull_request", "release"}
    assert projects.events(now, now) == []


def test_a_pull_request_starts_the_preview_mission_once_it_is_on(world):
    gitlink.paste("ok-pasted-token")
    projects.create(world["cfg"], world["store"], {"name": "launch", "kind": "landing"})
    store = world["store"]
    assert projects.watch(store) == []            # every mission is off: nothing is looked at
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


def test_forgetting_a_project_keeps_its_files_company_and_knowledge(world):
    res = projects.create(world["cfg"], world["store"], {"name": "launch", "kind": "landing"})
    p = res["project"]
    r = projects.remove(world["store"], "launch")
    assert any("company" in x for x in r["left"]) and any("knowledge" in x for x in r["left"])
    assert not world["store"].get_flow("launch-preview") and projects.get("launch") is None
    assert projects.folder_of(world["cfg"], p).is_dir()
    assert companymod.find(world["cfg"], p["company"]["id"])


# ---- the built page, looked at here ---------------------------------------------------------

def test_the_built_page_is_served_from_its_folder_only_in_the_app_sandbox(world, monkeypatch):
    from fastapi.testclient import TestClient
    from agentos import server
    res = projects.create(world["cfg"], world["store"], {"name": "launch", "kind": "landing"})
    p = res["project"]
    folder = projects.folder_of(world["cfg"], p)
    (folder / "secret.txt").write_text("not for the page")
    monkeypatch.setattr(projects, "get", lambda n: p if n == "launch" else None)
    monkeypatch.setattr(projects, "site_folder", lambda cfg, pp: folder / "site")
    with TestClient(server.app) as c:
        r = c.get("/api/projects/launch/site/")
        assert r.status_code == 200 and "waitlist" in r.text.lower()
        assert r.headers["content-security-policy"] == "sandbox allow-scripts allow-forms"
        assert c.get("/api/projects/launch/site/style.css").headers["content-type"].startswith("text/css")
        assert c.get("/api/projects/launch/site/../secret.txt").status_code == 404
        assert c.get("/api/projects/launch/site/%2e%2e/secret.txt").status_code == 404


# ---- onboarding -----------------------------------------------------------------------------

def test_setup_asks_what_you_want_to_build(world):
    from agentos import onboarding
    assert onboarding.OUTCOMES["project"] == "project"
    st = {s["id"]: s for s in onboarding.state(world["cfg"], world["store"], show_all=True)["steps"]}
    assert st["project"]["status"] == "todo"
    projects.create(world["cfg"], world["store"], {"name": "launch", "title": "Launch", "kind": "landing"})
    st = {s["id"]: s for s in onboarding.state(world["cfg"], world["store"], show_all=True)["steps"]}
    assert st["project"]["status"] == "done" and "Launch" in st["project"]["detail"]


# ---- the team is the person's to shape, and a project can be changed and deleted ------------
# Reported with a screenshot of the wizard's "Who works on it": "I don't have an option to add
# more team members, the project cannot be deleted or modified".

def test_the_wizard_leaves_people_out_and_adds_a_role_one_of_your_own_and_an_agent_you_have(world):
    _agent(world, "nora")
    spec = {"name": "buzz", "kind": "social", "team": {
        "mode": "new", "leave_out": ["audience-analyst"],
        "extra": [{"role": "app-builder"}, {"title": "Copywriter", "about": "You write the captions."},
                  {"agent": "nora", "department": "Content"}]}}
    pl = projects.plan(world["cfg"], spec, world["store"])
    names = [x["name"] for x in pl["people"]]
    assert "audience-analyst" not in names and {"app-builder", "copywriter", "nora"} <= set(names)
    assert any("Also on the team" in s for s in pl["steps"])
    p = projects.create(world["cfg"], world["store"], spec)["project"]
    team = {t["name"]: t for t in projects.team(world["cfg"], world["store"], p)}
    assert "audience-analyst" not in team and not world["store"].get_subagent("audience-analyst")
    assert {"app-builder", "copywriter", "nora"} <= set(team) and team["nora"]["department"] == "Content"
    assert "Copywriter" in world["store"].get_subagent("copywriter")["soul"]
    assert "nora" not in p["added"] and "copywriter" in p["added"]          # yours, not made for it


def test_the_wizard_refuses_a_team_of_nobody_and_an_unknown_role(world):
    every = [x["name"] for x in projtemplates.people_of("landing")]
    with pytest.raises(projects.ProjectError, match="at least one person"):
        projects.plan(world["cfg"], {"name": "launch", "kind": "landing", "team": {"mode": "new", "leave_out": every}},
                      world["store"])
    with pytest.raises(projects.ProjectError, match="no role called"):
        projects.plan(world["cfg"], {"name": "launch", "kind": "landing", "team": {"extra": [{"role": "wizard"}]}},
                      world["store"])


def test_people_are_added_to_and_taken_off_a_project_after_it_is_made(world):
    cfg, store = world["cfg"], world["store"]
    p = projects.create(cfg, store, {"name": "launch", "kind": "landing"})["project"]
    got = projects.add_to_team(cfg, store, "launch", {"title": "Photographer", "department": "Studio"})
    assert got["made"] and got["department"] == "Studio"
    names = [t["name"] for t in projects.team(cfg, store, projects.get("launch"))]
    assert got["agent"] in names
    # somebody of yours working in another company moves only when asked
    other = _company(world, "Acme")
    with pytest.raises(companymod.WorksElsewhere):
        projects.add_to_team(cfg, store, "launch", {"agent": "maya"})
    projects.add_to_team(cfg, store, "launch", {"agent": "maya"}, move=True)
    assert companymod.where_is(cfg, store, "maya")["id"] == p["company"]["id"]
    assert other
    r = projects.remove_from_team(cfg, store, "launch", got["agent"])
    assert "still one of your agents" in r["words"] and store.get_subagent(got["agent"])
    assert got["agent"] not in [t["name"] for t in projects.team(cfg, store, projects.get("launch"))]
    rows = [r["detail"] for r in store.db.execute("SELECT detail FROM audit WHERE action='project.team'")]
    assert len(rows) == 3


def test_a_project_is_edited_and_its_folder_and_repository_keep_their_name(world):
    projects.create(world["cfg"], world["store"], {"name": "launch", "kind": "landing"})
    p = projects.edit(world["store"], "launch", "Launch Week", {"goal": "Sell out the beta"})
    assert p["title"] == "Launch Week" and p["brief"]["goal"] == "Sell out the beta" and p["name"] == "launch"
    assert world["store"].db.execute("SELECT COUNT(*) FROM audit WHERE action='project.edit'").fetchone()[0] == 1


def test_deleting_a_project_takes_only_what_was_ticked(world):
    cfg, store = world["cfg"], world["store"]
    _company(world, "Acme")                   # so the project's own company is parked, not open
    p = projects.create(cfg, store, {"name": "launch", "kind": "landing"})["project"]
    folder = projects.folder_of(cfg, p)
    made = list(p["added"])
    assert made and folder.is_dir()
    can = projects.removable(cfg, p)
    assert can["people"] == made and can["company"] and not can["company_open"]
    r = projects.remove(store, "launch", cfg, people=True, folder=True, knowledge=True)
    assert not folder.exists() and all(not store.get_subagent(n) for n in made)
    assert not companymod.find(cfg, p["company"]["id"])
    assert any("company" in g for g in r["gone"]) and any("knowledge" in g for g in r["gone"])
    assert companymod.find(cfg, "Acme")                       # nobody else's company is touched


def test_githubs_own_tools_use_the_same_sign_in_and_the_key_goes_to_the_vault(world):
    with pytest.raises(projects.ProjectError, match="connect GitHub first"):
        projects.add_github_mcp(world["cfg"])
    from agentos import mcp_client
    gitlink.paste("ok-pasted-token")
    name = projects.add_github_mcp(world["cfg"])
    conf = world["cfg"]["mcp_servers"][name]
    assert conf["url"] == projects.GITHUB_MCP and conf["headers"]["Authorization"] == mcp_client.GITHUB_SIGNIN
    assert mcp_client._opened(conf["headers"]) == {"Authorization": "Bearer ok-pasted-token"}, "whatever sign-in they have now"
    assert projects.connections(world["cfg"])["github"]["mcp"] == name
    assert projects.add_github_mcp(world["cfg"]) == name              # the same server, not a second
    from agentos import vault
    vault.adopt(world["cfg"])
    assert "ok-pasted-token" not in str(world["cfg"]["mcp_servers"])  # the save moves it into the vault


def test_connecting_github_is_one_button_and_a_token_is_the_other_way():
    js = (ROOT / "agentos/ui/src/js/27e-projects.js").read_text()
    for words in ("'Connect GitHub',projConnect", "/api/projects/github/go", "Use a token instead", "Choose repositories", "/api/projects/github/mcp"):
        assert words in js, words
    assert "Register a new OAuth app" not in js, "nobody is asked to register anything by hand"
