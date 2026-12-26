"""A reminder reaches the person, and whoever sets one up is told whether it can (agentos/reminders.py)."""
import asyncio
import time

import pytest

from agentos import parts, reminders, runlog, webpush
from agentos import config as cfgmod
from agentos.memory import Store
from agentos.scheduler import Scheduler
from agentos.tools import Toolbox


@pytest.fixture()
def world(tmp_path, monkeypatch):
    monkeypatch.setenv("AGENTOS_HOME", str(tmp_path))
    cfg = dict(cfgmod.DEFAULTS)
    store = Store(tmp_path / "agentos.db")
    tb = Toolbox(cfg, store)
    said, events = [], []

    async def bc(ev):
        events.append(ev)

    class Bot:
        async def send(self, text, chat=None):
            said.append(text)
            return "sent"
    tb.telegram, tb.broadcast = Bot(), bc
    tb.scheduler = Scheduler(cfg, store, tb, bc)
    return cfg, store, tb, said, events


def run(c):
    return asyncio.run(c)


def test_a_reminder_runs_no_ai_and_goes_to_the_phone(world, monkeypatch):
    cfg, store, tb, said, events = world
    cfg["telegram"] = {"enabled": True, "owner_chat_id": 7}

    async def never(*a, **k):
        raise AssertionError("a reminder needs no AI")
    monkeypatch.setattr(tb.scheduler, "run_prompt", never)
    got = run(tb.schedule_task("Remind them to log miles", "weekdays", at_time="07:30", remind="Log your miles\x1b[31m"))
    assert "every weekday" in got and "Telegram" in got
    t = store.list_tasks()[0]
    assert t["remind"] == "Log your miles[31m" and runlog.schedules(store)[0]["title"].startswith("Log your miles")
    run(tb.scheduler._run_task(t))
    assert said and said[0].startswith("⏰ Log your miles")
    assert [e for e in events if e["type"] == "reminder"][0]["words"].startswith("Log your miles")
    assert store.task_runs(limit=5)[0]["status"] == "ok"


def test_whoever_sets_one_up_is_told_when_nothing_can_buzz(world):
    cfg, store, tb, said, events = world
    got = run(tb.schedule_task("x", "daily", at_time="08:00", remind="Take the bins out"))
    assert "can buzz yet" in got and "notifications" in got and "Telegram" in got
    run(tb.scheduler._run_task(store.list_tasks()[0]))
    assert not said and "no phone is set up" in store.task_runs(limit=1)[0]["result"]


def test_a_time_is_changed_in_one_step_that_isnt_asked(world):
    cfg, store, tb, said, events = world
    run(tb.schedule_task("x", "weekdays", at_time="07:30", remind="Log your miles"))
    t = store.list_tasks()[0]
    got = run(parts.schedule_change(tb, "Log your miles", "change", at_time="07:15"))
    now = store.list_tasks()
    assert "07:15" in got and len(now) == 1 and now[0]["id"] == t["id"] and now[0]["at_time"] == "07:15"
    assert time.localtime(now[0]["next_run"]).tm_min == 15 and now[0]["remind"] == "Log your miles"
    assert tb.risk_of("schedule_change", {"action": "change"})[0] == "safe"
    assert tb.risk_of("schedule_change", {"action": "remove"})[0] == "risky"
    assert run(parts.schedule_change(tb, t["id"], "change", at_time="25:99")).startswith("[error]")


def test_the_lock_screen_says_what_it_is_about(world, tmp_path, monkeypatch):
    sent = []

    async def send(home, n, only=None):
        sent.append(n)
        return {"sent": ["a"], "full": False}
    monkeypatch.setattr(webpush, "send", send)
    monkeypatch.setattr(webpush, "is_night", lambda: False)
    hub = webpush.Hub(home=lambda u: tmp_path, asks=lambda u: [], rows=lambda u: [], run=lambda u, i: None, log=lambda *a: None)
    run(hub._decide({"type": "reminder", "task_id": "t1", "words": "Log your miles"}, ""))
    assert sent[0]["title"] == "Reminder" and sent[0]["body"] == "Log your miles" and sent[0]["kind"] in webpush.KINDS
    run(hub._decide({"type": "task_finished", "task_id": "t2", "conversation_id": "c", "result": "SECRET words", "every": "daily"}, ""))
    assert "SECRET" not in str(sent[1]) and sent[1]["open"] == "chat:c"
    run(hub._decide({"type": "task_finished", "task_id": "t3", "conversation_id": "c", "result": "x", "every": "interval"}, ""))
    assert len(sent) == 2, "one that runs every few minutes speaks for itself"


def test_once_is_a_day_and_a_time_and_the_card_says_it(world):
    """"Remind me tomorrow at 8" was `delay_minutes: 1650`, worked out by the model, which first asked to run
    Python to find out what time it was. The card showed the number."""
    import datetime

    from agentos import approvalcard, scheduler
    now = datetime.datetime(2026, 12, 26, 4, 30).timestamp()
    at = lambda *a: scheduler.when_words(scheduler.day_of(*a, now), now)            # noqa: E731
    assert at("tomorrow", "08:00") == "tomorrow, Sunday 27 December, at 08:00"
    assert at("", "08:00") == "today at 08:00" and at("sunday", "9:05").startswith("tomorrow, Sunday 27")
    assert at("saturday", "04:00") == "Saturday 2 January 2027, at 04:00"
    for day, t in (("2026-12-25", "08:00"), ("someday", "08:00"), ("today", "25:00")):
        with pytest.raises(ValueError):
            scheduler.day_of(day, t, now)
    cfg, store, tb, said, events = world
    ask = {"prompt": "x", "schedule_type": "once", "day": "tomorrow", "at_time": "08:00", "remind": "Call the dentist"}
    body = approvalcard.body("schedule_task", ask)
    assert body.startswith("Once, tomorrow, ") and "at 08:00" in body and "A reminder: Call the dentist" in body
    got = run(tb.schedule_task(**ask))
    row = store.list_tasks()[0]
    assert "tomorrow" in got and "at 08:00" in runlog.schedule_words(row)
    assert datetime.datetime.fromtimestamp(row["next_run"]).strftime("%H:%M") == "08:00"
    assert run(tb.schedule_task(prompt="x", schedule_type="once", day="1999-01-01", at_time="08:00")).startswith("[error]")
    moved = run(parts.schedule_change(tb, row["id"], "change", at_time="09:15"))
    assert "09:15" in moved and "tomorrow" in moved
    assert "Call the dentist" in parts.card(cfg, store, "schedule_change", {"schedule": row["id"], "action": "remove"})


def test_every_agent_is_told_the_time_and_no_devices_is_nobodys_words():
    from agentos import executors
    from agentos.agent import is_untrusted
    assert time.strftime("%H:") in executors.now_line() and executors.now_line() in executors.finish_line()
    assert not is_untrusted("device_get", {}) and is_untrusted("device_get", {"machine": "pi", "item": "temp"})


def test_nobody_is_asked_for_a_yes_to_something_that_cannot_run(world, monkeypatch):
    from agentos import tools
    cfg, store, tb, said, events = world
    monkeypatch.setattr(tools.usersmod, "enabled", lambda: True)
    monkeypatch.setattr(tools, "sandbox_mechanism", lambda: "")
    assert "Settings, Executors" in tb.cannot_run("run_python") and tb.cannot_run("schedule_task") == ""
    monkeypatch.setattr(tools, "sandbox_mechanism", lambda: "bwrap")
    assert tb.cannot_run("run_python") == ""
