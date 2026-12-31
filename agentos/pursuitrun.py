"""The loop of a mission that works by itself (pursuit.py holds the rows and the rules).

One look at a time for each mission: take in what came back, judge what can be judged, study once before
anything else (pursuitstudy.py), decide one step or to wait, do it, set the next wake-up. Everything that touches the world is handed in,
so the server, the tests and a sped-up proof run the same code:

- `ask(p, system, prompt) -> (text, why not)`: the machine's AI with no tools.
- `run(p, brief, started) -> {status, content, tainted, run_id}`: one run of its flow. `started(run_id)`
  is called as soon as the run has an id, before any work, so a restart can find it.
- `speak(p, agent, prompt) -> words`: one of its people answering in words, with no tools at all.
- `look_up(p, system, prompt) -> (text, why not)`: the machine's AI with only its web search and page
  reader, or None when this machine's AI has none. What it reads is somebody else's words.
- `run_state(run_id) -> row or None`: how a run ended, for one this process didn't see end.
- `now()`: the clock. `tell(p)`: something changed on its page.

What the person does meanwhile is heard at the next decision, and a look already under way looks again at once
(`wakes`): what they wrote is never read tomorrow because a step was running. A change of direction they ask
for is read beside the step in hand (`read_turn`) and nothing new starts until they confirm it.

The goal thinks and its missions do. With `spawn` set (the server's), each mission sent out is a task of its own: the look that
sent it ends, the goal can think again while it works, and it looks as soon as one hands its work back. Without it (the tests, a
sped-up proof) a look waits for the missions it sent.

While a mission sleeps, plain code watches what it asked to be woken by (`watch`, pursuitwatch.py) with the `hands` it is given.

Nothing here grants, spends or sends: a step that would is held (pursuit.held) by the agent loop, and goes on only
as the person said, on a card or in advance.
"""
from __future__ import annotations

import asyncio
import contextlib
import json
import time

from . import goalmission, goalwork, pursuit as pm, pursuitallin as allin, pursuitallow as allow, pursuitclear as clear, pursuitfree as free, pursuitgrow as grow, pursuitsteer as steer, pursuitstudy as study, pursuitwatch as watch, studysum

#: How a run that isn't over reads in fabric_runs.
RUNNING = ("running", "parked")
OK = ("ok", "partial")
#: After the AI couldn't answer, how long before it is asked again, by failures in a row.
BACKOFF_MIN = (2, 10, 30, 60, 180, 360)
JUDGE_SOON_S = 60
#: Missions working at the same moment for one account, whichever goals they are for. The rest wait for a place.
OUT_TOGETHER = 4
#: Going straight on from one step to the next: how soon, so what came in meanwhile is part of the decision.
GO_ON_MIN = 1


class Engine:
    def __init__(self, cfg, store, ask, run, run_state=None, now=time.time, tell=None, may_act=lambda: True, look_up=None):
        self.cfg, self.store, self.ask, self.run_step = cfg, store, ask, run
        self._run_state = run_state
        self.now, self._tell, self.may_act, self.look_up = now, tell, may_act, look_up
        self.speak = None                        # speak(p, agent, prompt) -> its words, with no tools; None: nobody to ask
        self.live: dict[str, dict] = {}          # pid -> what this process is doing for it now
        self.summing: set[str] = set()           # studies being put into words (sum_up)
        self.fails: dict[str, int] = {}
        self.turning: set[str] = set()           # changes of direction being read now
        self.ending: set[str] = set()            # finished ones whose next aims are being thought about
        self.booted = False
        self.restless = True                     # a wait it chose is held to a reason (pursuit.no_later); the tests of other things sleep as they say
        self.spawn = None                        # spawn(coroutine): run a mission beside the thinking; None: inside the look
        self.back = None                         # back(pid): one handed its work back, so look now
        self.work: dict[str, dict] = {}          # mission id -> what this process is doing for it now
        self.room = None                         # how many missions work at the same moment, whoever's they are

    def _no_later(self, p, minutes, why, now):
        if allin.is_on(p):
            return allin.rest(self.store, p, minutes, why, now)
        return pm.no_later(self.store, p, minutes, why, now) if self.restless else (minutes, why)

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
            goalwork.mend(self.store, self.cfg)
            for p in pm.listing(self.store, "active"):              # studying waits for nothing
                if not p["prepared_at"] and p["next_look"] > self.now():
                    pm.wake(self.store, p["id"], "To study before it starts", self.now())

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

    def turns(self) -> list[str]:
        """The missions whose person asked for a change of direction that hasn't been read yet."""
        return [p["id"] for p in pm.listing(self.store) if p["turn_said"] and p["state"] in pm.OPEN_STATES and p["id"] not in self.turning and self.may_act()]

    def stops(self) -> list[str]:
        """Runs still going for a step that was stopped, on whichever face: the server cancels them."""
        return [r["id"] for r in self.store.db.execute("SELECT r.id FROM pursuit_steps s JOIN fabric_runs r ON r.id=s.run_id "
                                                       "WHERE s.state='skipped' AND r.status IN ('running','parked')")]

    def over(self) -> list[str]:
        """The missions that ended and haven't said yet what could come next."""
        return [p["id"] for p in grow.over(self.store) if p["id"] not in self.ending and self.may_act()]

    async def onward(self, pid: str) -> bool:
        """What it learned and what could come next, asked once. With no answer from the AI it is worked out in code."""
        p = pm.get(self.store, pid)
        if not p or not p["onward_due"] or pid in self.ending:
            return False
        self.ending.add(pid)
        await self.tell(p)
        try:
            now = self.now()
            try:
                d = await self._think(p, grow.onward_prompt(self.store, p, study.found_text(study.rows(self.store, pid), 600), now), lambda x: grow.read_onward(x, p, now), "")
            except NoAnswer:
                d = None
            if not d or not d["aims"]:
                d = {**grow.plain_onward(p, now), **({"words": d["words"], "learned": d["learned"]} if d else {})}
            q = pm.get(self.store, pid)
            if q and q["onward_due"] and q["state"] in ("reached", "ended"):
                grow.offer(self.store, q, d, self.now())
        finally:
            self.ending.discard(pid)
            await self.tell(p)
        return True

    async def watch(self, hands) -> int:
        """Check what sleeping missions asked to be woken by. No AI. Returns how many were woken."""
        n = 0
        for p, w in watch.due(self.store, self.now()) if self.may_act() else []:
            with contextlib.suppress(Exception):
                if await watch.check(self.cfg, self.store, p, w, hands, self.now()):
                    n += 1
                    await self.tell(p)
        return n

    async def tick(self) -> int:
        """Look at everything due, one after another. Returns how many looks were made."""
        n = 0
        for pid in self.turns():
            n += bool(await self.read_turn(pid))
        for pid in self.over():
            n += bool(await self.onward(pid))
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
        for s in pm.steps(self.store, p["id"], 12):
            if s["state"] not in ("doing", "waiting") or s["id"] in self.work:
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
        if ok:
            pm.drop_old_more(self.store, p, now)
        else:
            pm.ask_more(self.store, p, now, looks=why != pm.OUT_OF_AI)          # carry on now, or sleep until tomorrow: theirs to say, wherever they are
            pm._set(self.store, pid, next_look=max(at, now + 60), look_why=why)
            await self.tell(p)
            return False
        self.live[pid] = {"now": "Looking at where it stands", "since": now, "heard": p["wakes"]}
        pm.note(self.store, pid, "look", p["look_why"], now, data={"yours": 1} if pm.asked_for(p) else None)
        await self.tell(p)
        try:
            await self._look(p)
            self.fails.pop(pid, None)
        except NoAnswer as e:
            n = self.fails[pid] = self.fails.get(pid, 0) + 1
            wait = BACKOFF_MIN[min(n, len(BACKOFF_MIN)) - 1]
            if n in (1, 4):
                pm.note(self.store, pid, "limit", pm.no_ai_words(str(e), wait), self.now())
            p = pm.get(self.store, pid)
            pm.sleep_until(self.store, p, wait, "The AI didn't answer last time", self.now())
        finally:
            heard = self.live.pop(pid, {}).get("heard")
            q = pm.get(self.store, pid)
            if q:
                pm._set(self.store, pid, alive_at=self.now())
                if q["state"] == "active" and q["wakes"] != heard:          # something came in behind this look
                    pm._set(self.store, pid, next_look=self.now(), look_why=q["woke_why"] or "Something came in while it worked")
            await self.tell(p)
        return True

    async def read_turn(self, pid: str) -> bool:
        """What the person wants instead, understood and said back for their yes. With no answer from the
        AI their own words are kept as the new approach, and the card says so."""
        p = pm.get(self.store, pid)
        if not p or not p["turn_said"] or pid in self.turning:
            return False
        self.turning.add(pid)
        said = p["turn_said"]
        await self.tell(p)
        try:
            try:
                t = await self._think(p, steer.turn_prompt(self.store, p, self.now()), lambda x: steer.read_turn(x, self.now()), "")
            except NoAnswer:
                t = steer.plain_turn(said)
            p = pm.get(self.store, pid)
            if p and p["turn_said"] == said and p["state"] in pm.OPEN_STATES:       # they may have said more meanwhile
                steer.propose(self.store, p, t, "you", self.now())
        finally:
            self.turning.discard(pid)
            await self.tell(p)
        return True

    def _at(self, p, stage: str, words: str) -> None:
        """Where in the loop it is, for the page."""
        if p["id"] in self.live:
            self.live[p["id"]].update(stage=stage, now=words)

    async def _think(self, p, prompt, read, doing, stage="next"):
        """One closed question, asked again once when the answer can't be read."""
        if doing:
            self._at(p, stage, doing)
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
            if not await self._prepare(p):
                return
            p = self._still(pid)
            if not p:
                return
        if p["cleared_at"] and not p["brief_at"]:                       # nobody starts before how it is done is agreed
            if not await self._brief(p):
                return
            p = self._still(pid)
            if not p:
                return
        for s in [x for x in pm.steps(self.store, pid, 10) if x["state"] == "judging" and x["judge_at"] <= self.now() and not pm.held_back(self.store, x["id"])][::-1]:
            await self._judge(p, s)
            p = self._still(pid)
            if not p:
                return
        now = self.now()
        why = grow.due(self.store, p, now)
        if why and pm.standing(p, [], now)["state"] != "there" and not steer.holding(self.store, p) and (p["rethink"] or not pm.at_work(self.store, pid, planned=True)):
            if not await self._rethink(p, why):
                return
            p = self._still(pid)
            if not p:
                return
            now = self.now()
        if p["paper"] and pm.standing(p, [], now)["state"] == "there":  # reached on paper isn't reached
            allow.ask_real(self.store, p, now)
            pm.sleep_until(self.store, p, 24 * 60, "You say whether it goes on with real money", now)
            return
        there, count = pm.standing(p, [], now)["state"] == "there", f"{pm.num_words(p['now_n'])} {p['unit']}".strip() + "."
        if there and allin.is_on(p):                                  # said once, and it keeps watch
            p = allin.reached(self.store, p, count, now)
        elif there:                                                   # the number says so: nothing left to decide
            pm.set_state(self.store, pid, "reached", count, now)
            return
        elif allin.watching(p) and p["to_n"] is not None:
            p = allin.slipped(self.store, p, count, now)
        if p["due"] and _day_after(p["due"]) <= now:
            return self._time_is_up(p, now)
        at_work = pm.at_work(self.store, pid)
        plan = [s for s in pm.at_work(self.store, pid, planned=True) if s["state"] == "planned"]
        asked = {a["step_id"] for a in pm.asks(self.store, pid)}
        if any(s["id"] in asked for s in plan):
            pm.sleep_until(self.store, p, 24 * 60, "Waiting for your go-ahead", now)
            return
        if len(at_work) >= pm.OUT_AT_ONCE:
            pm.sleep_until(self.store, p, 60, "Its missions are out; one coming back wakes it", now)
            return
        if steer.holding(self.store, p):
            pm.sleep_until(self.store, p, 24 * 60, steer.holding(self.store, p), now)
            return
        if plan:                                                   # they said go ahead, or agreed to these with a change
            go = plan[:pm.OUT_AT_ONCE - len(at_work)]
            for s in go:
                pm.step_set(self.store, s["id"], state="doing", started_at=now, judge_at=now + max(0, s["judge_at"] - s["started_at"]))
            return await self._do(p, [pm.step(self.store, s["id"]) for s in go], None, "To decide the next step")
        if at_work and not self.spawn:
            pm.sleep_until(self.store, p, 60, "A step is waiting for your answer", now)
            return
        if p["rest_until"] > now + 60:                                # what came back is weighed; the next one goes out when it meant to
            m, why = self._no_later(p, (p["rest_until"] - now) / 60, p["rest_why"], now)
            pm._set(self.store, pid, rest_until=now + 60 * m if m else 0)
            pm.sleep_until(self.store, p, m, why, now)
            return
        ok, why, at = pm.may_look(self.store, p, now)
        if not ok and "looked" not in why:                       # AI ran out while judging
            pm._set(self.store, pid, next_look=at, look_why=why)
            if why == pm.OUT_OF_AI:
                pm.ask_more(self.store, p, now)
            return
        for _ in range(3):                                          # what they write while it decides is part of the decision
            self.live[pid]["heard"] = p["wakes"]
            d = await self._think(p, pm.next_prompt(self.store, p, now), pm.read_next, "Deciding what's next")
            p = self._still(pid)
            if not p:
                return
            if p["wakes"] == self.live[pid]["heard"]:
                break
        now = self.now()
        if steer.holding(self.store, p):
            pm.sleep_until(self.store, p, 24 * 60, steer.holding(self.store, p), now)
            return
        pm._set(self.store, pid, said=d["going"], **({"reachable": 1, "reach_why": ""} if d["reachable"] else {}))
        d = steer.follow(p, d)
        if d["change"] and not p["order_said"]:
            if steer.its_own(self.store, p, d["change"], now) == "held":
                pm.sleep_until(self.store, p, 24 * 60, "Reading what you wrote as a change of direction", now)
                return
            p = self._still(pid)
            self.live[pid]["heard"] = p["wakes"]                    # its own change isn't news to it
        goalwork.change_plan(self.cfg, self.store, p, d.get("plan_change"))
        watch.replace(self.store, pid, watch.clean(self.cfg, self.store, p, d.get("wake_if")), now)
        if d.get("go_real") and p["paper"]:
            allow.ask_real(self.store, p, now)
        if not d["reachable"]:
            pm.out_of_reach(self.store, p, d["going"] or d["why"], now)
        if d.get("ask") and allin.is_on(p):                            # all in: it takes its own best answer, and says so
            allin.assumed(self.store, p, d["ask"], now)
        elif d.get("ask") and not any(a["kind"] == "question" for a in pm.asks(self.store, pid)):      # one at a time
            pm.add_ask(self.store, pid, "question", d["ask"]["q"], d["ask"]["why"], args=json.dumps({"choices": d["ask"]["choices"]}), now=now)
        if d["reached"] and allin.is_on(p) and not allin.watching(p) and self._ask_reached(p, now):      # with no number it is theirs to say; it keeps watch meanwhile
            p = allin.reached(self.store, p, "It says so itself, so have a look.", now)
        elif d["reached"] and not allin.is_on(p) and self._ask_reached(p, now):
            pm.sleep_until(self.store, p, 24 * 60, "You say whether it's reached", now)
            return
        # one that is out already, or ready and only missing a yes, isn't sent out a second time beside itself
        twice = {s["title"].lower() for s in goalmission.out(self.store, p) if s["state"] != "planned"}
        d["with"] = [i for i in d["with"] if d["options"][i]["title"].lower() not in twice]
        if d["pick"] is not None and d["options"][d["pick"]]["title"].lower() in twice and not d["options"][d["pick"]].get("theirs"):
            d["pick"] = d["with"].pop(0) if d["with"] else None
            if d["pick"] is not None:
                d.update(why=d["options"][d["pick"]]["why"], expect=d["options"][d["pick"]].get("expect") or pm._expect(None))
        o = d["options"][d["pick"]] if d["pick"] is not None else {}
        opens = pm.open_at(p["hours"], now)
        if o.get("when_open") and opens > now:                       # chosen now, done when what it acts on opens
            why = f"{d['why']} It waits until it's open, {pm.hours_words(p['hours'])}.".strip()
            pm.note(self.store, pid, "decision", f"{o['title']}, {pm.when_words(opens, now)}. {why}", now, data={"wait": True})
            pm._set(self.store, pid, **({} if p["order_said"] else {"then_title": o["title"], "then_why": d["why"]}))
            pm.sleep_until(self.store, p, (opens - now) / 60, f"It's open then: {o['title']}", now)
            return
        pm._set(self.store, pid, then_title=d["then"]["title"], then_why=d["then"]["why"], order_said="")
        if d["pick"] is None:
            pm.decided_to_wait(self.store, p, d, now)
            pm.sleep_until(self.store, p, *self._no_later(p, d["wake_in"], d["wake_why"], now), now)
            return
        first = p["confirms"] == "each" and not o.get("theirs")
        no = {x.lower() for x in p["skips"]}                         # sent out beside it: never one the person turned down, or one that waits for a door to open
        beside = [] if first else [i for i in d["with"] if i != d["pick"] and not d["options"][i].get("when_open") and d["options"][i]["title"].lower() not in no][:pm.OUT_AT_ONCE - 1 - len(at_work)]
        sent = []
        for i in [d["pick"], *beside]:
            q = d["options"][i]
            s = pm.start_step(self.store, p, d if i == d["pick"] else {**d, "pick": i, "why": q["why"], "expect": q.get("expect") or pm._expect(None), "going": ""}, now, "planned" if first else "doing")
            study.add(self.store, pid, [{"q": x, "why": f"For the step “{s['title']}”", "place": "web"} for x in q.get("look_up", [])[:study.MAX_LATER]], now, s["id"])
            sent.append(s)
        if first:
            steer.ask_first(self.store, p, sent[0], now)
            pm.sleep_until(self.store, p, 24 * 60, "Waiting for your go-ahead", now)
            return
        await self._do(p, sent, GO_ON_MIN if d["go_on"] else d["wake_in"], "To go straight on" + (f": {pm.inside(d['then']['title'])}" if d["then"]["title"] else "") if d["go_on"] else d["wake_why"])

    async def _rethink(self, p, why: str) -> bool:
        """Step back from the steps: what the results really say, what is worth finding out now, and a better way of
        working. False when it may not go on to the next step yet."""
        pid = p["id"]
        try:
            d = await self._think(p, grow.prompt(self.store, p, study.found_text(study.rows(self.store, pid), 700), bool(self.look_up), self.now()), grow.read, "Stepping back: what it learned, and what to do better", "judge")
        except NoAnswer:
            if not p["rethink"]:                                     # by itself it can wait for the next time; asked for, it is tried again
                pm._set(self.store, pid, rethink_n=p["rethink_n"] + 1)
                return True
            raise
        p = self._still(pid)
        if not p:
            return False
        if d["questions"]:
            study.add(self.store, pid, d["questions"], self.now())
            pm.note(self.store, pid, "plan", f"It went to find out {len(d['questions'])} more thing{'s' if len(d['questions']) != 1 else ''}: " + " ".join(q["q"] for q in d["questions"][:2]), self.now())
            await self._study(p)
            study.paper(self.cfg, self.store, p, study.background(self.cfg, self.store, p))
            p = self._still(pid)
            if not p:
                return False
        if grow.take(self.store, p, d, self.now()) == "held":
            pm.sleep_until(self.store, p, 24 * 60, "Reading what you wrote as a change of direction", self.now())
            return False
        q = pm.get(self.store, pid)
        self.live[pid]["heard"] = q["wakes"]                         # its own change isn't news to it
        return True

    async def _out(self, pid: str, sid: str) -> None:
        """One mission beside the thinking, from its order to what it hands back. The goal looks again as soon as it is back."""
        self.room = self.room or asyncio.Semaphore(OUT_TOGETHER)
        self.work[sid] = {"pid": pid, "since": self.now()}
        title = ""
        try:
            async with self.room:
                p, s = self._still(pid), pm.step(self.store, sid)
                if p and s and s["state"] == "doing":
                    title = s["title"]
                    await self._act(p, s)
        finally:
            self.work.pop(sid, None)
            p = self._still(pid)
            if p and title and pm.step(self.store, sid)["state"] != "skipped":
                s = pm.step(self.store, sid)
                pm.wake(self.store, pid, f"“{pm.plain(title, 80)}” came back", self.now(), rest=s["state"] == "judging" and not s["off"] and s["whole"] >= 0)
            await self.tell(pm.get(self.store, pid) or {})
            if p and self.back:
                self.back(pid)

    async def _do(self, p, sent, wake, why) -> None:
        """Send the missions out, judge what can be judged already, and choose the next wake-up."""
        pid, why = p["id"], why or ""
        if self.spawn:
            for s in sent:
                self.work[s["id"]] = {"pid": pid, "since": self.now()}
                self.spawn(self._out(pid, s["id"]))
            now, go = self.now(), why.startswith("To go straight on") or not wake
            pm._set(self.store, pid, rest_until=0 if go else now + 60 * wake, rest_why=pm.plain(why, 200), next_look=now + 60 * max(wake or 0, 60), look_why="Its missions are out; one coming back wakes it" if len(sent) > 1 else "Its mission is out, and coming back wakes it")
            return
        done = await asyncio.gather(*(self._act(p, s) for s in sent))
        for s, ok in zip(sent, done):
            p = self._still(pid)
            if not p:
                return
            now, s = self.now(), pm.step(self.store, s["id"])
            if ok and s["state"] == "judging" and s["judge_at"] <= now + JUDGE_SOON_S and not pm.held_back(self.store, s["id"]):
                await self._judge(p, s)
        p = self._still(pid)
        if not p:
            return
        soon = [x["judge_at"] for x in pm.steps(self.store, pid, 10) if x["state"] == "judging" and not pm.held_back(self.store, x["id"])]
        now = self.now()
        if why.startswith("To go straight on") and wake == GO_ON_MIN and p["state"] == "active":
            pm._set(self.store, pid, next_look=now + GO_ON_MIN * 60, look_why=pm.plain(why, 200))
            return
        if soon and (wake is None or now + wake * 60 > min(soon)):
            wake, why = (min(soon) - now) / 60, f"The result of “{s['title']}” can be judged then"
        pm.sleep_until(self.store, p, *self._no_later(p, wake, why or "To decide the next step", now), now)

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

    async def _meanwhile(self, p, got: dict) -> None:
        """It waits for the person, and the work doesn't: what is useful whatever they say goes out now."""
        ahead = clear.meanwhile(self.store, p, got, self.now())
        if self.spawn:
            for s in ahead:
                self.work[s["id"]] = {"pid": p["id"], "since": self.now()}
                self.spawn(self._out(p["id"], s["id"]))
        elif ahead:
            await asyncio.gather(*(self._act(p, s) for s in ahead))

    async def _clear(self, p, known: str) -> bool:
        """Is it clear enough to start? What isn't is asked, and it waits: nobody works on a goal nobody understood."""
        pid = p["id"]
        if clear.waiting(self.store, pid):
            pm.sleep_until(self.store, p, 24 * 60, "It needs your answers before it starts", self.now())
            return False
        got = await self._think(p, clear.ask_prompt(self.store, p, known, self.now()), clear.read_ask, "Working out what it must ask you", "prepare")
        p = self._still(pid)
        if not p:
            return False
        if clear.put(self.store, p, got, self.now()):
            pm.sleep_until(self.store, p, 24 * 60, "It needs your answers before it starts", self.now())
            await self._meanwhile(p, got)
            return False
        pm._set(self.store, pid, cleared_at=self.now())
        return True

    async def _brainstorm(self, p, facts: str) -> str:
        """A few of its people each propose a way, then each says what is weakest in the others'. Words only."""
        who = clear.voices(self.store, p) if self.speak else []
        if len(who) < 2:
            return ""
        self._at(p, "prepare", f"{', '.join(who)} are arguing over ways to do it")
        await self.tell(p)

        async def say(n, prompt):
            with contextlib.suppress(Exception):
                return pm.para(await self.speak(p, n, prompt), 1600)
            return ""
        ways = [(n, t) for n, t in zip(who, await asyncio.gather(*(say(n, clear.way_prompt(p, facts)) for n in who))) if t]
        if len(ways) < 2:
            return "\n\n".join(f"{n}: {t}" for n, t in ways)
        doubts = await asyncio.gather(*(say(n, clear.doubt_prompt(p, facts, t, [w for w in ways if w[0] != n])) for n, t in ways))
        pm.note(self.store, p["id"], "plan", f"{', '.join(n for n, _ in ways)} each proposed a way and argued over them.", self.now())
        return "\n\n".join([*(f"{n} proposed: {t}" for n, t in ways), *(f"{n} on the others: {d}" for (n, _), d in zip(ways, doubts) if d)])

    async def _brief(self, p) -> bool:
        """How it is done, who does it, what they may use and what they keep. New people and tools wait for a yes."""
        pid, now = p["id"], self.now()
        last = self.store.db.execute("SELECT id, state FROM pursuit_asks WHERE pid=? AND kind='brief' ORDER BY at DESC, rowid DESC LIMIT 1", (pid,)).fetchone()
        if last and p["brief"]:
            if last["state"] == "waiting":
                pm.sleep_until(self.store, p, 24 * 60, "It needs your yes to how it would be done", now)
                return False
            clear.settle(self.cfg, self.store, p, last["state"] == "answered", now)
            return True
        found = study.found_text(study.rows(self.store, pid))
        b = await self._think(p, clear.brief_prompt(self.store, p, found, p["talk"], self.cfg, now), clear.read_brief, "Writing down how it will be done", "prepare")
        p = self._still(pid)
        if not p:
            return False
        if clear.propose(self.cfg, self.store, p, b, self.now()):
            pm.sleep_until(self.store, p, 24 * 60, "It needs your yes to how it would be done", self.now())
            await self._meanwhile(p, b)
            return False
        return True

    async def _prepare(self, p) -> bool:
        """Study before anything else: what Bento has already, what must be known, the answers, then the plan.
        Every part is a row, so a stop in the middle goes on from there."""
        pid = p["id"]
        self._at(p, "prepare", "Reading what Bento has on this already")
        await self.tell(p)
        known = study.background(self.cfg, self.store, p)
        text = study.known_text(known)
        if p["looked"] < 1:                                             # it looks before it asks the person anything
            pm._set(self.store, pid, known=[k["title"] for k in known])
            if known:
                pm.note(self.store, pid, "plan", "It read what Bento had already: " + "; ".join(k["title"] for k in known) + ".", self.now())
            qs = await self._think(p, study.ask_prompt(self.store, p, text, bool(self.look_up), self.now()), study.read_questions, "Working out what it must know first", "prepare")
            study.add(self.store, pid, qs, self.now())
            pm._set(self.store, pid, looked=1)
            pm.note(self.store, pid, "plan", f"{len(qs)} question{'s' if len(qs) != 1 else ''} to find out before it starts.", self.now())
        await self._study(p, text)
        p = self._still(pid)
        if not p:
            return False
        seen = lambda: study.found_text(study.rows(self.store, pid)) + ("\n\nWHAT BENTO HAD ALREADY:\n" + text if text else "")      # noqa: E731
        if not p["cleared_at"]:
            study.paper(self.cfg, self.store, p, known)                 # there to read while they answer
            if not await self._clear(p, seen()):
                return False
            p = self._still(pid)
            if not p:
                return False
        if p["looked"] < 2:                                             # and once more, with what they answered and what turned up
            with contextlib.suppress(NoAnswer):
                more = await self._think(p, study.deep_prompt(self.store, p, clear.settled_text(self.store, p) + "\n\n" + seen(), bool(self.look_up), self.now()),
                                         lambda x: study.read_questions(x, study.MAX_DEEP, True), "Working out what is worth digging into", "prepare")
                if more:
                    study.add(self.store, pid, more, self.now())
                    pm.note(self.store, pid, "plan", f"It digs further: {len(more)} more question{'s' if len(more) != 1 else ''}.", self.now())
            pm._set(self.store, pid, looked=2)
            await self._study(p, text)
            p = self._still(pid)
            if not p:
                return False
        rows = study.rows(self.store, pid)
        paper = study.paper(self.cfg, self.store, p, known)
        p = self._still(pid)
        if not p:
            return False
        found = seen()
        if p["blanket"] and not p["talk"]:
            pm._set(self.store, pid, talk=await self._brainstorm(p, clear.settled_text(self.store, p) + "\n\n" + found))
            p = self._still(pid)
            if not p:
                return False
        if p["talk"]:
            found += "\n\nWHAT ITS PEOPLE SAID OF THE WAYS TO DO IT:\n" + p["talk"]
        plan = await self._think(p, pm.plan_prompt(self.store, p, found, self.now()), pm.read_plan, "Writing its plan from what it found", "prepare")
        now = self.now()
        got = sum(r["state"] == "done" for r in rows)
        pm.note(self.store, pid, "plan", f"It studied: {got} of {len(rows)} questions answered." + (" It's all in one paper." if paper else ""), now)
        pm._set(self.store, pid, prepared_at=now, rethink_at=now, rethink_n=grow._results(self.store, pid))
        grow.keep(self.store, pid, plan)
        steer.new_plan(self.store, p, plan["approach"], "it", "", now, p["plan_ver"])
        pm.note(self.store, pid, "plan", "The plan: " + plan["approach"], now)
        pm.believe(self.store, p, plan["beliefs"], now)
        if plan["now"]:
            pm.measured(self.store, p, plan["now"]["n"], plan["now"]["source"], now)
        if not plan["reachable"] and plan["reach_why"]:
            pm.out_of_reach(self.store, p, plan["reach_why"], now, plan["instead"])
        c = plan["count"]
        if c and p["to_n"] is None and c["measure"] != p["measure"]:
            pm.add_ask(self.store, pid, "measure", f"Count it like this? {c['measure']}", f"To reach: {pm.num_words(c['to_n'])} {c['unit']}".strip() if c["to_n"] is not None else "",
                       args=json.dumps(c), now=now)
        for m in plan["missing"][:0 if clear.asked(self.store, pid) else 2]:      # what matters was asked before it started
            pm.add_ask(self.store, pid, "question", m["ask"], m["why"], now=now)
        return True

    async def _study(self, p, known: str = "", step_id: str = "") -> None:
        """Answer what is still open: the web's questions a few at once, the others by one run of its people."""
        pid = p["id"]
        todo = [r for r in study.rows(self.store, pid, step_id) if r["state"] in ("todo", "doing")]
        web = [r for r in todo if r["place"] == "web" and self.look_up]
        here = [r for r in todo if r not in web]
        gate = asyncio.Semaphore(study.WEB_AT_ONCE)

        async def progress():
            rows = study.rows(self.store, pid, step_id)
            done = sum(r["state"] in ("done", "none") for r in rows)
            self._at(p, "act" if step_id else "prepare", f"Studying: {done} of {len(rows)} questions answered")
            await self.tell(p)

        async def on_the_web(r):
            async with gate:
                study.set_row(self.store, r["id"], state="doing")
                await progress()
                try:
                    text, why = await self.look_up(p, study.WEB_SYSTEM, study.web_prompt(p, r))
                except Exception as e:                               # noqa: BLE001
                    text, why = "", f"{type(e).__name__}: {e}"
                study.answered(self.store, r, text if not why else f"NOT FOUND. It couldn't look this up: {pm.plain(why, 300)}", self.now())
                if not why and not p["tainted"]:
                    pm._set(self.store, pid, tainted=1)
                await progress()

        async def by_its_people():
            for r in here:
                study.set_row(self.store, r["id"], state="doing", place="here" if not self.look_up else r["place"])
            await progress()
            got = await self._run(p, study.here_brief(p, here, known))
            ok = got.get("status") in OK and (got.get("content") or "").strip()
            for r, a in zip(here, study.split_answers(got["content"], len(here)) if ok else [""] * len(here)):
                study.answered(self.store, r, a or f"NOT FOUND. {'Its agents gave no answer to this one.' if ok else 'Its agents could not finish: ' + pm.plain(got.get('fault') or got.get('status'), 200)}", self.now())
            await progress()
        await asyncio.gather(*(on_the_web(r) for r in web), *([by_its_people()] if here else []))
        if todo:
            await self.sum_up(pid)

    async def sum_up(self, pid: str) -> bool:
        """What it studied, in the words and pictures a person reads first (studysum.py). Never holds the work up: what can't be read stays
        as notes, and the next look tries again. True when something is there that wasn't."""
        if pid in self.summing:
            return False
        self.summing.add(pid)
        try:
            new, p = False, pm.get(self.store, pid)
            todo = studysum.waiting(study.rows(self.store, pid)) if p else []
            gate = asyncio.Semaphore(2)

            async def some(rows):
                async with gate:
                    got = await self._think(p, studysum.prompt(p, rows), lambda x: studysum.read(x, rows), "")
                    studysum.keep(self.store, rows, got)
                    return True
            parts = [todo[i:i + studysum.BATCH] for i in range(0, len(todo), studysum.BATCH)]
            for got in await asyncio.gather(*(some(x) for x in parts), return_exceptions=True):
                new = new or got is True
            p = pm.get(self.store, pid)
            rows = study.rows(self.store, pid) if p else []
            if p and studysum.due(p, rows):
                with contextlib.suppress(NoAnswer):
                    got = await self._think(p, studysum.whole_prompt(p, rows), lambda x: studysum.read_whole(x, rows), "")
                    pm._set(self.store, pid, found=json.dumps(got))
                    new = True
            if new and p:
                await self.tell(p)
            return new
        finally:
            self.summing.discard(pid)

    async def _act(self, p, s) -> bool:
        await self._study(p, step_id=s["id"])
        looked = study.rows(self.store, p["id"], s["id"])
        if looked:
            study.paper(self.cfg, self.store, p, study.background(self.cfg, self.store, p))
        if not self._still(p["id"]) or pm.step(self.store, s["id"])["state"] == "skipped":
            return False
        p, s = pm.get(self.store, p["id"]), pm.step(self.store, s["id"])
        self._at(p, "act", s["title"])
        from . import goalhas, goalsession
        goalsession.out(self.store, p, s)
        await self.tell(p)
        e = pm.expect_words(s["expect"])
        brief = (f"This step of the goal “{p['title']}”: {s['title']}.\n\n{s['brief']}\n\n"
                 + (f"The goal has changed since this was written. Do it this way: {s['changed']}\n" if s["changed"] else "")
                 + (f"It should show: {e}. Report the real number, and say where it comes from. If it can't be known, say so.\n" if e else "")
                 + (f"Looked up on the web for this step:\n<found>\n{study.found_text(looked)}\n</found>\n" if looked else "")
                 + f"What it studied before it started is in missions/{p['flow']}/00-what-is-known.md: read it instead of looking things up again. "
                 + goalmission.SAY_OFF + ((allow.text(self.store, p, self.now()) + "\n") if p["paper"] or allow.listing(self.store, p["id"]) else "") + f"{pm.SAY_WHOLE} {free.brief(self.cfg, self.store, p['flow'])}Anything more goes in missions/{p['flow']}/ in the workspace, the one folder this "
                   "mission may write in; earlier steps are there. Nobody is at the screen. When the step is to order, send, post or switch something, CALL that tool yourself with the exact "
                   "values: Bento keeps that exact call and asks the person, or does it when they allowed it. Asking for it in words does nothing. A question for the person goes in your answer as "
                   "a line starting QUESTION:. Finish everything else and say what is waiting. "
                   f"You have {pm.STEP_SECONDS // 60} minutes for all of it: hand back what is done before then rather than nothing.")
        r = await self._run(p, brief, s["id"])
        now, st = self.now(), r.get("status")
        if pm.step(self.store, s["id"])["state"] == "skipped":         # they stopped it meanwhile: what it had is kept, and it isn't judged
            pm.step_set(self.store, s["id"], result=pm.para(r.get("content") or "", 8000))
            return False
        if st == "parked":
            pm.step_set(self.store, s["id"], state="waiting")
            return False
        said = r.get("content") or ""
        off = goalmission.off_course(said)
        if off:                                                        # it can't change direction; the goal hears that something is wrong
            pm.step_set(self.store, s["id"], off=off)
            pm.note(self.store, p["id"], "result", f"“{s['title']}” says something is off: {off}", now, s["id"])
        if st in OK and said.strip():
            kept = pm.keep_work(self.cfg, p, s, said)
            if kept:
                pm.step_set(self.store, s["id"], file=kept)
            s = pm.came_back(self.store, p, s["id"], True, said, now)
            goalsession.back(self.cfg, self.store, p, s, True, goalhas.made_by(self.cfg, self.store, p, s))
            return True
        s = pm.came_back(self.store, p, s["id"], False, said or r.get("fault") or st or "nothing came back", now)
        goalsession.back(self.cfg, self.store, p, s, False)
        return False

    async def _judge(self, p, s) -> None:
        p = pm.get(self.store, p["id"])
        ids = [b["id"] for b in pm.beliefs(self.store, p["id"])]       # the numbers it answers with
        j = await self._think(p, pm.judge_prompt(self.store, p, s, self.now()), pm.read_judge, f"Judging “{s['title']}”", "judge")
        pm.judge(self.store, p, pm.step(self.store, s["id"]), {**j, "ids": ids}, self.now())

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
