"""What a chat turn made, kept with its answer, so the answer ends with a way to open each thing.

Asked for as "when an application or a mission gets created in the chat, ask the user with a click
to approve the executor, as the app doesn't work; and the app link and the artifact link should be
in the final result, so it's easier for people to see".

`made` reads the records a turn already leaves, never the model's words: the app versions saved in
this conversation since the turn began, the missions it wrote or switched on (ledger rows of this
chat: flow.write, flow.enable), and the files it wrote (fs.write rows) or that the reply names and
that changed during the turn (outputs.mentioned). It is stored on the answer as `meta.made` and sent
as a `made` event.

`state` says how each one stands NOW, for the row under the answer: an app's permissions waiting for
a yes (its manifest proposed), a mission switched off, a file still there. It takes only ids and
looks each one up again in this account's own store and folders, so a page can't ask about anything
else. Approving and switching on go through the routes that already do it (manifest/approve,
/api/flows/{name}/enable), on the person's tap.

Stdlib only, no HTTP: the server and the tests call it alike.
"""
from __future__ import annotations

import os
import re
from pathlib import Path

#: A step that happened: one the gate allowed, or one it asked about and a person said yes to. The
#: row keeps the gate's own answer ("ask"), so reading only "allow" missed what was approved on a card.
RAN = "((effect='allow' AND COALESCE(outcome,'') NOT IN ('denied','error')) OR (effect='ask' AND outcome='ok'))"
MAX = 8                       # things listed under one answer
KINDS = ("project", "app", "reel", "mission", "goal", "file")
_NAME = re.compile(r'"name":\s*"((?:[^"\\]|\\.){1,120})"')


def made(store, cid: str, since: float, reply: str = "", roots: list | None = None) -> list[dict]:
    """The apps, missions and files this turn made, in that order, at most MAX."""
    if not cid:
        return []
    out: list[dict] = []
    seen: set = set()

    def add(item: dict):
        key = (item["kind"], item.get("id") or item.get("name") or item.get("path"))
        if key in seen or len(out) >= MAX:
            return
        seen.add(key)
        out.append(item)

    since = float(since or 0) - 1.0        # a version saved in the turn's first second counts
    try:
        for r in store.db.execute(
                "SELECT v.app_id AS id, a.name AS name, MIN(v.version) AS first FROM app_versions v "
                "JOIN user_apps a ON a.id = v.app_id WHERE v.conversation_id=? AND v.created_at>=? "
                "GROUP BY v.app_id ORDER BY MAX(v.created_at)", (cid, since)).fetchall():
            first = store.db.execute("SELECT MIN(version) FROM app_versions WHERE app_id=?",
                                     (r["id"],)).fetchone()[0]
            add({"kind": "app", "id": r["id"], "name": r["name"], "new": first == r["first"]})
    except Exception:                                         # noqa: BLE001
        pass
    try:                                                      # a reel made in this chat: it is on the Stage, and its card plays it from here
        from . import reel
        for r in reel.listing(store)[:12][::-1]:
            if r.get("conversation_id") == cid and float(r.get("made") or 0) >= since:
                add({"kind": "reel", "id": r["id"], "name": (r.get("reel") or {}).get("title") or r.get("from") or "A reel"})
    except Exception:                                         # noqa: BLE001
        pass
    rows = []
    try:
        rows = store.db.execute(
            "SELECT action, resource FROM audit WHERE conversation_id=? AND ts>=? AND " + RAN + " "
            "AND (action IN ('flow.write','flow.enable','fs.write','goal.write','project.create') "
            "OR (action='tool.use' AND resource LIKE 'tool:create_app %')) ORDER BY ts",
            (cid, since)).fetchall()
    except Exception:                                         # noqa: BLE001
        pass
    if any(action == "project.create" for action, _r in rows):
        # the projects made since the turn began: the project's own record says when, and the
        # ledger row above that this chat asked for one
        try:
            from . import projects
            for p in projects.load_all():
                if float(p.get("created") or 0) >= since:
                    add({"kind": "project", "name": p["name"]})
        except Exception:                                     # noqa: BLE001
            pass
    # create_app asked again with the same app saves no new version; the call is still in the
    # ledger (its resource carries the arguments), and the app it named is the one to open
    for action, resource in rows:
        if action == "tool.use":
            m = _NAME.search(str(resource or ""))
            want = (m.group(1) if m else "").strip().lower()
            a = next((x for x in store.list_apps() if want and (x.get("name") or "").lower() == want), None)
            if a:
                add({"kind": "app", "id": a["id"], "name": a["name"], "new": False})
    for action, resource in rows:
        res = str(resource or "")
        if action in ("flow.write", "flow.enable") and res.startswith("flow:"):
            name = res[5:]
            if name and name != "*" and store.get_flow(name):
                add({"kind": "mission", "name": name})
    if any(action == "goal.write" for action, _r in rows):
        # the goals this chat kept or changed since the turn began, read from the goals themselves
        try:
            from . import goals
            for g in goals.listing(store):
                if float(g.get("created_at") or 0) >= since or (float(g.get("updated_at") or 0) >= since
                                                                and g["conversation_id"] == cid):
                    add({"kind": "goal", "id": g["id"], "name": g["title"], "new": float(g["created_at"] or 0) >= since})
        except Exception:                                     # noqa: BLE001
            pass
    files: list[Path] = []
    try:                                                      # made with make_document and the like, in this chat
        from . import maker
        files += maker.lately(Path(store.path).parent, cid, since)
    except Exception:                                         # noqa: BLE001
        pass
    for action, resource in rows:
        if action == "fs.write" and str(resource or "").startswith("fs:"):
            files.append(Path(str(resource)[3:]))
    if roots:
        try:
            from . import outputs
            for f in outputs.mentioned(reply or "", roots):
                if float(f.get("mtime") or 0) >= since:
                    files.append(Path(f["path"]))
        except Exception:                                     # noqa: BLE001
            pass
    for p in files:
        item = _file(p, roots or [])
        if item:
            add(item)
    return out


def _file(p: Path, roots: list) -> dict | None:
    """A file a turn wrote, only when it is a real file inside a folder this person may reach."""
    from . import outputs
    got = outputs.reachable(str(p), [Path(r) for r in roots]) if roots else None
    if got is None:
        return None
    return {"kind": "file", "path": str(got), "name": got.name,
            "ext": got.suffix.lower().lstrip(".")}


def clean(items) -> list[dict]:
    """A list a page sent back, read field by field: only the kinds and ids, nothing else."""
    out = []
    for it in (items or [])[:MAX]:
        if not isinstance(it, dict) or it.get("kind") not in KINDS:
            continue
        if it["kind"] == "app" and isinstance(it.get("id"), str):
            out.append({"kind": "app", "id": it["id"][:64]})
        elif it["kind"] == "goal" and isinstance(it.get("id"), str):
            out.append({"kind": "goal", "id": it["id"][:64]})
        elif it["kind"] == "reel" and isinstance(it.get("id"), str):
            out.append({"kind": "reel", "id": it["id"][:64]})
        elif it["kind"] == "project" and isinstance(it.get("name"), str):
            out.append({"kind": "project", "name": it["name"][:60]})
        elif it["kind"] == "mission" and isinstance(it.get("name"), str):
            out.append({"kind": "mission", "name": it["name"][:120]})
        elif it["kind"] == "file" and isinstance(it.get("path"), str):
            out.append({"kind": "file", "path": it["path"][:1000]})
    return out


def state(store, items, roots: list, app_manifest=None) -> list[dict]:
    """How each thing stands now. `app_manifest(app_row)` is the server's manifest reader."""
    out = []
    for it in clean(items):
        if it["kind"] == "app":
            a = store.get_app(it["id"])
            if not a:
                out.append({**it, "gone": True})
                continue
            man = (app_manifest(a) if app_manifest else {}) or {}
            perms = man.get("permissions") or []
            status = a.get("manifest_status") or "none"
            out.append({**it, "name": a.get("name") or "", "icon": a.get("icon") or "",
                        "status": status, "asks": len(perms),
                        "waiting": status == "proposed" and bool(perms)})
        elif it["kind"] == "reel":
            from . import reel, reelroom, users
            try:
                r = reel.load(store, it["id"])
            except ValueError:
                r = None
            if not r:
                out.append({**it, "gone": True})
                continue
            v = reelroom.show(store, users.current() or "", r)
            out.append({**it, "name": v["reel"].get("title") or r.get("from") or "A reel", "shots": len(v["reel"].get("shots") or []),
                        "seconds": r.get("seconds") or 0, "films": len(v.get("films") or []), "busy": bool(v.get("busy")), "waiting": False})
        elif it["kind"] == "project":
            from . import projects
            p = projects.get(it["name"])
            if not p:
                out.append({**it, "gone": True})
                continue
            out.append({**it, "title": p.get("title") or p["name"], "sub": projects.kind_of(p)["label"],
                        "waiting": False})
        elif it["kind"] == "goal":
            from . import goals
            g = goals.get(store, it["id"])
            if not g:
                out.append({**it, "gone": True})
                continue
            v = goals.view(store, g)
            out.append({**it, "name": g["title"], "state": v["standing"]["words"], "left": v["left"],
                        "next": (v["next"] or {}).get("title") or "", "when": (v["next"] or {}).get("when") or "",
                        "waiting": False})
        elif it["kind"] == "mission":
            f = store.get_flow(it["name"])
            if not f:
                out.append({**it, "gone": True})
                continue
            try:
                from . import flows as flowsmod
                grants = [g for g in flowsmod.declared_grants(f) if g.get("effect") != "deny"]
            except Exception:                                 # noqa: BLE001
                grants = []
            out.append({**it, "title": f.get("description") or f["name"],
                        "enabled": bool(f.get("enabled")), "asks": len(grants),
                        "waiting": not f.get("enabled")})
        else:
            item = _file(Path(it["path"]), roots)
            if not item:
                out.append({**it, "name": os.path.basename(it["path"]), "gone": True})
                continue
            try:
                st = Path(item["path"]).stat()
                item.update(size=st.st_size, mtime=st.st_mtime)
                from . import maker
                row = maker.kept(Path(store.path).parent, item["path"])
                if row and not row["edited"]:                 # its pages can be shown under the answer
                    item["made"] = row["kind"]
                    if row["kind"] == "page":
                        item["paper"] = list(maker.page.size_of(row["spec"].get("size"))[1:])
            except OSError:
                pass
            out.append(item)
    return out


def words(items: list[dict]) -> str:
    """The same list for a terminal or a phone, one line each."""
    lines = []
    for it in items:
        if it["kind"] == "app":
            lines.append(f"app: {it.get('name')}" + (" (its permissions wait for your yes)" if it.get("waiting") else ""))
        elif it["kind"] == "project":
            lines.append(f"project: {it.get('title') or it.get('name')}")
        elif it["kind"] == "reel":
            lines.append(f"reel: {it.get('name')} (on the Stage)")
        elif it["kind"] == "goal":
            lines.append(f"goal: {it.get('name')}" + (f" (next: {it['next']})" if it.get("next") else ""))
        elif it["kind"] == "mission":
            lines.append(f"mission: {it.get('name')}" + (" (switched off)" if it.get("waiting") else ""))
        else:
            lines.append(f"file: {it.get('path')}")
    return "\n".join(lines)

