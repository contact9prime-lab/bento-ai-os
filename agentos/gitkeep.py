"""Your files and what Bento remembers, kept in a private GitHub repository of yours.

Asked for as "GitHub can be used as a storage as well for the files and memories as well". An older rule said memory doesn't
go on GitHub (keep.py, a cloud machine's whole home); the owner has since asked for it, so this is a second, different thing:
readable files a person can open, compare and go back to on GitHub, chosen by them and off until they do. It is not a backup of the
machine: chats, passwords, settings and accounts never go.

    README.md            what this is
    files/…              the workspace's documents, as they are (projects have repositories of their own)
    memory/about-you.md  what Bento remembers, one file per project or company as well
    memory/people-and-things.md   the knowledge graph, as sentences
    memory/soul.md       how Bento works with you
    memory/memory.json   the same memory, for bringing it back on another computer

- **Private or nothing.** The repository is checked before every save; one that became public stops it and says so.
- **A line that looks like a key stops that file**, not the rest (agentbundle's leak rules), and it is named.
- **What somebody changed on GitHub comes back.** A file untouched here is updated; one changed on both sides arrives beside
  yours as "name (from GitHub)". Nothing here is ever deleted by GitHub.
- **Bringing it back only adds.** A file or a memory that is here already stays as it is.
- **A person's switch**, a ledger row each time; no agent tool reaches it.

No asyncio: `bento github` works with the server down.
"""

from __future__ import annotations

import contextlib
import hashlib
import json
import os
import re
import shutil
import threading
import time
from pathlib import Path

from . import gitlink, projects as pm
from .projversions import MAX_FILE, SECRET_NAME, run, words

DIR = ".github-keep"                 # the working copy, in the account's home; never backed up (backup.SKIP_NAMES)
MARK = ".bento-keep.json"
EVERY_S = 10 * 60.0
MAX_FILES, MAX_ALL = 20_000, 1024 * 1024 * 1024
SKIP_DIRS = {"node_modules", "__pycache__", "projects", "venv", "dist", "build"}
_LOCK = threading.Lock()


class KeepError(Exception):
    """A sentence for the person."""


def conf(cfg: dict) -> dict:
    c = (cfg or {}).get("github_keep")
    c = c if isinstance(c, dict) else {}
    repo = str(c.get("repo") or "")
    return {"on": bool(c.get("on")) and bool(repo), "repo": repo if gitlink.REPO_RE.fullmatch(repo) else "",
            "files": c.get("files") is not False, "memory": c.get("memory") is not False}


def _dir() -> Path:
    return pm._home() / DIR


def _state() -> dict:
    try:
        d = json.loads((_dir() / "state.json").read_text())
        return d if isinstance(d, dict) else {}
    except (OSError, ValueError):
        return {}


def _keep_state(**kw) -> dict:
    d = {**_state(), **kw}
    p = _dir() / "state.json"
    p.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
    tmp = p.with_suffix(f".{os.getpid()}.tmp")
    tmp.write_text(json.dumps(d))
    os.chmod(tmp, 0o600)
    tmp.replace(p)
    return d


def _workspace(cfg: dict) -> Path:
    return Path(os.path.expanduser(str(cfg.get("workspace") or "~/AgentOS"))).resolve()


# ---- what goes -----------------------------------------------------------------------------

def documents(cfg: dict) -> tuple[dict, list[dict]]:
    """({path in the workspace: file}, what is left out and why)."""
    root, out, skipped, total = _workspace(cfg), {}, [], 0
    if not root.is_dir():
        return out, skipped
    for at, dirs, files in os.walk(root):
        here = Path(at)
        dirs[:] = sorted(d for d in dirs if not d.startswith(".") and d not in SKIP_DIRS and not (here / d).is_symlink()
                         and not (here / d / ".git").exists())
        for f in sorted(files):
            p = here / f
            rel = p.relative_to(root).as_posix()
            if f.startswith(".") or p.is_symlink() or not p.is_file():
                continue
            size = p.stat().st_size
            if SECRET_NAME.search(rel):
                skipped.append({"file": rel, "why": "its name says it holds a secret"})
            elif size > MAX_FILE:
                skipped.append({"file": rel, "why": "it's over 50 MB, too big for GitHub"})
            elif len(out) >= MAX_FILES or total + size > MAX_ALL:
                skipped.append({"file": rel, "why": "there are more files than one repository should hold"})
            else:
                out[rel], total = p, total + size
    return out, skipped


def _slug(name: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", str(name or "").lower()).strip("-")[:50] or "other"


def _line(text: str) -> str:
    return " ".join(str(text or "").split())


def memory(store) -> dict:
    """{file name: text}: what Bento remembers, readable, and once more as data."""
    from . import config
    spaces = {s["id"]: s["name"] for s in store.list_spaces(include_archived=True)}
    rows = [dict(r) for r in store.db.execute("SELECT content, pinned, COALESCE(space_id,'') AS space_id, created_at, updated_at FROM memories "
                                              "WHERE scope='user' ORDER BY pinned DESC, created_at").fetchall()]
    by: dict = {}
    for r in rows:
        by.setdefault(r["space_id"], []).append(r)
    out = {}
    for sid, ms in by.items():
        title = "What Bento remembers" if not sid else f"What Bento remembers in {spaces.get(sid, 'a project that is gone')}"
        name = "about-you.md" if not sid else f"{_slug(spaces.get(sid, sid))}.md"
        body = "\n".join(f"- {_line(m['content'])}{'  *(always in mind)*' if m['pinned'] else ''}" for m in ms)
        out[name] = (out[name] + "\n" if name in out else "") + f"# {title}\n\n{body}\n"
    every = [dict(r) for r in store.db.execute(
        "SELECT s.name AS s, s.type AS st, e.relation AS r, d.name AS o, d.type AS ot, COALESCE(e.space_id,'') AS space_id FROM kg_edges e "
        "JOIN kg_nodes s ON s.id=e.src JOIN kg_nodes d ON d.id=e.dst ORDER BY s.name, e.created_at").fetchall()]
    if every:
        out["people-and-things.md"] = "# People and things Bento knows\n\n" + "\n".join(
            f"- {_line(f['s'])} {_line(f['r']).replace('_', ' ')} {_line(f['o'])}" for f in every) + "\n"
    with contextlib.suppress(Exception):
        soul = config.load_soul()
        if soul.strip():
            out["soul.md"] = soul.rstrip() + "\n"
    data = {"memories": [{"text": m["content"], "pinned": bool(m["pinned"]), "in": spaces.get(m["space_id"], ""), "at": m["created_at"]} for m in rows],
            "facts": [{"s": f["s"], "st": f["st"], "r": f["r"], "o": f["o"], "ot": f["ot"], "in": spaces.get(f["space_id"], "")} for f in every]}
    out["memory.json"] = json.dumps(data, indent=1, ensure_ascii=False) + "\n"
    return out


README = """# Kept by Bento

Bento saves your files and what it remembers here, so every version is kept.

- `files/` is your workspace. Change a file here and Bento brings the change to your computer.
- `memory/` is what Bento remembers, to read. To change it, tell Bento.

Chats, passwords and settings never come here.
"""


# ---- saving --------------------------------------------------------------------------------

def _tree(c: dict) -> Path:
    return _dir() / "tree"


def _check(full: str) -> dict:
    r = gitlink.repo(full)
    if not r["private"]:
        raise KeepError(f"{r['full']} is public. Bento keeps files and memory only in a private repository.")
    return r


def _open(c: dict) -> Path:
    """The working copy of the repository, brought up to what GitHub has."""
    t, r = _tree(c), _check(c["repo"])
    url = gitlink.clone_url(r["full"])
    if (t / ".git").is_dir() and words(t, "remote", "get-url", "origin", check=False) != url:
        shutil.rmtree(t)                             # another repository was chosen; this copy is only a copy
        _keep_state(seen={}, last={})
    if not (t / ".git").is_dir():
        t.mkdir(parents=True, exist_ok=True, mode=0o700)
        run(t, "init", "-q", "-b", "main")
        run(t, "remote", "add", "origin", url)
    run(t, "config", "core.autocrlf", "false")
    run(t, "fetch", "-q", "origin", timeout=300)
    if words(t, "rev-parse", "--verify", "--quiet", "origin/main", check=False) and not words(t, "rev-parse", "--verify", "--quiet", "HEAD", check=False):
        run(t, "reset", "-q", "--hard", "origin/main")
    return t


def is_keep(t: Path) -> bool:
    return (t / MARK).is_file()


def _sha(p: Path) -> str:
    h = hashlib.sha256()
    with open(p, "rb") as f:
        while b := f.read(1 << 20):
            h.update(b)
    return h.hexdigest()


def _inside(root: Path, rel: str) -> Path | None:
    """A path from the repository, inside the workspace, or None: no way out, no hidden part, through no link."""
    parts = rel.split("/")
    if not rel or rel.startswith("/") or any(x in ("", ".", "..") or x.startswith(".") for x in parts) or SECRET_NAME.search(rel):
        return None
    p = root
    for x in parts:
        p = p / x
        if p.is_symlink():
            return None
    return p


def _beside(p: Path) -> Path:
    n, q = 1, p.with_name(f"{p.stem} (from GitHub){p.suffix}")
    while q.exists():
        n += 1
        q = p.with_name(f"{p.stem} (from GitHub {n}){p.suffix}")
    return q


def _bring_changes(cfg: dict, t: Path, last: dict) -> list[str]:
    """What somebody changed on GitHub since the last save, brought to this computer."""
    if not words(t, "rev-parse", "--verify", "--quiet", "origin/main", check=False):
        return []
    old = words(t, "rev-parse", "HEAD", check=False)
    if not old or words(t, "rev-parse", "origin/main") == old or not int(words(t, "rev-list", "--count", "HEAD..origin/main", check=False) or 0):
        return []
    root, got = _workspace(cfg), []
    base = words(t, "merge-base", "HEAD", "origin/main", check=False) or old
    names = run(t, "diff", "--name-only", "--no-renames", "--diff-filter=AM", "-z", base, "origin/main", "--", "files").split(b"\0")
    for raw in [n for n in names if n][:2000]:
        rel = raw.decode("utf-8", "replace").removeprefix("files/")
        p = _inside(root, rel)
        if p is None:
            continue
        body = run(t, "show", f"origin/main:files/{rel}", check=False)
        if p.is_file():
            here = p.read_bytes()
            if here == body:
                continue
            if hashlib.sha256(here).hexdigest() != last.get(rel):
                p = _beside(p)
        p.parent.mkdir(parents=True, exist_ok=True)
        tmp = p.with_name(f".{p.name}.{os.getpid()}")
        tmp.write_bytes(body)
        tmp.replace(p)
        got.append(p.relative_to(root).as_posix())
    run(t, "merge", "-q", "--no-edit", "-s", "ours", "--allow-unrelated-histories", "origin/main")
    return got


def _write(t: Path, rel: str, src: Path | str) -> None:
    p = t / rel
    p.parent.mkdir(parents=True, exist_ok=True)
    if isinstance(src, Path):
        shutil.copyfile(src, p)
    else:
        p.write_text(src, encoding="utf-8")


def _leaky(p: Path) -> str:
    from .agentbundle import leak_scan
    from .projversions import SCAN_MAX
    try:
        if p.stat().st_size > SCAN_MAX:
            return ""
        b = p.read_bytes()
    except OSError:
        return ""
    hit = [] if b"\0" in b[:4096] else leak_scan(b.decode("utf-8", "replace"))
    return f"line {hit[0]['line']} looks like {hit[0]['looks_like']}" if hit else ""


def _seen(p: Path) -> list:
    st = p.stat()
    return [st.st_mtime_ns, st.st_size]


def save(cfg: dict, store, force: bool = False) -> dict:
    """Put what changed on GitHub as one version: {files, removed, memories, brought, left_out, at}."""
    c = conf(cfg)
    if not c["repo"]:
        raise KeepError("choose a repository first")
    if not _LOCK.acquire(blocking=force):
        return {"busy": True}
    try:
        t, st = _open(c), _state()
        if words(t, "rev-parse", "--verify", "--quiet", "HEAD", check=False) and not is_keep(t):
            raise KeepError(f"{c['repo']} already holds something else. Choose an empty private repository, or let Bento make one.")
        last, seen, left, wrote = dict(st.get("last") or {}), dict(st.get("seen") or {}), [], 0
        brought = _bring_changes(cfg, t, last) if c["files"] else []
        _write(t, "README.md", README)
        _write(t, MARK, json.dumps({"format": "bento-keep/1"}) + "\n")
        if c["files"]:
            docs, left = documents(cfg)
            for rel, p in docs.items():
                now = _seen(p)
                if seen.get(rel) == now and (t / "files" / rel).is_file():
                    continue
                why = _leaky(p)
                if why:
                    left.append({"file": rel, "why": why})
                    docs[rel] = None
                    continue
                _write(t, f"files/{rel}", p)
                last[rel], seen[rel], wrote = _sha(p), now, wrote + 1
            for rel in [r for r in last if docs.get(r) is None]:
                last.pop(rel, None), seen.pop(rel, None)
                with contextlib.suppress(OSError):
                    (t / "files" / rel).unlink()
        if c["memory"]:
            want = memory(store)
            leaks = {n: _leaky_text(x) for n, x in want.items()}
            for n, x in want.items():
                if leaks[n]:
                    left.append({"file": f"memory/{n}", "why": leaks[n]})
                else:
                    _write(t, f"memory/{n}", x)
            for p in (t / "memory").glob("*") if (t / "memory").is_dir() else []:
                if p.name not in want or leaks.get(p.name):
                    p.unlink()
        run(t, "add", "-A")
        names = [n for n in run(t, "diff", "--cached", "--name-status", "-z", "--no-renames", check=False).decode("utf-8", "replace").split("\0") if n]
        rows = list(zip(names[::2], names[1::2]))
        files, gone = [n for s, n in rows if s != "D" and n.startswith("files/")], [n for s, n in rows if s == "D"]
        mem = any(n.startswith("memory/") for _s, n in rows)
        if rows:
            parts = [f"{len(files)} file{'s' * (len(files) != 1)}" if files else "", f"{len(gone)} taken away" if gone else "", "what Bento remembers" if mem else ""]
            run(t, "commit", "-q", "-m", "Saved " + (", ".join(x for x in parts if x) or "this repository's start"))
        if words(t, "rev-parse", "HEAD", check=False) != words(t, "rev-parse", "--verify", "--quiet", "origin/main", check=False):
            run(t, "push", "-q", "-u", "origin", "HEAD:refs/heads/main", timeout=600)
        now = time.time()
        got = {"files": len(files), "removed": len(gone), "memory": mem, "brought": brought, "left_out": left[:30]}
        _keep_state(last=last, seen=seen, left_out=left[:30], error="", checked=now, **({"at": now, "said": got} if rows or brought or not st.get("at") else {}))
        return {**got, "at": now}
    except (KeepError, pm.ProjectError, gitlink.GitError) as e:
        _keep_state(error=str(e)[:300], checked=time.time())
        raise KeepError(str(e)) from None
    except OSError as e:
        _keep_state(error=f"couldn't write the copy: {type(e).__name__}", checked=time.time())
        raise KeepError(f"couldn't write the copy ({type(e).__name__})") from None
    finally:
        _LOCK.release()


def _leaky_text(text: str) -> str:
    from .agentbundle import leak_scan
    hit = leak_scan(text)
    return f"line {hit[0]['line']} looks like {hit[0]['looks_like']}" if hit else ""


def due(cfg: dict, now: float | None = None) -> bool:
    c = conf(cfg)
    return c["on"] and (now or time.time()) - float(_state().get("checked") or 0) >= EVERY_S


# ---- the person's choices ------------------------------------------------------------------

def choose(cfg: dict, store, on: bool, repo: str = "", new: str = "", files: bool = True, memory_: bool = True) -> dict:
    """Turn it on in a repository (one that is there, or a new private one) or off. The caller saves cfg."""
    c = conf(cfg)
    if not on:
        cfg["github_keep"] = {**c, "on": False}
        _audit(store, "github.keep", f"stopped keeping files and memory on GitHub. {c['repo'] or 'Nothing'} is left as it is")
        return status(cfg)
    if not (files or memory_):
        raise KeepError("choose your files, what Bento remembers, or both")
    try:
        if new:
            full = gitlink.create_repo(new, private=True, description="My files and what Bento remembers, kept by Bento")["full"]
        else:
            full = _check(repo or c["repo"])["full"]
    except gitlink.GitError as e:
        raise KeepError(str(e)) from None
    cfg["github_keep"] = {"on": True, "repo": full, "files": bool(files), "memory": bool(memory_)}
    what = " and ".join(x for x in ("your files" if files else "", "what Bento remembers" if memory_ else "") if x)
    _audit(store, "github.keep", f"keeps {what} in the private repository {full}")
    return status(cfg)


def _audit(store, action: str, text: str) -> None:
    with contextlib.suppress(Exception):
        from . import fabric
        fabric.audit_team(store, action, "github:keep", text)


def status(cfg: dict) -> dict:
    c, s = conf(cfg), _state()
    return {**c, "at": float(s.get("at") or 0), "error": s.get("error") or "", "left_out": s.get("left_out") or [], "said": s.get("said") or {},
            "url": f"{gitlink.web_base()}/{c['repo']}" if c["repo"] else "", "versions_url": f"{gitlink.web_base()}/{c['repo']}/commits/main" if c["repo"] else ""}


def bring_back(cfg: dict, store, repo: str = "") -> dict:
    """On another computer: the files and memories the repository has and this computer hasn't. Nothing here is changed."""
    c = conf(cfg)
    c["repo"] = gitlink.clean_repo(repo) if repo else c["repo"]
    if not c["repo"]:
        raise KeepError("choose the repository Bento kept them in")
    with _LOCK:
        try:
            t = _open(c)
            if words(t, "rev-parse", "--verify", "--quiet", "origin/main", check=False):
                run(t, "merge", "-q", "--ff-only", "origin/main", check=False)
            if not is_keep(t):
                raise KeepError(f"{c['repo']} isn't a repository Bento keeps files and memory in")
        except (pm.ProjectError, gitlink.GitError) as e:
            raise KeepError(str(e)) from None
        root, files, there = _workspace(cfg), 0, 0
        for p in sorted((t / "files").rglob("*")) if (t / "files").is_dir() else []:
            if p.is_symlink() or not p.is_file():
                continue
            to = _inside(root, p.relative_to(t / "files").as_posix())
            if to is None:
                continue
            if to.exists():
                there += 1
                continue
            to.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(p, to)
            files += 1
        mem, facts = _bring_memory(store, t)
    _audit(store, "github.back", f"brought back {files} files, {mem} memories and {facts} facts from {c['repo']}")
    return {"files": files, "there": there, "memories": mem, "facts": facts}


def _bring_memory(store, t: Path) -> tuple[int, int]:
    try:
        d = json.loads((t / "memory" / "memory.json").read_text())
    except (OSError, ValueError):
        return 0, 0
    spaces = {s["name"]: s["id"] for s in store.list_spaces()}
    have = {(r["content"], r["space_id"]) for r in store.db.execute("SELECT content, COALESCE(space_id,'') AS space_id FROM memories").fetchall()}

    def place(name):
        name = str(name or "")[:80]
        if not name:
            return ""
        if name not in spaces:
            spaces[name] = store.create_space(name)
        return spaces[name]
    mem = facts = 0
    for m in (d.get("memories") or [])[:20_000]:
        text = str((m or {}).get("text") or "").strip()[:4000]
        if not text or (text, place(m.get("in"))) in have:
            continue
        store.add_memory(text, source="ui", pinned=1 if m.get("pinned") else 0, space_id=place(m.get("in")))
        mem += 1
    for f in (d.get("facts") or [])[:50_000]:
        if not all(str((f or {}).get(k) or "").strip() for k in ("s", "r", "o")):
            continue
        with contextlib.suppress(Exception):
            facts += 1 if _add_fact(store, f, place(f.get("in"))) else 0
    return mem, facts


def _add_fact(store, f: dict, space: str) -> bool:
    n = store.db.execute("SELECT COUNT(*) AS n FROM kg_edges").fetchone()["n"]
    store.kg_add(str(f["s"])[:200], str(f["r"])[:100], str(f["o"])[:200], str(f.get("st") or "")[:40], str(f.get("ot") or "")[:40], space_id=space)
    return store.db.execute("SELECT COUNT(*) AS n FROM kg_edges").fetchone()["n"] > n
