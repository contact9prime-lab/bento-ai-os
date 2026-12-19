"""Files attached to a chat message.

Asked for as "attach any file", after the composer took pictures only. A file is saved into the
person's own workspace under `uploads/<day>/`, where every brain can read it (the built-in agent's
file tools, a CLI started in the workspace, a mission), the Files app shows it, and the chat's file
chips open it. The message keeps the list in `meta.files`; the brain is told the paths in one line
(`words`), because a file it can't name is a file it can't open.

Three rules:
- **Only into the person's workspace, under uploads/**, with a plain name (`_safe`): no folder in
  the name, no hidden file, nothing over `MAX_BYTES`, and a name that is taken gets a number.
- **A message names only files that really are there** (`check`): a page could put any path in a
  socket message, so what is kept is looked up again, inside uploads/, never through a link out.
- Pictures still go as pictures (the model sees them); this is for everything else.
"""

from __future__ import annotations

import os
import re
import time
from pathlib import Path

MAX_BYTES = 25 * 1024 * 1024
MAX_FILES = 6
FOLDER = "uploads"

KINDS = {
    "pdf": "PDF", "doc": "Word", "docx": "Word", "xls": "spreadsheet", "xlsx": "spreadsheet",
    "csv": "table", "tsv": "table", "ppt": "slides", "pptx": "slides", "txt": "text", "md": "text",
    "json": "data", "yaml": "data", "yml": "data", "xml": "data", "html": "web page",
    "py": "code", "js": "code", "ts": "code", "sh": "code", "sql": "code", "zip": "archive",
    "png": "picture", "jpg": "picture", "jpeg": "picture", "gif": "picture", "webp": "picture",
    "mp3": "sound", "wav": "sound", "m4a": "sound", "mp4": "video", "mov": "video", "webm": "video",
}


def root(cfg: dict) -> Path:
    from . import executors
    return Path(executors.default_workspace(cfg)).expanduser() / FOLDER


def _safe(name: str) -> str:
    name = os.path.basename(str(name or "").replace("\\", "/"))
    name = re.sub(r"[\x00-\x1f\x7f]", "", name).strip().lstrip(".")
    name = re.sub(r"[^\w.\- ()+,]", "_", name)[:120].strip()
    return name or "file"


def kind(name: str) -> str:
    ext = name.rsplit(".", 1)[-1].lower() if "." in name else ""
    return KINDS.get(ext, ext.upper() + " file" if ext else "file")


def size_words(n: int) -> str:
    return f"{n} bytes" if n < 1024 else f"{n / 1024:.0f} KB" if n < 1024 * 1024 else f"{n / 1048576:.1f} MB"


def save(cfg: dict, name: str, data: bytes) -> dict:
    """Keep one file in the workspace's uploads. Raises ValueError with a sentence."""
    if not data:
        raise ValueError("that file is empty")
    if len(data) > MAX_BYTES:
        raise ValueError(f"that file is over {MAX_BYTES // 1048576} MB")
    day = root(cfg) / time.strftime("%Y-%m-%d")
    day.mkdir(parents=True, exist_ok=True)
    base = _safe(name)
    stem, dot, ext = base.rpartition(".")
    if not dot:
        stem, ext = base, ""
    path, i = day / base, 1
    while path.exists() or path.is_symlink():
        i += 1
        path = day / (f"{stem} ({i}).{ext}" if ext else f"{stem} ({i})")
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL | getattr(os, "O_NOFOLLOW", 0), 0o644)
    with os.fdopen(fd, "wb") as f:
        f.write(data)
    return describe(cfg, path)


def describe(cfg: dict, path: Path) -> dict:
    ws = Path(root(cfg)).parent.resolve()
    real = Path(path).resolve()
    return {"name": real.name, "path": str(real), "rel": str(real.relative_to(ws)),
            "size": real.stat().st_size, "kind": kind(real.name)}


def check(cfg: dict, files) -> list[dict]:
    """The files a message may name: each one looked up again, inside uploads/, a real file."""
    out, base = [], root(cfg)
    try:
        base = base.resolve()
    except OSError:
        return []
    for f in (files or [])[:MAX_FILES]:
        p = str((f or {}).get("path") or "") if isinstance(f, dict) else str(f or "")
        if not p:
            continue
        cand = Path(p)
        if not cand.is_absolute():
            cand = base.parent / cand
        try:
            if cand.is_symlink():
                continue
            real = cand.resolve()
        except OSError:
            continue
        if base not in real.parents or not real.is_file():
            continue
        out.append(describe(cfg, real))
    return out


def words(files: list[dict]) -> str:
    """The line the brain reads under the person's message."""
    if not files:
        return ""
    parts = [f"{f['path']} ({f['kind']}, {size_words(int(f.get('size') or 0))})" for f in files]
    return ("\n\n[Attached file" + ("s" if len(parts) > 1 else "") + ", saved in the workspace: "
            + "; ".join(parts) + ". Open them with your file tools when the question needs them.]")
