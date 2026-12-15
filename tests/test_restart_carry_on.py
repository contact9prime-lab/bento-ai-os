"""Three fixes from one report on a Mac, pinned here.

- A chat turn the server stopped under carries on at the next start (agentos/turnresume.py), once,
  only while the question is still the last thing in the chat, and only for a recent one. The
  whole road (a real server stopped by SIGTERM and by SIGKILL) is packaging/dev/turn-resume/run.py.
- An update checks the new version at the level asked: none, a quick check (the default: it starts,
  and a few fast tests), or the whole suite (agentos/updates.py `TEST_LEVELS`).
- What breaks inside a page reaches the server's Logs (`/api/page/report`), and the 3D office falls
  back to the flat one with a sentence when its frames throw or its GPU context is lost.
"""
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))

from agentos import turnresume, updates  # noqa: E402

ROOT = Path(__file__).parent.parent


# ---------------------------------------------------------------- a turn cut off by a restart

def test_a_running_turn_leaves_a_line_and_ending_it_removes_it(tmp_path):
    turnresume.mark(tmp_path, "c1", {"text": "hi", "model": "x", "uid": "", "images": ["big"], "_secret": 1})
    rows = turnresume._read(tmp_path)
    assert rows["c1"]["data"] == {"text": "hi", "model": "x"}, "only what a turn needs, never a picture"
    assert (tmp_path / turnresume.OPEN).stat().st_mode & 0o777 == 0o600
    turnresume.clear(tmp_path, "c1")
    assert not (tmp_path / turnresume.OPEN).exists()


def test_only_a_recent_turn_whose_question_is_still_last_is_carried_on_once(tmp_path):
    now = time.time()
    for cid in ("fresh", "answered", "gone", "old"):
        turnresume.mark(tmp_path, cid, {"text": cid}, now=now - (turnresume.MAX_AGE + 60 if cid == "old" else 30))
    roles = {"fresh": "user", "answered": "assistant", "gone": "", "old": "user"}
    go, skipped = turnresume.take(tmp_path, roles.get, now=now)
    assert [g["cid"] for g in go] == ["fresh"]
    why = {s["cid"]: s["why"] for s in skipped}
    assert "saved" in why["answered"] and "gone" in why["gone"] and "minutes" in why["old"]
    # it runs again and the server dies again: the next start leaves it alone
    turnresume.mark(tmp_path, "fresh", {"text": "fresh", "_resumed": True}, now=now)
    go, skipped = turnresume.take(tmp_path, roles.get, now=now + 5)
    assert not go and "already carried on" in skipped[0]["why"]
    assert not (tmp_path / turnresume.OPEN).exists()


def test_the_server_keeps_the_line_on_its_way_down_and_says_the_restart_to_the_brain():
    src = (ROOT / "agentos/server.py").read_text()
    run = src[src.index("async def run_chat("):src.index("def _agent_cli_refused(")]
    assert "turnresume.mark(home, cid, data)" in run and 'if not state.get("closing"):' in run
    down = src[src.index("async def shutdown():"):][:400]
    assert 'state["closing"] = True' in down, "set first, before anything is stopped"
    assert 'retry = bool(data.get("_fallback_tried") or data.get("_resumed"))' in src, "the question is saved once"
    assert "turnresume.NOTE" in run and "asyncio.create_task(_turns_resume())" in src
    assert "check before doing one again" in turnresume.NOTE


# ---------------------------------------------------------------- an update's tests

def test_an_update_checks_at_the_level_asked_and_quick_is_the_default():
    assert updates.tests_level(True) == "full" and updates.tests_level(False) == "none"
    assert updates.tests_level("quick") == "quick" and updates.tests_level("everything") == "quick"
    import inspect
    assert inspect.signature(updates.apply).parameters["run_tests"].default == "quick"
    for t in updates.QUICK_TESTS:
        assert (ROOT / t).exists(), f"{t} is in the quick check and is not there"
    src = (ROOT / "agentos/updates.py").read_text()
    assert '"-c", "import agentos.server"' in src, "every level but none checks the new code starts"


def test_every_door_to_an_update_can_say_how_much_to_test():
    main = (ROOT / "agentos/__main__.py").read_text()
    assert 'p_upd.add_argument("--tests", choices=("none", "quick", "full")' in main
    assert '"--tests" in subprocess.run([exe, "-m", "agentos", "update", "--help"]' in main, \
        "an older served copy is asked whether it knows --tests"
    srv = (ROOT / "agentos/server.py").read_text()
    assert "run_tests=_update_tests(body)" in srv
    js = (ROOT / "agentos/ui/src/js/11-settings.js").read_text()
    assert "function updTestsPick()" in js and "tests:updTests()" in js
    assert "tests:typeof updTests==='function'?updTests():'quick'" in (ROOT / "agentos/ui/src/js/24-notifications.js").read_text()


# ---------------------------------------------------------------- a page that breaks says so

def test_a_page_report_lands_in_logs_cleaned_and_metered():
    from fastapi.testclient import TestClient

    from agentos import server
    server.PAGE_REPORTS.clear()
    with TestClient(server.app) as c:
        _page_report(c, server)


def _page_report(c, server):
    r = c.post("/api/page/report", json={"what": "scene", "message": "boom\x1b[31m in render‮",
                                         "where": "office 3d frame", "browser": "Safari 18.2", "scene": "island"})
    assert r.json()["ok"]
    rows = c.get("/api/logs?kind=page").json()["logs"]
    assert rows and rows[0]["message"] == "scene: boom[31m in render" and "Safari 18.2" in rows[0]["meta"]
    for _ in range(server.PAGE_REPORT_MAX):
        c.post("/api/page/report", json={"message": "again"})
    assert not c.post("/api/page/report", json={"message": "one more"}).json()["ok"]
    server.PAGE_REPORTS.clear()


def test_the_3d_office_falls_back_flat_and_says_why_when_it_stops_drawing():
    js = (ROOT / "agentos/ui/src/js/24k-office3d.js").read_text()
    assert "cv.addEventListener('webglcontextlost'" in js and "e.preventDefault()" in js
    assert "function of3Broke(e,where)" in js and "try{of3DrawNow();OF3.bad=0}catch(e){of3Broke(e,'frame')}" in js
    assert "pageReport('scene'" in js and "toast(OF3.why,{kind:'warn'})" in js
    rep = (ROOT / "agentos/ui/src/js/00-pagereport.js").read_text()
    assert "window.addEventListener('error'" in rep and "'/api/page/report'" in rep and "PAGE_REPORT.max" in rep
