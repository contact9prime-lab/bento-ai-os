"""An app built in a chat turn on an agent CLI: a file to write it into, and the save.

An agent CLI (Claude Code, Gemini CLI, Codex) cannot call `create_app`: it writes files.
So a chat turn hands it ONE empty file to put an app in when it is asked for one, and a
follow-up in a chat that already built an app gets that app's file instead, so "make it
refresh every five minutes" is its next version rather than a second app. After the
turn, whatever it wrote is saved as an app version that records the chat (App Studio's
Builder lists it with that conversation, `memory.app_conversations`).

The desktop chat (`server._run_chat`) did this and the phone did not. Reported from
Telegram: "build a new application that provides news" on Claude Code wrote the HTML in
a scratch folder, invented an `app-installer` specialist to call `create_app`, was
refused reading the file four times, pasted the whole app inline, and the app it saved
had no chat behind it, so App Studio's Builder knew nothing of it. One module now, used
by both (`phoneturn._on_cli` through `executors.forward(build=)`).

Stdlib only, no server import: the brief's text is the server's (`APP_BRIEF`, written
from the Studio's own bar) and is handed in through `BRIEF` when the server loads.
"""
from __future__ import annotations

import re
from pathlib import Path

#: The app bar a CLI reads beside the file (server.APP_BRIEF, set when the server loads).
BRIEF = ""

#: Said to a turn whose envelope can't write files, so an app build is answered with the fix.
READ_ONLY_NOTE = ("\n\nIf this turn asks you to build or change an AgentOS app: you can't here, because "
                  "Settings → Executors gives you no Write or Edit tool. Say so in one line and how to "
                  "fix it (tick Write and Edit in Settings → Executors, or build it in App Studio). Do not "
                  "write the app any other way, through a terminal or a helper agent: it would not reach "
                  "App Studio.")


def name_for(prompt: str) -> str:
    """'build an application that tracks prices…' → 'Tracks Prices…', not 'Build An Applicati'."""
    p = re.sub(r"^(?:please\s+)?(?:(?:can|could|would)\s+you\s+)?(?:build|create|make|design)\s+(?:me\s+)?"
               r"(?:an?\s+)?(?:new\s+)?(?:(?:application|app|tool|widget|dashboard|page)\b)?\s*"
               r"(?:(?:that|which|to|for)\b)?\s*",
               "", (prompt or "").strip(), flags=re.IGNORECASE).strip()
    p = (p or prompt or "App").strip()
    out = ""
    for w in p.split():  # whole words up to ~30 chars — never cut mid-word
        if len(out) + len(w) + 1 > 30:
            break
        out = (out + " " + w).strip()
    return (out or p[:30]).title()


def write_brief(folder) -> str:
    """APP_BRIEF.md beside an app being built by an agent CLI; returns its path ('' on failure)."""
    if not BRIEF:
        return ""
    try:
        p = Path(folder) / "APP_BRIEF.md"
        p.write_text(BRIEF)
        return str(p)
    except Exception:
        return ""


#: In a new-app build folder: the conversation it was handed to (prepare reuses it next turn)
CHAT_MARK = ".bento-chat"


def _chat_new_app(workspace: str, cid: str) -> dict | None:
    """This chat's earlier new-app folder that no app was saved from, as a checkout, or None."""
    from . import executors as execmod
    if not cid:
        return None
    root = Path(workspace).expanduser() / execmod.BUILD_DIRNAME
    try:
        for mark in root.glob(f"*/{CHAT_MARK}"):
            d = mark.parent
            if mark.read_text().strip() != cid or (d / execmod.APP_MARK).exists():
                continue
            path = d / "app.html"
            before = path.read_text(encoding="utf-8") if path.is_file() else ""
            if not path.is_file():
                path.write_text("", encoding="utf-8")
            return {"app_id": "", "name": d.name.replace("-", " ").strip() or "New app", "icon": "",
                    "description": "", "path": str(path), "dir": str(d), "before": before}
    except OSError:
        pass
    return None


def prepare(store, env, cid: str, text: str, *, studio_blank: bool = False) -> list[dict]:
    """The files this turn may build or change an app in, with the notes that say so
    added to `env.context`. Returns the checkouts to `commit` after the turn.

    A new, EMPTY app file every turn (the note is conditional, so a turn that was not an
    app build installs nothing), and, when this chat already built an app, that app
    checked out too, so a follow-up lands as its next version. Every version a turn
    saves records the chat."""
    from . import executors as execmod
    out: list[dict] = []
    if not any(t in (env.tools or ()) for t in ("Write", "Edit")):
        # It can't write a file, so it can't build one: say so before it writes a whole app
        # in its head and then reaches for the terminal to save it (found on the live run,
        # where it asked twice to `cat >` the app through the shared terminal).
        env.context += READ_ONLY_NOTE
        return out
    try:
        # A chat that has a new-app folder from an earlier turn, with no app saved from it yet,
        # keeps it: a CLI resuming its session writes to the file it was given then. Found on
        # the live run, where turn 1 offered a registry app and turn 2 ("build my own") built
        # into turn 1's file while turn 2's stayed empty, so nothing was saved.
        co = _chat_new_app(env.workspace, cid) or execmod.new_app_checkout(env.workspace, name_for(text))
        if cid:
            (Path(co["dir"]) / CHAT_MARK).write_text(cid)
        co["brief"] = write_brief(co["dir"])
        env.context += execmod.new_app_note(co)
        out.append(co)
    except Exception:
        pass
    try:
        # not in App Studio with nothing picked: what is on screen there is a new app
        prev = None if studio_blank else store.app_for_conversation(cid)
        if prev:
            chat_app = execmod.checkout_app(store, prev["id"], env.workspace)
            built = build_of(env.workspace, prev["id"])
            if chat_app and built:
                # the file it was built in, not a second copy: a CLI resuming its session edits
                # the file it remembers, and the live run's follow-up landed there and was lost
                built.write_text(chat_app["before"], encoding="utf-8")
                chat_app.update(path=str(built), dir=str(built.parent))
            if chat_app:
                chat_app["brief"] = write_brief(chat_app["dir"])
                env.context += execmod.chat_app_note(chat_app)
                out.insert(0, chat_app)
    except Exception:
        pass
    for co in out:
        co["conversation_id"] = cid
    return out


def build_of(workspace: str, app_id: str):
    """The app.html a chat first built this app in (executors.APP_MARK), or None."""
    from . import executors as execmod
    root = Path(workspace).expanduser() / execmod.BUILD_DIRNAME
    try:
        for mark in root.glob(f"*/{execmod.APP_MARK}"):
            if mark.read_text().strip() == app_id and (mark.parent / "app.html").is_file():
                return mark.parent / "app.html"
    except OSError:
        pass
    return None


def commit(store, checkouts: list[dict], text: str, *, finished: bool, where: str = "Chat") -> list[dict]:
    """Save what the turn wrote: one row per checkout, {name, new, saved, why}.

    Runs in the caller's `finally`: a turn stopped after the app was written still
    installs it, and `commit_app` refuses a file that does not read as a whole document."""
    from . import executors as execmod
    out = []
    for co in checkouts:
        new = not co.get("app_id")
        ok, why = execmod.commit_app(store, co, note=f"in {where}: {text[:110]}", finished=finished)
        out.append({"name": co.get("name", ""), "new": new, "saved": ok, "why": why,
                    "app_id": co.get("app_id", "")})
    return out


def said(rows: list[dict]) -> str:
    """One line for a surface with no app card (a phone): what was saved, and where."""
    lines = []
    for r in rows:
        if r["saved"]:
            lines.append(f"▦ {r['name']} is in App Studio" + (" as a new app, on your desktop" if r["new"]
                                                               else " as its next version")
                         + ". It remembers this chat, so ask here to change it.")
        elif r["why"]:
            lines.append("▦ " + r["why"])
    return "\n".join(lines)
