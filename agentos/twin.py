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


MAX_SELVES = 3        # every self asked for a second opinion is a whole model turn
MAX_BACKUPS = 2      # brains a self answers on, in order, when its own CLI can't run here


def _pins(items) -> list[str]:
    out = []
    for x in list(items or [])[:MAX_BACKUPS]:
        x = str(x or "").strip()[:160]
        if x and x not in out:
            out.append(x)
    return out


def conf(cfg: dict) -> dict:
    """The setting, read field by field: {} when there is no twin. `more` are the other selves
    after the first (asked for as "add multiple folks so it would work like a democracy at the
    leadership"), each with its own backups."""
    t = (cfg or {}).get(KEY) or {}
    if not isinstance(t, dict) or not t.get("engine"):
        return {}
    more = []
    for m in list(t.get("more") or [])[:MAX_SELVES - 1]:
        if isinstance(m, dict) and m.get("engine"):
            more.append({"engine": str(m["engine"]), "model": str(m.get("model") or ""),
                         "name": str(m.get("name") or ""), "backups": _pins(m.get("backups"))})
    return {"engine": str(t["engine"]), "model": str(t.get("model") or ""),
            "name": str(t.get("name") or ""),
            "opinion": t.get("opinion") if t.get("opinion") in OPINION else "asked",
            "fallback": bool(t.get("fallback", True)), "backups": _pins(t.get("backups")),
            "more": more}


def _short(engine: str) -> str:
    """"Codex CLI" → "Codex", "Claude Code" → "Claude": the first word of the CLI's title."""
    from . import executors
    words = re.sub(r"[^A-Za-z0-9]+", " ", str(executors.EXECUTORS_BY_ID.get(engine, {}).get("title")
                                                 or engine)).split()
    return words[0] if words else engine


def _name_of(cfg: dict, s: dict) -> str:
    if s.get("name"):
        return re.sub(r"[^A-Za-z0-9_-]", "", s["name"])[:40]
    lead = re.sub(r"[^A-Za-z0-9_-]", "", str(cfg.get("agent_name") or "Bento")) or "Bento"
    return f"{lead}-{_short(s['engine'])}"[:40]


def selves(cfg: dict) -> list[dict]:
    """Every other self, the first one first, each with the name it is addressed by."""
    t = conf(cfg)
    if not t:
        return []
    out, seen = [], set()
    for s in [t] + t["more"]:
        n = _name_of(cfg, s)
        if n.lower() in seen:          # two on one CLI with no names of their own
            n = f"{n}-{len(out) + 1}"[:40]
        seen.add(n.lower())
        out.append({"engine": s["engine"], "model": s["model"], "name": n, "backups": s["backups"]})
    return out


def name(cfg: dict) -> str:
    """The first other self's name, as it is addressed: the lead's name and its CLI ("Bento-Codex")."""
    ss = selves(cfg)
    return ss[0]["name"] if ss else ""


def names(cfg: dict) -> list[str]:
    return [s["name"] for s in selves(cfg)]


def is_name(cfg: dict, who: str) -> bool:
    w = str(who or "").strip().lstrip("@").lower()
    return bool(w) and any(n.lower() == w for n in names(cfg))


def title(cfg: dict, engine: str = "") -> str:
    from . import executors
    e = engine or conf(cfg).get("engine", "")
    return str(executors.EXECUTORS_BY_ID.get(e, {}).get("title") or e or "")


def defn(cfg: dict, store=None, who: str = "") -> dict | None:
    """An other self as a specialist, made from the lead each time it is asked for. `who` is
    its name (the first self when not given). Its backups are the specialist's own list, so
    fabric.agent_brain answers on the first one this machine can run when its CLI can't."""
    ss = selves(cfg)
    if not ss:
        return None
    t = next((s for s in ss if s["name"].lower() == str(who or "").lstrip("@").lower()), ss[0])
    from . import config as cfgmod
    from . import tools as toolsmod
    lead = str(cfg.get("agent_name") or "Bento")
    try:
        soul = cfgmod.load_soul()[:3000]
    except Exception:
        soul = ""
    known = {s["name"] for s in toolsmod.TOOL_SCHEMAS}
    return {"name": t["name"], "twin": True, "builtin": False,
            "soul": (f"You are {lead}'s other self: the same person's lead agent, with the same memory "
                     f"and company, answering on {title(cfg, t['engine'])}. Answer as {lead} would, in "
                     f"your own judgement; when asked for a second opinion, give yours, not a guess at theirs."
                     + (f"\n\n{lead}'s soul, in the person's words: {soul}" if soul else "")),
            "model": f"{t['engine']}/{t['model'] or 'default'}", "backups": list(t["backups"]),
            "tools": [x for x in TOOLS if x in known], "skills": [], "max_steps": 25,
            "memory_scope": "inherit"}


def brain(cfg: dict) -> dict | None:
    """The twin as a brain the lead's turn can fall back to ({executor, model})."""
    t = conf(cfg)
    if not t or not t["fallback"]:
        return None
    return {"executor": t["engine"], "model": t["model"]}


def problem(cfg: dict, engine: str, model: str = "", taken: tuple = ()) -> str:
    """Why this can't be the twin ('' when it can): a CLI Bento drives, installed, switched on,
    able to take Bento's tools, and not the lead's own brain. `taken` are the CLIs other selves
    already run on: two selves on one CLI would give one opinion twice."""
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
    if engine in taken:
        return "another of its selves already runs on that CLI"
    if model and model != "default" and model not in [m for m, _ in executors.AGENT_MODELS.get(engine, ())]:
        return f"{model} isn't one of the models Bento offers for that CLI"
    return ""


def _backups(cfg: dict, items) -> list[str]:
    """Each backup checked as an agent's pin is (fabric._check_model), refused in its sentence."""
    from . import fabric
    out = []
    for pin in _pins(items):
        out.append(fabric._check_model(cfg, pin))
    return out


def set_twin(cfg: dict, engine: str = "", model: str = "", opinion: str = "asked",
             fallback: bool = True, nm: str = "", backups=None, more=None) -> dict:
    """Write the setting (engine '' removes every other self). Raises ValueError with the
    sentence. `backups` and `more` keep what is stored when not given."""
    if not engine:
        cfg.pop(KEY, None)
        return {}
    old = conf(cfg)
    why = problem(cfg, engine, model)
    if why:
        raise ValueError(why)
    if nm and not re.fullmatch(r"[A-Za-z][A-Za-z0-9_-]{1,39}", nm):
        raise ValueError("a name is a word of letters, numbers, - and _ (2 to 40)")
    rows, taken = [], [engine]
    for m in (old.get("more", []) if more is None else list(more or []))[:MAX_SELVES - 1]:
        if not isinstance(m, dict) or not m.get("engine"):
            continue
        e = str(m["engine"])
        w = problem(cfg, e, str(m.get("model") or ""), tuple(taken))
        if w:
            raise ValueError(w)
        n = str(m.get("name") or "")
        if n and not re.fullmatch(r"[A-Za-z][A-Za-z0-9_-]{1,39}", n):
            raise ValueError("a name is a word of letters, numbers, - and _ (2 to 40)")
        taken.append(e)
        rows.append({"engine": e, "model": "" if m.get("model") == "default" else str(m.get("model") or ""),
                     "name": n, "backups": _backups(cfg, m.get("backups"))})
    cfg[KEY] = {"engine": engine, "model": "" if model == "default" else model,
                "opinion": opinion if opinion in OPINION else "asked",
                "fallback": bool(fallback), "name": nm,
                "backups": old.get("backups", []) if backups is None else _backups(cfg, backups),
                "more": rows}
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
    """What the lead is told when its selves should answer: hand the same question to each of
    them first (at once), then answer, then say where they agree and differ. With more than one
    self it is a vote: each one's pick is counted and said, and the person decides. The count is
    advice, never a decision: no security is decided by an AI (CLAUDE.md)."""
    ns = names(cfg)
    if len(ns) <= 1:
        n = ns[0] if ns else ""
        return (f"[The person wants both of you on this: before you answer, hand the same question, "
                f"word for word with what it needs from this chat, to your other self with "
                f"{tool_prefix}delegate(subagent=\"{n}\", task=…). Then give your own answer, show "
                f"{n}'s beside it under its name, and end with a short part headed \"Where we agree "
                f"and differ\". Don't change what {n} said.]\n\n")
    calls = ", ".join(f"{tool_prefix}delegate(subagent=\"{n}\", task=…)" for n in ns)
    return (f"[The person wants all of you on this, the way a leadership table would: before you "
            f"answer, hand the same question, word for word with what it needs from this chat, to "
            f"each of your other selves at once: {calls}. Then give your own answer, show each of "
            f"theirs under its name without changing it, and end with a short part headed "
            f"\"Where we agree and differ\". If the question is a choice, count who picks what, "
            f"yourself included, and say the count, for example \"2 of 3 for A\". The count is "
            f"advice: the decision is the person's.]\n\n")


def lead_note(cfg: dict, prefix: str = "mcp__bento__") -> str:
    """The lead's paragraph about its other selves (both leads' context, after the team): who
    they are, and the two ways to use them."""
    ss = selves(cfg)
    if not ss:
        return ""
    if len(ss) == 1:
        n = ss[0]["name"]
        return (f"\n\nYOUR OTHER SELF. {n} is you, on {title(cfg, ss[0]['engine'])}: the same soul, "
                f"memory and company. Hand it work with {prefix}delegate(subagent=\"{n}\", task=…) as "
                f"you would a specialist, for example a part you want done in parallel or by the other "
                f"model. When the person wants a second opinion, give it the same question and show "
                f"both answers.")
    who = "; ".join(f"{s['name']} on {title(cfg, s['engine'])}" for s in ss)
    return (f"\n\nYOUR OTHER SELVES. {who}. Each is you: the same soul, memory and company, on "
            f"another model. Hand one work with {prefix}delegate(subagent=NAME, task=…) as you would a "
            f"specialist. When the person wants everyone's view, give each the same question and show "
            f"every answer.")


def words(cfg: dict) -> str:
    """One line for Settings and the CLI."""
    t = conf(cfg)
    if not t:
        return "No other self. Your agent answers on one brain."
    ss = selves(cfg)
    many = len(ss) > 1
    who = ", ".join(f"{s['name']} on {title(cfg, s['engine'])}" + (f" ({s['model']})" if s["model"] else "")
                    for s in ss)
    return (who + (" answer" if many else " answers")
            + ((", each with an opinion on every question" if many else "; a second opinion on every question")
               if t["opinion"] == "always"
               else (", each with an opinion when you start with @both" if many
                     else "; a second opinion when you start with @both"))
            + (f"; {ss[0]['name']} takes over when your agent's brain is down" if t["fallback"] else "") + ".")
