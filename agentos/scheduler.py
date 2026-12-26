"""Background scheduler: runs stored tasks as headless agent turns.

Two kinds of task share one table and one execution path:
  - time-based ('once' | 'interval' | 'daily') — picked up by next_run,
  - event-based ('trigger') — fired by the OS itself: a matching desktop
    notification, a watched file changing, session start (login), or the user
    going idle. Triggers are the proactivity layer: they are how AgentOS starts
    a turn nobody asked for, so every run is tagged with its origin and
    rate-limited by a per-task cooldown.
"""

import asyncio
import contextlib
import datetime
import json
import os
import re
import time
from pathlib import Path

from .agent import Agent
from . import users as usersmod

TRIGGER_KINDS = ("notification", "file_change", "login", "idle")
OS_ORIGINS = ("schedule", "trigger", "briefing", "suggestion")


def _next_daily(at_time: str, after: float) -> float:
    try:
        hh, mm = (int(x) for x in at_time.split(":"))
    except Exception:
        hh, mm = 9, 0
    dt = datetime.datetime.fromtimestamp(after).replace(hour=hh, minute=mm, second=0, microsecond=0)
    if dt.timestamp() <= after:
        dt += datetime.timedelta(days=1)
    return dt.timestamp()


def _next_weekdays(at_time: str, after: float) -> float:
    """The next Monday to Friday at `at_time`, strictly after `after`. One schedule for "every
    weekday": without it the agent made five weekly ones, and the person answered five cards
    for one ask (found by the chat test, packaging/dev/chat-does)."""
    ts = _next_daily(at_time, after)
    for _ in range(3):
        if datetime.datetime.fromtimestamp(ts).weekday() < 5:
            break
        ts = _next_daily(at_time, ts)
    return ts


WEEKDAYS = ("monday", "tuesday", "wednesday", "thursday", "friday", "saturday", "sunday")


def _next_weekly(at_time: str, weekday: int, after: float) -> float:
    """The next `weekday` (0=Monday … 6=Sunday) at `at_time`, strictly after `after`.

    Built on `_next_daily` so the two agree about the time of day: the daily one
    is the next occurrence of HH:MM, and the weekly one walks forward from it a day
    at a time until the weekday matches — at most six steps, never a DST arithmetic
    of its own."""
    try:
        wd = int(weekday)
    except (TypeError, ValueError):
        wd = 0
    wd = wd % 7
    ts = _next_daily(at_time, after)
    for _ in range(7):
        if datetime.datetime.fromtimestamp(ts).weekday() == wd:
            return ts
        ts = _next_daily(at_time, ts)
    return ts


def day_of(day: str, at_time: str = "", now: float | None = None) -> float:
    """When "tomorrow", "sunday", "2026-12-27" or no day at all, at HH:MM, is. With no day it is the next time the
    clock says that. A reminder for tomorrow at 8 used to be 1650 minutes from now, worked out by the model."""
    now = time.time() if now is None else now
    today = datetime.datetime.fromtimestamp(now)
    try:
        h, m = (int(x) for x in (at_time or "09:00").split(":")[:2])
        at = datetime.time(h, m)
    except ValueError as e:
        raise ValueError("the time is HH:MM, 24 hours") from e
    d = " ".join(str(day or "").lower().split())
    if not d:
        ts = datetime.datetime.combine(today.date(), at)
        return (ts if ts.timestamp() > now else ts + datetime.timedelta(days=1)).timestamp()
    if d in ("today", "tomorrow"):
        on = today.date() + datetime.timedelta(days=d == "tomorrow")
    elif d in WEEKDAYS:
        ahead = (WEEKDAYS.index(d) - today.weekday()) % 7
        on = today.date() + datetime.timedelta(days=ahead)
        if not ahead and datetime.datetime.combine(on, at).timestamp() <= now:
            on += datetime.timedelta(days=7)
    else:
        try:
            on = datetime.date.fromisoformat(d)
        except ValueError as e:
            raise ValueError("the day is today, tomorrow, a weekday or a date like 2026-12-27") from e
    ts = datetime.datetime.combine(on, at).timestamp()
    if ts <= now:
        raise ValueError(f"{on.isoformat()} at {at:%H:%M} has already gone; it is {today:%Y-%m-%d %H:%M} now")
    return ts


def when_words(ts: float, now: float | None = None) -> str:
    """"tomorrow, Sunday 27 December, at 08:00"."""
    t, n = datetime.datetime.fromtimestamp(ts), datetime.datetime.fromtimestamp(time.time() if now is None else now)
    ahead = (t.date() - n.date()).days
    return (("today" if ahead == 0 else f"{'tomorrow, ' if ahead == 1 else ''}{t:%A} {t.day} {t:%B}{'' if t.year == n.year else f' {t.year}'},")
            + f" at {t:%H:%M}")


class Scheduler(usersmod.Scoped):
    def __init__(self, cfg: dict, store, toolbox, broadcast):
        """broadcast(event) -> awaitable: pushes events to all connected UI clients."""
        self.cfg = cfg
        self.store = store
        self.toolbox = toolbox
        self.broadcast = broadcast
        self.fabric = None            # ControlPlane, wired in server startup — a task that
                                      # names a flow runs the flow instead of a bare prompt
        self.zero_job = None          # async (task) -> (cid, text) | None: a Zero's schedule (server)
        self._stop = asyncio.Event()
        self._file_state: dict = {}   # trigger task id -> {path: mtime} snapshot
        self._idle_fired: dict = {}   # trigger task id -> last-turn ts it fired against

    def _same(self, prompt: str, kind: str, app_id: str, **when) -> dict | None:
        """A schedule that already does exactly this. A Studio build runs in stages and
        an app can call appTool('schedule_task') every time it opens, so the same
        request arrives more than once; it should be one row in Missions, not five."""
        for t in self.store.list_tasks():
            if (t.get("prompt") == prompt and t.get("schedule_type") == kind
                    and (t.get("app_id") or "") == (app_id or "") and not t.get("flow")
                    and all(t.get(k) == v for k, v in when.items())):
                return t
        return None

    def create_task(self, prompt: str, schedule_type: str, interval_minutes: int = 0,
                    at_time: str = "", delay_minutes: int = 0, weekday: int = -1,
                    app_id: str = "", space_id: str = "", remind: str = "", day: str = "") -> str:
        now = time.time()

        def add(*a, **k):
            # a Zero's schedule lives in its section (tools.schedule_task decides when)
            return self.store.add_task(*a, **({"space_id": space_id} if space_id else {}),
                                       **({"remind": remind} if remind else {}), **k)
        for_app = " for this app" if app_id else ""
        if schedule_type == "weekly":
            at_time = at_time or "09:00"
            wd = int(weekday) % 7 if weekday is not None and int(weekday) >= 0 else 0
            old = self._same(prompt, "weekly", app_id, at_time=at_time, weekday=wd)
            tid = old["id"] if old else add(
                prompt, "weekly", None, at_time, _next_weekly(at_time, wd, now), weekday=wd,
                app_id=app_id)
            return (f"{'already scheduled' if old else 'scheduled'} task {tid}{for_app}: "
                    f"every {WEEKDAYS[wd].capitalize()} at {at_time}")
        if schedule_type == "weekdays":
            at_time = at_time or "09:00"
            old = self._same(prompt, "weekdays", app_id, at_time=at_time)
            tid = old["id"] if old else add(
                prompt, "weekdays", None, at_time, _next_weekdays(at_time, now), app_id=app_id)
            return (f"{'already scheduled' if old else 'scheduled'} task {tid}{for_app}: "
                    f"every weekday (Monday to Friday) at {at_time}")
        if schedule_type == "interval":
            interval = max(1, int(interval_minutes)) * 60
            old = self._same(prompt, "interval", app_id, interval_seconds=interval)
            tid = old["id"] if old else add(
                prompt, "interval", interval, None, now + interval, app_id=app_id)
            return (f"{'already scheduled' if old else 'scheduled'} task {tid}{for_app}: "
                    f"every {interval // 60} min")
        if schedule_type == "daily":
            at_time = at_time or "09:00"
            old = self._same(prompt, "daily", app_id, at_time=at_time)
            tid = old["id"] if old else add(
                prompt, "daily", None, at_time, _next_daily(at_time, now), app_id=app_id)
            return (f"{'already scheduled' if old else 'scheduled'} task {tid}{for_app}: "
                    f"daily at {at_time}")
        if day or at_time:
            try:
                ts = day_of(day, at_time, now)
            except ValueError as e:
                return f"[error] {e}"
            old = self._same(prompt, "once", app_id, next_run=ts)
            tid = old["id"] if old else add(prompt, "once", None, at_time or "09:00", ts, app_id=app_id)
            return f"{'already scheduled' if old else 'scheduled'} task {tid}{for_app}: once, {when_words(ts, now)}"
        delay = max(0, int(delay_minutes)) * 60
        tid = add(prompt, "once", None, None, now + delay, app_id=app_id)
        return f"scheduled task {tid}{for_app}: once, in {delay // 60} min"

    def change_task(self, tid: str, prompt: str = "", schedule_type: str = "", at_time: str = "",
                    interval_minutes: int = 0, weekday: int = -1, remind: str = "", day: str = "") -> str:
        """The same schedule at another time, or saying something else. Moving one by fifteen minutes was a
        new schedule and a removal: two questions, one of them about deleting a code."""
        t = next((x for x in self.store.list_tasks() if x["id"] == tid), None)
        if not t:
            return "[error] that schedule isn't here any more"
        if t.get("flow") or t.get("trigger"):
            return "[error] a mission's own clock is changed in the mission"
        now, f = time.time(), {}
        kind = schedule_type or t["schedule_type"]
        if kind not in ("daily", "weekdays", "weekly", "interval", "once"):
            return "[error] it can run once, daily, weekdays, weekly or on an interval"
        at = at_time or t.get("at_time") or "09:00"
        try:
            time.strptime(at, "%H:%M")
        except ValueError:
            return "[error] the time is HH:MM, 24 hours"
        if kind == "interval":
            secs = max(1, int(interval_minutes or 0)) * 60 if interval_minutes else int(t.get("interval_seconds") or 3600)
            f = {"interval_seconds": secs, "at_time": None, "next_run": now + secs}
            when = f"every {secs // 60} min"
        elif kind == "once":
            if at_time or day:
                was = datetime.datetime.fromtimestamp(t.get("next_run") or now)
                try:
                    ts = day_of(day or (was.date().isoformat() if t["schedule_type"] == "once" and was.timestamp() > now else ""),
                                at_time or f"{was:%H:%M}", now)
                except ValueError as e:
                    return f"[error] {e}"
            else:
                ts = t.get("next_run") or now
            f = {"at_time": f"{datetime.datetime.fromtimestamp(ts):%H:%M}", "interval_seconds": None, "next_run": ts, "enabled": 1}
            when = "once, " + when_words(ts, now)
        elif kind == "weekly":
            wd = int(weekday) % 7 if int(weekday if weekday is not None else -1) >= 0 else max(0, int(t.get("weekday") or 0))
            f = {"at_time": at, "weekday": wd, "next_run": _next_weekly(at, wd, now), "interval_seconds": None}
            when = f"every {WEEKDAYS[wd].capitalize()} at {at}"
        else:
            f = {"at_time": at, "interval_seconds": None,
                 "next_run": (_next_weekdays if kind == "weekdays" else _next_daily)(at, now)}
            when = f"every weekday at {at}" if kind == "weekdays" else f"every day at {at}"
        f["schedule_type"] = kind
        if prompt.strip():
            f["prompt"] = prompt.strip()
        if remind.strip():
            f["remind"] = remind.strip()
        self.store.update_task(tid, **f)
        return f"changed: it runs {when}"

    # ---- triggers (event-driven tasks) --------------------------------------

    def create_trigger(self, trigger: str, prompt: str, match: str = "", path: str = "",
                       glob: str = "", minutes: float = 30, cooldown_secs: int = 300,
                       app_id: str = "") -> str:
        trigger = (trigger or "").strip()
        if trigger not in TRIGGER_KINDS:
            return f"[error] trigger must be one of {', '.join(TRIGGER_KINDS)}"
        if not (prompt or "").strip():
            return "[error] a trigger needs a prompt to run when it fires"
        conf: dict = {}
        if trigger == "notification":
            if not (match or "").strip():
                return "[error] a notification trigger needs `match` (substring or regex)"
            conf["match"] = match.strip()
        elif trigger == "file_change":
            if not (path or "").strip():
                return "[error] a file_change trigger needs `path`"
            conf["path"] = path.strip()
            if (glob or "").strip():
                conf["glob"] = glob.strip()
        elif trigger == "idle":
            conf["minutes"] = max(1, float(minutes or 30))
        tid = self.store.add_task(prompt, "trigger", None, None, None, trigger=trigger,
                                  trigger_config=json.dumps(conf),
                                  cooldown_secs=max(0, int(cooldown_secs)), app_id=app_id)
        detail = conf.get("match") or conf.get("path") or \
            (f"{conf['minutes']:g} min" if trigger == "idle" else "session start")
        return f"trigger {tid}: on {trigger} ({detail}), cooldown {int(cooldown_secs)}s"

    def _trigger_tasks(self, kind: str) -> list[dict]:
        return [t for t in self.store.list_tasks()
                if t.get("enabled") and t.get("schedule_type") == "trigger"
                and t.get("trigger") == kind]

    def _fire(self, task: dict, context: str = "") -> bool:
        """Fire one trigger task, respecting its cooldown. Returns whether it fired."""
        now = time.time()
        if now - (task.get("last_fired") or 0) < (task.get("cooldown_secs") or 300):
            return False
        self.store.update_task(task["id"], last_fired=now)
        prompt = task["prompt"] + (f"\n\n[Trigger context] {context}" if context else "")
        self._launch({**task, "prompt": prompt}, origin="trigger",
                     title=f"⚡ {task['prompt'][:40]}")
        return True

    def _launch(self, task: dict, origin: str, title: str = ""):
        try:
            asyncio.create_task(self._run_task(task, origin=origin, title=title))
        except RuntimeError:
            pass  # no running loop (tests / shutdown) — the firing itself is still recorded

    def offer_notification(self, item: dict) -> list[str]:
        """Every notification the daemon receives passes through here — the hook
        the NotificationDaemon calls. Returns the ids of triggers that fired."""
        fired = []
        try:
            for t in self._trigger_tasks("notification"):
                conf = json.loads(t.get("trigger_config") or "{}")
                if self._notif_matches(conf.get("match", ""), item):
                    ctx = (f"notification from {item.get('app') or 'system'}: "
                           f"{item.get('summary') or ''}"
                           + (f" — {item['body']}" if item.get("body") else ""))
                    if self._fire(t, ctx):
                        fired.append(t["id"])
        except Exception:
            pass
        return fired

    @staticmethod
    def _notif_matches(match: str, item: dict) -> bool:
        """Case-insensitive substring, or regex when the pattern is one."""
        m = (match or "").strip()
        if not m:
            return False
        text = " ".join(str(item.get(k) or "") for k in ("app", "summary", "body"))
        if m.lower() in text.lower():
            return True
        try:
            return re.search(m, text, re.IGNORECASE) is not None
        except re.error:
            return False

    def _poll_file_triggers(self):
        """Compare watched paths' mtimes against the last snapshot (~20s cadence).
        The first poll only records the baseline — it never fires."""
        for t in self._trigger_tasks("file_change"):
            conf = json.loads(t.get("trigger_config") or "{}")
            base = Path(os.path.expanduser(conf.get("path") or ""))
            try:
                if conf.get("glob") and base.is_dir():
                    files = list(base.glob(conf["glob"]))
                elif base.is_dir():
                    files = [p for p in base.iterdir() if p.is_file()]
                else:
                    files = [base] if base.exists() else []
                cur = {str(p): p.stat().st_mtime for p in files}
            except Exception:
                continue
            prev = self._file_state.get(t["id"])
            self._file_state[t["id"]] = cur
            if prev is None or cur == prev:
                continue
            changed = [p for p in cur if prev.get(p) != cur[p]] + [p for p in prev if p not in cur]
            self._fire(t, "changed: " + ", ".join(sorted(changed)[:5]))

    def _poll_idle_triggers(self):
        """Fire idle triggers when no chat turn has happened for N minutes —
        at most once per idle period (re-armed by the next turn)."""
        from . import knowledge
        last = knowledge.last_turn_ts()
        now = time.time()
        for t in self._trigger_tasks("idle"):
            conf = json.loads(t.get("trigger_config") or "{}")
            mins = float(conf.get("minutes") or 30)
            if now - last < mins * 60 or self._idle_fired.get(t["id"]) == last:
                continue
            if self._fire(t, f"no user activity for {int((now - last) // 60)} min"):
                self._idle_fired[t["id"]] = last

    async def fire_login(self):
        """Session start ≈ login (called by the server in de/kiosk mode)."""
        for t in self._trigger_tasks("login"):
            self._fire(t, "session start (login)")

    # ---- execution ----------------------------------------------------------

    async def run_prompt(self, prompt: str, origin: str = "schedule",
                         title: str = "", space_id: str = "",
                         app_id: str = "") -> tuple[str, str]:
        """The background-chat path: one headless agent turn, persisted as a
        conversation tagged with its origin so OS-initiated turns are countable.
        A job that belongs to a project runs inside it, so what it learns and
        produces is filed there rather than in the user's global memory.
        Returns (conversation_id, result_text)."""
        async def emit(_ev):  # headless: step events are dropped
            pass

        async def approver(_name, _args, _reason, _offer=None) -> bool:
            # No one is watching: only 'full' autonomy may take risky actions — and
            # never one that must be a person's (a job that read a web page, then was
            # told by it to do something; policy.needs_person).
            from .policy import needs_person
            return self.cfg.get("autonomy") == "full" and not needs_person()

        model = self.cfg.get("default_model") or ""
        result_text = ""
        tokens = {"input": 0, "output": 0}
        steps = 0
        from . import executors as execmod
        from . import fallback as fallbackmod
        engine, exec_model, cost_usd = execmod.resolve_engine(self.cfg), "", None
        tried: list = []
        while True:
            errors: list = []
            try:
                if engine != "aria":
                    # Scheduled and proactive turns are work this machine was asked to
                    # do, so a forwarder forwards them too — otherwise "forward
                    # everything" would quietly exclude everything that runs unattended.
                    # A job that belongs to an app gets that app's door; any other job gets
                    # the schedule door (deliver, read, the person's connected services), every
                    # step through the gate with the headless approver above. With none, a job
                    # on an agent CLI could not send the message it was scheduled to send.
                    result_text, _run = await execmod.forward(
                        engine, prompt, self.cfg, execmod.default_workspace(self.cfg),
                        app={"toolbox": self.toolbox, "app_id": app_id,
                             "approver": approver} if app_id else None,
                        team=None if app_id else {
                            "toolbox": self.toolbox, "store": self.store, "approver": approver,
                            "surface": "task", "space_id": space_id,
                            "only": execmod.SCHEDULE_DOOR_TOOLS},
                        model=exec_model)
                    if _run is not None:
                        tokens = {"input": _run.tokens_in, "output": _run.tokens_out}
                        cost_usd = _run.cost_usd or None
                    steps = 1
                else:
                    agent = Agent(self.cfg, self.toolbox, model, emit, approver,
                                  surface="task", space_id=space_id)
                    agent.app_id = app_id
                    result = await agent.run([{"role": "user", "content": prompt}])
                    result_text = result["content"]
                    tokens = result.get("tokens") or tokens
                    steps = len(result.get("steps") or [])
            except Exception as e:
                result_text = f"[error] {type(e).__name__}: {e}"
                errors.append(str(e))
            # The brain isn't available (a usage limit, a lapsed sign-in): the next one on
            # the person's list runs the job. A schedule is the turn nobody is watching, and
            # it was the one place a limit simply failed (fallback.after).
            nxt = fallbackmod.after(self.cfg, tried, engine, model, errors, result_text or "")
            if not nxt:
                break
            with contextlib.suppress(Exception):
                self.store.log("turn", f"{tried[-1]} wasn't available for a scheduled job; "
                                       f"asked {fallbackmod.words(nxt)}", {"origin": origin})
            engine = nxt["executor"]
            model, exec_model = (nxt["model"], "") if engine == "aria" else (model, nxt.get("model") or "")
        result_text = result_text or "(no output)"

        # log the run as a conversation so it shows up in the UI — tagged with its
        # origin, which is what "% of turns initiated by the OS" counts
        cid = self.store.create_conversation(title or f"⏱ {prompt[:40]}", origin=origin,
                                             space_id=space_id)
        self.store.add_message(cid, "user", f"[{origin}] {prompt}")
        self.store.add_message(cid, "assistant", result_text)
        with contextlib.suppress(Exception):
            # what the job spent is in Usage, as a chat's is: it was counted nowhere
            from . import usage as _usage
            _usage.turn(self.store, self.cfg, engine if engine != "aria" else model, tokens,
                          surface="task", conversation_id=cid, space_id=space_id, cost_usd=cost_usd)
        try:
            self.store.log("turn", prompt[:200],
                           {"conversation_id": cid, "model": model, "origin": origin,
                            "steps": steps, "in": tokens.get("input", 0),
                            "out": tokens.get("output", 0)})
        except Exception:
            pass
        return cid, result_text

    def _reschedule(self, task: dict, result_text: str):
        now = time.time()
        updates = {"last_run": now, "last_result": (result_text or "")[:4000]}
        if task["schedule_type"] == "interval":
            updates["next_run"] = now + (task["interval_seconds"] or 3600)
        elif task["schedule_type"] == "daily":
            updates["next_run"] = _next_daily(task["at_time"] or "09:00", now)
        elif task["schedule_type"] == "weekdays":
            updates["next_run"] = _next_weekdays(task["at_time"] or "09:00", now)
        elif task["schedule_type"] == "weekly":
            updates["next_run"] = _next_weekly(task["at_time"] or "09:00",
                                               task.get("weekday", 0) or 0, now)
        elif task["schedule_type"] == "trigger":
            pass  # event-driven: stays enabled, next_run stays NULL
        else:
            updates["next_run"] = None
            updates["enabled"] = 0
        self.store.update_task(task["id"], **updates)

    async def _run_task(self, task: dict, origin: str = "schedule", title: str = ""):
        # every firing is a row (task_runs), so the Missions app can show what each
        # schedule did and open it, not only the last result it left on the task
        trid = self.store.task_run_start(task)
        try:
            await self._run_task_inner(task, trid, origin, title)
        except BaseException as e:
            self.store.task_run_finish(trid, "failed", f"[error] {type(e).__name__}: {e}")
            raise

    async def _run_task_inner(self, task: dict, trid: str, origin: str, title: str):
        await self.broadcast({"type": "task_started", "task_id": task["id"], "prompt": task["prompt"],
                              "task_run": trid})

        # A task that names a flow starts that flow's master orchestrator instead of a
        # bare headless turn. The clock, the claim-on-fire and the cooldown above are the
        # same ones every other scheduled thing uses — only the thing being started differs.
        if (task.get("flow") or "") and self.fabric:
            flow = self.store.get_flow(task["flow"])
            if flow and flow.get("enabled"):
                res = await self.fabric.run_flow(
                    flow, task.get("prompt") or flow.get("mission", ""),
                    origin={"surface": "task", "ref": task["id"]},
                    space_id=task.get("space_id") or flow.get("space_id") or "")
                self._reschedule(task, res.get("content", ""))
                st = res.get("status") or ""
                self.store.task_run_finish(
                    trid, "ok" if st in ("ok", "partial", "parked") else "failed",
                    res.get("content") or res.get("fault") or "", run_id=res.get("run_id", ""))
                await self.broadcast({"type": "task_finished", "task_id": task["id"],
                                      "conversation_id": "", "run_id": res.get("run_id", ""),
                                      "result": (res.get("content") or "")[:500]})
                return
            self.store.log("error",
                           f"task {task['id']} names flow '{task['flow']}', which is gone or "
                           f"disabled — nothing ran", {"task": task["id"], "flow": task["flow"]})
            self._reschedule(task, f"[skipped] flow '{task['flow']}' is gone or disabled")
            self.store.task_run_finish(trid, "skipped",
                                       f"the mission {task['flow']} is switched off or was deleted, "
                                       f"so nothing ran")
            await self.broadcast({"type": "task_finished", "task_id": task["id"],
                                  "conversation_id": "", "result": ""})
            return

        # A Zero's schedule (asked for at its screen) runs the way that Zero's chat runs: the
        # same tools, marked as from outside, in its section, on its brain, and the answer goes
        # to its screen. Run as the owner with every tool, it would have been a way for anybody
        # at the Pi to get more than the Pi's chat gives them.
        if task.get("space_id") and self.zero_job:
            got = await self.zero_job(task)
            if got is not None:
                cid, result_text = got
                self._reschedule(task, result_text)
                self.store.task_run_finish(trid, "failed" if result_text.startswith("[error]") else "ok",
                                           result_text, conversation_id=cid)
                await self.broadcast({"type": "task_finished", "task_id": task["id"],
                                      "conversation_id": cid, "result": result_text[:500]})
                return
        if task.get("remind"):
            from . import reminders
            words = reminders.clean(task["remind"])
            how = await reminders.deliver(self.toolbox, self.cfg, words)
            self._reschedule(task, words)
            self.store.task_run_finish(trid, "ok", f"{words} ({how})")
            await self.broadcast({"type": "reminder", "task_id": task["id"], "words": words})
            return
        prompt = (f"[Scheduled background JOB — no user is present, do not ask questions. Work until the "
                  f"deliverable exists. If it produces findings, call `save_report` to save an HTML report "
                  f"(and set to_telegram=true to deliver it), or use `telegram_send`/`notify` to alert the "
                  f"user. Don't stop after only gathering data.]\n\n{task['prompt']}")
        app = self.store.get_app(task.get("app_id") or "") if task.get("app_id") else None
        if app:
            prompt += (f"\n\n[This schedule belongs to the app \"{app['name']}\". To keep it "
                       f"up to date, save what you found with update_app_data (name "
                       f"\"{app['name']}\", a key and the value); the app shows it the next "
                       f"time it is opened. read_app_data shows what it holds now.]")
        cid, result_text = await self.run_prompt(prompt, origin=origin,
                                                 title=title or f"⏱ {task['prompt'][:40]}",
                                                 space_id=task.get("space_id") or "",
                                                 **({"app_id": app["id"]} if app else {}))

        self._reschedule(task, result_text)
        self.store.task_run_finish(trid, "failed" if result_text.startswith("[error]") else "ok",
                                   result_text, conversation_id=cid)
        await self.broadcast({"type": "task_finished", "task_id": task["id"], "every": task.get("schedule_type") or "",
                              "conversation_id": cid, "result": result_text[:500]})

    def _sweep(self):
        """Whose tasks to look at this tick. One person on a single-user machine;
        everybody, one at a time, once there are users — a scheduled job belongs to
        whoever created it and has to read THEIR memory when it fires."""
        if not usersmod.enabled():
            return [""]
        return [u["id"] for u in usersmod.list_users()]

    async def run_forever(self):
        while not self._stop.is_set():
            for uid in self._sweep():
                # `_launch` calls asyncio.create_task, and a task copies the current
                # context at creation — so the run inherits this uid and reads the
                # right person's data hours later. That inheritance is the whole
                # reason the seam is a contextvar and not a parameter.
                with usersmod.as_user(uid):
                    try:
                        # A main machine that has just woken up waits for one
                        # heartbeat first: the cloud may be the one working (standby.py).
                        from . import standby as _sb
                        if not _sb.may_act():
                            continue
                        for task in self.store.due_tasks(time.time()):
                            # claim it immediately so a slow run can't double-fire
                            self.store.update_task(task["id"], next_run=None)
                            self._launch(task, origin="schedule")
                        self._poll_file_triggers()
                        self._poll_idle_triggers()
                    except Exception:
                        pass
            try:
                await asyncio.wait_for(self._stop.wait(), timeout=20)
            except asyncio.TimeoutError:
                pass

    def stop(self):
        self._stop.set()
