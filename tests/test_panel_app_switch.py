"""The chat beside an app works on THAT app, and moves when another app is picked.

Reported as "when I am changing the apps from the right panel the chat is not able to
recognize the change to the app, instead it is doing something altogether different".
App Studio's ✦ panel had one thread for every app (`copilot:studio`). The server read that
as the built-in Studio app (so the brain was told the Studio was the OS's own source), and
then checked out `app_for_conversation(cid)`: the FIRST app that thread had ever touched. Pick
app B, ask for a change, and app A changed. An app window's own panel sent `copilot:ua_<id>`,
which no app id matched, so it was told it was a built-in part of AgentOS too.

Now a panel's thread is bound to one app (`copilot:ua_<id>`, the same thread from the app's
window and from App Studio), the server resolves the app from the THREAD's origin (the
request's word only for a new thread), checks it out and names it, and App Studio's panel
moves to the picked app's thread and says which app it is about.
"""
import re
import shutil
import subprocess
from pathlib import Path

from agentos import executors as ex

ROOT = Path(__file__).parent.parent
JS = ROOT / "agentos/ui/src/js"
APP = "<!doctype html><html><head><title>{0}</title></head><body>{0} {1}</body></html>"


def _chat(monkeypatch, tmp_path, cid_origin, data, apps):
    """One real `_run_chat` with Claude Code stood in for: it edits the file the turn
    says is the app, and reports what it was told."""
    from fastapi.testclient import TestClient
    from agentos import server
    told = {}

    async def run_task(task, env, emit, run=None):
        told["context"] = env.context
        m = re.search(r'The app "[^"]+" is checked out (?:READ-ONLY )?at (\S+?\.html)', env.context)
        if m:
            p = Path(m.group(1))
            p.write_text(p.read_text().replace("</body>", "EDITED</body>"))
        await emit({"type": "text_delta", "text": "done"})
        return run
    monkeypatch.setattr(ex, "run_task", run_task)
    monkeypatch.setattr(ex, "resolve_engine", lambda cfg, requested="": "claude-code")
    monkeypatch.setattr(ex, "available", lambda *a, **k: {"available": True})
    monkeypatch.setattr(ex, "open_team_door", lambda *a, **k: "")
    monkeypatch.setattr(server, "_agent_cli_refused", lambda m: "")
    # its own workspace: the default is the person's real ~/AgentOS
    monkeypatch.setattr(ex, "default_workspace", lambda cfg: str(tmp_path / "ws"))
    with TestClient(server.app) as cl:
        store = server.state["store"]
        ids = {}
        for name in apps:
            ids[name] = store.save_app(name, "", "", APP.format(name, "v1"), note="made")
        cid = store.create_conversation("✦ panel", origin=cid_origin(ids))
        # the thread first touched app A: the old code checked A out for every later turn
        store.save_app("Alpha Board", "", "", APP.format("Alpha Board", "v2"), note="chat",
                       conversation_id=cid)
        before = {n: store.get_app(i)["html"] for n, i in ids.items()}
        cl.portal.call(server._run_chat, cid, data(ids))
        after = {n: store.get_app(i)["html"] for n, i in ids.items()}
    return told, ids, before, after


def test_studios_panel_on_another_app_edits_that_app(monkeypatch, tmp_path):
    told, ids, before, after = _chat(
        monkeypatch, tmp_path, lambda ids: f"copilot:ua_{ids['Beta Tracker']}",
        lambda ids: {"text": "make the header blue", "model": "",
                     "origin": f"copilot:ua_{ids['Beta Tracker']}"},
        ["Alpha Board", "Beta Tracker"])
    assert "EDITED" in after["Beta Tracker"], "the app on screen was not the one changed"
    assert after["Alpha Board"] == before["Alpha Board"], "the app the thread touched first changed"
    assert 'open beside this chat' in told["context"] and "Beta Tracker" in told["context"]
    assert "BUILT-IN part of AgentOS" not in told["context"], "a user app was called the OS's own source"


def test_the_thread_decides_not_the_request(monkeypatch, tmp_path):
    """A follow-up in a thread bound to B edits B even if the request names A."""
    told, ids, before, after = _chat(
        monkeypatch, tmp_path, lambda ids: f"copilot:ua_{ids['Beta Tracker']}",
        lambda ids: {"text": "add a reset button", "model": "",
                     "origin": f"copilot:ua_{ids['Alpha Board']}"},
        ["Alpha Board", "Beta Tracker"])
    assert "EDITED" in after["Beta Tracker"] and after["Alpha Board"] == before["Alpha Board"]


def test_studio_with_nothing_picked_does_not_edit_an_earlier_app(monkeypatch, tmp_path):
    told, ids, before, after = _chat(
        monkeypatch, tmp_path, lambda ids: "copilot:studio",
        lambda ids: {"text": "build me a pomodoro timer", "model": "", "origin": "copilot:studio"},
        ["Alpha Board"])
    assert after["Alpha Board"] == before["Alpha Board"], "a new-app request edited the thread's old app"
    assert "no app picked" in told["context"] and "Alpha Board" not in told["context"]
    assert "BUILT-IN part of AgentOS" not in told["context"]


def test_the_built_in_loop_is_told_the_app_by_the_server():
    note = ex.panel_app_builtin_note({"id": "abc", "name": "Beta Tracker", "html": "<p>x</p>"})
    assert 'name exactly "Beta Tracker"' in note and "<p>x</p>" in note
    src = (ROOT / "agentos/server.py").read_text()
    i = src.index("extra_system=extra")
    assert "_turn_app(store, cid, data)" in src[i - 900:i], "the built-in turn is not told its app"


def test_the_panel_follows_the_app_picked_in_studio():
    cp = (JS / "04a-copilot.js").read_text()
    st = (JS / "26-studio.js").read_text()
    assert "return 'ua_'+STUDIO.sel" in cp, "Studio's panel must use the picked app's own thread"
    assert "origin:'copilot:'+key" in cp and "panel._rebind" in cp
    assert "copilotFollow(w)" in st, "picking an app in the Studio must move its panel"
    assert '<span class="cp-app">${esc(copilotAbout(w))}</span>' in cp, "the panel must say which app"


def test_copilot_key_and_label_in_node():
    node = shutil.which("node")
    if not node:
        return
    cp = (JS / "04a-copilot.js").read_text()
    start = cp.index("function copilotKey(w)")
    end = cp.index("function copilotFollow(w)")
    code = cp[start:end] + """
var STUDIO={sel:'',apps:[{id:'b1',name:'Beta Tracker'}]};
const w={id:'studio',app:{title:'App Studio'}};
const out=[copilotKey(w),copilotAbout(w)];
STUDIO.sel='b1';out.push(copilotKey(w),copilotAbout(w));
out.push(copilotKey({id:'ua_b1',app:{title:'Beta Tracker'}}));
console.log(JSON.stringify(out));
"""
    r = subprocess.run([node, "-e", code], capture_output=True, text=True, timeout=20)
    assert r.returncode == 0, r.stderr
    assert r.stdout.strip() == '["studio","App Studio","ua_b1","Beta Tracker","ua_b1"]'
