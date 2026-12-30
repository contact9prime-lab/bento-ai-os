"""Who does this? Worked out from the team, said to the lead, checked after, and learned.

Reported as "when I am giving work to the agent it is actually hands off sometimes and sometimes
not … with permissions, ethics and everything in place it still has to lead to hand over and
evolve and build those connections better internally". Read from the code: who does the work
was a page of rules in the lead's prompt (`company.route_note`), weighed again by the model on
every turn with nothing about the request in front of it; nothing checked afterwards whether a
department's work had been kept; nothing remembered which hand-overs went well. So the same
request could go either way, and the team never got better at being used.

This module makes the decision a computed fact, in four parts, all plain code (no model):

- **Read the request against the team** (`decide`). Every department and every specialist outside
  one has a vocabulary (its name, job, titles, personas, skills, and the catalogue's words for its
  kind of department) and abilities (from its people's tools: code, web, mail, calendar, images,
  files, git). The request's content words are scored against each, plus what was learned. The
  answer is `talk` (a greeting, a quick fact, a question about the team: the lead's own), `work`
  with an owner and the words that matched, or `work` with nobody fitting. A request that says
  "yourself" is the lead's, whatever it is about. Same words in, same answer out, and it says why.
- **Say it to the lead first** (`line`), at the top of both the built-in prompt and a forwarded
  lead's context, before the general rules: measured on the owner's machine, the rule that is
  read first is the one followed.
- **Firm, by default** (`handoff_mode`, the company's `handoff`): when the owner is clear, the
  lead's own work tools are switched off for that turn (a shell, writing files, the web), and it
  keeps the tools to look and to hand over. A hand-over is still decided by the gate like any
  other (`agent.invoke` on the desk, the matrix), and ethics read it as before: this only takes
  reach away from the lead, never gives anybody more. "Advise" says the decision and leaves the
  tools; "off" says nothing.
- **Recorded and learned** (`Watch`, `settle`, the `handoffs` and `routes` tables). Each lead
  turn's tools are seen as they happen (the server's broadcast is the one place both brains'
  tool events pass). At the end the turn is filed: what was decided, what the lead did (handed to
  whom, kept, built a specialist, answered), and whether the hand-over came back. A hand-over
  that worked teaches its content words to whoever did the work (`learn`), so the next request
  like it goes there with more certainty, including when the lead chose somebody other than the
  first guess. Nothing learned ever grants anything: it only changes what is said and which
  tools the lead keeps.

Kept free of HTTP and asyncio, like jobs.py, so `bento company route` answers with the server down.
"""

from __future__ import annotations

import json
import re
import threading
import time

#: The lead's own work tools, switched off in firm mode when a department owns the request.
#: Looking (reading a file the person named) and handing over stay.
OWN_WORK_CLI = frozenset({"Bash", "Write", "Edit", "MultiEdit", "NotebookEdit", "WebSearch", "WebFetch"})
LOOK_CLI = ("Read", "Glob", "Grep")
OWN_WORK = frozenset({"run_command", "run_python", "run_script", "write_file", "fetch_url", "browser_open",
                      "browser_read", "browser_click", "browser_type", "generate_image", "generate_video",
                      "save_report", "llm_generate"})
HAND = frozenset({"department_task", "delegate", "huddle"})
BUILD = frozenset({"create_subagent", "create_flow", "request_capability", "find_tools",
                   "install_mcp_server", "install_skill", "add_mcp_server"})
MODES = ("firm", "advise", "off")

#: What a tool lets its holder do, in the words a request uses for it.
ABILITY_TOOLS = {
    "code": {"run_python", "run_command", "run_tests"},
    "web": {"fetch_url", "search_docs", "browser_open"},
    "mail": {"mail_search", "mail_read"},
    "calendar": {"calendar_events"},
    "images": {"generate_image", "save_asset"},
    "git": {"git_status", "git_log", "git_diff"},
}
NEEDS = {
    "code": ("script", "python", "code", "run", "backtest", "compute", "calculate", "csv", "notebook",
             "program", "function", "bug", "debug", "test", "tests"),
    "web": ("research", "latest", "news", "online", "website", "web", "internet", "search",
            "competitor", "competitors", "market", "trends"),
    "mail": ("email", "emails", "inbox", "mail"),
    "calendar": ("calendar", "meeting", "meetings", "schedule"),
    "images": ("image", "images", "picture", "logo", "poster", "photo", "illustration"),
    "git": ("commit", "commits", "repo", "repository", "branch", "diff"),
}
#: Words that make a request work rather than a chat.
WORK_VERBS = frozenset("""write draft build make create research compare analyse analyze plan review run fix
summarise summarize find prepare design check monitor watch report calculate compute set setup
translate rewrite edit improve test debug list collect gather organise organize outline propose
estimate forecast audit investigate study evaluate assess track schedule post publish send reply
answer respond generate produce update refactor implement deploy scrape map model""".split())
TALK = re.compile(r"^\s*(hi|hello|hey|thanks|thank you|good (morning|afternoon|evening|night)|"
                  r"how are you|how's it going|how is your day|ok|okay|cool|great|nice)\b", re.I)
ABOUT_TEAM = re.compile(r"\b(who is|who's|who are) (on|in) (my|the|our) (team|company)\b|"
                        r"\bwhat can (each|the|my) (department|team|agent)s? do\b", re.I)
SELF = re.compile(r"\b(do it|answer it|handle it|write it|this one)? ?(yourself|your self)\b|"
                  r"\bdon'?t (hand|delegate|pass) (it|this)\b|\bno need to (hand|delegate)\b", re.I)
MATH = re.compile(r"^[\s\w?]*\b\d[\d.,]*\s*(\*|x|times|plus|minus|divided by|/|\+|-)\s*\d", re.I)
STOP = frozenset("""the and for with that this from into your our you are was were will would could should
about what when where which who whom how why can may might must have has had not but all any some
each every more most other such only own same than too very just also them they their there here
its it's i'm we're let's please need want like make sure get got give one two three week weeks day
days month months year years new our ours mine yes now then today tomorrow tonight thing things us me
my his her him she he it is be been being do does did done to of in on at by an a as or if so up out
off over under again once ok okay""".split())
CONFIDENT = 3.0           # a top score at least this, and
LEAD_BY = 1.5             # this many times the next one, is "clear"
#: Words too ordinary to teach anybody anything about whose work a request is.
GENERIC = frozenset("""tell show give take put keep let know think look see say ask told shown short long
quick quickly next last first second third good bad best better great big small little lot lots many much
few new old same different wrote write written how why way thing time times part kind sort bit twice once
again also still yet just even really very maybe sure help need want like used use using work job task
please thank thanks something anything everything someone anyone people person""".split())
#: Words that stand in somebody's description by chance and say nothing about whose work a request is. Measured with a
#: company open: "next Saturday" was the Brand department's, "keep that in mind" Customer experience's, "the shopping
#: list" Growth's, and each took the lead's own tools away for a job about somebody's home.
EVERYDAY = frozenset("""next keep list track order set clear plain line page name note open call point place start end
turn left right side half whole part full fast slow real right sort kind home house kitchen room door person friend
play watch hear read learn stay leave meet move hold bring send came went made gave""".split())
#: Somebody's own life. With a company open it is still theirs, and their agent's to do.
PERSONAL = re.compile(
    r"\bmy (own |little |old |new |rented |elder |older |younger |\w+ year old )?(daughter|son|child|children|kids?|baby|wife|husband|fianc[eé]e?|girlfriend|boyfriend|mother|father|"
    r"mom|mum|mama|dad|papa|parents?|in-laws|brother|sister|family|grand\w+|friends?|dog|cat|pet|flat|apartment|house|home|room|landlord|landlady|neighbou?rs?|"
    r"doctor|dentist|health|diet|weight|sleep|knee|back pain|birthday|wedding|anniversary|interview|resume|cv|downloads|bike|exam|homework|holiday|salary|savings|money)\b|"
    r"\bi(?:'m| am) (a )?(vegetarian|vegan|allergic|diabetic|pregnant|turning \d+|moving (house|flat|home))\b|"
    r"\bi have an? (interview|exam|doctor|dentist|date|flight)\b|\bi spent\b|"
    r"\b(what|which|where) should i (cook|eat|wear|read|watch|gift)\b|\bwhat did i ask you\b", re.I)
#: Something read back, or one pick, for the person at the keyboard: a hand-over takes longer than the answer.
QUICK = re.compile(r"\bwhat(?:'s| is) going on\b|\bwhat do i (have|need) to do\b|\btl;?dr\b|\bjust tell me\b|"
                   r"\bwhich (\w+ ){1,4}should i (buy|get|pick|choose)\b", re.I)
LEARN_STEP = 1.0
LEARN_MAX = 6.0
WORDS_MAX = 12            # content words of a request that are learned from


def _stem1(w: str) -> str:
    for suf, keep in (("ies", "y"), ("ing", ""), ("ed", ""), ("es", ""), ("s", "")):
        if len(w) > len(suf) + 2 and w.endswith(suf) and not w.endswith("ss"):
            return w[: -len(suf)] + keep
    return w


def _stem(w: str) -> str:
    """A word's stem: "listings", "listing" and "list" meet, and "databases" stays "databas"."""
    w = _stem1(w.lower().strip("'’"))
    return _stem1(w) if w.endswith(("ing", "ed")) else w


def shown(text: str, stems: list[str]) -> list[str]:
    """The person's own words for these stems, for saying why ("progress", not "progres")."""
    seen = {}
    for w in re.findall(r"[A-Za-z][A-Za-z'’-]{2,}", str(text or "")):
        seen.setdefault(_stem(w.lower()), w.lower())
    return [seen.get(s, s) for s in stems]


def words(text: str) -> list[str]:
    """The content words of some text, stemmed, in order, each once."""
    out, seen = [], set()
    for w in re.findall(r"[A-Za-z][A-Za-z'’-]{2,}", str(text or "")):
        lw = re.sub(r"['’](s|re|ll|ve|d|t|m)?$", "", w.lower())
        if len(lw) < 3:
            continue
        if lw in STOP:
            continue
        s = _stem(lw)
        if s and s not in seen and s not in STOP:
            seen.add(s)
            out.append(s)
    return out


def handoff_mode(cfg: dict) -> str:
    """How firmly the lead hands work over, for the open company (firm unless set)."""
    m = str(((cfg or {}).get("company") or {}).get("handoff") or "firm").lower()
    return m if m in MODES else "firm"


# ---------------------------------------------------------------------------
# The team, as vocabularies and abilities
# ---------------------------------------------------------------------------

def _put(vocab: dict, w: str, weight: float) -> None:
    """A word into a vocabulary at this weight; a generic work verb never weighs more than
    half a point, because every persona writes, drafts and reviews something."""
    if w in WORK_VERBS:
        weight = min(weight, 0.5)
    vocab[w] = max(vocab.get(w, 0.0), weight)


def _abilities(tools: set) -> set:
    return {a for a, ts in ABILITY_TOOLS.items() if tools & ts}


def team(cfg: dict, store) -> list[dict]:
    """Every department of the open company with people in it, and every specialist outside
    one, as what they are called, what they do (weighted words) and what they can do."""
    from . import company as companymod
    out = []
    try:
        depts = [d for d in companymod.departments(cfg, store) if d["members"]]
    except Exception:                                                # noqa: BLE001
        depts = []
    in_dept = set()
    cat = {v["label"].lower(): v for v in companymod.DEPARTMENTS.values()}
    skills = {}
    try:
        skills = {s["name"].lower(): s for s in store.list_skills()}
    except Exception:                                                # noqa: BLE001
        pass

    def person_words(names) -> tuple[dict, set]:
        vocab, tools = {}, set()
        for m in names:
            s = store.get_subagent(m) or {}
            for w in words(m.replace("-", " ")):
                _put(vocab, w, 2.0)
            for w in words(s.get("soul") or "")[:80]:
                _put(vocab, w, 1.0)
            tl = s.get("tools") or []
            if isinstance(tl, str):
                try:
                    tl = json.loads(tl)
                except ValueError:
                    tl = []
            tools |= set(tl)
            sk = s.get("skills") or []
            if isinstance(sk, str):
                try:
                    sk = json.loads(sk)
                except ValueError:
                    sk = []
            for name in sk:
                row = skills.get(str(name).lower()) or {}
                for w in words(f"{name} {row.get('description') or ''}"):
                    _put(vocab, w, 1.5)
        return vocab, tools

    try:
        away = companymod.not_on_the_list(cfg, store)
    except Exception:                                                # noqa: BLE001
        away = set()
    for d in depts:
        vocab, tools = person_words(d["members"])
        for w in words(d["name"]):
            _put(vocab, w, 4.0)
        for w in words(d.get("about") or ""):
            _put(vocab, w, 2.5)
        for t in (d.get("titles") or {}).values():
            for w in words(t):
                _put(vocab, w, 2.5)
        # the catalogue's words for this kind of department, found by its label or by one of
        # its words ("Engineering" is the catalogue's Tech, "Customer care" its Support)
        nm = d["name"].lower()
        tpl = cat.get(nm) or next((v for v in companymod.DEPARTMENTS.values()
                                   if any(w in (v.get("words") or ()) for w in nm.split())), None)
        if tpl:
            for w in tpl.get("words") or ():
                for s in words(w):
                    _put(vocab, s, 2.0)
        in_dept |= {m.lower() for m in d["members"]}
        out.append({"type": "department", "name": d["name"], "head": d.get("lead") or d["members"][0],
                    "members": list(d["members"]), "vocab": vocab, "abilities": sorted(_abilities(tools))})
    try:
        subs = [s for s in store.list_subagents() if s.get("enabled") is not False]
    except Exception:                                                # noqa: BLE001
        subs = []
    for s in subs:
        n = s["name"]
        if n.lower() in in_dept or n.lower() in away or n.lower() == companymod.AUDITOR:
            continue
        vocab, tools = person_words([n])
        for w in words(n.replace("-", " ")):
            _put(vocab, w, 3.5)
        out.append({"type": "specialist", "name": n, "head": n, "members": [n], "vocab": vocab,
                    "abilities": sorted(_abilities(tools))})
    return out


# ---------------------------------------------------------------------------
# The decision
# ---------------------------------------------------------------------------

def kind_of(text: str, best: float = 0.0) -> str:
    """'talk' for a greeting, thanks, sums, a question about the team, or something very short
    that matches nobody's job; 'work' otherwise. `best` is the top team score for the request:
    "Which leads have waited longest?" has no verb in it and is still Sales's work."""
    t = " ".join(str(text or "").split())
    if not t:
        return "talk"
    if ABOUT_TEAM.search(t) or MATH.search(t):
        return "talk"
    ws = [w.lower() for w in re.findall(r"[A-Za-z']+", t)]
    verbs = [w for w in ws if w in WORK_VERBS or _stem(w) in WORK_VERBS]
    if TALK.match(t) and len(ws) <= 8 and not verbs:
        return "talk"
    if verbs or best >= 2.0:
        return "work"
    return "work" if len(ws) > 6 else "talk"


STANDING = re.compile(r"\b(every (day|weekday|week|month|morning|evening|night|monday|tuesday|wednesday|thursday|"
                      r"friday|saturday|sunday|hour|\d+ (minutes?|hours?|days?|weeks?))|from now on|each (day|weekday|week|month|morning)|on a schedule|"
                      r"(daily|weekly|monthly) (at|on|basis)|run (it )?(daily|weekly|monthly)|"
                      r"keep (an eye|watching|track)|regularly)\b", re.I)
TOOLING = re.compile(r"\b(find|get|install|connect|add|set up|setup)\b.{0,60}\b(tool|tools|connector|"
                     r"integration|plugin|mcp|skill|app|server)\b|\b(tool|connector|integration|plugin|mcp|"
                     r"skill)\b.{0,40}\b(that|which|to|for)\b", re.I)
#: Something to know about them, said for good: a memory, and nothing to run.
KEEP_IN_MIND = re.compile(r"\b(keep (that|this|it) in mind|remember (that|this|i|we|my|our)|bear (that|this) in mind|don't forget (that|i|my))\b", re.I)


#: An app or a reel is read by making.thing, the one reading of it. A small app is one file and one maker: walked with real
#: Claude Code, "make me a small app that lists the orders" was the Site department's by its words, so it became a hand-over to
#: three people: 323 seconds and 14 approval cards for one page the lead builds itself.
#: Work the lead makes itself, whoever's words it matches: only it has the tool that puts the thing where the person looks for it.
MAKES = ("app", "reel")
_ADDRESS = r"\b(?:ask|have|get|let|tell|give (?:it|this) to|hand (?:it|this) to|through|by|with)\s+(?:the\s+|our\s+|my\s+)?{n}\b|@{n}\b|\b{n}(?:'s)?\s+(?:team|department|desk|people|should|can|could|to)\b"


def shape_of(text: str) -> str:
    """'standing' work that repeats, 'tooling' (getting a tool, a skill or a connector), 'goal'
    (something they want to reach over time, goals.py), 'app' and 'reel' (making.py), or ''."""
    t = str(text or "")
    from . import goals, pursuit
    if goals.looks_like_goal(t) or pursuit.wants_it(t):
        return "goal"
    from . import making
    thing = making.thing(t)
    if thing == "app" or thing and not STANDING.search(t):
        return thing
    if TOOLING.search(t):
        return "tooling"
    if STANDING.search(t) and not KEEP_IN_MIND.search(t):
        return "standing"
    return ""


def needs(text: str) -> list[str]:
    ws = set(words(text)) | {w.lower() for w in re.findall(r"[A-Za-z]+", str(text or ""))}
    return [a for a, ks in NEEDS.items() if ws & set(ks)]


def _learned(store, ws: list[str]) -> dict:
    """owner -> {word: weight} for these words."""
    if not ws:
        return {}
    try:
        ensure(store)
        q = ",".join("?" * len(ws))
        rows = store.db.execute(f"SELECT word, owner, weight FROM routes WHERE word IN ({q})", ws).fetchall()
    except Exception:                                                # noqa: BLE001
        return {}
    out: dict = {}
    for r in rows:
        out.setdefault(r["owner"].lower(), {})[r["word"]] = float(r["weight"])
    return out


def decide(cfg: dict, store, text: str) -> dict:
    """Who should do this request, and why. See the module's docstring."""
    t = str(text or "")
    mode = handoff_mode(cfg)
    base = {"kind": kind_of(t), "mode": mode, "owner": None, "others": [], "why": [], "needs": [],
            "gap": None, "confident": False, "self": False, "team": 0, "shape": "", "solo": False, "mine": ""}
    if SELF.search(t):
        base["self"] = True
        return base
    cands = team(cfg, store)
    base["team"] = len(cands)
    base["company"] = str(((cfg or {}).get("company") or {}).get("name") or "")
    if not cands or solo(cfg, store, cands):
        base["solo"] = True
        base["shape"] = shape_of(t)
        if base["shape"] in MAKES:
            base["kind"] = "work"             # "app bana do", "reel on monsoon": three words, and work
        elif base["kind"] != "work":
            base["shape"] = ""
        base["needs"] = needs(t)
        return base
    ws = words(t)
    want = needs(t)
    learned = _learned(store, ws)
    holders = {a: sum(1 for c in cands if a in c["abilities"]) for a in want}
    # a word most of the team shares says little about whose work this is ("products" in a
    # D2C brand is everybody's): each word counts for less the more of them have it
    share = {w: sum(1 for c in cands if c["vocab"].get(w) or (learned.get(c["name"].lower()) or {}).get(w))
             for w in ws}
    scored, strongest = [], 0.0
    for c in cands:
        hits, score, raw, own = [], 0.0, 0.0, 0.0
        for w in ws:
            v = c["vocab"].get(w, 0.0)
            lw = (learned.get(c["name"].lower()) or {}).get(w, 0.0)
            if v or lw:
                score += (v + lw) / max(1, share[w]) ** 0.5
                raw += v + lw
                hits.append(w)
                if lw or (w not in WORK_VERBS and w not in GENERIC and w not in EVERYDAY):
                    own += v + lw            # a word that says whose work it is
        strongest = max(strongest, raw)
        for a in want:
            if a in c["abilities"]:
                # the only one who can do what the work needs owns it more than a shared word does
                score += 3.0 if holders.get(a) == 1 else 1.0
        # somebody's work by their own words, by what only they can do, or by a verb and nothing else to go on
        if own or any(a in c["abilities"] for a in want) or hits and all(w in WORK_VERBS for w in hits):
            scored.append({"type": c["type"], "name": c["name"], "head": c["head"], "score": round(score, 2),
                           "words": hits[:6], "abilities": c["abilities"]})
    scored.sort(key=lambda x: (-x["score"], x["type"] != "department", x["name"].lower()))
    # work or talk is read on how strongly the words match somebody's job at all; who it is
    # (the ranking above) is read on the words that set them apart
    base["kind"] = kind = kind_of(t, strongest)
    base["shape"] = shape_of(t)
    if base["shape"] in MAKES:
        base["kind"] = "work"
    elif kind == "talk":
        base["shape"] = ""
        return base
    base["needs"] = want
    base["mine"] = "" if base["shape"] in ("tooling", "goal", *MAKES) else "personal" if PERSONAL.search(t) else "quick" if QUICK.search(t) else ""
    if base["mine"]:
        return base
    if not scored:
        base["gap"] = _gap(cands, want, None)
        return base
    top = scored[0]
    nxt = scored[1]["score"] if len(scored) > 1 else 0.0
    base["owner"] = {k: top[k] for k in ("type", "name", "head", "score")}
    base["why"] = shown(t, top["words"])
    base["others"] = [s["name"] for s in scored[1:3] if s["score"] >= top["score"] / 2]
    base["confident"] = top["score"] >= CONFIDENT and top["score"] >= LEAD_BY * nxt
    base["gap"] = _gap(cands, want, top)
    if base["shape"] in MAKES and re.search(_ADDRESS.format(n=re.escape(top["name"].lower())), t.lower()):
        base["asked"] = top["name"]                   # they named who: that one is asked for the words, or builds it when it can
    if base["shape"] == "app" and _builds_apps(store, cands, top["name"]):
        base["shape"] = ""        # somebody whose job is building apps
    return base


def solo(cfg: dict, store, cands: list[dict]) -> bool:
    """Nobody here but the lead and the helpers every Bento starts with: no department, and no specialist the
    person made. Those helpers are a second pair of hands, never whose work something is. Measured on twelve
    ordinary jobs with real Claude Code: read as a team they took the lead's own tools away, and "Invoice…",
    "Where is my money going?" and "Get me ready for Monday" became hand-overs, three cards each, for work the
    lead does in half a minute."""
    if any(c["type"] != "specialist" for c in cands):
        return False
    return all((store.get_subagent(c["name"]) or {}).get("builtin") for c in cands)


def _builds_apps(store, cands: list[dict], name: str) -> bool:
    who = next((c.get("members") or [c["name"]] for c in cands if c["name"] == name), [])
    return any("create_app" in ((store.get_subagent(n) or {}).get("tools") or []) for n in who)


def _gap(cands: list[dict], want: list[str], owner: dict | None):
    """An ability the work needs that the owner lacks (and who has it), or that nobody here has."""
    for a in want:
        if owner and a in owner["abilities"]:
            continue
        has = [c["name"] for c in cands if a in c["abilities"]]
        if owner and has:
            continue          # someone else can do that part: a hand-over, not a gap
        return {"ability": a, "owner": owner["name"] if owner else "", "elsewhere": has}
    return None


ABILITY_WORDS = {"code": "run code", "web": "read the web", "mail": "read your mail",
                 "calendar": "read your calendar", "images": "make pictures", "git": "read the code's history"}


def line(d: dict, prefix: str = "") -> str:
    """The decision, said to the lead before anything else about this request."""
    if d["mode"] == "off" or not d.get("team") and not d.get("self"):
        return ""
    head = "\n\nFOR THIS REQUEST (worked out by Bento from your team; follow it unless the person says otherwise): "
    if d.get("self"):
        return head + "the person asked you to do this yourself, so do it yourself.\n"
    if d["kind"] == "talk":
        return head + "this is conversation or a quick answer. Answer it yourself; don't hand it over.\n"
    o = d.get("owner")
    gap = d.get("gap")
    if (d.get("solo") or d.get("mine") or d.get("shape") == "standing" and not o) and d.get("shape") not in (*MAKES, "goal", "tooling"):
        mine = "\n\nFOR THIS REQUEST: "
        if d.get("shape") == "standing":
            return (mine + f"it repeats. Set it up with one {prefix}schedule_task call, at the time they said and with a prompt that says "
                    "everything it needs, then say in two lines when it runs and where the answer shows. Build nothing else for it.\n")
        if d.get("mine"):
            return (mine + ("it is about the person's own life and none of the company's business. " if d["mine"] == "personal" else
                            "they want an answer they can use at once. ")
                    + "Do it yourself, now, with your own tools, and finish it in this turn. Hand none of it to a department or a specialist.\n")
        return (mine + "it is yours. There is no team here, so do it yourself, now, with your own tools, and finish it in this turn. "
                f"The helpers ({prefix}delegate) are for a long part that can run beside your own work; most jobs need none.\n")
    if d.get("shape") == "app":
        first = f"They named {d['asked']}: ask them first for what it should hold, then you make it. " if d.get("asked") else ""
        return (head + f"this is an app for App Studio, and making it is yours. {first}Build it yourself in this turn, as the new app file you were "
                f"given or with {prefix}create_app" + (", and hand none of it over" if not first else "") + ". An HTML file anywhere else, a script "
                "to run or a project folder is not what they asked for: it would not be on their desktop. Make what was asked, check it opens, "
                "and stop: it can grow when they ask. Say it is in App Studio.\n")
    if d.get("shape") == "reel":
        first = f"They named {d['asked']}: ask them first for the words, then you make it. " if d.get("asked") else ""
        return (head + f"this is a reel, and Bento makes reels itself, on the Stage. {first}Look up the facts if they aren't known here, then call "
                f"{prefix}stage_file with format reel and the facts in about, in full sentences (or with no about when it is the story this chat "
                "already shows on the Stage). That writes it, opens it on the Stage and makes the video. Do it in this turn: no script for them to film, no "
                "video made with code, no HTML page, no search for a video service" + ("" if first else ", no hand-over") + ". A connected service they "
                "name for its music goes in music_by. When they gave little to go on, make it with what you know and say what they can change.\n")
    if d.get("shape") == "goal":
        if not o:
            return ""
        return (head + f"this is a goal, and planning it is yours. {o['name']} fits the parts of the plan that are "
                "work" + (f", and so may {' or '.join(d['others'])}" if d.get("others") else "") + ": name them in those steps' `by`.\n")
    if not o and d.get("shape") == "tooling":
        return (head + f"this asks for a tool, a skill or a connection. Look here first and in the open with "
                f"{prefix}find_tools, offer the best fit, and connect or install it only when the person says yes. "
                f"Don't build a replacement yourself.\n")
    if not o:
        out = head + "this is real work and nobody on the team clearly does it. "
        if gap and not gap["elsewhere"]:
            out += (f"Nobody here can {ABILITY_WORDS.get(gap['ability'], gap['ability'])}: look for a "
                    f"skill or tool for it with {prefix}find_tools and offer to connect it (the person says yes), "
                    f"then ")
        elif d.get("company"):
            return (out + "If one of the departments plainly does this kind of work, give it to them. Otherwise do it yourself, now, and finish it. If it is the company's business and will come back, say at the end, in one line, "
                    f"who could be added to take it on ({prefix}add_to_company asks them).\n")
        else:
            out += "If it will come up again, "
        return out + (f"build the specialist for it with {prefix}create_subagent (temporary: true for a one-off) "
                      f"and hand it over. Do it yourself only if it is small.\n")
    if d.get("shape") == "tooling":
        return (head + "this asks for a tool, a skill or a connection. Look here first and in the open with "
                f"{prefix}find_tools, offer the best fit and connect or install it only when the person says yes "
                f"(every install is asked on a card)"
                + (f"; then {o['name']} can use it" if o else "") + ". Don't build a replacement yourself.\n")
    who = "the " + o["name"] + " department" if o["type"] == "department" else o["name"]
    if d.get("shape") == "standing":
        return (head + f"this is standing work that repeats, and it is {who}'s"
                + (f" ('{', '.join(d['why'][:4])}' match what {o['name']} does)" if d.get("why") else "")
                + f". Make it a mission with {prefix}create_flow, with {o['name']}"
                + (" (its people)" if o["type"] == "department" else "")
                + " on the roster and the schedule the person asked for; it arrives switched off for them "
                  "to enable. Say what it will do and when.\n")
    tool = "department_task" if o["type"] == "department" else "delegate"
    why = f" ('{', '.join(d['why'][:4])}' match what {o['name']} does)" if d.get("why") else ""
    if d["confident"]:
        out = (head + f"this is {who}'s work{why}. Hand it to {o['name']} with {prefix}{tool}, with a full "
               f"brief (what is wanted, what you already know, the files and links), and put what comes back "
               f"together for the person.")
        if d["mode"] == "firm":
            out += " Your own shell, file-writing and web tools are off for this request, because it is theirs."
    else:
        out = (head + f"this looks like {who}'s work{why}"
               + (f", or {' or '.join(d['others'])}'s" if d.get("others") else "")
               + f". Decide who fits best and hand it over ({prefix}department_task or {prefix}delegate).")
        if d["mode"] == "firm":
            out += " Your own shell, file-writing and web tools are off for this request, because it is the team's."
    if gap:
        out += (f" {gap['owner']} can't {ABILITY_WORDS.get(gap['ability'], gap['ability'])} yet: ask for it with "
                f"{prefix}request_capability (who: {gap['owner']}) before handing over"
                + (", or find a tool for it with " + prefix + "find_tools" if gap["ability"] not in ("code",) else "")
                + ".")
    return out + "\n"


def offer(d: dict) -> set:
    """The tools the decision tells the lead to use, which must be offered whatever the catalogue
    was narrowed to (toolscope keeps what a turn pins). Found by the measurement: told to make a
    mission, the built-in lead had no create_flow in its narrowed list and answered in words."""
    if d.get("kind") != "work" or d.get("self"):
        return set()
    if d.get("shape") == "tooling":
        return {"find_tools", "install_mcp_server", "install_skill", "discover_skills", "discover_mcp_servers"}
    if (d.get("solo") or d.get("mine") or d.get("shape") == "standing" and not d.get("owner")) and d.get("shape") not in (*MAKES, "goal"):
        return {"schedule_task"} if d.get("shape") == "standing" else set()
    out = {"department_task", "delegate", "huddle"}
    if d.get("shape") == "app":
        return {"create_app", "app_list", "read_app_data", "update_app_data"} | ({"department_task", "delegate"} if d.get("asked") else set())
    if d.get("shape") == "reel":
        return {"stage_file", "show_scene", "web_search", "fetch_url"} | ({"department_task", "delegate"} if d.get("asked") else set())
    if d.get("shape") == "goal":
        out |= {"goal_save", "goal_update", "work_on_goal", "fetch_url"}
    if d.get("shape") == "standing":
        out |= {"create_flow", "list_flows"}
    if not d.get("owner"):
        out |= {"create_subagent", "find_tools"}
    if d.get("gap"):
        out |= {"request_capability", "find_tools"}
    return out


def firm(d: dict) -> bool:
    """Whether this turn's lead loses its own work tools: work that somebody on the team fits.
    How sure the decision is changes only whether the lead is given one name or a short list to
    choose from, never whether it does the work itself. Measured with a lead that prefers its own
    tools (packaging/dev/handoff-measure): gated on certainty, 2 of 9 requests were handed over."""
    if d.get("mode") != "firm" or d.get("kind") != "work" or d.get("self") or d.get("solo") or d.get("mine"):
        return False
    if d.get("shape") in ("goal", *MAKES):
        return False          # a small app is one file and one maker; the plan is the lead's to write; the parts of it go to the team on their day
    # standing work is a mission and asking for a tool is find_tools: neither needs the lead's
    # own shell, files or web, and with them it built a stand-in of its own instead
    return bool(d.get("owner")) or d.get("shape") in ("standing", "tooling")


def explain(d: dict) -> str:
    """The decision in a sentence, for `bento company route` and the record."""
    if d.get("self"):
        return "The person asked the lead to do it."
    if d["kind"] == "talk":
        return "Conversation or a quick answer: the lead's."
    if d.get("shape") == "app":
        return "An app: the lead builds it itself, in App Studio."
    if d.get("shape") == "reel":
        return "A reel: the lead makes it itself, on the Stage."
    if d.get("mine"):
        return "The person's own life, not the company's: the lead does it." if d["mine"] == "personal" else "A quick answer: the lead gives it."
    if d.get("solo"):
        return "No team here, only Bento's own helpers: the lead does it."
    o = d.get("owner")
    if not o:
        return "Work nobody on the team clearly does" + (
            f"; nobody can {ABILITY_WORDS.get(d['gap']['ability'])}" if d.get("gap") and not d["gap"]["elsewhere"] else "") + "."
    sure = "clearly" if d["confident"] else "probably"
    whose = o['name'] + ("'" if o['name'].endswith("s") else "'s")
    return (f"{sure.capitalize()} {whose} ({o['type']}, score {o['score']})"
            + (f" because of: {', '.join(d['why'][:6])}" if d.get("why") else "")
            + (f". Also close: {', '.join(d['others'])}" if d.get("others") else "") + ".")


# ---------------------------------------------------------------------------
# The record, and what is learned from it
# ---------------------------------------------------------------------------

_DDL = """
CREATE TABLE IF NOT EXISTS handoffs (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    at REAL, conversation_id TEXT, space_id TEXT DEFAULT '',
    request TEXT, kind TEXT, decided TEXT, decided_type TEXT, confident INTEGER, mode TEXT,
    did TEXT, handed_to TEXT, ok INTEGER, tools TEXT, learned TEXT
);
CREATE TABLE IF NOT EXISTS routes (
    word TEXT, owner TEXT, weight REAL, uses INTEGER DEFAULT 0, updated_at REAL, said TEXT DEFAULT '',
    PRIMARY KEY (word, owner)
);
"""
_READY: set = set()


def ensure(store) -> None:
    key = (id(store.db), getattr(store, "path", ""))
    if key in _READY:
        return
    store.db.executescript(_DDL)
    store.db.commit()
    _READY.add(key)


def learn(store, ws: list[str], owner: str, step: float = LEARN_STEP, text: str = "") -> list[str]:
    """Teach these words to whoever did the work. Never past LEARN_MAX; a negative step unlearns.
    `text` is where they came from, so the person reads "database", not the stem it is kept as."""
    ensure(store)
    said = dict(zip(ws, shown(text, ws))) if text else {}
    now, taught = time.time(), []
    ws = [w for w in ws if w not in WORK_VERBS and w not in GENERIC and _stem(w) not in GENERIC
          and not any(c in w for c in "'’")]
    for w in ws[:WORDS_MAX]:
        row = store.db.execute("SELECT weight FROM routes WHERE word=? AND owner=?", (w, owner)).fetchone()
        cur = float(row["weight"]) if row else 0.0
        new = max(0.0, min(LEARN_MAX, cur + step))
        if new <= 0:
            store.db.execute("DELETE FROM routes WHERE word=? AND owner=?", (w, owner))
        elif row:
            store.db.execute("UPDATE routes SET weight=?, uses=uses+1, updated_at=? WHERE word=? AND owner=?",
                             (new, now, w, owner))
        else:
            store.db.execute("INSERT INTO routes(word, owner, weight, uses, updated_at, said) VALUES (?,?,?,?,?,?)",
                             (w, owner, new, 1, now, said.get(w, w)))
        taught.append(w)
    store.db.commit()
    return taught


def person_named(store, task: str, owner: str) -> list[str]:
    """The person addressed a department or a specialist themselves (`@Sales …`): the plainest
    label there is for whose work those words are. Learned, and never the lead's guess."""
    try:
        return learn(store, words(task), owner, text=task)
    except Exception:                                                # noqa: BLE001
        return []


def routes(store, limit: int = 40) -> list[dict]:
    ensure(store)
    rows = store.db.execute("SELECT word, owner, weight, uses, updated_at, said FROM routes "
                            "ORDER BY weight DESC, uses DESC, word LIMIT ?", (limit,)).fetchall()
    return [{**dict(r), "said": r["said"] or r["word"]} for r in rows]


def forget(store, owner: str = "", word: str = "") -> int:
    ensure(store)
    if owner and word:
        cur = store.db.execute("DELETE FROM routes WHERE owner=? COLLATE NOCASE AND word=?", (owner, _stem(word)))
    elif owner:
        cur = store.db.execute("DELETE FROM routes WHERE owner=? COLLATE NOCASE", (owner,))
    elif word:
        cur = store.db.execute("DELETE FROM routes WHERE word=?", (_stem(word),))
    else:
        cur = store.db.execute("DELETE FROM routes")
    store.db.commit()
    return cur.rowcount or 0


def recent(store, limit: int = 30) -> list[dict]:
    ensure(store)
    rows = store.db.execute("SELECT * FROM handoffs ORDER BY id DESC LIMIT ?", (limit,)).fetchall()
    out = []
    for r in rows:
        d = dict(r)
        for k in ("tools", "learned"):
            try:
                d[k] = json.loads(d.get(k) or "[]")
            except ValueError:
                d[k] = []
        out.append(d)
    return out


def summary(store, days: int = 30) -> dict:
    """How hand-overs have gone lately: of the requests that were work, how many went to the team."""
    ensure(store)
    since = time.time() - days * 86400
    rows = store.db.execute("SELECT kind, did, decided, handed_to, ok, confident FROM handoffs WHERE at>=?",
                            (since,)).fetchall()
    work = [r for r in rows if r["kind"] == "work"]
    handed = [r for r in work if r["did"] in ("handed", "built")]
    kept_clear = [r for r in work if r["did"] == "kept" and r["confident"]]
    return {"days": days, "turns": len(rows), "work": len(work), "handed": len(handed),
            "kept_when_clear": len(kept_clear),
            "came_back": sum(1 for r in handed if r["ok"] == 1),
            "followed": sum(1 for r in work if r["confident"] and r["decided"] and
                            (r["handed_to"] or "").lower() == (r["decided"] or "").lower())}


# ---------------------------------------------------------------------------
# A lead turn, watched from its events
# ---------------------------------------------------------------------------

_WATCH: dict = {}
_LOCK = threading.Lock()
WATCH_TTL = 3 * 3600


def begin(uid: str, conversation_id: str, text: str, d: dict, space_id: str = "") -> None:
    """A lead turn starts with this decision; its tool events are watched until it ends."""
    if not conversation_id:
        return
    with _LOCK:
        now = time.time()
        for k in [k for k, v in _WATCH.items() if now - v["at"] > WATCH_TTL]:
            _WATCH.pop(k, None)
        _WATCH[(uid or "", conversation_id)] = {"at": now, "text": str(text or "")[:600], "d": d,
                                                "space_id": space_id, "tools": [], "calls": {}}


def watching(uid: str, conversation_id: str) -> bool:
    return (uid or "", conversation_id) in _WATCH


def _target(name: str, args) -> str:
    if not isinstance(args, dict):
        try:
            args = json.loads(args) if isinstance(args, str) else {}
        except ValueError:
            args = {}
    if name == "department_task":
        return str(args.get("department") or args.get("name") or "")
    if name == "delegate":
        return str(args.get("agent") or args.get("to") or args.get("name") or "")
    if name == "create_subagent":
        return str(args.get("name") or "")
    if name == "huddle":
        ag = args.get("agents") or []
        return ", ".join(map(str, ag)) if isinstance(ag, list) else str(ag)
    return ""


def observe(uid: str, ev: dict) -> bool:
    """Feed one broadcast event. Returns True when the turn it belongs to just ended (the caller
    then settles it with the account's store)."""
    cid = (ev or {}).get("conversation_id") or ""
    key = (uid or "", cid)
    w = _WATCH.get(key)
    if not w:
        return False
    ty = ev.get("type")
    if ty == "tool_start":
        name = str(ev.get("name") or "").split("__")[-1]
        tgt = _target(name, ev.get("args") or ev.get("input") or {})
        w["tools"].append({"name": name, "to": tgt})
        if ev.get("call_id"):
            w["calls"][ev["call_id"]] = len(w["tools"]) - 1
    elif ty == "tool_end":
        i = w["calls"].get(ev.get("call_id"))
        if i is not None:
            out = str(ev.get("output") or "")
            w["tools"][i]["ok"] = bool(ev.get("ok", True)) and not out.lstrip().startswith(("[error]", "[denied]",
                                                                                         "[refused]"))
    elif ty == "turn_end":
        return True
    return False


def outcome(w: dict) -> dict:
    """What the lead did in a watched turn: handed (to whom), built, kept, or answered."""
    tools = w.get("tools") or []
    names = {t["name"] for t in tools}
    hand = [t for t in tools if t["name"] in HAND]
    if hand:
        good = [t for t in hand if t.get("ok") is not False]
        pick = (good or hand)[-1]
        return {"did": "handed", "to": pick.get("to") or "", "ok": 1 if good else 0}
    if names & BUILD:
        b = next(t for t in tools if t["name"] in BUILD)
        return {"did": "built", "to": b.get("to") or "", "ok": 1 if b.get("ok") is not False else 0}
    if names & (OWN_WORK | OWN_WORK_CLI):
        return {"did": "kept", "to": "", "ok": None}
    return {"did": "answered" if not tools else "looked", "to": "", "ok": None}


def _owner_name(cfg: dict, store, to: str) -> str:
    """The department or specialist a hand-over named, as the team knows it ('' when unknown)."""
    to = (to or "").strip().lstrip("@")
    if not to:
        return ""
    for c in team(cfg, store):
        if c["name"].lower() == to.lower():
            return c["name"]
    return ""


def settle(cfg: dict, store, uid: str, conversation_id: str) -> dict | None:
    """File a watched turn and learn from it. Returns the row, or None when nothing was watched."""
    with _LOCK:
        w = _WATCH.pop((uid or "", conversation_id), None)
    if not w:
        return None
    d = w["d"]
    o = outcome(w)
    taught = []
    owner = _owner_name(cfg, store, o["to"])
    if d.get("kind") == "work" and o["did"] in ("handed", "built") and o.get("ok") == 1 and owner:
        taught = learn(store, words(w["text"]), owner, text=w["text"])
    ensure(store)
    dec = d.get("owner") or {}
    store.db.execute(
        "INSERT INTO handoffs(at, conversation_id, space_id, request, kind, decided, decided_type, confident, "
        "mode, did, handed_to, ok, tools, learned) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
        (time.time(), conversation_id, w.get("space_id") or "", w["text"][:300], d.get("kind") or "",
         dec.get("name") or "", dec.get("type") or "", 1 if d.get("confident") else 0, d.get("mode") or "",
         o["did"], owner or o["to"], o.get("ok"), json.dumps([t["name"] for t in w["tools"]][:40]),
         json.dumps(taught)))
    store.db.commit()
    return {"did": o["did"], "to": owner or o["to"], "ok": o.get("ok"), "learned": taught,
            "decided": dec.get("name") or "", "kind": d.get("kind")}
