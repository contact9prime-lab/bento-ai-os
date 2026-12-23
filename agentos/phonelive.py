"""What a phone sees while its turn is still working.

Reported as "when it is running a chat with Telegram or WhatsApp and it sends the message to the
department and sub department, it is not showing those interim steps in the channels". A phone
turn's events all went to the desktop (the Office walked the hand-over, Chat's card followed the
desk's run) while the phone got "typing…" and, minutes later, the answer. The hand-over to a
department, who its desk gave each piece to, a boss sending it back: none of it reached the
chat that asked.

One tap per phone turn, fed by the server's broadcast (`observe`, beside playground's), so it
sees exactly what the screens see and nothing a screen does not: the lead's own steps and
hand-overs (events carrying the conversation), and every run the turn started, found the way
Chat's department card finds them: a `flow_start` naming this conversation, then any run whose
`parent_run` is one of ours. Lines are words, never the work: a step's tool, who handed what to
whom, a sign-off, the finish. The answer itself still arrives as the reply.

A bridge shows the lines its own way (`pump`): Telegram edits one message in place, WhatsApp
sends short batches, because a WhatsApp message cannot be edited and each one is a buzz.

GUI: the desktop already draws all of this (the Office, Chat's live rows). TUI: the terminal chat
streams the same events over the socket. SUI: nothing here touches a window.
"""
from __future__ import annotations

import asyncio
import time

KEEP = 60                 # lines a tap keeps; a phone shows the last SHOW of them
SHOW = 14
TASK_CHARS = 90

# the lead's tools that hand work on, in the words a phone shows
HANDS = {"department_task": "▦ To {department}", "delegate": "↳ To @{subagent}",
         "huddle": "◎ Huddle", "run_flow": "▶ Mission {name}", "ask_agent": "↳ Asks @{agent}",
         "pool_task": "↳ To the community"}
QUIET = {"goal_status", "recall", "remember", "kg_query", "kg_add", "brief_item", "finish", "read_app_data",
         "think", "memory_text"}

_TAPS: dict[str, list["Tap"]] = {}


class Tap:
    def __init__(self, cid: str):
        self.cid = cid
        self.runs: dict[str, str] = {}      # run id -> who works it (a desk, a person)
        self.lines: list[str] = []
        self.now = ""                       # what the lead is doing between steps, in words
        self.changed = asyncio.Event()
        self.n = 0                          # lines ever added, so a sender knows what is new

    def add(self, line: str) -> None:
        line = " ".join(str(line or "").split())
        if not line or (self.lines and self.lines[-1] == line):
            return
        self.lines.append(line[:300])
        del self.lines[:-KEEP]
        self.n += 1
        self.changed.set()


def listen(cid: str) -> Tap:
    tap = Tap(cid)
    if cid:
        _TAPS.setdefault(cid, []).append(tap)
    return tap


def close(tap: Tap) -> None:
    taps = _TAPS.get(tap.cid) or []
    if tap in taps:
        taps.remove(tap)
    if not taps:
        _TAPS.pop(tap.cid, None)


def _cut(text, n: int = TASK_CHARS) -> str:
    t = " ".join(str(text or "").split())
    if len(t) <= n:
        return t
    t = t[:n].rsplit(" ", 1)[0]
    return t.rstrip(",.;:") + "…"


def _hand(name: str, args: dict) -> str:
    args = args if isinstance(args, dict) else {}
    head = HANDS[name]
    try:
        head = head.format(**{k: str(v) for k, v in args.items()}) if "{" in head else head
    except (KeyError, IndexError):
        head = head.split(" {")[0]
    what = args.get("task") or args.get("topic") or args.get("question") or args.get("input") or ""
    return head + (f": {_cut(what)}" if what else "")


#: What the lead is doing when it is not on a step. Shown under a quiet turn's timer, so a
#: wait of minutes says whether it is thinking, writing, or waiting on the provider.
def _lead_now(event: dict) -> str | None:
    t = event.get("type")
    if t == "thinking_delta":
        return "Thinking it through"
    if t == "text_delta":
        return "Writing the answer"
    if t == "status" and event.get("message"):
        return _cut(event.get("message"), 110)
    if t == "steer":
        return "Read your new message"
    if t in ("tool_start", "tool_end"):
        return ""
    return None


def _lead_line(event: dict) -> str:
    """A line for an event of the turn itself (it carries the conversation)."""
    t = event.get("type")
    if t == "tool_start":
        name = str(event.get("name") or "")
        if name.startswith("mcp__bento__"):
            return ""                       # the CLI's copy of a step the gate already sent
        if name in HANDS:
            return _hand(name, event.get("args") or {})
        if name in QUIET:
            return ""
        detail = _cut(event.get("detail") or "", 60)
        return f"• {name}" + (f" · {detail}" if detail else "")
    if t == "tool_end" and event.get("ok") is False:
        return f"✗ {event.get('name') or 'a step'} didn't go through"
    if t == "agent_msg" and event.get("phase") == "ask":
        return f"↳ @{event.get('from')} asks @{event.get('to')}: {_cut(event.get('text'))}"
    if t == "agent_msg" and event.get("phase") == "reply":
        return f"✓ @{event.get('from')} answered @{event.get('to')}"
    return ""


def _run_line(tap: Tap, rid: str, ev: str, e: dict) -> str:
    """A line for an event of a run this turn started."""
    who = tap.runs.get(rid) or ""
    if ev == "flow_start":
        dept, head = e.get("department") or "", e.get("head") or ""
        if dept:
            return f"▦ {dept} desk took it" + (f", head @{head}" if head else "")
        return f"▶ Mission {e.get('flow') or ''} started"
    if ev == "node_add":
        return f"  ↳ @{e.get('agent')}: {_cut(e.get('task'))}"
    if ev == "node_status":
        st = e.get("status") or ""
        if st == "parked":
            return "  ⏸ waiting for your answer"
        if st == "ok":
            return ""                       # the person's own finished line says it
        return f"  ✗ a hand-over ended {st}" + (f": {_cut(e.get('fault'), 80)}" if e.get("fault") else "")
    if ev == "status":
        st, ref = e.get("status") or "", e.get("ref") or who
        if e.get("kind") in ("review", "audit"):
            return ""
        if st == "running":
            return ""                       # node_add already said who got it
        if st == "ok":
            n = e.get("steps") or 0
            return f"    ✓ @{ref} finished" + (f" ({n} step{'' if n == 1 else 's'})" if n else "")
        if st in ("error", "timeout", "denied"):
            return f"    ✗ @{ref} {st}" + (f": {_cut(e.get('fault'), 80)}" if e.get("fault") else "")
        return ""
    if ev == "step" and e.get("status") == "start":
        tool = str(e.get("tool") or "")
        if tool in QUIET or tool == "delegate" or who.endswith(" desk"):   # the desk's own hand-overs are node_add
            return ""
        detail = _cut(e.get("detail") or "", 50)
        return f"    • @{who} {tool}" + (f" · {detail}" if detail else "")
    if ev == "review":
        if e.get("phase") == "start":
            return f"  ◇ @{e.get('reviewer')} is checking it"
        ans = str(e.get("answer") or "").upper()
        word = {"APPROVE": "signed it off", "SEND BACK": "sent it back", "ESCALATE": "passed it up"}.get(
            ans, "couldn't check it")
        why = _cut(" ".join(e.get("notes") or []) or e.get("why") or "", 80)
        return f"  ◆ @{e.get('reviewer')} {word}" + (f": {why}" if why and ans != "APPROVE" else "")
    if ev == "audit" and e.get("phase") == "done":
        word = {"pass": "passed it", "concerns": "has concerns", "fail": "failed it"}.get(
            str(e.get("verdict") or "").lower(), "couldn't check it")
        return f"  ⚑ The auditor {word}" + (f": {_cut(e.get('line'), 80)}"
                                             if e.get("line") and word != "passed it" else "")
    if ev == "flow_end":
        st = e.get("status") or ""
        name = who or e.get("flow") or "the desk"
        return f"▦ {name} {'finished' if st == 'ok' else st}"
    if ev == "fault":
        return f"  ✗ {_cut(e.get('message'), 100)}"
    return ""


def observe(event: dict) -> None:
    """Called by the server's broadcast with every event. Returns at once with no tap open."""
    if not _TAPS or not isinstance(event, dict):
        return
    if event.get("type") == "fabric_event":
        rid, ev = str(event.get("run_id") or ""), str(event.get("event") or "")
        if ev == "heartbeat" or not rid:
            return
        for taps in list(_TAPS.values()):
            for tap in taps:
                if rid not in tap.runs:
                    parent = str(event.get("parent_run") or "")
                    mine = ((ev == "flow_start" and event.get("conversation_id") == tap.cid)
                            or (ev == "status" and event.get("status") == "running"
                                and (parent in tap.runs
                                     or (not parent and event.get("conversation_id") == tap.cid))))
                    if not mine:
                        continue
                    tap.runs[rid] = (f"{event.get('department')} desk" if event.get("department")
                                     else str(event.get("ref") or event.get("flow") or ""))
                tap.add(_run_line(tap, rid, ev, event))
        return
    for tap in _TAPS.get(str(event.get("conversation_id") or ""), ()):
        now = _lead_now(event)
        if now is not None:
            tap.now = now
        tap.add(_lead_line(event))


class Live:
    """One turn's steps on one phone chat. `edit` given (Telegram): one message, sent by
    `send(text)` (which returns its id) and then edited in place. No `edit` (WhatsApp): the
    new lines go as a short message every `every` seconds, at most `cap` of them a turn.

    Nothing is sent for a turn that ends within `first` seconds: a quick answer needs no
    running commentary, and the reply follows at once.

    A turn that goes quiet is still shown. Reported as "in Telegram it takes a long time to
    come up with answers without getting to know what's happening": a turn with no steps (a
    long think, a provider's rate limit, a hand-over that runs for minutes) sent nothing at
    all. Past `QUIET_AFTER` seconds the Telegram message carries a timer and what the lead is
    doing (`Tap.now`), refreshed every `BEAT` seconds; WhatsApp, which can't edit, gets one
    "still working" line."""

    BEAT = 15.0
    QUIET_AFTER = 20.0

    def __init__(self, tap: Tap, send, edit=None, every: float = 2.5, first: float = 3.0,
                 cap: int = 8):
        self.tap, self._send, self._edit = tap, send, edit
        self.every, self.first, self.cap = every, first, cap
        self.mid = None             # the edited message (edit mode)
        self.sent_n = 0             # lines already sent (batch mode)
        self.msgs = 0
        self.t0 = time.monotonic()
        # Set by end() before it cancels. On Python 3.10 `asyncio.wait_for` can swallow a
        # cancellation that lands as the event it waits on is set (fixed in 3.12), and the
        # loop below then ran on and end() waited for it for ever: the 3.10 CI job sat six
        # hours in test_phone_steps. The flag ends the loop on its next pass whatever happened
        # to the cancel.
        self._stopping = False
        self.task = asyncio.create_task(self._run())

    def took(self) -> float:
        return time.monotonic() - self.t0

    async def _show(self, done: bool = False, beat: bool = False) -> None:
        lines, n = list(self.tap.lines), self.tap.n
        if not lines and not beat and not (done and self.mid is not None):
            return
        if self._edit is not None:
            text = text_of(lines, done, took=self.took(), now=self.tap.now)
            if self.mid is None:
                self.mid = await self._send(text)
            else:
                await self._edit(self.mid, text)
            return
        if beat:
            if not self.msgs:          # once a turn, and only when nothing was said yet
                self.msgs += 1
                await self._send(f"⏳ Still working on it ({_clock(self.took())})"
                                 + (f": {self.tap.now.lower()}." if self.tap.now else "."))
            return
        new = lines[-min(n - self.sent_n, len(lines)):] if n > self.sent_n else []
        if not new or self.msgs > self.cap:
            return
        self.sent_n = n
        self.msgs += 1
        if self.msgs > self.cap:
            await self._send("⚙ …more steps are going on; the answer comes when they're done.")
            return
        await self._send(("⚙ " if self.msgs == 1 else "") + "\n".join(new[-SHOW:]))

    async def _run(self) -> None:
        while not self._stopping:
            beat = False
            try:
                await asyncio.wait_for(self.tap.changed.wait(), self.BEAT)
            except asyncio.TimeoutError:
                # nothing new: past QUIET_AFTER the phone still hears the turn is alive
                if self.took() < self.QUIET_AFTER:
                    continue
                beat = True
            if self._stopping:
                return
            wait = self.first - (time.monotonic() - self.t0)
            if wait > 0:
                await asyncio.sleep(wait)
            self.tap.changed.clear()
            t = time.monotonic()
            try:
                await self._show(beat=beat)
            except asyncio.CancelledError:
                raise
            except Exception:
                pass                # a refused edit (unchanged text, a rate limit) waits for the next
            await asyncio.sleep(max(0.0, self.every - (time.monotonic() - t)))

    async def end(self) -> None:
        """The turn is over: stop, and finish what is on the phone if anything was shown."""
        if self.task.done() and self.tap.cid not in _TAPS:
            return                  # ended already (the bridge's `finally` calls it again)
        self._stopping = True
        self.tap.changed.set()      # wakes the loop if the cancel below is swallowed
        self.task.cancel()
        try:
            await self.task
        except BaseException:
            pass
        try:
            if self.mid is not None or self.msgs:
                await self._show(done=True)
        except Exception:
            pass
        close(self.tap)


def _clock(seconds: float) -> str:
    s = int(max(0, seconds))
    return f"{s // 60}m {s % 60:02d}s" if s >= 60 else f"{s}s"


def text_of(lines: list[str], done: bool = False, took: float = 0.0, now: str = "") -> str:
    """The live message: a header and the last SHOW lines. A turn that has run past
    `Live.QUIET_AFTER` shows how long it has been working and what the lead is doing."""
    shown = lines[-SHOW:]
    more = f" (last {SHOW} of {len(lines)})" if len(lines) > SHOW else ""
    timer = took >= Live.QUIET_AFTER
    if done:
        if not lines:
            return f"✓ Worked on it for {_clock(took)}"
        return "✓ Steps" + more + "\n" + "\n".join(shown)
    if not lines:
        return f"⏳ Working on it · {_clock(took)}" + (f"\n{now}…" if now else "")
    head = "⚙ Steps so far" + more + (f" · {_clock(took)}" if timer else "")
    tail = f"\n… {now}" if timer and now else ""
    return head + "\n" + "\n".join(shown) + tail


#: Claude Code reads a new message between steps. Inside one (a hand-over to a department
#: can run for many minutes) it waits for the step to end, and the phone says so.
_STEP_WORDS = {"department_task": "a hand-over to a department", "delegate": "a hand-over",
               "huddle": "a huddle", "run_flow": "a mission", "ask_agent": "a question to a colleague",
               "WebSearch": "a web search", "WebFetch": "reading a page", "Bash": "a command"}


def steer_words(run) -> str:
    """What the phone is told when its message goes to the turn that is working."""
    step = run.mid_step() if hasattr(run, "mid_step") else ""
    if not step:
        return "↪ Got it. I'm adding this to what I'm working on."
    name = step.split(" · ")[0].removeprefix("mcp__bento__")
    what = _STEP_WORDS.get(name) or f"a step ({name})"
    return (f"↪ Got it. I'm in the middle of {what}, so I'll read this as soon as that's done. "
            "If the turn ends first, it gets its own answer.")


async def keep_typing(send, every: float = 4.5) -> None:
    """Say "typing…" until cancelled: Telegram shows it for five seconds at a time."""
    while True:
        try:
            await send()
        except asyncio.CancelledError:
            raise
        except Exception:
            pass
        await asyncio.sleep(every)


def on(cfg: dict, channel: str) -> bool:
    """Steps on the phone are on unless the person switched them off for that channel."""
    return (cfg.get(channel) or {}).get("live_steps", True) is not False
