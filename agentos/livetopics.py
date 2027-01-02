"""What changed, said to every open window that shows it.

Reported as "when I run something or build a new app and the registry was already open, it doesn't
refresh, the states are not updated: A is updated, B doesn't, and I have to refresh". Each kind of
change used to refresh a hand-picked list of apps (09-websocket.js), and most changes refreshed
nothing: a new app repainted App Studio and left the Store's Registry saying it wasn't there.

So a change is named by TOPIC, once, here: a successful write to a route under one of `ROUTES`, or a
successful agent tool in `TOOLS`, sends `{"type": "changed", "topics": [...]}` to that account's
screens. The page (09c-live.js, `LIVE_APPS`) knows which apps show each topic and repaints the open
ones. Three rules:

- **Writes only.** A route that only reads, checks or previews (`READS`) says nothing, or a window
  whose render asks one would repaint itself for ever. The page has a ceiling too (`liveGuard`).
- **One message per account per moment** (`GAP_S`): a mission that writes ten memories is one
  `knowledge` repaint, not ten.
- **The account's own screens** (`broadcast_user`), because what changed is that account's.

Stdlib only and free of the server, so the table is tested on its own (tests/test_live_refresh.py).
"""
from __future__ import annotations

import asyncio
import contextlib

#: route prefix (whole path segments) -> topics. A prefix ending in "$" is that exact path.
ROUTES: dict[str, tuple[str, ...]] = {
    "/api/apps": ("apps",),
    "/api/store/registry": ("registry", "apps", "skills", "mcp", "agents", "train"),
    "/api/store": ("apps",),
    "/api/skills": ("skills",),
    "/api/mcp": ("mcp",),
    "/api/connectors": ("mcp",),
    "/api/subagents": ("agents",), "/api/agents": ("agents",), "/api/avatars": ("agents",),
    "/api/hands": ("agents",), "/api/team": ("agents",), "/api/ways": ("agents",),
    "/api/flows": ("missions",), "/api/jobs": ("missions",), "/api/tasks": ("missions",),
    "/api/automations": ("missions",), "/api/fabric": ("missions",), "/api/missions": ("missions",),
    "/api/grants": ("permissions",), "/api/policy": ("permissions",), "/api/quarantine": ("permissions",),
    "/api/security": ("permissions",), "/api/ethics": ("permissions",),
    "/api/oversight": ("oversight", "permissions"),
    "/api/company": ("company", "agents", "missions"), "/api/companies": ("company", "agents", "missions"),
    "/api/intents": ("company", "agents", "missions", "goals"),
    "/api/office": ("company",),
    "/api/memories": ("knowledge",), "/api/kg": ("knowledge",), "/api/soul": ("knowledge",),
    "/api/knowledge": ("knowledge",),
    "/api/files": ("files",), "/api/scripts": ("files",), "/api/assets": ("files",),
    "/api/brief": ("brief", "goals"), "/api/self": ("brief",),
    "/api/train": ("train",),
    "/api/goals": ("goals", "brief"),
    "/api/pursuits": ("missions", "brief"),
    "/api/projects": ("projects", "missions"),
    "/api/stage": ("stage",),
    "/api/devices": ("devices",), "/api/network": ("devices",), "/api/provision": ("devices",),
    "/api/pool": ("devices",),
    "/api/users": ("users",), "/api/seal": ("users",), "/api/accounts": ("users",),
    "/api/telegram": ("channels",), "/api/whatsapp": ("channels",), "/api/channels": ("channels",),
    "/api/models": ("models",), "/api/brain": ("models",), "/api/twin": ("models",), "/api/executors": ("models",),
    "/api/spaces": ("spaces",),
    "/api/themes": ("themes",),
    "/api/config$": ("settings",), "/api/speech$": ("settings",), "/api/face$": ("settings",),
}

#: never a change: the bridge's tool calls, an app's tool door, and a turn
SKIP = ("/api/mcp/run/", "/api/tool", "/api/chat", "/api/stage/fill", "/api/stage/draw",
        "/api/box",             # the Goals scene says itself when its picture changed (`box`)
        "/api/office/town")   # the Town's game saves every few seconds and says itself when it ends

#: a last path segment that only reads, checks, previews or drafts
READS = frozenset("""preview draft drafts check seen search similar report get test look dry validate versions
updates scan compose suggest trace render stats say hear line wants lend live board readings events
diff compare source run-check probe db explain""".split())
# `db` is an app's own database (appdb.py): its queries are POSTs, and its writes tell that app's
# open frames themselves (`app_data`), never every window showing the list of apps

#: an agent's tool -> topics, when it worked
TOOLS: dict[str, tuple[str, ...]] = {
    "create_app": ("apps",),
    "install_skill": ("skills",), "save_skill": ("skills",), "create_skill": ("skills",),
    "add_mcp_server": ("mcp",), "install_mcp_server": ("mcp",),
    "create_subagent": ("agents",), "set_agent_brain": ("agents",), "set_avatar": ("agents",),
    "work_on_goal": ("missions", "brief"), "mission_tell": ("missions",),
    "create_flow": ("missions",), "enable_flow": ("missions",), "schedule_task": ("missions",),
    "save_automation": ("missions",), "create_trigger": ("missions",),
    "remember": ("knowledge",), "remember_way": ("agents",), "forget": ("knowledge",), "kg_add": ("knowledge",),
    "update_soul": ("knowledge",),
    "project_create": ("projects", "company", "agents", "missions"), "project_edit": ("projects", "company", "agents"),
    "project_push": ("projects",), "project_pr": ("projects",),
    "company_edit": ("company",), "agent_edit": ("agents",), "schedule_change": ("missions",),
    "brief_item": ("brief",),
    "goal_save": ("goals", "brief"), "goal_update": ("goals", "brief"),
    "registry_install": ("registry", "apps", "skills", "mcp", "agents", "train"),
    "registry_publish": ("registry",),
    "set_office": ("company",), "new_company": ("company", "agents", "missions"), "add_to_company": ("company", "agents"),
    "open_company": ("company", "agents", "missions"),
    "show_scene": ("stage",), "show_big": ("stage",),
    "write_file": ("files",), "save_script": ("files",), "save_report": ("files",), "make_document": ("files",), "make_deck": ("files",), "make_sheet": ("files",), "make_page": ("files",),
}

#: how long changes are gathered into one message
GAP_S = 0.3

#: set by the server: async fn(event, uid)
SEND = None
_PENDING: dict[str, tuple] = {}   # uid -> (the loop its flush is on, topics)


def topics_for(method: str, path: str, status: int) -> tuple[str, ...]:
    """What a finished request changed: () for a read, a refusal or a path nobody shows."""
    if method not in ("POST", "PUT", "PATCH", "DELETE") or not (200 <= status < 300):
        return ()
    if any(path == s or path.startswith(s.rstrip("/") + "/") or path == s.rstrip("/") for s in SKIP):
        return ()
    if path.rstrip("/").rsplit("/", 1)[-1] in READS:
        return ()
    best = ""
    for pre in ROUTES:
        exact = pre.endswith("$")
        p = pre.rstrip("$")
        if (path == p) or (not exact and path.startswith(p + "/")):
            if len(p) > len(best.rstrip("$")):
                best = pre
    return ROUTES.get(best, ()) if best else ()


def changed(topics, uid: str = "") -> None:
    """Gather `topics` for `uid` and send them once GAP_S has passed. Never raises."""
    if not topics or SEND is None:
        return
    with contextlib.suppress(RuntimeError):
        loop = asyncio.get_running_loop()
        held = _PENDING.get(uid)
        # A flush is waiting only if it was scheduled on THIS loop and that loop is alive. A mark
        # left by a loop that went away (a restart, a test's server) would hold the account's
        # updates back for ever, so it starts again.
        first = not held or held[0] is not loop or held[0].is_closed()
        if first:
            _PENDING[uid] = (loop, set(topics))
            loop.call_later(GAP_S, lambda: loop.create_task(_flush(uid)))
        else:
            held[1].update(topics)


async def _flush(uid: str) -> None:
    got = (_PENDING.pop(uid, None) or (None, set()))[1]
    if got and SEND is not None:
        with contextlib.suppress(Exception):
            await SEND({"type": "changed", "topics": sorted(got)}, uid)


def tool_done(name: str) -> None:
    """An agent's tool worked: say what it changed, to the account it ran as."""
    t = TOOLS.get(name)
    if t:
        from . import users as _um
        changed(t, _um.current() or "")
