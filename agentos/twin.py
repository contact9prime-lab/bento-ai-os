"""The lead's other self: the same soul, memory and company, answering on another agent CLI.

Asked for as "can a lead agent also have an alter-ego, so one lead runs on both Claude Code and
Codex CLI", and the owner chose all four uses: a second opinion, work handed to it, addressed by
name, and taking over when the lead's brain is down.

It is built on the rails that already exist, so it has no permission model of its own:

- **It is a specialist made on the fly** (`defn`), never a stored row: its soul is the lead's soul
  read each time, its model is pinned to the chosen CLI, and it runs through `run_subagent`, the
  gate and the ledger like any specialist. Its principal is `subagent/<name>`, so what a specialist
  may not do (hand work on, huddle, define flows) it may not do either.
- **Addressed by name** through `fabric.parse_mention`, so Chat, the TUI, Telegram and WhatsApp
  reach it through one door; **handed work** through `delegate`, which finds it the same way.
- **A second opinion is a hand-over too**: `@both …` (or every question, when the person chose so)
  tells the lead to give the same question to its twin with `delegate`, then put both answers side
  by side. The twin's whole answer is in the step list, so nothing is paraphrased away.
- **Takes over when down** by standing first in `fallback.chain`, ahead of the saved fallbacks.

No HTTP and no asyncio: `bento twin` reads and writes the same setting with the server down.
"""
from __future__ import annotations

import re

KEY = "twin"
OPINION = ("asked", "always")
# what the twin may use: the lead's everyday reach, nothing that reconfigures the machine
TOOLS = ("read_file", "write_file", "edit_file", "list_dir", "search_files", "fetch_url", "web_search",
         "run_python", "run_command", "recall", "remember", "kg_query", "save_report", "show_scene")
BOTH = re.compile(r"^\s*@both\b[\s,:]*", re.I)


def conf(cfg: dict) -> dict:
    """The setting, read field by field: {} when there is no twin."""
    t = (cfg or {}).get(KEY) or {}
    if not isinstance(t, dict) or not t.get("engine"):
        return {}
    return {"engine": str(t["engine"]), "model": str(t.get("model") or ""),
            "name": str(t.get("name") or ""),
            "opinion": t.get("opinion") if t.get("opinion") in OPINION else "asked",
            "fallback": bool(t.get("fallback", True))}


def _short(engine: str) -> str:
    """"Codex CLI" → "Codex", "Claude Code" → "Claude": the first word of the CLI's title."""
    from . import executors
    words = re.sub(r"[^A-Za-z0-9]+", " ", str(executors.EXECUTORS_BY_ID.get(engine, {}).get("title")
                                                 or engine)).split()
    return words[0] if words else engine


def name(cfg: dict) -> str:
    """The twin's name, as it is addressed: the lead's name and its CLI ("Bento-Codex")."""
    t = conf(cfg)
    if not t:
        return ""
    if t["name"]:
        return re.sub(r"[^A-Za-z0-9_-]", "", t["name"])[:40]
    lead = re.sub(r"[^A-Za-z0-9_-]", "", str(cfg.get("agent_name") or "Bento")) or "Bento"
    return f"{lead}-{_short(t['engine'])}"[:40]


def is_name(cfg: dict, who: str) -> bool:
    n = name(cfg)
    return bool(n) and str(who or "").strip().lstrip("@").lower() == n.lower()


def title(cfg: dict) -> str:
    from . import executors
    t = conf(cfg)
    return str(executors.EXECUTORS_BY_ID.get(t.get("engine", ""), {}).get("title") or t.get("engine") or "")


def defn(cfg: dict, store=None) -> dict | None:
    """The twin as a specialist, made from the lead each time it is asked for."""
    t = conf(cfg)
    if not t:
        return None
    from . import config as cfgmod
    from . import tools as toolsmod
    lead = str(cfg.get("agent_name") or "Bento")
    try:
        soul = cfgmod.load_soul()[:3000]
    except Exception:
        soul = ""
    known = {s["name"] for s in toolsmod.TOOL_SCHEMAS}
    return {"name": name(cfg), "twin": True, "builtin": False,
            "soul": (f"You are {lead}'s other self: the same person's lead agent, with the same memory "
                     f"and company, answering on {title(cfg)}. Answer as {lead} would, in your own "
                     f"judgement; when asked for a second opinion, give yours, not a guess at theirs."
                     + (f"\n\n{lead}'s soul, in the person's words: {soul}" if soul else "")),
            "model": f"{t['engine']}/{t['model'] or 'default'}",
            "tools": [x for x in TOOLS if x in known], "skills": [], "max_steps": 25,
            "memory_scope": "inherit"}


def brain(cfg: dict) -> dict | None:
    """The twin as a brain the lead's turn can fall back to ({executor, model})."""
    t = conf(cfg)
    if not t or not t["fallback"]:
        return None
    return {"executor": t["engine"], "model": t["model"]}


def problem(cfg: dict, engine: str, model: str = "") -> str:
    """Why this can't be the twin ('' when it can): a CLI Bento drives, installed, switched on,
    able to take Bento's tools, and not the lead's own brain."""
    from . import executors
    engine = (engine or "").strip()
    if engine not in executors.DRIVEN:
        names = ", ".join(executors.EXECUTORS_BY_ID.get(e, {}).get("title", e) for e in executors.DRIVEN)
        return f"the other self runs on an agent CLI Bento drives: {names}"
    if executors.switched_off(cfg, engine):
        return f"{executors.EXECUTORS_BY_ID.get(engine, {}).get('title', engine)} is switched off here"
    if engine not in executors.MCP_ENGINES:
        return "that CLI can't be given Bento's tools, so it can't work as your agent"
    if not executors.probe(engine).get("installed"):
        return (f"{executors.EXECUTORS_BY_ID.get(engine, {}).get('title', engine)} isn't installed on "
                f"this machine")
    if engine == executors.resolve_engine(cfg):
        return "that's your agent's own brain already: pick another CLI for its other self"
    if model and model != "default" and model not in [m for m, _ in executors.AGENT_MODELS.get(engine, ())]:
        return f"{model} isn't one of the models Bento offers for that CLI"
    return ""


def set_twin(cfg: dict, engine: str = "", model: str = "", opinion: str = "asked",
             fallback: bool = True, nm: str = "") -> dict:
    """Write the setting (engine '' removes the twin). Raises ValueError with the sentence."""
    if not engine:
        cfg.pop(KEY, None)
        return {}
    why = problem(cfg, engine, model)
    if why:
        raise ValueError(why)
    if nm and not re.fullmatch(r"[A-Za-z][A-Za-z0-9_-]{1,39}", nm):
        raise ValueError("a name is a word of letters, numbers, - and _ (2 to 40)")
    cfg[KEY] = {"engine": engine, "model": "" if model == "default" else model,
                "opinion": opinion if opinion in OPINION else "asked",
                "fallback": bool(fallback), "name": nm}
    return conf(cfg)


def wants_opinion(cfg: dict, text: str) -> tuple[bool, str]:
    """(asked for both of you, the text without '@both'). Every question asks when the person
    chose `always`; a message addressed to somebody by name is theirs, never both."""
    if not conf(cfg):
        return False, text
    m = BOTH.match(text or "")
    if m:
        return True, (text or "")[m.end():]
    if conf(cfg)["opinion"] == "always" and not (text or "").lstrip().startswith("@"):
        return True, text
    return False, text


def opinion_note(cfg: dict, tool_prefix: str = "") -> str:
    """What the lead is told when both of you should answer: hand the same question to the twin
    first, then answer, then say where you agree and differ."""
    n = name(cfg)
    return (f"[The person wants both of you on this: before you answer, hand the same question, "
            f"word for word with what it needs from this chat, to your other self with "
            f"{tool_prefix}delegate(subagent=\"{n}\", task=…). Then give your own answer, show "
            f"{n}'s beside it under its name, and end with a short part headed \"Where we agree "
            f"and differ\". Don't change what {n} said.]\n\n")


def lead_note(cfg: dict, prefix: str = "mcp__bento__") -> str:
    """The lead's paragraph about its twin (both leads' context, after the team): who it is,
    and the two ways to use it."""
    n = name(cfg)
    if not n:
        return ""
    return (f"\n\nYOUR OTHER SELF. {n} is you, on {title(cfg)}: the same soul, memory and company. "
            f"Hand it work with {prefix}delegate(subagent=\"{n}\", task=…) as you would a specialist, "
            f"for example a part you want done in parallel or by the other model. When the person "
            f"wants a second opinion, give it the same question and show both answers.")


def words(cfg: dict) -> str:
    """One line for Settings and the CLI."""
    t = conf(cfg)
    if not t:
        return "No other self. Your agent answers on one brain."
    return (f"{name(cfg)} answers on {title(cfg)}" + (f" ({t['model']})" if t["model"] else "")
            + ("; a second opinion on every question" if t["opinion"] == "always"
               else "; a second opinion when you start with @both")
            + ("; it takes over when your agent's brain is down" if t["fallback"] else "") + ".")
