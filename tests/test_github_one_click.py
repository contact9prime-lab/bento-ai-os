"""GitHub in one press, a version of every change, and files and memory in a private repository.

Reported as "GitHub is not integratable properly … it asks you for a token, and it's not easy for the new user … it opens in an
OAuth session and allows the repositories to be shared … the version control has to be maintained for the project", and "GitHub can
be used as a storage as well for the files and memories". The stand-in (packaging/dev/projects/standin.py) has GitHub's own pages
for an app: make it, authorize it, choose repositories. Not run against the real GitHub here."""
import json
import os
import re
import subprocess
import time
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

import httpx
import pytest

from agentos import gitkeep, gitlink, projects, projversions as pv, users, vault
from tests.test_projects import _git, _standin, world  # noqa: F401

PAGE = "site/index.html"
HERE = "http://127.0.0.1:8321"


@pytest.fixture()
def app(world, monkeypatch):  # noqa: F811
    """No built-in app and none made here yet: what a new person has."""
    monkeypatch.delenv("AGENTOS_GITHUB_CLIENT_ID")
    monkeypatch.setattr(gitlink, "_STATES", {})
    return world


def step(w, **kw):
    return gitlink.next_step(w["cfg"], kw.pop("origin", HERE), ["http://10.0.0.5:8321"], kw.pop("admin", True), **kw)


def press(page: str) -> str:
    """Press the one button on a stand-in page: where the browser is sent next."""
    act = re.search(r'action="([^"]+)"', page).group(1)
    q = dict(re.findall(r'type=hidden name=(\w+) value="([^"]*)"', page))
    if "name=all" in page:
        q["all"] = "1"
    return httpx.get(act, params=q).headers["location"]


def come(w, url: str) -> dict:
    q = {k: v[0] for k, v in parse_qs(urlsplit(url).query).items()}
    return gitlink.came_back(w["cfg"], q["code"], q["state"], ["http://10.0.0.5:8321"])


def connect(w, repos="all") -> dict:
    n = step(w)
    if "post" in n:
        assert come(w, press(httpx.post(n["post"], data=n["fields"]).text))["what"] == "made"
        n = step(w)
    assert come(w, press(httpx.get(n["url"]).text))["what"] == "signed"
    n = step(w)
    assert "/installations/new" in n["url"]
    slug = n["url"].split("/apps/")[1].split("/")[0]
    if repos == "all":
        back = press(httpx.get(n["url"]).text)
        assert back.startswith(HERE + gitlink.BACK)
    else:
        w["st"].installs[slug] = repos
    assert step(w)["done"] == "ada"
    return gitlink.status(w["cfg"])


# ---- connecting

def test_one_press_makes_the_app_signs_in_and_chooses_repositories(app):
    s = gitlink.status(app["cfg"])
    assert s["way"] == "make" and not s["connected"]
    s = connect(app)
    assert s["connected"] and s["login"] == "ada" and s["how"] == "app" and s["accounts"][0]["all"] and not s["pick"]
    o = app["cfg"]["github_oauth"]
    assert vault.is_ref(o["client_id"]) and o["origins"][0] == HERE and "http://10.0.0.5:8321" in o["origins"]
    secret = next(iter(app["st"].apps.values()))["secret"]
    tok = gitlink.token()
    for f in app["home"].rglob("*"):
        if f.is_file():
            assert secret.encode() not in f.read_bytes() and tok.encode() not in f.read_bytes(), f"{f} holds a secret in clear"


def test_the_second_person_only_signs_in_and_only_an_admin_makes_the_app(app):
    with pytest.raises(gitlink.GitError, match="whoever looks after this machine"):
        step(app, admin=False)
    connect(app)
    gitlink.disconnect()
    n = step(app, admin=False)
    assert "login/oauth/authorize" in n["url"], "the app is there: no second one is made"


def test_an_answer_from_github_counts_once_and_only_for_who_asked(app):
    n = step(app)
    back = press(httpx.post(n["post"], data=n["fields"]).text)
    with pytest.raises(gitlink.GitError, match="too long ago"):
        gitlink.came_back(app["cfg"], "abcdef123456", "made-up", [])
    come(app, back)
    with pytest.raises(gitlink.GitError, match="already used"):
        come(app, back)
    with users.as_user(""):
        assert not gitlink.status(app["cfg"])["connected"]


def test_another_address_of_this_bento_is_told_where_to_go(app):
    connect(app)
    gitlink.disconnect()
    with pytest.raises(gitlink.GitError, match="Open Bento there"):
        step(app, origin="https://elsewhere.example")
    assert "authorize" in step(app, origin="http://10.0.0.5:8321")["url"]


def test_the_sign_in_renews_itself_and_a_refresh_token_is_used_once(app):
    connect(app)
    first = gitlink.token()
    m = gitlink._read_meta()
    assert 7.9 * 3600 < m["expires"] - time.time() < 8.1 * 3600 and gitlink.token() == first
    later = time.time() + 7.9 * 3600
    second = gitlink.token(now=later)
    assert second != first and gitlink.token() == second and len(app["st"].refresh) == 1
    gitlink.api("GET", "/user")
    app["st"].refresh.clear()                                        # GitHub ended it
    assert gitlink.token(now=later + 9 * 3600) == ""
    s = gitlink.status(app["cfg"])
    assert not s["connected"] and "Connect it again" in s["stopped"]
    assert "authorize" in step(app)["url"], "one press starts it again"


def test_githubs_tools_get_the_renewed_sign_in(app):
    from agentos import mcp_client
    connect(app)
    name = projects.add_github_mcp(app["cfg"])
    vault.adopt(app["cfg"])
    a = mcp_client._opened(app["cfg"]["mcp_servers"][name]["headers"])["Authorization"]
    gitlink.token(now=time.time() + 7.9 * 3600)
    b = mcp_client._opened(app["cfg"]["mcp_servers"][name]["headers"])["Authorization"]
    assert a.startswith("Bearer ghu_") and b.startswith("Bearer ghu_") and a != b


def test_only_the_repositories_somebody_chose(app):
    gitlink.paste("ok-token")
    gitlink.create_repo("shop"), gitlink.create_repo("diary")
    gitlink.disconnect()
    connect(app, repos=["ada/shop"])
    assert [r["full"] for r in gitlink.repos()] == ["ada/shop"] and not gitlink.status(app["cfg"])["accounts"][0]["all"]
    with pytest.raises(gitlink.GitError):
        gitlink.repo("ada/diary")
    with pytest.raises(gitlink.GitError, match="may not use it yet"):
        gitlink.create_repo("new-one")


def test_with_bentos_own_app_it_is_a_code_and_the_same_page_to_choose(app, monkeypatch):
    app["st"].apps["Iv23builtin00000"] = {"slug": "bento-box-os", "secret": "", "back": [], "setup": HERE + gitlink.BACK, "name": "Bento Box OS", "code_only": True}
    monkeypatch.setattr(gitlink, "BUILTIN_APP", {"client_id": "Iv23builtin00000", "slug": "bento-box-os"})
    assert gitlink.status(app["cfg"])["way"] == "code" and step(app) == {"code": True}
    gitlink.start(app["cfg"])
    httpx.post(app["base"] + "/_test/approve", json={})
    gitlink._PENDING[""]["next"] = 0
    r = gitlink.poll()
    assert r["state"] == "done" and r["pick"] and gitlink.status(app["cfg"])["add_url"].endswith("/apps/bento-box-os/installations/new")
    assert gitlink.token(now=time.time() + 8 * 3600).startswith("ghu_"), "renewed with no secret"


# ---- a version of every change

def make(w, **kw):
    r = projects.create(w["cfg"], w["store"], {"name": "shop", "kind": "landing", "team": {"mode": "existing"}, **kw}) if kw.get("company") else \
        projects.create(w["cfg"], w["store"], {"name": "shop", "kind": "landing", **kw})
    assert r["ok"], r
    return projects.get("shop"), projects.folder_of(w["cfg"], projects.get("shop"))


def test_a_change_becomes_a_version_once_the_files_are_quiet(world):  # noqa: F811
    p, folder = make(world, github="none")
    now = time.time()
    cid = projects.chat(world["store"], "shop")
    world["store"].add_message(cid, "user", "Make the headline warmer")
    (folder / PAGE).write_text("<h1>Warm bread, every morning</h1>")
    assert pv.due(world["cfg"], world["store"], now) == [], "half a change isn't a version"
    assert pv.due(world["cfg"], world["store"], now + 60) == ["shop"] and pv.due(world["cfg"], world["store"], now + 120) == []
    v = pv.listing(world["cfg"], p)
    assert v["branch"] == pv.WORK and v["versions"][0]["title"] == f"Changed {PAGE}" and v["versions"][0]["asked"] == "Make the headline warmer"
    assert "headline" not in _git(folder, "log", "-1", "--format=%B"), "what was said in a chat isn't in what others may read"
    assert _git(folder, "rev-parse", "main") != _git(folder, "rev-parse", "HEAD"), "the main branch changes when a person merges"


def test_going_back_loses_nothing(world):  # noqa: F811
    p, folder = make(world, github="none")
    first = pv.listing(world["cfg"], p)["versions"][0]["id"]
    page = (folder / PAGE).read_text()
    (folder / PAGE).write_text("one"), (folder / "new.txt").write_text("two")
    assert pv.save(world["cfg"], world["store"], p)
    (folder / PAGE).write_text("three")
    r = pv.go_back(world["cfg"], world["store"], p, first)
    assert (folder / PAGE).read_text() == page and not (folder / "new.txt").exists() and r["words"].startswith("Back to")
    vs = pv.listing(world["cfg"], p)["versions"]
    assert vs[1]["title"] == "Before going back" and len(vs) == 4
    pv.go_back(world["cfg"], world["store"], p, vs[1]["id"])
    assert (folder / PAGE).read_text() == "three", "and forward again"
    with pytest.raises(projects.ProjectError, match="already"):
        pv.go_back(world["cfg"], world["store"], p, vs[1]["id"])
    with pytest.raises(projects.ProjectError):
        pv.go_back(world["cfg"], world["store"], p, "--output=/tmp/x")


def test_a_secret_never_goes_into_a_version(world):  # noqa: F811
    p, folder = make(world, github="none")
    (folder / ".gitignore").write_text("")
    (folder / ".env").write_text("X=1"), (folder / "keys").mkdir(), (folder / "keys" / "server.pem").write_text("x"), (folder / "ok.txt").write_text("fine")
    (folder / "config.js").write_text("const k = '" + "AKIA" + "ABCDEFGHIJKLMNOP" + "'")
    r = pv.save(world["cfg"], world["store"], p)
    assert {x["file"] for x in r["left_out"]} == {".env", "keys/server.pem", "config.js"}
    assert "ok.txt" in _git(folder, "ls-files") and ".env" not in _git(folder, "ls-files") and "config.js" not in _git(folder, "ls-files")
    assert pv.due(world["cfg"], world["store"], time.time() + 999) == [], "and it doesn't try again for ever"


def test_it_is_on_github_as_a_branch_of_its_own(app):
    connect(app)
    p, folder = make(app, github="new")
    bare = app["tmp"] / "git" / "ada" / "shop.git"
    main = subprocess.run(["git", "--git-dir", str(bare), "rev-parse", "main"], capture_output=True, text=True).stdout
    (folder / PAGE).write_text("two")
    r = pv.save(app["cfg"], app["store"], p)
    assert r["sent"] and subprocess.run(["git", "--git-dir", str(bare), "rev-parse", pv.WORK], capture_output=True, text=True).stdout.strip() == r["id"]
    assert subprocess.run(["git", "--git-dir", str(bare), "rev-parse", "main"], capture_output=True, text=True).stdout == main
    assert pv.listing(app["cfg"], projects.get("shop"))["versions"][0]["sent"]
    projects.set_autonomy(app["store"], "shop", "ask")
    (folder / PAGE).write_text("three")
    assert not pv.save(app["cfg"], app["store"], projects.get("shop"))["sent"], "with everything asks, sending is a press"
    assert pv.send(app["cfg"], projects.get("shop")) == (True, "")


def test_what_others_put_on_github_comes_in_and_a_clash_changes_nothing(app, tmp_path):
    connect(app)
    p, folder = make(app, github="new")
    other = tmp_path / "other"
    subprocess.run(["git", "clone", "-q", str(app["tmp"] / "git" / "ada" / "shop.git"), str(other)], check=True)

    def theirs(name, text):
        (other / name).write_text(text)
        for a in (["add", "-A"], ["-c", "user.name=Bo", "-c", "user.email=bo@example.com", "commit", "-qm", "by hand"], ["push", "-q", "origin", "main"]):
            subprocess.run(["git", *a], cwd=other, check=True, capture_output=True)
    theirs("about.html", "about us")
    (folder / "mine.txt").write_text("mine")
    r = pv.latest(app["cfg"], app["store"], p)
    assert r["changes"] == 1 and (folder / "about.html").read_text() == "about us" and (folder / "mine.txt").read_text() == "mine"
    theirs("about.html", "their words")
    (folder / "about.html").write_text("our words")
    with pytest.raises(projects.ProjectError, match="both sides changed about.html"):
        pv.latest(app["cfg"], app["store"], projects.get("shop"))
    assert (folder / "about.html").read_text() == "our words" and not (folder / ".git" / "MERGE_HEAD").exists()


def test_a_project_from_this_computer_goes_on_github_later(app):
    p, folder = make(app, github="none")
    (folder / PAGE).write_text("two")
    connect(app)
    r = pv.to_github(app["cfg"], app["store"], p)
    assert r["repo"] == "ada/shop" and projects.get("shop")["repo"] == "ada/shop" and app["st"].repos["ada/shop"]["private"]
    with pytest.raises(projects.ProjectError, match="already"):
        pv.to_github(app["cfg"], app["store"], projects.get("shop"))


def test_github_saying_no_doesnt_stop_a_project(app):
    connect(app, repos=["ada/none"])
    p, folder = make(app, github="new")
    assert not p["repo"] and "may not use it yet" in p["github_note"] and (folder / PAGE).exists() and not p.get("broken")


# ---- files and memory

def keep(w, **kw):
    r = gitkeep.choose(w["cfg"], w["store"], True, new="my-bento", **kw)
    return r, gitkeep.save(w["cfg"], w["store"], force=True), w["tmp"] / "git" / "ada" / "my-bento.git"


def shown(bare, path):
    return subprocess.run(["git", "--git-dir", str(bare), "show", f"main:{path}"], capture_output=True, text=True).stdout


def fill(w):
    ws = Path(w["cfg"]["workspace"])
    (ws / "notes").mkdir()
    (ws / "notes" / "plan.md").write_text("sell bread"), (ws / ".env").write_text("X=1"), (ws / "projects" / "shop").mkdir(parents=True)
    (ws / "projects" / "shop" / "index.html").write_text("a project has its own")
    (ws / "deploy.txt").write_text("AKIA" + "ABCDEFGHIJKLMNOP")
    st = w["store"]
    st.add_memory("Ada bakes on Fridays", pinned=1)
    sp = st.create_space("Bakery")
    st.add_memory("The oven is from 1962", space_id=sp)
    st.kg_add("Ada", "owns", "Paper & Co", "person", "company")
    return ws, sp


def test_files_and_memory_are_kept_readable_in_a_private_repository(app):
    connect(app)
    ws, _ = fill(app)
    r, s, bare = keep(app)
    assert r["on"] and app["st"].repos["ada/my-bento"]["private"] and s["files"] == 1 and s["memory"]
    assert shown(bare, "files/notes/plan.md") == "sell bread" and "Ada bakes on Fridays" in shown(bare, "memory/about-you.md")
    assert "The oven is from 1962" in shown(bare, "memory/bakery.md") and "Ada owns Paper & Co" in shown(bare, "memory/people-and-things.md")
    names = subprocess.run(["git", "--git-dir", str(bare), "ls-tree", "-r", "--name-only", "main"], capture_output=True, text=True).stdout
    assert "deploy" not in names and ".env" not in names and "projects/" not in names and "soul.md" in names
    assert [x["file"] for x in gitkeep.status(app["cfg"])["left_out"]] == ["deploy.txt"]
    n = len(subprocess.run(["git", "--git-dir", str(bare), "rev-list", "main"], capture_output=True, text=True).stdout.split())
    gitkeep.save(app["cfg"], app["store"], force=True)
    assert len(subprocess.run(["git", "--git-dir", str(bare), "rev-list", "main"], capture_output=True, text=True).stdout.split()) == n, "nothing new, no new version"
    (ws / "notes" / "plan.md").unlink()
    assert gitkeep.save(app["cfg"], app["store"], force=True)["removed"] == 1


def test_a_change_made_on_github_comes_here_and_never_over_yours(app, tmp_path):
    connect(app)
    ws, _ = fill(app)
    (ws / "both.md").write_text("start")
    _, _, bare = keep(app)
    o = tmp_path / "o"
    subprocess.run(["git", "clone", "-q", str(bare), str(o)], check=True)
    (o / "files" / "notes" / "plan.md").write_text("sell bread and buns"), (o / "files" / "both.md").write_text("theirs"), (o / "files" / "new.md").write_text("new")
    (o / "files" / ".bashrc").write_text("no")
    os.symlink("/etc/passwd", o / "files" / "link")
    for a in (["add", "-A"], ["-c", "user.name=Bo", "-c", "user.email=bo@example.com", "commit", "-qm", "on the web"], ["push", "-q", "origin", "main"]):
        subprocess.run(["git", *a], cwd=o, check=True, capture_output=True)
    (ws / "both.md").write_text("mine")
    s = gitkeep.save(app["cfg"], app["store"], force=True)
    assert (ws / "notes" / "plan.md").read_text() == "sell bread and buns" and (ws / "new.md").read_text() == "new"
    assert (ws / "both.md").read_text() == "mine" and (ws / "both (from GitHub).md").read_text() == "theirs" and len(s["brought"]) == 4
    assert not (ws / ".bashrc").exists() and not (ws / "link").is_symlink()
    assert shown(bare, "files/both.md") == "mine" and shown(bare, "files/both (from GitHub).md") == "theirs"


def test_a_public_repository_is_refused_at_every_save(app):
    connect(app)
    fill(app)
    gitlink.create_repo("open", private=False), gitlink.create_repo("full")
    with pytest.raises(gitkeep.KeepError, match="public"):
        gitkeep.choose(app["cfg"], app["store"], True, repo="ada/open")
    keep(app)
    app["st"].repos["ada/my-bento"]["private"] = False
    with pytest.raises(gitkeep.KeepError, match="only in a private"):
        gitkeep.save(app["cfg"], app["store"], force=True)
    assert "public" in gitkeep.status(app["cfg"])["error"]


def test_a_repository_that_holds_something_else_is_never_written_to(app, tmp_path):
    connect(app)
    p, _ = make(app, github="new")
    gitkeep.choose(app["cfg"], app["store"], True, repo="ada/shop")
    with pytest.raises(gitkeep.KeepError, match="something else"):
        gitkeep.save(app["cfg"], app["store"], force=True)


def test_another_computer_brings_it_back_and_only_adds(app, tmp_path):
    from agentos.memory import Store
    connect(app)
    fill(app)
    keep(app)
    (tmp_path / "ws2").mkdir()
    (tmp_path / "ws2" / "notes").mkdir()
    (tmp_path / "ws2" / "notes" / "plan.md").write_text("mine here")
    st, cfg = Store(str(tmp_path / "two.db")), {**app["cfg"], "workspace": str(tmp_path / "ws2"), "github_keep": {}}
    st.add_memory("Ada bakes on Fridays")
    r = gitkeep.bring_back(cfg, st, "ada/my-bento")
    assert r == {"files": 0, "there": 1, "memories": 1, "facts": 1} and (tmp_path / "ws2" / "notes" / "plan.md").read_text() == "mine here"
    assert {s["name"] for s in st.list_spaces()} >= {"Bakery"}
    assert gitkeep.bring_back(cfg, st, "ada/my-bento")["memories"] == 0


def test_no_agent_reaches_any_of_it_and_the_copy_is_not_backed_up():
    from agentos import backup
    from agentos.tools import CONFIG_SAFE_KEYS, TOOL_SCHEMAS
    names = json.dumps(TOOL_SCHEMAS)
    assert "github_keep" not in names and "github_keep" not in CONFIG_SAFE_KEYS and "github_keep" in users.USER_KEYS and gitkeep.DIR in backup.SKIP_NAMES
