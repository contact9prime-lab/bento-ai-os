"""An app's window knows its version, publishes it, rolls back, and pulls a registry update
merged with the person's own changes (agentos/appmerge.py, 05d-appver.js).

Reported with a trading app's side panel: asked to connect a service the app said wasn't
connected, the agent tested the service itself and the app was unchanged, and an edit the panel
did save never reached the open window. Asked for: "an option to publish this version to the
registry", "if a new version is in the registry ask for pulling and merging, the merging taken
care of by AI itself, or an option of rolling back".
"""
import asyncio
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from agentos import appmerge, appupdates, executors
from agentos import registryhub as hub

ROOT = Path(__file__).resolve().parent.parent
JS = ROOT / "agentos/ui/src/js"

BASE = "\n".join(["<!doctype html><html><head><title>Ticker</title></head><body>",
                  "<h1>Ticker</h1>", "<p>colour: blue</p>", "<p>a</p>", "<p>b</p>", "<p>c</p>",
                  "<p>d</p>", "<p>e</p>", "<p>refresh: 60s</p>", "</body></html>"])
YOURS = BASE.replace("colour: blue", "colour: green")          # the person's change, near the top
THEIRS = BASE.replace("refresh: 60s", "refresh: 5s")           # the registry's, near the bottom
THEIRS_CLASH = BASE.replace("colour: blue", "colour: red")      # the registry changed the same line

needs_git = pytest.mark.skipif(not shutil.which("git"), reason="git merges here")


@pytest.fixture
def home(monkeypatch, tmp_path):
    monkeypatch.setattr(hub, "home", lambda: tmp_path)
    return tmp_path


# ---------------------------------------------------------------- the merge

@needs_git
def test_changes_on_different_lines_merge_cleanly():
    merged, n = appmerge.three_way(BASE, YOURS, THEIRS, "registry 1.1.0")
    assert n == 0 and "colour: green" in merged and "refresh: 5s" in merged
    assert not appmerge.has_markers(merged)


@needs_git
def test_the_same_line_changed_on_both_sides_is_a_conflict_marked_for_the_agent():
    merged, n = appmerge.three_way(BASE, YOURS, THEIRS_CLASH, "registry 1.1.0")
    assert n >= 1 and appmerge.has_markers(merged)
    assert "<<<<<<< your version" in merged and ">>>>>>> registry 1.1.0" in merged


def test_nothing_changed_on_one_side_takes_the_other_without_git(monkeypatch):
    monkeypatch.setattr(shutil, "which", lambda *_: None)
    assert appmerge.three_way(BASE, BASE, THEIRS) == (THEIRS, 0)
    assert appmerge.three_way(BASE, YOURS, BASE) == (YOURS, 0)
    assert appmerge.three_way(BASE, YOURS, THEIRS) == (None, -1), "no git: the agent merges it"


def test_markers_are_all_three_lines_not_a_stray_row_of_signs():
    assert not appmerge.has_markers("<p>=======</p>\n<p>>>>>>>> quoted</p>")
    assert appmerge.has_markers("<<<<<<< your version\na\n=======\nb\n>>>>>>> registry\n")


# ---------------------------------------------------------------- the update, merged

def _stage(c, server, name, html, version="1.1.0"):
    man = {"name": name, "version": version, "permissions": []}
    pkg = {"format": "agentos-app/1", "manifest": man, "html": html,
           "checksum": server._package_checksum(man, html), "signature": None}
    return c.post("/api/apps/import", json={"package": pkg}).json()


def _installed(st, name):
    """An app installed from the registry at 1.0.0 (BASE), then changed here (YOURS)."""
    aid = st.save_app(name, "", "", BASE, note="installed from package")
    appupdates.record_installed(st, aid, "ticker", "1.0.0", "someone")
    st.save_app(name, "", "", YOURS, note="in Chat: make it green")
    return aid


@needs_git
def test_a_pull_keeps_your_changes_and_the_registrys_file_is_the_next_base(home):
    from agentos import server
    with TestClient(server.app) as c:
        st = server.state["store"]
        aid = _installed(st, "Merge Clean")
        st.set_app_data(aid, json.dumps({"kept": True}))
        d = _stage(c, server, "Merge Clean", THEIRS)
        r = c.post(f"/api/apps/import/{d['install_id']}/confirm",
                   json={"granted": [], "name": "Merge Clean", "merge": True, "version": "1.1.0"}).json()
        m = r["merge"]
        assert r["id"] == aid and m["state"] == "merged"
        html = st.get_app(aid)["html"]
        assert "colour: green" in html and "refresh: 5s" in html
        notes = [v["note"] for v in st.app_versions(aid)]
        assert notes[0].startswith("registry 1.1.0, merged") and notes[1] == "registry 1.1.0, as published"
        assert st.get_app_version(aid, m["registry_v"])["html"] == THEIRS
        assert m["yours_v"] == 2, "roll back goes to your version before the pull"
        # the pin's record points at the registry's file, so the merge reads as a change made here
        rec = appupdates.record_installed(st, aid, "ticker", "1.1.0", "someone", app_v=m["registry_v"])
        assert rec["sha"] == appupdates.sha(THEIRS) and appupdates.offer_for(st, aid, server.state["cfg"])
        assert json.loads(st.get_app_data(aid)) == {"kept": True}
        st.delete_app(aid)


@needs_git
def test_a_clash_keeps_your_app_working_and_waits_for_the_side_panel(home):
    from agentos import server
    with TestClient(server.app) as c:
        st = server.state["store"]
        aid = _installed(st, "Merge Clash")
        d = _stage(c, server, "Merge Clash", THEIRS_CLASH)
        m = c.post(f"/api/apps/import/{d['install_id']}/confirm",
                   json={"granted": [], "name": "Merge Clash", "merge": True, "version": "1.1.0"}).json()["merge"]
        assert m["state"] == "waiting" and m["conflicts"] >= 1
        assert st.get_app(aid)["html"] == YOURS, "your version is saved back while the merge waits"
        assert "Merge Clash 1.1.0" in m["prompt"]
        p = appmerge.pending(aid)
        assert p["version"] == "1.1.0" and p["marked"]
        rel = c.get(f"/api/apps/{aid}/release").json()
        assert rel["merge"]["version"] == "1.1.0" and rel["versions"][0]["version"] == m["now_v"]
        # the panel's merge turn: the checkout holds the marked merge and the three originals
        co = executors.checkout_app(st, aid, str(home / "ws"))
        note = appmerge.into_checkout(aid, co)
        assert appmerge.has_markers(Path(co["path"]).read_text()) and co["before"] == Path(co["path"]).read_text()
        for nm in ("merge-base.html", "merge-yours.html", "merge-theirs.html"):
            assert (Path(co["dir"]) / nm).exists()
        assert "no conflict markers" in note and "roll back" in note
        # saving it half done is refused; finished, it is the next version and the merge is done
        Path(co["path"]).write_text(Path(co["path"]).read_text() + "\n<!-- half done -->")
        ok, why = executors.commit_app(st, co)
        assert not ok and "conflicts" in why and st.get_app(aid)["html"] == YOURS
        Path(co["path"]).write_text(YOURS.replace("colour: green", "colour: green (kept)"))
        ok, _ = executors.commit_app(st, co, note="merged")
        assert ok and appmerge.pending(aid) is None
        st.delete_app(aid)


def test_a_plain_update_when_nothing_changed_here(home):
    from agentos import server
    with TestClient(server.app) as c:
        st = server.state["store"]
        aid = st.save_app("Merge None", "", "", BASE)
        appupdates.record_installed(st, aid, "ticker", "1.0.0")
        d = _stage(c, server, "Merge None", THEIRS)
        r = c.post(f"/api/apps/import/{d['install_id']}/confirm",
                   json={"granted": [], "name": "Merge None", "merge": True, "version": "1.1.0"}).json()
        assert "merge" not in r and st.get_app(aid)["html"] == THEIRS
        st.delete_app(aid)


def test_the_agent_cannot_save_an_app_with_conflicts_left_in_it():
    from agentos import server
    with TestClient(server.app):
        tb = server.state["toolbox"]
        out = asyncio.run(tb.create_app("Half Merged", html="<html><body>\n<<<<<<< your version\na\n=======\n"
                                                             "b\n>>>>>>> registry\n</body></html>"))
        assert out.startswith("[error]") and "conflicts" in out
        assert not any(a["name"] == "Half Merged" for a in server.state["store"].list_apps())


# ---------------------------------------------------------------- the panel edits the app

def test_the_panel_is_told_the_result_is_the_app_working():
    co = {"name": "Trade", "path": "/w/app.html", "dir": "/w"}
    note = executors.panel_app_note(co)
    assert executors.PANEL_DOES in note and "changing the app" in executors.PANEL_DOES
    assert "appTool" in executors.PANEL_DOES
    b = executors.panel_app_builtin_note({"name": "Trade", "id": "x", "html": "<p>live</p>"})
    assert executors.PANEL_DOES in b and "<p>live</p>" in b


def test_a_merge_turn_is_asked_for_and_never_slipped_into_another(home, monkeypatch):
    from agentos import server
    app = {"id": "abc"}
    assert not server._merge_asked(app, {"merge": 1}, "x"), "nothing waits"
    monkeypatch.setattr(appmerge, "pending", lambda aid: {"version": "1.1.0"})
    assert server._merge_asked(app, {"merge": 1}, "go")
    assert server._merge_asked(app, {}, "please merge the new version")
    assert not server._merge_asked(app, {}, "make the header bigger")


# ---------------------------------------------------------------- the faces

def test_the_window_reloads_on_a_new_version_and_carries_the_version_menu():
    ws = (JS / "09-websocket.js").read_text()
    assert "appVerCheckAll" in ws[ws.index("case 'apps':"):ws.index("case 'apps':") + 400]
    wm = (JS / "04-wm.js").read_text()
    assert "ver-btn" in wm and "appVerMenu(w,vb)" in wm
    reg = (JS / "05-apps-registry.js").read_text()
    assert "appVerMount(body,w)" in reg
    v = (JS / "05d-appver.js").read_text()
    assert "f.src = s" not in v and "f.setAttribute('src', f.getAttribute('src'))" in v, \
        "a reload that writes the absolute address loses the frame for every later lookup"
    assert "f.src=s" not in (JS / "20-permissions.js").read_text()
    for need in ("regPublishFrom('app', aid)", "/versions/${version}/restore",
                 "merge:true", "copilotAsk('ua_'+aid, m.prompt, {merge:1})", "Pull and merge"):
        assert need in v, need
    assert "innerHTML" not in v, "names and notes are drawn as text"


def test_an_update_from_the_store_or_the_window_asks_to_merge():
    reg = (JS / "25b-registry.js").read_text()
    assert "merge, version:d.version" in reg and "app_v:(dd&&dd.merge&&dd.merge.registry_v)" in reg
    store = (JS / "25-files-store.js").read_text()
    assert "merge:true,version:opts.version" in store
    cp = (JS / "04a-copilot.js").read_text()
    assert "o.extra&&o.extra.merge?{merge:1}" in cp and "panel._extra" in cp


def test_the_terminal_lists_versions_and_rolls_back(tmp_path):
    env = {**os.environ, "AGENTOS_HOME": str(tmp_path), "AGENTOS_VAULT_KEYRING": "0"}
    code = ("from agentos import memory, config\n"
            "s = memory.Store(str(config.DB_PATH))\n"
            "s.save_app('Ticker', '', '', '<html><body>one</body></html>')\n"
            "s.save_app('Ticker', '', '', '<html><body>two</body></html>', note='made it two')\n"
            "s.save_app('Trade', '', '', " + repr(APP_NAMED) + ")\n")
    subprocess.run([sys.executable, "-c", code], cwd=ROOT, env=env, check=True, timeout=60)
    run = lambda *a: subprocess.run([sys.executable, "-m", "agentos", "studio", *a], cwd=ROOT, env=env,
                                    capture_output=True, text=True, timeout=60)
    out = run("versions", "Ticker").stdout
    assert "v2" in out and "made it two" in out and "v1" in out
    back = run("rollback", "Ticker", "1")
    assert back.returncode == 0 and "back to what version 1 was" in back.stdout and "version 3" in back.stdout
    assert "restored v1" in run("versions", "Ticker").stdout
    needs = run("needs", "Trade").stdout
    assert "IndMoney" in needs and "not added here" in needs and "not granted" in needs


# ---------------------------------------------------------------- what an app waits on

from agentos import appmcp  # noqa: E402

APP_NAMED = """<!doctype html><html><body><h1>Trade</h1><script>
const CFG = {quotes: 'mcp_IndMoney_get_indian_stocks_ohlc'};
async function load(){ try { return await appTool(CFG.quotes, {}) } catch(e) { return null } }
</script></body></html>"""


def test_a_tool_name_kept_in_a_setting_is_still_asked_for():
    """Reported: the app kept its INDmoney tool in a settings object and called appTool(cfg.tool);
    the scan proposed nothing and every call was refused."""
    from agentos import appsource, server
    assert "mcp_IndMoney_get_indian_stocks_ohlc" in appsource.mcp_names(APP_NAMED)
    assert "mcp_IndMoney_" in appsource.mcp_names("<script>appTool('mcp_IndMoney_'+name,{})</script>")
    with TestClient(server.app):
        cfg = server.state["cfg"]
        cfg.setdefault("mcp_servers", {})["IndMoney"] = {"transport": "http", "url": "https://mcp.example/x", "enabled": False}
        try:
            perms = server._scan_app_permissions(APP_NAMED)
            assert {"action": "mcp.use", "resource": "mcp:IndMoney/get_indian_stocks_ohlc"}.items() <= perms[0].items() \
                or any(p["resource"] == "mcp:IndMoney/get_indian_stocks_ohlc" for p in perms)
            pre = server._scan_app_permissions("<script>appTool('mcp_IndMoney_'+t,{})</script>")
            assert any(p["resource"] == "mcp:IndMoney/*" for p in pre)
        finally:
            cfg["mcp_servers"].pop("IndMoney", None)


def test_pending_says_what_each_server_lacks_and_whether_the_app_may_use_it():
    needs = {"a": ["t"], "b": [], "c": [], "d": [], "e": []}
    status = [{"name": "b", "enabled": False, "status": "disabled"},
              {"name": "c", "enabled": True, "status": "authorizing", "auth": "oauth", "authorized": False},
              {"name": "d", "enabled": True, "status": "error", "error": "refused"},
              {"name": "e", "enabled": True, "status": "connected"}]
    grants = [{"action": "mcp.use", "resource": "mcp:e/*", "effect": "allow"}]
    rows = {r["name"]: r for r in appmcp.pending(needs, status, grants)}
    assert rows["a"]["state"] == "missing" and rows["b"]["state"] == "off" and rows["c"]["state"] == "signin"
    assert rows["d"]["state"] == "error" and "refused" in rows["d"]["words"]
    assert rows["e"]["state"] == "ok" and rows["e"]["granted"] and not rows["a"]["granted"]
    assert appmcp.pending(needs, status, grants)[0]["name"] == "a", "worst first"
    assert appmcp.needed([{"resource": "mcp:IndMoney_get_x"}], {}) == {"IndMoney": ["get_x"]}


def test_the_registry_package_carries_the_servers_the_app_needs(home):
    """Only the file export used to list them; the registry's package carried none."""
    from agentos import server
    with TestClient(server.app) as c:
        st = server.state["store"]
        aid = st.save_app("Needs Indmoney", "", "", APP_NAMED)
        try:
            pkg, _ = server._hub_app_package(aid)
            srv = [m["name"] for m in pkg["manifest"]["prerequisites"]["mcp_servers"]]
            assert srv == ["IndMoney"], "a server the app names travels even when it isn't set up here"
            exp = c.get(f"/api/apps/{aid}/export").json()
            assert [m["name"] for m in exp["manifest"]["prerequisites"]["mcp_servers"]] == ["IndMoney"]
            got = appmcp.plan(pkg["manifest"]["prerequisites"]["mcp_servers"][0])
            assert got["conf"] is None and "wasn't set up where the app was made" in got["words"]
            # installed elsewhere, it waits on the server and says so
            staged = c.post("/api/apps/import", json={"package": {**exp, "manifest": {**exp["manifest"], "name": "Needs Indmoney 2"},
                                                                   "checksum": server._package_checksum({**exp["manifest"], "name": "Needs Indmoney 2"}, exp["html"])}}).json()
            assert staged["missing"]["mcp_servers"][0]["name"] == "IndMoney"
            done = c.post(f"/api/apps/import/{staged['install_id']}/confirm", json={"install_mcp": ["IndMoney"]}).json()
            assert done["pending"][0]["name"] == "IndMoney" and done["pending"][0]["state"] == "missing"
            assert "IndMoney" not in (server.state["cfg"].get("mcp_servers") or {}), "nothing it couldn't describe is added"
            rel = c.get(f"/api/apps/{done['id']}/release").json()
            # the consent granted it, under the name the gate checks once the server is connected
            assert rel["pending"][0]["state"] == "missing" and rel["pending"][0]["granted"]
            assert any(g["resource"] == "mcp:IndMoney/get_indian_stocks_ohlc"
                       for g in st.list_grants("app", done["id"]))
            st.delete_app(done["id"])
        finally:
            st.delete_app(aid)


def test_an_agent_edit_that_asks_for_something_new_puts_its_permissions_to_the_person(home):
    from agentos import server
    with TestClient(server.app) as c:
        st = server.state["store"]
        aid = st.save_app("Grows", "", "", BASE)
        st.set_app_manifest(aid, json.dumps({"name": "Grows", "permissions": []}), "approved")
        co = executors.checkout_app(st, aid, str(home / "ws"))
        Path(co["path"]).write_text(APP_NAMED)
        ok, _ = executors.commit_app(st, co, note="in Chat: add quotes")
        assert ok and server._review_after_agent_save(aid, co["before"])
        assert st.get_app(aid)["manifest_status"] == "proposed"
        assert c.get(f"/api/apps/{aid}/release").json()["review"] is True
        # the built-in loop's create_app does the same
        out = asyncio.run(server.state["toolbox"].create_app("Grows", html=APP_NAMED.replace("Trade", "Trade 2")))
        assert "asks for something it didn't before" not in out, "the same asks: nothing new to review"
        st.set_app_manifest(aid, json.dumps({"name": "Grows", "permissions": []}), "approved")
        out = asyncio.run(server.state["toolbox"].create_app("Grows", html=BASE + "<script>appTool('mcp_Kite_get_holdings',{})</script>"))
        assert "asks for something it didn't before" in out and st.get_app(aid)["manifest_status"] == "proposed"
        st.delete_app(aid)


def test_the_builder_is_told_how_to_use_a_service_and_the_studio_shows_what_waits():
    from agentos import server
    assert "mcp_<server>_<tool>" in server.BUILDER_PERSONA and "install_mcp_server" in server.BUILDER_PERSONA
    assert "mcp_<server>_<tool>" in server.APP_BRIEF
    st = (JS / "26-studio.js").read_text()
    assert "studioDepsPaint(box)" in st
    deps = (JS / "26f-studio-deps.js").read_text()
    assert "innerHTML" not in deps and "mcpSignIn" in deps and "studioReviewPerms" in deps
    v = (JS / "05d-appver.js").read_text()
    assert "Waiting on ${p.name}" in v and "This version asks for something new" in v
    store = (JS / "25-files-store.js").read_text()
    assert "studioDepsToast(dd.id" in store
