"""What an approval says, once, for every surface that asks.

Reported with a screenshot: a long command (a heredoc, an app's whole HTML) made the
floating card taller than the screen, so Allow and Deny were below its edge and the
person could neither read what was asked nor answer it. Every surface built its own
line for the card (`JSON.stringify(args)` on the page, `json.dumps(args)[:120]` in the
TUI, `[:300]` on Telegram), so each one failed differently.

`card()` is the one answer, carried on the approval event:

- `goal` is what the agent is trying to achieve, in a sentence. When the agent said so
  in the reply that made the call, those are its words and `said` is True, and every
  surface shows them as a quote: it is the agent's claim, not a fact the gate checked.
  Otherwise it is the tool's own phrase plus the thing it acts on.
- `body` is exactly what will run or be written, in full up to `BODY_CAP`. A surface
  shows the start of it and says how much more there is. Truncating a command without
  saying so would hide the `; rm -rf ~` at the end of it, so `preview()` always says.

Stdlib only, no HTTP: the TUI, the CLI and the channels import it as they are.
"""
from __future__ import annotations

import base64
import binascii
import json
import hashlib
import re
import time

BODY_CAP = 20_000          # past this the card is not the place to read it
GOAL_MAX = 200
PREVIEW_LINES = 6
PREVIEW_CHARS = 600

# The tool's own phrase, for a call the agent did not explain. A tool missing here
# reads as its name in words ("export app to git"), which is still a sentence.
# Code nobody should have to read to answer: what it is for and what it touches is said, and the text is folded.
CODE_TOOLS = ("run_python", "run_script")
GOALS = {
    "run_command": "Run a command on this machine",
    "Bash": "Run a command on this machine",
    "write_file": "Write a file",
    "browser_click": "Click in your browser",
    "browser_type": "Type in your browser",
    "browser_key": "Press a key in your browser",
    "terminal_send": "Type into your terminal",
    "app_window_open": "Open an app in a window",
    "app_window_act": "Use an app window",
    "Write": "Write a file",
    "Edit": "Change a file",
    "edit_file": "Change a file",
    "mail_send": "Send an email",
    "create_app": "Build an app",
    "create_flow": "Set up a mission",
    "goal_save": "Keep a goal and start working on it",
    "work_on_goal": "Work on a goal by itself",
    "mission_tell": "Tell one of your missions something",
    "goal_update": "Change one of your goals",
    "project_create": "Start a project",
    "project_edit": "Change one of your projects",
    "project_push": "Save work to a project's repository",
    "project_pr": "Open a pull request on a project",
    "company_edit": "Change one of your companies",
    "schedule_change": "Change one of your schedules",
    "agent_edit": "Change one of your agents",
    "run_flow": "Run a mission now",
    "enable_flow": "Switch a mission on",
    "create_subagent": "Add a specialist to your team",
    "set_agent_brain": "Move an agent to another model",
    "delegate": "Hand work to a specialist",
    "send_files": "Send files to another team",
    "huddle": "Call a huddle with the team",
    "ask_agent": "Ask a colleague",
    "schedule_task": "Set up a schedule",
    "create_trigger": "Set up a trigger",
    "git_commit": "Commit changes",
    "git_push": "Push commits to a remote",
    "git_pull": "Pull from a remote",
    "git_clone": "Clone a repository",
    "fetch_url": "Open a web page",
    "net_connect": "Keep a connection it opened",
    "run_python": "Run Python code",
    "run_script": "Run a script your agents keep",
    "save_script": "Keep a script",
    "install_mcp_server": "Install a tool server",
    "install_skill": "Install a skill from the internet",
    "replay_recording": "Replay a recording in your browser",
    "save_recording": "Keep these browser steps as a recording",
    "flow_add_step": "Add a step to one of your flows",
    "flow_add_browser_steps": "Add what your agent did in the browser to one of your flows",
    "registry_publish": "Publish to the Bento Registry",
    "registry_install": "Install from a registry",
    "create_theme": "Change how the whole desktop looks",
    "create_theme_shell": "Draw a page over the whole desktop",
    "request_capability": "Give a department or an agent an ability it lacks",
    "open_company": "Open another of your companies",
    "new_company": "Start a new company",
    "add_to_company": "Add a person to your company",
    "add_mcp_server": "Add a tool server",
    "install_openclaw_plugin": "Install a plugin",
    "enable_openclaw_plugin": "Switch a plugin on",
    "configure_agentos": "Change a setting",
    "update_agentos": "Update this machine",
    "develop_agentos": "Change Bento itself",
    "restart_agentos": "Restart Bento",
    "update_soul": "Change how your agent thinks of itself",
    "share_folder": "Work in one of your folders",
    "tidy_folder": "Sort the files in a folder",
    "set_engine": "Change the machine's brain",
    "launch_native_app": "Open an app on this machine",
    "pool_task": "Hand work to the community",
    "train_autopilot": "Make a small model from a goal",
    "train_job": "Train a model on this machine",
    "train_datasets": "Get or write training examples",
    "llm_generate": "Use the AI",
    "appAgent": "Ask your agent",
}

# The argument that names what a tool acts on, for the goal line.
_TARGET = ("path", "file_path", "name", "url", "to", "agent", "repo", "remote", "app")


def _words(name: str) -> str:
    s = re.sub(r"([a-z])([A-Z])", r"\1 \2", re.sub(r"^mcp_+", "", str(name or "a step"))).replace("_", " ").strip()
    return s[:1].upper() + s[1:]


def _cut(s: str, n: int) -> str:
    s = " ".join(str(s or "").split())
    if len(s) <= n:
        return s
    cut = s[:n].rsplit(" ", 1)[0] or s[:n]
    return cut.rstrip(",;:") + "…"


def intent(text: str) -> str:
    """The agent's own sentence about what it is about to do, from the reply that made
    the call: the last thing it said before the tool, without code or markdown. ''
    when it said nothing usable (most models call a tool without a word)."""
    t = str(text or "")
    t = re.sub(r"```.*?(```|$)", " ", t, flags=re.S)       # a code block is not a goal
    t = re.sub(r"`([^`]*)`", r"\1", t)
    t = re.sub(r"[*_#>]+", "", t)
    paras = [p.strip() for p in re.split(r"\n\s*\n", t) if p.strip()]
    if not paras:
        return ""
    last = " ".join(paras[-1].split())
    # a sentence ends at a stop followed by a space: "-3.7 °C" or "2.6.1" is never split
    sentences = [x for x in re.split(r"(?<=[.!?])\s+", last) if x]
    out = ""
    for s in reversed(sentences):        # the whole last paragraph when it fits, else its end
        cand = (s.strip() + " " + out).strip()
        if len(cand) > GOAL_MAX and out:
            break
        out = cand
    out = out.rstrip(":").strip()
    return _cut(out, GOAL_MAX) if len(out) >= 8 else ""


def _target(name: str, args: dict) -> str:
    if name in ("run_command", "Bash"):
        return ""
    for k in _TARGET:
        v = args.get(k)
        if isinstance(v, str) and v.strip() and "\n" not in v.strip():
            return _cut(v, 80)
    return ""


def _fmt(v) -> str:
    if isinstance(v, str):
        return v
    try:
        return json.dumps(v, indent=1, ensure_ascii=False)
    except Exception:
        return str(v)


def _schedule_body(args: dict) -> str:
    """When, then what, as a person says it. It was `delay_minutes: 1650` and nobody could say if that was right."""
    kind, at = str(args.get("schedule_type") or "once"), str(args.get("at_time") or "")
    from .scheduler import WEEKDAYS, day_of, when_words
    if kind == "once":
        try:
            ts = day_of(str(args.get("day") or ""), at) if args.get("day") or at else time.time() + 60 * int(args.get("delay_minutes") or 0)
            when = "Once, " + when_words(ts)
        except (ValueError, TypeError) as e:
            when = f"Once, but {e}"
    elif kind == "interval":
        when = f"Every {args.get('interval_minutes') or 1} minutes"
    elif kind == "weekly":
        wd = args.get("weekday")
        when = f"Every {WEEKDAYS[int(wd) % 7 if isinstance(wd, int) and wd >= 0 else 0].capitalize()} at {at or '09:00'}"
    else:
        when = f"Every {'weekday' if kind == 'weekdays' else 'day'} at {at or '09:00'}"
    remind = str(args.get("remind") or "").strip()
    if args.get("app") or args.get("_app"):          # an app's schedule runs its instruction; the reminder's words aren't used
        remind = "" if str(args.get("prompt") or "").strip() else remind
    return f"{when}\n" + (f"A reminder: {remind}" if remind else f"Your agent does this:\n{args.get('prompt') or ''}")


def _goal_body(args: dict) -> str:
    """A goal as its page will show it: the finish, then what each of you does and when."""
    from . import goals
    rows, _ = goals.clean_plan(args.get("steps") or [])
    yours = [s for s in rows if s["kind"] != "work"]
    mine = [s for s in rows if s["kind"] == "work"]
    head = [str(args.get("title") or "")]
    if args.get("target"):
        head.append(f"The finish: {args['target']}")
    if args.get("due"):
        head.append(f"By: {args['due']}")

    def line(s):
        return f"- {s['due'] + '  ' if s['due'] else ''}{s['title']}"
    if mine:
        head.append(f"\nBento does these on their day, each step still checked ({len(mine)}):")
        head += [line(s) + (f" ({s['owner']})" if s["owner"] else "") for s in mine]
    if yours:
        head.append(f"\nYou do these, and are reminded on the day ({len(yours)}):")
        head += [line(s) for s in yours]
    return "\n".join(head)


WRITES = ("write_file", "Write")


def code_of(name: str, args: dict, script: dict | None = None) -> tuple[str, str, str]:
    """(the code, its file name, its language) when this call saves or runs a script, else empty."""
    from . import scriptwords
    args = args if isinstance(args, dict) else {}
    if name == "run_python":
        return str(args.get("code") or ""), "", "Python"
    if name == "run_script":
        return str(args.get("_text") or ""), str(args.get("name") or ""), "Python"
    if script:
        return script["text"], script["path"], script["lang"]
    path = str(args.get("path") or args.get("file_path") or "")
    if name in WRITES and scriptwords.is_script(path) and isinstance(args.get("content"), str):
        return args["content"], path.replace("\\", "/").rsplit("/", 1)[-1], scriptwords.lang_of(path)
    return "", "", ""


def place(path: str, base: str = "") -> str:
    """Where a file goes, for somebody who doesn't read paths: "this mission's folder", or the folder in their workspace."""
    import os
    p = os.path.expanduser(str(path or ""))
    b = os.path.realpath(os.path.expanduser(base)) if base else ""
    real = os.path.realpath(os.path.join(b or os.getcwd(), p))
    rel = os.path.relpath(real, b) if b and real.startswith(b.rstrip(os.sep) + os.sep) else ""
    if rel.startswith("missions" + os.sep):
        return "this goal's own folder"
    if rel:
        d = os.path.dirname(rel)
        return f"{d} in your workspace" if d else "your workspace"
    return os.path.dirname(real)


def before(path: str, base: str) -> str | None:
    """The file as it is now, when a script is about to replace one. Read as script_of reads: only inside the
    workspace, never through a link out of it, never a security file."""
    import os
    try:
        root = os.path.realpath(os.path.expanduser(base))
        real = os.path.realpath(os.path.join(root, os.path.expanduser(str(path or ""))))
        from . import protected
        if not base or not real.startswith(root.rstrip(os.sep) + os.sep) or not os.path.isfile(real) or protected.secret(real) or os.path.getsize(real) > SCRIPT_MAX:
            return None
        with open(real, encoding="utf-8", errors="replace") as f:
            return f.read()
    except (OSError, ValueError):
        return None


def changed(old: str, new: str) -> dict:
    """{added, removed, text}: what replacing it does, a few lines round each change."""
    import difflib
    rows = [x for x in difflib.unified_diff(old.splitlines(), new.splitlines(), lineterm="", n=1)][2:]
    return {"added": sum(x.startswith("+") for x in rows), "removed": sum(x.startswith("-") for x in rows), "text": "\n".join(x for x in rows if not x.startswith("@@"))}


def body(name: str, args: dict) -> str:
    """Exactly what will run or be written. A command is itself; anything else is its
    arguments one per line, a long value in full (the surface collapses it)."""
    args = args if isinstance(args, dict) else {}
    if name in ("run_command", "Bash") and isinstance(args.get("command"), str):
        return args["command"]
    if name == "terminal_send" and isinstance(args.get("text"), str):
        return args["text"]
    if name == "run_python" and isinstance(args.get("code"), str):
        return args["code"] + (f"\n\nIt runs in {args['folder']}." if args.get("folder") else "")
    if code_of(name, args)[0] and name in WRITES:
        return args["content"]
    if name == "net_connect":
        # where it went, then which program: the connection id and the raw fields are the page's
        to = str(args.get("address") or args.get("ip") or "")
        ip = str(args.get("ip") or "")
        what = str(args.get("what") or "")
        lines = [f"{to}{' (' + ip + ')' if ip and ip != to else ''}{', ' + what if what else ''} · port {args.get('port')}"
                 f"{' over UDP' if args.get('protocol') == 'udp' else ''} · {args.get('where') or ''}",
                 f"program: {args.get('program') or ''}"]
        if args.get("process"):
            lines.append(f"process: {args['process']}")
        return "\n".join(lines)
    if name == "run_script":
        # what changed since your last yes, the inputs, then the whole script
        vals = args.get("_values") if isinstance(args.get("_values"), dict) else args.get("inputs") or {}
        ins = "\n".join(f"  {k}: {v}" for k, v in vals.items()) if isinstance(vals, dict) else str(vals)
        return ((f"What changed since you approved it:\n{args['_changed']}\n\n" if args.get("_changed") else "")
                + (f"With:\n{ins}\n\n" if ins else "") + "The script:\n" + str(args.get("_text") or "").rstrip())
    if name == "send_files":
        # what leaves this machine, by name, and for whom (linkfiles.py)
        names = [str(x) for x in (args.get("files") or [])][:12]
        return (f"To {args.get('to') or 'another team'}, with the task:\n"
                + "\n".join(f"- {n}" for n in names)
                + (f"\nNot sent: {'; '.join(args['refused'])}" if args.get("refused") else ""))
    if name == "share_folder" and not args.get("remove"):
        who = str(args.get("users") or "").strip()
        may = "open, change and add files" if str(args.get("mode") or "ro").lower() == "rw" else "open the files, and change nothing,"
        return (f"Your agent may {may} in\n{args.get('path') or ''}\n"
                + ("For every account on this computer.\n" if who == "everyone" else f"For {who}.\n" if who else "")
                + "It lasts until you take it back: say so, or in the Users app.")
    if name == "goal_save":
        return _goal_body(args)
    if name == "tidy_folder":
        # the real plan, worked out from the names there now (tidyup.plan), or the folder alone when it can't be read
        at = str(args.get("_place") or args.get("folder") or "")
        if args.get("undo"):
            return f"In {at}\nEvery file of the last sort goes back where it lay."
        from . import tidyup
        try:
            return tidyup.plan_words(tidyup.plan(at, args.get("into") or {}))
        except (ValueError, OSError):
            return f"In {at}\n" + "\n".join(f"{k}: {', '.join(map(str, v if isinstance(v, list) else [v]))}" for k, v in (args.get("into") or {}).items())
    if name == "schedule_task":
        return _schedule_body(args)
    if name in ("project_create", "agent_edit", "enable_flow", "work_on_goal", "schedule_change"):
        return str(args.get("_plan") or "")          # worked out by the loop (parts.card)
    if name == "open_company":
        return (f"Open {args.get('company') or 'that company'}. This desk and this chat move to "
                f"its office, departments and people. The company that is open now is kept as it is.")
    if name == "new_company":
        return (f"Start a company called {args.get('name') or '(no name)'} and open it."
                + (f"\nWhat it is: {args.get('about')}" if args.get("about") else "")
                + (f"\nWhat it is for: {args.get('objective')}" if args.get("objective") else "")
                + "\nIt starts with no departments. The company that is open now is kept as it is.")
    if name == "add_to_company":
        # who joins, where and with what: the tools are the closed set company.hire keeps
        from . import company as _co
        asked = [str(x) for x in (args.get("tools") or [])]
        kept = [x for x in asked if x in _co.HIRE_TOOLS]
        left = [x for x in asked if x not in _co.HIRE_TOOLS]
        return (f"{args.get('name') or '(no name)'}"
                + (f", {args.get('title')}" if args.get("title") else "")
                + f", joins {args.get('department') or '(no department)'}"
                + (f" (a new department: {args.get('department_about')})" if args.get("department_about") else "")
                + f".\nTheir job: {' '.join(str(args.get('job') or '').split())[:400]}"
                + f"\nTools: {', '.join(kept) or 'recall, save_report'}"
                + (f"\nLeft out (not a company person's tool): {', '.join(left)}" if left else "")
                + "\nEach of their steps still passes your permissions, and posting or sending asks you.")
    if name == "request_capability":
        # what is asked, for whom and why, in words; the ability is one of a closed set
        who = str(args.get("who") or args.get("_from") or "an agent")
        what = {"run_code": "run Python code (each run is still asked)"}.get(str(args.get("ability") or ""), "")
        return f"{who} asks to {what or args.get('ability')}.\nWhy: {args.get('why') or '(not said)'}"
    if name == "install_mcp_server":
        # the command that will run, with its version: the name alone says nothing about that
        from . import mcp_store
        return mcp_store.card_text(str(args.get("registry_name") or ""), str(args.get("env") or ""))
    if name == "replay_recording":
        # every step that will run, in order, read from the recording the gate decided
        from . import recordings, users as _um
        rec = recordings.get(_um.home_for(_um.current() or ""), str(args.get("_rec") or ""))
        if rec:
            text = recordings.card_text(rec)
            vals = args.get("values") if isinstance(args.get("values"), dict) else {}
            if vals:
                text += "\nWith: " + ", ".join(f"{k} = {str(v)[:60]}" for k, v in list(vals.items())[:8])
            return text
    if name == "flow_add_step":
        # the step itself, in full: it runs on the next Replay with no card of its own
        from . import recordings
        st, why = recordings.clean_step({k: v for k, v in args.items() if not str(k).startswith("_")})
        if not st:
            return f"Not a step that can be added: {why}"
        from . import users as _um
        known = recordings.get(_um.home_for(_um.current() or ""), str(args.get("flow") or "").strip())
        verb = "Adds to the flow" if known else "Makes a new flow"
        body = [f"{verb} “{str(args.get('flow') or '?')[:60]}”"
                + (f" at place {int(args['at']) + 1}" if isinstance(args.get("at"), int) else " at the end") + ":",
                recordings.step_words(st)]
        if st.get("kind") == "code":
            body.append(st.get("code") or "")
        elif st.get("text") or st.get("task") or st.get("input"):
            body.append(str(st.get("text") or st.get("task") or st.get("input")))
        return "\n".join(body)
    if name == "flow_add_browser_steps":
        # the steps that would go in: the browser's own trail of this task, in words
        from . import cdpbrowser, recordings, users as _um
        steps = cdpbrowser.trail_steps(_um.current() or "")
        rec, _dropped = recordings.clean({"name": "x", "steps": steps})
        known = recordings.get(_um.home_for(_um.current() or ""), str(args.get("flow") or "").strip())
        verb = "Adds to the flow" if known else "Makes a new flow"
        lines = [f"{verb} “{str((known or {}).get('name') or args.get('flow') or '?')[:60]}”"
                 + (f" at place {int(args['at']) + 1}" if isinstance(args.get("at"), int) else " at the end")
                 + f", {len(rec['steps'])} browser steps:"]
        lines += [f"{i + 1}. {recordings.step_words(s)}" for i, s in enumerate(rec["steps"])]
        lines.append("Your own sign-in isn't kept. A replay that meets the sign-in page again stops and asks you.")
        return "\n".join(lines)
    if name == "save_recording":
        # what would be kept: the steps the agent took in the browser in this task
        from . import cdpbrowser, recordings, users as _um
        steps = cdpbrowser.trail_steps(_um.current() or "")
        rec, _dropped = recordings.clean({"name": args.get("name"), "steps": steps})
        lines = [f"Keeps these {len(rec['steps'])} browser steps as “{rec['name']}”, to replay later with no AI:"]
        lines += [f"{i + 1}. {recordings.step_words(s)}" for i, s in enumerate(rec["steps"])]
        ask = args.get("ask") if isinstance(args.get("ask"), dict) else {}
        if ask:
            lines.append("Asked for each time: " + ", ".join(str(k) for k in ask))
        return "\n".join(lines)
    if name == "install_skill":
        # what is installed is the text read earlier, so that text is the body
        from . import skillhub
        return skillhub.card_text(str(args.get("source") or ""))
    if name in ("registry_publish", "registry_install"):
        # what goes out, or comes in, is what was checked a moment ago: that check is the body
        from . import registryhub
        return registryhub.card_text("publish" if name == "registry_publish" else "install",
                                     str(args.get("ack") or args.get("sha256") or ""))
    if name in ("browser_click", "browser_type", "browser_key") and args.get("_commit"):
        # the page's own label for what is pressed, never a bare ref number (cdpbrowser.commit_of)
        site = str(args.get("_site") or "the site")
        typed = f"\nTypes: {_fmt(args['text'])}" if name == "browser_type" and args.get("text") else ""
        return f"On {site}, as you: {args['_commit']}{typed}"
    rows = []
    for k, v in args.items():
        if str(k).startswith("_") or k == "description" and name == "Bash":
            continue
        val = _fmt(v)
        rows.append(f"{k}:\n{val}" if "\n" in val else f"{k}: {val}")
    return "\n".join(rows)


# --- What it means for the person -------------------------------------------------
# Reported with a screenshot: an app asked to run `echo aW1wb3J0… | base64 -d | python3`,
# and the card showed the base64 and five buttons. "I don't know what this means for me."
# So a card also says who is asking, what the step does in plain words (a hidden script
# decoded first), and what each button will do. All of it is read from the text: nothing
# here runs anything, and the card says the reading is not a check.

_B64 = re.compile(r"[A-Za-z0-9+/_-]{24,}={0,2}")
_DECODES = re.compile(r"\bbase64\s+(?:-d|--decode|-D)\b|b64decode|atob\(|frombase64string", re.I)
_RUNNER = re.compile(r"\|\s*(?:sudo\s+)?(python3?|bash|sh|zsh|node|perl|ruby|php)\b")
HIDDEN_MAX = 8_000


def _b64(tok: str) -> str:
    t = tok.replace("-", "+").replace("_", "/")
    try:
        raw = base64.b64decode(t + "=" * (-len(t) % 4), validate=True)
        text = raw.decode("utf-8")
    except (binascii.Error, ValueError, UnicodeDecodeError):
        return ""
    ok = sum(c.isprintable() or c in "\n\r\t" for c in text)
    return text if text and ok >= 0.95 * len(text) else ""


def unhide(command: str) -> list[dict]:
    """The scripts a command carries in base64 and decodes to run: [{runs, text}]. A command
    that hides what it runs is the one a person most needs to read, so the card decodes it."""
    cmd = str(command or "")
    if not _DECODES.search(cmd):
        return []
    m = _RUNNER.search(cmd)
    runs = m.group(1) if m else ("python" if "b64decode" in cmd else "")
    out = []
    for tok in _B64.findall(cmd):
        text = _b64(tok)
        if text and len(text) >= 8:
            out.append({"runs": runs, "text": text[:HIDDEN_MAX]})
    return out[:3]


def decoded_args(command: str, hidden: list[dict] | None = None) -> list[str]:
    """Base64 words a command PASSES to a program (an app's engine taking its job as
    `eyJpZCI6…`), decoded to read. A JSON one is laid out. unhide() covers the ones a command
    decodes and runs itself; these are only data, so a person sees what the job is."""
    cmd = str(command or "")
    seen = {h["text"] for h in (hidden or [])}
    out = []
    for tok in _B64.findall(cmd):
        text = _b64(tok)
        if not text or len(text) < 8 or text in seen:
            continue
        try:
            text = json.dumps(json.loads(text), indent=1, ensure_ascii=False)
        except ValueError:
            pass
        out.append(text[:HIDDEN_MAX])
    return out[:3]


_SCRIPT = re.compile(r"(?:^|[;&|]\s*)(?:sudo\s+)?(?:\w+=\S+\s+)*(python3?|node|bash|sh|ruby|perl|php|deno|bun)"
                     r"\s+(?:-[\w-]+\s+)*([^\s;&|<>'\"]+\.(?:py|js|mjs|cjs|ts|sh|rb|pl|php))(?=\s|$|[;&|])")
SCRIPT_MAX = 200_000
SCRIPT_SHOWN = 60
_LANG = {"python": "Python", "python3": "Python", "node": "JavaScript", "deno": "JavaScript", "bun": "JavaScript",
         "bash": "shell", "sh": "shell", "ruby": "Ruby", "perl": "Perl", "php": "PHP"}


def _about(text: str) -> str:
    """A script's own first line about itself: a module docstring, or the first comment."""
    t = text.lstrip()
    m = re.match(r'(?:#![^\n]*\n\s*)?(?:"""|\'\'\')\s*(.+?)(?:\n\s*\n|"""|\'\'\')', t, re.S)
    if m:
        return " ".join(m.group(1).split())[:200]
    for ln in t.splitlines()[:15]:
        ln = ln.strip()
        if ln.startswith("#!"):
            continue
        c = re.match(r"^(?:#|//|/\*+|\*)\s*(.+?)\s*(?:\*/)?$", ln)
        if c and len(c.group(1)) > 8 and not c.group(1).lower().startswith(("-*-", "coding", "eslint", "type:")):
            return c.group(1)[:200]
        if ln and not ln.startswith(("#", "//", "/*", "*", "import", "from", "'use", '"use')):
            break
    return ""


def script_of(command: str, base: str = "") -> dict | None:
    """The script file a command runs, read from the folder it runs in: {path, lang, lines,
    about, text}. Only a regular file inside `base` (no link out of it, no security file), so
    a card never shows a file the command's own folder doesn't hold."""
    import os
    m = _SCRIPT.search(str(command or ""))
    if not m or not base:
        return None
    rel = m.group(2)
    try:
        root = os.path.realpath(os.path.expanduser(base))
        real = os.path.realpath(os.path.join(root, os.path.expanduser(rel)))
        if not (real == root or real.startswith(root.rstrip(os.sep) + os.sep)) or not os.path.isfile(real):
            return None
        from . import protected
        if protected.secret(real) or os.path.getsize(real) > SCRIPT_MAX:
            return None
        with open(real, encoding="utf-8", errors="replace") as f:
            text = f.read()
    except (OSError, ValueError):
        return None
    return {"path": rel, "lang": _LANG.get(m.group(1), m.group(1)), "lines": text.count("\n") + 1,
            "about": _about(text), "text": text}


# What a script or command line visibly does, read from its words. Each is a plain phrase.
_DOES = (
    ("connects to the internet", r"\bcurl\b|\bwget\b|\brequests\.|urllib|http\.client|https?://|\bfetch\(|socket\."),
    ("deletes files", r"\brm\s|\brmdir\b|\bunlink\b|rmtree|os\.remove|\.unlink\("),
    ("writes or changes files", r"(?<![<>=!])>{1,2}\s*[^\s&=>]|open\([^)]*,\s*['\"][wax]|write_text|write_bytes|\.write\(|\b(?:mv|cp|mkdir|touch|chmod|chown|tee|sed\s+-i)\b"),
    ("reads files", r"\bopen\(|read_text|read_bytes|\bcat\s|\bhead\s|\btail\s|sqlite3|\bglob\b|listdir|os\.walk|\bls\b"),
    ("installs software", r"pip3?\s+install|apt(?:-get)?\s+install|npm\s+(?:i|install)\b|brew\s+install|\buv\s+(?:add|pip)"),
    ("runs other programs", r"subprocess|os\.system|\bexec\(|\beval\(|popen"),
    ("reaches Bento's own data", r"\.agentos\b|agentos\.db"),
    ("touches passwords, keys or tokens", r"\.ssh\b|\.env\b|passw|secret|token|api[_-]?key|keyring|vault"),
    ("needs administrator rights", r"\bsudo\b|\bsu\s"),
)


def _not_theirs(text: str, base: str = "") -> str:
    """The text with the person's own workspace said as that. On a machine with accounts it is inside ~/.agentos, so every script that named a
    file of theirs read as reaching Bento's own data, and asked. A way out of it (/..) is left as it is."""
    b = str(base or "").rstrip("/")
    return re.sub(re.escape(b) + r"(?![\w.-])(?!/+\.\.)", "WORKSPACE", text) if len(b) > 3 and ".agentos" in b else text


def does(text: str, base: str = "") -> list[str]:
    """`base` is the person's own folder: naming it isn't reaching Bento's data."""
    t = _not_theirs(str(text or ""), base)
    return [w for w, rx in _DOES if re.search(rx, t, re.I)]


_STD = {"os", "sys", "re", "json", "math", "time", "datetime", "pathlib", "random", "itertools", "collections", "functools", "statistics", "typing", "csv", "io", "string",
        "subprocess", "shutil", "tempfile", "platform", "glob", "decimal", "fractions", "dataclasses", "textwrap", "traceback", "contextlib", "logging", "hashlib", "base64",
        "urllib", "socket", "ssl", "threading", "asyncio", "concurrent", "multiprocessing", "sqlite3", "argparse", "zoneinfo", "warnings", "copy", "operator", "bisect", "heapq", "uuid", "http", "inspect", "importlib", "gc", "ast", "struct", "zipfile", "gzip", "pickle", "calendar", "enum", "abc", "signal", "secrets", "html", "xml", "queue", "resource", "types", "__future__"}


def touches(text: str) -> str:
    """What a piece of Python names, in a sentence: the files it opens, the sites it calls, the programs it starts and
    the libraries it needs. Read from its words, so a name it builds as it runs isn't here."""
    t = str(text or "")
    files = [f for f in dict.fromkeys(re.findall(r"""(?:open|Path|read_csv|read_excel|read_json|read_parquet|to_csv|connect)\(\s*[rf]?['"]([^'"\n]{2,80})['"]""", t)) if not re.match(r"https?:", f)][:4]
    sites = list(dict.fromkeys(h.split(":")[0] for h in re.findall(r"https?://([A-Za-z0-9.:-]+\.[A-Za-z]{2,})", t)))[:4]
    progs = [p for p in dict.fromkeys(re.findall(r"""(?:subprocess\.\w+|Popen|os\.system)\(\s*\[?\s*['"]([\w./-]{2,40})""", t))][:4]
    named = [m.strip().split(".")[0].split(" ")[0] for ln in re.findall(r"^\s*import\s+([\w., ]+)", t, re.M) for m in ln.split(",")] + re.findall(r"^\s*from\s+([A-Za-z_]\w*)", t, re.M)
    libs = [m for m in dict.fromkeys(named) if m and m not in _STD][:6]
    bits = [f"opens {_join(files)}" if files else "", f"calls {_join(sites)}" if sites else "", f"starts {_join(progs)}" if progs else "", f"needs {_join(libs)}" if libs else ""]
    bits = [b for b in bits if b]
    return "It names what it uses: it " + _join(bits) + "." if bits else ""


def store_who(offer: dict | None, store=None, agent_name: str = "") -> str:
    """who_of with an app's name read from a Store, for surfaces holding one."""
    def app_name(aid):
        return ((store.get_app(aid) if store else None) or {}).get("name") or ""
    return who_of(offer, app_name, agent_name)


def who_of(offer: dict | None, app_name=None, agent_name: str = "") -> str:
    """Who is asking, as a person says it. `app_name(id)` looks an app's name up."""
    o = offer or {}
    kind, pid = str(o.get("principal_kind") or ""), str(o.get("principal_id") or "")
    if kind == "*":                    # a grant for anyone in the chat (Auto): who asks now
        kind, pid = str(o.get("asker_kind") or "user"), str(o.get("asker_id") or "")
    if kind == "app":
        name = ""
        try:
            name = app_name(pid) if app_name else ""
        except Exception:
            name = ""
        return f'The app "{name or pid}"'
    if kind == "subagent":
        return f"Your agent {pid}" if pid else "One of your agents"
    if kind == "team":
        return f'The linked team "{pid.rstrip("/*")}"'
    if kind == "flow":
        return f'The mission "{pid}"'
    if kind == "mcp":
        return f'The MCP program "{pid}"'
    return agent_name or "Your agent"


def _covers(offer: dict | None) -> str:
    """What a remembered yes would cover, in words, read from the grant it would write."""
    res = str((offer or {}).get("resource") or "")
    if res.startswith("tool:run_command "):
        pat = res[len("tool:run_command "):].strip()
        if pat.startswith("{") and pat.endswith("}"):
            progs = [p.rstrip("*").strip() for p in pat[1:-1].split(",") if p.strip()]
            return "command lines made only of " + ", ".join(f"`{p}`" for p in progs)
        if pat.endswith("*") and "*" not in pat[:-1]:
            return f"commands that start with `{pat[:-1].strip()}`"
        return "this exact command"
    if res.startswith("fs:"):
        path = res[3:]
        return f"files in {path[:-2]}" if path.endswith("/*") else f"the file {path}"
    if res.startswith("conn:"):
        if res == "conn:*":
            return "connections to anywhere"
        host, _, port = res[5:].rpartition(":")
        if host.startswith("*."):
            return f"connections to anything under {host[2:]}"
        return f"connections to {host}" + (f" on port {port}" if port and port != "*" else "")
    if res.startswith("net:"):
        u = res[4:].rstrip("*").rstrip("/")
        return f"pages on {u}"
    if res.startswith("tool:"):
        return f"the {_words(res[5:].rstrip('*')).lower()} tool"
    if res.startswith("agent:"):
        return f"asking {res.split('/')[-1]}"
    return "this kind of step"


def choices(offer: dict | None, who: str, saves: bool = False) -> dict:
    """What each button does, one sentence each, keyed as the page's buttons are. `saves`: a script is only written down."""
    if saves:
        no = f"Nothing is saved, and {_lc(who)} is told you said no."
        return {"allow": "It is saved now. Running it is a step of its own.", "deny": no, **({"always": str(offer.get("note") or "")} if offer and offer.get("mission") else {})}
    if not offer:
        return {"allow": "It runs now. This kind of step asks you every time.",
                "deny": f"Nothing runs, and {_lc(who)} is told you said no."}
    if offer.get("script") or offer.get("mission"):
        return {"allow": "It runs now, this once. Next time it asks again.",
                "deny": f"Nothing runs, and {_lc(who)} is told you said no.", "always": str(offer.get("note") or "")}
    if offer.get("label"):
        return {"allow": "It runs now, this once. Next time it asks again.",
                "deny": f"Nothing runs, and {_lc(who)} is told you said no.",
                "always": str(offer.get("note") or offer["label"])}
    what = _covers(offer)
    if str(offer.get("resource") or "").startswith("conn:"):
        return {"allow": "It carries on now. The next program that connects there asks again.",
                "deny": "The program is ended now, and its connection with it.",
                "hour": f"{who} may make {what} without asking, for the next hour.",
                "always": f"{who} may make {what} without asking, until you remove it in Permissions → Rules."}
    out = {"allow": "It runs now, this once. Next time it asks again.",
           "deny": f"Nothing runs, and {_lc(who)} is told you said no."}
    if offer.get("conversation_id"):
        out["chat"] = f"{who} may run {what} without asking, in this chat only, for up to a day."
    out["hour"] = f"{who} may run {what} without asking, for the next hour."
    out["always"] = (f"{who} may run {what} without asking, until you remove it in "
                     f"Permissions → Rules.")
    if re.search(r"^tool:run_command .*\.(?:py|js|mjs|cjs|ts|sh|rb|pl|php)\b", str(offer.get("resource") or "")):
        # policy.remembered_but_destructive: the remember never covers the script turning destructive
        guard = (" It asks you again if the script ever reads as deleting files, installing software, "
                 "needing admin rights or touching keys.")
        out["hour"] += guard
        out["always"] += guard
    return out


def _lc(who: str) -> str:
    return who[:1].lower() + who[1:] if who.startswith(("Your", "One", "The")) else who


def meaning(name: str, args: dict, who: str, hidden: list[dict], script: dict | None = None,
            passed: list[str] | None = None, base: str = "", old: str | None = None) -> list[str]:
    """Two or three plain sentences: who wants what, and what it would do to you."""
    args = args if isinstance(args, dict) else {}
    lines = []
    if name in ("run_command", "Bash", "terminal_send"):
        cmd = str(args.get("command") or args.get("text") or "")
        lines.append(f"{who} wants to {'type this in a terminal' if name == 'terminal_send' else 'run a command'} on this computer. "
                     "It runs as you, so it can do what you can do with your files.")
        if script:
            what = f"It runs {script['path']}, a {script['lines']}-line {script['lang']} file in its folder"
            about = script["about"].rstrip(". ")
            lines.append(what + (f' that says it is: "{about}".' if about else "."))
        if passed:
            lines.append("It hands the program its job in base64. The job is decoded below.")
        if hidden:
            lines.append("The command hides the script it runs in base64, which is unusual. "
                         "It is decoded below so you can read what would really run.")
        found = does(cmd + "\n" + "\n".join(h["text"] for h in hidden)
                     + "\n" + (script["text"] if script else ""))
        if found:
            lines.append("Read from its text, it " + _join(found) + ". That is a reading, not a check.")
    elif name in ("write_file", "Write", "Edit", "edit_file"):
        path = args.get("path") or args.get("file_path") or "a file"
        code, file, lang = code_of(name, args)
        if code:
            from . import scriptwords
            r = scriptwords.read(code, file, lang, base)
            lines.append(f"{who} wants to {'change' if old is not None else 'save'} a {r['lines']}-line {lang} script, {file}, in {place(path, base)}. Saving it runs nothing yet.")
            if r["about"]:
                lines.append(f'It says it is for: "{r["about"].rstrip(". ")}".')
            lines.append(scriptwords.sentence(r))
        else:
            lines.append(f"{who} wants to {'change' if old is not None else 'write'} {str(path).rsplit('/', 1)[-1]} in {place(str(path), base)}.")
    elif name == "net_connect":
        to = args.get("address") or args.get("ip") or "an address"
        what = str(args.get("what") or "")
        lines.append(f"{args.get('by') or who} opened a connection to {to}{' (' + what + ')' if what else ''} "
                     f"on port {args.get('port')}, on {args.get('where') or 'the internet'}. It is paused "
                     "until you answer.")
        if "mentions" in args:
            # a bare address: say that it has no name, and what the code itself says
            named = [str(h)[:120] for h in args["mentions"][:4]]
            lines.append("That address has no site name Bento can confirm, which is common for big sites on shared networks. "
                         + (f"The code names {_join(named)}, but Bento couldn't match the address to "
                            f"{'it' if len(named) == 1 else 'any of them'}." if named else
                            "The code Bento could read names no site either."))
        lines.append("A connection can carry anything the program has, so allow it only if you expect "
                     "this program to talk to that place. Ask AI what it means if you're not sure.")
    elif name == "run_python":
        code = str(args.get("code") or "")
        n = code.count("\n") + 1
        why = str(args.get("purpose") or "").strip().rstrip(".")
        lines.append(f"{who} wants to run {'a line' if n == 1 else f'{n} lines'} of Python on this computer, once."
                     + ("" if why else " It didn't say what for."))
        found, uses = does(code, base), touches(code)
        if uses:
            lines.append(uses)
        lines.append(("Read from its text, it " + _join(found) + ". " if found else "Nothing in its text writes files, deletes or goes online. ") + "That is a reading, not a check.")
    elif name == "run_script":
        text = str(args.get("_text") or "")
        lines.append(f"{who} wants to run {args.get('name') or 'a script'}, a {text.count(chr(10)) + 1}-line script "
                     f"kept under {args.get('_heading') or 'your scripts'}"
                     + (f". It says it is for: {str(args['_about']).rstrip('. ')}." if args.get("_about") else "."))
        if args.get("_changed"):
            lines.append("It changed since you approved it. The changes are first below.")
        found = does(text, base)
        if touches(text):
            lines.append(touches(text))
        lines.append(("Read from its text, it " + _join(found) + ". That is a reading, not a check. " if found else "")
                     + "Approve it once and it runs without asking until it changes.")
    else:
        g = GOALS.get(name) or _words(name)
        lines.append(f"{who} wants to: {g[:1].lower() + g[1:]}.")
    return lines


def _join(xs: list[str]) -> str:
    return xs[0] if len(xs) == 1 else ", ".join(xs[:-1]) + " and " + xs[-1]


def card(name: str, args: dict, said: str = "", offer: dict | None = None,
         who: str = "", base: str = "") -> dict:
    """{goal, said, body, lines, chars, cut, who, means, choices, hidden}. `said` is the
    reply text that made the call; `cut` is how many characters past BODY_CAP were left
    off; `offer` is the grant a remembered yes would write, which the choices describe."""
    args = args if isinstance(args, dict) else {}
    who = who or who_of(offer)
    goal = intent(said)
    from_agent = bool(goal)
    if not goal and name == "Bash" and isinstance(args.get("description"), str):
        goal, from_agent = _cut(args["description"], GOAL_MAX), True
    if not goal and str(args.get("purpose") or "").strip():      # the agent's own words for what this one is for
        goal, from_agent = _cut(args["purpose"], GOAL_MAX), True
    if not goal:
        goal = GOALS.get(name) or _words(name)
        tgt = _target(name, args)
        if tgt:
            goal = f"{goal}: {tgt}"
    path = str(args.get("path") or args.get("file_path") or "")
    old = before(path, base) if name in (*WRITES, "Edit", "edit_file") else None
    if not from_agent and path and name in (*WRITES, "Edit", "edit_file"):
        # the file by its name: a whole path pushed the name itself off the end of the line
        from . import scriptwords
        goal = f"{'Change' if old is not None else 'Write'} {'a script' if scriptwords.is_script(path) else 'a file'}: {path.rsplit('/', 1)[-1]}"
    full = body(name, args)
    shell = name in ("run_command", "Bash")
    hidden = unhide(args.get("command")) if shell else []
    # the folder it runs in: the call's own, else what the caller says is its workspace
    script = script_of(args.get("command"), str(args.get("cwd") or base or "")) if shell else None
    passed = decoded_args(args.get("command"), hidden) if shell else []
    if script:
        rows = script["text"].splitlines()
        head = "\n".join(rows[:SCRIPT_SHOWN])
        more = f"\n… ({len(rows) - SCRIPT_SHOWN} more lines)" if len(rows) > SCRIPT_SHOWN else ""
        full = f"{full}\n\n{script['path']}, the file it runs:\n{head}{more}"
    if passed:
        full = "\n\n".join(f"Its argument, decoded:\n{t}" for t in passed) + f"\n\nThe command as sent:\n{full}"
    if hidden:
        # what really runs comes first, and the command as sent after it
        shown = "\n\n".join(f"Decoded, it runs this{' with ' + h['runs'] if h['runs'] else ''}:\n{h['text']}"
                             for h in hidden)
        full = f"{shown}\n\nThe command as sent:\n{full}"
    cut = max(0, len(full) - BODY_CAP)
    text = full[:BODY_CAP]
    code, file, lang = code_of(name, args, script) if not hidden else ("", "", "")
    told_ = None
    if code:
        # said in words, what it touches in the same rows every time, and the few lines that matter (scriptwords.py)
        from . import scriptwords
        r = scriptwords.read(code, file, lang, base)
        now = changed(old, code) if old is not None else {}
        told_ = {**r, "file": file, "saves": name in WRITES, "where": place(path, base) if name in WRITES else "", "id": hashlib.sha256(code.encode()).hexdigest()[:16],
                 **({"change": {"added": now["added"], "removed": now["removed"], "main": scriptwords._cut(now["text"].splitlines(), 1, len(now["text"].splitlines()))}} if now else {})}
    from . import askedfor
    story = askedfor.NOW.get()
    return {**({"story": story} if story else {}), **({"code": True} if name in CODE_TOOLS or script or code else {}), **({"script": told_} if told_ else {}), "goal": goal, "said": from_agent, "body": text,
            "lines": len(text.splitlines()), "chars": len(full), "cut": cut,
            "who": who, "means": meaning(name, args, who, hidden, script, passed, base, old), "hidden": bool(hidden),
            "choices": choices(offer, who, bool((told_ or {}).get("saves")))}


def preview(c: dict, lines: int = PREVIEW_LINES, chars: int = PREVIEW_CHARS) -> str:
    """The start of the body for a surface that cannot collapse it (a terminal, a chat
    message), and ALWAYS a line saying how much is not shown."""
    sc = c.get("script") or {}
    m = (sc.get("change") or {}).get("main") or sc.get("main") or {}
    if m.get("text"):
        # a script's main lines, never the notes and imports it opens with
        head = "\n".join(m["text"].splitlines()[:lines])[:chars].rstrip()
        return ("What changes in it" if sc.get("change") else "The main part of it") + f":\n{head}\n… ({sc['lines']} lines in all, on your screen)"
    b = str(c.get("body") or "")
    rows = b.splitlines()
    head = "\n".join(rows[:lines])
    if len(head) > chars:
        head = head[:chars].rstrip()
    shown_lines = head.count("\n") + 1 if head else 0
    more_lines = max(0, len(rows) - shown_lines)
    more_chars = max(0, int(c.get("chars") or len(b)) - len(head))
    if more_chars <= 0:
        return head
    tail = (f"{more_lines} more line{'s' if more_lines != 1 else ''}" if more_lines
            else f"{more_chars} more characters")
    return f"{head}\n… ({tail} not shown)"


def told(c: dict) -> str:
    """Whose work it is and why it came up, for a terminal and a phone, with where to go when it is another company's."""
    s = c.get("story") or {}
    t = s.get("line") or ""
    return t + (f" You have another company open: open {s['company']} to look around, or just answer here." if t and s.get("other") else "")


def headline(c: dict) -> str:
    """The goal as a surface prints it: the agent's own words in quotes."""
    g = str(c.get("goal") or "")
    return f"“{g}”" if c.get("said") else g


def message(c: dict, reason: str = "", limit: int = 0, lines: int = PREVIEW_LINES,
            buttons: tuple = ("allow", "deny", "hour", "always"), labels: dict | None = None) -> str:
    """The card as one plain-text message (Telegram, WhatsApp). The goal and the reason
    always fit; the preview shrinks to make room, so a 1024-character cap never cuts the
    reason off the end the way slicing the whole message did. When even that is too long,
    the buttons' meanings go first, then what it means (the goal and reason stay)."""
    means = " ".join(c.get("means") or [])
    ch = c.get("choices") or {}
    names = {"allow": "Allow once" if "hour" in ch else "Allow", "deny": "Deny",
             "hour": "1 hour", "always": "Always", **(labels or {})}
    opts = [f"• {names[k]}: {ch[k]}" for k in buttons if ch.get(k)]
    out = ""
    for with_means, with_opts in ((True, True), (True, False), (False, False)):
        top = f"⚠ Approval needed\n{headline(c)}" + (f"\n\n{told(c)}" if told(c) else "") + (f"\n\n{means}" if means and with_means else "")
        # the buttons' meaning before the reason: the reason is always the last line
        tail = ("\n\n" + "\n".join(opts) if opts and with_opts else "") + (f"\n\n{reason}" if reason else "")
        chars, n = PREVIEW_CHARS, lines
        while True:
            pv = preview(c, lines=n, chars=chars)
            out = top + (f"\n\n{pv}" if pv else "") + tail
            if not limit or len(out) <= limit or chars <= 40:
                break
            chars = max(40, chars - max(40, len(out) - limit))
            n = max(1, min(n, chars // 40))
        if not limit or len(out) <= limit:
            return out
    return out[:limit]
