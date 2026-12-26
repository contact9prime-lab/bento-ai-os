"""Tidy a folder: look at what is in it, sort its files into folders inside it, and take that back.

"My Downloads folder is a mess. Tidy it up." is one of the first things people ask an assistant, and Bento
answered it with a settings page: its agent may write a file, and had nothing that MOVES one without a shell.
Measured against plain Claude Code on the same folder, it lost outright.

What it can and can't do is the point of it being a tool of its own:

- It moves plain files that are inside the one folder it was given to folders inside that same folder. It never
  deletes, never overwrites (a name that is taken gets a number), never follows a link and never leaves the folder.
- Every sort is written down before it happens (`<home>/tidy/<id>.json`), and `undo` puts each file back.
- A folder that is a project (it has a .git) is left alone: its files are where a program expects them.

Every name is opened from an open folder, one step at a time and without following links (safeopen's rule), so a
folder swapped for a link half-way is refused. Whether the folder may be touched at all is the file tools' own
check and the gate's, in tools.Toolbox.tidy_folder. Free of HTTP and asyncio."""
from __future__ import annotations

import contextlib
import errno
import fnmatch
import hashlib
import json
import os
import secrets
import stat
import time
from pathlib import Path

from . import safeopen

MAX_FILES = 2000
MAX_SHOWN = 300
HASH_MAX = 512 * 1024 * 1024            # what is read, in all, to find exact copies
KEEP = 40                               # sorts that can still be taken back
_DIR = os.O_DIRECTORY | os.O_NOFOLLOW | os.O_CLOEXEC
KINDS = {"Pictures": "jpg jpeg png gif webp heic svg bmp tiff", "Documents": "pdf doc docx odt rtf txt md pages epub html",
         "Sheets and slides": "xls xlsx csv ods ppt pptx key numbers", "Video and sound": "mp4 mov mkv avi webm mp3 wav m4a flac ogg",
         "Installers": "exe msi dmg pkg deb rpm appimage apk iso", "Archives": "zip rar 7z tar gz tgz bz2 xz"}
_KIND = {e: k for k, v in KINDS.items() for e in v.split()}


class TidyError(ValueError):
    """Said to the agent as it is."""


def _open(real: str) -> int:
    dfd, last = safeopen._walk(real.rstrip("/"), False)
    try:
        return os.open(last, _DIR, dir_fd=dfd)
    finally:
        os.close(dfd)


def _plain(fd: int, name: str) -> os.stat_result | None:
    """The stat of a plain, visible file of this name in an open folder, or None."""
    if not name or name.startswith(".") or "/" in name:
        return None
    try:
        st = os.stat(name, dir_fd=fd, follow_symlinks=False)
    except OSError:
        return None
    return st if stat.S_ISREG(st.st_mode) else None


def _digest(fd: int, name: str) -> str:
    h = hashlib.sha256()
    f = os.open(name, os.O_RDONLY | os.O_NOFOLLOW | os.O_CLOEXEC, dir_fd=fd)
    with os.fdopen(f, "rb") as r:
        while chunk := r.read(1 << 20):
            h.update(chunk)
    return h.hexdigest()


def look(real: str) -> dict:
    """What lies loose in a folder: each file with its kind, size and day, which are exact copies of another, and the
    folders already there. Reads bytes only of files whose sizes are the same, to tell a copy from a namesake."""
    fd = _open(real)
    try:
        if _project(fd):
            raise TidyError("this folder is a project with a history (.git): its files are where a program expects them, so leave them")
        files, folders = [], []
        for n in sorted(os.listdir(fd), key=str.lower):
            if n.startswith("."):
                continue
            st = _plain(fd, n)
            if st:
                files.append({"name": n, "size": st.st_size, "at": st.st_mtime, "kind": _KIND.get(Path(n).suffix.lower().lstrip("."), "Other")})
            else:
                with contextlib.suppress(OSError):
                    if stat.S_ISDIR(os.stat(n, dir_fd=fd, follow_symlinks=False).st_mode):
                        folders.append(n)
        sizes: dict = {}
        for f in files:
            sizes.setdefault(f["size"], []).append(f)
        read = 0
        for size, same in sizes.items():
            if len(same) < 2 or not size or read + size * len(same) > HASH_MAX:
                continue
            read += size * len(same)
            seen: dict = {}
            # the oldest, plainest name is the one that is kept: "a.pdf" before "a (1).pdf"
            for f in sorted(same, key=lambda x: (len(x["name"]), x["at"])):
                with contextlib.suppress(OSError):
                    d = _digest(fd, f["name"])
                    if d in seen:
                        f["copy_of"] = seen[d]
                    else:
                        seen[d] = f["name"]
        return {"folder": real, "files": files[:MAX_FILES], "folders": folders, "more": max(0, len(files) - MAX_FILES)}
    finally:
        os.close(fd)


def look_words(x: dict) -> str:
    n = len(x["files"])
    if not n:
        return f"{x['folder']}: nothing lies loose in it" + (f" ({len(x['folders'])} folders)." if x["folders"] else ".")
    rows = [f"{f['name']} · {f['kind']} · {_size(f['size'])} · {time.strftime('%Y-%m-%d', time.localtime(f['at']))}"
            + (f" · exact copy of {f['copy_of']}" if f.get("copy_of") else "") for f in x["files"][:MAX_SHOWN]]
    return (f"{x['folder']}: {n} files lie loose in it" + (f", and {x['more']} more" if x["more"] else "")
            + (" (exact copies were found by comparing what is inside them)" if any(f.get("copy_of") for f in x["files"]) else "") + (f"; folders already there: {', '.join(x['folders'][:30])}" if x["folders"] else "") + "\n"
            + "\n".join(rows) + (f"\n… and {n - MAX_SHOWN} more like these" if n > MAX_SHOWN else ""))


def _size(n: int) -> str:
    return f"{n} B" if n < 1024 else f"{n / 1024:.0f} KB" if n < 1 << 20 else f"{n / (1 << 20):.1f} MB"


def _project(fd: int) -> bool:
    try:
        os.stat(".git", dir_fd=fd, follow_symlinks=False)
        return True
    except OSError:
        return False


def _parts(name: str) -> list[str]:
    """A folder's name inside the one being tidied, as its parts; nothing hidden, nothing that climbs out."""
    parts = [p.strip() for p in str(name or "").strip().strip("/").split("/") if p.strip()]
    if not parts or len(parts) > 3 or os.path.isabs(str(name).strip()) or any(p.startswith(".") or "\x00" in p or len(p) > 120 for p in parts):
        raise TidyError(f"“{str(name)[:60]}” can't be a folder here: use a short name like Documents or Work/2026")
    return parts


def plan(real: str, into: dict, refused=None) -> dict:
    """Which file goes where, from {folder: [names or patterns]}. The card, the count and the move read this one answer.
    `refused(path)` is the caller's own check on a single path (a rule that closes a folder deeper down)."""
    if not isinstance(into, dict) or not into:
        raise TidyError('say where files go as {"Documents": ["a.pdf", "invoice-*.pdf"], "Pictures": ["*.jpg"]}')
    x = look(real)
    left = {f["name"]: f for f in x["files"]}
    names, moves, unknown, held = list(left), [], [], []
    for folder, wants in into.items():
        parts = _parts(folder)
        for w in ([wants] if isinstance(wants, str) else wants if isinstance(wants, list) else []):
            w = str(w).strip().removeprefix("./")
            hits = [w] if w in left else [n for n in names if n in left and any(c in w for c in "*?[") and fnmatch.fnmatch(n.lower(), w.lower())]
            if not hits and w not in names:
                unknown.append(w)
            for n in hits:
                del left[n]
                to = os.path.join(real, *parts, n)
                if refused and (refused(os.path.join(real, n)) or refused(to)):
                    held.append(n)
                else:
                    moves.append({"name": n, "into": "/".join(parts)})
    if not moves:
        raise TidyError("no file here has " + ("those names: " + ", ".join(unknown[:8]) if unknown else "a place in that"))
    return {"folder": real, "moves": moves, "unknown": unknown, "held": held, "left": list(left)}


def plan_words(p: dict) -> str:
    groups: dict = {}
    for m in p["moves"]:
        groups.setdefault(m["into"], []).append(m["name"])
    rows = [f"{k} ({len(v)}): {', '.join(v[:6])}{f' and {len(v) - 6} more' if len(v) > 6 else ''}" for k, v in groups.items()]
    left, more = p["left"], len(p["left"]) - 8
    stays = ("\nStays where it is: " + ", ".join(left[:8]) + (f" and {more} more" if more > 0 else "")) if left else ""
    return f"In {p['folder']}\n" + "\n".join(rows) + stays + "\nNothing is deleted or overwritten, and it can all be put back."


def _enter(fd: int, parts: list[str], made: list[str]) -> int:
    """An open folder at these parts under an open one, made as needed and never through a link."""
    cur = os.dup(fd)
    try:
        for i, p in enumerate(parts):
            try:
                nxt = os.open(p, _DIR, dir_fd=cur)
            except FileNotFoundError:
                os.mkdir(p, 0o755, dir_fd=cur)
                made.append("/".join(parts[:i + 1]))
                nxt = os.open(p, _DIR, dir_fd=cur)
            except OSError as e:
                raise TidyError(f"“{p}” is there already and isn't a plain folder") from e
            os.close(cur)
            cur = nxt
        return cur
    except BaseException:
        os.close(cur)
        raise


def _free(fd: int, name: str) -> str:
    p, n = Path(name), 1
    while True:
        try:
            os.stat(name, dir_fd=fd, follow_symlinks=False)
        except FileNotFoundError:
            return name
        n += 1
        name = f"{p.stem} ({n}){p.suffix}"


def _shift(src: int, name: str, dst: int, to: str) -> str:
    """Move one file between two open folders and never over another: a hard link is refused when the name is taken,
    which a rename is not. A drive with no hard links (a USB stick) gets a check and a rename."""
    for _ in range(50):
        to = _free(dst, to)
        try:
            os.link(name, to, src_dir_fd=src, dst_dir_fd=dst, follow_symlinks=False)
        except FileExistsError:
            continue
        except OSError as e:
            if e.errno not in (errno.EPERM, errno.ENOTSUP, errno.EOPNOTSUPP, errno.EMLINK, errno.ENOSYS, errno.EACCES):
                raise
            os.rename(name, to, src_dir_fd=src, dst_dir_fd=dst)
            return to
        os.unlink(name, dir_fd=src)
        return to
    raise TidyError(f"no free name for “{name}”")


def _book(home: Path) -> Path:
    d = Path(home) / "tidy"
    d.mkdir(mode=0o700, exist_ok=True)
    return d


def move(home: Path, p: dict) -> dict:
    """Do a plan. Written down first, then file by file; what a file ended up called is written as it happens."""
    tid = time.strftime("%Y%m%d-%H%M%S-") + secrets.token_hex(2)
    rec = {"id": tid, "folder": p["folder"], "at": time.time(), "made": [], "moves": [], "undone": False}
    path = _book(home) / f"{tid}.json"
    failed = []
    fd = _open(p["folder"])
    try:
        for m in p["moves"]:
            try:
                sub = _enter(fd, _parts(m["into"]), rec["made"])
                try:
                    if not _plain(fd, m["name"]):
                        raise TidyError("it isn't there any more")
                    rec["moves"].append({"from": m["name"], "into": m["into"], "as": m["name"]})
                    _write(path, rec)
                    rec["moves"][-1]["as"] = _shift(fd, m["name"], sub, m["name"])
                finally:
                    os.close(sub)
            except (OSError, TidyError) as e:
                if rec["moves"] and rec["moves"][-1]["from"] == m["name"]:
                    rec["moves"].pop()
                failed.append(f"{m['name']} ({getattr(e, 'strerror', None) or e})")
        _write(path, rec)
    finally:
        os.close(fd)
    for old in sorted(_book(home).glob("*.json"))[:-KEEP]:
        old.unlink(missing_ok=True)
    return {"id": tid, "moved": len(rec["moves"]), "failed": failed, "made": rec["made"], "renamed": [m for m in rec["moves"] if m["as"] != m["from"]]}


def _write(path: Path, rec: dict) -> None:
    tmp = path.with_suffix(".part")
    fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_TRUNC | os.O_NOFOLLOW, 0o600)
    with os.fdopen(fd, "w") as f:
        json.dump(rec, f)
    os.replace(tmp, path)


def last(home: Path, real: str = "") -> dict | None:
    """The newest sort that wasn't taken back, of this folder when one is named."""
    for f in sorted(_book(home).glob("*.json"), reverse=True):
        with contextlib.suppress(OSError, ValueError):
            r = json.loads(f.read_text())
            if not r.get("undone") and r.get("moves") and (not real or r["folder"] == real):
                return r
    return None


def undo(home: Path, rec: dict) -> dict:
    """Put each file back where it lay, and take away the folders the sort made if they are empty now."""
    back, failed = 0, []
    fd = _open(rec["folder"])
    try:
        for m in reversed(rec["moves"]):
            try:
                sub = _enter(fd, _parts(m["into"]), [])
                try:
                    if not _plain(sub, m["as"]):
                        raise TidyError("it was moved or changed since")
                    _shift(sub, m["as"], fd, m["from"])
                    back += 1
                finally:
                    os.close(sub)
            except (OSError, TidyError) as e:
                failed.append(f"{m['as']} ({getattr(e, 'strerror', None) or e})")
        for d in sorted(rec["made"], key=len, reverse=True):
            with contextlib.suppress(OSError, TidyError):
                parts = _parts(d)
                up = _enter(fd, parts[:-1], []) if parts[:-1] else os.dup(fd)
                try:
                    os.rmdir(parts[-1], dir_fd=up)            # only ever an empty one
                finally:
                    os.close(up)
    finally:
        os.close(fd)
    rec["undone"] = True
    _write(_book(home) / f"{rec['id']}.json", rec)
    return {"back": back, "failed": failed}
