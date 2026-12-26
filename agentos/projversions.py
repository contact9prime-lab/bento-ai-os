"""A project's versions: every change its team makes is kept, and any of them can be gone back to.

Asked for as "the version control has to be maintained for the project". A project was a git repository from its first day,
and the only commit in it was the first one until an agent thought of `project_push`: a week of work was one uncommitted
folder. Now Bento keeps a version itself, a moment after the files go quiet, whoever changed them.

- **A version is a commit on the project's working branch** (`WORK`), never on its main branch, which still changes only when a
  person merges. What was asked for is kept beside it on this computer (a git note, which a push doesn't take), so a chat's
  words never land in a repository other people read; the commit itself says which files changed.
- **On GitHub too, when the project is there and its team's branches may go ahead** (`autonomy` "previews"). With "ask" it
  stays here until somebody presses Send to GitHub.
- **A file that looks like a secret is left out and named** (by its name, or a key-shaped line in it), and so is one too big
  for GitHub.
- **Going back is a new version**, so nothing is ever lost by it.

No asyncio and no server state: `bento project versions` works with the server down.
"""

from __future__ import annotations

import contextlib
import os
import re
import subprocess
import time
from pathlib import Path

from . import gitlink, projects as pm

WORK = "bento/work"
QUIET_S = 45.0                 # the files have to be quiet this long, or a version is half a change
LONGEST_S = 15 * 60.0          # but work that never goes quiet is kept this often
MAX_FILE = 50 * 1024 * 1024
SCAN_MAX = 1024 * 1024
NOTES = "refs/notes/bento"
SECRET_NAME = re.compile(r"(^|/)(\.env(\.(?!example$|sample$|template$)[^/]*)?|[^/]*\.(pem|key|p12|pfx|keystore|jks)|id_(rsa|ed25519|ecdsa|dsa)|"
                         r"\.netrc|\.npmrc|\.pypirc|credentials\.json|service-account[^/]*\.json)$", re.I)
_WAITING: dict = {}            # (home, project) -> when its files were first seen changed


def run(folder: Path, *args, stdin: bytes | None = None, check: bool = True, timeout: float = 120.0, who: str = "") -> bytes:
    """git in the project's folder, raw bytes, with the account's GitHub sign-in and no program of the folder's own."""
    from .tools import git_shell_env
    env = {**os.environ, **gitlink.git_env()}
    n = int(env.get("GIT_CONFIG_COUNT") or 0)
    safe = git_shell_env()
    for i in range(int(safe.pop("GIT_CONFIG_COUNT", 0))):       # both lists, one after the other
        env[f"GIT_CONFIG_KEY_{n + i}"], env[f"GIT_CONFIG_VALUE_{n + i}"] = safe.pop(f"GIT_CONFIG_KEY_{i}"), safe.pop(f"GIT_CONFIG_VALUE_{i}")
        env["GIT_CONFIG_COUNT"] = str(n + i + 1)
    env.update(safe)
    name = f"{who} (Bento)" if who else "Bento"
    env.update({"GIT_AUTHOR_NAME": name, "GIT_COMMITTER_NAME": "Bento", "GIT_AUTHOR_EMAIL": "bento@localhost", "GIT_COMMITTER_EMAIL": "bento@localhost"})
    r = subprocess.run(["git", *args], cwd=str(folder), env=env, capture_output=True, input=stdin, timeout=timeout)
    if check and r.returncode != 0:
        tail = (r.stderr or r.stdout or b"").decode("utf-8", "replace").strip().splitlines()[-1:] or ["git failed"]
        raise pm.ProjectError(f"git {args[0]}: {tail[0][:240]}")
    return r.stdout or b""


def words(folder: Path, *args, **kw) -> str:
    return run(folder, *args, **kw).decode("utf-8", "replace").strip()


def here(cfg: dict, p: dict) -> Path | None:
    f = pm.folder_of(cfg, p)
    return f if (f / ".git").is_dir() else None


def changed(folder: Path) -> list[str]:
    """The files that differ from the last version, new and deleted ones too."""
    out, raw = [], run(folder, "status", "--porcelain=v1", "-z", "-uall", check=False).split(b"\0")
    i = 0
    while i < len(raw):
        row = raw[i].decode("utf-8", "surrogateescape")
        if len(row) > 3:
            out.append(row[3:])
            if row[0] in "RC":                      # a rename says both names
                i += 1
                if i < len(raw):
                    out.append(raw[i].decode("utf-8", "surrogateescape"))
        i += 1
    return out


def left_out(folder: Path, files: list[str]) -> list[dict]:
    """Which of these don't go into a version, and why."""
    from .agentbundle import leak_scan
    out = []
    for f in files:
        full = folder / f
        try:
            if not full.is_file() or full.is_symlink():
                continue
            size = full.stat().st_size
            if SECRET_NAME.search(f):
                out.append({"file": f, "why": "its name says it holds a secret"})
            elif size > MAX_FILE:
                out.append({"file": f, "why": "it's over 50 MB, too big to keep on GitHub"})
            elif size <= SCAN_MAX:
                b = full.read_bytes()
                hit = [] if b"\0" in b[:4096] else leak_scan(b.decode("utf-8", "replace"))
                if hit:
                    out.append({"file": f, "why": f"line {hit[0]['line']} looks like {hit[0]['looks_like']}"})
        except OSError:
            continue
    return out


def _subject(files: list[str]) -> str:
    one = files[0] if len(files[0]) <= 60 else "…" + files[0][-58:]
    return f"Changed {one}" if len(files) == 1 else f"Changed {one} and {len(files) - 1} more"


def asked_for(store, p: dict, since: float) -> tuple[str, str]:
    """(what was asked for, who worked on it) since the last version, read from the project's own chats and runs."""
    sid, ask, who = p.get("space_id") or "", "", ""
    if not sid:
        return "", ""
    with contextlib.suppress(Exception):
        r = store.db.execute("SELECT m.content FROM messages m JOIN conversations c ON c.id=m.conversation_id WHERE c.space_id=? AND m.role='user' "
                             "AND m.created_at>? ORDER BY m.created_at DESC LIMIT 1", (sid, since)).fetchone()
        ask = str(r["content"]) if r else ""
    with contextlib.suppress(Exception):
        r = store.db.execute("SELECT ref FROM fabric_runs WHERE space_id=? AND COALESCE(finished_at, started_at)>? "
                             "ORDER BY started_at DESC LIMIT 1", (sid, since)).fetchone()
        if r:
            who = str(r["ref"] or "")
    return " ".join(ask.split())[:200], who[:40]


def _work_branch(folder: Path, main: str) -> str:
    """The branch versions go on. Never the main one: that changes when a person merges."""
    cur = words(folder, "rev-parse", "--abbrev-ref", "HEAD", check=False)
    if cur and cur not in (main, "HEAD"):
        return cur
    name = WORK
    if words(folder, "rev-parse", "--verify", "--quiet", name, check=False):
        base = words(folder, "merge-base", "HEAD", name, check=False)
        if base != words(folder, "rev-parse", name):               # it holds work this branch hasn't: leave it alone
            name = f"{WORK}-{time.strftime('%m%d-%H%M%S')}"
    run(folder, "checkout", "-q", "-B", name)
    return name


def _busy(folder: Path) -> bool:
    g = folder / ".git"
    return any((g / x).exists() for x in ("MERGE_HEAD", "rebase-merge", "rebase-apply", "CHERRY_PICK_HEAD", "index.lock"))


def save(cfg: dict, store, p: dict, ask: str = "", who: str = "", subject: str = "", only=None) -> dict | None:
    """Keep what changed as a version. None when nothing did."""
    folder = here(cfg, p)
    if folder is None or _busy(folder):
        return None
    files = changed(folder)
    if not files:
        return None
    out = left_out(folder, files)
    names = {x["file"] for x in out}
    keep = [f for f in files if f not in names]
    if out != (p.get("left_out") or []):
        p = pm.update(p["name"], left_out=out[:20])
    if not keep:
        return None
    since = float(words(folder, "log", "-1", "--format=%ct", check=False) or 0)
    if not ask and store is not None:
        ask, who2 = asked_for(store, p, since)
        who = who or who2
    main = p.get("branch") or "main"
    branch = _work_branch(folder, main)
    run(folder, "add", "-A", "--pathspec-from-file=-", "--pathspec-file-nul", stdin=b"\0".join(f.encode("utf-8", "surrogateescape") for f in keep))
    if not run(folder, "diff", "--cached", "--name-only", "-z", check=False).strip(b"\0"):
        return None
    run(folder, "commit", "-q", "-m", subject or _subject(keep), who=who)
    sha = words(folder, "rev-parse", "HEAD")
    if ask:
        with contextlib.suppress(Exception):
            run(folder, "notes", "--ref", NOTES, "add", "-f", "-m", ask, sha)
    sent, why = False, ""
    if p.get("repo") and p.get("autonomy") == "previews":
        sent, why = send(cfg, p)
    return {"id": sha, "branch": branch, "files": len(keep), "left_out": out, "sent": sent, "why": why}


def send(cfg: dict, p: dict) -> tuple[bool, str]:
    """Put the working branch on GitHub: (sent, why not)."""
    folder = here(cfg, p)
    if folder is None or not p.get("repo"):
        return False, "this project isn't on GitHub"
    b = words(folder, "rev-parse", "--abbrev-ref", "HEAD", check=False)
    if b in ("", "HEAD", p.get("branch") or "main"):
        return False, "there's nothing on a branch of its own yet"
    try:
        run(folder, "push", "-q", "-u", "origin", f"HEAD:refs/heads/{b}", timeout=180)
        err = ""
    except (pm.ProjectError, subprocess.TimeoutExpired) as e:
        err = "GitHub has changes on that branch this computer hasn't. Press Get the latest." if "reject" in str(e) or "fetch first" in str(e) else str(e)[:240]
    if err != (p.get("send_error") or ""):
        pm.update(p["name"], send_error=err)
    return not err, err


def latest(cfg: dict, store, p: dict) -> dict:
    """Bring in what others put on GitHub: the main branch, and this branch if somebody added to it."""
    folder = here(cfg, p)
    if folder is None or not p.get("repo"):
        raise pm.ProjectError("this project isn't on GitHub")
    save(cfg, store, p, subject="Before getting the latest from GitHub")
    main = p.get("branch") or "main"
    run(folder, "fetch", "-q", "origin", timeout=180)
    cur = words(folder, "rev-parse", "--abbrev-ref", "HEAD")
    before, got = words(folder, "rev-parse", "HEAD"), []
    for ref in dict.fromkeys([f"origin/{cur}", f"origin/{main}"]):
        if not words(folder, "rev-parse", "--verify", "--quiet", ref, check=False):
            continue
        n = int(words(folder, "rev-list", "--count", f"HEAD..{ref}", check=False) or 0)
        if not n:
            continue
        try:
            run(folder, "merge", "--no-edit", "-q", ref)
        except pm.ProjectError:
            clash = [x for x in words(folder, "diff", "--name-only", "--diff-filter=U", check=False).splitlines() if x][:6]
            run(folder, "merge", "--abort", check=False)
            raise pm.ProjectError("both sides changed " + (", ".join(clash) or "the same lines") + ". Nothing was brought in. "
                                  "Ask the project's chat to merge it, or do it on GitHub.") from None
        got.append(n)
    pm.update(p["name"], send_error="")
    return {"ok": True, "changes": sum(got), "from": before[:7]}


def _who(author: str) -> str:
    return "" if author == "Bento" else author.removesuffix(" (Bento)")


def listing(cfg: dict, p: dict, limit: int = 40) -> dict:
    """What the page shows: {versions: [{id, title, asked, who, at, files, sent}], branch, waiting, behind, left_out}."""
    folder = here(cfg, p)
    if folder is None:
        return {"versions": [], "here": False}
    sep, end = "\x1f", "\x1e"
    # not `words`: strip() takes these separators for spaces
    raw = run(folder, "log", f"-{limit}", "--first-parent", f"--notes={NOTES}", f"--format={end}%H{sep}%s{sep}%an{sep}%ct{sep}%N{sep}", "--shortstat",
              check=False).decode("utf-8", "replace")
    main = p.get("branch") or "main"
    cur = words(folder, "rev-parse", "--abbrev-ref", "HEAD", check=False)
    unsent = set()
    if p.get("repo"):
        ups = f"origin/{cur}" if words(folder, "rev-parse", "--verify", "--quiet", f"origin/{cur}", check=False) else f"origin/{main}"
        unsent = set(words(folder, "rev-list", f"{ups}..HEAD", f"-{limit}", check=False).split())
    out = []
    for row in raw.split(end)[1:]:
        c = row.split(sep)
        if len(c) < 6:
            continue
        m = re.search(r"(\d+) files? changed", c[5])
        out.append({"id": c[0], "title": c[1][:160], "who": _who(c[2]), "at": float(c[3] or 0), "asked": " ".join(c[4].split())[:200],
                    "files": int(m.group(1)) if m else 0, "sent": bool(p.get("repo")) and c[0] not in unsent})
    behind = int(words(folder, "rev-list", "--count", f"HEAD..origin/{main}", check=False) or 0) if p.get("repo") else 0
    return {"here": True, "versions": out, "branch": cur, "main": main, "waiting": len(changed(folder)), "behind": behind,
            "left_out": p.get("left_out") or [], "send_error": p.get("send_error") or "", "repo": p.get("repo") or ""}


SHA = re.compile(r"[0-9a-f]{7,40}")


def _need(cfg: dict, p: dict, sha: str) -> tuple[Path, str]:
    folder = here(cfg, p)
    if folder is None:
        raise pm.ProjectError("this project's files aren't on this computer")
    if not SHA.fullmatch(str(sha or "")):
        raise pm.ProjectError("which version?")
    full = words(folder, "rev-parse", "--verify", "--quiet", f"{sha}^{{commit}}", check=False)
    if not full:
        raise pm.ProjectError("there's no such version")
    return folder, full


def one(cfg: dict, p: dict, sha: str) -> dict:
    """What a version changed: each file with its lines, capped."""
    folder, full = _need(cfg, p, sha)
    parent = words(folder, "rev-parse", "--verify", "--quiet", f"{full}^", check=False) or "4b825dc642cb6eb9a060e54bf8d69288fbee4904"
    files = []
    for row in words(folder, "diff", "--no-ext-diff", "--no-textconv", "--numstat", "--no-renames", parent, full).splitlines()[:60]:
        a, d, name = (row.split("\t") + ["", "", ""])[:3]
        files.append({"file": name, "added": int(a) if a.isdigit() else None, "removed": int(d) if d.isdigit() else None})
    text = run(folder, "diff", "--no-ext-diff", "--no-textconv", "--no-color", "--no-renames", "-U2", parent, full).decode("utf-8", "replace")
    return {"id": full, "files": files, "diff": text[:60_000], "more": len(text) > 60_000}


def go_back(cfg: dict, store, p: dict, sha: str) -> dict:
    """The project's files as they were at that version. What's here now is kept as a version first, and going back is one too."""
    folder, full = _need(cfg, p, sha)
    save(cfg, store, p, subject="Before going back")
    if words(folder, "rev-parse", f"{full}^{{tree}}") == words(folder, "rev-parse", "HEAD^{tree}"):
        raise pm.ProjectError("the project is already as it was then")
    _work_branch(folder, p.get("branch") or "main")
    run(folder, "read-tree", "--reset", "-u", full)
    day = time.strftime("%-d %b, %H:%M", time.localtime(float(words(folder, "show", "-s", "--format=%ct", full) or 0)))
    run(folder, "commit", "-q", "--allow-empty", "-m", f"Went back to the version of {day}")
    new = words(folder, "rev-parse", "HEAD")
    pm._ledger(store, "project.version", p["name"], f"put {p['name']} back to the version of {day} ({full[:7]})")
    if p.get("repo") and p.get("autonomy") == "previews":
        send(cfg, p)
    return {"ok": True, "id": new, "words": f"Back to the version of {day}"}


def due(cfg: dict, store, now: float | None = None) -> list[str]:
    """Keep a version of every project of this account whose files have gone quiet: the names that got one."""
    now, done, home = now or time.time(), [], str(pm._home())
    for p in pm.load_all():
        folder = here(cfg, p)
        if folder is None or p.get("broken") or p.get("versions") is False:
            continue
        key = (home, p["name"])
        try:
            files = changed(folder)
            left = {x["file"] for x in p.get("left_out") or []}
            if not [f for f in files if f not in left]:
                _WAITING.pop(key, None)
                continue
            first = _WAITING.setdefault(key, now)
            newest = max([(folder / f).stat().st_mtime for f in files if (folder / f).is_file()] or [0])
            if now - newest < QUIET_S and now - first < LONGEST_S:
                continue
            if save(cfg, store, p):
                done.append(p["name"])
            _WAITING.pop(key, None)
        except (pm.ProjectError, OSError, subprocess.SubprocessError, ValueError):
            continue
    return done


def to_github(cfg: dict, store, p: dict, repo: str = "", private: bool = True) -> dict:
    """Put a project that lives on this computer on GitHub: a new repository, or an empty one that is already there."""
    folder = here(cfg, p)
    if folder is None:
        raise pm.ProjectError("this project's files aren't on this computer")
    if p.get("repo"):
        raise pm.ProjectError(f"it's on GitHub already: {p['repo']}")
    if repo:
        r = gitlink.repo(repo)
        if not r["empty"]:
            raise pm.ProjectError(f"{r['full']} has files in it. Choose an empty repository, or make a new one.")
    else:
        r = gitlink.create_repo(p["name"], private=private, description=p.get("title") or "")
    main = p.get("branch") or "main"
    run(folder, "remote", "remove", "origin", check=False)
    run(folder, "remote", "add", "origin", gitlink.clone_url(r["full"]))
    run(folder, "push", "-q", "-u", "origin", f"refs/heads/{main}:refs/heads/{main}", timeout=300)
    p = pm.update(p["name"], repo=r["full"], send_error="")
    pm._ledger(store, "project.github", p["name"], f"put {p['name']} on GitHub as {r['full']}")
    save(cfg, store, p)
    if p.get("autonomy") == "previews":
        send(cfg, p)
    return {"ok": True, "repo": r["full"], "url": f"{gitlink.web_base()}/{r['full']}"}
