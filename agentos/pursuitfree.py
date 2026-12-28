"""A mission works freely inside its limits: one yes when it starts, instead of one for every step.

Asked for as "when I am running it in claude code, or agents like agy or codex then we should only put the
limits on the mission execution". A mission reads the web while it studies, so everything it did afterwards
counted as done after outside content, and each calculation stopped for a person: a script that only opened a
CSV asked, eighteen lines at a time. The limits were agreed when it started. Inside them nothing should ask.

What the yes covers, and what it never does:
- **Code**, by any of its people. Where the sealed sandbox works it runs there: no internet, and files change
  only in the sandbox's folder. Where the sandbox can't start, only if the person also said it may run with
  their own access (`open`), and then only code that doesn't read as deleting, installing, needing an
  administrator, running other programs, touching keys or Bento's data, or going online. That is read from
  its text and is said to be a reading.
- **Never what leaves this computer.** Posts, messages, orders and changes in a connected service are held for
  the person or for a yes they gave in advance with amounts (pursuit.held, pursuitallow.py), as before.
- Everything else in the gate still decides: a deny row, ethics, protected files, hands, the speed limit.

It is one grant on that one flow, written by the person (the start screen, the mission's page, an approval
card, `bento mission free`), taken back there or in Permissions, and gone when the mission ends. No agent
tool writes one. No HTTP and no asyncio."""
from __future__ import annotations

ACTION = "mission.free"
#: With no sandbox, code that reads as one of these still asks.
STOPS = ("deletes files", "installs software", "needs administrator rights", "runs other programs",
         "touches passwords, keys or tokens", "reaches Bento's own data", "connects to the internet")
RULE = "mission-free"
WORDS = "You let this mission work without asking, inside its limits"


#: What may be saved in the mission's own folder under this yes: scripts, which only run through the steps judged above.
SAVES = "write_file"


def _ref(flow: str) -> str:
    return f"mission:{flow}"


def gap(cfg: dict) -> str:
    """Why its code can't run sealed on this computer ('' when it can)."""
    from . import tools
    return tools.jail_gap(cfg) or tools.sealed_gap(cfg)


def rows(store, flow: str) -> list[dict]:
    return [g for g in store.list_grants("*") if g.get("action") == ACTION and str(g.get("resource") or "").startswith(f"flow:{flow}")
            and str(g["resource"])[5:] in (flow, flow + "#open")]


def on(store, flow: str, open_: bool = False, via: str = "its page") -> None:
    off(store, flow)
    store.add_grant("*", "*", ACTION, f"flow:{flow}" + ("#open" if open_ else ""), effect="allow", source="user", source_ref=_ref(flow),
                    note=f"It works inside its limits without asking, from {via}" + (". Its code runs with your own access" if open_ else ""))


def off(store, flow: str) -> int:
    gs = rows(store, flow)
    for g in gs:
        store.revoke_grant(g["id"])
    return len(gs)


def state(cfg: dict, store, flow: str) -> dict:
    """How it stands, in the words the page, the start screen and the terminal show."""
    gs, why = rows(store, flow), gap(cfg)
    is_on, is_open = bool(gs), any(str(g["resource"]).endswith("#open") for g in gs)
    # a mission whose sandbox works is asked nothing; one that needs the wider yes says so
    return {"on": is_on, "open": is_open, "sealed": not why, "asks": bool(not is_on or (why and not is_open)), "gap": why, "words": covers(not why, is_on and is_open)}


def brief(cfg: dict, store, flow: str) -> str:
    """What whoever does the step should know about code, so a script isn't written to fetch a page it can't reach."""
    s = state(cfg, store, flow)
    keep = "Code you will run again goes in a saved script with inputs (save_script, run_script). "
    if s["on"] and s["sealed"]:
        return keep + "Code here has no internet: look things up with the web tools first, and hand it the numbers or a file. "
    return keep


def covers(sealed: bool, open_: bool = True) -> str:
    """What the yes means on this computer, in one or two short sentences."""
    if sealed:
        return "It saves scripts in its own folder and runs them without asking, with no internet and only in that folder."
    return ("It saves scripts in its own folder and runs them without asking, with your own access, because the sandbox can\u2019t start here. "
            "Code that reads as deleting, installing, going online or touching keys still asks.")


def allows(store, matching, principal, ctx: dict, cfg: dict) -> str:
    """'' (this step still asks), 'sealed' or 'open'. `matching` is the gate's own reader of grants."""
    from .policy import SEALABLE_TOOLS, code_reads_as
    flow, tool = str(ctx.get("flow") or ""), ctx.get("tool") or ""
    if not flow or tool not in (*SEALABLE_TOOLS, SAVES) or principal.kind not in ("flow", "subagent"):
        return ""
    if tool == SAVES and not own_script(cfg, store, flow, ctx.get("args") or {}):
        return ""
    gs = matching(principal, ACTION, f"flow:{flow}") + matching(principal, ACTION, f"flow:{flow}#open")
    if not gs or any(g.get("effect") == "deny" for g in gs):
        return ""
    if tool == SAVES:
        return "saved"                    # nothing runs: the step that runs it is judged on what the file says then
    from . import tools
    args, base = ctx.get("args") or {}, tools.run_folder(cfg)
    if not gap(cfg):
        return "" if code_reads_as(tool, args, base) else "sealed"
    if not any(str(g["resource"]).endswith("#open") for g in gs):
        return ""
    return "" if code_reads_as(tool, args, base, STOPS) else "open"


def own_script(cfg: dict, store, flow: str, args: dict) -> bool:
    """Whether this saves a script in the one folder this mission has for itself."""
    from . import pursuit, scriptwords
    from .policy import _fs_real
    path = str((args or {}).get("path") or "")
    if not scriptwords.is_script(path):
        return False
    return pursuit.own_folder(cfg, store, flow, _fs_real(f"fs:{path}", (cfg or {}).get("workspace", ""))[3:], scriptwords.SUFFIXES)


def offer(principal, ctx: dict, cfg: dict, store) -> dict | None:
    """The approval card's button, on a step this yes would have covered."""
    from .policy import SEALABLE_TOOLS, code_reads_as
    flow, tool = str(ctx.get("flow") or ""), ctx.get("tool") or ""
    if not flow or tool not in (*SEALABLE_TOOLS, SAVES) or principal.kind not in ("flow", "subagent"):
        return None
    if tool == SAVES and not own_script(cfg, store, flow, ctx.get("args") or {}):
        return None
    from . import pursuit, tools
    p = pursuit.by_flow(store, flow)
    why = gap(cfg)
    if not p or p["state"] != "active" or tool != SAVES and code_reads_as(tool, ctx.get("args") or {}, tools.run_folder(cfg), STOPS if why else None):
        return None
    return {"principal_kind": "*", "principal_id": "*", "action": ACTION, "resource": f"flow:{flow}" + ("#open" if why else ""),
            "asker_kind": principal.kind, "asker_id": principal.id, "mission": p["title"], "flow": flow, "open": bool(why),
            "label": "Don\u2019t ask again in this mission", "note": covers(not why)}
