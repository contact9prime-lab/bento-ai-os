"""The lead's other self in the Office, the Town and every face; double-clicks that open the
Office and clear the desktop; and Codex's calls to Bento drawn once.

Asked for as "an animation where there is a copy of the agent sitting there that looks good in
the office and town", "double click the box which shows the agent and I can open the office",
"double click on the desktop and everything minimises and I see the town". The screenshot that
came with it showed `bento.delegate` and `delegate` for one hand-over to the twin on Codex.
"""
import os
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))
os.environ.setdefault("AGENTOS_HOME", tempfile.mkdtemp(prefix="agentos-test-home-"))

from agentos import executors, office                              # noqa: E402
from agentos.memory import Store                                    # noqa: E402

JS = Path(__file__).parent.parent / "agentos" / "ui" / "src" / "js"


def _src(name):
    return (JS / name).read_text()


def test_the_lead_room_seats_the_twin_only_when_there_is_one(tmp_path):
    store = Store(str(tmp_path / "a.db"))
    cfg = {"agent_name": "Bento"}
    lead = office.view(cfg, store)["rooms"][0]
    assert lead["kind"] == "lead" and "twin" not in lead
    cfg["twin"] = {"engine": "codex"}
    lead = office.view(cfg, store)["rooms"][0]
    assert lead["twin"]["name"] == "Bento-Codex" and lead["twin"]["cli"] == "Codex"
    # it is drawn, never stored: no agent row, and not counted as a member of anything
    assert "Bento-Codex" not in office.view(cfg, store)["agents"]
    assert lead["members"] == ["@agent"]


def test_every_face_of_the_twin_is_the_leads():
    av = _src("00e-avatars.js")
    assert "function avatarIsTwin(key)" in av
    assert "if(avatarIsTwin(key))key='@agent';" in av          # one door builds every face URL
    assert "av-twin" in av
    server = (Path(__file__).parent.parent / "agentos" / "server.py").read_text()
    assert '"twin": __import__("agentos.twin", fromlist=["name"]).name(state["cfg"])' in server


def test_the_office_draws_a_copy_that_steps_out_of_the_lead():
    flat, d3 = _src("24d-office.js"), _src("24k-office3d.js")
    assert "function officeTwinSeat(" in flat and "p.sheetKey='@agent'" in flat
    assert "officeTwinSprite(ctx,img,frame,dx,dy,u,p,k)" in flat and "officeTwinLink(ctx)" in flat
    # it slides out of the lead and fades in the first time; nothing moves under reduced motion
    assert "lead.home.x-p.home.x" in flat and "OFFICE.static?0:performance.now()" in flat
    # 3D (and the Town, which is the same office): its own desk, rising out of the floor
    assert "function of3TwinSeat(r)" in d3 and "officeTwinSeat(keep[tw.name]" in d3
    assert "f.root.scale.set(1,Math.max(.02,e),1)" in d3
    assert "(r.twin||{}).name" in d3                      # a twin added or removed rebuilds the scene


def test_codex_calls_to_bentos_door_are_named_as_the_relays_drop_them():
    run = executors.Run.__new__(executors.Run)
    run.steps, run.calls, run.last, run.saw_text, run.tag = 0, {}, "", False, "t1"
    ev = executors.translate_codex({"type": "item.started", "item": {
        "id": "c1", "type": "mcp_tool_call", "server": "bento", "tool": "delegate", "arguments": {}}}, run)
    assert ev[0]["name"] == "mcp__bento__delegate"
    other = executors.translate_codex({"type": "item.started", "item": {
        "id": "c2", "type": "mcp_tool_call", "server": "github", "tool": "list", "arguments": {}}}, run)
    assert other[0]["name"] == "github.list"                # somebody else's server is shown


def test_a_double_click_on_the_agents_strip_opens_the_office():
    ps = _src("24e-playstrip.js")
    assert "closest('.pstrip,.huddle')" in ps and "openApp('office')" in ps


def test_a_double_click_on_bare_desktop_puts_the_windows_away():
    hc = _src("15b-hotcorners.js")
    assert "function deskBare(t)" in hc and "document.addEventListener('dblclick'" in hc
    # only bare ground: a window, an icon or anything pressable keeps its own double-click
    assert "['desktop','wall','home','icons','widgets'].includes(t.id)" in hc
    assert "minimiseAll()" in hc and "!st.up.length&&!st.restore.length" in hc
