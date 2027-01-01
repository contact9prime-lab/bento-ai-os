"""The person already said yes to this step: their own message, a moment ago, asked for exactly it.

"Every weekday at 8 in the morning, tell me if I need an umbrella" got a card asking whether to run something every
weekday at 8. A yes asked for twice teaches people to press yes. So one schedule, whose kind and time are the ones in
the message that started this turn, is taken as answered. It is the rule a goal's agreed step and a department's own
people already follow (`agreed`, `its_people` in fabric): the gate still decides, says ask, and is answered by what the
person wrote, with a line in the Logs saying so.

It is narrow on purpose, and read from plain code: only `schedule_task`, only the person's own agent on the desktop, only while nothing from outside was read in the turn, never in a chat set to Ask, once a turn, and only when
the kind, the time, the weekday or the number of minutes can be found in their words. Anything else is asked as before.
What the schedule does when it runs passes the gate then, as every scheduled run does."""
from __future__ import annotations

import re

DAYS = ("monday", "tuesday", "wednesday", "thursday", "friday", "saturday", "sunday")
# This computer's own screens, where whoever writes is signed in. A group chat's member and somebody passing a kiosk also
# write to this agent, and a job that runs every day isn't theirs to start: there the card goes to the owner, as before.
DESK = frozenset({"gui", "desktop", "chat", "omni"})
KINDS = {"daily": r"\b(every ?day|each day|daily|every (morning|evening|night|afternoon)|each (morning|evening|night))\b",
         "weekdays": r"\b(every|each|on) (week ?days?|working days?)\b|\bmonday to friday\b|\bmon(day)?\s?[-–]\s?fri(day)?\b"}
_CLOCK = re.compile(r"(?<![\d.,₹$€£])(\d{1,2})(?:[:.](\d{2}))?\s*(am|pm|a\.m\.|p\.m\.|o'?clock|in the (?:morning|afternoon|evening)|at night|hrs)?", re.I)
_PM = re.compile(r"pm|p\.m|afternoon|evening|night", re.I)
_AM = re.compile(r"am|a\.m|morning", re.I)


def times(text: str) -> set[str]:
    """Every time of day the words name, as HH:MM. "8 in the morning" is 08:00; "at 8", with no more said, is both."""
    out = set()
    for m in _CLOCK.finditer(text):
        h, mi, tail = int(m[1]), int(m[2] or 0), m[3] or ""
        before = text[max(0, m.start() - 6):m.start()].lower()
        if h > 23 or mi > 59 or not (tail or m[2] or re.search(r"\b(at|by|@)\s*$", before)):
            continue
        pm, am = bool(_PM.search(tail)), bool(_AM.search(tail)) and not _PM.search(tail)
        if pm and h < 12:
            out.add(f"{h + 12:02d}:{mi:02d}")
        elif am:
            out.add(f"{h % 12:02d}:{mi:02d}")
        else:
            out.add(f"{h:02d}:{mi:02d}")
            if h < 12 and not m[2]:
                out.add(f"{h + 12:02d}:{mi:02d}")
    if re.search(r"\b(at )?noon\b|\bmidday\b", text, re.I):
        out.add("12:00")
    if re.search(r"\bmidnight\b", text, re.I):
        out.add("00:00")
    return out


#: Words that turn a request into its opposite, or make it a question about one.
_NOT = re.compile(r"\b(don'?t|do not|never|stop|cancel|no longer|not|without|isn'?t|instead of|what if|should i)\b", re.I)
#: Somebody else's words inside a message: a quotation, an address line, a pasted block.
_PASTED = re.compile(r"[\"“”«»`>]|(?:^|\s)'[^']{12,}'|^\s*(?:from|to|subject|sent|date|cc)\s*:|\b(?:email|e-mail|mail|message|letter|article|page|text|note)\s*:", re.I | re.M)
#: A job that sends, posts, buys or removes has to have been asked for in those words.
_OUT = re.compile(r"\b(post|publish|upload|forward|email|e-mail|tweet|share|submit|buy|sell|order|pay|transfer|delete|remove|install|run|execute)\b", re.I)
_PLACE = re.compile(r"https?://\S+|\b[\w.+-]+@[\w-]+\.[\w.]+|\b(?:[a-z0-9-]+\.)+[a-z]{2,}\b(?:/\S*)?|(?:^|\s)[~/][\w./-]{2,}", re.I)
_STOP = {"every", "each", "daily", "morning", "evening", "night", "afternoon", "remind", "about", "with", "that", "this", "then", "them", "they", "your", "have",
         "user", "person", "please", "today", "what", "when", "will", "from", "into", "weekday", "weekdays", "check", "tell", "send", "message", "short"}


def theirs(said) -> bool:
    """One short request in their own words. A pasted mail says "every day at 9:30" too, and it isn't asking for anything."""
    s = str(said or "").strip()
    return 0 < len(s) <= 400 and "\n" not in s and not _NOT.search(s) and not _PASTED.search(s)


def same_job(said: str, args: dict) -> bool:
    """Does the job itself come from the message, and not only its time? Every address in it has to be in their words, and so
    does anything that sends, buys or removes. At least one word of what it is about has to be theirs."""
    job = f"{args.get('remind') or ''} {args.get('prompt') or ''}".lower()
    if not job.strip():
        return True
    if any(m.group().strip().rstrip(".,)") not in said for m in _PLACE.finditer(job)):
        return False
    if any(m.group(1).lower() not in said for m in _OUT.finditer(job)):
        return False
    mine = {w[:5] for w in re.findall(r"[^\W\d_]{4,}", said) if w not in _STOP}
    return not mine or any(w[:5] in mine for w in re.findall(r"[^\W\d_]{4,}", job) if w not in _STOP)


def schedule(said: str, args: dict) -> bool:
    """Does the message ask for this very schedule?"""
    t = " ".join(str(said or "").split()).lower()
    kind = str(args.get("schedule_type") or "")
    if not t or args.get("app") or not theirs(said) or not same_job(t, args):
        return False
    if kind in ("daily", "weekdays", "weekly"):
        at = str(args.get("at_time") or "").strip()
        if len(at) == 4:
            at = "0" + at
        if at not in times(t):
            return False
        if kind == "weekly":
            try:
                d = int(args.get("weekday"))
            except (TypeError, ValueError):
                return False
            return 0 <= d < 7 and bool(re.search(rf"\b(every|each|on) {DAYS[d]}s?\b|\bweekly on {DAYS[d]}s?\b", t))
        return bool(re.search(KINDS[kind], t))
    if kind == "interval":
        try:
            n = int(args.get("interval_minutes") or 0)
        except (TypeError, ValueError):
            return False
        if n < 5:
            return False                         # a job every minute or two is worth a second look
        m = re.search(r"\bevery (?:(\d{1,3}) )?(minutes?|mins?|hours?|hrs?)\b", t)
        return bool(m) and n == int(m[1] or 1) * (60 if m[2].startswith("h") else 1)
    return False


def yes(agent, name: str, args: dict, dec, must_person) -> bool:
    """Whether this ask is answered by the message that started the turn. `agent` is the one asking (agent.Agent)."""
    from .policy import MAIN, chat_mode
    if name != "schedule_task" or must_person or dec.rule != "default" or agent.taint or agent.flow or getattr(agent, "_said_used", False):
        return False
    if agent.principal is not MAIN or agent.surface not in DESK or not agent.conversation_id:
        return False
    if chat_mode(agent.cfg, agent.toolbox.store, agent.conversation_id)[0] == "ask":
        return False
    said = agent._task_text
    if not isinstance(said, str) or not schedule(said, args):
        return False
    agent._said_used = True
    return True
