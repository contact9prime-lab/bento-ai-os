"""The right side of a chat: what the chat is about, and everything about it you can do from here.

Asked for as "Chat can be more intuitive with Chat on the centre and actions on the right … everything I should be able to
control through that and open their own panels too". Nothing is stored and nothing is decided here: each part is read from the
module that owns it (goals, projects, chatmade, works, connectors), and every control on the page is a route that thing already
has. So the side can't say something its own page doesn't, and can't do something its own page can't.

Faces: GUI and SUI (10m-chatside.js); a phone opens it as a sheet. TUI: `bento home`, `bento goals`, `bento job` and
`bento project` are the same readings and the same controls, one thing at a time."""
import contextlib
import json

MADE_MAX = 12


def about(store, cid: str) -> dict:
    """What this chat belongs to: {kind: goal|project|app|'', id, title}."""
    row = store.db.execute("SELECT id, origin, title FROM conversations WHERE id=?", (cid,)).fetchone()
    if not row:
        return {"kind": "", "id": "", "title": "", "gone": True}
    out = {"kind": "", "id": "", "title": row["title"] or ""}
    with contextlib.suppress(Exception):
        from . import projects
        p = projects.chat_index().get(cid)
        if p:
            return {**out, "kind": "project", "id": p["name"]}
    with contextlib.suppress(Exception):
        from . import goals
        g = goals.chat_index(store).get(cid)
        if g:
            return {**out, "kind": "goal", "id": g["id"]}
        from . import chatgoal
        g = chatgoal.of(store, cid)                # an ordinary chat that is about one (chatgoal.py)
        if g:
            return {**out, "kind": "goal", "id": g["id"], "tied": True}
    origin = str(row["origin"] or "")
    if origin.startswith("copilot:ua_") and store.get_app(origin[11:]):
        return {**out, "kind": "app", "id": origin[11:]}
    return out


def made(store, cid: str, roots: list, app_manifest=None) -> list[dict]:
    """What the answers of this chat made, the newest first, each once, and how each stands now."""
    from . import chatmade
    items, seen = [], set()
    for r in store.db.execute("SELECT meta FROM messages WHERE conversation_id=? AND role='assistant' ORDER BY created_at DESC", (cid,)):
        with contextlib.suppress(Exception):
            for it in (json.loads(r["meta"] or "{}") or {}).get("made") or []:
                k = (it.get("kind"), it.get("id") or it.get("name") or it.get("path"))
                if k not in seen:
                    seen.add(k)
                    items.append(it)
        if len(items) >= MADE_MAX:
            break
    return [r for r in chatmade.state(store, items[:MADE_MAX], roots, app_manifest) if not r.get("gone")]


def services(store, cfg: dict, cid: str) -> list[dict]:
    """The connectors this chat's own steps went through: [{name, title, n}], the most used first."""
    from . import connectors
    try:
        rows = store.db.execute("SELECT resource, COUNT(*) AS n FROM audit WHERE action='mcp.use' AND effect='allow' AND conversation_id=? GROUP BY resource", (cid,)).fetchall()
    except Exception:                                                 # noqa: BLE001
        return []
    n: dict[str, int] = {}
    for r in rows:
        res = str(r["resource"] or "")
        if res.startswith("mcp:"):
            name = res[4:].partition("/")[0]
            n[name] = n.get(name, 0) + int(r["n"] or 0)
    servers = (cfg or {}).get("mcp_servers") or {}
    out = []
    for name, times in sorted(n.items(), key=lambda x: -x[1])[:5]:
        conf = servers.get(name)
        if isinstance(conf, dict):
            k = connectors.known(name, conf) or {}
            out.append({"name": name, "title": conf.get("title") or k.get("title") or name, "n": times})
    return out


def view(store, cfg: dict, cid: str, uid: str = "", roots: list | None = None, app_manifest=None) -> dict:
    """{cid, about, made, services, working}: what the page can't already read from the thing's own route."""
    from . import works
    a = about(store, cid)
    if a.get("gone"):
        return {"cid": cid, "about": a, "made": [], "services": [], "working": []}
    live = []
    with contextlib.suppress(Exception):
        live = [w for w in works.live(store, uid) if w.get("cid") == cid]
    things = made(store, cid, roots or [], app_manifest)
    if a["kind"]:                        # a goal's chat doesn't list the goal it is
        things = [t for t in things if not (t["kind"] == a["kind"] and (t.get("id") or t.get("name")) == a["id"])]
    return {"cid": cid, "about": a, "made": things, "services": services(store, cfg, cid), "working": live}
