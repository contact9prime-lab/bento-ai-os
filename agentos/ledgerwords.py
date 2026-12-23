"""The ledger in words: who did it, where it came from, and which chat asked for it.

Asked as "the ledger is not intuitive enough: grant.write app something, what is the name of the
app? what is via unknown? what chat invoked it and when was it given, what was the context". A row
keeps the ids it was written with (the hash chain covers them, and they are what a person can search
for); this reads them back as names, read-only, every time the Ledger is drawn. Nothing is stored.

Stdlib only and no HTTP, so `bento audit` can say the same words with the server down.
"""
from __future__ import annotations

import re

# where a request came in, in the words on screen. '' is a step nobody asked for at that moment:
# Bento's own work (a grant written by a mission's definition, a sweep, a reconciliation).
SURFACES = {
    "gui": "the desktop", "tui": "the terminal app", "cli": "a terminal command", "api": "an app",
    "telegram": "Telegram", "whatsapp": "WhatsApp", "task": "a schedule", "webhook": "a webhook",
    "team": "a linked team", "flow": "a mission", "netwatch": "the connection watcher",
    "chat": "a chat", "kiosk": "this computer's screen", "pool": "the community", "zero": "a Zero",
    "mcp": "an AI app you connected", "": "Bento itself",
}

_APP = re.compile(r"\b(app|ua):([0-9a-f]{6,32})\b")


def where(surface: str) -> str:
    s = str(surface or "")
    return SURFACES.get(s, s)


def _who(kind: str, pid: str, apps: dict, uid_name: str) -> str:
    kind, pid = str(kind or ""), str(pid or "")
    if kind == "user":
        return uid_name or "you"
    if kind == "app":
        return (apps.get(pid) or pid) + " (app)"
    if kind == "subagent":
        return pid + " (specialist)"
    if kind in ("flow", "workflow"):
        return (pid[:-7] if pid.endswith("-master") else pid) + " (mission)"
    if kind == "team":
        link, _, agent = pid.partition("/")
        return f"{agent or 'someone'} on the linked team {link}"
    if kind == "peer":
        return pid + " (a machine you share with)"
    if kind == "client":
        return pid.rsplit("-", 1)[0].replace("-", " ") + " (an AI app you connected)"
    if kind == "pool":
        return "a community machine"
    if kind == "system":
        return {"definition": "a mission's definition", "matrix": "who may ask whom", "card": "an approval card",
                "provision": "setting up a machine", "pass": "a guest pass", "share": "device sharing",
                "files": "a linked team's files"}.get(pid, "Bento" if not pid else f"Bento ({pid})")
    return f"{kind}:{pid}" if pid else (kind or "Bento")


def _names(text: str, apps: dict) -> str:
    """An app id inside a resource or a reason, as the app's name."""
    return _APP.sub(lambda m: f"{m.group(1)}:{apps[m.group(2)]}" if m.group(2) in apps else m.group(0),
                    str(text or ""))


def _asked(store, cid: str, ts: float) -> str:
    """The person's message the step answered: the last one in that chat at or before it."""
    try:
        row = store.db.execute(
            "SELECT content FROM messages WHERE conversation_id=? AND role='user' AND created_at<=? "
            "ORDER BY created_at DESC LIMIT 1", (cid, float(ts or 0) + 1)).fetchone()
    except Exception:
        return ""
    text = " ".join(str((row[0] if row else "") or "").split())
    return text[:160] + ("…" if len(text) > 160 else "")


def annotate(store, rows: list[dict], uid_name: str = "") -> list[dict]:
    """Each row with `said`: who, where, the resource with names, and the chat and its question.
    Reads the account's own apps and chats once per call, never per row."""
    try:
        apps = {a["id"]: a["name"] for a in store.list_apps()}
    except Exception:
        apps = {}
    titles: dict[str, str] = {}
    for r in rows:
        said = {"who": _who(r.get("principal_kind"), r.get("principal_id"), apps, uid_name),
                "where": where(r.get("surface")),
                "resource": _names(r.get("resource"), apps),
                "reason": _names(r.get("reason"), apps)}
        cid = str(r.get("conversation_id") or "")
        if cid:
            if cid not in titles:
                try:
                    row = store.db.execute("SELECT title FROM conversations WHERE id=?", (cid,)).fetchone()
                    titles[cid] = str((row[0] if row else "") or "")
                except Exception:
                    titles[cid] = ""
            said["chat"] = {"id": cid, "title": titles[cid] or "a chat", "asked": _asked(store, cid, r.get("ts"))}
        if str(r.get("action") or "").startswith("grant."):
            m = re.search(r"\bref=(\S+)", str(r.get("detail") or ""))
            ref = m.group(1) if m else ""
            if ref.startswith("conv:"):
                said["for"] = "one chat only"
                c2 = ref[5:]
                if c2 and "chat" not in said:
                    try:
                        row = store.db.execute("SELECT title FROM conversations WHERE id=?", (c2,)).fetchone()
                    except Exception:
                        row = None
                    said["chat"] = {"id": c2, "title": str((row[0] if row else "") or "a chat"),
                                    "asked": _asked(store, c2, r.get("ts"))}
            elif ref == "card":
                said["for"] = "from an approval card"
            elif ref.startswith("flow:"):
                said["for"] = "mission " + ref[5:]
        r["said"] = said
    return rows
