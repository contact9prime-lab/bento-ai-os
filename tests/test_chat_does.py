"""What the chat test (packaging/dev/chat-does) found with real Claude Code, pinned.

1. Claude Code's web tools ask before each use unless allowed by name, and a headless run can't
   ask: every search in a chat was refused and answered from memory.
2. "Every weekday at 9" became five weekly schedules and five approval cards.
3. Every chat turn on an agent CLI left a new-app folder (an empty app.html and a 14 KB brief)
   in the person's workspace, built or not.
"""
import datetime
import json
import time
from pathlib import Path

from agentos import chatapp, executors, runlog
from agentos import scheduler as sched


def _cmd(tools, team=None):
    env = executors.Envelope(workspace="/tmp/w", tools=tools, team_mcp=team)
    return executors.build_command("x", env)


def _allowed(cmd):
    if "--allowedTools" not in cmd:
        return []
    out = []
    for a in cmd[cmd.index("--allowedTools") + 1:]:
        if a.startswith("--"):
            break
        out.append(a)
    return out


def test_web_tools_given_to_claude_code_are_allowed_by_name():
    assert _allowed(_cmd(executors.CHAT_TOOLS)) == ["WebSearch"]
    assert _allowed(_cmd(("Read", "WebFetch", "WebSearch"))) == ["WebSearch", "WebFetch"]


def test_web_tools_not_given_are_not_allowed():
    assert "--allowedTools" not in _cmd(("Read", "Write"))
    assert "--allowedTools" not in _cmd(())


def test_the_bridge_comes_first_and_the_web_tools_follow(tmp_path):
    cmd = _cmd(executors.CHAT_TOOLS, team=("http://127.0.0.1:1/api/mcp/run/t", "t"))
    assert _allowed(cmd) == [f"mcp__{executors.BRIDGE_SERVER}", "WebSearch"]
    assert cmd.count("--allowedTools") == 1


def _at(y, m, d, hh=10):
    return datetime.datetime(y, m, d, hh, 0).timestamp()


def test_weekdays_skip_the_weekend():
    # Friday 18 Dec 2026, 10:00: the next 09:00 weekday is Monday 21
    nxt = datetime.datetime.fromtimestamp(sched._next_weekdays("09:00", _at(2026, 12, 18)))
    assert (nxt.day, nxt.hour, nxt.weekday()) == (21, 9, 0)
    # Tuesday 08:00: the same day
    nxt = datetime.datetime.fromtimestamp(sched._next_weekdays("09:00", _at(2026, 12, 15, 8)))
    assert (nxt.day, nxt.weekday()) == (15, 1)
    # Saturday: Monday
    nxt = datetime.datetime.fromtimestamp(sched._next_weekdays("09:00", _at(2026, 12, 19)))
    assert nxt.weekday() == 0


class _Store:
    def __init__(self):
        self.rows = []

    def list_tasks(self):
        return self.rows

    def add_task(self, prompt, kind, interval, at_time, next_run, weekday=None, app_id="", space_id=""):
        tid = f"t{len(self.rows) + 1}"
        self.rows.append({"id": tid, "prompt": prompt, "schedule_type": kind, "at_time": at_time,
                          "next_run": next_run, "app_id": app_id, "weekday": weekday, "flow": None})
        return tid

    def update_task(self, tid, **kw):
        for r in self.rows:
            if r["id"] == tid:
                r.update(kw)


def _scheduler(store):
    s = sched.Scheduler.__new__(sched.Scheduler)
    s.store = store
    return s


def test_every_weekday_is_one_schedule_and_asking_again_keeps_it():
    store = _Store()
    s = _scheduler(store)
    said = s.create_task("check the backups", "weekdays", at_time="09:00")
    assert "every weekday" in said and len(store.rows) == 1
    assert datetime.datetime.fromtimestamp(store.rows[0]["next_run"]).weekday() < 5
    again = s.create_task("check the backups", "weekdays", at_time="09:00")
    assert again.startswith("already scheduled") and len(store.rows) == 1
    s._reschedule(store.rows[0], "done")
    assert datetime.datetime.fromtimestamp(store.rows[0]["next_run"]).weekday() < 5
    assert store.rows[0]["next_run"] > time.time()
    assert runlog.schedule_words(store.rows[0]) == "every weekday at 09:00"


def test_the_tool_offers_weekdays_and_says_one_call():
    from agentos import tools
    spec = next(t for t in tools.TOOL_SCHEMAS if t["name"] == "schedule_task")
    assert "weekdays" in spec["parameters"]["properties"]["schedule_type"]["enum"]
    assert "never five weekly" in spec["description"]


def _turn(ws: Path, cid: str, text: str):
    env = executors.Envelope(workspace=str(ws), tools=executors.CHAT_TOOLS)
    cos = chatapp.prepare(None, env, cid, text)
    return [c for c in cos if not c.get("app_id")][0]


def test_an_unused_new_app_folder_is_tidied_away_and_its_path_comes_back(tmp_path):
    co = _turn(tmp_path, "c1", "what is a bento box")
    d = Path(co["dir"])
    assert (d / "app.html").exists()
    chatapp.tidy([co], [{"saved": False}])
    assert not d.exists()
    kept = json.loads((d.parent / chatapp.CHAT_DIRS).read_text())
    assert kept == {"c1": d.name}
    # the next turn of the same chat is handed the same file (a resumed CLI remembers it)
    co2 = _turn(tmp_path, "c1", "build me a timer app")
    assert co2["path"] == co["path"]


def test_a_folder_with_work_in_it_is_kept(tmp_path):
    co = _turn(tmp_path, "c2", "build a timer")
    Path(co["path"]).write_text("<html>half done")
    chatapp.tidy([co], [{"saved": False}])
    assert Path(co["dir"]).exists()
    co3 = _turn(tmp_path, "c3", "make notes")
    (Path(co3["dir"]) / "notes.txt").write_text("the agent's own file")
    chatapp.tidy([co3], [{"saved": False}])
    assert Path(co3["dir"]).exists()


def test_a_saved_app_folder_is_kept(tmp_path):
    co = _turn(tmp_path, "c4", "build a timer")
    chatapp.tidy([co], [{"saved": True}])
    assert Path(co["dir"]).exists()


def test_a_kept_name_cannot_point_outside_the_build_folder(tmp_path):
    root = tmp_path / executors.BUILD_DIRNAME
    root.mkdir()
    (root / chatapp.CHAT_DIRS).write_text(json.dumps({"c5": "../escape"}))
    co = _turn(tmp_path, "c5", "hello")
    assert Path(co["dir"]).parent == root
    assert not (tmp_path / "escape").exists()
