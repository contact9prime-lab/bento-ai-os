"""Recordings: something done once in the shared browser, kept, and done again with no model.

Asked for as "it tracks the set of the flow what the user did and basically creates workflow …
it would also record how it would work and form a headful flow for the user or headless if
the user is not logged in. The response has to be super quick."

Computer-use agents are slow because every click is a model call over a picture of the
screen. Most of what people ask a computer to do, they ask again. So a thing done once in
the shared browser (by the person, by the agent, or by both in the same session) is kept as
a RECORDING: what was opened, what was pressed and what was typed, each step naming its
target the way a person would ("the button that says Export"), never a pixel. Replaying it
calls no model at all: each step is found on the live page and done, a few milliseconds
apart, and the next step starts the moment its target is on the page.

What this module is: the closed set of step kinds, read field by field (a stored recording
is replayed unattended, so a malformed step is dropped at the door and NAMED), the files,
and the words every face says a step in. What it is not: the recorder and the replay engine
are the browser's (cdpbrowser.py), because they are CDP; the gate is the agent loop's,
because a replayed click is the same `browser_click` an agent's click is.

Five rules:
- **A step names its target in words**: tag, role, type, the label a person reads, and a
  short selector as a hint. Replay scores candidates on the live page and takes the best
  one that clears the bar, so a page whose layout moved still works and one whose button
  is gone stops with a sentence. Never a coordinate.
- **A secret is never kept.** What is typed into a password, code, card or similar field
  is not stored: the step says "you type this", and a replay stops there for the person
  (the browser's own `wait_for_person`). `SECRET_WORDS` decides, on the field's own names.
- **A value can be asked each time** (`var`): "search for {what}". Whoever replays gives
  it; a missing one is refused before anything runs.
- **Kept per account, in its home** (`<home>/recordings/<id>.json`, 0600). No agent reads
  the folder (a home is closed by allow-list); the tools list names and steps in words.
- **Free of HTTP and asyncio**: `bento recordings` lists and shows them with the server down.
"""
from __future__ import annotations

import contextlib
import json
import os
import re
import secrets
import time
from pathlib import Path

BROWSER_KINDS = ("open", "click", "type", "key", "nav", "wait")
# Steps between the browser's (docs/design/blocks.md, flows): code, a question for one of your
# agents, an action of one of your apps, and a message to your own phone. Each is a tool call
# through the gate, as the agent replaying it, like every browser step. Only a person adds one
# (the recordings window, `bento recordings step`); a recording is never written by a model.
WORK_KINDS = ("code", "ask", "app", "send")
KINDS = BROWSER_KINDS + WORK_KINDS
SEND_TO = {"telegram": "telegram_send", "whatsapp": "whatsapp_send", "notify": "notify"}
MAX_CODE = 20000
MAX_TEXT = 4000
LAST = "{last}"                     # the previous work step's answer, put into the next one
_AGENT = re.compile(r"^[A-Za-z0-9_.@-]{1,64}$")
_SERVICE = re.compile(r"^[A-Za-z][\w-]{0,39}$")
KEYS = ("Enter", "Tab", "Escape", "Backspace", "Delete", "ArrowUp", "ArrowDown", "ArrowLeft",
        "ArrowRight", "Home", "End", "PageUp", "PageDown", " ")
NAVS = ("back", "forward", "reload")
MAX_STEPS = 60
MAX_RECORDINGS = 200
MAX_VALUE = 2000
NAME_MAX = 80
FOLDER = "recordings"

# A field whose own names say it holds something that must not be kept. Read off the
# field (its type, autocomplete, name, id, placeholder, label), never off what was typed.
SECRET_WORDS = re.compile(
    r"passw|passcode|passphrase|\bpin\b|otp|2fa|totp|mfa|one.?time|verification|security.?code|"
    r"\bcvv\b|\bcvc\b|card.?number|cardnumber|\bssn\b|secret|token|api.?key", re.I)
SECRET_TYPES = {"password"}
SECRET_AUTOCOMPLETE = {"current-password", "new-password", "one-time-code", "cc-number", "cc-csc", "cc-exp"}

_CONTROLS = re.compile(r"[\x00-\x08\x0b-\x1f\x7f-\x9f​-‏‪-‮⁦-⁩]")
_ID = re.compile(r"^r_[0-9a-f]{10}$")
_VAR = re.compile(r"^[a-z][a-z0-9_]{0,23}$")
_KEPT = re.compile(r"^rec\.r_[0-9a-f]{10}\.\d{1,3}$")       # a secret step's place in the vault


def _plain(s, n: int) -> str:
    return " ".join(_CONTROLS.sub("", str(s or "")).split())[:n]


def secret_field(t: dict) -> bool:
    """Is this target a field whose contents must never be kept?"""
    t = t or {}
    if str(t.get("type") or "").lower() in SECRET_TYPES:
        return True
    if str(t.get("autocomplete") or "").lower() in SECRET_AUTOCOMPLETE:
        return True
    words = " ".join(str(t.get(k) or "") for k in ("name", "attr", "id", "placeholder"))
    return bool(SECRET_WORDS.search(words))


_SECRET_PARAM = re.compile(r"passw|secret|token|session|\bsid\b|auth|signature|\bsig\b|api.?key|\bkey\b|\bcode\b|otp", re.I)


def safe_url(url: str) -> str:
    """An address as a recording keeps it: without the parts of its query that carry a
    sign-in (a token, a session, a signature, a one-time code) and without its fragment."""
    from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit
    try:
        u = urlsplit(str(url or ""))
    except ValueError:
        return ""
    keep = [(k, v) for k, v in parse_qsl(u.query, keep_blank_values=True) if not _SECRET_PARAM.search(k)]
    host = u.netloc.rsplit("@", 1)[-1]            # never a user:password@ part
    return urlunsplit((u.scheme, host, u.path, urlencode(keep), ""))


def clean_target(t) -> dict | None:
    """A step's target, field by field. None when nothing in it could find an element."""
    if not isinstance(t, dict):
        return None
    out = {"tag": re.sub(r"[^a-z0-9-]", "", str(t.get("tag") or "").lower())[:20],
           "role": re.sub(r"[^a-z]", "", str(t.get("role") or "").lower())[:20],
           "type": re.sub(r"[^a-z-]", "", str(t.get("type") or "").lower())[:20],
           "name": _plain(t.get("name"), 80),
           "attr": _plain(t.get("attr"), 60),            # the element's own name= attribute
           "id": _plain(t.get("id"), 60),
           "placeholder": _plain(t.get("placeholder"), 80),
           "autocomplete": re.sub(r"[^a-z-]", "", str(t.get("autocomplete") or "").lower())[:24],
           "href": _plain(t.get("href"), 200),           # a link's path, never its query
           "css": _plain(t.get("css"), 160)}
    out["href"] = out["href"].split("?")[0].split("#")[0]
    out = {k: v for k, v in out.items() if v}
    if not (out.get("name") or out.get("css") or out.get("attr") or out.get("placeholder") or out.get("href")):
        return None
    return out


def clean_step(s) -> tuple[dict | None, str]:
    """(the step, '') or (None, why it was dropped)."""
    if not isinstance(s, dict):
        return None, "not a step"
    kind = str(s.get("kind") or "").strip().lower()
    if kind not in KINDS:
        return None, f"an unknown kind of step ({_plain(kind, 20) or 'none'})"
    if kind in WORK_KINDS:
        return _work_step(kind, s)
    if kind == "open":
        url = safe_url(_plain(s.get("url"), 2000))
        if not re.match(r"^https?://[^\s/]+", url):
            return None, "an address that is not a web page"
        # `mine`: the person typed this address themselves while recording, so a replay may
        # open it where their own typing could (an app on this machine or the LAN). Set only
        # by the recorder; an agent's own navigation never carries it.
        return {"kind": "open", "url": url, **({"mine": True} if s.get("mine") is True else {})}, ""
    if kind == "nav":
        to = str(s.get("to") or "").lower()
        return ({"kind": "nav", "to": to}, "") if to in NAVS else (None, "an unknown way to move")
    if kind == "wait":
        try:
            ms = max(0, min(30000, int(s.get("ms") or 0)))
        except (TypeError, ValueError):
            return None, "a wait with no length"
        return {"kind": "wait", "ms": ms}, ""
    if kind == "key":
        key = str(s.get("key") or "")
        if key not in KEYS:
            return None, f"a key that can't be replayed ({_plain(key, 20)})"
        return {"kind": "key", "key": key, **({"nav": True} if s.get("nav") else {})}, ""
    target = clean_target(s.get("target"))
    if target is None:
        return None, "a step whose target has no name"
    step = {"kind": kind, "target": target}
    if s.get("nav"):
        step["nav"] = True
    if kind == "type":
        var = str(s.get("var") or "").strip().lower()
        if secret_field(target) or s.get("secret"):
            step["secret"] = True              # never a value, whatever the caller sent
            # where the person chose to keep what goes here: a NAME in their vault, written
            # only by keep_secret (the name's shape is checked, so nothing else fits)
            if _KEPT.match(str(s.get("kept") or "")):
                step["kept"] = str(s["kept"])
        elif var:
            if not _VAR.match(var):
                return None, "a value's name that isn't a plain word"
            step["var"] = var
            step["value"] = _CONTROLS.sub("", str(s.get("value") or ""))[:MAX_VALUE]   # the example it was made with
        else:
            step["value"] = _CONTROLS.sub("", str(s.get("value") or ""))[:MAX_VALUE]
        if s.get("submit"):
            step["submit"] = True
    return step, ""


def _text(v, n: int) -> str:
    """Words a person wrote into a step: controls out, newlines kept, cut at n."""
    v = str(v or "").replace("\r\n", "\n")
    return re.sub(r"[\x00-\x08\x0b-\x1f\x7f-\x9f\u200b-\u200f\u202a-\u202e\u2066-\u2069]", "", v)[:n]


def _work_step(kind: str, s: dict) -> tuple[dict | None, str]:
    if kind == "code":
        code = _text(s.get("code"), MAX_CODE).strip("\n")
        return ({"kind": "code", "code": code}, "") if code.strip() else (None, "a code step with no code")
    if kind == "ask":
        agent = str(s.get("agent") or "").strip()
        task = _text(s.get("task"), MAX_TEXT).strip()
        if not _AGENT.match(agent):
            return None, "an ask step that names no agent"
        return ({"kind": "ask", "agent": agent, "task": task}, "") if task else (None, "an ask step with no question")
    if kind == "app":
        app = _plain(s.get("app"), 60).strip()
        service = str(s.get("service") or "").strip()
        if not app:
            return None, "an app step that names no app"
        if service and not _SERVICE.match(service):
            return None, "an app step whose action isn't a plain name"
        return {"kind": "app", "app": app, "service": service, "input": _text(s.get("input"), MAX_TEXT)}, ""
    to = str(s.get("to") or "").strip().lower()
    text = _text(s.get("text"), MAX_TEXT).strip()
    if to not in SEND_TO:
        return None, "a send step to somewhere it can't send"
    return ({"kind": "send", "to": to, "text": text}, "") if text else (None, "a send step with nothing to send")


# ---- AI-drafted steps ----------------------------------------------------------------------
# Asked for as "the flow steps could also be made by AI, and that AI may open the browser to record
# further and ask the user to log in". A model PROPOSES; nothing it says becomes a step until the
# person adds it. Work steps are read with clean_step (the closed set). A part that happens in a
# web page is never a browser step written by a model: it is a `browse` item in words, and when
# the person says go, their agent does it in the shared browser (asking them to sign in on the way)
# and its own steps are added to the flow on a card (tools.flow_add_browser_steps).
PLAN_MAX = 12
BROWSE_MAX = 300

PLAN_PROMPT = """Plan the steps of a flow that a person wants to run again and again.

What it should do, in their words:
{request}

Steps it has already (keep them, plan what comes next or around them):
{have}

The kinds of step you may use, one JSON object each:
- {{"kind": "browse", "what": "what to do in a web page, in one sentence: which site, what to open, what to press or fill"}}
- {{"kind": "code", "code": "Python that runs on this computer; the previous step's answer is the string `last`"}}
- {{"kind": "ask", "agent": "one of: {agents}", "task": "what to ask; write {{last}} for the previous answer"}}
- {{"kind": "app", "app": "one of: {apps}", "input": "what to give it"}}
- {{"kind": "send", "to": "telegram, whatsapp or notify", "text": "the message; {{last}} for the previous answer"}}

Rules: use browse for anything done in a web page, never invent clicks. Use only the agents and apps
listed. At most {most} steps. Answer with JSON only: {{"steps": [...]}}"""


def plan_prompt(rec: dict, request: str, agents: list[str], apps: list[str]) -> str:
    have = "\n".join(f"{i + 1}. {step_words(s)}" for i, s in enumerate(rec.get("steps") or [])) or "none yet"
    return PLAN_PROMPT.format(request=_text(request, 2000).strip() or "(not said)", have=have,
                              agents=", ".join(agents[:30]) or "none (don't use ask)",
                              apps=", ".join(apps[:30]) or "none (don't use app)", most=PLAN_MAX)


def read_plan(data, agents: list[str] = (), apps: list[str] = ()) -> tuple[list[dict], list[str]]:
    """The proposed steps read field by field: (items, what was dropped and why). An item is a work
    step from the closed set, or {"kind": "browse", "what": words}. An agent or app the person
    doesn't have is dropped and named; nothing here is saved."""
    raw = data.get("steps") if isinstance(data, dict) else data
    items, dropped = [], []
    have_agents = {a.lower() for a in agents}
    have_apps = {a.lower() for a in apps}
    for s in list(raw or [])[:PLAN_MAX * 2]:
        if len(items) >= PLAN_MAX:
            dropped.append(f"steps past the first {PLAN_MAX}")
            break
        if not isinstance(s, dict):
            dropped.append("a step that wasn't a step")
            continue
        kind = str(s.get("kind") or "").strip().lower()
        if kind == "browse":
            what = _text(s.get("what"), BROWSE_MAX).strip()
            if what:
                items.append({"kind": "browse", "what": what, "words": "In the browser: " + what})
            else:
                dropped.append("a browser part that didn't say what to do")
            continue
        if kind in BROWSER_KINDS:
            dropped.append("a click or a typed value the AI made up (browser parts are done by your agent)")
            continue
        st, why = clean_step(s)
        if not st:
            dropped.append(why)
            continue
        if st["kind"] == "ask" and have_agents and st["agent"].lower() not in have_agents:
            dropped.append(f"a question for “{st['agent']}”, who isn't one of your agents")
            continue
        if st["kind"] == "app" and st["app"].lower() not in have_apps:
            dropped.append(f"a step for the app “{st['app']}”, which you don't have")
            continue
        items.append({**st, "words": step_words(st)})
    return items, dropped


def browse_task(rec: dict, what: str, at: int) -> str:
    """What the person's agent is asked when they hand it a browser part of a flow."""
    return (f"In the shared browser: {_text(what, BROWSE_MAX).strip()}\n\n"
            "Use the browser tools and do it step by step. If a page asks you to sign in, or shows a "
            "code or a check you can't do, call browser_wait_for_person and tell me what to do there; "
            "I'll do it and say done. Don't type a password yourself.\n"
            f"When it worked, add what you did to my flow “{rec.get('name', '')}” with "
            f"flow_add_browser_steps(flow=\"{rec.get('id', '')}\", at={int(at)}). I'll see the steps on a card.")


def has_browser(steps: list[dict]) -> bool:
    """Does any step need the browser? A flow of only code, agents, apps and messages doesn't."""
    return any(s.get("kind") in BROWSER_KINDS for s in steps or [])


def work_call(st: dict, last: str) -> tuple[str, dict]:
    """The tool call a work step makes: (tool, args), with {last} filled in."""
    def fill(v: str) -> str:
        return str(v or "").replace(LAST, (last or "").strip()[:MAX_TEXT])
    k = st.get("kind")
    if k == "code":
        # The answer goes in as DATA: a Python string literal (repr), never pasted as code, so text
        # from an earlier step can't run. It is also the variable `last`; '{last}' and "{last}"
        # (quoted by the person) become the same literal.
        lit = repr((last or "").strip()[:MAX_TEXT])
        code = str(st.get("code", ""))
        for q in ("'" + LAST + "'", '"' + LAST + '"', LAST):
            code = code.replace(q, lit)
        return "run_python", {"code": f"last = {lit}\n" + code}
    if k == "ask":
        return "delegate", {"subagent": st.get("agent", ""), "task": fill(st.get("task"))}
    if k == "app":
        args = {"app": st.get("app", ""), "input": fill(st.get("input"))}
        if st.get("service"):
            args["service"] = st["service"]
        return "ask_app", args
    tool = SEND_TO[st.get("to", "notify")]
    text = fill(st.get("text"))
    return tool, ({"title": text.split("\n", 1)[0][:80], "message": text} if tool == "notify" else {"message": text})


async def run_work(st: dict, call, last: str) -> tuple[str, str]:
    """Do one work step through the gate's door. ('' and its answer) or (why it stopped, '')."""
    tool, args = work_call(st, last)
    out, ok = await call(tool, args)
    out = str(out or "")
    if not ok:
        first = out.strip().splitlines()[0] if out.strip() else "it was refused"
        return re.sub(r"^\[[a-z ]+\]\s*", "", first)[:300] or "it was refused", ""
    return "", out


def insert_step(rec: dict, at: int, step: dict) -> tuple[dict | None, str]:
    """A person adding a work step to a kept recording, at a place in its list. Only a work step:
    browser steps come from the recorder, never typed in."""
    st, why = clean_step(step)
    if st is None:
        return None, why
    if st["kind"] not in WORK_KINDS:
        return None, "only code, ask, app and send steps can be added by hand"
    steps = list(rec.get("steps") or [])
    if len(steps) >= MAX_STEPS:
        return None, f"a recording keeps {MAX_STEPS} steps at most"
    at = max(0, min(len(steps), int(at)))
    steps.insert(at, st)
    return {**rec, "steps": steps}, ""


def splice(rec: dict, at: int, steps: list) -> tuple[dict | None, str]:
    """Browser steps the RECORDER wrote, put into a flow at a place (`Record browser steps here`).
    The caller hands over a draft the server holds, never steps from a page; each is read again."""
    got = []
    for s in steps or []:
        st, _why = clean_step(s)
        if st is not None:
            got.append(st)
    if not got:
        return None, "nothing was recorded"
    have = list(rec.get("steps") or [])
    if len(have) + len(got) > MAX_STEPS:
        return None, f"a flow keeps {MAX_STEPS} steps at most"
    at = max(0, min(len(have), int(at)))
    return {**rec, "steps": have[:at] + got + have[at:]}, ""


def remove_step(rec: dict, at: int) -> tuple[dict | None, str]:
    """A person taking one step out. A flow may be left empty and filled again."""
    steps = list(rec.get("steps") or [])
    if not 0 <= at < len(steps):
        return None, "there's no such step"
    steps.pop(at)
    return {**rec, "steps": steps}, ""


def clean(rec) -> tuple[dict, list[str]]:
    """A recording read field by field. Returns (recording, what was dropped, in words)."""
    rec = rec if isinstance(rec, dict) else {}
    dropped: list[str] = []
    steps = []
    raw = rec.get("steps") if isinstance(rec.get("steps"), list) else []
    for i, s in enumerate(raw[:MAX_STEPS * 2]):
        step, why = clean_step(s)
        if step is None:
            dropped.append(f"step {i + 1}: {why}")
        elif len(steps) >= MAX_STEPS:
            dropped.append(f"step {i + 1}: a recording holds {MAX_STEPS} steps")
        else:
            steps.append(step)
    rid = str(rec.get("id") or "")
    say = [p for p in (_plain(x, 60).lower() for x in (rec.get("say") or []) if isinstance(x, str)) if p][:6]
    out = {"id": rid if _ID.match(rid) else "",
           "name": _plain(rec.get("name"), NAME_MAX),
           "steps": steps,
           "say": say,
           "by": str(rec.get("by") or "you") if str(rec.get("by") or "you") in ("you", "agent", "both") else "you",
           "trusted": bool(rec.get("trusted")),
           "created": float(rec.get("created") or 0) or time.time(),
           "updated": float(rec.get("updated") or 0) or time.time(),
           "runs": max(0, int(rec.get("runs") or 0)),
           "last": rec.get("last") if isinstance(rec.get("last"), dict) else {}}
    out["last"] = {k: out["last"].get(k) for k in ("ok", "ms", "at", "done", "total", "why") if k in out["last"]}
    return out, dropped


# ---- what a recording reaches, in words --------------------------------------------------

def digest(rec: dict) -> str:
    """What a recording DOES, as sixteen hex: its steps and nothing else (a rename is the
    same recording). A mission that may replay a recording keeps this from the day it was
    set up (flows.clean_recordings), and a replay inside that mission is refused when it
    no longer matches: the consent listed those steps, and a recording changed afterwards
    would run steps nobody was shown."""
    import hashlib
    # `kept` (a secret step whose value is in the person's vault) is where a value comes
    # from, never what the step does: keeping a password later must not unpin a mission
    steps = [{k: v for k, v in s.items() if k != "kept"} for s in (rec.get("steps") or [])]
    return hashlib.sha256(json.dumps(steps, sort_keys=True, ensure_ascii=False).encode()).hexdigest()[:16]


def site_of(url: str) -> str:
    from urllib.parse import urlparse
    try:
        h = (urlparse(str(url or "")).hostname or "").lower()
    except ValueError:
        return ""
    return h[4:] if h.startswith("www.") else h


def sites_of(rec: dict) -> list[str]:
    """The sites its `open` steps go to, in order. A recording with none acts on whatever
    the browser shows when it starts, and every face says so."""
    return list(dict.fromkeys(s for s in (site_of(st.get("url")) for st in rec.get("steps") or []
                                          if st.get("kind") == "open") if s))


def needs(rec: dict) -> dict:
    """What a replay has to be given or will stop for: the values asked each time (with the
    example each was recorded with) and how many times the person types something secret."""
    values, secret = {}, 0
    for st in rec.get("steps") or []:
        if st.get("kind") != "type":
            continue
        if st.get("secret"):
            secret += 0 if st.get("kept") else 1      # one kept in the vault is typed for them
        elif st.get("var"):
            values.setdefault(st["var"], st.get("value") or "")
    return {"values": values, "secret": secret}


def commits(rec: dict) -> list[str]:
    """The steps that post, send, pay or delete, by the label the page showed: the same
    reading the gate makes of a live click (cdpbrowser.commit_of), made of the recorded
    target, so the card names them before anything runs."""
    from . import cdpbrowser
    out = []
    for st in rec.get("steps") or []:
        t = st.get("target") or {}
        if st.get("kind") == "click":
            got = cdpbrowser._commit_label(t)
            if got:
                out.append(f"“{got}”")
        elif st.get("kind") == "type" and st.get("submit") and not cdpbrowser._searchy(t):
            out.append(f"Enter in “{t.get('name') or t.get('placeholder') or 'a field'}”")
    return list(dict.fromkeys(out))


def target_words(t: dict) -> str:
    t = t or {}
    return t.get("name") or t.get("placeholder") or t.get("attr") or t.get("href") or t.get("css") or "something"


def step_words(st: dict) -> str:
    """One step as a person would say it. Every face prints this and nothing else."""
    k = st.get("kind")
    if k == "open":
        u = str(st.get("url") or "")
        return "Open " + re.sub(r"^https?://(www\.)?", "", u).split("?")[0].rstrip("/")[:70]
    if k == "nav":
        return {"back": "Go back", "forward": "Go forward", "reload": "Reload the page"}.get(st.get("to"), "Move")
    if k == "wait":
        return f"Wait {max(0, int(st.get('ms') or 0)) / 1000:g} s"
    if k == "key":
        return "Press " + ("Space" if st.get("key") == " " else str(st.get("key")))
    if k == "code":
        lines = [ln for ln in str(st.get("code") or "").splitlines() if ln.strip()]
        first = lines[0].strip()[:50] if lines else ""
        return f"Run code ({len(lines)} line{'' if len(lines) == 1 else 's'}): {first}"
    if k == "ask":
        t = " ".join(str(st.get("task") or "").split())
        return f"Ask {st.get('agent')}: {t[:60]}{'…' if len(t) > 60 else ''}"
    if k == "app":
        svc = f" ({st['service']})" if st.get("service") else ""
        return f"Ask the app {st.get('app')}{svc}"
    if k == "send":
        t = " ".join(str(st.get("text") or "").split())
        where = {"telegram": "Telegram", "whatsapp": "WhatsApp", "notify": "this screen"}.get(st.get("to"), "")
        return f"Send to {where}: {t[:50]}{'…' if len(t) > 50 else ''}"
    name = target_words(st.get("target") or {})
    if k == "click":
        return f"Click “{name}”"
    tail = ", then Enter" if st.get("submit") else ""
    if st.get("secret") and st.get("kept"):
        return f"Type what your vault keeps into “{name}”{tail}"
    if st.get("secret"):
        return f"You type into “{name}”{tail}"
    if st.get("var"):
        return f"Type {{{st['var']}}} into “{name}”{tail}"
    v = str(st.get("value") or "")
    return f"Type “{v[:40]}{'…' if len(v) > 40 else ''}” into “{name}”{tail}"


def summary(rec: dict) -> dict:
    """What a list row and a card show: never the typed values in full."""
    n = needs(rec)
    return {"id": rec.get("id", ""), "name": rec.get("name", ""), "steps": [step_words(s) for s in rec.get("steps") or []],
            "count": len(rec.get("steps") or []), "sites": sites_of(rec), "values": n["values"], "secret": n["secret"],
            # each secret step: which field, and whether the person keeps it in their vault
            "secrets": [{"step": i, "field": target_words(s.get("target") or {}), "kept": bool(s.get("kept"))}
                        for i, s in enumerate(rec.get("steps") or []) if s.get("kind") == "type" and s.get("secret")],
            "commits": commits(rec), "say": rec.get("say") or [], "by": rec.get("by", "you"),
            # which steps are work steps a person added (code, ask, app, send): they can be taken out
            "work": [i for i, s in enumerate(rec.get("steps") or []) if s.get("kind") in WORK_KINDS],
            "browser": has_browser(rec.get("steps") or []),
            "trusted": bool(rec.get("trusted")), "runs": rec.get("runs", 0), "last": rec.get("last") or {},
            "created": rec.get("created", 0), "updated": rec.get("updated", 0)}


def card_text(rec: dict) -> str:
    """The body of the card an agent's replay is asked on: every step, in order."""
    s = summary(rec)
    lines = [f"Replays “{s['name']}” in your browser, {s['count']} step{'s' if s['count'] != 1 else ''}"
             + (f" on {', '.join(s['sites'])}" if s["sites"] else " on the page that is open") + ":"]
    lines += [f"{i + 1}. {w}" for i, w in enumerate(s["steps"])]
    if s["commits"]:
        lines.append("It presses " + ", ".join(s["commits"]) + ", which may post, send, pay or delete as you.")
    if s["secret"]:
        lines.append("It stops for you to type what it doesn't keep.")
    return "\n".join(lines)


def fill(rec: dict, values: dict | None) -> tuple[list[dict], str]:
    """The steps with this run's values put in. ('' , why) when one is missing."""
    values = {str(k).strip().lower(): str(v) for k, v in (values or {}).items() if v not in (None, "")}
    missing = [v for v in needs(rec)["values"] if v not in values]
    if missing:
        return [], "this recording needs " + ", ".join(missing)
    out = []
    for st in rec.get("steps") or []:
        st = dict(st)
        if st.get("kind") == "type" and st.get("var"):
            st["value"] = _CONTROLS.sub("", values[st["var"]])[:MAX_VALUE]
        out.append(st)
    return out, ""


def lead_note(home, prefix: str = "") -> str:
    """One paragraph for the person's own lead: which recordings exist, by name. Names are
    the person's own words; nothing a page wrote is in it. '' when there is nothing to say."""
    try:
        rows = all_(home)
    except OSError:
        return ""
    if not rows:
        return ""
    names = ", ".join(f"“{r['name']}”" + (f" (needs {', '.join(needs(r)['values'])})" if needs(r)["values"] else "")
                      for r in rows[:12])
    return (f"\n\nRECORDINGS. The person keeps browser tasks that replay in a second or two with no AI steps: "
            f"{names}. When they ask for one of these, call {prefix}replay_recording with its name instead of "
            f"doing it step by step. After another browser task they may want again, offer to keep it "
            f"({prefix}save_recording).")


# ---- by voice, the prompt bar and the terminal: which recording did they mean? -----------

_LEAD = re.compile(r"^(please\s+)?(replay|run|do|start|play)\s+(the\s+|my\s+)?", re.I)
_TAIL = re.compile(r"\s+(recording|again|please|now)$", re.I)


def norm(text: str) -> str:
    t = re.sub(r"[^\w\s]", " ", str(text or "").lower())
    return " ".join(t.split())


def match(text: str, recs: list[dict]) -> dict | None:
    """The recording these words name, or None. Whole names only: the recording's name or
    one of its phrases, with or without "replay"/"run" in front. A launcher, never a guess:
    half a name starts nothing, because a replay acts in a signed-in browser."""
    said = norm(text)
    if not said:
        return None
    bare = said
    for _ in range(2):
        bare = _TAIL.sub("", _LEAD.sub("", bare)).strip()
    for r in recs:
        names = [norm(r.get("name"))] + [norm(p) for p in r.get("say") or []]
        if any(n and n in (said, bare) for n in names):
            return r
    return None


# ---- the files ---------------------------------------------------------------------------

def folder(home) -> Path:
    return Path(home) / FOLDER


def _path(home, rid: str) -> Path | None:
    return folder(home) / f"{rid}.json" if _ID.match(str(rid or "")) else None


def _read(p: Path) -> dict | None:
    try:
        rec, _ = clean(json.loads(p.read_text("utf-8")))
    except (OSError, ValueError):
        return None
    return rec if rec["id"] else None          # a flow made in Bento may have no steps yet


def all_(home) -> list[dict]:
    d = folder(home)
    if not d.is_dir():
        return []
    out = [r for r in (_read(p) for p in sorted(d.glob("r_*.json"))) if r]
    return sorted(out, key=lambda r: r["name"].lower())


def get(home, key: str) -> dict | None:
    """By id, or by name (case does not matter)."""
    p = _path(home, key)
    if p and p.is_file():
        return _read(p)
    want = norm(key)
    return next((r for r in all_(home) if norm(r["name"]) == want), None) if want else None


def save(home, rec: dict, empty_ok: bool = False) -> tuple[dict | None, list[str], str]:
    """Write a recording. (recording, what was dropped, '') or (None, [], why not).

    `empty_ok`: a flow made in Bento starts with no steps (`/api/recordings/new`), and a person
    may take its last step out. A draft from the recorder that kept nothing is still refused."""
    rec, dropped = clean(rec)
    if not rec["name"]:
        return None, dropped, "a recording needs a name"
    if not rec["steps"] and not empty_ok:
        return None, dropped, "nothing in it can be replayed"
    others = [r for r in all_(home) if r["id"] != rec["id"]]
    if any(norm(r["name"]) == norm(rec["name"]) for r in others):
        return None, dropped, f"there is already a recording called “{rec['name']}”"
    if not rec["id"]:
        if len(others) >= MAX_RECORDINGS:
            return None, dropped, f"{MAX_RECORDINGS} recordings are kept; remove one first"
        rec["id"] = "r_" + secrets.token_hex(5)
        rec["created"] = time.time()
    rec["updated"] = time.time()
    d = folder(home)
    d.mkdir(parents=True, exist_ok=True)
    with contextlib.suppress(OSError):
        os.chmod(d, 0o700)
    p = d / f"{rec['id']}.json"
    tmp = p.with_suffix(".tmp")
    fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(fd, "w", encoding="utf-8") as f:
        json.dump(rec, f, ensure_ascii=False, indent=1)
    os.replace(tmp, p)
    return rec, dropped, ""


def kept_name(rid: str, index: int) -> str:
    return f"rec.{rid}.{int(index)}"


def keep_secret(home, rid: str, index: int, value: str) -> tuple[dict | None, str]:
    """Keep what goes into one secret step in the person's own vault, so a replay types it
    for them. (recording, '') or (None, why not).

    The recorder never read what was typed there and still doesn't: the person types it
    once more, into Bento's own field, and it goes straight to the vault. The recording
    keeps only the vault's NAME for it. Whoever replays never sees the value: the browser
    tool fetches it at the moment of typing (tools.browser_type), so it is in no argument,
    card, ledger row, log line or model's context. Call this as the account whose vault it is."""
    from . import vault
    rec = get(home, rid)
    if not rec:
        return None, "no such recording"
    steps = rec.get("steps") or []
    if not (0 <= int(index) < len(steps)) or steps[int(index)].get("kind") != "type" \
            or not steps[int(index)].get("secret"):
        return None, "that step is not one you type a password or a code into"
    value = str(value or "")
    if not value or len(value) > MAX_VALUE:
        return None, "there is nothing to keep" if not value else "that is too long to keep"
    name = kept_name(rec["id"], int(index))
    try:
        vault.put(name, value)
        vault.note(name, f"Recording “{rec['name']}”: {target_words(steps[int(index)].get('target') or {})}")
    except Exception as e:      # noqa: BLE001  a locked vault says why
        return None, str(e) or "the vault could not keep it"
    steps[int(index)]["kept"] = name
    got, _dropped, why = save(home, rec)
    return (got, "") if got else (None, why)


def drop_secret(home, rid: str, index: int) -> tuple[dict | None, str]:
    """Stop keeping one: the vault forgets it and the replay asks the person again."""
    from . import vault
    rec = get(home, rid)
    if not rec:
        return None, "no such recording"
    steps = rec.get("steps") or []
    if not (0 <= int(index) < len(steps)) or not steps[int(index)].get("kept"):
        return None, "nothing is kept for that step"
    with contextlib.suppress(Exception):
        vault.forget(steps[int(index)]["kept"])
    steps[int(index)].pop("kept", None)
    got, _dropped, why = save(home, rec)
    return (got, "") if got else (None, why)


def delete(home, key: str) -> bool:
    rec = get(home, key)
    if not rec:
        return False
    # what it kept in the vault goes with it: a secret nothing can use is only a risk
    with contextlib.suppress(Exception):
        from . import vault
        for st in rec.get("steps") or []:
            if st.get("kept"):
                vault.forget(st["kept"])
    with contextlib.suppress(OSError):
        _path(home, rec["id"]).unlink()
        return True
    return False


def note_run(home, rid: str, result: dict) -> None:
    """How the last replay went, on the recording itself: the list reads it."""
    rec = get(home, rid)
    if not rec:
        return
    rec["runs"] = int(rec.get("runs") or 0) + 1
    stopped = result.get("stopped") or {}
    rec["last"] = {"ok": bool(result.get("ok")), "ms": int(result.get("ms") or 0), "at": time.time(),
                   "done": int(result.get("done") or 0), "total": int(result.get("total") or 0),
                   "why": _plain(stopped.get("why"), 200)}
    p = _path(home, rec["id"])
    with contextlib.suppress(OSError):
        tmp = p.with_suffix(".tmp")
        fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            json.dump(rec, f, ensure_ascii=False, indent=1)
        os.replace(tmp, p)


def result_words(name: str, res: dict) -> str:
    """How a replay ended, in one or two sentences. The tool, the toast and the CLI say this."""
    done, total, ms = int(res.get("done") or 0), int(res.get("total") or 0), int(res.get("ms") or 0)
    took = f"{ms / 1000:.1f} s" if ms >= 1000 else f"{ms} ms"
    if res.get("ok"):
        return f"Replayed “{name}”: {total} step{'s' if total != 1 else ''} in {took}."
    st = res.get("stopped") or {}
    at = f"step {int(st.get('step') or 0) + 1} of {total}" if total else "the start"
    what = f" ({st['words']})" if st.get("words") else ""
    why = str(st.get("why") or "it could not go on").rstrip(". ")
    return f"“{name}” stopped at {at}{what}: {why}. {done} done in {took}."
