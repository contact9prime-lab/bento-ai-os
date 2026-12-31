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

import json
import re
import shutil
from pathlib import Path

from . import chatpaths

#: The app bar a CLI reads beside the file (server.APP_BRIEF, set when the server loads).
BRIEF = ""

#: Said to a turn whose envelope can't write files, so an app build is answered with the fix.
READ_ONLY_NOTE = ("\n\nIf this turn asks you to build or change a Bento app: you can't here, because "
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
#: In the build folder: chat id -> the name of its new-app folder, kept after an unused one is
#: tidied away, so the next turn of that chat gets the same path back (a resumed CLI remembers it)
CHAT_DIRS = ".bento-chats.json"
#: What prepare writes into a new-app folder; a folder holding only these, with app.html empty,
#: was never used and is tidied away when the turn ends
_OURS = {"app.html", "APP_BRIEF.md", CHAT_MARK}


def _dirs(root: Path) -> dict:
    try:
        d = json.loads((root / CHAT_DIRS).read_text())
        return d if isinstance(d, dict) else {}
    except (OSError, ValueError):
        return {}


def _keep_dir(root: Path, cid: str, name: str) -> None:
    d = _dirs(root)
    d[cid] = name
    if len(d) > 500:                                    # oldest first: dicts keep their order
        d = dict(list(d.items())[-500:])
    try:
        root.mkdir(parents=True, exist_ok=True)
        (root / CHAT_DIRS).write_text(json.dumps(d))
    except OSError:
        pass


def tidy(checkouts: list[dict], rows: list[dict]) -> None:
    """Remove a new-app folder this turn never used: no app saved, app.html still empty and
    nothing else written. Every chat turn on an agent CLI gets one, so a workspace filled with
    a folder per question, each an empty app.html and a 14 KB brief (found by the chat test:
    15 of them after 17 tasks, and the agent offered to delete them as clutter). Its name is
    kept in CHAT_DIRS, so the chat's next turn is handed the same path."""
    from . import executors as execmod
    for co, row in zip(checkouts, rows):
        if co.get("app_id") or row.get("saved") or not co.get("dir"):
            continue
        d = Path(co["dir"])
        try:
            if not d.is_dir() or (d / execmod.APP_MARK).exists():
                continue
            if any(f.name not in _OURS for f in d.iterdir()):
                continue
            if (d / "app.html").is_file() and (d / "app.html").stat().st_size:
                continue
            cid = co.get("conversation_id") or ""
            if cid:
                _keep_dir(d.parent, cid, d.name)
            shutil.rmtree(d)
        except OSError:
            continue


def _chat_new_app(workspace: str, cid: str) -> dict | None:
    """This chat's earlier new-app folder that no app was saved from, as a checkout, or None."""
    from . import executors as execmod
    if not cid:
        return None
    root = Path(workspace).expanduser() / execmod.BUILD_DIRNAME
    try:
        kept = _dirs(root).get(cid)
        if kept and "/" not in kept and not kept.startswith(".") and not (root / kept).exists():
            # tidied away after a turn that built nothing: made again at the same path
            (root / kept).mkdir(parents=True)
            (root / kept / CHAT_MARK).write_text(cid)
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
        prev = None if studio_blank else chatpaths.app_here(store, cid)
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


#: Folders of the workspace whose files are something else: never read as "the app it wrote in the wrong place".
_ELSEWHERE = {"builds", "apps", "uploads", "documents", "stage", "projects", "missions", "node_modules", ".git"}
_LINKED = re.compile(r"""<link\b[^>]*?href=["']([^"':]+\.css)["'][^>]*>|<script\b([^>]*?)src=["']([^"':]+\.m?js)["']([^>]*)>\s*</script>""", re.I)


def _whole(page: Path) -> str:
    """The page with the style sheets and scripts beside it put inside, as an app is one file. '' when a file is missing."""
    html = page.read_text(encoding="utf-8", errors="replace")
    lost = []

    def put(m):
        f = (page.parent / (m.group(1) or m.group(3))).resolve()
        if page.parent.resolve() not in f.parents or not f.is_file() or f.stat().st_size > 1_500_000:
            lost.append(f.name)
            return m.group(0)
        body = f.read_text(encoding="utf-8", errors="replace")
        return f"<style>\n{body}\n</style>" if m.group(1) else f"<script{m.group(2) or ''}{m.group(4) or ''}>\n" + body.replace("</script", "<\\/script") + "\n</script>"
    out = _LINKED.sub(put, html)
    return "" if lost else out


def bring_in(checkouts: list[dict], workspace: str, text: str, reply: str, since: float) -> str:
    """An app was asked for and the page was written somewhere else in the workspace: put it in the app's own file, so it is
    saved, checked and shown like any other. Returns the name of the file it came from, or ''.

    Reported as "it builds an html app rather than an App Studio app". Only for a turn that asked for an app (making.py), whose app
    file stayed empty and which changed no app of this chat; only one whole page, written in this turn and named in the reply. The
    file it wrote stays where it is."""
    from . import making
    if making.thing(text) != "app":
        return ""
    new = next((c for c in checkouts if c and not c.get("app_id")), None)
    try:
        if not new or any(Path(c["path"]).read_text(encoding="utf-8", errors="replace") != (c.get("before") or "") for c in checkouts if c):
            return ""
        root, found = Path(workspace).expanduser().resolve(), []
        for p in root.rglob("*.htm*"):
            parts = p.relative_to(root).parts
            if parts[0] in _ELSEWHERE or any(x.startswith(".") or x == "node_modules" for x in parts) or p.is_symlink() or not p.is_file():
                continue
            st = p.stat()
            if st.st_mtime >= since - 1 and st.st_size <= 2_000_000 and p.name.lower() in (reply or "").lower():
                found.append(p)
        if len(found) != 1:
            return ""
        html = _whole(found[0])
        if "</html>" not in html.lower() or "<script" not in html.lower():
            return ""                       # half a page, one that needs files it hasn't got, or a page that does nothing
        Path(new["path"]).write_text(html, encoding="utf-8")
        return found[0].name
    except OSError:
        return ""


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
    tidy(checkouts, out)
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
