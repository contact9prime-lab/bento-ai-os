"""The manual, as the Docs app shows it: which guides there are, in what order, and one line about each.

The guides are the files in docs/ (and what an MCP server generated, in the person's own folder). What a guide is
about is read from the table in docs/README.md, so the app, the front page on GitHub and the terminal can't say
different things. Free of HTTP: server.py serves it, tui_app.py lists the same files."""
from __future__ import annotations

import re
from pathlib import Path

# The order somebody would want them in. A guide in no group is listed last, under More; the test keeps that short.
GROUPS = [
    ("Start here", ["getting-started", "installation", "desktop", "chat", "small-screens", "troubleshooting"]),
    ("What you want done", ["goals", "missions", "projects", "brief", "recordings", "sites", "watch"]),
    ("Things it makes", ["files", "stage", "building-apps", "training", "registry", "skills", "git"]),
    ("Your agents", ["agent", "agents", "team", "company", "office", "island", "mind", "world", "arena", "drama", "agent-sharing", "self-aware"]),
    ("Connect", ["accounts", "integrations", "whatsapp", "live-windows", "models", "openclaw-plugins"]),
    ("Other machines", ["remote-access", "cloud", "standby", "backup", "network", "pool", "zero", "pi-first-boot", "warehouse-demo", "esp32-bench", "add-your-sensor"]),
    ("Safe and in charge", ["security", "vault", "users", "oversight", "timetravel", "security-testing", "security-audit-2026-12"]),
    ("Reference", ["configuration", "tui", "spaces", "desktop-environment", "session-ui", "lifecycle", "architecture", "api-reference", "app-registry",
                   "experience", "licensing", "roadmap"]),
]
PICTURES = {".png": "image/png", ".jpg": "image/jpeg", ".jpeg": "image/jpeg", ".gif": "image/gif", ".webp": "image/webp"}
_ROW = re.compile(r"^\|\s*\[([^\]]+)\]\(([\w./-]+\.md)\)\s*\|\s*(.+?)\s*\|\s*$", re.M)


def about(base: Path) -> dict[str, tuple[str, str]]:
    """file → (short title, one line), from the table on the manual's own front page."""
    try:
        text = (base / "README.md").read_text(encoding="utf-8")
    except OSError:
        return {}
    plain = lambda s: re.sub(r"\[([^\]]+)\]\([^)]*\)", r"\1", s).replace("`", "").replace("**", "").replace("\\|", "|")      # noqa: E731
    return {f: (plain(t), plain(w)) for t, f, w in _ROW.findall(text)}


def group_of(rel: str) -> str:
    if rel.startswith("design/"):
        return "How it is designed"
    if rel.startswith("i18n/"):
        return "Other languages"
    stem = rel[:-3]
    return next((g for g, names in GROUPS if stem in names), "More")


def order_of(rel: str) -> tuple[int, int, str]:
    for i, (_, names) in enumerate(GROUPS):
        if rel[:-3] in names:
            return i, names.index(rel[:-3]), rel
    return {"More": 90, "How it is designed": 91, "Other languages": 92}[group_of(rel)], 0, rel


def picture(base: Path, name: str) -> tuple[Path, str] | None:
    """A picture a guide shows: a real image inside docs/, never a link out of it and never another kind of file."""
    kind = PICTURES.get(Path(name).suffix.lower())
    try:
        p = (base / name).resolve()
        p.relative_to(base.resolve())
    except (OSError, ValueError):
        return None
    return (p, kind) if kind and p.is_file() else None
