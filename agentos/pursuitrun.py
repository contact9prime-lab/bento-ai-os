"""The loop of a mission that works by itself (pursuit.py holds the rows and the rules).

One look at a time for each mission: take in what came back, judge what can be judged, prepare once,
decide one step or to wait, do it, set the next wake-up. Everything that touches the world is handed in,
so the server, the tests and a sped-up proof run the same code:

- `ask(p, system, prompt) -> (text, why not)`: the machine's AI with no tools.
- `run(p, brief, started) -> {status, content, tainted, run_id}`: one run of its flow. `started(run_id)`
  is called as soon as the run has an id, before any work, so a restart can find it.
- `run_state(run_id) -> row or None`: how a run ended, for one this process didn't see end.
- `now()`: the clock. `tell(p)`: something changed on its page.

Nothing here grants, spends or sends: a step that would is held (pursuit.hold) by the agent loop.
"""
from __future__ import annotations

import asyncio
import contextlib
import time

from . import pursuit as pm

#: How a run that isn't over reads in fabric_runs.
RUNNING = ("running", "parked")
OK = ("ok", "partial")
#: After the AI couldn't answer, how long before it is asked again, by failures in a row.
BACKOFF_MIN = (10, 30, 60, 180, 360)
JUDGE_SOON_S = 60


class Engine:
    def __init__(self, cfg, store, ask, run, run_state=None, now=time.time, tell=None, may_act=lambda: True):
        self.cfg, self.store, self.ask, self.run_step = cfg, store, ask, run
        self._run_state = run_state
        self.now, self._tell, self.may_act = now, tell, may_act
        self.live: dict[str, dict] = {}          # pid -> what this process is doing for it now
        self.fails: dict[str, int] = {}
        self.booted = False

    async def tell(self, p):
        if self._tell:
            with contextlib.suppress(Exception):
                r = self._tell(p)
                if asyncio.iscoroutine(r):
                    await r

    def run_state(self, rid: str):
        """Asked of the store as it is now: the server makes an engine first and gives it a store after."""
        return (self._run_state or self.store.fabric_run)(rid)

    def boot(self) -> None:
        """Once, before the first look: what a stop cut in half."""
        if not self.booted:
            self.booted = True
            pm.after_restart(self.store, self.now())

    def due(self) -> list[dict]:
        """The missions to look at now. A cheap read: nothing here asks an AI."""
        self.boot()
        now = self.now()
        pm.expire(self.store, now)
        out = []
        for p in pm.listing(self.store, "active"):
            if p["id"] in self.live or not self.may_act():
                continue
            off = now - (p["alive_at"] or now)
            if off > pm.GAP_S and p["next_look"] and p["next_look"] < now - pm.GAP_S:
                self._gap(p, now)
                p = pm.get(self.store, p["id"])
            pm._set(self.store, p["id"], alive_at=now)
            if self._came_in(p, now) or p["next_look"] <= now or self._judgeable(p, now):
                out.append(p)
        return out

    async def tick(self) -> int:
        """Look at everything due, one after another. Returns how many looks were made."""
        n = 0
        for p in self.due():
            n += bool(await self.look(p["id"]))
        return n

    # -- what happened while nobody was looking

    def _gap(self, p, now):
        since = max(p["alive_at"], 0)
        pm.note(self.store, p["id"], "gap", f"Bento was off from {_clock(since)} to {_clock(now)}. "
                                           "What fell in that time isn't scored.", now)
        for s in pm.steps(self.store, p["id"], 20):
            if s["state"] in ("doing", "waiting") or (s["state"] == "judging" and s["judge_at"] < now):
                pm.step_set(self.store, s["id"], gap=1)

    def _came_in(self, p, now) -> bool:
        """A step whose run ended without this process seeing it: after a restart, or one that had
        waited for the person. Its result is taken; the work is never done again."""
        got = False
        for s in pm.steps(self.store, p["id"], 5):
            if s["state"] not in ("doing", "waiting"):
                continue
            r = self.run_state(s["run_id"]) if s["run_id"] else None
            st = str((r or {}).get("status") or "")
            if st in RUNNING and s["state"] == "waiting":
                continue
            if st == "running" and now - s["started_at"] < 60:
                continue
            if st in OK:
                pm.came_back(self.store, p, s["id"], True, r.get("output") or "", now)
            else:
                part = str((r or {}).get("output") or "")
                pm.step_set(self.store, s["id"], state="cut", result=pm.para(part, 8000), ended_at=now)
                pm.note(self.store, p["id"], "gap", f"Cut off when Bento stopped: {s['title']}. It isn't done again by itself; the next look decides.", now, s["id"])
            got = True
        return got

    def _judgeable(self, p, now) -> bool:
        return any(s["state"] == "judging" and s["judge_at"] <= now and not pm.held_back(self.store, s["id"]) for s in pm.steps(self.store, p["id"], 10))

    # -- one look

    async def look(self, pid: str) -> bool:
        p = pm.get(self.store, pid)
        if not p or p["state"] != "active" or pid in self.live:
            return False
        now = self.now()
        ok, why, at = pm.may_look(self.store, p, now)
        if not ok:
            if p["look_why"] != why:
                pm.note(self.store, pid, "limit", why + ".", now)
            pm._set(self.store, pid, next_look=max(at, now + 60), look_why=why)
            await self.tell(p)
            return False
        self.live[pid] = {"now": "Looking at where it stands", "since": now}
        pm.note(self.store, pid, "look", p["look_why"], now)
        await self.tell(p)
        try:
            await self._look(p)
            self.fails.pop(pid, None)
        except NoAnswer as e:
            n = self.fails[pid] = self.fails.get(pid, 0) + 1
            wait = BACKOFF_MIN[min(n, len(BACKOFF_MIN)) - 1]
            if n in (1, 4):
                pm.note(self.store, pid, "limit", f"The AI didn't answer: {e}. It tries again in {wait} minutes.", self.now())
            p = pm.get(self.store, pid)
            pm.sleep_until(self.store, p, wait, "The AI didn't answer last time", self.now())
        finally:
            self.live.pop(pid, None)
            pm._set(self.store, pid, alive_at=self.now()) if pm.get(self.store, pid) else None
            await self.tell(p)
        return True

    async def _think(self, p, prompt, read, doing):
        """One closed question, asked again once when the answer can't be read."""
        self.live[p["id"]]["now"] = doing
        await self.tell(p)
        why = ""
        for _ in range(2):
            text, why = await self.ask(p, pm.THINK_SYSTEM, prompt)
            if why:
                break
            got = read(text)
            if got is not None:
                return got
            why = "the answer couldn't be read"
        raise NoAnswer(why)

    def _still(self, pid) -> dict | None:
        """The mission as it is now, or None when the person paused or ended it meanwhile."""
        p = pm.get(self.store, pid)
        return p if p and p["state"] == "active" else None

    async def _look(self, p) -> None:
        pid = p["id"]
        if not p["prepared_at"]:
            await self._prepare(p)
            p = self._still(pid)
            if not p:
                return
        for s in [x for x in pm.steps(self.store, pid, 10) if x["state"] == "judging" and x["judge_at"] <= self.now() and not pm.held_back(self.store, x["id"])][::-1]:
            await self._judge(p, s)
            p = self._still(pid)
            if not p:
                return
        now = self.now()
        if pm.standing(p, [], now)["state"] == "there":               # the number says so: nothing left to decide
            pm.set_state(self.store, pid, "reached", f"{pm.num_words(p['now_n'])} {p['unit']}".strip() + ".", now)
            return
        if p["due"] and _day_after(p["due"]) <= now:
            return self._time_is_up(p, now)
        if any(s["state"] in ("doing", "waiting") for s in pm.steps(self.store, pid, 5)):
            pm.sleep_until(self.store, p, 60, "A step is waiting for your answer", now)
            return
        ok, why, at = pm.may_look(self.store, p, now)
        if not ok and "looked" not in why:                       # hours or AI ran out while judging
            pm._set(self.store, pid, next_look=at, look_why=why)
            return
        d = await self._think(p, pm.next_prompt(self.store, p, now), pm.read_next, "Deciding what's next")
        p = self._still(pid)
        if not p:
            return
        now = self.now()
        pm._set(self.store, pid, said=d["going"], reachable=int(d["reachable"]))
        if not d["reachable"] and p["reachable"]:
            pm.note(self.store, pid, "plan", "It doesn't think the goal can be reached any more. " + d["why"], now)
        if d["reached"] and self._ask_reached(p, now):
            pm.sleep_until(self.store, p, 24 * 60, "You say whether it's reached", now)
            return
        if d["pick"] is None:
            pm.decided_to_wait(self.store, p, d, now)
            pm.sleep_until(self.store, p, d["wake_in"], d["wake_why"], now)
            return
        s = pm.start_step(self.store, p, d, now)
        done = await self._act(p, s)
        p = self._still(pid)
        if not p:
            return
        now = self.now()
        s = pm.step(self.store, s["id"])
        if done and s["state"] == "judging" and s["judge_at"] <= now + JUDGE_SOON_S and not pm.held_back(self.store, s["id"]):
            await self._judge(p, s)
            p = self._still(pid)
            if not p:
                return
        soon = [x["judge_at"] for x in pm.steps(self.store, pid, 10) if x["state"] == "judging" and not pm.held_back(self.store, x["id"])]
        now = self.now()
        wake, why = d["wake_in"], d["wake_why"]
        if soon and (wake is None or now + wake * 60 > min(soon)):
            wake, why = (min(soon) - now) / 60, f"The result of “{s['title']}” can be judged then"
        pm.sleep_until(self.store, p, wake, why or "To decide the next step", now)

    async def _run(self, p, brief, sid="") -> dict:
        def started(rid):
            if sid:
                pm.step_set(self.store, sid, run_id=rid)
        try:
            r = await self.run_step(p, brief, started)
        except Exception as e:                                       # noqa: BLE001
            r = {"status": "error", "content": "", "fault": f"{type(e).__name__}: {e}"}
        if r.get("tainted") and not p["tainted"]:
            pm._set(self.store, p["id"], tainted=1)
        return r

    async def _prepare(self, p) -> None:
        self.live[p["id"]]["now"] = "Finding out what's already known"
        await self.tell(p)
        r = await self._run(p, pm.prepare_brief(p))
        found = r.get("content") or f"Nothing came back: {r.get('fault') or r.get('status')}"
        if not self._still(p["id"]):
            return
        plan = await self._think(p, pm.plan_prompt(self.store, p, found, self.now()), pm.read_plan, "Writing its plan")
        now = self.now()
        pm._set(self.store, p["id"], prepared_at=now, approach=plan["approach"])
        pm.note(self.store, p["id"], "plan", "The plan: " + plan["approach"], now)
        pm.believe(self.store, p, plan["beliefs"], now)
        if plan["now"]:
            pm.measured(self.store, p, plan["now"]["n"], plan["now"]["source"], now)
        for m in plan["missing"]:
            pm.add_ask(self.store, p["id"], "question", m["ask"], m["why"], now=now)

    async def _act(self, p, s) -> bool:
        self.live[p["id"]]["now"] = s["title"]
        await self.tell(p)
        e = pm.expect_words(s["expect"])
        brief = (f"This step of the goal “{p['title']}”: {s['title']}.\n\n{s['brief']}\n\n"
                 + (f"It should show: {e}. Report the real number, and say where it comes from. If it can't be known, say so.\n" if e else "")
                 + f"What you hand back is kept as a file by itself, in full. Anything more goes in missions/{p['flow']}/ in the workspace, the one folder this "
                   "mission may write in; earlier steps are there. Nobody is at the screen: a step that changes something outside this "
                   "computer is saved for the person's yes, so finish everything else and say what is waiting.")
        r = await self._run(p, brief, s["id"])
        now, st = self.now(), r.get("status")
        if st == "parked":
            pm.step_set(self.store, s["id"], state="waiting")
            return False
        said = r.get("content") or ""
        if st in OK and said.strip():
            kept = pm.keep_work(self.cfg, p, s, said)
            if kept:
                pm.step_set(self.store, s["id"], file=kept)
            pm.came_back(self.store, p, s["id"], True, said, now)
            return True
        pm.came_back(self.store, p, s["id"], False, said or r.get("fault") or st or "nothing came back", now)
        return False

    async def _judge(self, p, s) -> None:
        j = await self._think(p, pm.judge_prompt(self.store, p, s, self.now()), pm.read_judge, f"Judging “{s['title']}”")
        pm.judge(self.store, p, pm.step(self.store, s["id"]), j, self.now())

    def _ask_reached(self, p, now) -> bool:
        """With no number to go by, reached is the person's to say."""
        if any(a["kind"] == "finish" for a in pm.asks(self.store, p["id"])):
            return True
        if p["to_n"] is not None:
            return False                                              # it says so, and the number doesn't
        pm.add_ask(self.store, p["id"], "finish", f"Is this reached: {p['target'] or p['title']}?", now=now)
        return True

    def _time_is_up(self, p, now) -> None:
        n = f"{pm.num_words(p['now_n'])} of {pm.num_words(p['to_n'])} {p['unit']}".strip() + "." if p["to_n"] is not None and p["now_n"] is not None else ""
        pm.set_state(self.store, p["id"], "ended", "The date came. " + n, now)


class NoAnswer(RuntimeError):
    """The AI didn't answer, or not in a way that could be read."""


def _clock(at: float) -> str:
    import datetime as dt
    t = dt.datetime.fromtimestamp(at)
    return f"{t.strftime('%a')} {t.day} {t.strftime('%b')} {t.strftime('%H:%M')}"


def _day_after(day: str) -> float:
    import datetime as dt
    return dt.datetime.combine(dt.date.fromisoformat(day) + dt.timedelta(days=1), dt.time()).timestamp()
