"""Onboarding: the arc from a fresh install to a machine that is actually working for you.

The old first run asked four questions and opened onto an empty desktop. Everything
this OS can do was still one click away, in an app nobody had a reason to open yet —
and a capability you have not seen work is indistinguishable from one that does not
exist.

So this is not a settings form with a progress bar. Every step **produces something
real on the machine** and shows it happening: a model that answers, an agent that
exists, a flow that runs, a schedule that fires, a channel that reaches your phone.
By the end there is a machine doing things, not a machine configured to.

THREE RULES THAT KEEP IT HONEST
===============================

1. **Every step is probed, never remembered.** `state()` asks the machine what is
   true right now — is there a model, does a subagent exist, is a flow scheduled.
   A stored "step 4 complete" flag drifts the moment somebody deletes the thing it
   was about, and then setup lies to the next person who opens it.

2. **Re-running is the same code.** There is no "first run" path and "settings"
   path. `bento setup` on day 300 walks the same steps, finds most of them
   already satisfied, and shows them ticked. That is what makes it safe to send
   somebody back here when something is misconfigured.

3. **Every step can be skipped, and says where it lives.** `panel` names the
   Settings page that owns the same setting, so nothing is only reachable during
   onboarding. A wizard that is the only way to configure something is a wizard
   people are afraid to leave.

Three faces (per CLAUDE.md):
  GUI  the first-run wizard, and Settings → "Run setup again".
  TUI  `bento setup` walks the same catalogue; steps that genuinely need a pointer
       (wallpaper) print what they would set and how to set it.
  SUI  identical to GUI — it is a full-screen overlay either way.

Kept free of HTTP and asyncio for the same reason as jobs.py: a headless Pi runs
the same arc over SSH.
"""

from __future__ import annotations

import os
import re

from dataclasses import dataclass, field

#: The three-way answer every step gives about itself. `done` and `skipped` both
#: mean "do not stop here"; only `done` shows a tick, because pretending a skipped
#: step was completed is how somebody ends up looking for a channel they never set up.
STATUS = ("todo", "done", "skipped")


@dataclass
class Step:
    id: str
    title: str                  # imperative, in the user's words
    blurb: str                  # one sentence: what this is for
    produces: str               # what will EXIST when it is done — the whole point
    panel: str = ""             # the Settings tab that owns the same setting, later
    optional: bool = True       # can it be skipped? (name and model cannot)
    needs: tuple = ()           # step ids that must be done first
    icon: str = "◇"

    def as_dict(self, status: str = "todo", detail: str = "") -> dict:
        return {"id": self.id, "title": self.title, "blurb": self.blurb,
                "produces": self.produces, "panel": self.panel, "icon": self.icon,
                "optional": self.optional, "needs": list(self.needs),
                "status": status, "detail": detail}


STEPS: list[Step] = [
    # First, before anything else (the owner's call, 2026-12): the machine knows who it
    # belongs to before it is asked anything about itself, and everything set up after it
    # is that person's. The first account is always an admin. Not optional, in every plan,
    # and asked of a machine that finished setup before this too (`needs_account`): the
    # page opens the wizard on its account step and `bento update` asks in the terminal.
    Step("account", "Make your account", icon="◱", optional=False,
         blurb="Your name and a password. They work here and from your phone.",
         produces="an admin account that can sign in, here and from anywhere",
         panel="users"),
    Step("model", "Give it a brain", icon="✦", optional=False,
         blurb="Bento needs an AI to think with. Pick the way that suits you; you can change it "
               "later.",
         produces="an AI that answers, checked before it's saved",
         panel="ai"),
    # The last thing setup asks, and the reason somebody came. In their own words; the answer picks
    # ONE of the four steps below it, with the sentence already in it, and that step's work starts
    # at once. Looking around is an answer too.
    Step("outcome", "What do you want to get done?", icon="⚑", needs=("model",),
         blurb="Say it in a sentence and Bento starts on it.",
         produces="a first thing under way",
         panel="goals"),
    Step("goal", "Plan your first goal", icon="⚑", needs=("model",),
         blurb="Bento works out the steps and the dates, does its own part, and brings you "
               "the next one on the day.",
         produces="a goal with a plan, and its first step on your Home",
         panel="goals"),
    # Right after the machine first works, because this is the moment somebody
    # who ARRIVED WITH A LINK is here for: a friend's "fork my agent", a team's
    # shared setup. Optional and skippable — most machines start from nothing —
    # but offered before the build steps, since a fork can satisfy several of
    # them at once (the skills, agents, flows and apps it brings tick their own
    # steps through the same probes).
    # What the person came to make. Asked for as "the use cases / projects should also be in the
    # onboarding": a SaaS, a landing page, a mobile app, a backend, an influencer channel, an ad
    # campaign or an idea of their own, made with its team, its knowledge and its repository
    # (projects.py). Evidence is a project that exists.
    Step("project", "What do you want to build?", icon="◆", needs=("model",),
         blurb="Pick what you want to make. Bento sets up a team for it, a space for what it "
               "learns, a repository for its files, and the missions that keep it moving.",
         produces="a project with its own team, knowledge and repository",
         panel="projects"),
    Step("fork", "Start from a shared agent", icon="⑂",
         blurb="Somebody shared their agent? Point at it — a file, a link, "
               "owner/repo, or their hosted share with the key they minted. "
               "Everything arrives disabled and nothing is granted.",
         produces="their skills, teammates, flows and apps on your machine — "
                  "off, ungranted, and yours to switch on",
         panel="agent"),
    # Third on purpose, right after the first real answer. Everything below it is
    # about work the machine does WITHOUT you watching — an agent, a mission, a
    # schedule — and none of that is a thing you can point at on a screen. An app is:
    # it appears on the desktop, it is yours, and building one is the fastest way to
    # learn that this OS writes its own software rather than only talking about it.
    Step("app", "Build something you can open", icon="▦", needs=("model",),
         blurb="Describe a small tool in a sentence and watch the agent write it — "
               "it lands on your desktop as a real app you can open, keep and edit.",
         produces="an app with your name on it, on the desktop",
         panel="studio"),
    # The company's whole team in one step: departments, their people and a desk each,
    # drafted from a sentence by the machine's brain (company.py), previewed, then made.
    # Only offered to somebody who said company; it replaces "build a specialist" and
    # "give it a mission" for them, because a company's desks ARE its missions.
    Step("company", "Set up your company", icon="▦", needs=("model",),
         blurb="Start from an industry, or say what the company does and what it's for. "
               "You see the departments, the people in them and their desks before "
               "anything is made.",
         produces="departments with people in them, each with a desk you switch on",
         panel="office"),
    Step("agent", "Build a specialist", icon="◈", needs=("model",),
         blurb="A named agent with its own persona and its own short list of tools. "
               "This is the unit everything else is assembled from.",
         produces="an agent you can call by name with @",
         panel=""),
    # Not asked at setup any more (2026-12): a name and what the machine is for are things to
    # change once it's useful, and asking them first put two screens between somebody and the
    # thing they came for.
    Step("name", "Name your agent", icon="▲",
         blurb="What you will call it, and what it calls itself.",
         produces="the name on the menu bar and in every reply",
         panel="agent"),
    # Next, because the answer decides how long the rest is. Asked for as "at the start
    # of onboarding ask if they need a company or one agent is sufficient … and simplify
    # the onboarding based on the use case". One agent gets a short arc; a company gets
    # its departments drafted from a sentence instead of building a specialist and a
    # flow by hand. The other steps are still there, one tap away (`state(show_all=True)`).
    Step("shape", "One agent, or a company?", icon="◇", optional=False,
         blurb="One agent that does things for you, or a company of departments that "
               "work together. And what it's mostly for.",
         produces="a setup that only asks what this answer needs",
         panel=""),
    # Right after the specialist, so it arrives with a face and a desk. The characters
    # (you, your agent, every specialist) are generated and STORED here, and the office
    # they are seen working in is created — so the first mission anybody watches runs in
    # a place they chose, with people they recognise, rather than in a default nobody
    # looked at. It needs nothing first: a character exists whatever the agent is called.
    Step("crew", "Meet your crew and set up the office", icon="◍",
         blurb="Everybody on this machine gets a pixel-art character — you, your agent, "
               "every specialist — and an office where you watch them work: papers to "
               "desks, walking over to ask each other, huddles round the table.",
         produces="your crew's characters and an office they work in, "
                  "on the desktop, in Chat and on your phone",
         panel="office"),
    # Right after the office, because the kiosk IS the office, full screen. Asked for as
    # "Kiosk Mode has to be checked at the time of onboarding": a Raspberry Pi with a
    # 7-inch screen is set up once, and a face chosen later in Settings is a face that
    # nobody on that machine ever finds. Evidence is a decision written down (face.kiosk
    # present, either way), because "desktop" is as real an answer as "kiosk".
    Step("screen", "Choose what this screen shows", icon="▣",
         blurb="The desktop, or a kiosk: the Office full screen, listening for its name. "
               "And whether only your agent is drawn, which suits a small screen.",
         produces="this screen's face, chosen: desktop or kiosk, one agent or the crew",
         panel="look"),
    # The wake command, onboarded with the real thing: the machine records you, its own
    # speech-to-text understands you, and it checks that what it heard starts with its
    # wake word. Done only when that happened (face.heard), never because a box was
    # ticked: a kiosk whose microphone nobody tested is a kiosk that ignores everybody.
    Step("voice", "Wake it with your voice", icon="◎",
         blurb="Say its name and a question. This machine hears you, understands you, and "
               "answers out loud, so you know the microphone and the wake word work. Then "
               "record your voice, so only you wake it.",
         produces="a wake word this machine has really heard, and a voice that answers",
         panel="look"),
    Step("flow", "Give the specialist a mission", icon="⚙", needs=("agent",),
         blurb="A flow is a standing mission and a roster. The orchestrator decides "
               "who does what while it runs — you do not draw the steps.",
         produces="a flow you can run, and watch run",
         panel=""),
    Step("schedule", "Let it run without you", icon="◷", needs=("flow",),
         blurb="A time, or something happening on this machine. This is the whole "
               "difference between a chat window and an operating system.",
         produces="something on the clock, with a next run time",
         panel=""),
    Step("channel", "Reach it from your phone", icon="◐",
         blurb="Telegram or WhatsApp — the same conversation, the same memory, the "
               "same approval prompts, on the app you already have open.",
         produces="a paired chat that answers as your agent",
         panel="channels"),
    Step("look", "Make it yours", icon="◧",
         blurb="A theme, a wallpaper, and whether it speaks out loud.",
         produces="a desktop that looks like your machine",
         panel="look"),
    # Asked for as "when the Bento is set up the first time, if it needs to talk to the
    # registry, the user logs in and registers their Bento". Browsing the registry needs no
    # account, so this is optional: it is for somebody who will publish. Evidence is this
    # machine registered to a signed-in person (registryhub.status, local files only).
    Step("registry", "Join the Bento registry", icon="⬡",
         blurb="Browse apps, agents, skills, souls and tools freely. To publish your own, "
               "sign in with your email and register this machine.",
         produces="this machine registered to you, so what you publish is signed by it",
         panel="store"),
    # Near the end, once there is something worth keeping. Asked for after a reel of
    # incidents (ransomware at seventeen hospitals in a day): a backup on the same disk is lost
    # with it. Evidence is a copy somewhere else (offsite.done): a cloud standby, a bucket, or
    # a backup file made in the last month.
    Step("copy", "Keep a copy somewhere else", icon="⛁",
         blurb="A cloud standby, a storage bucket you own, or a backup file on another disk. "
               "If this disk fails, or ransomware locks it, you still have your Bento.",
         produces="a sealed copy of this machine that isn't on this machine",
         panel="system"),
]

BY_ID = {s.id: s for s in STEPS}

#: What the "what is it for" step can say. `use` is the persona the Missions catalogue already
#: filters by (jobs.PERSONAS), so the answer also orders the missions offered later.
SHAPES = ("one", "company")

#: Setup itself: who you are, something to think with, what you came for. Then the ONE step that
#: does it (OUTCOMES). Measured before this (2026-12, packaging/dev/first-run): eleven steps on
#: the rail, two of which left you standing on a finished page with nowhere to press, and the
#: first real answer said it was "much like a chat website". Everything else is offered where it
#: is useful (nextup.py, on Home), is in the Setup app (`state(show_all=True)`), and lives in Settings.
CORE = ("account", "model", "outcome")
#: Added when the machine has a small screen of its own (a kiosk, a Pi): it is set up once, and
#: a face chosen later in Settings is a face nobody on that machine ever finds.
SCREEN_STEPS = ("crew", "screen", "voice")


#: What the person came to do -> the step that does it ('' is a look around).
OUTCOMES = {"goal": "goal", "project": "project", "app": "app", "company": "company", "ask": "", "look": ""}

#: Words that say which, read in this order. Plain code, and only a suggestion: the card it
#: lights can be changed with a tap, and nothing is made from it.
_PROJECT = re.compile(r"\b(web ?site|landing page|saas|web ?app|mobile app|online (shop|store)|e-?commerce|shopify|"
                      r"(ad|ads|marketing) campaign|influencer|youtube channel|newsletter|back ?end|api|start ?up|portfolio site)\b", re.I)
_COMPANY = re.compile(r"\b(run|start|set up|build|organi[sz]e) (my |our |a |an |the )?([a-z]+ ){0,3}(company|agency|business|team|department|studio|firm|clinic|practice)\b", re.I)
_APP = re.compile(r"\b(app|tool|tracker|calculator|dashboard|widget|timer|checklist|planner|game|converter)\b|"
                  r"\bsomething (that|to|which) (tracks?|counts?|reminds?|shows?|converts?|lists?|calculates?)\b", re.I)
_REACH = re.compile(r"\s*(please )?((i|we) (want|need|would like|'d like) to |help me (to )?)?(learn|get (fit|better|to|from|a |into)|lose|gain|save|"
                    r"run|pass|write a (book|novel|thesis)|read|grow|reach|quit|stop|earn|raise|find a|train|finish)\b", re.I)


def guess_outcome(text: str) -> str:
    """goal, project, app or company from one sentence, or '' when it doesn't say."""
    from . import goals
    t = str(text or "").strip()
    if len(t) < 6:
        return ""
    if _PROJECT.search(t):
        return "project"
    if _COMPANY.search(t) and not re.search(r"\b(app|tool|learn)\b", t, re.I):
        return "company"
    if _APP.search(t):
        return "app"
    return "goal" if goals.looks_like_goal(t) or goals.BY_WHEN.search(t) or _REACH.match(t) else ""


#: Which kind of project a sentence describes (projtemplates.KINDS), read in this order.
_KIND_WORDS = (("mobile", r"mobile app|iphone app|android app|ios app"), ("ads", r"\bads?\b|campaign"),
               ("social", r"influencer|youtube|instagram|tiktok|newsletter|podcast|channel"),
               ("saas", r"saas|web ?app|platform|marketplace|online (shop|store)|e-?commerce|shopify|start ?up"),
               ("api", r"\bapi\b|back ?end"), ("landing", r"web ?site|landing page|portfolio|page"))
_NAME_FOR = re.compile(r"\b(?:for|about|called|named)\s+(?:my |our |the |an? )?([\w'&-]+(?:\s+[\w'&-]+){0,2})", re.I)
_NAME_STOP = {"that", "which", "where", "with", "to", "so", "and", "by", "in", "on", "of", "from", "who", "is"}


def guess_project(text: str) -> dict:
    """{kind, name} for "a website for my bakery": landing, Bakery. Only what fills the form in;
    the person reads both before anything is made."""
    t = " ".join(str(text or "").split())
    kind = next((k for k, rx in _KIND_WORDS if re.search(rx, t, re.I)), "custom") if t else ""
    m, words = _NAME_FOR.search(t), []
    for w in (m.group(1).split() if m else []):
        if w.lower() in _NAME_STOP:
            break
        words.append(w)
    return {"kind": kind, "name": " ".join(w[:1].upper() + w[1:] for w in words)[:40]}


def outcome_of(cfg: dict) -> dict:
    """{kind, text}, or {} when it was never answered. A project carries what its form starts with."""
    o = ((cfg or {}).get("onboarding") or {}).get("outcome")
    if not isinstance(o, dict) or o.get("kind") not in OUTCOMES:
        return {}
    text = str(o.get("text") or "")
    return {"kind": o["kind"], "text": text, **({"project": guess_project(text)} if o["kind"] == "project" and text else {})}


def set_outcome(cfg: dict, kind: str, text: str = "") -> dict:
    """The answer to "What do you want to get done?". With no kind it is read from the words."""
    text = " ".join(str(text or "").split())[:600]
    # an ordinary request ("three easy dinners for this week") is none of the others, and it is the commonest one
    kind = str(kind or "").strip().lower() or guess_outcome(text) or ("ask" if len(text) > 1 else "")
    if kind not in OUTCOMES:
        raise ValueError("pick what it is: a goal, a project, an app, a company or a look around")
    ob = cfg.setdefault("onboarding", {})
    ob["outcome"] = {"kind": kind, "text": text}
    # the step it leads to is offered again if it was skipped before
    ob["skipped"] = [s for s in (ob.get("skipped") or []) if s not in ("outcome", OUTCOMES[kind])]
    return ob["outcome"]


def shape_of(cfg: dict) -> dict:
    """The first step's answer: {shape, use, screen}, or {} when it was never given."""
    ob = (cfg or {}).get("onboarding") or {}
    sh = ob.get("shape")
    if sh not in SHAPES:
        return {}
    return {"shape": sh, "use": str(ob.get("use") or ""), "screen": bool(ob.get("screen"))}


def own_screen(cfg: dict) -> bool:
    """Whether this machine shows Bento on a small screen of its own: said (`shape`), or the
    kiosk face is already on, or the installer opened Bento on it (screen.py)."""
    if shape_of(cfg).get("screen"):
        return True
    f = (cfg or {}).get("face")
    return bool(isinstance(f, dict) and f.get("kiosk"))


def plan(cfg: dict) -> list[str]:
    """The step ids this setup walks, in order: who you are, a brain, what you came for, and the
    one step that does it. A machine that finished setup sees every step (that is the Setup app,
    a place to look things up), and the account step alone while it has no account."""
    cfg = cfg or {}
    if cfg.get("setup_complete"):
        return ["account"] if needs_account(cfg) else [s.id for s in STEPS]
    want = list(CORE)
    # a Zero, a machine from a hub, a demo: never asked (the suite's flag keeps the step, unasked)
    if exempt(cfg) in ("zero", "hub", "demo"):
        want.remove("account")
    door = OUTCOMES.get(outcome_of(cfg).get("kind"), "")
    if not door and shape_of(cfg).get("shape") == "company" and not outcome_of(cfg):
        door = "company"             # said on a setup begun before the question was the outcome's
    if door:
        want.append(door)
    if own_screen(cfg):
        want += list(SCREEN_STEPS)
    return want


def exempt(cfg: dict) -> str:
    """Why this machine is never asked for an account, or ''. A machine set up from a hub
    or a Zero belongs to the account that set it up there; a demo zone belongs to its
    demo; `AGENTOS_NO_ACCOUNT_STEP` is for the test suite and the screenshot harnesses,
    whose throwaway homes are about something else."""
    if os.environ.get("AGENTOS_DEMO_MACHINE"):
        return "demo"
    if os.environ.get("AGENTOS_NO_ACCOUNT_STEP"):
        return "test"
    try:
        from . import zero as zeromod
        if zeromod.state(cfg):
            return "zero"
    except Exception:
        pass
    try:
        from . import provision as provmod
        if provmod.from_hub(cfg) or provmod.load().get("claimed"):
            return "hub"
    except Exception:
        pass
    return ""


NEED_WORDS = {"account": "your account", "model": "a brain", "agent": "a specialist"}


def waits_words(blocked: list) -> str:
    """"after a brain": what a step waits for, in the words somebody setting this up has read."""
    said = [NEED_WORDS.get(b) or f"“{BY_ID[b].title}”" for b in blocked if b in BY_ID]
    return "after " + " and ".join(said[:2]) if said else ""


def needs_account(cfg: dict) -> bool:
    """True while this machine has no account yet: the wizard opens on the account step
    and can't be left before it, `bento setup` starts there and `bento update` asks, and
    the server won't mark setup done. True on a machine that finished setup before this
    too. A machine set up from a hub, a Zero or a demo is never asked (`exempt`)."""
    if exempt(cfg or {}):
        return False
    try:
        from . import users as usersmod
        return not usersmod.enabled()
    except Exception:
        return False


def set_shape(cfg: dict, shape: str, use: str = "", screen: bool = False) -> dict:
    """Record the first answer. `use` is a persona from the Missions catalogue (or ''),
    written through `jobs.set_persona` so the mission list is ordered by it too."""
    shape = str(shape or "").strip().lower()
    if shape not in SHAPES:
        raise ValueError("choose one agent or a company")
    from . import jobs
    use = jobs.set_persona(cfg, use) if use else str(cfg.get("persona") or "")
    ob = cfg.setdefault("onboarding", {})
    ob.update(shape=shape, use=use, screen=bool(screen))
    return shape_of(cfg)


# ---------------------------------------------------------------------------
# What is already true
# ---------------------------------------------------------------------------

def _has_model(cfg: dict) -> tuple[bool, str]:
    # An AI app chosen as the brain (Claude Code, Antigravity CLI…) is a brain with no provider
    # model at all. Checked only on default_model, setup stayed on this step after "Use it".
    try:
        from . import executors
        eng = executors.resolve_engine(cfg)
    except Exception:
        eng = "aria"
    if eng != "aria":
        title = next((e.get("title") for e in executors.EXECUTOR_CATALOGUE if e.get("id") == eng), eng)
        return True, str(title or eng)
    m = (cfg.get("default_model") or "").strip()
    if m and cfg.get("_tenant"):
        # an Isolated Tenant starts with none of the machine's keys: a model name it inherited is
        # a brain only once its own provider has a key (or needs none)
        prov = m.split("/", 1)[0]
        p = (cfg.get("providers") or {}).get(prov) or {}
        if prov in ("ollama", "custom") or p.get("api_key"):
            return True, m
        m = ""
    if m:
        return True, m
    for name, p in (cfg.get("providers") or {}).items():
        if isinstance(p, dict) and p.get("enabled") and p.get("api_key"):
            return True, f"{name} configured, no default model picked"
    return False, ""


DEFAULT_NAME = "Bento"


def _confirmed(cfg: dict) -> set:
    return set((cfg.get("onboarding") or {}).get("confirmed") or [])


def _named(cfg: dict) -> tuple[bool, str]:
    n = (cfg.get("agent_name") or "").strip()
    # "Aria" is the shipped default, so it is not evidence that anybody chose it —
    # but it is a perfectly good name, and pressing Save on it IS choosing it. Config
    # alone cannot tell "never touched" from "looked at it and kept it", which is the
    # same blind spot `skipped` exists for, so it is recorded the same way.
    #
    # Without this the step was a dead end you could only leave by disliking the
    # default: Save wrote the name, the probe still said todo, the arc did not
    # advance, and nothing on screen said why.
    return (bool(n) and (n != DEFAULT_NAME or "name" in _confirmed(cfg))), n


def state(cfg: dict, store=None, show_all: bool = False) -> dict:
    """The steps of this setup, and whether the machine already satisfies each.

    Probed, never remembered — see rule 1 in the module docstring. The only stored
    things are which steps were deliberately SKIPPED and the first step's answer,
    because "I do not want a channel" and "one agent is enough" are decisions the
    machine cannot infer by looking at itself.

    `show_all` shows every step, not only the ones the first answer kept (`plan`); the
    steps left out are listed in `more` either way, so a surface can offer them.
    """
    skipped = set((cfg.get("onboarding") or {}).get("skipped") or [])
    keep = plan(cfg)
    out, done_ids = [], set()
    order = {sid: i for i, sid in enumerate(keep)}

    def probe(sid: str) -> tuple[str, str]:
        if sid == "shape":
            sh = shape_of(cfg)
            if not sh:
                return "todo", ""
            return "done", ("one agent" if sh["shape"] == "one" else "a company") + (
                f" · {sh['use']}" if sh["use"] else "") + (" · its own screen" if sh["screen"] else "")
        if sid == "company":
            try:
                from . import company as companymod
                depts = companymod.departments(cfg, store) if store is not None else []
            except Exception:
                depts = []
            names = [d["name"] for d in depts]
            if not names:
                return "todo", ""
            return "done", (f"{len(names)} departments · " if len(names) > 1 else "") + \
                ", ".join(names[:3]) + ("…" if len(names) > 3 else "")
        if sid == "name":
            ok, n = _named(cfg)
            return ("done", n) if ok else ("todo", "")
        if sid == "model":
            ok, d = _has_model(cfg)
            return ("done", d) if ok else ("todo", "")
        if sid == "outcome":
            o = outcome_of(cfg)
            words = {"goal": "a goal", "project": "a project", "app": "an app", "company": "a company", "ask": "asked it", "look": "a look around"}
            return ("done", words[o["kind"]] + (f": {o['text'][:60]}" if o["text"] else "")) if o else ("todo", "")
        if sid == "goal":
            try:
                from . import goals as goalsmod
                rows = goalsmod.listing(store) if store is not None else []
            except Exception:
                rows = []
            return ("done", ", ".join(g["title"] for g in rows[:3])) if rows else ("todo", "")
        if sid == "project":
            try:
                from . import projects as projectsmod
                rows = projectsmod.load_all()
            except Exception:
                rows = []
            return ("done", ", ".join(p.get("title") or p["name"] for p in rows[:3])) if rows else ("todo", "")
        if sid == "fork":
            # Evidence: a fork records a pin under registry.agents (whom I took
            # from), so the step is done exactly when an import ever happened.
            pins = (cfg.get("registry") or {}).get("agents") or {}
            return ("done", ", ".join(sorted(pins)[:3])) if pins else ("todo", "")
        if sid == "app":
            # Evidence, like every other step: an app exists because one was built.
            # Nothing ships pre-installed in `user_apps`, so any row here is theirs.
            names = [a["name"] for a in _list(store, "list_apps") if a.get("name")]
            return ("done", ", ".join(names[:3])) if names else ("todo", "")
        if sid == "agent":
            names = [s["name"] for s in _list(store, "list_subagents")
                     if not s.get("builtin")]
            return ("done", ", ".join(names[:3])) if names else ("todo", "")
        if sid == "flow":
            # The shipped `daily-briefing` does not count, the same way the shipped
            # researcher/writer do not: a step ticked by something the installer put
            # there teaches nothing and skips the one moment that explains flows.
            names = [f["name"] for f in _list(store, "list_flows") if not f.get("builtin")]
            return ("done", ", ".join(names[:3])) if names else ("todo", "")
        if sid == "schedule":
            n = sum(1 for t in _list(store, "list_tasks") if t.get("enabled"))
            return ("done", f"{n} scheduled") if n else ("todo", "")
        if sid == "channel":
            live = _live_channels(cfg)
            return ("done", ", ".join(live)) if live else ("todo", "")
        if sid == "account":
            # Probed like everything else: accounts exist or they do not. A machine
            # that finished setup before the step was required keeps working without
            # one; a new setup can't finish until it has one (needs_account).
            try:
                from . import users as usersmod
                people = usersmod.list_users()
            except Exception:
                people = []
            if not people:
                return "todo", ""
            return "done", ", ".join(u["name"] for u in people[:3])
        if sid == "crew":
            # Evidence: an office somebody saved (the step, the Office's designer, the
            # agent's set_office or `bento office` — any of them counts).
            of = cfg.get("office") or {}
            if not of:
                return "todo", ""
            try:
                from . import office as officemod
                cur = officemod.current(cfg)
                return "done", f"{cur['name']} · {officemod.STYLES[cur['style']]['label']}"
            except Exception:
                return "done", "set"
        if sid == "screen":
            f = cfg.get("face") if isinstance(cfg.get("face"), dict) else {}
            if "kiosk" not in f:
                return "todo", ""
            from . import face as facemod
            return "done", ("kiosk" if f.get("kiosk") else "desktop") + (
                " · one agent" if facemod.buddy(cfg) else "")
        if sid == "voice":
            from . import face as facemod
            h = facemod.heard(cfg)
            # a person who is not an admin cannot test the machine's wake word, and proves
            # the same thing with their own voice print (voiceprint.py)
            vp = False
            try:
                from . import users as usersmod, voiceprint
                vp = voiceprint.enrolled(usersmod.home_for(usersmod.current() or ""))
            except Exception:
                vp = False
            if h:
                return "done", f"heard “{h.get('word') or ''}”" + (" · voice print saved" if vp else "")
            return ("done", "voice print saved") if vp else ("todo", "")
        if sid == "registry":
            try:
                from . import registryhub
                st = registryhub.status()
            except Exception:
                return "todo", ""
            if st.get("registered"):
                return "done", f"publishing as {st.get('handle') or st.get('email')}"
            return ("todo", "signed in, not registered yet") if st.get("signed_in") else ("todo", "")
        if sid == "copy":
            try:
                from . import users as usersmod
                if usersmod.enabled() and not usersmod.is_admin(usersmod.current() or ""):
                    return "done", "the machine's admin keeps its copies"
                from . import offsite
                ok, words = offsite.done(cfg=cfg)
            except Exception:
                ok, words = False, ""
            return ("done", words) if ok else ("todo", "")
        if sid == "look":
            d = cfg.get("desktop") or {}
            if d.get("wallpaper_preset") or d.get("theme") or "voice_tts" in d:
                return "done", d.get("theme") or d.get("wallpaper_preset") or "set"
            return "todo", ""
        return "todo", ""

    more = []
    for s in STEPS:
        status, detail = probe(s.id)
        if status == "todo" and s.id in skipped:
            status = "skipped"
        d = s.as_dict(status, detail)
        d["extra"] = s.id not in keep
        if d["extra"]:
            more.append({"id": s.id, "title": s.title, "status": status, "detail": detail})
            if not show_all:
                continue
        if status == "done":
            done_ids.add(s.id)
        out.append(d)

    if not show_all and not cfg.get("setup_complete"):
        out.sort(key=lambda d: order.get(d["id"], 99))

    # A step whose prerequisite is not met is not offered as the next thing to do —
    # "build a flow" before there is an agent is a dead end with a confusing error.
    # A prerequisite this setup left out does not block: one agent schedules a
    # mission without building a specialist first (a mission brings its own people).
    for d in out:
        d["needs"] = [n for n in d["needs"] if n in keep or show_all]
        d["blocked"] = [n for n in d["needs"] if n not in done_ids]
    # Said by name wherever it is shown: "needs model" is a word from in here.
    # The account comes before anything else: until it exists every other step waits on it.
    if "account" in keep and "account" not in done_ids and needs_account(cfg):
        for d in out:
            if d["id"] != "account" and "account" not in d["blocked"]:
                d["blocked"] = ["account"] + d["blocked"]
    for d in out:
        d["waits"] = waits_words(d["blocked"])

    # the count is this setup's steps, so "4 of 8" means what it says
    mine = [d for d in out if not d["extra"]]
    remaining = [d for d in mine if d["status"] == "todo" and not d["blocked"]]
    return {"steps": out,
            "next": remaining[0]["id"] if remaining else "",
            "done": sum(d["status"] == "done" for d in mine), "total": len(mine),
            "complete": bool(cfg.get("setup_complete")),
            "shape": shape_of(cfg), "outcome": outcome_of(cfg), "more": more,
            # every step of this setup either done or deliberately skipped
            "finished": all(d["status"] != "todo" for d in mine),
            # no account yet: the wizard can't be left until it is made (Finish later comes after)
            "needs_account": "account" in keep and "account" not in done_ids and needs_account(cfg)}


#: Steps a machine that finished setup is offered once, after the update that brought
#: them. Asked for as "the registry login should be given at the time of initial setup or
#: upgrading; it should show immediately after upgrade". A new machine meets them in the
#: arc itself; this is for the machines that walked the arc before the step existed.
NEWS = ("registry",)


def news(cfg: dict, store=None) -> list[dict]:
    """The NEWS steps still to do here and not offered yet, as `state()` draws them.

    Empty until setup is complete (the arc asks), and a step that is done, skipped or
    already offered once is never offered again: a prompt after every restart would be
    one people learn to close."""
    if not (cfg or {}).get("setup_complete"):
        return []
    seen = set(((cfg or {}).get("onboarding") or {}).get("news_seen") or [])
    steps = state(cfg, store, show_all=True)["steps"]
    return [d for d in steps if d["id"] in NEWS and d["id"] not in seen
            and d["status"] == "todo"]


def news_seen(cfg: dict, step_id: str) -> dict:
    """Write down that a NEWS step was offered, whatever the answer was."""
    if step_id not in NEWS:
        raise ValueError(f"'{step_id}' is not a step offered after an update")
    ob = cfg.setdefault("onboarding", {})
    ob["news_seen"] = sorted(set(ob.get("news_seen") or []) | {step_id})
    return {"ok": True, "news_seen": ob["news_seen"]}


def _count(store, table: str) -> int:
    if store is None:
        return 0
    try:
        return store.db.execute(f"select count(*) c from {table}").fetchone()["c"]
    except Exception:
        return 0


def _list(store, method: str) -> list:
    if store is None:
        return []
    try:
        return getattr(store, method)() or []
    except Exception:
        return []


def _live_channels(cfg: dict) -> list[str]:
    """Channels that would actually carry a message right now.

    Configured and working are different things, and the step is about the second:
    a bot token with nobody paired reaches no one.
    """
    live = []
    tg = cfg.get("telegram") or {}
    if tg.get("enabled") and tg.get("bot_token") and tg.get("owner_chat_id"):
        live.append("Telegram")
    try:
        from . import whatsapp as wamod
        wa = wamod.conf(cfg)
        if wa.get("enabled") and wa.get("owner_wa_id"):
            live.append("WhatsApp")
    except Exception:
        pass
    return live


# ---------------------------------------------------------------------------
# Decisions the machine cannot infer
# ---------------------------------------------------------------------------

def skip(cfg: dict, step_id: str) -> dict:
    """Record that a step was deliberately passed over.

    Stored rather than probed because it is the one thing looking at the machine
    cannot tell you: an unpaired channel and a channel somebody decided against
    look identical from here.
    """
    if step_id not in BY_ID:
        raise ValueError(f"no onboarding step '{step_id}'")
    if not BY_ID[step_id].optional:
        raise ValueError(f"'{BY_ID[step_id].title}' is not optional — the machine "
                         f"cannot work without it")
    ob = cfg.setdefault("onboarding", {})
    ob["skipped"] = sorted(set(ob.get("skipped") or []) | {step_id})
    return {"ok": True, "skipped": ob["skipped"]}


def unskip(cfg: dict, step_id: str) -> dict:
    """Coming back to a step you skipped. Re-running setup should offer it again."""
    ob = cfg.setdefault("onboarding", {})
    ob["skipped"] = [s for s in (ob.get("skipped") or []) if s != step_id]
    return {"ok": True, "skipped": ob["skipped"]}


def confirm(cfg: dict, step_id: str) -> dict:
    """Record that a step's CURRENT state is what the user wants.

    The sibling of `skip`, for the opposite answer. `skip` says "not this, ever";
    this says "yes, exactly what is already there" — and it is needed for the same
    reason: some steps are satisfied by a value the machine cannot distinguish from
    the one it shipped with.

    Only the name step reads it today. Kept general rather than a `name_confirmed`
    boolean because the shape recurs the moment any other step has a usable default.
    """
    if step_id not in BY_ID:
        raise ValueError(f"no onboarding step '{step_id}'")
    ob = cfg.setdefault("onboarding", {})
    ob["confirmed"] = sorted(set(ob.get("confirmed") or []) | {step_id})
    return {"ok": True, "confirmed": ob["confirmed"]}


def restart(cfg: dict) -> dict:
    """Walk the whole arc again without wiping anything.

    Deliberately NOT a factory reset: "run setup again" almost always means "I want
    to change something and I do not remember where it lives", and answering that
    by deleting their memory would be a catastrophe with a friendly button.
    """
    ob = cfg.setdefault("onboarding", {})
    ob["skipped"] = []
    # Confirmations go too, for the same reason skips do: walking the arc again means
    # being asked again. Leaving them would tick the name step from a decision made
    # on a machine the user is now deliberately reconsidering.
    ob["confirmed"] = []
    ob["news_seen"] = []
    # and the first question is asked again: "walk me through it" may well mean "I
    # want a company now", and the old answer would hide the steps for it
    for k in ("shape", "use", "screen", "outcome"):
        ob.pop(k, None)
    cfg["setup_complete"] = False
    return {"ok": True}


# ---------------------------------------------------------------------------
# What each step actually creates
# ---------------------------------------------------------------------------

#: The specialist offered at the "build an agent" step. One, not a menu: the point
#: of the step is to see an agent exist and answer, and three choices at that moment
#: is a decision nobody has the context to make yet. It is editable immediately after.
STARTER_AGENT = {
    "name": "researcher-plus",
    "soul": "You research. Gather real information with your tools, verify it against "
            "a second source where you can, and return a dense, sourced summary. "
            "Never pad, never invent, and say plainly when you could not find "
            "something rather than filling the gap.",
    "tools": ["fetch_url", "read_file", "list_dir", "recall", "kg_query", "save_report"],
    "max_steps": 14, "max_seconds": 420, "autonomy_cap": "balanced",
}

#: The app offered at the "build something you can open" step IN A TERMINAL.
#:
#: The desktop hands this step to App Studio and lets you watch the agent write the
#: thing from a sentence, which is the better lesson. Over SSH there is no Studio and
#: no preview to watch, so the terminal offers a real, finished app instead — it
#: needs no model, no key and no network, and the step's promise ("an app with your
#: name on it") is kept either way. That is the three-faces rule working: the same
#: step, honestly different where the surface differs.
STARTER_APP = {
    "name": "Scratchpad",
    "description": "Notes that survive a reload, with a word count.",
    "html": """<div class="sp">
  <div class="spread"><h2>Scratchpad</h2><span class="badge" id="s">saved</span></div>
  <textarea id="pad" placeholder="Type. It saves itself."></textarea>
  <div class="spread muted"><span id="w">0 words</span><span id="c">0 characters</span></div>
</div>
<style>
  .sp{display:flex;flex-direction:column;gap:10px;height:100%;padding:14px;box-sizing:border-box}
  .sp textarea{flex:1;width:100%;resize:none;font:14px/1.6 ui-monospace,monospace}
</style>
<script>
  const pad=document.getElementById('pad'), s=document.getElementById('s');
  const count=()=>{const t=pad.value;
    document.getElementById('w').textContent=appFmt.num(t.trim()?t.trim().split(/\\s+/).length:0)+' words';
    document.getElementById('c').textContent=appFmt.num(t.length)+' characters'};
  // appData is the app's own private store. set() takes the whole object.
  (async()=>{const d=await appData.get();pad.value=(d&&d.text)||'';count()})();
  let t=null;
  pad.addEventListener('input',()=>{count();s.textContent='saving';s.className='badge';
    clearTimeout(t);t=setTimeout(async()=>{await appData.set({text:pad.value});
      s.textContent='saved';s.className='badge ok'},400)});
</script>""",
}


def crew(cfg: dict, store, style: str = "", name: str = "") -> dict:
    """The crew step's work, for the wizard and `bento setup` alike: every character
    generated and stored (avatars.ensure — you, your agent, each specialist), and the
    office created in the chosen style with its name on the door. The caller saves
    config. Returns the office view and the people, so both faces can show them."""
    from . import avatars, office
    people = avatars.ensure(store, cfg)
    patch = {"style": style or office.DEFAULT_STYLE}
    if name:
        patch["name"] = name
    office.save(cfg, store, patch)
    return {"office": office.view(cfg, store),
            "people": [{"key": p["key"], "label": p["label"], "about": p.get("about", "")}
                       for p in people]}


def starter_app(store) -> dict:
    """The app to create, under a name nothing else is using."""
    d = dict(STARTER_APP)
    base, n = d["name"], 2
    existing = {a.get("name") for a in _list(store, "list_apps")}
    while d["name"] in existing:
        d["name"] = f"{base} {n}"
        n += 1
    return d


#: The flow offered at the "give it a mission" step. Its roster is whatever the
#: previous step created, so the two steps visibly connect.
STARTER_FLOW = {
    "name": "first-flow",
    "description": "Look something up properly and write it down.",
    "mission": "Research the topic the user names and produce a short, sourced "
               "briefing on it. Check what you already know about them with `recall` "
               "first so it is written for this person. Verify before you write — an "
               "unsourced claim is worse than a shorter page. Finish by calling "
               "`save_report` with the result; do not stop having only gathered "
               "material.",
    "permissions": {"tools": ["fetch_url", "save_report", "recall", "kg_query"],
                    "net": ["*"], "memory": "read-space"},
    "sinks": [{"kind": "report"}],
}


def starter_agent(store) -> dict:
    """The agent definition to create, with a name nothing else is using."""
    d = dict(STARTER_AGENT)
    base = d["name"]
    n = 2
    while store is not None and store.get_subagent(d["name"]):
        d["name"] = f"{base}-{n}"
        n += 1
    return d


def starter_flow(store, roster: list) -> dict:
    """The flow definition to create, rostered with the agents that exist."""
    d = dict(STARTER_FLOW)
    d["roster"] = [{"subagent": r, "why": "researches and writes the briefing"}
                   for r in roster[:2]]
    base = d["name"]
    n = 2
    while store is not None and store.get_flow(d["name"]):
        d["name"] = f"{base}-{n}"
        n += 1
    return d
